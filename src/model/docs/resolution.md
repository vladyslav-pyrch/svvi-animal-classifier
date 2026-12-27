---
type: experiments
---
# Animals-10 · input resolution study

By **Vladyslav Pyrch**

## Measured results

**The four-block `deep160` model classified 1,962 of 2,618 test images correctly (74.94%).** That is 106 more than the matched `flip64` control (+4.05 percentage points) and 158 more than the original `flip` checkpoint used in the earlier release (+6.04 points). The three-block `flip128` model lost 382 correct answers against the control. Increasing the input size alone did not consistently improve recognition.

The [validation decision](resolution/selection.json) selected `deep160` at epoch 12, with 1,982 correct validation predictions against 1,839 for `flip64` and 1,509 for `flip128`. The first row below is [the historical reference](experiments/comparison.csv). The other rows are the three [new runs](resolution/comparison.csv) from 26 December 2026 on a working tree based on `2bb5b1f`. Validation and test each contain 2,618 images. Epochs in the table start at 1. Differences use unrounded values.

| Model | Input | Best epoch | Validation | Test | Correct | Test loss | Macro F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original `flip` | 64 × 64 | 11 | 69.17% | 68.91% | 1,804 | 0.9127 | 0.6533 |
| `flip64` | 64 × 64 | 14 | 70.24% | 70.89% | 1,856 | 0.8766 | 0.6731 |
| `flip128` | 128 × 128 | 15 | 57.64% | 56.30% | 1,474 | 1.2167 | 0.4491 |
| **`deep160`** | **160 × 160** | **12** | **75.71%** | **74.94%** | **1,962** | **0.7483** | **0.7250** |

### Which predictions changed?

On the same ordered test images, `deep160` corrected 312 errors made by `flip64` and introduced 206. `flip128` corrected 207 and introduced 589. Against the [original checkpoint](resolution/paired.csv), `deep160` corrected 347 errors and introduced 189. The 52 extra correct decisions from retraining at 64 px show why the new control matters. The original run used CPU training and a different shuffle implementation.

![Recall by true class, with the highest result in each row in bold](resolution/recall.png)

- **Sheep and squirrels.** Relative to `flip64`, `deep160` improved from 100 to 137 correct sheep out of 182 and from 77 to 113 correct squirrels out of 186.
- **Butterflies.** Correct predictions fell from 170 to 138 of 211. The most frequent mistake by `deep160` was calling a butterfly a spider, 50 times.
- **Cows.** `flip128` never predicted cow. It classified 123 of 187 cows as horses and recognized only 4 of 182 sheep. Its macro F1 of 0.4491 reflects this weakness because every class has the same weight. Both other networks correctly identified 94 cows.
- **Trace example.** Index 2 in the [manifest](dataset.md) is `elefante`, or elephant. The diagonal entry in that row is 110 of 145 for `deep160` (75.86% [recall](resolution/recall.csv)), compared with 94 for `flip64` and 121 for [the original model](experiments/flip-confusion.csv).

### Training and inference cost

| Model | GPU fit including validation (s) | Median CPU prediction (ms) | 95th percentile (ms) |
|---|---:|---:|---:|
| `flip64` | 134.57 | 1.27 | 1.84 |
| `flip128` | 452.21 | 2.47 | 3.02 |
| `deep160` | 1,592.75 | 2.91 | 3.74 |

The 160 px model took 11.84 times as long to fit as the control. Training time covers all 15 epochs, excluding image decoding, saving and test evaluation. TensorFlow reported a failed 2 GiB allocation when starting `deep160`. The process recovered without changing the configuration. Every run logged 328 batches in each epoch and all recorded metrics were finite.

The [CPU benchmark](../benchmark.py) used TensorFlow on a Windows Intel Core i5-11400H with six intra-op and one inter-op thread. It warmed up a traced forward pass with one validation image per class, then timed 20 rounds of ten single-image calls, each synchronized by reading the output. The [timing summary](resolution/latency.json) covers 200 predictions per model on prepared tensors. The median for `deep160` was about 2.3 times the control's. File decoding, resizing, ONNX Runtime, HTTP and Azure latency are outside these measurements.

