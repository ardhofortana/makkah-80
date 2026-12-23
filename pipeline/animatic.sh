#!/usr/bin/env bash
# 80-second grey-box animatic: data -> assemble -> render -> video.
#   bash pipeline/animatic.sh            # all steps; the render can be resumed if interrupted
#   STEP=1 bash pipeline/animatic.sh     # full 24 fps (default: every 2nd frame, doubled to 24 fps)
#   JOBS=4 bash pipeline/animatic.sh     # number of parallel render processes (default 1; Cycles already uses all cores)
#   OUT=cache/animatic_v2 BLEND=cache/animatic_v2.blend bash pipeline/animatic.sh   # separate version
# The Python for the data steps needs numpy, scipy, Pillow (PY=... to choose the interpreter).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}; BLENDER=${BLENDER:-blender}; STEP=${STEP:-2}; JOBS=${JOBS:-1}
OUT=${OUT:-cache/animatic}; BLEND=${BLEND:-cache/animatic.blend}; mkdir -p "$OUT/frames"

[ -f cache/dem_srtm.npz ] || $PY source/data/fetch_dem.py
[ -f cache/osm_core.xml ] || $PY source/data/fetch_osm.py
[ -f cache/terrain_scene.npz ] || $PY source/data/make_terrain.py

if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  $BLENDER -b --python source/build_animatic.py -- --out "$BLEND" 2>&1 | grep -E '^\[build\]|Error|Traceback'
fi

# the render is split evenly over JOBS processes (each skips frames that already exist)
pids=()
for j in $(seq 0 $((JOBS-1))); do
  a=$(python3 -c "print(80*$j/$JOBS)"); b=$(python3 -c "print(80*($j+1)/$JOBS)")
  $BLENDER -b "$BLEND" --python source/render_frames.py -- --step "$STEP" --from "$a" --to "$b" --spp "${SPP:-8}" --out "$OUT/frames" \
    > "$OUT/render_$j.log" 2>&1 &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done

# clean video (no text) and a review copy with a time code
FPS_IN=$((24 / STEP))
ffmpeg -y -loglevel error -framerate "$FPS_IN" -pattern_type glob -i "$OUT/frames/f_*.png" \
  -vf "fps=24,format=yuv420p" -c:v libx264 -crf 18 -preset medium "$OUT/makkah80_animatic.mp4"
ffmpeg -y -loglevel error -i "$OUT/makkah80_animatic.mp4" \
  -vf "drawtext=text='%{eif\:t\:d}.%{eif\:mod(t*10\,10)\:d} s':x=12:y=h-34:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.5" \
  -c:v libx264 -crf 20 -preset medium "$OUT/makkah80_animatic_tinjauan.mp4" || echo "drawtext not available; review copy skipped"
ls -la "$OUT"/*.mp4
