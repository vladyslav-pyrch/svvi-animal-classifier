---
type: documentation
---
# Model docs · keep the English experiment record reproducible

## Inputs
- Working `README.md`, `dataset.md`, `baseline.md`, `experiments.md`, `export.md` and the selected local run records identified by the change.
- Reference `../CONTEXT.md`, `../submission/rubric.md` and `../../../_templates/experiment.md`.

## Process
1. Compare the changed scripts, dependency file, manifest and actual output with the model guide. Update invocation, environment, paths, defaults and reproducibility limits. Exercise the instructions from the model folder.
2. Recalculate affected tables from evidence. Identify split, run and code revision beside claims. Update the handoff contract and parity evidence only when serving behavior changes.
3. Flag superseded figures or conclusions in the [exam report](../../../submission/report/CONTEXT.md). If a selected version, label or claim changes, notify the [exam documentation route](../../../docs/CONTEXT.md) through the change record.

## Outputs
`README.md`, `dataset.md`, `baseline.md`, `experiments.md` and `export.md` in English, with pointers to reproducible evidence. Keep Slovak prose and exam deployment instructions in their own areas.

## Check
Trace one reported metric back to predictions and a split, and one label to the ordered manifest. For setup-only changes verify the runnable steps and accurately identify missing ones. Record the result in the change check.
