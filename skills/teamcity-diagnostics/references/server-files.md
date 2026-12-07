# Server files: logs and the data directory

The server exposes its logs directory and its data directory through the same file API.
Replace `<area>` with `logs` (Sysadmin) or `dataDirectory` (View server settings).

| Request | What it does |
|---|---|
| `GET /app/rest/server/files/<area>` | Lists the top level of the area. |
| `GET /app/rest/server/files/<area>/children/<path>` | Lists a subdirectory. |
| `GET /app/rest/server/files/<area>/metadata/<path>` | Size and modification time of one file. |
| `GET /app/rest/server/files/<area>/files/<path>` | Downloads one file. Not for log files: see below. |
| `GET /app/rest/server/files/<area>/archived?name=<name>.zip&locator=<locator>` | Downloads all matching files as one zip. |

**To search the logs, always download them with one of the two `archived` requests below, unpack
the zip locally and search the unpacked files.** Do not download log files one by one through
`files/<path>`, and do not read their tails through a `Range` header: both miss rotated files and
the thread dumps, and both cost one request per file. Download once per node and search the
unpacked copy as often as needed; download again only when the time window or the file set changes.

- **Never walk the whole logs folder.** A server where an administrator configured periodic
  thread dumps keeps thousands of dumps a day in `threadDumps-<date>/` folders — a dump every
  10 seconds is 8,640 dumps a day, gigabytes per node, and the folders go back days or weeks.
  Any request whose `pattern:` can match a folder name makes the server walk into every one of
  those folders: `recursive:true` without a pattern, `pattern:*`, `pattern:**`, and also
  `pattern:(-:threadDumps-*/**,**)`, because the final `**` walks the folders the exclusion was
  meant to skip. On a server with about 3,700 dumps a day such a request took 41 seconds even when
  it only counted the files, and a full recursive listing took almost two minutes; the slow
  requests also set off the server's own [long-request thread dumps](saved-thread-dumps.md#thread-dumps-saved-by-the-server),
  which then look like a server problem. Stopping the CLI does not stop the request on the server.
  Patterns that match only file names, or that start inside one folder, take under a second:

  | Fast | Slow: walks every dump folder |
  |---|---|
  | no locator, or a locator without `recursive:true` | `recursive:true` without `pattern:` |
  | `pattern:(*.log*,catalina.out*)`, `pattern:teamcity-server.log*` | `pattern:*`, `pattern:**` |
  | `pattern:threadDumps-2026-11-29/2026-11-29_14*` | `pattern:(-:threadDumps-*/**,**)`, `pattern:threadDumps-*/**` |
  | `/children/threadDumps-2026-11-29` | |

- **List before you download, one level at a time.** First the top level of the logs folder: every
  log file with its size and time, and each dump folder as one entry:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/server/files/logs?fields=count,file(name,size,modificationTime)' \
    > logs-listing.json
  ```

  Then count the dumps of the days you need, one folder per request, before downloading any of
  them:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/server/files/logs/children/threadDumps-2026-11-29?fields=count'
  ```

  In listings of dumps, read `fullName`, the path inside the area: `name` is the bare file name and
  drops the folder, so dumps from different days look alike.

  Check the count and the sizes. Files larger than the `size:` limit below are left out of the
  download; note them, so a missing file is not mistaken for "no such log".

