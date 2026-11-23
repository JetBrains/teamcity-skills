# Existing TeamCity optimizations

Use this module for `optimization` or `both`. A settings-only review uses
[best-practices.md](best-practices.md) and loads optimization detail only for a relevant
performance claim. For optimization, run the four checks below; load only the matching
sections of the detailed resource guide while investigating each check. Load specialized
billing/image/warm-up/splitting/spot-capacity sections when the initial evidence calls for them.

Assess these feature families before ranking proposals. Prefer a suitable existing TeamCity
feature over custom machinery when evidence supports it. A feature being enabled does not
prove it works well. Being disabled does not prove that enabling it will help.

Run [the four explicit checks](agent-cache-checkout.md) for each applicable selected job:
PerfMon-based agent sizing/utilization, build-cache contents and sharing, checkout rules,
and agent-side sparse checkout. Map them to `agent-capacity`, `caching`, and `checkout`;
resource-driven concurrency proposals also involve `parallel-execution`. Checkout rules
and sparse checkout need separate findings within the checkout row. One does not prove
the other is effective. Keep a row unverified when a relevant required check is unresolved,
while retaining supported observations and recommendations from the other checks.

Also run [artifact publication and archiving](artifacts.md) on relevant producers and
consumers. Check many loose small files explicitly; artifact transfer cost is not only
total payload size. Keep this finding with related `build-reuse`/`parallel-execution`
observations and share a single action with any best-practice finding.

Run the [cross-job checks and recommendation candidates](recommendation-candidates.md)
for duplicate/superseded work, dependency ordering, artifact transfers, failure/retry waste,
capacity constraints and feedback delivery. The same reference expands the existing
warm-up and parallel-execution checks and covers billing choices, prepared agent images
and spot/interruptible capacity.
Use the existing seven families; do not create duplicate recommendations for their overlaps.

## Apply the checks across the selected graph

The target identifies the analysis boundary. Assess every selected job inside it, including
executing dependencies, YAML jobs and noncritical branches. Build a job-by-feature coverage
matrix from the collected graph; a verdict about the head never covers its descendants.
If a cap or denied read leaves a job outside that matrix, name the omitted scope.

Checkout, tool caching, step conditions and agent-resource use usually belong to executing
jobs. A composite's lack of agent work says nothing about those features in its children.
Job conditions, reuse, trigger placement, queueing and dependency ordering can also affect
composites and the relationships between jobs. Check those relationships before excluding
a family merely because the head has no steps or agent.

Compare collected statistics across all selected jobs before choosing deeper reads or
ranking proposals. For checkout, compare source-update time and variation with each job's
execution, rules and required inputs. For other families, compare the relevant runner,
queue, reuse and overlap evidence at their actual jobs and dependency edges. Consider
execution-cost opportunities on branches that do not govern feedback. A useful proposal
for one job does not finish the checks for other jobs.

Use the available measurements in each job's findings even when an optimization remains
unverified. State the actual run scope and relevant values, then the specific missing link.
Do not replace collected timings with a generic statement that more evidence is needed.
Statistics can support a limited finding without a log; select logs only to resolve useful
remaining questions under the shared budget.

## Read settings, then check behavior

For each selected job, attempt the relevant current settings reads below, alongside its
steps, history and statistics. These are CLI GETs; use the existing read-only environment,
local capture, secret omission and compact projections from [collection.md](collection.md).
Substitute literal job IDs safely. Runtime support still needs checking.

```sh
teamcity job settings list JOB_ID --json
teamcity api '/app/rest/buildTypes/id:JOB_ID/snapshot-dependencies?fields=count,snapshot-dependency(id,inherited,source-buildType(id),properties(property(name,value)))'
teamcity api '/app/rest/buildTypes/id:JOB_ID/triggers?fields=count,trigger(id,type,disabled,inherited,properties(property(name,value)))'
teamcity api '/app/rest/buildTypes/id:JOB_ID/vcs-root-entries?fields=count,vcs-root-entry(id,inherited,checkout-rules,vcs-root(id))'
teamcity api '/app/rest/buildTypes/id:JOB_ID/features?fields=count,feature(id,type,disabled,inherited,properties(property(name,value)))'
teamcity api '/app/rest/buildTypes/id:JOB_ID/agent-requirements?fields=count,agent-requirement(id,type,inherited,properties(property(name,value)))'
```

Preserve effective values and inherited/disabled flags. Check template or project settings
when they affect the result. Unresolved parameter references, incomplete inheritance and
missing properties remain unknown; do not assume defaults. Check each source's association
with historical runs. Trees show relationships, not dependency options or why reuse failed.

