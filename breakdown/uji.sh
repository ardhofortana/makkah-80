#!/bin/bash
# Uji satu frame 4K tiap lapisan di server; kirim JPG dan waktu per frame.
. ~/makkah/env.sh; cd ~/makkah/makkah-80; O=~/makkah/bk/uji; rm -rf $O; mkdir -p $O; A=~/makkah/film/adegan85.blend
r() { $BLENDER -b $A --python breakdown/lapis.py -- --w 3840 --out $O "$@" 2>&1 | grep -E "^\[lapis\]|Error|Traceback|error"; }
r --f 1057-1058 --jenis clay --nama sketsa --pass z,n --spp 16 --persist 1
r --f 660-661 --jenis clay --nama kabah --spp 24 --mb 1 --persist 1
r --f 208-209 --jenis clay --nama runtuh --spp 24 --mb 1
r --f 1849-1850 --jenis clay --nama senja --pass z,n,ao --spp 32 --mb 1 --persist 1
r --f 1153-1154 --jenis rangka --spp 32 --mb 1 --persist 1
r --f 1921-1922 --jenis asli --spp 80 --mb 1 --persist 1
$BLENDER -b ~/makkah/film/animatic_v4.blend --python source/render_frames.py -- --stills 45 --res 3840 --spp 64 --out $O/low 2>&1 | grep -E "^\[render\]|Error" | tail -2
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader
time "$PYTHON" breakdown/olah.py $O --kerja 4
cd $O; for f in *.png low/*.png; do ffmpeg -v error -y -i $f -vf format=yuvj444p -q:v 3 $(basename $f .png).jpg; done; ls -la *.png | awk '{print $5,$NF}'
for f in *.jpg *.json; do python3 "$PEKERJA" kirim $f hasil/$NAMA/uji/$f >/dev/null; done; echo UJI_SELESAI
