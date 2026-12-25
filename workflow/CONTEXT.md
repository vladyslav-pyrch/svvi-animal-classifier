---
type: pipeline
---
# One checked change

## Inputs
- Working request and `../AGENTS.md`.
- Reference `../_tools/work.py` and `../_templates/CONTEXT.md`.

## Process
1. From the repository root run `python -I _tools/work.py start upload-errors`. Replace the example slug with a unique, short kebab-case name. The tool prints the next contract and file to edit. It never grants a pass.
2. Follow [01 Scope](01_scope/CONTEXT.md). Fill the record, then write `check.md` beside it. Use line one `pass` or `fail: specific reason` and give the observation, command result or reviewer on subsequent lines. A missing or failed check blocks advancement.
3. Run `python -I _tools/work.py next upload-errors` after each pass. It creates [02 Change](02_change/CONTEXT.md), then [03 Verify](03_verify/CONTEXT.md), from templates. Repeat after verification to confirm completion. Use `python -I _tools/work.py status upload-errors` at any time.
4. On failure, repair the earliest affected step and recheck all dependent steps. Record the reason and new evidence. If scope or inputs change after completion, use a fresh slug referencing the earlier run.

## Outputs
The same slug connects `01_scope/output/<slug>/scope.md`, `02_change/output/<slug>/change.md` and `03_verify/output/<slug>/verification.md`. Their contracts stay at stage level to avoid duplicating instructions per run. These local working notes are ignored by Git. Put durable decisions, measured results and repeatable commands in the owning English guide or tests. Share the relevant check summary in the handoff.

## Check
Read the first incomplete stage with `status`. Check timestamps guard against stale receipts. Only the named verifier can assess whether the evidence proves the claim. Never promote a partial run.
