# Connecting Through the TeamCity CLI

All REST API calls go through the TeamCity CLI (`teamcity`). It stores the credentials, so the
token never appears in commands, shell history or the conversation. Do not call the REST API
with `curl` or any other HTTP client.

Two topics have their own files; read them only when they apply:

- **[Running on Windows](windows.md#running-on-windows)** — before the first command in Git Bash,
  MSYS2 or PowerShell. Without it, some calls fail with `404` and downloaded zips are corrupted.
- **[Nodes and Proxies](multi-node.md#nodes-and-proxies)** — when `/app/rest/server/nodes` lists more
  than one node, or a reverse proxy may sit in front of the server.

## Set it up

1. Check whether it is installed: `teamcity --version`. If not, ask the user to install it and
   wait until they confirm. Do not install it yourself. The skill needs CLI **1.9.1 or later**; if
   the installed version is older, ask the user to update it (see
   [Keeping the CLI and this skill current](skill-updates.md#the-teamcity-cli) for the commands).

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
   server-level ones, so ask the user to also tick these:

   | In the login list | Permission | Needed for |
   |---|---|---|
   | *Manage server installation: view logs, restart, etc.* | `manage_server_installation` | logs, thread dumps, debug endpoints, logging presets |
   | *View server settings* | `view_server_settings` | plugins, data directory files, licensing, clean-up settings |
   | *View usage statistics* | `view_usage_statistics` | metrics |
   | *View audit log* | `view_audit_log` | the audit log |
   | *View all registered users* (optional) | `view_all_users` | user names for the user ids in thread names and logs (see [Who sends the requests](http-threads.md#who-sends-the-requests)); without it, users are reported by id |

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

  - A `count` of `0` means the token does not have that permission. Above `0`, it does. What each
    one is needed for is in the table in [Set it up](#set-it-up).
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
