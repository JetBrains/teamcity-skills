# Searching the server logs

## Searching for recent errors

A good first look at any problem: which errors and exceptions the server logged recently, and which
of them repeat. Download the logs — [the main logs first](server-files.md#server-files-logs-and-the-data-directory),
the others when a lead needs them — unpack them into their own empty folder, and search there:

```bash
mkdir -p logs-recent && find . -maxdepth 1 -name 'teamcity_server_logs_*.zip' -exec unzip -q -o {} -d logs-recent \; && cd logs-recent
# list the log files once; find avoids shell errors when a pattern matches nothing
logs() { find . -maxdepth 1 -type f \( -name '*.log*' -o -name 'catalina.out*' \) -print0; }

# how many errors each file has
logs | xargs -0 grep -H -c -E '^\[[^]]+\] +(\[[^]]*\] +)?ERROR +(\[[^]]*\] +)?-' | grep -v ':0$' | sort -t: -k2 -rn

# the most frequent errors, with timestamps, brackets and numbers masked so repeats group together
logs | xargs -0 grep -h -E '^\[[^]]+\] +(\[[^]]*\] +)?ERROR +(\[[^]]*\] +)?-' \
  | sed -E 's/^\[[^]]+\] +(\[[^]]*\] +)?([A-Z]+) +(\[[^]]*\] +)?- /\2 - /; s/\[[^]]*\]/[…]/g; s/[0-9]+/N/g' \
  | cut -c1-200 | sort | uniq -c | sort -rn | head -30

# the most frequent exception classes, including those in stack traces
logs | xargs -0 grep -h -o -E '\b([a-zA-Z_][a-zA-Z0-9_]*\.)+[A-Z][A-Za-z0-9_$]*(Exception|Error)\b' \
  | sort | uniq -c | sort -rn | head -30

# root causes of stack traces
logs | xargs -0 grep -h -E '^Caused by: ' | sed -E 's/[0-9]+/N/g' | cut -c1-200 | sort | uniq -c | sort -rn | head -20

# errors and warnings in one hour, for example 14:00-14:59 on 2026-11-29
logs | xargs -0 grep -h -E '^\[2026-11-29 14:' | grep -E '^\[[^]]+\] +(\[[^]]*\] +)?(ERROR|WARN) +(\[[^]]*\] +)?-'

# the full message and stack trace around one error
grep -n -A40 -F '<part of the message>' teamcity-server.log
```

**When there are no errors, look at the volume.** A server can be overloaded by work that is
logged only as `INFO`: a trigger, VCS root or plugin that runs far too often writes thousands of
ordinary lines and no error at all. Count lines per category and per message:

```bash
# lines per level and category (the category is the 30-character column; an optional [thread]
# column before or after the level is skipped)
logs | xargs -0 grep -h -E '^\[' | sed -E 's/^\[[^]]+\] +(\[[^]]*\] +)?([A-Z]+) +(\[[^]]*\] +)?- (.{30}) - .*/\2 \4/' \
  | sort | uniq -c | sort -rn | head -20
# lines per message, with brackets, braces, quotes and numbers masked so repeats group together
logs | xargs -0 grep -h -E '^\[' \
  | sed -E "s/^\[[^]]+\] +(\[[^]]*\] +)?([A-Z]+) +(\[[^]]*\] +)?- /\2 - /; s/\[[^]]*\]/[…]/g; s/\{[^}]*\}/{…}/g; s/\"[^\"]*\"/\"…\"/g; s/'[^']*'/'…'/g; s/[0-9]+/N/g" \
  | cut -c1-200 | sort | uniq -c | sort -rn | head -30
```

Compare the top categories and messages with what the server should be doing. A category that is
far ahead of the others — for example a VCS trigger category with tens of thousands of lines a day
— shows where the load comes from; then find the configurations or VCS roots behind it in the
unmasked lines and in the [thread names](thread-dumps.md#what-a-thread-is-working-on-its-name).

How to read the result:

- No errors at all does not mean no problem: run the volume counts above.
- Start with the most frequent errors and the exceptions that grew recently; a single old error is
  rarely the cause of today's problem. Compare the counts with an earlier, healthy period if the
  logs reach that far (see [How far back the logs go](server-logs.md#how-far-back-the-logs-go)).
- Repeat with `WARN` in place of `ERROR` when the errors explain nothing: retried failures, such as
  connection problems, are logged as warnings.
- `java.lang.OutOfMemoryError` anywhere, especially in `catalina.out`, outweighs everything else:
  see [Performance and Memory Analysis](performance.md#performance-and-memory-analysis).
- A frequent exception from a package you cannot place may come from a plugin: see
  [Third-Party Plugins](plugins.md#third-party-plugins).
- An exception class or error message is also the best search term for the
  [TeamCity tracker](known-issues.md#known-issues-in-the-teamcity-tracker) — without the installation's names,
  URLs or numbers.
- The timestamps are in the server's local time; the files ending in `.1`, `.2`, ... hold the older
  entries.

## Slow queries and long-running threads

Two logs record what took long, without any debug preset.

**`teamcity-sql.log` — slow database queries.** Every query that took 10 seconds or more is logged
with its duration in milliseconds, followed by the query and its parameters:

```
[2026-11-29 14:02:11,345]   INFO - jetbrains.buildServer.SQL - [23456ms] select ... from ... where ... | PARAMETERS: 42, 'abc'
```

The parameters can also follow on the next line.

A slow query that failed is logged as a warning with the duration in seconds (`[<n> s] ...`) and an
`ERROR:` line. Recent versions also log `Slow transaction detected: kind=..., duration=... ms` for
transactions longer than 5 minutes, with the code that ran them.

```bash
# the slowest queries, longest first
grep -h -o -E '\[[0-9]+ms\] .*' teamcity-sql.log* | sed -E 's/^\[([0-9]+)ms\] /\1 /' \
  | sort -rn | cut -c1-250 | head -20
# the queries that are slow most often, with numbers and string values masked
grep -h -o -E '\[[0-9]+ms\] .*' teamcity-sql.log* | sed -E "s/^\[[0-9]+ms\] //; s/'[^']*'/'S'/g; s/[0-9]+/N/g" \
  | cut -c1-200 | sort | uniq -c | sort -rn | head -20
# slow transactions
grep -h 'Slow transaction detected' teamcity-sql.log*
```

Many slow queries of all kinds at the same time point at the database server or the network to it;
one query that is always slow points at that query, often on a large table. Either way, report it
with the [database checks](thread-dumps.md#reading-thread-dumps). The logged parameters can contain the user's
data: keep them in the conversation, and never put them into a tracker search.

**`teamcity-diagnostics.log` — long-running threads.** The server watches its own threads and logs:

- `Thread dump automatically saved to file "<file>" with summary: <reason>` — a thread dump was taken
  and why. `Request processing time (40000 ms) exceeded for the following thread(s): ...` names the
  threads that ran too long; other summaries report high GC load (`For the last one minute time in
  GC exceeded ...`), an exhausted database pool, or a server that cannot shut down. Read the
  [dump](saved-thread-dumps.md#thread-dumps-saved-by-the-server) it points to.
- `Request processing took too long: <duration>, request: <description>` — one slow web request,
  with its client and user (see [All HTTP Threads Busy](http-threads.md#all-http-threads-busy)).
- `The task <task> has been accepted with delay: <duration>` — in a multi-node setup, a task waited
  more than 40 seconds before a node took it.

```bash
grep -h -E 'Thread dump automatically saved|Request processing took too long|has been accepted with delay' \
  teamcity-diagnostics.log* | cut -c1-300
```

Line up the times in both logs: long-running threads at the same moments as slow queries point at
the database.

## Durations the server logs itself

Before measuring with dumps how long something took, check whether TeamCity already logged it. Many
components measure their own work and write the result, with millisecond precision:

- phrases such as `took <n> ms`, `finished in`, `loaded in`, `completed in`, `processed <n> ... in`;
- `Event listener took <duration> to complete. Method <method> in listener <class>` in
  `teamcity-server.log` — any single event listener call that took 10 seconds or more. The class
  names the component, often a [third-party plugin](plugins.md#third-party-plugins).
- the slow requests, queries and transactions in
  [Slow queries and long-running threads](#slow-queries-and-long-running-threads).

```bash
logs | xargs -0 grep -h -E 'took [0-9]+ ?ms|finished in|loaded in|completed in|Event listener took' \
  | sed -E 's/\[[^]]*\]/[…]/g; s/[0-9]+/N/g' | cut -c1-200 | sort | uniq -c | sort -rn | head -30
```

A line like this is a direct measurement; prefer it to any estimate from dumps or metrics.
