"""Kota tradisional Hijaz kotak abu-abu (BRIEF 2, 6, 7): rumah di luar +-110 m dari Ka'bah, dari desa abad ke-7
sampai kota rapat +-1880 (foto Sadiq Bey), lalu dibongkar per zona Saudi.

Jadwal per titik dari lib/citytime (trad_in, trad_out); rumah tidak pernah berada di dalam denah masjid zamannya
(lib/plan: Abbasiyah, Dar al-Nadwa, Bab Ibrahim, Utsmani). Di dalam 110 m rumah baru muncul setelah modul early
selesai (dtk 26), hanya di luar denah Utsmani.

Tata letak:
  1. jalan utama mengikuti dasar lembah (titik kendali dijepit ke dasar wadi), Mas'a lurus selebar 20 m;
  2. deret rumah menghadap Mas'a dan jalan utama;
  3. sisanya dibagi "kampung" (sel Voronoi +-90 m), tiap kampung punya grid blok miring mengikuti jalan terdekat,
     kontur lereng, atau sumbu masjid; blok dibelah jadi kapling 8-20 m, gang 3-5 m di antara blok;
  4. kepadatan turun ke luar, tidak ada rumah di lereng > ~28 derajat atau jauh di atas dasar lembah.
Dua generasi per kapling: rendah 1-2 lantai (sejak trad_in), tinggi 2-6 lantai naik menembus yang rendah pada
dtk 34-41,5; generasi rendah lalu disembunyikan di dalamnya. Rawashin (kayu) hanya pada generasi tinggi < 500 m,
di muka yang menghadap ruang terbuka. Rumah di atas bukit lama (cap Bulbul/Omar) turun bersama bukitnya.

Semua rumah digabung per ember waktu (t_in, t_out dikuantisasi), mesh dibuat langsung dengan numpy.
"""
import math, random, time
import numpy as np
from lib import terrain, plan, citytime, camera

NAME = 'hijaz'
SEED = 1880

R_MAX = 1400.0             # batas kota
R_EARLY = 112.0            # modul early memegang rumah di dalam 110 m sampai dtk 26
T_EARLY_END = 26.0
STOREY0, STOREY = 4.2, 3.7  # lantai dasar, lantai atas (BRIEF 6: 3,5-4 m)
PARAPET = 1.0
SLOPE_MAX = 28.0           # derajat
RAW_R = 500.0              # rawashin hanya di dalam radius ini
T_SWAP0, T_SWAP1 = 34.0, 41.5
T_LOW_HIDE = 43.0          # generasi rendah disembunyikan (sudah tertutup generasi tinggi)
DUR_IN, DUR_OUT = 1.0, 0.8
Q_IN, Q_OUT, Q_DIRECT = 0.5, 0.25, 1.0   # kuantisasi waktu untuk ember gabungan
CAP_DEFAULT = {'bulbul': (63.0, 2.0), 'omar': (66.0, 3.5)}   # sama dengan build_animatic.terrain_objs
CAP_DROP_H = 70.0

# zona masjid dalam sumbu lokal masjid (u, v) + margin jalan keliling
def _mrect(d, m):
    return (d['u0'] - m, d['u1'] + m, d['v0'] - m, d['v1'] + m)
Z_ABB = _mrect(plan.ABBASID, 4.0)
Z_NADWA = _mrect(plan.DAR_NADWA, 4.0)
Z_IBRAHIM = _mrect(plan.BAB_IBRAHIM, 4.0)
Z_OTT = _mrect(plan.OTTOMAN, 6.0)

# Jalan utama lama (perkiraan C): titik kendali kasar, dijepit ke dasar lembah lalu dihaluskan.
# Nama hanya penanda: al-Ghazza ke al-Ma'la (NNE), Ajyad (SSE), al-Misfalah (SSW), al-Syubaikah ke barat,
# al-Syamiyah ke barat laut, Syi'b Ali/Suq al-Lail ke timur laut.
STREETS = [
    ('ghazza', 12.0, [(114, 328), (160, 430), (230, 560), (300, 700), (280, 850), (270, 980), (300, 1120),
                      (340, 1280), (400, 1440)]),
    ('ajyad', 11.0, [(35, -112), (60, -260), (120, -430), (170, -600), (190, -800), (220, -1000), (260, -1200),
                     (300, -1440)]),
    ('misfalah', 12.0, [(-75, -105), (-150, -240), (-240, -420), (-310, -640), (-400, -880), (-470, -1090),
                        (-560, -1290), (-620, -1450)]),
    ('syubaikah', 10.0, [(-105, 40), (-240, 90), (-420, 120), (-650, 170), (-900, 200), (-1150, 260),
                         (-1440, 320)]),
    ('syamiyah', 9.0, [(-40, 112), (-120, 260), (-230, 420), (-380, 560), (-560, 700), (-760, 850)]),
    ('syib_ali', 8.0, [(124, 230), (220, 250), (330, 260), (450, 240), (580, 260)]),
    ('jiyad', 8.0, [(124, -40), (200, -150), (260, -300), (330, -450)]),
]
MASA_W = plan.MASA['width_1']


# ----------------------------------------------------------------------------------------------- medan

def _bilin(arr, x, y):
    z, x0, y0, dx = terrain.grid()
    i = (np.asarray(x, float) - x0) / dx; j = (y0 - np.asarray(y, float)) / dx
    i0 = np.clip(np.floor(i).astype(int), 0, arr.shape[1] - 2); j0 = np.clip(np.floor(j).astype(int), 0, arr.shape[0] - 2)
    fx = np.clip(i - i0, 0, 1); fy = np.clip(j - j0, 0, 1)
    return (arr[j0, i0] * (1 - fx) * (1 - fy) + arr[j0, i0 + 1] * fx * (1 - fy)
            + arr[j0 + 1, i0] * (1 - fx) * fy + arr[j0 + 1, i0 + 1] * fx * fy)

