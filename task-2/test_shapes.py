"""Offline contract tests using synthetic frames and small CPU networks."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

import shapes as s


class FrameTests(unittest.TestCase):
    def test_bad_offline_archive_fails_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "four-shapes.zip").write_bytes(b"not the dataset")
            with self.assertRaisesRegex(ValueError, "checksum"):
                s.download(root)

    def test_numeric_blocks_have_exact_gaps_and_equal_holdouts(self):
        for size in (3720, 3765, 120):
            labels = s.blocks(size)
            self.assertEqual(len(labels), size)
            self.assertEqual(labels, s.blocks(size))
            self.assertEqual(labels.count("gap"), 32)
            n = round((size - 32) / 10)
            self.assertEqual(labels, ["train"] * (size - 32 - 2 * n)
                             + ["gap"] * 16 + ["validation"] * n
                             + ["gap"] * 16 + ["test"] * n)
        with self.assertRaises(ValueError):
            s.blocks(32)

    def test_near_copies_and_repeated_frames_cannot_cross_blocks(self):
        x = np.zeros((6, 64, 64), np.uint8)
        x[1, 0, :4] = 255
        x[2] = 128
        x[3] = 128
        x[4, 0, :5] = 255
        labels = ["train", "validation", "validation", "test", "test", "test"]
        s.exclude_neighbours(x, labels)
        self.assertEqual(labels, ["train", "near", "validation", "near", "test", "near"])

    def test_exclusion_must_not_empty_an_entire_class(self):
        with self.assertRaisesRegex(ValueError, "independent"):
            s.exclude_neighbours(np.zeros((3, 64, 64), np.uint8), list(s.SPLITS))


class NetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tensorflow as tf

        tf.keras.utils.set_random_seed(42)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        for i, label in enumerate(s.CLASSES):
            (cls.root / label).mkdir()
            for j in (10, 2):
                image = Image.new("L", (64, 64), 50 * i + j)
                image.save(cls.root / label / f"{j:04d}.png")
        cls.test = s.directory(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_generator_preserves_numeric_order_labels_and_single_scaling(self):
        x, y = s.arrays(self.test)
        self.assertFalse(self.test.shuffle)
        self.assertEqual(self.test.class_mode, "categorical")
        self.assertEqual(self.test.class_indices, dict(zip(s.CLASSES, range(4))))
        self.assertEqual(x.shape, (8, 64, 64, 1))
        self.assertEqual(y.shape, (8, 4))
        np.testing.assert_array_equal(y.argmax(1), np.repeat(range(4), 2))
        np.testing.assert_allclose(x[:, 0, 0, 0] * 255,
                                   [2, 10, 52, 60, 102, 110, 152, 160])

    def test_each_experiment_changes_only_its_declared_setting(self):
        expected = [(16, 32, 3, 64, 406532), (8, 16, 3, 64, 202276),
                    (16, 32, 5, 64, 359684), (16, 32, 3, 32, 205668)]
        for changes, reference in zip(s.VARIANTS.values(), expected, strict=True):
            model = s.network(**changes)
            a, _, b, _, _, dense, final = model.layers
            self.assertEqual((a.filters, b.filters, a.kernel_size[0], dense.units,
                              model.count_params()), reference)
            self.assertEqual(a.kernel_size, b.kernel_size)
            self.assertEqual(final.units, 4)
            self.assertEqual(final.activation.__name__, "softmax")
            self.assertEqual(model.loss, "categorical_crossentropy")

    def test_tied_validation_accuracy_restores_first_weights(self):
        class Tie:
            def fit(self, *args, **kwargs):
                cb = kwargs["callbacks"][0]
                cb.set_model(self)
                for self.step in range(3):
                    cb.on_epoch_end(self.step, {"val_accuracy": [0.5, 1, 1][self.step]})
                self.history = {}
                return self

            def get_weights(self):
                return self.step

            def set_weights(self, weights):
                self.chosen = weights

        fake = Tie()
        _, epoch, _ = s.train(fake, (), ())
        self.assertEqual((epoch, fake.chosen), (2, 1))

    def test_prediction_rejects_reordering_malformed_and_non_finite_scores(self):
        model = s.network()
        with patch.object(self.test, "shuffle", True), self.assertRaises(ValueError):
            s.predict(model, self.test)
        for bad in [np.zeros((8, 3)), np.zeros((8, 4)), np.full((8, 4), np.nan)]:
            with patch.object(model, "predict", return_value=bad):
                with self.assertRaisesRegex(ValueError, "normalized"):
                    s.predict(model, self.test)

    def test_training_saving_and_reload_preserve_scores_and_reject_wrong_pair(self):
        data = s.arrays(self.test)
        model = s.network()
        with patch.object(s, "EPOCHS", 1):
            s.train(model, data, data)
        before = s.predict(model, self.test)
        self.assertEqual(before.shape, (8, 4))
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base"
            other = Path(tmp) / "other"
            base.mkdir()
            other.mkdir()
            s.save(model, base)
            restored = s.reload_pair(base / "base")
            self.assertIsNot(model, restored)
            metrics = s.evaluate(restored, self.test, before, base)
            self.assertLessEqual(metrics["reload_error"], 1e-5)
            self.assertEqual(np.sum(metrics["matrix"]), 8)
            self.assertTrue(all((base / f"{key}.png").exists() for key in s.CLASSES))
            s.save(s.network(units=32), other)
            shutil.copyfile(other / "other.hdf5", base / "base.hdf5")
            with self.assertRaises(ValueError):
                s.reload_pair(base / "base")


if __name__ == "__main__":
    unittest.main()
