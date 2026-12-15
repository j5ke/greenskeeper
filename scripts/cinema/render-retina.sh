#!/bin/bash
# Run from anywhere on macOS. Use a new GK_WORK when changing the camera.
set -euo pipefail
cd "$(dirname "$0")/../.."
base="$PWD"
export GK_WORK="${GK_WORK:-$(mktemp -d)}"
mkdir -p "$GK_WORK"
echo "Overscan masters: $GK_WORK"
(cd "$GK_WORK" && sips -j "$base/scripts/cinema/print.js" "$base/images/tee.webp" --out "$GK_WORK")
export MACRO="$(seq 0 62 | paste -sd, -)"
export AERIAL="$(seq 50 299 | paste -sd, -)"
"${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" -b --factory-startup -t 8 \
  --python-exit-code 1 --python scripts/cinema/retina.py
"${BLENDER_PYTHON:-/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13}" scripts/cinema/streams.py
