"""Measure single-image CPU inference for the frozen resolution study."""

import argparse
import json
import platform
import time
from pathlib import Path

import cnn
import compare
import numpy as np
import prepare
import tensorflow as tf


def measure(model: tf.keras.Model, probes: np.ndarray, repeats: int) -> dict:
    """Time one synchronous, traced forward pass at a time, excluding preprocessing."""
    if repeats < 1:
        raise ValueError("At least one timing round is required")

    @tf.function(jit_compile=False)
    def predict(image):
        return model(image, training=False)

    images = [tf.convert_to_tensor(row[None, ...]) for row in probes]
    durations = []
    # Trace the model and warm up each of the ten validation probes before timing.
    for image in images:
        predict(image).numpy()
    for _ in range(repeats):
        for image in images:
            start = time.perf_counter_ns()
            predict(image).numpy()  # Wait for the result, including the host copy.
            durations.append((time.perf_counter_ns() - start) / 1e6)
    return {
        "calls": len(durations),
        "median_ms": float(np.median(durations)),
        "p95_ms": float(np.percentile(durations, 95)),
    }


def benchmark(data: Path, runs: Path, repeats: int = 20) -> dict:
    """Use one verified validation image per class, at each model's input size."""
    decision = compare.read_json(runs / "selection.json")
    if decision != compare.selection(runs, "resolution"):
        raise ValueError("Changed resolution selection or checkpoints")
    digest = prepare.verify(data)["manifest_sha256"]
    if digest != decision["controls"]["manifest_sha256"]:
        raise ValueError("Wrong prepared split for benchmark")
    results = {}
    with tf.device("/CPU:0"):
        for name in cnn.RESOLUTIONS:
            run = runs / name
            model = cnn.restore(run, compare.read_json(run / "training.json"))
            probes = cnn.validation_probes(data, cnn.input_size(name))
            results[name] = measure(model, probes, repeats)
    return {
        "manifest_sha256": digest,
        "selection_sha256": prepare.file_hash(runs / "selection.json"),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "tensorflow": tf.__version__,
        "device": "CPU",
        "batch_size": 1,
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=prepare.DEFAULT_OUTPUT)
    parser.add_argument("--runs", type=Path, default=cnn.RUNS / "resolution")
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.runs / "latency.json"
    try:
        if output.exists():
            raise FileExistsError(f"Benchmark already exists: {output}")
        result = benchmark(args.data, args.runs, args.repeats)
        with output.open("x", encoding="utf-8") as file:
            json.dump(result, file, indent=2, allow_nan=False)
            file.write("\n")
        print(result["results"])
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Benchmark failed: {error}\n")


if __name__ == "__main__":
    main()
