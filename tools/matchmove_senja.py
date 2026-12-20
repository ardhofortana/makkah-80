"""Matchmove foto senja HD (refs/img/senja_acuan_pengguna_hd.jpg) terhadap titik OSM.

    venv/bin/python tools/matchmove_senja.py      # butuh numpy dan scipy

Model kamera lubang jarum, sensor lebar 36 mm, gambar 2000 x 1498 px.
Titik 3D dalam koordinat adegan (lib/coords.py): meter dari pusat Ka'bah, z dari lantai mataf.
Piksel dibaca tangan dari foto (lihat catatan di tiap baris). Menara yang belum pasti identitasnya
dicocokkan otomatis ke menara OSM terdekat setelah solusi awal.
Keluaran: posisi kamera, arah pandang, lensa, galat per titik; ditulis juga ke cache/matchmove_senja.json.
"""
import json, math, os, sys
import numpy as np
from scipy.optimize import least_squares

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
W, H, SENSOR = 2000, 1498, 36.0

# Titik pasti: (nama, xyz adegan, piksel)
FIXED = [
    ('Ka\'bah, tengah badan',        (0.0, 0.0, 7.0),        (984, 903)),
    ('Bulan sabit Menara Jam, ujung', (-66.0, -486.0, 611.0), (829, 338)),
    ('Muka jam utara, pusat',         (-66.0, -464.0, 420.0), (840, 467)),
    ('Menara Safa, puncak',           (111.0, -100.0, 89.0),  (857, 828)),
]
# Puncak menara yang terlihat tapi identitasnya dicocokkan otomatis
FREE_TOPS = [(1020, 870), (1052, 862), (1170, 940), (1287, 773), (1312, 838), (1301, 871)]
MINARETS = [  # OSM: posisi, tinggi puncak (m di atas mataf)
    ((-207, -153), 89), ((-226, -125), 89), ((-16, -159), 89), ((-51, -152), 89), ((111, -100), 89),
    ((15, 162), 89), ((49, 155), 89), ((-156, 50), 89), ((-163, 16), 89),
    ((-354, 119), 137.5), ((28, 372), 137.5), ((-184, 322), 137.5), ((-227, 294), 137.5),
]

def rot(yaw, pitch, roll):
    """Kamera: yaw = bearing arah pandang (derajat dari utara), pitch = sudut ke bawah (+), roll."""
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
    # cocokkan puncak bebas ke menara OSM
    tops3d = [(m[0][0], m[0][1], m[1] + 2.0) for m in MINARETS]
    proj = project(x, tops3d)
    pts = list(FIXED)
    for q in FREE_TOPS:
        i = int(np.argmin(np.linalg.norm(proj - np.array(q), axis=1)))
        d = float(np.linalg.norm(proj[i] - np.array(q)))
        if d < 40:
            pts.append((f'Menara OSM {MINARETS[i][0]} {MINARETS[i][1]} m', tops3d[i], q))
    for _ in range(2):
        x, err = solve(pts, x)
    cx, cy, cz, yaw, pitch, roll, f = x
    dist = math.hypot(cx, cy); brg = (math.degrees(math.atan2(cx, cy)) + 360) % 360
    print(f'kamera: x {cx:.0f} y {cy:.0f} z {cz:.0f} m  (bearing dari Ka\'bah {brg:.1f}°, jarak datar {dist:.0f} m, tinggi {cz:.0f} m di atas mataf)')
    print(f'pandang: bearing {yaw % 360:.1f}°, menunduk {pitch:.1f}°, roll {roll:.2f}°, lensa {f:.1f} mm (sensor 36 mm)')
    for (n, _, q), e in zip(pts, err):
        print(f'  {n:42s} piksel {q}  galat {math.hypot(*e):5.1f} px')
    print(f'galat rata-rata {np.mean(np.linalg.norm(err, axis=1)):.1f} px dari {len(pts)} titik')
    out = dict(cam=[cx, cy, cz], yaw=yaw % 360, pitch=pitch, roll=roll, lens_mm=f, sensor_mm=SENSOR,
               image=[W, H], points=[(n, list(p), list(q)) for n, p, q in pts],
               rms_px=float(np.sqrt(np.mean(np.sum(err ** 2, 1)))))
    os.makedirs(os.path.join(ROOT, 'cache'), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, 'cache', 'matchmove_senja.json'), 'w'), indent=1)

if __name__ == '__main__':
    main()
