# Report contract

Use [report.schema.json](report.schema.json), a Draft 7 JSON Schema, as the field contract.
Emit `schemaVersion: 2` for new analyses. The schema also accepts saved version-one reports;
reading old data does not upgrade it or establish missing decision data. Follow
[admin-options.md](admin-options.md) for the version-two fields and readiness rules.
Installation by hand: copy the entire `auto-devops` folder into the agent's skill directory,
keeping `references/`, `scripts/` and `assets/`. Invoke it with a root job ID, branch, and local output file, for example:
“Use auto-devops for Example_Verify on main; save the report to /tmp/chain-report.json.”

- New reports record `focus`: `optimization`, `best-practices`, or `both`, as selected from
  the request. Older schema-v1 reports without this field retain their optimization scope.
  Coverage and conclusion apply to the requested questions, not all possible checks.
- `summary` gives a short explanation and `startingRecommendationIds`. Reference real options,
  including useful investigation candidates; do not infer a starting point from row counts.
- `target` identifies the server/job/branch, per-run VCS revisions when known, and the
  configuration source/revision/association. Empty `revisions` requires an honest
  `revisionNote`; a null configuration revision is unknown, with an explanation.
- Optional `yaml` records source provenance and runtime job mappings for YAML analysis;
  see [yaml.md](yaml.md). Earlier schema-v1 reports remain valid without it.
  `target.configuration.source` can also be `server-yaml`, `local-yaml`, or `mixed`.
  It summarizes the target; source-level associations retain their own scope.
- `sample` records the actual ISO-8601 time window, root IDs, all distinct run IDs,
  successful baseline roots, and the collection limits. No successful baseline is evidence
  of missing performance comparison data, not evidence that the chain is inefficient.
  A current-settings review can have empty run/root arrays when no run evidence is needed.
- Optional `timing` holds derived values and all supporting evidence IDs; follow
  [timing.md](timing.md). Raw command observations must not silently combine other reads.
- Optional `collection` records `budget` (`maxBytes`, `excerptMaxBytes`,
  `discoveryReserveBytes`), `usage` (`exposedBytes`, `breadthComplete`), and one `jobs` row
  per selected job: `jobId`, selected `runIds`, successfully read `statisticsRunIds` and
  `logRunIds`, `state` (`sufficient`, `partial`, `unexplored`), and `reason`. Sufficiency
  in optimization can come entirely from statistics. Successful empty statistics are read coverage,
  not evidence of zero work. List `skips` with job/run IDs and reasons, and prioritized
  `nextReads` with job/run IDs, source (`statistics`, `log`, `configuration`) and reason.
  Include every selected run under its job; list grouping evidence in the reason.
  Budget/usage count actual sanitized serialized log outlines/excerpts, including repeated
  exposure, IDs and timestamps. Metadata/settings/statistics projection volume, full model
  context and provider billing are outside this log budget; never infer bytes from tokens.
  Collection is optional for older v1 reports; new analyses include it. Unexplored/partial
  jobs or an unfinished breadth pass preclude `none` and complete coverage for the requested
  focus. In a settings-only review, sufficiency/breadth concern the selected configuration
  questions; statistics for every selected run are not mandatory.
  Version-two job rows also contain `name` and `url`, each nullable when unknown. Use actual
  display names and returned or established configuration URLs; never invent settings anchors.
- `coverage.state` is `complete` for sufficient supported analysis of the declared sample,
  `partial` for useful analysis with gaps, and `blocked` when evidence cannot support analysis.
  Record missing/denied/expired data, settings association, caps, and truncation in `gaps`.
  Useful supported structure or timing remains partial even when concrete recommendations
  lack evidence. Blocked means too little evidence for any useful analysis.
- `conclusion` is separately `opportunity`, `none` (no supported improvement in the reviewed scope),
  or `insufficient-evidence` for unsupported recommendations. Partial analysis can still
  provide useful observations with this conclusion. `none` and insufficient-evidence
  reports have no recommendations; blocked analysis always has insufficient evidence.
  When observed work/settings support no worthwhile concrete change, choose `none` and
  explain the limited scope; do not invent generic recommendations to fill the list.
  Low gains alone are not failure, and `none` does not prove universal efficiency.
