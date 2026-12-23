"""Mix arrangement.py into a 48 kHz stereo track for the whole film.
  python audio/mix.py OUT.wav [--lufs -17] [--bus FOLDER] [--sounds FOLDER]     # --bus: also save each bus on its own
Needs numpy, scipy, ffmpeg. Every file is measured (BS.1770, 400 ms) and set to the figure in arrangement.py: continuous sounds by their gated
average loudness, one-shots by their loudest moment, so silent parts in a file do not push its level up.
"""
import os, subprocess, sys, zlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, lfilter, sosfilt
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from effects import EFFECTS
from arrangement import MASTER, TRIM_BEDS, TRIM_ID, TRIM_HITS, BEDS, HITS, DUCKS, CAMERA, DURATION, BED_SEED, FIRST_TAKE
if '--only' in sys.argv:                                      # --only BUS[:id,id]: save just one raw bus (quick test)
    b_, _, i_ = sys.argv[sys.argv.index('--only') + 1].partition(':'); match = lambda h: h[0] == b_ and (not i_ or h[1] in i_.split(','))
    BEDS = [h for h in BEDS if match(h)]; HITS = [q for q in HITS if match(q)]
SR = 48000; arg = sys.argv[1:]; opt = lambda k, d: arg[arg.index(k) + 1] if k in arg else d
E = opt('--sounds', os.path.join(D, 'sounds')); LUFS = float(opt('--lufs', '-17')); N = int(round(DURATION * SR)); T = np.arange(N, dtype=np.float32) / SR
F = np.float32

def momentary(x, weighted=True):
    """Loudness every 100 ms (400 ms window). weighted=False: plain RMS, for low sounds that the K weighting does not see."""
    if len(x) < .4 * SR: x = np.pad(x, ((0, int(.4 * SR) - len(x)), (0, 0)))
    if weighted:
        x = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0)
        x = lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], x, axis=0)
    c = np.concatenate([[0], np.cumsum((x.astype(np.float64) ** 2).sum(1))]); w, h = int(.4 * SR), int(.1 * SR); i = np.arange(0, len(x) - w + 1, h)
    return -.691 + 10 * np.log10((c[i + w] - c[i]) / w + 1e-12)
def gated(L):
    q = 10 ** (L / 10); m = L > 10 * np.log10(q.mean()) - 10; return 10 * np.log10(q[m].mean())
def tame(x, limit):
    """Soft peak limiter: single peaks (a footstep, a knock) do not stick out of a continuous sound."""
    e = maximum_filter1d(np.abs(x).max(1), int(.012 * SR)); g = np.minimum(1, limit / np.maximum(e, 1e-9))
    return x * uniform_filter1d(minimum_filter1d(g, int(.012 * SR)), int(.012 * SR))[:, None].astype(F)
def filt(x, lp=None, hp=None):
    if lp: x = sosfilt(butter(2, min(lp, 20000), 'low', fs=SR, output='sos'), x, axis=0)
    if hp: x = sosfilt(butter(2, hp, 'high', fs=SR, output='sos'), x, axis=0)
    return x.astype(F)
def read(iv):
    id, v = iv; loop = EFFECTS[id][3]; p = f'{E}/{id}_{v}.mp3'
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    x = filt(np.frombuffer(b, F).reshape(-1, 2), hp=24); low = id in ('low_drone', 'rumble', 'boom'); L = momentary(x, not low)
    if loop:                                                    # even out slow swells inside the file, then tame its peaks
        q = uniform_filter1d(np.maximum(L, L.max() - 30), 21, mode='nearest'); g = np.clip((gated(L) - q) * .7, -9, 9)
        x = x * (10 ** (np.interp(np.arange(len(x)) / SR, np.arange(len(L)) * .1 + .2, g) / 20)).astype(F)[:, None]
        x = x * F(10 ** ((-23 - gated(momentary(x, not low))) / 20)); x = tame(x, 10 ** ((-23 + 13) / 20))
        k = gated(momentary(x, not low))
    else:
        x = x * F(10 ** ((-23 - L.max()) / 20)); x = tame(x, 10 ** ((-23 + 19) / 20)); k = momentary(x, not low).max()
    x = x * F(10 ** ((-23 - k) / 20))
    if low:                                                  # overtones, so the drone can also be heard on small speakers
        x = x + filt(np.tanh(x * 14) / 14, hp=90, lp=900) * F(1.2)
    return iv, x
