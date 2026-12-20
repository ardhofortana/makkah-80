"""Jalur kamera kontinu 80 detik (BRIEF bagian 10), diinterpolasi Catmull-Rom.

Setiap ketukan: detik, bearing posisi dari Ka'bah (derajat), jarak datar (m), tinggi di atas mataf (m),
lensa (mm, sensor 36 mm), titik bidik (x, y, z). Akhir film dari matchmove foto senja HD
(tools/matchmove_senja.py, 20 Des 2026): kamera di (807, 1283, 777), pandang 212,9°, menunduk 20,9°, 26 mm.
"""
import math
from .coords import bearing_xy

K = (0.0, 0.0, 6.0)            # Ka'bah, tengah badan
FINAL_CAM = (807.0, 1283.0, 777.0)
FINAL_YAW, FINAL_PITCH, FINAL_LENS = 212.9, 20.9, 26.0

def _fwd(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return (math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p))

_f = _fwd(FINAL_YAW, FINAL_PITCH)
_s = (FINAL_CAM[2] - 40.0) / -_f[2]          # titik pada sumbu pandang setinggi 40 m (tengah bingkai)
FINAL_TGT = tuple(c + _s * d for c, d in zip(FINAL_CAM, _f))

def P(b, d, h):
    x, y = bearing_xy(b, d); return (x, y, h)

# (detik, posisi, bidik, lensa)
BEATS = [
    (0.0,  P(70, 21, 1.6),     (0.0, 0.0, 2.2),    26),   # di antara langkah, jamaah kiri -> kanan
    (2.0,  P(64, 24, 3.0),     (0.0, 0.0, 4.0),    28),
    (4.5,  P(58, 50, 25),      (-5, -5, 4.0),      35),   # lorong di antara rumah, kawanan 1-2
    (7.5,  P(50, 70, 35),      K,                  35),   # kain putih turun, tiga perempat
    (9.6,  P(40, 140, 80),     (0, 0, 0),          35),   # tepi halaman terbentuk, rumah runtuh
    (10.5, P(44, 90, 45),      (0, 0, 2),          35),   # bayangan serambi Utsman
    (13.5, P(24, 33, 7),       (-1, 1, 5.5),       35),   # batu dan ambang: dinding pintu + sisi Hijr
    (15.4, P(36, 34, 9),       (0, 0, 6.5),        40),   # kelim merah
    (19.5, P(50, 160, 90),     (0, 0, 0),          35),   # halaman terbuka
    (22.0, P(60, 260, 150),    (0, 0, 0),          35),   # ruang baru (Abbasiyah)
    (25.5, P(70, 110, 45),     (-10, -10, 4),      35),   # deret lengkung
    (28.7, P(58, 45, 15),      (0, 0, 7.0),        50),   # kain hitam, depan dinding pintu
    (31.0, P(80, 60, 4),       (0, 0, 9),          27),   # rendah di halaman, naik sambil berbelok
    (34.0, P(95, 150, 55),     (0, 0, 0),          35),   # kubah terbaca
    (39.5, P(80, 260, 130),    (0, 0, 0),          35),   # batas serambi utuh
    (42.0, P(46, 300, 95),     (0, -20, 10),       35),   # menyusuri tepi atap permukiman
    (46.5, P(50, 150, 19),     (0, 0, 8),          35),   # seolah di atap rumah
    (49.5, P(40, 320, 90),     (0, 0, 0),          35),   # masjid dalam kota
    (52.5, P(35, 300, 160),    (0, 0, 0),          35),   # atap lama -> transisi
    (57.0, P(33, 300, 150),    (0, 0, 0),          35),
    (59.5, P(38, 220, 110),    (0, 0, 0),          35),   # galeri baru terisi
    (61.5, P(45, 85, 38),      (0, 0, 0),          35),   # mataf dari galeri atas
    (64.5, P(40, 400, 210),    (0, -60, 0),        35),   # plaza
    (67.0, P(32, 900, 500),    (-20, -150, 40),    35),   # bukit dan kota
    (69.8, P(30, 1300, 720),   (-30, -200, 80),    33),   # menara mendominasi
    (73.0, (840, 1340, 800),   None,               29),   # mendekati pose akhir
    (77.0, FINAL_CAM,          FINAL_TGT,          FINAL_LENS),
    (80.0, (FINAL_CAM[0] - 4, FINAL_CAM[1] - 6, FINAL_CAM[2] - 1), FINAL_TGT, FINAL_LENS),
]

def _cr(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
                 for a, b, c, d in zip(p0, p1, p2, p3))

def _ease(t):
    return t * t * (3 - 2 * t)

def _beats():
    out = []
    for i, (t, pos, tgt, lens) in enumerate(BEATS):
        if tgt is None:   # titik bidik antara ketukan sebelum dan sesudah
            tgt = tuple((a + b) / 2 for a, b in zip(BEATS[i - 1][2] or K, BEATS[i + 1][2]))
        out.append((t, pos, tgt, lens))
    return out

def at(t):
    """(posisi, titik bidik, lensa) pada detik t."""
    B = _beats()
    if t <= B[0][0]:
        return B[0][1:]
    if t >= B[-1][0]:
        return B[-1][1:]
    for i in range(len(B) - 1):
        if B[i][0] <= t <= B[i + 1][0]:
            break
    u = (t - B[i][0]) / (B[i + 1][0] - B[i][0])
    i0, i3 = max(i - 1, 0), min(i + 2, len(B) - 1)
    if t >= 73.0:        # melambat sampai hampir diam
        u = _ease(u)
    pos = _cr(B[i0][1], B[i][1], B[i + 1][1], B[i3][1], u)
    tgt = _cr(B[i0][2], B[i][2], B[i + 1][2], B[i3][2], u)
    lens = B[i][3] + (B[i + 1][3] - B[i][3]) * _ease(u)
    pos = (pos[0], pos[1], max(pos[2], 1.2))      # jangan masuk tanah (lantai mataf 0 m)
    return pos, tgt, lens
