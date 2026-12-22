"""Campur efek jadi trek stereo 48 kHz sepanjang film.
  python audio/campur.py KELUAR.wav [--efek audio/efek] [--lufs -18]
Butuh numpy, scipy, ffmpeg. Bunyi menerus diulang dengan sambungan silang; gema dari respons ruang buatan (halaman batu).
"""
import os, subprocess, sys
import numpy as np
from scipy.signal import fftconvolve
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from efek import EFEK, ISYARAT, DURASI
NADA = (1.0, 0.92, 1.08, 0.86, 1.14)
SR = 48000; arg = sys.argv[1:]
opsi = lambda k, d: arg[arg.index(k) + 1] if k in arg else d
E = opsi('--efek', os.path.join(D, 'efek')); LUFS = float(opsi('--lufs', '-18')); N = int(round(DURASI * SR))

def baca(p):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(b, np.float32).reshape(-1, 2).astype(np.float64)
    r = np.sqrt((x ** 2).mean()); return x * (0.1 / max(r, 1e-6))          # samakan keras: RMS -20 dB

def ulang(x, n, sil=0.8):
    c = min(int(sil * SR), len(x) // 3); w = np.sqrt(np.linspace(0, 1, c))[:, None]; h = len(x) - c
    y = np.zeros((n + len(x), 2)); k = 0
    while k < n:
        z = x.copy()
        if k: z[:c] *= w
        z[-c:] *= w[::-1]; y[k:k + len(x)] += z; k += h
    return y[:n]

rng = np.random.default_rng(638); t = np.arange(int(1.8 * SR)) / SR
IR = rng.standard_normal((len(t), 2)) * np.exp(-t / 0.38)[:, None]; IR[:int(.012 * SR)] = 0
IR /= np.sqrt((IR ** 2).sum(0)); kering = np.zeros((N, 2)); basah = np.zeros((N, 2)); giliran = {}; hilang = set()
for id, a, b, db, pan, gema, masuk, keluar in ISYARAT:
    v = giliran.get(id, 0); giliran[id] = v + 1; p = f'{E}/{id}_{v % EFEK[id][2]}.mp3'
    if not os.path.exists(p): hilang.add(os.path.basename(p)); continue
    x = baca(p); r = NADA[(v // EFEK[id][2]) % len(NADA)] if b is None else 1.0
    if r != 1.0:                                          # ulangan: nada dan panjang bergeser sedikit
        q = np.arange(int(len(x) / r)) * r; x = np.stack([np.interp(q, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
    n = len(x) if b is None else int((b - a) * SR)
    if b is not None: x = ulang(x, n)
    e = np.ones(n); m = max(1, int(masuk * SR)); q = max(1, int(keluar * SR)); m, q = min(m, n), min(q, n)
    e[:m] *= np.sin(np.linspace(0, np.pi / 2, m)) ** 2; e[-q:] *= np.cos(np.linspace(0, np.pi / 2, q)) ** 2
    th = (pan + 1) * np.pi / 4
    x = x * e[:, None] * 10 ** ((db + 20) / 20) * (np.array([np.cos(th), np.sin(th)]) * np.sqrt(2))
    i = int(a * SR); k = min(n, N - i); kering[i:i + k] += x[:k]; basah[i:i + k] += x[:k] * gema
if hilang: sys.exit(f'{len(hilang)} efek belum ada: {sorted(hilang)[:6]} ... jalankan buat_efek.py')
Y = kering + fftconvolve(basah, IR, axes=0)[:N]
q = int(1.5 * SR); Y[-q:] *= (np.cos(np.linspace(0, np.pi / 2, q)) ** 2)[:, None]
out = arg[0]
def saring(y, af, *keluar):                               # lewat ffmpeg; keluar kosong = kembalikan teks ukuran
    return subprocess.run(['ffmpeg', '-y', '-hide_banner', '-nostats', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-af', af,
                           *(keluar or ('-f', 'null', '-'))], input=y.astype(np.float32).tobytes(), capture_output=True, check=True).stderr.decode()
keras = lambda y: float(saring(y, 'highpass=f=28,ebur128').rsplit('I:', 1)[1].split()[0])
# ratakan pelan (5 dtk) supaya babak sepi tetap terdengar, lalu naikkan ke LUFS dengan pembatas puncak (bukan loudnorm: gerak keras tetap)
w = int(5 * SR); c = np.cumsum(np.pad((Y ** 2).mean(1), (w // 2 + 1, w // 2), mode='edge')); r = np.sqrt((c[w:] - c[:-w])[:N] / w)
Y *= (np.clip(np.median(r) / np.maximum(r, 1e-9), .4, 2.5) ** .5)[:, None]
g = LUFS - keras(Y); batas = 'highpass=f=28,volume=%.2fdB,alimiter=limit=0.84:attack=4:release=120:level=false'
g += LUFS - float(saring(Y, batas % g + ',ebur128').rsplit('I:', 1)[1].split()[0])
saring(Y, batas % g + f',atrim=end_sample={N}', '-ar', str(SR), '-c:a', 'pcm_s24le', out)
print(f'{out}: {N / SR:.2f} dtk, {len(ISYARAT)} isyarat, {len(giliran)} jenis efek')
