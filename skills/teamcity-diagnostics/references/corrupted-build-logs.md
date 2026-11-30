# Corrupted Build Logs

A corrupted build log shows on the build's log page as `Not all of the messages can be shown because
the build log is corrupted (see details in teamcity-server.log)`. In `teamcity-server.log` look for:

- `Build log is corrupted: <build log>`;
- `Build log <build log> contains <n> corrupted bytes, the file will be truncated`;
- `Could not restore the state from the build log <build log> properly, either build log is corrupted
  or it is being modified by the secondary node`.

Then find out whether the server is a multi-node setup: `/app/rest/server/nodes` lists more than one
node. Ask the user to confirm it if the list is unclear.

**Multi-node setup.** All nodes work on one data directory, mounted over the network. If the
operating system caches the network mount on the client side, one node may not see what another has
just written to a build log, and the logs get corrupted. TeamCity requires these caches to be
switched off on every node, as the multi-node documentation describes under *High-Availability
Setup → Shared Data Directory*, item *Disable Network Client Caches on Data Directory Mounts*:
`https://www.jetbrains.com/help/teamcity/<major>/multinode-setup.html` (see
[TeamCity documentation](documentation.md#teamcity-documentation)).

TeamCity cannot show how the data directory is mounted, so ask the user to check it on **every**
node:

- **NFS:** the mount options include `lookupcache=positive`. The user can see the active options
  with `nfsstat -m` or `mount` on the node.
- **SMB on Windows:** the client cache registry keys from the Microsoft article linked in that
  documentation section — `FileInfoCacheLifetime`, `FileNotFoundCacheLifetime` and
  `DirectoryCacheLifetime` — are set to `0`.

One node with a different mount is enough to cause corruption. Note whether the corrupted logs
belong to builds whose data a particular node processed: the node with the *Processing data
produced by running builds* responsibility (`CAN_PROCESS_BUILD_MESSAGES`) in
`/app/rest/server/nodes?fields=node(id,url,effectiveResponsibilities($long))`.

**Single node.** The likely cause is that the server stopped abnormally while writing: a crash, a
killed process, or a full disk. Check the [startup log](upgrades.md#was-there-an-upgrade-and-when) for
restarts around the time of the affected builds, `catalina.out` for `OutOfMemoryError`, and the
health items for low disk space.
