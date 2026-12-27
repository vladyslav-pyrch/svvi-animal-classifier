"""Audit the recorded Four Shapes study and the submission copies without fitting."""

import argparse
import csv
import json
import platform
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

import shapes as s


def read(path: Path) -> dict:
    """Load a single run record from disk."""
    return json.loads(path.read_text(encoding="utf-8"))


def audit_split(data: Path) -> str:
    """Verify image hashes, ordered blocks, gaps and independence across sets."""
    identity = s.check_data(data)
    owners = {}
    with (data / "manifest.csv").open(encoding="utf-8") as file:
        records = list(csv.DictReader(file))
    counts = read(data / "split.json")["counts"]
    for name in s.CLASSES:
        rows = [r for r in records if r["class"] == name]
        expected = s.blocks(len(rows))
        vectors = np.zeros((len(rows), s.SIZE, s.SIZE), dtype=np.uint8)
        labels = []
        for i, row in enumerate(rows):
            part = row["split"]
            if int(row["frame"]) != i or part not in (expected[i], "near"):
                raise ValueError(f"Broken frame sequence in {name}")
            labels.append(part if part in s.SPLITS else "gap")
            if part in s.SPLITS:
                with Image.open(data / part / name / f"{i:04d}.png") as im:
                    vectors[i] = im
                for sha in [row["raw_sha256"], row["png_sha256"]]:
                    if owners.setdefault(sha, (name, part)) != (name, part):
                        raise ValueError("Duplicate across classes or splits.")
        if dict(Counter(r["split"] for r in rows)) != counts[name]:
            raise ValueError("Incorrect recorded counts.")
        s.exclude_neighbours(vectors, labels)
        if "near" in labels:
            raise ValueError("Near copies cross a split boundary.")
        print(name, counts[name])
    return identity


def verify_run(folder: Path, staged: Path, test, identity: str) -> tuple[str, dict]:
    """Rebuild the confusion matrix directly from filenames and staged weights."""
    name = folder.name
    meta, metrics = read(folder / "training.json"), read(folder / "metrics.json")
    history = meta["history"]
    if (meta["manifest"] != identity or meta["seed"] != s.SEED
            or meta["batch"] != s.BATCH or meta["epochs"] != s.EPOCHS
            or meta["changes"] != json.loads(json.dumps(s.VARIANTS[name]))
            or meta["best_epoch"] != np.argmax(history["val_accuracy"]) + 1
            or not all(len(v) == s.EPOCHS and np.isfinite(v).all()
                       for v in history.values()) or not meta["fit_seconds"] > 0):
        raise ValueError(f"Inconsistent study settings for {name}.")
    for suffix, key in [(".json", "architecture"), (".hdf5", "weights")]:
        for parent in (folder, staged):
            if s.digest(parent / (name + suffix)) != meta[key]:
                raise ValueError(f"Wrong submitted {key} for {name}.")
    model = s.reload_pair(staged / name)
    print(f"Loaded {name}.json + {name}.hdf5")
    print(f"Compiled: {model.optimizer.name}, {model.loss}")
    if model.count_params() != meta["parameters"]:
        raise ValueError("Parameter count differs.")
    scores = s.predict(model, test)
    previous = np.load(folder / "before.npy")
    with (folder / "predictions.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    saved = np.array([[float(r[k]) for k in s.CLASSES] for r in rows])
    np.testing.assert_allclose(scores, saved, atol=1e-5, rtol=0)
    np.testing.assert_allclose(saved, previous, atol=1e-5, rtol=0)
    np.testing.assert_array_equal(scores.argmax(1), previous.argmax(1))
    np.testing.assert_allclose(abs(saved - previous).max(), metrics["reload_error"])
    print(f"Max |delta|: {abs(scores - previous).max():.8g}")
    print((folder / "restored.txt").read_text(encoding="utf-8"))
    matrix = np.zeros((4, 4), dtype=int)
    for row, path, vector in zip(rows, test.filenames, scores, strict=True):
        truth = s.CLASSES.index(Path(path).parent.name)
        pred = int(vector.argmax())
        if (row["file"] != Path(path).as_posix() or int(row["truth"]) != truth
                or int(row["prediction"]) != pred):
            raise ValueError(f"Row alignment failed for {path}")
        matrix[truth, pred] += 1
    np.testing.assert_array_equal(matrix, metrics["matrix"])
    acc = matrix.trace() / matrix.sum()
    np.testing.assert_allclose([metrics["accuracy_score"], metrics["accuracy"]], acc)
    test.reset()
    np.testing.assert_allclose(model.evaluate(test, verbose=0),
                               [metrics["loss"], acc], atol=1e-5)
    for i, key in enumerate(s.CLASSES):
        example = read(folder / f"{key}.json")
        idx = int(np.flatnonzero(test.classes == i)[0])
        if (Path(example["file"]).as_posix() != rows[idx]["file"]
                or example["index"] != scores[idx].argmax()
                or example["name"] != s.NAMES[example["index"]]):
            raise ValueError(f"Incorrect example for {key}")
        np.testing.assert_allclose(example["scores"], scores[idx], atol=1e-5)
        with Image.open(folder / f"{key}.png") as overlay:
            overlay.verify()
    line = (f"{name:<16} {meta['parameters']:>8} {meta['best_epoch']:>6} "
            f"{meta['fit_seconds']:>8.2f} {matrix.trace():>6}/{matrix.sum()} "
            f"{100 * acc:>7.2f}% {metrics['loss']:>9.6f}")
    errors = [r["file"] for r in rows if r["truth"] != r["prediction"]]
    return line, {**meta, **metrics, "errors": errors}


def main() -> None:
    """Check all four pairs, then print a compact comparison for the paper."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", type=Path, help="Write a new audited results file")
    parser.add_argument("--root", type=Path, default=s.ROOT, help="Study data and runs")
    args = parser.parse_args()

    import tensorflow as tf

    tf.config.threading.set_intra_op_parallelism_threads(6)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    root = args.root.resolve()
    data = root / "data" / "prepared"
    staged = root / "output" / "hand-in"
    if s.digest(staged / "shapes.py") != s.digest(s.ROOT / "shapes.py"):
        raise ValueError("Source copy differs.")
    identity = audit_split(data)
    test = s.directory(data / "test")
    evidence = read(data / "split.json")
    evidence["source_sha256"] = s.digest(staged / "shapes.py")
    evidence["runs"] = {}
    lines = []
    for name in s.VARIANTS:
        line, record = verify_run(root / "runs" / name, staged, test, identity)
        lines.append(line)
        evidence["runs"][name] = record
    if args.record:
        if args.record.exists():
            raise FileExistsError("Choose a new results filename.")
        evidence["environment"] = (f"{platform.system()} {platform.machine()}, "
                                   f"CPython {platform.python_version()}, "
                                   f"{platform.processor()}, 6 intra-op threads, "
                                   "1 inter-op thread")
        s.write_json(args.record, evidence)
    else:
        published = read(root / "results.json")
        published.pop("environment")
        if evidence != published:
            raise ValueError("The published results differ from the audited runs.")
    print("Model              Params  Epoch  Fit (s)     Correct    Test    Loss")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
