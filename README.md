# SVVI animal classifier

By **Vladyslav Pyrch**

This repository connects two Software Vision in Industry assignments. First, train and evaluate a CNN on Animals-10. Then serve the selected model through a React upload page and an ASP.NET Core API in one cloud container.

**Start with the [model guide](src/model/docs/README.md).** The [environment guide](docs/environment.md) explains what runs today. The [application design](docs/architecture.md) and [deployment guide](docs/deployment.md) distinguish design goals from implemented behavior.

## Try FaunaLens

[Open the classifier on Azure](https://ca-faunalens.icypebble-9ee46b07.austriaeast.azurecontainerapps.io). Choose one of ten examples or upload a JPEG or PNG. The first request after an idle period can take longer while Azure starts the container.

The current build uses `deep160-v1` at 160 × 160. It classified 1,962 of 2,618 test images correctly (74.94%). The [deployment guide](docs/deployment.md) distinguishes local verification from the earlier hosted release.

From the repository root with Docker running, build and start the application.

```powershell
docker build -t svvi-classifier:ui .
docker run --rm -p 127.0.0.1:8080:8080 svvi-classifier:ui
```

Open [FaunaLens](http://127.0.0.1:8080). Choose a JPEG or PNG and select **Classify photo**, or click one of the ten examples. The [React UI](src/frontend/README.md) and [deep160 model](src/model/docs/export.md) share the same ASP.NET Core host. See the [local setup](docs/environment.md) to work without Docker.

| Work | Requirements | How to check it |
|---|---|---|
| Standalone CNN | [Assignment](<src/model/Zadanie č.2 1.pdf>) · [Handover](src/model/sumbition-requirements.md) | [Scoring and evidence](src/model/submission/rubric.md) |
| Cloud application | [Exam brief](TASK.md) · [Handover](submition-requirements.md) | [Test coverage](tests/coverage.md) · [Report and presentation](submission/CONTEXT.md) |

Use English for code documentation and engineering guides. Prepare both submission papers and the exam presentation in Slovak.

## Working in this repository

Start at [AGENTS.md](AGENTS.md) for task routes, or [follow one change](workflow/CONTEXT.md). Run `python -I _tools/links.py` from the repository root to check local references. The workflow tools use the Python standard library. See [verification](_shared/verification.md) for build and test commands.
