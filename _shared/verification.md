---
type: reference
---
# Verification commands and evidence

Run from the repository root after [setup](../docs/environment.md). Use the rows affected by the [change](impact.md). Check each exit code. Record commands, real counts, observed output and unavailable checks in the [workflow](../workflow/CONTEXT.md).

## Available now

[GitHub Actions](../.github/workflows/ci.yml) runs the workspace, model-data, model-baseline, backend and frontend jobs on pull requests, pushes to main and manual dispatch. The workflow has read-only repository permissions. It builds and checks the current projects. Cloud promotion is a separate future stage.

| Scope | Command | Passing evidence |
|---|---|---|
| Local links and contract inputs | `python -I _tools/links.py` | Zero broken references. External URLs, anchors and dynamic run paths require separate checks |
| ICM structure and workflow behavior | `python -I _tools/test_workspace.py` | Tests run and pass, including negative cases |
| Offline dataset tests | `python -m unittest -v tests.test_dataset` with the [model environment](../src/model/docs/README.md) active | Offline fixture suite passes with no skips. CI uses the same invocation |
| Prepared data, local only | `python src/model/prepare.py --verify` in that environment | Confirm digest, totals and class map against the [dataset record](../src/model/docs/dataset.md) for the default seed |
| CNN fixture tests | `python -m unittest -v tests.test_baseline tests.test_experiments` with the [training dependencies](../src/model/requirements-training.txt) | Train each network for one synthetic epoch. Check architecture, reload, ordering, probabilities, validation-only selection and paired results. No dataset download |
| Four-model comparison, local only | Follow the [experiment protocol](../src/model/docs/experiments.md) and [commands](../src/model/docs/README.md) | Freeze selection from the four histories before testing the variants. Check identical inputs, aligned predictions, gains and losses against the baseline, and inspect the Slovak figures |
| Full baseline, local only | Follow the [model guide](../src/model/docs/README.md) with a new run path | Confirm data identity, chosen validation epoch, reload error and independent agreement with the full prediction table |
| Tracked edits | `git diff --check` and `git diff --cached --check` | No whitespace errors. Inspect new files with `git status --short --untracked-files=all` |
| Backend | `dotnet build Svvi.AnimalClassifier.slnx -c Release` | Successful restore and compilation. Investigate warnings |
| C# style after restore | `dotnet format Svvi.AnimalClassifier.slnx --verify-no-changes --no-restore` | Zero format violations |
| Frontend lint | `npm --prefix src/frontend run lint` | Oxlint exits successfully. Review warnings |
| Frontend type check and production build | `npm --prefix src/frontend run build` | TypeScript and Vite succeed and produce `dist/index.html` |

## Add with each feature

The fixture tests do not certify a complete training run or deployment. Register the real invocation and CI job here when a suite lands. Run the focused regression, then all affected rows from the [coverage matrix](../tests/coverage.md).

- **Model** — Exercise the offline fixture before expensive runs. Follow the [model guide](../src/model/docs/README.md) for real experiments and [parity](../src/model/docs/export.md) for serving.
- **.NET** — Once test projects belong to the solution, run `dotnet test Svvi.AnimalClassifier.slnx -c Release`. Verify nonzero discovery per required unit, HTTP and architecture suite.
- **UI and browser** — Register actual package scripts and install the chosen runner's browser dependencies. Run unit and component tests and exercise the production container through a browser.
- **Delivery** — Follow [packaging and promotion](../docs/deployment.md). Separate evidence for the candidate image from proof of the live revision.
- **Human-facing work** — Follow the [CNN handover](../src/model/submission/CONTEXT.md) or [exam route](../submission/CONTEXT.md). Check the rendered artifact, sources and timing as applicable.
