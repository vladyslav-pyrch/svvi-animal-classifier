---
type: experiments
---
# Animals-10 · three controlled CNN experiments

By **Vladyslav Pyrch**

This page covers the first four models in Assignment 2. The [resolution study](resolution.md) compares a new matched control with 128 × 128 and 160 × 160 models on this split. That series selected `deep160` for the current [application bundle](export.md).

## Plan fixed before training

The [baseline](baseline.md) has three convolutional blocks with 24, 48 and 96 channels. Its 128-unit dense layer accounts for 442,496 of 496,946 parameters. Training accuracy rose while validation accuracy fluctuated. These observations motivate three separate tests. Each starts from random initialization with one change relative to the baseline. The changes do not accumulate.

| Run | Only deliberate change | Question |
|---|---|---|
| `compact` | Filters 24/48/96 → 16/32/64 | How much fit time and model capacity can we save, and what happens to accuracy? |
| `gap` | Flatten → GlobalAveragePooling2D, dense input 3,456 → 96 | Does taking one mean per feature map reduce overfitting, or does losing the spatial layout hurt classification? |
| `flip` | No augmentation → independent horizontal mirroring with probability 0.5 during training | Does seeing animals in either orientation improve generalization? Validation and inference leave the pixels unchanged. |

All four runs use the [same split](dataset.md), 20,943 training and 2,618 images in each holdout. Manifest SHA-256 `e9224d81211e4414fe6516d7b3be8e90ee65a4e968300eb67d0d612cdc833e01`. No downsampling or class weighting. RGB 64 × 64 bilinear, divide by 255 once, Adam 0.001, categorical cross-entropy, batch size 64, dropout 0.4, seed 42, 15 epochs. Runs are sequential on the same CPU. Time covers `model.fit` including validation. The earlier baseline's test accuracy was known when designing these experiments.

Choose the first epoch attaining each network's highest validation accuracy. Select the network by that accuracy, then by fewer parameters, then by table order starting with baseline. Record the decision before evaluating any of the three new networks on the test set. Report test accuracy, macro F1, paired decisions, confusion matrices and fit time separately. One seed and a single split limit what we can conclude.

## Measured results

**The validation rule selected `flip`.** At epoch 11 it correctly classified 1,811 of the 2,618 validation images, compared with 1,779 for the baseline at epoch 14. On the held-out test images, `flip` gained 17 correct predictions (+0.65 percentage points) and 0.0018 in macro F1, calculated before rounding. With one seed, this small improvement could vary on a repeat run.

