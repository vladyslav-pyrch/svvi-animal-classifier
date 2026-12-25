---
type: reference
---
# Test coverage by contract

These are acceptance targets. Use the [command list](../_shared/verification.md) for the implemented checks. Add the actual suite path and invocation when each target becomes executable.

| Boundary | Positive case | Failure or regression case |
|---|---|---|
| [Data preparation](test_dataset.py) | Verified ZIP and local directory produce repeatable per-class 80/10/10 splits. Train on every remaining unique image after both holdouts. Run in the model-data CI job | Reject capped splits, incorrect percentages, bad downloads, wrong classes, insufficient unique inputs and modified output. Audit unreadable, duplicate and conflicting images |
| [CNN training and evaluation](test_baseline.py) | The model-baseline CI job trains for one epoch on generated images, loads the saved pair, checks validation scores, test predictions, overlays and report support | Reject double scaling, changed file order, malformed scores, flipped matrix axes, mismatched accuracy, corrupt weights and existing run folders |
| [CNN experiments](test_experiments.py) | The same job checks all four architectures, training-only reflection, fresh weights, validation selection and paired decisions on unequal class sizes | Reject unknown variants, mismatched seeds, batches or manifests, stale selection, reordered test images, inconsistent metrics and overwritten comparisons |
| [ONNX conversion](test_export.py) | Trace a new network at inference, compare asymmetric inputs, verify selected graph and Keras fixtures | Reject a different winner, stale metadata and overwriting evidence |
| [Runtime parity](Inference.Tests/ParityTests.cs) | [Identical tensors and uploaded bytes](../src/model/docs/export.md) cover ten winning labels with the real model in backend CI. Include alpha, grayscale, EXIF, mirrored input and a tall portrait. Run the full 2,618 locally | Any changed file, pixel drift, out-of-tolerance score, invalid distribution, wrong class or label fails |
| [Inference contract](Inference.Tests/ContractTests.cs) | Load the pinned graph, keep the first maximum and reuse a cancelled session | Reject modified graph, label, schema identity, layout or dimensions, malformed inputs and invalid scores |
| [HTTP integration](Inference.Tests/UploadTests.cs) | Real multipart request and prediction JSON through the ASP.NET host. See the browser row for static assets and deep links | Missing or duplicate file, bad format, oversize, broken form and non-multipart requests |
| [React interactions](../src/frontend/src/App.test.tsx) and [API parser](../src/frontend/src/classify/api.test.ts) | Keyboard selection, drops, local preview, pending, valid scores, cancellation, accessible feedback and reset. Verify ten-class manifest order | Invalid file, offline API, malformed response, stale response after replacement, retry and cleanup |
| [Browser E2E](../src/frontend/e2e/classifier.spec.ts) | Use the published host or production image. Submit by keyboard, exercise all ten gallery photos, compare shown results with HTTP responses, reload a deep link and verify image MIME and API status | Rejected file followed by valid upload, server failure and recovery, mobile viewport without clipping |
| Architecture | Discover actual features from the compiled assembly or source tree. Keep the classification Minimal API in `Program.cs`, isolate decoding and inference in the feature and enforce a single production Dockerfile | Prove a cross-slice internal dependency, transport type in pure rules or second Dockerfile fails. Fail empty discovery. Verify compiled UI and selected model are present in the image |
| [Delivery checks](test_delivery.py) | Verify the main-only job dependency chain, image handoff, identity, port, scaling, revision traffic and promotion order | Reject mutable tags, unowned apps, split traffic, broken client routes, incorrect scores and failed first or subsequent releases |
| [Release smoke](../delivery/smoke.py) | Exercise the local image, revision address and public origin. Check the entry page, compiled script, deep link, synthetic portrait and all ten scores | A missing asset must return 404 and malformed bytes must return 415. Prediction drift fails promotion |

Use small licensed or synthetic test inputs and document their origin. The parity tests validate agreement with a known model, while the independent held-out set measures classification quality. A correct upload flow can display an incorrect classification.
