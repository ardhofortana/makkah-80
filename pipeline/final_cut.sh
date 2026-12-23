#!/usr/bin/env bash
# Final cut: join all 4K segments (server/upload_segments.py) and add the foley.
# The 85 s film = segments 000-039 (0-80 s) + 040-042 (closing orbit, frames 1922-2041).
#   SEG=segment/folder FOLEY=foley.wav OUT=folder bash pipeline/final_cut.sh
# If seg_KKKh.mp4 exists (a smoothed segment), that one is used. Output:
#   makkah85_master.mov      picture exactly as rendered (H.264 10 bit, no re-encode) + PCM 24 bit sound
#   makkah85_4k.mp4          HEVC 10 bit, hvc1: plays in QuickTime on Mac and iPhone
#   makkah85_1080p.mp4       H.264 8 bit for preview (< 30 MB)
set -euo pipefail
AKHIR=${AKHIR:-42}; FRAME=${FRAME:-2041}; SEG=${SEG:?}; FOLEY=${FOLEY:?}; OUT=${OUT:?}; mkdir -p "$OUT"; SEG=$(realpath "$SEG")
OUT=$(realpath "$OUT"); W="-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv"
pilih() { [ -s "$SEG/seg_${1}h.mp4" ] && echo "$SEG/seg_${1}h.mp4" || echo "$SEG/seg_$1.mp4"; }
# HEVC per segment, skipped if it exists and is newer than its source. CICIL=1: only process the segments already available, then stop.
hevc_semua() {
  mkdir -p "$OUT/hevc"
  for k in $(seq -f %03g 0 "$AKHIR"); do
    f=$(pilih $k); h="$OUT/hevc/seg_$k.mp4"; [ -s "$f" ] || continue; [ "$h" -nt "$f" ] && continue
    nice ffmpeg -v error -y -i "$f" -c:v libx265 -preset "${PRE:-medium}" -crf "${CRF:-16}" -pix_fmt yuv420p10le -tag:v hvc1 -x265-params log-level=error:keyint=48 $W "$OUT/hevc/t.mp4" && mv "$OUT/hevc/t.mp4" "$h" && echo "hevc $k"
  done
}
[ "${CICIL:-0}" = 1 ] && { hevc_semua; exit 0; }
: > "$OUT/concat_list.txt"
for k in $(seq -f %03g 0 "$AKHIR"); do
  f=$(pilih $k); [ -s "$f" ] || { echo "segment $k is missing"; exit 1; }
  echo "file '$f'" >> "$OUT/concat_list.txt"
done
ffmpeg -v error -y -f concat -safe 0 -i "$OUT/concat_list.txt" -i "$FOLEY" -map 0:v -map 1:a -c copy "$OUT/makkah85_master.mov"
n=$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$OUT/makkah85_master.mov")
[ "$n" = "$FRAME" ] || { echo "frame count $n, expected $FRAME"; exit 1; }
[ "${HANYA_MASTER:-0}" = 1 ] && exit 0
ffmpeg -v error -y -i "$OUT/makkah85_master.mov" -vf "scale=1920:-2:flags=lanczos,format=yuv420p" -c:v libx264 -preset slow -b:v 2400k -pass 1 -passlogfile "$OUT/p1" $W -an -f null -
ffmpeg -v error -y -i "$OUT/makkah85_master.mov" -vf "scale=1920:-2:flags=lanczos,format=yuv420p" -c:v libx264 -preset slow -b:v 2400k -pass 2 -passlogfile "$OUT/p1" $W -c:a aac -b:a 256k -movflags +faststart "$OUT/makkah85_1080p.mp4"
hevc_semua; for k in $(seq -f %03g 0 "$AKHIR"); do echo "file '$OUT/hevc/seg_$k.mp4'"; done > "$OUT/concat_list_hevc.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$OUT/concat_list_hevc.txt" -i "$FOLEY" -map 0:v -map 1:a -c:v copy -tag:v hvc1 -c:a aac -b:a 320k -movflags +faststart "$OUT/makkah85_4k.mp4"
n=$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 "$OUT/makkah85_4k.mp4"); [ "$n" = "$FRAME" ] || { echo "4K: frame count $n"; exit 1; }
rm -f "$OUT"/p1*
ls -la "$OUT"
