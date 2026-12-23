#!/usr/bin/env python3
"""Kirim hasil render film ke R2 per potongan 2 detik, begitu komposit potongannya lengkap.

  python3 server/upload_segments.py OUT A B TUJUAN [--done BERKAS]

Potongan k (0-39) berisi frame 1+48k .. 48+48k; potongan 39 juga memuat frame 1921;
potongan 40-42 = orbit penutup, frame 1922-2041. Tiap potongan dikodekan
hampir tanpa rugi (H.264 crf 9, 10 bit bila ffmpeg mendukung, GOP tertutup) sehingga bisa disambung tanpa kode ulang,
lalu dikirim lewat worker.py ke TUJUAN/seg_KKK.mp4. Bila server mati di tengah jalan, server berikutnya cukup merender
potongan yang belum ada di R2. Setelah terkirim, EXR beauty potongan itu dihapus (diganti berkas kosong penanda).
"""
import os, subprocess, sys, time

N, AKHIR, ORBIT = 48, 1921, 2041
out, A, B, tujuan = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4].rstrip('/')
done = sys.argv[sys.argv.index('--done') + 1] if '--done' in sys.argv else None
PEK = os.environ.get('PEKERJA') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'worker.py')


def potongan():
    k = 0
    while 1 + N * k <= AKHIR - 1:
        a = 1 + N * k; b = AKHIR if a + N >= AKHIR else a + N - 1
        if a >= A and b <= B: yield k, a, b
        k += 1
    for a in range(AKHIR + 1, ORBIT + 1, N):           # orbit penutup: potongan 40-42 mulai di frame 1922
        b = min(a + N - 1, ORBIT)
        if a >= A and b <= B: yield k, a, b
        k += 1


def png(f): return f'{out}/comp/comp_{f:04d}.png'


def habis(): return bool(done) and os.path.exists(done + '.komposit')      # semua komposit sudah berhenti


def jadi(f): return os.path.exists(png(f)) and (habis() or time.time() - os.path.getmtime(png(f)) > 5)   # selesai ditulis


def kirim(k, a, b):
    s = f'{out}/seg_{k:03d}.mp4'
    r = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '24', '-start_number', str(a), '-i', f'{out}/comp/comp_%04d.png',
                        '-frames:v', str(b - a + 1), '-c:v', 'libx264', '-preset', 'medium', '-crf', '9', '-g', '24',
                        '-x264-params', 'open-gop=0', '-pix_fmt', 'yuv420p10le', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                        '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', s])
    if r.returncode: return False
    for i in range(6):
        if subprocess.run([sys.executable, PEK, 'kirim', s, f'{tujuan}/seg_{k:03d}.mp4']).returncode == 0: break
        time.sleep(20 * (i + 1))
    else: return False
    for f in range(a, b + 1):
        e = f'{out}/beauty_{f:04d}.exr'
        if os.path.exists(e): open(e, 'w').close()      # penanda: sudah dirender dan terkirim
    print(f'[segmen] {k:03d} f{a}-{b} terkirim, {os.path.getsize(s) / 1e6:.0f} MB', flush=True)
    return True


sisa = list(potongan()); gagal = 0
print(f'[segmen] {len(sisa)} potongan untuk f{A}-{B} -> {tujuan}', flush=True)
while sisa:
    akhir = habis()
    siap = [p for p in sisa if all(jadi(f) for f in range(p[1], p[2] + 1))]
    for p in siap:
        if not kirim(*p): gagal += 1; print(f'[segmen] {p[0]:03d} GAGAL', flush=True)
        sisa.remove(p)
    if not siap:
        if akhir:
            print(f'[segmen] berhenti, {len(sisa)} potongan belum lengkap: {[p[0] for p in sisa][:8]}', flush=True); gagal += len(sisa); break
        time.sleep(10)
sys.exit(1 if gagal else 0)
