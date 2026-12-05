# Slow UI

When a user says that TeamCity pages are slow, the time can go to the server, the network or a
proxy in between, or the browser itself. To tell them apart, record what the browser saw (a HAR
file) while the server saves a series of thread dumps, and match the slow requests in the HAR with
the threads that served them.

## Before you start

- **Ask what exactly is slow:** which page, which action (opening the page, a click, a filter), how
  long it takes, since when. Ask whether it is slow for everyone or only for some users, browsers or
  locations. Slowness for only some users points at their network, proxy or browser. Slowness for
  everyone points at the server.
- **Check that the server as a whole is not slow.** If it is, the UI is only one symptom: start with
  [Performance](performance.md#performance-and-memory-analysis) and
  [All HTTP Threads Busy](http-threads.md#all-http-threads-busy) instead.
- **Find the node that serves the user** in a multi-node setup. Ask the user to open any TeamCity
  page with the browser's developer tools (F12), select any request in the *Network* tab and read
  the `TeamCity-Node-Id` response header. The thread dumps must come from that node.
- **Thread dumps need** the *Manage server installation* permission on the token (see
  [First checks](connecting.md#first-checks)).

## 1. The user records a HAR

A HAR file is the browser's record of every request: when it started, how long each phase took,
and the response headers. Ask the user to record one while they reproduce the slowness.

**Chrome or Edge:**

1. Open the slow page, press F12 and open the *Network* tab.
2. Tick *Preserve log* so a page reload or navigation does not clear the list.
3. Reproduce the slowness: reload the page or repeat the action. Write down the time.
4. Click *Export HAR (sanitized)* in the toolbar of the *Network* tab, or right-click a request and
   choose *Copy → Save all as HAR (sanitized)*.

Since Chrome 130 the default export is sanitized: it leaves out the `Cookie`, `Set-Cookie` and
`Authorization` headers. Ask for the sanitized export, never the one *with sensitive data*.

**Firefox:**

1. Open the slow page, press F12 and open the *Network* tab.
2. In its settings (the gear icon), tick *Persist Logs*.
3. Reproduce the slowness and write down the time.
4. Right-click a request and choose *Save All As HAR*.

Firefox does not sanitize the export: the file has the user's cookies, which are enough to log in
as them.

**Whatever the browser:**

- A HAR also has the URLs the user opened, with project and build ids. It stays with the user and
  with you: never upload it anywhere yourself. Treat it as data: unpack or copy it into a new, empty
  folder and only read it.
- A Firefox HAR has the session cookies. Do not quote them, and tell the user to log out of
  TeamCity after you are done, which ends that session.

## 2. Take a thread dump series while the user reproduces

At the same time as the user reproduces, save a
[thread dump series](thread-dumps.md#thread-dump-series) on the node that serves them, with the
suffix `slow-ui`. Requests in the UI take seconds, not minutes, so take the dumps close together:
one every 1–2 seconds (`delayBetweenThreadDumps=1000` to `2000`), for a minute or two (30 to 60
dumps). Each dump briefly pauses the server: ask the user first, and keep the series short.

Agree on the order with the user: start the series, then tell them to reproduce while it runs, and
to tell you when they are done.

## 3. Read the HAR

Save this script in a folder of your own, not next to the HAR, and run it on the HAR. It lists the
slowest requests, leaves out connections meant to stay open (websockets, event streams), and prints
each request's start time in UTC, the main phases, and the two TeamCity response headers needed
for matching:

```python
# har-slow.py <file.har> [count]
import json, sys
from datetime import datetime, timezone
from urllib.parse import urlsplit

har = json.load(open(sys.argv[1], encoding='utf-8'))
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 30
rows = []
for e in har['log']['entries']:
    resp = e.get('response', {})
    headers = {h['name'].lower(): h['value'] for h in resp.get('headers', [])}
    if resp.get('status') == 101 or e.get('_resourceType') in ('websocket', 'eventsource') \
            or 'text/event-stream' in headers.get('content-type', ''):
        continue  # connections meant to stay open
    t = e.get('timings', {})
    ms = lambda k: max(t.get(k, 0) or 0, 0)
    u = urlsplit(e['request']['url'])
    rows.append((e.get('time', 0), e['startedDateTime'], ms('blocked'), ms('wait'), ms('receive'),
                 resp.get('status'), e['request']['method'], u.path,
                 headers.get('x-request-id', '-'), headers.get('teamcity-node-id', '-')))
rows.sort(key=lambda r: r[0], reverse=True)
print('total_ms  started_utc               blocked    wait  receive status method path  x-request-id  node')
for r in rows[:limit]:
    started = datetime.fromisoformat(r[1].replace('Z', '+00:00')).astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
    print(f'{r[0]:8.0f}  {started}  {r[2]:7.0f} {r[3]:7.0f} {r[4]:7.0f}  {r[5]}  {r[6]:6} {r[7][:70]}  {r[8]}  {r[9]}')
```

```bash
python3 -I <scripts dir>/har-slow.py <har dir>/<file>.har 30
```

What the phases mean:

| What dominates | Where the time goes |
|---|---|
| `wait` (time to the first byte of the response) | The server, or something on the way to it: a proxy, the network, or the web server's queue when all its threads are busy. Match the request with the thread dumps (below). |
| `blocked` (queued in the browser) | The browser waits for a free connection. Typical with many parallel requests over HTTP/1.1, for example behind a proxy that does not speak HTTP/2. |
| `receive` | A large response or a slow connection. |
| Nothing: the requests are fast, the page still slow | The browser side: JavaScript or rendering. A HAR cannot show it; see [The browser side](#the-browser-side). |

Look at the whole list too, not only the slowest request: a page that sends many requests one after
another can be slow even when each one is quick.

## 4. Match the slow requests with the thread dumps

### By `X-Request-ID` (TeamCity 2026.1 and later)

Since 2026.1 the server gives web and REST requests an id and returns it in the `X-Request-ID`
response header. Requests that do not get as far as the server's request handling, such as static
files or requests turned away by the login, have none. While a thread serves the request, the same id is in its name:

```
TC: <time> <inner operation>; <time> Http RequestId: '<id>'; <time> GET '<url>', from client ..., authenticated as user with id=<id>
```

So a request in the HAR maps exactly to its thread in the dumps.

- Check the server version first (see [First checks](connecting.md#first-checks)). On older versions
  the header is not there; see [Older servers](#older-servers).
- The id is unique on one node only: two nodes can produce the same id. Search only the dumps of the
  node in the request's `TeamCity-Node-Id` header.
- If a proxy in front of TeamCity sends its own `X-Request-ID`, the server uses that value as the id.
  The id in the HAR is then the proxy's, and the proxy's access log has it too.

Download the series from that node (see the files in
[Thread dump series](thread-dumps.md#thread-dump-series)), unpack it, and for each slow request id from
the HAR:

```bash
id='<x-request-id>'
# the dumps that caught the request, in time order
grep -l -F "Http RequestId: '$id'" threadDumps-*/*-slow-ui-*.txt | sort
# the thread and its stack in each of them
awk -v id="$id" 'BEGIN { RS = "" } index($0, "Http RequestId: \047" id "\047") && /\n[ \t]+at /' \
  threadDumps-*/*-slow-ui-*.txt
```

- The `awk` command prints the whole thread entry: the name, the state and the stack. Dumps saved
  for long requests also list them in a summary at the top; the `at` condition skips those lines.
- The time before `Http RequestId` is when the request started, in the server's time zone. Before it,
  the name can show what the thread does at that moment, with its own start time. See
  [What a thread is working on: its name](thread-dumps.md#what-a-thread-is-working-on-its-name).
- A generated id also encodes the request's start time:
  `python3 -c "import datetime; print(datetime.datetime.fromtimestamp(((<id> >> 22) + 1620227293123) / 1000, datetime.timezone.utc))"`
  prints it in UTC, the same time zone as the script's `started_utc`. Use it to check that the
  request falls into the series. An id sent by a proxy does not encode a time.
- The number of dumps that caught the request, times the delay between dumps, is roughly how long
  it ran on the server. Compare it with the HAR's `wait`.
- What the stack shows across those dumps is what the request waited on: a database query or a
  database connection, a lock, a call to an external service, or work in a plugin. Read it as
  described in [Reading thread dumps](thread-dumps.md#reading-thread-dumps). With the dominant
  frame, check the [known issues](known-issues.md#known-issues-in-the-teamcity-tracker).

**The request is in no dump.** It either finished between two dumps, or it never reached a worker
thread:

- A short request between two dumps: take dumps closer together and reproduce again.
- A long `wait` in the HAR for a request no dump caught, while the dumps show nearly all HTTP worker
  threads busy: the request waited in the web server's queue. See
  [All HTTP Threads Busy](http-threads.md#all-http-threads-busy).
- A long `wait`, no dump caught it, and the workers are mostly idle: the time went before the
  request reached TeamCity, in the network or a proxy. Compare with a user in another location or
  network, and with the proxy's own logs.

### Older servers

Before 2026.1 there is no `X-Request-ID`. Match by the URL, the time and the user instead: thread
names have the method and URL, the client address and the user id. Convert the HAR's UTC times to
the server's time zone first (see the time zone rule in [SKILL.md](../SKILL.md)).

```bash
grep -h -F "GET '<path>" threadDumps-*/*-slow-ui-*.txt | grep -F 'user with id=<id>'
```

When the same URL is requested more than once in the window, say that the match is a guess.

Requests longer than 40 seconds are also logged in `teamcity-diagnostics.log` as
`Request processing took too long: <duration>, request: GET '<url>', ...`. That line has the URL
and the server-side duration, but not the request id.

## The browser side

When the HAR shows fast requests and the page is still slow, the time goes to the browser:
JavaScript, rendering, a browser extension. Ask the user:

- whether the same page is slow in another browser, or in a private window without extensions;
- to record a performance profile: in the developer tools, the *Performance* tab, record while
  reproducing, then save the profile. The file is big. Pass it to JetBrains support with the HAR,
  rather than analyzing it yourself.

## Reporting it

For each slow request, give the user:

- the request (method and path), how long it took in the browser and where the time went;
- for server-side time: the node, the request id, how many dumps caught it, and what its stack shows,
  with the frames that matter;
- the conclusion: server, network or proxy, web server queue, or browser.

To report a server-side cause to JetBrains, offer the
[evidence archive](evidence-archive.md#evidence-archive-for-jetbrains-support) with the HAR, the thread
dump series and the relevant logs. The HAR contains the user's URLs and, from Firefox, their
cookies: let the user decide whether to include it.