def ground(x, y):
    """Permukaan tempat rumah berdiri: medan + bukit lama yang nanti diratakan."""
    h = terrain.height(x, y)
    for c in terrain.CAPS.values():
        h = h + _bilin(c, x, y)
    return h

def caps_at(x, y):
    return [k for k, c in terrain.CAPS.items() if np.any(_bilin(c, x, y) > 0.5)]


class Field:
    """Grid 20 m: tinggi, lereng, tinggi di atas dasar lembah, derau arah dan derau gugus kepadatan."""
    def __init__(self, rng, half=1600.0, step=20.0):
        self.half, self.step = half, step
        n = int(2 * half / step) + 1
        self.xs = -half + step * np.arange(n)
        X, Y = np.meshgrid(self.xs, self.xs[::-1])
        self.X, self.Y = X, Y
        G = ground(X, Y)
        self.G = G
        gy, gx = np.gradient(G, step); gy = -gy
        self.gx, self.gy = gx, gy
        self.slope = np.degrees(np.arctan(np.hypot(gx, gy)))
        k = int(350 / step)                     # dasar lembah: min dalam +-350 m, lalu dihaluskan
        mn = G.copy()
        for ax in (0, 1):
            pad = np.pad(mn, [(k, k) if a == ax else (0, 0) for a in (0, 1)], mode='edge')
            mn = np.min(np.stack([np.take(pad, range(s, s + n), axis=ax) for s in range(2 * k + 1)]), axis=0)
        fl = mn
        for _ in range(3):
            fl = _blur(fl, 4)
        self.relief = G - fl
        self.Gs = _blur(_blur(G, 2), 2)           # halus untuk menjepit jalan
        # derau nilai dua oktaf
        nz = np.zeros_like(G)
        for sp, amp in ((240.0, 0.65), (90.0, 0.35)):
            m = int(2 * half / sp) + 3
            r = np.array([[rng.random() for _ in range(m)] for _ in range(m)])
            nz += amp * _bilin_grid(r, (X + half) / sp, (half - Y) / sp)
        self.noise = nz
        cl = np.zeros_like(G)                     # derau gugus blok, dinormalkan peringkat -> seragam 0..1
        for sp, amp in ((260.0, 0.55), (75.0, 0.45)):
            m = int(2 * half / sp) + 3
            r = np.array([[rng.random() for _ in range(m)] for _ in range(m)])
            cl += amp * _bilin_grid(r, (X + half) / sp, (half - Y) / sp)
        rk = np.empty(cl.size); rk[np.argsort(cl.ravel())] = np.arange(cl.size)
        self.cluster = (rk / cl.size).reshape(cl.shape)

    def at(self, arr, x, y):
        i = np.clip(np.round((np.asarray(x) + self.half) / self.step).astype(int), 0, len(self.xs) - 1)
        j = np.clip(np.round((self.half - np.asarray(y)) / self.step).astype(int), 0, len(self.xs) - 1)
        return arr[j, i]

def _blur(a, k):
    out = a.copy()
    for ax in (0, 1):
        pad = np.pad(out, [(k, k) if b == ax else (0, 0) for b in (0, 1)], mode='edge')
        n = out.shape[ax]
        out = sum(np.take(pad, range(s, s + n), axis=ax) for s in range(2 * k + 1)) / (2 * k + 1)
    return out

def _bilin_grid(r, u, v):
    i0 = np.clip(np.floor(u).astype(int), 0, r.shape[1] - 2); j0 = np.clip(np.floor(v).astype(int), 0, r.shape[0] - 2)
    fx = np.clip(u - i0, 0, 1); fy = np.clip(v - j0, 0, 1)
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    return (r[j0, i0] * (1 - fx) * (1 - fy) + r[j0, i0 + 1] * fx * (1 - fy) + r[j0 + 1, i0] * (1 - fx) * fy
            + r[j0 + 1, i0 + 1] * fx * fy)


# ----------------------------------------------------------------------------------------------- jalan

def _snap_streets(F):
    """Jepit titik kendali (r > 220 m) ke dasar lembah tegak lurus arah jalan, lalu haluskan (Chaikin)."""
    out = [('masa', MASA_W, [(plan.MASA['x'], plan.MASA['y_safa'] - 5.0), (plan.MASA['x'], plan.MASA['y_marwah'] + 5.0)])]
    for name, w, pts in STREETS:
        P = [tuple(map(float, p)) for p in pts]
        for it in range(2):
            Q = list(P)
            for i in range(1, len(P)):
                x, y = P[i]
                if math.hypot(x, y) < 220:
                    continue
                a = P[i - 1]; b = P[min(i + 1, len(P) - 1)]
                dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / L, dx / L
                ss = np.arange(-60, 61, 5.0)
                g = F.at(F.Gs, x + ss * nx, y + ss * ny) + 0.06 * np.abs(ss)
                s = ss[int(np.argmin(g))]
                Q[i] = (x + s * nx * 0.7, y + s * ny * 0.7)
            P = Q
        for _ in range(2):                       # Chaikin, ujung tetap
            R = [P[0]]
            for i in range(len(P) - 1):
                a, b = P[i], P[i + 1]
                R += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
            R.append(P[-1]); P = R
        out.append((name, w, P))
    return out

def _segments(streets):
    S = []
    for name, w, P in streets:
        for i in range(len(P) - 1):
            S.append((P[i][0], P[i][1], P[i + 1][0], P[i + 1][1], w))
    return np.array(S)

def _seg_dist(px, py, S):
    """Jarak titik ke tiap segmen -> (jarak minimum, indeks segmen)."""
    px = np.asarray(px, float)[..., None]; py = np.asarray(py, float)[..., None]
    ax, ay, bx, by = S[:, 0], S[:, 1], S[:, 2], S[:, 3]
    dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy + 1e-9
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / L2, 0, 1)
    d = np.hypot(px - ax - t * dx, py - ay - t * dy)
    return d.min(-1), d.argmin(-1)


