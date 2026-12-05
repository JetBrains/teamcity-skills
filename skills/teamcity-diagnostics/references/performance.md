# Performance and Memory Analysis

Thread dumps, class histograms and memory dumps are for deeper analysis. Reach for them only after
the lighter sources — metrics, health items, the build queue and the logs — show that the server
is slow, hangs or runs out of memory, and you need to know *what* it is busy with or *what* fills
the memory. Go one step down the list at a time:

| Step | Source | Answers | Cost |
|---|---|---|---|
| 1 | `/app/metrics`, `/app/rest/health`, `teamcity-diagnostics.log`, `teamcity-server.log`, `catalina.out` | Is memory high, is GC busy, did `OutOfMemoryError` happen, is the server slow? | None. |
| 2 | Thread dumps: first those the server saved itself, then a [thread dump series](thread-dumps.md#thread-dump-series) | What the server is doing: stuck, waiting, or busy threads. | A short pause per dump. |
| 3 | Class histogram | Which classes hold the memory: instance count and bytes per class. | A pause that grows with the heap size. |
| 4 | Memory dump | Who holds the memory and why: the full object graph. | Pauses the server for a long time, writes a file as large as the heap, needs a profiler to analyze. |

## High CPU usage

When the server's CPU usage stays above about 80% for minutes, find out what uses it. Do it while
it happens: the dumps from a calm moment show nothing.

**1. Take a few dumps right away,** from the node with the high CPU: five, five seconds apart, are
enough to start with (use a [thread dump series](thread-dumps.md#thread-dump-series) for a longer
window).

```bash
for i in 1 2 3 4 5; do
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/debug/threadDump' --raw \
    -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>' > cpu-dump-$i.txt
  sleep 5
done
```

**2. Is it TeamCity?** The bottom of every [thread dump](thread-dumps.md#reading-thread-dumps)
shows `Available processors`, `Overall CPU usage` (the whole machine) and
`TeamCity process CPU usage` (the server process, as a share of the whole machine — all cores
together). [Server Metrics](server-metrics.md#server-metrics) has `cpu_usage_process` over time. When
the machine is busy but the TeamCity process is not, the CPU goes to another program on the same
machine — an agent, the database, a backup or antivirus scan — and the cause is outside TeamCity.

Not always, though: the processes the server starts itself — `git` most often — are separate
programs too, so their CPU counts in `Overall CPU usage` but not in `TeamCity process CPU usage`.
Each one shows in the dump as a thread named `Running child process: <command>`. Count them per
dump; a gap that grows and shrinks with that count is the server's own work:

```bash
grep -c '^"TC: .*Running child process:' cpu-dump-*.txt
```

**3. Rule out the two JVM causes.** Both make the CPU high without any TeamCity code being
at fault, and both are quick to check in the dumps and the logs:

- **A full code cache.** When the JVM's code cache fills up, it stops compiling and runs more and
  more code interpreted, many times slower: the same work takes much more CPU, and the server slows
  down. The threads look busy with their usual work, so counting them does not reveal it. Check
  the `CodeHeap` pools in the dump footer and `CodeCache is full` in `catalina.out` — see
  [Code cache](memory.md#code-cache).
- **Garbage collection running all the time.** When the heap is nearly full, the JVM collects over
  and over and its collector threads take the CPU. They do not appear in a thread dump, so the
  server's own threads look mostly idle. Check the `Last full GC` and `In previous 1 minute full GC
  was fired ...` lines in the dump footer, `For the last one minute time in GC exceeded ...` and
  `Full GC finished` in `teamcity-diagnostics.log`, and the heap use against `-Xmx` — see
  [Garbage collection](memory.md#garbage-collection).

  With a concurrent collector — `-XX:+UseZGC` in the JVM parameters of the dump header — none of
  these show it: the collector works in the background, with no full collections and almost no
  pauses, while its threads still take CPU. Measure it from two reads of
  [the metrics](server-metrics.md#server-metrics) instead: the increase of
  `jvm_gc_concurrent_phase_time_sum` (seconds, summed over its lines) divided by the seconds between
  the reads is the share of time a background collection was running. Close to 1 or above means
  the collector never rests; with the heap near `-Xmx`, that is the cause.

  ```bash
  # two reads of the node's metrics, 60 seconds apart; the labels contain spaces, so take the last field
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/metrics?experimental=true' --raw -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>' > gc-1.txt
  sleep 60
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/metrics?experimental=true' --raw -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>' > gc-2.txt
  for f in gc-1.txt gc-2.txt; do grep '^jvm_gc_concurrent_phase_time_sum' "$f" | awk '{s += $NF} END {print s}'; done \
    | paste -sd' ' - | awk '{printf "background GC running %.0f%% of the time\n", ($2 - $1) / 60 * 100}'
  ```

If either one is the case, it is the cause to report; look further only if fixing it would not
explain all of the CPU.

**4. Count the threads that are really working.** A thread uses CPU when it is `RUNNABLE` and runs
code — not when it waits on a lock or in a queue, and not when it is `RUNNABLE` only because it sits
in a native wait for the network, a file or a child process. Dumps from the REST API also show some
waiting threads as `RUNNABLE` with `Object.wait0` or `Unsafe.park` on top — the idle
*Agent messages processing* threads, for example — so those count as waiting too. Save this script
as `busy-threads.awk`; it reads both the saved dumps and the dumps from the REST API:

```awk
function flush() { if (state == "RUNNABLE" && top != "" && top !~ IDLE) { busy++; if (TOP) print FILENAME ": " top } state=""; top="" }
BEGIN { IDLE = "Net\\.(accept|poll)|NioSocketImpl\\.(read|write|accept|timedRead)|socketRead|socketWrite|socketAccept|SocketDispatcher\\.(read|write)|EPoll|KQueue|kevent|epollWait|poll0|WindowsSelectorImpl|FileInputStream\\.readBytes|RandomAccessFile\\.readBytes|FileDispatcherImpl\\.(read|write)|waitForProcessExit|ProcessImpl\\.waitFor|waitForReferencePendingList|Thread\\.dumpThreads|Thread\\.getAllStackTraces|ThreadImpl\\.dumpThreads|Object\\.wait0|Unsafe\\.park" }
FNR == 1 { if (NR > 1) { flush(); if (!TOP) printf "%s  busy=%d  cores=%s\n", prev, busy, cores } busy = 0; cores = "?"; prev = FILENAME }
/^"/ { flush(); if (match($0, /" Id=[0-9]+ [A-Z_]+/)) { s = substr($0, RSTART, RLENGTH); sub(/.* /, "", s); state = s } next }
/^   java\.lang\.Thread\.State: / { state = $2; next }
/^    at / && top == "" { top = $2; sub(/^[^\/]*\//, "", top); next }
/Available processors = / { cores = $NF }
END { flush(); if (!TOP) printf "%s  busy=%d  cores=%s\n", prev, busy, cores }
```

```bash
# per dump: working threads and the number of cores
awk -f busy-threads.awk cpu-dump-*.txt
# what the working threads run, by their top frame, across all dumps
awk -v TOP=1 -f busy-threads.awk cpu-dump-*.txt | sed -E 's/^[^:]+: //; s/\(.*//' | sort | uniq -c | sort -rn | head -20
```

**5. Compare with the cores.** At a process CPU usage of P, about P × cores threads should be working
in each dump — at 85% on 16 cores, about 14.

- **About that many, or more:** the CPU goes to Java code in those threads. Group them by top frame
  and by [thread name](thread-dumps.md#what-a-thread-is-working-on-its-name) to see which part of the
  server, which build configuration, VCS root or plugin keeps them busy. Many web threads point at
  [heavy HTTP requests](http-threads.md#all-http-threads-busy); unknown packages at a
  [plugin](plugins.md#third-party-plugins). The same frames in the same threads in every dump are
  the hot spot to report.
- **Far fewer:** the CPU goes to work the JVM does itself, which does not appear as threads in a
  thread dump — most often garbage collection running all the time (step 3). In the first minutes
  after a start, compiling code also takes CPU for a while; that is normal and passes. Otherwise
  take more dumps: a handful can miss short bursts of work.
- A full code cache does not change the count: interpreted code still runs in the server's own
  threads. That is why step 3 checks it directly.

The count is an estimate: a dump catches one instant, and a thread that is `RUNNABLE` in Java code
can still be waiting inside a library. Compare across all the dumps, not one.