Use these families as an assessment checklist, not a requirement to recommend every feature:

| `feature` | Configuration and behavior to compare |
| --- | --- |
| `build-reuse` | Snapshot reuse, successful-only reuse, revision synchronization and same-agent constraints; artifact dependencies where relevant. Compare actual reused run IDs and repeated work across compatible revisions, settings and parameters. Investigate suitability before calling a rebuild unnecessary. |
| `triggers-and-queue` | Enabled triggers, branch/path filters, quiet periods, trigger placement and queue optimization settings. Compare recorded causes, revisions and queue reasons before claiming duplicate builds. Preserve required scheduled and release runs. |
| `checkout` | Checkout rules, checkout mode, clean-checkout policy and supported sparse-checkout settings. Compare checkout stages, changed paths and required build inputs. Exclusions can become stale; narrow rules only with evidence that required sources and tests remain covered. |
| `conditional-execution` | Supported job/step conditions and branch policies. Compare executed/skipped work with required outcomes. Do not remove required PR, test, security or deployment work merely because it is slow. |
| `caching` | TeamCity Build Cache and relevant runner/tool caches, their keys, paths and restore/publish behavior. Compare hits, misses, invalidation and transfer time with avoided work. An enabled cache or repeated package download alone does not establish a useful cache change. |
| `parallel-execution` | Unnecessary dependency ordering, supported parallel-test settings and runner concurrency. Compare the governing path, actual overlap, test distribution and available agents. Splitting work can add setup time, agent execution and cost. Verify runner/server support rather than assuming language support. |
| `agent-capacity` | Agent requirements, pools, concurrency constraints, relevant shared resources, and matching cloud profiles. Compare compatible capacity, startup/idle waits and observed utilization. Assess supported warm-up, agent lifetime and termination settings when relevant. Check spot/interruptible capacity for suitable workloads, including existing usage and interruption/retry costs. |

Probe for recorded PerfMon data on the selected executing jobs as described in the explicit
checks. Discover supported CLI reads for matching VCS roots, pools, agents and cloud profiles
when they resolve a sizing, utilization, caching or checkout question. Wall time alone
does not show a hardware bottleneck.
Do not treat every queue reason as a capacity shortage or recommend raising limits from it.
Earlier startup or longer agent life may add paid idle time. Compare checkout/cache locality
with the scheduling cost of keeping work on the same agent.

Stay within the selected chain and existing job/run/log limits. Cross-project contention,
evicted-build history, missing profile/resource data or inaccessible settings may prevent
verification; record the next useful read instead of silently expanding collection.
Reuse collected settings and representative behavior only when their equivalence is supported.

## Report what was established

New reports include `featureAssessment` as described in [report.md](report.md). Cover every
family above for the selected scope. Split rows when jobs have different settings, behavior
or applicability; do not hide exceptions in a chain-wide verdict.
Cover each selected job in every family, including an explicit scoped reason where a
family does not apply. Group rows only with supporting equivalence evidence. Cite evidence
for every named job; the head's metadata alone cannot support a child job's verdict.
Present the findings with the largest supported time/cost implications first. Keep local
composite exclusions separate from child findings, and summarize the coverage across jobs.

- `assessed`: settings and relevant behavior support the stated, limited finding. Describe
  whether existing settings appear useful or an evidence-backed change is worth testing;
  this state does not certify optimality or require numerical savings.
- `not-applicable`: explain why the feature is unsuitable for these jobs, citing evidence.
  For example, deployment side effects may require a new run even when compilation is reusable.
- `unverified`: say what settings or behavior are missing and give a concrete next check.
  Reading settings without enough behavior evidence leaves effectiveness unverified.

Denied/unsupported reads are gaps, not evidence that a feature is disabled or unsuitable.
Unverified relevant features make coverage partial (or blocked if no useful analysis remains).
They need not prevent another supported recommendation. Do not conclude `none` when a
material unexamined feature could change that conclusion. Cite separate setting and behavior
evidence from each assessment and from any resulting recommendation.

Preserve correctness, security updates, revision consistency and deployment semantics.
Recommendations remain proposals for separate review; the skill applies no changes.
Prepared images, billing choices, warm and spot capacity require the applicability and cost
checks in the candidate reference. Self-hosted agents or extra licenses also require actual
prices, constraints and demand evidence. None is a default recommendation.
Future/dynamic/AI-driven conditions, matrix builds and test prioritization in product notes
are ideas to investigate, not assumed server capabilities or additions to this delivery.
