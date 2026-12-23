"""Permukiman dan pagar awal (dtk 0-27): rumah abad ke-7 di sekeliling pelataran terbuka, gelombang pembongkaran
Umar -> Utsman -> Ibnu Zubair -> al-Walid -> Abbasiyah, dinding rendah Umar dengan lampu, serambi kayu Utsman dan
Ibnu Zubair, tiang marmer al-Walid (BRIEF bagian 2, 4, 5, 6).

Denah dari lib/plan.py: pelataran COURT_630 (lingkar berlekuk, tanpa dinding), elips UMAR/UTSMAN/ZUBAIR/WALID
(dinding sedikit tidak rata), tapak Abbasiyah-Utsmani OUTER (revisi 20 Des 2026, memanjang timur-barat) dan dua
halaman tambahan. Rumah mengisi cincin dari tepi pelataran sampai r = 110 m (tidak pernah di jalan Mas'a); di luar
itu milik modul hijaz. Rumah yang hilang pada saat yang sama digabung menjadi satu objek. Setelah dtk 26,5 koleksi
ini tanpa rumah (modul arcades membangun masjid Abbasiyah, hijaz mengambil alih kota dtk 26-27).

Pembongkaran untuk masjid Abbasiyah (geometri tepi masjid dari greybox.hijaz: mosque_rects, gate_alleys,
minaret_rects): rumah yang memotong tapak al-Mansur (barat ATAU utara Ka'bah) atau lorong gateway/tapak menara di
bagian itu habis tepat pada plan.ABBASID['t_mansur'] (mulai tenggelam 20,8-21,4, dari dalam ke luar); bagian
al-Mahdi (tenggara) habis pada t_mahdi; Ziyadah pada t-nya (25,4-26,0), Bab Ibrahim 25,9-26,5. Rumah lain tetap
sampai 25,9-26,5, saat hijaz menumbuhkan rumah di dalam 110 m.

Angka bertanda C (perkiraan beralasan, BRIEF 5-6): rumah 4,5-17 m (trapesium mengikuti arah radial), tinggi lantai
3-3,9 m, lorong 2-3,4 m (lorong kamera 4,6 m), serambi dalam 3,5-3,6 m dan tinggi bersih 3,4-3,9 m, dinding Umar
1,65 +- 0,12 m (B/C), dinding Utsman dan sesudahnya setinggi atap serambi (+-4,3 m, C), 6 gerbang di lorong utama (C).
Jalur kamera (lib/camera) dibaca: lorong kamera dtk 1,4-6 dan rumah di bawah jalur kamera diturunkan/dibuang.
Rumah tepi yang hilang di gelombang Umar diberi properti physika='runtuh_debu' untuk modul physika_fx.
"""
import math, random
import numpy as np
import bpy
from lib import era, geo, plan, terrain, camera
from lib.mats import M
from greybox.hijaz import mosque_rects, gate_alleys, minaret_rects, sat_hits, KAABA_UV, MASA_X0, ZONE_M

NAME = 'early'
SEED = 630
R_MAX = 110.0                 # rumah di luar ini milik modul hijaz
CELL = 0.5                    # grid okupansi untuk penataan rumah (m)
SEAM = 0.3                    # celah minimum antarrumah (m)
INSET = 0.06                  # rumah diperkecil sedikit supaya dinding tidak berimpit
BURY = 0.15                   # dasar rumah dan dinding sedikit di bawah medan
STOREY1 = (3.0, 3.9)          # C, BRIEF 6: 3-4 m per lantai
STOREY2 = (2.8, 3.5)
P_TWO = 0.42                  # peluang rumah dua lantai
MATS = (('mud', 0.45), ('stone_dark', 0.30), ('plaster', 0.25))

# Pagar (rx, ry dari plan.py). th = tebal dinding; serambi: dalam, tinggi bersih, tebal atap.
UMAR_WALL = dict(th=0.6, h=1.65, dh=0.12, lamp_step=8.0)      # BRIEF 4: 1,5-1,8 m, lampu di atas
PORTICO = {
    'utsman': dict(plan=plan.UTSMAN_646, depth=3.5, clear=3.4, roof=0.35, post=3.0, wall='stone_dark', roof_mat='mud', col='wood'),
    'zubair': dict(plan=plan.ZUBAIR_684, depth=3.6, clear=3.6, roof=0.35, post=3.0, wall='plaster', roof_mat='mud', col='wood'),
    'walid':  dict(plan=plan.WALID_709, depth=3.6, clear=3.9, roof=0.40, post=3.0, wall='plaster', roof_mat='wood', col='marble'),
}
ENC_ORDER = ('umar', 'utsman', 'zubair', 'walid')
ENC_PLAN = {'umar': plan.UMAR_638, 'utsman': plan.UTSMAN_646, 'zubair': plan.ZUBAIR_684, 'walid': plan.WALID_709}
HOUSE_MARGIN = 1.0            # rumah yang tersisa berdiri >= 1 m di luar garis dinding (+ setengah tebal)

