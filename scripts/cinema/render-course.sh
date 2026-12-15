#!/bin/bash
# Rebuild the cameras after the opening. Rigs are independent and deterministic.
set -eu
cd "$(dirname "$0")/../.."
base="$PWD"
export GK_WORK="${GK_WORK:-$(mktemp -d)}"
mkdir -p "$GK_WORK" images/round
echo "Writing master frames to $GK_WORK"
(cd "$GK_WORK" && sips -j "$base/scripts/cinema/print.js" "$base/images/tee.webp" --out "$GK_WORK")
segment() {
  local start="$1" end="$2" width="$3" samples="$4" quality="$5"
  WIDTH="$width" SAMPLES="$samples" SHOTS="$(seq "$start" "$end" | paste -sd , -)" \
    "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" \
    -b --factory-startup -t 7 --python-exit-code 1 --python scripts/cinema/round.py
  for n in $(seq "$start" "$end"); do
    i=$(printf '%04d' "$n")
    cwebp -quiet -q "$quality" -m 5 "$GK_WORK/r$i.png" -o "images/round/$i.webp"
  done
}
segment 120 398 960 4 74
segment 399 425 1024 5 78
segment 426 672 960 4 74
segment 673 698 1024 5 78
segment 699 863 960 4 74
segment 864 980 1024 5 78
