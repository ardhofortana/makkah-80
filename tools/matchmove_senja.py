"""Matchmove of the HD dusk photo (refs/img/senja_acuan_pengguna_hd.jpg) against OSM points.

    venv/bin/python tools/matchmove_senja.py      # needs numpy and scipy

The input photo is not in this repository (there is no permission to share it). The script does not read the image itself:
it uses the pixel positions typed in below.
Pinhole camera model, sensor width 36 mm, image 2000 x 1498 px.
3D points in scene coordinates (lib/coords.py): metres from the centre of the Ka'bah, z from the mataf floor.
Pixels were read by hand from the photo (see the note on each line). Minarets whose identity is not certain
are matched automatically to the nearest OSM minaret after an initial solution.
Output: camera position, view direction, lens, error per point; also written to cache/matchmove_senja.json.
"""
import json, math, os, sys
import numpy as np
from scipy.optimize import least_squares

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
W, H, SENSOR = 2000, 1498, 36.0

# Certain points: (name, scene xyz, pixel)
FIXED = [
    ('Ka\'bah, middle of body',       (0.0, 0.0, 7.0),        (984, 903)),
    ('Clock Tower crescent, tip',     (-66.0, -486.0, 611.0), (829, 338)),
    ('North clock face, centre',      (-66.0, -464.0, 420.0), (840, 467)),
    ('Safa minaret, top',             (111.0, -100.0, 89.0),  (857, 828)),
]
# Minaret tops that are visible but whose identity is matched automatically
FREE_TOPS = [(1020, 870), (1052, 862), (1170, 940), (1287, 773), (1312, 838), (1301, 871)]
MINARETS = [  # OSM: position, top height (m above the mataf)
    ((-207, -153), 89), ((-226, -125), 89), ((-16, -159), 89), ((-51, -152), 89), ((111, -100), 89),
    ((15, 162), 89), ((49, 155), 89), ((-156, 50), 89), ((-163, 16), 89),
    ((-354, 119), 137.5), ((28, 372), 137.5), ((-184, 322), 137.5), ((-227, 294), 137.5),
]

def rot(yaw, pitch, roll):
    """Camera: yaw = bearing of the view direction (degrees from north), pitch = downward angle (+), roll."""
    y, p, r = map(math.radians, (yaw, pitch, roll))
    fwd = np.array([math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p)])
    right0 = np.array([math.cos(y), -math.sin(y), 0.0])
    up0 = np.cross(right0, fwd)
    right = right0 * math.cos(r) + up0 * math.sin(r)
    up = np.cross(right, fwd)
    return fwd, right, up

def project(params, P):
    cx, cy, cz, yaw, pitch, roll, f = params
    fwd, right, up = rot(yaw, pitch, roll)
    d = np.asarray(P, float) - np.array([cx, cy, cz])
    zc = d @ fwd
    k = f / SENSOR * W
    u = W / 2 + k * (d @ right) / zc
    v = H / 2 - k * (d @ up) / zc
    return np.stack([u, v], -1)

def solve(points, x0):
    P = np.array([p for _, p, _ in points]); Q = np.array([q for _, _, q in points], float)
    res = least_squares(lambda x: (project(x, P) - Q).ravel(), x0, loss='soft_l1', f_scale=4.0)
    return res.x, project(res.x, P) - Q

def main():
    x0 = [600.0, 1300.0, 900.0, 205.0, 33.0, 0.0, 30.0]
    x, err = solve(FIXED, x0)
    # match the free tops to OSM minarets
    tops3d = [(m[0][0], m[0][1], m[1] + 2.0) for m in MINARETS]
    proj = project(x, tops3d)
    pts = list(FIXED)
    for q in FREE_TOPS:
        i = int(np.argmin(np.linalg.norm(proj - np.array(q), axis=1)))
        d = float(np.linalg.norm(proj[i] - np.array(q)))
        if d < 40:
            pts.append((f'OSM minaret {MINARETS[i][0]} {MINARETS[i][1]} m', tops3d[i], q))
    for _ in range(2):
        x, err = solve(pts, x)
    cx, cy, cz, yaw, pitch, roll, f = x
    dist = math.hypot(cx, cy); brg = (math.degrees(math.atan2(cx, cy)) + 360) % 360
    print(f'camera: x {cx:.0f} y {cy:.0f} z {cz:.0f} m  (bearing from Ka\'bah {brg:.1f}°, horizontal distance {dist:.0f} m, height {cz:.0f} m above mataf)')
    print(f'view: bearing {yaw % 360:.1f}°, pitched down {pitch:.1f}°, roll {roll:.2f}°, lens {f:.1f} mm (sensor 36 mm)')
    for (n, _, q), e in zip(pts, err):
        print(f'  {n:42s} pixel {q}  error {math.hypot(*e):5.1f} px')
    print(f'mean error {np.mean(np.linalg.norm(err, axis=1)):.1f} px over {len(pts)} points')
    out = dict(cam=[cx, cy, cz], yaw=yaw % 360, pitch=pitch, roll=roll, lens_mm=f, sensor_mm=SENSOR,
               image=[W, H], points=[(n, list(p), list(q)) for n, p, q in pts],
               rms_px=float(np.sqrt(np.mean(np.sum(err ** 2, 1)))))
    os.makedirs(os.path.join(ROOT, 'cache'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'cache', 'matchmove_senja.json'), 'w'), indent=1)

if __name__ == '__main__':
    main()
