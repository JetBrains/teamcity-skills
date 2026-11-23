# Configuration best-practice review

Review the requested questions across the selected jobs and dependency edges. For a general
best-practice review, assess the categories below where relevant, with explicit scoped
exceptions or unknowns. A narrow question can select only relevant categories; explain
that scope and do not claim a complete pipeline audit. Existing native health reports,
if accessible through supported reads, are useful leads; their absence is not a pass.

Use `bestPracticeAssessment` with the stable `checkId` values below. Split findings when
jobs differ. A satisfied or not-applicable verdict covers only its named jobs and question.
Use effective settings and supported behavior, not names, defaults or personal preferences.
State the concrete consequence and check the intended workflow before recommending a change.

## Dependencies and triggers

### `chain-dependencies`

When a consumer needs a particular upstream result, shared source snapshot or dependency
parameters, check that the required snapshot/artifact relationships express that contract.
A finish-build trigger alone starts work after an event; it does not by itself guarantee
the watched build's revisions, artifacts or branch. Prefer an explicit build chain for a
coherent pipeline. Check revision synchronization, reuse suitability and dependency failure
actions rather than merely the presence of a snapshot dependency.

Do not mechanically remove every finish-build trigger. Adding a snapshot dependency to
the watched configuration can preserve intentional finish-trigger behavior while binding
the builds correctly. An event-only workflow may intentionally use different revisions
or inputs. Compare those options with triggering the terminal consumer and letting its
snapshot dependencies schedule the chain. Preserve required event, branch and release behavior.
Verify the deployed version and actual relationships before asserting a historical mismatch.

### `trigger-placement`

Inspect duplicate triggers within a configuration and overlapping triggers on sequential
configurations, including templates. Compare effective type, roots/path rules, branch/PR
filters, quiet periods, schedules, parameter overrides and dependency-change watching.
Trigger rules must reference roots attached to the job or relevant snapshot dependencies.

If downstream B depends on A and B's VCS trigger already covers the relevant dependency
changes, an equivalent VCS trigger on A can be redundant. Consider retaining the necessary
terminal trigger and removing the redundant one. Check whether A also serves independent
consumers or provides a deliberately earlier status. Different branch/rule/customization
coverage may make both necessary. Shared commits or similar trigger names do not prove
equivalence. Do not remove required scheduled/manual/release entrypoints or assume new
triggers are needed on every chain member.

## Artifact contracts

### `artifact-packaging`

Run [the artifact publication/archiving check](artifacts.md). Many loose small files can
create substantial upload/download overhead; this is also a mandatory optimization check.
Preserve report browsing, archive paths and consumer compatibility. Archiving everything
is not a universal rule, and packaging CPU or selective-download needs may change the choice.

### `artifact-provenance`

Check that consumers get the intended producer build, branch and revision. For coupled
chain inputs, compare an artifact dependency bound to the same snapshot chain with a
floating latest-successful selector. A finish event plus a floating selector can race
with another producer build. Do not claim a race occurred without evidence, and retain
intentional latest-compatible/nightly dependencies when that is the declared contract.

Verify required versus optional rules, extraction/mappings, cleanup of stale destination
files and whether cleanup/retention can remove artifacts still needed by known consumers.
Check that the required artifact and failure behavior are actually enforced. Do not infer
all external consumers or change global retention from one selected chain. Missing consumer
scope is a limitation on a safe path/retention change.

## Execution and maintenance

