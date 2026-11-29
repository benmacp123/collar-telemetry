"""Fetch the Acopian Center vulture data package and write its committed parts.

Optional: the committed files in ``data/raw/`` are what the analysis reads,
so nothing else needs network access. Run this only to rebuild them, with
``make fetch-acopian``. No account is needed: the package is the published,
fixed version on the Movebank Data Repository
(https://doi.org/10.5441/001/1.f3qt46r2, CC BY 4.0), not the live study.

The script downloads the four original files into ``build/acopian/``,
checks each against the MD5 the repository publishes, keeps only the
columns the loaders and the frozen flat-activity cue read (the rest are
dropped to keep the repository small), and splits the GPS and accessory
events into parts under GitHub's size limit with ``split_events.py``.
Only counts are printed, never positions or alerts: the whole study is
held out unseen.

Usage:
    python scripts/fetch_acopian.py [--max-mb 50]
"""

import argparse
import csv
import hashlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BUILD = ROOT / "build" / "acopian"
STEM = "Vultures Acopian Center USA GPS_2003-2021"
BITSTREAMS = "https://datarepository.movebank.org/server/api/core/bitstreams"

# Published file name -> (bitstream id, MD5), read from the repository item
# (handle 10255/move.1306) on 2026-11-29.
FILES = {
    f"{STEM}-gps.csv": (
        "b5c678b9-dca2-4710-a41d-a6f76af96ba6",
        "8284f634ece5fe79ba634a01dea8c992",
    ),
    f"{STEM}-accessory.csv": (
        "a03ae126-ac6d-4517-be6a-b5d93b8d316f",
        "6e8cd73b04f6f5877c6e6ba8078b8fc0",
    ),
    f"{STEM}-reference-data.csv": (
        "b28eb248-fa17-4ae4-9782-005728201943",
        "c797e7040f4f1de9328c553b0ff79f40",
    ),
    "README.txt": (
        "04a17a03-94a6-4e2b-b4aa-f3d9878b11e1",
        "f6385fed05a3ea22db7c77f35c3d204a",
    ),
}

ID_COLUMNS = ("tag-local-identifier", "individual-local-identifier")

# What survives pruning. ``visible`` carries Movebank's outlier flags, so the
# separate outlier columns add nothing the loader uses.
KEPT = {
    "gps": (
        "visible",
        "timestamp",
        "location-long",
        "location-lat",
        "gps:hdop",
        "sensor-type",
    )
    + ID_COLUMNS,
    "accessory": (
        "visible",
        "timestamp",
        "external-temperature",
        "gt:activity-count",
        "mw:activity-count",
        "tag-battery-voltage",
        "tag-voltage",
        "sensor-type",
    )
    + ID_COLUMNS,
}


def md5(path: Path) -> str:
    """The MD5 digest of a file, read in chunks.

    Args:
        path: The file.

    Returns:
        The hex digest.
    """
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(name: str) -> Path:
    """Download one package file unless a copy with the right MD5 is cached.

    Args:
        name: The file's published name, a key of ``FILES``.

    Returns:
        The local path under ``build/acopian/``.

    Raises:
        RuntimeError: If the downloaded file's MD5 is not the published one.
    """
    bitstream, expected = FILES[name]
    path = BUILD / name
    if path.exists() and md5(path) == expected:
        return path
    BUILD.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".part")
    with urllib.request.urlopen(f"{BITSTREAMS}/{bitstream}/content") as response:
        with open(partial, "wb") as handle:
            shutil.copyfileobj(response, handle)
    if md5(partial) != expected:
        raise RuntimeError(f"{name}: MD5 does not match the repository's")
    partial.replace(path)
    return path


def prune(source: Path, target: Path, columns: tuple[str, ...]) -> int:
    """Copy an event CSV keeping only the named columns, rows in file order.

    Args:
        source: The full event file.
        target: Where to write the pruned copy.
        columns: The columns to keep, in this order.

    Returns:
        The number of data rows written.

    Raises:
        KeyError: If a named column is not in the source header.
    """
    with open(source, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = set(columns) - set(reader.fieldnames or [])
        if missing:
            raise KeyError(f"{source.name} has no column {sorted(missing)}")
        with open(target, "w", newline="", encoding="utf-8") as out:
            writer = csv.DictWriter(
                out, fieldnames=columns, extrasaction="ignore", lineterminator="\n"
            )
            writer.writeheader()
            rows = 0
            for row in reader:
                writer.writerow(row)
                rows += 1
    return rows


def main() -> None:
    """Download, check, prune and split the package into ``data/raw/``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--max-mb", type=float, default=50)
    args = parser.parse_args()

    paths = {name: download(name) for name in FILES}
    reference = RAW / f"{STEM}-reference-data.csv"
    shutil.copyfile(paths[f"{STEM}-reference-data.csv"], reference)
    shutil.copyfile(paths["README.txt"], RAW / "ACOPIAN.md")

    for kind, columns in KEPT.items():
        pruned = BUILD / f"{STEM}-{kind}-pruned.csv"
        rows = prune(paths[f"{STEM}-{kind}.csv"], pruned, columns)
        print(f"{kind}: {rows} rows kept, {len(columns)} columns", flush=True)
        for old in RAW.glob(f"{STEM}-{kind}-*.csv"):
            old.unlink()
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "split_events.py"),
                str(pruned),
                str(reference),
                str(RAW / f"{STEM}-{kind}"),
                "--max-mb",
                str(args.max_mb),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