# Jadwal (detik film). Rumah: (awal, akhir rentang mulai hilang, lama hilang)
T_HOUSE = {'umar': (8.0, 8.7, 0.9), 'utsman': (9.6, 10.0, 0.6), 'zubair': (12.0, 12.4, 0.6)}
T_UMAR_WALL = (8.5, 1.1, 10.0, 0.5)          # tumbuh 8,5-9,6; tenggelam 10,0-10,5 (diganti dinding Utsman)
T_UTSMAN = (10.2, 0.8, 12.3, 0.5)
T_ZUBAIR_IN = (12.5, 0.8)
N_SECT, TH_SECT0 = 8, math.radians(20.0)     # al-Walid berganti per sektor, mulai dari sisi kamera, berlawanan jarum jam
T_WALID0, T_WALID_STEP, D_WALID_IN = 20.0, 0.2, 0.7
T_WALID_OUT0, T_WALID_OUT_STEP, D_WALID_OUT = 24.0, 0.2, 0.6
T_MANSUR, T_MAHDI, D_ABB = plan.ABBASID['t_mansur'], plan.ABBASID['t_mahdi'], 0.6
# rumah di luar tapak masjid (r < 110 m): tenggelam 25,9-26,5, saat modul hijaz menumbuhkan rumah di dalam
# 110 m (hijaz: dtk 26-27). Tapak Ziyadah kosong sebelum dtk 26,0, tapak Bab Ibrahim sebelum dtk 26,6.
T_LAST, D_LAST = 25.9, 0.6
ABB_LEAD = (1.2, 0.6)         # rumah di tapak Abbasiyah mulai tenggelam t - 1,2 (dalam) .. t - 0,6 (luar)

ROT = math.radians(plan.ROT)
TAU = 2 * math.pi


# ---------------------------------------------------------------- geometri dasar

def _noise(rng, terms):
    comps = [(k, rng.uniform(0, TAU), a) for k, a in terms]
    def f(th):
        return sum(a * np.sin(k * th + p) for k, p, a in comps)
    return f

def _r_ell(rx, ry, th):
    return 1.0 / np.sqrt((np.cos(th) / rx) ** 2 + (np.sin(th) / ry) ** 2)

def _polar(r, th):
    """Titik dunia dari polar lokal (sudut th dalam sumbu masjid, pusat Ka'bah)."""
    return (r * math.cos(th + ROT), r * math.sin(th + ROT))

def _th(x, y):
    """Sudut lokal (sumbu masjid) dan radius titik dunia."""
    return np.arctan2(y, x) - ROT, np.hypot(x, y)

def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))

def _mesh(name, prisms, coll):
    """prisms: [(poli XY dunia, z0, z1, bahan)] -> satu objek, asal di (tengah, tengah, z terendah)."""
    xs = [p[0] for pr in prisms for p in pr[0]]; ys = [p[1] for pr in prisms for p in pr[0]]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    zmin = min(pr[1] for pr in prisms); zmax = max(pr[2] for pr in prisms)
    verts, faces, mids, mats = [], [], [], []
    for poly, z0, z1, mn in prisms:
        if _area(poly) < 0:
            poly = poly[::-1]
        if mn not in mats:
            mats.append(mn)
        mi = mats.index(mn); k = len(poly); b = len(verts)
        verts += [(x - cx, y - cy, z0 - zmin) for x, y in poly] + [(x - cx, y - cy, z1 - zmin) for x, y in poly]
        faces.append(tuple(b + i for i in reversed(range(k)))); faces.append(tuple(b + k + i for i in range(k)))
        faces += [(b + i, b + (i + 1) % k, b + k + (i + 1) % k, b + k + i) for i in range(k)]
        mids += [mi] * (k + 2)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces); me.update(calc_edges=True)
    for mn in mats:
        me.materials.append(M(mn))
    me.polygons.foreach_set('material_index', mids)
    ob = bpy.data.objects.new(name, me); ob.location = (cx, cy, zmin)
    coll.objects.link(ob)
    return ob, zmax - zmin

