#!/usr/bin/env bash
# Final quality stills from the whole film on the GPU: build the scene (if needed), sun maps, beauty, compositing alongside, contact sheet.
#   TIMES=0.5,28.7,78.5 bash server/still_film.sh                      # 3840 px, 256 samples
#   DET=... W=1920 SPP=128 OUT=... BLEND=... REBUILD=1 bash server/still_film.sh
# Result: $OUT/jpg/tTT.TT.jpg (4K), $OUT/contact_sheet.jpg, $OUT/report.txt. As a job of worker.py: also sent to results/$WORKER_NAME/$(basename $OUT)/.
set -euo pipefail
. "${WORK:-$HOME/makkah}/env.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
OUT="${OUT:-$WORK/still_film}"; LOG="$OUT/log"; mkdir -p "$OUT/jpg" "$LOG" cache
W=${W:-3840}; SPP=${SPP:-256}; NW=${NW:-3}; BLEND=${BLEND:-$OUT/scene.blend}
export PHYSIKA_FX_QUALITY=${PHYSIKA_FX_QUALITY:-final} PHYSIKA_FX_STRICT=${PHYSIKA_FX_STRICT:-1}
MODS=${MODS:-terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons}
DET=${DET:-terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons}
note() { echo "$*" | tee -a "$OUT/report.txt"; }
if [ ! -f cache/terrain_scene.npz ] || [ ! -f cache/osm_core.xml ]; then
  # the terrain and map data of the film (branch arsip-media); without that branch the data is downloaded again, and OpenStreetMap may have changed since
  { git fetch -q origin arsip-media && git show FETCH_HEAD:data/snapshot_data_2026-12-20.tar.gz | tar xz -C cache; } || {
    echo "No data snapshot; downloading terrain and map"; [ -f cache/dem_srtm.npz ] || "$PYTHON" source/data/fetch_dem.py
    [ -f cache/osm_core.xml ] || "$PYTHON" source/data/fetch_osm.py; "$PYTHON" source/data/make_terrain.py; }
fi
note "Film stills $(date -u '+%Y-%m-%d %H:%M UTC'), commit $(git rev-parse --short HEAD), $W px, $SPP samples, detail: $DET"
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  t0=$SECONDS
  "$BLENDER" -b --python source/build_animatic.py -- --modules "$MODS" --detail "$DET" --mats final --render final --out "$BLEND" \
    >"$LOG/build.log" 2>&1 || { tail -30 "$LOG/build.log"; exit 1; }
  grep -E '^\[build\]|^\[physika' "$LOG/build.log"; note "Build: $((SECONDS-t0)) s, $(du -h "$BLEND" | cut -f1)"
fi
FR=$("$PYTHON" -c "print(','.join(str(1+round(float(t)*24)) for t in '$TIMES'.split(',')))")
"$BLENDER" -b "$BLEND" --python source/render_pass.py -- sunmap --times "$TIMES" --w 2048 --out "$OUT" >"$LOG/sunmap.log" 2>&1 || { tail -20 "$LOG/sunmap.log"; exit 1; }
DONE="$OUT/.render_done"; rm -f "$DONE"; pids=()
for k in $(seq 0 $((NW - 1))); do
  BLENDER=$BLENDER "$PYTHON" pipeline/look/comp_watch.py "$OUT" --frames "$FR" --worker "$k" --workers "$NW" --done "$DONE" >"$LOG/comp_$k.log" 2>&1 & pids+=($!)
done
nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -l 2 >"$LOG/gpu.csv" 2>/dev/null & smi=$!
t0=$SECONDS; rc=0   # PERSIST=0: separate pictures, no ghost figures from the previous one
PERSIST=${PERSIST:-0} "$BLENDER" -b "$BLEND" --python source/render_pass.py -- beauty --times "$TIMES" --w "$W" --spp "$SPP" --out "$OUT" 2>&1 | tee "$LOG/beauty.log" | grep --line-buffered -E '^\[pass\]|Error|Traceback' || rc=1
note "Beauty: $((SECONDS-t0)) s for $(tr , '\n' <<<"$TIMES" | wc -l) frames"; note "Peak GPU memory: $(sort -n "$LOG/gpu.csv" | tail -1) MiB"
touch "$DONE"; for p in "${pids[@]}"; do wait "$p" || rc=1; done; kill $smi 2>/dev/null || true
"$PYTHON" - "$OUT" "$FR" <<'PY'
import os, sys
from PIL import Image, ImageDraw
d, fr = sys.argv[1], [int(f) for f in sys.argv[2].split(',')]; w, h = 960, 540
have = [f for f in fr if os.path.exists(f'{d}/comp/comp_{f:04d}.png')]
sh = Image.new('RGB', (3 * w, -(-len(have) // 3) * h)); dr = ImageDraw.Draw(sh)
for i, f in enumerate(have):
    im = Image.open(f'{d}/comp/comp_{f:04d}.png').convert('RGB'); im.save(f'{d}/jpg/t{(f - 1) / 24:05.2f}.jpg', quality=93)
    x, y = i % 3 * w, i // 3 * h; sh.paste(im.resize((w, h), Image.LANCZOS), (x, y)); dr.text((x + 8, y + 8), f'{(f - 1) / 24:.2f} s', fill=(255, 255, 0))
sh.save(f'{d}/contact_sheet.jpg', quality=90); print(f'{len(have)} of {len(fr)} stills')
PY
if [ -n "${WORKER:-}" ]; then
  (cd "$OUT"; for f in contact_sheet.jpg report.txt jpg/*.jpg; do python3 "$WORKER" send "$f" "results/$WORKER_NAME/$(basename "$OUT")/$f"; done); fi
exit $rc
