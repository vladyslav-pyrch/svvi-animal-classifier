# SVVI animal classifier

By **Vladyslav Pyrch**

This repository connects two Software Vision in Industry assignments. First, train and evaluate a CNN on Animals-10. Then serve the selected model through a React upload page and an ASP.NET Core API in one cloud container.

**Start with the [model guide](src/model/docs/README.md).** The [environment guide](docs/environment.md) explains what runs today. The [application design](docs/architecture.md) and [deployment guide](docs/deployment.md) distinguish design goals from implemented behavior.

| Work | Requirements | How to check it |
|---|---|---|
| Standalone CNN | [Assignment](<src/model/Zadanie č.2 1.pdf>) · [Handover](src/model/sumbition-requirements.md) | [Scoring and evidence](src/model/submission/rubric.md) |
| Cloud application | [Exam brief](TASK.md) · [Handover](submition-requirements.md) | [Test coverage](tests/coverage.md) · [Report and presentation](submission/CONTEXT.md) |

Use English for code documentation and engineering guides. Prepare both submission papers and the exam presentation in Slovak.

## Working in this repository

Start at [AGENTS.md](AGENTS.md) for task routes, or [follow one change](workflow/CONTEXT.md). Run `python -I _tools/links.py` from the repository root to check local references. The workflow tools use the Python standard library. See [verification](_shared/verification.md) for build and test commands.
