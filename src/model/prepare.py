"""Audit Animals-10 and publish a stratified 80/10/10 split of all usable images."""

import argparse
import csv
import hashlib
import io
import json
import logging
import tempfile
import zipfile
from collections import Counter, defaultdict
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import download
from PIL import Image
from PIL import __version__ as pillow_version

logger = logging.getLogger(__name__)

# Match the lexical class order used by flow_from_directory without a classes override.
LABELS = {
    "cane": "dog",
    "cavallo": "horse",
    "elefante": "elephant",
    "farfalla": "butterfly",
    "gallina": "chicken",
    "gatto": "cat",
    "mucca": "cow",
    "pecora": "sheep",
    "ragno": "spider",
    "scoiattolo": "squirrel",
}
INDICES = {key: index for index, key in enumerate(LABELS)}
SPLITS = ("train", "validation", "test")
HOLDOUT_PERCENT = 10
SPLIT_PERCENT = [100 - 2 * HOLDOUT_PERCENT, HOLDOUT_PERCENT, HOLDOUT_PERCENT]
Source = Path | zipfile.Path
Exclusion = tuple[str, str, str, str]
DEFAULT_OUTPUT = download.DATA / "prepared"


@dataclass(frozen=True)
class Sample:
    """One original image. Use relative names so evidence survives relocation."""

    source: str
    sha256: str
    pixel_sha256: str
    suffix: str

    @property
    def key(self) -> str:
        return self.source.split("/", 1)[0]


def pixels(data: bytes) -> tuple[str, str]:
    """Hash dimensions and fully decoded RGB pixels, ignoring compression and metadata."""
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG")) as image:
        # Match the directory loader's RGB conversion before any resizing or scaling.
        rgb = image.convert("RGB")
        digest = hashlib.sha256(f"{rgb.width}x{rgb.height}:".encode())
        digest.update(rgb.tobytes())
        return digest.hexdigest(), ".jpg" if image.format == "JPEG" else ".png"


def audit(raw: Source) -> tuple[dict[str, list[Sample]], Counter[str], list[Exclusion]]:
    """Check all classes and group identical decoded content before any split."""
    folders = {entry.name for entry in raw.iterdir() if entry.is_dir()}
    if folders != set(LABELS):
        raise ValueError(
            f"Incorrect class folders: missing {sorted(set(LABELS) - folders)}, "
            f"unexpected {sorted(folders - set(LABELS))}"
        )

    groups = defaultdict(list)
    raw_counts = Counter()
    excluded = []
    for key in LABELS:
        logger.info("Checking images in %s", key)
        for entry in sorted((raw / key).iterdir(), key=lambda item: item.name):
            if not entry.is_file():
                raise ValueError(f"Expected a flat class directory, found {entry}")
            name = f"{key}/{entry.name}"
            data = entry.read_bytes()
            raw_counts[key] += 1
            checksum = hashlib.sha256(data).hexdigest()
            try:
                pixel_hash, suffix = pixels(data)
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                excluded.append((name, checksum, "", "unreadable"))
                continue
            groups[pixel_hash].append(Sample(name, checksum, pixel_hash, suffix))

    usable = {key: [] for key in LABELS}
    for group in groups.values():
        # A conflicting label has no reliable winner. Otherwise retain the first source ID.
        conflict = len({item.key for item in group}) > 1
        if not conflict:
            usable[group[0].key].append(group[0])
        for item in group if conflict else group[1:]:
            reason = "conflicting_labels" if conflict else "duplicate"
            excluded.append((item.source, item.sha256, item.pixel_sha256, reason))
    return usable, raw_counts, excluded


