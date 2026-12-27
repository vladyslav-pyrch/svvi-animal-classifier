"""Check the frozen ONNX handoff and exporter without a local dataset or Keras run."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import onnx
from onnx.reference import ReferenceEvaluator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "model"))
import cnn
import compare
import export
import parity
import prepare


class ExportTests(unittest.TestCase):
    def test_only_the_frozen_deep160_checkpoint_can_be_exported(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with self.assertRaisesRegex(ValueError, "selected deep160"):
                export.selected_model(path / "flip")
            run = path / "deep160"
            run.mkdir()
            (run / "training.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Training record"):
                export.selected_model(run)
            selection = compare.read_json(export.SELECTION)
            selection["selected"] = "flip64"
            decision = path / "selection.json"
            decision.write_text(json.dumps(selection), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "selected deep160"):
                export.selected_model(run, decision)

    def test_export_rejects_an_edited_input_contract_even_with_the_original_training_record(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            run = path / "deep160"
            run.mkdir()
            evidence = export.SELECTION.parent / "deep160-training.json"
            # The frozen training record was written on Linux.
            (run / "training.json").write_bytes(evidence.read_text(encoding="utf-8").encode())
            selection = compare.read_json(export.SELECTION)
            decision = path / "selection.json"
            selection["candidates"]["deep160"]["input_side"] = 64
            decision.write_text(json.dumps(selection), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "input contract"):
                export.selected_model(run, decision)

    def test_rebuild_cannot_replace_the_approved_bundle_or_fixtures(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with self.assertRaises(FileExistsError):
                export.export(path / "missing", path)
            with self.assertRaises(FileExistsError):
                parity.generate(path / "missing", path / "bundle", path, None)

    def test_export_of_new_network_is_inference_only_on_asymmetric_pixels(self):
        cnn.keras.utils.set_random_seed(42)
        model = cnn.build_model("deep160")
        graph = export.inference_graph(model)
        x = np.linspace(0, 1, num=160 * 160 * 3, dtype="float32").reshape(1, 160, 160, 3)
        interpreter = ReferenceEvaluator(graph)
        for pixels in (x, x[:, :, ::-1].copy()):
            reference = model(pixels, training=False).numpy()
            (actual,) = interpreter.run(None, {"image": pixels})
            np.testing.assert_allclose(actual, reference, rtol=1e-4, atol=1e-5)

    def test_graph_manifest_and_selected_weights_have_a_single_identity(self):
        bundle = export.BUNDLE
        manifest = compare.read_json(bundle / "manifest.json")
        decision = compare.read_json(export.SELECTION)
        winner = decision["candidates"][decision["selected"]]
        self.assertEqual((manifest["schema"], manifest["version"]), (1, "deep160-v1"))
        self.assertEqual(manifest["run"], "deep160")
        self.assertEqual(manifest["input"]["shape"], [1, 160, 160, 3])
        self.assertEqual(manifest["output"]["shape"], [1, 10])
        self.assertEqual(manifest["run"], decision["selected"])
        self.assertEqual(manifest["epoch"], winner["epoch"])
        self.assertEqual(manifest["weightsSha256"], winner["weights_sha256"])
        self.assertEqual(manifest["splitSha256"], decision["controls"]["manifest_sha256"])
        self.assertEqual(manifest["modelSha256"], prepare.file_hash(bundle / "model.onnx"))
        expected = [
            {"index": i, "key": k, "label": prepare.LABELS[k]} for i, k in enumerate(cnn.KEYS)
        ]
        self.assertEqual(manifest["classes"], expected)
        self.assertFalse(manifest["preprocessing"]["insideGraph"])
        graph = onnx.load(bundle / "model.onnx")
        onnx.checker.check_model(graph, full_check=True)
        self.assertEqual(graph.opset_import[0].version, manifest["converter"]["opset"])
        self.assertEqual(graph.graph.node[-1].op_type, "Softmax")
        self.assertEqual(sum(node.op_type == "Conv" for node in graph.graph.node), 4)
        for field, ports, layout in (
            ("input", graph.graph.input, "NHWC"),
            ("output", graph.graph.output, "NC"),
        ):
            (port,) = ports
            tensor = port.type.tensor_type
            self.assertEqual(port.name, manifest[field]["name"])
            self.assertEqual(manifest[field]["layout"], layout)
            self.assertEqual(manifest[field]["dynamicAxes"], [])
            self.assertEqual(tensor.elem_type, onnx.TensorProto.FLOAT)
            self.assertEqual([d.dim_value for d in tensor.shape.dim], manifest[field]["shape"])

    def test_portable_cases_match_keras_preprocessing_and_cover_every_output(self):
        folder = parity.FIXTURES
        evidence = compare.read_json(folder / "cases.json")
        self.assertEqual(
            evidence["manifestSha256"], prepare.file_hash(export.BUNDLE / "manifest.json")
        )
        tensors = {}
        for case in evidence["cases"]:
            image = folder / case["image"]
            tensor = image.with_suffix(".f32")
            self.assertEqual(case["imageSha256"], prepare.file_hash(image))
            self.assertEqual(case["tensorSha256"], prepare.file_hash(tensor))
            x = np.fromfile(tensor, dtype="<f4").reshape(1, 160, 160, 3)
            np.testing.assert_array_equal(x, cnn.read_image(image, (160, 160)))
            tensors[image.stem] = x
            scores = case["scores"]
            self.assertEqual(len(scores), 10)
            self.assertAlmostEqual(sum(scores), 1.0, places=5)
            self.assertEqual(cnn.KEYS[np.argmax(scores)], case["key"])
            if image.stem in cnn.KEYS:
                self.assertEqual(image.stem, case["key"])
                self.assertGreater(np.diff(sorted(scores)[-2:])[0], 0.05)
        self.assertTrue(set(cnn.KEYS).issubset(tensors))
        np.testing.assert_array_equal(tensors["cane"][:, :, ::-1], tensors["mirrored"])
        self.assertFalse(np.array_equal(tensors["cane"], tensors["mirrored"]))
