#!/usr/bin/env bash
# Render the film (0-80 s, 1,921 frames) with the complete look chain: beauty on the GPU, compositing on the CPU at the same time.
#   bash ~/makkah/makkah-80/server/render_film.sh                     # preview: 1280 px, 64 samples
#   W=1920 SPP=128 RANGE=1-481 bash ~/makkah/makkah-80/server/render_film.sh
# The scene (BLEND, default cache/film.blend, all modules in detail) is built first if it does not exist yet.
# Can be repeated or resumed: frames that are already rendered or composited are skipped.
# SEND_TO=results/final W=3840 SPP=128 VIDEO=0 OUT=~/makkah/final ...   # every 2 seconds of film go to R2 at once (upload_segments.py); SEND_TO=-: segments stay in OUT
# NP=2: two render processes at once on one GPU; while one prepares a frame on the CPU, the other uses the GPU.
# Result: ~/makkah/film_preview/film_preview.mp4, film_preview_timecode.mp4, contact_sheet.jpg,
# report.txt.
set -euo pipefail
. "${WORK:-$HOME/makkah}/env.sh"
exec 8>"$WORK/.render_film.lock"   # only one film render at a time (a queue may call this twice)
flock -n 8 || { echo "Another process is already rendering the film; not started twice."; exit 0; }
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
OUT="${OUT:-$WORK/film_preview}"; LOG="$OUT/log"; mkdir -p "$OUT" "$LOG"
W=${W:-1280}; SPP=${SPP:-64}; NW=${NW:-3}; NP=${NP:-1}; RANGE=${RANGE:-1-1921}; SUNW=${SUNW:-1024}
export PHYSIKA_FX_QUALITY=${PHYSIKA_FX_QUALITY:-final}
export PHYSIKA_FX_STRICT=${PHYSIKA_FX_STRICT:-1}
REP="$OUT/report.txt"
say() { echo; echo "== $(date -u '+%H:%M') $*"; }
note() { echo "$*" | tee -a "$REP"; }

say "1/5 Code and data"
mkdir -p cache
if [ ! -f cache/terrain_scene.npz ] || [ ! -f cache/osm_core.xml ]; then
  # the terrain and map data of the film (branch arsip-media); without that branch the data is downloaded again, and OpenStreetMap may have changed since
  { git fetch -q origin arsip-media && git show FETCH_HEAD:data/snapshot_data_2026-12-20.tar.gz | tar xz -C cache; } || {
    echo "No data snapshot; downloading terrain and map"; [ -f cache/dem_srtm.npz ] || "$PYTHON" source/data/fetch_dem.py
    [ -f cache/osm_core.xml ] || "$PYTHON" source/data/fetch_osm.py; "$PYTHON" source/data/make_terrain.py; }
fi
note "Film render, started $(date -u '+%Y-%m-%d %H:%M UTC'), commit $(git rev-parse --short HEAD), frames $RANGE, $W px, $SPP samples"

say "2/5 Scene"
BLEND=${BLEND:-cache/film.blend}
MODS=terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons
DET=${DET:-terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons}
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  t0=$SECONDS
  "$BLENDER" -b --python source/build_animatic.py -- --modules "$MODS" --detail "$DET" \
    --mats final --render final --out "$BLEND" >"$LOG/build.log" 2>&1 \
    || { tail -30 "$LOG/build.log"; echo "Building the scene FAILED (log: $LOG/build.log)"; exit 1; }
  grep -E '^\[build\]|^\[physika' "$LOG/build.log" | tail -20
  note "Build: $((SECONDS-t0)) s"
fi
note "Scene: $BLEND ($(du -h "$BLEND" | cut -f1))"

