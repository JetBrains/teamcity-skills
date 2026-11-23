# Collection for a settings review

Use this route for `best-practices`; optimization/both uses the broader collection and
statistics pass in [collection.md](collection.md). All entrypoint permissions and limits
still apply. Review effective current settings first. Add bounded representative history,
artifacts or logs only to resolve a relevant question or settings-to-run association.

```sh
teamcity job view JOB_ID --json
teamcity job tree JOB_ID --only dependencies --depth 1 --json
teamcity job step list JOB_ID --json
teamcity job settings list JOB_ID --json
teamcity api '/app/rest/buildTypes/id:JOB_ID/snapshot-dependencies?fields=count,snapshot-dependency(id,inherited,source-buildType(id),properties(property(name,value)))'
teamcity api '/app/rest/buildTypes/id:JOB_ID/triggers?fields=count,trigger(id,type,disabled,inherited,properties(property(name,value)))'
teamcity api '/app/rest/buildTypes/id:JOB_ID/artifact-dependencies'
```

Check runtime support. Expand the selected dependency graph within the job cap, including
relationships relevant to the question; shallow or permission-filtered trees can be incomplete.
Read relevant template/project inheritance, VCS roots/rules, conditions, features and
requirements through supported CLI reads. `job settings list` can expose `artifactRules`.
Do not treat a generated job's empty/default classic settings as its effective YAML.
Follow [yaml.md](yaml.md) for current source; do not infer job identity or source revision.

Preserve IDs, resolved values, inherited/disabled state and the relationship direction.
A downstream consumer depends on its upstream producer; a finish trigger watches an event.
Compare parameterized settings only when their effective values are established. Missing
inheritance/parameters and unsupported YAML/runtime capabilities remain explicit unknowns.
No public documentation or default alone proves how this server is configured.

For relevant runs, use `run view` and `run tree` to establish actual build/revision/artifact
relationships. Use artifact metadata and bounded publication/setup evidence for the
[artifact check](artifacts.md). A settings-only review does not require statistics for
every run or a timing aggregate. If numeric optimization is requested, load its collection
and calculation guidance before making those claims.

Record `collection.jobs` for every reviewed job, with only the run/statistics/log IDs actually
read. Empty run arrays are valid when the question is answered from current configuration.
`breadthComplete` and job sufficiency refer to the requested settings checks in this focus.
Missing historical performance alone does not make a completed current-settings check
incomplete; missing settings needed for the requested verdict does. Record skipped scope
and useful next reads, and keep unresolved relevant checks partial.

Evidence commands are exact executed CLI invocations. Separate observed configuration
from an inferred consequence and a proposed change. Static evidence can establish a
misconfiguration without claiming that a race, failure or delay already happened.

If logs are needed, use local capture/reduction and the shared byte/line caps described
in [collection.md](collection.md#adaptive-evidence-budget). Do not expose a full raw log
and count only a later summary. Do not fetch unrelated projects or run source/agent commands.
