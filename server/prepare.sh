#!/usr/bin/env bash
# First job on a rented VM: install the software (setup.sh without tests), then fetch the simulation results from your own bucket,
# so a new server does not have to simulate again (final physika 55 minutes, crowd clothing 30 minutes, kiswah 8 minutes).
# The fetching is optional: the simulations are not in this repo, and without them the scene build simply simulates everything itself.
# Meant to run as a job of worker.py (uses $WORKER and $GATEWAY). Safe to run again: what is already there is skipped.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
SKIP_TESTS=1 bash server/setup.sh
mkdir -p cache/bake; T=$(mktemp -d "$HOME/makkah/bakeXXXX"); trap 'rm -rf "$T"' EXIT
fetch() {   # file name in the bucket, folder that must exist afterwards, time to simulate it
  [ -e "cache/bake/$2" ] && { echo "bake $2 is already here"; return; }
  if python3 "$WORKER" fetch "files/bake/$1" "$T/b.tar" 2>"$T/err" && tar xf "$T/b.tar" -C cache/bake && [ -e "cache/bake/$2" ]; then rm "$T/b.tar"
  else echo "bake $2 not fetched ($(tail -1 "$T/err" 2>/dev/null | cut -c1-150)); the scene build will simulate it itself ($3)"; fi
}
if [ -n "${WORKER:-}" ] && [ -n "${GATEWAY:-}" ]; then      # to fill your bucket: tar cf crowd.tar -C cache/bake crowd; worker.py send crowd.tar files/bake/crowd.tar
  fetch physika_final-cafd5e0b5d68b925.tar physika_fx/final-cafd5e0b5d68b925 "about 55 minutes"
  fetch debu_kota-5eab482078d2.tar debu_kota/5eab482078d2 "about 2 minutes, city dust"
  fetch crowd.tar crowd "about 30 minutes"
  fetch kiswah.tar kiswah "about 8 minutes"
else
  echo "No gateway (WORKER and GATEWAY are not set): simulation results are not fetched. The first scene build will simulate them itself, about 1.5 hours."
fi
du -sh cache/bake/* 2>/dev/null || true; echo "READY: $(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'no GPU'), $(nproc) CPU"
