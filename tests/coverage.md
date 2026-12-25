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
| Runtime parity | [Same tensors and same bytes](../src/model/docs/export.md) exercise all ten labels with full-vector comparisons | Swapped labels, wrong orientation, graph digest mismatch, out-of-tolerance scores or unexpected dimensions fail |
| Backend units | Pure upload rules, bounded scores and class mapping | Empty file, deceptive extension, byte or pixel limit plus one, invalid class index and cancellation |
| HTTP integration | Real multipart request, agreed JSON, static asset with correct MIME, refreshed client route | Bad format, invalid bytes, oversize, inference failure, missing endpoint, bare `/api` and wrong method never return the SPA |
| React units and components | File selection, preview, pending, success, accessible feedback and reset | Invalid file, offline API, malformed response, stale response after replacement, retry and cleanup |
| Browser E2E | Start the production image, select a permitted fixture with the keyboard, submit and compare displayed result with the API, reload a deep link | Rejected file followed by valid upload, server failure and recovery, mobile viewport without clipping |
| Architecture | Discover actual features from the compiled assembly or source tree. Enforce feature ownership, composition-only host, isolated domain rules and the single production Dockerfile | Prove a cross-slice internal dependency, transport type in pure rules or second Dockerfile fails. Fail empty discovery. Verify compiled UI and selected model are present in the image |
| Delivery | Start by digest with runtime config, check readiness and the public upload route, retain the previous revision | Missing or corrupt model prevents readiness. Failed smoke check blocks promotion or triggers the documented rollback |

Use small licensed or synthetic test inputs and document their origin. The parity tests validate agreement with a known model, while the independent held-out set measures classification quality. A correct upload flow can display an incorrect classification.
