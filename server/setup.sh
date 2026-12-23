#!/usr/bin/env bash
# Set up a render server (Ubuntu 24.04 + NVIDIA GPU; tested on a rented RTX 4090).
#
#   bash setup.sh                   install everything, then test
#   SKIP_TESTS=1 bash setup.sh      install only
#   ALLOW_NO_GPU=1 bash setup.sh    machine without a GPU (only to test this script)
#
# Safe to run again: what is already installed is skipped.
# Everything goes into ~/makkah (change it with WORK=/path). Report: ~/makkah/setup_report.txt
set -Eeuo pipefail

WORK="${WORK:-$HOME/makkah}"
BLENDER_SERIES="${BLENDER_SERIES:-5.3}"
BLENDER_VERSION="${BLENDER_VERSION:-}"          # empty = latest release of that series
PHYSIKA_VERSION="${PHYSIKA_VERSION:-0.2.1}"
BENCH_W="${BENCH_W:-3840}"; BENCH_SPP="${BENCH_SPP:-64}"
LOOK_W="${LOOK_W:-1920}";   LOOK_SPP="${LOOK_SPP:-32}"
MIN_DISK_GB="${MIN_DISK_GB:-200}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SUDO=""; [ "$(id -u)" -eq 0 ] || SUDO="sudo"

mkdir -p "$WORK"/{refs,logs,downloads}
WORK="$(cd "$WORK" && pwd)"
REPORT="$WORK/setup_report.txt"; : > "$REPORT"
say()  { printf '\n\033[1m== %s\033[0m\n' "$*"; }
note() { echo "$*" | tee -a "$REPORT"; }
die()  { echo "STOP: $*" | tee -a "$REPORT" >&2; exit 1; }
trap 'echo "STOP: line $LINENO failed: $BASH_COMMAND" | tee -a "$REPORT" >&2' ERR
T_START=$SECONDS
note "Makkah setup, $(date -u '+%Y-%m-%d %H:%M UTC'), host $(hostname)"

# ---------------------------------------------------------------- 1
say "1/8 First checks"
. /etc/os-release
note "OS: $PRETTY_NAME"
[ "${ID:-}" = ubuntu ] || note "WARNING: this script was tested on Ubuntu 24.04"
GLIBC="$(ldd --version | head -1 | grep -oE '[0-9]+\.[0-9]+$' || true)"
note "glibc: $GLIBC"
awk -v g="$GLIBC" 'BEGIN{split(g,a,"."); exit !(a[1]>2 || (a[1]==2 && a[2]>=38))}' \
  || die "physika needs glibc 2.38 or newer. Create the VM again with an Ubuntu 24.04 image."
note "CPU: $(nproc) cores, RAM: $(free -g | awk '/Mem:/{print $2}') GB"
DISK="$(df -BG --output=avail "$WORK" | tail -1 | tr -dc 0-9)"
note "Free disk at $WORK: ${DISK} GB"
[ "$DISK" -ge "$MIN_DISK_GB" ] || note "WARNING: enough for this test, but the final 4K render needs ${MIN_DISK_GB}-300 GB"
if command -v nvidia-smi >/dev/null && nvidia-smi >/dev/null 2>&1; then
  HAVE_GPU=1
  while IFS= read -r l; do note "GPU: $l"; done < <(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader)
else
  HAVE_GPU=0
  [ "${ALLOW_NO_GPU:-0}" = 1 ] || die "nvidia-smi does not run, so there is no NVIDIA driver. Use a VM with a GPU and its driver, or ALLOW_NO_GPU=1 to test on the CPU."
  note "GPU: none (ALLOW_NO_GPU=1, all tests run on the CPU)"
fi

# ---------------------------------------------------------------- 2
say "2/8 System packages"
PKGS=(git curl ca-certificates xz-utils perl jq tmux htop rsync ffmpeg python3-venv python3-pip
      libx11-6 libxext6 libxrender1 libxi6 libxfixes3 libxxf86vm1 libxkbcommon0 libsm6 libice6 libgl1 libegl1)
