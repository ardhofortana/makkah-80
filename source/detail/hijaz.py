"""Traditional Hijazi town, final quality (stage 5, 0-66 s): houses beyond ±110 m from the Ka'bah from the 7th century, the whole
town after 26 s, up to the dense town of ±1880 (Sadiq Bey's photos). Full replacement for greybox/hijaz.py.

Layout, footprints, heights, schedule, and rawashin positions are IMPORTED from greybox.hijaz (plan_city, house_boxes with the same
random order, roof_z) and lib.citytime, not copied. Only the shapes and materials are new:

  - period: houses standing before 15 s are of stone and mud only; lime plaster only on houses that grow after that.
    Tall generation: warm grey local stone, part of it in worn cream plaster, horizontal timber framing. Colour runs continuously
    from house to house through mesh face attributes (detail/hijaz_parts.py, 'hijaz_dinding'); no flat black or white;
  - house body: one or two blocks (a terrace one storey lower on some houses, as in the 1880 photo; the highest point
    stays greybox roof_z), walls with real openings for windows and doors, parapets plain, brick-latticed, or crenellated;
  - roof: patched mud or lime floor, low screens, stair heads, roof rooms (grey-box boxes), small domes,
    shades, drying laundry, mats, daybeds, water jars, wood;
  - stacked rawashin, windows, doors, shops, awnings, sacks, carts: prototype instances via Geometry Nodes.

Level of detail by the closest camera distance while the house stands AND is inside the frame (distance normalised to a
35 mm lens; pixels per metre at 4K = 3733 / distance):
    0  < D_PENUH   recessed openings with window prototypes, see-through parapet lattice, mouldings, full roof clutter
    1  < D_SEDANG  shallow openings in the mesh, simple rawashin, lattice through the material, large roof clutter only
    2  visible, farther away: body and parapet, windows through the material
    3  never enters the frame: box (only for shadows and bounced light)

Generation change: tall houses rise through the low ones at 33.5-41.5 s as in the grey-box; the low one is hidden
as soon as the tall one has finished rising (the grey-box waits until 43 s; here the terrace floors and window recesses are lower or
deeper than the grey-box boxes, so the low house must not remain inside them).
"""
import math, random, time
from array import array
import numpy as np
import bpy
from lib import era, geo, terrain, camera, plan
from greybox import hijaz as GB
from detail import hijaz_parts as HP

NAME = 'hijaz'
SEED = GB.SEED
D_PENUH, D_SEDANG = {'tall': 300.0, 'low': 230.0}, {'tall': 620.0, 'low': 480.0}
D_GANG = 280.0                # alley clutter (sacks, carts, awnings) only this close
Z_MASJID = 12.2               # below this, faces abutting the mosque are covered by its walls, domes, and parapet
TH = 0.32                     # parapet thickness
S = GB.STOREY
SISI = (((1, 0), (0, 1)), ((-1, 0), (0, -1)), ((0, 1), (-1, 0)), ((0, -1), (1, 0)))       # (normal, s direction) of each face
PHI = (0.0, math.pi, 0.5 * math.pi, -0.5 * math.pi)
DINDING, ATAP, KAYU, GELAP = range(4)
BAHAN = ('hijaz_dinding', 'hijaz_atap', 'hijaz_kayu', 'hijaz_gelap')
NQ = 21                       # numbers per face: p0 a b (9) uv0 duv (4) material house moulding (3) edge (4) spare (1)


# ------------------------------------------------------------------------------------------------- camera distance

def jarak_tampak(lots, gen, dt=0.25):
    """Closest camera distance (35 mm equivalent) while the house stands and is in the frame; inf = never visible."""
    ada = [L for L in lots if L.get(gen)]
    out = np.full(len(lots), np.inf)
    if not ada:
        return out
    ix = np.array([L['i'] for L in ada]); n = len(ada)
    t0 = np.array([L[gen][0] for L in ada]) - 0.05; t1 = np.array([GB._end(L[gen]) for L in ada]) + 0.05
    P = np.empty((n, 10, 3))
    for k, L in enumerate(ada):
        for j, (x, y) in enumerate(list(L['corners']) + [(L['x'], L['y'])]):
            P[k, 2 * j] = (x, y, L['gmean']); P[k, 2 * j + 1] = (x, y, GB.roof_z(L, gen))
    best = np.full(n, np.inf)
    for t in np.arange(0.0, era.DURATION + 1e-6, dt):
        m = (t0 <= t) & (t1 >= t)
        if not m.any():
            continue
        pos, aim, lens = camera.at(float(t)); pos = np.array(pos); f = np.array(aim) - pos; f /= np.linalg.norm(f)
        r = np.cross(f, (0, 0, 1.0)); r /= np.linalg.norm(r); up = np.cross(r, f); k = lens / 18.0
        D = P[m] - pos; zc = D @ f; w = np.maximum(zc, 1e-3)
        ok = (zc > 1.0) & (np.abs(D @ r / w * k) < 1.08) & (np.abs(D @ up / w * k) < 0.66)
        d = np.where(ok, np.linalg.norm(D, axis=-1) * 35.0 / lens, np.inf).min(1)
        best[m] = np.minimum(best[m], d)
    out[ix] = best
    return out


# ------------------------------------------------------------------------------------------------- town containers

class Ember:
    """All houses with the same lifetime: mesh faces and instance points."""

    def __init__(self):
        self.q, self.pts, self.kotak = array('d'), [], []         # kotak (box): (x, y, base, top) per house


class Kota:
    def __init__(self, lots, lay):
        self.lots, self.R = lots, lay.R
        self.purwa = HP.Purwa(); self.ember = {}; self.rumah = []        # rumah (house): attribute rows
        self.lorong = [z for _, z, t0, t1 in GB.ALLEYS if t1 > 900]
        self.n = {}

    def puncak(self, i, gen):
        L = self.lots[i]
        if gen == 'low':
            return GB.roof_z(L, 'low') if L.get('low') else -1e9
        return GB.roof_z(L, 'tall') if L.get('tall') else -1e9

    def hadang(self, x, y, gen):
        """Height of the obstruction at world points (array): neighbouring house top, mosque edge, or -1e9 if open."""
        R = self.R
        i = np.clip(((x + R.half) / R.res).astype(int), 0, R.n - 1); j = np.clip(((R.half - y) / R.res).astype(int), 0, R.n - 1)
        own = R.own[j, i]; z = np.array([self.puncak(k, gen) if k >= 0 else -1e9 for k in own])
        if x.size and np.hypot(x, y).min() < GB.NEAR_R:
            z = np.where(GB._in_rects(x, y, GB.CLOSED, 0.4), np.maximum(z, Z_MASJID), z)
        return z


def _lin(c):
    return [x ** 2.2 for x in c]


# ------------------------------------------------------------------------------------------------- one house

