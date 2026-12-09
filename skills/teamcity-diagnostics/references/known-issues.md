# Known Issues in the TeamCity Tracker

Before concluding that a problem is new, check whether JetBrains already knows it — and whether
it is fixed in a newer version. TeamCity's public tracker is the `TW` project at
<https://youtrack.jetbrains.com/issues/TW>; give the user that link too, so they can browse it
themselves.

## When the user brings a specific error

An error message, a log line or an exception the user pasted, or one you found yourself, is
often already known to JetBrains. Search for it every time, whatever the server's version, in this
order:

1. **Find it in the logs.** Get the full message and stack trace, the first time it appears, how
   often it repeats and on which nodes (see
   [Searching the server logs](searching-logs.md#searching-for-recent-errors)). A pasted message is
   often shortened, and the root cause is usually further down the stack trace.
2. **Search the tracker and the knowledge base** for the error text: the tracker as described
   below, and the [knowledge base](knowledge-base.md#the-teamcity-knowledge-base). First leave out
   anything specific to this server: ids, names, URLs, paths and numbers. Put the rest in quotes,
   and try a couple of phrasings. Search by the exception class and the root cause too.
3. **Match the results to the evidence.** For a tracker issue, compare its `Fix versions` with the
   server's version (see [Reading the result](#reading-the-result)). For an article, compare its
   conditions and version with what the logs show. Say which parts match; a similar title alone
   does not make it the cause.
4. **Report.** Give the matching issues and articles with their links, and what follows from them:
   a version to upgrade to that has the fix, a workaround to confirm with the TeamCity team, or a
   configuration change. If nothing public matches, say so and go on with the diagnostics (see
   [When nothing matches](#when-nothing-matches)).

## Querying it with the YouTrack CLI

Use the official YouTrack CLI (`youtrack`). Check whether it is installed with
`youtrack --version`; if not, ask the user to install it and wait until they confirm:

| Platform | Command |
|---|---|
| macOS | `brew install jetbrains/utils/youtrack` |
| Linux, macOS | `curl -fsSL https://jb.gg/youtrack-cli/install \| bash` |
| Windows | `winget install JetBrains.YouTrackCLI` |
| Other options | [YouTrack CLI on GitHub](https://github.com/JetBrains/youtrack-cli) |

It needs a sign-in. Ask the user to run `youtrack auth login https://youtrack.jetbrains.com`
themselves; it opens the browser to sign in with a JetBrains Account. A YouTrack token grants
full access to the user's account, so:

- Prefix every call with `YOUTRACK_RO=1`. The CLI then blocks every write.
- Never create, update or comment on issues, and never vote or star. If the problem looks new,
  draft a report for the user to submit themselves (see below).

```bash
YOUTRACK_RO=1 youtrack issue list --json \
  --query 'project: TW Type: {Performance Problem} MavenArtifactChangeDetectorImpl' \
  --fields 'idReadable,summary,State,Fix versions'
YOUTRACK_RO=1 youtrack issue view TW-37977
```

If the user does not want to sign in, public issues can be read without it through the REST API:

```bash
curl -sS -G 'https://youtrack.jetbrains.com/api/issues' \
  --data-urlencode 'query=project: TW Type: {Performance Problem} MavenArtifactChangeDetectorImpl' \
  --data-urlencode 'fields=idReadable,summary,resolved,customFields(name,value(name))' \
  --data-urlencode '$top=20'
```

**Queries go to a public JetBrains service.** Put only generic technical terms in them: class and
method names, error messages, setting names. Never the user's server names, URLs, project or
build configuration names, user names, paths or log lines with such data.

## What to search for

- `Type: {Performance Problem}` selects performance reports: slowness, high CPU or memory, hangs.
  Use `Type: Bug` for errors and wrong behavior. Without a type filter, all of them.
- `tag: Regression` selects confirmed regressions; use it when the problem started after an
  upgrade (see [Possible Regressions After an Upgrade](upgrades.md#possible-regressions-after-an-upgrade)).
- Search by the most specific thing you have:
  - the class and method of the frame that dominates the thread dumps, such as
    `MavenArtifactChangeDetectorImpl.checkForChanges`, or the class name alone;
  - the class that grows in the class histogram;
  - the exact text of an error or warning, in quotes, without IDs, names or numbers specific to this
    server;
  - the name of a third-party plugin's class — plugin bugs are sometimes reported against TW too.
- Narrow it down with `#Unresolved` or `#Resolved`, `State: Fixed`, and dates such as
  `updated: 2025-01 .. Today`.
- Try a few phrasings. Reports are written by different people, and the first query rarely finds
  everything.

## Fixes released after the server's version

When the server has a problem and does not run the latest release, check whether the problem is
already fixed in a newer one.

**1. Find the newer releases.** JetBrains publishes every release line with its latest bug-fix
build at <https://www.jetbrains.com/teamcity/update.xml>; it is public and needs no sign-in:

```bash
curl -fsSL https://www.jetbrains.com/teamcity/update.xml -o teamcity-update.xml
grep -o '<channel name="[^"]*"\|<build version="[^"]*" number="[^"]*"' teamcity-update.xml
```

- Each `<channel name="2026.1 Release" id="2026.1">` is a release line; its `<build version="2026.1.6"
  number="223074">` is the latest bug-fix release of that line, and its `releaseNotes` link lists
  what that release fixes.
- Compare with `version` and `buildNumber` from `/app/rest/server`. A higher `number` in the
  server's line means a newer bug-fix release of the same line; a later channel is a newer major
  release.
- The `security-updates` channel lists security patches. Check them on every server, with or
  without a problem: see [Security patches](security.md#security-patches).

**2. List the fixes in the newer bug-fix releases of the server's line.** Released versions are
named `<version> (<build number>)` in the tracker, such as `2026.1.6 (223074)`; unreleased ones
have no build number yet, such as `2026.1.7`. `Fix versions: <line>.*` returns the fixes of every
bug-fix release of a line:

```bash
YOUTRACK_RO=1 youtrack issue list --json \
  --query 'project: TW State: Fixed Fix versions: 2026.1.*' \
  --fields 'idReadable,summary,Type,Fix versions'
```

Keep the issues whose `Fix versions` value in the server's line has a build number higher than the
server's `buildNumber`. They are usually a few dozen at most, so read every summary against the
symptom, not only those that match a search term. To narrow, add the search terms from above
(`... Fix versions: 2026.1.* MavenArtifactChangeDetectorImpl`) or name the releases exactly, in
braces: `Fix versions: {2026.1.5 (222949)}, {2026.1.6 (223074)}`. The anonymous REST API takes the
same queries.

**3. Search the newer release lines.** A major release fixes hundreds of issues, so search those
with the terms from [What to search for](#what-to-search-for) and `Fix versions: 2026.2*` (the
major release and its bug-fix releases), one newer line at a time.

**4. Suggest the upgrade only for a real match.** An issue matches when it describes the same
symptom and the evidence agrees: the same frames in the thread dumps, the same error message, the
same area of the server. A summary that only sounds similar is a lead: read the issue and compare
it with what the diagnostics showed. When it matches:

- recommend upgrading to the **latest bug-fix release** that contains the fix, from
  `update.xml` — preferably in the server's own line, which keeps the data format and is easy to go
  back from (see [Going back](upgrades.md#going-back));
- give the issue link and the release notes link;
- say what the match rests on, and that the upgrade fixes the problem only if the issue is the
  cause;
- if the fix is only in an unreleased version (no build number), say it is not available yet, and
  look in the issue for a workaround.

## Reading the result

- `State: Fixed` with a `Fix versions` value: the version that contains the fix. Compare it with the
  server's `version` from `/app/rest/server`. If the server is older, upgrading to that version or
  later is the fix — say so and give the issue link.
- `Fix versions` lists one version per release line the fix went into, such as `2026.1.3` and
  `2026.2`. A bug-fix update of the user's current line can be enough; there is no need to jump to
  the newest major version.
- `Fixed` with `Fix versions` = `Not applicable` is fixed outside the TeamCity release, usually in a
  plugin released on its own; look in the issue for which plugin version.
- `Duplicate`: follow the link to the original issue and read that one instead.
- Unresolved: the problem is known but not fixed. Look in the issue and its comments for a
  workaround, often an internal property or a setting. Point the user at the issue and suggest
  they vote for it. If the workaround is an internal property, do not recommend setting it: say
  that the issue describes one, and that the user should confirm with the TeamCity team that it
  applies to their server and version (see [Ground Rules](../SKILL.md#ground-rules)).
- Not every report is public. Finding nothing means only that no public report matched your query,
  not that the problem is unknown.

## When nothing matches

Search the [knowledge base](knowledge-base.md#the-teamcity-knowledge-base) too, if you have not yet:
support articles cover many problems that are not bugs and so are not in the tracker.

Write a short draft of a `Performance Problem` or `Bug` report for the user: TeamCity version,
what happens, how often and since when, and what the diagnostics showed. Keep it free of
anything identifying their installation, and list the files they could attach (thread dumps, a
class histogram, logs) after checking them for secrets. Let them decide whether and how to submit
it, and how to send the files (see below). Offer to put the files and the diagnosis into one
[evidence archive](evidence-archive.md#evidence-archive-for-jetbrains-support).

## Sending diagnostic files to JetBrains

Thread dumps, logs and class histograms are what JetBrains asks for, and they are often large.
Preparing and sending them is the user's job: never upload, attach or e-mail anything yourself.
What to collect, and how to pack it into one zip with the conclusions, is in
[Evidence Archive](evidence-archive.md#evidence-archive-for-jetbrains-support).
Help the user with this, following *Reporting issues* in the
[documentation of the version](documentation.md#teamcity-documentation) (`reporting-issues.html`):

- **Check the files for secrets first.** Logs and thread dumps can contain repository URLs, user
  names, IP addresses and parameter values; a memory dump contains everything in the server's
  memory, passwords and tokens included. Point out what you saw, and let the user decide what to
  send.
- **Pack them.** Archive the files before sending, and put more than three files into one archive.
- **Choose the channel by size:**

  | Size | Where |
  |---|---|
  | up to 10 MB | attached to the tracker issue — limit the attachment's visibility to the `teamcity-developers` group, because attachments are not private by default |
  | up to 20 MB | the online support request form |
  | up to 2 MB | e-mail to `teamcity-support@jetbrains.com` |
  | larger | upload to <https://uploads.jetbrains.com/>, then give the exact file name in the issue or the support request |

- **If an upload of a large archive fails,** split it into parts and upload them separately, for
  example `split -b 1000m teamcity-logs.zip teamcity-logs.zip.part-`, and give all the part names.
- Mention the TeamCity version and the environment with the files.

