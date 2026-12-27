"""Four Shapes CNN study | Vladyslav Pyrch | SVVI, Zadanie č. 2.

Run "python shapes.py all" in a clean directory with the dependencies below.
Python 3.13.5, tensorflow 2.22.1, keras 3.16.0, numpy 2.5.5, Pillow 13.0.0,
scipy 1.18.1, scikit-learn 1.10.0, h5py 3.14.0, matplotlib 3.11.2.
Data: https://www.kaggle.com/datasets/smeschke/four-shapes (v2, CC0).
"""

import argparse
import csv
import hashlib
import json
import random
import shutil
import tempfile
import time
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RUNS = ROOT / "runs"
URL = ("https://www.kaggle.com/api/v1/datasets/download/smeschke/"
       "four-shapes?datasetVersionNumber=2")
ARCHIVE_SHA = "ee064eb68609e1ffa0ece2ed7643630d9415eadbc1b041da6dc743592825df87"
CLASSES = ("circle", "square", "star", "triangle")
NAMES = ("kruh", "štvorec", "hviezda", "trojuholník")
SPLITS = ("train", "validation", "test")
SIZE, GAP, SEED = 64, 16, 42
BATCH, EPOCHS = 32, 8
# Only one architectural parameter changes at a time.
VARIANTS = {
    "shapes_base": {},
    "shapes_filters": {"filters": (8, 16)},
    "shapes_kernel": {"kernel": 5},
    "shapes_dense": {"units": 32},
}


