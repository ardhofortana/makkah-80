#!/usr/bin/env bash
# Tahap 4: render babak 1 (dtk 0-10, frame 1-241) dalam 4K di GPU, dengan komposit berjalan bersamaan di CPU.
#   bash ~/makkah/makkah-80/server/render_babak1.sh                  # semua 241 frame, lalu video
#   RANGE=193-216 bash ~/makkah/makkah-80/server/render_babak1.sh    # sebagian frame saja (uji), tanpa video
# Bisa diulang atau dilanjutkan: frame yang sudah dirender atau dikomposit dilewati.
# Pilihan: W (3840), SPP (256), NW (3 worker komposit), PHYSIKA_FX_QUALITY (final), REBUILD=1 (rakit ulang adegan).
# Hasil: ~/makkah/babak1/comp/comp_FFFF.png (16 bit), babak1_4k.mp4, babak1_1080p.mp4, laporan.txt.
set -euo pipefail
. "$HOME/makkah/env.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
OUT="$WORK/babak1"; LOG="$OUT/log"; mkdir -p "$OUT" "$LOG"
W=${W:-3840}; SPP=${SPP:-256}; NW=${NW:-3}; RANGE=${RANGE:-1-241}
export PHYSIKA_FX_QUALITY=${PHYSIKA_FX_QUALITY:-final}
export PHYSIKA_FX_STRICT=${PHYSIKA_FX_STRICT:-1}   # bake gagal = berhenti, jangan render 241 frame tanpa runtuhan
REP="$OUT/laporan.txt"
say() { echo; echo "== $(date -u '+%H:%M') $*"; }
note() { echo "$*" | tee -a "$REP"; }

say "1/5 Kode dan data"
git pull --ff-only -q || echo "(git pull dilewati: ada perubahan lokal atau tidak ada jaringan)"
mkdir -p cache
if [ ! -f cache/terrain_scene.npz ] || [ ! -f cache/osm_core.xml ]; then
  git fetch -q origin arsip-media
  git show FETCH_HEAD:data/snapshot_data_2026-12-20.tar.gz | tar xz -C cache
fi
note "Render babak 1, mulai $(date -u '+%Y-%m-%d %H:%M UTC'), commit $(git rev-parse --short HEAD), frame $RANGE, $W px, $SPP sampel, physika $PHYSIKA_FX_QUALITY"

say "2/5 Rakit adegan (bake physika kualitas final pertama kali bisa lama; hasilnya disimpan di cache/bake)"
BLEND=cache/babak1.blend
MODS=terrain_detail,kaaba,kiswah,early,physika_fx,arcades,halaman,hijaz,saudi,abraj,city,crowd,pigeons
DET=terrain_detail,kaaba,kiswah,early,physika_fx,crowd,pigeons
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  t0=$SECONDS
  "$BLENDER" -b --python source/build_animatic.py -- --modules "$MODS" --detail "$DET" \
    --mats final --render final --out "$BLEND" >"$LOG/build.log" 2>&1 \
    || { tail -30 "$LOG/build.log"; echo "Rakit adegan GAGAL (log: $LOG/build.log)"; exit 1; }
  grep -E '^\[build\]|^\[physika' "$LOG/build.log" | tail -20
  note "Rakit: $((SECONDS-t0)) dtk"
fi
# runtuhan benar-benar terpasang? (render pertama lolos tanpa kepingan karena bake gagal diam-diam)
if [ "$PHYSIKA_FX_QUALITY" != off ] && ! grep -qE '^\[physika_fx\] kepingan [1-9]' "$LOG/build.log" 2>/dev/null; then
  grep -E 'physika' "$LOG/build.log" 2>/dev/null | tail -8
  echo "Runtuhan physika tidak terpasang di $BLEND. Rakit ulang: REBUILD=1 bash $0"; exit 1
fi
note "Physika: $(grep -E '^\[physika_fx\] kepingan' "$LOG/build.log" | cut -c1-150)"

