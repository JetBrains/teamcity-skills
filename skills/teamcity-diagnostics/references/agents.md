# Build Agent Logs

The server logs show the server's side of an agent problem. The agent's side — connecting and
registering, checking out sources, publishing artifacts, running build steps, upgrading — is in
the agent's own logs on the agent machine. Read them when an agent disconnects or does not
connect, a build hangs or fails on one agent only, checkout or artifact transfer is slow, or an
agent is stuck upgrading.

Find the agent's id and name first:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/agents?locator=defaultFilter:false&fields=agent(id,name,connected,authorized,enabled)'
```

## Downloading the agent logs

One request returns the whole `logs` folder of the agent as a zip. The server fetches it from the
agent, so **this works only while the agent is connected**:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/agent/downloadLogs.html?agentName=<agent-name>&id=<agent-id>' \
  --raw > agent-logs-<agent-name>.zip
```

- Unpack it into its own empty folder and search the unpacked files, as with the server logs.
- Add `&logName=<file>` to get a single file, for example `&logName=teamcity-agent.log`.
- URL-encode the agent name if it contains anything besides letters, digits, `-`, `_` and `.`.
- It needs the *Administer build agent machines* permission, or *Administer project agent
  machines* for the projects of the agent's pool. An error saying the agent is unavailable means
  either a missing permission or a disconnected agent; check `connected` first.
- For a disconnected agent, use the server side — `teamcity-server.log`, `teamcity-xmlrpc.log`,
  `teamcity-clouds.log` for cloud agents — and ask the user for the agent's `logs` folder.

| File | Contains | Read it when |
|---|---|---|
| `teamcity-agent.log` | The main agent log: connection to the server, registration, builds starting and finishing, artifacts, errors. | Always. |
| `teamcity-build.log` | Output of the processes the build steps run. | A build hangs or fails on this agent only. |
| `teamcity-vcs.log` | Checkout on the agent. | Agent-side checkout is slow or fails. |
| `teamcity-xmlrpc.log` | Messages between the agent and the server. | The agent disconnects, or takes long to receive builds. |
| `teamcity-svn.log` | Subversion checkout on the agent. | Subversion problems on the agent. |
| `launcher.log`, `upgrade.log` | The agent launcher: starting, restarting and upgrading the agent. | The agent does not start, restarts in a loop, or is stuck upgrading. |
| `output.log`, `error.log` | Standard output and error of the agent process when started by the agent's start script. | The agent process crashes or does not start. |

The timestamps are in the agent machine's local time, which can differ from the server's. Align
them before matching agent and server events.

## Searching on the agent itself

The TeamCity CLI can run commands directly on an agent. Use it when the download is not enough: to
search rotated or large logs on the spot, or to check the agent machine — free disk space, memory,
running processes.

```bash
TEAMCITY_URL=<server-url> teamcity agent exec <agent-name-or-id> "grep -n 'Disconnected' logs/teamcity-agent.log*"
TEAMCITY_URL=<server-url> teamcity agent exec <agent-name-or-id> --timeout 2m -- df -h
```

`teamcity agent exec` runs one command and returns its output, so use it rather than the
interactive `teamcity agent term`. Both are blocked under `TEAMCITY_RO=1`, so this is one of the
[allowed diagnostic actions](../SKILL.md#ground-rules):

- Ask the user first, naming the agent and what you will look at.
- Run only commands that read: `ls`, `cat`, `head`, `tail`, `grep`, `find`, `df`, `free`, `ps`, or
  their Windows equivalents. Never change, delete, move, install, start or stop anything, and never
  restart the agent.
- The commands run on the agent machine's own shell: use Windows commands, such as `findstr` or
  PowerShell's `Select-String`, on Windows agents.
- Check where the session starts with `pwd` (or `cd` on Windows). The agent's home folder is the
  `teamcity.agent.home.dir` parameter, from
  `/app/rest/agents/id:<agent-id>?fields=properties(property(name,value))`; the logs are in its
  `logs` folder by default.
- Do not print configuration files such as `conf/buildAgent.properties` whole: they hold the
  agent's authorization token. Grep for the setting you need and redact credentials.

It works only when:

- the agent is connected and authorized;
- the user has the *Invoke interactive agent terminals* permission for every project of the agent's
  pool;
- the agent does not run on the same machine as the server — the terminal is off for such agents
  unless an administrator allowed it.

If it is not available, fall back to the downloaded logs.
