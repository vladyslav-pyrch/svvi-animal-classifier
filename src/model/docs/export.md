---
type: interface
---
# Selected CNN to ONNX Runtime for C#

**Design target** — No serving bundle has been validated yet. This is the single handoff specification between the model and the backend. The standalone JSON and HDF5 files stay with their runs.

The [four-run comparison](experiments.md) selected `flip` at epoch 11 using validation accuracy. Its horizontal reflection layer is active only during training. Export the inference path and verify that an asymmetric input is unchanged by that layer. Check the same image in both orientations during parity testing.

## Bundle contract

Create a versioned bundle from one selected, reloaded run. Package only the approved runtime files in the application. Keep parity fixtures and reference outputs available to tests.

| Artifact | Required content |
|---|---|
| `model.onnx` | Inference graph, documented converter version and opset, supported by the selected C# runtime |
| `manifest.json` | Schema version, run ID, split digest, model SHA-256, input/output names, shape, dtype, layout, dynamic axes and score meaning |
| Ordered labels in the manifest | Each numeric index and its original class key in training order, plus any display mapping. Never infer order from localized names |
| Preprocessing in the manifest | Decoder, orientation, color and alpha handling, crop or resize rule, dimensions, interpolation, normalization and which steps run inside the graph |
| Test fixtures | Redistributable examples covering every class, file hashes, reference input tensors or samples, full reference score vectors, winning indices and tolerances |

A change to graph, labels or transforms needs a new bundle identity. Verify the trusted manifest and digest before loading. Reject wrong versions, incompatible dimensions, missing classes or a mismatched model. Never infer a missing transformation or apply softmax twice.

## Parity before release

1. Produce reference tensors and probabilities with the reloaded Keras model. Set and justify absolute and relative tolerances **before** comparing. Record precision, runtime versions and device. Avoid ambiguous near-ties for the primary fixtures and document any tie policy.
2. Feed the same tensors to ONNX Runtime in C# to isolate conversion. Then give the raw fixture bytes to the actual ASP.NET inference path to exercise decoding, resizing, normalization and label lookup. Include non-square and orientation-sensitive inputs.
3. Assert finite values, shape, every score within `abs(actual - expected) <= atol + rtol * abs(expected)`, matching top index and class key. Check probability sums when applicable. Compare vectors by index even when top labels match.
4. Save observed maximum errors, failing cases and version IDs. Repeat the fixture smoke check on the built image. Reject drift and diagnose the first differing stage before release. Recheck consumers via the [impact table](../../../_shared/impact.md).

Keep evaluation accuracy distinct from parity. Two runtimes can agree on a wrong prediction.
