"""Campur arrangement.py jadi trek stereo 48 kHz sepanjang film.
  python audio/mix.py KELUAR.wav [--lufs -17] [--bus FOLDER]     # --bus: simpan tiap bus terpisah
Butuh numpy, scipy, ffmpeg. Tiap berkas diukur (BS.1770, 400 ms) lalu disetel ke angka di arrangement.py: bunyi menerus memakai keras
rata-rata bergerbang, bunyi sekali memakai saat terkerasnya, jadi bagian hening di berkas tidak ikut mengangkat levelnya.
"""
import os, subprocess, sys, zlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, lfilter, sosfilt
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from effects import EFEK
from arrangement import INDUK, TRIM_HAMPAR, TRIM_ID, TRIM_SATU, HAMPAR, SATU, REDAM, KAMERA, DURASI
if '--hanya' in sys.argv:                                     # --hanya BUS[:id,id]: simpan satu bus mentah saja (uji cepat)
    b_, _, i_ = sys.argv[sys.argv.index('--hanya') + 1].partition(':'); cocok = lambda h: h[0] == b_ and (not i_ or h[1] in i_.split(','))
    HAMPAR = [h for h in HAMPAR if cocok(h)]; SATU = [q for q in SATU if cocok(q)]
SR = 48000; arg = sys.argv[1:]; opsi = lambda k, d: arg[arg.index(k) + 1] if k in arg else d
E = opsi('--efek', os.path.join(D, 'sounds')); LUFS = float(opsi('--lufs', '-17')); N = int(round(DURASI * SR)); T = np.arange(N, dtype=np.float32) / SR
F = np.float32

def sesaat(x, bobot=True):
    """Keras tiap 100 ms (jendela 400 ms). bobot=False: RMS biasa, untuk bunyi rendah yang tidak terlihat oleh bobot K."""
    if len(x) < .4 * SR: x = np.pad(x, ((0, int(.4 * SR) - len(x)), (0, 0)))
    if bobot:
        x = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0)
        x = lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], x, axis=0)
    c = np.concatenate([[0], np.cumsum((x.astype(np.float64) ** 2).sum(1))]); w, h = int(.4 * SR), int(.1 * SR); i = np.arange(0, len(x) - w + 1, h)
    return -.691 + 10 * np.log10((c[i + w] - c[i]) / w + 1e-12)
def gerbang(L):
    q = 10 ** (L / 10); m = L > 10 * np.log10(q.mean()) - 10; return 10 * np.log10(q[m].mean())
def jepit(x, batas):
    """Pembatas puncak halus: puncak tunggal (telapak, ketukan) tidak menonjol dari bunyi menerus."""
    e = maximum_filter1d(np.abs(x).max(1), int(.012 * SR)); g = np.minimum(1, batas / np.maximum(e, 1e-9))
    return x * uniform_filter1d(minimum_filter1d(g, int(.012 * SR)), int(.012 * SR))[:, None].astype(F)
def saring(x, lp=None, hp=None):
    if lp: x = sosfilt(butter(2, min(lp, 20000), 'low', fs=SR, output='sos'), x, axis=0)
    if hp: x = sosfilt(butter(2, hp, 'high', fs=SR, output='sos'), x, axis=0)
    return x.astype(F)
def baca(iv):
    id, v = iv; loop = EFEK[id][3]; p = f'{E}/{id}_{v}.mp3'
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    x = saring(np.frombuffer(b, F).reshape(-1, 2), hp=24); rendah = id in ('dengung_rendah', 'gemuruh', 'hentak'); L = sesaat(x, not rendah)
    if loop:                                                    # ratakan naik-turun pelan di dalam berkas, lalu jinakkan puncaknya
        q = uniform_filter1d(np.maximum(L, L.max() - 30), 21, mode='nearest'); g = np.clip((gerbang(L) - q) * .7, -9, 9)
        x = x * (10 ** (np.interp(np.arange(len(x)) / SR, np.arange(len(L)) * .1 + .2, g) / 20)).astype(F)[:, None]
        x = x * F(10 ** ((-23 - gerbang(sesaat(x, not rendah))) / 20)); x = jepit(x, 10 ** ((-23 + 13) / 20))
        k = gerbang(sesaat(x, not rendah))
    else:
        x = x * F(10 ** ((-23 - L.max()) / 20)); x = jepit(x, 10 ** ((-23 + 19) / 20)); k = sesaat(x, not rendah).max()
    x = x * F(10 ** ((-23 - k) / 20))
    if rendah:                                                  # nada atas supaya dengung juga terdengar di pengeras kecil
        x = x + saring(np.tanh(x * 14) / 14, hp=90, lp=900) * F(1.2)
    return iv, x
