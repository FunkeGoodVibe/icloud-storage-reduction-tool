#!/usr/bin/env python3
"""Create smaller media copies from large iCloud Drive files."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


DEFAULT_ICLOUD = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "reduced_media"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic"}
VIDEO_EXTS = {".mov", ".mp4", ".mpg", ".mpeg", ".m4v", ".f4v"}


def iter_candidate_files(root: Path, min_bytes: int):
    for path in root.rglob("*"):
        try:
            if not path.is_file():
                continue
            if path.stat().st_size < min_bytes:
                continue
        except OSError:
            continue

        suffix = path.suffix.lower()
        if suffix in IMAGE_EXTS or suffix in VIDEO_EXTS:
            yield path, path.stat().st_size


def output_name(root: Path, source: Path, output_dir: Path, suffix: str) -> Path:
    relative = source.relative_to(root)
    safe_stem = "__".join(relative.with_suffix("").parts)
    return output_dir / f"{safe_stem}{suffix}"


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def compress_image(source: Path, output: Path) -> None:
    run(
        [
            "sips",
            "-s",
            "format",
            "jpeg",
            "-s",
            "formatOptions",
            "75",
            "--resampleHeightWidthMax",
            "2560",
            str(source),
            "--out",
            str(output),
        ]
    )


def compress_video(source: Path, output: Path, crf: int, max_width: int) -> None:
    run(
        [
            "ffmpeg",
            "-nostdin",
            "-y",
            "-i",
            str(source),
            "-vf",
            f"scale='min({max_width},iw)':-2",
            "-c:v",
            "libx264",
            "-crf",
            str(crf),
            "-preset",
            "medium",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            str(output),
        ]
    )


def mb(size_bytes: int) -> float:
    return size_bytes / 1024 / 1024


def main() -> int:
    parser = argparse.ArgumentParser(description="Create compressed copies of large iCloud media files.")
    parser.add_argument("root", nargs="?", type=Path, default=DEFAULT_ICLOUD)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--min-mb", type=int, default=100)
    parser.add_argument("--apply", action="store_true", help="Actually create compressed copies.")
    parser.add_argument("--crf", type=int, default=24, help="Video quality. Higher is smaller/lower quality.")
    parser.add_argument("--max-width", type=int, default=1920)
    args = parser.parse_args()

    root = args.root.expanduser()
    if not root.is_dir():
        raise SystemExit(f"iCloud path not found: {root}")

    has_sips = shutil.which("sips") is not None
    has_ffmpeg = shutil.which("ffmpeg") is not None
    if args.apply and not has_sips:
        raise SystemExit("Cannot compress images: macOS 'sips' command was not found.")
    if args.apply and not has_ffmpeg:
        raise SystemExit("Cannot compress videos: ffmpeg was not found. Install with: brew install ffmpeg")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    min_bytes = args.min_mb * 1024 * 1024

    print(f"Mode: {'apply' if args.apply else 'dry-run'}")
    print(f"Input: {root}")
    print(f"Output: {args.output_dir}")
    print(f"Minimum size: {args.min_mb}MB")
    print()

    for source, size in iter_candidate_files(root, min_bytes):
        suffix = source.suffix.lower()
        if suffix in IMAGE_EXTS:
            output = output_name(root, source, args.output_dir, ".jpg")
            print(f"IMAGE {mb(size):.2f}MB: {source}")
            print(f"  -> {output}")
            if args.apply:
                compress_image(source, output)
        elif suffix in VIDEO_EXTS:
            output = output_name(root, source, args.output_dir, ".mp4")
            print(f"VIDEO {mb(size):.2f}MB: {source}")
            print(f"  -> {output}")
            if not has_ffmpeg:
                print("  skipped: ffmpeg is not installed")
            elif args.apply:
                compress_video(source, output, args.crf, args.max_width)

    print()
    print("Done. Review compressed copies before deleting or replacing originals in iCloud.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
