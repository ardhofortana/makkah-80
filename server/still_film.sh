#!/usr/bin/env bash
# Still seluruh film kualitas final di GPU: rakit adegan (bila perlu), peta matahari, beauty, komposit bersamaan, lembar kontak.
#   TIMES=0.5,28.7,78.5 bash server/still_film.sh                      # 3840 px, 256 sampel
#   DET=... W=1920 SPP=128 OUT=... BLEND=... REBUILD=1 bash server/still_film.sh
# Hasil: $OUT/jpg/tTT.TT.jpg (4K), $OUT/lembar_kontak.jpg, $OUT/laporan.txt. Lewat worker.py: dikirim ke hasil/$NAMA/$(basename $OUT)/.
set -euo pipefail
. "$HOME/makkah/env.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
OUT="${OUT:-$WORK/still_film}"; LOG="$OUT/log"; mkdir -p "$OUT/jpg" "$LOG" cache
W=${W:-3840}; SPP=${SPP:-256}; NW=${NW:-3}; BLEND=${BLEND:-$OUT/adegan.blend}
export PHYSIKA_FX_QUALITY=${PHYSIKA_FX_QUALITY:-final} PHYSIKA_FX_STRICT=${PHYSIKA_FX_STRICT:-1}
MODS=${MODS:-terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons}
DET=${DET:-terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons}
note() { echo "$*" | tee -a "$OUT/laporan.txt"; }
if [ ! -f cache/terrain_scene.npz ] || [ ! -f cache/osm_core.xml ]; then
  git fetch -q origin arsip-media; git show FETCH_HEAD:data/snapshot_data_2026-12-20.tar.gz | tar xz -C cache
fi
note "Still film $(date -u '+%Y-%m-%d %H:%M UTC'), commit $(git rev-parse --short HEAD), $W px, $SPP sampel, detail: $DET"
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  t0=$SECONDS
  "$BLENDER" -b --python source/build_animatic.py -- --modules "$MODS" --detail "$DET" --mats final --render final --out "$BLEND" \
    >"$LOG/build.log" 2>&1 || { tail -30 "$LOG/build.log"; exit 1; }
  grep -E '^\[build\]|^\[physika' "$LOG/build.log"; note "Rakit: $((SECONDS-t0)) dtk, $(du -h "$BLEND" | cut -f1)"
fi
FR=$("$PYTHON" -c "print(','.join(str(1+round(float(t)*24)) for t in '$TIMES'.split(',')))")
"$BLENDER" -b "$BLEND" --python source/render_pass.py -- sunmap --times "$TIMES" --w 2048 --out "$OUT" >"$LOG/sunmap.log" 2>&1 || { tail -20 "$LOG/sunmap.log"; exit 1; }
DONE="$OUT/.render_selesai"; rm -f "$DONE"; pids=()
for k in $(seq 0 $((NW - 1))); do
  BLENDER=$BLENDER "$PYTHON" pipeline/look/comp_watch.py "$OUT" --frames "$FR" --worker "$k" --workers "$NW" --done "$DONE" >"$LOG/comp_$k.log" 2>&1 & pids+=($!)
done
nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -l 2 >"$LOG/gpu.csv" 2>/dev/null & smi=$!
t0=$SECONDS; rc=0   # PERSIST=0: gambar lepas, tanpa figur hantu dari gambar sebelumnya
PERSIST=${PERSIST:-0} "$BLENDER" -b "$BLEND" --python source/render_pass.py -- beauty --times "$TIMES" --w "$W" --spp "$SPP" --out "$OUT" 2>&1 | tee "$LOG/beauty.log" | grep --line-buffered -E '^\[pass\]|Error|Traceback' || rc=1
note "Beauty: $((SECONDS-t0)) dtk untuk $(tr , '\n' <<<"$TIMES" | wc -l) frame"; note "Memori GPU puncak: $(sort -n "$LOG/gpu.csv" | tail -1) MiB"
touch "$DONE"; for p in "${pids[@]}"; do wait "$p" || rc=1; done; kill $smi 2>/dev/null || true
"$PYTHON" - "$OUT" "$FR" <<'PY'
import os, sys
from PIL import Image, ImageDraw
d, fr = sys.argv[1], [int(f) for f in sys.argv[2].split(',')]; w, h = 960, 540
ada = [f for f in fr if os.path.exists(f'{d}/comp/comp_{f:04d}.png')]
sh = Image.new('RGB', (3 * w, -(-len(ada) // 3) * h)); dr = ImageDraw.Draw(sh)
for i, f in enumerate(ada):
    im = Image.open(f'{d}/comp/comp_{f:04d}.png').convert('RGB'); im.save(f'{d}/jpg/t{(f - 1) / 24:05.2f}.jpg', quality=93)
    x, y = i % 3 * w, i // 3 * h; sh.paste(im.resize((w, h), Image.LANCZOS), (x, y)); dr.text((x + 8, y + 8), f'dtk {(f - 1) / 24:.2f}', fill=(255, 255, 0))
sh.save(f'{d}/lembar_kontak.jpg', quality=90); print(f'{len(ada)} dari {len(fr)} still')
PY
if [ -n "${PEKERJA:-}" ]; then
  (cd "$OUT"; for f in lembar_kontak.jpg laporan.txt jpg/*.jpg; do python3 "$PEKERJA" kirim "$f" "hasil/$NAMA/$(basename "$OUT")/$f"; done); fi
exit $rc
