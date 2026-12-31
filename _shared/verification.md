---
type: reference
---
# Verification commands and evidence

Run from the repository root after [setup](../docs/environment.md). Use the rows affected by the [change](impact.md). Check each exit code. Record commands, real counts, observed output and unavailable checks in the [workflow](../workflow/CONTEXT.md).

## Available now

[GitHub Actions](../.github/workflows/ci.yml) runs the workspace, model-data, model-baseline, backend and frontend jobs on pull requests, pushes to main and manual dispatch. The delivery job runs offline release tests and compiles the infrastructure. The deploy job requires all six CI jobs, a configured client ID and a tested image from a [qualifying main run](../docs/deployment.md#when-a-run-deploys). Only deploy receives the OIDC permission.

| Scope | Command | Passing evidence |
|---|---|---|
| Independent Task 2, local only | With the [Four Shapes environment](../task-2/README.md) active, run `python -m unittest discover -s task-2 -p test_shapes.py -v`. For the real study run `python task-2/verify.py` | Nine offline tests pass. Staged weights reproduce all four aligned prediction tables, confusion matrices and reported accuracy. Check the [rubric](../task-2/rubric.md) against the rendered Slovak paper and all 11 hand-in files |
| Local links and contract inputs | `python -I _tools/links.py` | Zero broken references. External URLs, anchors and dynamic run paths require separate checks |
| ICM structure and workflow behavior | `python -I _tools/test_workspace.py` | Tests run and pass, including negative cases |
| Offline dataset tests | `python -m unittest -v tests.test_dataset` with the [model environment](../src/model/docs/README.md) active | Offline fixture suite passes with no skips. CI uses the same invocation |
| Prepared data, local only | `python src/model/prepare.py --verify` in that environment | Confirm digest, totals and class map against the [dataset record](../src/model/docs/dataset.md) for the default seed |
| CNN fixture tests | `python -m unittest -v tests.test_baseline tests.test_experiments` with the [training dependencies](../src/model/requirements-training.txt) | Train both studies for one synthetic epoch per model. Check architecture, cached ordering, reload, validation-only selection and paired results. No dataset download |
| Resolution study | Follow the [resolution run instructions](../src/model/docs/resolution.md) from the model root. Run `python -m unittest -v tests.test_experiments.ResolutionTests tests.test_experiments.PublishedResolutionEvidenceTests` from the repository root | Use the same verified split for all three models. Freeze the validation choice before evaluating the held-out images. Verify paired results and CPU timings. The model-baseline job checks synthetic inputs and the small published evidence tables. Full training stays local |
| ONNX export | `python -m unittest -v tests.test_export` with [export dependencies](../src/model/requirements-export.txt) | Convert a fresh four-block network for inference and check the 160 × 160 graph, selection, labels and portable Keras fixtures. Runs in model-baseline CI |
| C# inference and HTTP | `dotnet test Svvi.AnimalClassifier.slnx -c Release -- RunConfiguration.TreatNoTestsAsError=true` | Backend CI runs the real ONNX graph and upload path against all 15 portable cases. Check discovery and negative tests |
| Real-image parity, local | [Full parity commands](../src/model/docs/export.md) with `SVVI_PARITY_DATA` set | 2,618 inputs with matching 160 × 160 tensors, all scores within tolerance and exact winning labels. Repeat with `SVVI_PARITY_PORT` for the published host |
| Four-model comparison, local only | Follow the [experiment protocol](../src/model/docs/experiments.md) and [commands](../src/model/docs/README.md) | Freeze selection from the four histories before testing the variants. Check identical inputs, aligned predictions, gains and losses against the baseline, and inspect the Slovak figures |
| Full baseline, local only | Follow the [model guide](../src/model/docs/README.md) with a new run path | Confirm data identity, chosen validation epoch, reload error and independent agreement with the full prediction table |
| Tracked edits | `git diff --check` and `git diff --cached --check` | No whitespace errors. Inspect new files with `git status --short --untracked-files=all` |
| Backend | `dotnet build Svvi.AnimalClassifier.slnx -c Release` | Successful restore and compilation. Investigate warnings |
| C# style after restore | `dotnet format Svvi.AnimalClassifier.slnx --verify-no-changes --no-restore` | Zero format violations |
| Frontend lint | `npm --prefix src/frontend run lint` | Oxlint exits successfully. Review warnings |
| Frontend type check and production build | `npm --prefix src/frontend run build` | TypeScript and Vite succeed and produce `dist/index.html` |
| Frontend unit and component tests | `npm --prefix src/frontend test` | Vitest discovers both suites. Validate file and score boundaries, replacement, cancellation, retry and cleanup |
| Browser integration | Install Chromium following the [client guide](../src/frontend/README.md), then run `npm --prefix src/frontend run test:e2e` | Five Chromium tests exercise the published host. CI builds the [combined image](../Dockerfile) and sets `SVVI_UI_PORT` to test it directly |
| Local container | [Docker commands and verification](../docs/deployment.md) | Serve React and the real model on the same origin. Check the image ID, non-root runtime, examples, deep links, API failures and full local parity before release |
| Release logic and architecture | `python -m unittest -v tests.test_delivery` and `az bicep build --file delivery/foundation.bicep --stdout` | Check image input changes, CI-only pushes, the tested-image handoff, malformed inputs, first failure and rollback. Bicep must compile |
| Candidate and production | `python -m delivery.smoke http://127.0.0.1:8080` and [revision checks](../docs/deployment.md) | Reject a stale revision. Exercise both real inference and malformed input. Check live traffic, readiness, image digest and the browser suite before recording a deployment |

## Add with each feature

The fixture tests do not certify a complete training run or deployment. Register the real invocation and CI job here when a suite lands. Run the focused regression, then all affected rows from the [coverage matrix](../tests/coverage.md).

- **Model** — Exercise the offline fixture before expensive runs. Follow the [model guide](../src/model/docs/README.md) for real experiments and [parity](../src/model/docs/export.md) for serving.
- **.NET** — Check discovery of the inference and HTTP tests above. Register additional architecture checks when implemented.
- **UI and browser** — Keep the published-host and container tests aligned. Review new screenshots at narrow and wide sizes after changing the upload flow.
- **Delivery** — Follow [packaging and promotion](../docs/deployment.md). Separate evidence for the candidate image from proof of the live revision.
- **Human-facing work** — Follow the [Task 2 checklist](../task-2/CONTEXT.md) or [exam route](../submission/CONTEXT.md). Check the rendered artifact, sources and timing as applicable.
