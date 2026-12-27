"""Shared input, architecture and persistence contracts for the Animals-10 CNN studies."""

import csv
from pathlib import Path

import numpy as np
import prepare
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras.preprocessing.image import DirectoryIterator, ImageDataGenerator

SIZE = (64, 64)
KEYS = tuple(prepare.INDICES)
RUNS = Path(__file__).resolve().parent / "runs"
TOLERANCE = 1e-5
# The original assignment and its frozen ONNX selection always use these four runs.
VARIANTS = ("baseline", "compact", "gap", "flip")
RESOLUTIONS = {"flip64": 64, "flip128": 128, "deep160": 160}
TRAINABLE = (*VARIANTS, *RESOLUTIONS)


def input_size(variant: str) -> tuple[int, int]:
    """Bind the input dimensions to the study arm, including the 64 px control."""
    if variant in VARIANTS:
        return SIZE
    if variant not in RESOLUTIONS:
        raise ValueError(f"Unknown CNN variant: {variant}")
    side = RESOLUTIONS[variant]
    return (side, side)


def load_split(
    data: Path, split: str, batch_size: int, size: tuple[int, int] = SIZE
) -> DirectoryIterator:
    """Return ordered float32 RGB batches in [0,1] and ten one-hot targets per image."""
    if split not in prepare.SPLITS:
        raise ValueError(f"Unknown split: {split}")
    loader = ImageDataGenerator(rescale=1.0 / 255).flow_from_directory(
        data / split,
        target_size=size,
        color_mode="rgb",
        interpolation="bilinear",
        classes=list(KEYS),
        class_mode="categorical",
        shuffle=False,
        batch_size=batch_size,
    )
    with (data / "manifest.csv").open(encoding="utf-8", newline="") as stream:
        expected = [
            (r["path"], int(r["class_index"]))
            for r in csv.DictReader(stream)
            if r["split"] == split
        ]
    actual = [
        (f"{split}/{Path(name).as_posix()}", int(label))
        for name, label in zip(loader.filenames, loader.classes, strict=True)
    ]
    if loader.class_indices != prepare.INDICES or not expected or actual != expected:
        raise ValueError(f"{split} filenames or class indices differ from the manifest")
    return loader


def read_image(path: Path, size: tuple[int, int] = SIZE) -> np.ndarray:
    """Apply the directory loader's RGB conversion, bilinear resize and single scaling."""
    with keras.utils.load_img(
        path, color_mode="rgb", target_size=size, interpolation="bilinear"
    ) as img:
        return keras.utils.img_to_array(img, dtype="float32")[None, ...] / 255.0


def compile_model(model: keras.Model) -> None:
    """Use one cross-entropy term per ten-class distribution."""
    # Keep one float32 path for batch/single-image checks on small CUDA devices.
    resolution_run = model.name in {f"animals10_{name}" for name in RESOLUTIONS}
    if resolution_run:
        tf.config.experimental.enable_tensor_float_32_execution(False)
    model.compile(
        jit_compile=False if resolution_run else "auto",
        optimizer=keras.optimizers.Adam(learning_rate=0.001),
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )


def build_model(variant: str = "baseline", seed: int = 42) -> keras.Model:
    """Build a fresh assignment model or a named arm of the resolution study."""
    size = input_size(variant)
    model = keras.Sequential(name=f"animals10_{variant}")
    model.add(keras.Input(shape=(*size, 3), name="image"))
    if variant == "flip" or variant in RESOLUTIONS:
        # Keras disables this transformation for validation, predict and evaluate.
        model.add(keras.layers.RandomFlip("horizontal", seed=seed, name="flip"))
    widths = (16, 32, 64) if variant == "compact" else (24, 48, 96)
    if variant == "deep160":
        # A fourth pool reduces the 18 × 18 grid to 8 × 8 before flattening.
        widths = (*widths, 128)
    for number, filters in enumerate(widths, 1):
        model.add(keras.layers.Conv2D(filters, 3, use_bias=False, name=f"conv{number}"))
        model.add(keras.layers.BatchNormalization(momentum=0.9, name=f"bn{number}"))
        model.add(keras.layers.ReLU(name=f"relu{number}"))
        model.add(keras.layers.MaxPooling2D(2, name=f"pool{number}"))
    if variant == "gap":
        model.add(keras.layers.GlobalAveragePooling2D(name="gap"))
    else:
        model.add(keras.layers.Flatten(name="flatten"))
    model.add(keras.layers.Dropout(0.4, name="dropout"))
    model.add(keras.layers.Dense(128, activation="relu", name="dense"))
    model.add(keras.layers.Dense(len(KEYS), activation="softmax", name="probabilities"))
    compile_model(model)
    return model


def save_summary(model: keras.Model, path: Path) -> None:
    """Retain the actual Keras layer summary as UTF-8 evidence."""
    lines = []
    model.summary(print_fn=lines.append, line_length=76)
    text = "\n".join(lines)
    print(text)
    path.write_text(text + "\n", encoding="utf-8")


def validation_probes(data: Path, size: tuple[int, int] = SIZE) -> np.ndarray:
    """Use the first validation sample of every class for persistence checks."""
    paths = [min((data / "validation" / key).iterdir()) for key in KEYS]
    return np.concatenate([read_image(path, size) for path in paths])


def restore(run: Path, meta: dict) -> keras.Model:
    """Reconstruct a fresh network from its JSON and HDF5 pair, then recompile."""
    config = run / f"{run.name}.json"
    weights = run / f"{run.name}.hdf5"
    for path in (config, weights):
        if prepare.file_hash(path) != meta["artifacts"][path.name]:
            raise ValueError(f"Wrong or damaged model artifact: {path.name}")
    model = keras.models.model_from_json(config.read_text(encoding="utf-8"))
    size = input_size(meta.get("variant", "baseline"))
    if (
        model.input_shape[1:] != (*size, 3)
        or (meta["input"]["height"], meta["input"]["width"]) != size
    ):
        raise ValueError("Saved model input size differs from the training variant")
    model.load_weights(weights)
    compile_model(model)
    return model


def check_reload(model: keras.Model, data: Path, run: Path) -> float:
    """Reject drift in any of 100 validation scores or in a winning class."""
    reference = np.load(run / "before_reload.npy", allow_pickle=False)
    probes = validation_probes(data, model.input_shape[1:3])
    actual = model(probes, training=False).numpy()
    if (
        reference.shape != (len(KEYS), len(KEYS))
        or not np.allclose(reference, actual, rtol=0, atol=TOLERANCE)
        or not np.array_equal(reference.argmax(axis=1), actual.argmax(axis=1))
    ):
        raise ValueError("Reloaded model disagrees with saved validation predictions")
    return float(np.max(np.abs(actual - reference)))