# ----------------------------------------------------------------------------------------------- arah

def orientation(F, S):
    """Sudut rumah (rad) di grid medan, dirata-rata dalam ruang 4*theta (persegi simetris 90 derajat)."""
    X, Y = F.X, F.Y
    flat = np.stack([X.ravel(), Y.ravel()], 1)
    d = np.empty(len(flat)); idx = np.empty(len(flat), int)
    for k in range(0, len(flat), 4000):
        d[k:k + 4000], idx[k:k + 4000] = _seg_dist(flat[k:k + 4000, 0], flat[k:k + 4000, 1], S)
    d = d.reshape(X.shape); idx = idx.reshape(X.shape)
    phi_s = np.arctan2(S[idx, 3] - S[idx, 1], S[idx, 2] - S[idx, 0])
    w_s = 3.0 * np.exp(-(d / 60.0) ** 2)
    phi_c = np.arctan2(F.gy, F.gx) + math.pi / 2
    w_c = np.clip((F.slope - 5.0) / 10.0, 0, 1) * 2.0
    r = np.hypot(X, Y)
    w_m = 4.0 * np.exp(-(r / 260.0) ** 2)
    phi_m = math.radians(plan.ROT)
    phi_n = F.noise * math.pi * 1.3
    c = w_s * np.cos(4 * phi_s) + w_c * np.cos(4 * phi_c) + w_m * math.cos(4 * phi_m) + 0.4 * np.cos(4 * phi_n)
    s = w_s * np.sin(4 * phi_s) + w_c * np.sin(4 * phi_c) + w_m * math.sin(4 * phi_m) + 0.4 * np.sin(4 * phi_n)
    return np.arctan2(s, c) / 4


# ----------------------------------------------------------------------------------------------- kapling

class Raster:
    """Grid hunian 1 m: -1 kosong, -2 jalan, >= 0 indeks kapling."""
    def __init__(self, half=1450.0, res=1.0):
        self.half, self.res = half, res
        self.n = int(2 * half / res)
        self.own = np.full((self.n, self.n), -1, np.int32)

    def window(self, cx, cy, rad):
        i0 = max(int((cx - rad + self.half) / self.res), 0); i1 = min(int((cx + rad + self.half) / self.res) + 1, self.n)
        j0 = max(int((self.half - cy - rad) / self.res), 0); j1 = min(int((self.half - cy + rad) / self.res) + 1, self.n)
        if i1 <= i0 or j1 <= j0:
            return None
        xs = -self.half + (np.arange(i0, i1) + 0.5) * self.res
        ys = self.half - (np.arange(j0, j1) + 0.5) * self.res
        return (j0, j1, i0, i1), xs, ys

    def local(self, cx, cy, rot, rad):
        w = self.window(cx, cy, rad)
        if w is None:
            return None
        sl, xs, ys = w
        X, Y = np.meshgrid(xs - cx, ys - cy)
        c, s = math.cos(rot), math.sin(rot)
        return sl, X * c + Y * s, -X * s + Y * c

    def free(self, x, y):
        i = ((np.asarray(x) + self.half) / self.res).astype(int); j = ((self.half - np.asarray(y)) / self.res).astype(int)
        ok = (i >= 0) & (i < self.n) & (j >= 0) & (j < self.n)
        out = np.ones(np.shape(x), bool)
        out[ok] = self.own[j[ok], i[ok]] < 0
        return out

    def mark_streets(self, S):
        for ax, ay, bx, by, w in S:
            L = math.hypot(bx - ax, by - ay)
            cx, cy = (ax + bx) / 2, (ay + by) / 2
            loc = self.local(cx, cy, math.atan2(by - ay, bx - ax), L / 2 + w)
            if loc is None:
                continue
            (j0, j1, i0, i1), U, V = loc
            # kapsul: jarak ke segmen < w/2
            du = np.maximum(np.abs(U) - L / 2, 0)
            m = np.hypot(du, V) < w / 2
            sub = self.own[j0:j1, i0:i1]
            sub[m & (sub == -1)] = -2


def _rect_corners(cx, cy, sx, sy, rot):
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + a * c - b * s, cy + a * s + b * c) for a, b in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2))]

def _hits_mrect(corners, z):
    """Apakah persegi (sudut dunia) memotong persegi lokal-masjid z = (u0, u1, v0, v1)? (SAT)"""
    L = [plan.to_local(x, y) for x, y in corners]
    us = [p[0] for p in L]; vs = [p[1] for p in L]
    if max(us) < z[0] or min(us) > z[1] or max(vs) < z[2] or min(vs) > z[3]:
        return False
    M = [(z[0], z[2]), (z[1], z[2]), (z[1], z[3]), (z[0], z[3])]
    for i in range(2):                           # sumbu sisi rumah
        ex, ey = L[i + 1][0] - L[i][0], L[i + 1][1] - L[i][1]
        nx, ny = -ey, ex
        a = [p[0] * nx + p[1] * ny for p in L]; b = [p[0] * nx + p[1] * ny for p in M]
        if max(a) < min(b) or max(b) < min(a):
            return False
    return True


