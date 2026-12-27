---
type: guide
---
# Task 2. Recognising four geometric shapes

By **Vladyslav Pyrch**

The [standalone program](shapes.py) trains a convolutional classifier on four silhouettes. The [audited record](results.json) contains the split, each architecture change, eight-epoch histories, times, saved file hashes, confusion matrices and every misclassified filename. The exam project and its weights are separate.

[Assignment PDF](<../src/model/Zadanie č.2 1.pdf>) · [20-point evidence checklist](rubric.md) · [Submission rules](../src/model/sumbition-requirements.md) · [Example paper](<../src/model/Príklad dokumentácie zadania č.2 1.pdf>)

## Reproduce the study

Use this folder as the project root. The following PowerShell commands create an isolated CPython 3.13.5 environment with [the pinned packages](requirements.lock). The [short requirements list](requirements.txt) identifies the direct dependencies. The submitted script also lists these versions in its header.

```powershell
uv venv --python 3.13.5 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.lock
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m unittest -v test_shapes
& $py shapes.py all
```

Run `all` on a fresh copy. The script refuses to overwrite a prepared split or existing run. To retain an earlier experiment, use `& $py shapes.py all --root runs/reproduction`. Paths without `--root` resolve next to the script. Alternatively run `download`, `prepare` and `train` in sequence. For just one run, use `train --variant shapes_kernel` on prepared data. All four models need roughly 12,000 cached training rows in RAM. The first download needs internet access. With an existing `data/four-shapes.zip` the script checks its checksum and works offline.

The [nine offline tests](test_shapes.py) exercise invalid archives, missing boundaries, near duplicates, alignment, scaling, one-factor changes, tie handling, malformed outputs and an actual one-epoch save, reload and mismatched-pair failure. They use generated images. The [full verifier](verify.py) needs the real prepared data and four saved runs. Both checks are local to this coursework.

## Dataset and split

