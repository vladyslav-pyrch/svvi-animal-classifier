"""Freeze a validation-only choice, then reconcile ordered Animals-10 test runs."""

import argparse
import csv
import json
import math
import tempfile
from pathlib import Path

import cnn
import evaluate
import figures
import numpy as np
import prepare

STUDIES = {"assignment": cnn.VARIANTS, "resolution": tuple(cnn.RESOLUTIONS)}

# The resolution study varies only width and height in the preprocessing contract.
CONTROL_FIELDS = (
    "manifest_sha256",
    "counts",
    "class_indices",
    "labels",
    "input",
    "epochs",
    "batch_size",
    "seed",
    "python",
    "versions",
    "devices",
)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def choose(candidates: dict[str, dict], study: str = "assignment") -> str:
    """Prefer highest validation accuracy, then fewer parameters, then fixed variant order."""
    return min(
        STUDIES[study],
        key=lambda name: (
            -candidates[name]["validation_accuracy"],
            candidates[name]["parameters"],
        ),
    )


def resolution_controls(meta: dict, config: dict, name: str) -> dict:
    """Check declared and serialized geometry before allowing different input sizes."""
    height, width = cnn.input_size(name)
    settings = meta["input"].copy()
    layers = config["layers"]
    if (
        settings.pop("height") != height
        or settings.pop("width") != width
        or layers[0]["config"]["batch_shape"] != [None, height, width, 3]
    ):
        raise ValueError(f"{name}: wrong input size")
    return settings


def selection(runs: Path, study: str = "assignment") -> dict:
    """Read training evidence only. Reject incompatible controls or a stale checkpoint."""
    controls = None
    candidates = {}
    for name in STUDIES[study]:
        run = runs / name
        meta = read_json(run / "training.json")
        # The original baseline predates the variant field.
        if meta["run_id"] != name or meta.get("variant", "baseline") != name:
            raise ValueError(f"{name}: incorrect run or variant")
        values = {key: meta[key] for key in CONTROL_FIELDS}
        config = read_json(run / f"{name}.json")["config"]
        if study == "resolution":
            values["input"] = resolution_controls(meta, config, name)
            for key in ("platform", "gpu_names", "sources"):
                values[key] = meta[key]
        if controls is None:
            controls = values
        for key in controls:
            if values[key] != controls[key]:
                raise ValueError(f"{name}: different {key}")
        for file in ("history.csv", "before_reload.npy", f"{name}.json", f"{name}.hdf5"):
            if prepare.file_hash(run / file) != meta["artifacts"][file]:
                raise ValueError(f"{name}: changed {file}")
        if config["name"] != f"animals10_{name}":
            raise ValueError(f"{name}: saved architecture does not match the variant")
        history = read_rows(run / "history.csv")
        if not history or [int(r["epoch"]) for r in history] != list(range(meta["epochs"])):
            raise ValueError(f"{name}: incomplete history")
        scores = [float(r["val_accuracy"]) for r in history]
        if not all(0 <= score <= 1 for score in scores):
            raise ValueError(f"{name}: invalid validation accuracy")
        best = scores.index(max(scores))
        if best + 1 != meta["best_epoch"]:
            raise ValueError(f"{name}: wrong validation checkpoint")
        if not math.isfinite(meta["fit_seconds"]) or meta["fit_seconds"] <= 0:
            raise ValueError(f"{name}: invalid training time")
        candidates[name] = {
            "epoch": best + 1,
            "validation_accuracy": scores[best],
            "parameters": meta["parameters"],
            "fit_seconds": meta["fit_seconds"],
            "weights_sha256": meta["artifacts"][f"{name}.hdf5"],
            "training_sha256": prepare.file_hash(run / "training.json"),
        }
        if study == "resolution":
            candidates[name]["input_side"] = cnn.RESOLUTIONS[name]
    return {"selected": choose(candidates, study), "controls": controls, "candidates": candidates}


def freeze(runs: Path, study: str = "assignment") -> dict:
    """Record the validation decision once, before running the new test evaluations."""
    decision = selection(runs, study)
    with (runs / "selection.json").open("x", encoding="utf-8") as file:
        json.dump(decision, file, indent=2, allow_nan=False)
        file.write("\n")
    return decision


