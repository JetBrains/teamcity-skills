# Evidence Archive for JetBrains Support

When the diagnosis finds a problem, do not jump to a conclusion. Gather the evidence first, then
offer the user one zip archive with everything JetBrains support needs to check the diagnosis
without asking for anything again: the server information, the internal properties, the logs and
thread dumps the findings rest on, and your conclusions.

## 1. Gather the evidence before concluding

A first explanation is a lead, not a finding. Before stating a cause:

- **Cover the incident window.** Take the logs, saved thread dumps and metrics from the minutes or
  hours of the problem, not only from now. Write down the window with its time zone.
- **Cover every node involved.** In a multi-node setup, take the data from each node that holds the
  responsibility in question (see
  [Which node writes which log](server-logs.md#which-node-writes-which-log)), not only from the
  node that answered first.
- **Confirm with a second source** — a log line with a thread dump from the same minutes, a metric
  with a log, a stuck thread with more dumps (see [Ground Rules](../SKILL.md#ground-rules)).
- **Rule out the alternatives** that would produce the same symptom: a slow database, a full pool
  elsewhere, an internal property set long ago, a third-party plugin, a configuration on the user's
  side.
- **Note the gaps.** A rotated log, a missing permission, an endpoint absent in this version: name
  it and what it would have shown.

Only then tell the user what you found, and offer the archive.

## 2. Offer the archive

Ask the user whether to put the evidence into one zip for JetBrains support. Build it only after
they agree. Everything happens on the user's machine, from data fetched read-only: never upload,
attach or e-mail the archive yourself — the upload is the user's (see step 6).

## 3. What always goes in

Collect this for every archive, whatever the problem. It tells support which server they look at,
whether it is a single node or a multi-node setup, and what it runs with.

| File in the archive | Source | Notes |
|---|---|---|
| `server/server.json` | `/app/rest/server` | Version, build number, start time, current time (the server's time zone). |
| `server/nodes.json` | `/app/rest/server/nodes?fields=node(id,url,role,state,current,effectiveResponsibilities($long))` | One node means a single-node server; more mean a multi-node setup, with what each node does. |
| `server/internal.properties` | `/app/rest/server/files/dataDirectory/files/config/internal.properties` | The internal properties as they are now. A `404` means the file does not exist: say so in the conclusions. |
| `server/plugins.json` | `/app/rest/server/plugins` | Installed plugins and versions. |
| `server/licensingData.json` | `/app/rest/server/licensingData?fields=...` (see the script below) | The current license limits only: agents, build configurations and pipelines, how many are left, and the license type. Never the individual license keys: leave `licenseKeys` out of `fields`. A file with only `agentsLeft` means the token lacks *View server settings*: say so in the conclusions. |
| `server/health.json` | `/app/rest/health?locator=global:true,minSeverity:WARN` | Server-wide health items. |
| `nodes/<node-id>/teamcity-startup.log*` | the `logs` area, per node | Internal properties, JVM parameters and database settings each node started with (see [Server Configuration from the Startup Log](startup-configuration.md#server-configuration-from-the-startup-log)). |
| `nodes/<node-id>/jvm-system-properties.json` | `/app/rest/debug/jvm/systemProperties`, per node | Java version, time zone, and internal properties set as `-D` options. |
| `nodes/<node-id>/metrics-1.txt`, `metrics-2.txt` | `/app/metrics?experimental=true`, per node, a minute apart | See [Server Metrics](server-metrics.md#server-metrics). |

The internal properties come from three places, and the archive needs all of them:
`config/internal.properties` of the data directory (the current state), the
`Server internal properties` line of each node's startup log (what each node started with), and the
`-D` options in each node's JVM parameters. A secondary node can also have its own properties file
in its node-specific data directory; if the startup lines of the nodes differ, ask the user for
those files.

Do not put in the environment variables, `database.properties` or any other file under `config/`:
they hold passwords and secure values (see
[Server files](server-files.md#server-files-logs-and-the-data-directory)).

Fetch the server-wide files once and the node files from every node, routed with the
[node cookie](connecting.md#multi-node-setups) and checked against the `TeamCity-Node-Id` header.
The script is bash; in PowerShell, write each call as described in
[Running on Windows](connecting.md#running-on-windows), with `cmd /c` for every file it saves:

```bash
out=teamcity-diagnostics-<yyyyMMdd-HHmm>
mkdir -p "$out/server"
tc() { TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api "$@"; }

tc '/app/rest/server' > "$out/server/server.json"
tc '/app/rest/server/nodes?fields=node(id,url,role,state,current,effectiveResponsibilities($long))' > "$out/server/nodes.json"
tc '/app/rest/server/files/dataDirectory/files/config/internal.properties' --raw > "$out/server/internal.properties"
tc '/app/rest/server/plugins' > "$out/server/plugins.json"
tc '/app/rest/server/licensingData?fields=licenseUseExceeded,maxAgents,unlimitedAgents,agentsLeft,maxBuildTypes,unlimitedBuildTypes,buildTypesLeft,maxPipelines,unlimitedPipelines,pipelinesLeft,serverLicenseType,serverEffectiveReleaseDate' > "$out/server/licensingData.json"
tc '/app/rest/health?locator=global:true,minSeverity:WARN' > "$out/server/health.json"

# once per node, with that node's id from nodes.json
node=<node-id>
mkdir -p "$out/nodes/$node"
export TEAMCITY_HEADER_COOKIE="X-TeamCity-Node-Id-Cookie=$node"
tc '/app/rest/server/files/logs?locator=pattern:teamcity-startup.log*' -i | grep -i '^TeamCity-Node-Id'
tc '/app/rest/server/files/logs/archived?name=startup.zip&locator=size:100mb,pattern:teamcity-startup.log*' --raw > "$out/nodes/$node/startup.zip"
tc '/app/rest/debug/jvm/systemProperties' > "$out/nodes/$node/jvm-system-properties.json"
tc '/app/metrics?experimental=true' --raw > "$out/nodes/$node/metrics-1.txt"
sleep 60
tc '/app/metrics?experimental=true' --raw > "$out/nodes/$node/metrics-2.txt"
unset TEAMCITY_HEADER_COOKIE
```

Unpack each downloaded zip into its node folder and delete the zip, so the archive is not a zip of
zips. A request that fails with `403` or `404` leaves an error in its file: replace the file with a
note in the conclusions saying what is missing and why.

## 4. The evidence of the problem

Add everything the conclusions rest on, per node, under `nodes/<node-id>/`:

- the logs of the incident window, downloaded as in
  [Server files](server-files.md#server-files-logs-and-the-data-directory) — the main logs and the
  logs of the area involved;
- the thread dumps of the window — the ones the server saved (see
  [Thread dumps saved by the server](saved-thread-dumps.md#thread-dumps-saved-by-the-server)) and any
  [thread dump series](thread-dumps.md#thread-dump-series) taken during the investigation;
- class histograms, if memory is involved (see [Memory](memory.md#class-histogram));
- agent logs and agent thread dumps under `agents/<agent-name>/`, if agents are involved;
- REST answers you based a finding on, such as the build queue or the hanging builds, under
  `server/`.

Every file the conclusions cite must be in the archive, and every file in the archive should be
there for a reason. Keep files already downloaded during the investigation instead of fetching them
again; fetch again only what is missing.

## 5. The conclusions

Write `conclusions.md` at the top of the archive:

```markdown
# <One-line summary of the problem>

- Server: TeamCity <version> (build <number>), up since <startTime>, time zone <offset from currentTime>
- Newer releases: <latest bug-fix of this line>, <latest release>; matching fixes: <TW issues, or none found>
- Security patches for this build: <name version: installed | missing on <nodes> | outdated | disabled>, or none apply
- Setup: single node | multi-node, <n> nodes: <node-id> (<role>, <responsibilities>), ...
- Incident window: <start>–<end> <time zone>
- Collected: <date and time, time zone>, with the diagnostics skill <version>

## Symptoms
What the user reported, and since when.

## Findings
1. <Finding>. Evidence: `nodes/<node-id>/<file>` (line or thread name), `server/<file>`.
   Measured, not inferred: <the numbers, from the files>.
2. ...

## Conclusion
The cause the findings point to. Mark each step that is an inference, not a measurement.

## Ruled out
Alternatives checked, and the evidence against each.

## Not available
Data that could not be collected, and what it would have shown.

## Internal properties
The properties set, from internal.properties, the startup lines and the JVM parameters, and what is
known about each.
```

Keep it short and factual: a support engineer reads it first, then opens the files it points to.

## 6. Check, pack and hand over

1. **Redact secrets.** Replace the values of internal properties and JVM system properties that look
   like passwords, tokens or keys with `<redacted>`, and list the redacted names in
   `conclusions.md`. Replace the token in every `Super user authentication token:` line of the
   logs. Search the logs and dumps for credentials too (see
   [Sending diagnostic files to JetBrains](known-issues.md#sending-diagnostic-files-to-jetbrains)).
2. **Show the user the file list** with sizes, and what you redacted. Logs and dumps still contain
   repository URLs, user names and IP addresses: let the user decide what stays.
3. **Pack one zip:** `python3 -m zipfile -c "$out.zip" "$out"` works wherever Python does; `zip -r`
   or `tar -a -cf "$out.zip" "$out"` (Windows) do the same. Check it opens:
   `python3 -m zipfile -l "$out.zip" | head`.
4. **Tell the user how to send it:** upload the zip to <https://uploads.jetbrains.com/>, then give the
   exact file name in the support request or the tracker issue. If the upload fails for size,
   split it as described in
   [Sending diagnostic files to JetBrains](known-issues.md#sending-diagnostic-files-to-jetbrains).
