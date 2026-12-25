---
type: component
---
# Frontend · implement the image upload and result flow

## Inputs
- Working `src/App.tsx`, `src/main.tsx`, `package.json`, `vite.config.ts` and affected feature files.
- Reference `.oxlintrc.json`, `tsconfig.app.json`, `../../docs/architecture.md`, `../../_shared/standards.md` and `../../tests/coverage.md`.
- Use the backend contract and fixture responses. Skip raw training data and model weights.

## Process
1. Match the request, error shape and score meaning to the [backend](../backend/CONTEXT.md). Start with a failing component or browser example. Propose contract changes at both ends before relying on them.
2. Implement selection, preview, submit, pending, result, failure, retry and replacement in the affected feature. Handle cancelled selection, rapid resubmission, invalid inputs and late responses. Never invent a result while waiting.
3. Run [frontend checks](../../_shared/verification.md). Verify keyboard operation and narrow and wide layouts. Exercise the production build through ASP.NET for hosting or API changes.
4. Update TSDoc, tests and English behavior notes. Recapture changed screens for the [exam outputs](../../submission/CONTEXT.md) on the demonstrated revision.

## Outputs
Feature source, matching tests, current documentation and affected screenshots. Vite build products are disposable.

## Check
The verifier submits a known image, confirms the displayed label and score against the response, then verifies rejection and recovery without a stale result. Record the fixture, viewport and actual observations with the change.
