# Possible Regressions After an Upgrade

When a problem started "recently", find out first whether TeamCity was upgraded around that time.
An upgrade changes a lot at once: TeamCity itself, its bundled tools, defaults, and the
compatibility of third-party plugins.

## Was there an upgrade, and when

`teamcity-startup.log` records every server start, and its rotated files reach back over many
starts. Download it with the `archived` request and `pattern:teamcity-startup.log*` (no `modified:`
filter, so the old rotated files come too), then list the starts:

```bash
grep -h -E 'Starting TeamCity server|TeamCity version: ' teamcity-startup.log.3 teamcity-startup.log.2 \
  teamcity-startup.log.1 teamcity-startup.log 2>/dev/null
```

- Each start writes `Starting TeamCity server`, followed by
  `TeamCity version: <version> (build <n>), data format version <n>`. Read the files from the oldest
  (`.3`) to the newest. A start whose version differs from the one before is an upgrade (or a
  downgrade), and its timestamp says when.
- The start that converted the data also writes `Configuration version: <old>, Software version:
  <new>` and a run of `Start applying converter ...` lines.
- Note whether the **data format version** changed. Bug-fix releases of one line usually keep it;
  major releases change it.
- Compare the upgrade time with when the problem started, and the `Found <n> non bundled plugins`
  lines before and after it: an upgrade often leaves a [third-party plugin](plugins.md#third-party-plugins)
  incompatible.
- The current version is in `/app/rest/server`; the startup log is the only place that shows the
  previous one.

## What changed between the two versions

Read the **upgrade notes** of the current major version:
`https://www.jetbrains.com/help/teamcity/<major>/upgrade-notes.html` (see
[TeamCity documentation](documentation.md#teamcity-documentation)). The page has one section per step, titled
`Changes from <old> to <new>`, newest first, and covers every earlier step as well. Read every
section between the version before the upgrade and the current one, bug-fix steps included —
changes accumulate. Bug-fix steps released after this major version's documentation was last
updated may be missing; for those, and for what a further upgrade would bring, read the latest
version of the page, `https://www.jetbrains.com/help/teamcity/upgrade-notes.html`. In each section,
look for:

- breaking changes, changed defaults and removed features that match the symptom;
- bundled tools updates: Tomcat, Java, JDBC drivers, Git and others;
- Java requirements;
- plugin compatibility: third-party plugins that need an update for this version;
- the **Known Issues** subsection: regressions already known for that version, each linked to its
  TW issue, often with a workaround. A workaround that is an internal property still needs the
  TeamCity team's confirmation before the user applies it.

The page is long; search it for the version numbers instead of reading it top to bottom.

Then check the **known issues** page of the current major version,
`https://www.jetbrains.com/help/teamcity/<major>/known-issues.html`. It is organized by topic —
operating systems, tools, VCSs, Docker — not by version, so look up the area of the problem.

## Known regressions in the tracker

TW issues confirmed as regressions carry a public `Regression` tag. Combine it with the search terms
from [Known Issues in the TeamCity Tracker](known-issues.md#known-issues-in-the-teamcity-tracker):

```bash
YOUTRACK_RO=1 youtrack issue list --json \
  --query 'project: TW tag: Regression <search terms>' \
  --fields 'idReadable,summary,State,Fix versions'
```

The tag is visible only to signed-in users; the anonymous REST API rejects the query.

- A regression fixed in a later bug-fix release of the same line: upgrading to that release is the
  fix.
- Unfixed: look for a workaround in the issue, and point the user at it.

## Going back

When the user asks about a downgrade, the answer depends on which part of the version changes.
TeamCity versions have three parts: `<year>.<release>.<bug-fix>`, such as `2026.2.3`.

- **Only the third part changes** — for example from `2026.2.3` back to `2026.2.1`. Bug-fix releases
  of one line share the data format, so the server can be switched back to the earlier build of the
  same line without restoring anything. This is a reasonable option when a regression appeared in a
  bug-fix update and no workaround exists; point the user to the upgrade documentation of that
  major version for the steps.
- **The first or second part changes** — for example from `2026.2.1` back to `2026.1.4`, or from
  `2026.1` to `2025.11`. The upgrade converted the data, so the only way back is restoring a backup
  taken before the upgrade. Everything done since — builds, history, settings changes — can be
  lost, fully or in part. **Do not suggest this.** If the user asks, explain what it involves and
  what can be lost, and tell them to consult the TeamCity team (JetBrains support) before doing it.
  Prefer a workaround or a bug-fix release.

The `data format version` in the [startup log](#was-there-an-upgrade-and-when) confirms it: if it
is the same in both versions, the data was not converted. If they differ, treat it as the second
case even when only the third part of the version changed, and consult the TeamCity team.