def _sq(c, t, s):
    """Persegi s x s berpusat c, sisi sejajar arah t (vektor satuan)."""
    n = (-t[1], t[0]); h = s / 2
    return [(c[0] - t[0] * h - n[0] * h, c[1] - t[1] * h - n[1] * h), (c[0] + t[0] * h - n[0] * h, c[1] + t[1] * h - n[1] * h),
            (c[0] + t[0] * h + n[0] * h, c[1] + t[1] * h + n[1] * h), (c[0] - t[0] * h + n[0] * h, c[1] - t[1] * h + n[1] * h)]

def _oct(c, r, k=8):
    return [(c[0] + r * math.cos(TAU * i / k + 0.39), c[1] + r * math.sin(TAU * i / k + 0.39)) for i in range(k)]


class Layout:
    """Batas pelataran dan pagar: elips plan.py dikali derau halus (sama untuk semua pagar, supaya sejajar)."""

    def __init__(self, rng):
        self.court_n = _noise(rng, [(2, 0.025), (3, 0.035), (5, 0.025), (7, 0.018), (11, 0.012)])
        self.wall_n = _noise(rng, [(3, 0.006), (5, 0.005), (8, 0.004), (13, 0.0025)])
        self.wall_h = _noise(rng, [(4, 0.6), (9, 0.4)])
        c = plan.COURT_630; self.court_rx, self.court_ry = c['rx'], c['ry']

    def r_court(self, th):
        return _r_ell(self.court_rx, self.court_ry, th) * (1 + self.court_n(th))

    def r_wall(self, key, th):
        p = ENC_PLAN[key]; return _r_ell(p['rx'], p['ry'], th) * (1 + self.wall_n(th))

    def court_poly(self, n=180):
        return [_polar(float(self.r_court(TAU * i / n)), TAU * i / n) for i in range(n)]


# ---------------------------------------------------------------- lorong

def _alleys(rng, L):
    """Lorong radial dari tepi pelataran ke luar (utama), cabang mulai r 45-70, dan dua lorong melingkar putus-putus.
    Hasil: [(titik dunia [...], lebar)]; juga sudut gerbang (lorong utama yang menembus dinding)."""
    out, gates = [], []
    # lorong kamera: dtk 1,6-6 kamera terbang rendah dari pelataran ke timur laut di atas lorong ini (BRIEF 10, dtk 4,5)
    pts = [camera.at(t)[0][:2] for t in np.arange(1.4, 6.01, 0.4)]
    th_end, r_end = _th(*pts[-1])
    for r in np.arange(r_end + 6, R_MAX + 6, 6):
        pts.append(_polar(r, th_end + 0.03 * math.sin(r / 9)))
    out.append((pts, 4.6)); th_cam = float(_th(*pts[3])[0])
    n_main = 12
    mains = []
    for k in range(1, n_main):
        th = th_cam + TAU * k / n_main + math.radians(rng.uniform(-6, 6))
        r0 = float(L.r_court(th)) - 1.5; drift = 0.0; pts = []; rs = []
        for r in np.arange(r0, R_MAX + 6, 5.0):
            pts.append(_polar(r, th + drift)); rs.append((r, th + drift))
            drift = max(-0.08, min(0.08, drift + rng.gauss(0, 0.015)))
        w = rng.uniform(2.2, 3.4)
        out.append((pts, w)); mains.append(rs)
    for k in range(n_main):
        th = th_cam + TAU * (k + 0.5) / n_main + math.radians(rng.uniform(-5, 5))
        r0 = rng.uniform(45, 72); drift = 0.0; pts = []
        for r in np.arange(r0, R_MAX + 6, 5.0):
            pts.append(_polar(r, th + drift)); drift = max(-0.07, min(0.07, drift + rng.gauss(0, 0.018)))
        out.append((pts, rng.uniform(2.0, 2.8)))
    for base in (64.0, 90.0):                              # lorong melingkar, bukan cincin utuh
        p1, p2 = rng.uniform(0, TAU), rng.uniform(0, TAU)
        th = rng.uniform(0, TAU); end = th + TAU
        while th < end:
            span = rng.uniform(0.5, 1.1); gap = rng.uniform(0.4, 0.9)
            arc = np.arange(th, min(th + span, end), 2.5 / base)
            pts = [_polar(base + 3 * math.sin(3 * a + p1) + 2 * math.sin(5 * a + p2), a) for a in arc]
            if len(pts) > 1:
                out.append((pts, rng.uniform(2.3, 3.0)))
            th += span + gap
    gates = mains[::2]                                      # 6 gerbang: lorong utama berselang
    return out, gates


