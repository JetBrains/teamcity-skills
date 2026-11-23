# Cross-job checks and recommendation candidates

Build on [the feature families](feature-checks.md) and [the resource/cache/checkout checks](agent-cache-checkout.md).
Warm-up and splitting are extensions of existing checks, not extra copies of the same
recommendation. Run the cross-job checks below across the selected scope, then investigate
the candidates whose prerequisites are supported. A candidate is not a required change.
Report existing effective behavior, missing evidence and cases where keeping it is better.

## Cross-job checks before ranking

| Check | Evidence and possible outcomes |
| --- | --- |
| Duplicate and superseded work (`build-reuse`, `triggers-and-queue`) | Compare trigger causes, branch/revision/parameter/settings identity, actual shared run IDs and required statuses. Look for overlapping PR/push triggers, repeated compilation or packaging, and old queued work superseded by a newer revision. Consider correcting trigger overlap, supported queue optimization, appropriate quiet periods, or sharing a common build result. Quiet periods can delay the first result; cancellation may be unsuitable for releases or deployments. Do not call builds equivalent from commit IDs alone. |
| Dependency ordering and handoffs (`parallel-execution`, `build-reuse`) | Check which dependencies provide required inputs, whether independent work is unnecessarily serialized, and whether a shared result is rebuilt downstream. Consider removing unnecessary ordering or producing an immutable artifact once for compatible consumers. Preserve synchronization, required gates and deployment order. Apply the splitting analysis below when separate jobs would help. |
| Artifact and transfer overhead (`build-reuse`, `parallel-execution`) | Run [the artifact archiving/publication check](artifacts.md), explicitly including per-file overhead from many loose small files. Also check whole-distribution downloads for a small input, duplicate packaging/transfers, repeated container pulls and repository delays. Consider targeted archives/selection or an available nearer registry/proxy/cache, with packaging, storage, network and colocation costs. |
| Failure and retry waste (`conditional-execution`, `triggers-and-queue`) | Use failed/canceled/retried runs as a separately identified context sample within existing limits. Inspect flaky tests, transient infrastructure failures, blanket retries and expensive work after a decisive failure. Consider fixing the cause, restricting retries to appropriate failed work, or moving cheap decisive checks earlier. Keep required checks and useful diagnostics; do not label a test unnecessary merely because it fails. Successful-run baselines and wasted failed-run work are different quantities. |
| Compatible capacity and contention (`agent-capacity`, `triggers-and-queue`) | Compare queued jobs' requirements and concurrency/shared-resource restrictions with accessible compatible capacity. Investigate stale agent-name pinning, unnecessarily narrow requirements, idle eligible shapes, or batch work delaying interactive PR checks. Consider correcting an obsolete restriction, supported capacity partitioning or priority settings. Requirements may enforce real tool/platform/isolation needs. Do not infer cross-project contention or spare capacity from this chain's sample alone. |
| Feedback delivery (`triggers-and-queue`) | Check VCS detection, queueing, finalization and required-status delivery using the boundaries in [timing.md](timing.md#the-wider-developer-feedback-interval). Consider supported trigger/detection or status-publisher corrections where those cause delay. Distinguish an early useful result from the final required status. Missing event/publication timestamps leave the full developer interval unmeasured. |

## 1. JetBrains-hosted agent billing

When recorded agent metadata and account information establish JetBrains-hosted usage,
check whether the account offers per-minute and per-month options for compatible capacity.
Do not infer the provider or billing mode merely from a TeamCity Cloud URL. Current prices,
eligibility, included credits, commitments, usage accounting and capacity terms need evidence;
the CLI may not expose billing data. Request missing inputs as a next check rather than
inventing a tariff or claiming access to an account-wide usage report.

For sustained per-minute usage, compare the effective usage charge with a monthly option
for the same required shape and concurrency. Check the billing period, burst demand,
unused capacity, startup/idle charging, rounding and overages where applicable. Execution
seconds from the sampled chain are neither billed minutes nor the whole month's demand.
Do not silently expand the run history or other projects to estimate monthly utilization.

Possible outcomes are a monthly baseline with per-minute burst capacity where supported,
retaining per-minute capacity for irregular demand, or reducing an underused monthly
commitment. For a simple like-for-like comparison, a break-even calculation can divide
the monthly fee by the effective per-minute rate; state the assumptions and include other
contract costs before applying it. Compare total cost at the required service level, not
just advertised rates. Keep monetary values unknown when inputs are missing. Any plan
change or purchase remains a separately reviewed owner action.

## 2. Prepared cloud-agent images

Inspect repeated agent upgrades, tool installation, Git cloning/fetching, dependency
downloads and container pulls across comparable runs. Check whether their matching cloud
profile/provider permits a custom image and whether the same useful contents recur often
enough. A long build alone does not establish an image opportunity. Link this finding to
the cache and checkout assessment rather than counting their avoided work again.

Consider preinstalling supported tools/SDKs, useful package/dependency caches, or a suitable
Git mirror/seed. Match paths, ownership, platform and versions to the actual build agent
and tools. A seed still needs to synchronize to the requested revision; a baked checkout
or dependency set must not silently replace current source, lockfiles or required updates.
Compare a focused image with a large universal image: extra image transfer/boot time can
erase the saved setup, and contents can become stale or unused.

For AWS profiles, consider AMI Builder tooling when installed and compatible. The inspected
AWS Image Builder plugin (`aws-image-builder-plugin`, runner `awsImageBuilder`) supports
agent AMIs, included VCS mirrors and provisioning scripts. Other/older AMI Builder versions
need their own capability check. Do not assume AWS AMIs apply to every provider or that
JetBrains-hosted agents expose custom-image controls. Verify the supported workflow;
the analysis does not execute provisioning scripts or build an image.

Include image creation, periodic rebuilds, storage and maintenance in the cost comparison.
Check agent/server compatibility and an update process. Keep credentials, agent identities
and signing material out of an image proposed for reuse. Compare several launches and
correct warm/cold builds after a separate trial. The desired outcome is lower ready-to-run
or setup time, fewer repeated downloads, or more consistent environments; gains depend
on image use and amortized preparation cost.

## 3. Pre-warmed agents and lifecycle

Investigate this when finalized selected-run statistics repeatedly report
`queueWaitReason:Waiting_for_starting_agent` or other evidence identifies cold preparation.
Map those runs to their actual compatible profile/shape and observed dependency path.
Queue-reason values may overlap; this reason alone does not isolate all startup cost,
prove that more agents are needed, or establish that a warm pool would have served the job.

Check supported ready/minimum capacity, preparation or warm-up settings, concurrency,
idle lifetime and termination behavior. Determine whether preparation includes agent
upgrades, tools and useful caches. A nominally started machine that still needs a long
upgrade may not deliver the expected feedback benefit.

Consider a small compatible ready pool, supported preparation before a predictable burst,
or a bounded longer idle lifetime when recurring demand can reuse prepared capacity.
Compare those with a faster image/startup path. An alternative outcome is shorter idle
retention or a smaller warm pool when paid idle time exceeds its value. Do not turn a
single cold start into a recommendation for permanently idle capacity.

Evaluate the user's actual feedback goal, potentially commit push/PR event to required
status publication, using [the timing boundaries](timing.md#the-wider-developer-feedback-interval).
Pre-warming a non-governing branch may not shorten that interval. Compare median and
tail waits where the sample supports them, total execution, paid idle time and reliability.
Scope any proposed pool/profile change to known workloads; wider demand and billing gaps
remain explicit. The skill does not start agents, create schedules or change termination.

## 4. Split or reorder work for parallel execution

Use the observed graph, exact runner timings and available bounded test timings to find
long governing jobs, unnecessary serial edges and uneven shards. Check existing compiler/
runner concurrency first; splitting into jobs and using more workers inside a job are
different choices. Verify compatible capacity, not just the global agent count.

Consider supported native parallel-test execution, or manual jobs that split tests,
compilation modules, packaging or other independent work. Propose a concrete split and
its required inputs/outputs. Balance test shards by observed duration and variability
rather than test count alone. Compile shared prerequisites once when correct, then pass
immutable artifacts to consumers; duplicating a complete build in each shard may cost more.

Preserve required coverage, fixture isolation, result/coverage aggregation, artifact
assembly, revision consistency and correct ordering. Name serial portions and join costs.
Recompute the governing path after the proposed split. Account for extra checkout,
agent startup, cache restore, transfer and report-merging work, plus agent/license limits.
More parallel jobs can shorten feedback while increasing execution cost or queue contention.

Possible outcomes include a balanced split, removing one unnecessary dependency edge,
consolidating tiny shards whose setup dominates, or keeping the current layout. A trial
must compare both feedback and distinct-run execution and retain the same required checks.

## 5. Spot or interruptible cloud capacity

For user-managed cloud profiles, check whether spot/preemptible capacity is supported and
already configured for the selected workloads. Inspect the actual provider/profile/shape,
available interruption history, retries and the required service level. Do not infer spot
use or eligibility merely from the provider, instance name or a low advertised price.

Consider spot capacity for restartable, idempotent work when lost work, interruption rate,
availability and recovery overhead still support a lower total cost. Check supported
checkpointing/resume and fallback capacity where relevant. Include repeated checkout,
cache warm-up, artifact recovery, retries and queue delay in the comparison. More cheap
attempts can cost more than one reliable run or miss an important feedback deadline.

Possible outcomes are a limited spot pool for suitable jobs, a mixture of spot and stable
capacity, an available fallback, or moving interruption-sensitive work back to stable
capacity. Preserve release/deployment side effects and required completion guarantees;
do not recommend spot for non-restartable work from rate information alone. Current
provider prices, billing and interruption data remain required for a monetary estimate.
The skill proposes a reviewed trial; it does not provision instances or change a profile.

## Applying the candidates

Use existing family rows to explain the specific evidence and remaining question. Emit a
ranked recommendation only when its applicability and proposed change are supported;
otherwise record the next useful read/input. Do not fill the report with a generic menu.
Candidate effects overlap: a prepared image, warm pool, better cache and smaller checkout
can target the same setup interval. Compare alternatives or a combined trial and do not
sum their supposed savings. Prices and account/fleet data remain optional inputs with
explicit gaps; missing them does not block useful analysis of the selected chain.