A=${RANGE%-*}; B=${RANGE#*-}
FR=$(seq -s, "$A" "$B"); T=$("$PYTHON" -c "print(','.join(f'{(f-1)/24:.4f}' for f in range($A, $B + 1)))")
N=$((B - A + 1))

say "3/5 Peta bayangan matahari ($N frame)"
"$BLENDER" -b "$BLEND" --python source/render_pass.py -- sunmap --times "$T" --w 2048 --step "${SUNSTEP:-6}" --out "$OUT" \
  >"$LOG/sunmap.log" 2>&1 || { tail -20 "$LOG/sunmap.log"; exit 1; }

say "4/5 Beauty di GPU + $NW worker komposit di CPU (pantau: tail -f $LOG/beauty.log)"
DONE="$OUT/.render_selesai"; rm -f "$DONE"
pids=()
for k in $(seq 0 $((NW - 1))); do
  BLENDER=$BLENDER "$PYTHON" pipeline/look/comp_watch.py "$OUT" --frames "$FR" --worker "$k" --workers "$NW" --done "$DONE" \
    >"$LOG/comp_$k.log" 2>&1 &
  pids+=($!)
done
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits -l 5 >"$LOG/gpu.csv" 2>/dev/null & smi=$!
t0=$SECONDS
rc=0
"$BLENDER" -b "$BLEND" --python source/render_pass.py -- beauty --times "$T" --w "$W" --spp "$SPP" --out "$OUT" 2>&1 \
  | tee "$LOG/beauty.log" | grep --line-buffered -E '^\[pass\] (perangkat|beauty)|Error|Traceback' || rc=$?
touch "$DONE"
crc=0; for p in "${pids[@]}"; do wait "$p" || crc=1; done
kill $smi 2>/dev/null || true
el=$((SECONDS - t0))

say "5/5 Laporan dan video"
done_n=$(for f in $(seq "$A" "$B"); do [ -f "$OUT/comp/comp_$(printf %04d "$f").png" ] && echo; done | wc -l)
note "Selesai $(date -u '+%H:%M UTC'): $done_n dari $N frame terkomposit dalam $el dtk ($(( el / (N > 0 ? N : 1) )) dtk/frame efektif)"
note "Beauty rata-rata: $(grep -oE '^\[pass\] beauty f[0-9]+ t=[0-9.]+ [0-9]+ dtk' "$LOG/beauty.log" | awk '{s+=$(NF-1); n++} END {printf "%.0f dtk/frame (%d frame dirender kali ini)", n ? s/n : 0, n}')"
note "Komposit rata-rata: $(cat "$LOG"/comp_*.log | grep -oE '^\[comp\] f[0-9]+ t=[0-9.]+ [0-9]+ dtk' | awk '{s+=$(NF-1); n++} END {printf "%.0f dtk/frame per worker (%d frame)", n ? s/n : 0, n}')"
note "Memori GPU puncak: $(cut -d, -f1 "$LOG/gpu.csv" | sort -n | tail -1) MiB"
"$PYTHON" - "$OUT" "$A" "$B" <<'EOF' && note "Lembar kontak: $OUT/lembar_kontak.jpg"
import os, sys
from PIL import Image, ImageDraw
d, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
fs = [f for f in range(a, b + 1) if os.path.exists(f'{d}/comp/comp_{f:04d}.png')]
pick = [fs[round(i * (len(fs) - 1) / 11)] for i in range(12)] if len(fs) >= 12 else fs
W, H = 960, 540; cols = 3; rows = (len(pick) + cols - 1) // cols
sheet = Image.new('RGB', (W * cols, H * rows))
for i, f in enumerate(pick):
    im = Image.open(f'{d}/comp/comp_{f:04d}.png').convert('RGB').resize((W, H), Image.LANCZOS)
    ImageDraw.Draw(im).text((8, 6), f'dtk {(f - 1) / 24:.2f}', fill=(255, 255, 0))
    sheet.paste(im, ((i % cols) * W, (i // cols) * H))
sheet.save(f'{d}/lembar_kontak.jpg', quality=90)
EOF
if [ "$done_n" -eq 241 ]; then
  ffmpeg -y -loglevel error -framerate 24 -start_number 1 -i "$OUT/comp/comp_%04d.png" \
    -c:v libx264 -preset slow -crf 14 -pix_fmt yuv420p -movflags +faststart "$OUT/babak1_4k.mp4"
  ffmpeg -y -loglevel error -i "$OUT/babak1_4k.mp4" -vf scale=1920:-2 -c:v libx264 -preset slow -crf 18 \
    -pix_fmt yuv420p -movflags +faststart "$OUT/babak1_1080p.mp4"
  note "Video: $OUT/babak1_4k.mp4 ($(du -h "$OUT/babak1_4k.mp4" | cut -f1)), $OUT/babak1_1080p.mp4 ($(du -h "$OUT/babak1_1080p.mp4" | cut -f1))"
fi
if [ $rc -ne 0 ] || [ $crc -ne 0 ]; then
  echo "Ada yang gagal: render keluar $rc, komposit keluar $crc. Log: $LOG"; exit 1
fi
echo; echo "Selesai. Kirim isi $REP ke Claude:  cat $REP"
