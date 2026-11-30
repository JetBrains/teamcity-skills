# Thread dumps saved by the server

The server saves thread dumps by itself when it detects trouble, so dumps from the time of an
incident often exist even if nobody took one. Look for them before taking new ones.

- They are in `logs/threadDumps-<yyyy-MM-dd>/`, one folder per day, as
  `<yyyy-MM-dd>_<HH.mm.ss>-<reason>.txt`. The time is the server's local time.
- The reason in the file name tells why the dump was taken, for example `longRequest-<n>` (a slow
  web request), `dbPoolExhausted`, `dbLockWaitTimeout`, `buildMessagesQueueFull`,
  `xmlRpcPoolQueueTimeout` and `xmlRpcPoolQueueOverflown` (the node does not keep up with requests
  from agents, see the [async XML-RPC pool](server-metrics.md#what-to-look-at)), `shutdown`,
  `manual` (taken from the Diagnostics page), `<suffix>-<n>` (a [thread dump series](thread-dumps.md#thread-dump-series)
  someone started with that suffix), or `periodic-<name>-<n>` (a series an administrator configured). The same folder holds [class histograms](memory.md#class-histogram).
- By default the server keeps up to 300 dump files in all these folders together, and none older
  than 30 days. Administrators can raise the limit, and periodic dumps can then fill thousands of
  files a day — `periodic-auto-<n>` every 10 seconds is 8,640 a day. To find the limits in force:
  - Take the **latest** `Deleted <n> old thread dumps ... Settings: max files to keep: <n>, max age
    to keep: <hours> hours` line in `teamcity-cleanup.log`, by its timestamp. The same `Settings:`
    line is also written for `request traces`, which have their own limits, and old lines can stay
    in a log that rarely rotates, so grepping for `max files to keep` alone can return a value from
    years ago:

    ```bash
    grep -h -E 'Deleted [0-9]+ old thread dumps .*Settings:' teamcity-cleanup.log* | sort | tail -1
    ```

  - The line is written only when the cleanup deletes something, so even the latest one can be old.
    Check its date, and look for `teamcity.diagnostics.threadDumpsCleaner.maxFilesToKeep` and
    `teamcity.diagnostics.threadDumpsCleaner.maxDaysToKeep` in the `Server internal properties` line
    of the [startup log](startup-configuration.md#internal-properties): when set, they are the limits.
- **List before downloading, always.** Count the dumps of a day and see their reasons:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/server/files/logs/children/threadDumps-2026-11-29?fields=count,file(fullName,size)' > dumps-listing.json
  ```

- Then download only the incident window, with one `archived` request — for example every dump from
  midnight to 1 AM: `pattern:threadDumps-2026-11-29/2026-11-29_00*` (see
  [Server files](server-files.md#server-files-logs-and-the-data-directory)). With periodic dumps, narrow it
  further — to a few minutes, or to the dumps with a particular reason such as
  `pattern:threadDumps-2026-11-29/*-longRequest-*` — and sample a periodic series instead of taking
  all of it. The seconds in the file name allow that: with a dump every 10 seconds,
  `pattern:threadDumps-2026-11-29/2026-11-29_14.*.0?-*` takes about one dump per minute of the hour
  from 14:00 (the dumps whose seconds are `00` to `09`). List with the same pattern first.
- **To look back over days,** take one dump per hour from every retained day:
  `pattern:threadDumps-*/*_*.00.0?-periodic-*` (minute `00`, seconds `00` to `09`). A few dozen dumps
  then show whether a busy thread or a stuck task is new today or has been there for a week.

## Periodic thread dumps set up through internal properties

The server can take a series of dumps on its own, at a fixed interval, set through three internal
properties. This is the documented way to collect dumps when the UI and the REST API cannot help —
above all **while the server starts**: it begins before the database and the server components are
loaded, so it captures a slow startup from the beginning. (A [thread dump series](thread-dumps.md#thread-dump-series)
started from the UI or the REST API needs a running server.) See *Reporting issues* in the
[documentation of the version](documentation.md#teamcity-documentation) (`reporting-issues.html`).

```properties
teamcity.diagnostics.periodicThreadDumps.name=startup
teamcity.diagnostics.periodicThreadDumps.count=180
teamcity.diagnostics.periodicThreadDumps.period.ms=10000
```

- `name` is the suffix of the files: `threadDumps-<date>/<date>_<time>-periodic-<name>-<n>.txt`.
- `count` is how many dumps the series takes (10 when not set); `period.ms` is the interval, and
  nothing is taken without it. Choose them to cover the whole window: a startup of 30 minutes with a
  dump every 10 seconds needs about 180.
- For a slow startup, the user adds them to `<data directory>/config/internal.properties` before
  restarting the server. They can also go into `TEAMCITY_SERVER_OPTS` as `-D` options, which apply
  from the first second.
- On a running server, the server picks up a change of `internal.properties` without a restart, and
  a **new `name`** starts a new series — a way to capture a problem that is happening now.
- The series also starts again at every server start while the properties are set. Remind the user
  to remove them once the dumps are collected; a large `count` left in place takes dumps
  indefinitely and pushes older dumps out (see the retention above).

Suggesting these three properties for collecting dumps is fine; they are documented for that
purpose. Any other internal property still goes through the TeamCity team (see
[Ground Rules](../SKILL.md#ground-rules)).

While the server starts, its REST API is not available, so these dumps cannot be downloaded
through the CLI until the server is up. Ask the user for the files from the server's `logs` folder,
or download them once the server has started. Read them with
[Working with many dumps](thread-dumps.md#working-with-many-dumps), and line them up with the
`Current stage: ...` lines of `teamcity-startup.log`, which show which startup stage was running.
