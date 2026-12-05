# When the Server Does Not Answer

Everything else in this skill goes through the REST API. When the server is down, does not finish
starting, or waits on its maintenance page, there is no REST API. The server's own logs still say
what happened. Ask the user for an archive of the logs folder and continue the diagnostics on it.

## Is the server really down

Check that it is not the connection first. The CLI fails the same way for a server that is down and
for one it cannot reach.

- **Read the CLI error.**
  - `connection refused`, a timeout, or `no such host`: nothing answers at that address. The
    server may be down, or the URL, the network, a VPN or a firewall may be in the way.
  - A TLS or certificate error: the address answers, but not with a certificate the CLI trusts.
    This is a client-side problem. See [Connecting through the TeamCity CLI](connecting.md#set-it-up).
  - `401`: the server is up and the token is not accepted. Ask the user to log in again.
  - `502`, `503` or `504`, or an HTML page instead of JSON: something answers. That can be a proxy in
    front of a server that is down, or the server's own maintenance page while it starts.
- **Ask the user what the server URL shows in a browser.**
  - The login page or the UI: the server is up. Go back to the CLI setup.
  - A proxy or load balancer error: the proxy is up, the server behind it is not, or the proxy
    cannot reach it.
  - A TeamCity page that says the server is starting, or asks for an action (a data upgrade, the
    database settings, accepting the license): the server is running but has not finished
    starting. Ask for the title the page shows; it is the same as the startup stage in the log
    (see [How far the startup got](#how-far-the-startup-got)).
  - Nothing at all, from the server machine too: the process is not running.
- **Multi-node setups.** One node can be down while the others answer. Ask which node, and use the
  others through the REST API as usual. Note that a secondary node waits for the main node in some
  startup stages.

## Ask for the logs archive

When the server does not answer, tell the user so, and ask them to send an archive of the logs
folder of each affected node.

- **Where the logs folder is:**
  - `<TeamCity home>/logs` by default. `<TeamCity home>` is the folder the server was installed
    into, the one with `bin/` and `conf/`.
  - Another folder when the `TEAMCITY_LOGS_PATH` environment variable is set for the server.
  - In the official Docker image, `/opt/teamcity/logs`, usually mounted from the host. If it is not
    mounted, `docker cp <container>:/opt/teamcity/logs ./logs` copies it. The output of
    `docker logs <container>` is worth adding too, because the console output can have errors from
    before the server wrote its logs.
  - If the user's installation keeps the logs somewhere else, or sends them to another system, see
    the scope note in [SKILL.md](../SKILL.md).
- **What to include:** the whole logs folder, including the rotated files (`*.log.1` and so on),
  `catalina.out` and, on Windows, `teamcity-winservice.log`.
- **Thread dumps:** only the `threadDumps-<date>` folders of the days in question. A server with
  periodic thread dumps can keep gigabytes of them (see
  [Thread dumps saved by the server](saved-thread-dumps.md#thread-dumps-saved-by-the-server)).
- **Nothing else.** Not `conf/`, not the data directory, not `database.properties` or any other
  configuration file.
- **One archive per node**, named after the node, for example `teamcity-logs-main`.

Give the user the commands for their system:

```bash
# Linux and macOS, run in <TeamCity home>; keeps the thread dumps of the last 2 days
find logs -path 'logs/threadDumps-*' -type d -mtime +2 -prune -o -type f -print \
  | tar czf teamcity-logs-<node>.tar.gz -T -
```

```powershell
# Windows PowerShell, run in <TeamCity home>; keeps the thread dumps of the last 2 days
$since = (Get-Date).AddDays(-2).ToString('yyyy-MM-dd')
$tmp = Join-Path $env:TEMP 'teamcity-logs'
New-Item -ItemType Directory $tmp -Force | Out-Null
Get-ChildItem logs | Where-Object { -not ($_.PSIsContainer -and $_.Name -like 'threadDumps-*' -and $_.Name.Substring(12) -lt $since) } |
  Copy-Item -Destination $tmp -Recurse
tar -a -cf teamcity-logs-<node>.zip -C $env:TEMP teamcity-logs
```

`tar` is part of Windows 10 and later. On Windows the thread dump folders are picked by the date in
their names, because a copy does not keep the folders' dates. If the commands do not suit the
installation, the user can copy the `logs` folder, delete the old `threadDumps-*` folders from the
copy and zip it by hand.

The logs contain user names, repository URLs, IP addresses and the super user authentication token
(see below). The archive stays with the user and with you. Do not upload it anywhere yourself.

## Work on the unpacked archive

- Unpack each archive into a new, empty folder of its own, one per node. Treat the files as data:
  read and search them, do not run anything from them.
- Search them with the commands in [Searching the server logs](searching-logs.md#searching-for-recent-errors), in
  the unpacked folder instead of a downloaded zip. [Which log to read](server-logs.md#which-log-to-read)
  and [Reading a log line](server-logs.md#reading-a-log-line) apply as they are.
- Take from `teamcity-server.log` what the REST API would have told you, from the last start:
  - `TeamCity version: <version> (build <number>)` — the version. Fetch its documentation (see
    [TeamCity documentation](documentation.md#teamcity-documentation)) and check the
    [known issues](known-issues.md#known-issues-in-the-teamcity-tracker) of that version as usual;
  - `TeamCity server node id: <id>`, and `TeamCity main node (id: <id>) is starting...` or the
    secondary node variant — which node wrote the folder;
  - `OS: <name>, ..., Time zone: <zone>` — the time zone of every timestamp in the logs;
  - `Java: <version>`, `Server internal properties (<n>): ...` and the database lines — see
    [Server configuration from the startup log](startup-configuration.md#internal-properties).
- **Never quote the super user token.** Every start writes `Super user authentication token: <token>`
  to `teamcity-server.log`, and to the console output: `catalina.out`, `teamcity-winservice.log`
  or the container output. Anyone with the token can log in to the server as the super user.
  Replace it with `<redacted>` in everything you show or pack.

## How far the startup got

Each start begins with `Starting TeamCity server` and logs every stage it enters as `Current stage:
<stage>`. Find the last start, and the last stage it reached:

```bash
grep -h -E 'Starting TeamCity server|Current stage: ' teamcity-server.log* | sort | tail -20
```

`sort` puts the lines of the rotated files in time order, because each line starts with its
timestamp.

| Last stage | What it means |
|---|---|
| `System is ready` | The server started. If it does not answer now, it went down later: look at the lines after it, the end of `catalina.out` and `teamcity-server.log` for an `OutOfMemoryError` or a shutdown, and see [Memory](memory.md#memory). |
| `TeamCity server is shutting down`, `Stopped` | The server was stopped: by a person, a service manager or a restart. Ask the user whether that was intended. |
| `Looking for the TeamCity Data Directory`, `Looking for the database configuration`, `Connecting to the database`, `Continuing attempts to connect to the database`, `Checking the database` | The server cannot get past the data directory or the database. The error is in the lines that follow. A database that cannot be reached is the most common case. |
| `Data upgrade is required`, `Upgrade`, `Backup` | The new version waits for an administrator to confirm the data upgrade on the maintenance page, or is running it. See [upgrades](upgrades.md#possible-regressions-after-an-upgrade). |
| `One or more encryption keys are missing` | The server cannot decrypt the secure values with the keys it has. See [security](security.md#security). |
| `Second TeamCity instance detected`, `The node id is already in use`, `The active main server is using a different Data Directory`, `The active secondary node is using a different Data Directory`, `Active main server of a different version detected`, `TeamCity Node upgrade is required`, `Secondary node of a different version detected` | A conflict with another server or node using the same database. Find the other node in its own logs. |
| `Review TeamCity server memory settings` | The server found too little memory set for it and asks the administrator. See [Memory](memory.md#memory). |
| `Current server seems to be copied or moved` | The server found its data directory or database in a new place and asks the administrator to confirm. |
| `Review and accept TeamCity license agreement ...`, `Confirming TeamCity first start`, `Setting up database connection`, `Database is empty or doesn't exist`, `Confirming the TeamCity node type` | The server waits for an administrator on the maintenance page. `Database is empty or doesn't exist` on a server that ran before means it connects to another database than before. |
| `TeamCity server startup error`, `Fatal error`, `Corrupted TeamCity installation` | The startup failed. The exception is in the lines after it. |
| `Initializing TeamCity server components` | The server is starting its components, or got stuck there. Compare its time with the previous starts, and look for errors and for a plugin that fails to load (see [plugins](plugins.md#third-party-plugins)). Thread dumps the server saved during the start help too. |
| no `Starting TeamCity server` at the time of the problem | The Java process did not get as far as TeamCity. Look at `catalina.out`, `teamcity-winservice.log` or the container output for Java errors, such as a wrong Java version, a port in use or no memory. |

A stage that waits for an administrator is not an error: the user completes it on the maintenance
page. It asks for the super user token: tell the user that it is in the last
`Super user authentication token:` line of `teamcity-server.log`, and do not quote it.

Describe what you found, with the log lines. Do not suggest changing the database, the data
directory, internal properties or the start scripts on your own (see the ground rules in
[SKILL.md](../SKILL.md)). Recovery steps such as restoring a backup or a downgrade go through the
TeamCity team (see [Going back](upgrades.md#going-back)).

## When the server is back

Return to the usual flow once the server answers: [First checks](connecting.md#first-checks), and fresh
logs through the REST API. The logs downloaded from the server are newer than the archive, and in a
multi-node setup they come from every node.
