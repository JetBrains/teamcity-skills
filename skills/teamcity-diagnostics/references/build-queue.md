# Builds Stuck in the Queue

When builds do not start and sit in the queue, find out what they wait for, then whether the queue
processing itself keeps up, then whether there are agents to run them.

## 1. What the builds wait for

Every build records how long it waited for each reason. Look at a few of the stuck builds and at
the queue as a whole:

```bash
# the stuck builds and their current reason
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/buildQueue?fields=count,build(id,buildTypeId,queuedDate,waitReason)'
# all reasons with their waiting time, for a build still in the queue
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/buildQueue/id:<build-id>?fields=waitReason,queuedWaitReasons(property(name,value))'
# the same for a build that has started or finished, kept as queueWaitReason:<reason> statistics (ms)
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/builds/id:<build-id>/statistics'
```

The statistics endpoint works only once a build has left the queue; builds that waited long and
then started show what held them up.

Group the builds by reason. The server-wide view is the
`queuedBuild_waitingTime_milliseconds_sum{reason="..."}` metric (see
[Server Metrics](server-metrics.md#server-metrics)). Then follow the reason that dominates:

- **No compatible or idle agents** — go to step 3.
- **Waiting for snapshot dependencies, running-build limits, a paused configuration** — the builds
  wait for other builds or for settings, not for the server. Name the dependency or limit.
- **Waiting for the build queue distribution process**, **Build queue synchronization delay** — the
  queue processing is slow: go to step 2.

## 2. Is the queue processing slow

Take two [metrics](server-metrics.md#server-metrics) snapshots a minute apart and look at:

- `build_queue_processing`: its increase per second should be in the **thousands**. Far less, with
  builds waiting, means the queue processing is the bottleneck.
- `process_queue_parts_milliseconds_sum{part="..."}`: the part whose sum grew most is where the time
  goes.
  - `compatibleAgents` or `compatibleVirtualAgents` — matching builds to agents or to cloud images
    is slow: many agents or cloud images, or requirements that are expensive to check.
  - `preconditions` — the checks before a build may start, including those added by plugins;
    a [third-party plugin](plugins.md#third-party-plugins) can be the cause.
  - `optimization` — finding equivalent builds to reuse in build chains.
  - `startBuilds`, `startBuildsOutsideQueueLoop` — creating and starting the builds. Starting a
    build on its agent runs in the [normal executor](server-metrics.md#what-to-look-at); a growing
    `executors_normalExecutor_queuedTasks` means that pool is saturated and builds start late.
  - `other` — the rest.
- Confirm with [thread dumps](thread-dumps.md#reading-thread-dumps): the thread processing the queue shows the same
  part. Check its database waits too: a slow database slows every part.

## 3. No compatible agents

The builds have no agent to run on. That means one of:

- **All compatible agents are busy and builds do not finish.** Compare `builds_running` with
  `agents_connected_authorized`, and check that `builds_finished` keeps growing. If builds do not
  finish, look at the running builds: [hanging builds](hanging-builds.md#hanging-builds) hold their agents, and so do
  builds that finished on the agent but not yet on the server (see the build log message metrics).
- **No agent matches the builds' requirements.** `build_queue_incompatible` counts such builds. For
  one build, start from `/app/rest/buildQueue/id:<build-id>?fields=compatibleAgents(count)`. To see
  why a particular agent does not match, use `/app/rest/agents/id:<agent-id>/incompatibleBuildTypes`
  with the fields below — it checks the agent against every build configuration on the server, so
  on a large server it is a heavy request: run it once, for the one agent that should have taken
  the build.
  - The answer lists every build configuration the agent cannot run, not only the one you are
    after, and it cannot be narrowed to one configuration on the server: on a large server it was
    about 4.4 MB for 29,000 configurations. Save it to a file and search there, as with logs.
  - The reasons come back only when you ask for them. Without the reason fields each entry carries
    just the build configuration. Ask for all of them in that one request:

    ```bash
    TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
      '/app/rest/agents/id:<agent-id>/incompatibleBuildTypes?fields=count,compatibility(buildType(id),incompatibilityDescription,incompatibleRunner,unmetRequirements($long),undefinedParameters($long),invalidRunnerParameters($long),missedVcsPlugins($long))' \
      > incompatible-<agent-id>.json
    grep -n -A30 '"id": *"<build-type-id>"' incompatible-<agent-id>.json
    ```

  The check evaluates the current settings, while a queued build keeps the settings it was queued
  with: after a fix, the build may need to be re-queued. Agents may also be disconnected, unauthorized, disabled or in another pool —
  see agents and pools in [Health and load](rest-api.md#health-and-load).

  A common hidden cause: a parameter reference that no agent can resolve becomes an implicit
  agent requirement. A classic example is `%build.vcs.number%` in a configuration with several VCS
  roots — then only `build.vcs.number.<VCS root id>` exists, and the build waits for "compatible
  agents" that can never appear. The incompatibility details list such unmet requirements.
- **Cloud agents do not start.** The builds would run on cloud agents, but new instances do not
  come up. Look at:
  - errors on profiles, images and instances:
    `/app/rest/cloud/profiles?fields=cloudProfile(id,name,error(message,detailedMessage))`,
    `/app/rest/cloud/images?fields=cloudImage(id,name,errorMessage,error(message,detailedMessage),newInstanceLimitation)`
    and `/app/rest/cloud/instances?fields=cloudInstance(id,name,state,startDate,errorMessage)`;
  - `teamcity-clouds.log` on the server, for the provider's own error messages.

  Common causes are the cloud provider refusing new machines — quota or instance limits, no free
  IP addresses left in the subnet, no capacity for the instance type — wrong credentials, or the
  started machine not reaching the server: an instance that is running but never shows up as an
  agent points at network connectivity or at the agent not starting on the image. The image's
  `newInstanceLimitation` says when TeamCity itself does not start more instances (the image or
  profile limit is reached).
