#!/usr/bin/env bash
# Potongan akhir: sambung semua segmen 4K (server/upload_segments.py) dan pasang foley.
# Film 85 dtk = segmen 000-039 (dtk 0-80) + 040-042 (orbit penutup, frame 1922-2041).
#   SEG=folder/segmen FOLEY=foley.wav OUT=folder bash pipeline/final_cut.sh
# Bila ada seg_KKKh.mp4 (segmen yang dihaluskan), itu yang dipakai. Keluaran:
#   makkah85_master.mov      gambar persis dari render (H.264 10 bit, tanpa kode ulang) + suara PCM 24 bit
#   makkah85_4k.mp4          HEVC 10 bit, hvc1: bisa diputar QuickTime di Mac dan iPhone
#   makkah85_1080p.mp4       H.264 8 bit untuk pratinjau (< 30 MB)
set -euo pipefail
AKHIR=${AKHIR:-42}; FRAME=${FRAME:-2041}; SEG=${SEG:?}; FOLEY=${FOLEY:?}; OUT=${OUT:?}; mkdir -p "$OUT"; SEG=$(realpath "$SEG")
OUT=$(realpath "$OUT"); W="-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv"
pilih() { [ -s "$SEG/seg_${1}h.mp4" ] && echo "$SEG/seg_${1}h.mp4" || echo "$SEG/seg_$1.mp4"; }
# HEVC per segmen, dilewati bila sudah ada dan lebih baru dari sumbernya. CICIL=1: kerjakan segmen yang sudah tersedia saja, lalu selesai.
hevc_semua() {
  mkdir -p "$OUT/hevc"
  for k in $(seq -f %03g 0 "$AKHIR"); do
    f=$(pilih $k); h="$OUT/hevc/seg_$k.mp4"; [ -s "$f" ] || continue; [ "$h" -nt "$f" ] && continue
    nice ffmpeg -v error -y -i "$f" -c:v libx265 -preset "${PRE:-medium}" -crf "${CRF:-16}" -pix_fmt yuv420p10le -tag:v hvc1 -x265-params log-level=error:keyint=48 $W "$OUT/hevc/t.mp4" && mv "$OUT/hevc/t.mp4" "$h" && echo "hevc $k"
  done
}
[ "${CICIL:-0}" = 1 ] && { hevc_semua; exit 0; }
: > "$OUT/daftar.txt"
for k in $(seq -f %03g 0 "$AKHIR"); do
  f=$(pilih $k); [ -s "$f" ] || { echo "segmen $k tidak ada"; exit 1; }
  echo "file '$f'" >> "$OUT/daftar.txt"
done
ffmpeg -v error -y -f concat -safe 0 -i "$OUT/daftar.txt" -i "$FOLEY" -map 0:v -map 1:a -c copy "$OUT/makkah85_master.mov"
n=$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$OUT/makkah85_master.mov")
[ "$n" = "$FRAME" ] || { echo "jumlah frame $n, seharusnya $FRAME"; exit 1; }
[ "${HANYA_MASTER:-0}" = 1 ] && exit 0
ffmpeg -v error -y -i "$OUT/makkah85_master.mov" -vf "scale=1920:-2:flags=lanczos,format=yuv420p" -c:v libx264 -preset slow -b:v 2400k -pass 1 -passlogfile "$OUT/p1" $W -an -f null -
ffmpeg -v error -y -i "$OUT/makkah85_master.mov" -vf "scale=1920:-2:flags=lanczos,format=yuv420p" -c:v libx264 -preset slow -b:v 2400k -pass 2 -passlogfile "$OUT/p1" $W -c:a aac -b:a 256k -movflags +faststart "$OUT/makkah85_1080p.mp4"
hevc_semua; for k in $(seq -f %03g 0 "$AKHIR"); do echo "file '$OUT/hevc/seg_$k.mp4'"; done > "$OUT/daftar_hevc.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$OUT/daftar_hevc.txt" -i "$FOLEY" -map 0:v -map 1:a -c:v copy -tag:v hvc1 -c:a aac -b:a 320k -movflags +faststart "$OUT/makkah85_4k.mp4"
n=$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$OUT/makkah85_4k.mp4"); [ "$n" = "$FRAME" ] || { echo "4K: jumlah frame $n"; exit 1; }
rm -f "$OUT"/p1*
ls -la "$OUT"
