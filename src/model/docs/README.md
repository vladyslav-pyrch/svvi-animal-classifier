---
type: guide
---
# Animals-10 · reproduce the standalone CNN

By **Vladyslav Pyrch**

Start with [data preparation](dataset.md). Train [the baseline](baseline.md) and run [three controlled experiments](experiments.md). Then [compare input sizes](resolution.md). Both series select their winners using validation data. The [serving export](export.md) is a separate step.

[Assignment](<../Zadanie č.2 1.pdf>) · [Submission rules](../sumbition-requirements.md) · [Report example](<../Príklad dokumentácie zadania č.2 1.pdf>)

## 1. Prepare the data

The training commands assume the model project root. Use Python 3.13 and the [pinned dependency](../requirements.txt). Reserve about 2 GB for the archive and prepared files. The first download needs internet access. This public dataset worked without a Kaggle login. All later steps run offline.

On Windows with PowerShell, use the following commands for a fresh setup.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe download.py
.\.venv\Scripts\python.exe prepare.py --seed 42
.\.venv\Scripts\python.exe prepare.py --verify
```

If Python 3.13 is managed by uv, create the environment with `uv venv --seed --python 3.13 .venv` instead of the first command. On Linux or macOS use `python3.13 -m venv .venv` and `.venv/bin/python`.

- [download.py](../download.py) streams the versioned ZIP into `data/animals10-v2.zip`. Existing bytes are checked offline. A checksum mismatch stops the command and preserves the existing file. Check its origin before trying a new path with `--archive`.
- [prepare.py](../prepare.py) creates `data/prepared/` once. On a subsequent visit use `--verify`. A new split requires another destination, for example `python prepare.py --seed 7 --output data/seed-7`. Verify it with `python prepare.py --output data/seed-7 --verify`. These shorter examples assume the environment is active.
- For an existing download, pass `--source path/to/animals10-v2.zip` or `--source path/to/raw-img`. The latter must contain the ten original class directories. Only a byte-identical official ZIP gets a version and archive digest in the record. Inputs remain untouched.

The default split keeps every usable image. For each class, about 80% goes to training and 10% each to validation and test. Class sizes reflect the dataset. The report takes three training examples per class directly from these directories.

**Migrating an old split** — A directory with capped training counts fails verification. Preserve that directory and prepare a fresh split from the cached ZIP in the default location using the commands above. This workspace has the current split in `data/prepared/` and the original split archived in `data/prepared-capped/`.

Run the [offline tests](../../../tests/test_dataset.py) from the repository root with `src/model/.venv/Scripts/python.exe -m unittest -v tests.test_dataset` on Windows, or `src/model/.venv/bin/python -m unittest -v tests.test_dataset` on Linux or macOS. They generate tiny fixtures without touching your local dataset.

## 2. Train a baseline

Use the existing Python 3.13 environment. The [training dependencies](../requirements-training.txt) include the dataset requirements. The prepared files must already exist. The default fit holds 64 × 64 RGB arrays in RAM to avoid repeated decoding. Allow several GB of free memory.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
$env:PYTHONUTF8 = "1"
$env:TF_NUM_INTRAOP_THREADS = "6"
$env:TF_NUM_INTEROP_THREADS = "1"
.\.venv\Scripts\python.exe -u train.py --run runs/baseline --epochs 15 --batch-size 64 --seed 42
.\.venv\Scripts\python.exe -u evaluate.py --run runs/baseline
```

Use `.venv/bin/python` and `export` for environment variables on Linux or macOS. The thread settings reproduce the local CPU run. Use a fresh path for each repetition, for example `--run runs/repeat-02` on **both** commands. The run folder name is also the stem of the saved JSON and HDF5 files. Keep them together. Both commands accept `--data` to select a different verified split.

[train.py](../train.py) calls [cnn.py](../cnn.py) to compare every loaded filename and class index with the manifest. The directory iterators use categorical labels and `shuffle=False`. After ordered loading, Keras mixes the training arrays each epoch to avoid batches containing just one animal. The baseline has no augmentation. Among the original four networks, only `flip` applies a training-time transform. Model fitting sees only training and validation. The first epoch with maximum validation accuracy determines the saved weights.

The training run records `training.json`, `history.csv` (zero-based epochs), `summary.txt`, architecture JSON, a legacy HDF5 model with its weight group, and `before_reload.npy`. The HDF5 compatibility warning is expected. The optimizer state is excluded. The [experiment template](../../../_templates/experiment.md) is copied when available. Complete it with the environment, actual observations and limitations.

## 3. Evaluate a saved run

[evaluate.py](../evaluate.py) runs in a new process. It checks hashes, reconstructs the JSON architecture, loads HDF5 weights, recompiles and checks the ten validation probes. Absolute score error must be at most `1e-5` and winners must agree. The validation accuracy must match the selected history row. Only then does it evaluate and predict the entire ordered test split. Never load a model pair from an untrusted source.