### What the runs tell us

At 128 px, flattening fed 18,816 features into the dense layer. Even with nearly five times the control's parameters, training accuracy reached only 59.57% at epoch 15. The small gap to validation (57.64%) gives little evidence of a simple overfitting problem. The fourth block at 160 px reduced the dense input to 8,192 features. At epoch 12, `deep160` reached 80.09% training and 75.71% validation accuracy. By epoch 15 training had risen to 83.11% while validation had fallen to 73.57%.

**The application now uses [`deep160-v1`](export.md).** Changing depth and resolution together limits what we can attribute to either one. A useful next test would compare three and four blocks at the same resolution across multiple seeds. These observations provide no estimate of the benefit of 512 × 512. The 160 × 160 ONNX graph passed independent C# checks in the local application and Linux container. The [verified Azure deployment](../../../docs/deployment.md#verified-deep160-release) replaced `flip-v1` with that model.

### Saved evidence

| Run | Configuration | Performance over time | Test counts |
|---|---|---|---|
| `flip64` | [Training record](resolution/flip64-training.json) · [Layers](resolution/flip64-summary.txt) | [History](resolution/flip64-history.csv) · [Curves](resolution/flip64-history.png) | [Confusion matrix](resolution/flip64-confusion.csv) |
| `flip128` | [Training record](resolution/flip128-training.json) · [Layers](resolution/flip128-summary.txt) | [History](resolution/flip128-history.csv) · [Curves](resolution/flip128-history.png) | [Confusion matrix](resolution/flip128-confusion.csv) |
| `deep160` | [Training record](resolution/deep160-training.json) · [Layers](resolution/deep160-summary.txt) | [History](resolution/deep160-history.csv) · [Curves](resolution/deep160-history.png) | [Confusion matrix](resolution/deep160-confusion.csv) |

Maximum absolute reload differences across 100 probe scores were 5.07 × 10⁻⁷, 4.77 × 10⁻⁷ and 2.98 × 10⁻⁷ in table order, below the 10⁻⁵ limit. All winning labels and validation accuracies matched. An independent check reconciled file identities, all test rows, probabilities, winners, loss, confusion counts, macro F1 and ten single-image predictions per model, including the original `flip` reference.

The local checkpoint pair is `runs/resolution/deep160/deep160.json` and `runs/resolution/deep160/deep160.hdf5`. The [exam report](../../../submission/report/CONTEXT.md) covers this study alongside the first series and the application that serves the selected model.

## Question and protocol

Does a larger RGB input improve on the [original flip model](experiments.md) on the same pictures? Use a fresh 64 px control to account for the new device and training input pipeline. The comparison has its own output root and validation decision. The first selection remains the reference for the 64 px experiments. The second determines the [application bundle](export.md).

| Run | Input | Convolution filters | Tensor before flattening | Dense inputs | Parameters |
|---|---|---|---|---:|---:|
| `flip64` | 64 × 64 | 24, 48, 96 | 6 × 6 × 96 | 3,456 | 496,946 |
| `flip128` | 128 × 128 | 24, 48, 96 | 14 × 14 × 96 | 18,816 | 2,463,026 |
| `deep160` | 160 × 160 | 24, 48, 96, 128 | 8 × 8 × 128 | 8,192 | 1,214,258 |