- `featureAssessment` is required for new `optimization`/`both` reports; it remains optional
  for older v1 reports and is not required for a best-practices-only review.
  Follow [feature-checks.md](feature-checks.md). Each row has a `feature` family, scoped
  `jobIds`, `state` (`assessed`, `not-applicable`, `unverified`), `configuration`,
  `observedBehavior`, `evidenceIds`, and `nextCheck` (text or null). Keep configuration
  separate from its observed effect. Assessed/not-applicable rows require supporting
  evidence IDs. Unverified rows require a concrete next check and partial/blocked coverage.
  Evidence IDs resolve to collected observations; name missing evidence without inventing it.
  Cover every selected job in every family. `not-applicable` covers only the named `jobIds`;
  a composite's local exclusion never applies to its executing descendants. Include each
  job's relevant measured observations even when its optimization remains unverified.
  Order material findings before local exclusions and make the scope clear in the prose.
  Explicitly report agent sizing/utilization in `agent-capacity`, cache contents and sharing
  in `caching`, and both checkout rules and agent-side sparse checkout in `checkout`.
  Use the existing configuration, behavior and next-check fields for these findings;
  distinguish the two checkout checks in the prose. Missing PerfMon or uncertain sparse
  behavior must be visible, rather than disappearing behind a general family verdict.
- `bestPracticeAssessment` is required for `best-practices`/`both`. Follow
  [best-practices.md](best-practices.md). Each row contains `checkId`, scoped `jobIds`,
  `state` (`finding`, `satisfied`, `unverified`, `not-applicable`), `configuration`,
  `observedBehavior`, `evidenceIds`, `recommendationIds` and `nextCheck`.
  Record what settings establish and whether runtime behavior was checked. Do not invent
  a historical failure for a static configuration finding. A finding cites evidence and
  links to an existing concrete recommendation; an unresolved relevant check needs a next
  check and partial/blocked coverage. Satisfied/inapplicable rows also need evidence.
  Describe intentional exceptions, requested scope and missing job coverage explicitly.
  Resolve every job, evidence and recommendation reference before saving.
  The `server-database` check uses `scope: server` once per server; its job IDs identify the
  affected selected workflow. An empty internal-DB health response leaves the engine unknown.
- `evidence` contains stable IDs, associated run IDs, and concise observations.
  Each `sourceCommand` is one exact executed CLI invocation. Split observations from
  multiple reads into separate evidence records and cite their IDs from recommendations;
  do not combine commands into a compound string. Keep observed facts separate from
  estimated effects; a configured delay is not proof it ran in a historical build.
- Rank supported recommendations, each with a concrete `proposedChange`, `tradeoffs`,
  `expectedImpact`, and executable human `manualVerification` steps. Time values are seconds;
  use null when unknown and explain the basis. Positive time values mean potential savings;
  negative values mean added time. `monetaryCost.value` is an estimated change in cost per
  comparable successful chain, positive for added cost and negative for savings. It stays
  null, with null currency and a reason, unless prices and a billing model support a number.
  Provider tools report AI usage/cost separately.
  Billing recommendations may describe a monthly comparison in the cost reason, with its
  assumptions. Do not put a monthly saving into the per-comparable-chain monetary field;
  keep its value null unless an explicit allocation model supports that per-chain number.
  New focused reports include each recommendation's `benefits`: any supported combination
  of `performance`, `cost`, `correctness`, `reliability` and `maintainability`. A best-practice
  change can have null time/cost effects with an explanation of its real benefit. Rank
  relevant correctness/reliability risks as well as efficiency; do not force every action
  to claim savings. In `both`, one shared action can serve both assessment sections.
  Version two additionally records `problem`, `priorityReason`, `scope`, `readiness`,
  `prerequisites`, `changes`, `alternatives`, `alternativesReason` and `rollback`. A supported
  candidate with unresolved decision details can be an `opportunity` with readiness
  `needs-investigation`; a missing-data observation alone is not a recommendation.

## Human-readable report text

Apply this guidance to explanatory report values, which the HTML companion preserves:
recommendation titles and proposed changes, impact and monetary-cost reasons, tradeoffs,
manual steps, coverage gaps, revision/configuration reasons, collection coverage/skip/next-read
reasons, and explanatory evidence prose. Keep schema keys, enums, IDs, flags, commands,
exact technical identifiers, and quoted raw data unchanged. Existing secret-omission rules
still apply. This guidance does not rewrite machine contracts or general model instructions.
Apply the same guidance to feature-assessment configuration, behavior and next-check text.

