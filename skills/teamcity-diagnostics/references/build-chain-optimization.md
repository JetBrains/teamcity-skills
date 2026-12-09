# Builds Not Reused in a Build Chain

A common question: why did TeamCity run a dependency again instead of reusing a build it already
had? When a build chain is queued, the server tries to replace each queued snapshot dependency with
an equivalent build that already exists: running, finished or queued. This is the build chain
optimization (*suitable builds* on the
[Snapshot Dependencies](https://www.jetbrains.com/help/teamcity/snapshot-dependencies.html) page of
the server's version; see [TeamCity documentation](documentation.md#teamcity-documentation)). The
server can write down each optimization attempt with its reasons, so there is no need to guess from
the settings.

## Turning on the optimization log

The log is turned on by a configuration parameter:

```text
teamcity.internal.optimization.keepOptimizationLog = true
```

- **Where.** On the build configuration at the **top** of the chain, the build that was started or
  triggered, not on the dependency that was not reused. Or on a project above it: the parameter
  is inherited, so a project parameter turns the log on for every chain whose top build is in that
  project.
- **Who.** This is a settings change, so the user makes it, on the *Parameters* page. Under
  versioned settings it goes through the settings repository like any other change.
- **Use the `teamcity.internal.` prefix.** Parameters starting with `teamcity.internal.` are left out
  of the settings that are compared to decide whether two builds are equivalent. The server also
  accepts the name without `internal.`, `teamcity.optimization.keepOptimizationLog`. Do not suggest
  it: that parameter changes the compared settings of every configuration that inherits it, and the
  builds made before it was added would no longer be reused.
- **Versions.** The `teamcity.internal.` form works since 2019.1. The file names below are those of
  2022.10 and later.
- **Turn it off afterwards.** Every attempt can write a file, and the server makes attempts again and
  again while a chain waits in the queue. Ask the user to remove the parameter once the chains in question
  have been logged.

This configuration parameter is the one exception to the internal property rule in
[SKILL.md](../SKILL.md); it exists for this diagnostics. Do not suggest the server-wide internal
property of the same name: it turns the log on for every chain on the server.

The log covers chains queued after the parameter was added. Ask the user to run the chain again, or
wait for the next trigger.

## Where the files are

Each attempt is written to the **top** build's hidden artifacts, in `.teamcity/optimizationLog/`.
The files are there while the build is still queued, and stay after it finishes.

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
  '/app/rest/builds/id:<top build id>/artifacts/children/.teamcity/optimizationLog?locator=hidden:true&fields=file(name,size,modificationTime)'
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
  '/app/rest/builds/id:<top build id>/artifacts/files/.teamcity/optimizationLog/<file name>'
```

Put the file name in the URL encoded, as `%28` and `%29` for the parentheses.

### The file name

The name gives the result of the attempt:

| Name | Meaning |
|---|---|
| `<N>.log` | Nothing was replaced. `N` builds of the chain, the top build included, are still to run. |
| `<N>(<R>).log` | `R` builds were replaced with existing builds; `N` builds, the top build included, are still to run. |

- A `<N>.log` that exists already is not written again. Later attempts that replace nothing leave
  no new file until `N` changes. A `<N>(<R>).log` is overwritten by a later attempt with the same
  result.
- Sort by `modificationTime` to get the order of the attempts. The latest file is the state the
  chain ran with.
- Before 2022.10 the names were different: a successful attempt was named `<before>-<after>.log`,
  from the count of builds to run before and after it. The files of such servers also have no
  `Date/time:` line, so take the order from `modificationTime`.

For example, `5.log` and then `2(3).log`: the first attempt found nothing to reuse, and a later one
replaced three builds, leaving two to run.

## Reading a file

A file has three parts.

1. **The header.** `Date/time: <dd MMM yy HH:mm:ss.SSS>` in the server's local time, then `Optimizing
   build chain with top promotion: <build>`, with the number of builds not yet started and the
   total in the chain. Then `List of dependencies before the optimization:`, one line per build
   in the chain.
2. **One line per decision.** Each decision names a build in the chain. The decisions are:
   - `found equivalent for <build> (among queued builds) == [<builds>]`, and the same with `(among
     started builds)` — the candidates for reuse. "Started" includes finished builds.
   - `found no equivalent for <build> (among …)` — no existing build counts as the same for that
     dependency; the reason is usually in the lines about the candidates.
   - `equivalent build promotion ignored <candidate>, reason: <reason>` — a candidate was rejected.
     This is usually the answer.
   - `cannot be replaced <build>, reason: <reason>` — the dependency itself cannot be replaced.
   - `replaced/optimized to another build: <build>, replaced with <build>` — the dependency was
     reused.
   - `Optimization skipped, reason: <reason>` — the whole attempt was skipped.
3. **The result.** `Total number of builds excluded from the build chain (replaced with other builds):
   <R>`. When `R` is above zero, it is followed by `List of dependencies after the optimization:`.

A build is written as `BuildPromotion{myId=<id>, buildTypeExtId='<configuration id>',
myRevisions=[...], myAssociatedBuildId=<build id or null>, myBranch=<branch>, ...}`. `myId` is the
id to look up with `/app/rest/builds/taskId:<id>`. `myAssociatedBuildId=null` means the build has not
started yet.

### Common reasons

Explain the reason to the user in terms of their settings. These are the most frequent:

| Reason in the log | What it means |
|---|---|
| `revisions are different` | The candidate was built from other commits: there are new changes, or the chain uses other revisions. |
| `branches are different: <a> != <b>` | The candidate ran on another branch. |
| `Settings digests are different: <a> != <b>` | The two builds ran with different settings: the configuration, its template or the parameters of its projects changed between them, or one of them got custom parameters. The two hashes are the settings digests of the builds. Find the difference with [Comparing the settings of two builds](#comparing-the-settings-of-two-builds). |
| `attribute <name> differs` | The candidate was started with other run options, such as clean checkout. |
| `"Always run a new build" requirement is …` | A snapshot dependency is set to always run a new build. |
| `"Successful build" requirement is imposed by …` | The dependency accepts only successful builds and the candidate failed. |
| `"Build with artifacts" requirement …` | The candidate has no artifacts and a dependent build needs them. |
| `"Run on the same agent" requirement …` | The candidate ran on another agent. |
| `associated build is cancelled`, `… is hanging`, `… has been finished before starting on agent` | The candidate cannot be used in its state. |
| `… is personal and has a non empty patch` | Personal builds with local changes are never reused. |
| `build promotion has a VCS root which can checkout different source code even if no changes found` | A VCS root of the configuration cannot guarantee the same sources; such builds are never reused. |
| `changes are not yet collected …` | Checking for changes had not finished for one of the builds; see [Slow Checking for Changes with Git](git.md#slow-checking-for-changes-with-git) if it happens often. |
| `processed maximum number of possible replacement candidates` | The server stopped checking candidates for that dependency; there were many equivalent builds. Report it to the TeamCity team with the file. |

A reason not in the table is quoted as it is. Do not interpret it from the source code; when it is
unclear, include the file in the [evidence archive](evidence-archive.md#evidence-archive-for-jetbrains-support)
for JetBrains support.

## Comparing the settings of two builds

Use this when the log says `Settings digests are different`, or when there is no log and the user
asks why a new build started although an equal one already existed. Since **2026.3** the server
shows the settings a build was started with. Compare them for the new build and for the build the
user expected to be reused, the candidate.

1. **Fetch the frozen settings of both builds.** In the UI this is *View build settings* in the
   build's *Actions* menu. It needs *View build configuration settings* and *View build runtime
   data* in the project. On older servers the endpoint returns `404`.

   ```bash
   TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/debug/frozenSettings/id:<build id>' > settings-<build id>.txt
   ```

   The answer is plain text, in sections headed `==== <name> ====`:
   - `settings digest` — the same hash as in the `Settings digests are different` line;
   - `build settings` — the configuration settings in XML, as the build was started with them;
   - `VCS root with id <id>` — one per VCS root of the build;
   - `pipeline yaml` — for a pipeline. A pipeline's head build also has one set of sections per
     job, prefixed with `job <job id> (promotion id <id>)`.

   Secure values are replaced in the output. `<not finalized>` means the build's settings are not
   fixed yet; compare again later. `<unavailable>`
   means the build has no digest.

2. **Compare the digests.** Equal digests mean the settings are not the reason. Look at the other
   decisions in the optimization log instead. Different digests: `diff` the two files, and explain
   the lines that differ to the user. Typical differences are a changed build step or parameter, a
   template that was edited, and a VCS root setting.

3. **Compare the custom parameters too.** The frozen settings do not show the parameters the build
   got when it was started, but those count for the digest. They come from the *Run custom build*
   dialog, a REST request that started the build, a trigger with custom parameters, or a
   `reverse.dep.*` parameter set on a dependent build. When the digests differ and the files do
   not, or only partly explain it, fetch the custom parameters of both builds:

   ```bash
   TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
     '/app/rest/builds/id:<build id>?fields=id,customized,customization,properties($locator(inherited:false),property(name,value))'
   ```

   `properties` with `inherited:false` lists only the parameters set for this build at its start,
   including the ones that override an existing parameter. Compare the names and values with the
   candidate's. A parameter that exists in one build only, or with another value, explains the
   digest. Parameters named `teamcity.internal.*` do not count. `customization` adds what else was
   customized at the start; its `dependencies` shows the dependencies the user chose to run again
   instead of reusing them. Its `parameters` does not list overridden parameters; use `properties`
   for those.

   Secure parameters are left out of the answer, so a difference in a secure value cannot be seen.
   If nothing else differs, say that a secure parameter may be the difference, and that you could
   not check it.
