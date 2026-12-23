"""Periksa tiap berkas di audio/sounds: keras, hening, pecah, dan mirip-ucapan (Silero VAD lewat onnxruntime).
  VAD=/jalur/silero_vad.onnx python audio/check_effects.py [--semua]     # tanpa --semua: hanya yang bermasalah
Tulis audio/sounds/check.json. Bunyi yang gagal: hapus berkasnya, lalu jalankan generate_effects.py --ya lagi."""
import glob, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from effects import EFEK
db = lambda v: 20 * np.log10(max(float(v), 1e-6))
def baca(p):
    b = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'], capture_output=True).stdout
    return np.frombuffer(b, np.float32)
P = sorted(glob.glob(os.path.join(D, 'sounds', '*.mp3'))); P = [p for p in P if os.path.basename(p).rsplit('_', 1)[0] in EFEK]
with ThreadPoolExecutor(4) as ex: X = list(ex.map(baca, P))
ucap = np.zeros(len(P)); V = os.environ.get('VAD')
if V:
    import onnxruntime as ort
    o = ort.SessionOptions(); o.intra_op_num_threads = 2; m = ort.InferenceSession(V, o); B = 64
    for a in range(0, len(P), B):
        x = X[a:a + B]; n = max(len(q) for q in x) // 512; W = np.zeros((len(x), 64 + n * 512), np.float32)
        for i, q in enumerate(x):
            q = q[:n * 512] * (0.1 / max(np.sqrt((q ** 2).mean()), 1e-6)); W[i, 64:64 + len(q)] = np.clip(q, -1, 1)
        st = np.zeros((2, len(x), 128), np.float32); R = []
        for k in range(n):
            r, st = m.run(None, {'input': W[:, k * 512:k * 512 + 576], 'state': st, 'sr': np.array(16000, np.int64)}); R.append(r[:, 0])
        R = np.array(R)
        for i, q in enumerate(x): ucap[a + i] = (R[:max(1, len(q) // 512), i] > .5).mean()
H = {}
for p, x, u in zip(P, X, ucap):
    n = os.path.basename(p)[:-4]; lp = EFEK[n.rsplit('_', 1)[0]][3]; w = 1600; r = np.sqrt((x[:len(x) // w * w].reshape(-1, w) ** 2).mean(1)); pk = db(np.abs(x).max())
    atas = np.percentile(r, 95); lubang = float((r < atas * 10 ** (-25 / 20)).mean()); t = []
    if pk < -30: t.append('PELAN')
    if (np.abs(x) > .99).mean() > .004: t.append('PECAH')
    if lp and lubang > .12: t.append('BOLONG')
    if u > .15: t.append('UCAPAN?')
    H[n] = dict(dtk=len(x) / 16000, puncak=pk, rms=db(np.sqrt((x ** 2).mean())), lubang=lubang, ucapan=float(u), tanda=t)
    if t or '--semua' in sys.argv: print(f'{n:20s} {len(x) / 16000:5.1f}s puncak {pk:6.1f} rms {H[n]["rms"]:6.1f} lubang {lubang * 100:3.0f}% ucapan {u * 100:3.0f}%', ' '.join(t))
json.dump(H, open(os.path.join(D, 'sounds', 'check.json'), 'w'), indent=0); print(len(H), 'berkas,', sum(bool(h['tanda']) for h in H.values()), 'bermasalah')
