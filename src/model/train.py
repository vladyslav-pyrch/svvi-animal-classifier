"""Train one Animals-10 CNN and preserve the best validation epoch in a new run."""

import argparse
import importlib.metadata
import json
import platform
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path

import cnn
import numpy as np
import prepare
import tensorflow as tf
from tensorflow import keras


def arrays(data: Path, split: str, batch_size: int) -> tuple[np.ndarray, np.ndarray]:
    """Decode once in manifest order, avoiding repeated disk reads during training."""
    loader = cnn.load_split(data, split, batch_size)
    print(f"{split} class_indices: {loader.class_indices}", flush=True)
    x = np.empty((loader.samples, *cnn.SIZE, 3), dtype=np.float32)
    y = np.empty((loader.samples, len(cnn.KEYS)), dtype=np.float32)
    for i in range(len(loader)):
        images, labels = loader[i]
        start = i * batch_size
        x[start : start + len(images)] = images
        y[start : start + len(images)] = labels
    return x, y


def train(
    data: Path,
    run: Path,
    epochs: int = 15,
    batch_size: int = 64,
    seed: int = 42,
    variant: str = "baseline",
) -> dict:
    """Fit on training images only. Keep the first maximum validation accuracy."""
    if variant not in cnn.VARIANTS:
        raise ValueError(f"Unknown CNN variant: {variant}")
    if run.exists():
        raise FileExistsError(f"Choose a new run directory. Already exists: {run}")
    if epochs < 1 or batch_size < 1:
        raise ValueError("Epochs and batch size must be positive")
    summary = prepare.verify(data)
    run.mkdir(parents=True, exist_ok=False)
    template = Path(__file__).resolve().parents[2] / "_templates" / "experiment.md"
    if template.is_file():
        shutil.copyfile(template, run / "experiment.md")
    keras.utils.set_random_seed(seed)
    tf.config.experimental.enable_op_determinism()
    x, y = arrays(data, "train", batch_size)
    validation = arrays(data, "validation", batch_size)
    model = cnn.build_model(variant, seed)
    cnn.save_summary(model, run / "summary.txt")

    # Patience equal to the full budget retains the best weights without cutting epochs.
    best = keras.callbacks.EarlyStopping(
        monitor="val_accuracy", mode="max", patience=epochs, restore_best_weights=True
    )
    started = datetime.now(UTC).isoformat()
    start = time.perf_counter()
    # The directory iterators stay ordered. Mix only training arrays to avoid single-class batches.
    history = model.fit(
        x,
        y,
        validation_data=validation,
        shuffle=True,
        epochs=epochs,
        batch_size=batch_size,
        callbacks=[best, keras.callbacks.CSVLogger(str(run / "history.csv"))],
        verbose=2,
    ).history
    duration = time.perf_counter() - start
    if not all(np.isfinite(values).all() for values in history.values()):
        raise ValueError("Non-finite training history")

    config = run / f"{run.name}.json"
    weights = run / f"{run.name}.hdf5"
    config.write_text(model.to_json(), encoding="utf-8")
    # Keras' legacy HDF5 model stores a load_weights-compatible model_weights group.
    model.save(weights, include_optimizer=False)
    probes = model(cnn.validation_probes(data), training=False).numpy()
    np.save(run / "before_reload.npy", probes)
    meta = {
        "run_id": run.name,
        "variant": variant,
        "started_utc": started,
        "fit_seconds": duration,
        "epochs": epochs,
        "best_epoch": int(np.argmax(history["val_accuracy"])) + 1,
        "batch_size": batch_size,
        "seed": seed,
        "parameters": model.count_params(),
        "input": {
            "height": cnn.SIZE[0],
            "width": cnn.SIZE[1],
            "channels": "RGB",
            "interpolation": "bilinear",
            "scale": "float32 / 255",
        },
        "manifest_sha256": summary["manifest_sha256"],
        "counts": summary["totals"],
        "class_indices": summary["class_indices"],
        "labels": summary["labels"],
        "python": platform.python_version(),
        "platform": platform.platform(),
        "devices": [d.name for d in tf.config.list_physical_devices()],
        "versions": {
            p: importlib.metadata.version(p)
            for p in (
                "tensorflow",
                "keras",
                "numpy",
                "pillow",
                "h5py",
                "scipy",
                "scikit-learn",
                "matplotlib",
            )
        },
        "sources": {
            p.name: prepare.file_hash(p)
            for p in (Path(__file__), Path(cnn.__file__), Path(prepare.__file__))
        },
        "artifacts": {
            p.name: prepare.file_hash(p)
            for p in (config, weights, run / "before_reload.npy", run / "history.csv")
        },
    }
    (run / "training.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Saved epoch {meta['best_epoch']} after {duration:.2f} s to {run}")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=prepare.DEFAULT_OUTPUT)
    parser.add_argument("--variant", choices=cnn.VARIANTS, default="baseline")
    parser.add_argument("--run", type=Path, help="New directory, defaults to runs/<variant>")
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    try:
        run = args.run or cnn.RUNS / args.variant
        train(args.data, run, args.epochs, args.batch_size, args.seed, args.variant)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Training failed: {error}\n")


if __name__ == "__main__":
    main()