def holdout(size: int) -> int:
    """Round 10% to the nearest whole image, preserving both small holdouts."""
    return max(1, (size * HOLDOUT_PERCENT + 50) // 100)


def rank(pixel_hash: str, seed: int) -> bytes:
    """Make selection independent of OS directory order and the random library."""
    return hashlib.sha256(f"{seed}:{pixel_hash}".encode()).digest()


def split(usable: dict[str, list[Sample]], seed: int) -> dict[str, dict[str, list[Sample]]]:
    """Reserve validation and test by class, keeping every remaining image for training."""
    parts = {name: {} for name in SPLITS}
    for key, items in usable.items():
        if len(items) < 3:
            raise ValueError(f"{key} needs at least three unique images for three splits")
        ordered = sorted(items, key=lambda x: rank(x.pixel_sha256, seed))
        n = holdout(len(items))
        parts["validation"][key] = ordered[:n]
        parts["test"][key] = ordered[n : 2 * n]
        parts["train"][key] = ordered[2 * n :]

    return parts


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(raw: Source, output: Path, seed: int, archive_hash: str | None) -> None:
    """Write a private staging tree. Copy original bytes only for selected images."""
    usable, raw_counts, excluded = audit(raw)
    parts = split(usable, seed)
    counts = {}
    for key in LABELS:
        valid = len(usable[key])
        counts[key] = {
            "raw": raw_counts[key],
            "unique": valid,
            **{name: len(parts[name][key]) for name in SPLITS},
        }
    with (output / "exclusions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("source", "sha256", "pixel_sha256", "reason"))
        writer.writerows(sorted(excluded))

    with (output / "manifest.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("split", "class_index", "key", "path", "source", "sha256", "pixel_sha256"))
        for name in SPLITS:
            logger.info("Writing %s images", name)
            for key, samples in parts[name].items():
                (output / name / key).mkdir(parents=True)
                for index, sample in enumerate(samples):
                    relative = f"{name}/{key}/{index:06d}{sample.suffix}"
                    (output / relative).write_bytes((raw / sample.source).read_bytes())
                    writer.writerow(
                        (
                            name,
                            INDICES[key],
                            key,
                            relative,
                            sample.source,
                            sample.sha256,
                            sample.pixel_sha256,
                        )
                    )

    summary = {
        "dataset": download.DATASET,
        "version": download.VERSION if archive_hash else None,
        "archive_sha256": archive_hash,
        "source_url": download.URL if archive_hash else None,
        "pillow": pillow_version,
        "seed": seed,
        "split_percent": SPLIT_PERCENT,
        "class_indices": INDICES,
        "labels": LABELS,
        "counts": counts,
        "totals": {name: sum(c[name] for c in counts.values()) for name in SPLITS},
        "excluded": dict(sorted(Counter(row[3] for row in excluded).items())),
        "manifest_sha256": file_hash(output / "manifest.csv"),
        "exclusions_sha256": file_hash(output / "exclusions.csv"),
    }
    (output / "summary.json").write_bytes((json.dumps(summary, indent=2) + "\n").encode())


def verify(output: Path) -> dict:
    """Reconcile the frozen manifest, class order, split counts and files on disk."""
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    logger.info("Checking manifests and image checksums in %s", output)
    if summary["class_indices"] != INDICES or summary["labels"] != LABELS:
        raise ValueError("Class map differs from the training contract")
    if summary["split_percent"] != SPLIT_PERCENT:
        raise ValueError("Incorrect split percentages")
    if "balance" in summary:
        raise ValueError("Legacy capped split. Prepare the full split in a new directory.")
    for name in ("manifest", "exclusions"):
        if file_hash(output / f"{name}.csv") != summary[f"{name}_sha256"]:
            raise ValueError(f"{name}.csv checksum mismatch")

    seen = set()
    assignments = defaultdict(dict)
    originals = set()
    files = set()
    counts = Counter()
    with (output / "manifest.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            name, key, path = row["split"], row["key"], row["path"]
            if (
                name not in SPLITS
                or key not in INDICES
                or row["class_index"] != str(INDICES[key])
                or not row["source"].startswith(key + "/")
                or path != f"{name}/{key}/{Path(path).name}"
                or path in files
            ):
                raise ValueError(f"Invalid manifest entry: {path}")
            if row["pixel_sha256"] in seen or row["source"] in originals:
                raise ValueError(f"Repeated image in manifest: {path}")
            if file_hash(output / path) != row["sha256"]:
                raise ValueError(f"Image checksum mismatch: {path}")
            seen.add(row["pixel_sha256"])
            assignments[key][row["pixel_sha256"]] = name
            originals.add(row["source"])
            files.add(path)
            counts[name, key] += 1

    reasons = Counter()
    with (output / "exclusions.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["source"] in originals:
                raise ValueError(f"Repeated source: {row['source']}")
            originals.add(row["source"])
            if row["reason"] not in {"unreadable", "duplicate", "conflicting_labels"}:
                raise ValueError(f"Invalid exclusion reason: {row['reason']}")
            reasons[row["reason"]] += 1
    if dict(reasons) != summary["excluded"]:
        raise ValueError("Incorrect exclusion totals")
    raw_counts = Counter(source.split("/", 1)[0] for source in originals)
    for name in SPLITS:
        folders = {folder.name for folder in (output / name).iterdir() if folder.is_dir()}
        if folders != set(LABELS):
            raise ValueError(f"Unexpected class folders in {name}")
        if sum(counts[name, key] for key in LABELS) != summary["totals"][name]:
            raise ValueError(f"Incorrect total for {name}")
    actual = {
        p.relative_to(output).as_posix()
        for name in SPLITS
        for p in (output / name).rglob("*")
        if p.is_file()
    }
    if files != actual:
        raise ValueError("Unexpected or missing split files")
    for key in LABELS:
        info = summary["counts"][key]
        ordered = sorted(assignments[key], key=lambda content: rank(content, summary["seed"]))
        n = holdout(len(ordered))
        training = len(ordered) - 2 * n
        expected = ["validation"] * n + ["test"] * n + ["train"] * training
        if (
            training < 1
            or info["raw"] != raw_counts[key]
            or info["unique"] != len(ordered)
            or [assignments[key][content] for content in ordered] != expected
            or [counts[name, key] for name in SPLITS] != [training, n, n]
            or any(counts[name, key] != info[name] for name in SPLITS)
        ):
            raise ValueError(f"Incorrect split for {key}")
    return summary


def prepare(source: Path, output: Path, seed: int) -> dict:
    """Publish a new verified directory, leaving the input and existing runs untouched."""
    if output.exists():
        raise FileExistsError(f"{output} already exists. Use --verify or choose a new --output.")
    if source.is_dir() and output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Output must be outside the raw image tree")
    with ExitStack() as stack:
        archive_hash = None
        if source.is_dir():
            raw = source
        else:
            if not source.is_file():
                raise ValueError(f"Missing {source}. Run download.py or set --source.")
            archive_hash = download.check_archive(source)
            archive = stack.enter_context(zipfile.ZipFile(source))
            raw = zipfile.Path(archive, "raw-img/")
        output.parent.mkdir(parents=True, exist_ok=True)
        temp = stack.enter_context(tempfile.TemporaryDirectory(dir=output.parent))
        staged = Path(temp) / "prepared"
        staged.mkdir()
        build(raw, staged, seed, archive_hash)
        summary = verify(staged)
        receipt = (
            f"pass\nVerified split counts, labels and checksums for {summary['manifest_sha256']}\n"
        )
        (staged / "check.md").write_text(receipt, encoding="utf-8")
        staged.rename(output)
    return summary


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=download.ARCHIVE,
        help="Official v2 ZIP or extracted raw-img directory",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--verify", action="store_true", help="Only check the existing output")
    args = parser.parse_args()
    try:
        summary = (
            verify(args.output) if args.verify else prepare(args.source, args.output, args.seed)
        )
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Dataset check failed: {error}\n")
    print(
        f"Verified {args.output}\n{summary['totals']}\nManifest SHA-256 {summary['manifest_sha256']}"
    )


if __name__ == "__main__":
    main()
