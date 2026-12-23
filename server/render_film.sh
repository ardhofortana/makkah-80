#!/usr/bin/env bash
# Pratinjau seluruh film (dtk 0-80, 1.921 frame) dengan rantai tampilan lengkap, di GPU, komposit bersamaan di CPU.
#   bash ~/makkah/makkah-80/server/render_film.sh                     # 1280 px, 64 sampel
#   W=1920 SPP=128 RANGE=1-481 bash ~/makkah/makkah-80/server/render_film.sh
# Memakai adegan yang sama dengan render babak 1 (cache/babak1.blend: semua modul; detail babak 1, jamaah, merpati);
# dirakit dulu bila belum ada. Bisa diulang atau dilanjutkan: frame yang sudah dirender atau dikomposit dilewati.
# KIRIM_KE=hasil/final W=3840 SPP=256 OUT=~/makkah/final RANGE=1-960 ...   # tiap 2 detik film langsung dikirim ke R2 (upload_segments.py)
# NP=2: dua proses render sekaligus di satu GPU; selagi satu menyiapkan frame di CPU, yang lain memakai GPU.
# Hasil: ~/makkah/film_pratinjau/film_pratinjau.mp4, film_pratinjau_tinjauan.mp4 (kode waktu), lembar_kontak.jpg,
# laporan.txt.
set -euo pipefail
. "$HOME/makkah/env.sh"
exec 8>"$WORK/.render_film.lock"   # satu render pratinjau sekaligus (antrian bisa terpanggil dua kali)
flock -n 8 || { echo "Pratinjau film sedang dirender oleh proses lain; tidak dijalankan dua kali."; exit 0; }
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
OUT="${OUT:-$WORK/film_pratinjau}"; LOG="$OUT/log"; mkdir -p "$OUT" "$LOG"
W=${W:-1280}; SPP=${SPP:-64}; NW=${NW:-3}; NP=${NP:-1}; RANGE=${RANGE:-1-1921}; SUNW=${SUNW:-1024}
export PHYSIKA_FX_QUALITY=${PHYSIKA_FX_QUALITY:-final}
export PHYSIKA_FX_STRICT=${PHYSIKA_FX_STRICT:-1}
REP="$OUT/laporan.txt"
say() { echo; echo "== $(date -u '+%H:%M') $*"; }
note() { echo "$*" | tee -a "$REP"; }

say "1/5 Kode dan data"
mkdir -p cache
if [ ! -f cache/terrain_scene.npz ] || [ ! -f cache/osm_core.xml ]; then
  git fetch -q origin arsip-media
  git show FETCH_HEAD:data/snapshot_data_2026-12-20.tar.gz | tar xz -C cache
fi
note "Pratinjau film, mulai $(date -u '+%Y-%m-%d %H:%M UTC'), commit $(git rev-parse --short HEAD), frame $RANGE, $W px, $SPP sampel"

say "2/5 Adegan"
BLEND=${BLEND:-cache/babak1.blend}
MODS=terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons
DET=${DET:-terrain_detail,kaaba,kiswah,early,physika_fx,arcades,courtyard,hijaz,saudi,abraj,city,city_dust,crowd,pigeons}
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  t0=$SECONDS
  "$BLENDER" -b --python source/build_animatic.py -- --modules "$MODS" --detail "$DET" \
    --mats final --render final --out "$BLEND" >"$LOG/build.log" 2>&1 \
    || { tail -30 "$LOG/build.log"; echo "Rakit adegan GAGAL (log: $LOG/build.log)"; exit 1; }
  grep -E '^\[build\]|^\[physika' "$LOG/build.log" | tail -20
  note "Rakit: $((SECONDS-t0)) dtk"
fi
note "Adegan: $BLEND ($(du -h "$BLEND" | cut -f1))"

