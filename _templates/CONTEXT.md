# Templates · start new work consistently

## Inputs
- Working `../workflow/CONTEXT.md` and the kind of record needed.
- Reference `scope.md`, `change.md`, `verification.md`, `experiment.md`, `model-report.md`, `exam-report.md` or `exam-talk.md`.

## Process
1. For a change use `python -I _tools/work.py start my-change`. The workflow copies one template per passed step. Replace every bracketed prompt in the copy.
2. For each trained network copy [experiment.md](experiment.md) into a fresh run directory as directed by the [model guide](../src/model/docs/README.md). Use paths relative to that record.
3. Use [the exam report](exam-report.md) and [the exam talk](exam-talk.md) for separate Slovak drafts. Keep the [model paper](model-report.md) aligned with [its own rubric](../src/model/submission/rubric.md).
4. Edit the templates only to improve future records. Update the tool and tests if required fields change.

## Outputs
Filled copies under the active stage, model run or submission. Keep templates blank.

## Check
The agent checks that no template prompts or fabricated results remain in the copy. Record the outcome with the owning change.
