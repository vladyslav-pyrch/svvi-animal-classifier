"""Export the frozen Animals-10 deep160 checkpoint for single-image CPU inference."""

import argparse
import json
import tempfile
from pathlib import Path

import cnn
import compare
import numpy as np
import onnx
import prepare
import tensorflow as tf
import tf2onnx

ROOT = Path(__file__).resolve().parent
SELECTION = ROOT / "docs/resolution/selection.json"
VARIANT = "deep160"
RUN = cnn.RUNS / "resolution" / VARIANT
VERSION = "deep160-v1"
BUNDLE = ROOT / "bundles" / VERSION
OPSET = 17
SIZE = cnn.input_size(VARIANT)
INPUT_SHAPE = [1, *SIZE, 3]
OUTPUT_SHAPE = [1, len(cnn.KEYS)]


def selected_model(run: Path, selection: Path = SELECTION) -> tuple[tf.keras.Model, dict]:
    """Bind the architecture and trained weights to the reviewed validation decision."""
    decision = compare.read_json(selection)
    candidates = decision["candidates"]
    if (
        decision["selected"] != VARIANT
        or run.name != VARIANT
        or compare.choose(candidates, "resolution") != VARIANT
    ):
        raise ValueError(f"This export requires the selected {VARIANT} run")
    winner = candidates[VARIANT]
    if prepare.file_hash(run / "training.json") != winner["training_sha256"]:
        raise ValueError("Training record differs from the frozen selection")
    meta = compare.read_json(run / "training.json")
    # The study shares RGB settings across sizes. Restore the winner's fixed dimensions.
    controls = decision["controls"].copy()
    controls["input"] = {**controls["input"], "height": SIZE[0], "width": SIZE[1]}
    if (
        meta["variant"] != VARIANT
        or meta["run_id"] != VARIANT
        or winner["input_side"] != SIZE[0]
        or meta["artifacts"][f"{VARIANT}.hdf5"] != winner["weights_sha256"]
        or meta["best_epoch"] != winner["epoch"]
        or meta["parameters"] != winner["parameters"]
        or meta["class_indices"] != prepare.INDICES
        or meta["labels"] != prepare.LABELS
        or any(meta[k] != v for k, v in controls.items())
    ):
        raise ValueError("Wrong checkpoint, input contract or class order")
    model = cnn.restore(run, meta)
    if model.count_params() != meta["parameters"] or model.name != f"animals10_{VARIANT}":
        raise ValueError("Unexpected network")
    return model, meta


def inference_graph(model: tf.keras.Model) -> onnx.ModelProto:
    """Trace training=False and reject any stochastic operator or changed tensor signature."""
    sample = tf.reshape(tf.linspace(0.0, 1.0, np.prod(INPUT_SHAPE)), INPUT_SHAPE)
    np.testing.assert_array_equal(model.get_layer("flip")(sample, training=False), sample)
    signature = [tf.TensorSpec(INPUT_SHAPE, tf.float32, name="image")]

    @tf.function(input_signature=signature)
    def predict(image):
        return {"probabilities": model(image, training=False)}

    graph, _ = tf2onnx.convert.from_function(predict, input_signature=signature, opset=OPSET)
    onnx.checker.check_model(graph, full_check=True)
    for ports, name, shape in (
        (graph.graph.input, "image", INPUT_SHAPE),
        (graph.graph.output, "probabilities", OUTPUT_SHAPE),
    ):
        if len(ports) != 1 or ports[0].name != name:
            raise ValueError(f"Expected a single {name} port")
        tensor = ports[0].type.tensor_type
        if (
            tensor.elem_type != onnx.TensorProto.FLOAT
            or [d.dim_value for d in tensor.shape.dim] != shape
        ):
            raise ValueError(f"Incompatible {name} dtype or shape")
    operations = [node.op_type for node in graph.graph.node]
    if operations[-1] != "Softmax" or any(
        op.startswith("Random") or op == "Dropout" for op in operations
    ):
        raise ValueError("Expected deterministic inference ending in Softmax")
    return graph


def export(run: Path, destination: Path) -> None:
    """Publish a new inseparable graph/manifest pair without replacing earlier evidence."""
    if destination.exists():
        raise FileExistsError(destination)
    model, meta = selected_model(run)
    graph = inference_graph(model)
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / VERSION
        stage.mkdir()
        target = stage / "model.onnx"
        onnx.save(graph, target)
        manifest = {
            "schema": 1,
            "version": VERSION,
            "run": meta["run_id"],
            "epoch": meta["best_epoch"],
            "splitSha256": meta["manifest_sha256"],
            "weightsSha256": meta["artifacts"][f"{VARIANT}.hdf5"],
            "modelSha256": prepare.file_hash(target),
            "converter": {
                "tf2onnx": tf2onnx.__version__,
                "onnx": onnx.__version__,
                "tensorflow": tf.__version__,
                "keras": tf.keras.__version__,
                "opset": OPSET,
            },
            "input": {
                "name": "image",
                "type": "float32",
                "shape": INPUT_SHAPE,
                "layout": "NHWC",
                "dynamicAxes": [],
            },
            "output": {
                "name": "probabilities",
                "type": "float32",
                "shape": OUTPUT_SHAPE,
                "layout": "NC",
                "dynamicAxes": [],
                "meaning": "softmax",
            },
            "preprocessing": {
                "decoder": "Pillow RGB reference, SkiaSharp JPEG/PNG",
                "orientation": "stored pixels, ignore EXIF",
                "alpha": "discard without compositing",
                "resize": "Pillow bilinear, stretch full image, round to uint8 per axis",
                "scale": "RGB float32 / 255",
                "insideGraph": False,
            },
            "classes": [
                {"index": i, "key": key, "label": meta["labels"][key]}
                for i, key in enumerate(cnn.KEYS)
            ],
        }
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
        )
        stage.rename(destination)
    print("Graph SHA-256", manifest["modelSha256"])
    print("Manifest SHA-256", prepare.file_hash(destination / "manifest.json"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=RUN)
    parser.add_argument("--output", type=Path, help="New directory, defaults to RUN/export-check")
    args = parser.parse_args()
    try:
        export(args.run, args.output or args.run / "export-check")
    except (OSError, KeyError, ValueError) as error:
        parser.exit(1, f"Export failed: {error}\n")


if __name__ == "__main__":
    main()
