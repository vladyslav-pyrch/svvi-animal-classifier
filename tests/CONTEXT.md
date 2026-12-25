---
type: verification
---
# Tests · protect observable behavior and architecture

## Inputs
- Working `coverage.md`, `../Svvi.AnimalClassifier.slnx`, `../src/frontend/package.json` and the changed source or proposed contract.
- Reference `../_shared/impact.md`, `../_shared/verification.md` and `../docs/architecture.md`.

## Process
1. Choose affected rows from the [coverage matrix](coverage.md). Name each test by behavior, situation and expected result, for example `NonMultipartUpload_ReturnsUnsupportedMediaType`. Include one valid control and the meaningful boundary failures. Put regressions at the lowest level that exposes the defect.
2. Reproduce the failure first or demonstrate that a deliberate local violation is detected. For changed requirements, document why the old assertion is obsolete and add its replacement. Preserve unrelated expectations. Review snapshots and fixture provenance before updating them.
3. Keep tests independent, deterministic and free of private inputs or real cloud credentials. Use the real decoder and model for parity and release smoke checks. Keep training out of regular CI. Exercise the packaged app for E2E.
4. Register newly introduced suite commands, dependencies, discovery paths and CI jobs in the same change. Run focused tests, then all affected suites. Capture test totals, failures, skips and the real environment.

## Outputs
Maintain tests here or beside their feature where the runner requires it. Keep cross-project tests here and update `coverage.md` and the [command list](../_shared/verification.md). Preserve useful diagnostics without private uploads.

## Check
Confirm the expected tests were discovered, the valid control passes and the failure case would catch the defect. Record actual results in the change verdict. Empty discovery, skipped required tests and weakened assertions cannot pass.
