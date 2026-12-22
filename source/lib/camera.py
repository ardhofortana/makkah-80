"""Jalur kamera kontinu 80 detik (BRIEF bagian 10), diinterpolasi Hermite dengan kecepatan
Catmull-Rom tak seragam: kecepatan bersambung di setiap ketukan, tinggi tidak menukik di antara ketukan.

Setiap ketukan: detik, bearing posisi dari Ka'bah (derajat), jarak datar (m), tinggi di atas mataf (m),
lensa (mm, sensor 36 mm), titik bidik (x, y, z). Akhir film berangkat dari matchmove foto senja HD
(tools/matchmove_senja.py, 20 Des 2026: kamera (807, 1283, 777), pandang 212,9°, menunduk 20,9°, 26 mm), lalu atas
permintaan pengguna diturunkan ke 600 m, didongakkan ke 10,5° dan digeser 5° ke kanan: langit naik dari ±15% ke ±36%
tinggi bingkai, Menara Jam menembus langit, arah matahari terbenam masuk bingkai di ±87% lebar.
"""
import math
from .coords import bearing_xy

K = (0.0, 0.0, 6.0)            # Ka'bah, tengah badan
MATCH_CAM = (807.0, 1283.0, 777.0)               # hasil matchmove foto acuan (cache/matchmove_senja.json)
MATCH_YAW, MATCH_PITCH, MATCH_LENS = 212.9, 20.9, 26.0
FINAL_CAM = (807.0, 1283.0, 600.0)               # komposisi akhir film: langit lebih lapang (lihat docstring)
FINAL_YAW, FINAL_PITCH, FINAL_LENS = 217.9, 10.5, 26.0

def _fwd(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return (math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p))

_f = _fwd(FINAL_YAW, FINAL_PITCH)
_s = 1550.0                                  # titik bidik pada sumbu pandang, sejauh bidikan ketukan 69,8
FINAL_TGT = tuple(c + _s * d for c, d in zip(FINAL_CAM, _f))

def P(b, d, h):
    x, y = bearing_xy(b, d); return (x, y, h)

# (detik, posisi, bidik, lensa)
BEATS = [
    (0.0,  P(70, 21, 1.6),     (0.0, 0.0, 2.2),    26),   # di antara langkah, jamaah kiri -> kanan
    (2.0,  P(64, 24, 3.0),     (0.0, 0.0, 4.0),    28),
    (4.5,  P(58, 50, 25),      (-5, -5, 4.0),      35),   # lorong di antara rumah, kawanan 1-2
    (7.5,  P(50, 70, 35),      K,                  35),   # kain putih turun, tiga perempat
    (9.6,  P(42, 112, 60),     (0, 0, 0),          35),   # tepi halaman terbentuk, rumah runtuh
    (11.0, P(44, 82, 40),      (0, 0, 2),          35),   # bayangan serambi Utsman
    (13.5, P(24, 33, 7),       (-1, 1, 5.5),       35),   # batu dan ambang: dinding pintu + sisi Hijr
    (15.4, P(36, 34, 9),       (0, 0, 6.5),        40),   # kelim merah
    (19.5, P(50, 160, 90),     (0, 0, 0),          35),   # halaman terbuka
    (22.0, P(60, 260, 150),    (0, 0, 0),          35),   # ruang baru (Abbasiyah)
    (25.5, P(70, 110, 45),     (-10, -10, 4),      35),   # deret lengkung
    (28.7, P(58, 45, 15),      (0, 0, 7.0),        50),   # kain hitam, depan dinding pintu
    (31.0, P(80, 52, 4),       (0, 0, 9),          27),   # rendah di halaman, naik sambil berbelok (melintas serambi timur ±13,6 m)
    (34.0, P(95, 150, 55),     (0, 0, 0),          35),   # kubah terbaca
    (39.5, P(80, 260, 130),    (0, 0, 0),          35),   # batas serambi utuh
    (42.0, P(55, 250, 150),    (0, 0, 6),          35),   # sudut tinggi di atas permukiman (Ka'bah tak tertutup)
    (46.5, P(48, 160, 105),    (0, 0, 6),          35),   # menunduk ±32° ke halaman Utsmani
    (49.5, P(40, 280, 150),    (0, 0, 0),          35),   # masjid dalam kota
    (52.5, P(35, 300, 160),    (0, 0, 0),          35),   # atap lama -> transisi
    (57.0, P(33, 300, 150),    (0, 0, 0),          35),
    (59.5, P(38, 175, 88),     (0, 0, 0),          35),   # galeri baru terisi
    (61.5, P(45, 125, 32),     (0, 0, 0),          35),   # mataf dari galeri atas (di atas galeri Saudi pertama, denah timur-barat)
    (64.5, P(40, 400, 210),    (0, -60, 0),        35),   # plaza
    (67.0, P(32, 900, 500),    (-20, -150, 40),    35),   # bukit dan kota
    (69.8, P(30, 1300, 720),   (-30, -200, 80),    33),   # menara mendominasi
    (77.0, FINAL_CAM,          FINAL_TGT,          FINAL_LENS),
    (80.0, (FINAL_CAM[0] - 4, FINAL_CAM[1] - 6, FINAL_CAM[2] - 1), FINAL_TGT, FINAL_LENS),
]

def _ease(t):
    return t * t * (3 - 2 * t)

def _beats():
    out = []
    for i, (t, pos, tgt, lens) in enumerate(BEATS):
        if tgt is None:   # titik bidik antara ketukan sebelum dan sesudah
            tgt = tuple((a + b) / 2 for a, b in zip(BEATS[i - 1][2] or K, BEATS[i + 1][2]))
        out.append((t, pos, tgt, lens))
    return out

