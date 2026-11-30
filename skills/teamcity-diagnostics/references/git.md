# Slow Checking for Changes with Git

When changes are detected late or checking for changes is slow, and the VCS roots are Git, check
whether the server's own Git garbage collection works. The server keeps a clone of every Git
repository in `<data directory>/system/caches/git` and packs them once a night. When that fails, the
clones accumulate pack files and loose objects, every fetch gets slower, and the problem grows
slowly over weeks — easy to miss because nothing breaks at once.

The garbage collection logs to `teamcity-cleanup.log`. Download it with the
[`archived` request](server-files.md#server-files-logs-and-the-data-directory), widening `modified:` to a few days
so several nightly runs are included, and look at each run:

- `Git garbage collection started` ... `Git garbage collection finished, it took <time>` — one run.
  It starts at 2 AM server time by default.
- `[<repository dir>] run git gc in dedicated dir [...]`, followed by `"<git repack command>"
  finished in <time>` and `'git pack-refs --all' finished in <time>` — one repository done. Compare
  the times between nights: a repository whose repack takes longer and longer is a candidate.
  Depending on the version and settings, the lines can instead read `Start garbage collection in
  <dir>` ... `Garbage collection finished in <dir>, duration: <time>`, or `Start 'git --git-dir=<dir>
  gc'` ... `Finish ..., duration: <ms>ms`.
- `Error while running garbage collection in <repository>` — the run failed for that repository. A
  common cause with large repositories is that `git repack` produces no output for 30 minutes and is
  stopped; it then never completes, and the repository is never packed.
- `Git garbage collection quota exceeded, skip <n> repositories` — the whole run is limited to 300
  minutes by default; the repositories left over are not packed that night. Seen every night, the
  same repositories may never be packed.
- `not enough disk space to run git gc` — the repack needs free space next to the clone.
- `Cannot find native git, skip running git gc` — the server has no Git executable it can use, so no
  repository is packed. Ask the user to install Git on the server.
- `Found several copies of repositories directories left after the failed GC attempts` — earlier runs
  were interrupted.

The [health items](rest-api.md#health-and-load) also report failures, as the *Git garbage collection error*
category.

To see which repository a `git-<hash>.git` directory holds, read the `map` file in the same folder
— it lists each repository URL with its directory:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server/files/dataDirectory/files/system/caches/git/map' --raw
```

This works when the caches are in their default place; if they were [moved](#where-the-git-clones-live),
ask the user for the file.

Report the repositories that fail or are skipped, with their URLs and how long their repack takes.
The time limits are internal properties; do not suggest changing them — ask the user to take the
findings to the TeamCity team (see [Ground Rules](../SKILL.md#ground-rules)). For large repositories, check the
[tracker](known-issues.md#known-issues-in-the-teamcity-tracker) for known issues about Git garbage collection.

## Native Git

The server can run Git operations either with the Git executable installed on the server ("native
Git") or with a built-in Java implementation (JGit). Native Git is much faster on large repositories
and is the recommended mode; check that the server uses it.

- **Health items** (`/app/rest/health?locator=global:true,minSeverity:WARN`):
  - *Switch to native git* — native Git is off;
  - *Git executable not found* — the server has no Git executable it can run;
  - *Disabled running native commands on TeamCity server-side* — native Git is on, but the
    installed Git cannot be used (usually too old), so the server falls back to JGit.
- **The setting** is on *Administration → Diagnostics → Git*
  (`<server-url>/admin/admin.html?item=diagnostics&tab=gitStatus`), which also tests the
  connections of the Git VCS roots with native Git. Ask the user to look there; switching it is the
  user's decision.
- **Internal properties** override that setting: `teamcity.git.nativeOperationsEnabled`, for all
  repositories, or `teamcity.git.nativeOperationsEnabled.<part of a repository URL>`, for matching
  repositories. Look for them in the `Server internal properties` line of the
  [startup log](startup-configuration.md#internal-properties). A `false` value turns native Git off for those repositories
  even when the setting is on; report it, and per the [Ground Rules](../SKILL.md#ground-rules) let the user take
  any change to the TeamCity team.
- `teamcity.server.git.executable.path` points the server to a Git executable other than the `git`
  on its path.
- **In thread dumps**, native Git operations show as threads named `Running child process: git ...`;
  JGit operations show `org.eclipse.jgit` frames inside the fetch and collect-changes threads, and
  JGit writes to `teamcity-git.log`.

If the server uses JGit, recommend switching to native Git, with a supported Git version installed
on every node.

## Where the Git clones live

Every Git operation on the server — fetching, collecting changes, the nightly repack — works on the
clones in the caches directory, `<data directory>/system/caches`. On network storage (NFS, SMB, a
cloud file share) these operations are much slower than on a local disk. The TeamCity system
requirements recommend local storage for this directory: see *Disk* and *Configuring TeamCity
Server for Performance* in `https://www.jetbrains.com/help/teamcity/<major>/system-requirements.html`
(see [TeamCity documentation](documentation.md#teamcity-documentation)).

Find where the caches are:

- If the [startup log](startup-configuration.md#server-configuration-from-the-startup-log) has
  `The TeamCity server caches directory is set to the path: <path>`, the caches were moved there (the
  `-Dteamcity.caches.path` option in the `JVM parameters` line).
- Otherwise they are in `system/caches` of the data directory — on a secondary node, of its
  node-specific data directory (`Node specific data directory location: <dir>` in its startup log).
  The data directory itself is `teamcity.data.path` in `/app/rest/debug/jvm/systemProperties`.
- In a multi-node setup the data directory is on shared network storage, so the caches are on it as
  well unless they were moved.

TeamCity cannot tell what kind of storage a path is on. Ask the user to check it on every node, for
example with `df -h <path>` or `mount` on Linux, or whether it is a mapped or UNC network drive on
Windows.

Evidence that Git is slow on the server side:

- the Git timers in [Server Metrics](server-metrics.md#server-metrics): `vcs_git_fetch_duration_milliseconds`
  (per `repoUrl` and `fetchType`), `vcs_git_collectChanges_duration_milliseconds` and
  `vcs_git_currentState_duration_milliseconds` — `_sum` / `_count` gives the average time per
  operation;
- threads named `Running child process: git ...` that stay in the same command across
  [thread dumps](thread-dumps.md#what-a-thread-is-working-on-its-name);
- repacks that take long in `teamcity-cleanup.log`.

If the caches are on network storage, recommend moving them to a local drive, as the documentation
advises, and let the user plan the move with the documentation or the TeamCity team. Recommend
**copying the existing caches** to the new location as part of the move, not starting with an empty
directory: without the clones, the server has to clone every repository again from scratch, and
with large Git repositories that takes long — new builds that need those repositories wait until it
is done. Copy while the server (or the node) is stopped, so the copy is consistent.
