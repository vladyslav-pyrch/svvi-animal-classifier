---
type: cnn-run
---
# Animals-10 · baseline CNN

By **Vladyslav Pyrch**

**1,787 of 2,618 test images were classified correctly (68.26%).** This is the reference run for the [three experiments](experiments.md). The earlier, equal-count run scored 65.05% on exactly the same images.

## What changed when we used all available training images?

| Run | Training images | Best validation | Test accuracy | Correct | Macro F1 | Fit time |
|---|---:|---:|---:|---:|---:|---:|
| Earlier equal counts | 11,560 | 66.08% | 65.05% | 1,703 | 0.6269 | 262.51 s |
| `baseline` | 20,943 | 67.95% | 68.26% | 1,787 | 0.6516 | 523.87 s |

The net gain was **84 correct decisions, or 3.21 percentage points**. Joining both sets of predictions by test path shows that 327 errors became correct, while 243 previously correct images became errors. Both models classified 1,460 images correctly and missed 588. This supports a modest overall improvement. The effect varied by class.

The [dataset record](dataset.md) explains the 80/10/10 stratified allocation. All 9,383 added training images came from the previously unused pool. Every validation and test row kept its original filename, source and digest. The new manifest SHA-256 is `e9224d81211e4414fe6516d7b3be8e90ee65a4e968300eb67d0d612cdc833e01`. The archived comparison in `runs/archive/baseline/` used `966d2232e8f5d1efe7e9b05175d0e5071676db7faeb4b520c9ed158481dce785`.

The architecture, seed, optimizer, batch size, software and 15-epoch budget stayed fixed. The class frequencies changed, and each epoch now has 328 updates instead of 181. The two runs cannot isolate the effect of image count from those changes. The test score from the first run was already known. Use validation evidence for future model selection.

## Design and protocol

[The network](../cnn.py) resizes RGB images to 64 × 64 with bilinear interpolation and divides by 255 once. Each block learns 3 × 3 filters, applies batch normalization and ReLU, then takes a 2 × 2 maximum. Increasing the channels as the spatial resolution falls gives progressively more feature maps while keeping CPU cost manageable. A flattened vector of 3,456 values passes through dropout (40%), a 128-unit ReLU layer and a ten-class softmax. The hidden dense layer has 442,496 of the network's 496,946 parameters. The [global average pooling experiment](experiments.md) reduces this layer to 12,416 parameters by averaging the 6 × 6 spatial grid within each channel.

![Network dimensions, layers and parameter counts](baseline-architecture.png)

Run `baseline` used CPython 3.13.5, TensorFlow 2.22.1 and Keras 3.16.0 on Windows 11 with an Intel Core i5-11400H CPU. Seed 42, Adam at 0.001, categorical cross-entropy, batch size 64. Directory iterators preserve order. Fitting mixes only the training arrays. Training took **523.87 seconds** measured around `model.fit`, including validation, excluding data loading, serialization and final testing. See the [reproduction commands](README.md) for the environment and thread settings.

## Training and checkpoint selection

| Epoch | Training accuracy | Validation accuracy | Training loss | Validation loss |
|---:|---:|---:|---:|---:|
| 1 | 39.26% | 42.82% | 1.7545 | 1.7052 |
| 7 | 71.29% | 63.48% | 0.8394 | 1.1334 |
| **14** | **79.73%** | **67.95%** | **0.5878** | **1.0512** |
| 15 | 80.63% | 56.76% | 0.5611 | 1.6604 |

![Training and validation accuracy and loss, selected epoch marked](baseline-history.png)

The saved weights come from epoch 14 of 15, with 67.95% validation accuracy. Between epochs 14 and 15, training accuracy increased from 79.73% to 80.63% while validation accuracy fell to 56.76% and validation loss rose from 1.0512 to 1.6604. The divergence suggests overfitting. Fluctuations across the run make the last epoch a poor estimate of the best model.

## Held-out evaluation

[Evaluation](../evaluate.py) reloaded the JSON architecture and HDF5 weights, recompiled and compared the first validation image of each class against the in-memory model. Maximum absolute error over 100 scores was 0 with tolerance 0.00001. The two summaries matched. The reloaded model made 1,779 correct validation decisions.

Test loss was **1.045530**. The matrix trace, argmax count and scikit-learn accuracy all gave 1,787 / 2,618. Keras agreed within 0.000001. Macro F1 was **0.6516** and support-weighted F1 was **0.6797**. The last column compares recall with the earlier equal-count run in percentage points.

| Class | Test images | Correct | Precision | Recall | F1 | Recall change (pp) |
|---|---:|---:|---:|---:|---:|---:|
| Dog | 486 | 310 | 0.6874 | 0.6379 | 0.6617 | +5.35 |
| Horse | 262 | 173 | 0.6948 | 0.6603 | 0.6771 | -3.44 |
| Elephant | 145 | 81 | 0.8438 | 0.5586 | 0.6722 | -8.97 |
| Butterfly | 211 | 175 | 0.6434 | 0.8294 | 0.7246 | +12.80 |
| Chicken | 310 | 261 | 0.6815 | 0.8419 | 0.7532 | +7.74 |
| Cat | 167 | 90 | 0.4688 | 0.5389 | 0.5014 | +5.99 |
| Cow | 187 | 101 | 0.6159 | 0.5401 | 0.5755 | +6.42 |
| Sheep | 182 | 72 | 0.7500 | 0.3956 | 0.5180 | -19.23 |
| Spider | 482 | 394 | 0.8347 | 0.8174 | 0.8260 | +0.41 |
| Squirrel | 186 | 130 | 0.5350 | 0.6989 | 0.6061 | +21.51 |

![Confusion matrix in Slovak, actual classes on rows and predictions on columns](baseline-confusion.png)

Chicken recall was highest (261/310). Sheep recall was lowest (72/182). Compared with the archived run, the model recognized 40 more squirrels but 35 fewer sheep. It labeled 57 dogs as cats and 28 cats as dogs. These observations describe errors on the held-out split. They do not establish which visual cues caused them.

The ten separate predictions used the first file of each true class in manifest order. 8 were correct. All ten winners and vectors agreed with the corresponding batch predictions within tolerance. These examples illustrate the pipeline.

## Evidence and limits

The local folder `src/model/runs/baseline/` contains the training record, JSON, HDF5, environment, logs and evaluation artifacts described in the [guide](README.md). The HDF5 SHA-256 is `8a073372dc2d5d41037b575d9ef7ef3d65b137048d6060a5c6490fd232da041b`. Full runs and photos are Git-ignored. These three documentation figures are copies from that evaluation. Preserve every run under a separate ID.

For example, the manifest assigns `test/cane/000000.jpg` to class 0 (dog). The largest value in that row of `predictions.csv` is 0.9233745 in column `cane`. It contributes one of the 310 correct dog predictions. Repeat this argmax check on all rows to obtain the diagonal sum of 1,787.

The historical baseline draft and the source revision shown in its code excerpts live in `src/model/submission/output/baseline/`. The combined paper uses these excerpts for sections 1–7. See [the grading requirements](../submission/rubric.md) for the updated evidence. The equal-count result is a separate data-preparation comparison. It is excluded from the three controlled experiments because the training manifest differs.

These results describe one seed and a single holdout split. Preparation checked exact pixel duplicates. Similar photographs, label noise, robustness outside Animals-10 and calibration remain unmeasured.
