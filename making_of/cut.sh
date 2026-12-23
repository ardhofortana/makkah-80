#!/bin/bash
# 30 s making-of film: 4K frames (making_of/film.py) + sound (making_of/sound.py) -> 4K HEVC 10 bit (hvc1, for QuickTime and iPhone) + 1080p H.264.
#   bash making_of/cut.sh FRAME_DIR SOUND.wav OUT_DIR
set -e; F=$1; A=$2; O=$3; mkdir -p "$O"
N=$(ls "$F"/f_*.jpg | wc -l); [ "$N" = 720 ] || { echo "$N frames, must be 720"; exit 1; }
W="-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"; Q="scale=out_color_matrix=bt709:out_range=tv"
nice ffmpeg -v error -y -framerate 24 -i "$F/f_%04d.jpg" -i "$A" -map 0:v -map 1:a -t 30 -vf "$Q,format=yuv420p10le" -c:v libx265 -preset "${PRE:-medium}" -crf "${CRF:-16}" -maxrate 90M -bufsize 120M -tag:v hvc1 \
  -x265-params log-level=error:keyint=48 $W -c:a aac -b:a 320k -movflags +faststart "$O/t4k.mp4" && mv "$O/t4k.mp4" "$O/makkah_making_of_4k.mp4" && echo 4K_OK
nice ffmpeg -v error -y -framerate 24 -i "$F/f_%04d.jpg" -i "$A" -map 0:v -map 1:a -t 30 -vf "scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 18 -maxrate 9M -bufsize 18M \
  $W -c:a aac -b:a 320k -movflags +faststart "$O/t1k.mp4" && mv "$O/t1k.mp4" "$O/makkah_making_of_1080p.mp4" && echo 1080_OK
ls -la "$O"
