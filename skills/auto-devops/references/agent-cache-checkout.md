# Agent resources, caches and checkout

Run all four checks for each applicable selected job, including executing dependencies
and noncritical branches. Start with configuration and statistics across the selected
graph, then inspect representative artifacts/logs to resolve useful questions. Keep the
existing selection and evidence budgets. Reuse an assessment only when configuration,
revisions, platform and relevant workload equivalence are supported.

These are checks, not a required set of recommendations. A useful outcome may be a
smaller agent, faster feedback, less total execution, fewer transfers, better reliability,
or keeping an effective configuration. Evaluate alternatives against required outputs
and the observed dependency path. State unknown effects; do not invent prices or gains.

## 1. Agent size and resource use through PerfMon

For every selected executing job, check whether representative selected runs have PerfMon
data. Current feature configuration alone cannot establish historical availability.
Inspect the recorded agent shape and effective CPU/RAM limits, including container limits
when applicable. Use existing CLI reads and resolve inherited settings where permitted.

PerfMon publishes hidden artifacts. The following reads were verified with CLI 1.7.0;
check runtime support and use the user's existing connection to the target server:

```sh
teamcity run artifacts RUN_ID --path .teamcity/perfmon --json
teamcity run download RUN_ID --path .teamcity/perfmon --artifact perfmon.csv --output NEW_SCRATCH_DIRECTORY
teamcity api '/app/rest/builds/id:RUN_ID/artifacts/content/.teamcity/perfmon/build_stages.txt' --raw
```

Inspect artifact names and sizes before downloading only the relevant files. Some runs
have `perfmon_runtime.csv` and `build_stages_runtime.txt` instead of, or alongside, final
files. They may cover only part of the execution. Preserve that distinction. Denied,
expired, absent or unsupported data remain explicit gaps; do not widen permissions.
If no data was collected, a next check can propose recording it on future representative
runs for separate approval. This is an evidence-collection step, not an optimization gain.

Parse captured data locally. Verify headers, units, sample coverage, missing values and
timestamp alignment with the run and stages. CSV formats differ; for example, memory
columns may describe used or available memory. Distinguish host memory from agent-process
RAM. Do not equate either with a compiler's heap or a container limit. Retain compact
phase summaries, peaks and sustained utilization; a whole-run average can hide a short
memory peak or a busy compilation phase. Missing samples are unknown, not idle time.
Do not attribute resource use outside the measured interval or from other processes to
this build without evidence. PerfMon disk activity alone does not identify an I/O cause.

Compare resource use with effective vCPU/RAM, step durations, runner/compiler worker limits,
and the amount of independent ready work. Check several comparable runs when available.
Consider these outcomes when supported:

- Trial a smaller or different agent shape when relevant phases retain adequate CPU,
  memory and disk headroom. Account for memory peaks and required tools/platforms.
- Trial more CPU/RAM, faster storage or another suitable shape when sustained pressure
  matches the slow phase. Low CPU use during downloads does not justify more cores.
- Use existing resources better: adjust supported compiler, Maven, Gradle or test-worker
  concurrency, heap limits, or work distribution. Extra workers need independent work
  and memory/I/O headroom; more threads can also slow a build or make it unreliable.
- Keep the shape and address serialized work, checkout, cache misses or external waiting
  when these explain low utilization. An oversized-looking average is not enough to resize.

Name the exact proposed resource/runner change and compare feedback, total execution and
reliability. A smaller hourly rate can cost more if execution grows; a larger agent can
finish sooner and still cost more. Monetary comparisons need the actual billing model
and candidate prices. If a pool/profile serves other workloads, do not recommend changing
all of it from this chain's sample; scope the trial and name the missing fleet evidence.

## 2. Build-cache configuration, contents and sharing

Inventory TeamCity Build Cache and relevant dependency, compiler/task, package-manager,
container-layer and local/remote tool caches. Check every intended producer and consumer
inside the selected graph. A missing TeamCity cache feature does not prove no tool cache
exists. Cache persistence on an agent image or disk also needs evidence of reuse.

For native Build Cache, inspect feature type `jetbrains.buildserver.feature.build.cache`
through the existing feature reads. Resolve `cache-name`, `use-cache`, `publish-cache`,
`publish-cache-rules` and, where supported, `publish-only-changed`. Verify deployed support
and inheritance. Native cache paths are relative to the checkout directory; check the
supported path syntax rather than assuming shell globs or home-directory expansion.

Trace what each expensive step reads and produces. Compare that with cached paths, actual
restore destinations, cache keys and exclusions. Look for useful data omitted from a
cache, regenerated outputs, large irrelevant content, and cleanup/clean tasks that remove
restored data before use. A configured directory or a cache-hit message does not establish
that the expensive task used its contents. Inspect bounded hit/miss, transfer, restore,
publish and task-execution evidence; avoid downloading entire cache archives for analysis.

