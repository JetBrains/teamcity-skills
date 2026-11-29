# Server Metrics

The server reports its own metrics in Prometheus text format. No Prometheus or Grafana is needed:
read the endpoint directly and compare snapshots.

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/metrics?experimental=true' --raw > metrics-1.txt
sleep 60
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/metrics?experimental=true' --raw > metrics-2.txt
```

- It needs the *View usage statistics* permission.
- Always add `experimental=true`: most of the useful metrics below are marked experimental and are
  left out without it.
- Each `# HELP` line describes the metric that follows. `/app/rest/server/metrics` returns the same
  as JSON.
- Each node reports its own metrics, tagged `nodeId="<node>"`. In a multi-node setup read them from
  every node, with the [node cookie](connecting.md#multi-node-setups).

## Reading the values

- **Gauges** are the current value: queue size, active connections, memory used. Read them several
  times; one snapshot can be a spike.
- **Counters and timers** add up since the server started. Only the difference between two
  snapshots means something: divide it by the seconds between them for a rate.
- Anything measured in time is written as a timer, with a `_milliseconds_count` line (how many
  times it happened) and a `_milliseconds_sum` line (the total milliseconds). The difference of
  `_sum` divided by the difference of `_count` is the average duration over that interval; the
  difference of `_sum` divided by the elapsed milliseconds is the share of wall time spent on it.

**The names depend on the version.** Servers from before late 2022 (2022.04, for example) add
`_number` to plain counts (`builds_running_number`, where newer servers write `builds_running`) and
write `_total` where newer ones write `_sum`. The names below are the current ones; match them
loosely, and look up anything missing by its description in the `# HELP` lines:

```bash
grep -E '^builds_(running|queued)(_number)?[ {]' metrics-1.txt
```

## What to look at

**Load: builds, agents, users**

| Metric | Type | What it tells |
|---|---|---|
| `builds_running` | gauge | Running builds. It can be higher than the number of agents: composite and agentless builds take no agent. |
| `builds_queued` | gauge | Build queue size. For why builds wait, see the build queue in [Health and load](rest-api.md#health-and-load). |
| `agents_connected_authorized` | gauge | Agents that can run builds. A sudden drop means agents disconnect. |
| `users_active` | gauge | Unique user sessions within the last hour. |
| `builds_hanging_count{type="normal"}`, `builds_hanging_count{type="composite"}` | gauges | Running builds that look hanging, on this node. A count that keeps growing across many builds often means agents lost their connection to the server; see [Hanging Builds](hanging-builds.md#hanging-builds). |
| `builds_started`, `builds_finished` | counters | Builds started and finished; `builds_finished` has an `interrupted` tag. Builds waiting in the queue while few start per minute means something keeps the server from starting builds. |

**JVM**

| Metric | Type | What it tells |
|---|---|---|
| `jvm_memory_used_bytes{area="heap"}` | gauge | Heap in use, one line per memory pool; add them up. Compare with the `-Xmx` in the JVM parameters of the [startup log](startup-configuration.md#server-configuration-from-the-startup-log) or of a [thread dump header](thread-dumps.md#reading-thread-dumps). Above about 80% of `-Xmx` for a long time slows the server down: recommend raising `-Xmx` (`TEAMCITY_SERVER_MEM_OPTS`); if that does not help, take a [class histogram](memory.md#class-histogram). |
| `cpu_usage_process` | gauge | CPU used by the server process, from 0 to 1 across all cores (`cpu_count`). High most of the time on a machine with enough cores: take a [thread dump series](thread-dumps.md#thread-dump-series) to see what keeps it busy. |

**HTTP**

| Metric | Type | What it tells |
|---|---|---|
| `http_requests_duration_milliseconds_count` | timer | Requests served, tagged by `clientType` (`web_ui`, `tc_agent`, and others) and `apiType` (`rest_api` and others). The rate of `apiType="rest_api"` requests from clients other than `web_ui` shows scripts and integrations using the REST API; a script sending many heavy requests is a common cause of slowness. `_sum` / `_count` gives the average request time per group. |
| `executors_tomcatHttpThreadPool_activeTasks`, `executors_tomcatHttpThreadPool_poolSize` | gauges | Busy HTTP threads, and the maximum. When busy reaches the maximum, new requests queue and the server looks unresponsive; see [All HTTP Threads Busy](http-threads.md#all-http-threads-busy). Much of the agents' polling is served outside this pool, but their artifact downloads are not. |
| `executors_tomcatHttpConnector_connectionCount`, `executors_tomcatHttpConnector_maxConnections` | gauges | Open HTTP connections, and the limit. At the limit, new connections are refused. |

**Build triggers**

| Metric | Type | What it tells |
|---|---|---|
| `build_triggers_per_type_execution_milliseconds_sum{triggerName="..."}` | timer | Time spent processing build triggers, one line per trigger type. The sum over all types is the total triggering time; its increase per second of wall time shows how busy triggering is. Triggers run in a thread pool, so compare it with `executors_triggersExecutor_poolSize` × 1000 ms per second: close to that, every trigger thread is always busy and builds are triggered late. `executors_triggersExecutor_activeTasks` and `_queuedTasks` show the same directly. The largest type is where the time goes. |
| `build_triggers_per_type_execution_milliseconds_count{triggerName="..."}` | timer | Trigger executions, one per trigger of one build configuration each time it is processed. The rate summed over all types is the triggering throughput: normally **a few hundred per second**. Much lower while the trigger threads stay busy means triggers are slow; `_sum` / `_count` per type shows which type takes longest per execution. |
| `build_triggers_scheduling_milliseconds_sum` | timer | Time spent scheduling the trigger processing itself. It should stay small next to the per-type times. |
| `build_triggers_vcsTrigger_delay_milliseconds`, `build_triggers_schedulingTrigger_delay_milliseconds` | timers | Delay between a commit (or the scheduled time) and the build being triggered; `_sum` / `_count` is the average delay. |

Servers released before mid-2024 report the total triggering time as one metric,
`build_triggers_execution_milliseconds`, instead of per type.

**Build queue**

| Metric | Type | What it tells |
|---|---|---|
| `build_queue_processing` | counter | Queued builds examined by the build queue processing. Its rate is the queue's throughput: normally **thousands of builds per second**. Much lower means the queue processing itself is slow. |
| `process_queue_milliseconds` | timer | Total time spent processing the build queue and starting builds. |
| `process_queue_parts_milliseconds_sum{part="..."}` | timer | The same split by part: `preconditions`, `compatibleAgents`, `compatibleVirtualAgents` (cloud agents), `optimization`, `startBuilds`, `startBuildsOutsideQueueLoop` and `other`. The part whose `_sum` grows fastest is where a slow queue spends its time. |
| `build_queue_incompatible` | gauge | Queued builds with no compatible agent at all, neither connected nor cloud (reported by the main node). |
| `queuedBuild_waitingTime_milliseconds_sum{reason="..."}` | timer | Waiting time of all queued builds, per wait reason: which reasons hold the queue up across the server. |
| `startingBuild_buildStartDelay_milliseconds` | timer | Time between a build leaving the queue and starting to prepare it. |

**Build log messages**

| Metric | Type | What it tells |
|---|---|---|
| `runningBuilds_numberOfUnprocessedMessages` | gauge | Messages received from agents but not processed yet, summed over all running builds. Each running build buffers up to 1000 by default, so thousands are normal on a large server. Staying near the buffer limit for long means the server does not keep up: build logs lag behind the agents, and agents have to resend messages. |
| `build_messages_processing`, `build_messages_incoming` | counters | Messages processed and received. Processing slower than incoming makes the buffer grow. |

**Database**

| Metric | Type | What it tells |
|---|---|---|
| `database_connections_active` | gauge | Connections in use. Staying at the pool size (50 per node by default, see [Database configuration](startup-configuration.md#database-configuration)) means the pool is exhausted, usually because the database is slow; expect `Database connections pool exhausted` errors. |
| `database_connections_acquire_count`, `database_connections_acquire_totalTime_milliseconds` | counters | Connections handed out, and the time spent getting them. Their differences give the average acquire time: above 10 ms needs attention (see [Reading thread dumps](thread-dumps.md#reading-thread-dumps)). |

**Multi-node events**

Nodes tell each other about changes through events stored in the database: a build queued or
started, an agent registered or removed, and so on. Each node applies them to its own in-memory
state. Read these metrics on every node; a single node can fall behind while the others keep up.

| Metric | Type | What it tells |
|---|---|---|
| `node_events_unprocessed` | gauge | Events this node has not processed yet. **Hundreds of thousands** mean the node is far behind and shows users obsolete information: a wrong number of queued builds or agents, an agent shown as connected although it no longer exists, and the like. Look at `teamcity-nodes.log` and a [thread dump](thread-dumps.md#reading-thread-dumps) of that node to see what holds the event processing up. |
| `node_events_processing_delay` | gauge | Approximate time, in milliseconds, between an event being created and this node processing it. |

**Thread pools**

`executors_<pool>_activeTasks`, `_poolSize` and `_queuedTasks` exist for many of the server's
internal thread pools. A pool whose active tasks equal its size while its queue keeps growing is
saturated; the [thread dumps](thread-dumps.md#reading-thread-dumps) show what its threads are busy with. List them
with `grep -E '^executors_.*_queuedTasks' metrics-1.txt`. Find out *why* the threads are busy; do not
suggest making the pool bigger — that is for the TeamCity team to decide (see
[Ground Rules](../SKILL.md#ground-rules)).

Always check the **normal executor**, the server's general-purpose pool. Among other things it
starts builds on agents and finishes them, so when it is saturated those operations are delayed.

| Metric | Type | What it tells |
|---|---|---|
| `executors_normalExecutor_queuedTasks` | gauge | Tasks waiting for a thread. The pool adds threads up to its maximum (50 by default) before it queues anything, so any queue means every thread is busy. It should stay near zero; a queue that grows across snapshots means the pool is saturated and builds start and finish late. Its threads are named `Normal executor <n>` in [thread dumps](thread-dumps.md#reading-thread-dumps); their thread names show which task each one runs. |
| `executors_normalExecutor_activeTasks`, `executors_normalExecutor_poolSize` | gauges | Busy threads, and the threads the pool has now. |
| `executors_normalExecutor_maxQueueCapacity`, `executors_normalExecutor_rejectsCount` | gauges | Queue limit (3000 by default), and tasks refused because the queue was full. A refused task does not run: the code that submitted it gets a `RejectedExecutionException`, which may show in `teamcity-server.log`. |

Check the **async XML-RPC pool** too when there are many agents. It processes the agents' requests
about running builds, such as build log messages and finishing builds, outside the HTTP threads, so
that many agents cannot take all of [the HTTP threads](http-threads.md#all-http-threads-busy). Its
size is fixed: as many threads as the build message processing has (one per CPU core, from 4 to 20).

| Metric | Type | What it tells |
|---|---|---|
| `executors_asyncXmlRpc_queuedTasks` | gauge | Agent requests waiting for a thread. A queue that grows across snapshots means the node does not keep up with the data coming from running builds. |
| `executors_asyncXmlRpc_activeTasks`, `executors_asyncXmlRpc_poolSize` | gauges | Busy threads, and the size of the pool. |

When the pool does not keep up, the node answers the agent with `503`, the agent sends the request
again later, and the server [saves a thread dump](saved-thread-dumps.md#thread-dumps-saved-by-the-server),
at most one every 20 seconds:

- `xmlRpcPoolQueueTimeout` — a request was not served in time (40 seconds by default).
- `xmlRpcPoolQueueOverflown` — the queue was full (300 requests by default), and the request was
  refused straight away.

Count these dumps per hour over several days. A few now and then are a short peak. Dumps all through
the working hours, day after day, are a severe case: the nodes processing data from agents do not
have the capacity for the load. First rule out a cause that slows each request down: the dumps
themselves show what the pool's threads are busy with, and a slow database or a lock makes the pool
fall behind at any size. If nothing like that shows up, report that the load needs more capacity:
a multi-node setup, or more nodes with the *Processing data produced by running builds*
responsibility (`CAN_PROCESS_BUILD_MESSAGES`, see
[Which node writes which log](server-logs.md#which-node-writes-which-log)).
