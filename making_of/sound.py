"""Suara film proses 30 detik: efek saja, tanpa musik.
  python making_of/sound.py KELUAR.wav [--film cache/bk/suara/foley85.wav] [--lufs -18]
Tiga bahan: hamparan (berulang), bunyi sekali, dan potongan campuran film utama di waktu yang sama dengan gambarnya."""
import os, subprocess, sys, numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); E = R + '/audio/sounds'; SR = 48000; N = 30 * SR; T = np.arange(N) / SR; a = sys.argv
g_ = lambda k, d: a[a.index(k) + 1] if k in a else d; F = np.float32
def baca(p): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout, F).reshape(-1, 2)
def saring(x, lp=None, hp=None):
    if lp: x = sosfilt(butter(2, lp, 'low', fs=SR, output='sos'), x, axis=0)
    if hp: x = sosfilt(butter(2, hp, 'high', fs=SR, output='sos'), x, axis=0)
    return x.astype(F)
def keras(x, puncak):
    """LUFS sesaat (400 ms): puncak untuk bunyi sekali, rata-rata bergerbang untuk hamparan."""
    if len(x) < .4 * SR: x = np.pad(x, ((0, int(.4 * SR) - len(x)), (0, 0)))
    x = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0); x = lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], x, axis=0)
    c = np.concatenate([[0], np.cumsum((x.astype('f8') ** 2).sum(1))]); w = int(.4 * SR); i = np.arange(0, len(x) - w + 1, SR // 10); L = -.691 + 10 * np.log10((c[i + w] - c[i]) / w + 1e-12)
    return L.max() if puncak else 10 * np.log10((10 ** (L[L > L.max() - 20] / 10)).mean())
def geser(x, p0, p1=None):
    """Pan stereo (-1 kiri .. 1 kanan), boleh bergerak dari p0 ke p1."""
    p = np.linspace(p0, p0 if p1 is None else p1, len(x)); t = (p + 1) * np.pi / 4; m = x.mean(1); return np.stack([(x[:, 0] * .5 + m * .5) * np.cos(t), (x[:, 1] * .5 + m * .5) * np.sin(t)], 1).astype(F) * F(1.3)
def lengkung(k): return np.interp(T, [q[0] for q in k], [q[1] for q in k])
# (id, versi, [(detik, dB)], lp, hp)
HAMPAR = [('dengung_rendah', 0, [(0, -60), (.6, -34), (14, -33), (15.2, -40), (21, -36), (24.6, -33), (26.2, -38), (29, -42), (30, -70)], 500, None),
          ('peta_garis', 0, [(2.8, -70), (3.1, -31), (4.2, -28), (5.3, -31), (5.9, -70)], None, 250), ('peta_garis', 1, [(3.4, -70), (3.8, -33), (4.9, -32), (5.8, -70)], None, 400),
          ('pensil_gores', 0, [(5.95, -70), (6.15, -24), (8.2, -24), (8.75, -34), (9.05, -70)], None, 120), ('pensil_arsir', 0, [(6.6, -70), (6.95, -27), (8.4, -27), (8.8, -36), (9.1, -70)], None, 160)]
# (id, versi, detik puncak bunyi, dB, pan awal, pan akhir, lp, nada)
SATU = [*[('kertas_taruh', i, .28 + .15 * i, -23 - (i > 1) * 2, p, p, None, 1 - .03 * (i % 3)) for i, p in enumerate((-.5, .5, -.7, -.25, .25, .7))],
        ('wus_halus', 0, 2.35, -29, .5, 0, 5000, .8), ('dentum_lembut', 0, 4.65, -26, 0, 0, None, 1), ('jala_kaca', 0, 4.05, -33, -.3, .3, 6000, 1), ('jala_kaca', 1, 4.75, -34, .4, -.4, 6000, 1.1),
        ('wus_halus', 1, 6.02, -24, .8, -.8, None, 1), ('kertas_taruh', 2, 6.22, -27, 0, 0, None, .8),
        ('wus_halus', 2, 9.12, -24, .8, -.8, None, 1), ('balok_taruh', 0, 9.55, -25, -.3, -.3, None, .9), ('balok_taruh', 1, 10.45, -26, .35, .35, None, .85), ('balok_taruh', 2, 11.3, -27, 0, 0, None, .95), ('dentum_lembut', 1, 9.3, -28, 0, 0, None, 1.1),
        ('wus_halus', 3, 12.17, -24, .8, -.8, None, 1.05), ('jala_kaca', 2, 12.45, -26, .4, -.4, None, 1), ('jala_kaca', 0, 12.95, -29, -.4, .4, None, 1.15),
        ('wus_halus', 4, 13.7, -28, .7, -.7, 4500, .7), ('batu_geser', 0, 13.45, -27, .5, .1, None, 1), ('batu_geser', 1, 13.95, -26, .1, -.3, None, .95), ('batu_geser', 2, 14.35, -27, -.3, -.6, None, 1), ('rumah_mendarat', 0, 13.7, -28, .3, .3, None, 1), ('rumah_mendarat', 1, 14.45, -26, -.4, -.4, None, 1), ('kubah', 0, 14.15, -28, 0, 0, None, 1),
        ('wus_halus', 0, 16.4, -29, .7, -.7, 4500, .75), ('kain_tarik', 0, 15.7, -27, .3, .3, None, 1), ('kain_berat', 0, 16.35, -24, .2, 0, None, .95), ('kain_berat', 1, 17.1, -25, -.2, 0, None, 1), ('kain_desis', 0, 16.8, -30, 0, 0, None, 1),
        ('wus_halus', 1, 19.45, -29, .7, -.7, 4500, .75), ('runtuh_besar', 0, 18.75, -24, .25, .25, None, .9), ('runtuh_besar', 1, 19.25, -25, -.3, -.3, None, 1), ('bata_jatuh', 0, 19.0, -27, .5, .5, None, 1), ('bata_jatuh', 1, 19.6, -28, -.5, -.5, None, 1), ('debu_desir', 0, 19.9, -28, 0, 0, None, 1),
        ('wus_halus', 2, 21.02, -29, 0, 0, 3000, .7), ('wus_halus', 3, 21.7, -28, .8, .3, None, 1.15), ('wus_halus', 4, 21.88, -29, .8, 0, None, 1.0), ('wus_halus', 0, 22.05, -28, .8, -.3, None, .9), ('wus_halus', 1, 22.98, -29, .3, -.8, None, 1.15), ('wus_halus', 2, 23.12, -29, .5, -.8, None, 1.0), ('wus_halus', 3, 23.26, -28, .7, -.8, None, .9),
        ('naik', 0, 24.9, -29, .3, 0, None, 1), ('wus_halus', 4, 25.48, -26, .8, -.8, None, .7), ('hentak', 0, 26.05, -26, 0, 0, None, 1)]
# potongan film: (detik film di awal, dari, sampai, [(detik, dB)], [(detik, batas atas Hz)]) — redam saat clay, terbuka saat warna masuk
FILM = [(26.5, 15, 18, [(15, -14), (15.8, -10), (17.2, -1), (18, -1)], [(15, 700), (15.8, 1100), (17.2, 18000)]), (7.9, 18, 21, [(18, -10), (18.9, -7), (20.2, -3), (21, -3)], [(18, 900), (18.9, 1500), (20.2, 18000)]),
        (76, 21, 30, [(21, -18), (23.4, -14), (24.8, -8), (26.1, 2), (30, 2)], [(21, 500), (23.4, 900), (24.8, 1800), (26.1, 18000)])]
Y = np.zeros((N, 2), F); G = np.zeros((N, 2), F)
def taruh(y, i, gema):
    q = max(0, -i); i = max(0, i); k = min(len(y) - q, N - i)
    if k > 0: Y[i:i + k] += y[q:q + k]; G[i:i + k] += y[q:q + k] * F(gema)
for id, v, k, lp, hp in HAMPAR:
    x = saring(baca(f'{E}/{id}_{v}.mp3'), lp, hp or 25); x = x * F(10 ** ((-23 - keras(x, False)) / 20)); c = int(.5 * SR); w = np.linspace(0, 1, c, dtype=F)[:, None] ** .5; z = x.copy(); z[:c] *= w; z[-c:] *= w[::-1]; y = np.zeros((N + len(x), 2), F); i = 0
    while i < N: y[i:i + len(z)] += z; i += len(z) - c
    taruh(y[:N] * (10 ** ((lengkung(k) + 23) / 20)).astype(F)[:, None], 0, .15)
for id, v, t, db, p0, p1, lp, nada in SATU:
    x = saring(baca(f'{E}/{id}_{v}.mp3'), lp, 28)
    if abs(nada - 1) > 1e-3: q = np.arange(int(len(x) / nada)) * nada; x = np.stack([np.interp(q, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1).astype(F)
    x = x * F(10 ** ((db - keras(x, True)) / 20)); e = np.sqrt(np.convolve((x ** 2).sum(1), np.ones(2400) / 2400, 'same')); q = min(len(x), SR // 5); x[-q:] *= np.linspace(1, 0, q, dtype=F)[:, None]
    taruh(geser(x, p0, p1), int(t * SR) - int(e.argmax()), .30)
film = baca(g_('--film', R + '/cache/bk/suara/foley85.wav'))
for t0, s0, s1, k, h in FILM:
    n, L = int((s1 - s0) * SR), int(.18 * SR); i0 = int(t0 * SR); q0 = L if i0 >= L else 0; x = film[i0 - q0:i0 + n + (L if s1 < 30 else 0)].copy(); w = np.linspace(0, 1, L, dtype=F)[:, None]; x[:L] *= w
    if s1 < 30: x[-L:] *= w[::-1]
    t = s0 - q0 / SR + np.arange(len(x)) / SR; hz = np.interp(t, [q[0] for q in h], np.log([q[1] for q in h])); B = [500, 900, 1800, 4000, 9000, 18000]; X = [saring(x, b) for b in B]; u = np.interp(hz, np.log(B), np.arange(len(B))); y = np.zeros_like(x)
    for j in range(len(B)): y += X[j] * np.clip(1 - np.abs(u - j), 0, 1).astype(F)[:, None]
    taruh(y * (10 ** (np.interp(t, [q[0] for q in k], [q[1] for q in k]) / 20)).astype(F)[:, None], int(s0 * SR) - q0, 0)
r = np.random.default_rng(5); t = np.arange(int(1.6 * SR)) / SR; ir = saring((r.standard_normal((len(t), 2)) * np.exp(-t / .38)[:, None]).astype(F), 5500, 150); ir /= np.sqrt((ir ** 2).sum(0)); Y += fftconvolve(G, ir, axes=0)[:N].astype(F) * F(.5)
q = int(.05 * SR); Y[-q:] *= np.linspace(1, 0, q, dtype=F)[:, None]
def lewat(af, *o): return subprocess.run(['ffmpeg', '-y', '-hide_banner', '-nostats', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-af', af, *(o or ('-f', 'null', '-'))], input=Y.tobytes(), capture_output=True, check=True).stderr.decode()
I = lambda s: float(s.rsplit('I:', 1)[1].split()[0]); LUFS = float(g_('--lufs', '-18')); lem = 'highpass=f=26,volume=%.2fdB,acompressor=threshold=-15dB:ratio=1.6:attack=20:release=300:knee=6,alimiter=limit=0.85:attack=5:release=120:level=false'; g = LUFS - I(lewat('ebur128'))
for _ in range(3): g += LUFS - I(lewat(lem % g + ',ebur128'))
lewat(lem % g, '-ar', str(SR), '-c:a', 'pcm_s24le', a[1]); y = baca(a[1])
print(f'{a[1]} {len(y) / SR:.3f} dtk, penguatan {g:+.1f} dB, puncak {20 * np.log10(np.abs(y).max()):.1f} dBFS'); print('LUFS sesaat tiap 0,5 dtk:', ' '.join(f'{keras(y[int(i * SR / 2):int((i + 1) * SR / 2)], True):.0f}' for i in range(60)))
