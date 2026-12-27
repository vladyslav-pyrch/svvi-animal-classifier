"""Offline checks for controlled Animals-10 experiments and published measurements."""

import csv
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "model"))
import benchmark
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


class StudyFixture(unittest.TestCase):
    study = "assignment"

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
        for name in compare.STUDIES[cls.study]:
            train.train(cls.data, cls.runs / name, epochs=1, batch_size=8, variant=name)
        # No test predictions exist when the network is selected.
        cls.decision = compare.freeze(cls.runs, cls.study)
        for name in compare.STUDIES[cls.study]:
            run = cls.runs / name
            evaluate.evaluate(cls.data, run, run / "evaluation")


class ExperimentTests(StudyFixture):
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


class ResolutionTests(StudyFixture):
    study = "resolution"

    def test_only_deep160_adds_an_extra_pool_before_the_dense_layer(self):
        expected = {
            "flip64": (64, 3, 3456, 496946),
            "flip128": (128, 3, 18816, 2463026),
            "deep160": (160, 4, 8192, 1214258),
        }
        self.assertEqual(list(self.decision["candidates"]), list(expected))
        self.assertEqual(cnn.VARIANTS, ("baseline", "compact", "gap", "flip"))
        for name, (side, blocks, features, count) in expected.items():
            with self.subTest(name=name):
                run = self.runs / name
                meta = compare.read_json(run / "training.json")
                model = cnn.restore(run, meta)
                self.assertEqual(model.input_shape, (None, side, side, 3))
                self.assertEqual(model.get_layer("flip").mode, "horizontal")
                self.assertEqual(model.get_layer("dense").input.shape[-1], features)
                pools = [layer for layer in model.layers if layer.name.startswith("pool")]
                self.assertEqual(len(pools), blocks)
                widths = [layer.filters for layer in model.layers if layer.name.startswith("conv")]
                self.assertEqual(widths, [24, 48, 96, 128][:blocks])
                self.assertEqual(model.count_params(), count)
                self.assertEqual(self.decision["candidates"][name]["input_side"], side)
                metrics = compare.read_json(run / "evaluation/metrics.json")
                self.assertEqual(metrics["samples"], 11)
                self.assertEqual(len(metrics["examples"]), 10)
                self.assertLessEqual(metrics["max_reload_error"], cnn.TOLERANCE)
                with Image.open(run / "evaluation/architecture.png") as drawing:
                    drawing.verify()

    def test_byte_cache_keeps_pixels_labels_and_partial_last_batch_in_order(self):
        size = (128, 128)
        cached = train.CachedBatches(self.data, "validation", 8, size, 42)
        original = cnn.load_split(self.data, "validation", 8, size)
        cached.on_epoch_begin()
        self.assertEqual(cached.images.dtype, np.uint8)
        self.assertEqual(len(cached), len(original))
        self.assertEqual(len(cached[1][0]), 3)
        for i in range(len(cached)):
            images, labels = cached[i]
            expected_images, expected_labels = original[i]
            np.testing.assert_array_equal(images, expected_images)
            np.testing.assert_array_equal(labels, expected_labels)
        single = cnn.read_image(Path(original.filepaths[0]), size)
        np.testing.assert_allclose(single[0], cached[0][0][0], atol=1e-7, rtol=0)

    def test_each_epoch_mixes_every_training_row_identically_across_sizes(self):
        a, b = [train.CachedBatches(self.data, "train", 8, (s, s), 42) for s in (128, 160)]
        for _ in range(2):
            previous = a.indices.copy()
            a.on_epoch_begin()
            b.on_epoch_begin()
            self.assertFalse(np.array_equal(a.indices, previous))
            np.testing.assert_array_equal(a.indices, b.indices)
            np.testing.assert_array_equal(np.sort(a.indices), np.arange(len(a.images)))

    def test_latency_uses_ten_validation_probes_per_repetition_and_preserves_selection(self):
        measurements = benchmark.benchmark(self.data, self.runs, repeats=2)
        self.assertEqual(self.decision, compare.read_json(self.runs / "selection.json"))
        self.assertEqual(measurements["device"], "CPU")
        self.assertEqual(measurements["batch_size"], 1)
        self.assertEqual(set(measurements["results"]), set(cnn.RESOLUTIONS))
        for result in measurements["results"].values():
            self.assertEqual(result["calls"], 20)
            self.assertGreater(result["median_ms"], 0)
            self.assertGreaterEqual(result["p95_ms"], result["median_ms"])

    def test_validation_wins_over_higher_test_scores_in_the_resolution_study(self):
        candidates = {
            k: {"validation_accuracy": 0.6, "parameters": 100, "test_accuracy": 0.9}
            for k in cnn.RESOLUTIONS
        }
        candidates["deep160"].update(validation_accuracy=0.7, test_accuracy=0.1)
        self.assertEqual(compare.choose(candidates, self.study), "deep160")
        candidates["flip128"].update(validation_accuracy=0.7, parameters=50)
        self.assertEqual(compare.choose(candidates, self.study), "flip128")

    def test_pairing_uses_matched_control_and_protects_the_frozen_decision(self):
        rows = compare.report(self.data, self.runs, self.study)
        self.assertEqual(rows[0]["variant"], "flip64")
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertEqual(row["gained"] - row["lost"], row["correct"] - rows[0]["correct"])
        with self.assertRaises(FileExistsError):
            compare.freeze(self.runs, self.study)
        self.assertEqual(
            self.decision["controls"]["manifest_sha256"], self.summary["manifest_sha256"]
        )

    def test_wrong_input_shape_cannot_be_reloaded_or_used_for_selection(self):
        run = self.runs / "flip128"
        path = run / "training.json"
        original = path.read_bytes()
        meta = json.loads(original)
        meta["input"]["width"] = 64
        with self.assertRaisesRegex(ValueError, "input size"):
            cnn.restore(run, meta)
        try:
            path.write_text(json.dumps(meta), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "input size"):
                compare.selection(self.runs, self.study)
        finally:
            path.write_bytes(original)

    def test_resolution_does_not_relax_preprocessing_or_device_controls(self):
        path = self.runs / "deep160/training.json"
        original = path.read_bytes()
        for field in ("input", "gpu_names", "seed", "manifest_sha256"):
            with self.subTest(field=field):
                meta = json.loads(original)
                if field == "input":
                    meta["input"]["interpolation"] = "nearest"
                else:
                    meta[field] = "changed"
                try:
                    path.write_text(json.dumps(meta), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, field):
                        compare.selection(self.runs, self.study)
                finally:
                    path.write_bytes(original)