- **Start small: the main logs and the newest dumps.** Downloading all recent logs of a large
  server can take a long time. For a basic health check, and as the first step of any
  investigation, fetch only what answers most questions, and more only when a lead needs it:

  ```bash
  # teamcity-server.log and teamcity-diagnostics.log, with their rotated files, changed in the last day
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/server/files/logs/archived?name=teamcity_server_logs_main_%25timestamp%25.zip&locator=modified:-1d,size:100mb,pattern:(teamcity-server.log*,teamcity-diagnostics.log*)' \
    --raw > teamcity_server_logs_main.zip
  # the thread dumps saved in the last 15 minutes, from today's folder (the date in the server's time zone)
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/server/files/logs/archived?name=teamcity_server_dumps_newest_%25timestamp%25.zip&locator=modified:-15m,pattern:threadDumps-2026-11-29/*' \
    --raw > teamcity_server_dumps_newest.zip
  ```

  - Name the dump folder of the day; never `threadDumps-*/**`, which walks every day's folder (see
    [Never walk the whole logs folder](#server-files-logs-and-the-data-directory)). Just after
    midnight, add yesterday's folder as a second pattern.
  - Check the dump count first, by listing with the same locator. With periodic dumps 15 minutes
    can mean about 90 files: narrow it to `modified:-5m`, or take a sample (see
    [Thread dumps saved by the server](saved-thread-dumps.md#thread-dumps-saved-by-the-server)).
  - If no dump was saved recently, the newest `threadDumps-*` entries in the listing are the last
    ones the server took. When the server is slow right now, take a fresh dump with
    `/app/rest/debug/threadDump` instead (see [Debug endpoints](rest-api.md#debug-endpoints-sysadmin)).
  - `teamcity-server.log` and `teamcity-diagnostics.log` point to the area involved. Then fetch the
    logs of that area — `teamcity-vcs.log`, `teamcity-triggers.log`, `teamcity-cleanup.log` and so
    on, see [Which log to read](server-logs.md#which-log-to-read) — with a `pattern:` for them, or
    all recent logs as below.

- **Download all recent logs, without the dumps, when a lead needs them** — the cause is still
  unclear, or several areas are involved. One request returns every log file changed in the last
  day as a single zip. The pattern matches only files at the top of the logs folder, so thread
  dumps, memory dumps and traces stay out, and the server does not walk their folders:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/server/files/logs/archived?name=teamcity_server_logs_recent_%25timestamp%25.zip&locator=modified:-1d,size:100mb,pattern:(*.log*,catalina.out*)' \
    --raw > teamcity_server_logs_recent.zip
  ```

  - `modified:-1d` keeps files changed in the last day. Widen it to the incident: `-6h`, `-3d`,
    `-1w`; units combine, as in `-2h30m`.
  - `size:100mb` skips any single file larger than 100 MB, such as a heap dump or an oversized
    log. It limits each file, not the zip.
  - `*.log*` takes every log file and its rotated copies, `gc.log` and `java_error_*.log` (JVM
    crash reports) included; `catalina.out*` is the only standard log without `.log` in its name.
    A file under another name, from a plugin or a custom logging configuration, needs its own
    pattern; the [top-level listing](#server-files-logs-and-the-data-directory) shows if there is
    one.
  - `%25timestamp%25` is `%timestamp%` URL-encoded; the server replaces it with the current time,
    so the file name says when the logs were taken.
  - Download thread dumps separately, for the incident window only, after listing them — see
    [Thread dumps saved by the server](saved-thread-dumps.md#thread-dumps-saved-by-the-server).
- **When the recent logs are not enough** — an older incident, or only some files — use the same
  `archived` request with a `pattern:` filter. It walks the area recursively
  and zips every file that matches the locator, for example the thread dumps of one hour:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
    '/app/rest/server/files/logs/archived?name=threadDumps.zip&locator=pattern:threadDumps-2026-11-29/2026-11-29_00*' \
    --raw > threadDumps.zip
  ```

  - `pattern:` takes Ant-style patterns relative to the area root (`*`, `**`). Several patterns go
    in parentheses, separated by commas; a pattern cannot contain a comma.
  - **Rules apply in order, and the first rule a file matches decides.** A file that matches no
    rule is left out, so a pattern needs at least one inclusion — exclusions alone return nothing.
    Put exclusions (`-:`) before inclusions: `pattern:(-:teamcity-cache.log*,teamcity-*.log*)` takes every
    `teamcity-*.log*` except `teamcity-cache.log*`, while the same rules in the other order would
    include `teamcity-cache.log*` as well.
  - Write inclusions without the `+:` prefix. In a URL query, `+` means a space, so `+:...` reaches
    the server as ` :...` and matches nothing — an empty zip. If `+:` is needed, write it `%2B:`.
  - `modified:` takes a relative time such as `-1d`, or an absolute moment:
    `modified:(date:20261129T000000%2B0000,condition:after)`; `condition:before` keeps older files.
    The `%2B` is the `+` of the time zone offset, encoded for the same reason.
  - `size:` keeps files up to that size each.
  - Dimensions combine: `locator=modified:-6h,pattern:teamcity-server.log*,size:100mb`.
  - `/archived/<dir>?...` zips only that subdirectory, with paths in the zip relative to it.
    Patterns relative to the area root, as in the example above, are the safer choice.
  - The zip is built on the server and has no total size limit. Before every download, list what
    matches with the same locator:
    `/app/rest/server/files/logs?locator=recursive:true,<same locator>&fields=count,file(fullName,size,modificationTime)`.
    An empty listing means the locator is wrong, not that the files are missing. The download takes
    the same locator, so treat a pattern that is slow to list as slow to download too, and fix the
    pattern before going on (see
    [Never walk the whole logs folder](#server-files-logs-and-the-data-directory)).
- The logs belong to the node that answered. In a multi-node setup, fetch them from each node
  (see [Multi-node setups](multi-node.md#multi-node-setups)).
- **A download cannot show which node answered:** `-i` would mix the response headers into the zip
  and corrupt it. So right before each download, run the listing with `-i` and the same cookie, and
  check its `TeamCity-Node-Id` header. Simplest is to set the cookie once for both calls with
  `TEAMCITY_HEADER_COOKIE='X-TeamCity-Node-Id-Cookie=<node-id>'`. Thread dumps carry the node too:
  the first header line of each dump reads `TeamCity <edition> <version>, node id: <node-id>, ...`.
- From the data directory, read only `config/internal.properties`, the logging presets in
  `config/_logging/`, the plugin zips in `plugins/` and the Git clones' `system/caches/git/map`. Do not download other files under
  `config/`: `database.properties` holds the database password, and the project, VCS root and
  server settings files carry secure values that are only scrambled, not encrypted, unless a
  [custom encryption key](security.md#custom-encryption-key) is in use.

What to look for in the log files is described in [Server Logs](server-logs.md#server-logs).
