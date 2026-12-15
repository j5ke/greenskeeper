#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
base="$PWD"
export GK_WORK="${GK_WORK:-$(mktemp -d)}"
mkdir -p "$GK_WORK"
(cd "$GK_WORK" && sips -j "$base/scripts/cinema/print.js" "$base/images/tee.webp" --out "$GK_WORK")
WIDTH=960 SAMPLES=8 FRAMES="" SHORT_MACRO=1 \
  "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" \
  -b --factory-startup -t 6 --python-exit-code 1 --python scripts/cinema/launch.py
WIDTH=960 SAMPLES=3 SHOTS="$(seq 80 479 | paste -sd, -)" \
  "${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}" \
  -b --factory-startup -t 8 --python-exit-code 1 --python scripts/cinema/flyover.py
"${BLENDER_PYTHON:-/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13}" scripts/cinema/sky.py $(seq 80 164)
python3 scripts/cinema/short-film.py
