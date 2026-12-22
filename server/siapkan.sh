#!/usr/bin/env bash
# Tugas pertama di VM sewaan: pasang perangkat lunak (setup.sh tanpa uji), lalu ambil hasil bake dari R2 lewat pintu,
# supaya server baru tidak mengulang simulasi (physika final 55 menit, kain jamaah 30 menit, kiswah 8 menit).
# Dijalankan lewat pekerja.py (memakai $PEKERJA). Aman diulang: bagian yang sudah ada dilewati.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
SKIP_TESTS=1 bash server/setup.sh
mkdir -p cache/bake; T=$(mktemp -d "$HOME/makkah/bakeXXXX"); trap 'rm -rf "$T"' EXIT
ambil() {   # nama berkas di R2, folder yang harus ada sesudahnya
  [ -e "cache/bake/$2" ] && { echo "bake $2 sudah ada"; return; }
  python3 "$PEKERJA" ambil "berkas/bake/$1" "$T/b.tar" && tar xf "$T/b.tar" -C cache/bake && [ -e "cache/bake/$2" ] && rm "$T/b.tar"
}
ambil physika_final-cafd5e0b5d68b925.tar physika_fx/final-cafd5e0b5d68b925
ambil debu_kota-5eab482078d2.tar debu_kota/5eab482078d2
ambil crowd.tar crowd
ambil kiswah.tar kiswah
du -sh cache/bake/*; echo "SIAP: $(nvidia-smi --query-gpu=name --format=csv,noheader), $(nproc) CPU"