def _tangents(T, V, monotone_axes=()):
    """Kecepatan (satuan per detik) di tiap ketukan: Catmull-Rom tak seragam, jadi kecepatan
    bersambung di setiap ketukan walau jarak waktunya berbeda. Sumbu di monotone_axes dijaga
    tanpa lewat batas (Fritsch-Carlson): di ketukan yang lebih rendah atau lebih tinggi dari
    kedua tetangganya kecepatannya nol, jadi kamera berhenti sejenak di titik balik alih-alih
    melewatinya, dan tidak menukik di bawah ketinggian ketukan."""
    n = len(T)
    M = []
    for i in range(n):
        if i == 0 or i == n - 1:
            M.append([0.0] * len(V[i]))          # mulai dan berhenti dengan tenang
            continue
        m = [(V[i + 1][k] - V[i - 1][k]) / (T[i + 1] - T[i - 1]) for k in range(len(V[i]))]
        for k in monotone_axes:
            d0 = (V[i][k] - V[i - 1][k]) / (T[i] - T[i - 1])
            d1 = (V[i + 1][k] - V[i][k]) / (T[i + 1] - T[i])
            if d0 * d1 <= 0:
                m[k] = 0.0
            else:
                lim = 3 * min(abs(d0), abs(d1))
                m[k] = max(-lim, min(lim, m[k]))
        M.append(m)
    return M

_CACHE = {}

def _spline():
    if not _CACHE:
        B = _beats()
        T = [b[0] for b in B]
        P_ = [b[1] for b in B]
        G = [b[2] for b in B]
        MP = _tangents(T, P_, monotone_axes=(0, 1, 2))
        MG = _tangents(T, G, monotone_axes=(0, 1, 2))
        # ketukan 77 -> 80: kamera hanya bergeser pelan; kecepatan di 77 = geseran itu
        i77 = len(T) - 2
        MP[i77] = [(P_[-1][k] - P_[i77][k]) / (T[-1] - T[i77]) for k in range(3)]
        MG[i77] = [0.0, 0.0, 0.0]
        _CACHE.update(B=B, T=T, P=P_, G=G, MP=MP, MG=MG)
    return _CACHE

def _hermite(p0, p1, m0, m1, h, u):
    u2, u3 = u * u, u * u * u
    h00, h10, h01, h11 = 2 * u3 - 3 * u2 + 1, u3 - 2 * u2 + u, -2 * u3 + 3 * u2, u3 - u2
    return tuple(h00 * a + h10 * h * c + h01 * b + h11 * h * d for a, b, c, d in zip(p0, p1, m0, m1))

# Orbit penutup (dtk 80-85, permintaan pengguna 22 Des 2026): dari komposisi akhir kamera berputar ke KIRI mengelilingi
# titik bidiknya, tinggi dan lensa tetap. Kecepatan sudut naik dari nol selama ORBIT_NAIK dtk, rata, lalu turun ke nol selama
# ORBIT_TURUN dtk (ramp sin kuadrat: percepatan juga bersambung). Jalur sebelum dtk 80 tidak berubah.
AKHIR = 85.0
ORBIT_SUDUT, ORBIT_NAIK, ORBIT_TURUN = 15.0, 1.9, 2.3

def _ramp(x):
    """Integral sin^2(pi x / 2) dari 0 sampai x (0..1): jarak yang ditempuh selama kecepatan naik 0 -> 1."""
    return x / 2 - math.sin(math.pi * x) / (2 * math.pi)

def orbit_sudut(t):
    """Sudut orbit (derajat) pada detik t: 0 di 80, ORBIT_SUDUT di 85."""
    u, D = min(max(t - BEATS[-1][0], 0.0), AKHIR - BEATS[-1][0]), AKHIR - BEATS[-1][0]
    a, b = ORBIT_NAIK, ORBIT_TURUN; total = a / 2 + (D - a - b) + b / 2
    if u <= a: s = a * _ramp(u / a)
    elif u <= D - b: s = a / 2 + (u - a)
    else: s = total - b * _ramp((D - u) / b)
    return ORBIT_SUDUT * s / total

def _orbit(t):
    pos, tgt, lens = BEATS[-1][1:]
    w = math.radians(orbit_sudut(t)); c, s = math.cos(w), math.sin(w)      # searah jarum jam dilihat dari atas = ke kiri kamera
    dx, dy = pos[0] - tgt[0], pos[1] - tgt[1]
    return (tgt[0] + dx * c + dy * s, tgt[1] - dx * s + dy * c, pos[2]), tgt, lens

def at(t):
    """(posisi, titik bidik, lensa) pada detik t."""
    if t > BEATS[-1][0]: return _orbit(t)
    S = _spline()
    B, T = S['B'], S['T']
    if t <= T[0]:
        return B[0][1:]
    if t >= T[-1]:
        return B[-1][1:]
    for i in range(len(T) - 1):
        if T[i] <= t <= T[i + 1]:
            break
    h = T[i + 1] - T[i]
    u = (t - T[i]) / h
    pos = _hermite(S['P'][i], S['P'][i + 1], S['MP'][i], S['MP'][i + 1], h, u)
    tgt = _hermite(S['G'][i], S['G'][i + 1], S['MG'][i], S['MG'][i + 1], h, u)
    lens = B[i][3] + (B[i + 1][3] - B[i][3]) * _ease(u)
    pos = (pos[0], pos[1], max(pos[2], 1.2))      # jangan masuk tanah (lantai mataf 0 m)
    return pos, tgt, lens