class Layout:
    def __init__(self, rng):
        self.rng = rng
        self.lots = []          # dict per kapling
        t = time.time()
        self.F = Field(rng)
        self.streets = _snap_streets(self.F)
        self.S = _segments(self.streets)
        self.theta = orientation(self.F, self.S)
        self.R = Raster()
        self.R.mark_streets(self.S)
        self.t_field = time.time() - t
        self.rejects = {}
        self.phase = 'main'

    def _rej(self, k):
        self.rejects[k] = self.rejects.get(k, 0) + 1
        return k

    def density(self, x, y):
        """Peluang kapling terisi: rapat dekat Haram, menipis ke luar, nol jauh di atas dasar lembah."""
        F = self.F
        r = math.hypot(x, y)
        p_r = 1.0 if r < 420 else max(0.32, 1.0 - 0.68 * (r - 420) / 980)
        rel = float(F.at(F.relief, x, y))
        p_rel = min(max((64.0 - rel) / 30.0, 0.0), 1.0)
        return p_r * p_rel

    def accept(self, x, y):
        """Gugus: derau ruang (bukan acak per kapling) supaya kota tepi berupa kelompok blok, bukan taburan."""
        u = 0.85 * float(self.F.at(self.F.cluster, x, y)) + 0.15 * self.rng.random()
        return u < self.density(x, y)

    def try_lot(self, cx, cy, sx, sy, rot, group, front=False, dens=True):
        """Uji dan pasang satu kapling. rot dalam radian. group = id kampung/deret (jarak antar kelompok >= 1,5 m).
        Fase 'main': tidak boleh menyentuh denah masjid mana pun (+ jalan keliling). Fase 'temp': hanya kapling
        di dalam denah masjid yang lebih luar dari 112 m, yang ada sebelum perluasan dan dibongkar olehnya.
        Mengembalikan True atau alasan penolakan."""
        r = math.hypot(cx, cy)
        if r > R_MAX + 40 or sx < 5.5 or sy < 5.5:
            return self._rej('size')
        if self.phase == 'temp' and r > 260:
            return self._rej('temp_far')
        corners = _rect_corners(cx, cy, sx, sy, rot)
        rc = min(math.hypot(*p) for p in corners)
        if rc > R_MAX:
            return self._rej('rmax')
        if dens and not self.accept(cx, cy):
            return self._rej('density')
        early = rc < R_EARLY                     # di wilayah modul early sampai dtk 26
        zone = any(_hits_mrect(corners, z) for z in (Z_ABB, Z_NADWA, Z_IBRAHIM, Z_OTT))
        if self.phase == 'main' and zone:
            return self._rej('mosque')
        if self.phase == 'temp' and (not zone or early):
            return self._rej('temp_out')
        # lereng: 3x3 sampel tanah
        a = np.array([-0.5, 0.0, 0.5])
        A, B = np.meshgrid(a * sx, a * sy)
        c, s = math.cos(rot), math.sin(rot)
        gx = cx + A * c - B * s; gy = cy + A * s + B * c
        g = ground(gx, gy)
        drop = float(g.max() - g.min())
        if drop > math.tan(math.radians(SLOPE_MAX)) * max(sx, sy) * 0.75 + 0.5 or float(self.F.at(self.F.slope, cx, cy)) > SLOPE_MAX + 2:
            return self._rej('slope')
        # hunian
        loc = self.R.local(cx, cy, rot, 0.5 * math.hypot(sx, sy) + 2.0)
        if loc is None:
            return self._rej('edge')
        (j0, j1, i0, i1), U, V = loc
        sub = self.R.own[j0:j1, i0:i1]
        inner = (np.abs(U) <= sx / 2 - 0.15) & (np.abs(V) <= sy / 2 - 0.15)
        if np.any(sub[inner] != -1):
            return self._rej('overlap')
        outer = (np.abs(U) <= sx / 2 + 1.5) & (np.abs(V) <= sy / 2 + 1.5)
        ids = np.unique(sub[outer]); ids = ids[ids >= 0]
        if len(ids) and any(self.lots[i]['group'] != group for i in ids):
            return self._rej('lane')
        k = len(self.lots)
        sub[(np.abs(U) <= sx / 2) & (np.abs(V) <= sy / 2) & (sub == -1)] = k
        self.lots.append(dict(i=k, x=cx, y=cy, sx=sx, sy=sy, rot=rot, group=group, front=front, early=early,
                              temp=self.phase == 'temp', r=r, gmin=float(g.min()), gmean=float(g.mean()), gmax=float(g.max()), corners=corners))
        return True

    # --- deret menghadap jalan
    def frontage(self, P, w, group0, depth=(11.0, 17.0), width=(8.0, 14.0), sides=(1, -1)):
        rng = self.rng
        for side in sides:
            g = group0 + (0 if side > 0 else 1)
            for i in range(len(P) - 1):
                ax, ay = P[i]; bx, by = P[i + 1]
                L = math.hypot(bx - ax, by - ay)
                if L < 4:
                    continue
                ux, uy = (bx - ax) / L, (by - ay) / L
                nx, ny = -uy * side, ux * side
                rot = math.atan2(uy, ux)
                s = rng.uniform(0, 4)
                while s < L:
                    wl = rng.uniform(*width); dp = rng.uniform(*depth)
                    if rng.random() < 0.12:              # mulut gang
                        s += rng.uniform(3.0, 4.5); continue
                    m = s + wl / 2
                    while True:
                        off = w / 2 + 0.3 + dp / 2
                        cx = ax + ux * m + nx * off; cy = ay + uy * m + ny * off
                        res = self.try_lot(cx, cy, wl - 0.3, dp, rot, g, front=True)
                        if res != 'mosque' or dp < 11.0:
                            break
                        dp -= 3.5
                    s += wl

    # --- kampung: grid blok miring per sel Voronoi
    def quarters(self, spacing=90.0, group0=1000):
        rng = self.rng; F = self.F
        n = int(2 * R_MAX / spacing) + 3
        seeds = {}
        for a in range(n):
            for b in range(n):
                x = -R_MAX - spacing + (a + rng.uniform(0.15, 0.85)) * spacing
                y = -R_MAX - spacing + (b + rng.uniform(0.15, 0.85)) * spacing
                seeds[(a, b)] = (x, y)
        def owner(x, y):
            a = int((x + R_MAX + spacing) // spacing); b = int((y + R_MAX + spacing) // spacing)
            best, bk = 1e18, None
            for da in (-1, 0, 1):
                for db in (-1, 0, 1):
                    k = (a + da, b + db)
                    if k in seeds:
                        sx_, sy_ = seeds[k]; d = (sx_ - x) ** 2 + (sy_ - y) ** 2
                        if d < best:
                            best, bk = d, k
            return bk
        order = sorted(seeds, key=lambda k: math.hypot(*seeds[k]))
        for qi, key in enumerate(order):
            qx, qy = seeds[key]
            if math.hypot(qx, qy) > (R_MAX + 60 if self.phase == 'main' else 330):
                continue
            th = float(F.at(self.theta, qx, qy)) + math.radians(rng.uniform(-6, 6))
            c, s = math.cos(th), math.sin(th)
            ext = spacing * 1.1
            def cuts(lo, hi, blk, lane):
                out, p = [], lo + rng.uniform(-blk[1], 0)
                while p < hi:
                    b = rng.uniform(*blk); out.append((p, p + b)); p += b + rng.uniform(*lane)
                return out
            us = cuts(-ext, ext, (26.0, 46.0), (3.0, 5.5))
            vs = cuts(-ext, ext, (20.0, 34.0), (3.0, 5.0))
            gid = group0 + qi
            for u0, u1 in us:
                for v0, v1 in vs:
                    for (a0, a1, b0, b1) in self._split(u0, u1, v0, v1):
                        mu, mv = (a0 + a1) / 2, (b0 + b1) / 2
                        cx = qx + mu * c - mv * s; cy = qy + mu * s + mv * c
                        if owner(cx, cy) != key:
                            continue
                        if rng.random() < 0.06:          # halaman kosong
                            continue
                        self.try_lot(cx, cy, a1 - a0 - 0.3, b1 - b0 - 0.3, th, gid)

    def _split(self, u0, u1, v0, v1):
        rng = self.rng
        W, D = u1 - u0, v1 - v0
        big = max(W, D)
        if big <= 12.0 or (big <= 20.0 and rng.random() < 0.45):
            return [(u0, u1, v0, v1)]
        f = rng.uniform(0.36, 0.64)
        if W >= D:
            m = u0 + W * f
            if min(m - u0, u1 - m) < 7.0:
                return [(u0, u1, v0, v1)] if big <= 22 else self._split(u0, u0 + W / 2, v0, v1) + self._split(u0 + W / 2, u1, v0, v1)
            return self._split(u0, m, v0, v1) + self._split(m, u1, v0, v1)
        m = v0 + D * f
        if min(m - v0, v1 - m) < 7.0:
            return [(u0, u1, v0, v1)] if big <= 22 else self._split(u0, u1, v0, v0 + D / 2) + self._split(u0, u1, v0 + D / 2, v1)
        return self._split(u0, u1, v0, m) + self._split(u0, u1, m, v1)

    def run(self):
        # Mas'a dulu (lurus, menghadap jalan), lalu jalan utama, lalu kampung
        for gi, (name, w, P) in enumerate(self.streets):
            if name == 'masa':
                self.frontage(P, w, 10 + 2 * gi, depth=(12.0, 18.0), width=(8.0, 13.0))
        for gi, (name, w, P) in enumerate(self.streets):
            if name != 'masa':
                self.frontage(P, w, 10 + 2 * gi)
        self.quarters()
        self.phase = 'temp'
        self.quarters(group0=5000)
        return self.lots


# ----------------------------------------------------------------------------------------------- waktu dan tinggi

def _q(t, q, down=True):
    return (math.floor(t / q + 1e-6) if down else round(t / q)) * q

def _storeys_tall(rng, r, front):
    if r < 200: n = rng.choice((4, 5, 5, 6, 6))
    elif r < 450: n = rng.choice((3, 4, 4, 5, 5))
    elif r < 800: n = rng.choice((3, 3, 4, 4, 5))
    else: n = rng.choice((2, 3, 3, 3, 4))
    if front and rng.random() < 0.4:
        n += 1
    return min(n, 6)

def _h_tall(n):
    return STOREY0 + STOREY * (n - 1) + PARAPET

def _h_low(n):
    return 3.6 + 3.2 * (n - 1) + 0.5

def schedule(lots, rng, cap_t):
    """Isi waktu dan jumlah lantai: low = (t_in, t_out) atau None, tall = (t_in, t_out) atau None."""
    for L in lots:
        x, y, r = L['x'], L['y'], L['r']
        corners = L['corners']
        if L['early']:
            t_in = T_EARLY_END + rng.uniform(0.0, 1.0)
        else:
            t_in = citytime.trad_in(x, y)
        if t_in >= 900:
            L['low'] = L['tall'] = None; continue
        # dibongkar saat bagian kapling mana pun dibutuhkan (jitter citytime berubah per meter)
        c_, s_ = math.cos(L['rot']), math.sin(L['rot'])
        t_out = min(citytime.trad_out(x + a * c_ - b * s_, y + a * s_ + b * c_)
                    for a in np.linspace(-0.5, 0.5, 5) * L['sx'] for b in np.linspace(-0.5, 0.5, 5) * L['sy'])
        out = ('drop', DUR_OUT, None)
        # rumah yang tertelan perluasan masjid (hanya yang sudah ada sebelum perluasan)
        u, v = plan.to_local(x, y)
        t_m = None
        if not L['early']:
            if _hits_mrect(corners, Z_ABB):
                t_m = plan.ABBASID['t_mansur'] - 0.6 if (u < -20 or v > 30) else plan.ABBASID['t_mahdi'] - 0.6
            elif _hits_mrect(corners, Z_NADWA):
                t_m = plan.DAR_NADWA['t'] - 0.8
            elif _hits_mrect(corners, Z_IBRAHIM):
                t_m = plan.BAB_IBRAHIM['t'] - 0.8
            elif _hits_mrect(corners, Z_OTT):
                t_m = plan.OTTOMAN['t0'] - 0.8
        if t_m is not None:
            t_out = min(t_out, t_m)
        # bukit lama: turun bersama bukitnya
        for cname in caps_at([p[0] for p in corners] + [x], [p[1] for p in corners] + [y]):
            ct, cd = cap_t[cname]
            if t_out >= ct:
                t_out, out = ct, ('drop', cd, CAP_DROP_H)
        if t_out != t_out or t_out <= t_in + 0.5:
            L['low'] = L['tall'] = None; continue
        if out[2] is None:
            t_out = _q(t_out, Q_OUT)
        t_in_q = -1.0 if t_in < 0 else _q(t_in, Q_IN, down=False)
        # pergantian generasi dtk 34-41,5: diturunkan dari ember t_out (jitter citytime sudah acak per tempat),
        # sehingga satu ember generasi tinggi = satu (t_sw, t_out) -> jumlah objek kecil
        kb = int(round(t_out / Q_OUT)) * 7 + (3 if out[2] else 0)
        t_sw = T_SWAP0 + 1.5 * (kb % 6)
        # generasi rendah ada? (desa abad ke-7 lebih jarang, makin jarang ke tepi)
        p_low = 0.85 - 0.4 * min(max((r - 110) / 240, 0), 1) if t_in < 0 else 0.85
        if L['temp']:
            p_low = 0.9
        roll = rng.random() < p_low
        L['out'] = out
        L['t_sw'] = t_sw
        L['n_low'] = 2 if rng.random() < (0.3 if t_in < 0 else 0.6) else 1
        L['n_tall'] = _storeys_tall(rng, r, L['front'])
        L['mat_low'] = rng.choices(('stone_dark', 'mud', 'plaster'), (0.55, 0.35, 0.10) if t_in < 15 else (0.45, 0.2, 0.35))[0]
        L['mat_tall'] = 'plaster' if rng.random() < 0.6 else 'stone_dark'
        L['roof'] = rng.random() < 0.3
        L['low'] = L['tall'] = None
        direct = t_in_q >= t_sw - 2.5             # kota luar yang baru tumbuh setelah +-dtk 32: langsung tinggi
        if t_out <= t_sw + 1.5:                   # dibongkar sebelum/sekitar pergantian
            if roll and t_out > t_in_q + 1.5:
                L['low'] = (t_in_q, t_out, out)
        elif direct:
            L['tall'] = (_q(t_in, Q_DIRECT, down=False), t_out, out)
        else:
            if roll:
                L['low'] = (t_in_q, T_LOW_HIDE, ('pop', 0.0, None))
            L['tall'] = (t_sw, t_out, out)
        L['base'] = L['gmin'] - 0.6

def roof_z(L, gen):
    """Puncak dinding (dengan parapet): dari tanah rata-rata, tapi selalu >= 3 m di atas sisi tertinggi lereng."""
    h = _h_low(L['n_low']) if gen == 'low' else _h_tall(L['n_tall'])
    return max(L['gmean'] + h, L['gmax'] + 3.0)

def tops(L):
    """(puncak generasi rendah, puncak generasi tinggi) dunia, termasuk kamar atap."""
    lo = roof_z(L, 'low') if L.get('low') else None
    hi = roof_z(L, 'tall') + (2.0 if L['roof'] else 0.0) if L.get('tall') else None
    return lo, hi


# ----------------------------------------------------------------------------------------------- kamera

def _cam_samples(step=0.1):
    ts = np.arange(0.0, 80.0 + 1e-6, step)
    P = np.array([camera.at(float(t))[0] for t in ts])
    return ts, P

def _end(span):
    t_in, t_out, out = span
    return t_out + (out[1] if out[0] != 'pop' else 0.0)

def clear_camera(lots, R, stats, clearance=5.0, k_target=(0.0, 0.0, 8.0), t_occ=(0.0, 62.0)):
    """Rumah tidak boleh menyentuh kamera (jarak < clearance) atau menutup Ka'bah: turunkan lantai, kalau
    tidak cukup buang generasi itu."""
    ts, P = _cam_samples(0.1)
    for L in lots:
        for gen in ('low', 'tall'):
            sp = L.get(gen)
            if not sp:
                continue
            m = (ts >= sp[0] - 0.2) & (ts <= _end(sp) + 0.2)
            if not np.any(m):
                continue
            C = P[m]
            c, s = math.cos(L['rot']), math.sin(L['rot'])
            dx, dy = C[:, 0] - L['x'], C[:, 1] - L['y']
            lu, lv = np.abs(dx * c + dy * s) - L['sx'] / 2, np.abs(-dx * s + dy * c) - L['sy'] / 2
            dh = np.hypot(np.maximum(lu, 0), np.maximum(lv, 0))
            near = dh < clearance + 3.0
            if not np.any(near):
                continue
            zcap = float(C[near, 2].min()) - clearance
            _limit(L, gen, zcap, stats, 'cam')
    # tutupan Ka'bah: garis kamera -> sasaran, titik tiap 2 m, dicari di grid hunian
    K = np.array(k_target)
    sel = (ts >= t_occ[0]) & (ts <= t_occ[1])
    tsel = ts[sel][::2]; Psel = P[sel][::2]
    pts, tt = [], []
    for t, p in zip(tsel, Psel):
        d = K - p; L_ = np.linalg.norm(d)
        n = int(L_ / 2.0)
        f = (np.arange(1, n) / n)[:, None]
        q = p + f * d
        pts.append(q); tt.append(np.full(len(q), t))
    Q = np.concatenate(pts); T = np.concatenate(tt)
    i = ((Q[:, 0] + R.half) / R.res).astype(int); j = ((R.half - Q[:, 1]) / R.res).astype(int)
    ok = (i >= 0) & (i < R.n) & (j >= 0) & (j < R.n)
    own = np.full(len(Q), -1); own[ok] = R.own[j[ok], i[ok]]
    hit = own >= 0
    own, Z, T = own[hit], Q[hit, 2], T[hit]
    n = len(lots)
    for gen in ('low', 'tall'):
        t0 = np.full(n, 1e9); t1 = np.full(n, -1e9)
        for L in lots:
            sp = L.get(gen)
            if sp:
                t0[L['i']] = sp[0] - 0.2; t1[L['i']] = _end(sp) + 0.2
        v = (T >= t0[own]) & (T <= t1[own])
        zl = np.full(n, 1e9)
        np.minimum.at(zl, own[v], Z[v] - 1.0)
        for k in np.nonzero(zl < 1e8)[0]:
            _limit(lots[k], gen, float(zl[k]), stats, 'occ')

def _limit(L, gen, zcap, stats, why):
    lo, hi = tops(L)
    top = lo if gen == 'low' else hi
    if top is None or top <= zcap:
        return
    if gen == 'tall' and L['roof']:
        L['roof'] = False
        lo, hi = tops(L)
        if hi <= zcap:
            stats[why + '_roof'] = stats.get(why + '_roof', 0) + 1; return
    key = 'n_' + gen
    while L[key] > 1 and roof_z(L, gen) > zcap:
        L[key] -= 1
    if roof_z(L, gen) > zcap:
        L[gen] = None
        if gen == 'tall' and L.get('low') and L['low'][1] == T_LOW_HIDE:
            # tanpa generasi tinggi: rumah rendah dibongkar saat pergantian, kapling jadi lapang
            L['low'] = (L['low'][0], L['t_sw'], ('drop', DUR_OUT, None))
        stats[why + '_drop'] = stats.get(why + '_drop', 0) + 1
    else:
        stats[why + '_lower'] = stats.get(why + '_lower', 0) + 1


# ----------------------------------------------------------------------------------------------- kotak

MATS = ('stone_dark', 'plaster', 'mud', 'wood')
_FACES5 = np.array([[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
_FACES6 = np.vstack([_FACES5, [[0, 3, 2, 1]]])
_UNIT = np.array([[-.5, -.5, 0], [.5, -.5, 0], [.5, .5, 0], [-.5, .5, 0], [-.5, -.5, 1], [.5, -.5, 1], [.5, .5, 1], [-.5, .5, 1]])

def house_boxes(L, gen, R, rng):
    """Daftar kotak (cx, cy, z0, sx, sy, sz, rot, mat, bawah?) untuk satu generasi satu kapling."""
    out = []
    base = L['base']
    if gen == 'low':
        top = roof_z(L, 'low')
        out.append((L['x'], L['y'], base, L['sx'], L['sy'], top - base, L['rot'], MATS.index(L['mat_low']), 0))
        return out
    top = roof_z(L, 'tall')
    m = MATS.index(L['mat_tall'])
    sx, sy = L['sx'] + 0.2, L['sy'] + 0.2          # 0,1 m lebih lebar tiap sisi: menelan generasi rendah
    out.append((L['x'], L['y'], base, sx, sy, top - base, L['rot'], m, 0))
    c, s = math.cos(L['rot']), math.sin(L['rot'])
    if L['roof']:
        fx, fy = rng.uniform(0.25, 0.42) * sx, rng.uniform(0.25, 0.42) * sy
        ox, oy = rng.choice((-1, 1)) * (sx - fx) / 2 * 0.8, rng.choice((-1, 1)) * (sy - fy) / 2 * 0.8
        out.append((L['x'] + ox * c - oy * s, L['y'] + ox * s + oy * c, top - PARAPET - 0.1, fx, fy, 3.1, L['rot'], m, 0))
    # rawashin di muka yang menghadap ruang terbuka
    if L['r'] < RAW_R and L['n_tall'] >= 3:
        sides = []
        for ax, half_a, half_b, sgn in ((0, sx / 2, sy / 2, 1), (0, sx / 2, sy / 2, -1), (1, sy / 2, sx / 2, 1), (1, sy / 2, sx / 2, -1)):
            f = np.array([-0.35, -0.12, 0.12, 0.35]) * 2 * half_b
            if ax == 0:
                lx, ly = np.full(4, sgn * (half_a + 2.5)), f
            else:
                lx, ly = f, np.full(4, sgn * (half_a + 2.5))
            wx, wy = L['x'] + lx * c - ly * s, L['y'] + lx * s + ly * c
            if np.all(R.free(wx, wy)):
                sides.append((ax, half_a, half_b, sgn))
        rng.shuffle(sides)
        for ax, half_a, half_b, sgn in sides[:2]:
            Lside = 2 * half_b
            ncol = rng.randint(1, max(1, min(3, int(Lside / 5.5))))
            pos = np.linspace(-1, 1, ncol + 2)[1:-1] * (half_b - 2.0) if ncol > 1 else [rng.uniform(-0.3, 0.3) * (half_b - 2.0)]
            # tanah di muka itu
            mx, my = (sgn * half_a, 0.0) if ax == 0 else (0.0, sgn * half_a)
            zf = float(ground(L['x'] + mx * c - my * s, L['y'] + mx * s + my * c))
            z0 = max(zf, base) + STOREY0 + 0.3
            nst = int((top - PARAPET - z0 - 3.1) / STOREY) + 1
            if nst < 1:
                continue
            bw = rng.uniform(2.4, 2.8)
            for p in pos:
                for k in range(nst):
                    if ax == 0:
                        lx, ly, bsx, bsy = sgn * (half_a + 0.25), p, 0.5, bw
                    else:
                        lx, ly, bsx, bsy = p, sgn * (half_a + 0.25), bw, 0.5
                    out.append((L['x'] + lx * c - ly * s, L['y'] + lx * s + ly * c, z0 + k * STOREY, bsx, bsy, 3.1,
                                L['rot'], MATS.index('wood'), 1))
    return out

def boxes_mesh(name, B, collection):
    """Satu objek dari banyak kotak. Asal objek di tengah XY, z = dasar terendah."""
    import bpy
    from lib.mats import M
    B = np.array(B, float)
    cx0, cy0, z00 = float(B[:, 0].mean()), float(B[:, 1].mean()), float(B[:, 2].min())
    n = len(B)
    V = _UNIT[None, :, :] * B[:, None, 3:6]
    c, s = np.cos(B[:, 6])[:, None], np.sin(B[:, 6])[:, None]
    X = V[:, :, 0] * c - V[:, :, 1] * s + (B[:, 0:1] - cx0)
    Y = V[:, :, 0] * s + V[:, :, 1] * c + (B[:, 1:2] - cy0)
    Z = V[:, :, 2] + (B[:, 2:3] - z00)
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32)
    six = B[:, 8] > 0.5
    f5 = (_FACES5[None] + 8 * np.arange(n)[~six][:, None, None]).reshape(-1, 4)
    f6 = (_FACES6[None] + 8 * np.arange(n)[six][:, None, None]).reshape(-1, 4)
    faces = np.vstack([f5, f6]).astype(np.int32)
    mi = np.concatenate([np.repeat(B[~six, 7], 5), np.repeat(B[six, 7], 6)]).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(faces.size); me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces)); me.polygons.foreach_set('loop_start', (np.arange(len(faces)) * 4).astype(np.int32))
    me.polygons.foreach_set('material_index', mi)
    me.polygons.foreach_set('use_smooth', np.zeros(len(faces), bool))     # kotak: bayangan rata
    me.update(calc_edges=True)
    for m in MATS:
        me.materials.append(M(m))
    ob = bpy.data.objects.new(name, me)
    ob.location = (cx0, cy0, z00)
    collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------------------------------------- build

def plan_city(cap_t=None, verbose=True):
    """Tata letak + jadwal tanpa bpy (bisa diuji di luar Blender). Mengembalikan (lots, layout, stats)."""
    t0 = time.time()
    rng = random.Random(SEED)
    terrain.grid()
    cap_t = cap_t or dict(CAP_DEFAULT)
    lay = Layout(rng)
    lots = lay.run()
    t1 = time.time()
    schedule(lots, random.Random(SEED + 1), cap_t)
    stats = {}
    clear_camera(lots, lay.R, stats)
    for L in lots:                          # generasi rendah tidak boleh menyembul dari generasi tinggi
        if L.get('low') and L.get('tall') and L['low'][1] == T_LOW_HIDE:
            while L['n_low'] > 1 and roof_z(L, 'low') > roof_z(L, 'tall') - 0.3:
                L['n_low'] -= 1
            if roof_z(L, 'low') > roof_z(L, 'tall') - 0.3:
                L['low'] = (L['low'][0], L['tall'][0] + 0.5, ('pop', 0.0, None))
    if verbose:
        print(f'[hijaz] medan {lay.t_field:.1f} dtk, kapling {len(lots)} ({t1 - t0:.1f} dtk), tolak {lay.rejects}, kamera {stats}', flush=True)
    return lots, lay, stats

def build(scene):
    import bpy
    from lib import era, geo
    t0 = time.time()
    coll = geo.coll(NAME)
    cap_t = dict(CAP_DEFAULT)
    for k in cap_t:                         # waktu bukit lama dari objek medan bila ada
        ob = bpy.data.objects.get('bukit_' + k)
        if ob is not None and 0 < ob.get('t_out', 999) < 900:
            cap_t[k] = (float(ob['t_out']), cap_t[k][1])
    lots, lay, stats = plan_city(cap_t)
    rng = random.Random(SEED + 2)
    buckets = {}
    n_house = {'low': 0, 'tall': 0}; n_raw = 0
    for L in lots:
        for gen in ('low', 'tall'):
            sp = L.get(gen)
            if not sp:
                continue
            t_in, t_out, out = sp
            key = (gen, t_in, t_out, out)
            bx = house_boxes(L, gen, lay.R, rng)
            n_raw += sum(1 for b in bx if b[8])
            buckets.setdefault(key, []).extend(bx)
            n_house[gen] += 1
    for (gen, t_in, t_out, out), B in sorted(buckets.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        name = f'hijaz_{gen}_{t_in:05.2f}_{t_out:05.2f}'
        ob = boxes_mesh(name, B, coll)
        Bn = np.array(B)
        mode_out, dur_out, h_out = out
        if h_out is None:
            h_out = float(max(Bn[:, 5])) + 1.0
        else:                               # turun bersama bukit lama, tapi pasti terkubur di bawah medan kini
            need = float(np.max(Bn[:, 2] + Bn[:, 5] - terrain.height(Bn[:, 0], Bn[:, 1]))) / 1.05 + 1.0
            h_out = max(h_out, need)
        era.span(ob, t_in=t_in if t_in > 0 else None, t_out=t_out, mode_in='pop', mode_out=mode_out,
                 dur_out=max(dur_out, 0.01), height=h_out)
        if t_in > 0:                        # naik dari bawah tanah (gabungan lintas medan: geser, bukan skala)
            z0 = ob.location.z
            hr = float(max(Bn[:, 5])) + 0.5
            era._key(ob, 'location', 2, t_in, z0 - hr)
            era._key(ob, 'location', 2, t_in + DUR_IN, z0)
        ob['gen'] = gen
    print(f'[hijaz] rumah rendah {n_house["low"]}, tinggi {n_house["tall"]}, rawashin {n_raw}, '
          f'objek {len(buckets)}, {time.time() - t0:.1f} dtk', flush=True)