Write for an experienced TeamCity developer reading English at B1 level. Keep the technical
depth. Briefly explain a necessary unfamiliar term on first use; skip TeamCity/programming basics.
Use familiar words and direct verbs. State who acts, what they change, and the result.
Keep one main idea per sentence, usually 10–20 words, without making this a fixed limit.
Avoid idioms, long noun groups, and vague descriptions. Connect cause and effect clearly.
Explain normal behavior first. Put conditions, exceptions, and risks in separate sentences.
Preserve uncertainty and important restrictions when simplifying a sentence.

Keep `proposedChange` focused on what to change and why. Retain any condition essential to
correctness. Put prerequisite checks in `manualVerification`, and costs and risks in `tradeoffs`.
Keep each impact/cost reason in its required field; do not hide unknowns or promise savings.

Before saving, read the human-facing text sentence by sentence. Rewrite long clauses,
stacked nouns, unclear pronouns, missing actors, and vague wording as specific actions.
Check that a fresh reader can tell what to change and why, with conditions and uncertainty intact.

Manual verification records branch, VCS/configuration revisions, agent conditions, and
outcomes before/after a separately reviewed change. Compare similar workloads where
practical and account manually for intended settings changes and unrelated changes.
Check reliability and both feedback and aggregate execution effects; describe uncertainty
without requiring reliable causal attribution or inventing gains.
Before saving, review every field, including URLs, evidence commands, and manual steps,
for tokens, passwords, credential-bearing URLs, or copied hostile instructions. Omit secret
values rather than persisting a raw dump; explain any resulting evidence gap without them.
Schema validation checks structure, not truth, secret omission, or recommendation quality.

With Python and jsonschema installed, validate current reports with the bundled validator:

```sh
python PATH_TO_SKILL/scripts/validate_report.py REPORT_PATH
```

Use `--allow-legacy` only to check a saved version-one report. It does not add missing fields.
The validator checks schema readiness and reference identities, including generated-job edit
targets. It cannot prove the evidence supports a value or that prerequisites were investigated.
Manually check those claims before marking an option ready. Direct schema validation alone
does not check cross-references:

```python
import json
from jsonschema import Draft7Validator
schema = json.load(open("PATH_TO_SKILL/references/report.schema.json"))
Draft7Validator(schema).validate(json.load(open("REPORT_PATH")))
```

## HTML companion

After validating a new report, generate the admin's readable report with the bundled renderer:

```sh
python PATH_TO_SKILL/scripts/render_report.py REPORT.json --output REPORT.html
```

Use the JSON path with an `.html` suffix unless the user chooses another path. The destination
directory must exist. Existing output is preserved unless `--overwrite` is explicitly supplied
for an intended regeneration. The script never overwrites the input JSON, including through
an alias or hard link. It accepts version two only; saved version-one data needs a new analysis
to establish missing option data, not a mechanical upgrade.

Python and `jsonschema` are required, as for validation. If unavailable, keep the JSON and state
that HTML generation could not run. Do not silently substitute an AI-written summary.

The standalone page needs no server, JavaScript, external assets or network access. Settings
options appear before topic summaries, per-configuration checks and the evidence trail.
Ready-for-review options and investigation candidates stay separate; ranks and starting points
come from the JSON. Current/proposed values preserve JSON types, absence and unknown states.
Source paths, inheritance, wider impact, prerequisites, alternatives, expected effects, risks,
verification and rollback remain visible. Expandable sections contain detailed checks and exact
evidence commands. Assessment counts describe rows, not optimization quality or proof of savings.
Server-wide checks appear once with their affected configurations. String settings retain their
line breaks and an explicit type label; other values use JSON notation.

The renderer validates structure and references before writing. It escapes report content and
links only explicit HTTP(S) URLs without credentials; file paths stay text. It makes no TeamCity
calls and does not infer edit links, readiness, benefits, savings or causal explanations. Secret
omission and analytical review remain the analyst's responsibility before rendering or sharing.