A=${RANGE%-*}; B=${RANGE#*-}
FR=$(seq -s, "$A" "$B"); T=$("$PYTHON" -c "print(','.join(f'{(f-1)/24:.4f}' for f in range($A, $B + 1)))")
N=$((B - A + 1))

say "3/5 Sun shadow maps ($N frames, $SUNW px)"
t0=$SECONDS
"$BLENDER" -b "$BLEND" --python source/render_pass.py -- sunmap --times "$T" --w "$SUNW" --step "${SUNSTEP:-6}" --out "$OUT" \
  >"$LOG/sunmap.log" 2>&1 || { tail -20 "$LOG/sunmap.log"; exit 1; }
note "Sun maps: $((SECONDS-t0)) s"

say "4/5 Beauty on the GPU + $NW compositing workers on the CPU (watch: tail -f $LOG/beauty.log)"
DONE="$OUT/.render_done"; rm -f "$DONE"
pids=()
for k in $(seq 0 $((NW - 1))); do
  BLENDER=$BLENDER "$PYTHON" pipeline/look/comp_watch.py "$OUT" --frames "$FR" --worker "$k" --workers "$NW" --done "$DONE" \
    >"$LOG/comp_$k.log" 2>&1 &
  pids+=($!)
done
seg=""; rm -f "$DONE.comp"
if [ -n "${SEND_TO:-}" ]; then
  "$PYTHON" server/upload_segments.py "$OUT" "$A" "$B" "$SEND_TO" --done "$DONE" >"$LOG/segments.log" 2>&1 & seg=$!
fi
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits -l 5 >"$LOG/gpu.csv" 2>/dev/null & smi=$!
t0=$SECONDS
rc=1
for try in 1 2 3; do          # 1,921 renders in one process: if Blender stops halfway, go on with the next frame
  rc=0; bp=()
  for k in $(seq 0 $((NP - 1))); do      # NP processes: consecutive parts, cut at multiples of 48 frames (the segments of upload_segments.py)
    Tk=$("$PYTHON" -c "
A, B, n, k = $A, $B, $NP, $k
c = [A] + [f for f in range(1 + 48 * ((A - 1) // 48 + 1), B + 1, 48)]      # start of every segment
i = [round(j * len(c) / n) for j in range(n + 1)]
a = c[i[k]] if i[k] < len(c) else B + 1; b = c[i[k + 1]] - 1 if i[k + 1] < len(c) else B
print(','.join(f'{(f - 1) / 24:.4f}' for f in range(a, b + 1)))")
    [ -n "$Tk" ] || continue
    ( set -o pipefail; "$BLENDER" -b "$BLEND" --python source/render_pass.py -- beauty --times "$Tk" --w "$W" --spp "$SPP" --out "$OUT" 2>&1 \
      | tee -a "$LOG/beauty.log" | grep --line-buffered -E '^\[pass\] (device|window)|Error|Traceback' ) &
    bp+=($!)
  done
  for p in "${bp[@]}"; do wait "$p" || rc=$?; done
  left=$(for f in $(seq "$A" "$B"); do [ -f "$OUT/beauty_$(printf %04d "$f").exr" ] || echo; done | wc -l)
  [ "$left" -eq 0 ] && break
  echo "Beauty stopped (attempt $try), $left frames left; resuming"
done
touch "$DONE"
crc=0; for p in "${pids[@]}"; do wait "$p" || crc=1; done
kill $smi 2>/dev/null || true
if [ -n "$seg" ]; then touch "$DONE.comp"; wait "$seg" || crc=1; tail -3 "$LOG/segments.log"; fi
el=$((SECONDS - t0))

say "5/5 Report and video"
done_n=$(for f in $(seq "$A" "$B"); do [ -f "$OUT/comp/comp_$(printf %04d "$f").png" ] && echo; done | wc -l)
note "Finished $(date -u '+%H:%M UTC'): $done_n of $N frames composited in $el s ($(( el / (N > 0 ? N : 1) )) s/frame effective)"
note "Beauty average: $(grep -oE '^\[pass\] beauty f[0-9]+ t=[0-9.]+ [0-9]+ s' "$LOG/beauty.log" | awk '{s+=$(NF-1); n++} END {printf "%.1f s/frame (%d frames)", n ? s/n : 0, n}')"
note "Slowest beauty: $(grep -oE '^\[pass\] beauty f[0-9]+ t=[0-9.]+ [0-9]+ s' "$LOG/beauty.log" | sort -k5 -n | tail -3 | awk '{printf "%s %s %ss; ", $3, $4, $5}')"
note "Compositing average: $(cat "$LOG"/comp_*.log | grep -oE '^\[comp\] f[0-9]+ t=[0-9.]+ [0-9]+ s' | awk '{s+=$(NF-1); n++} END {printf "%.1f s/frame per worker (%d frames)", n ? s/n : 0, n}')"
note "Peak GPU memory: $(cut -d, -f1 "$LOG/gpu.csv" | sort -n | tail -1) MiB"
"$PYTHON" - "$OUT" "$A" "$B" <<'EOF' && note "Contact sheet: $OUT/contact_sheet.jpg"
import os, sys
from PIL import Image, ImageDraw
d, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
fs = [f for f in range(a, b + 1) if os.path.exists(f'{d}/comp/comp_{f:04d}.png')]
pick = [fs[round(i * (len(fs) - 1) / 15)] for i in range(16)] if len(fs) >= 16 else fs
W, H = 640, 360; cols = 4; rows = (len(pick) + cols - 1) // cols
sheet = Image.new('RGB', (W * cols, H * rows))
for i, f in enumerate(pick):
    im = Image.open(f'{d}/comp/comp_{f:04d}.png').convert('RGB').resize((W, H), Image.LANCZOS)
    ImageDraw.Draw(im).text((8, 6), f'{(f - 1) / 24:.2f} s', fill=(255, 255, 0))
    sheet.paste(im, ((i % cols) * W, (i // cols) * H))
sheet.save(f'{d}/contact_sheet.jpg', quality=88)
EOF
if [ "$done_n" -eq "$N" ] && [ "${VIDEO:-1}" = 1 ]; then      # VIDEO=0: final render, its video is joined from the segments (pipeline/final_cut.sh)
  ffmpeg -y -loglevel error -framerate 24 -start_number "$A" -i "$OUT/comp/comp_%04d.png" -frames:v "$N" \
    -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -movflags +faststart "$OUT/film_preview.mp4"
  ffmpeg -y -loglevel error -i "$OUT/film_preview.mp4" \
    -vf "drawtext=text='%{eif\:t+$(( (A - 1) / 24 ))\:d}.%{eif\:mod(t*10\,10)\:d} s':x=12:y=h-34:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.5" \
    -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -movflags +faststart "$OUT/film_preview_timecode.mp4" \
    || echo "drawtext not available; time code copy skipped"
  note "Video: $(ls "$OUT"/film_preview*.mp4 | xargs -n1 du -h | awk '{printf "%s (%s) ", $2, $1}')"
fi
if [ $rc -ne 0 ] || [ $crc -ne 0 ]; then
  echo "Something failed: render exit $rc, compositing exit $crc. Logs: $LOG"; exit 1
fi
echo; echo "Done. Report: $REP"
