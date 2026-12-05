---
name: teamcity-diagnostics
version: 0.3.0
description: Diagnose performance and stability problems of a self-hosted (on-premises) TeamCity server, not TeamCity Cloud, using only what TeamCity itself exposes — the REST API (through the TeamCity CLI), server and agent logs, thread dumps, metrics, internal properties and version information. Use when a TeamCity server is slow, unresponsive, runs out of memory, has a growing build queue, hanging builds or disconnecting agents, does not start, does not clean up builds or their data, does not reuse builds in a build chain, or misbehaves after an upgrade or configuration change.
---

# TeamCity Server Diagnostics

This skill is for TeamCity customers. It assumes nothing beyond a running TeamCity server and the
TeamCity CLI logged in to it.

> **Self-hosted servers only, not TeamCity Cloud.** The skill needs what only the administrator of
> a self-hosted (on-premises) server can get: the server logs, thread dumps, metrics, internal
> properties and debug endpoints. A TeamCity Cloud instance does not give its users that access,
> so the skill cannot diagnose it. Before anything else, check whether the server is a Cloud
> instance (see [Is it TeamCity Cloud](references/connecting.md#is-it-teamcity-cloud)). If it is,
> stop: tell the user that this skill works only for self-hosted servers, and that problems with a
> Cloud instance go to JetBrains support, who run it. Do not go on with the few endpoints that
> still answer.

> **Scope of this skill.** It uses only the diagnostics TeamCity itself provides: the logs the
> server and its nodes write to their own `logs` folder, the server's own metrics endpoint, the
> thread dumps it saves, its REST API and its startup information. It knows nothing about anything
> set up around TeamCity. If an installation sends its logs or metrics elsewhere — a log aggregator,
> a monitoring system, a cloud logging service — or keeps them somewhere other than the default
> locations (a customized `teamcity-server-log4j.xml`, logs written only to the console in a
> container, rotated logs moved to an archive), this skill will not find them, and may wrongly
> conclude that a log is empty or an event never happened.
>
> If that is the case for your installation, update the relevant sections — [Server Logs](references/server-logs.md#server-logs),
> [Server files](references/server-files.md#server-files-logs-and-the-data-directory), [Server Metrics](references/server-metrics.md#server-metrics),
> [Build Agent Logs](references/agents.md#build-agent-logs) — with where the data is and how to fetch it.

When a log file the skill expects is missing, or the logs folder is nearly empty, ask the user
whether the logs are collected or stored elsewhere before drawing conclusions from their absence.

## Ground Rules

- **No source code.** Draw conclusions only from what the server returns. Do not quote class names,
  internal implementation details or "how the code works" as evidence. If a conclusion needs that
  knowledge, say it is a hypothesis and suggest asking JetBrains support.
- **No external monitoring.** Do not assume Grafana, Prometheus, CloudWatch, Datadog, an APM agent
  or a log aggregator (see the scope note above). Everything comes from the TeamCity server itself: its REST API, its own
  metrics endpoint, its log files, its internal properties and its version. If the user offers data
  from another tool, use it, but never require it.
- **Read-only.** Use only `GET` requests, always with `TEAMCITY_RO=1` set. Do not change anything
  on the server: no settings edits, no internal property changes, no triggering, stopping or
  re-queueing builds, no backups, no memory dumps, no GC requests, no thread interrupts other than
  the request interrupt below. When an
  action would help, propose it to the user and let them perform it.
  **Allowed diagnostic actions.** Only these six, and each only after the user agrees to that
  specific action:
  - switching a [debug logging preset](references/logging-presets.md#debug-logging-presets), always restoring the previous
    preset afterwards;
  - saving a [class histogram](references/memory.md#class-histogram);
  - saving a [thread dump series](references/thread-dumps.md#thread-dump-series);
  - running read-only commands on a build agent through the
    [agent terminal](references/agents.md#searching-on-the-agent-itself);
  - taking a [thread dump of a build agent](references/slow-build.md#agent-thread-dumps);
  - interrupting [one long-running HTTP request](references/http-threads.md#interrupting-a-long-running-request), named by its
    request id.

  The first four and the request interrupt are the only commands run without `TEAMCITY_RO=1`. The agent thread dump is a
  `GET` request that the read-only mode does not stop, so only the user's agreement guards it.
- **Internal properties and thread pools only with the TeamCity team.** Do not suggest adding,
  changing or removing an internal property, or resizing any of the server's thread pools and
  executors — through internal properties, `server.xml` or otherwise — on your own. Many of them
  trade one problem for another: a bigger pool usually moves the bottleneck, often to the database.
  Report what you found with the evidence, and tell the user to confirm such a change with the
  TeamCity team (JetBrains support) first. This holds even when a workaround in an issue or on the
  internet names the property. The one exception is the documented properties for
  [periodic thread dumps](references/saved-thread-dumps.md#periodic-thread-dumps-set-up-through-internal-properties)
  and the configuration parameter for the
  [build chain optimization log](references/build-chain-optimization.md#turning-on-the-optimization-log),
  which exist for collecting diagnostics.
- **Version first.** Fetch the server version before anything else (see
  [First checks](references/connecting.md#first-checks)). Endpoints, metrics
  and log messages differ between versions. If an endpoint returns `404`, treat it as "not
  available in this version", not as an error in the server. Read the documentation of that
  version too (see [TeamCity documentation](references/documentation.md#teamcity-documentation)).
  Compare it with the releases in <https://www.jetbrains.com/teamcity/update.xml>: when the server
  has a problem and is not on the latest release, check in the tracker whether a newer release fixes
  it, and suggest the upgrade only if an issue matches (see
  [Fixes released after the server's version](references/known-issues.md#fixes-released-after-the-servers-version)).
  `update.xml` also lists security patches: if a patch is meant for the server's build but is not
  installed as a plugin on every node, warn the user at the top of the findings (see
  [Security patches](references/security.md#security-patches)).
- **Secrets stay out of the output.** JVM system properties, environment variables, server logs and
  configuration files can contain passwords, tokens and connection strings. Redact values that look
  like credentials before showing or quoting them. Never ask the server to decrypt or unscramble a
  value. Nothing that identifies the installation goes to an outside service either, such as the
  [TeamCity tracker](references/known-issues.md#known-issues-in-the-teamcity-tracker) or the
  [knowledge base](references/knowledge-base.md#the-teamcity-knowledge-base).
- **Snapshots lie.** A single thread dump, metrics read or queue size is one instant. Sample several
  times over a few minutes before calling something stuck, growing or saturated.
- **One node at a time.** In a multi-node setup each node answers for itself: logs, thread dumps,
  JVM data and metrics come from the node that served the request. Find the nodes first and route
  each request to the node you mean (see [Multi-node setups](references/connecting.md#multi-node-setups)).
- **Never guess; cross-check.** A diagnosis chains many inferences, and one wrong link invalidates
  the conclusion.
  - Confirm a finding with a second source before relying on it: a time from a log with a metric or
    a thread dump from the same minutes, a "stuck" thread with more dumps.
  - Say when something is an assumption, not a fact — for example *"Assuming 'node 3' means
    `node-3`, …"* or *"Inference, not measured: the slow query causes the queue growth."*
  - Never make up numbers. Durations, percentages and counts must come from a measurement — a log
    line, a metric, a count over dumps — not from reasoning. If something cannot be measured with
    what is available, say so.
  - When data is missing — a log already rotated, an endpoint not available in this version, a
    permission the token lacks — name it and what it would have shown, instead of filling the gap
    with speculation.
- **Evidence first, then one archive.** When you find a problem, do not jump to a conclusion:
  gather the evidence that confirms it and rules out the alternatives, across the incident window
  and every node involved. Then offer the user to pack the evidence into a single zip — logs,
  thread dumps, all the server information, all internal properties, the single- or multi-node
  setup, and your conclusions — and to upload it to <https://uploads.jetbrains.com/> themselves. See
  [Evidence Archive](references/evidence-archive.md#evidence-archive-for-jetbrains-support).
- **User-side or server-side.** Many reported problems come from configuration: a build
  configuration, an agent requirement, a VCS root, a permission. Check those before concluding that
  the server misbehaves.
- **Always state the time zone.** Server logs and dumps use the server's local time, agent logs the
  agent's, REST dates carry an offset. Convert to one time zone before matching events, write it in
  every timeline (`14:03 UTC`, not `14:03`), and ask the user when a time they give has no time zone
  and the context does not settle it.

## Before every call

Read [Connecting through the TeamCity CLI](references/connecting.md) before the first request. In
short:

- Every REST call goes through the TeamCity CLI, read-only, with the server named explicitly:
  `TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '<path>'`. Check `webUrl` in
  `/app/rest/server` first, and again whenever an answer looks surprising.
- Check the permissions of the token, not the user's roles: a *System administrator* can hold a
  token that cannot read the logs. Ask for the missing ones before diagnosing (see
  [First checks](references/connecting.md#first-checks)).
- The commands are written for a POSIX shell. On Windows, use Git Bash or WSL if there is one. In
  Git Bash, add `MSYS_NO_PATHCONV=1` to every call: otherwise it turns paths without a query
  string, such as `/app/rest/debug/threadDump`, into Windows paths, and the server answers `404`.
  In PowerShell, set the variables as `$env:` statements, and never save output to a file with
  `>`: it corrupts downloaded zips. See [Running on Windows](references/connecting.md#running-on-windows).
- In a multi-node setup, route each node-specific call with the node cookie and check the
  `TeamCity-Node-Id` response header.
- Calls that change the server are limited to the allowed diagnostic actions in the ground rules,
  each after the user agrees.
- If the server does not answer — it is down, does not finish starting or waits on its maintenance
  page — there is no REST API. Ask the user for an archive of the logs folder and continue on it:
  see [When the Server Does Not Answer](references/server-down.md#when-the-server-does-not-answer).

## When the user brings a specific error

An error message, a log line or an exception the user pasted, or one you found yourself, is
often already known to JetBrains. Search for it every time, whatever the server's version, in this
order:

1. **Find it in the logs.** Get the full message and stack trace, the first time it appears, how
   often it repeats and on which nodes (see
   [Searching the server logs](references/searching-logs.md#searching-for-recent-errors)). A pasted
   message is often shortened, and the root cause is usually further down the stack trace.
2. **Search the tracker and the knowledge base** for the error text: the
   [TeamCity tracker](references/known-issues.md#known-issues-in-the-teamcity-tracker) and the
   [knowledge base](references/knowledge-base.md#the-teamcity-knowledge-base). First leave out
   anything specific to this server: ids, names, URLs, paths and numbers. Put the rest in quotes,
   and try a couple of phrasings. Search by the exception class and the root cause too.
3. **Match the results to the evidence.** For a tracker issue, compare its `Fix versions` with the
   server's version (see [Reading the result](references/known-issues.md#reading-the-result)). For
   an article, compare its conditions and version with what the logs show. Say which parts match;
   a similar title alone does not make it the cause.
4. **Report.** Give the matching issues and articles with their links, and what follows from them:
   a version to upgrade to that has the fix, a workaround to confirm with the TeamCity team, or a
   configuration change. If nothing public matches, say so and go on with the diagnostics (see
   [When nothing matches](references/known-issues.md#when-nothing-matches)).

## Keep this skill current

This skill changes often: new checks, corrected commands, gotchas found in real investigations.
Check once at the start of every diagnostics session, before the first request to the server, and
tell the user what you found. Never update anything yourself — the update is the user's.

- **The TeamCity CLI, whichever way the skill was installed.** Run `teamcity --version` first; it
  prints `teamcity version <x.y.z>`. The skill needs **1.9.1 or later**: older releases lack
  commands and options it uses, `teamcity update --check` among them. If the version is older, stop
  and ask the user to update the CLI, and wait until they confirm:

  | Installed with | Update command |
  |---|---|
  | Homebrew | `brew upgrade jetbrains/utils/teamcity` |
  | the install script | `curl -fsSL https://jb.gg/tc/install \| bash` again |
  | winget | `winget upgrade JetBrains.TeamCityCLI` |
  | anything else | see the [TeamCity CLI documentation](https://jb.gg/tc/docs) |

  If the user cannot update, go on with the installed CLI, and say in your findings that commands
  it does not know were skipped.
- **Installed through the TeamCity CLI** (the skill file is a short stub that runs
  `teamcity skill guide teamcity-diagnostics`): the guide comes from the `teamcity` binary, so the
  skill is as new as the CLI. With CLI 1.9.1 or later, run `teamcity update --check`; it only
  reports and never installs. If a newer release exists, suggest that the user runs
  `teamcity update` and then `teamcity skill update teamcity-diagnostics`.
- **Installed as the Claude Code plugin or copied by hand** (the full skill is on disk): compare the
  `version:` at the top of this file with the latest one in the repository:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/JetBrains/teamcity-skills/main/skills/teamcity-diagnostics/SKILL.md \
    | sed -n 's/^version: *//p' | head -1
  ```

  If it is newer, suggest that the user updates the `teamcity` plugin from the `/plugin` menu, or
  copies `skills/teamcity-diagnostics` again from <https://github.com/JetBrains/teamcity-skills>.

If the check fails (no network, the command is missing) or the user prefers to go on, continue with
the installed version. Either way, state the skill version you worked with in your findings.

## Where to look

Read only the reference the problem needs. Each covers one area and links to the others it relies on.

| Problem or task | Reference |
|---|---|
| Setting up the CLI, permissions, the server and node to talk to, a proxy in front | [connecting.md](references/connecting.md) |
| The server is down, does not start, or waits on its maintenance page | [server-down.md](references/server-down.md) |
| Which REST endpoints exist, which permission each needs, which never to call | [rest-api.md](references/rest-api.md) |
| Downloading logs and other server files | [server-files.md](references/server-files.md) |
| Which log file to read, on which node, how far back it goes | [server-logs.md](references/server-logs.md) |
| Finding errors, noisy categories, slow queries, long-running threads, logged durations | [searching-logs.md](references/searching-logs.md) |
| The logs do not have enough detail | [logging-presets.md](references/logging-presets.md) |
| The server's own metrics | [server-metrics.md](references/server-metrics.md) |
| The server is slow, hangs or uses too much CPU — where to start | [performance.md](references/performance.md) |
| Reading thread dumps, thread names, taking a series | [thread-dumps.md](references/thread-dumps.md) |
| Thread dumps the server saved itself | [saved-thread-dumps.md](references/saved-thread-dumps.md) |
| Memory, garbage collection, code cache, class histogram | [memory.md](references/memory.md) |
| Pages and the REST API are slow, all HTTP threads busy, heavy automation | [http-threads.md](references/http-threads.md) |
| The UI is slow for a user: the browser, the network or the server; matching a HAR with thread dumps | [slow-ui.md](references/slow-ui.md) |
| Builds do not start, the queue grows | [build-queue.md](references/build-queue.md) |
| One build or configuration is slow | [slow-build.md](references/slow-build.md) |
| Running builds hang, agents lose the connection | [hanging-builds.md](references/hanging-builds.md) |
| Agent-side problems, agent logs, commands on an agent | [agents.md](references/agents.md) |
| Changes are detected late, Git is slow | [git.md](references/git.md) |
| Third-party plugins as a cause | [plugins.md](references/plugins.md) |
| Corrupted build logs | [corrupted-build-logs.md](references/corrupted-build-logs.md) |
| A build, its artifacts or other data are not cleaned up | [cleanup.md](references/cleanup.md) |
| A build chain runs its dependencies again instead of reusing existing builds | [build-chain-optimization.md](references/build-chain-optimization.md) |
| Settings changed on one node do not reach the others | [diagnostics-page.md](references/diagnostics-page.md) |
| Security: known vulnerabilities in the version, missing security patches, the custom encryption key — check on every server | [security.md](references/security.md) |
| Internal properties, database and JVM settings the server started with | [startup-configuration.md](references/startup-configuration.md) |
| The problem started after an upgrade; downgrading | [upgrades.md](references/upgrades.md) |
| Is it a known issue, is it fixed | [known-issues.md](references/known-issues.md) |
| Has JetBrains support seen this error or symptom before, what solved it | [knowledge-base.md](references/knowledge-base.md) |
| Is there a newer release, does it fix the problem | [known-issues.md](references/known-issues.md#fixes-released-after-the-servers-version) |
| A problem is found: gathering the evidence and packing it with the conclusions into one zip for JetBrains | [evidence-archive.md](references/evidence-archive.md) |
| Reporting the problem and sending logs, dumps or other large files to JetBrains | [known-issues.md](references/known-issues.md#sending-diagnostic-files-to-jetbrains) |
| Which documentation to read | [documentation.md](references/documentation.md) |