# ---------------------------------------------------------------- penataan rumah

class Grid:
    """Grid okupansi 0,5 m: pelataran, lorong, di luar 110 m, dan rumah yang sudah ditaruh (+ celah)."""
    def __init__(self):
        self.h = R_MAX + 3
        self.n = int(round(2 * self.h / CELL))
        self.c = -self.h + CELL * (np.arange(self.n) + 0.5)
        X, Y = np.meshgrid(self.c, self.c)
        self.occ = np.zeros((self.n, self.n), bool)
        self.X, self.Y = X, Y

    def idx(self, v):
        return int(math.floor((v + self.h) / CELL))

    def free_pt(self, x, y):
        i, j = self.idx(x), self.idx(y)
        return 0 <= i < self.n and 0 <= j < self.n and not self.occ[j, i]

    def _poly_cells(self, poly, g):
        """Sel di dalam poligon cembung CCW yang diperbesar g m."""
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        i0 = max(0, self.idx(min(xs) - g)); i1 = min(self.n, self.idx(max(xs) + g) + 2)
        j0 = max(0, self.idx(min(ys) - g)); j1 = min(self.n, self.idx(max(ys) + g) + 2)
        if i0 >= i1 or j0 >= j1:
            return None, None
        GX, GY = self.X[j0:j1, i0:i1], self.Y[j0:j1, i0:i1]
        m = np.ones(GX.shape, bool)
        for k in range(len(poly)):
            a, b = poly[k], poly[(k + 1) % len(poly)]
            ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1e-9
            m &= ((GY - a[1]) * ex - (GX - a[0]) * ey) / L >= -g
        return (slice(j0, j1), slice(i0, i1)), m

    def fits(self, poly):
        sl, m = self._poly_cells(poly, 0.0)
        return sl is not None and not self.occ[sl][m].any()

    def mark(self, poly, g):
        sl, m = self._poly_cells(poly, g)
        if sl is not None:
            self.occ[sl] |= m

    def mark_seg(self, a, b, w):
        r = w / 2
        i0 = max(0, self.idx(min(a[0], b[0]) - r)); i1 = min(self.n, self.idx(max(a[0], b[0]) + r) + 2)
        j0 = max(0, self.idx(min(a[1], b[1]) - r)); j1 = min(self.n, self.idx(max(a[1], b[1]) + r) + 2)
        if i0 >= i1 or j0 >= j1:
            return
        GX, GY = self.X[j0:j1, i0:i1], self.Y[j0:j1, i0:i1]
        dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy + 1e-9
        t = np.clip(((GX - a[0]) * dx + (GY - a[1]) * dy) / L2, 0, 1)
        d2 = (GX - a[0] - t * dx) ** 2 + (GY - a[1] - t * dy) ** 2
        self.occ[j0:j1, i0:i1] |= d2 < r * r


def _ccw(poly):
    return poly if _area(poly) > 0 else poly[::-1]

