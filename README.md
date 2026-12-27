# SVVI animal classifier

By **Vladyslav Pyrch**

FaunaLens is one Software Vision in Industry exam project. It covers training a CNN on Animals-10, testing the selected model and serving it through React and an ASP.NET Core API in one cloud container. The Slovak exam report covers that entire process.

**Start with the [model guide](src/model/docs/README.md).** The [environment guide](docs/environment.md) explains what runs today. The [application design](docs/architecture.md) and [deployment guide](docs/deployment.md) distinguish design goals from implemented behavior.

## Try FaunaLens

[Open the classifier on Azure](https://ca-faunalens.icypebble-9ee46b07.austriaeast.azurecontainerapps.io). Choose one of ten examples or upload a JPEG or PNG. The first request after an idle period can take longer while Azure starts the container.

The [verified Azure release](docs/deployment.md#verified-deep160-release) serves `deep160-v1` at 160 × 160. The model classified 1,962 of 2,618 held-out Animals-10 images correctly (74.94%). The score next to an uploaded photo describes that prediction alone.

From the repository root with Docker running, build and start the application.

```powershell
docker build -t svvi-classifier:ui .
docker run --rm -p 127.0.0.1:8080:8080 svvi-classifier:ui
```

Open [FaunaLens](http://127.0.0.1:8080). Choose a JPEG or PNG and select **Classify photo**, or click one of the ten examples. The [React UI](src/frontend/README.md) and [deep160 model](src/model/docs/export.md) share the same ASP.NET Core host. See the [local setup](docs/environment.md) to work without Docker.

| Work | Requirements | How to check it |
|---|---|---|
| Exam model | [Animals-10 guide](src/model/docs/README.md) | [Experiment evidence](src/model/submission/rubric.md) |
| Cloud application | [Exam brief](TASK.md) · [Handover](submition-requirements.md) | [Test coverage](tests/coverage.md) · [Report and presentation](submission/CONTEXT.md) |

The [independent Task 2 project](task-2/README.md) compares four CNNs trained on Kaggle Four Shapes. The 5 × 5 variant recognised 1,468 of 1,484 test frames. See the [run records](task-2/results.json) and [assignment evidence](task-2/rubric.md). Submit the animal model only with the exam project.

Use English for engineering documentation. Prepare the exam report, talk and independent Task 2 paper in Slovak.

## Working in this repository

Start at [AGENTS.md](AGENTS.md) for task routes, or [follow one change](workflow/CONTEXT.md). Run `python -I _tools/links.py` from the repository root to check local references. The workflow tools use the Python standard library. See [verification](_shared/verification.md) for build and test commands.
