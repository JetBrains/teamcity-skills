# Nodes and Proxies

Read this when the server has more than one node, or when a reverse proxy or load balancer may sit
in front of it. Everything else about connecting is in
[Connecting through the TeamCity CLI](connecting.md).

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
  may be talking to another server (see [Name the server on every call](connecting.md#name-the-server-on-every-call)).
  Ask the user how to reach that node. Never attribute logs, dumps or metrics to a node without
  this check.
- Do not log in to each node URL separately or put a token in the command to reach a node.

