---
type: dataset
---
# Animals-10 · prepared data and verification

[Reproduce the dataset](README.md) with [download.py](../download.py) and [prepare.py](../prepare.py). This record covers [Animals-10 on Kaggle](https://www.kaggle.com/datasets/alessiocorrado99/animals10), version 2, using seed 42, CPython 3.13.5 and Pillow 13.0.0. The publisher's [metadata](https://api.kaggle.com/v1/datasets/view/alessiocorrado99/animals10) lists “GPL 2” and identifies Google Images as the image source. Check the original terms and image provenance before redistributing any examples. The repository excludes local data, generated reports and virtual environments.

## Measured result

The archive contained 26,179 images plus one translation script. The preparation step reads images directly from the archive and never runs bundled code. All images decoded. Each had a distinct combination of dimensions and exact RGB pixel values. This check cannot rule out visually similar images, resized copies or label errors.

All **26,179 images** are assigned once. Stratification by class gives **20,943 training images**, **2,618 validation images** and **2,618 test images**. No eligible training image is discarded. Integer rounding makes the percentages approximate.

| Index | Folder | Class | Raw | Train (80%) | Validation (10%) | Test (10%) |
|---:|---|---|---:|---:|---:|---:|
| 0 | cane | dog | 4863 | 3891 | 486 | 486 |
| 1 | cavallo | horse | 2623 | 2099 | 262 | 262 |
| 2 | elefante | elephant | 1446 | 1156 | 145 | 145 |
| 3 | farfalla | butterfly | 2112 | 1690 | 211 | 211 |
| 4 | gallina | chicken | 3098 | 2478 | 310 | 310 |
| 5 | gatto | cat | 1668 | 1334 | 167 | 167 |
| 6 | mucca | cow | 1866 | 1492 | 187 | 187 |
| 7 | pecora | sheep | 1820 | 1456 | 182 | 182 |
| 8 | ragno | spider | 4821 | 3857 | 482 | 482 |
| 9 | scoiattolo | squirrel | 1862 | 1490 | 186 | 186 |
| | | **Total** | **26179** | **20943** | **2618** | **2618** |

### Effect of the change

The original run (`runs/archive/baseline/`) used 1,156 distinct training images per class to meet the [assignment's balance criterion](../submission/rubric.md). The baseline (`runs/baseline/`) adds all 9,383 remaining training candidates. The 5,236 holdout rows retain their original paths, source IDs, byte hashes and pixel hashes. The class frequencies now vary across training too. Report macro F1 and each class's recall alongside accuracy. The current split alone does not meet the approximately equal training count criterion.

## How to reproduce membership

1. Check the archive against the pinned SHA-256. For an extracted source, validate the ten folder names and read only direct files inside each class.
2. Fully decode JPEG and PNG inputs, convert to RGB for comparison and hash the ASCII prefix `widthxheight:` followed by RGB bytes. Group identical pixels **across all classes**. Exclude unreadable images, retain the first source ID in lexical order for same-class duplicates and exclude every copy when labels conflict. Keep at least three usable images per class or stop.
3. Within each class, rank the unique images by SHA-256 of `seed:pixel_sha256`. Assign the first 10% to validation and the next 10% to test. Each holdout rounds to the nearest integer with halves rounded up and a minimum of one. Assign the remainder to training, including the rounding difference. Each usable image has exactly one role.
4. Copy selected source bytes unchanged into a staging directory. Check membership, checksums, totals and class mapping before publishing it. New seed or source means new split evidence. Refresh all dependent training runs and the report together.

## Files consumed by training

The following paths are relative to `src/model/data/prepared/`.

| Relative path | Purpose |
|---|---|
| `train/`, `validation/`, `test/` | One directory per Italian class key. Files have zero-padded names in deterministic order. No resizing, augmentation or normalization is baked in |
| `summary.json` | Seed, source identity, ordered label mapping, per-class counts, exclusions and CSV digests |
| `manifest.csv` | Split, index, class key, prepared path, original source ID, file hash and decoded pixel hash. Source IDs are relative to `raw-img/` |
| `exclusions.csv` | Original IDs and hashes with reason `duplicate`, `conflicting_labels` or `unreadable`. An unreadable file has no pixel hash |
| `check.md` | Initial verification receipt. Run `prepare.py --verify` before reuse to detect later changes |

Use each split's directory with `class_mode='categorical'` and `shuffle=False` as required in the [rubric](../submission/rubric.md). Assert the generator's `class_indices` equal the summary and match filenames to the corresponding manifest rows with the split prefix removed. For example, the first training row is `train/cane/000000.jpg`, class 0 (dog). Keep the same indices through [model export](export.md). Fit on training data only, use validation for selection and reserve test data for the final comparison.

## Checksums for the default run

- ZIP — `7cc26ac33a558a3c1e5ab536c1a29e597b48c197e7ed820eb83dc3721f4cfff6`
- Manifest — `e9224d81211e4414fe6516d7b3be8e90ee65a4e968300eb67d0d612cdc833e01`
- Exclusions — `6a41108e7c51027262f62ac80ddca9c2b8b1e8b3f913574d18d7a37453779c2e`

Record the manifest digest with each experiment. If a digest changes, check the dataset version, decoder, seed and preparation code before comparing results. The [offline suite](../../../tests/test_dataset.py) exercises failure cases without downloading the archive.
