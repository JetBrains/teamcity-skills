# Memory

## Garbage collection

A full garbage collection stops the whole server while it runs, so frequent or long full
collections look like freezes: requests hang, agents time out, everything resumes at once. A GC log
is often not enabled, but TeamCity reports full collections itself:

- **At the bottom of every thread dump:** `Last full GC was finished <time> ago, took <duration>,
  freed <size>`, and, when there were several in the last minute, `In previous 1 minute full GC was
  fired <n> times, consuming <time> and freeing <size> in total`. No such line means no full
  collection since the server started — the normal state.
- **In `teamcity-diagnostics.log`:** `Full GC finished, took <duration>, freed <size>, caused by
  <cause>` for every full collection longer than 3 seconds, and `For the last one minute time in GC
  exceeded <n>% threshold ...` when collections take a large share of the time.

```bash
grep -h -E 'Last full GC was finished|In previous 1 minute full GC' threadDumps-*/*.txt | sort | uniq -c | head -20
grep -h -E 'Full GC finished|time in GC exceeded' teamcity-diagnostics.log* | cut -c1-250
```

How to read them:

- A full collection now and then that frees a lot is harmless.
- Full collections several times a minute, each freeing little, mean the heap is full of objects
  that are still in use: the heap is too small for the load, or something holds on to memory. Check
  the heap against `-Xmx` (in the [dump header](thread-dumps.md#reading-thread-dumps) and in
  [Server Metrics](server-metrics.md#server-metrics)), then take a [class histogram](#class-histogram) to see what
  fills it.
- A long full collection (seconds) at the time a freeze was reported explains the freeze. Match
  the times — the thread dump line gives the time relative to the dump, the log line an absolute
  time.
- If the JVM parameters do enable a GC log (`-Xlog:gc` or `-Xloggc`), it has the full detail; see
  [Files not in this table](server-logs.md#which-log-to-read).

## Code cache

The JVM compiles frequently used code into its code cache. When the cache fills up, the JVM stops
compiling, more and more code runs interpreted, CPU usage climbs and the whole server slows down —
with no error in the TeamCity logs and with plenty of free heap. Check it whenever the server is slow
and CPU is high:

- **Thread dump footer**, `Memory usage:` — the code cache pools: `CodeHeap 'non-nmethods'`,
  `CodeHeap 'profiled nmethods'` and `CodeHeap 'non-profiled nmethods'` (a single `Code Cache` pool on
  older Java versions). Any of them at or near 100% `used/max` is the problem.

  ```bash
  # the fullest code cache pools across the dumps, highest share first, with the dump they come from
  grep -H -o -E "(CodeHeap '[^']+'|Code Cache):.*used/max = [0-9.]+%" threadDumps-*/*.txt \
    | sed -E 's/: used = .* used\/max = / /' | awk '{print $NF+0, $0}' | sort -rn | cut -d' ' -f2- | head -20
  ```

- **`catalina.out`** — the JVM's own warning: `CodeCache is full. Compiler has been disabled.`
  followed by `Try increasing the code cache size using -XX:ReservedCodeCacheSize=`.
- **[Server Metrics](server-metrics.md#server-metrics)** — `jvm_memory_used_bytes` and `jvm_memory_max_bytes` with
  `area="nonheap"` and an `id` naming a code cache pool, read with `experimental=true`.

In the cases seen so far the pools were around 90% full or more when the slowdown happened — for
example `profiled nmethods` at 88% and `non-profiled nmethods` at 95%.

**What size the server has.** Add up the `max` of the three `CodeHeap` pools in a dump: that is the
reserved code cache. About 240 MB is the JVM's default, about 640 MB is what TeamCity sets.

Since TeamCity 2022.04.4 the server's start scripts add `-XX:ReservedCodeCacheSize=640M` themselves
(through `JDK_JAVA_OPTIONS`) unless `TEAMCITY_SERVER_OPTS` or `TEAMCITY_SERVER_MEM_OPTS` already
sets it. So a small code cache today usually means one of:

- the server is not started with TeamCity's scripts — a custom service, a container entry point or
  a separately installed web server — so nothing adds the option;
- `TEAMCITY_SERVER_OPTS` or `TEAMCITY_SERVER_MEM_OPTS` sets a smaller value, often copied from older
  instructions, which then wins;
- the version is older than 2022.04.4;
- the server is so large that even 640 MB fills up.

Look for the option in the JVM parameters of the [startup log](startup-configuration.md#internal-properties) or the
[dump header](thread-dumps.md#reading-thread-dumps), and for the JVM's `Picked up JDK_JAVA_OPTIONS: ...` note in
`catalina.out`. If the cache is full and smaller than 640 MB, recommend
`-XX:ReservedCodeCacheSize=640M` in `TEAMCITY_SERVER_OPTS` — or removing the smaller value — and a
restart, as in [TW-76238](https://youtrack.jetbrains.com/issue/TW-76238); the change and the
restart are the user's. If it is full at 640 MB or more, report it and let the user take it to the
TeamCity team. The memory settings of the version's
[documentation](documentation.md#teamcity-documentation) (`configure-server-installation.html`) give the
recommended values.

## Class histogram

The quick overview of memory use: a table of classes with their instance count and total bytes,
largest first. It is the same data as `jmap -histo`, taken by the server itself. Available from
TeamCity 2026.2, and only when the JVM supports it; on older versions skip to asking whether
support wants a memory dump.

Take one when memory use is high or GC is busy and you need to know what fills the heap. It
briefly pauses the server, so ask the user first, like a [logging preset](logging-presets.md#debug-logging-presets)
switch, and do not take more than one every few minutes. With the user's agreement:

```bash
TEAMCITY_URL=<server-url> teamcity api '/admin/diagnostic.html?actionName=classHistogram' -X POST -i \
  -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>'
```

The cookie picks the node whose memory you want; leave it out in a single-node setup and check
the `TeamCity-Node-Id` response header otherwise. If the request fails, ask the user to press
*Save Class Histogram* in *Administration → Diagnostics → Troubleshooting* on that node.

- The file lands next to the thread dumps:
  `logs/threadDumps-<yyyy-MM-dd>/<yyyy-MM-dd>_<HH.mm.ss>-classHistogram-manual.txt`, and
  `teamcity-server.log` gets `Class histogram captured in ... and saved to file ...`. Download it
  with the `archived` request and `pattern:threadDumps-*/*classHistogram*`.
- Files ending in `-classHistogram-memoryMonitor.txt` were taken automatically on high memory use.
  This is off unless an administrator set the `teamcity.memoryUsageMonitor.classHistogram`
  internal property. Look for them before taking a new one.
- The header says how it was captured. By default it counts all objects, including garbage not yet
  collected, so the totals can exceed what is really in use.
- One histogram shows what is large; two taken some minutes apart show what grows. A class whose
  count keeps rising while load stays the same points at a leak.
- Read the top 20 or so entries. Generic classes such as `byte[]`, `String` or `HashMap` are
  always near the top; look for the TeamCity or plugin classes among them, and for counts that are
  out of proportion to the server's size (projects, build configurations, agents, running builds).

## Memory dump

Do not take one, and do not suggest one as a routine step. A memory dump pauses the server for a
long time, writes a file as large as the heap, contains everything in memory — including
passwords and tokens — and needs a profiler and knowledge of TeamCity internals to analyze. When
the class histogram and logs do not explain a memory problem, tell the user that the next step is
a memory dump for JetBrains support, taken at a quiet time. How to send such a large file is in
[Sending diagnostic files to JetBrains](known-issues.md#sending-diagnostic-files-to-jetbrains).
