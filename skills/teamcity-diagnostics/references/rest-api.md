# REST API Endpoints

The "Permission" column uses the names shown in the TeamCity role editor.
"Sysadmin" means the *System administrator* role (the *Manage server installation* permission).
"Visible ..." means the result is filtered by what the token owner can see: a project-level user
gets a partial picture, so say so when the counts come from such a token.

## Server identity and version

| Request | Permission | What it tells |
|---|---|---|
| `GET /app/rest/server` | any user | `version`, `versionMajor`, `versionMinor`, `buildNumber`, `buildDate`, `startTime`, `currentTime`, `role`, `webUrl`, `artifactsUrl`. Uptime is `currentTime − startTime`; a recent start means the problem may be startup-related or the server was restarted to "fix" it. `currentTime` also shows the server time zone — use it to align log timestamps. |
| `GET /app/rest/server/version` | any user | The version as plain text. |
| `GET /app/rest/server/nodes` | any user | All nodes of a multi-node setup: `id`, `url`, `role` (`main_node` or `secondary_node`), `state`, `current`. Add `fields=node(id,url,role,state,current,effectiveResponsibilities($long))` to see which node does what. |
| `GET /app/rest/server/plugins` | Edit project anywhere, or View server settings | Installed plugins and their versions. See [Third-Party Plugins](plugins.md#third-party-plugins). |
| `GET /app/rest/server/licensingData` | View server settings | Licensed agent and build configuration limits. Agents above the limit stay unauthorized and builds wait. Ask only for the limits — `fields=licenseUseExceeded,maxAgents,unlimitedAgents,agentsLeft,maxBuildTypes,unlimitedBuildTypes,buildTypesLeft,serverLicenseType` — not for `licenseKeys`, the individual keys. Fields the token may not see are left out without an error: an answer with only `agentsLeft` means the token lacks *View server settings*, not that there are no limits. |
| `GET /app/rest/server/globalSettings?fields=useEncryption` | View server settings | Whether secure values are encrypted with a custom key or only scrambled. Ask for this field only. See [security.md](security.md#custom-encryption-key). |
| `GET /app/rest/server/cleanup` | View server settings | Clean-up schedule and maximum duration. Clean-up running during working hours explains periodic slowness. |
| `GET /app/rest/server/backup` | Sysadmin | Status of the latest backup. A running backup loads the database and the disk. |

## Health and load

| Request | Permission | What it tells |
|---|---|---|
| `GET /app/rest/health?locator=global:true,minSeverity:WARN` | any user (items are filtered by what the user can see) | Server-wide health items: low disk space, memory problems, database issues, unsupported versions, and so on. Without `global:true` server-level items are not included. The report is computed on request and can be slow on a large server, so do not poll it. |
| `GET /app/rest/health/category` | any user | The available health categories, for narrowing with `healthCategory:<id>`. |
| `GET /app/metrics?experimental=true` | View usage statistics | The server's own metrics in Prometheus text format. See [Server Metrics](server-metrics.md#server-metrics). |
| `GET /app/rest/server/metrics` | View usage statistics | The same metrics as JSON, with descriptions. |
| `GET /app/rest/buildQueue?fields=count,build(id,buildTypeId,queuedDate,waitReason)` | visible builds | Queue size and why builds wait. Group by `waitReason` to tell "no compatible agents" from "limits reached" from "waiting for dependencies". |
| `GET /app/rest/builds?locator=state:running,defaultFilter:false,count:1000&fields=count,build(id,buildTypeId,startDate,agent(name))` | visible builds | Running builds. Without `defaultFilter:false`, personal and canceled builds are hidden. |
| `GET /app/rest/builds?locator=state:running,hanging:true,defaultFilter:false,count:1000&fields=count,build(id,buildTypeId,agent(id,name,connected))` | visible builds | Running builds TeamCity considers hanging. A growing count across many builds points at agents that lost their connection to the server; see [Hanging Builds](hanging-builds.md#hanging-builds). |
| `GET /app/rest/agents?locator=connected:true,authorized:true&fields=count` | visible agents | Agents that can take builds. Compare with `connected:false` and with `defaultFilter:false` (all agents, including unauthorized). Repeat over time to see agents dropping off. |
| `GET /app/rest/agentPools?fields=agentPool(id,name,maxAgents,agents(count))` | visible pools | Pool sizes. An empty pool explains builds that never start. |
| `GET /app/rest/cloud/profiles`, `/app/rest/cloud/images`, `/app/rest/cloud/instances` | visible profiles | Cloud agent setup and running instances, for "cloud agents do not start" cases. |
| `GET /app/rest/vcs-root-instances?locator=count:1000&fields=vcs-root-instance(id,name,vcsName,status($long),lastVersion)` | visible VCS roots | Checking-for-changes status per VCS root instance. Old timestamps or errors explain "changes are not detected". |
| `GET /app/rest/audit?locator=count:100&fields=auditEvent(timestamp,action(name),comment,user(username))` | View audit log | Recent configuration changes. Correlate the start of a problem with what was changed just before. |

## Debug endpoints (Sysadmin)

These are unsupported and undocumented. They can change or disappear between versions; a `404`
means they are not available.

| Request | What it tells |
|---|---|
| `GET /app/rest/debug/threadDump` | For deeper analysis, see [Performance and Memory Analysis](performance.md#performance-and-memory-analysis). A full thread dump of the answering node as plain text, followed by heap and non-heap memory usage, the number of cores and the CPU usage of the machine and of the TeamCity process. The `lockedMonitors`, `lockedSynchronizers` and `detectLocks` query parameters are accepted but have no effect: lock owners and deadlocks are not reported, so infer them from `BLOCKED` threads and the monitors they wait on. One dump is enough for a quick look; for analysis use a [thread dump series](thread-dumps.md#thread-dump-series), and for a past incident the [dumps the server saved itself](saved-thread-dumps.md#thread-dumps-saved-by-the-server). |
| `GET /app/rest/debug/jvm/systemProperties` | JVM system properties: Java version and vendor, time zone, encoding, and any `-D` options that set TeamCity internal properties. Redact credentials. |
| `GET /app/rest/debug/jvm/environmentVariables` | The server process environment, including `TEAMCITY_SERVER_MEM_OPTS` and `TEAMCITY_SERVER_OPTS`. Often contains secrets: fetch only when the JVM options are needed, and show only those variables. |
| `GET /app/rest/debug/currentRequest/details` | How your own request reached the server: client and local address, scheme, server port, and all request headers (credentials masked). Shows whether a reverse proxy or load balancer sits in front of the server; see [Is there a proxy in front of the server](connecting.md#is-there-a-proxy-in-front-of-the-server). |
| `GET /app/rest/debug/sessions` | Active HTTP sessions. A very large number points at a script or integration that logs in on every request. |
| `GET /app/rest/debug/caches/builds/stats`, `/app/rest/debug/caches/buildPromotions/stats` | Sizes of the in-memory build caches. Useful together with heap usage. |
| `GET /app/rest/debug/frozenSettings/id:<build id>` | The settings a build was started with, with secure values replaced, and its settings digest; since 2026.3. Needs *View build configuration settings* and *View build runtime data* in the project, not a server-wide permission. See [Comparing the settings of two builds](build-chain-optimization.md#comparing-the-settings-of-two-builds). |
| `GET /app/rest/debug/dns/lookup/<host>` | How the server resolves a host name — for VCS, agent or proxy connectivity problems. |
| `GET /app/rest/debug/database/tables` | Lists database tables. Running SQL through `/app/rest/debug/database/query/...` is disabled unless an administrator sets the `rest.debug.database.allow.query.prefixes` internal property; do not ask for it to be enabled. |

## Never call

Each of these changes server state, is expensive, or exposes secrets:

- `POST /app/rest/debug/memory/dumps` — writes a heap dump of the whole JVM to disk and pauses the
  server while doing it. See [Memory dump](memory.md#memory-dump).
- `POST /app/rest/debug/jvm/gc`, `POST /app/rest/debug/jvm/finalization`.
- `POST /app/rest/debug/buildQueue/scheduleReload`, `POST /app/rest/debug/vcsCheckingForChangesQueue`,
  `POST /app/rest/debug/emptyTask`.
- `PUT /app/rest/debug/threads/.../interrupted`. (Interrupting one HTTP request by its id is an
  [allowed action](http-threads.md#interrupting-a-long-running-request), with the user's agreement.)
- `DELETE /app/rest/debug/caches/...`.
- `POST /app/rest/debug/values/password/unscrambled` and `.../scrambled` — reveals secure values.
- `POST /app/rest/server/backup`, and any `POST`, `PUT` or `DELETE` elsewhere in the API.

`TEAMCITY_RO=1` blocks all of these. Never unset it to get past a refusal; the
[allowed diagnostic actions](../SKILL.md#ground-rules) are the only calls made without it.