[Four Shapes on Kaggle](https://www.kaggle.com/datasets/smeschke/four-shapes), `smeschke/four-shapes` version 2, is listed under CC0 in the [publisher metadata](https://www.kaggle.com/api/v1/datasets/view/smeschke/four-shapes). Each silhouette was recorded in its own video. The downloaded ZIP contained 14,970 grayscale 200 × 200 PNGs. Only image entries are read. The three supplied Python examples in the archive are never executed.

| Index and class | Source | Train | Validation | Test | Boundary gaps |
|---|---:|---:|---:|---:|---:|
| 0 circle · kruh | 3,720 | 2,950 | 369 | 369 | 32 |
| 1 square · štvorec | 3,765 | 2,987 | 373 | 373 | 32 |
| 2 star · hviezda | 3,765 | 2,987 | 373 | 373 | 32 |
| 3 triangle · trojuholník | 3,720 | 2,950 | 369 | 369 | 32 |
| **Total** | **14,970** | **11,874** | **1,484** | **1,484** | **128** |

Frame IDs are consecutive, starting at zero. Neighbouring frames are visually similar. Each class keeps one contiguous block per split. Two 16-frame gaps reduce overlap. The remaining frames follow approximately 80/10/10 with seed 42 determining holdout order. Circle and triangle use training 0–2949, validation 2966–3334 and test 3351–3719. Square and star use 0–2986, 3003–3375 and 3392–3764. The largest training class is only 1.25% larger than the smallest.

The original grayscale arrays had no pixel-identical copies. After bilinear resizing to 64 × 64, any later same-class frame with total absolute pixel difference ≤ 1,020 from an earlier split would be dropped. Summing tiles gives a lower bound for candidate filtering before checking all pixels. This check removed zero further images. Exact conflicting labels fail preparation. Every frame, including a gap, has a row in `data/prepared/manifest.csv`. The archive and manifest SHA-256 values appear in `data/prepared/split.json` and [results.json](results.json).

## Training and evaluation

`flow_from_directory` uses `class_mode='categorical'`, `shuffle=False`, grayscale and one rescaling by 1/255. Numeric zero padding keeps files in chronological order. Only training arrays and their labels are shuffled together by `fit`. A single-image check uses the same prepared grayscale pixels and divides by 255 once.

Each network starts with fresh weights, seed 42, Adam, categorical cross-entropy, batch size 32 and eight epochs. Two valid convolutions with ReLU and 2 × 2 max pooling feed Flatten, one ReLU dense layer and four softmax outputs. The baseline uses 16/32 filters, 3 × 3 kernels and 64 hidden units. Every variant changes one of these settings. The clock measures `fit` including validation, excluding decoding, persistence and testing. This was one run per variant on a Windows CPU (Intel Core i5-11400H, 6 intra-op threads and 1 inter-op thread).

| Network | Change | Parameters | Fit (s) | Correct / 1,484 | Accuracy | Loss |
|---|---|---:|---:|---:|---:|---:|
| `shapes_base` | Reference | 406,532 | 34.71 | 1,462 | 98.52% | 0.097281 |
| `shapes_filters` | Filters 16/32 → 8/16 | 202,276 | 22.42 | 1,455 | 98.05% | 0.135886 |
| `shapes_kernel` | Kernels 3 × 3 → 5 × 5 | 359,684 | 53.98 | 1,468 | 98.92% | 0.067877 |
| `shapes_dense` | Hidden units 64 → 32 | 205,668 | 57.45 | 1,460 | 98.38% | 0.091308 |

All validation accuracies were 100% in every epoch. The first maximum wins, so all four saved pairs contain epoch 1 weights. The test data were used only after fixing each run's checkpoint. Model changes were specified in advance. The accuracy ranking describes this test set. It provides limited evidence about a new video, camera or background.

Every error was a circle classified as a square. The 5 × 5 variant fixed six baseline errors and added none. All four models failed on frames 3556–3570 and 3713. The 15 consecutive failures illustrate how one motion can account for many errors. Reducing the filters produced the fastest run. Reducing the hidden width nearly halved the parameter count but took longer on this run. Single timings cannot establish typical speed.

## Verify the files

Each `runs/<name>/` contains the architecture, HDF5 model with a loadable weight group, summaries before and after reload, training history, learning curves, test predictions, report, confusion matrix, pre-save scores and four labelled examples. The script restores the JSON under a new variable, loads its HDF5 weights and recompiles. The maximum absolute difference in test scores was zero on all four runs. Re-evaluating the submission copies checked 5,936 predictions against the filenames, labels, recorded scores and matrices.

For an existing local submission use `& $py verify.py`. To stage a **new reproduction** without changing the original, run these commands after `all --root runs/reproduction`.

```powershell
$study = 'runs/reproduction'
$stage = New-Item -ItemType Directory -Force "$study/output/hand-in"
Copy-Item -Path 'shapes.py', "$study/runs/*/shapes*.*" -Destination $stage
& $py verify.py --root $study --record "$study/results.json"
& $py verify.py --root $study
```

If a rerun changes measurements, refresh the comparison, report and screenshots from that run. Use the [Slovak outline](../_templates/model-report.md) and [evidence table](rubric.md). The local `output/` directory contains the PDF build, source screenshots, evidence review and submission copies. Training data, run artifacts and hand-in files stay outside Git.

## What to submit

The reviewed `output/hand-in/` contains **11 individual files**. Upload only those files to **Microsoft Teams → Assignments → Zadanie č. 2** by **Wednesday, 6 January 2027 at 23:59**, according to the [repository instructions](../src/model/sumbition-requirements.md).

- [x] Commented `shapes.py` with all four runs.
- [x] Four JSON files and four HDF5 files with matching stems.
- [x] `Vladyslav-Pyrch-IDE.jpg`, a full-screen IDE screenshot with the source open.
- [x] `Zadanie-2-Vladyslav-Pyrch.pdf`, the Slovak report with the saved-files screenshot and AI-use declaration.
- [ ] Upload individually without ZIP or RAR. Press **TURN IN / HAND IN / ODOVZDAŤ** and verify Teams shows submission.

If the assignment closes, the [original instructions](../src/model/sumbition-requirements.md) specify emailing Oto Haffner the source and documentation with analysis, subject `SVVI – ONESKORENE - priezvisko`, with a penalty of one point per day. No files have been submitted.