pakai = sorted({(h[1], v) for h in HAMPAR for v in range(EFEK[h[1]][2])} | {(s[1], v) for s in SATU for v in range(EFEK[s[1]][2])})
hilang = [f'{i}_{v}' for i, v in pakai if not os.path.exists(f'{E}/{i}_{v}.mp3')]
if hilang: sys.exit(f'{len(hilang)} efek belum ada: {hilang[:6]} ... jalankan generate_effects.py')
with ThreadPoolExecutor(4) as ex: X = dict(ex.map(baca, pakai))

def nadakan(x, r):
    if abs(r - 1) < 1e-3: return x
    q = np.arange(int(len(x) / r)) * r; return np.stack([np.interp(q, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1).astype(F)
def geser(x, pan):
    """Pan stereo: sisi jauh dikecilkan dan sebagian isinya dipindah, gambar stereo berkas tetap ada."""
    a = abs(pan); d, j = (0, 1) if pan < 0 else (1, 0); y = np.empty_like(x); y[:, d] = x[:, d] + x[:, j] * a * .6; y[:, j] = x[:, j] * (1 - a) ** .7
    return y * F(1 / np.sqrt(1 + .35 * a))
def ulang(x, n, awal, sil=1.5):
    c = min(int(sil * SR), len(x) // 3); w = np.sin(np.linspace(0, np.pi / 2, c, dtype=F))[:, None]; z = x.copy(); z[:c] *= w; z[-c:] *= w[::-1]
    y = np.zeros((n + 2 * len(x), 2), F); k = 0; h = len(x) - c
    while k < n + len(x): y[k:k + len(x)] += z; k += h
    i = c + int(awal * (len(x) - c)) % h; return y[i:i + n]
JAUH = np.interp(T, [t for t, _ in KAMERA], [np.clip(np.log(d / 60) / np.log(1500 / 60), 0, 1) for _, d in KAMERA]).astype(F)[:, None]
def kabur(y, campur=.4, turun=.07):
    """Kaburkan suara orang: suku kata melebur ke +-0,2 dtk berikutnya. Jangan lebih: diuji 22 Des, 12 lapis + kabur penuh jadi desis tanpa suara manusia."""
    r = np.random.default_rng(99); t = np.arange(int(.45 * SR)) / SR; ir = r.standard_normal((len(t), 2)) * np.exp(-t / turun)[:, None]; ir /= np.sqrt((ir ** 2).sum(0))
    return (y * F(np.sqrt(1 - campur)) + fftconvolve(y, ir, axes=0)[:len(y)].astype(F) * F(np.sqrt(campur))).astype(F)
BUS = {}; KIRIM = {r: np.zeros((N, 2), F) for r in ('halaman', 'aula', 'lembah')}
def taruh(bus, y, i, gema, ruang):
    B = BUS.setdefault(bus, np.zeros((N, 2), F)); a = max(0, -i); i = max(0, i); k = min(len(y) - a, N - i)
    if k > 0: B[i:i + k] += y[a:a + k]; KIRIM[ruang][i:i + k] += y[a:a + k] * F(gema)
tekan = np.zeros(N, F)
for t, d, w in REDAM: tekan -= F(d) * np.exp(-((T - t) / w) ** 2).astype(F)
for bus, id, kurva, lebar, gema, ruang, jauh, lp, hp, lapis in HAMPAR:
    r = np.random.default_rng(zlib.crc32(f'{bus}{id}{kurva[0][0]}'.encode())); n = EFEK[id][2] * lapis; y = np.zeros((N, 2), F)
    pan = np.linspace(-lebar, lebar, n)[r.permutation(n)] if n > 1 else [0]
    W = (.4 if id == 'gumam_lewat' else .62) ** np.arange(n) if bus == 'ZIKIR' else np.ones(n)            # satu-dua lapis di depan, sisanya latar: suara manusianya tidak rata jadi desis
    for k in range(n):
        x = X[id, k % EFEK[id][2]]
        x = nadakan(x, [1, .93, 1.06, .88][(k // EFEK[id][2]) % 4]); y += geser(ulang(x, N, r.random()), pan[k] * (.35 if bus == 'ZIKIR' and k == 0 else 1)) * F(W[k])
    y *= F(1 / np.sqrt((W ** 2).sum())); y = saring(y, lp, hp)
    if bus == 'ZIKIR': y = kabur(y, .3 if id.startswith('gumam') else .4)
    if bus in ('SUASANA', 'RAMAI', 'BANGUN', 'KOTA', 'NAIK'): y = y - F(.35) * sosfilt(butter(1, [2000, 5000], 'band', fs=SR, output='sos'), y, axis=0).astype(F)
    if jauh: y = y * (1 - jauh * JAUH) + saring(y, 1800) * (jauh * JAUH)
    g = np.interp(T, [a for a, _ in kurva], [b for _, b in kurva]).astype(F)
    g = np.where(g <= -59, -120, g) + F(TRIM_HAMPAR.get(bus, 0) + TRIM_ID.get(id, 0)) + (tekan if bus != 'RENDAH' else 0) * (.5 if bus == 'ZIKIR' else 1); y *= (10 ** ((g + 23) / 20)).astype(F)[:, None]
    taruh(bus, y, 0, gema, ruang)
giliran = {}
for bus, id, t, db, pan, gema, ruang, lp, nada, potong in SATU:
    v = giliran.get(id, zlib.crc32(id.encode()) % 7); giliran[id] = v + 1
    x = nadakan(X[id, v % EFEK[id][2]], nada)
    if potong: m = int(potong * SR); x = x[len(x) // 8:][:m].copy(); w = int(.12 * SR); x[:w] *= np.linspace(0, 1, w, dtype=F)[:, None]
    x = saring(x, lp) if lp else x.copy(); q = min(len(x), int(.25 * SR)); x[-q:] *= np.linspace(1, 0, q, dtype=F)[:, None] ** 2
    taruh(bus, geser(x, pan) * F(10 ** ((db + TRIM_SATU.get(bus, 0) + 23) / 20)), int(t * SR), gema, ruang)
if '--hanya' in arg:
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', arg[0]], input=BUS[HAMPAR[0][0] if HAMPAR else SATU[0][0]].tobytes(), check=True); sys.exit()
rng = np.random.default_rng(638); G = np.zeros((N, 2), F)
for nama, (dtk, turun, tunda, atas) in dict(halaman=(1.4, .32, .015, 6500), aula=(3.0, .75, .02, 5500), lembah=(3.6, .85, .09, 2800)).items():
    t = np.arange(int(dtk * SR)) / SR; ir = saring(rng.standard_normal((len(t), 2)) * np.exp(-t / turun)[:, None], atas, 120); ir[:int(tunda * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(0)); G += fftconvolve(KIRIM[nama], ir, axes=0)[:N].astype(F)
BUS['GEMA'] = G * F(.42)
def lewat(y, af, *keluar):
    return subprocess.run(['ffmpeg', '-y', '-hide_banner', '-nostats', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-af', af,
                           *(keluar or ('-f', 'null', '-'))], input=y.astype(F).tobytes(), capture_output=True, check=True).stderr.decode()
keras = lambda s: float(s.rsplit('I:', 1)[1].split()[0])
Y = sum(BUS.values()) * (10 ** (np.interp(T, *zip(*INDUK)) / 20)).astype(F)[:, None]; q = int(1.8 * SR); Y[-q:] *= (np.cos(np.linspace(0, np.pi / 2, q, dtype=F)) ** 2)[:, None]
lem = 'highpass=f=26,volume=%.2fdB,acompressor=threshold=-14dB:ratio=1.5:attack=25:release=350:knee=6,alimiter=limit=0.86:attack=5:release=150:level=false'
g = LUFS - keras(lewat(Y, 'highpass=f=26,ebur128'))
for _ in range(3): g += LUFS - keras(lewat(Y, lem % g + ',ebur128'))
out = arg[0]; lewat(Y, lem % g + f',atrim=end_sample={N}', '-ar', str(SR), '-c:a', 'pcm_s24le', out)
print(f'{out}: {N / SR:.2f} dtk, {len(HAMPAR)} hamparan, {len(SATU)} bunyi, penguatan akhir {g:+.1f} dB')
print('keras tiap bus (LUFS, sesudah penguatan akhir), per 5 dtk\n' + ' ' * 9 + ''.join(f'{a:5d}' for a in range(0, int(DURASI), 5)))
for n, B in [*BUS.items(), ('TOTAL', Y)]:
    L = sesaat(B, n != 'RENDAH') + g; print(f'{n:9s}' + ''.join('    .' if (m := 10 * np.log10((10 ** (L[a * 10:a * 10 + 50] / 10)).mean())) < -60 else f'{m:5.0f}' for a in range(0, int(DURASI), 5)))
    if '--bus' in arg and n != 'TOTAL': os.makedirs(opsi('--bus', ''), exist_ok=True); lewat(B, 'volume=%.2fdB' % g, '-ar', str(SR), '-c:a', 'pcm_s24le', os.path.join(opsi('--bus', ''), n + '.wav'))
