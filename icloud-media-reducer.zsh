#!/bin/zsh
set -euo pipefail

ROOT="${1:-$HOME/Library/Mobile Documents/com~apple~CloudDocs}"
OUT_DIR="${2:-./icloud_reduced_media}"
MIN_MB="${3:-50}"
MODE="${4:---dry-run}"

if [[ ! -d "$ROOT" ]]; then
  echo "iCloud path not found: $ROOT" >&2
  exit 1
fi

if [[ "$MODE" != "--dry-run" && "$MODE" != "--apply" ]]; then
  echo "Usage: $0 [icloud_path] [output_dir] [min_mb] [--dry-run|--apply]" >&2
  exit 1
fi

threshold_bytes=$(( MIN_MB * 1024 * 1024 ))
has_ffmpeg=0
if command -v ffmpeg >/dev/null 2>&1; then
  has_ffmpeg=1
fi

mkdir -p "$OUT_DIR"

echo "Mode: $MODE"
echo "Input: $ROOT"
echo "Output: $OUT_DIR"
echo "Minimum size: ${MIN_MB}MB"
echo

find "$ROOT" -type f -exec stat -f '%z	%N' {} + 2>/dev/null \
  | awk -F '\t' -v min="$threshold_bytes" '$1 >= min {print}' \
  | while IFS=$'\t' read -r size source_file; do
      lower="${source_file:l}"
      rel="${source_file#$ROOT/}"
      safe_rel="${rel//\//__}"
      mb="$(awk -v b="$size" 'BEGIN {printf "%.2f", b / 1024 / 1024}')"

      case "$lower" in
        *.jpg|*.jpeg|*.png|*.heic)
          output_file="$OUT_DIR/${safe_rel%.*}.jpg"
          echo "IMAGE ${mb}MB: $source_file"
          echo "  -> $output_file"
          if [[ "$MODE" == "--apply" ]]; then
            sips -s format jpeg -s formatOptions 75 --resampleHeightWidthMax 2560 "$source_file" --out "$output_file" >/dev/null
          fi
          ;;
        *.mov|*.mp4|*.mpg|*.mpeg|*.m4v|*.f4v)
          output_file="$OUT_DIR/${safe_rel%.*}.mp4"
          echo "VIDEO ${mb}MB: $source_file"
          echo "  -> $output_file"
          if [[ "$has_ffmpeg" -eq 0 ]]; then
            echo "  skipped: ffmpeg is not installed"
          elif [[ "$MODE" == "--apply" ]]; then
            ffmpeg -nostdin -y -i "$source_file" -vf "scale='min(1920,iw)':-2" -c:v libx264 -crf 24 -preset medium -c:a aac -b:a 128k "$output_file"
          fi
          ;;
      esac
    done

echo
echo "Done. Review compressed copies before deleting or replacing originals in iCloud."
