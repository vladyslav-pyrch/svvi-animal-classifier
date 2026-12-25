---
type: stage
---
# 02 Change · implement the scoped behavior

## Inputs
- Working `../01_scope/output/<slug>/scope.md`, `../01_scope/output/<slug>/check.md` and `output/<slug>/change.md`.
- Reference `../../AGENTS.md`, `../../_shared/standards.md` and `../../_templates/change.md`.

## Process
1. Require a current scope pass. Follow the component contracts selected there. For code, capture the failing example or baseline before changing behavior.
2. Edit the producer, contract and affected consumers together. Follow the [test workflow](../../tests/CONTEXT.md) and update English guides and code documentation in the same change.
3. Run focused checks from the [command list](../../_shared/verification.md). Record the real outcome and identify any invalidated model evidence, paper figures or slides. Never silently broaden the scope.

## Outputs
Changed files at their owning paths plus `output/<slug>/change.md` with source paths, tests, results and affected submissions.

## Check
The agent compares the diff, including new files, with every scoped acceptance example and the component's check. Record a [verdict](../CONTEXT.md) beside the change. Failed checks return to their owning work area.
