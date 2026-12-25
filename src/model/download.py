"""Download or reuse the pinned Animals-10 v2 ZIP without extracting its contents."""

import argparse
import hashlib
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen

DATA = Path(__file__).resolve().parent / "data"
ARCHIVE = DATA / "animals10-v2.zip"
DATASET = "alessiocorrado99/animals10"
VERSION = 2
URL = f"https://api.kaggle.com/v1/datasets/download/{DATASET}?datasetVersionNumber={VERSION}"
SHA256 = "7cc26ac33a558a3c1e5ab536c1a29e597b48c197e7ed820eb83dc3721f4cfff6"


def check_archive(path: Path) -> str:
    """Return the SHA-256 of a known v2 archive or reject unexpected bytes."""
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != SHA256:
        raise ValueError(f"Animals-10 v{VERSION} SHA-256 mismatch: expected {SHA256}, got {actual}")
    return actual


def download(destination: Path) -> None:
    """Cache one verified archive. An existing file is checked offline and never replaced."""
    if destination.exists():
        check_archive(destination)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        partial = Path(temp) / "download.zip"
        with urlopen(URL, timeout=90) as response, partial.open("xb") as stream:
            shutil.copyfileobj(response, stream, length=1024 * 1024)
        check_archive(partial)
        if destination.exists():
            check_archive(destination)
        else:
            partial.rename(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE, help="ZIP cache path")
    args = parser.parse_args()
    print(f"Checking {args.archive}" if args.archive.exists() else f"Downloading {URL}", flush=True)
    try:
        download(args.archive)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Download failed: {error}\n")
    print(f"Verified {args.archive}\nSHA-256 {SHA256}")


if __name__ == "__main__":
    main()