def _inset(poly, q):
    """Poligon cembung diperkecil q m ke dalam (garis tepi digeser, sudut dipotongkan)."""
    s = 1 if _area(poly) > 0 else -1
    n = len(poly); lines = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1e-9
        lines.append(((a[0] - ey / L * s * q, a[1] + ex / L * s * q), (ex, ey)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append(p2); continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out

def _inside(poly, x, y, g=0.0):
    """Titik di dalam poligon cembung CCW yang diperbesar g m."""
    for k in range(len(poly)):
        a, b = poly[k], poly[(k + 1) % len(poly)]
        ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1e-9
        if ((y - a[1]) * ex - (x - a[0]) * ey) / L < -g:
            return False
    return True


def _pack(rng, L, alleys):
    """Isi cincin pelataran -> r 110 m dengan rumah segi empat (trapesium mengikuti arah radial, muka menghadap
    pelataran), dari dalam ke luar, menyusuri sudut berlawanan jarum jam. Tidak masuk pelataran, lorong, r > 110 m."""
    G = Grid()
    TH, R = _th(G.X, G.Y)
    G.occ |= R < L.r_court(TH) + 0.3
    G.occ |= R > R_MAX - 0.3
    G.occ |= G.X > MASA_X0 - 0.6                          # jalan Mas'a (sudah ada sejak awal)
    for pts, w in alleys:
        for a, b in zip(pts[:-1], pts[1:]):
            G.mark_seg(a, b, w)
    houses = []
    d = 0.35
    while d < R_MAX - 15:
        th0 = rng.uniform(0, TAU); th = th0
        while th < th0 + TAU:
            r = float(L.r_court(th)) + d
            step = 0.5 / r
            if r < R_MAX - 3.5 and G.free_pt(*_polar(r, th)):
                h = _try_house(rng, L, G, th, d)
                if h:
                    houses.append(h)
            th += step
        d += 0.7
    return houses

def _try_house(rng, L, G, th, d_ring):
    r = float(L.r_court(th)) + d_ring
    inner = r < 60
    w = rng.uniform(7.0, 12.0) if inner else rng.uniform(10.0, 17.0)
    dep = rng.uniform(6.5, 10.0) if inner else rng.uniform(9.0, 15.0)
    dd2 = rng.uniform(-0.8, 0.8); j1, j2 = rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4)
    for fw, fd in ((1, 1), (0.8, 1), (1, 0.75), (0.64, 1), (0.8, 0.75), (0.64, 0.7), (0.5, 0.6), (0.4, 0.5)):
        ww, dd = w * fw, min(dep * fd, R_MAX - 0.4 - r - 0.8)   # di tepi 110 m rumah dibuat dangkal
        if ww < 4.5 or dd < 3.2 or (dd < 4.5 and r < R_MAX - 12) or ww * dd < 22:
            continue
        th2 = th + ww / r
        ra, rb = r, float(L.r_court(th2)) + d_ring
        A, B = _polar(ra, th), _polar(rb, th2)
        tm, rm = _th((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
        need = float(L.r_court(tm)) + d_ring - float(rm)     # muka lurus tidak boleh memotong lingkar pelataran
        if need > 0:
            ra += need; rb += need; A, B = _polar(ra, th), _polar(rb, th2)
        C = _polar(rb + max(3.0, min(dd + dd2 * fd, R_MAX - 0.4 - rb)), th2 + j2 / (rb + dd))
        D = _polar(ra + dd, th + j1 / (ra + dd))
        quad = [A, B, C, D]; poly = _ccw(quad)
        if not G.fits(poly):
            continue
        samp = quad + [((quad[i][0] + quad[(i + 1) % 4][0]) / 2, (quad[i][1] + quad[(i + 1) % 4][1]) / 2) for i in range(4)]
        if any(r_ < L.r_court(t_) + 0.05 or r_ > R_MAX for t_, r_ in (_th(x, y) for x, y in samp)):
            continue                                       # periksa tepat: pelataran dan batas 110 m
        if max(p[0] for p in quad) > MASA_X0 - 0.2:
            continue                                       # periksa tepat: jalan Mas'a
        G.mark(poly, SEAM)
        q = _inset(quad, INSET)
        return dict(poly=_ccw(q), quad=q, r=r)
    return None


# ---------------------------------------------------------------- jadwal rumah

def _samples(poly):
    s = list(poly)
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        s += [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u) for u in (0.25, 0.5, 0.75)]
    s.append((sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)))
    return np.array(s)

def _sector(th):
    return int(((th - TH_SECT0) % TAU) / (TAU / N_SECT))

def _zones():
    """[(persegi lokal, detik berdiri)]: tapak masjid per bagian (al-Mansur, al-Mahdi, Ziyadah, Bab Ibrahim), lorong
    pintu dan tapak menara (ikut bagian dindingnya, atau halaman tambahannya). Dari greybox.hijaz, supaya rumah
    early dan hijaz memakai tepi masjid yang sama."""
    Z = [(z, t) for _, z, t in mosque_rects()]
    Z += [(z, t0) for _, z, t0, t1 in gate_alleys()]
    Z += [(z, t) for _, z, t in minaret_rects()]
    return Z

def _schedule(rng, L, houses):
    """Tetapkan gelombang dan detik hilang tiap rumah: pagar pertama yang menyentuhnya, lalu tapak masjid
    Abbasiyah/halaman tambahan, lorong pintu dan menara (rumah habis tepat saat bagian itu berdiri)."""
    A = plan.ABBASID
    ZS = _zones()
    for h in houses:
        S = _samples(h['poly']); TH, R = _th(S[:, 0], S[:, 1])
        c = S[-1]; th_c = float(_th(c[0], c[1])[0])
        h['wave'] = None
        for key in ENC_ORDER:
            th_w = UMAR_WALL['th'] if key == 'umar' else 0.8
            if np.any(R < L.r_wall(key, TH) + th_w / 2 + HOUSE_MARGIN):
                h['wave'] = key; break
        if h['wave'] in T_HOUSE:
            t0, t1, dur = T_HOUSE[h['wave']]
            if h['wave'] == 'umar':          # yang menyentuh garis dinding runtuh lebih dulu
                cut = np.any(R > L.r_wall('umar', TH) - 0.5)
                t = t0 + (0.0 if cut else 0.25) + rng.uniform(0, t1 - t0 - 0.25)
            else:
                t = t0 + ((th_c - TH_SECT0) % TAU) / TAU * (t1 - t0)
            h['t_out'], h['dur'] = round(t, 1), dur
            h['mode'] = 'drop' if h['wave'] == 'umar' else 'sink'
            h['key'] = (h['wave'], h['t_out'])
            continue
        if h['wave'] == 'walid':
            s = _sector(th_c)
            h['t_out'], h['dur'], h['mode'] = round(T_WALID0 + T_WALID_STEP * s - 0.6, 2), 0.6, 'sink'
            h['key'] = ('walid', s); continue
        U = [plan.to_local(x, y) for x, y in h['poly']]
        hit = [t for z, t in ZS if sat_hits(U, z, ZONE_M)]
        if hit and min(hit) <= A['t_mahdi'] + 1e-6:          # bagian Abbasiyah: dari dalam ke luar, habis pada t0
            t0 = min(hit)
            uc, vc = plan.to_local(c[0], c[1])
            f = min(1.0, max(0.0, (math.hypot(uc - KAABA_UV[0], vc - KAABA_UV[1]) - 46) / 70))
            t = t0 - ABB_LEAD[0] + (ABB_LEAD[0] - ABB_LEAD[1]) * f + rng.uniform(-0.1, 0.1)
            t = min(t0 - ABB_LEAD[1], max(t0 - ABB_LEAD[0], round(t / 0.2) * 0.2))
            h['wave'] = 'mansur' if t0 < A['t_mahdi'] else 'mahdi'
            h['t_out'], h['dur'], h['mode'] = round(t, 1), D_ABB, 'sink'
        elif hit:                                           # halaman tambahan (atau lorong pintunya)
            t0 = min(hit)
            h['wave'] = 'nadwa' if abs(t0 - plan.ZIYADAH['t']) < 1e-6 else 'ibrahim'
            h['t_out'], h['dur'], h['mode'] = round(min(T_LAST, t0 - D_LAST), 2), D_LAST, 'sink'
        else:
            h['wave'], h['t_out'], h['dur'], h['mode'] = 'luar', T_LAST, D_LAST, 'sink'
        h['key'] = (h['wave'], h['t_out'])

def _massing(rng, houses):
    """Tinggi, bahan, ruang atas sebagian; dasar di medan."""
    names = [m for m, _ in MATS]; wts = [w for _, w in MATS]
    allc = np.array([p for h in houses for p in h['poly']])
    hz = terrain.height(allc[:, 0], allc[:, 1]).reshape(len(houses), 4)
    for h, z in zip(houses, hz):
        h['z0'] = float(z.min()) - BURY; ztop = float(z.max())
        h1 = rng.uniform(*STOREY1); mat = rng.choices(names, wts)[0]
        h['mat'] = mat; h['h1'] = ztop + h1; h['upper'] = None
        if rng.random() < P_TWO:
            h2 = rng.uniform(*STOREY2)
            if rng.random() < 0.6:
                h['upper'] = (_inset(h['poly'], 0.12), h['h1'] - 0.05, h['h1'] + h2)   # garis lantai tipis, tanpa sisi berimpit
            else:                                          # ruang atas di sebagian atap (sisi belakang atau samping)
                A, B, C, D = h['quad']
                Q = lambda u, v: ((1 - v) * ((1 - u) * A[0] + u * B[0]) + v * ((1 - u) * D[0] + u * C[0]),
                                  (1 - v) * ((1 - u) * A[1] + u * B[1]) + v * ((1 - u) * D[1] + u * C[1]))
                k = rng.random()
                if k < 0.5:
                    u0, u1, v0, v1 = 0, 1, rng.uniform(0.35, 0.55), 1
                elif k < 0.75:
                    u0, u1, v0, v1 = 0, rng.uniform(0.4, 0.6), 0, 1
                else:
                    u0, u1, v0, v1 = rng.uniform(0.4, 0.6), 1, 0, 1
                h['upper'] = (_inset([Q(u0, v0), Q(u1, v0), Q(u1, v1), Q(u0, v1)], 0.12), h['h1'] - 0.05, h['h1'] + h2)
            h['umat'] = mat if rng.random() < 0.7 else 'mud'
        h['top'] = h['upper'][2] if h['upper'] else h['h1']

def _camera_guard(houses):
    """Rumah di bawah jalur kamera (dtk 0-27) harus >= 1,5 m di bawah kamera: turunkan jadi satu lantai atau buang."""
    cams = [(t, camera.at(t)[0]) for t in np.arange(0.0, 27.5, 0.05)]
    keep = []
    for h in houses:
        end = h['t_out'] + h['dur']
        zc = min((c[2] for t, c in cams if t < end and _inside(h['poly'], c[0], c[1], 2.5)), default=999.0)
        if h['top'] < zc - 1.5:
            keep.append(h); continue
        if h['h1'] < zc - 1.5:
            h['upper'] = None; h['top'] = h['h1']; keep.append(h); continue
        if zc - 1.5 - h['z0'] > 2.6:
            h['h1'] = h['top'] = zc - 1.5; h['upper'] = None; keep.append(h)
    return keep


# ---------------------------------------------------------------- pagar dan serambi

def _wall_skip(L, key, gates, half=1.8):
    """Fungsi: True bila sudut th jatuh di gerbang (lorong utama memotong dinding)."""
    gth = []
    for rs in gates:
        rr = [a for a, _ in rs]; tt = [b for _, b in rs]
        R0 = float(np.mean([L.r_wall(key, t) for t in tt[:3]]))
        gth.append(float(np.interp(R0, rr, tt)))
    def skip(th):
        R0 = float(L.r_wall(key, th))
        return any(abs((th - g + math.pi) % TAU - math.pi) * R0 < half for g in gth)
    return skip

def _ring(L, key, r_in, r_out, z0, z1, mat, keep=lambda th: True, skip=None, n=144):
    """Segmen pita di sepanjang dinding `key`; r_in/r_out = selisih radius dari garis dinding; z1 boleh fungsi th."""
    out = []
    for i in range(n):
        a, b = TAU * i / n, TAU * (i + 1) / n; m = (a + b) / 2
        if not keep(m) or (skip and skip(m)):
            continue
        ra, rb = float(L.r_wall(key, a)), float(L.r_wall(key, b))
        poly = [_polar(ra + r_in, a), _polar(rb + r_in, b), _polar(rb + r_out, b), _polar(ra + r_out, a)]
        out.append((poly, z0, z1(m) if callable(z1) else z1, mat))
    return out

def _along(L, key, off, step, keep=lambda th: True, skip=None):
    """Titik berjarak sama (+-step m) di sepanjang garis dinding `key` digeser off m: [(titik, arah singgung, th)]."""
    ths = np.linspace(0, TAU, 1441)
    pts = np.array([_polar(float(L.r_wall(key, t)) + off, t) for t in ths])
    seg = np.hypot(*np.diff(pts, axis=0).T); cum = np.concatenate([[0], np.cumsum(seg)])
    n = max(4, int(round(cum[-1] / step))); out = []
    for k in range(n):
        s = cum[-1] * (k + 0.5) / n; i = min(int(np.searchsorted(cum, s)) - 1, len(seg) - 1); i = max(i, 0)
        u = (s - cum[i]) / max(seg[i], 1e-9); th = ths[i] + (ths[i + 1] - ths[i]) * u
        if not keep(th) or (skip and skip(th)):
            continue
        c = tuple(pts[i] + (pts[i + 1] - pts[i]) * u); t = (pts[i + 1] - pts[i]) / max(seg[i], 1e-9)
        out.append((c, (float(t[0]), float(t[1])), th))
    return out

def _umar(L, gates, coll):
    W = UMAR_WALL; skip = _wall_skip(L, 'umar', gates)
    top = lambda th: W['h'] + W['dh'] * float(L.wall_h(th))
    pr = _ring(L, 'umar', -W['th'] / 2, W['th'] / 2, -0.1, top, 'stone_dark', skip=skip)
    for c, t, th in _along(L, 'umar', 0.0, W['lamp_step'], skip=skip):
        z = top(th)
        pr.append((_sq(c, t, 0.09), z - 0.05, z + 0.55, 'wood'))       # tiang lampu kecil
        pr.append((_sq(c, t, 0.22), z + 0.55, z + 0.75, 'gold'))       # lampu minyak (abstrak)
    ob, H = _mesh('umar_dinding', pr, coll)
    t_in, d_in, t_out, d_out = T_UMAR_WALL
    era.span(ob, t_in, t_out, 'grow', 'sink', d_in, d_out, height=H)
    ob['wave'] = 'umar'
    return ob

def _portico_parts(L, key, gates, keep=lambda th: True):
    P = PORTICO[key]; skip = _wall_skip(L, key, gates); th_w = 0.8
    z_roof = P['clear']; z_top = P['clear'] + P['roof']
    pr = _ring(L, key, -th_w / 2, th_w / 2, -0.1, z_top + 0.3, P['wall'], keep=keep, skip=skip)
    pr += _ring(L, key, -P['depth'] - 0.25, -th_w / 2 + 0.15, z_roof, z_top, P['roof_mat'], keep=keep)
    for c, t, th in _along(L, key, -P['depth'] + 0.05, P['post'], keep=keep):
        if P['col'] == 'marble':
            pr.append((_oct(c, 0.24), -0.1, z_roof + 0.05, 'marble'))
            pr.append((_sq(c, t, 0.62), -0.1, 0.35, 'marble'))         # alas tiang
        else:
            pr.append((_sq(c, t, 0.26), -0.1, z_roof + 0.05, 'wood'))
    return pr

def _enclosures(L, gates, coll):
    objs = [_umar(L, gates, coll)]
    ob, H = _mesh('utsman_serambi', _portico_parts(L, 'utsman', gates), coll)
    t_in, d_in, t_out, d_out = T_UTSMAN
    era.span(ob, t_in, t_out, 'grow', 'sink', d_in, d_out, height=H); ob['wave'] = 'utsman'; objs.append(ob)
    for s in range(N_SECT):
        keep = lambda th, s=s: _sector(th) == s
        ts = T_WALID0 + T_WALID_STEP * s
        ob, H = _mesh(f'zubair_serambi_{s}', _portico_parts(L, 'zubair', gates, keep), coll)
        era.span(ob, T_ZUBAIR_IN[0], ts - 0.3, 'grow', 'sink', T_ZUBAIR_IN[1], 0.4, height=H); ob['wave'] = 'zubair'; objs.append(ob)
        ob, H = _mesh(f'walid_serambi_{s}', _portico_parts(L, 'walid', gates, keep), coll)
        era.span(ob, ts, T_WALID_OUT0 + T_WALID_OUT_STEP * s, 'grow', 'sink', D_WALID_IN, D_WALID_OUT, height=H)
        ob['wave'] = 'walid'; objs.append(ob)
    return objs


# ---------------------------------------------------------------- build

def build(scene):
    rng = random.Random(SEED)
    coll = geo.coll(NAME)
    L = Layout(rng)
    alleys, gates = _alleys(rng, L)
    houses = _pack(rng, L, alleys)
    _schedule(rng, L, houses)
    _massing(rng, houses)
    houses = _camera_guard(houses)
    groups = {}
    for h in houses:
        groups.setdefault(h['key'], []).append(h)
    n_obj = 0
    for key, hs in sorted(groups.items(), key=lambda kv: (kv[1][0]['t_out'], str(kv[0]))):
        pr = []
        for h in hs:
            pr.append((h['poly'], h['z0'], h['h1'], h['mat']))
            if h['upper']:
                pr.append((h['upper'][0], h['upper'][1], h['upper'][2], h['umat']))
        nm = f'rumah_{hs[0]["wave"]}_{hs[0]["t_out"]:05.2f}' + (f'_s{key[1]}' if hs[0]['wave'] == 'walid' else '')
        ob, H = _mesh(nm, pr, coll)
        era.span(ob, None, hs[0]['t_out'], mode_out=hs[0]['mode'], dur_out=hs[0]['dur'], height=H + 0.2)
        ob['wave'] = hs[0]['wave']; ob['n_rumah'] = len(hs)
        if hs[0]['wave'] == 'umar':
            ob['physika'] = 'runtuh_debu'
        n_obj += 1
    _enclosures(L, gates, coll)
    cp = L.court_poly()
    waves = {}
    for h in houses:
        waves[h['wave']] = waves.get(h['wave'], 0) + 1
    print(f'[early] rumah {len(houses)} dalam {n_obj} objek; pelataran 630 {abs(_area(cp)):.0f} m2; gelombang {waves}', flush=True)
