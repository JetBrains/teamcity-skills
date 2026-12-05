# Connecting Through the TeamCity CLI

All REST API calls go through the TeamCity CLI (`teamcity`). It stores the credentials, so the
token never appears in commands, shell history or the conversation. Do not call the REST API
with `curl` or any other HTTP client.

## Set it up

1. Check whether it is installed: `teamcity --version`. If not, ask the user to install it and
   wait until they confirm. Do not install it yourself. The skill needs CLI **1.9.1 or later**; if
   the installed version is older, ask the user to update it (see
   [Keep this skill current](../SKILL.md#keep-this-skill-current) for the commands).

   | Platform | Command |
   |---|---|
   | macOS | `brew install jetbrains/utils/teamcity` |
   | Linux, macOS | `curl -fsSL https://jb.gg/tc/install \| bash` |
   | Windows | `winget install JetBrains.TeamCityCLI` |
   | Other options | [TeamCity CLI documentation](https://jb.gg/tc/docs) |

2. Check whether it is logged in to the right server: `teamcity auth status`. It prints the server
   URL, the server version and the user. Note the URL of the server the user wants diagnosed: it
   goes into `TEAMCITY_URL` on every call (see
   [Name the server on every call](#name-the-server-on-every-call)), because the default server can
   change while you work. If it is not logged in, ask the user to run
   `teamcity auth login --server <server-url>` themselves. On TeamCity 2026.1 and later this opens
   the browser. On older servers the CLI asks for an access token created under
   *Profile → Access Tokens*. Never ask the user to paste a token into the conversation, and never
   pass one with `--token` yourself.

3. Diagnostics need a user with the **System administrator** role for most of the useful endpoints.
   Any narrower role gives a partial picture (see the permission column below).

   The token also needs the matching permissions. With the browser login, `teamcity auth login`
   first shows a list of permissions to request. The preselected defaults do **not** include the
   server-level ones, so ask the user to also tick:

   - *Manage server installation: view logs, restart, etc.* (`MANAGE_SERVER_INSTALLATION`) — logs,
     thread dumps, debug endpoints, logging presets;
   - *View server settings* (`VIEW_SERVER_SETTINGS`) — plugins, data directory files, licensing,
     clean-up settings;
   - *View usage statistics* (`VIEW_USAGE_STATISTICS`) — metrics;
   - *View audit log* (`VIEW_AUDIT_LOG`) — the audit log;
   - optionally, *View all registered users* (`VIEW_ALL_USERS`) — to turn the user ids in thread
     names and logs into user names (see [Who sends the requests](http-threads.md#who-sends-the-requests)).
     Without it the diagnosis works, but reports users by id only.

   *Administer build agent machines* and *Invoke interactive agent terminals*, needed for agent logs,
   agent thread dumps and the agent terminal, are among the defaults. A token never gets more than
   the user's role allows. `teamcity auth login --web` skips the list and requests only the defaults;
   to add permissions to an existing login, run `teamcity auth login` again. On servers before
   2026.1, where the CLI asks for a token instead, the token created under *Profile → Access Tokens*
   must have permissions that include the ones above.

   The CLI cannot remember or preset the permission list, and a browser login has to be repeated
   when its token expires. To avoid picking permissions every time, the user can create an access
   token once under *Profile → Access Tokens*, with the permissions above and the expiration they
   are comfortable with, and log in with it:
   `teamcity auth login --server <server-url> --no-browser`, pasting the token at the prompt. The
   CLI stores it in the system keyring and uses it until it expires. Do not pass it with `--token`:
   the command line ends up in the shell history.

## Run every command read-only

Prefix every call with `TEAMCITY_RO=1`. The CLI then refuses any request other than `GET`, which
enforces the read-only rule even if a command is wrong. The only calls made without it are the
[allowed diagnostic actions](../SKILL.md#ground-rules), each after the user agreed.

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server'
```

## Name the server on every call

The CLI sends a call to its *default* server unless told otherwise, and the default can change in
the middle of a session — a `teamcity auth login` to another server, made anywhere on the machine,
makes that server the default. Calls then go silently to a different TeamCity, and its answers
look just as plausible.

- **Put `TEAMCITY_URL=<server-url>` on every call,** as all commands in this skill do. It selects
  the server for that call and uses the token stored for it by `teamcity auth login`. Use exactly
  the URL the user logged in with.
- **Check that the server is the one you mean** at the start, and again whenever the answers look
  surprising — an unknown node, a different version, projects or agents you have not seen before:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server?fields=webUrl,version,buildNumber'
  ```

  `webUrl` must be the server the user asked about. If it is not, stop, tell the user, and
  discard what came from the other server.

## `teamcity api` usage

- The argument is the path with its query string, relative to the server URL — usually starting
  with `/app/rest/`, but any server path works, such as `/app/metrics`. Quote it: locators
  contain `(`, `)`, `,` and `:`, which the shell would otherwise interpret.
- Responses are JSON by default. Use `--raw` for endpoints that return plain text (thread dumps,
  `/app/rest/server/version`, log files) and when saving to a file.
- `-H 'Name: value'` adds a request header.
- `-i` prints the response headers too, for example to see a status code.
- `--paginate --slurp` fetches all pages of a collection and returns one JSON array. Use it for
  lists that can be long (builds, agents, VCS root instances) instead of guessing a `count:` value.
- Never use `-X`, `-f` or `--input`: they are for requests that change data. The
  [allowed diagnostic actions](../SKILL.md#ground-rules) are the only exceptions.
- Use `fields=...` to request only what is needed. Large servers return large responses.
- **Ask for as few fields as possible from `/app/rest/builds`, `/app/rest/buildQueue` and other
  build lists.** Without `fields=` a list returns the default set; with nested fields each one is
  computed for every build in the list, and some are expensive: `statistics`, `changes`,
  `artifacts`, `testOccurrences`, `problemOccurrences`, `relatedIssues`, `snapshot-dependencies`,
  `artifact-dependencies`, `revisions`, `queuedWaitReasons`, and for queued builds
  `compatibleAgents`. Asked for hundreds of builds, they load a server that may already be the one
  you are diagnosing.
  - List with cheap fields only, such as
    `fields=count,build(id,buildTypeId,number,state,status,queuedDate,startDate,finishDate)`, and
    always bound the list: `count:`, a `buildType:`, `sinceDate:`, or `state:`.
  - Ask for the expensive fields of the few builds you then look at, one build at a time:
    `/app/rest/builds/id:<id>?fields=...` or `/app/rest/builds/id:<id>/statistics`.
- **`count` in a response is the size of that page, not the total.** A `count:<n>` in the locator
  caps it at `n`: `/app/rest/buildQueue?locator=count:1&fields=count` returns `1` whatever the queue
  size. To get a total:
  - For the build queue and for agents, leave `count:` out: `/app/rest/buildQueue?fields=count`,
    `/app/rest/agents?locator=connected:true,authorized:true&fields=count`.
  - `/app/rest/builds` is paged even without `count:` — 100 builds per page by default — so its
    `count` stops at 100. Bound the locator (`sinceDate:`, `buildType:`, `state:`) and set a
    `count:` above any possible result, or use `--paginate --slurp` and count the items.
  - When the response has a `nextHref`, there are more pages, and `count` is not the total.
- **Add `defaultFilter:false` to build locators** when counting or looking for failures. Without it,
  builds that failed to start, canceled builds and personal builds are left out — often exactly the
  ones that matter. Canceled builds have status `UNKNOWN`, so `status:FAILURE` does not find them;
  use `canceled:true` without a status filter.
- Build history is removed by clean-up, so old builds may simply not be there anymore. Fetch what
  you need early, and say when a period is out of reach.
- A build whose configuration was deleted still answers
  `/app/rest/builds/id:<id>?fields=buildType(id,name,projectId,projectName)`.

## Running on Windows

The commands in this skill are written for a POSIX shell: bash, zsh, Git Bash or WSL.

**Use a POSIX shell when there is one.** Git for Windows installs Git Bash, and some agents run
their commands through it already. Check with `bash --version`. Git Bash's tools also work from
PowerShell by their full path, such as `& 'C:\Program Files\Git\usr\bin\grep.exe'`.

**In Git Bash, turn off path conversion.** Before it starts a Windows program such as `teamcity`,
Git Bash rewrites every argument that starts with `/` and looks like a file path into a Windows
path. `teamcity api '/app/rest/debug/threadDump'` then requests
`/C:/Program Files/Git/app/rest/debug/threadDump`, and the server answers `404` with its HTML
*Not found* page, exactly as if the endpoint did not exist in this version. Paths with a query
string, such as `/app/rest/server?fields=version`, are left alone, so only some calls fail: those
without one, such as `/app/metrics`, `/app/rest/debug/threadDump` or `/app/rest/swagger.json`.
Add `MSYS_NO_PATHCONV=1` to every call, next to the other variables:

```bash
MSYS_NO_PATHCONV=1 TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/debug/threadDump' --raw
```

- With it, every command in this skill works as written.
- `MSYS2_ARG_CONV_EXCL='*'` does the same in a plain MSYS2 shell.
- When an endpoint answers `404` with an HTML page, rerun the call with `--verbose`: it prints the
  URL the CLI requested. A path that starts with `/C:/` means the shell changed it, not that the
  server lacks the endpoint.
- WSL and the shells on Linux and macOS do not rewrite arguments.

**In PowerShell** (Windows PowerShell 5.1 or PowerShell 7), three things change.

1. **Set the variables as statements.** `TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api ...`
   is a syntax error in PowerShell. Set them first, in the same command:

   ```powershell
   $env:TEAMCITY_RO = '1'; $env:TEAMCITY_URL = '<server-url>'; teamcity api '/app/rest/server'
   ```

   The same applies to `YOUTRACK_RO=1` and to the node cookie,
   `$env:TEAMCITY_HEADER_COOKIE = 'X-TeamCity-Node-Id-Cookie=<node-id>'`.
   - A variable set this way stays set for the rest of the PowerShell session. That is what you
     want for `TEAMCITY_RO`. It is a risk for `TEAMCITY_URL` and the node cookie, because a later
     call can quietly go to the wrong server or node. Set all three at the start of every command,
     and clear the cookie when you are done with that node:
     `Remove-Item Env:TEAMCITY_HEADER_COOKIE`.
   - Some agents start a new shell for every command, and nothing carries over between them. The
     same habit covers that case.

2. **Never save output to a file with `>`, `Out-File` or `Set-Content` in PowerShell.** Windows
   PowerShell 5.1 re-encodes the output of a program before writing it. A zip saved with `teamcity api '...' --raw > logs.zip`
   is corrupted and does not open, and JSON or text is written as UTF-16, which other tools may
   not read. Let `cmd` do the redirection, and put the path in double quotes, because `&` in a
   query string separates commands in `cmd`:

   ```powershell
   $env:TEAMCITY_RO = '1'; $env:TEAMCITY_URL = '<server-url>'
   cmd /c "teamcity api `"/app/rest/server/files/logs/archived?name=teamcity_server_logs_main_%25timestamp%25.zip&locator=modified:-1d,size:100mb,pattern:(teamcity-server.log*,teamcity-diagnostics.log*)`" --raw > teamcity_server_logs_main.zip"
   ```

   - The backtick-quotes (`` `" ``) put double quotes inside the PowerShell string.
   - `%25timestamp%25` passes through `cmd` unchanged.
   - `Start-Process teamcity -ArgumentList 'api', '"<path>"', '--raw' -RedirectStandardOutput <file> -NoNewWindow -Wait`
     is just as safe.
   - Use this form for every response written to a file, not only zips.
   - Then check that a zip opens: `tar -tf <file>.zip`.

3. **Use the PowerShell equivalents of the tools.** Commands split over lines with `\` go on one
   line, or continue with a backtick. `curl` is an alias for `Invoke-WebRequest` in Windows
   PowerShell 5.1: always type `curl.exe`. `curl.exe` and `tar` come with Windows 10 and later.

   | In this skill | In PowerShell |
   |---|---|
   | `grep -E '<regex>' <files>` | `Select-String -Path <files> -Pattern '<regex>' -CaseSensitive`. Without `-CaseSensitive` it ignores case, unlike `grep`. |
   | `grep -h -o '<regex>'` | `Select-String ... -AllMatches \| ForEach-Object { $_.Matches.Value }` |
   | `grep -c` | `(Select-String ...).Count` |
   | `... \| sort \| uniq -c \| sort -rn` | `... \| Group-Object -NoElement \| Sort-Object Count -Descending` |
   | `head -n <n>`, `tail -n <n>` | `Select-Object -First <n>`, `Get-Content <file> -Tail <n>` |
   | `find . -name '<pattern>'` | `Get-ChildItem -Recurse -Filter '<pattern>'` |
   | `unzip -q <file>.zip -d <dir>` | `tar -xf <file>.zip -C <dir>` (create `<dir>` first), or `Expand-Archive <file>.zip <dir>` |
   | `mkdir -p <dir>` | `New-Item -ItemType Directory -Force <dir>` |
   | `sleep 60` | `Start-Sleep -Seconds 60` |
   | `python3` | `py -3`, or `python` |
   | packing a folder: `python3 -m zipfile -c <file>.zip <dir>` | `tar -a -cf <file>.zip <dir>`. `Compress-Archive` in 5.1 is slow and limited to 2 GB. |
   | `split -b 1000m <file> <file>.part-` | The loop below. `copy /b <file>.part-000+<file>.part-001 <file>` in `cmd` joins the parts again. |

   ```powershell
   $file = (Resolve-Path 'teamcity-diagnostics.zip').Path; $buf = New-Object byte[] 1000MB; $i = 0
   $in = [IO.File]::OpenRead($file)
   while (($n = $in.Read($buf, 0, $buf.Length)) -gt 0) { $out = [IO.File]::Create(('{0}.part-{1:d3}' -f $file, $i++)); $out.Write($buf, 0, $n); $out.Close() }
   $in.Close()
   ```

   `Select-String` is much slower than `grep` on large logs. Download the logs once, unpack them,
   and search the local copy, as everywhere in this skill. If Git Bash is installed, call its
   `grep` for files of hundreds of megabytes.

## Is there a proxy in front of the server

Many problems look different behind a reverse proxy or load balancer: slow or failing requests,
timeouts, wrong client addresses in the logs, broken WebSocket updates, and requests that do not
reach the node you meant. Ask the server how your request reached it:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/debug/currentRequest/details' --raw
```

It returns what the server saw: `Client address`, `Local address`, `Server port` (only when it
differs from the local port), `Scheme`, the path, the current user, and every request header, with
credentials masked. Signs of a proxy:

- headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Real-IP`,
  `Forwarded` or `Via`;
- a `Client address` with a second address in parentheses — the first is the proxy, the second the
  client it forwarded for;
- `Scheme: http` while the server URL you use is `https` — TLS ends at the proxy;
- a `Server port` different from the `Local address` port.

This shows only the route of your own request. Agents, browsers and other clients may reach the
server another way; ask the user if their routes matter. In a multi-node setup, a proxy is what
routes requests to the nodes, so its presence and configuration matter for the next section.

## Multi-node setups

All nodes sit behind one server URL, and the proxy in front of them decides which node serves a
request. To send a request to a particular node, add the node-routing cookie with the node id
(the `id` from `/app/rest/server/nodes`):

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/debug/threadDump' --raw \
  -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>'
```

- The cookie works for every request method. Use it for every node-specific call: logs, thread
  dumps, JVM data, metrics and the logging preset switch.
- To pin a whole series of calls to one node, set it once through the environment instead. The
  CLI turns `TEAMCITY_HEADER_<NAME>` variables into headers on every request:
  `TEAMCITY_HEADER_COOKIE='X-TeamCity-Node-Id-Cookie=<node-id>' TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '...'`.
  A `-H 'Cookie: ...'` on the command line overrides it.
- `GET` requests can carry `__nodeId=<node-id>` in the query string instead. Prefer the cookie:
  the CLI keeps no cookies between requests, and the parameter does not work for other methods.
- **Take the node ids from this server's own `/app/rest/server/nodes`,** in the same session and
  with the same `TEAMCITY_URL`. A cookie with a node id the server does not have is not rejected:
  the request is silently routed to some other node. An id from another server, a typo, or a node
  that was removed all end up there.
- **Always check which node answered.** Every response carries a `TeamCity-Node-Id` header; add
  `-i` to see it. If it names another node — or a node that is not in this server's node list,
  which means the call went to a different server — stop. The proxy may not route by the cookie (for
  example when the server URL points straight at one node), the node id may be wrong, or the CLI
  may be talking to another server (see [Name the server on every call](#name-the-server-on-every-call)).
  Ask the user how to reach that node. Never attribute logs, dumps or metrics to a node without
  this check.
- Do not log in to each node URL separately or put a token in the command to reach a node.

## Is it TeamCity Cloud

This skill works only for self-hosted servers (see [the note at the top](../SKILL.md#teamcity-server-diagnostics)).
Check this first, before any other request. The REST API does not report the hosting mode, but
the server's web pages do.

- **The URL, before anything else.** TeamCity Cloud instances live under `teamcity.com`, such as
  `https://cli.teamcity.com`. If the host of the URL the user gave ends with `.teamcity.com`, it is
  a Cloud instance: stop, as the note at the top says.
- **The server's own flag.** Every page the server renders, including the login page, carries
  its hosting mode as `internalProps['teamcity.cloud.enabled']`. Read it through the CLI, together
  with the first REST call:

  ```bash
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/login.html' --raw 2>/dev/null | grep -o "internalProps\['teamcity.cloud.enabled'\][^;]*"
  TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server?fields=webUrl,version,buildNumber'
  ```

  - `= true` means a Cloud instance: stop.
  - `= false` means a self-hosted server: go on.
  - Web pages fetched through the CLI can answer `404`, and the CLI then reports
    `resource not found`, but the page it prints still carries the flag. That is why the command
    hides the error. Read the flag, not the status.
  - Older servers may not print the flag at all. TeamCity Cloud always runs a current build, so a
    missing flag means a self-hosted server.
  - Check `webUrl` from the second call too: a host ending with `.teamcity.com` is Cloud.
- **When in doubt, ask.** If the user calls the server "TeamCity Cloud", "hosted by JetBrains" or
  similar, and the checks above disagree, ask whether JetBrains hosts it before going on.
- A self-hosted server that answers `403` to the logs, metrics or debug endpoints is not a Cloud
  instance for that reason alone: the token often lacks the server-level permissions (see
  [Set it up](#set-it-up)). Fix the permissions instead.

## First checks

- Check the server: `webUrl` and `version` from `/app/rest/server` (see
  [Name the server on every call](#name-the-server-on-every-call)), and that it is not a
  [TeamCity Cloud instance](#is-it-teamcity-cloud). If the server does not answer at all, see
  [When the Server Does Not Answer](server-down.md#when-the-server-does-not-answer).
- Run the [security checks](security.md#security) — known vulnerabilities in this version, security
  patches, the custom encryption key — and report what they find.
- **Check what the token can do, not what the user's roles say.** A token gets only the
  permissions ticked at login (see [Set it up](#set-it-up)). A user with the *System administrator*
  role can therefore hold a token that cannot read the logs, and the roles from
  `/app/rest/users/current?fields=roles(...)` will not show it. Ask the server for the permissions
  of the current token instead, one server-level permission at a time:

  ```bash
  for p in manage_server_installation view_server_settings view_usage_statistics view_audit_log view_all_users; do
    printf '%-28s ' "$p"
    TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api "/app/rest/users/current/permissions?locator=permission:$p&fields=count" | grep -o '"count": *[0-9]*'
  done
  ```

  - A `count` of `0` means the token does not have that permission. Above `0`, it does.
  - The four permissions are what the skill needs most:

    | Permission | Needed for |
    |---|---|
    | `manage_server_installation` | logs, thread dumps, debug endpoints, logging presets |
    | `view_server_settings` | plugins, data directory files, licensing |
    | `view_usage_statistics` | metrics |
    | `view_audit_log` | the audit log |
    | `view_all_users` (optional) | user names for the user ids in thread names and logs |

  - `view_all_users` is optional: when it is missing, mention once that users will be reported by
    id, and go on.
  - When one of the others is missing, tell the user before going further: name the permission and what it is
    needed for, and ask them to run `teamcity auth login --server <server-url>` again with it
    ticked. If they cannot get it — their role does not include it — continue with what is
    available, and say what the diagnosis cannot cover.
  - The roles are still worth reading once:
    `GET /app/rest/users/current?fields=username,roles(role(roleId,scope))`. A missing permission
    with the *System administrator* role means the token was created without it, and logging in
    again fixes it. Without that role, only an administrator can grant it.
  - `/app/rest/users/current/tokens` lists all of the user's tokens with their permissions, but
    not which one the CLI uses: browser logins create tokens named `PKCE-token-<random>`, and a
    user often has several. Use the check above instead.
  - If the server answers `404` to `/users/current/permissions`, the version is too old for it:
    rely on the roles, and on the `403` answers of the requests themselves.
  - Do not use `/app/rest/debug/currentUserPermissions`: it is off unless an internal property
    enables it.
- If a request still returns `403`, report which permission is missing and continue with what is
  available.
- `GET /app/rest/swagger.json` lists the documented endpoints of the installed version. The
  `/app/rest/debug/...` endpoints are not in it, so their absence there proves nothing.
