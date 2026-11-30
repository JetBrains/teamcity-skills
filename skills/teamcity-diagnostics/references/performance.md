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
