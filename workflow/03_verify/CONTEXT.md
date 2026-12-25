---
type: stage
---
# 03 Verify · prove the result and hand it off

## Inputs
- Working `../01_scope/output/<slug>/scope.md`, `../02_change/output/<slug>/change.md`, `../02_change/output/<slug>/check.md` and `output/<slug>/verification.md`.
- Reference `../../_shared/verification.md`, `../../_shared/impact.md` and `../../_templates/verification.md`.

## Process
1. Require current upstream passes. Re-run the applicable checks against the final files, including consumer and negative cases. Inspect actual test counts, output files and screenshots as applicable. A skipped suite supplies no evidence.
2. Check local links and source consistency. Compare measurements, model version, deployment digest and screenshots across only the affected outputs. Verify rendered documents and timing if in scope.
3. Record commands, evidence paths, build or source identity, actual results and outstanding limitations. Report pending submissions or deployments separately from completed engineering work.

## Outputs
`output/<slug>/verification.md` and the check beside it. Point to durable evidence without copying private data.

## Check
The verifier matches every acceptance example with observed evidence, then writes the [verdict](../CONTEXT.md). A required check that could not run is a failure with a reason. Repair at the owning step and rerun affected checks.
