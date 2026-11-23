# Settings options for a TeamCity admin

Use this module for every new report. Write schema version 2, using the existing evidence
and assessment sections. JSON is the source for the HTML companion. Present choices an admin can review
or investigate; do not turn an incomplete analysis into convincing settings advice.

## Describe the problem, scope and priority

Each recommendation records `problem` separately from `proposedChange`. Explain the observed
work or configuration concern, then the proposed action. Use `priorityReason` to explain
its position relative to other options, considering evidence, likely benefit, effort and risk.
Unknown effort or gain stays unknown. No numeric optimization score is required.

`scope.jobIds` lists every affected selected configuration, including executing children.
Record `impactBeyondSelection` as `none`, `known` or `unknown`, with a reason and evidence.
A project, template, cloud profile or shared DSL helper can affect other workflows. A small
selected chain does not prove that a shared edit has a small impact. Describe known wider
effects; unresolved wider impact blocks readiness. Do not fetch other projects or broaden
permissions just to complete this field.

Use `collection.jobs[].name` and `.url` for configuration labels and navigation. Names and
URLs may be null when unavailable. A generated ID is not a friendly display name or proof
of its editable source. Reuse explicit runtime mappings and actual source provenance.

## Define each change

`changes` holds one or more related edits, each with a unique ID, `setting`, `operation`,
`location`, `currentValue` and `proposedValue`. Use the real setting name/key when established.
For a manual infrastructure procedure, use `operation: procedure` and a precise descriptive
setting name. Do not invent a CLI parameter to represent a database migration or image change.

- `location` identifies the actual editable owner: TeamCity settings, a template/project,
  YAML/DSL file, cloud profile or external configuration. Record the entity ID, setting
  section or file path, optional HTTP(S) URL, evidence and reason. `verified` requires an
  established owner and path. Otherwise use `unresolved` and null unknown fields. Current
  generated YAML and a pipeline ID alone do not prove which DSL file must be edited.
- Generated job defaults are not editable sources. Trace the source or template instead
  of recommending an edit to a virtual job's classic settings. Read-only location discovery
  uses the existing CLI/local-checkout scope; denied reads remain gaps.
- `currentValue` distinguishes `known`, `absent` and `unknown`. A known or confirmed absent
  value needs evidence. Keep the actual JSON type. Unknown and absent use null; a known
  value can itself legitimately be null. Historical settings alone do not establish today's
  value: leave it unknown and explain the historical observation in the reason.
  Record `inheritance` as `local`, `inherited`, `not-applicable` or `unknown`. Trace inherited
  settings to their owner; a deliberate child override is a separate choice with wider
  maintenance implications. Unknown inheritance blocks a ready-for-review verdict.
- `proposedValue` is `specified` or `unresolved`. Keep exact rules, booleans, lists or other
  values as data rather than burying them in prose. An unresolved value is null with a
  reason. `remove` uses a specified null value to represent removing the setting/step.
  A procedure's value can describe its reviewed target and required steps. Keep credentials,
  scripts unrelated to the change and guessed configuration values out of the report.

## Make readiness explicit

`ready-for-review` means the admin has a defined option to review or trial. It requires known
current state, specified proposed values, verified edit locations, understood wider scope,
a specified rollback and no open prerequisites. It does not authorize applying the change.
Unknown savings or an unverified association with old performance do not alone block a
current-settings change. They constrain the benefit claim and verification plan instead.

`needs-investigation` means at least one decision-critical prerequisite is open. Record each
prerequisite's ID, `check`, state, evidence and `nextAction`. Explain what the check will
establish so the admin can decide what to do next. Satisfied checks need evidence. Empty
generic instructions such as "investigate further" do not define a useful next action.

For example, broad NuGet checkout rules plus slow source update support an input audit.
They do not supply a safe replacement allowlist. Keep the proposal unresolved until required
root/sibling inputs are established. Disabled Gradle caching supports checking task/key reuse;
it does not establish a backend, compatible readers/writers or a net saving.

Assessment states do not determine readiness. Reading settings, counting rows or observing
shared run IDs cannot establish a full reuse-suitability review. Do not promote an option
because a related row says `assessed` or `satisfied`. Both require their own scoped evidence.

## Compare and verify options

`alternatives` references other complete recommendation IDs addressing the same problem.
Each alternative has its own readiness and changes. `alternativesReason` explains the choice
or why no supported alternative is listed. An empty list is valid; compare with keeping the
current settings. Do not pad the report with a generic feature menu or link unrelated actions
as alternatives. Image, cache, checkout and warm-capacity benefits can overlap.

`rollback` records `specified` or `unresolved`, steps and a reason. Name how the prior source
or settings would be restored and what state/artifacts must be preserved. For migrations or
shared infrastructure, do not pretend reverting one parameter restores lost state. Unresolved
recovery keeps the option in investigation. Nothing is executed by the analysis.

Keep `manualVerification` for the reviewed trial and before/after comparison. It covers
correctness, reliability, feedback, distinct agent work and cost when available. Put essential
preconditions into `prerequisites`; long verification prose must not hide an undefined change.
The schema and validator catch structural inconsistencies, not the truth of an analysis.
