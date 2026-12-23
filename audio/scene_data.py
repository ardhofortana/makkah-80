"""Reduce the picture to data for the sound -> audio/scene_data.json (read by arrangement.py). Run again when the camera, the crowd or the city schedule changes.
  crowd:  [s, count, energy dB, near dB]       energy = sum of 1/d^2 over all pilgrims at the camera position; near = sum of 1/d^4 (only those close to the camera)
  houses: [s when it starts to rise, relative dB, pan]   the most audible houses in every 0.1 s (2-8 of them, more when it is busy), from the plots of greybox.hijaz (rise time 1.0 s)
  rising: [s, dB]                              summed energy of all houses that are rising
The inputs cache/sound/crowd_*.json and houses.json were exported from the scene in Blender (see docs/BRIEF.md 12) and are not in the repo; scene_data.json is.
  crowd_*.json: rows [s, count, -, -, -, -, energy dB, near dB, -]; houses.json: {"houses": [[s, -, x, y, area, "tall" or "low"], ...]}"""
import glob, json, os, sys
import numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'source'))
from lib import camera
J = sorted(sum((json.load(open(f)) for f in glob.glob(R + '/cache/sound/crowd_*.json')), []))
D = json.load(open(R + '/cache/sound/houses.json'))['houses']
T = np.array([d[0] for d in D]); P = np.array([[d[2], d[3], 8.] for d in D]); A = np.array([d[4] * (3.0 if d[5] == 'tall' else 1.0) for d in D])
def view(t, X):
    p, q = (np.array(v, float) for v in camera.at(t)[:2]); f = (q - p) / np.linalg.norm(q - p); k = np.cross(f, [0, 0, 1]); k /= np.linalg.norm(k)
    v = X - p; d = np.linalg.norm(v, axis=1); return d, v @ k / d, v @ f / d
E = np.zeros(len(T)); K = np.zeros(len(T))
for b in np.unique(np.round(T * 4) / 4):
    m = np.abs(T - b) <= .125; d, k, f = view(b + .5, P[m]); E[m] = A[m] / 150 / (d / 200) ** 2 * np.where(f > .62, 1, .25); K[m] = np.clip(k * 1.5, -1, 1)
db = lambda v: 10 * np.log10(np.maximum(v, 1e-9)); houses = []
rng = np.random.default_rng(1880)
for a in np.arange(17, 47, .1):
    i = np.where((T >= a - 1e-6) & (T < a + .1 - 1e-6))[0]
    if len(i):
        n = int(np.clip(2 + db(E[i].sum()) / 4, 2, 8)); j = i[np.argsort(E[i])[::-1][:n]]
        houses += [[round(float(T[k] + rng.uniform(-.08, .22)), 2), round(float(db(E[k])), 1), round(float(K[k]), 2)] for k in j]
houses.sort(); rising = [[round(float(t), 2), round(float(db(E[(T <= t + .1) & (T > t - 1.1)].sum() / 1.2)), 1)] for t in np.arange(16, 47.01, .25)]
json.dump(dict(crowd=[[r[0], r[1], r[6], r[7]] for r in J], houses=houses, rising=rising), open(R + '/audio/scene_data.json', 'w'), separators=(',', ':'))
print(len(houses), 'houses'); print('rising', [n for n in rising if n[0] % 1 == 0]); r = np.array(houses); print('dB houses', np.percentile(r[:, 1], [5, 50, 95]), 'pan', np.percentile(r[:, 2], [5, 50, 95]))
