---
type: reference
---
# Change impact · follow the output to its consumers

Pick rows by the behavior that changes. Combine rows if an edit crosses boundaries. Follow the [coverage matrix](../tests/coverage.md) for assertions. Use the same change record for producer and consumers.

| Changed output | Revisit directly | Verify and refresh | Usually unaffected |
|---|---|---|---|
| Dataset, split, balance or seed | [Model](../src/model/CONTEXT.md), all runs compared on that split | Leakage, counts, retraining, metrics and [exam model evidence](../src/model/submission/CONTEXT.md) | Published app until a different bundle is selected |
| Training settings or evaluation code | Runs using that code, histories and result tables | Recompute affected evidence, reload, reconsider selection and paper | HTTP contract if bundle and semantics stay fixed |
| Selected weights, graph, converter or inference dependencies | [Export](../src/model/docs/export.md), [backend](../src/backend/CONTEXT.md), [image](../delivery/CONTEXT.md) | Parity, real-image E2E, bundle digest, deploy notes and any changed example or claim | UI code if response is identical in shape and meaning |
| Class order, preprocessing, score or display meaning | Manifest, C# decoder and label mapping, API examples, [UI](../src/frontend/CONTEXT.md) | Per-class fixtures, contract tests, rendered labels, the exam report and slides | Historical runs stay frozen |
| Route, multipart fields, limits, HTTP errors or JSON | Backend, client, [API guide](../docs/architecture.md) and fixtures | Positive and negative HTTP tests, UI errors, E2E, affected screenshots | CNN weights |
| UI only, navigation or asset paths | React feature, accessibility, hosting fallback if paths change | Type check, lint, keyboard and viewport checks, deep links, new screenshots | Training and API schema for purely visual changes |
| Dockerfile, workflow, runtime config, secrets or Azure revision | [Delivery](../delivery/CONTEXT.md), [environment](../docs/environment.md) and [deployment](../docs/deployment.md) | CI, production image, smoke tests, rollback, exam report and demo | Training measurements |
| Test library, fixture or boundary rule | Test consumers, job discovery and command list | Demonstrate a known violation fails and a valid control passes. Refresh docs describing coverage | Production behavior unless a defect is exposed |
| English docs, course instructions or evidence | [Model guide](../src/model/docs/CONTEXT.md) or [project guide](../docs/CONTEXT.md) for the claim | Recheck affected commands, cited figures and downstream Slovak outputs | Runtime when the change is editorial |
| Exam narrative, reference or screenshot | [Report](../submission/report/CONTEXT.md) and [talk](../submission/presentation/CONTEXT.md) | Match the demonstrated revision, inspect pages and slides, retime changed sections | Independent Task 2 |
| Four Shapes data, code or grading evidence | [Task 2 plan](../task-2/README.md) and [rubric](../task-2/rubric.md) | Check four-class split, saved networks, screenshots and independent Slovak paper | FaunaLens, its model and cloud delivery |

When a claim changes, fix its owning source first. If a submission has already been handed in, preserve its historical version and identify any proposed correction separately.
