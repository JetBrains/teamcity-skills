# Thread dumps

## Reading thread dumps

**Read the header and the footer first.** Besides the threads, a TeamCity thread dump records the
state of the server at that moment.

At the top:

- for a dump the server saved itself, the reason — for example `Request processing time (40000 ms)
  exceeded for the following thread:` and the thread it means;
- the TeamCity edition, version and build, and when the server started;
- the operating system, the user the server runs as, and the time zone;
- the Java version and the JVM parameters, including `-Xmx`;
- the database type;
- the time the dump was taken.

At the bottom:

- `Server statistics:` — running builds and registered agents;
- `Memory usage:` — every JVM memory pool with used, committed and maximum size and the used share;
  the `Old Gen` pool near its maximum means the heap is nearly full, a `CodeHeap` pool (or
  `Code Cache`) near 100% means the [code cache](memory.md#code-cache) is full;
- `Nodes configuration:` — every node with its role (main or secondary), id, responsibilities, last
  activity and online status. The node that took the dump is marked `{Current node}`: use it to know
  which node a dump belongs to, and to spot nodes that are offline;
- `CPU statistics:` — available processors (cores), load average, overall CPU usage of the machine
  and CPU usage of the TeamCity process;
- `Last full GC was finished <time> ago, took <duration>, freed <size>` — when the last full garbage
  collection happened; see [Garbage collection](memory.md#garbage-collection);
- `Dump taken in <time>` — a dump that took seconds itself means the server was under heavy load.

Compare these across a series of dumps: memory climbing towards its maximum, CPU staying high, or a
node going offline over the same minutes is often the context the threads alone do not give.

### Database connections

**Check the database first.** A thread that holds a database connection carries
`DB connection acquired in <n>ms` in its name: how long it waited to get that connection from the
pool. The suffix stays in the name until the thread releases the connection, so every dump shows
it for all threads working with the database at that moment.

- Up to 10 ms is normal. **Anything above 10 ms needs attention.**
- Slow database access is one of the most common causes of a slow TeamCity: almost every page,
  build start and change check goes to the database. When many threads show high values, look for
  the cause on the database side before anything else.

Scan all downloaded dumps at once:

```bash
# distribution of acquire times across all dumps, worst first
grep -ho 'DB connection acquired in [0-9]*ms' threadDumps-*/*.txt \
  | grep -o '[0-9]*' | sort -n | uniq -c | sort -k2 -n -r | head -20
# dumps with any acquire time above 10 ms
grep -lE 'DB connection acquired in ([1-9][0-9]{2,}|[2-9][0-9]|1[1-9])ms' threadDumps-*/*.txt
```

How to read what you find:

- A single high value among normal ones can be a new connection being opened. A pattern across
  many threads and many dumps is the signal.
- High acquire times on many threads at once mean the pool cannot hand out connections fast enough.
  Either all connections are busy — look at what the threads holding them do; long waits inside the
  database driver (`com.mysql.*`, `org.postgresql.*`, `com.microsoft.sqlserver.*`, `oracle.jdbc.*`)
  reading from a socket mean the database answers slowly — or the database or the network to it is
  slow to respond at all.
- Corroborate it: dumps saved with the `dbPoolExhausted` or `dbLockWaitTimeout` reason, slow
  transaction warnings in `teamcity-sql.log`, and the `database_connections_*` metrics in
  `/app/metrics` (active connections, and acquire count and total time: the difference of the total
  time divided by the difference of the count between two reads is the average acquire time).
- Report it as a database latency problem, and suggest the user check the database server's load,
  disk and the network latency between TeamCity and the database. For the queries themselves, the
  `debug-sql` [logging preset](logging-presets.md#debug-logging-presets) is the next step.

## Working with many dumps

One dump is one instant, and two or three cannot tell a thread stuck for 30 seconds from one stuck
for 30 minutes. Plan for **20–50 dumps** spanning the problem: every dump for a window of a few
minutes, an even sample (every 2nd, 5th, ...) for longer windows, and always the first and last dump
of the window, to see whether the state started before or lasted beyond it.

What to look for across them:

- **Stuck:** the same stack, waiting on the same lock or monitor, with the same task in the thread
  name, over many consecutive dumps. The longer the run, the surer the call.
- **Slow but moving:** the same task across dumps while its stack changes — it is making progress,
  slowly. Read its age from the outermost operation in the
  [thread name](#what-a-thread-is-working-on-its-name).
- **Saturated pool:** every thread of a pool busy in every dump, and the same tasks staying. A pool
  whose threads take different tasks between dumps is busy but healthy.
- **Lock contention:** many threads `BLOCKED` on one monitor, and a single `RUNNABLE` thread holding
  it. That thread is the one to report.

**Where a thread spends its time.** For "where does this one thread spend its time over this window",
each dump is one sample: find the thread in every dump, classify it by the topmost frame that matters
(match a frame that proves the slow path runs, not just a class name, which may also match a cheap
early exit), and count. The count times the interval between dumps is the time per code path, and the
counts should add up to the whole window — if not, the classification misses something. This is
coarse, with an error of about one interval per category. When the component logs its own durations
(see [Durations the server logs itself](searching-logs.md#durations-the-server-logs-itself)), those are exact and
come first.

To pick the dumps of a window, compare the time in the file name (`HH.mm.ss`) against the window's
start and end, instead of writing a pattern for it: a pattern that looks right easily takes a minute
too many at a boundary.

## What a thread is working on: its name

TeamCity renames its threads while they work, so a thread name often says *what* the thread is busy
with, and *for which* build, build configuration, project or VCS root. Use the names to turn "many
threads are busy" into "many threads are busy with this configuration".

A renamed thread starts with `TC:`, then one or more operations, each with the time it started,
separated by `;`, and finally the original name of the thread pool:

```
"TC: 23:50:52 Starting build #17 {build id=8310, buildTypeId=MyProject_Build}; 23:50:52 Task: '...'; Normal executor 1"
```

- The innermost (most recent) operation comes first, the outer ones follow.
- The time is when that operation started, in the server's local time. The dump's own timestamp
  minus this time is how long the thread has been at it — the cheapest stuck-thread signal in a
  single dump.
- **Measure a task by its outermost operation, not the innermost one.** A long task runs many short
  steps one after another, so the first operation and its time change from dump to dump. That is the
  task moving on to its next step, not the task restarting or finishing. The start time of the
  outer operation, which stays the same across the dumps, is how long the task has really been
  running. Only when the outer operation's start time changes, or it disappears from the thread
  name, has the task ended.
- Busy HTTP threads carry the request instead; see [All HTTP Threads Busy](http-threads.md#all-http-threads-busy).

The entities appear in fixed forms:

| In the thread name | Entity | Look it up with |
|---|---|---|
| `#<number> {build id=<id>, buildTypeId=<external id>}`, `build with id <id>` | build | `/app/rest/builds/id:<id>?fields=id,number,state,buildType(id,name,projectName),agent(name)` |
| `<Project :: Configuration> {id=<external id>/<internal id>}`, `buildTypeId=<external id>` | build configuration | `/app/rest/buildTypes/id:<external id>`, or `/app/rest/buildTypes/internalId:<internal id>` for ids like `bt123` |
| `<Project full name> {id=<external id>/<internal id>}` | project | `/app/rest/projects/id:<external id>`, or `/app/rest/projects/internalId:<internal id>` for ids like `project12` |
| `{instance id=<id>, parent internal id=<id>, parent id=<external id>, ...}` | VCS root instance and its VCS root | `/app/rest/vcs-root-instances/id:<id>`, `/app/rest/vcs-roots/id:<external id>` |
| `Executing <trigger> of <Project :: Configuration> {id=<external id>/<internal id>}` | a build trigger being processed, and its build configuration | the build configuration, as above |
| `Processing <n> branches` | the VCS trigger going through the branches of a configuration; read it with the outer operation that names the configuration | — |
| `Calculate changes build type: <id>, promotion id: <id>, build id: <id>, branch: <name>, ...` | computing the changes of a build: build configuration (often the internal id), build and branch | the build configuration and the build, as above |
| `user with id=<id>`, often after `authenticated as` | the user a request or an action runs for | `/app/rest/users/id:<id>?fields=id,username,name` — needs *View all registered users*, see [Who sends the requests](http-threads.md#who-sends-the-requests) |
| `Running child process: git ...` and similar | a command the server runs, for example a Git fetch | — |

Count which entities the busy threads are working on, across all downloaded dumps:

```bash
# builds
grep -h -o -E '\{build id=[0-9]+, buildTypeId=[^},]+' threadDumps-*/*.txt | sort | uniq -c | sort -rn | head -20
# build configurations, in all three forms: buildTypeId=..., build type: ..., and {id=<external>/<internal>}
grep -h -o -E 'buildTypeId=[^},]+|build type: [^,]+|\{id=[^/},]+/bt[0-9]+\}' threadDumps-*/*.txt \
  | sort | uniq -c | sort -rn | head -20
# VCS roots
grep -h -o -E 'parent id=[^},]+' threadDumps-*/*.txt | sort | uniq -c | sort -rn | head -20
```

A single configuration, project or VCS root behind many busy threads, or behind the threads that
stay busy across dumps, is the lead: report its name and id, and what its threads do. Thread names
can contain repository URLs and command lines; redact credentials in them, and keep these names to
the conversation with the user.

## Thread dump series

The server saves thread dumps on its own only at moments it recognizes as trouble (see
[Thread dumps saved by the server](saved-thread-dumps.md#thread-dumps-saved-by-the-server)). When those dumps do not
cover the problem — the slowness does not trigger them, they are too few, or they miss the moment —
have the server save a series itself: a given number of dumps, a fixed delay apart, all with one
name suffix. This is the *Save thread dumps* button in
*Administration → Diagnostics → Troubleshooting*.

A series beats calling `/app/rest/debug/threadDump` in a loop: the server takes the dumps on
schedule without depending on the connection, the dumps stay on the server next to the automatic
ones, and the suffix makes them easy to find. Each dump briefly pauses the server, so ask the user
first and say how many dumps, how far apart, and on which node. With the user's agreement:

```bash
TEAMCITY_URL=<server-url> teamcity api '/admin/diagnostic.html?actionName=threadDump&threadDumpPath=slow-ui&numberOfThreadDumps=30&delayBetweenThreadDumps=10000' \
  -X POST -i -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>'
```

- `threadDumpPath` is the suffix: letters, digits, `-`, `_` and spaces only. Name it after the
  problem so the files are easy to tell apart.
- `numberOfThreadDumps` must be more than 1 and `delayBetweenThreadDumps` more than 0, otherwise
  the server saves a single dump. At most 1000 dumps.
- `delayBetweenThreadDumps` is in **milliseconds**. 5–10 seconds apart over a few minutes suits
  most slowness; shorter delays for problems that last seconds.
- A series longer than 30 seconds runs in the background: the request returns at once and the
  dumps keep coming. Wait for the series to finish before downloading.
- The cookie picks the node; leave it out in a single-node setup and check the
  `TeamCity-Node-Id` response header otherwise. If the request fails, ask the user to press
  *Save thread dumps* on that node and enter the same values.
- Start the series while the problem is happening, or ask the user to reproduce it during the
  series.

The files are `logs/threadDumps-<yyyy-MM-dd>/<yyyy-MM-dd>_<HH.mm.ss>-<suffix>-<n>.txt`, numbered
from 1. Download them with the `archived` request and `pattern:threadDumps-*/*-<suffix>-*`.

The server keeps at most 300 dump files by default, and a long series pushes the oldest out. If
automatic dumps from an earlier incident still matter, download them before starting a series.
