# Analyzing a Slow Build

When the question is about one build — or one build configuration whose builds became slow — split
its time into parts and find the part that grew. First decide whether the time goes into the build's
own work (the build steps: compiling, tests, scripts) or into what TeamCity does around it: queuing,
preparing the agent, checking out sources, resolving dependencies, publishing artifacts and
finishing. Only the second part is a TeamCity problem; for the first, tell the user which step is
slow and leave the step itself to them.

Compare with earlier builds of the same configuration that were fast: the difference is more telling
than the absolute numbers.

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/builds/id:<build-id>?fields=id,buildTypeId,number,state,status,queuedDate,startDate,finishDate,agent(id,name),queuedWaitReasons(property(name,value)),statistics(property(name,value))'
# earlier builds of the same configuration, to compare
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/builds?locator=buildType:(id:<build-type-id>),count:20&fields=build(id,number,status,queuedDate,startDate,finishDate,agent(name))'
```

## Slow to start

`startDate` minus `queuedDate` is the time the build waited. `queuedWaitReasons` breaks it down: each
reason with the milliseconds the build spent waiting for it. The same values are kept as
`queueWaitReason:<reason>` build statistics, and `TimeSpentInQueue` is the total. For a build still
in the queue, ask `/app/rest/buildQueue/id:<build-id>?fields=waitReason,queuedWaitReasons(property(name,value))`.

- Waiting for compatible or idle agents, for the limit of running builds, or for snapshot
  dependencies: the build waited for resources or other builds, not for TeamCity. When many builds
  wait, see [Builds Stuck in the Queue](build-queue.md#builds-stuck-in-the-queue). When the chain
  waited because its dependencies ran again instead of reusing existing builds, see
  [Builds Not Reused in a Build Chain](build-chain-optimization.md#builds-not-reused-in-a-build-chain).
- `Waiting for the build queue distribution process`, `Build queue synchronization delay` or
  `TeamCity server startup delay`: the server itself was slow to start the build. Look at the
  server's health at that time: [Server Metrics](server-metrics.md#server-metrics), the logs and thread dumps.

## Where the running time goes

The build statistics split the run into stages, in milliseconds:

| Statistic | Stage |
|---|---|
| `BuildDuration` | The whole run, from start to finish. |
| `BuildDurationNetTime` | Time inside the build steps only. `BuildDuration` minus this is the time TeamCity spent outside the steps. |
| `buildStageDuration:dependenciesResolving` | Downloading artifact dependencies. |
| `buildStageDuration:sourcesUpdate` | Checking out sources. |
| `buildStageDuration:toolsUpdating` | Installing tools on the agent. |
| `buildStageDuration:freeDiskSpaceRequirement` | Freeing disk space on the agent (2023.05 and later). |
| `buildStageDuration:firstStepPreparation` | Everything else before the first step. |
| `buildStageDuration:buildStep<step-id>` | Each build step. |
| `buildStageDuration:artifactsPublishing` | Publishing artifacts. |
| `buildStageDuration:buildFinishing` | Finishing the build after the last step. |

A stage that is missing did not happen in that build.

## Reading the build log

The build log shows the same stages with a timestamp on every line, and shows what happened inside
them. Download it and search it locally:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/downloadBuildLog.html?buildId=<build-id>' --raw > build-<build-id>.log
# as a zip, for large logs
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/downloadBuildLog.html?buildId=<build-id>&archived=true' --raw > build-<build-id>.zip
```

For a problem TeamCity causes, look at three places:

- **Before the first step:** from the build start to the first step starting — waiting for the agent
  to be ready, resolving artifact dependencies, checking out sources, installing tools, freeing disk
  space. A long gap between two lines here is TeamCity's time.
- **Between the steps:** compare the time a step ends with the time the next one starts. Steps
  normally follow each other within a second or two; a longer gap is TeamCity's time.
- **After the last step:** publishing artifacts, uploading the build log, and finishing. Large or
  many artifacts take time here; a long wait with no output points at the agent's connection to the
  server or at the server being slow to accept the data (see the build log message metrics in
  [Server Metrics](server-metrics.md#server-metrics)).

When the time is inside a step, name the step and its duration and compare it with earlier builds.
That is the user's build script, not TeamCity, unless the step waits on TeamCity — for example a
script calling the REST API, or a step blocked on artifact downloads.

## While the build is running

`running-info` shows the current stage and whether TeamCity thinks the build hangs:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/builds/id:<build-id>?fields=running-info(percentageComplete,elapsedSeconds,estimatedTotalSeconds,currentStageText,probablyHanging,lastActivityTime)'
```

When it sits in a stage TeamCity runs — checkout, dependency resolution, artifact publishing,
finishing — take [agent thread dumps](#agent-thread-dumps) to see what the agent is doing.

## Agent thread dumps

The *Dump threads on agent* link on the agent's page saves a thread dump of the agent process on the
agent machine. The same through the CLI:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/remoteAccess/threaddump.html?agent=<agent-id>' --raw
```

- It is one of the [allowed diagnostic actions](../SKILL.md#ground-rules): ask the user first.
- It needs a connected agent and the *Administer build agent machines* permission (or *Administer
  project agent machines* for the agent's pool).
- The answer names the file it saved on the agent:
  `<agent logs>/threadDump-<yyyy-MM-dd_HH.mm.ss>.txt`. Download it with
  `/agent/downloadLogs.html?agentName=<agent-name>&id=<agent-id>&logName=<file>`, or all at once with
  the [agent logs](agents.md#downloading-the-agent-logs).
- It shows the agent's own threads — checkout, artifact transfer, talking to the server — not the
  processes the build steps run.
- Take several, some seconds apart, as with server thread dumps: one dump is one instant.
