#!/usr/bin/env bash
# Tahap 4, uji GPU di server: waktu per frame dan memori GPU puncak pada kualitas final 4K (3840 px, 256 sampel),
# melalui seluruh rantai tampilan (peta bayangan matahari -> beauty -> OIDN -> haze -> grade).
#
#   bash ~/makkah/makkah-80/server/uji_tahap4.sh               # semua uji (babak 1 lalu senja)
#   UJI=babak1 bash ~/makkah/makkah-80/server/uji_tahap4.sh    # hanya 3 still babak 1
#   UJI=senja  bash ~/makkah/makkah-80/server/uji_tahap4.sh    # hanya still senja dtk 78,5 (adegan terberat)
#   TIMES=0.5 SPP=64 UJI=babak1 bash ...                        # uji cepat dengan pengaturan lain
#
# Adegan: seluruh film dengan modul detail yang sudah selesai (medan, Ka'bah, kiswah, permukiman, jamaah,
# merpati) dan bahan final; modul lain masih kotak abu-abu. Runtuhan physika belum ikut.
# Hasil: ~/makkah/uji_tahap4/laporan.txt, lembar_kontak.jpg per uji, log di ~/makkah/uji_tahap4/log/.
set -euo pipefail
[ -f "$HOME/makkah/env.sh" ] || { echo "Jalankan server/setup.sh dulu (~/makkah/env.sh tidak ada)."; exit 1; }
. "$HOME/makkah/env.sh"
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
OUT="$WORK/uji_tahap4"; LOG="$OUT/log"; mkdir -p "$OUT" "$LOG"
UJI=${UJI:-babak1,senja}; W=${W:-3840}; SPP=${SPP:-256}
REP="$OUT/laporan.txt"
say() { echo; echo "== $*"; }
note() { echo "$*" | tee -a "$REP"; }

say "1/4 Kode dan data"
git pull --ff-only -q || echo "(git pull dilewati: ada perubahan lokal atau tidak ada jaringan)"
mkdir -p cache
if [ ! -f cache/terrain_scene.npz ] || [ ! -f cache/osm_core.xml ]; then
  git fetch -q origin arsip-media
  git show FETCH_HEAD:data/snapshot_data_2026-12-20.tar.gz | tar xz -C cache
fi
ls cache/dem_srtm.npz cache/terrain_scene.npz cache/osm_core.xml cache/osm_buildings.json cache/osm_haram.json \
   cache/osm_roads.json cache/matchmove_senja.json >/dev/null

: >"$REP"
note "Uji tahap 4, $(date -u '+%Y-%m-%d %H:%M UTC'), host $(hostname), commit $(git rev-parse --short HEAD)"
note "GPU: $(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader)"
note "CPU: $(nproc) inti, RAM: $(free -g | awk '/Mem:/{print $2}') GB; render $W px, $SPP sampel"

say "2/4 Rakit adegan (bake kain kiswah pertama kali +-1,5 menit)"
BLEND=cache/uji4.blend
MODS=terrain_detail,kaaba,kiswah,early,arcades,halaman,hijaz,saudi,abraj,city,crowd,pigeons
DET=terrain_detail,kaaba,kiswah,early,crowd,pigeons
if [ ! -f "$BLEND" ] || [ -n "${REBUILD:-}" ]; then
  t0=$SECONDS
  "$BLENDER" -b --python source/build_animatic.py -- --modules "$MODS" --detail "$DET" \
    --mats final --render final --out "$BLEND" >"$LOG/build.log" 2>&1 \
    || { tail -30 "$LOG/build.log"; echo "Rakit adegan GAGAL (log: $LOG/build.log)"; exit 1; }
  grep -E '^\[build\]' "$LOG/build.log"
  note "Rakit: $((SECONDS-t0)) dtk"
fi

uji() {   # uji <nama> <times>
  local nama=$1 times=$2 d="$OUT/$1" vram="$LOG/vram_$1.csv" t0=$SECONDS
  say "Uji $nama: dtk $times"
  rm -rf "$d"; mkdir -p "$d"
  nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -lms 500 >"$vram" 2>/dev/null & local smi=$!
  if BLEND=$BLEND OUT=$d TIMES=$times W=$W SPP=$SPP BLENDER=$BLENDER PY=$PYTHON \
       bash pipeline/look_test.sh 2>&1 | tee "$LOG/$nama.log"; then rc=0; else rc=$?; fi
  kill $smi 2>/dev/null || true
  local peak; peak=$(sort -n "$vram" | tail -1)
  note ""
  note "[$nama] dtk $times, $((SECONDS-t0)) dtk total, keluar $rc"
  note "  $(grep -m1 -oE 'perangkat: .*' "$LOG/$nama.log" || echo 'perangkat: ?')"
  note "  memori GPU puncak: ${peak:-?} MiB"
  grep -E '^\[pass\] (sunmap|beauty) f[0-9]+' "$LOG/$nama.log" | sed 's/^/  /' | tee -a "$REP" >/dev/null || true
  grep -E '^\[comp\] f[0-9]+ ' "$LOG/$nama.log" | sed 's/^/  /' | tee -a "$REP" >/dev/null || true
  [ -f "$d/lembar_kontak.jpg" ] && note "  lembar kontak: $d/lembar_kontak.jpg"
}

say "3/4 Render"
case ",$UJI," in *,babak1,*) uji babak1 "${TIMES:-0.5,4.5,9.6}";; esac
case ",$UJI," in *,senja,*)  uji senja  "${TIMES_SENJA:-78.5}";; esac

say "4/4 Perkiraan"
"$PYTHON" - "$REP" <<'EOF' | tee -a "$REP"
import re, sys
txt = open(sys.argv[1]).read()
def per_frame(sec):
    b = [float(x) for x in re.findall(r'\[pass\] beauty f\d+ t=[\d.]+ ([\d.]+) dtk', sec)]
    s = [float(x) for x in re.findall(r'\[pass\] sunmap f\d+ t=[\d.]+ ([\d.]+) dtk', sec)]
    c = [float(x) for x in re.findall(r'\[comp\] f\d+ t=[\d.]+ ([\d.]+) dtk', sec)]
    avg = lambda v: sum(v) / len(v) if v else 0.0
    return avg(b), avg(s), avg(c)
print()
for nama in ('babak1', 'senja'):
    m = re.search(r'\[' + nama + r'\](.*?)(?=\n\[|\Z)', txt, re.S)
    if not m: continue
    b, s, c = per_frame(m.group(1)); tot = b + s + c
    if tot == 0: continue
    print(f'Perkiraan {nama}: {tot:.0f} dtk/frame (beauty {b:.0f}, peta matahari {s:.0f}, komposit {c:.0f})')
    if nama == 'babak1':
        print(f'  babak 1 penuh, 241 frame: {241 * tot / 3600:.1f} jam, +-${241 * tot / 3600 * 0.39:.2f} di 4090 ($0,39/jam)')
    print(f'  bila seluruh 1.921 frame seberat ini: {1921 * tot / 3600:.1f} jam, +-${1921 * tot / 3600 * 0.39:.0f}')
EOF
echo
echo "Selesai. Kirim isi $REP ke Claude:  cat $REP"
