"""Offline checks for controlled Animals-10 experiments on generated images."""

import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "model"))
import cnn
import compare
import evaluate
import prepare
import train


class ArchitectureTests(unittest.TestCase):
    def test_only_the_requested_change_is_active(self):
        for name in ("baseline", "compact", "gap", "flip"):
            with self.subTest(name=name):
                model = cnn.build_model(variant=name)
                widths = [16, 32, 64] if name == "compact" else [24, 48, 96]
                self.assertEqual(model.name, f"animals10_{name}")
                self.assertEqual([model.get_layer(f"conv{i}").filters for i in (1, 2, 3)], widths)
                self.assertEqual(model.get_layer("dense").units, 128)
                self.assertEqual(model.get_layer("dropout").rate, 0.4)
                self.assertEqual(model.output_shape, (None, 10))
                self.assertEqual(model.layers[-1].activation.__name__, "softmax")
                self.assertEqual(model.loss, "categorical_crossentropy")
                layers = [layer.name for layer in model.layers]
                self.assertEqual("flip" in layers, name == "flip")
                self.assertEqual("gap" in layers, name == "gap")
                self.assertEqual("flatten" in layers, name != "gap")
                length = 96 if name == "gap" else 36 * widths[-1]
                self.assertEqual(model.get_layer("dense").input.shape[-1], length)

    def test_flip_is_horizontal_and_only_active_during_training(self):
        flip = cnn.build_model(variant="flip").get_layer("flip")
        self.assertEqual(flip.mode, "horizontal")
        images = np.arange(32 * 3 * 4 * 3, dtype="float32").reshape(32, 3, 4, 3)
        np.testing.assert_array_equal(flip(images, training=False), images)
        transformed = flip(images, training=True).numpy()
        unchanged = np.all(transformed == images, axis=(1, 2, 3))
        mirrored = np.all(transformed == images[:, :, ::-1], axis=(1, 2, 3))
        self.assertTrue(np.all(unchanged | mirrored))
        self.assertTrue(unchanged.any() and mirrored.any())

    def test_unknown_variant_fails_before_creating_a_run(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "unknown"
            with self.assertRaisesRegex(ValueError, "variant"):
                train.train(Path(temp), path, variant="unknown")
            self.assertFalse(path.exists())


class SelectionTests(unittest.TestCase):
    def test_validation_beats_test_then_fewer_parameters_then_fixed_order(self):
        candidates = {
            k: {"validation_accuracy": 0.6, "parameters": 100, "test_accuracy": 0.9}
            for k in cnn.VARIANTS
        }
        candidates["flip"].update(validation_accuracy=0.7, test_accuracy=0.1)
        self.assertEqual(compare.choose(candidates), "flip")
        candidates["gap"].update(validation_accuracy=0.7, parameters=50)
        self.assertEqual(compare.choose(candidates), "gap")
        candidates["baseline"].update(validation_accuracy=0.7, parameters=50)
        self.assertEqual(compare.choose(candidates), "baseline")


class ExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.data = cls.root / "prepared"
        cls.runs = cls.root / "runs"
        for index, key in enumerate(cnn.KEYS):
            folder = cls.root / "raw" / key
            folder.mkdir(parents=True)
            for n in range(15 if index == 0 else 4):
                Image.new("RGB", (10, 7), (index * 24, n * 12, 150)).save(folder / f"{n}.png")
        cls.summary = prepare.prepare(cls.root / "raw", cls.data, seed=42)
        for name in cnn.VARIANTS:
            train.train(cls.data, cls.runs / name, epochs=1, batch_size=8, variant=name)
        # No test predictions exist when the network is selected.
        cls.decision = compare.freeze(cls.runs)
        for name in cnn.VARIANTS:
            run = cls.runs / name
            evaluate.evaluate(cls.data, run, run / "evaluation")

    def test_each_variant_trains_and_reloads_on_the_same_uneven_split(self):
        for name in cnn.VARIANTS:
            with self.subTest(name=name):
                run = self.runs / name
                meta = compare.read_json(run / "training.json")
                self.assertEqual(meta["variant"], name)
                self.assertEqual(meta["manifest_sha256"], self.summary["manifest_sha256"])
                config = compare.read_json(run / f"{name}.json")
                self.assertEqual(config["config"]["name"], f"animals10_{name}")
                out = run / "evaluation"
                metrics = compare.read_json(out / "metrics.json")
                self.assertLessEqual(metrics["max_reload_error"], cnn.TOLERANCE)
                self.assertEqual(metrics["samples"], 11)
                self.assertEqual(metrics["weights_sha256"], meta["artifacts"][f"{name}.hdf5"])
                self.assertEqual(len(metrics["examples"]), 10)
                self.assertEqual(
                    (out / "reloaded-summary.txt").read_bytes(),
                    (run / "summary.txt").read_bytes(),
                )
                for filename in ("history.png", "confusion.png", "architecture.png"):
                    with Image.open(out / filename) as figure:
                        figure.verify()

    def test_paired_comparison_uses_the_frozen_winner_and_reconciles_every_gain_and_loss(self):
        rows = compare.report(self.data, self.runs)
        self.assertEqual([r["variant"] for r in rows], list(cnn.VARIANTS))
        self.assertEqual([r["variant"] for r in rows if r["selected"]], [self.decision["selected"]])
        for row in rows:
            self.assertEqual(row["gained"] - row["lost"], row["correct"] - rows[0]["correct"])
        folder = self.runs / "comparison"
        self.assertEqual(len(compare.read_rows(folder / "comparison.csv")), 4)
        self.assertEqual(
            [r["class"] for r in compare.read_rows(folder / "recall.csv")], list(cnn.KEYS)
        )
        with Image.open(folder / "recall.png") as figure:
            figure.verify()
        with self.assertRaises(FileExistsError):
            compare.freeze(self.runs)
        with self.assertRaises(FileExistsError):
            compare.report(self.data, self.runs)

    def test_rejects_mixed_seeds_and_tampered_selection(self):
        with tempfile.TemporaryDirectory() as temp:
            runs = Path(temp) / "runs"
            shutil.copytree(self.runs, runs, ignore=shutil.ignore_patterns("comparison"))
            file = runs / "gap/training.json"
            original = file.read_bytes()
            meta = json.loads(original)
            for field, value in (("seed", 7), ("manifest_sha256", "wrong"), ("batch_size", 4)):
                with self.subTest(field=field):
                    file.write_text(json.dumps({**meta, field: value}), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, field):
                        compare.selection(runs)
            file.write_bytes(original)
            (runs / "selection.json").write_text(
                json.dumps({**self.decision, "selected": "wrong"}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "selection"):
                compare.report(self.data, runs)
            self.assertFalse((runs / "comparison").exists())

    def test_wrong_test_order_or_misreported_accuracy_blocks_comparison(self):
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp) / "flip"
            folder = run / "evaluation"
            shutil.copytree(self.runs / "flip/evaluation", folder)
            expected = [
                r for r in compare.read_rows(self.data / "manifest.csv") if r["split"] == "test"
            ]
            predictions = folder / "predictions.csv"
            original = predictions.read_bytes()
            records = compare.read_rows(predictions)
            with predictions.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(reversed(records))
            with self.assertRaisesRegex(ValueError, "test paths"):
                compare.checked_predictions(run, expected, self.decision)
            predictions.write_bytes(original)
            metrics = folder / "metrics.json"
            saved = compare.read_json(metrics)
            saved["accuracy"] += 0.1
            metrics.write_text(json.dumps(saved), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "recorded metrics"):
                compare.checked_predictions(run, expected, self.decision)
