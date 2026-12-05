# Builds or Data Not Cleaned Up

A common question: why is this build still there, or why are its artifacts, build log or statistics
kept? The clean-up decides what to delete from the clean-up rules (a base rule and keep rules, set
per project and build configuration), from pins, and from the builds that depend on this one. Since
TeamCity **2023.11** the server can write down that decision for a chosen build, so there is no need
to reconstruct it from the rules by hand. See *Cleanup Diagnostics* on the
[TeamCity Data Clean-Up](https://www.jetbrains.com/help/teamcity/teamcity-data-clean-up.html) page of
the server's version (see [TeamCity documentation](documentation.md#teamcity-documentation)).

## First, check that the clean-up runs and finishes

A build that the rules would delete is still kept when the clean-up does not run, or stops before it
gets there.

- Read the schedule and the maximum duration:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api /app/rest/server/cleanup
  ```

- Download `teamcity-cleanup.log` with the
  [`archived` request](server-files.md#server-files-logs-and-the-data-directory), with `modified:` wide enough to cover
  several nights, from the node that runs the clean-up: the one with the `CAN_CLEANUP` responsibility,
  normally the main node (see [Which node writes which log](server-logs.md#which-node-writes-which-log)).
  Each run writes:
  - `Clean-up started...`;
  - `All rules have been processed, builds for clean-up are collected.` — the decisions are made;
  - `Clean-up finished, took <time>`.

  `Clean-up finished (interrupted), took <time>` and `Cleanup was interrupted. User: <user>, reason:
  <reason>` mean the run stopped early, by hand or at the maximum duration. The rest is deleted by a
  later run. Seen every night, the clean-up never catches up. A `Clean-up started...` with no
  `Clean-up finished` after it means the run failed or the server restarted; look for the errors in
  between (see [Searching Logs](searching-logs.md#searching-for-recent-errors)).

- Read the build itself:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/builds/id:<build id>?fields=id,number,status,finishDate,branchName,personal,pinned,pinInfo(user(username),timestamp),tags(tag(name)),buildType(id,projectId)'
  ```

  A pinned build is never deleted. Its `pinInfo` shows who pinned it and when.

## The cleanup diagnostics report (2023.11 and later)

Tag the build with `diagnostics:cleanup`. The next clean-up then writes a report on that build. The
report is written at the step where the clean-up decides what to delete, before it deletes anything.
It shows:

- the server version and the clean-up start time;
- the base rule and keep rules that apply to the build, and whether each one matched it;
- which parts of the build (history, artifacts, logs, statistics) the clean-up must keep, and the
  rule or reason behind each;
- the builds that depend on this one and keep it.

Read the report. Do not reconstruct the decision from the rules yourself.

1. **Tag the build.** This is a change to the build, so the user makes it. Ask the user to add the tag
   in the UI (the build's *Actions* menu, *Edit tags*), or give them this command to run, without
   `TEAMCITY_RO`:

   ```bash
   TEAMCITY_URL=<server-url> teamcity run tag <build id> diagnostics:cleanup
   ```

   Tag the few builds in question, not whole configurations. The clean-up collects a report for
   every tagged build.

2. **Wait for the clean-up.** It runs on its schedule, by default every night. An administrator can
   also start a run with *Start clean-up now* on the *Clean-up Settings* page. The user decides; a run
   in working hours can slow the server. When the tag disappears from the build, the report is
   written: by default the server removes the tag once the report is done. Each report covers one
   run. For another run, the user tags the build again.

3. **Read the report.** It is a hidden artifact in `.teamcity/cleanup/`, named
   `diagnosticsReport_<yyyyMMddHHmmss>.txt` after the clean-up start time:

   ```bash
   TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
     '/app/rest/builds/id:<build id>/artifacts/children/.teamcity/cleanup?locator=hidden:true&fields=file(name,size,modificationTime)'
   TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
     '/app/rest/builds/id:<build id>/artifacts/files/.teamcity/cleanup/diagnosticsReport_<timestamp>.txt'
   ```

   By default the server also writes each report to `teamcity-cleanup.log`, at `INFO`. A report
   starts with `Diagnostics report. Build id: <id>.` and continues over several lines until the next
   log line. The log is where to look when the report could not be saved as an artifact. In that case
   the log also shows `Failed to save diagnostics report for build with id <id> to build artifacts.`
   or `Diagnostics reports for the following build ids were not saved: [...]`. Extract one report:

   ```bash
   awk -v id='<build id>' '
     /^\[[0-9][0-9][0-9][0-9]-/ { p = index($0, "Diagnostics report. Build id: " id ".") > 0 }
     p' teamcity-cleanup.log*
   ```

If the tag stays on the build after a run finished, check what that run logged first: an interrupted
run, or an error while saving the reports. If neither explains it, the reports may be turned off, or
the tag renamed, through internal properties whose names start with `teamcity.cleanup.diagnostics`
or `teamcity.internal.cleanup`. Look for them among the
[internal properties the server started with](startup-configuration.md#internal-properties).
Do not change them; that goes through the TeamCity team (see the ground rules in
[SKILL.md](../SKILL.md)).

## Reading the report

Explain the report to the user in their words: which rule keeps which part, or which dependent
build keeps it. Then name what would let the data go:

- a keep rule broader than intended;
- a pin;
- a dependent build that is kept itself, for example a release build that keeps its snapshot
  dependencies and artifact dependencies;
- a base rule set on a parent project or a template.

Changing a rule is the user's call: it decides what data is deleted for good. Before any change, the
user should check how the clean-up rules work in the documentation of the server's version.

On servers older than 2023.11 there is no report. Ask the user to compare the rules on the project's
*Clean-up Rules* page with the build, using the same documentation page, and to look for a
dependent build that is kept.
