---
type: component
---
# Model · prepare, train, evaluate and export

## Inputs
- Working `docs/README.md`, the relevant script or new entry point and the run evidence named in the current scope.
- Reference `Zadanie č.2 1.pdf`, `sumbition-requirements.md`, `submission/rubric.md`, `../../_shared/standards.md`, `../../_templates/experiment.md`.
- For export only, `docs/export.md`. Use the visible task pages for disputed criteria. Skip web implementation details until integration.

## Process
1. Follow the [model guide](docs/README.md) in order. On first implementation make setup, download, training, evaluation and export independently reproducible from this directory. Document the real commands as each becomes executable.
2. Start at the earliest changed input. Test the split and class map before training. Run a small offline check before the full experiments. Preserve each run separately.
3. Evaluate the saved, reloaded models. Freeze the selection using validation evidence. Complete the [English evidence review](docs/CONTEXT.md) and [standalone paper](submission/CONTEXT.md) independently of the exam app.
4. For app use, export the selected run against the [handoff specification](docs/export.md). Follow the [impact row](../../_shared/impact.md) for every affected consumer.

## Outputs
Python source and dependencies here, local `data/` and `runs/<id>/` with measured evidence, maintained model guides and the separate submission. The application consumes a versioned serving bundle.

## Check
The verifier matches the scoped work to the [model tests](../../tests/coverage.md) and the rubric. Record the evidence in the change verdict. Require a local `check.md` with reload and evaluation evidence beside each completed run. Hold app release until independent C# parity passes. A pending app integration does not invalidate the standalone assignment.
