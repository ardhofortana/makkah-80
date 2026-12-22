#!/usr/bin/env bash
# Potongan akhir: sambung 40 segmen 4K (server/segmen.py) dan pasang foley.
#   SEG=folder/segmen FOLEY=foley.wav OUT=folder bash pipeline/potong_akhir.sh
# Bila ada seg_KKKh.mp4 (segmen yang dihaluskan), itu yang dipakai. Keluaran:
#   makkah80_master.mov      gambar persis dari render (H.264 10 bit, tanpa kode ulang) + suara PCM 24 bit
#   makkah80_4k.mp4          HEVC 10 bit, hvc1: bisa diputar QuickTime di Mac dan iPhone
#   makkah80_1080p.mp4       H.264 8 bit untuk pratinjau (< 30 MB)
set -euo pipefail
SEG=${SEG:?}; FOLEY=${FOLEY:?}; OUT=${OUT:?}; mkdir -p "$OUT"; SEG=$(realpath "$SEG")
: > "$OUT/daftar.txt"
for k in $(seq -f %03g 0 39); do
  f="$SEG/seg_${k}h.mp4"; [ -s "$f" ] || f="$SEG/seg_$k.mp4"; [ -s "$f" ] || { echo "segmen $k tidak ada"; exit 1; }
  echo "file '$f'" >> "$OUT/daftar.txt"
done
W="-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv"
ffmpeg -v error -y -f concat -safe 0 -i "$OUT/daftar.txt" -i "$FOLEY" -map 0:v -map 1:a -c copy "$OUT/makkah80_master.mov"
n=$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$OUT/makkah80_master.mov")
[ "$n" = 1921 ] || { echo "jumlah frame $n, seharusnya 1921"; exit 1; }
[ "${HANYA_MASTER:-0}" = 1 ] && exit 0
ffmpeg -v error -y -i "$OUT/makkah80_master.mov" -vf "scale=1920:-2:flags=lanczos,format=yuv420p" -c:v libx264 -preset slow -b:v 2400k -pass 1 -passlogfile "$OUT/p1" $W -an -f null -
ffmpeg -v error -y -i "$OUT/makkah80_master.mov" -vf "scale=1920:-2:flags=lanczos,format=yuv420p" -c:v libx264 -preset slow -b:v 2400k -pass 2 -passlogfile "$OUT/p1" $W -c:a aac -b:a 256k -movflags +faststart "$OUT/makkah80_1080p.mp4"
ffmpeg -v error -y -i "$OUT/makkah80_master.mov" -c:v libx265 -preset "${PRE:-medium}" -crf "${CRF:-16}" -pix_fmt yuv420p10le -tag:v hvc1 -x265-params log-level=error:keyint=48 $W -c:a aac -b:a 320k -movflags +faststart "$OUT/makkah80_4k.mp4"
rm -f "$OUT"/p1*
ls -la "$OUT"
