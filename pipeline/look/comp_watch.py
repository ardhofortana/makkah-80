"""Compositing that runs alongside the GPU render: processes a frame as soon as its beauty is done.

    python pipeline/look/comp_watch.py DIR --frames 1,2,3 --worker 0 --workers 2 --done DIR/.render_done

Worker k takes frames k, k+n, ... from the list. A frame is ready when cam_FFFF.json exists (render_pass
writes it AFTER beauty_FFFF.exr has been moved to its final name) and is older than 2 s. Frames that already have
comp/comp_FFFF.png are skipped, so this script may be run again. Stops when all its frames are done, or when
the --done file exists and the remaining frames have no beauty (render failed at that frame): exits with 1.
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comp import comp
from common import OIDN

q = argparse.ArgumentParser()
q.add_argument('dir'); q.add_argument('--frames', required=True)
q.add_argument('--worker', type=int, default=0); q.add_argument('--workers', type=int, default=1)
q.add_argument('--done', required=True)
A = q.parse_args()
mine = [int(v) for v in A.frames.split(',')][A.worker::A.workers]
out = f'{A.dir}/comp'
dn = None
while True:
    todo = [f for f in mine if not os.path.exists(f'{out}/comp_{f:04d}.png')]
    if not todo:
        print(f'[watch {A.worker}] done, {len(mine)} frames', flush=True)
        sys.exit(0)
    ready = [f for f in todo if os.path.exists(f'{A.dir}/cam_{f:04d}.json')
             and time.time() - os.path.getmtime(f'{A.dir}/cam_{f:04d}.json') > 2]
    if not ready:
        if os.path.exists(A.done):
            # the render has stopped; give one more round for files that were just written
            time.sleep(3)
            if not [f for f in todo if os.path.exists(f'{A.dir}/cam_{f:04d}.json')]:
                print(f'[watch {A.worker}] render stopped, {len(todo)} frames without beauty: {todo[:8]}', flush=True)
                sys.exit(1)
            continue
        time.sleep(3)
        continue
    dn = dn or OIDN()
    for f in ready:
        comp(A.dir, f, out, False, False, True, dn)
