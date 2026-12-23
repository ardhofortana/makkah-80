#!/bin/bash
# Render penuh lapisan film proses di server (RTX 4090), olah di CPU bersamaan, lalu kirim. Bisa dilanjutkan.
. ~/makkah/env.sh; cd ~/makkah/makkah-80; O=~/makkah/bk/lapis4k; mkdir -p $O/low; A=~/makkah/film/adegan85.blend; rm -f $O/SELESAI
"$PYTHON" breakdown/olah.py $O --sampai SELESAI --kerja 4 > $O/olah.log 2>&1 & OLAH=$!
r() { for i in 1 2 3; do $BLENDER -b $A --python breakdown/lapis.py -- --w 3840 --out $O "$@" > $O/r.log 2>&1; grep -q "selesai" $O/r.log && break; echo "ulang $*"; tail -3 $O/r.log; done; grep -E "Error|Traceback" $O/r.log | head -3; echo "$(date -u +%H:%M) $* $(grep -c ' dtk$' $O/r.log) frame, $(grep ' dtk$' $O/r.log | tail -1)"; }
r --f 985-1070 --jenis clay --nama sketsa --pass z,n --spp ${SKETSA:-16} --persist 1
$BLENDER -b ~/makkah/film/animatic_v4.blend --python source/render_frames.py -- --from 43.75 --to 47.6 --step 1 --res 3840 --spp 64 --out $O/low 2>&1 | grep -E "Error|Traceback" | head -3; ls $O/low | wc -l
r --f 1124-1206 --jenis clay --nama model --spp 24 --mb 1 --persist 1
r --f 1124-1192 --jenis rangka --spp 48 --mb 1 --persist 1
r --f 635-697 --jenis clay --nama kabah --spp 32 --mb 1 --persist 1
r --f 189-249 --jenis clay --nama runtuh --spp 32 --mb 1
r --f 1823-1890 --jenis clay --nama senja --pass z,n,ao --spp ${SENJA:-64} --mb 1 --persist 1
r --f 1838-1952 --jenis asli --spp 96 --mb 1 --persist 1
touch $O/SELESAI; wait $OLAH; tail -2 $O/olah.log
cd $O/low; for f in *.png; do [ -s ${f%.png}.jpg ] || ffmpeg -v error -y -i $f -vf format=yuvj444p -q:v 2 ${f%.png}.jpg; rm -f $f; done; cd ..
ls | grep -c 'jpg$'; for n in sketsa model rangka kabah runtuh senja asli low; do tar cf $n.tar $(ls | grep "^${n}_.*\(jpg\|json\)$") $([ $n = low ] && echo low); ls -la $n.tar | awk '{print $5,$NF}'; python3 "$PEKERJA" kirim $n.tar hasil/$NAMA/lapis/$n.tar | tail -1; done; echo PENUH_SELESAI