def checked_predictions(run: Path, expected: list[dict], decision: dict) -> tuple[dict, np.ndarray]:
    """Cross-check metrics, all ten probabilities per example and ordered test identity."""
    folder = run / "evaluation"
    saved = read_json(folder / "metrics.json")
    candidate = decision["candidates"][run.name]
    controls = decision["controls"]
    if (
        saved["manifest_sha256"] != controls["manifest_sha256"]
        or saved["class_indices"] != controls["class_indices"]
        or saved["weights_sha256"] != candidate["weights_sha256"]
        or saved["best_epoch"] != candidate["epoch"]
        or not math.isclose(
            saved["validation_accuracy"], candidate["validation_accuracy"], abs_tol=1e-6
        )
        or not 0 <= saved["max_reload_error"] <= cnn.TOLERANCE
    ):
        raise ValueError(f"{run.name}: evaluation does not match the frozen model")
    predictions = read_rows(folder / "predictions.csv")
    if [(r["path"], r["truth"]) for r in predictions] != [(r["path"], r["key"]) for r in expected]:
        raise ValueError(f"{run.name}: test paths or labels differ from the manifest")
    truth = np.array([int(r["class_index"]) for r in expected])
    scores = np.array([[float(r[key]) for key in cnn.KEYS] for r in predictions])
    calculated = evaluate.metrics(truth, scores, saved["keras_accuracy"])
    winners = scores.argmax(axis=1)
    for row, winner in zip(predictions, winners, strict=True):
        if int(row["predicted_index"]) != winner or row["prediction"] != cnn.KEYS[winner]:
            raise ValueError(f"{run.name}: incorrect predicted label")
    if any(saved[key] != value for key, value in calculated.items()):
        raise ValueError(f"{run.name}: recorded metrics disagree with test predictions")
    correct_scores = scores[np.arange(len(truth)), truth]
    if np.any(correct_scores <= 0) or not math.isclose(
        -np.log(correct_scores).mean(), saved["test_loss"], abs_tol=1e-5
    ):
        raise ValueError(f"{run.name}: inconsistent test loss")
    return saved, winners == truth


def report(data: Path, runs: Path, study: str = "assignment") -> list[dict]:
    """Compare every prediction with the study control on the same held-out image."""
    names = STUDIES[study]
    destination = runs / "comparison"
    if destination.exists():
        raise FileExistsError(f"Comparison already exists: {destination}")
    decision = read_json(runs / "selection.json")
    if decision != selection(runs, study):
        raise ValueError("Training evidence or selection has changed since the decision")
    controls = decision["controls"]
    if prepare.verify(data)["manifest_sha256"] != controls["manifest_sha256"]:
        raise ValueError("Wrong prepared split for comparison")
    expected = [r for r in read_rows(data / "manifest.csv") if r["split"] == "test"]
    rows = []
    recall = {key: {} for key in cnn.KEYS}
    for name in names:
        saved, correct = checked_predictions(runs / name, expected, decision)
        if name == names[0]:
            baseline = correct
        row = {
            "variant": name,
            "selected": name == decision["selected"],
            **decision["candidates"][name],
            "correct": saved["correct"],
            "accuracy": saved["accuracy"],
            "test_loss": saved["test_loss"],
            "macro_f1": saved["report"]["macro avg"]["f1-score"],
            "gained": int(np.count_nonzero(correct & ~baseline)),
            "lost": int(np.count_nonzero(~correct & baseline)),
        }
        rows.append(row)
        for key in cnn.KEYS:
            recall[key][name] = saved["report"][key]["recall"]
    with tempfile.TemporaryDirectory(dir=runs) as temp:
        stage = Path(temp) / "comparison"
        stage.mkdir()
        with (stage / "comparison.csv").open("w", encoding="utf-8", newline="") as file:
            table = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
            table.writeheader()
            table.writerows(rows)
        with (stage / "recall.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["class", *names])
            for key, values in recall.items():
                writer.writerow([key, *[values[name] for name in names]])
        figures.compare_recall(recall, stage / "recall.png")
        stage.rename(destination)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("select", "report"))
    parser.add_argument("--study", choices=STUDIES, default="assignment")
    parser.add_argument("--runs", type=Path)
    parser.add_argument("--data", type=Path, default=prepare.DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        runs = args.runs or (cnn.RUNS if args.study == "assignment" else cnn.RUNS / args.study)
        if args.step == "select":
            decision = freeze(runs, args.study)
            print("Selected by validation:", decision["selected"])
        else:
            for row in report(args.data, runs, args.study):
                print(
                    f"{row['variant']:9}  test {row['accuracy']:.2%}  "
                    f"macro F1 {row['macro_f1']:.4f}  fit {row['fit_seconds']:.2f} s"
                )
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Comparison failed: {error}\n")


if __name__ == "__main__":
    main()
