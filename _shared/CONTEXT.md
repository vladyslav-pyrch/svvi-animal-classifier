# Shared rules · choose the relevant reference

## Inputs
- Working `../AGENTS.md` and the affected component contract.
- Reference `impact.md`, `standards.md` or `verification.md`.

## Process
1. Use [impact](impact.md) when a producer or consumer changes, [standards](standards.md) when editing code and [verification](verification.md) for executable checks.
2. Maintain these rules with the component that changes them. Keep implementation details in the owning source and English guide.

## Outputs
One maintained reference per concern. Link to it from the affected workflow.

## Check
Walk a changed rule from its entry route to its consumer and check. Record the outcome with the change.
