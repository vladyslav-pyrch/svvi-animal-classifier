"""Reload a frozen CNN and evaluate it against the complete, ordered test split."""

import argparse
import csv
import json
import tempfile
from pathlib import Path

import cnn
import figures
import numpy as np
import prepare
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from tensorflow import keras


def metrics(truth: np.ndarray, scores: np.ndarray, keras_accuracy: float) -> dict:
    """Cross-check two accuracy calculations, class supports and the confusion matrix."""
    classes = np.arange(len(cnn.KEYS))
    if (
        truth.ndim != 1
        or not np.array_equal(np.unique(truth), classes)
        or scores.shape != (len(truth), len(classes))
        or not np.isfinite(scores).all()
        or scores.min() < 0
        or scores.max() > 1
        or not np.allclose(scores.sum(axis=1), 1, atol=1e-5, rtol=0)
    ):
        raise ValueError("Invalid prediction shape, class coverage or probability values")
    predicted = scores.argmax(axis=1)
    accuracy = accuracy_score(truth, predicted)
    matrix = confusion_matrix(truth, predicted, labels=classes)
    report = classification_report(
        truth, predicted, labels=classes, target_names=cnn.KEYS, output_dict=True, zero_division=0
    )
    support = [report[key]["support"] for key in cnn.KEYS]
    if (
        not np.isclose(accuracy, keras_accuracy, atol=1e-6, rtol=0)
        or not np.array_equal(matrix.sum(axis=1), support)
        or matrix.trace() != np.count_nonzero(truth == predicted)
    ):
        raise ValueError("Inconsistent accuracy, matrix or per-class support")
    return {
        "samples": len(truth),
        "correct": int(matrix.trace()),
        "accuracy": float(accuracy),
        "keras_accuracy": float(keras_accuracy),
        "confusion": matrix.tolist(),
        "report": report,
    }