MISSING=(); for p in "${PKGS[@]}"; do dpkg -s "$p" >/dev/null 2>&1 || MISSING+=("$p"); done
if [ ${#MISSING[@]} -gt 0 ]; then
  $SUDO apt-get update -qq >"$WORK/logs/apt.log" 2>&1
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "${MISSING[@]}" >>"$WORK/logs/apt.log" 2>&1
fi
note "System packages: OK (${#MISSING[@]} installed)"

# ---------------------------------------------------------------- 3
say "3/8 Blender $BLENDER_SERIES"
BASE="https://download.blender.org/release/Blender$BLENDER_SERIES"
if [ -z "$BLENDER_VERSION" ]; then
  BLENDER_VERSION="$(curl -fsSL --retry 4 "$BASE/" \
    | grep -oE "blender-${BLENDER_SERIES//./\\.}\.[0-9]+-linux-x64\.tar\.xz" \
    | sed -E 's/^blender-(.*)-linux-x64\.tar\.xz$/\1/' | sort -uV | tail -1 || true)"
  [ -n "$BLENDER_VERSION" ] || die "no Blender $BLENDER_SERIES for Linux found at $BASE/"
fi
BDIR="/opt/blender-$BLENDER_VERSION-linux-x64"
if [ ! -x "$BDIR/blender" ]; then
  TAR="blender-$BLENDER_VERSION-linux-x64.tar.xz"; SUM="blender-$BLENDER_VERSION.sha256"
  echo "Downloading $TAR (about 400 MB)..."
  curl -fsSL --retry 4 -o "$WORK/downloads/$TAR" "$BASE/$TAR"
  curl -fsSL --retry 4 -o "$WORK/downloads/$SUM" "$BASE/$SUM"
  (cd "$WORK/downloads" && grep -E "[[:space:]]$TAR\$" "$SUM" | sha256sum -c --quiet -) \
    || die "the checksum of $TAR does not match $SUM"
  $SUDO tar -xJf "$WORK/downloads/$TAR" -C /opt
  rm -f "$WORK/downloads/$TAR"
fi
$SUDO ln -sfn "$BDIR/blender" /usr/local/bin/blender
BLENDER=/usr/local/bin/blender
if ! "$BLENDER" --version >"$WORK/logs/blender_version.log" 2>&1; then
  cat "$WORK/logs/blender_version.log"; die "Blender does not start; the missing system library is named above"
fi
note "Blender: $(grep -m1 -E '^Blender [0-9]' "$WORK/logs/blender_version.log") at $BDIR"

# ---------------------------------------------------------------- 4
say "4/8 Python: numpy, scipy, OpenImageIO, Pillow, uv"
VENV="$WORK/venv"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip >"$WORK/logs/pip.log" 2>&1
"$VENV/bin/python" -m pip install -q numpy scipy OpenImageIO pillow uv >>"$WORK/logs/pip.log" 2>&1
PYTHON="$VENV/bin/python"; UVX="$VENV/bin/uvx"
note "Python: $("$PYTHON" -c 'import sys, numpy, scipy, OpenImageIO, PIL; print(sys.version.split()[0], "| numpy", numpy.__version__, "| scipy", scipy.__version__, "| OpenImageIO", OpenImageIO.__version__)')"

# ---------------------------------------------------------------- 5
say "5/8 physika $PHYSIKA_VERSION"
"$UVX" "physika@$PHYSIKA_VERSION" install-blender --blender "$BLENDER" --json >"$WORK/logs/physika_install.json" 2>&1 \
  || { cat "$WORK/logs/physika_install.json"; die "physika install-blender failed"; }
if "$UVX" "physika@$PHYSIKA_VERSION" doctor --blender "$BLENDER" --json >"$WORK/logs/physika_doctor.json" 2>&1; then
  note "physika doctor: OK"
else
  cat "$WORK/logs/physika_doctor.json"; die "physika doctor is not ready (see above)"
fi

# ---------------------------------------------------------------- 6
say "6/8 Reference repos"
clone() {
  if [ -d "$2/.git" ]; then git -C "$2" pull -q --ff-only || true; else git clone -q --depth 1 "$1" "$2"; fi
  note "$(basename "$2"): $(git -C "$2" log -1 --format='%h %cs')"
}
clone https://github.com/voyager-so/physika "$WORK/refs/physika"
clone https://github.com/Prithvi-Web/cinematic-city-blender "$WORK/refs/cinematic-city-blender"

# ---------------------------------------------------------------- 7
say "7/8 GPU for Cycles"
"$BLENDER" -b --python "$HERE/gpu_check.py" -- --save 2>&1 | grep '^GPUCHECK' > "$WORK/logs/gpu_check.log" || true
GPUJSON="$(sed 's/^GPUCHECK //' "$WORK/logs/gpu_check.log")"
[ -n "$GPUJSON" ] || die "gpu_check.py returned nothing; run: $BLENDER -b --python $HERE/gpu_check.py"
BACKEND="$(jq -r '.backend' <<<"$GPUJSON")"
note "Cycles: backend $BACKEND, devices $(jq -c '.devices' <<<"$GPUJSON")"
if [ "$HAVE_GPU" = 1 ] && [ "$BACKEND" != OPTIX ]; then note "WARNING: Cycles does not see OptiX"; fi
cat > "$WORK/env.sh" <<EOF
# Loaded automatically by ~/.bashrc. By hand: . "$WORK/env.sh"
export WORK="$WORK" BLENDER="$BLENDER" PYTHON="$PYTHON"
export PATH="$VENV/bin:\$PATH"
EOF
grep -qF "$WORK/env.sh" "$HOME/.bashrc" 2>/dev/null || echo ". \"$WORK/env.sh\"" >> "$HOME/.bashrc"
export BLENDER PYTHON PATH="$VENV/bin:$PATH"
note "Environment: $WORK/env.sh (loaded from ~/.bashrc)"
note "Installation time: $(( (SECONDS-T_START)/60 )) minutes"

# ---------------------------------------------------------------- 8
say "8/8 Tests"
if [ "${SKIP_TESTS:-0}" = 1 ]; then note "Tests skipped (SKIP_TESTS=1)"; exit 0; fi
T="$WORK/tests"; rm -rf "$T"; mkdir -p "$T"
NPASS=0; NFAIL=0
result() {   # result <exit code> <label> <log>
  if [ "$1" = 0 ]; then NPASS=$((NPASS+1)); note "PASS  $2"; else NFAIL=$((NFAIL+1)); note "FAIL  $2   (log: $3)"; fi
}

# A. physika: fracture, bake, splinters and dust, --tiny version
for scene in agent-demo implosion; do
  log="$WORK/logs/test_physika_$scene.log"; t0=$SECONDS
  if (cd "$WORK/refs/physika" && "$BLENDER" -b --disable-autoexec --python-exit-code 1 -P examples/run.py -- \
        "$scene" physika --tiny --output "$T/physika") >"$log" 2>&1; then rc=0; else rc=$?; fi
  result $rc "physika $scene --tiny, $((SECONDS-t0)) s" "$log"
done

# B. cinematic-city: starter project, textures, preview, full chain, benchmark
C="$WORK/refs/cinematic-city-blender"; S="$T/starter"
log="$WORK/logs/test_cine_project.log"; t0=$SECONDS
if bash "$C/skill/cinematic-blender-shots/scripts/new_shot.sh" "$S" >"$log" 2>&1 \
   && (cd "$S" && "$PYTHON" lib/textures.py) >>"$log" 2>&1; then rc=0; else rc=$?; fi
result $rc "cinematic-city: starter project + textures, $((SECONDS-t0)) s" "$log"

log="$WORK/logs/test_cine_preview.log"
if (cd "$S" && ./preview.sh example_block out/first.png --shot 5) >"$log" 2>&1 && [ -s "$S/out/first.png" ]; then rc=0; else rc=1; fi
result $rc "cinematic-city: preview, $(grep -oE 'RENDER [0-9.]+s' "$log" || echo 'no time')" "$log"

log="$WORK/logs/test_cine_look.log"; t0=$SECONDS
if (cd "$S" && ./look_test.sh starter "$LOOK_W" "$LOOK_SPP") >"$log" 2>&1 && [ -s "$S/out/starter.png" ]; then rc=0; else rc=1; fi
result $rc "cinematic-city: full chain (build, sunmap, render, denoise, haze, grade) ${LOOK_W}px, $((SECONDS-t0)) s" "$log"

if [ -s "$S/out/look.blend" ]; then
  for k in 1 2; do   # the first one warms up the GPU and caches; the second one counts
    (cd "$S" && ./pass.sh out/look.blend beauty --w "$BENCH_W" --spp "$BENCH_SPP" --min 16 --frames 120-120 --out "$T/bench_$k") \
      >"$WORK/logs/test_bench_$k.log" 2>&1 || true
  done
  sec="$(grep -oE 'FRAME beauty 120 [0-9.]+s' "$WORK/logs/test_bench_2.log" | grep -oE '[0-9.]+s$' | tr -d s || true)"
  if [ -n "$sec" ]; then
    DEV="$([ "$BACKEND" = null ] && echo CPU || echo "$BACKEND")"
    result 0 "benchmark ${BENCH_W}px at 2.39:1, ${BENCH_SPP} spp on $DEV: ${sec} s/frame; 1,920 frames = $(awk -v s="$sec" 'BEGIN{printf "%.1f", s*1920/3600}') hours for the light starter scene" "$WORK/logs/test_bench_2.log"
  else
    result 1 "benchmark ${BENCH_W}px" "$WORK/logs/test_bench_2.log"
  fi
fi

note ""
note "Summary: $NPASS passed, $NFAIL failed, $(( (SECONDS-T_START)/60 )) minutes in total."
note "Test images: $S/out/first.png and $S/out/starter.png"
echo "Report: $REPORT"
[ "$NFAIL" = 0 ]
