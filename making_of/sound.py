"""Sound of the 30-second making-of film: effects only, no music.
  python making_of/sound.py OUT.wav [--film cache/bk/suara/foley85.wav] [--lufs -18]      # --film: the mix of the main film (python audio/mix.py FILE.wav)
Three ingredients: beds (looped), one-shots, and pieces of the main film's mix from the same moments as the picture. Sound ids: audio/effects.py."""
import os, subprocess, sys, numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); E = R + '/audio/sounds'; SR = 48000; N = 30 * SR; T = np.arange(N) / SR; a = sys.argv
g_ = lambda k, d: a[a.index(k) + 1] if k in a else d; F = np.float32
def read(p): return np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout, F).reshape(-1, 2)
def filt(x, lp=None, hp=None):
    if lp: x = sosfilt(butter(2, lp, 'low', fs=SR, output='sos'), x, axis=0)
    if hp: x = sosfilt(butter(2, hp, 'high', fs=SR, output='sos'), x, axis=0)
    return x.astype(F)
def loudness(x, peak):
    """Momentary LUFS (400 ms): peak for one-shots, gated average for beds."""
    if len(x) < .4 * SR: x = np.pad(x, ((0, int(.4 * SR) - len(x)), (0, 0)))
    x = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0); x = lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], x, axis=0)
    c = np.concatenate([[0], np.cumsum((x.astype('f8') ** 2).sum(1))]); w = int(.4 * SR); i = np.arange(0, len(x) - w + 1, SR // 10); L = -.691 + 10 * np.log10((c[i + w] - c[i]) / w + 1e-12)
    return L.max() if peak else 10 * np.log10((10 ** (L[L > L.max() - 20] / 10)).mean())
def pan_to(x, p0, p1=None):
    """Stereo pan (-1 left .. 1 right), may move from p0 to p1."""
    p = np.linspace(p0, p0 if p1 is None else p1, len(x)); t = (p + 1) * np.pi / 4; m = x.mean(1); return np.stack([(x[:, 0] * .5 + m * .5) * np.cos(t), (x[:, 1] * .5 + m * .5) * np.sin(t)], 1).astype(F) * F(1.3)
def curve(k): return np.interp(T, [q[0] for q in k], [q[1] for q in k])
# (id, take, [(s, dB)], lp, hp)
BEDS = [('low_drone', 0, [(0, -60), (.6, -34), (14, -33), (15.2, -40), (21, -36), (24.6, -33), (26.2, -38), (29, -42), (30, -70)], 500, None),
          ('map_lines', 0, [(2.8, -70), (3.1, -31), (4.2, -28), (5.3, -31), (5.9, -70)], None, 250), ('map_lines', 1, [(3.4, -70), (3.8, -33), (4.9, -32), (5.8, -70)], None, 400),
          ('pencil_strokes', 0, [(5.95, -70), (6.15, -24), (8.2, -24), (8.75, -34), (9.05, -70)], None, 120), ('pencil_hatching', 0, [(6.6, -70), (6.95, -27), (8.4, -27), (8.8, -36), (9.1, -70)], None, 160)]
# (id, take, second of the sound's peak, dB, pan start, pan end, lp, pitch)
HITS = [*[('paper_drop', i, .28 + .15 * i, -23 - (i > 1) * 2, p, p, None, 1 - .03 * (i % 3)) for i, p in enumerate((-.5, .5, -.7, -.25, .25, .7))],
        ('soft_whoosh', 0, 2.35, -29, .5, 0, 5000, .8), ('soft_boom', 0, 4.65, -26, 0, 0, None, 1), ('glass_mesh', 0, 4.05, -33, -.3, .3, 6000, 1), ('glass_mesh', 1, 4.75, -34, .4, -.4, 6000, 1.1),
        ('soft_whoosh', 1, 6.02, -24, .8, -.8, None, 1), ('paper_drop', 2, 6.22, -27, 0, 0, None, .8),
        ('soft_whoosh', 2, 9.12, -24, .8, -.8, None, 1), ('blocks_set', 0, 9.55, -25, -.3, -.3, None, .9), ('blocks_set', 1, 10.45, -26, .35, .35, None, .85), ('blocks_set', 2, 11.3, -27, 0, 0, None, .95), ('soft_boom', 1, 9.3, -28, 0, 0, None, 1.1),
        ('soft_whoosh', 3, 12.17, -24, .8, -.8, None, 1.05), ('glass_mesh', 2, 12.45, -26, .4, -.4, None, 1), ('glass_mesh', 0, 12.95, -29, -.4, .4, None, 1.15),
        ('soft_whoosh', 4, 13.7, -28, .7, -.7, 4500, .7), ('stone_slide', 0, 13.45, -27, .5, .1, None, 1), ('stone_slide', 1, 13.95, -26, .1, -.3, None, .95), ('stone_slide', 2, 14.35, -27, -.3, -.6, None, 1), ('house_land', 0, 13.7, -28, .3, .3, None, 1), ('house_land', 1, 14.45, -26, -.4, -.4, None, 1), ('vault', 0, 14.15, -28, 0, 0, None, 1),
        ('soft_whoosh', 0, 16.4, -29, .7, -.7, 4500, .75), ('cloth_pull', 0, 15.7, -27, .3, .3, None, 1), ('cloth_heavy', 0, 16.35, -24, .2, 0, None, .95), ('cloth_heavy', 1, 17.1, -25, -.2, 0, None, 1), ('cloth_hiss', 0, 16.8, -30, 0, 0, None, 1),
        ('soft_whoosh', 1, 19.45, -29, .7, -.7, 4500, .75), ('collapse_large', 0, 18.75, -24, .25, .25, None, .9), ('collapse_large', 1, 19.25, -25, -.3, -.3, None, 1), ('bricks_fall', 0, 19.0, -27, .5, .5, None, 1), ('bricks_fall', 1, 19.6, -28, -.5, -.5, None, 1), ('dust_hiss', 0, 19.9, -28, 0, 0, None, 1),
        ('soft_whoosh', 2, 21.02, -29, 0, 0, 3000, .7), ('soft_whoosh', 3, 21.7, -28, .8, .3, None, 1.15), ('soft_whoosh', 4, 21.88, -29, .8, 0, None, 1.0), ('soft_whoosh', 0, 22.05, -28, .8, -.3, None, .9), ('soft_whoosh', 1, 22.98, -29, .3, -.8, None, 1.15), ('soft_whoosh', 2, 23.12, -29, .5, -.8, None, 1.0), ('soft_whoosh', 3, 23.26, -28, .7, -.8, None, .9),
        ('riser', 0, 24.9, -29, .3, 0, None, 1), ('soft_whoosh', 4, 25.48, -26, .8, -.8, None, .7), ('boom', 0, 26.05, -26, 0, 0, None, 1)]
# pieces of the film: (film second at the start, from, to, [(s, dB)], [(s, upper limit in Hz)]); muffled during clay, opens up when the colour comes in
FILM = [(26.5, 15, 18, [(15, -14), (15.8, -10), (17.2, -1), (18, -1)], [(15, 700), (15.8, 1100), (17.2, 18000)]), (7.9, 18, 21, [(18, -10), (18.9, -7), (20.2, -3), (21, -3)], [(18, 900), (18.9, 1500), (20.2, 18000)]),
        (76, 21, 30, [(21, -18), (23.4, -14), (24.8, -8), (26.1, 2), (30, 2)], [(21, 500), (23.4, 900), (24.8, 1800), (26.1, 18000)])]
Y = np.zeros((N, 2), F); G = np.zeros((N, 2), F)
def put(y, i, reverb):
    q = max(0, -i); i = max(0, i); k = min(len(y) - q, N - i)
    if k > 0: Y[i:i + k] += y[q:q + k]; G[i:i + k] += y[q:q + k] * F(reverb)
for id, v, k, lp, hp in BEDS:
    x = filt(read(f'{E}/{id}_{v}.mp3'), lp, hp or 25); x = x * F(10 ** ((-23 - loudness(x, False)) / 20)); c = int(.5 * SR); w = np.linspace(0, 1, c, dtype=F)[:, None] ** .5; z = x.copy(); z[:c] *= w; z[-c:] *= w[::-1]; y = np.zeros((N + len(x), 2), F); i = 0
    while i < N: y[i:i + len(z)] += z; i += len(z) - c
    put(y[:N] * (10 ** ((curve(k) + 23) / 20)).astype(F)[:, None], 0, .15)
for id, v, t, db, p0, p1, lp, pitch in HITS:
    x = filt(read(f'{E}/{id}_{v}.mp3'), lp, 28)
    if abs(pitch - 1) > 1e-3: q = np.arange(int(len(x) / pitch)) * pitch; x = np.stack([np.interp(q, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1).astype(F)
    x = x * F(10 ** ((db - loudness(x, True)) / 20)); e = np.sqrt(np.convolve((x ** 2).sum(1), np.ones(2400) / 2400, 'same')); q = min(len(x), SR // 5); x[-q:] *= np.linspace(1, 0, q, dtype=F)[:, None]
    put(pan_to(x, p0, p1), int(t * SR) - int(e.argmax()), .30)
film = read(g_('--film', R + '/cache/bk/suara/foley85.wav'))
for t0, s0, s1, k, h in FILM:
    n, L = int((s1 - s0) * SR), int(.18 * SR); i0 = int(t0 * SR); q0 = L if i0 >= L else 0; x = film[i0 - q0:i0 + n + (L if s1 < 30 else 0)].copy(); w = np.linspace(0, 1, L, dtype=F)[:, None]; x[:L] *= w
    if s1 < 30: x[-L:] *= w[::-1]
    t = s0 - q0 / SR + np.arange(len(x)) / SR; hz = np.interp(t, [q[0] for q in h], np.log([q[1] for q in h])); B = [500, 900, 1800, 4000, 9000, 18000]; X = [filt(x, b) for b in B]; u = np.interp(hz, np.log(B), np.arange(len(B))); y = np.zeros_like(x)
    for j in range(len(B)): y += X[j] * np.clip(1 - np.abs(u - j), 0, 1).astype(F)[:, None]
    put(y * (10 ** (np.interp(t, [q[0] for q in k], [q[1] for q in k]) / 20)).astype(F)[:, None], int(s0 * SR) - q0, 0)
r = np.random.default_rng(5); t = np.arange(int(1.6 * SR)) / SR; ir = filt((r.standard_normal((len(t), 2)) * np.exp(-t / .38)[:, None]).astype(F), 5500, 150); ir /= np.sqrt((ir ** 2).sum(0)); Y += fftconvolve(G, ir, axes=0)[:N].astype(F) * F(.5)
q = int(.05 * SR); Y[-q:] *= np.linspace(1, 0, q, dtype=F)[:, None]
def through(af, *o): return subprocess.run(['ffmpeg', '-y', '-hide_banner', '-nostats', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-af', af, *(o or ('-f', 'null', '-'))], input=Y.tobytes(), capture_output=True, check=True).stderr.decode()
I = lambda s: float(s.rsplit('I:', 1)[1].split()[0]); LUFS = float(g_('--lufs', '-18')); glue = 'highpass=f=26,volume=%.2fdB,acompressor=threshold=-15dB:ratio=1.6:attack=20:release=300:knee=6,alimiter=limit=0.85:attack=5:release=120:level=false'; g = LUFS - I(through('ebur128'))
for _ in range(3): g += LUFS - I(through(glue % g + ',ebur128'))
through(glue % g, '-ar', str(SR), '-c:a', 'pcm_s24le', a[1]); y = read(a[1])
print(f'{a[1]} {len(y) / SR:.3f} s, gain {g:+.1f} dB, peak {20 * np.log10(np.abs(y).max()):.1f} dBFS'); print('momentary LUFS every 0.5 s:', ' '.join(f'{loudness(y[int(i * SR / 2):int((i + 1) * SR / 2)], True):.0f}' for i in range(60)))
