#!/usr/bin/env bash
# Tahap 4: babak 1 (dtk 0-10) kualitas final.
#   bash pipeline/act1.sh                               # rakit + still pahlawan babak 1 lewat rantai tampilan, CPU 960 px
#   TIMES=0.5,9.6 W=1920 SPP=64 bash pipeline/act1.sh   # still lain
#   DETAIL=kaaba,kiswah bash pipeline/act1.sh           # hanya sebagian modul versi detail (sisanya kotak abu-abu)
#   FRAMES=1 bash pipeline/act1.sh                      # 241 frame berurutan (di server pakai server/render_babak1.sh)
# Hasil still: $OUT/comp/comp_FFFF.png dan $OUT/lembar_kontak.jpg (pipeline/look_test.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
BLENDER=${BLENDER:-blender}; PY=${PY:-${PYTHON:-python3}}
MODULES=${MODULES:-terrain_detail,kaaba,kiswah,early,physika_fx,crowd,pigeons}
DETAIL=${DETAIL-$MODULES}      # DETAIL= (kosong) = semua kotak abu-abu
BLEND=${BLEND:-cache/act1.blend}; OUT=${OUT:-cache/act1}
TIMES=${TIMES:-0.5,2.5,4.5,7.5,8.6,9.6}
mkdir -p "$OUT"
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  $BLENDER -b --python source/build_animatic.py -- --modules "$MODULES" --detail "$DETAIL" --mats final --render final \
    --out "$BLEND" 2>&1 | tee "$OUT/build.log" | grep -E '^\[build\]|^\[physika|Error|Traceback'
fi
# REBUILD hanya untuk langkah rakit di atas: look_test.sh akan merakit ulang film kotak abu-abu ke .blend yang sama
unset REBUILD
if [ -z "${FRAMES:-}" ]; then
  BLEND=$BLEND OUT=$OUT TIMES=$TIMES W=${W:-960} SPP=${SPP:-24} BLENDER=$BLENDER PY=$PY bash pipeline/look_test.sh
else
  # 240 frame babak 1, setiap frame lewat rantai tampilan penuh (sunmap -> beauty -> OIDN -> haze -> grade)
  T=$($PY -c "print(','.join(f'{f/24:.4f}' for f in range(0, 241)))")
  BLEND=$BLEND OUT=$OUT TIMES=$T W=${W:-3840} SPP=${SPP:-256} BLENDER=$BLENDER PY=$PY bash pipeline/look_test.sh
fi