class PublishedResolutionEvidenceTests(unittest.TestCase):
    """Recompute study metrics without the private run folders or source images."""

    folder = Path(cnn.__file__).parent / "docs" / "resolution"

    def test_histories_and_timings_reference_one_validation_decision(self):
        selected = compare.read_json(self.folder / "selection.json")
        original = compare.read_json(self.folder.parent / "experiments/selection.json")
        controls = selected["controls"]
        for field in ("manifest_sha256", "counts", "class_indices", "labels", "seed"):
            self.assertEqual(controls[field], original["controls"][field])
        self.assertEqual(compare.choose(selected["candidates"], "resolution"), selected["selected"])
        latency = compare.read_json(self.folder / "latency.json")
        self.assertEqual(latency["manifest_sha256"], controls["manifest_sha256"])
        # The study was recorded on Linux. Normalize checkout line endings before hashing.
        decision = (self.folder / "selection.json").read_text(encoding="utf-8")
        self.assertEqual(latency["selection_sha256"], hashlib.sha256(decision.encode()).hexdigest())
        for name, side in cnn.RESOLUTIONS.items():
            candidate = selected["candidates"][name]
            self.assertEqual(candidate["input_side"], side)
            history = compare.read_rows(self.folder / f"{name}-history.csv")
            self.assertEqual(len(history), controls["epochs"])
            scores = [float(r["val_accuracy"]) for r in history]
            self.assertEqual(scores.index(max(scores)) + 1, candidate["epoch"])
            self.assertEqual(max(scores), candidate["validation_accuracy"])
            self.assertEqual(latency["results"][name]["calls"], 200)

    def test_confusion_counts_reproduce_accuracy_f1_recall_and_paired_changes(self):
        selected = compare.read_json(self.folder / "selection.json")
        summary = compare.read_rows(self.folder / "comparison.csv")
        self.assertEqual([r["variant"] for r in summary], list(cnn.RESOLUTIONS))
        recall = compare.read_rows(self.folder / "recall.csv")
        self.assertEqual([r["class"] for r in recall], list(cnn.KEYS))
        for row in summary:
            name = row["variant"]
            candidate = selected["candidates"][name]
            self.assertEqual(row["selected"], str(name == selected["selected"]))
            self.assertEqual(row["weights_sha256"], candidate["weights_sha256"])
            self.assertEqual(float(row["validation_accuracy"]), candidate["validation_accuracy"])
            matrix = compare.read_rows(self.folder / f"{name}-confusion.csv")
            self.assertEqual([r["truth/prediction"] for r in matrix], list(cnn.KEYS))
            counts = np.array([[int(r[k]) for k in cnn.KEYS] for r in matrix])
            self.assertEqual(counts.sum(), selected["controls"]["counts"]["test"])
            self.assertEqual(counts.trace(), int(row["correct"]))
            self.assertAlmostEqual(counts.trace() / counts.sum(), float(row["accuracy"]))
            f1 = 2 * counts.diagonal() / (counts.sum(axis=0) + counts.sum(axis=1))
            self.assertAlmostEqual(f1.mean(), float(row["macro_f1"]))
            np.testing.assert_allclose(
                counts.diagonal() / counts.sum(axis=1), [float(r[name]) for r in recall]
            )
            self.assertEqual(
                int(row["gained"]) - int(row["lost"]),
                int(row["correct"]) - int(summary[0]["correct"]),
            )
