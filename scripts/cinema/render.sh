#!/bin/bash
# Offline source for the opening. Run from any directory on macOS.
set -eu
cd "$(dirname "$0")/../.."
base="$PWD"
export GK_WORK="$(mktemp -d)"
echo "Writing master frames to $GK_WORK"
(cd "$GK_WORK" && sips -j "$base/scripts/cinema/print.js" "$base/images/tee.webp" --out "$GK_WORK")
render() {
  WIDTH="$1" SAMPLES="$2" FRAMES="$3" \
    "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" \
    -b --factory-startup -t 6 --python-exit-code 1 --python scripts/cinema/launch.py
}
OVERHEAD=1 render 1920 22 0
render 1280 8 "$(seq 1 144 | paste -sd , -)"
mkdir -p images/launch
cwebp -quiet -q 92 "$GK_WORK/f000.png" -o images/address.webp
cwebp -quiet -q 94 "$GK_WORK/overhead.png" -o images/ball.webp
for n in $(seq 1 144); do
  i=$(printf '%03d' "$n")
  cwebp -quiet -q 83 -m 5 "$GK_WORK/f$i.png" -o "images/launch/$i.webp"
done