def digest(path: Path) -> str:
    """Return a file's SHA-256 without loading a second full copy."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, obj: object) -> None:
    """Use UTF-8 for Slovak labels and reject non-finite measurements."""
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)
                    + "\n", encoding="utf-8")


def download(data: Path) -> Path:
    """Fetch the pinned Kaggle ZIP or validate the existing offline copy."""
    data.mkdir(parents=True, exist_ok=True)
    file = data / "four-shapes.zip"
    if not file.exists():
        with tempfile.TemporaryDirectory(dir=data) as tmp:
            candidate = Path(tmp) / file.name
            with urllib.request.urlopen(URL, timeout=120) as src:
                with candidate.open("wb") as target:
                    shutil.copyfileobj(src, target)
            if digest(candidate) != ARCHIVE_SHA:
                raise ValueError("Unexpected Kaggle download. Check dataset version 2.")
            candidate.rename(file)
    if digest(file) != ARCHIVE_SHA:
        raise ValueError("Four Shapes archive checksum mismatch.")
    return file


def blocks(count: int) -> list[str]:
    """Keep contiguous frames together with GAP omitted at each transition."""
    usable = count - 2 * GAP
    held = round(usable * 0.1)
    if held < 1:
        raise ValueError("Too few frames for three independent blocks.")
    first, second = random.Random(SEED).sample(["validation", "test"], 2)
    return (["train"] * (usable - 2 * held) + ["gap"] * GAP + [first] * held
            + ["gap"] * GAP + [second] * held)


def exclude_neighbours(images: np.ndarray, split: list[str]) -> None:
    """Exclude later near copies across blocks, preserving the earlier block.

    The L1 distance of 8x8 tile sums bounds the full pixel distance from
    below. Only verify candidates within four black pixels of total change.
    Input is [frames, 64, 64] uint8 in numeric order for one class.
    """
    tiles = images.reshape(-1, 8, 8, 8, 8).sum(axis=(2, 4))
    features = tiles.reshape(len(images), -1)
    prior = []
    for part in dict.fromkeys(split):
        if part == "gap":
            continue
        tree = cKDTree(features[prior]) if prior else None
        keep = []
        for i, label in enumerate(split):
            if label != part:
                continue
            if tree is not None:
                near = tree.query_ball_point(features[i], 4 * 255, p=1)
                if any(np.abs(images[i].astype("int16") - images[prior[j]]).sum()
                       <= 4 * 255 for j in near):
                    split[i] = "near"
                    continue
            keep.append(i)
        if not keep:
            raise ValueError(f"No independent images left in {part}.")
        prior.extend(keep)


def prepare(data: Path) -> None:
    """Decode only PNGs. Keep every exclusion in the immutable split record."""
    archive = download(data)
    target = data / "prepared"
    if target.exists():
        raise FileExistsError("Use the existing split or choose a fresh --root.")
    seen = {}
    counts = {}
    with tempfile.TemporaryDirectory(dir=data) as tmp, zipfile.ZipFile(archive) as z:
        dest = Path(tmp) / "prepared"
        dest.mkdir()
        with (dest / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["class", "frame", "split", "raw_sha256", "png_sha256"])
            for name in CLASSES:
                prefix = f"shapes/{name}/"
                files = [s for s in z.namelist() if s.startswith(prefix)
                         and s.endswith(".png")]
                if set(files) != {f"{prefix}{i}.png" for i in range(len(files))}:
                    raise ValueError(f"Unordered or missing frame IDs for {name}.")
                split = blocks(len(files))
                images = np.empty((len(files), SIZE, SIZE), dtype=np.uint8)
                hashes = []
                for i in range(len(files)):
                    with z.open(f"{prefix}{i}.png") as file, Image.open(file) as im:
                        if im.mode != "L" or im.size != (200, 200):
                            raise ValueError("Expected 200 × 200 grayscale frames.")
                        hashes.append(hashlib.sha256(im.tobytes()).hexdigest())
                        images[i] = im.resize((SIZE, SIZE), Image.Resampling.BILINEAR)
                    for key in (hashes[-1], hashlib.sha256(images[i]).hexdigest()):
                        if key in seen and seen[key] != name:
                            raise ValueError("Conflicting class labels for identical pixels.")
                        seen[key] = name
                exclude_neighbours(images, split)
                for part in SPLITS:
                    (dest / part / name).mkdir(parents=True)
                for i, part in enumerate(split):
                    sha = ""
                    if part in SPLITS:
                        path = dest / part / name / f"{i:04d}.png"
                        Image.fromarray(images[i]).save(path)
                        sha = digest(path)
                    writer.writerow([name, i, part, hashes[i], sha])
                counts[name] = dict(Counter(split))
                print(name, counts[name], flush=True)
        write_json(dest / "split.json", dict(archive=ARCHIVE_SHA, seed=SEED,
                   gap=GAP, counts=counts, manifest=digest(dest / "manifest.csv")))
        dest.rename(target)


def check_data(folder: Path) -> str:
    """Check all manifest paths and image bytes before accepting a shared split."""
    meta = json.loads((folder / "split.json").read_text(encoding="utf-8"))
    sha = digest(folder / "manifest.csv")
    if meta["manifest"] != sha or meta["archive"] != ARCHIVE_SHA:
        raise ValueError("Data identity changed.")
    files = set()
    with (folder / "manifest.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["split"] in SPLITS:
                path = (folder / row["split"] / row["class"]
                        / f"{int(row['frame']):04d}.png")
                if digest(path) != row["png_sha256"]:
                    raise ValueError(f"Changed input {path.name}")
                files.add(path)
    for part in SPLITS:
        if {d.name for d in (folder / part).iterdir()} != set(CLASSES):
            raise ValueError("Missing or unexpected class.")
        actual = {p for p in (folder / part).rglob("*") if p.is_file()}
        if actual != {p for p in files if p.is_relative_to(folder / part)}:
            raise ValueError("Unexpected input files.")
    return sha


def directory(path: Path):
    """Read grayscale rows in class and zero-padded filename order."""
    from tensorflow.keras.preprocessing.image import ImageDataGenerator

    return ImageDataGenerator(rescale=1 / 255).flow_from_directory(
        str(path), classes=list(CLASSES), color_mode="grayscale",
        target_size=(SIZE, SIZE), class_mode="categorical",
        batch_size=BATCH, shuffle=False, seed=SEED,
    )


def arrays(iterator) -> tuple[np.ndarray, np.ndarray]:
    """Cache the ordered inputs once, including the final partial batch."""
    batches = [iterator[i] for i in range(len(iterator))]
    x, y = (np.concatenate(group) for group in zip(*batches))
    if not np.array_equal(y.argmax(axis=1), iterator.classes):
        raise ValueError("Generator changed label order.")
    return x, y


def compile_network(model) -> None:
    """One-hot labels and one probability per class."""
    model.compile(optimizer="adam", loss="categorical_crossentropy",
                  metrics=["accuracy"])


def network(filters=(16, 32), kernel=3, units=64):
    """Create new weights for a 64 × 64 × 1 image scaled to [0, 1]."""
    from tensorflow import keras
    from tensorflow.keras.layers import Conv2D, Dense, Flatten, MaxPooling2D

    model = keras.Sequential([
        keras.Input((SIZE, SIZE, 1)),
        Conv2D(filters[0], kernel, activation="relu"),
        MaxPooling2D(2),
        Conv2D(filters[1], kernel, activation="relu"),
        MaxPooling2D(2),
        Flatten(),
        Dense(units, activation="relu"),
        Dense(4, activation="softmax"),
    ], name="four_shapes")
    compile_network(model)
    return model


def train(model, training: tuple, validation: tuple) -> tuple:
    """Time eight epochs including validation. Earlier epochs win exact ties."""
    from tensorflow import keras

    class Best(keras.callbacks.Callback):
        best = -1.0

        def on_epoch_end(self, epoch, logs=None):
            if logs["val_accuracy"] > self.best:
                self.best = logs["val_accuracy"]
                self.weights = self.model.get_weights()
                self.epoch = epoch + 1

    best = Best()
    start = time.perf_counter()
    history = model.fit(*training, validation_data=validation,
                        epochs=EPOCHS, batch_size=BATCH, shuffle=True,
                        callbacks=[best], verbose=2)
    seconds = time.perf_counter() - start
    model.set_weights(best.weights)
    return history.history, best.epoch, seconds


def save(model, folder: Path) -> None:
    """Store the JSON architecture and HDF5 including its model_weights group."""
    stem = folder / folder.name
    stem.with_suffix(".json").write_text(model.to_json(), encoding="utf-8")
    model.save(stem.with_suffix(".hdf5"), include_optimizer=False)


def reload_pair(stem: Path):
    """Recreate a distinct classifier from a matching architecture and weights."""
    from tensorflow import keras

    config = stem.with_suffix(".json").read_text(encoding="utf-8")
    restored = keras.models.model_from_json(config)
    restored.load_weights(stem.with_suffix(".hdf5"))
    compile_network(restored)
    if restored.input_shape != (None, SIZE, SIZE, 1) or restored.output_shape != (None, 4):
        raise ValueError("Wrong network input or number of classes.")
    return restored


def summary(model, path: Path) -> None:
    """Preserve the native Keras layer summary with shapes and parameter counts."""
    lines = []
    model.summary(print_fn=lines.append, line_length=72)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def predict(model, test_set) -> np.ndarray:
    """Keep row i aligned with test_set.filenames[i], one softmax per row."""
    if test_set.shuffle or test_set.class_indices != dict(zip(CLASSES, range(4))):
        raise ValueError("Test order or classes changed.")
    test_set.reset()
    scores = model.predict(test_set, verbose=0)
    if (scores.shape != (test_set.samples, 4) or np.any(scores < 0)
            or not np.allclose(scores.sum(axis=1), 1, atol=1e-6)):
        raise ValueError("Expected one normalized four-class vector per file.")
    return scores


def annotate(image: Image.Image, name: str, path: Path) -> None:
    """Draw the predicted Slovak label in a band inside the saved image."""
    canvas = image.convert("RGB").resize((384, 384))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default(size=28)
    draw.rectangle((0, 332, 384, 384), fill="#123548")
    draw.text((192, 357), name, anchor="mm", fill="white", font=font)
    canvas.save(path)


def examples(model, test_set, scores: np.ndarray, folder: Path) -> None:
    """Individually classify the first held-out example from each class."""
    for expected, key in enumerate(CLASSES):
        i = int(np.flatnonzero(test_set.classes == expected)[0])
        with Image.open(test_set.filepaths[i]) as image:
            test_image = np.asarray(image, dtype="float32")[None, :, :, None]
            result = model.predict(test_image / 255.0, verbose=0)
            index = int(np.argmax(result, axis=1)[0])
            name = NAMES[index]
            print(test_set.filenames[i], result[0], index, name)
            np.testing.assert_allclose(result[0], scores[i], atol=1e-5)
            annotate(image, name, folder / f"{key}.png")
            write_json(folder / f"{key}.json", dict(file=test_set.filenames[i],
                       scores=result[0].tolist(), index=index, name=name))


def evaluate(model, test_set, before: np.ndarray, folder: Path) -> dict:
    """Use only the reloaded network for all reported test metrics."""
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

    scores = predict(model, test_set)
    difference = float(np.max(np.abs(scores - before)))
    predictions = np.argmax(scores, axis=1)
    if difference > 1e-5 or not np.array_equal(predictions, before.argmax(axis=1)):
        raise ValueError("Reloaded predictions differ from the selected checkpoint.")
    test_set.reset()
    loss, accuracy = model.evaluate(test_set, verbose=0)
    truth = test_set.classes
    independent = accuracy_score(truth, predictions)
    matrix = confusion_matrix(truth, predictions, labels=range(4))
    if not np.isclose(accuracy, independent) or matrix.sum() != len(truth):
        raise ValueError("Inconsistent test metrics.")
    report = classification_report(truth, predictions, target_names=NAMES,
                                   digits=4, zero_division=0)
    with (folder / "predictions.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "truth", "prediction", *CLASSES])
        for file, label, index, vector in zip(test_set.filenames, truth,
                                              predictions, scores, strict=True):
            writer.writerow([Path(file).as_posix(), label, index, *vector.tolist()])
    output = (f"class_indices = {test_set.class_indices}\n"
              f"predict(test_set)\n{scores}\nargmax = {predictions}\n"
              f"reload max |delta| = {difference:.8g}\n"
              f"evaluate: loss = {loss:.8f}, accuracy = {accuracy:.8f}\n"
              f"accuracy_score = {independent:.8f}\n{matrix}\n\n{report}")
    (folder / "evaluation.txt").write_text(output, encoding="utf-8")
    print(output)
    examples(model, test_set, scores, folder)
    return dict(loss=loss, accuracy=accuracy, accuracy_score=independent,
                matrix=matrix.tolist(), reload_error=difference)


def plot_history(history: dict, folder: Path) -> None:
    """Show training and validation metrics for every epoch."""
    from matplotlib.figure import Figure

    fig = Figure(figsize=(9, 2.85), layout="constrained")
    for ax, metric, label in zip(fig.subplots(1, 2), ["accuracy", "loss"],
                                 ["Presnosť (%)", "Strata"]):
        for prefix, color, name, marker in [
            ("", "#14665f", "Tréning", "o"), ("val_", "#ae460e", "Validácia", "s")
        ]:
            y = np.array(history[prefix + metric])
            ax.plot(range(1, len(y) + 1), y * 100 if metric == "accuracy" else y,
                    color=color, marker=marker, label=name, markersize=4)
        ax.set(xlabel="Epocha", ylabel=label, xticks=range(1, len(y) + 1))
        ax.spines[["right", "top"]].set_visible(False)
        ax.grid(axis="y", alpha=0.25)
        ax.legend(frameon=False, fontsize=9)
    fig.savefig(folder / "history.png", dpi=180)


def study(root: Path, variants: list[str]) -> None:
    """Train independently, freeze validation choices, then evaluate on test."""
    import tensorflow as tf

    tf.config.threading.set_intra_op_parallelism_threads(6)
    tf.config.threading.set_inter_op_parallelism_threads(1)
    tf.config.experimental.enable_op_determinism()
    data = root / "data" / "prepared"
    runs = root / "runs"
    if any((runs / name).exists() for name in variants):
        raise FileExistsError("Run exists. Use a fresh --root to preserve evidence.")
    sha = check_data(data)
    training = arrays(directory(data / "train"))
    validation = arrays(directory(data / "validation"))
    for name in variants:
        folder = runs / name
        folder.mkdir(parents=True)
        tf.keras.backend.clear_session()
        tf.keras.utils.set_random_seed(SEED)
        print(name, VARIANTS[name], flush=True)
        model = network(**VARIANTS[name])
        summary(model, folder / "summary.txt")
        history, epoch, seconds = train(model, training, validation)
        save(model, folder)
        plot_history(history, folder)
        write_json(folder / "training.json", dict(
            manifest=sha, seed=SEED, batch=BATCH, epochs=EPOCHS,
            changes=VARIANTS[name], parameters=model.count_params(),
            best_epoch=epoch, fit_seconds=seconds, history=history,
            tensorflow=tf.__version__, keras=tf.keras.__version__,
            architecture=digest(folder / f"{name}.json"),
            weights=digest(folder / f"{name}.hdf5")))
        print(f"Best epoch {epoch}, fit {seconds:.2f} s", flush=True)
        # Compare the selected in-memory network with a fresh reconstruction.
        test_set = directory(data / "test")
        before = predict(model, test_set)
        np.save(folder / "before.npy", before)
        restored = reload_pair(folder / name)
        summary(restored, folder / "restored.txt")
        print(f"Loaded {name}.json and {name}.hdf5, recompiled with Adam.")
        metrics = evaluate(restored, test_set, before, folder)
        write_json(folder / "metrics.json", metrics)


def main() -> None:
    """Use a fresh root for a new study. Individual stages never replace runs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["download", "prepare", "train", "all"])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--variant", choices=VARIANTS)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.command == "download":
        print(download(root / "data"))
    if args.command in ("prepare", "all"):
        prepare(root / "data")
    if args.command in ("train", "all"):
        study(root, [args.variant] if args.variant else list(VARIANTS))


if __name__ == "__main__":
    main()
