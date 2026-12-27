---
type: workflow
---
# How a change moves through this repository

This is an ICM umbrella. One change may touch several components. Use the existing source folders as work areas so the project builds from its original paths. Numbering belongs to the repeated [workflow](workflow/CONTEXT.md).

## Inputs
- Working request, `AGENTS.md` and the affected files from `git status --short`.
- Reference [impact table](_shared/impact.md) and the component contract linked from `AGENTS.md`.

## Process
1. For a new implementation, complete the [Animals-10 CNN and evaluation](src/model/CONTEXT.md) first. Pass the selected export to the [API](src/backend/CONTEXT.md), integrate the [UI](src/frontend/CONTEXT.md), then [ship one image](delivery/CONTEXT.md) and prepare the [exam submissions](submission/CONTEXT.md). Test and document each change as it happens.
2. For maintenance, enter at the affected component. Scope → change → verify. Follow the [run instructions](workflow/CONTEXT.md). A read-only question needs no run.
3. Load one contract and only the relevant reference rows, code and evidence at a time. Keep a step under about 8,000 tokens. Use the supplied visible briefs and local requirements. Ask about conflicts or consequential gaps before relying on an assumption. Examples illustrate layout only.

## Outputs
Keep code and English engineering Markdown together in this repo. FaunaLens has one Slovak report and talk spanning training through deployment. The independent [Task 2](task-2/CONTEXT.md) has its own code, dataset, paper and review. Checkpoint evidence belongs to the change that produced it.

## Check
A completed change has a passing verification record for its actual scope and revision. A passing build alone cannot certify inference, a deployment or a submission. See [status and failures](workflow/CONTEXT.md).