| `checkId` | Questions, supported recommendations and exceptions |
| --- | --- |
| `failure-and-status` | Do dependency failure actions, step run conditions, exit-code/test failure settings and required status publishers preserve the intended gate? Look for failures masked by unconditional success, deployment after a failed prerequisite, or a required status tied to only part of the work. Preserve always-run cleanup, diagnostics and intentional allow-failure jobs. Confirm actual required statuses; do not invent organization policy or claim that all failures must stop all steps. |
| `settings-maintenance` | Resolve inheritance, parameter references and supported runner/tool versions. Check accidental template overrides, stale copy/pasted settings, conflicting duplicated definitions and hidden environment assumptions. Consider sharing stable common settings or recording versions/configuration in the existing management system when drift is evidenced. UI-managed settings, deliberate overrides and different team policies are valid; do not force Kotlin DSL/YAML conversion or pin every latest dependency by taste. |
| `agent-and-timeouts` | Are tool/platform requirements necessary and satisfied, working directories and resource limits suitable, and timeouts/cleanup appropriate for the workload? Consider correcting stale agent-name pinning, undeclared tool assumptions, hung-build exposure or a timeout that aborts valid long work. Preserve required isolation, locks and long release operations. Do not remove constraints or choose a timeout from wall duration alone. Load resource analysis only for a sizing/performance claim. |
| `credentials-and-trust` | Check relevant secret references, permissions and trust boundaries when they affect the reviewed settings: literal credentials, untrusted PR code reaching deployment/signing secrets, or overly broad credentials used by a step. Redact values and cite location/parameter identity only. Recommend the supported credential mechanism or a scoped trust/gate change after confirming policy. Do not turn this into an unsolicited account-wide security/compliance audit or request wider access. |
| `checkout-and-cache` | Do rules include required source/build inputs, preserve checkout mappings and respect isolation? Are cache contents, keys and producer/consumer scopes compatible with reproducibility and trust? Check stale outputs hiding missing inputs and clean-checkout requirements where relevant. Use the corresponding sections of [agent-cache-checkout.md](agent-cache-checkout.md) for details; PerfMon, cache benchmarks and cloud billing are not prerequisites for a settings verdict. |

Use the existing optimization findings for an overlap instead of emitting the same action
twice. A recommendation may have correctness/reliability/maintainability benefits with
null time and monetary impact. Explain why the change matters, the applicable exception,
the supporting settings, and manual verification of both the intended behavior and regressions.
Do not invent a numeric saving to make a best-practice improvement fit the report.

## Server database: `server-database`

Check once per reviewed server, not once per agent/job. Record `scope: server`; `jobIds`
names only the affected selected workflow. For production use, an embedded HSQLDB database
is a reason to recommend a planned migration to a supported external DB. Confirm intended
use: a short-lived evaluation, test or disposable demo may intentionally use HSQLDB.
Do not infer production use from a server hostname or configuration name alone.

The generic CLI can read this narrowly scoped health signal when supported and permitted:

```sh
teamcity api '/app/rest/health?locator=global:true,healthCategory:internal_db_in_use,reportType:DatabaseHealthReport,count:10&fields=count,healthItem(identity,severity)'
```

An `InternalDB_Warn`/`InternalDB_Critical` item is positive HSQLDB evidence. The inspected
server emits these only above internal size thresholds. An empty response is therefore
**not** proof of an external database; neither is the existence/absence of a registered
health category. This read was verified with CLI 1.7.0, but its empty result left the
engine unknown. The standard server metadata inspected did not expose a general DB-type field.

If permitted metadata cannot establish the engine, mark the check unverified and name
administrator confirmation of the sanitized database type as the next check. Denied or
unsupported reads remain gaps. Do not query database tables, execute SQL, create backups
or support archives, retrieve JDBC URLs/passwords, inspect local database credential files,
or request broader privileges just to identify the engine. A managed provider may own the
database choice; do not propose a customer-controlled migration without checking that scope.

A supported finding can recommend an administrator-planned external-DB migration with
backup/restore validation and an appropriate maintenance window. It does not claim that
HSQLDB caused a measured delay or estimate a speed gain without separate evidence. The
analysis performs no migration or server change.

## Sources and interpretation

- [Finish-build triggers and snapshot dependencies](https://www.jetbrains.com/help/teamcity/configuring-finish-build-trigger.html): documents the limitations of a finish trigger alone and combining it with a snapshot dependency.
- [Artifact publication and archive rules](https://www.jetbrains.com/help/teamcity/configuring-general-settings.html#Artifact+Paths): documents archive destinations and publication path behavior.
- [External database setup](https://www.jetbrains.com/help/teamcity/set-up-external-database.html): explains evaluation versus production database choices.

TeamCity also implements health checks for redundant/duplicate VCS triggers, invalid trigger
root rules, reuse-setting conflicts and many small published artifacts. Treat these as
contextual checks. Runtime version support, resolved settings and the user's workflow
determine applicability; an internal health-report threshold is not a universal policy.