class Rumah:
    def __init__(self, K, E, L, gen, lod, d):
        self.K, self.E, self.L, self.gen, self.lod, self.d = K, E, L, gen, lod, d
        self.rng = random.Random(SEED * 100003 + L['i'] * 2 + (gen == 'tall'))
        self.c, self.s = math.cos(L['rot']), math.sin(L['rot']); self.hid = len(K.rumah)
        self.zt = GB.roof_z(L, gen); self.base = L['base']; self.puncak = self.zt; self.zr = self.zt - 1.0
        g = 0.1 if gen == 'tall' else 0.0                       # greybox: the tall generation is 0.1 m wider on each side
        self.hx, self.hy = L['sx'] / 2 + g, L['sy'] / 2 + g

    # --- basics
    def dunia(self, x, y):
        return self.L['x'] + x * self.c - y * self.s, self.L['y'] + x * self.s + y * self.c

    def quad(self, p, a, b, uv, duv, m=DINDING, lis=0.0, tepi=(0.0, 0.0, 0.0, 0.0)):
        self.E.q.extend((*p, *a, *b, *uv, *duv, m, self.hid, lis, *tepi, 0.0))

    def inst(self, nama, x, y, z, rz=0.0, scl=(1.0, 1.0, 1.0), var=None):
        X, Y = self.dunia(x, y); v = 0.001 + 0.998 * (self.rng.random() if var is None else var)
        self.E.pts.append((X, Y, z, self.L['rot'] + rz, *scl, self.K.purwa.get(nama), v))
        self.K.n[nama] = self.K.n.get(nama, 0) + 1

    @staticmethod
    def rentang(rect, k):
        """(plane distance along the normal, s0, s1) of face k of rectangle (x0, x1, y0, y1)."""
        x0, x1, y0, y1 = rect
        return ((x1, y0, y1), (-x0, -y1, -y0), (y1, -x1, -x0), (-y0, x0, x1))[k]

    @staticmethod
    def titik(k, d, s, z=None):
        (nx, ny), (tx, ty) = SISI[k]
        return (nx * d + tx * s, ny * d + ty * s) if z is None else (nx * d + tx * s, ny * d + ty * s, z)

    def dinding(self, k, d, s0, s1, z0, z1, lubang=(), m=DINDING, lis=0.0, v0=None, dalam=False):
        """Vertical wall of face k at distance d, minus holes [(s0, s1, z0, z1)]. dalam = the face points inwards."""
        if s1 - s0 < 1e-3 or z1 - z0 < 1e-3:
            return
        (nx, ny), (tx, ty) = SISI[k]; vr = self.zr if v0 is None else v0; uo = 37.0 * k
        def keping(a, b, c, e):
            if b - a < 1e-3 or e - c < 1e-3: return
            if dalam:
                self.quad(self.titik(k, d, b, c), (-tx * (b - a), -ty * (b - a), 0.0), (0.0, 0.0, e - c), (uo + b, c - vr), (a - b, e - c), m, lis)
            else:
                self.quad(self.titik(k, d, a, c), (tx * (b - a), ty * (b - a), 0.0), (0.0, 0.0, e - c), (uo + a, c - vr), (b - a, e - c), m, lis)
        H = [h for h in lubang if h[1] > s0 and h[0] < s1 and h[3] > z0 and h[2] < z1]
        X = sorted({s0, s1, *(min(max(q, s0), s1) for h in H for q in h[:2])})
        for a, b in zip(X[:-1], X[1:]):
            mid = (a + b) / 2; z = z0
            for h in sorted((h for h in H if h[0] < mid < h[1]), key=lambda h: h[2]):
                keping(a, b, z, min(h[2], z1)); z = max(z, h[3])
            keping(a, b, z, z1)

    def ceruk(self, k, d, h, dp, belakang=None, lis=0.0):
        """The four inner sides of a hole dp deep, and a back plane if given a material."""
        (nx, ny), (tx, ty) = SISI[k]; s0, s1, z0, z1 = h[:4]; w, t = s1 - s0, z1 - z0; vr = self.zr; n = (-nx * dp, -ny * dp, 0.0)
        self.quad(self.titik(k, d, s0, z0), n, (0, 0, t), (s0, z0 - vr), (dp, t), DINDING, lis)
        self.quad(self.titik(k, d, s1, z1), n, (0, 0, -t), (s1, z1 - vr), (dp, -t), DINDING, lis)
        self.quad(self.titik(k, d, s0, z1), n, (tx * w, ty * w, 0), (s0, z1 - vr), (0.1, 0.1), DINDING, lis)
        self.quad(self.titik(k, d, s1, z0), n, (-tx * w, -ty * w, 0), (s1, z0 - vr), (0.1, 0.1), DINDING, lis)
        if belakang is not None:
            self.quad(self.titik(k, d - dp, s0, z0), (tx * w, ty * w, 0), (0, 0, t), (s0, z0 - vr), (w, t), belakang)

    def balok(self, x0, x1, y0, y1, z0, z1, m=DINDING, lis=0.0, bawah=False):
        r = (x0, x1, y0, y1)
        for k in range(4):
            d, a, b = self.rentang(r, k); self.dinding(k, d, a, b, z0, z1, m=m, lis=lis)
        self.quad((x0, y0, z1), (x1 - x0, 0, 0), (0, y1 - y0, 0), (x0, y0), (x1 - x0, y1 - y0), m, lis)
        if bawah:
            self.quad((x0, y1, z0), (x1 - x0, 0, 0), (0, y0 - y1, 0), (x0, y0), (x1 - x0, y1 - y0), m, lis)

    def lantai(self, x0, x1, y0, y1, z, pinggir=0.75):
        """Roof floor; tepi (edge) = 1 at the foot of the parapet."""
        if self.lod >= 2 or min(x1 - x0, y1 - y0) < 2 * pinggir + 0.3:
            t = 0.0 if self.lod >= 2 else 0.6
            self.quad((x0, y0, z), (x1 - x0, 0, 0), (0, y1 - y0, 0), (x0, y0), (x1 - x0, y1 - y0), ATAP, 0.0, (t,) * 4); return
        X = (x0, x0 + pinggir, x1 - pinggir, x1); Y = (y0, y0 + pinggir, y1 - pinggir, y1); g = lambda i, j: 0.0 if 0 < i < 3 and 0 < j < 3 else 1.0
        for i in range(3):
            for j in range(3):
                self.quad((X[i], Y[j], z), (X[i + 1] - X[i], 0, 0), (0, Y[j + 1] - Y[j], 0), (X[i], Y[j]), (X[i + 1] - X[i], Y[j + 1] - Y[j]), ATAP, 0.0,
                          (g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1)))

    # --- parapet and floor of one block
    def teras(self, rect, zf, zt, gaya, luar):
        """Floor, parapet on the `luar` (outer) faces (their outer face too, zf..zt), and lattice infill. Returns the inner floor rectangle."""
        x0, x1, y0, y1 = rect; L0 = self.lod == 0; th = TH if self.gen == 'tall' else 0.26
        xi0, xi1 = x0 + (th if 1 in luar else 0), x1 - (th if 0 in luar else 0); yi0, yi1 = y0 + (th if 3 in luar else 0), y1 - (th if 2 in luar else 0)
        dlm = (xi0, xi1, yi0, yi1); self.lantai(*dlm, zf)
        lis = {'kisi': 1.0, 'gerigi': 0.8}.get(gaya, 0.0); H = zt - zf
        zp = zt - (0.30 if gaya == 'gerigi' and L0 else 0.0)
        for k in luar:
            d, s0, s1 = self.rentang(rect, k); di, a, b = self.rentang(dlm, k); lub = []
            if gaya == 'kisi' and L0 and b - a > 1.2 and H > 0.85:
                n = max(1, round((b - a) / 1.62)); w = (b - a) / n
                for i in range(n):
                    c = a + w * (i + 0.5); hw = w / 2 - 0.16; h = (c - hw, c + hw, zf + 0.34, zt - 0.17); lub.append(h)
                    self.ceruk(k, d, h, th, lis=1.0); x, y = self.titik(k, d - th / 2, c)
                    self.inst(f'panel{self.corak}', x, y, h[2], PHI[k] - math.pi / 2, (2 * hw / HP.PW, 1.0, (h[3] - h[2]) / HP.PH), var=self.vb)
            self.dinding(k, d, s0, s1, zf, zp, lub, lis=lis, v0=zf); self.dinding(k, di, a, b, zf, zp, lub, lis=lis * 0.8, v0=zf, dalam=True)
            if gaya == 'gerigi' and L0:
                n = max(2, round((s1 - s0) / 0.62)); w = (s1 - s0) / n
                for i in range(n):
                    p = self.titik(k, d, s0 + w * (i + 0.22)); q = self.titik(k, d - 0.18, s0 + w * (i + 0.78))
                    self.balok(min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1]), zp, zt, lis=0.8)
        # parapet top; LOD 0 with a slightly protruding lip
        o = 0.045 if L0 and gaya != 'gerigi' and self.gen == 'tall' else 0.0; zc = zp - 0.09
        for k in luar:
            if k < 2: r = ((xi1 if k == 0 else x0 - o), (x1 + o if k == 0 else xi0), y0 - o * (3 in luar), y1 + o * (2 in luar))
            else: r = (xi0, xi1, (yi1 if k == 2 else y0 - o), (y1 + o if k == 2 else yi0))
            if o:
                self.balok(*r, zc, zp + 0.02, lis=max(lis, 0.55), bawah=True)
            else:
                self.quad((r[0], r[2], zp), (r[1] - r[0], 0, 0), (0, r[3] - r[2], 0), (r[0], r[2]), (r[1] - r[0], r[3] - r[2]), DINDING, lis)
        if L0 and gaya in ('kisi', 'gerigi') and self.pasak:
            for x, y, ka, kb in ((x0, y0, 1, 3), (x1, y0, 0, 3), (x1, y1, 0, 2), (x0, y1, 1, 2)):
                if ka in luar and kb in luar:
                    self.inst('pasak', x + (0.17 if x == x0 else -0.17), y + (0.17 if y == y0 else -0.17), zp, 0.0, (0.9, 0.9, 0.9), var=self.vb)
        return dlm

    # --- openings
    def pasang(self, k, d, B):
        """Openings B = [(s0, s1, z0, z1, kind)] become recesses and instances; returns the holes."""
        for h in B:
            s0, s1, z0, z1, j = h; c = (s0 + s1) / 2; x, y = self.titik(k, d, c); w, t = s1 - s0, z1 - z0
            if self.lod == 0:
                self.ceruk(k, d, h, 0.32 if not j.startswith('pintu2') else 0.05, lis=0.0)
                nw, nh = {'jen': (HP.JW, HP.JH), 'jke': (0.5, 0.6)}.get(j[:3], {'pintu0': (1.0, 2.1), 'pintu1': (1.7, 2.9), 'pintu2': (2.3, 2.5), 'pintu3': (0.9, 1.9)}.get(j, (1, 1)))
                self.inst(j, x, y, z0, PHI[k] - math.pi / 2, (w / nw, 1.0, t / nh), var=self.vk)
            else:
                tutup = j[-1] in '024' and j.startswith('jen'); self.ceruk(k, d, h, 0.12 if tutup else 0.26, KAYU if tutup else GELAP)
        return B

    def muka(self, k, d, s0, s1, zf, zb, raw, gaya, tetangga):
        """Window plan for one block face: one row per storey from the roof down, columns by style."""
        rng, B = self.rng, []; W = s1 - s0
        if W < 2.2:
            return B
        terbuka = tetangga(np.linspace(s0 + 0.4, s1 - 0.4, 5)) < -1e8; buka = float(terbuka.mean())
        g = gaya if buka > 0.5 else 'buntu'; nl = max(1, int((zf - zb - 2.2) / S + 0.35))
        for j in range(1, nl + 1):
            z = zf - S * j
            if z < zb + 2.3:
                break
            atas = j <= self.rapat
            if g == 'rapat' and atas: p, w, h, q, sl, jn = 1.25, 0.74, 1.85, 0.97, 0.75, self.jenis
            elif g in ('rapat', 'deret'): p, w, h, q, sl, jn = self.jarak, 0.88, 1.6, 0.90, 0.95, self.jenis
            elif g == 'acak': p, w, h, q, sl, jn = 2.3, 0.8, 1.35, 0.72, 1.05, None
            else: p, w, h, q, sl, jn = 3.1, 0.55, 0.65, 0.42, 1.6, None
            n = max(1, int((W - 0.9) / p)); p = (W - 0.5) / n; ph = rng.uniform(-0.15, 0.15) if g == 'acak' else 0.0
            for i in range(n):
                c = s0 + 0.25 + p * (i + 0.5) + ph
                if rng.random() > q:
                    continue
                ww, hh, ss, jj = w, h, sl, jn
                if g in ('acak', 'buntu'):
                    c += rng.uniform(-0.45, 0.45); ss += rng.uniform(-0.25, 0.35)
                    if g == 'buntu' or rng.random() < 0.42: ww, hh, ss, jj = 0.52, rng.uniform(0.5, 0.75), ss + 0.35, rng.choice(('jkecil0', 'jkecil1'))
                    else: ww *= rng.uniform(0.9, 1.15); hh *= rng.uniform(0.85, 1.2); jj = rng.choice(self.jcampur)
                elif self.lod == 0 and rng.random() < 0.40: jj = rng.choice(self.jcampur)
                a = (c - ww / 2, c + ww / 2, z + ss, min(z + ss + hh, zf - 0.25), jj)
                if a[0] < s0 + 0.25 or a[1] > s1 - 0.25 or a[3] - a[2] < 0.4:
                    continue
                if any(a[0] < r[1] and a[1] > r[0] and a[2] < r[3] and a[3] > r[2] for r in raw) or any(a[0] < b[1] + 0.2 and a[1] > b[0] - 0.2 and a[2] < b[3] + 0.2 and a[3] > b[2] - 0.2 for b in B):
                    continue
                if tetangga(np.array([c]))[0] > a[2] - 0.5:
                    continue
                B.append(a)
        return B

    def pintu_jalan(self, k, d, s0, s1, B, tetangga, depan):
        """A door or shop on the ground floor of an open face, set by the ground height in front of it."""
        rng = self.rng; W = s1 - s0
        if W < 2.6:
            return
        if depan and self.gen == 'tall': n = max(1, int(W / 3.3)); js = [('pintu2', 2.3, 2.5) if rng.random() < 0.72 else ('pintu1', 1.7, 2.9) for _ in range(n)]
        else: n = 1; js = [('pintu1', 1.7, 2.9) if self.gen == 'tall' and rng.random() < 0.45 else ('pintu0', 1.0, 2.1)]
        p = W / n
        for i, (j, w, h) in enumerate(js):
            c = s0 + p * (i + 0.5) + (rng.uniform(-0.3, 0.3) * max(0.0, W - w - 1.2) if n == 1 else 0.0)
            if c - w / 2 < s0 + 0.35 or c + w / 2 > s1 - 0.35 or tetangga(np.array([c]))[0] > -1e8:
                continue
            x, y = self.dunia(*self.titik(k, d + 0.5, c)); z = float(GB.ground(x, y)) + (0.06 if j == 'pintu2' else 0.18)
            a = (c - w / 2, c + w / 2, max(z, self.base + 0.2), max(z, self.base + 0.2) + h, j)
            B[:] = [b for b in B if not (a[0] - 0.5 < b[1] and a[1] + 0.5 > b[0] and a[2] < b[3] + 0.4 and a[3] + 0.6 > b[2])]
            if a[3] < self.zr - 0.4:
                B.append(a)

    # --- roof
    def kamar(self, rect, zf, zp, menghadap, kubah=False):
        """Roof room: walls with a door and windows, a low-lipped or domed roof."""
        x0, x1, y0, y1 = rect; bibir = 0.22 if not kubah else 0.10
        for k in range(4):
            d, s0, s1 = self.rentang(rect, k); B = []; c = (s0 + s1) / 2; W = s1 - s0
            if self.lod < 2 and zp - zf > 2.2:
                if k == menghadap and W > 1.6: B.append((c - 0.45, c + 0.45, zf + 0.05, zf + 1.92, 'pintu3'))
                elif W > 2.0 and self.rng.random() < 0.75:
                    B.append((c - 0.36, c + 0.36, zf + 0.85, min(zf + 2.0, zp - bibir - 0.25), self.rng.choice(self.jcampur)))
            self.dinding(k, d, s0, s1, zf, zp, self.pasang(k, d, B), lis=self.lk, v0=zf)
        self.lantai(x0 + 0.2, x1 - 0.2, y0 + 0.2, y1 - 0.2, zp - bibir, 0.3)
        for a in ((x0, x1, y0, y0 + 0.2), (x0, x1, y1 - 0.2, y1), (x0, x0 + 0.2, y0 + 0.2, y1 - 0.2), (x1 - 0.2, x1, y0 + 0.2, y1 - 0.2)):
            self.quad((a[0], a[2], zp), (a[1] - a[0], 0, 0), (0, a[3] - a[2], 0), (a[0], a[2]), (a[1] - a[0], a[3] - a[2]), DINDING, self.lk)
        if self.lod < 2:
            i = (x0 + 0.2, x1 - 0.2, y0 + 0.2, y1 - 0.2)
            for k in range(4):
                d, s0, s1 = self.rentang(i, k); self.dinding(k, d, s0, s1, zp - bibir, zp, dalam=True)
        if kubah and self.lod < 2:
            r = min(x1 - x0, y1 - y0) / 2 - 0.12; self.inst(f'kubah{self.rng.randrange(2)}', (x0 + x1) / 2, (y0 + y1) / 2, zp - bibir, 0.0, (r, r, r), var=self.vb)
        self.puncak = max(self.puncak, zp + (min(x1 - x0, y1 - y0) / 2 * 1.35 if kubah else 0.0))

    def isi_atap(self, dlm, zf, zt, terpakai, banyak):
        """Scatter roof clutter over the floor rectangle; terpakai = rectangles already occupied (room, stair head)."""
        rng = self.rng; x0, x1, y0, y1 = dlm; W, D = x1 - x0, y1 - y0
        naik = self.zt + 0.95                                  # must not be far above the grey-box top (silhouette, the Ka'bah is not blocked)
        def taruh(nama, a, b, tinggi=0.0, skala=(1.0, 1.0), coba=9, tepi=False):
            s = rng.uniform(*skala)
            if tinggi and zf + tinggi * s > naik: s = (naik - zf) / tinggi
            if s < 0.62: return False
            for _ in range(coba):
                rz = rng.choice((0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi)); q = int(round(rz / (0.5 * math.pi))) % 2
                ha, hb = ((a, b) if q == 0 else (b, a)); ha *= s; hb *= s
                if 2 * ha > W - 0.1 or 2 * hb > D - 0.1: continue
                x, y = rng.uniform(x0 + ha, x1 - ha), rng.uniform(y0 + hb, y1 - hb)
                if tepi:
                    if q == 0: y = rng.choice((y0 + hb + 0.05, y1 - hb - 0.05))
                    else: x = rng.choice((x0 + ha + 0.05, x1 - ha - 0.05))
                r = (x - ha, x + ha, y - hb, y + hb)
                if any(r[0] < u[1] and r[1] > u[0] and r[2] < u[3] and r[3] > u[2] for u in terpakai): continue
                terpakai.append(r); self.inst(nama, x, y, zf + 0.005, rz + rng.uniform(-0.06, 0.06), (s, s, s)); return True
            return False
        A = W * D
        besar = [('naungan', 1.35, 1.05, 2.0), ('naungan_b', 1.95, 1.45, 2.0), ('naungan_kain', 1.75, 1.35, 1.95), ('jemuran', 1.8, 0.35, 1.6)]
        if self.gen == 'tall': besar += [('naungan_kain', 1.75, 1.35, 1.95), ('jemuran', 1.8, 0.35, 1.6), ('jemuran', 1.8, 0.35, 1.6)]
        for _ in range(1 if A < 90 else 2):
            if rng.random() < (0.62 if self.gen == 'tall' else 0.34) * banyak: nm, a, b, h = rng.choice(besar); taruh(nm, a, b, h, (0.85, 1.05))
        if self.lod == 0:
            kecil = [('tikar0', 0.58, 0.98, 0, False), ('tikar1', 0.58, 0.98, 0, False), ('deret_gentong', 1.3, 0.6, 0.9, True), ('gentong', 0.4, 0.4, 1.1, True),
                     ('kayu_bakar', 0.8, 0.6, 0.6, True), ('dipan', 1.0, 0.48, 0.5, False), ('dipan', 1.0, 0.48, 0.5, False), ('tumpuk_kayu', 1.7, 0.4, 0.4, True),
                     ('peti', 1.1, 0.5, 0.9, True), ('keranjang', 0.3, 0.3, 0.4, False)]
            if self.gen == 'low': kecil += [('kurma_jemur', 0.6, 1.0, 0, False), ('tannur', 0.6, 0.6, 0.75, True), ('tumpuk_bata', 0.55, 0.45, 0.5, True), ('tikar0', 0.58, 0.98, 0, False)]
            for _ in range(min(9, int(A / 14.0 * banyak + rng.random() * 2))):
                nm, a, b, h, tp = rng.choice(kecil); taruh(nm, a, b, h, (0.85, 1.12), tepi=tp)
        elif rng.random() < (0.5 if self.gen == 'tall' else 0.22) * banyak:
            taruh('naungan', 1.35, 1.05, 2.0, (0.9, 1.2))

    def sekat(self, dlm, zf, zt, terpakai):
        """Low screen dividing a terrace (family sleeping areas), often latticed."""
        rng = self.rng; x0, x1, y0, y1 = dlm; W, D = x1 - x0, y1 - y0
        if max(W, D) < 6.0:
            return
        kx = W >= D; a, b = (x0, x1) if kx else (y0, y1); c0, c1 = (y0, y1) if kx else (x0, x1)
        for _ in range(8):
            m = rng.uniform(a + 0.32 * (b - a), b - 0.32 * (b - a)); e = c0 + (c1 - c0) * rng.uniform(0.62, 0.80); q = 0.11
            r = (m - q, m + q, c0, e) if kx else (c0, e, m - q, m + q)
            if not any(r[0] < u[1] and r[1] > u[0] and r[2] < u[3] and r[3] > u[2] for u in terpakai):
                break
        else:
            return
        h = min(zt - zf - 0.05, rng.uniform(1.1, 1.75)); k0, k1 = (0, 1) if kx else (2, 3); lub = []; L_ = e - c0
        if self.lod == 0 and rng.random() < 0.6 and h > 0.95:
            n = max(1, round(L_ / 1.5)); w = L_ / n
            for i in range(n):
                c = c0 + w * (i + 0.5); hw = w / 2 - 0.13; lub.append((c - hw, c + hw, zf + 0.30, zf + h - 0.14))
                x, y = (m, c) if kx else (c, m); self.inst(f'panel{self.corak}', x, y, zf + 0.30, PHI[k0] - math.pi / 2, (2 * hw / HP.PW, 1.0, (h - 0.44) / HP.PH), var=self.vb)
        for k in range(4):
            d, s0, s1 = self.rentang(r, k); lb = []
            if k in (k0, k1):
                f = SISI[k][1][1] if kx else SISI[k][1][0]
                lb = [(min(f * u[0], f * u[1]), max(f * u[0], f * u[1]), u[2], u[3]) for u in lub]
            self.dinding(k, d, s0, s1, zf, zf + h, lb, lis=0.7, v0=zf)
            if k == k0:
                for u in lb: self.ceruk(k, d, u, 2 * q, lis=0.7)
        self.quad((r[0], r[2], zf + h), (r[1] - r[0], 0, 0), (0, r[3] - r[2], 0), (r[0], r[2]), (r[1] - r[0], r[3] - r[2]), DINDING, 0.7); terpakai.append(r)

    # --- alley
    def isi_gang(self, k, d, s0, s1, B, depan, tetangga):
        """Awnings, sacks, carts, crates at the foot of open walls (only those > 2 pixels at 4K)."""
        rng, L = self.rng, self.L; W = s1 - s0
        def boleh(c, a, b):
            X, Y = zip(*(self.dunia(*self.titik(k, d + q, c + p)) for p in (-a, 0, a) for q in (0.3, b))); X, Y = np.array(X), np.array(Y)
            return bool(self.K.R.free(X, Y).all()) and not GB._in_rects(X, Y, self.K.lorong + GB.CLOSED, 0.2).any()
        def taruh(nm, c, off, rz=0.0, s=1.0):
            x, y = self.titik(k, d + off, c); X, Y = self.dunia(x, y); self.inst(nm, x, y, float(GB.ground(X, Y)) + 0.02, PHI[k] - math.pi / 2 + rz, (s, s, s))
        for b in B:
            if b[4] == 'pintu2' and rng.random() < 0.72 and boleh((b[0] + b[1]) / 2, 1.5, 1.8): taruh(f'tenda{rng.randrange(3)}', (b[0] + b[1]) / 2, 0.06)
        n = int(W / 4.5 * (1.0 if depan else 0.30) + rng.random())
        for _ in range(n):
            nm, a, o = rng.choice((('karung', 1.0, 0.75), ('karung', 1.0, 0.75), ('peti', 1.0, 0.7), ('gerobak', 1.2, 1.35), ('deret_gentong', 1.0, 0.65), ('tumpuk_kayu', 1.6, 0.5)))
            c = rng.uniform(s0 + a, s1 - a) if W > 2 * a else (s0 + s1) / 2
            if not depan and nm == 'gerobak': nm, o = 'peti', 0.6
            if boleh(c, a, o + 0.7): taruh(nm, c, o, math.pi / 2 if nm == 'gerobak' else rng.uniform(-0.15, 0.15), rng.uniform(0.9, 1.05))

    # --- assemble
    def baris(self):
        """House attributes: plaster, stone, roof colour (linear), seed, properties."""
        rng, L, tall = self.rng, self.L, self.gen == 'tall'; x, y = L['x'], L['y']
        kw = 0.5 + 0.28 * math.sin(x / 171.0 + 1.3) * math.cos(y / 143.0 - 0.7) + 0.22 * math.sin((x + y) / 77.0)       # tint per quarter
        mix = lambda a, b, f: [p + (q - p) * f for p, q in zip(a, b)]
        kapur = (L['mat_tall'] if tall else L['mat_low']) == 'plaster'
        lama = L[self.gen][0] < 15.0                         # standing before 15 s: no lime
        h = min(max(0.55 * rng.random() + 0.45 * kw, 0.0), 1.0)
        if tall or (kapur and not lama):
            t = rng.triangular(0.0, 1.0, 0.45); W = mix((0.60, 0.488, 0.375), (0.79, 0.698, 0.578), t); W = mix(W, (0.68, 0.60, 0.515), 0.40 * h)
        else:
            t = rng.random(); W = mix((0.44, 0.355, 0.265), (0.585, 0.485, 0.365), t); W = mix(W, (0.52, 0.45, 0.36), 0.4 * h)
        t = rng.triangular(0.0, 1.0, 0.5); Bt = mix((0.44, 0.372, 0.312), (0.62, 0.522, 0.428), t) if tall else mix((0.36, 0.32, 0.27), (0.52, 0.455, 0.37), t)
        Bt = mix(Bt, (0.56, 0.45, 0.335) if tall else (0.50, 0.40, 0.295), 0.55 * h * h)
        if tall: tutup = rng.triangular(0.45, 1.0, 0.85) if kapur else rng.triangular(0.0, 0.70, 0.30)
        elif lama: tutup = rng.uniform(0.50, 1.0) if L['mat_low'] == 'mud' else rng.uniform(0.05, 0.55)
        else: tutup = rng.uniform(0.45, 0.95) if kapur or L['mat_low'] == 'mud' else rng.uniform(0.05, 0.5)
        q = rng.random(); t = rng.random()
        if tall and q < 0.42: A = mix((0.60, 0.54, 0.445), (0.72, 0.66, 0.56), t)                                    # lime and ash mortar
        elif q < 0.84 or not tall: A = mix((0.50, 0.41, 0.305), (0.63, 0.53, 0.405), t)                                # mud
        else: A = mix((0.48, 0.43, 0.36), (0.57, 0.515, 0.435), t)
        self.K.rumah.append((L['x'], L['y'], self.c, self.s, *_lin(W), tutup, *_lin(Bt), rng.random(), *_lin(A),
                             (rng.uniform(0.35, 1.0) if tall else rng.uniform(0.0, 0.35)), rng.uniform(0.35, 1.0), self.pola, L['gmean'] - self.zr, 0.001 + 0.998 * self.vk))

    def bangun(self, kotak):
        """kotak = this house's box list from greybox.house_boxes (body, roof room, rawashin)."""
        rng, L, tall, lod = self.rng, self.L, self.gen == 'tall', self.lod
        full = (-self.hx, self.hx, -self.hy, self.hy)
        self.vk, self.vb = rng.random(), rng.random(); self.corak = rng.randrange(3); self.pasak = rng.random() < 0.35; self.lk = rng.choice((0.0, 0.0, 0.6))
        self.jenis = f'jendela{rng.choice((0, 0, 2, 4))}'; self.jcampur = tuple(f'jendela{k}' for k in ((0, 1, 2, 3, 4, 5) if tall else (0, 0, 1, 4)))
        self.jarak = rng.uniform(1.7, 2.3); self.rapat = rng.choice((1, 1, 2, 2, 3))
        # grey-box roof room and rawashin in house axes
        kmr, raw = None, []
        for b in kotak[1:]:
            dx, dy = b[0] - L['x'], b[1] - L['y']; lx, ly = dx * self.c + dy * self.s, -dx * self.s + dy * self.c
            if b[8]:
                k = (0 if lx > 0 else 1) if b[3] < 0.6 else (2 if ly > 0 else 3); (nx, ny), (tx, ty) = SISI[k]; bw = b[4] if k < 2 else b[3]
                raw.append([k, lx * tx + ly * ty, b[2], bw])
            else:
                kmr = (lx - b[3] / 2, lx + b[3] / 2, ly - b[4] / 2, ly + b[4] / 2, b[2] + b[5])
        if tall:
            r = rng.random(); gaya_p = 'kisi' if r < 0.46 else 'gerigi' if r < 0.54 else 'polos'
            hp = rng.uniform(1.45, 1.95) if gaya_p == 'kisi' else rng.uniform(1.0, 1.6)
            if L['n_tall'] < 3: hp = min(hp, 1.25)
        else:
            gaya_p, hp = 'polos', rng.uniform(0.45, 0.75)
        zt = self.zt; zf = zt - hp; self.zr = zf
        self.pola = {0: 0.0, 1: 2.0 if gaya_p == 'kisi' else 0.0, 2: (1.0 if tall else 0.0) + (2.0 if gaya_p == 'kisi' else 0.0), 3: 1.0 if tall else 0.0}[lod]
        self.baris()
        if lod == 3:
            for k in range(4):
                d, s0, s1 = self.rentang(full, k); self.dinding(k, d, s0, s1, self.base, zt)
            self.lantai(*full, zt); self.selesai(); return
        # --- block: one body, or a tall body + a terrace one storey lower
        turun = S if tall else 3.2; blok = [(full, zf, zt, gaya_p, (0, 1, 2, 3))]; belah = None
        n = L['n_tall'] if tall else L['n_low']
        if n >= (3 if tall else 2) and min(self.hx, self.hy) > 3.6 and rng.random() < (0.5 if tall else 0.4) and zf - turun > L['gmax'] + 2.6:
            ax = 0 if self.hx * rng.uniform(0.85, 1.15) >= self.hy else 1; H = (self.hx, self.hy)[ax]
            sg = rng.choice((-1, 1)) if kmr is None else (1 if (kmr[0] + kmr[1] if ax == 0 else kmr[2] + kmr[3]) > 0 else -1)
            f = rng.uniform(-0.38, -0.02) * H * sg                                     # dividing plane; the tall part is on side sg
            hp2 = rng.uniform(1.0, 1.7) if tall else 0.55; g2 = gaya_p if gaya_p != 'gerigi' else 'polos'
            kd, ks = ((0, 1) if sg > 0 else (1, 0)) if ax == 0 else ((2, 3) if sg > 0 else (3, 2))        # outer face of the tall part, outer face of the low part
            lain = (2, 3) if ax == 0 else (0, 1); hi, lo = list(full), list(full)
            i = 2 * ax; hi[i if sg > 0 else i + 1] = f; lo[i + 1 if sg > 0 else i] = f
            zl = zf - turun; belah = (ks, tuple(hi), zl); blok = [(tuple(hi), zf, zt, gaya_p, (kd, *lain)), (tuple(lo), zl, zl + hp2, g2, (ks, *lain))]
        # rawashin: aligned to the storeys, dropped above the lower terrace
        rk = {k: [] for k in range(4)}
        for k, s, z, bw in raw:
            j = round((zf - 0.25 - z) / S - 0.0); z = zf - S * max(1, j) + 0.42
            if z < L['gmin'] + 3.3 or z + HP.RT > zf + 0.1: continue
            x, y = self.titik(k, self.rentang(full, k)[0] - 0.5, s)
            top = next((b[1] for b in blok if b[0][0] <= x <= b[0][1] and b[0][2] <= y <= b[0][3]), zf)
            if z + 2.0 > top: continue
            if any(abs(s - q[0]) < 1.0 and abs(z - q[1]) < 2.0 for q in rk[k]): continue
            rk[k].append((s, z, bw))
        if tall and lod < 2 and L['wall'] and L['n_tall'] >= 4: self._raw_masjid(rk, full, blok)
        warna_raw = rng.random(); vr = rng.randrange(4)
        for k, Rw in rk.items():
            d = self.rentang(full, k)[0]
            for s, z, bw in Rw:
                pc = not any(abs(s - q[0]) < 1.0 and 3.0 < q[1] - z < 4.4 for q in Rw); x, y = self.titik(k, d, s)
                if lod == 0: self.inst(f'raw{vr}_{int(pc)}', x, y, z, PHI[k] - math.pi / 2, (bw / HP.RW, rng.uniform(0.95, 1.2), 1.0), var=min(0.999, max(0.0, warna_raw + rng.uniform(-0.01, 0.01))))
                else: self.inst(f'rawjauh{int(pc)}', x, y, z, PHI[k] - math.pi / 2, (bw / HP.RW, 1.0, 1.0), var=warna_raw)
        gaya = 'rendah' if not tall else rng.choices(('acak', 'deret', 'rapat'), (0.26, 0.38, 0.36))[0]
        # the most open face gets a door
        def tt(k):
            d = self.rentang(full, k)[0]
            def f(s):
                X, Y = zip(*(self.dunia(*self.titik(k, d + 1.25, float(q))) for q in np.atleast_1d(s))); return self.K.hadang(np.array(X), np.array(Y), self.gen)
            return f
        T = [tt(k) for k in range(4)]; bk = [float((T[k](np.linspace(*self.rentang(full, k)[1:], 7)[1:-1]) < -1e8).mean()) if lod < 2 else 0.0 for k in range(4)]
        depan = L['front'] and L['r'] < 520; pintu = sorted((k for k in range(4) if bk[k] > 0.55), key=lambda k: -bk[k])[:2 if depan or rng.random() < 0.3 else 1]
        self.terpakai = []
        for nb, (rect, f0, t0, gy, luar) in enumerate(blok):
            for k in luar:
                d, s0, s1 = self.rentang(rect, k); x, y = self.dunia(*self.titik(k, d + 0.3, (s0 + s1) / 2)); B = []
                if lod < 2:
                    zg = max(float(GB.ground(x, y)), self.base)
                    rl = [(s - bw / 2 - 0.2, s + bw / 2 + 0.2, z - 0.6, z + 3.6) for s, z, bw in rk[k]]
                    if tall: B = self.muka(k, d, s0, s1, f0, zg, rl, gaya, T[k])
                    else: B = self.muka_rendah(k, d, s0, s1, f0, zg, T[k])
                    if k in pintu: self.pintu_jalan(k, d, s0, s1, B, T[k], depan)
                    self.pasang(k, d, B)
                self.dinding(k, d, s0, s1, self.base, f0, B)
                if lod == 0: self.hiasan(k, d, s0, s1, f0, gy, bk[k], B, rk[k])
                if lod == 0 and self.d < D_GANG and bk[k] > 0.55: self.isi_gang(k, d, s0, s1, B, depan and k in pintu, T[k])
            dlm = self.teras(rect, f0, t0, gy, luar); pakai = []
            if nb == 0 and kmr:
                zk = min(kmr[4], zt + 2.0); r = tuple(kmr[:4]); hd = max(range(4), key=lambda k: self._ruang(r, dlm, k)); kb = tall and lod < 2 and rng.random() < 0.13
                self.kamar(r, f0, zk - (0.9 if kb else 0.0), hd, kb); pakai.append((r[0] - 0.5, r[1] + 0.5, r[2] - 0.5, r[3] + 0.5))
            elif nb == 0 and lod < 2 and tall and min(dlm[1] - dlm[0], dlm[3] - dlm[2]) > 4.2 and rng.random() < 0.72:
                a, b = (1.6, 2.6) if rng.random() < 0.5 else (2.6, 1.6); px = dlm[0] if rng.random() < 0.5 else dlm[1] - a; py = dlm[2] if rng.random() < 0.5 else dlm[3] - b
                r = (px, px + a, py, py + b); self.kamar(r, f0, min(f0 + 2.25, zt + 0.75), max(range(4), key=lambda k: self._ruang(r, dlm, k))); pakai.append((r[0] - 0.4, r[1] + 0.4, r[2] - 0.4, r[3] + 0.4))
            elif nb == 0 and lod == 0 and not tall and rng.random() < 0.6:
                self.isi_lubang(dlm, f0, pakai)
            if lod < 2:
                if tall and rng.random() < (0.55 if lod == 0 else 0.4): self.sekat(dlm, f0, t0, pakai)
                self.isi_atap(dlm, f0, t0, pakai, 1.0 if tall else 0.8)
        if belah:                                                                     # wall of the tall part above the low terrace
            ks, hi, zl = belah; d, s0, s1 = self.rentang(hi, ks); B = []
            if lod < 2:
                c = (s0 + s1) / 2 + rng.uniform(-0.2, 0.2) * (s1 - s0); B.append((c - 0.45, c + 0.45, zl + 0.08, zl + 2.0, 'pintu3'))
                for q in (c - 2.2, c + 2.2):
                    if s0 + 0.9 < q < s1 - 0.9 and rng.random() < 0.8: B.append((q - 0.4, q + 0.4, zl + 0.9, min(zl + 2.4, zf - 0.3), rng.choice(self.jcampur)))
                self.pasang(ks, d, B)
            self.dinding(ks, d, s0, s1, zl, zf, B); th = TH if tall else 0.26
            self.dinding(ks, d, s0, s1, zf, zt, lis={'kisi': 1.0}.get(gaya_p, 0.0), v0=zf); q = self.rentang(hi, ks)
            r = list(hi); i = {0: 1, 1: 0, 2: 3, 3: 2}[ks]; r[i] = hi[i] - th if ks in (0, 2) else hi[i] + th; self.dinding(ks, d - th, s0 + th, s1 - th, zf, zt, dalam=True, v0=zf)
            a = (min(r[i], hi[i]), max(r[i], hi[i])); p = (a[0], hi[2] + th, a[1] - a[0], hi[3] - hi[2] - 2 * th) if ks < 2 else (hi[0] + th, a[0], hi[1] - hi[0] - 2 * th, a[1] - a[0])
            self.quad((p[0], p[1], zt), (p[2], 0, 0), (0, p[3], 0), (p[0], p[1]), (p[2], p[3]), DINDING, 0.5)
        self.selesai()

    def _raw_masjid(self, rk, full, blok):
        """Houses abutting the mosque: rawashin on the upper storeys of the face towards the courtyard (above the portico roof)."""
        for k in range(4):
            d, s0, s1 = self.rentang(full, k)
            if rk[k] or s1 - s0 < 5.0: continue
            x, y = zip(*(self.dunia(*self.titik(k, d + 1.4, q)) for q in (s0 + 0.8, (s0 + s1) / 2, s1 - 0.8)))
            P = [z for _, z, _t in GB.MOSQUE]
            if not GB._in_rects(np.array(x), np.array(y), P, 0.2).all() or GB._in_rects(np.array(x), np.array(y), [z for _, z, _t in GB.MINARETS], 1.0).any(): continue
            if self.rng.random() > 0.55: continue
            n = 1 if s1 - s0 < 8.5 else 2
            for c in ([(s0 + s1) / 2] if n == 1 else [s0 + (s1 - s0) * 0.27, s0 + (s1 - s0) * 0.73]):
                p, q = self.titik(k, d - 0.5, c); top = next((b[1] for b in blok if b[0][0] <= p <= b[0][1] and b[0][2] <= q <= b[0][3]), self.zr)
                for j in range(1, 5):
                    z = top - S * j + 0.42
                    if z > Z_MASJID + 0.6: rk[k].append((c, z, 2.5))

    def muka_rendah(self, k, d, s0, s1, zf, zg, tetangga):
        """Low houses: a few small, high windows."""
        rng, B = self.rng, []; W = s1 - s0; n = max(1, int(W / 3.4)); nl = 2 if zf - zg > 5.2 else 1
        for j in range(nl):
            z = zf - 3.2 * j - rng.uniform(1.15, 1.45)
            for i in range(n):
                c = s0 + W * (i + 0.5) / n + rng.uniform(-0.6, 0.6); w, h = rng.uniform(0.4, 0.62), rng.uniform(0.45, 0.75)
                if rng.random() < 0.55 and c - w / 2 > s0 + 0.4 and c + w / 2 < s1 - 0.4 and z > zg + 1.0 and tetangga(np.array([c]))[0] < z - 0.4:
                    B.append((c - w / 2, c + w / 2, z, z + h, rng.choice(('jkecil0', 'jkecil1'))))
        return B

    def isi_lubang(self, dlm, zf, pakai):
        x, y = self.rng.uniform(dlm[0] + 0.9, dlm[1] - 0.9), self.rng.uniform(dlm[2] + 1.1, dlm[3] - 1.1)
        self.inst('lubang', x, y, zf, self.rng.choice((0, 1.5708, 3.1416))); pakai.append((x - 0.8, x + 0.8, y - 0.9, y + 1.1))

    @staticmethod
    def _ruang(r, dlm, k):
        return (dlm[1] - r[1], r[0] - dlm[0], dlm[3] - r[3], r[2] - dlm[2])[k]

    def hiasan(self, k, d, s0, s1, zf, gy, buka, B, rl):
        """Mouldings at the parapet foot and between storeys, water spouts, roof beam ends (low houses)."""
        rng = self.rng; tx, ty = SISI[k][1]
        if self.gen == 'tall':
            def lis(z, h, o):
                p, q = self.titik(k, d - 0.02, s0), self.titik(k, d + o, s1)
                self.balok(min(p[0], q[0]), max(p[0], q[0]), min(p[1], q[1]), max(p[1], q[1]), z, z + h, lis=0.8 if gy != 'polos' else 0.35, bawah=True)
            if gy != 'polos' or self.corak == 0: lis(zf - 0.10, 0.13, 0.07)
            if self.corak == 1 and buka > 0.5:
                for j in range(1, 5):
                    z = zf - S * j - 0.02
                    if z > self.L['gmax'] + 2.8 and not any(b[2] < z + 0.2 and b[3] > z - 0.05 for b in B) and not any(q[1] - 0.6 < z < q[1] + 3.5 for q in rl): lis(z, 0.09, 0.05)
            if buka > 0.5 and self.d < 260:
                x, y = self.titik(k, d - 0.05, s0 + (s1 - s0) * rng.uniform(0.2, 0.8)); self.inst('balok', x, y, zf + 0.10, PHI[k], (rng.uniform(0.6, 0.95), 0.07, 0.06), var=self.vk)
        elif self.d < 240 and k in ((0, 1) if self.hx < self.hy else (2, 3)):
            n = int((s1 - s0) / 0.62)
            for i in range(n):
                x, y = self.titik(k, d - 0.05, s0 + (s1 - s0) * (i + 0.5) / n + rng.uniform(-0.06, 0.06)); r = rng.uniform(0.06, 0.085)
                self.inst('balok', x, y, zf - 0.22 + rng.uniform(-0.03, 0.03), PHI[k], (rng.uniform(0.18, 0.42), r, r))

    def selesai(self):
        self.E.kotak.append((self.L['x'], self.L['y'], self.base, self.puncak))


