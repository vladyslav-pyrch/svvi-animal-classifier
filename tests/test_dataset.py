"""Offline data pipeline checks using generated images and a tiny ZIP."""

import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image, PngImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "model"))
import download
import prepare

LABELS = (
    "cane",
    "cavallo",
    "elefante",
    "farfalla",
    "gallina",
    "gatto",
    "mucca",
    "pecora",
    "ragno",
    "scoiattolo",
)


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class DatasetTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.raw = self.root / "raw-img"
        self.out = self.root / "prepared"
        for index, key in enumerate(LABELS):
            folder = self.raw / key
            folder.mkdir(parents=True)
            for number in range(20 if index == 0 else 10):
                Image.new("RGB", (4, 3), (index, number, 100)).save(folder / f"{number}.png")

    def test_split_keeps_all_usable_images_in_their_class_proportions(self):
        prepare.prepare(self.raw, self.out, seed=42)
        summary = prepare.verify(self.out)
        self.assertEqual(summary["class_indices"], {key: i for i, key in enumerate(LABELS)})
        self.assertEqual(summary["labels"]["ragno"], "spider")
        self.assertEqual(summary["split_percent"], [80, 10, 10])
        self.assertEqual(summary["totals"], {"train": 88, "validation": 11, "test": 11})
        for key in LABELS:
            counts = summary["counts"][key]
            self.assertEqual(counts["train"], 16 if key == "cane" else 8)
            self.assertEqual(counts["validation"], 2 if key == "cane" else 1)
            self.assertEqual(counts["test"], counts["validation"])
        self.assertEqual(rows(self.out / "exclusions.csv"), [])
        self.assertEqual(len(list(self.raw.glob("*/*.png"))), 110)
        manifest = rows(self.out / "manifest.csv")
        self.assertEqual(len(manifest), 110)
        self.assertEqual(len({row["pixel_sha256"] for row in manifest}), 110)
        for row in manifest:
            self.assertEqual(
                (self.out / row["path"]).read_bytes(), (self.raw / row["source"]).read_bytes()
            )

    def test_seed_is_repeatable_and_order_matches_directory_loading(self):
        other = self.root / "again"
        prepare.prepare(self.raw, self.out, seed=7)
        prepare.prepare(self.raw, other, seed=7)
        for name in ("manifest.csv", "exclusions.csv", "summary.json"):
            self.assertEqual((self.out / name).read_bytes(), (other / name).read_bytes())
        manifest = rows(self.out / "manifest.csv")
        for split in ("train", "validation", "test"):
            expected = sorted(
                p.relative_to(self.out).as_posix() for p in (self.out / split).glob("*/*")
            )
            self.assertEqual([r["path"] for r in manifest if r["split"] == split], expected)
        third = self.root / "different"
        prepare.prepare(self.raw, third, seed=8)
        self.assertNotEqual(
            (self.out / "manifest.csv").read_bytes(), (third / "manifest.csv").read_bytes()
        )

    def test_bad_image_duplicate_pixels_and_conflicting_labels_are_audited(self):
        folder = self.raw / "gatto"
        (folder / "bad.jpg").write_bytes(b"bad")
        (folder / "truncated.png").write_bytes((folder / "0.png").read_bytes()[:42])
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("note", "same RGB pixels with different bytes")
        with Image.open(folder / "1.png") as original:
            original.save(folder / "copy.png", pnginfo=metadata)
        (folder / "dog.png").write_bytes((self.raw / "cane/2.png").read_bytes())
        prepare.prepare(self.raw, self.out, seed=42)
        excluded = {item["source"]: item["reason"] for item in rows(self.out / "exclusions.csv")}
        self.assertEqual(excluded["gatto/bad.jpg"], "unreadable")
        self.assertEqual(excluded["gatto/truncated.png"], "unreadable")
        self.assertEqual(excluded["gatto/copy.png"], "duplicate")
        self.assertEqual(excluded["gatto/dog.png"], "conflicting_labels")
        self.assertEqual(excluded["cane/2.png"], "conflicting_labels")

    def test_wrong_classes_and_insufficient_unique_images_do_not_publish(self):
        (self.raw / "gatto").rename(self.raw / "unknown")
        with self.assertRaisesRegex(ValueError, "gatto"):
            prepare.prepare(self.raw, self.out, seed=42)
        (self.raw / "unknown").rename(self.raw / "gatto")
        for number in range(2, 10):
            (self.raw / f"gatto/{number}.png").unlink()
        with self.assertRaisesRegex(ValueError, "gatto"):
            prepare.prepare(self.raw, self.out, seed=42)
        self.assertFalse(self.out.exists())

    def test_verification_detects_modified_files_and_stale_class_map(self):
        prepare.prepare(self.raw, self.out, seed=42)
        image = next((self.out / "train").glob("*/*"))
        original = image.read_bytes()
        image.write_bytes(b"modified")
        with self.assertRaises(ValueError):
            prepare.verify(self.out)
        image.write_bytes(original)
        summary = self.out / "summary.json"
        data = json.loads(summary.read_text(encoding="utf-8"))
        data["class_indices"]["gatto"] = 0
        summary.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            prepare.verify(self.out)

    def test_existing_destination_is_never_overwritten(self):
        self.out.mkdir()
        note = self.out / "keep.txt"
        note.write_text("untouched", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            prepare.prepare(self.raw, self.out, seed=42)
        self.assertEqual(note.read_text(encoding="utf-8"), "untouched")

    def test_recorded_seed_must_reproduce_the_same_membership(self):
        prepare.prepare(self.raw, self.out, seed=7)
        path = self.out / "summary.json"
        summary = json.loads(path.read_text(encoding="utf-8"))
        summary["seed"] = 42
        path.write_text(json.dumps(summary), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Incorrect split"):
            prepare.verify(self.out)

    def test_verification_rejects_stale_split_percentages(self):
        prepare.prepare(self.raw, self.out, seed=42)
        path = self.out / "summary.json"
        summary = json.loads(path.read_text(encoding="utf-8"))
        summary["split_percent"] = [70, 15, 15]
        path.write_text(json.dumps(summary), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "percent"):
            prepare.verify(self.out)

    def test_old_capped_split_cannot_be_reused_for_a_full_training_run(self):
        prepare.prepare(self.raw, self.out, seed=42)
        path = self.out / "summary.json"
        summary = json.loads(path.read_text(encoding="utf-8"))
        summary["balance"] = "undersample training to smallest pool"
        path.write_text(json.dumps(summary), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "capped split"):
            prepare.verify(self.out)

    def test_holdouts_use_the_same_first_two_ranked_groups_for_unequal_classes(self):
        prepare.prepare(self.raw, self.out, seed=42)
        manifest = rows(self.out / "manifest.csv")
        for key in LABELS:
            ordered = sorted(
                (r for r in manifest if r["key"] == key),
                key=lambda r: prepare.rank(r["pixel_sha256"], 42),
            )
            n = 2 if key == "cane" else 1
            self.assertEqual([r["split"] for r in ordered[:n]], ["validation"] * n)
            self.assertEqual([r["split"] for r in ordered[n : 2 * n]], ["test"] * n)
            self.assertEqual([r["split"] for r in ordered[2 * n :]], ["train"] * (8 * n))

    def test_unlisted_file_and_edited_exclusion_record_fail_verification(self):
        prepare.prepare(self.raw, self.out, seed=42)
        extra = self.out / "validation/cane/extra.jpg"
        extra.write_bytes(b"unexpected")
        with self.assertRaisesRegex(ValueError, "split files"):
            prepare.verify(self.out)
        extra.unlink()
        (self.out / "exclusions.csv").write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "exclusions.csv checksum"):
            prepare.verify(self.out)

    def test_half_up_rounding_and_smallest_usable_class_keep_both_holdouts(self):
        self.assertEqual([prepare.holdout(n) for n in (3, 14, 15, 16, 25)], [1, 1, 2, 2, 3])
        for number in range(3, 10):
            (self.raw / f"pecora/{number}.png").unlink()
        summary = prepare.prepare(self.raw, self.out, seed=42)
        self.assertEqual(summary["totals"], {"train": 81, "validation": 11, "test": 11})
        self.assertEqual(summary["counts"]["pecora"]["train"], 1)

    def test_verified_zip_download_reuse_and_preparation_need_no_extraction(self):
        buffer = io.BytesIO()
        with ZipFile(buffer, "w") as archive:
            for image in self.raw.glob("*/*"):
                archive.write(image, image.relative_to(self.root).as_posix())
            archive.writestr("translate.py", "raise RuntimeError('never execute dataset code')")
        raw_zip = buffer.getvalue()
        destination = self.root / "cache" / "animals.zip"
        digest = hashlib.sha256(raw_zip).hexdigest()
        with (
            patch.object(download, "SHA256", digest),
            patch.object(download, "urlopen", return_value=io.BytesIO(raw_zip)) as request,
        ):
            download.download(destination)
            download.download(destination)
            request.assert_called_once()
            prepare.prepare(destination, self.out, seed=42)
        self.assertEqual(prepare.verify(self.out)["archive_sha256"], digest)
        self.assertFalse((destination.parent / "translate.py").exists())

    def test_invalid_fresh_or_cached_download_cannot_be_used(self):
        archive = self.root / "animals.zip"
        with (
            patch.object(download, "urlopen", return_value=io.BytesIO(b"unexpected response")),
            self.assertRaisesRegex(ValueError, "SHA-256"),
        ):
            download.download(archive)
        self.assertFalse(archive.exists())
        archive.write_bytes(b"bad cached bytes")
        with patch.object(download, "urlopen") as request:
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                download.download(archive)
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                prepare.prepare(archive, self.out, seed=42)
            request.assert_not_called()
        self.assertEqual(archive.read_bytes(), b"bad cached bytes")


if __name__ == "__main__":
    unittest.main()
