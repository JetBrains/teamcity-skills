# Artifact publication, archiving and consumption

Run this check in optimization and best-practice reviews for relevant producers and consumers,
including child jobs. Existing transfer/caching findings should share the same evidence.

## Establish the publication shape

Read effective artifact rules and artifact dependencies, including inheritance, disabled
state, mappings and source association. Classic `job settings list` can return `artifactRules`.
For generated jobs, use effective YAML and relevant run-bound settings rather than empty
classic defaults. Check runtime support for the selected pipeline's publication syntax.

For representative selected runs, inspect bounded artifact metadata with
`teamcity run artifacts RUN_ID --json` and `--path DIRECTORY` where supported. Compare
known file counts, size distribution, publication/download/packaging stages and relevant
logs. A directory entry is not one file; a shallow or paginated listing cannot establish
the recursive total. Record sampled counts and omitted scope rather than crawling an
unbounded artifact tree or downloading the payloads just to count them.

Check for many loose small files, broad directory/wildcard publication, duplicate artifacts,
files no consumer uses, and a whole archive downloaded for a tiny input. Distinguish files
already packaged as zip/jar/tar.gz or similar from a loose output tree. A long publishing
stage alone does not prove that loose files caused the time.

## Consider an archive when many small files are published

Many individually published small files add per-file overhead even when total bytes are
modest. TeamCity's health guidance recommends packing such files into an archive. An
evidence-backed proposal should name the producer, logical file group, archive name and
every known affected consumer/report path.

For classic artifact rules, a supported example is:

```text
reports/** => reports.zip
```

Verify the deployed format/syntax, internal archive layout and exclusions. For YAML, use
its supported publication schema rather than copying classic syntax into an assumed field.
If a separate packaging step is needed, describe it as a proposed change, not an action
to execute during analysis. Preserve required outputs, diagnostics, licenses and signatures.

Update affected artifact dependencies/extraction paths and report-tab/browsing settings
as needed. Verify archive-content access support for the actual storage provider and
consumer; a changed file/path contract can break consumers outside the selected chain.
Check path layout, permissions/symlinks and platform tools when these matter. Missing
consumer visibility limits the recommendation; do not claim the change is universally safe.

Compare fewer per-file operations and transfer cost with archive creation, compression,
extraction and selective access. Consider separate archives by logical consumer group or
an appropriate low-compression format when CPU dominates. Do not re-compress already
compressed distributions by default. Some small direct-download artifacts or report files
are intentionally separate. The outcome can be an archive, narrower publication, removal
of redundant packaging/transfers, or retaining the current layout.

## Verify the producer/consumer contract

For best practices, establish required paths and the intended producer build/branch/revision.
Use the snapshot-chain relationship when inputs must stay aligned; verify any intentionally
floating artifact selection. Check optional rules and stale destination files before
claiming missing artifacts will fail the build. Retention and external-consumer policies
need their own evidence.

A separate reviewed trial should check artifact contents, extraction, required reports,
downstream builds and public/stable download contracts. Compare build-step packaging plus
publication, consumer download/extraction, feedback and distinct-run execution. Do not
count the same avoided transfer as both an archive and cache saving. Correctness or
maintainability can justify a change even when no performance estimate is supported.