# ------------------------------------------------------------------------------------------------- bucket mesh

def _mesh(name, E, H, coll, org):
    """Mesh of one bucket from the face array (parallelograms) and the house attribute table."""
    Q = np.frombuffer(E.q, float).reshape(-1, NQ); h = H[Q[:, 14].astype(int)]; n = len(Q)
    p, a, b = Q[:, 0:3], Q[:, 3:6], Q[:, 6:9]; V = np.stack([p, p + a, p + a + b, p + b], 1)
    X = h[:, None, 0] + V[:, :, 0] * h[:, None, 2] - V[:, :, 1] * h[:, None, 3]; Y = h[:, None, 1] + V[:, :, 0] * h[:, None, 3] + V[:, :, 1] * h[:, None, 2]
    co = np.stack([X - org[0], Y - org[1], V[:, :, 2] - org[2]], -1).astype(np.float32)
    me = bpy.data.meshes.new(name); me.vertices.add(4 * n); me.vertices.foreach_set('co', co.ravel())
    me.loops.add(4 * n); me.loops.foreach_set('vertex_index', np.arange(4 * n, dtype=np.int32))
    me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(0, 4 * n, 4, dtype=np.int32))
    mi = Q[:, 13].astype(np.int32); me.polygons.foreach_set('material_index', mi); me.polygons.foreach_set('use_smooth', np.zeros(n, bool))
    u0, v0, du, dv = Q[:, 9], Q[:, 10], Q[:, 11], Q[:, 12]
    uv = np.stack([np.stack([u0, v0], -1), np.stack([u0 + du, v0], -1), np.stack([u0 + du, v0 + dv], -1), np.stack([u0, v0 + dv], -1)], 1).astype(np.float32)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
    me.update(calc_edges=True)
    for m in BAHAN:
        me.materials.append(HP.mat(m))
    at = me.attributes; atap = mi == ATAP
    W = np.where(atap[:, None], h[:, 12:15], h[:, 4:7]); f4 = lambda *c: np.stack(c, -1).astype(np.float32).ravel()
    at.new('hj_warna', 'FLOAT_COLOR', 'FACE').data.foreach_set('color', f4(W[:, 0], W[:, 1], W[:, 2], h[:, 7]))
    at.new('hj_batu', 'FLOAT_COLOR', 'FACE').data.foreach_set('color', f4(h[:, 8], h[:, 9], h[:, 10], h[:, 11]))
    at.new('hj_sifat', 'FLOAT_COLOR', 'FACE').data.foreach_set('color', f4(h[:, 15], h[:, 16], Q[:, 15], h[:, 17]))
    at.new('hj_kaki', 'FLOAT', 'FACE').data.foreach_set('value', h[:, 18].astype(np.float32))
    at.new('col_var', 'FLOAT', 'FACE').data.foreach_set('value', h[:, 19].astype(np.float32))
    at.new('tepi', 'FLOAT', 'POINT').data.foreach_set('value', Q[:, 16:20].astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me); ob.location = org; coll.objects.link(ob)
    return ob, n


