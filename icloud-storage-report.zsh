#!/bin/zsh
set -euo pipefail

ROOT="${1:-$HOME/Library/Mobile Documents/com~apple~CloudDocs}"
THRESHOLD_MB="${2:-100}"
OUT_DIR="${3:-./icloud_reports}"

if [[ ! -d "$ROOT" ]]; then
  echo "iCloud path not found: $ROOT" >&2
  exit 1
fi

mkdir -p "$OUT_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
FILES_CSV="$OUT_DIR/files-over-${THRESHOLD_MB}MB-$STAMP.csv"
EXT_CSV="$OUT_DIR/extension-summary-$STAMP.csv"
FOLDER_CSV="$OUT_DIR/top-folders-$STAMP.csv"

escape_csv() {
  local value="$1"
  value="${value//\"/\"\"}"
  printf '"%s"' "$value"
}

threshold_bytes=$(( THRESHOLD_MB * 1024 * 1024 ))

echo "size_bytes,size_mb,path" > "$FILES_CSV"
echo "extension,count,total_bytes,total_mb" > "$EXT_CSV"
echo "size_on_disk,path" > "$FOLDER_CSV"

tmp_files="$(mktemp)"
trap 'rm -f "$tmp_files"' EXIT

find "$ROOT" -type f -exec stat -f '%z	%N' {} + 2>/dev/null > "$tmp_files"

awk -F '\t' -v min="$threshold_bytes" '
  $1 >= min {
    printf "%d,%.2f,", $1, $1 / 1024 / 1024
    path=$2
    gsub(/"/, "\"\"", path)
    printf "\"%s\"\n", path
  }
' "$tmp_files" | sort -t, -k1,1nr >> "$FILES_CSV"

awk -F '\t' '
  function extension(path, base, n, parts) {
    base = path
    sub(/^.*\//, "", base)
    n = split(base, parts, ".")
    if (n < 2) return "[none]"
    return tolower(parts[n])
  }
  {
    ext = extension($2)
    count[ext] += 1
    bytes[ext] += $1
  }
  END {
    for (ext in bytes) {
      printf "\"%s\",%d,%d,%.2f\n", ext, count[ext], bytes[ext], bytes[ext] / 1024 / 1024
    }
  }
' "$tmp_files" | sort -t, -k3,3nr >> "$EXT_CSV"

find "$ROOT" -maxdepth 2 -type d -print0 2>/dev/null \
  | xargs -0 du -sh 2>/dev/null \
  | sort -h \
  | tail -50 \
  | while IFS=$'\t' read -r size file_path; do
      printf '%s,' "$size" >> "$FOLDER_CSV"
      escape_csv "$file_path" >> "$FOLDER_CSV"
      printf '\n' >> "$FOLDER_CSV"
    done

echo "Wrote:"
echo "  $FILES_CSV"
echo "  $EXT_CSV"
echo "  $FOLDER_CSV"
echo
echo "Largest files over ${THRESHOLD_MB}MB:"
column -s, -t "$FILES_CSV" | head -20