used = sorted({(h[1], v) for h in BEDS for v in range(EFFECTS[h[1]][2])} | {(s[1], v) for s in HITS for v in range(EFFECTS[s[1]][2])})
missing = [f'{i}_{v}' for i, v in used if not os.path.exists(f'{E}/{i}_{v}.mp3')]
if missing: sys.exit(f'{len(missing)} sounds are missing: {missing[:6]} ... run generate_effects.py')
with ThreadPoolExecutor(4) as ex: X = dict(ex.map(read, used))

def repitch(x, r):
    if abs(r - 1) < 1e-3: return x
    q = np.arange(int(len(x) / r)) * r; return np.stack([np.interp(q, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1).astype(F)
def pan_to(x, pan):
    """Stereo pan: the far side gets quieter and part of it moves over; the stereo image of the file is kept."""
    a = abs(pan); d, j = (0, 1) if pan < 0 else (1, 0); y = np.empty_like(x); y[:, d] = x[:, d] + x[:, j] * a * .6; y[:, j] = x[:, j] * (1 - a) ** .7
    return y * F(1 / np.sqrt(1 + .35 * a))
def loop_to(x, n, start, fade=1.5):
    c = min(int(fade * SR), len(x) // 3); w = np.sin(np.linspace(0, np.pi / 2, c, dtype=F))[:, None]; z = x.copy(); z[:c] *= w; z[-c:] *= w[::-1]
    y = np.zeros((n + 2 * len(x), 2), F); k = 0; h = len(x) - c
    while k < n + len(x): y[k:k + len(x)] += z; k += h
    i = c + int(start * (len(x) - c)) % h; return y[i:i + n]
FAR = np.interp(T, [t for t, _ in CAMERA], [np.clip(np.log(d / 60) / np.log(1500 / 60), 0, 1) for _, d in CAMERA]).astype(F)[:, None]
def blur(y, mix=.4, decay=.07):
    """Blur voices: syllables melt into the next +-0.2 s. Do not go further: tested, 12 layers + full blur turn into hiss without human voices."""
    r = np.random.default_rng(99); t = np.arange(int(.45 * SR)) / SR; ir = r.standard_normal((len(t), 2)) * np.exp(-t / decay)[:, None]; ir /= np.sqrt((ir ** 2).sum(0))
    return (y * F(np.sqrt(1 - mix)) + fftconvolve(y, ir, axes=0)[:len(y)].astype(F) * F(np.sqrt(mix))).astype(F)
BUS = {}; SEND = {r: np.zeros((N, 2), F) for r in ('courtyard', 'hall', 'valley')}
def put(bus, y, i, reverb, room):
    B = BUS.setdefault(bus, np.zeros((N, 2), F)); a = max(0, -i); i = max(0, i); k = min(len(y) - a, N - i)
    if k > 0: B[i:i + k] += y[a:a + k]; SEND[room][i:i + k] += y[a:a + k] * F(reverb)
ducked = np.zeros(N, F)
for t, d, w in DUCKS: ducked -= F(d) * np.exp(-((T - t) / w) ** 2).astype(F)
for bus, id, curve, width, reverb, room, far, lp, hp, layers in BEDS:
    r = np.random.default_rng(BED_SEED.get((bus, id, curve[0][0])) or zlib.crc32(f'{bus}{id}{curve[0][0]}'.encode())); n = EFFECTS[id][2] * layers; y = np.zeros((N, 2), F)
    pan = np.linspace(-width, width, n)[r.permutation(n)] if n > 1 else [0]
    W = (.4 if id == 'murmur_passing' else .62) ** np.arange(n) if bus == 'DHIKR' else np.ones(n)            # one or two layers in front, the rest behind: the voices do not flatten into hiss
    for k in range(n):
        x = X[id, k % EFFECTS[id][2]]
        x = repitch(x, [1, .93, 1.06, .88][(k // EFFECTS[id][2]) % 4]); y += pan_to(loop_to(x, N, r.random()), pan[k] * (.35 if bus == 'DHIKR' and k == 0 else 1)) * F(W[k])
    y *= F(1 / np.sqrt((W ** 2).sum())); y = filt(y, lp, hp)
    if bus == 'DHIKR': y = blur(y, .3 if id.startswith('murmur') else .4)
    if bus in ('AMBIENCE', 'CROWD', 'BUILD', 'CITY', 'RISE'): y = y - F(.35) * sosfilt(butter(1, [2000, 5000], 'band', fs=SR, output='sos'), y, axis=0).astype(F)
    if far: y = y * (1 - far * FAR) + filt(y, 1800) * (far * FAR)
    g = np.interp(T, [a for a, _ in curve], [b for _, b in curve]).astype(F)
    g = np.where(g <= -59, -120, g) + F(TRIM_BEDS.get(bus, 0) + TRIM_ID.get(id, 0)) + (ducked if bus != 'LOW' else 0) * (.5 if bus == 'DHIKR' else 1); y *= (10 ** ((g + 23) / 20)).astype(F)[:, None]
    put(bus, y, 0, reverb, room)
turn = {}
for bus, id, t, db, pan, reverb, room, lp, pitch, cut in HITS:
    v = turn.get(id, FIRST_TAKE.get(id, zlib.crc32(id.encode()) % 7)); turn[id] = v + 1
    x = repitch(X[id, v % EFFECTS[id][2]], pitch)
    if cut: m = int(cut * SR); x = x[len(x) // 8:][:m].copy(); w = int(.12 * SR); x[:w] *= np.linspace(0, 1, w, dtype=F)[:, None]
    x = filt(x, lp) if lp else x.copy(); q = min(len(x), int(.25 * SR)); x[-q:] *= np.linspace(1, 0, q, dtype=F)[:, None] ** 2
    put(bus, pan_to(x, pan) * F(10 ** ((db + TRIM_HITS.get(bus, 0) + 23) / 20)), int(t * SR), reverb, room)
if '--only' in arg:
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', arg[0]], input=BUS[BEDS[0][0] if BEDS else HITS[0][0]].tobytes(), check=True); sys.exit()
rng = np.random.default_rng(638); G = np.zeros((N, 2), F)
for name, (dur, decay, delay, top) in dict(courtyard=(1.4, .32, .015, 6500), hall=(3.0, .75, .02, 5500), valley=(3.6, .85, .09, 2800)).items():
    t = np.arange(int(dur * SR)) / SR; ir = filt(rng.standard_normal((len(t), 2)) * np.exp(-t / decay)[:, None], top, 120); ir[:int(delay * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(0)); G += fftconvolve(SEND[name], ir, axes=0)[:N].astype(F)
BUS['REVERB'] = G * F(.42)
def through(y, af, *dest):
    return subprocess.run(['ffmpeg', '-y', '-hide_banner', '-nostats', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-af', af,
                           *(dest or ('-f', 'null', '-'))], input=y.astype(F).tobytes(), capture_output=True, check=True).stderr.decode()
loudness = lambda s: float(s.rsplit('I:', 1)[1].split()[0])
Y = sum(BUS.values()) * (10 ** (np.interp(T, *zip(*MASTER)) / 20)).astype(F)[:, None]; q = int(1.8 * SR); Y[-q:] *= (np.cos(np.linspace(0, np.pi / 2, q, dtype=F)) ** 2)[:, None]
glue = 'highpass=f=26,volume=%.2fdB,acompressor=threshold=-14dB:ratio=1.5:attack=25:release=350:knee=6,alimiter=limit=0.86:attack=5:release=150:level=false'
g = LUFS - loudness(through(Y, 'highpass=f=26,ebur128'))
for _ in range(3): g += LUFS - loudness(through(Y, glue % g + ',ebur128'))
out = arg[0]; through(Y, glue % g + f',atrim=end_sample={N}', '-ar', str(SR), '-c:a', 'pcm_s24le', out)
print(f'{out}: {N / SR:.2f} s, {len(BEDS)} beds, {len(HITS)} hits, final gain {g:+.1f} dB')
print('loudness per bus (LUFS, after the final gain), every 5 s\n' + ' ' * 9 + ''.join(f'{a:5d}' for a in range(0, int(DURATION), 5)))
for n, B in [*BUS.items(), ('TOTAL', Y)]:
    L = momentary(B, n != 'LOW') + g; print(f'{n:9s}' + ''.join('    .' if (m := 10 * np.log10((10 ** (L[a * 10:a * 10 + 50] / 10)).mean())) < -60 else f'{m:5.0f}' for a in range(0, int(DURATION), 5)))
    if '--bus' in arg and n != 'TOTAL': os.makedirs(opt('--bus', ''), exist_ok=True); through(B, 'volume=%.2fdB' % g, '-ar', str(SR), '-c:a', 'pcm_s24le', os.path.join(opt('--bus', ''), n + '.wav'))
