#!/usr/bin/env python3
"""Turn the rendered film into 2-second segments, each as soon as all its frames are composited, and send them to R2.

  python3 server/upload_segments.py OUT A B TARGET [--done FILE]

Segment k (0-39) holds frames 1+48k .. 48+48k; segment 39 also holds frame 1921;
segments 40-42 = closing orbit, frames 1922-2041. Each segment is encoded
almost losslessly (H.264 crf 9, 10 bit if ffmpeg supports it, closed GOP), so pipeline/final_cut.sh can join them without encoding again,
then sent through worker.py to TARGET/seg_KKK.mp4. If the server stops halfway, the next server only has to render
the segments that are not in R2 yet. After sending, the beauty EXRs of that segment are deleted (replaced by empty marker files).
TARGET "-" sends nothing: the segments stay in OUT and the EXRs are kept.
"""
import os, subprocess, sys, time

N, END, ORBIT = 48, 1921, 2041
out, A, B, target = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4].rstrip('/')
done = sys.argv[sys.argv.index('--done') + 1] if '--done' in sys.argv else None
WORKER = os.environ.get('WORKER') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'worker.py')


def segments():
    k = 0
    while 1 + N * k <= END - 1:
        a = 1 + N * k; b = END if a + N >= END else a + N - 1
        if a >= A and b <= B: yield k, a, b
        k += 1
    for a in range(END + 1, ORBIT + 1, N):           # closing orbit: segments 40-42 start at frame 1922
        b = min(a + N - 1, ORBIT)
        if a >= A and b <= B: yield k, a, b
        k += 1


def png(f): return f'{out}/comp/comp_{f:04d}.png'


def stopped(): return bool(done) and os.path.exists(done + '.comp')      # all compositing has stopped


def ready(f): return os.path.exists(png(f)) and (stopped() or time.time() - os.path.getmtime(png(f)) > 5)   # completely written


def send(k, a, b):
    s = f'{out}/seg_{k:03d}.mp4'
    r = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '24', '-start_number', str(a), '-i', f'{out}/comp/comp_%04d.png',
                        '-frames:v', str(b - a + 1), '-c:v', 'libx264', '-preset', 'medium', '-crf', '9', '-g', '24',
                        '-x264-params', 'open-gop=0', '-pix_fmt', 'yuv420p10le', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                        '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', s])
    if r.returncode: return False
    if target == '-': print(f'[segments] {k:03d} f{a}-{b} written, {os.path.getsize(s) / 1e6:.0f} MB', flush=True); return True
    for i in range(6):
        if subprocess.run([sys.executable, WORKER, 'send', s, f'{target}/seg_{k:03d}.mp4']).returncode == 0: break
        time.sleep(20 * (i + 1))
    else: return False
    for f in range(a, b + 1):
        e = f'{out}/beauty_{f:04d}.exr'
        if os.path.exists(e): open(e, 'w').close()      # marker: rendered and sent
    print(f'[segments] {k:03d} f{a}-{b} sent, {os.path.getsize(s) / 1e6:.0f} MB', flush=True)
    return True


left = list(segments()); failed = 0
print(f'[segments] {len(left)} segments for f{A}-{B} -> {target}', flush=True)
while left:
    last = stopped()
    now = [p for p in left if all(ready(f) for f in range(p[1], p[2] + 1))]
    for p in now:
        if not send(*p): failed += 1; print(f'[segments] {p[0]:03d} FAILED', flush=True)
        left.remove(p)
    if not now:
        if last:
            print(f'[segments] stopped, {len(left)} segments incomplete: {[p[0] for p in left][:8]}', flush=True); failed += len(left); break
        time.sleep(10)
sys.exit(1 if failed else 0)
