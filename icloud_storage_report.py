#!/usr/bin/env python3
"""Create storage reports for iCloud Drive."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path


DEFAULT_ICLOUD = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "reports"


def iter_files(root: Path):
    for path in root.rglob("*"):
        try:
            if path.is_file():
                yield path, path.stat().st_size
        except OSError:
            continue


def extension_for(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    return suffix or "[none]"


def human_mb(size_bytes: int) -> float:
    return size_bytes / 1024 / 1024


def main() -> int:
    parser = argparse.ArgumentParser(description="Report large files in iCloud Drive.")
    parser.add_argument("root", nargs="?", type=Path, default=DEFAULT_ICLOUD)
    parser.add_argument("--threshold-mb", type=int, default=100)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--folder-depth", type=int, default=2)
    parser.add_argument("--top-folders", type=int, default=50)
    args = parser.parse_args()

    root = args.root.expanduser()
    if not root.is_dir():
        raise SystemExit(f"iCloud path not found: {root}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    files_csv = args.output_dir / f"files-over-{args.threshold_mb}MB-{stamp}.csv"
    ext_csv = args.output_dir / f"extension-summary-{stamp}.csv"
    folders_csv = args.output_dir / f"top-folders-{stamp}.csv"

    threshold_bytes = args.threshold_mb * 1024 * 1024
    large_files: list[tuple[int, Path]] = []
    ext_count: dict[str, int] = defaultdict(int)
    ext_bytes: dict[str, int] = defaultdict(int)
    folder_bytes: dict[Path, int] = defaultdict(int)

    for path, size in iter_files(root):
        if size >= threshold_bytes:
            large_files.append((size, path))
        ext = extension_for(path)
        ext_count[ext] += 1
        ext_bytes[ext] += size

        for parent in path.parents:
            if parent == root:
                break
            depth = len(parent.relative_to(root).parts)
            if depth <= args.folder_depth:
                folder_bytes[parent] += size

    large_files.sort(reverse=True, key=lambda item: item[0])

    with files_csv.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["size_bytes", "size_mb", "path"])
        for size, path in large_files:
            writer.writerow([size, f"{human_mb(size):.2f}", str(path)])

    with ext_csv.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["extension", "count", "total_bytes", "total_mb"])
        for ext in sorted(ext_bytes, key=lambda key: ext_bytes[key], reverse=True):
            writer.writerow([ext, ext_count[ext], ext_bytes[ext], f"{human_mb(ext_bytes[ext]):.2f}"])

    folder_rows = [(size, folder) for folder, size in folder_bytes.items()]
    folder_rows.sort(reverse=True, key=lambda item: item[0])

    with folders_csv.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["size_bytes", "size_mb", "path"])
        for size, folder in folder_rows[: args.top_folders]:
            writer.writerow([size, f"{human_mb(size):.2f}", str(folder)])

    print("Wrote:")
    print(f"  {files_csv}")
    print(f"  {ext_csv}")
    print(f"  {folders_csv}")
    print()
    print(f"Largest files over {args.threshold_mb}MB:")
    for size, path in large_files[:20]:
        print(f"{human_mb(size):9.2f} MB  {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