def save_predictions(out: Path, test, scores: np.ndarray) -> None:
    """Write all probabilities, keeping the manifest's filename and class order."""
    indices = scores.argmax(axis=1)
    with (out / "predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["path", "truth", "predicted_index", "prediction", *cnn.KEYS])
        for i, name in enumerate(test.filenames):
            predicted = int(indices[i])
            writer.writerow(
                [
                    f"test/{Path(name).as_posix()}",
                    cnn.KEYS[test.classes[i]],
                    predicted,
                    cnn.KEYS[predicted],
                    *scores[i],
                ]
            )
    print("predict(test_set), first three rows:\n", scores[:3])
    print("argmax indices:", indices[:3])


def individual_predictions(model: keras.Model, test, scores: np.ndarray, out: Path) -> list:
    """Predict the first test image of each class separately, including mistakes."""
    examples = []
    folder = out / "examples"
    folder.mkdir()
    for index, key in enumerate(cnn.KEYS):
        row = int(np.flatnonzero(test.classes == index)[0])
        source = Path(test.filepaths[row])
        single = model.predict(cnn.read_image(source, model.input_shape[1:3]), verbose=0)[0]
        winner = int(single.argmax())
        if winner != scores[row].argmax() or not np.allclose(
            single, scores[row], atol=cnn.TOLERANCE, rtol=0
        ):
            raise ValueError(f"Single-image prediction differs from batch for {key}")
        predicted = cnn.KEYS[winner]
        print(f"{key} -> {predicted} ({prepare.LABELS[predicted]})", single)
        figures.overlay(source, key, predicted, float(single[winner]), folder / f"{key}.png")
        examples.append(
            {
                "path": f"test/{key}/{source.name}",
                "truth": key,
                "prediction": predicted,
                "predicted_index": winner,
                "scores": single.tolist(),
            }
        )
    return examples


def evaluate(data: Path, run: Path, output: Path) -> dict:
    """Reject stale data and wrong checkpoints before opening the test iterator."""
    if output.exists():
        raise FileExistsError(f"Evaluation already exists: {output}. Choose a new --output.")
    summary = prepare.verify(data)
    meta = json.loads((run / "training.json").read_text(encoding="utf-8"))
    if (
        summary["manifest_sha256"] != meta["manifest_sha256"]
        or summary["class_indices"] != meta["class_indices"]
        or summary["labels"] != meta["labels"]
        or summary["totals"] != meta["counts"]
    ):
        raise ValueError("Training and evaluation data or class mappings differ")
    for filename in ("before_reload.npy", "history.csv"):
        if prepare.file_hash(run / filename) != meta["artifacts"][filename]:
            raise ValueError(f"Damaged training evidence: {filename}")
    model = cnn.restore(run, meta)
    error = cnn.check_reload(model, data, run)
    print(f"Reloaded {run.name}.json and {run.name}.hdf5, recompiled, max error: {error:.8g}")
    with (run / "history.csv").open(encoding="utf-8", newline="") as stream:
        history = [
            {key: float(value) for key, value in row.items()} for row in csv.DictReader(stream)
        ]
    best = int(np.argmax([r["val_accuracy"] for r in history]))
    size = model.input_shape[1:3]
    validation = cnn.load_split(data, "validation", meta["batch_size"], size)
    valid = model.evaluate(validation, verbose=0, return_dict=True)
    if (
        len(history) != meta["epochs"]
        or best + 1 != meta["best_epoch"]
        or not np.isclose(valid["accuracy"], history[best]["val_accuracy"], atol=1e-6, rtol=0)
    ):
        raise ValueError("Restored validation accuracy does not match the chosen epoch")

    test = cnn.load_split(data, "test", meta["batch_size"], size)
    print("test class_indices:", test.class_indices)
    test_scores = model.evaluate(test, verbose=0, return_dict=True)
    test.reset()
    scores = model.predict(test, verbose=0)
    result = metrics(test.classes, scores, test_scores["accuracy"])
    if not np.isfinite(test_scores["loss"]):
        raise ValueError("Non-finite test loss")
    result.update(
        test_loss=float(test_scores["loss"]),
        max_reload_error=error,
        validation_accuracy=float(valid["accuracy"]),
        best_epoch=best + 1,
        class_indices=test.class_indices,
        manifest_sha256=meta["manifest_sha256"],
        weights_sha256=meta["artifacts"][f"{run.name}.hdf5"],
    )
    print(f"Test loss: {result['test_loss']:.6f}, accuracy: {result['accuracy']:.6f}")
    report = classification_report(
        test.classes, scores.argmax(axis=1), target_names=cnn.KEYS, digits=4, zero_division=0
    )
    print(report)
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        out = Path(temp) / "evaluation"
        out.mkdir()
        cnn.save_summary(model, out / "reloaded-summary.txt")
        save_predictions(out, test, scores)
        (out / "classification.txt").write_text(report, encoding="utf-8")
        with (out / "confusion.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["truth/prediction", *cnn.KEYS])
            for key, counts in zip(cnn.KEYS, result["confusion"], strict=True):
                writer.writerow([key, *counts])
        result["examples"] = individual_predictions(model, test, scores, out)
        figures.curves(history, best, out / "history.png")
        figures.matrix(np.array(result["confusion"]), out / "confusion.png")
        figures.network(model, out / "architecture.png")
        (out / "metrics.json").write_text(
            json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        (out / "check.md").write_text(
            f"pass\nVerified reload, validation epoch, {len(scores)} test rows, ten individual "
            f"predictions and all class supports. Manifest {meta['manifest_sha256']}\n",
            encoding="utf-8",
        )
        out.rename(output)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=prepare.DEFAULT_OUTPUT)
    parser.add_argument("--run", type=Path, default=cnn.RUNS / "baseline")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        evaluate(args.data, args.run, args.output or args.run / "evaluation")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Evaluation failed: {error}\n")


if __name__ == "__main__":
    main()
