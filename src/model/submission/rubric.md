---
type: reference
---
# FaunaLens experiment evidence for the exam report

By **Vladyslav Pyrch**

| Claim | Evidence | Review |
|---|---|---|
| Data and baseline | [Split](../docs/dataset.md) and [baseline](../docs/baseline.md) | Verify all 26,179 images, the natural training frequencies and the separate earlier capped comparison. |
| First series | [Design and results](../docs/experiments.md) and [CSV](../docs/experiments/comparison.csv) | Compare four models with identical held-out files and CPU timing conditions. |
| Second series | [Resolution study](../docs/resolution.md) and [CSV](../docs/resolution/comparison.csv) | Distinguish the original flip checkpoint from flip64. Check validation selection, the confusion matrix, examples and timing units. |
| Serving | [ONNX and C#](../docs/export.md) and [release](../../../docs/deployment.md) | Match the selected weights, tensor preparation, 2,618 local test images and 15 public synthetic probes. |

Include the results directly in the [exam report](../../../submission/report/CONTEXT.md). The former standalone animal paper is historical. The independent [Task 2 checklist](../../../task-2/rubric.md) belongs to the shapes project.
