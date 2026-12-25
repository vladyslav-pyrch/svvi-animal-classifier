---
type: component
---
# Backend · implement an ASP.NET Core vertical slice

## Inputs
- Working `Program.cs`, `Svvi.AnimalClassifier.Api.csproj`, `../../Svvi.AnimalClassifier.slnx` and the feature files selected by the change.
- Reference `../../docs/architecture.md`, `../../_shared/standards.md` and `../../tests/coverage.md`.
- For inference, reference `../model/docs/export.md` and the selected bundle identified in the change. Use fixture doubles for isolated rules only.

## Process
1. Define success and failure examples with the [frontend](../frontend/CONTEXT.md). Add the failing rule, route or contract test. Keep unrelated routes and the public error shape stable.
2. Keep the classification Minimal API handler in `Program.cs` and decoding and inference in `Features/ClassifyImage`. Validate before allocating expensive resources. For inference, load a checked bundle with ONNX Runtime, honor cancellation and prove the same mapping in C#.
3. Exercise static assets, deep links and the default SPA fallback in the published host. Refresh examples, inline XML documentation, tests, release inputs and affected UI behavior through the [impact table](../../_shared/impact.md).
4. Run the [backend commands](../../_shared/verification.md) and affected integration cases.

## Outputs
Feature code, minimal host wiring, matching tests and accurate HTTP and inference documentation. Preserve the client build boundary.

## Check
Verify examples at the actual HTTP boundary including valid and invalid uploads. For inference changes require the parity results. Record observed status, content type, response and test counts with the change. The classification endpoint must return JSON errors for rejected uploads.
