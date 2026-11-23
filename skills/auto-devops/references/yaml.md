# YAML pipelines and generated jobs

Analyze a YAML pipeline on its own or within the selected classic chain. Keep the same
job/run/history/log budgets. Current pipeline definitions, generated job instances and
historical executable settings are different evidence sources. An empty classic step list
does not show that a generated job has no steps.

## Identify the pipeline and actual jobs

For an explicit pipeline ID, `teamcity pipeline view PIPELINE_ID --json` returns
`headBuildType.id`; use that head for bounded branch history. Keep a selected classic
wrapper as the report target when it contains a pipeline. Do not replace its scope with
all runs of the nested pipeline.

Use the following CLI GET for selected runs when pipeline membership is unclear:

```sh
teamcity api '/app/rest/builds/id:RUN_ID?fields=id,buildTypeId,pipelineRun(pipeline(id),build(id,buildTypeId)),pipelineRunJob(id,name,pipelineRun(pipeline(id),build(id,buildTypeId)))'
```

`pipelineRunJob.id` is the YAML job ID. The enclosing build ID is its actual run;
`buildTypeId` is the generated configuration ID. `pipelineRun.build.id` is the head run.
Record these returned associations. Never infer them from names or ID prefixes. Shared
builds may belong to more than one head; reconcile mappings with the sampled run graphs.
The returned head is the original/surviving head, not a list of all consumers. Do not
expand an unrelated original head merely because a selected root reuses its job.
Keep distinct generated IDs under the existing job cap and deduplicate actual run IDs.
Only expand selected dependencies within the remaining budgets. Pipeline job declarations
without an observed run are configuration coverage, not measured execution.

## Read source and historical execution

For current server-held YAML, use `teamcity pipeline pull PIPELINE_ID` with stdout captured
locally, or `-o` to a new temporary file. It refuses pipelines whose YAML is stored in VCS.
That refusal does not mean the server has no YAML. Try a supported CLI GET on
`/app/pipeline/PIPELINE_ID` and inspect its `yaml` field locally. It can contain the
current generated YAML even when `storedInRepo` is true. Record this as `server-yaml`;
storage location does not establish historical association. Also inspect
`versionedSettings.storedInRepo`, `filename` and `format`. Project compact configuration
from large responses locally without exposing raw properties or scripts.

For VCS-held YAML, use an existing local checkout when available. Resolve its actual
settings repository and configured file path; do not assume the pipeline's code root also
stores its YAML. The project GETs below expose root/path, but may require EDIT_PROJECT.
Treat denial as a gap; never request broader access just to read them.

```sh
teamcity api '/app/rest/projects/id:PIPELINE_ID/versionedSettings/config?fields=synchronizationMode,vcsRootId,settingsPath,format,buildSettingsMode'
teamcity api '/app/rest/projects/id:PIPELINE_ID/versionedSettings/config/effective?fields=project(id),config(synchronizationMode,vcsRootId,settingsPath,format,buildSettingsMode)'
```

Read local Git metadata and the selected file without changing the checkout. Record the
repository/file, commit or blob used, content SHA-256 and relevant dirty-file state. Use
`git show COMMIT:PATH` for an already available historical object when it helps establish
association. A same-named branch, matching code revision or clean checkout alone does not
prove the YAML/settings revision. When `format` is Kotlin, an existing local DSL file can
explain how the YAML is generated. Record it as `local-dsl`, not `local-yaml`; do not run
the DSL or claim it fully represents the effective generated configuration.
A modified working file is a current proposal, not
historical evidence. Do not fetch missing repositories or run their code as part of analysis.

Historical source can also be available through a CLI GET on
`/app/rest/builds/id:RUN_ID/sources/files/CHECKOUT_RELATIVE_PATH` with `--raw`. It uses that
build's attached VCS roots and checkout rules. Missing source is inconclusive when settings
live elsewhere. URL-encode path segments and check that returned content is the intended file.

When generated classic settings are empty, attempt a narrow historical settings read for
a selected executing job:
`teamcity api '/app/rest/debug/frozenSettings/id:RUN_ID' --raw -H 'Accept: text/plain'`.
This experimental endpoint returns text with password-replaced XML fragments, including runners, features and dependencies
where retained and permitted. Do not request it for a pipeline head: that export recursively
includes its jobs. Capture locally, reject XML entity/DTD expansion, and project relevant
runner IDs/types, commands, conditions, checkout and feature options. No server byte filter
is promised. If the response is too large to process safely, stop and record the gap.
View-settings and runtime-data permissions are required. Missing, unsupported or
not-finalized snapshots stay unknown. A historical snapshot is not current source.

Compare source/run revisions through supported build fields, for example:

```sh
teamcity api '/app/rest/builds/id:RUN_ID?fields=id,settingsHash,currentSettingsHash,versionedSettingsRevision,revisions(revision(version,vcs-root-instance(id,vcs-root-id)))'
```

Use these observations alongside source and graph evidence. Opaque hash equality alone
does not prove source association; a code-root revision is not automatically a settings
revision. Inspect required local/imported definitions when available; unresolved references,
parameters, matrices, generated jobs or server defaults remain explicit gaps. Never expand
YAML expressions by executing scripts, loading custom YAML tags or contacting referenced URLs.

## Assess and report

Use the seven families in [feature-checks.md](feature-checks.md) for YAML too. Compare
YAML dependencies, triggers, conditions, caches, checkout and agent choices with actual
graphs, statistics and historical settings. A YAML dependency declaration is not proof
of build reuse or runtime overlap. Compare exact historical runner IDs with step-duration
metrics; YAML job IDs and classic runner IDs are different identifiers.

New YAML reports include `yaml.sources` and `yaml.jobs`. Each source has a stable `id`,
`pipelineId`, `kind` (`server-yaml`, `local-yaml`, `local-dsl`, `run-settings`), `location`, `revision`,
`contentSha256`, `association`, `runIds`, `evidenceIds` and `reason`. Location is the actual
local path or exact CLI read command. Hash the source bytes locally; use null with a reason
when unavailable. `verified` applies only to the named runs and source. Mark a known
difference `mismatch`; otherwise use `unverified` and explain the missing link.

Each runtime mapping has `pipelineId`, `pipelineRunId`, `yamlJobId`, `jobId`, `runId`,
`sourceIds` and `evidenceIds`. Keep only mappings established by collected metadata;
`sourceIds` references applicable source records and may be empty when source is missing.
All evidence IDs must resolve. CLI evidence commands remain exact executed invocations.
Local file provenance belongs in source records, not a fictional TeamCity command.

Keep current and historical findings separate. Missing current source can leave useful
historical analysis with partial coverage. Name the next useful read. Do not force a
recommendation or conclude `none` while a material source or generated scope is unexplored.
