#!/bin/bash
# Render penuh lapisan film proses di server (RTX 4090), olah di CPU bersamaan, lalu kirim. Bisa dilanjutkan.
. ~/makkah/env.sh; cd ~/makkah/makkah-80; O=~/makkah/bk/lapis4k; mkdir -p $O/low; A=~/makkah/film/adegan85.blend; rm -f $O/SELESAI
"$PYTHON" making_of/process_layers.py $O --sampai SELESAI --kerja 4 > $O/olah.log 2>&1 & OLAH=$!
r() { N=$1; shift; L=$O/r_$N.log; for i in 1 2 3; do $BLENDER -b $A --python making_of/layers.py -- --w 3840 --out $O --nama $N "$@" > $L 2>&1; grep -q "selesai" $L && break; echo "ulang $N: $(tail -2 $L)"; done; grep -E "Error|Traceback" $L | head -3; echo "$(date -u +%H:%M) $N $(grep -c ' dtk$' $L) frame, $(grep ' dtk$' $L | tail -1)"; }
low() { $BLENDER -b ~/makkah/film/animatic_v4.blend --python source/render_frames.py -- --from 43.75 --to 47.6 --step 1 --res 3840 --spp 64 --out $O/low 2>&1 | grep -E "Error|Traceback" | head -3; echo "$(date -u +%H:%M) low $(ls $O/low | wc -l) frame"; }
# dua aliran sekaligus: waktu per frame sebagian besar habis di CPU (menyusun adegan), jadi GPU sanggup berbagi
{ r sketsa --f 985-1070 --jenis clay --pass z,n --spp 16 --persist 1; low; r kabah --f 635-697 --jenis clay --spp 32 --mb 1 --persist 1; r senja --f 1823-1890 --jenis clay --pass z,n,ao --spp 64 --mb 1 --persist 1; } & P1=$!
{ r model --f 1124-1206 --jenis clay --spp 24 --mb 1 --persist 1; r rangka --f 1124-1192 --jenis rangka --garis 1.15 --spp 48 --mb 1 --persist 1; r runtuh --f 189-249 --jenis clay --spp 32 --mb 1; r asli --f 1838-1952 --jenis asli --spp 96 --mb 1 --persist 1; } & P2=$!
sleep 240; free -g | sed -n 2p; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader; wait $P1 $P2
touch $O/SELESAI; wait $OLAH; tail -2 $O/olah.log
cd $O/low; for f in *.png; do [ -s ${f%.png}.jpg ] || ffmpeg -v error -y -i $f -vf format=yuvj444p -q:v 2 ${f%.png}.jpg; rm -f $f; done; cd ..
ls | grep -c 'jpg$'; for n in sketsa model rangka kabah runtuh senja asli low; do tar cf $n.tar $(ls | grep "^${n}_.*\(jpg\|json\)$") $([ $n = low ] && echo low); ls -la $n.tar | awk '{print $5,$NF}'; python3 "$PEKERJA" kirim $n.tar hasil/$NAMA/lapis/$n.tar | tail -1; done; echo PENUH_SELESAI