The evaluation publishes `runs/<id>/evaluation/` only after its checks pass. To repeat evaluation without retraining, run `python evaluate.py --run runs/baseline --output runs/baseline/recheck` in the active environment. Use a new destination. A failure requires fixing its cause, not replacing an earlier result.

| Output | How to use it |
|---|---|
| `predictions.csv` | Join by relative test path. Each row gives truth, predicted index and key, then ten probabilities in class index order |
| `metrics.json`, `classification.txt`, `confusion.csv` | Reconcile accuracy with matrix trace, row totals with support and single-image predictions with matching batch rows |
| `history.png`, `architecture.png`, `confusion.png`, `examples/` | [Slovak figures](../figures.py) and the first test example per true class, including errors |
| `reloaded-summary.txt`, `check.md` | Restored model structure and automated verification receipt |

Run `python -m unittest -v tests.test_dataset tests.test_baseline tests.test_experiments` from the repository root with this environment active. The [baseline](../../../tests/test_baseline.py) and [experiment](../../../tests/test_experiments.py) suites train only on generated images. The [rubric](../submission/rubric.md) records the distinction between baseline evidence and later experiments.

## 4. Train and compare the experiments

Follow the [predeclared plan](experiments.md). Use the same environment, threads, data and training settings as the baseline. Run each command below in a separate process, in order, with the environment active. Start with the completed baseline in `runs/baseline`. Each variant creates a separate JSON/HDF5 pair. The run ID controls filenames. Only `--variant` changes the network.

```powershell
python train.py --variant compact
python train.py --variant gap
python train.py --variant flip
python compare.py select
python evaluate.py --run runs/compact
python evaluate.py --run runs/gap
python evaluate.py --run runs/flip
python compare.py report
```

Stop and investigate any nonzero exit. The defaults are 15 epochs, batch size 64 and seed 42. The [comparison script](../compare.py) needs all four model directories directly below one root. It accepts the original baseline record created before the variant field was introduced. The older capped baseline inside `runs/archive/` is excluded. To repeat the entire study, choose a new root, for example `runs/repeat`, pass `--run runs/repeat/<variant>` to each training and evaluation command, and `--runs runs/repeat` to both comparison commands. For a fresh study, evaluate the baseline along with the other networks after selection.

- `select` verifies control settings, histories, artifact hashes and saved model names, then writes `selection.json` once. It reads no test results. Validation accuracy determines the choice, with smaller parameter count and then fixed model order breaking exact ties.
- `report` verifies the decision and checks each saved evaluation against the model and manifest. It recomputes labels, class statistics, confusion counts and categorical loss from all probability rows.
- `comparison/comparison.csv` includes training seconds, validation and test accuracy, macro F1 and changes on identical images. A gain is an image misclassified by the baseline that the variant classified correctly. A loss is the reverse. The difference equals the change in correct decisions.
- `comparison/recall.csv` and `comparison/recall.png` compare the fraction correctly classified within each true class. Per-model raw confusion counts and full reports remain in `<variant>/evaluation/`.

## 4.1 Compare input resolutions

The follow-up [resolution study](resolution.md) compares a new 64 × 64 control with 128 × 128 and 160 × 160 networks. Validation selected `deep160` at epoch 12. It classified 1,962 of 2,618 test images correctly (74.94%). Run `python compare.py select --study resolution` after the three training runs and before evaluating any of them. A separate directory, `runs/resolution/`, keeps the new histories, decision, CPU timings and predictions apart from the first series. The default commands above still reproduce the four-network study.

## 5. Hand over the result

The [first series](experiments.md) selected `flip` at epoch 11 (68.91% test accuracy). The [second series](resolution.md) selected `deep160` at epoch 12 (74.94%) on the same split. The final model correctly classified 158 more images than `flip`.

The combined Slovak report is `submission/output/hand-in/Zadanie-2-CNN.pdf`. Its 31 pages include both series, the resolution experiments in sections 9.4–9.10, and the final reproduction commands. The same directory holds eight Python scripts including `benchmark.py` and seven JSON/HDF5 pairs. The [rubric](../submission/rubric.md) maps the paper to assignment items and identifies the remaining separate full-screen IDE screenshot. Keep the 13-page baseline draft, review notes and run logs outside that directory.

Follow the [standalone paper workflow](../submission/CONTEXT.md) when refreshing the report. Keep data and heavy run artifacts out of Git.

## 6. Use the classifier in the exam application

The [ONNX export and C# verification guide](export.md) describes the two runtime files, their hashes and the exact reconstruction steps. The ASP.NET Core project includes the approved bundle automatically. Keep the export scripts, ONNX graph and parity fixtures separate from the standalone assignment.
