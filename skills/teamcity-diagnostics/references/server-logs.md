# Server Logs

The server writes its logs to the `logs` folder of the installation (`TEAMCITY_LOGS_PATH` can move
it). Download them as described in [Server files](server-files.md#server-files-logs-and-the-data-directory) and
search the unpacked copy.

## Logs kept somewhere else

The skill knows only the default locations. An installation may send its logs or metrics elsewhere
— a log aggregator, a monitoring system, a cloud logging service — or keep them somewhere other
than the defaults: a customized `teamcity-server-log4j.xml`, logs written only to the console in a
container, rotated logs moved to an archive. Then a log can look empty or an event as if it never
happened. When a file the skill expects is missing, or the logs folder is nearly empty, ask the
user where the logs are before drawing conclusions from their absence.

If that is the case for your installation, update this file,
[Server files](server-files.md#server-files-logs-and-the-data-directory),
[Server Metrics](server-metrics.md#server-metrics) and
[Build Agent Logs](agents.md#build-agent-logs) with where the data is and how to fetch it.

## Which log to read

Start with `teamcity-server.log`, `teamcity-diagnostics.log` and `catalina.out` for any problem,
then add the logs for the area involved. A file appears only after something was written to it,
so a missing file usually means "nothing happened there", not an error.

**General**

| File | Contains | Read it when |
|---|---|---|
| `teamcity-server.log` | The main log: everything not routed to a dedicated file below, plus clean-up messages and authentication warnings. | Always. |
| `teamcity-startup.log` | The same messages as the main log, written during startup only. | The server does not start, starts slowly, or restarted unexpectedly; to find [upgrades](upgrades.md#possible-regressions-after-an-upgrade). Written only during startup, it still holds the last startups after the main log has rotated past them. |
| `teamcity-diagnostics.log` | The server's self-monitoring: long-running threads and the thread dumps saved for them, slow web requests, high memory or GC load, delayed multi-node tasks. | The server is slow or hangs. Each dump line points to the thread dump taken at that moment. See [Slow queries and long-running threads](searching-logs.md#slow-queries-and-long-running-threads). Keeps only one rotated file. |
| `catalina.out` | Standard output and error of the server process: JVM and Tomcat messages, `OutOfMemoryError`, crashes, anything printed before logging starts. | Memory problems, crashes, or the server does not start. Missing in Docker and other setups where the process output goes elsewhere; ask the user for the container log then. |
| `teamcity-wrapper.log` | The start and stop scripts. | The server does not start or does not stop. |
| `teamcity-winservice.log` | The Windows service wrapper. | Windows service installations that do not start or stop. |
| `teamcity-activities.log` | A readable timeline of user actions and build events: queued, started, finished, canceled. | To build a timeline of what happened when. Keeps only one rotated file. |
| `teamcity-nodes.log` | Communication between the nodes of a multi-node setup. | Secondary nodes are out of sync, lag behind, or lose their responsibilities. How far a node lags shows in its [unprocessed events metric](server-metrics.md#what-to-look-at). For settings changes that do not reach other nodes, start with [Settings Persist Status](diagnostics-page.md#settings-persist-status). |

**Version control and triggers**

| File | Contains | Read it when |
|---|---|---|
| `teamcity-vcs.log` | Checking for changes, collecting changes, VCS errors. | Changes are not detected, or detected late; checking for changes is slow. With Git, also see [Slow Checking for Changes with Git](git.md#slow-checking-for-changes-with-git). |
| `teamcity-vcs-states.log` | Repository states (branches and revisions) TeamCity collected for each VCS root. | A branch or commit is missing or wrong in TeamCity. |
| `teamcity-git.log` | The Git library TeamCity uses for Git roots. | Git fetch or clone problems on the server. |
| `teamcity-svn.log`, `teamcity-tfs.log`, `teamcity-starteam.log` | The Subversion, TFS and StarTeam integrations. | Problems with those VCSs. |
| `teamcity-remote-run.log` | Personal builds and pre-tested commits. | Personal builds fail to start or apply changes. |
| `vcs-content-cache.log` | Requests for single file contents from a VCS. | Rarely; mostly empty without a debug preset. |
| `teamcity-triggers.log` | Build triggers. | Builds are not triggered, or triggered too often. |
| `teamcity-versioned-settings.log` | Synchronization of project settings with a repository, Kotlin DSL. | Settings do not apply, DSL compilation fails, or changes are not committed back. |
| `teamcity-commit-status.log` | Commit Status Publisher. | Build statuses do not appear in GitHub, GitLab and similar. |
| `teamcity-pull-requests.log` | The Pull Requests build feature. | Pull request branches are not built. |
| `teamcity-issue-trackers.log` | Issue tracker integrations. | Issue links do not work. |

**Agents, artifacts and builds**

| File | Contains | Read it when |
|---|---|---|
| `teamcity-clouds.log` | Cloud profiles: starting and stopping cloud agents. | Cloud agents do not start, do not stop, or start too many. |
| `teamcity-xmlrpc.log` | Messages between the server and agents or IDE plugins. | Agents disconnect or are slow to receive builds; mostly empty without a debug preset. |
| `teamcity-agentPush.log` | Installing agents from the server. | Agent push fails. |
| `teamcity-artifacts.log` | Artifact storage, including external storages such as S3. Errors only by default. | Artifacts are not published or cannot be downloaded. |
| `teamcity-cleanup.log` | Clean-up runs, including the nightly [Git garbage collection](git.md#slow-checking-for-changes-with-git). | Disk space is not freed, a build or its data is [not cleaned up](cleanup.md#builds-or-data-not-cleaned-up), clean-up runs too long, or the server is slow during clean-up. |
| `teamcity-diskusage.log` | Disk usage statistics. Errors only by default. | Rarely. |
| `teamcity-flaky-tests.log` | Flaky test detection. | Tests are marked flaky unexpectedly, or flaky test analysis is slow. |
| `teamcity-search.log` | The build search index. | Search does not find builds, or indexing loads the server. |

**Users, security and integrations**

| File | Contains | Read it when |
|---|---|---|
| `teamcity-auth.log` | Logins, failed logins, access tokens, and every file downloaded through the REST server files API — including the log downloads made while following this skill, so expect to see them there. | Users cannot log in, or to see who accessed what. Keeps only one rotated file. |
| `teamcity-ldap.log` | LDAP login and synchronization. | LDAP users cannot log in or are not synchronized. |
| `teamcity-connections.log` | OAuth connections and connected user accounts. | Connecting to GitHub, GitLab and similar fails, or tokens are not refreshed. |
| `teamcity-notifications.log` | Email, Slack and other notifications. | Notifications are not delivered. |
| `teamcity-freemarker.log` | Notification templates. Off by default. | Custom notification templates fail. |
| `teamcity-rest.log` | The REST and GraphQL APIs. Mostly empty without a debug preset. | Integrations or scripts get unexpected REST responses. |
| `teamcity-ws.log` | WebSocket traffic between browsers and the server. | The UI does not update live. |
| `teamcity-nuget.log` | The NuGet feed and NuGet support. | NuGet feed problems. |
| `teamcity-ai.log` | The AI Assistant. | AI Assistant problems. |
| `teamcity-sql.log` | Slow database queries: every query that took 10 seconds or more, with its duration. Recent versions also log transactions longer than 5 minutes. A debug preset adds all queries. | The database is slow, or the server waits on it. See [Slow queries and long-running threads](searching-logs.md#slow-queries-and-long-running-threads). |

**Not a log file, but in the same folder**

- `threadDumps-<date>/` — see [Thread dumps saved by the server](saved-thread-dumps.md#thread-dumps-saved-by-the-server).
- `memoryDumps/` — heap dumps. They are huge; the `size:100mb` filter keeps them out of the
  download. Ask the user before downloading one.
- `teamcity.pid` and `teamcity.lock` — process bookkeeping, nothing to analyze.

**Files not in this table.** Plugins, a customized `teamcity-server-log4j.xml` and JVM options can
add files this table does not list, and their names and rotation sizes are the installation's own.
List the folder to see what this server actually writes, and do not skip a file only because it is
not described here:

- A GC log (often `gc.log`, sometimes rotated) exists when the JVM parameters in the
  [startup log](startup-configuration.md#internal-properties) contain `-Xlog:gc` or `-Xloggc`. It shows every garbage
  collection with its pause; long pauses or back-to-back full collections explain freezes. Read it
  together with the memory part of [Server Metrics](server-metrics.md#server-metrics).
- Files such as `teamcity-cache.log` or `teamcity-cli-exec.log` come from a custom logging
  configuration or a plugin. Judge them by their content, and ask the user what they are for if it
  is not clear.
- A custom configuration may rotate files at much larger sizes (hundreds of megabytes). Those
  exceed the `size:100mb` limit of the default download and are silently left out: check the
  [listing](server-files.md#server-files-logs-and-the-data-directory) and fetch such a file on its own, narrowed by
  `modified:`, only if it matters.

## Which node writes which log

In a multi-node setup each node writes its own logs, and an activity is logged only on the node
that performs it. A node performs an activity when it has the matching responsibility — see
`/app/rest/server/nodes?fields=node(id,url,role,state,effectiveResponsibilities($long))`.

**Collect the log from every node that holds the responsibility.** Several nodes can hold the same
one, and then the work is split between them — build triggers, for example, by build
configuration. Each node's log then covers only its own share: one node's `teamcity-triggers.log`
can span a whole day without a single line about the configurations another node processes.
Never conclude that something did not happen from the log of one node while other nodes hold the
same responsibility.

| Responsibility | Activity, and where it shows up |
|---|---|
| `CAN_PROCESS_BUILD_TRIGGERS` | Processing build triggers: `teamcity-triggers.log`, the trigger metrics. |
| `CAN_CHECK_FOR_CHANGES` | Checking for changes in VCS roots: `teamcity-vcs.log`, `teamcity-vcs-states.log`, the Git threads in thread dumps. |
| `CAN_PROCESS_BUILD_MESSAGES` | Processing the data running builds send: build log messages, the unprocessed messages metric, hanging builds. |
| `CAN_PROCESS_USER_DATA_MODIFICATION_REQUESTS` | Handling changes users make in the UI on that node. |
| `CAN_WRITE_TO_CONFIG_DIRECTORY` | Writing settings to the data directory: the [settings persist queue](diagnostics-page.md#settings-persist-status). |
| `CAN_CLEANUP` | The build data clean-up: `teamcity-cleanup.log`. |
| `CAN_MANAGE_CLOUD_AGENTS` | Starting and stopping cloud agents: `teamcity-clouds.log`. |
| `CAN_SEND_NOTIFICATIONS` | Sending notifications: `teamcity-notifications.log`. |
| `MAIN_NODE` | Everything not handed to another node, such as build queue processing. |

Only `CAN_PROCESS_BUILD_MESSAGES`, `CAN_CHECK_FOR_CHANGES`, `CAN_PROCESS_BUILD_TRIGGERS`,
`CAN_PROCESS_USER_DATA_MODIFICATION_REQUESTS` and `MAIN_NODE` are assigned by an administrator. The
others, such as `CAN_CLEANUP`, `CAN_WRITE_TO_CONFIG_DIRECTORY`, `CAN_MANAGE_CLOUD_AGENTS` and
`CAN_SEND_NOTIFICATIONS`, are derived by the server and appear only among a node's effective
responsibilities. A node with only `CAN_PROCESS_USER_DATA_MODIFICATION_REQUESTS` accepts an edit but
does not write settings to disk: the write goes through the main node.

Web requests, and the slow-request entries of `teamcity-diagnostics.log`, appear on the node that
served them. Git garbage collection runs where the Git clones are; check `teamcity-cleanup.log` on
every node that keeps them. When unsure, collect the same log from every node: an activity missing
from one node's log is normal if another node performs it.

## How far back the logs go

Each log rotates at 10 MB: `teamcity-server.log` is the newest, `teamcity-server.log.1` the one
before, and so on. In the default configuration:

- 1 old file: `teamcity-activities.log`, `teamcity-auth.log`, `teamcity-diagnostics.log`,
  `teamcity-notifications.log`, `teamcity-xmlrpc.log`, `teamcity-ldap.log`, `teamcity-rest.log`,
  `teamcity-agentPush.log`, `teamcity-nuget.log`, `teamcity-tfs.log`, `teamcity-starteam.log`,
  `teamcity-freemarker.log`;
- 5 old files: `teamcity-remote-run.log`;
- 10 old files: `teamcity-clouds.log`, `teamcity-search.log`, `teamcity-svn.log`, `teamcity-ai.log`;
- 3 old files: every other log, including `teamcity-server.log`.

So the main log holds at most 40 MB. On a busy server, or with a debug preset on, that can cover
only hours. An administrator may have raised these limits; the files present show what is kept.

Before concluding anything, check the first timestamp of the oldest file of each log you rely on.
If the incident is older, the log no longer has it: say so, rather than reading the absence of
errors as "nothing happened".

The download filter `modified:-1d` says only that a file was *written* in the last day, not how
old its first line is. A log that is rarely written to — `teamcity-cleanup.log` on a quiet node,
for example — can run back months or years, and a line found in it may be very old. Check where each
downloaded file starts and ends, and always read the timestamp of a line you rely on:

```bash
find . -maxdepth 1 -type f -name '*.log*' -print0 | sort -z | while IFS= read -r -d '' f; do
  printf '%s  %s .. %s\n' "$f" \
    "$(grep -m1 -o -E '^\[[0-9-]+ [0-9:,]+\]' "$f")" "$(grep -o -E '^\[[0-9-]+ [0-9:,]+\]' "$f" | tail -1)"
done
```

## Reading a log line

```
[2026-11-29 00:01:02,345]   WARN -    jetbrains.buildServer.VCS - <message>
```

- The timestamp is the server's local time. Align it with the `currentTime` of `/app/rest/server`.
- `ERROR` means an operation failed and something was lost. `WARN` means the operation will be
  retried or the problem is minor; some warnings are normal. `INFO` reports activity. `DEBUG` only
  appears with a debug preset.
- The category after the level names the area that wrote the line, cut to its last 30
  characters. Group by it to see which area is noisy.
- The thread name is usually not in the line. Some files carry it in brackets, either after the
  level (`  INFO [<thread>] - <category> - ...`, as in `teamcity-starteam.log`) or before it
  (`[<thread>]  INFO - ...`, as in `vcs-content-cache.log`), and a customized logging configuration
  can add it to any file. The commands below allow for both forms. Without a thread column, match
  the time with a thread dump to see which thread wrote a line.
- A stack trace follows the line it belongs to. Count repeated errors by message, not by line.
