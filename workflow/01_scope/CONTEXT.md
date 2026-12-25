---
type: stage
---
# 01 Scope · decide what a change must prove

## Inputs
- Working request and `output/<slug>/scope.md` created by `../CONTEXT.md` instructions.
- Reference `../../AGENTS.md`, `../../_shared/impact.md`, `../../tests/coverage.md` and `../../_templates/scope.md`.

## Process
1. Run `git status --short` and inspect affected untracked files as well as `git diff` and `git diff --cached`. Keep unrelated work intact.
2. Pick the primary component, then trace each changed output to its consumers in the impact table. Record a concrete before/after example, the affected tests, documentation and any evidence that would become stale.
3. Identify the acceptance check and prerequisites. Resolve consequential ambiguity with the owner. Scope independent work separately if an input is unavailable.

## Outputs
`output/<slug>/scope.md` names the request, boundaries, source paths, acceptance examples and affected routes.

## Check
The agent verifies that each changed boundary has a consumer, test and documentation decision. Write the [verdict](../CONTEXT.md) beside the scope. A missing decision that would alter the deliverable fails this check.
