"""Train only on generated pixels. Never consume a student's dataset or saved models."""

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "model"))
import cnn
import evaluate
import prepare
import train


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.data = cls.root / "prepared"
        cls.run_dir = cls.root / "smoke"
        for index, key in enumerate(prepare.LABELS):
            folder = cls.root / "raw" / key
            folder.mkdir(parents=True)
            # One larger class exercises unequal counts and partial final batches.
            for number in range(15 if key == "scoiattolo" else 4):
                Image.new("RGB", (11, 6), (255, index, number)).save(folder / f"{number}.png")
        prepare.prepare(cls.root / "raw", cls.data, seed=42)

    def test_generator_matches_manifest_and_scales_rgb_exactly_once(self):
        test = cnn.load_split(self.data, "test", 4)
        self.assertFalse(test.shuffle)
        self.assertEqual(test.class_indices, prepare.INDICES)
        images, labels = test[0]
        self.assertEqual(images.shape, (4, 64, 64, 3))
        np.testing.assert_array_equal(labels, np.eye(10)[:4])
        np.testing.assert_allclose(images[:, 0, 0, 0], 1)
        np.testing.assert_allclose(images[:, 0, 0, 1], np.arange(4) / 255)
        single = cnn.read_image(self.data / "test" / test.filenames[0])
        np.testing.assert_allclose(single[0], images[0], atol=1e-7)

    def test_network_has_ten_categorical_outputs(self):
        model = cnn.build_model()
        self.assertEqual(model.input_shape, (None, 64, 64, 3))
        self.assertEqual(model.output_shape, (None, 10))
        self.assertEqual(model.loss, "categorical_crossentropy")
        self.assertEqual(model.layers[-1].activation.__name__, "softmax")

    def test_training_arrays_retain_every_example_from_the_larger_class(self):
        images, labels = train.arrays(self.data, "train", batch_size=8)
        self.assertEqual(images.shape, (29, 64, 64, 3))
        np.testing.assert_array_equal(labels.sum(axis=0), [2] * 9 + [11])
        np.testing.assert_array_equal(labels.sum(axis=1), np.ones(29))

    def test_refuses_to_replace_a_run(self):
        with self.assertRaises(FileExistsError):
            train.train(self.data, self.data, epochs=1, batch_size=8)

    def test_metrics_keep_truth_on_rows_and_predictions_on_columns(self):
        labels = np.arange(10)
        scores = np.eye(10)
        scores[2] = scores[1]
        result = evaluate.metrics(labels, scores, 0.9)
        self.assertEqual(result["correct"], 9)
        self.assertEqual(result["confusion"][2][1], 1)
        self.assertEqual(result["confusion"][1][2], 0)
        self.assertEqual(result["report"]["elefante"]["recall"], 0)
        self.assertEqual(result["report"]["cavallo"]["precision"], 0.5)

    def test_rejects_bad_scores_missing_rows_and_mismatched_accuracy(self):
        scores = np.eye(10)
        for bad in (scores[:-1], scores[:, :-1], scores * np.nan, scores * 2, -scores):
            with self.subTest(shape=bad.shape), self.assertRaises(ValueError):
                evaluate.metrics(np.arange(10), bad, 1)
        with self.assertRaisesRegex(ValueError, "accuracy"):
            evaluate.metrics(np.arange(10), scores, 0.5)

    def test_loader_rejects_misaligned_manifest(self):
        path = self.data / "manifest.csv"
        original = path.read_bytes()
        try:
            path.write_bytes(original.replace(b"test,0,cane,", b"test,1,cane,"))
            with self.assertRaisesRegex(ValueError, "manifest"):
                cnn.load_split(self.data, "test", 4)
        finally:
            path.write_bytes(original)

    def test_tiny_run_reloads_and_matches_saved_validation_predictions(self):
        train.train(self.data, self.run_dir, epochs=1, batch_size=8)
        meta = json.loads((self.run_dir / "training.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["best_epoch"], 1)
        self.assertEqual(meta["counts"], {"train": 29, "validation": 11, "test": 11})
        self.assertTrue((self.run_dir / "smoke.json").is_file())
        self.assertTrue((self.run_dir / "smoke.hdf5").is_file())
        restored = cnn.restore(self.run_dir, meta)
        self.assertEqual(restored.loss, "categorical_crossentropy")
        self.assertLessEqual(cnn.check_reload(restored, self.data, self.run_dir), 1e-5)
        evidence = self.run_dir / "evaluation"
        result = evaluate.evaluate(self.data, self.run_dir, evidence)
        self.assertEqual(result["samples"], 11)
        np.testing.assert_array_equal(np.array(result["confusion"]).sum(axis=1), [1] * 9 + [2])
        self.assertEqual(result["report"]["scoiattolo"]["support"], 2)
        with (evidence / "predictions.csv").open(encoding="utf-8", newline="") as stream:
            predictions = list(csv.DictReader(stream))
        self.assertEqual([row["truth"] for row in predictions], [*cnn.KEYS, "scoiattolo"])
        self.assertEqual(len(list((evidence / "examples").glob("*.png"))), 10)
        with Image.open(evidence / "examples/cane.png") as annotated:
            photo_height = round(560 * 6 / 11)
            self.assertEqual(annotated.size, (560, photo_height + 70))
            self.assertEqual(annotated.getpixel((0, photo_height - 1))[0], 255)
        self.assertTrue((evidence / "check.md").read_text().startswith("pass\n"))
        with self.assertRaises(FileExistsError):
            evaluate.evaluate(self.data, self.run_dir, evidence)
        (self.run_dir / "smoke.hdf5").write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "damaged"):
            cnn.restore(self.run_dir, meta)


if __name__ == "__main__":
    unittest.main()
