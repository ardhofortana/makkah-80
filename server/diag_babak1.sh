#!/usr/bin/env bash
# Diagnosis babak 1: kenapa kepingan dan debu physika tidak tampil di render final. +- 10 menit di 4090.
#   bash ~/makkah/makkah-80/server/diag_babak1.sh
# Hasil: ringkasan di layar dan ~/makkah/diag/banding.jpg (kiri: dtk 9,0 dirender sendiri; kanan: dtk 9,0 setelah
# 7,9-8,96 dirender berurutan dalam satu proses, seperti render final).
set -uo pipefail
source "$HOME/makkah/env.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
git pull --ff-only -q || true
D="$WORK/diag"; rm -rf "$D"; mkdir -p "$D"
echo "== 1. Log rakit"
grep '^\[physika' "$WORK/babak1/log/build.log" | tail -12
echo "== 1b. Waktu beauty per frame (debu = +-2,5x lebih lambat) dan memori GPU"
grep -oE '^\[pass\] beauty f0(1[5-9][0-9]|2[0-4][0-9]) t=[0-9.]+ [0-9]+ dtk' "$WORK/babak1/log/beauty.log" | awk 'NR%6==1'
sort -t, -k1 -n "$WORK/babak1/log/gpu.csv" 2>/dev/null | tail -1 | sed 's/^/memori GPU maks (MiB), util: /'
echo "== 2. Isi adegan"
"$BLENDER" -b cache/babak1.blend --python tools/diag_physika.py 2>&1 | grep '^\[diag\]'
echo "== 3. dtk 9,0 dirender sendiri (960 px)"
BLEND=cache/babak1.blend OUT="$D/segar" TIMES=9.0 W=960 SPP=32 PY="$PYTHON" BLENDER="$BLENDER" \
  bash pipeline/look_test.sh 2>&1 | grep -E 'perangkat|Error|Traceback' | head -5
echo "== 4. dtk 7,9-9,0 berurutan (480 px)"
T=$("$PYTHON" -c "print(','.join(f'{(f - 1) / 24:.4f}' for f in range(191, 218)))")
BLEND=cache/babak1.blend OUT="$D/urut" TIMES="$T" W=480 SPP=8 PY="$PYTHON" BLENDER="$BLENDER" \
  bash pipeline/look_test.sh 2>&1 | grep -E 'Error|Traceback' | head -5
"$PYTHON" - "$D" <<'PY'
import sys
from PIL import Image, ImageDraw
d = sys.argv[1]
a = Image.open(f'{d}/segar/comp/comp_0217.png').convert('RGB').resize((960, 540))
b = Image.open(f'{d}/urut/comp/comp_0217.png').convert('RGB').resize((960, 540))
s = Image.new('RGB', (1920, 540)); s.paste(a, (0, 0)); s.paste(b, (960, 0)); dr = ImageDraw.Draw(s)
dr.text((8, 8), 'dtk 9,0 sendiri', fill=(255, 255, 0)); dr.text((968, 8), 'dtk 9,0 berurutan', fill=(255, 255, 0))
s.save(f'{d}/banding.jpg', quality=90)
print(f'== Selesai: {d}/banding.jpg')
PY