| Network | Parameters | Epoch | Validation | Test | Correct | Test loss | Macro F1 | Fit (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 496,946 | 14 | 67.95% | 68.26% | 1,787 | 1.0455 | 0.6516 | 523.87 |
| compact | 320,250 | 14 | 67.30% | 67.34% | 1,763 | 1.0014 | 0.6402 | 310.51 |
| gap | 66,866 | 12 | 60.16% | 59.21% | 1,550 | 1.1817 | 0.5474 | 455.07 |
| **flip** | 496,946 | 11 | 69.17% | 68.91% | 1,804 | 0.9127 | 0.6533 | 457.73 |

All test denominators are 2,618. Accuracy is the fraction correctly classified. Macro F1 gives each class equal weight. The epoch column uses one-based numbering. Times include validation over all 15 epochs and exclude image decoding, saving and test evaluation. The runs used the same Intel Core i5-11400H CPU, six intra-op and one inter-op thread, CPython 3.13.5, TensorFlow 2.22.1 and Keras 3.16.0. Background load varied, so small timing differences deserve caution.

[Reproduction commands](README.md) · [Machine-readable comparison](experiments/comparison.csv) · [Validation decision](experiments/selection.json)

### Paired results against the baseline

A gain is a baseline error corrected by the variant on the same image. A loss is a previously correct decision that became wrong. A net change can hide many differences in both directions.

| Variant | Gained | Lost | Net correct | Accuracy change (pp) | Fit time change |
|---|---:|---:|---:|---:|---:|
| compact | 243 | 267 | -24 | -0.92 | -40.73% |
| gap | 244 | 481 | -237 | -9.05 | -13.13% |
| flip | 261 | 244 | 17 | +0.65 | -12.63% |

The fastest run, `compact`, saved 213.36 seconds (40.73%) but classified 24 fewer test images correctly. It also had lower test loss than the baseline, so the improvement in probability estimates on average did not translate into more correct top choices. The smallest network, `gap`, removed 86.54% of the parameters and had the lowest validation and test accuracy. The smaller classifier still had to compute the same convolutional feature maps.

### Per-class behavior

![Recall within each of the ten classes, using the same color scale](experiments/recall.png)

The 17 extra correct decisions for `flip` hide 261 gains and 244 losses. Among 145 elephants the correct count rose from 81 to 121. Among 482 spiders it rose from 394 to 430. The counts fell from 130 to 110 for 186 squirrels and from 310 to 291 for 486 dogs. The other networks also had strengths. On 182 sheep, `compact` reached 108 correct versus 72 for the baseline. On 310 chickens, `gap` reached 286 versus 261, but it recognized only 23 of the 167 cats.

The next table lists the largest off-diagonal count for each network. The reverse count shows how often the second animal was mistaken for the first. The last column divides the count by the support of the true class. Compare exact counts across the individual matrices below, whose color scales are local to each plot.

| Network | Actual → predicted | Errors | Reverse | Share of actual class |
|---|---|---:|---:|---:|
| baseline | dog → cat | 57 | 28 | 11.73% |
| compact | dog → cat | 55 | 27 | 11.32% |
| gap | dog → chicken | 81 | 2 | 16.67% |
| flip | dog → cat | 48 | 30 | 9.88% |

[Recall values](experiments/recall.csv). The class keys are the original Italian folder names in [manifest order](dataset.md).

## Training behavior and confusion matrices

### baseline

At epoch 14, training accuracy was 79.73%, validation accuracy was 67.95% and validation loss was 1.0512. The last epoch ended at 80.63% on training and 56.76% on validation. The training accuracy continued to increase, while the last validation result fell by 11.19 percentage points. Keeping the validation checkpoint mattered.

[Layer summary](experiments/baseline-summary.txt) · [History CSV](experiments/baseline-history.csv) · [Raw confusion counts](experiments/baseline-confusion.csv)

![baseline training and validation history](baseline-history.png)

![baseline confusion matrix with true classes on rows](baseline-confusion.png)

### compact

At epoch 14, training accuracy was 76.43%, validation accuracy was 67.30% and validation loss was 0.9958. The last epoch ended at 76.99% on training and 61.04% on validation. The smaller model reached its peak one epoch before the end. Fewer filters reduced cost, but late validation accuracy still fluctuated.

[Layer summary](experiments/compact-summary.txt) · [History CSV](experiments/compact-history.csv) · [Raw confusion counts](experiments/compact-confusion.csv)

![compact training and validation history](experiments/compact-history.png)

![compact confusion matrix with true classes on rows](experiments/compact-confusion.png)

### gap

At epoch 12, training accuracy was 61.04%, validation accuracy was 60.16% and validation loss was 1.1721. The last epoch ended at 63.14% on training and 51.72% on validation. Training accuracy was also relatively low. Averaging the spatial maps reduced the parameter count by 86.5% and dropped training time by only 13.1%. This run does not establish whether the loss of spatial layout or another training limitation was responsible.

[Layer summary](experiments/gap-summary.txt) · [History CSV](experiments/gap-history.csv) · [Raw confusion counts](experiments/gap-confusion.csv)

![gap training and validation history](experiments/gap-history.png)

![gap confusion matrix with true classes on rows](experiments/gap-confusion.png)

### flip

At epoch 11, training accuracy was 73.75%, validation accuracy was 69.17% and validation loss was 0.9086. The last epoch ended at 76.16% on training and 65.05% on validation. The best validation result came four epochs before the end. Horizontal augmentation was disabled during inference. The number of parameters is unchanged from the baseline.

[Layer summary](experiments/flip-summary.txt) · [History CSV](experiments/flip-history.csv) · [Raw confusion counts](experiments/flip-confusion.csv)

![flip training and validation history](experiments/flip-history.png)

![flip confusion matrix with true classes on rows](experiments/flip-confusion.png)

## Evidence and limits

For each run, `evaluate.py` reconstructed the saved model, recompiled and compared the first validation sample of each class with the in-memory outputs. Maximum absolute differences were 0, 0, 0, 0 in table order, with a threshold of 0.00001. The four layer summaries matched after reload. Every evaluation covered the complete ordered test split. Independent checks recomputed the argmax labels, probability sums, categorical loss, class supports, F1 and all 400 confusion cells.

| Run | SHA-256 of the trained HDF5 file |
|---|---|
| baseline | `8a073372dc2d5d41037b575d9ef7ef3d65b137048d6060a5c6490fd232da041b` |
| compact | `d58976e15039c58b1f108ea01bda1d71925727fd4aadcc1a3777f755f930b70f` |
| gap | `321ce51e23ecafa99e4aa2625c187546c2880e36bdb22b5bb07ed7f7c7d900b7` |
| flip | `ffabef1819883a706d89c0adb5c565491250ea9c7004b6518f2b3656fc687cf3` |

These runs used a working tree based on `926aa12`. Each `training.json` records exact source digests. The [selection record](experiments/selection.json) pins those training records and the class order, including `elefante` at index 2. In the [flip matrix](experiments/flip-confusion.csv), row 2 contributes 121 correct elephants to the 1,804 correct decisions on the diagonal.

The local `src/model/runs/` folder contains `selection.json`, `comparison/` and one directory per network with its model pair, training record and evaluation. The engineering figures and small tables above are copies of that evidence. The Slovak report is `src/model/submission/output/hand-in/Zadanie-2-CNN.pdf`. The [rubric](../submission/rubric.md) records remaining hand-in checks.

The original 11,560-image comparison in the baseline record is excluded from selection. All four networks here use the requested proportional split and its unequal training counts. The original `flip` checkpoint passed parity in the earlier release. The [current ONNX checks](export.md) cover `deep160` on the same 2,618 held-out photographs.
