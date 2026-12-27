"""Write Keras-only reference vectors and exact float32 inputs for C# parity checks."""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

import cnn
import compare
import numpy as np
import prepare
import tensorflow as tf
from export import BUNDLE, INPUT_SHAPE, ROOT, RUN, SIZE, VARIANT, VERSION, selected_model
from PIL import Image, ImageOps

FIXTURES = ROOT.parents[1] / "tests" / "fixtures" / VERSION


def patterns(model: tf.keras.Model, folder: Path) -> list[Path]:
    """Synthesize one clear winner per output without redistributing any animal photos.

    Only the pixels of the ten random patterns change. The trained network is frozen.
    Extra cases exercise mirroring, EXIF orientation, discarded alpha and downsampling.
    """
    rng = np.random.default_rng(42)
    pixels = tf.Variable(rng.uniform(0.35, 0.65, (len(cnn.KEYS), *SIZE, 3)).astype("float32"))
    for _ in range(32):
        with tf.GradientTape(watch_accessed_variables=False) as tape:
            tape.watch(pixels)
            scores = model(pixels, training=False)
            loss = -tf.reduce_sum(tf.math.log(tf.linalg.diag_part(scores) + 1e-10))
        delta = tf.sign(tape.gradient(loss, pixels))
        pixels.assign(tf.clip_by_value(pixels - 0.008 * delta, 0.0, 1.0))
    for key, array in zip(cnn.KEYS, pixels.numpy(), strict=True):
        image = Image.fromarray(np.rint(array * 255).astype("uint8"))
        path = folder / f"{key}.png"
        image.save(path)
        v = model(cnn.read_image(path, SIZE), training=False).numpy()[0]
        if v.argmax() != prepare.INDICES[key] or np.diff(np.sort(v)[-2:])[0] < 0.05:
            raise ValueError(f"Unclear synthetic winner for {key}: {v}")
    with Image.open(folder / "cane.png") as original:
        ImageOps.mirror(original).save(folder / "mirrored.png")
    sample = Image.fromarray(rng.integers(0, 256, (119, 181, 3), dtype="uint8"))
    exif = Image.Exif()
    exif[274] = 6
    sample.save(folder / "orientation.jpg", quality=91, exif=exif)
    sample.putalpha(Image.fromarray(rng.integers(0, 256, (119, 181), dtype="uint8")))
    sample.save(folder / "alpha.png")
    sample.convert("L").resize((31, 45)).save(folder / "gray.png")
    sample.convert("RGB").resize((169, 300)).save(folder / "portrait.png")
    return sorted(folder.iterdir())


def held_out(data: Path, meta: dict, folder: Path) -> list[Path]:
    """Copy the ordered test bytes to an ignored local directory after checking identity."""
    if prepare.file_hash(data / "manifest.csv") != meta["manifest_sha256"]:
        raise ValueError("Wrong prepared split")
    paths = []
    for row in compare.read_rows(data / "manifest.csv"):
        if row["split"] != "test":
            continue
        source = data / row["path"]
        if prepare.file_hash(source) != row["sha256"]:
            raise ValueError(f"Changed image: {row['path']}")
        path = folder / f"{len(paths):04d}-{row['key']}{source.suffix}"
        shutil.copyfile(source, path)
        paths.append(path)
    if len(paths) != meta["counts"]["test"]:
        raise ValueError("Incomplete test set")
    return paths


def references(model: tf.keras.Model, paths: list[Path]) -> list[dict]:
    """Store little-endian NHWC tensors separately from scores, preserving manifest order."""
    cases = []
    for offset in range(0, len(paths), 64):
        batch = paths[offset : offset + 64]
        inputs = np.concatenate([cnn.read_image(path, SIZE) for path in batch])
        outputs = model(inputs, training=False).numpy()
        for path, pixels, scores in zip(batch, inputs, outputs, strict=True):
            tensor = path.with_suffix(".f32")
            pixels.astype("<f4").tofile(tensor)
            winner = int(scores.argmax())
            cases.append(
                {
                    "image": path.name,
                    "imageSha256": prepare.file_hash(path),
                    "tensorSha256": prepare.file_hash(tensor),
                    "scores": scores.tolist(),
                    "index": winner,
                    "key": cnn.KEYS[winner],
                    "label": prepare.LABELS[cnn.KEYS[winner]],
                }
            )
    return cases


def generate(run: Path, bundle: Path, destination: Path, data: Path | None) -> None:
    """Bind a fresh evidence set to the exact checked model, without invoking ONNX."""
    if destination.exists():
        raise FileExistsError(destination)
    model, meta = selected_model(run)
    manifest = compare.read_json(bundle / "manifest.json")
    if (
        manifest["version"] != VERSION
        or manifest["run"] != VARIANT
        or manifest["epoch"] != meta["best_epoch"]
        or manifest["input"]["shape"] != INPUT_SHAPE
        or manifest["modelSha256"] != prepare.file_hash(bundle / "model.onnx")
        or manifest["weightsSha256"] != meta["artifacts"][f"{VARIANT}.hdf5"]
        or manifest["splitSha256"] != meta["manifest_sha256"]
    ):
        raise ValueError("Bundle differs from the Keras run")
    destination.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "references"
        stage.mkdir()
        images = held_out(data, meta, stage) if data else patterns(model, stage)
        cases = references(model, images)
        if data:
            rows = compare.read_rows(run / "evaluation/predictions.csv")
            for row, case in zip(rows, cases, strict=True):
                if row["prediction"] != case["key"]:
                    raise ValueError(f"Winner differs from original evaluation: {row['path']}")
                np.testing.assert_allclose(
                    case["scores"], [float(row[k]) for k in cnn.KEYS], atol=1e-5, rtol=1e-4
                )
        evidence = {
            "manifestSha256": prepare.file_hash(bundle / "manifest.json"),
            "absoluteTolerance": 1e-5,
            "relativeTolerance": 1e-4,
            "source": "test" if data else "synthetic",
            "cases": cases,
        }
        (stage / "cases.json").write_text(
            json.dumps(evidence, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
        )
        stage.rename(destination)
    print(f"Wrote {len(cases)} Keras cases to {destination}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=RUN)
    parser.add_argument("--bundle", type=Path, default=BUNDLE)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--test-data", type=Path, help="Local prepared split, never commit photos")
    args = parser.parse_args()
    default = args.run / ("parity" if args.test_data else "synthetic-check")
    generate(args.run, args.bundle, args.output or default, args.test_data)


if __name__ == "__main__":
    main()