- **Inputs.** Animals-10 v2, [unchanged split](dataset.md), 20,943 training, 2,618 validation and 2,618 test images. Manifest SHA-256 `e9224d81211e4414fe6516d7b3be8e90ee65a4e968300eb67d0d612cdc833e01`. Decode the original prepared images at each resolution with bilinear resizing. The directory iterator checks every path and class index in manifest order. No image is upscaled from a 64 px training tensor.
- **Memory.** [Training](../train.py) caches resized 8-bit RGB in host memory, then converts one batch at a time to float32 scaled by 1/255. At 160 px the train and validation pixel cache occupies about 1.69 GiB. Storing both full float arrays would take about 6.74 GiB before framework copies. Only training rows are shuffled. The three runs use the same seeded permutation sequence including the final partial batch.
- **Design.** [All three models](../cnn.py) use horizontal reflection during training, valid 3 × 3 convolution, batch normalization, ReLU and 2 × 2 max pooling in each block. Dropout 0.4, Dense 128 with ReLU and ten softmax outputs follow flattening. At 128 px the convolutional design stays fixed but flattening increases the number of learned weights. At 160 px the fourth convolution and pool also change depth and reduce the dense input. This study cannot separate the effects of resolution, capacity and depth.
- **Controls.** Train each model from scratch for 15 epochs with seed 42, Adam at 0.001, batch size 64, categorical cross-entropy, deterministic TensorFlow operations and float32 with TF32 and XLA disabled. Choose the first maximum validation epoch. [Select](../compare.py) by highest validation accuracy, then fewer parameters, then table order. Freeze all three training records and model hashes before evaluating the new runs. The historical test accuracy was already known. This is a follow-up on an existing split with one seed.

## Repeat from the model project root

Use the [dataset and environment instructions](README.md) with Python 3.13 and the verified existing split. The recorded GPU runs used an isolated Linux Python 3.13.5 environment under WSL 2 on an NVIDIA GeForce RTX 3050 Laptop GPU. TensorFlow 2.22.1 and Keras 3.16.0 match the training requirements. For the CUDA environment install `python -m pip install -r requirements-training.txt "tensorflow[and-cuda]==2.22.1"` on Linux with a compatible driver. The [recorded Linux packages](resolution/environment.txt) include the specific NVIDIA libraries. CPU runs require only the regular training dependencies. Device and library differences can change timing and the selected weights.

Use the same inputs and a fresh output directory for every study. In a Linux shell with the environment active, run the following. The commands also work on CPU with the CUDA variable omitted.

```bash
set -e
export TF_NUM_INTRAOP_THREADS=6 TF_NUM_INTEROP_THREADS=1
export TF_FORCE_GPU_ALLOW_GROWTH=true PYTHONUTF8=1 MPLBACKEND=Agg
data=data/prepared
runs=runs/resolution
python prepare.py --verify --output "$data"
for variant in flip64 flip128 deep160; do
    python -u train.py --variant "$variant" --data "$data" --run "$runs/$variant" \
        --epochs 15 --batch-size 64 --seed 42
done
python compare.py select --study resolution --runs "$runs"
for variant in flip64 flip128 deep160; do
    python -u evaluate.py --data "$data" --run "$runs/$variant"
done
python compare.py report --study resolution --data "$data" --runs "$runs"
python benchmark.py --data "$data" --runs "$runs"
```

The measured GPU run read a local Linux copy of the prepared directory for faster I/O. `prepare.verify` rechecked its file hashes and manifest against the Windows source. The CPU timing command used the same saved models and the original prepared files in Windows. Use another `runs` path for a repeat. The default resolution training and comparison paths are under `runs/resolution`. The original study defaults to `runs`. Never point a new run at an existing run.

- Each run has its own named JSON and HDF5 files, training metadata, summary and zero-based epoch history. The [evaluator](../evaluate.py) reloads the pair in a new process, checks all 100 saved probe scores and winners and confirms validation accuracy. It then generates predictions, per-class results, a confusion matrix and ten single-image examples under `evaluation/`. Test rows follow the same manifest order at all resolutions.
- `selection.json` binds the decision to the exact training records. `comparison/` reconciles all test predictions and records gains and losses against `flip64`. `latency.json` records CPU timing for the three saved checkpoints. Keep trained files local.
- The [offline tests](../../../tests/test_experiments.py) cover geometry, cached batches, seeded permutations, reload, stale evidence, comparison and timing with generated images. The evidence checks recompute validation selection, accuracy, macro F1 and recall from the published tables. Run `python -m unittest -v tests.test_experiments.ResolutionTests tests.test_experiments.PublishedResolutionEvidenceTests` from the repository root to exercise both parts.
