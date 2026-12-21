"""Komposit yang berjalan bersamaan dengan render GPU: mengolah frame begitu beauty-nya selesai.

    python pipeline/look/comp_watch.py DIR --frames 1,2,3 --worker 0 --workers 2 --done DIR/.render_selesai

Worker k mengambil frame ke-k, k+n, ... dari daftar. Sebuah frame siap bila cam_FFFF.json sudah ada (render_pass
menulisnya SETELAH beauty_FFFF.exr dipindah ke nama akhirnya) dan berumur > 2 dtk. Frame yang sudah punya
comp/comp_FFFF.png dilewati, jadi skrip ini boleh diulang. Berhenti setelah semua frame bagiannya selesai, atau bila
berkas --done ada dan frame yang tersisa tidak punya beauty (render gagal di frame itu): keluar 1.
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
        print(f'[watch {A.worker}] selesai, {len(mine)} frame', flush=True)
        sys.exit(0)
    ready = [f for f in todo if os.path.exists(f'{A.dir}/cam_{f:04d}.json')
             and time.time() - os.path.getmtime(f'{A.dir}/cam_{f:04d}.json') > 2]
    if not ready:
        if os.path.exists(A.done):
            # render sudah berhenti; beri satu putaran lagi untuk berkas yang baru saja ditulis
            time.sleep(3)
            if not [f for f in todo if os.path.exists(f'{A.dir}/cam_{f:04d}.json')]:
                print(f'[watch {A.worker}] render berhenti, {len(todo)} frame tanpa beauty: {todo[:8]}', flush=True)
                sys.exit(1)
            continue
        time.sleep(3)
        continue
    dn = dn or OIDN()
    for f in ready:
        comp(A.dir, f, out, False, False, True, dn)