A=${RANGE%-*}; B=${RANGE#*-}
FR=$(seq -s, "$A" "$B"); T=$("$PYTHON" -c "print(','.join(f'{(f-1)/24:.4f}' for f in range($A, $B + 1)))")
N=$((B - A + 1))

say "3/5 Peta bayangan matahari ($N frame, $SUNW px)"
t0=$SECONDS
"$BLENDER" -b "$BLEND" --python source/render_pass.py -- sunmap --times "$T" --w "$SUNW" --step "${SUNSTEP:-6}" --out "$OUT" \
  >"$LOG/sunmap.log" 2>&1 || { tail -20 "$LOG/sunmap.log"; exit 1; }
note "Peta matahari: $((SECONDS-t0)) dtk"

say "4/5 Beauty di GPU + $NW worker komposit di CPU (pantau: tail -f $LOG/beauty.log)"
DONE="$OUT/.render_selesai"; rm -f "$DONE"
pids=()
for k in $(seq 0 $((NW - 1))); do
  BLENDER=$BLENDER "$PYTHON" pipeline/look/comp_watch.py "$OUT" --frames "$FR" --worker "$k" --workers "$NW" --done "$DONE" \
    >"$LOG/comp_$k.log" 2>&1 &
  pids+=($!)
done
seg=""; rm -f "$DONE.komposit"
if [ -n "${KIRIM_KE:-}" ]; then
  "$PYTHON" server/upload_segments.py "$OUT" "$A" "$B" "$KIRIM_KE" --done "$DONE" >"$LOG/segmen.log" 2>&1 & seg=$!
fi
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits -l 5 >"$LOG/gpu.csv" 2>/dev/null & smi=$!
t0=$SECONDS
rc=1
for try in 1 2 3; do          # 1.921 render dalam satu proses: bila Blender berhenti di tengah, lanjutkan dari frame berikutnya
  rc=0; bp=()
  for k in $(seq 0 $((NP - 1))); do      # NP proses: bagian berurutan, batasnya di kelipatan 48 frame (potongan upload_segments.py)
    Tk=$("$PYTHON" -c "
A, B, n, k = $A, $B, $NP, $k
c = [A] + [f for f in range(1 + 48 * ((A - 1) // 48 + 1), B + 1, 48)]      # awal tiap potongan
i = [round(j * len(c) / n) for j in range(n + 1)]
a = c[i[k]] if i[k] < len(c) else B + 1; b = c[i[k + 1]] - 1 if i[k + 1] < len(c) else B
print(','.join(f'{(f - 1) / 24:.4f}' for f in range(a, b + 1)))")
    [ -n "$Tk" ] || continue
    ( set -o pipefail; "$BLENDER" -b "$BLEND" --python source/render_pass.py -- beauty --times "$Tk" --w "$W" --spp "$SPP" --out "$OUT" 2>&1 \
      | tee -a "$LOG/beauty.log" | grep --line-buffered -E '^\[pass\] (perangkat|jendela)|Error|Traceback' ) &
    bp+=($!)
  done
  for p in "${bp[@]}"; do wait "$p" || rc=$?; done
  left=$(for f in $(seq "$A" "$B"); do [ -f "$OUT/beauty_$(printf %04d "$f").exr" ] || echo; done | wc -l)
  [ "$left" -eq 0 ] && break
  echo "Beauty berhenti (percobaan $try), $left frame tersisa; dilanjutkan"
done
touch "$DONE"
crc=0; for p in "${pids[@]}"; do wait "$p" || crc=1; done
kill $smi 2>/dev/null || true
if [ -n "$seg" ]; then touch "$DONE.komposit"; wait "$seg" || crc=1; tail -3 "$LOG/segmen.log"; fi
el=$((SECONDS - t0))

say "5/5 Laporan dan video"
done_n=$(for f in $(seq "$A" "$B"); do [ -f "$OUT/comp/comp_$(printf %04d "$f").png" ] && echo; done | wc -l)
note "Selesai $(date -u '+%H:%M UTC'): $done_n dari $N frame terkomposit dalam $el dtk ($(( el / (N > 0 ? N : 1) )) dtk/frame efektif)"
note "Beauty rata-rata: $(grep -oE '^\[pass\] beauty f[0-9]+ t=[0-9.]+ [0-9]+ dtk' "$LOG/beauty.log" | awk '{s+=$(NF-1); n++} END {printf "%.1f dtk/frame (%d frame)", n ? s/n : 0, n}')"
note "Beauty terlama: $(grep -oE '^\[pass\] beauty f[0-9]+ t=[0-9.]+ [0-9]+ dtk' "$LOG/beauty.log" | sort -k5 -n | tail -3 | awk '{printf "%s %s %ss; ", $3, $4, $5}')"
note "Komposit rata-rata: $(cat "$LOG"/comp_*.log | grep -oE '^\[comp\] f[0-9]+ t=[0-9.]+ [0-9]+ dtk' | awk '{s+=$(NF-1); n++} END {printf "%.1f dtk/frame per worker (%d frame)", n ? s/n : 0, n}')"
note "Memori GPU puncak: $(cut -d, -f1 "$LOG/gpu.csv" | sort -n | tail -1) MiB"
"$PYTHON" - "$OUT" "$A" "$B" <<'EOF' && note "Lembar kontak: $OUT/lembar_kontak.jpg"
import os, sys
from PIL import Image, ImageDraw
d, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
fs = [f for f in range(a, b + 1) if os.path.exists(f'{d}/comp/comp_{f:04d}.png')]
pick = [fs[round(i * (len(fs) - 1) / 15)] for i in range(16)] if len(fs) >= 16 else fs
W, H = 640, 360; cols = 4; rows = (len(pick) + cols - 1) // cols
sheet = Image.new('RGB', (W * cols, H * rows))
for i, f in enumerate(pick):
    im = Image.open(f'{d}/comp/comp_{f:04d}.png').convert('RGB').resize((W, H), Image.LANCZOS)
    ImageDraw.Draw(im).text((8, 6), f'dtk {(f - 1) / 24:.2f}', fill=(255, 255, 0))
    sheet.paste(im, ((i % cols) * W, (i // cols) * H))
sheet.save(f'{d}/lembar_kontak.jpg', quality=88)
EOF
if [ "$done_n" -eq "$N" ] && [ "${VIDEO:-1}" = 1 ]; then      # VIDEO=0: render final, videonya disusun dari segmen di R2
  ffmpeg -y -loglevel error -framerate 24 -start_number "$A" -i "$OUT/comp/comp_%04d.png" -frames:v "$N" \
    -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -movflags +faststart "$OUT/film_pratinjau.mp4"
  ffmpeg -y -loglevel error -i "$OUT/film_pratinjau.mp4" \
    -vf "drawtext=text='%{eif\:t+$(( (A - 1) / 24 ))\:d}.%{eif\:mod(t*10\,10)\:d} dtk':x=12:y=h-34:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.5" \
    -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -movflags +faststart "$OUT/film_pratinjau_tinjauan.mp4" \
    || echo "drawtext tidak tersedia; salinan tinjauan dilewati"
  note "Video: $(ls "$OUT"/film_pratinjau*.mp4 | xargs -n1 du -h | awk '{printf "%s (%s) ", $2, $1}')"
fi
if [ $rc -ne 0 ] || [ $crc -ne 0 ]; then
  echo "Ada yang gagal: render keluar $rc, komposit keluar $crc. Log: $LOG"; exit 1
fi
echo; echo "Selesai. Kirim isi $REP ke Claude:  cat $REP"
