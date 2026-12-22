#!/usr/bin/env bash
# Still melalui SELURUH rantai tampilan: peta bayangan matahari -> beauty EXR -> OIDN -> langit senja -> haze -> grade.
#   bash pipeline/look_test.sh                         # 8 still tahap 3 (satu per babak), 1920 px, 32 sampel
#   TIMES=46.5,78.5 W=960 SPP=16 bash pipeline/look_test.sh
#   KEEP=1 bash pipeline/look_test.sh                   # komposit ulang saja (setelah mengubah pipeline/look/look.json)
# Hasil: $OUT/comp/comp_FFFF.png (16 bit) dan $OUT/lembar_kontak.jpg.
# Butuh: Blender (BLENDER=...), Python dengan numpy, scipy, Pillow, OpenImageIO (PY=...; venv dari server/setup.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
BLENDER=${BLENDER:-blender}; PY=${PY:-${PYTHON:-python3}}
TIMES=${TIMES:-7.5,16,28.7,35,46.5,55,67,78.5}; W=${W:-1920}; SPP=${SPP:-32}
BLEND=${BLEND:-cache/look.blend}; OUT=${OUT:-cache/look}
mkdir -p "$OUT"
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  $BLENDER -b --python source/build_animatic.py -- --out "$BLEND" 2>&1 | grep -E '^\[build\]|Error|Traceback'
fi
if [ -z "${KEEP:-}" ]; then
  $BLENDER -b "$BLEND" --python source/render_pass.py -- sunmap --times "$TIMES" --w 2048 --out "$OUT" 2>&1 | grep -E '^\[pass\]|Error|Traceback' || { echo "peta matahari GAGAL"; exit 1; }
  # gambar lepas (bukan frame berurutan): Persistent Data mati supaya tidak ada figur hantu dari gambar sebelumnya
  PERSIST=${PERSIST:-0} $BLENDER -b "$BLEND" --python source/render_pass.py -- beauty --times "$TIMES" --w "$W" --spp "$SPP" --out "$OUT" 2>&1 | grep -E '^\[pass\]|Error|Traceback' || { echo "beauty GAGAL (memori penuh?)"; exit 1; }
fi
FR=$($PY -c "print(','.join(f'{1+round(float(t)*24)}' for t in '$TIMES'.split(',')))")
BLENDER=$BLENDER $PY pipeline/look/comp.py "$OUT" --frames "$FR" --report
$PY - "$OUT" "$FR" <<'EOF'
import sys
from PIL import Image, ImageDraw
d, fr = sys.argv[1], [int(f) for f in sys.argv[2].split(',')]
W, H = 960, 540; cols = 2; rows = (len(fr) + 1) // 2
sheet = Image.new('RGB', (cols * W, rows * H)); dr = ImageDraw.Draw(sheet)
for i, f in enumerate(fr):
    im = Image.open(f'{d}/comp/comp_{f:04d}.png').convert('RGB').resize((W, H), Image.LANCZOS)
    x, y = (i % cols) * W, (i // cols) * H; sheet.paste(im, (x, y)); dr.text((x + 8, y + 8), f'dtk {(f - 1) / 24:g}', fill=(255, 255, 0))
sheet.save(f'{d}/lembar_kontak.jpg', quality=90); print(f'{d}/lembar_kontak.jpg')
EOF
