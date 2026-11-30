# Hanging Builds

TeamCity marks a running build as hanging when it has run well past its estimated duration (by at
least 5 minutes and 10%) and has sent nothing to the server for a long time (more than 15 minutes
and more than 20% of its run time). The detection can be turned off per build configuration, so
such builds never count.

The number of hanging builds is an important signal for the whole server, not only for single
builds: when agents lose their connection to the server, the builds on them stop reporting and the
count keeps growing.

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
  '/app/rest/builds?locator=state:running,hanging:true,defaultFilter:false,count:1000&fields=count,build(id,buildTypeId,startDate,agent(id,name,connected),running-info(currentStageText,lastActivityTime,elapsedSeconds,estimatedTotalSeconds))'
```

The `builds_hanging_count{type="normal"}` and `builds_hanging_count{type="composite"}` gauges in
[Server Metrics](server-metrics.md#server-metrics) give the same number over time, per node, for the builds that node
is responsible for. In the logs, the server writes `Updating probably hanging attribute: <build>,
hanging = true` (or `false`) to `teamcity-server.log`, and the build log gets `This build is hanging`
or `This build is not hanging anymore`.

How to read it:

- **Many builds become hanging at about the same time, across configurations and agents:** look for a
  common cause on the server side.
  - The agents lost their connection: check `connected` of the builds' agents, `teamcity-xmlrpc.log`
    on the server, and the agents' own [logs](agents.md#build-agent-logs). A network problem, a proxy or load
    balancer between agents and server, or a server too busy to answer are the usual causes.
  - The server does not keep up with the incoming build data: check
    `runningBuilds_numberOfUnprocessedMessages` and the database metrics in
    [Server Metrics](server-metrics.md#server-metrics).
  - Note the time the count started to grow and match it with the logs, metrics and the
    [thread dumps the server saved](saved-thread-dumps.md#thread-dumps-saved-by-the-server) around it.
- **The hanging builds share one agent or agent pool:** the problem is on those agents — their
  connection, disk or load.
- **One build, or builds of one configuration:** usually the build's own process waits for something.
  Look at the last lines of its [build log](slow-build.md#reading-the-build-log) and `lastActivityTime`; take
  [agent thread dumps](slow-build.md#agent-thread-dumps) if it sits in a stage TeamCity runs.
