# Diagnostics Page Tabs Without a REST Endpoint

Some data is shown only on *Administration → Diagnostics* and has no REST endpoint. Ask the user, a
system administrator, to open the tab and paste its content. Ask them to reload it a few times over
a minute or two, so you can see whether it changes.

## Settings Persist Status

URL: `<server-url>/admin/admin.html?item=diagnostics&tab=backgroundPersist`

Use it in a multi-node setup when a change made on one node does not show up on another: a build
configuration edited through one node still looks old on the others, a new project is missing,
or a global setting is not applied.

How it works: every settings change becomes a task in a queue kept in the database. The node with
the *Can modify files in configs directory* responsibility — the main node; it comes with the main
node role and cannot be assigned to another node — writes each task to the data directory, in order. Until a task finishes, other nodes may
not see its change, and one stuck task holds up every task behind it. The queue is shared, so any
node shows the same content.

The tab has two queues: **Project Settings Queue** (project and build configuration changes) and
**Configuration Files Queue** (server-wide settings). Each task shows its id, description, creation
time (project queue only) and stage:

| Stage | Meaning |
|---|---|
| `PREPARE` | The change is still being prepared by the node that made it. |
| `TASK_WITH_METADATA_READY`, `TASK_READY` | Waiting to be written. |
| `EXECUTING` | Being written to the data directory. |
| `FAILED` | Writing failed; the task will be tried again. |
| `RUNNING_POST_EXECUTE_ACTION` | Written; running a follow-up such as committing the change to a versioned settings repository. |

How to read it:

- `Empty` in both queues is the healthy state. Tasks that come and go between reloads are normal.
- A task that stays in the same stage across reloads, or a creation time many minutes old, means
  the queue is stuck. Note the first task: it is the one blocking the rest.
- Stuck in `RUNNING_POST_EXECUTE_ACTION`: the versioned settings commit is slow or hanging. Read
  `teamcity-versioned-settings.log`.
- Stuck in `EXECUTING` or repeatedly `FAILED`: the responsible node cannot write the data directory
  fast enough, or at all. Check that node's `teamcity-server.log`, its thread dumps, and the
  low-disk-space health items.

Find the responsible node with
`/app/rest/server/nodes?fields=node(id,url,state,effectiveResponsibilities($long))`; it has the
`CAN_WRITE_TO_CONFIG_DIRECTORY` responsibility. Collect its logs and thread dumps, not only those of
the node where the change was made.

The server also reports a stuck queue in `teamcity-server.log` of the responsible node, so search the
downloaded logs for these messages even when the tab is empty now:

- `is waiting for ... to complete. See Diagnostics -> Settings Persist Status tab` — a task has not
  finished for more than 10 minutes. The line carries the task and how long it has waited.
- `Found a configuration files persisting task in 'executing' stage` — a task left over from a node
  that stopped or restarted was marked as finished. The change it carried may not have been
  written.

The tab offers *Abort task...* for the first task. Never suggest it as a routine fix: aborting
marks the task as finished without writing it, so the change can be lost. Leave that decision to
the user, ideally with JetBrains support.