Check whether all compatible consumers actually restore the intended cache and whether
a suitable publisher makes it available in time. Verify project/branch scope and storage
reachability. Native TeamCity caches support sharing between configurations in the same
project; do not assume arbitrary cross-project sharing. Check the deployed behavior.
For tool caches, verify their own sharing and invalidation model. Compatibility may depend
on OS/architecture, compiler/runtime, dependencies, lockfiles, build options and trust
boundaries. Multiple writers or overly broad keys can overwrite or contaminate useful data.
Credentials and signing material are not cache payloads to propose sharing.

Possible changes include adding missing reusable paths, fixing restore locations, enabling
missing consumers or a suitable publisher, sharing compatible caches, splitting incompatible
keys, removing oversized low-value content, or reducing unnecessary uploads. A supported
remote cache may help ephemeral agents; persistent local caches may help when lifecycle
and locality support reuse. Compare their storage, transfer and idle costs. Disabling an
ineffective cache can help when restore/publish costs exceed the avoided work.

Verify several representative warm and cold runs, including correct behavior on a cache
miss. Keep required release reproducibility and checks; cache eligibility is workload-specific.
Measure avoided work against restore, publish and transfer overhead. Report separate effects
on feedback, agent execution and storage/network cost where known.

## 3. Checkout rules and required source inputs

For every relevant VCS root, inspect effective rules, checkout path mappings, inheritance,
mode and historical association. Compare source-update duration and variation across jobs
and runs. Use bounded setup evidence to separate fetching, working-tree creation, cleanup,
submodules/LFS, retries and downloads where available. A long source-update stage does not
identify which part is slow. Fresh directories and repeated clean checkouts need a reason.

Audit required inputs before proposing path changes: shared build scripts, wrappers,
parent POMs/BOMs, version files, dependency locks, tests, resources, licenses, submodules
and generated or downloaded inputs as relevant. Use source at a verified revision when
available; an incomplete local static audit supports a candidate, not a complete allowlist.
Preserve checkout mappings and required outputs. Check helper/template semantics because
custom rules can replace inherited/default exclusions.

Consider narrowing broad rules to supported required paths, removing stale exclusions
that cause missing inputs or compensating downloads, or eliminating redundant source
checkouts when declared artifact inputs already provide the required work. Investigate
unnecessary clean checkout or lost checkout state when lifecycle evidence supports it.
Retaining state can add storage/idle cost and may be unsuitable for the workload.

Compare the effect on VCS change detection, required triggers, revision consistency and
build reuse as well as checkout time. Narrow rules alone do not prove that unaffected
modules will stop rebuilding. Validate a proposed input set with a separately reviewed
fresh-checkout trial and the required tests/artifacts; keep gains unknown until supported.

## 4. Sparse checkout on build agents

Check this separately from checkout-rule contents. Rules select paths; sparse checkout
is an agent-side mechanism that can avoid materializing unwanted working-tree files.
Correct rules do not prove that this mechanism ran efficiently. Sparse checkout with
rules that include nearly everything may save little.

For relevant Git roots, establish the actual agent/server checkout mode, deployed Git
plugin and Git support, resolved `teamcity.git.useSparseCheckout`, and any documented
fallback or override. The inspected Git plugin defaults this parameter to true and enables
sparse checkout when selective rules require it. An absent parameter is not proof it is
disabled; a true value is not proof it ran. Verify the deployed version and rule support.
An entire-root mapping such as `+:.=>subdirectory` does not itself select a smaller tree.

Seek bounded checkout log evidence or already available build diagnostics for the actual
mode and applied patterns. Unsupported rules/client versions, a disabled override or a
configuration failure may prevent the intended mechanism. A log message saying "full" or
"clean" checkout describes freshness and does not by itself prove sparse checkout is off.
If available reads cannot establish runtime behavior, report it as unverified. Do not run
agent commands or edit `.git` state to inspect or fix it during this analysis.

Depending on evidence, keep effective sparse checkout, propose a supported Git/client
upgrade or rule/mapping correction, or remove a disabling override after checking why it
exists. Pair sparse checkout with a proven required input set when rules are too broad.
Mark it inapplicable for a VCS/workload that cannot benefit, with a scoped explanation.

Measure working-tree time, disk use and total source-update time in a separate trial.
Sparse checkout does not promise a smaller repository fetch, object database or history;
it is distinct from shallow/partial clone and mirror strategy. If transfer dominates,
investigate the supported transfer strategy rather than assigning that time to sparse
checkout savings. Preserve required repository operations and build behavior.