# ------------------------------------------------------------------------------------------------- build

def build(scene):
    t0 = time.time(); coll = geo.coll(NAME); cap_t = dict(GB.CAP_DEFAULT)
    for k in cap_t:                         # old-hill times from the terrain objects, if present (same as the grey-box)
        ob = bpy.data.objects.get('bukit_' + k)
        if ob is not None and 0 < ob.get('t_out', 999) < 900:
            cap_t[k] = (float(ob['t_out']), cap_t[k][1])
    lots, lay, _ = GB.plan_city(cap_t); t1 = time.time()
    K = Kota(lots, lay); D = {g: jarak_tampak(lots, g) for g in ('low', 'tall')}; t2 = time.time()
    rng = random.Random(SEED + 2); nl = {}; nq_ = {}
    for L in lots:
        for gen in ('low', 'tall'):
            sp = L.get(gen)
            if not sp:
                continue
            bx = GB.house_boxes(L, gen, lay.R, rng)                     # same random order as greybox.build
            t_in, t_out, out = sp
            if gen == 'low' and out[0] == 'pop' and L.get('tall'):      # gone as soon as the tall generation has finished rising
                t_out = min(t_out, L['tall'][0] + GB.DUR_IN)
            d = float(D[gen][L['i']]); lod = 0 if d < D_PENUH[gen] else 1 if d < D_SEDANG[gen] else 2 if d < 1e8 else 3
            E = K.ember.setdefault((gen, t_in, t_out, out), Ember()); q0 = len(E.q); Rumah(K, E, L, gen, lod, d).bangun(bx)
            nq_[gen, lod] = nq_.get((gen, lod), 0) + (len(E.q) - q0) // NQ
            nl[gen, lod] = nl.get((gen, lod), 0) + 1
    t3 = time.time(); H = np.array(K.rumah); ng = K.purwa.group(); nq = np_ = 0; nob = 0
    for (gen, t_in, t_out, out), E in sorted(K.ember.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        name = f'hijaz_{gen}_{t_in:05.2f}_{t_out:05.2f}'; Kt = np.array(E.kotak)
        org = (float(Kt[:, 0].mean()), float(Kt[:, 1].mean()), float(Kt[:, 2].min()))
        ob, n = _mesh(name, E, H, coll, org); nq += n; obs = [ob]
        if E.pts:
            obs.append(HP.titik(name + '_isi', E.pts, ng, coll, org)); np_ += len(E.pts)
        tinggi = float((Kt[:, 3] - Kt[:, 2]).max()) + 0.5
        mode_out, dur_out, h_out = out
        if h_out is None:
            h_out = tinggi + 1.0
        else:                               # goes down with the old hill, but certain to be buried under the present terrain (grey-box)
            h_out = max(h_out, float(np.max(Kt[:, 3] - terrain.height(Kt[:, 0], Kt[:, 1]))) / 1.05 + 1.0)
        for ob in obs:
            z0 = ob.location.z
            era.span(ob, t_in=t_in if t_in > 0 else None, t_out=t_out, mode_in='pop', mode_out=mode_out, dur_out=max(dur_out, 0.01), height=h_out)
            if t_in > 0:                    # rises from underground (merged across terrain: translate, not scale)
                era._key(ob, 'location', 2, t_in, z0 - tinggi - 0.5); era._key(ob, 'location', 2, t_in + GB.DUR_IN, z0)
            ob['gen'] = gen; nob += 1
        E.q = None
    tp = sum(K.purwa.tri.values()); tv = sum(K.purwa.tri[k] * v for k, v in K.n.items())
    print(f'[hijaz] houses per level (full/medium/far/never visible): low {[nl.get(("low", i), 0) for i in range(4)]}, tall {[nl.get(("tall", i), 0) for i in range(4)]}', flush=True)
    print(f'[hijaz] triangles per level: {({f"{g}{l}": 2 * v for (g, l), v in sorted(nq_.items())})}', flush=True)
    print(f'[hijaz] unique triangles {2 * nq + tp} (houses {2 * nq}, prototypes {tp} in {len(K.purwa.tri)}); instances {np_} (= {tv / 1e6:.1f} million triangles shown); objects {nob}', flush=True)
    print('[hijaz] instances: ' + ', '.join(f'{k} {v}' for k, v in sorted(K.n.items(), key=lambda q: -q[1])[:14]), flush=True)
    print(f'[hijaz] time: layout {t1 - t0:.0f}, distance {t2 - t1:.0f}, houses {t3 - t2:.0f}, objects {time.time() - t3:.0f}, total {time.time() - t0:.0f} s', flush=True)
