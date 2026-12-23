"""Ringkas gambar jadi data untuk suara -> audio/scene_data.json (dibaca arrangement.py). Jalankan ulang bila kamera, jamaah, atau jadwal kota berubah.
  jamaah: [dtk, jumlah, energi dB, dekat dB]   energi = jumlah 1/d^2 semua jamaah di posisi kamera; dekat = jumlah 1/d^4 (hanya yang di dekat kamera)
  rumah:  [dtk mulai naik, dB relatif, pan]     rumah paling terdengar tiap 0,1 dtk (2-8 buah, makin ramai makin banyak), dari kapling greybox.hijaz (durasi naik 1,0 dtk)
  naik:   [dtk, dB]                             jumlah energi semua rumah yang sedang naik
Masukan cache/suara/dekat_*.json dan naik.json dibuat di Blender (lihat docs/BRIEF.md 12)."""
import glob, json, os, sys
import numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'source'))
from lib import camera
J = sorted(sum((json.load(open(f)) for f in glob.glob(R + '/cache/suara/dekat_*.json')), []))
D = json.load(open(R + '/cache/suara/naik.json'))['rumah']
T = np.array([d[0] for d in D]); P = np.array([[d[2], d[3], 8.] for d in D]); A = np.array([d[4] * (3.0 if d[5] == 'tall' else 1.0) for d in D])
def lihat(t, X):
    p, q = (np.array(v, float) for v in camera.at(t)[:2]); f = (q - p) / np.linalg.norm(q - p); k = np.cross(f, [0, 0, 1]); k /= np.linalg.norm(k)
    v = X - p; d = np.linalg.norm(v, axis=1); return d, v @ k / d, v @ f / d
E = np.zeros(len(T)); K = np.zeros(len(T))
for b in np.unique(np.round(T * 4) / 4):
    m = np.abs(T - b) <= .125; d, k, f = lihat(b + .5, P[m]); E[m] = A[m] / 150 / (d / 200) ** 2 * np.where(f > .62, 1, .25); K[m] = np.clip(k * 1.5, -1, 1)
db = lambda v: 10 * np.log10(np.maximum(v, 1e-9)); rumah = []
acak = np.random.default_rng(1880)
for a in np.arange(17, 47, .1):
    i = np.where((T >= a - 1e-6) & (T < a + .1 - 1e-6))[0]
    if len(i):
        n = int(np.clip(2 + db(E[i].sum()) / 4, 2, 8)); j = i[np.argsort(E[i])[::-1][:n]]
        rumah += [[round(float(T[k] + acak.uniform(-.08, .22)), 2), round(float(db(E[k])), 1), round(float(K[k]), 2)] for k in j]
rumah.sort(); naik = [[round(float(t), 2), round(float(db(E[(T <= t + .1) & (T > t - 1.1)].sum() / 1.2)), 1)] for t in np.arange(16, 47.01, .25)]
json.dump(dict(jamaah=[[r[0], r[1], r[6], r[7]] for r in J], rumah=rumah, naik=naik), open(R + '/audio/scene_data.json', 'w'), separators=(',', ':'))
print(len(rumah), 'rumah'); print('naik', [n for n in naik if n[0] % 1 == 0]); r = np.array(rumah); print('dB rumah', np.percentile(r[:, 1], [5, 50, 95]), 'pan', np.percentile(r[:, 2], [5, 50, 95]))
