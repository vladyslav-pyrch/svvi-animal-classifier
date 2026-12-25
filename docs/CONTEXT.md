---
type: documentation
---
# Engineering docs · maintain the English application guides

## Inputs
- Working `../README.md` and the affected section of `architecture.md`, `environment.md` or `deployment.md`.
- Reference `../_shared/impact.md`, `../_shared/standards.md`, `../_shared/verification.md` and the changed implementation.
- For model integration use `../src/model/docs/export.md`. Training details stay in the model guide.

## Process
1. Compare every changed claim with the implementation, tests, configuration and observed evidence. Label proposed behavior until verified. Update code documentation at public boundaries and non-obvious invariants.
2. Maintain one home per fact. Put components, API examples and trade-offs in [architecture](architecture.md), setup and configuration in [environment](environment.md), and build, revision, smoke and rollback instructions in [deployment](deployment.md). Link from [README](../README.md) instead of copying.
3. Exercise changed commands from a clean setup where feasible. Show expected behavior and diagnostics, redact secrets and remove obsolete instructions. Record a skipped check accurately.
4. Trace effects into the [exam paper and talk](../submission/CONTEXT.md). Refresh any claim, source, diagram or screenshot derived from an older revision. Route model evidence corrections to [model docs](../src/model/docs/CONTEXT.md) first.

## Outputs
Updated English Markdown, comments, examples and test references. Mark pending downstream evidence in the change record.

## Check
A verifier follows the affected guide without chat history, checks its examples against actual output and runs `python -I _tools/links.py`. Record commands, observed results and unresolved gaps with the change.
