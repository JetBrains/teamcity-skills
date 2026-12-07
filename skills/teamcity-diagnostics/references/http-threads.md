# All HTTP Threads Busy

When the server is slow — pages load slowly or time out, REST calls hang — check the HTTP thread
pool early. The web server serves requests from a fixed pool of threads (200 by default). Automation
outside TeamCity — scripts, bots, dashboards, other integrations polling the REST API with heavy
requests — is a common way to fill it: every request in that pool holds a thread until it finishes,
and once all threads are busy, everything else waits.

When the complaint is about the UI, and only some users or pages are slow, see
[Slow UI](slow-ui.md#slow-ui) first: it tells the server from the network and the browser by matching
what the browser recorded with the thread dumps.

## Is the pool full

Take several [metrics](server-metrics.md#server-metrics) snapshots and compare
`executors_tomcatHttpThreadPool_activeTasks` with `executors_tomcatHttpThreadPool_poolSize`. Busy
threads at or near the pool size for minutes means requests queue up. The rate of
`http_requests_duration_milliseconds_count{apiType="rest_api"}` from clients other than `web_ui`
shows how much of the traffic is REST API automation.

## Who sends the requests

While a thread serves a request, its name describes the request, and the same description is
logged for slow requests. It has this form:

```
GET '/app/rest/builds?locator=...', from client 10.1.2.3:51234, user-agent "python-requests/2.31.0", authenticated as user with id=42, access token name: ci-bot
```

- `from client` — the client's IP address and port. Behind a proxy that passes the client address,
  the client comes first and the proxy follows in parentheses.
- `user-agent` — included for clients that are not browsers; it usually names the tool or script.
- `authenticated as ...` — the user (with the access token name when a token was used), or
  `authenticated as build with id <n>` when a build's own credentials were used — that is, a script
  running inside a TeamCity build. `no auth` means an anonymous request.

**Busy or idle.** In thread dumps, count busy HTTP workers by their stacks, not by their names:

- A busy worker that serves a web or REST request is usually renamed, as above, often starting with
  `Http RequestId: '<id>'`. Agent requests use their own names: `Request from agent <name>` and
  `XML-RPC call '<method>'`.
- An idle worker keeps its plain `http-nio-<port>-exec-<n>` name and waits in the pool's queue: its
  stack is in `ThreadPoolExecutor.getTask`, in `TaskQueue` or `LinkedBlockingQueue` `take` or `poll`.
- A worker with a plain name whose stack is anywhere else is busy too — stuck before anything renamed
  it, for example in a filter. Only its stack shows it.
- Counting `http-nio-...-exec-` threads counts the workers that exist, busy or idle: the web server
  creates them on demand and removes idle ones, so the count is not the load.
- `Thread.State` does not tell busy from idle either: idle workers wait, but so do busy ones parked
  on a database connection or a lock, and network I/O shows as `RUNNABLE`.

Agents download artifacts through the same port and pool. A burst of slow artifact downloads drains
the pool and shows up as agents losing their connection to the server.

Collect the request descriptions from two places:

- **Thread dumps** taken while the server is slow — the server's own `longRequest` dumps, or a
  [thread dump series](thread-dumps.md#thread-dump-series). Each busy HTTP thread carries the description of its
  request.
- **`teamcity-diagnostics.log`**: `Request processing took too long: <duration>, request: <description>`
  for every request slower than 40 seconds.

Group the descriptions and count them:

```bash
# which client addresses (port removed) occupy the threads or send the slow requests
grep -h -o -E 'from client [^ ,]+' threadDumps-*/*.txt teamcity-diagnostics.log* \
  | sed -E 's/:[0-9]+$//' | sort | uniq -c | sort -rn | head -20
# which user agents
grep -h -o -E 'user-agent \\?"[^"\\]*' threadDumps-*/*.txt teamcity-diagnostics.log* \
  | sort | uniq -c | sort -rn | head -20
# which users, tokens or builds they are authenticated as
grep -h -o -E 'authenticated as [^,"]+(, access token name: [^,"]+)?' threadDumps-*/*.txt teamcity-diagnostics.log* \
  | sort | uniq -c | sort -rn | head -20
# which endpoints, without the query string
grep -h -o -E "(GET|POST|PUT|DELETE) '[^'?]*" threadDumps-*/*.txt teamcity-diagnostics.log* \
  | sort | uniq -c | sort -rn | head -20
```

## Reporting it

When a few clients take most of the threads, outline them for the user: the IP address, the user
agent, the user and access token name — or the build — and the endpoints with typical parameters,
with how many threads or slow requests each accounts for.

- **Resolve the users.** Thread names and log lines name the user by id, as `user with id=<id>`.
  Collect the ids, then ask for each one:

  ```bash
  grep -h -o -E 'user with id=[0-9]+' threadDumps-*/*.txt teamcity-diagnostics.log* | sort | uniq -c | sort -rn
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/users/id:<id>?fields=id,username,name'
  ```

  This needs the optional *View all registered users* permission on the token (see
  [Set it up](connecting.md#set-it-up)). Without it the server answers `User not found` even for a user
  that exists — it does not say whether the user is missing or hidden. Then report the user by id,
  and say that an administrator can look the id up under *Administration → Users*.
- For `authenticated as build with id <n>`, find the build configuration that runs the script:
  `/app/rest/builds/id:<n>?fields=buildType(id,name,projectName)`.
- Point out what makes the requests heavy when the URL shows it: no `count:` in a locator, no
  `fields=` (so the full objects are returned), deep or unbounded locators, or the same request
  repeated in a tight loop.
- Suggest that the owner of the automation limit and narrow the requests, poll less often, and use a
  dedicated user or token so its traffic is easy to identify. Do not suggest raising the number of
  HTTP threads: with heavy requests, more threads only let them load the server and the database
  further.
- When the threads are taken by many parallel REST requests from a few users authenticated with
  access tokens, the server itself can cap them: see
  [Limiting parallel requests per user](#limiting-parallel-requests-per-user).

## Limiting parallel requests per user

Since TeamCity 2026.2.4 the server can cap how many requests one user has in progress at the same
time. A request over the cap is not processed: the server answers it with `429 Too Many Requests`,
so one user's automation cannot take the whole pool. This fits when most busy threads serve REST
requests of a few users, each with an `access token name:` in the request description, and the
automation behind them cannot be fixed quickly. It caps parallelism, not the request rate: a client
that sends heavy requests one after another is not stopped.

The cap is set through internal properties, so the [Ground Rules](../SKILL.md#ground-rules) apply:
present it to the user as an option to agree on with the TeamCity team, together with the evidence —
the users, token names and how many threads each holds — and do not pick the value yourself.

- `teamcity.http.limiter.maxParallelRequestPerUser=<n>` — the cap. Not set, or below `1`, means no
  limit, which is the default.
- `teamcity.http.limiter.dryRun=true` — the server logs the requests over the cap
  but still processes them. Turned on first, it shows who would be rejected at a given cap.

When reading the evidence:

- **Whether it is on.** Look for the properties in `config/internal.properties` (see
  [Startup configuration](startup-configuration.md)). The server reads them on every request, so a
  change takes effect without a restart.
- **What it counts.** Only requests authenticated with an access token, so the UI and other logins
  are not affected. They are counted per user, not per token — all tokens of one user share the
  cap — and per node. Anonymous requests and agent requests are never counted.
- **Rejected requests** leave a warning in `teamcity-server.log`:
  `Too many parallel requests (current: <n>, limit: <n>) from <user>`. In dry-run mode the line is
  `Detected too many parallel requests (current: <n>, limit: <n>) from <user>, not limiting because dry-run is enabled.`
- **Response headers.** `X-Rate-Limit-ConcurrentLimit` carries the cap and
  `X-Rate-Limit-ConcurrentRemaining` how many more parallel requests the user may start. A client can
  use them to slow down before it gets a `429`.

## Interrupting a long-running request

When a few requests have held their threads for a long time and the server is starving, they can be
interrupted one by one. It is relief, not a fix: the client gets an error, the automation that sent
the request will likely send it again, and the cause still needs the steps above. Ask the user
first, naming the request — its id, URL, client and user, and how long it has run.

1. **Take the request id from a thread dump of the node that serves it.** A busy HTTP worker serving
   a web or REST request is named `TC: <time> Http RequestId: '<id>'; ...`; the time is when the
   request started. Agent requests (`Request from agent ...`, `XML-RPC call ...`) carry no such id
   and cannot be interrupted this way.
2. **Send the interrupt to that same node** — requests are tracked per node, and the id means
   nothing on another one:

   ```bash
   TEAMCITY_URL=<server-url> teamcity api '/app/rest/debug/httpRequest/<id>/interrupt' -X POST -i \
     -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>'
   ```

   Check the `TeamCity-Node-Id` response header. The answer is `true` when the node had the request
   and interrupted it, `false` when it did not — the request already finished, or the call reached
   another node.
3. **Check that it worked.** Interrupting only asks the thread to stop; code that does not react to
   it — for example a thread waiting on a database query or a network read — keeps running. The
   node's `teamcity-diagnostics.log` writes `HTTP request with id '<id>' has been interrupted`, and
   `Interrupted HTTP request with id '<id>' has finished after <duration>` once the request ended. If
   that second line does not come and the thread stays in the next dump, the interrupt did not help:
   say so, and do not repeat it.

Lines `Interrupting the long running HTTP request with id '<id>' executing for <duration>` (and
`Re-interrupting ...`) in `teamcity-diagnostics.log` mean the server's automatic interrupter for
long requests is switched on there. It is off by default and controlled by internal properties; per
the [Ground Rules](../SKILL.md#ground-rules), do not suggest enabling or tuning it without the TeamCity team.

This data identifies people and machines on the user's network: show it to the user, but never send
it anywhere else.
