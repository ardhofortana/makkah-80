#!/usr/bin/env bash
# Antrian tanpa pengawasan: setup bila perlu -> render babak 1 4K (tunggu bila sedang berjalan) -> pratinjau film 1280 px.
# Jalankan di tmux; boleh ditinggal. Aman dijalankan selagi setup.sh atau render_babak1.sh berjalan di sesi tmux lain:
# skrip ini menunggunya selesai dulu, baru menarik kode terbaru (git pull tidak dilakukan selagi skrip lain membaca
# berkasnya). Babak 1 dirender (atau dilanjutkan) bila videonya belum ada.
#   git -C ~/makkah/makkah-80 fetch -q origin && git -C ~/makkah/makkah-80 show origin/main:server/antrian_malam.sh > ~/antrian_malam.sh && bash ~/antrian_malam.sh
set -uo pipefail
REPO="$HOME/makkah/makkah-80"
LOGF="$HOME/makkah/antrian_malam.log"; mkdir -p "$HOME/makkah"
say() { echo "== $(date -u '+%Y-%m-%d %H:%M UTC') $*" | tee -a "$LOGF"; }
exec 9>"$HOME/makkah/.antrian.lock"
flock -n 9 || { echo "Antrian lain sedang berjalan (lihat: tail ~/makkah/antrian_malam.log). Tidak dijalankan dua kali."; exit 1; }
say "antrian mulai di $(hostname), uptime: $(uptime -p)"

busy() { pgrep -f 'server/render_babak1.sh|server/setup.sh' >/dev/null; }
if busy; then
  say "setup atau render babak 1 sedang berjalan di sesi lain; menunggu sampai selesai"
  while true; do                        # setup.sh && render_babak1.sh: tunggu juga jeda singkat di antara keduanya
    while busy; do sleep 60; done
    sleep 45; busy || break
  done
  say "sesi lain selesai"
fi

git -C "$REPO" pull --ff-only -q && say "kode: $(git -C "$REPO" log --oneline -1)" || say "git pull gagal, lanjut dengan kode yang ada"

if [ ! -f "$HOME/makkah/env.sh" ]; then
  say "setup server"
  SKIP_TESTS=1 bash "$REPO/server/setup.sh" || { say "setup GAGAL"; exit 1; }
fi

if [ ! -f "$HOME/makkah/babak1/babak1_4k.mp4" ]; then
  say "render babak 1 4K"
  bash "$REPO/server/render_babak1.sh" 2>&1 | tee -a "$HOME/makkah/babak1_antrian.log" | grep -E '^==|Selesai|GAGAL|Physika' \
    || true
fi
if [ -f "$HOME/makkah/babak1/babak1_4k.mp4" ]; then say "babak 1 siap: $HOME/makkah/babak1/babak1_4k.mp4"
else say "babak 1 belum selesai (lihat $HOME/makkah/babak1/log); pratinjau film tetap dicoba"; fi

git -C "$REPO" pull --ff-only -q && say "kode: $(git -C "$REPO" log --oneline -1)" || true   # perbaikan yang masuk selama babak 1
say "pratinjau seluruh film 1280 px"
bash "$REPO/server/render_film.sh" 2>&1 | tee -a "$HOME/makkah/film_antrian.log" | grep -E '^==|Selesai|GAGAL|gagal' || true
say "antrian selesai. Laporan: cat ~/makkah/babak1/laporan.txt ~/makkah/film_pratinjau/laporan.txt"
