#!/bin/bash
# Render all 4K layers of the making-of film on the server (RTX 4090), process them on the CPU at the same time, then pack and (as a job of server/worker.py) send them. Can be resumed.
#   FILM=film85.blend ANIMATIC=animatic.blend OUT=DIR bash making_of/render_layers.sh
# FILM = the finished 85 s scene (server/README.md), ANIMATIC = the grey-box scene (pipeline/animatic.sh). Layer names (sketsa, model, rangka, ...): see film.py.
. "${WORK:-$HOME/makkah}/env.sh"; cd "$(dirname "$0")/.."; O=${OUT:-$WORK/making_of/layers}; mkdir -p $O/low; O=$(realpath $O); A=${FILM:-cache/film85.blend}; rm -f $O/DONE
"$PYTHON" making_of/process_layers.py $O --until DONE --jobs 4 > $O/process.log 2>&1 & PROC=$!
r() { N=$1; shift; L=$O/r_$N.log; for i in 1 2 3; do $BLENDER -b $A --python making_of/layers.py -- --w 3840 --out $O --name $N "$@" > $L 2>&1; grep -q '^\[layers\] done' $L && break; echo "again $N: $(tail -2 $L)"; done; grep -E "Error|Traceback" $L | head -3; echo "$(date -u +%H:%M) $N $(grep -c '^\[layers\] .* s$' $L) frames, $(grep '^\[layers\] .* s$' $L | tail -1)"; }
low() { $BLENDER -b ${ANIMATIC:-cache/animatic.blend} --python source/render_frames.py -- --from 43.75 --to 47.6 --step 1 --res 3840 --spp 64 --out $O/low 2>&1 | grep -E "Error|Traceback" | head -3; echo "$(date -u +%H:%M) low $(ls $O/low | wc -l) frames"; }
# two streams at once: most of the time per frame is spent on the CPU (preparing the scene), so the GPU can be shared
{ r sketsa --f 985-1070 --type clay --pass z,n --spp 16 --persist 1; low; r kabah --f 635-697 --type clay --spp 32 --mb 1 --persist 1; r senja --f 1823-1890 --type clay --pass z,n,ao --spp 64 --mb 1 --persist 1; } & P1=$!
{ r model --f 1124-1206 --type clay --spp 24 --mb 1 --persist 1; r rangka --f 1124-1192 --type wire --line 1.15 --spp 48 --mb 1 --persist 1; r runtuh --f 189-249 --type clay --spp 32 --mb 1; r asli --f 1838-1952 --type raw --spp 96 --mb 1 --persist 1; } & P2=$!
sleep 240; free -g | sed -n 2p; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader; wait $P1 $P2
touch $O/DONE; wait $PROC; tail -2 $O/process.log
cd $O/low; for f in *.png; do [ -s ${f%.png}.jpg ] || ffmpeg -v error -y -i $f -vf format=yuvj444p -q:v 2 ${f%.png}.jpg; rm -f $f; done; cd ..
ls | grep -c 'jpg$'; for n in sketsa model rangka kabah runtuh senja asli low; do tar cf $n.tar $(ls | grep "^${n}_.*\(jpg\|json\)$") $([ $n = low ] && echo low); ls -la $n.tar | awk '{print $5,$NF}'; [ -z "$WORKER" ] || python3 "$WORKER" send $n.tar results/$WORKER_NAME/layers/$n.tar | tail -1; done; echo ALL_DONE
