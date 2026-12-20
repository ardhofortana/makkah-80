#!/usr/bin/env bash
# Animatic kotak abu-abu 80 detik: data -> rakit -> render -> video.
#   bash pipeline/animatic.sh            # semua langkah; render bisa dilanjutkan bila terputus
#   STEP=1 bash pipeline/animatic.sh     # 24 fps penuh (bawaan: setiap 2 frame, digandakan ke 24 fps)
#   JOBS=4 bash pipeline/animatic.sh     # jumlah proses render paralel (bawaan 1; Cycles sudah memakai semua inti)
#   OUT=cache/animatic_v2 BLEND=cache/animatic_v2.blend bash pipeline/animatic.sh   # versi terpisah
# Python untuk langkah data butuh numpy, scipy, Pillow (PY=... untuk memilih interpreter).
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

# render dibagi rata ke JOBS proses (masing-masing melewati frame yang sudah ada)
pids=()
for j in $(seq 0 $((JOBS-1))); do
  a=$(python3 -c "print(80*$j/$JOBS)"); b=$(python3 -c "print(80*($j+1)/$JOBS)")
  $BLENDER -b "$BLEND" --python source/render_frames.py -- --step "$STEP" --from "$a" --to "$b" --spp "${SPP:-8}" --out "$OUT/frames" \
    > "$OUT/render_$j.log" 2>&1 &
  pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done

# video bersih (tanpa teks) dan salinan tinjauan dengan kode waktu
FPS_IN=$((24 / STEP))
ffmpeg -y -loglevel error -framerate "$FPS_IN" -pattern_type glob -i "$OUT/frames/f_*.png" \
  -vf "fps=24,format=yuv420p" -c:v libx264 -crf 18 -preset medium "$OUT/makkah80_animatic.mp4"
ffmpeg -y -loglevel error -i "$OUT/makkah80_animatic.mp4" \
  -vf "drawtext=text='%{eif\:t\:d}.%{eif\:mod(t*10\,10)\:d} dtk':x=12:y=h-34:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.5" \
  -c:v libx264 -crf 20 -preset medium "$OUT/makkah80_animatic_tinjauan.mp4" || echo "drawtext tidak tersedia; salinan tinjauan dilewati"
ls -la "$OUT"/*.mp4
