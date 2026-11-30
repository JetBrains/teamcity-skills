# Debug logging presets

When the default logs do not hold enough detail, switch on the specialized logging preset for the
area involved, reproduce or wait for the problem, collect the logs, and restore the previous
preset. It is one of the [allowed diagnostic actions](../SKILL.md#ground-rules).

Debug logging writes much more, fills disks and slows the server. So:

- Pick the narrowest preset that covers the problem, from the table below.
- **Never enable `debug-all`.** It turns on debug logging everywhere and can slow down or fill the
  disk of a production server. If no specialized preset fits, use `debug-general`, or ask the user
  to contact JetBrains support.
- Keep it on only as long as needed to capture the problem — minutes to a few hours, not days.

| Problem area | Preset |
|---|---|
| Version control, changes not detected | `debug-vcs` (Subversion: `debug-SVN`) |
| Database | `debug-sql` |
| Agents connecting and receiving builds | `debug-xml-rpc` |
| Cloud agents | `debug-cloud` |
| Triggers | `debug-triggers` |
| Versioned settings, Kotlin DSL | `debug-versioned-settings` |
| Clean-up | `debug-cleanup` |
| Artifacts | `debug-artifacts` |
| Login, tokens | `debug-auth` |
| LDAP | `debug-ldap` |
| Connections | `debug-connections` |
| Commit statuses, pull requests, issue trackers | `debug-commit-status`, `debug-pull-requests`, `debug-issue-trackers` |
| Notifications | `debug-notifications` |
| REST API, WebSockets | `debug-rest`, `debug-ws` |
| Multi-node | `debug-nodes` |
| Search, flaky tests | `debug-search`, `debug-flaky-tests` |
| No specialized preset fits | `debug-general` |

The presets available on this server are the `.xml` files in `config/_logging/` of the data
directory: `/app/rest/server/files/dataDirectory/children/config/_logging`. Administrators can add
their own there.

**The preset is per node.** It applies only to the node that received the switch request, and
each node remembers its own. In a multi-node setup, switch it on the node whose logs you need, and
restore it on that same node.

## 1. Record the current preset

Read the preset each node is running right now, before changing anything. Ask the node itself: its
diagnostics page shows the active preset from the running server.

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/admin/nodeDiagnostic.html' --raw -i \
  -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>' > node-<node-id>.html
# which node answered
grep -i '^TeamCity-Node-Id:' node-<node-id>.html
# the active preset
sed -n '/name="loggingPreset"/,/<\/select>/p' node-<node-id>.html | grep -o 'value="[^"]*" selected'
```

- The result is the active preset, for example `value="debug-vcs" selected`; `&lt;Default&gt;`
  means `<Default>`. If the node id in the header is not the node you asked for, the request did not
  reach it — see [Multi-node setups](connecting.md#multi-node-setups). Leave the cookie out in a single-node
  setup.
- Do not read the `preset.conf` files in the data directory instead: they can be stale, and with a
  node started with a custom `-Dteamcity.node.data.path` they are not where you would look.
- If the page cannot be read, ask the user to read the active preset of that node in
  *Administration → Diagnostics → Troubleshooting*. The latest
  `Switched to logging preset '<preset>' by user ...` line in the node's `teamcity-server.log` is a
  hint, but not proof: a restart or a change of the configuration files is not logged that way.

Write the value down in the conversation: it is what you must restore. If the current preset is
already a debug preset, someone left it on; tell the user before going further.

## 2. Ask the user, then switch

Tell the user which preset you want, on which nodes, why, and for how long, and wait for an
explicit yes. Then switch it. This request changes the server, so it is the one call made without
`TEAMCITY_RO=1`:

```bash
TEAMCITY_URL=<server-url> teamcity api '/admin/diagnostic.html?actionName=loadPreset&loggingPreset=debug-vcs' -X POST -i \
  -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>'
```

The cookie sends the request to the node you mean; check the `TeamCity-Node-Id` response header
to confirm it landed there. Leave the cookie out in a single-node setup.

Check that it took effect: read the active preset again as in step 1, and look in the node's `teamcity-server.log`
for `Switched to logging preset 'debug-vcs' by user ...`.

If the request fails, ask the user
to switch it themselves in *Administration → Diagnostics → Troubleshooting → Debug logging*, on the
right node, and to tell you when it is done.

## 3. Collect

Ask the user to reproduce the problem, or wait until it happens again. Then download the logs
with the `archived` request, using a `modified:` window that starts at the switch.

## 4. Restore the previous preset

Restore exactly the value recorded in step 1 — `<Default>` (URL-encoded: `%3CDefault%3E`) or
whatever was there — on every node you switched:

```bash
TEAMCITY_URL=<server-url> teamcity api '/admin/diagnostic.html?actionName=loadPreset&loggingPreset=%3CDefault%3E' -X POST -i \
  -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>'
```

Then read the active preset again, as in step 1, to confirm. Restore it even when the investigation is cut short, the
problem did not reproduce, or something else failed. If you cannot restore it, tell the user
plainly which node is still on which preset and how to switch it back in the UI; never end the
session with a debug preset silently left on.

## A preset already on

If DEBUG lines appear in logs you did not switch, or step 1 shows a debug preset, a preset
was left on. Point it out: a forgotten debug preset is itself a common cause of slowness and full
disks.
