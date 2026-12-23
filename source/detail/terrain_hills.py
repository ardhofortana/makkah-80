"""Hills, valley floor and Saudi floor for the whole film (stage 5). Called by detail/terrain_detail.py.

File contents (all deterministic; the numpy parts can run without Blender):
1. Base noise (_hash, _perlin, _blok), also used by terrain_detail.
2. masks(): city footprint raster (hijaz plots, OSM buildings and roads, city infill, Abraj, mosque). In that footprint the terrain stays
   = lib.terrain.height (other modules' houses and roads stand there); rock relief only in between.
3. erosion(): water channels (gullies) from a simple flow simulation over the DEM; only its high-frequency part is used,
   so the large DEM silhouette stays.
4. Heights: modern terrain + old hill caps + rock relief; used by the mesh, boulders and terraces.
5. build_medan(): multi-level mesh (0.6 m cells on slopes near the camera up to 80 m at the horizon) without gaps between levels.
6. Terrain material (rock, talus, wadi sand, city ground, cleared ground by time).
7. lantai_saudi(): stone floor around the Saudi buildings, replacing lantai_marmer; modern terraces and retaining walls.
Data (c) OpenStreetMap contributors, ODbL.
"""
import hashlib, math, os, time
import numpy as np
from lib import camera, citytime, osm, plan, terrain

NAME = 'terrain_detail'
SEED = 6302
TAU = 2 * math.pi
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BAKE = os.path.join(ROOT, 'cache', 'bake', 'terrain_detail')


# ============================================================================== noise

def _hash(ix, iy, seed):
    a = np.asarray(ix).astype(np.int64).astype(np.uint64)
    b = np.asarray(iy).astype(np.int64).astype(np.uint64)
    h = (a * np.uint64(0x9E3779B1)) ^ (b * np.uint64(0x85EBCA77)) ^ np.uint64((seed * 0xC2B2AE3D) % (1 << 63))
    h ^= h >> np.uint64(15); h *= np.uint64(0x2C1B3C6D); h ^= h >> np.uint64(12)
    h *= np.uint64(0x297A2D39); h ^= h >> np.uint64(15)
    return (h & np.uint64(0xFFFFFF)).astype(np.float64) / float(0x1000000)


def _perlin(x, y, lam, seed):
    """2D gradient noise, roughly -1..1, wavelength lam (m)."""
    u = np.asarray(x, float) / lam + 0.37 * seed; v = np.asarray(y, float) / lam - 0.71 * seed
    i = np.floor(u); j = np.floor(v); fu = u - i; fv = v - j

    def g(di, dj):
        a = _hash(i + di, j + dj, seed) * TAU
        return np.cos(a) * (fu - di) + np.sin(a) * (fv - dj)
    s = fu * fu * fu * (fu * (fu * 6 - 15) + 10); t = fv * fv * fv * (fv * (fv * 6 - 15) + 10)
    a0 = g(0, 0) * (1 - s) + g(1, 0) * s; a1 = g(0, 1) * (1 - s) + g(1, 1) * s
    return 1.41 * (a0 * (1 - t) + a1 * t)


def _ss(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _blur(a, k):
    """Box mean over (2k+1)^2 cells, edges repeated."""
    out = a.astype(np.float32)
    for ax in (0, 1):
        pad = [(k + 1, k) if q == ax else (0, 0) for q in (0, 1)]
        c = np.cumsum(np.pad(out, pad, mode='edge'), axis=ax, dtype=np.float64)
        n = c.shape[ax]
        hi = np.take(c, np.arange(2 * k + 1, n), axis=ax); lo = np.take(c, np.arange(0, n - 2 * k - 1), axis=ax)
        out = ((hi - lo) / (2 * k + 1)).astype(np.float32)
    return out


def _blok(x, y, lam, seed, tilt=0.55, ang=0.0, aniso=1.0):
    """Jointed rock block relief: Voronoi cells, each a tilted plane with random height. Returns (height -1..1 times
    lam, gap 0..1 at cell boundaries). ang/aniso: direction and flattening of the rock joints."""
    c, s = math.cos(ang), math.sin(ang)
    u = (x * c + y * s) / (lam * aniso); v = (-x * s + y * c) / lam
    i0 = np.floor(u); j0 = np.floor(v)
    d1 = np.full(u.shape, 9.0); d2 = np.full(u.shape, 9.0)
    ci = np.zeros(u.shape); cj = np.zeros(u.shape); ex = np.zeros(u.shape); ey = np.zeros(u.shape)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            a, b = i0 + di, j0 + dj
            px = a + 0.12 + 0.76 * _hash(a, b, seed); py = b + 0.12 + 0.76 * _hash(a, b, seed + 1)
            dx, dy = u - px, v - py; d = dx * dx + dy * dy
            near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d))
            ci = np.where(near, a, ci); cj = np.where(near, b, cj)
            ex = np.where(near, dx, ex); ey = np.where(near, dy, ey); d1 = np.where(near, d, d1)
    r = _hash(ci, cj, seed + 2) * 2 - 1
    gx = (_hash(ci, cj, seed + 3) * 2 - 1) * tilt; gy = (_hash(ci, cj, seed + 4) * 2 - 1) * tilt
    gap = 1.0 - _ss(0.02, 0.16, np.sqrt(d2) - np.sqrt(d1))
    return 0.5 * r + gx * ex + gy * ey, gap


# ============================================================================== helper grid

class Grid:
    """Square float32 raster at the world centre: cell `cell` m, ±half m, row j increases with y, point at cell centre."""

    def __init__(self, half, cell, a=None, fill=0.0):
        self.half, self.cell = float(half), float(cell)
        self.n = int(round(2 * half / cell))
        self.c = -self.half + self.cell * (np.arange(self.n) + 0.5)
        self.a = np.full((self.n, self.n), fill, np.float32) if a is None else a

    def like(self, a):
        return Grid(self.half, self.cell, a)

    def at(self, x, y, fill=0.0):
        """Bilinear; `fill` outside the raster."""
        u = (np.asarray(x) + self.half) / self.cell - 0.5; v = (np.asarray(y) + self.half) / self.cell - 0.5
        i0 = np.clip(np.floor(u).astype(int), 0, self.n - 2); j0 = np.clip(np.floor(v).astype(int), 0, self.n - 2)
        fu = np.clip(u - i0, 0, 1); fv = np.clip(v - j0, 0, 1); A = self.a
        o = (A[j0, i0] * (1 - fu) * (1 - fv) + A[j0, i0 + 1] * fu * (1 - fv)
             + A[j0 + 1, i0] * (1 - fu) * fv + A[j0 + 1, i0 + 1] * fu * fv)
        out = (np.abs(x) > self.half) | (np.abs(y) > self.half)
        return np.where(out, fill, o)

    def cubic(self, x, y, fill=0.0):
        """Catmull-Rom (no creases at cell lines)."""
        return np.where((np.abs(x) > self.half) | (np.abs(y) > self.half), fill,
                        _cubic(self.a, (np.asarray(x) + self.half) / self.cell - 0.5, (np.asarray(y) + self.half) / self.cell - 0.5))

    def poly(self, ring, val=1.0, grow=0.0):
        """Fill a polygon (even-odd); grow > 0 adds a band of width grow around it."""
        r = np.asarray(ring, float)
        f = lambda v: int(math.floor((v + self.half) / self.cell))
        g = grow + self.cell
        i0, i1 = max(0, f(r[:, 0].min() - g)), min(self.n, f(r[:, 0].max() + g) + 1)
        j0, j1 = max(0, f(r[:, 1].min() - g)), min(self.n, f(r[:, 1].max() + g) + 1)
        if i0 >= i1 or j0 >= j1:
            return
        X, Y = np.meshgrid(self.c[i0:i1], self.c[j0:j1])
        m = np.zeros(X.shape, bool); d2 = np.full(X.shape, 1e18)
        x1, y1 = r[:, 0], r[:, 1]; x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
        for a, b, c, d in zip(x1, y1, x2, y2):
            m ^= ((b > Y) != (d > Y)) & (X < (c - a) * (Y - b) / (d - b + 1e-12) + a)
            if grow > 0:
                ex, ey = c - a, d - b; t = np.clip(((X - a) * ex + (Y - b) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
                d2 = np.minimum(d2, (X - a - t * ex) ** 2 + (Y - b - t * ey) ** 2)
        if grow > 0:
            m |= d2 < grow * grow
        s = self.a[j0:j1, i0:i1]; s[m] = np.maximum(s[m], val)

    def line(self, P, r):
        P = np.asarray(P, float)
        for a, b in zip(P[:-1], P[1:]):
            f = lambda v: int(math.floor((v + self.half) / self.cell))
            i0, i1 = max(0, f(min(a[0], b[0]) - r)), min(self.n, f(max(a[0], b[0]) + r) + 1)
            j0, j1 = max(0, f(min(a[1], b[1]) - r)), min(self.n, f(max(a[1], b[1]) + r) + 1)
            if i0 >= i1 or j0 >= j1:
                continue
            X, Y = np.meshgrid(self.c[i0:i1], self.c[j0:j1]); ex, ey = b - a
            t = np.clip(((X - a[0]) * ex + (Y - a[1]) * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
            m = (X - a[0] - t * ex) ** 2 + (Y - a[1] - t * ey) ** 2 < r * r
            s = self.a[j0:j1, i0:i1]; s[m] = 1.0


def _cubic(A, u, v):
    n1, n0 = A.shape[1], A.shape[0]
    i0 = np.clip(np.floor(u).astype(int), 0, n1 - 2); j0 = np.clip(np.floor(v).astype(int), 0, n0 - 2)
    fu = np.clip(u - i0, 0, 1); fv = np.clip(v - j0, 0, 1)

    def w(t):
        t2 = t * t; t3 = t2 * t
        return (-0.5 * t3 + t2 - 0.5 * t, 1.5 * t3 - 2.5 * t2 + 1, -1.5 * t3 + 2 * t2 + 0.5 * t, 0.5 * t3 - 0.5 * t2)
    wu, wv = w(fu), w(fv); out = 0.0
    for q in range(4):
        jj = np.clip(j0 + q - 1, 0, n0 - 1); row = 0.0
        for p in range(4):
            row = row + wu[p] * A[jj, np.clip(i0 + p - 1, 0, n1 - 1)]
        out = out + wv[q] * row
    return out


def _dist(m, cell, rmax):
    """Chamfer distance (m) to true cells, clamped to rmax. m bool."""
    d = np.where(m, 0.0, rmax).astype(np.float32); a, b = cell, cell * 1.414
    for _ in range(int(math.ceil(rmax / cell))):
        e = d.copy()
        for sl, tl in (((slice(1, None), slice(None)), (slice(None, -1), slice(None))),
                       ((slice(None), slice(1, None)), (slice(None), slice(None, -1)))):
            e[sl] = np.minimum(e[sl], d[tl] + a); e[tl] = np.minimum(e[tl], d[sl] + a)
        e[1:, 1:] = np.minimum(e[1:, 1:], d[:-1, :-1] + b); e[:-1, :-1] = np.minimum(e[:-1, :-1], d[1:, 1:] + b)
        e[1:, :-1] = np.minimum(e[1:, :-1], d[:-1, 1:] + b); e[:-1, 1:] = np.minimum(e[:-1, 1:], d[1:, :-1] + b)
        if np.array_equal(e, d):
            break
        d = e
    return d


def _sig(*files, extra=''):
    h = hashlib.sha1(extra.encode())
    for f in files:
        p = os.path.join(ROOT, f)
        h.update(f.encode())
        if f.endswith(('.py',)):
            h.update(open(p, 'rb').read())
        elif os.path.exists(p):
            h.update(str(os.path.getsize(p)).encode())
    return h.hexdigest()[:16]


def _cached(name, sig, fn):
    """numpy result {name: array} saved to cache/bake/terrain_detail/<name>.npz, reused if its fingerprint is the same."""
    p = os.path.join(BAKE, name + '.npz')
    if os.path.exists(p):
        d = np.load(p)
        if str(d['sidik']) == sig:
            return {k: d[k] for k in d.files if k != 'sidik'}
    out = fn()
    os.makedirs(BAKE, exist_ok=True)
    tmp = p[:-4] + f'.{os.getpid()}.npz'
    np.savez_compressed(tmp, sidik=np.array(sig), **out); os.replace(tmp, p)
    return out


# ============================================================================== city footprint

M_HALF, M_CELL = 3200.0, 4.0


def masks(lots=None):
    """Grid of distances (m) to footprints: 'lama' (old: hijaz plots), 'baru' (new: OSM buildings + city infill + Abraj + mosque),
    'jalan' (modern roads, up to the pavement edge). Clamped at 40 m. From the greybox layout, so it matches what is built."""
    sig = _sig('source/greybox/hijaz.py', 'source/greybox/city.py', 'source/lib/citytime.py', 'source/lib/plan.py',
               'cache/terrain_scene.npz', 'cache/osm_buildings.json', 'cache/osm_roads.json', extra=f'v3 {M_HALF} {M_CELL}')

    def make():
        from greybox import city as C, hijaz as H, saudi as S
        L = lots
        if L is None:
            L, _, _ = H.plan_city(verbose=False)
            L = [q['corners'] for q in L if q.get('low') or q.get('tall')]
        lama, baru, jalan = (Grid(M_HALF, M_CELL) for _ in range(3))
        for q in L:
            lama.poly(q, grow=1.5)
        excl, ab, ids = C.exclusion_rings()
        for r in excl + ab:
            baru.poly(r, grow=2.0)
        blds, _ = C.osm_buildings(excl, ab, ids)
        for b in blds:
            baru.poly(b['ring'], grow=1.5)
        roads = C.osm_roads(excl)
        fill = C.fill_buildings(roads, blds, excl, ab, np.random.default_rng(C.SEED))
        c, s = np.cos(fill['ang']), np.sin(fill['ang'])
        for k in range(len(fill['x'])):
            w, d = fill['w'][k] / 2 + 1.5, fill['d'][k] / 2 + 1.5
            baru.poly([(fill['x'][k] + a * w * c[k] - b * d * s[k], fill['y'][k] + a * w * s[k] + b * d * c[k])
                       for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for r in roads:
            if not r['bridge']:
                jalan.line(r['xy'], r['w'] / 2 + 2.0)
        return {k: _dist(g.a > 0.5, M_CELL, 40.0) for k, g in (('lama', lama), ('baru', baru), ('jalan', jalan))}
    d = _cached('tapak', sig, make)
    return {k: Grid(M_HALF, M_CELL, v) for k, v in d.items()}


# ============================================================================== water channels

E_HALF, E_CELL = 1800.0, 5.0


def _dem(cap=True):
    z, x0, y0, dx = terrain.grid()
    return z + sum(terrain.CAPS.values()) if cap else z


def dem_at(A, x, y, cubic=True):
    """A (grid like terrain.grid) at points (x, y): Catmull-Rom or bilinear (= terrain.height)."""
    z, x0, y0, dx = terrain.grid()
    u = (np.asarray(x, float) - x0) / dx; v = (y0 - np.asarray(y, float)) / dx
    if cubic:
        return _cubic(A, u, v)
    i0 = np.clip(np.floor(u).astype(int), 0, A.shape[1] - 2); j0 = np.clip(np.floor(v).astype(int), 0, A.shape[0] - 2)
    fu = np.clip(u - i0, 0, 1); fv = np.clip(v - j0, 0, 1)
    return (A[j0, i0] * (1 - fu) * (1 - fv) + A[j0, i0 + 1] * fu * (1 - fv)
            + A[j0 + 1, i0] * (1 - fu) * fv + A[j0 + 1, i0 + 1] * fu * fv)


def _geser(a, dj, di):
    """a shifted: value of neighbour (j + dj, i + di), edges repeated."""
    P = np.pad(a, 1, mode='edge'); n0, n1 = a.shape
    return P[1 + dj:1 + dj + n0, 1 + di:1 + di + n1]


_ARAH = [(dj, di) for dj in (-1, 0, 1) for di in (-1, 0, 1) if di or dj]


def _aliran(z, cell, A, langkah):
    """Multiple flow direction (slope weight^1.6; no 45 degree D8 pattern). A = initial catchment area (propagated
    `langkah` [steps] times). Returns (A, mean receiver height, largest slope)."""
    W, S = [], np.zeros(z.shape, np.float32)
    for dj, di in _ARAH:
        s = np.maximum(z - _geser(z, dj, di), 0) / (cell * math.hypot(di, dj)); S = np.maximum(S, s); W.append(s ** 1.6)
    tot = sum(W); tot = np.where(tot > 0, tot, 1.0); W = [w / tot for w in W]
    zr = sum(w * _geser(z, *d) for w, d in zip(W, _ARAH)); zr = np.where(S > 0, zr, z)
    for _ in range(langkah):
        A = 1.0 + sum(_geser(w * A, -dj, -di) for w, (dj, di) in zip(W, _ARAH))
    return A, zr.astype(np.float32), S


def erosion():
    """'alur': high-frequency channel relief (m, + ridge, - channel); 'air': 0-1 channel bed; 'kipas': 0-1 deposit at
    the slope foot (debris fan)."""
    sig = _sig('cache/terrain_scene.npz', extra=f'erosi v6 {E_HALF} {E_CELL}')

    def make():
        G = Grid(E_HALF, E_CELL); X, Y = np.meshgrid(G.c, G.c)
        base = dem_at(_dem(), X, Y).astype(np.float32)
        gy, gx = np.gradient(_blur(base, 2), E_CELL); sl = np.hypot(gx, gy)
        rough = _ss(0.10, 0.35, sl)
        z = base + (rough * (3.6 * _perlin(X, Y, 95.0, SEED + 60) + 2.6 * _perlin(X, Y, 44.0, SEED + 61)
                             + 1.3 * _perlin(X, Y, 21.0, SEED + 62))).astype(np.float32)
        A = np.ones(z.shape, np.float32)
        keras = np.clip(1.0 + 0.9 * _perlin(X, Y, 33.0, SEED + 63) + 0.6 * _perlin(X, Y, 15.0, SEED + 64), 0.15, 2.2)
        for it in range(26):
            A, zr, s = _aliran(z, E_CELL, A, 90 if it == 0 else 25)
            F = 0.030 * keras * np.minimum(A, 900.0) ** 0.5 * _ss(0.06, 0.25, s)
            z = ((z + F * zr) / (1 + F)).astype(np.float32)
            lap = sum(_geser(z, *d) for d in ((1, 0), (-1, 0), (0, 1), (0, -1))) / 4 - z
            z = z + (0.02 + 0.14 * _ss(0.65, 1.05, s)) * lap        # slopes > ±42 degrees slide
        diff = z - base
        hp = diff - _blur(_blur(diff, 7), 7)                   # remove components > ±70 m
        air = _ss(20.0, 160.0, A) * _ss(0.05, 0.2, sl)
        fan = _blur(_blur(_ss(50.0, 400.0, A).astype(np.float32), 3), 3)
        kipas = np.clip(fan * 3.0, 0, 1) * (1 - _ss(0.16, 0.34, sl)) * _ss(0.02, 0.07, sl)
        return dict(alur=hp.astype(np.float32), air=air.astype(np.float32), kipas=kipas.astype(np.float32))
    d = _cached('erosi', sig, make)
    return {k: Grid(E_HALF, E_CELL, v) for k, v in d.items()}


# ============================================================================== terrain height

# morning sun corridor: the Ka'bah horizon at azimuth 108-134 sets the second of first light (BRIEF 11); relief there is small
SUN_AZ, SUN_R = (106.0, 111.0, 131.0, 136.0), (120.0, 900.0)


class Heights:
    """Terrain height function. main(): modern terrain (Bulbul/Omar hills already cut) + relief; cap(name): old hill."""

    def __init__(self):
        terrain.grid()
        self.M = masks(); self.E = erosion()
        self.z = terrain.grid()[0]; self.caps = terrain.CAPS
        self.old = _dem()
        z, x0, y0, dx = terrain.grid()
        # height above the nearest valley floor (= greybox.city.relief): rocky hill vs valley floor
        lo = self.old.copy()
        for ax in (0, 1):
            b = lo.copy(); s = 1
            for s in (1, 2, 4, 8, 15):
                b = np.minimum(b, np.minimum(np.roll(b, s, axis=ax), np.roll(b, -s, axis=ax)))
            lo = b
        self.rel = self.old - lo
        gy, gx = np.gradient(_blur(self.old, 1), dx); self.slope = np.degrees(np.arctan(np.hypot(gx, gy))).astype(np.float32)
        gy, gx = np.gradient(z, dx); self.slope_m = np.degrees(np.arctan(np.hypot(gx, gy))).astype(np.float32)
        self.curv = (self.old - _blur(self.old, 3)).astype(np.float32)      # + ridge, - hollow (m, ±35 m)

    def fields(self, x, y):
        """Material and relief fields at (x, y): bebas (free: 0 in city footprint, 1 free), slope, rock, talus, sand, water."""
        x = np.asarray(x, float); y = np.asarray(y, float); r = np.hypot(x, y)
        dl, db, dj = (self.M[k].at(x, y, 40.0) for k in ('lama', 'baru', 'jalan'))
        rel = dem_at(self.rel, x, y, False)
        d = np.minimum(dl, db)
        bebas = _ss(1.0, 10.0, d) * _ss(0.5, 5.0, dj) * np.where(r > 3000.0, _ss(28.0, 55.0, rel), 1.0)
        S = dem_at(self.slope, x, y, False)
        n1 = _perlin(x, y, 62.0, SEED + 70); n2 = _perlin(x, y, 23.0, SEED + 71); n3 = _perlin(x, y, 8.5, SEED + 72)
        cv = dem_at(self.curv, x, y, False)
        air = self.E['air'].at(x, y); kipas = self.E['kipas'].at(x, y)
        hill = np.maximum(_ss(9.0, 19.0, S + 3.0 * n2), _ss(14.0, 34.0, rel) * _ss(4.0, 11.0, S))
        # outcrops: steep slopes, ridges and noise bands; hollows and channels = talus
        o = _ss(0.30, 0.62, 0.036 * (S - 14.0) + 0.05 * cv + 0.30 * n1 + 0.26 * n2 + 0.12 * n3 + 0.18 - 0.35 * air)
        batu = hill * o
        talus = hill * (1 - o)
        pasir = np.clip((1 - hill) + 0.75 * air * _ss(26.0, 14.0, S) + kipas * 0.6, 0, 1)
        return dict(r=r, bebas=bebas, S=S, cv=cv, rel=rel, hill=hill, batu=batu, talus=talus, pasir=pasir, air=air, kipas=kipas,
                    d_lama=dl, d_baru=db, d_jalan=dj)

    def relief(self, x, y, h, F):
        """Rock relief (m) above the old DEM; octaves finer than the point spacing h are dropped."""
        def w(lam):
            return np.clip((lam / np.maximum(h, 1e-3) - 2.0) / 1.2, 0, 1)
        hill, batu, talus = F['hill'], F['batu'], F['talus']
        a = self.E['alur'].cubic(x, y); d = 9.0 * np.tanh(a / 9.0) * hill; kecil = np.zeros(x.shape)
        wx = x + 2.4 * _perlin(x, y, 17.0, SEED + 80); wy = y + 2.4 * _perlin(x, y, 17.0, SEED + 81)
        # serrated ridge: large boulders +-55 m only on high hills, strongest on the ridge
        for k, (lam, amp, an) in enumerate(((56.0, 0.115, 1.6), (26.0, 0.14, 1.7), (10.5, 0.17, 1.5), (4.6, 0.20, 1.35), (2.1, 0.20, 1.2))):
            m = (w(lam) > 0) & (batu > 0.02)
            if m.any():
                b, g = _blok(wx[m], wy[m], lam, SEED + 90 + 7 * k, tilt=0.75, ang=0.42 + 0.25 * k, aniso=an)
                e = np.zeros(x.shape); e[m] = (b * 1.25 - 0.22 * g) * amp * lam
                e = e * w(lam) * batu
                if lam > 40.0:
                    e = e * _ss(22.0, 50.0, F['rel']) * _ss(-1.0, 3.0, F['cv'])
                d = d + e
                if lam < 6.0:
                    kecil = kecil + e
        for lam, amp in ((14.0, 0.55), (5.5, 0.26), (2.4, 0.15), (1.1, 0.09)):
            q = 1 - np.abs(_perlin(x, y, lam, SEED + int(lam * 10)))              # scree: sharp rounded mounds in the valleys
            e = (q - 0.62) * amp * w(lam) * (talus + 0.35 * batu); d = d + e
            if lam < 6.0:
                kecil = kecil + e
        d = d + (0.10 * _perlin(x, y, 27.0, SEED + 85) + 0.05 * _perlin(x, y, 7.0, SEED + 86)) * (1 - hill) - 0.02 * (1 - hill)
        # morning sun corridor
        az = np.degrees(np.arctan2(x, y)) % 360.0
        k = _ss(SUN_AZ[0], SUN_AZ[1], az) * (1 - _ss(SUN_AZ[2], SUN_AZ[3], az)) * _ss(SUN_R[0], SUN_R[0] + 30, F['r']) \
            * (1 - _ss(SUN_R[1], SUN_R[1] + 200, F['r']))
        d = d * (1 - 0.8 * k) - 0.25 * k * hill
        # in city footprints (houses, buildings, roads stand on the DEM): only small, slightly protruding stones, never holes
        kecil = np.clip(kecil, -0.08, 0.7) * np.minimum(1.0, 0.25 + 0.15 * F['d_jalan'])
        return d * F['bebas'] + kecil * (1 - F['bebas'])

    def capsum(self, x, y):
        return {k: np.maximum(dem_at(c, x, y, False), 0.0) for k, c in self.caps.items()}

    def main(self, x, y, h, F=None, d=None):
        """(modern z, old-hill z per cap, F, d). Old-hill z = z + cap + relief, dipping below the terrain at its edge."""
        F = F or self.fields(x, y)
        d = self.relief(x, y, h, F) if d is None else d
        bil = dem_at(self.z, x, y, False)
        cub = dem_at(self.z, x, y, True)
        z0 = bil + (cub - bil) * F['bebas'] * F['hill']
        cap = self.capsum(x, y); cs = sum(cap.values())
        # modern ground under the cap: flat/terraced, no natural relief; at the edge (cap < 0.5 m) identical to the natural terrain
        g = _ss(0.6, 7.0, cs)
        graded = 0.12 * _perlin(x, y, 21.0, SEED + 95) + 0.05 * _perlin(x, y, 4.0, SEED + 96) * np.clip(4.0 / np.maximum(h, 0.1) - 1.5, 0, 1)
        zc = {k: z0 + d + c - 0.35 for k, c in cap.items()}
        zm = z0 + d * (1 - g) + graded * g
        for k, c in cap.items():
            zm = np.where(c > 0.35, np.minimum(zm, zc[k] - 0.6 * _ss(0.35, 1.6, c)), zm)
        # below tanah_detail and the courtyard floor (z 0): slightly lower
        near = 1 - _ss(128.0, 176.0, F['r'] + 7.0 * _perlin(x, y, 40.0, SEED + 97))
        flat = bil < 0.25
        zm = np.where(flat, np.minimum(zm, bil - 0.03) * near + zm * (1 - near), zm)
        return zm, zc, F, d


# ============================================================================== multi-level mesh

U = 0.625                      # lattice unit (finest cell, m)
TILE = 80.0                    # tile
T_HALF = 8960.0                # half width of the terrain
LEVELS = [1, 2, 4, 8, 16, 32, 64, 128]     # cell sizes in U units (0.625 ... 80 m)
K_PX = 300.0                   # target cell = nearest camera distance / K_PX (±11 px in 4K 35 mm)


def _tiles(H, half=T_HALF, k_px=K_PX):
    """Cell level per tile (nt, nt): by nearest camera distance while that tile is in frame, coarse in flat valleys."""
    nt = int(round(2 * half / TILE)); c = -half + TILE * (np.arange(nt) + 0.5)
    X, Y = np.meshgrid(c, c); x, y = X.ravel(), Y.ravel()
    z = dem_at(H.old, np.clip(x, -8990, 8990), np.clip(y, -8990, 8990), False)
    best = np.full(x.shape, 1e9); rad = TILE * 0.75 + 12.0
    for t in np.arange(0.0, 80.01, 0.5):
        pos, tgt, lens = camera.at(float(t))
        p = np.array(pos, float); f = np.array(tgt, float) - p; f /= np.linalg.norm(f)
        r = np.cross(f, (0, 0, 1.0)); r /= np.linalg.norm(r); u = np.cross(r, f)
        dx, dy, dz = x - p[0], y - p[1], z - p[2]
        zc = dx * f[0] + dy * f[1] + dz * f[2]; xc = dx * r[0] + dy * r[1] + dz * r[2]; yc = dx * u[0] + dy * u[1] + dz * u[2]
        hx, hy = 18.0 / lens, 10.125 / lens
        vis = (zc > -rad) & (np.abs(xc) < hx * zc + rad * math.hypot(1, hx)) & (np.abs(yc) < hy * zc + rad * math.hypot(1, hy))
        D = np.maximum(np.sqrt(dx * dx + dy * dy + dz * dz) - TILE * 0.6, 40.0) * (lens / 35.0) ** -1
        best = np.where(vis, np.minimum(best, D), best)
    R = np.hypot(x, y)
    cell = np.where(best < 1e8, best / k_px, np.where(R < 1700, 10.0, 40.0))
    F = H.fields(x, y)
    slope = np.maximum(F['S'], np.maximum(dem_at(H.slope, x + 30, y, False), dem_at(H.slope, x - 30, y, False)))
    rock = _ss(6.0, 13.0, slope)
    cell = np.where(rock < 0.05, np.maximum(cell * 3.0, 2.5), cell * (2.2 - 1.2 * rock))
    cell = np.where(R < 95.0, 5.0, cell)                                   # under the open ground and courtyard floor
    lv = np.clip(np.floor(np.log2(np.maximum(cell, U) / U) + 0.35), 0, len(LEVELS) - 1).astype(int).reshape(nt, nt)
    for _ in range(8):                                                      # neighbours differ by at most 2 levels
        P = np.pad(lv, 1, mode='edge')
        m = np.minimum.reduce([P[1:-1, :-2], P[1:-1, 2:], P[:-2, 1:-1], P[2:, 1:-1]]) + 2
        lv = np.minimum(lv, m)
    return lv, nt, half


def lattice(lv, nt, half):
    """Unique points and faces (quads + n-gons at level boundaries, no T-junctions). Returns
    (kx, ky integers in U units from the corner, h per point, loops, loop_start)."""
    N = int(TILE / U); W = nt * N + 1; keys, hs, quads, tl = [], [], [], []
    for L, c in enumerate(LEVELS):
        J, I = np.nonzero(lv == L)
        if not len(I):
            continue
        n = N // c; g = np.arange(n + 1) * c; gx, gy = np.meshgrid(g, g)
        kx = (I * N)[:, None] + gx.ravel()[None]; ky = (J * N)[:, None] + gy.ravel()[None]
        keys.append((ky.astype(np.int64) * W + kx).ravel()); hs.append(np.full(kx.size, c * U))
        a = (np.arange(n)[:, None] * (n + 1) + np.arange(n)[None]).ravel()
        q = np.stack([a, a + 1, a + n + 2, a + n + 1], 1)
        quads.append((L, I, J, n, q))
    K, inv = np.unique(np.concatenate(keys), return_inverse=True)
    h = np.full(len(K), 1e9); np.minimum.at(h, inv, np.concatenate(hs))
    Lq, extra = [], []
    P = np.pad(lv, 1, constant_values=99); off = 0
    for L, I, J, n, q in quads:
        m = (n + 1) ** 2; c = LEVELS[L]
        ids = inv[off:off + len(I) * m].reshape(len(I), m); off += len(I) * m
        fine = {s: P[J + 1 + dj, I + 1 + di] < L for s, dj, di in (('S', -1, 0), ('E', 0, 1), ('N', 1, 0), ('W', 0, -1))}
        full = ids[:, q]                                                    # (tile, cell, 4)
        keep = np.ones((len(I), n * n), bool); col = np.arange(n * n) % n; row = np.arange(n * n) // n
        side = dict(S=row == 0, E=col == n - 1, N=row == n - 1, W=col == 0)
        for s in 'SENW':
            keep &= ~(fine[s][:, None] & side[s][None])
        Lq.append(full[keep])
        for k, cidx in zip(*np.nonzero(~keep)):                             # cells next to a finer tile
            i0, j0 = int(I[k]) * N + int(col[cidx]) * c, int(J[k]) * N + int(row[cidx]) * c
            ring = []
            for s, (ax, ay), (bx, by) in (('S', (0, 0), (1, 0)), ('E', (1, 0), (1, 1)), ('N', (1, 1), (0, 1)), ('W', (0, 1), (0, 0))):
                if fine[s][k] and side[s][cidx]:
                    dj, di = dict(S=(-1, 0), E=(0, 1), N=(1, 0), W=(0, -1))[s]
                    cf = LEVELS[P[J[k] + 1 + dj, I[k] + 1 + di]]; m_ = c // cf
                else:
                    m_ = 1
                for e in range(m_):
                    ring.append((j0 + (ay * (m_ - e) + by * e) * c // m_) * W + i0 + (ax * (m_ - e) + bx * e) * c // m_)
            extra.append(ring)
    Q = np.concatenate(Lq)
    loops, start = [Q.ravel()], [np.arange(len(Q)) * 4]
    if extra:
        flat = np.searchsorted(K, np.concatenate([np.array(r) for r in extra])); ln = np.array([len(r) for r in extra])
        loops.append(flat); start.append(len(Q) * 4 + np.concatenate([[0], np.cumsum(ln)[:-1]]))
    return K % W, K // W, h, np.concatenate(loops).astype(np.int32), np.concatenate(start).astype(np.int32)


def medan_points(H, k_px=K_PX):
    """Terrain mesh points with their heights and fields."""
    lv, nt, half = _tiles(H, k_px=k_px)
    kx, ky, h, loops, start = lattice(lv, nt, half)
    x = -half + kx * U; y = -half + ky * U
    j = 0.27 * h * (np.maximum(np.abs(x), np.abs(y)) < half - 1)            # points jittered randomly: the lattice does not show
    x = x + j * (2 * _hash(kx, ky, SEED + 50) - 1); y = y + j * (2 * _hash(kx, ky, SEED + 51) - 1)
    out = []
    for a in range(0, len(x), 400000):                                      # save memory
        s = slice(a, a + 400000)
        zm, zc, F, _ = H.main(x[s], y[s], h[s])
        out.append((zm, zc, F))
    zm = np.concatenate([o[0] for o in out]); zc = {k: np.concatenate([o[1][k] for o in out]) for k in out[0][1]}
    F = {k: np.concatenate([o[2][k] for o in out]).astype(np.float32) for k in out[0][2]}
    return dict(x=x, y=y, h=h, zm=zm, zc=zc, F=F, loops=loops, start=start, lv=lv)


# ============================================================================== city ground timing

W_HALF, W_CELL = 3200.0, 20.0


def waktu():
    """Film-second grid: 'bersih' (cleared: old houses demolished, citytime.trad_out; 999 if there was never a house) and 'kota'
    (modern city ground in place). Smoothed so that its boundary is not stair-stepped."""
    sig = _sig('source/lib/citytime.py', 'source/greybox/saudi.py', 'source/greybox/city.py', 'source/lib/plan.py',
               'cache/terrain_scene.npz', extra=f'waktu v2 {W_HALF} {W_CELL}')

    def make():
        from greybox import city as C
        G = Grid(W_HALF, W_CELL); X, Y = np.meshgrid(G.c, G.c)
        tb = np.full(X.shape, 80.0, np.float32); tk = np.full(X.shape, 80.0, np.float32)
        for j in range(G.n):
            for i in range(G.n):
                x, y = float(X[j, i]), float(Y[j, i])
                if citytime.trad_in(x, y) < 900:
                    tb[j, i] = min(citytime.trad_out(x, y), 80.0)
                t = C.city_t(x, y)
                tk[j, i] = min(t if t is not None else min(tb[j, i] + 2.5, 69.0), 70.0)
        return dict(bersih=_blur(tb, 1), kota=_blur(tk, 1))
    d = _cached('waktu', sig, make)
    return {k: Grid(W_HALF, W_CELL, v) for k, v in d.items()}


# ============================================================================== materials

def _T(m):
    """detail.materials._T node builder on material m (old nodes removed)."""
    from detail.materials import _T as T
    return T(m)


def _lin(c):
    return tuple(v ** 2.2 for v in c)


def attr(t, nm):
    return t._once('attr_' + nm, lambda: t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name=nm))


def wadi(t, P):
    """Wadi sand and valley soil: (colour, bump height m). Used by the terrain and the tanah_detail edge, so they join.
    Its average is matched to tanah_detail (linear albedo 0.25 / 0.17 / 0.10)."""
    a = t.noise(P, 0.021, detail=4, rough=0.6, dims='2D').outputs[0]          # patches ±50 m
    b = t.noise(P, 0.13, detail=4, rough=0.60, dims='2D').outputs[0]          # patches ±8 m: compact / loose
    c = t.noise(P, 1.3, detail=3, rough=0.6, dims='2D').outputs[0]
    e = t.noise(P, 0.0072, detail=2, rough=0.45, dims='2D').outputs[0]        # noise contour lines = winding footpaths
    col = t.mix(t.ss(a, 0.38, 0.64), _lin((0.545, 0.447, 0.334)), _lin((0.505, 0.415, 0.312)))
    col = t.mix(t.mul(t.ss(b, 0.50, 0.70), 0.40), col, _lin((0.585, 0.482, 0.362)))           # pale loose sand
    col = t.mix(t.mul(t.ss(b, 0.45, 0.30), 0.35), col, _lin((0.465, 0.385, 0.295)))         # gravel and compact soil
    jl = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.add(e, t.mul(b, 0.012)), 0.506)), 0.0085, 0.0035)
    col = t.mix(t.mul(jl, 0.45), col, _lin((0.585, 0.478, 0.362)))                          # trodden compact paths
    col = t.cmul(col, t.mad(c, 0.16, 0.92))
    h = t.add(t.mul(b, 0.055), t.mul(c, 0.014))
    return col, t.mul(h, t.mad(jl, -0.7, 1.0))


def detik(t):
    """Film-second socket: Value node with linear keys 0 -> 80."""
    from lib import era
    ds = t.node('ShaderNodeValue', label='detik').outputs[0]
    for s_ in (0.0, 80.0):
        ds.default_value = s_; ds.keyframe_insert('default_value', frame=era.frame(s_))
    for fc in era._fcurves(t.nt.animation_data.action):
        if fc.data_path.startswith('nodes["%s"]' % ds.node.name):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    return ds


def mat_medan():
    """Rock, talus, sand and city ground in one material. Point attributes: 'jenis' (type: outcrop, talus, sand),
    'kota' (city: old footprint, modern footprint, water), 'waktu' (time: demolition second, modern city second). Value node 'detik' = film second."""
    import bpy
    nm = NAME + '_medan'
    m = bpy.data.materials.get(nm)
    if m is not None:
        return m
    m = bpy.data.materials.new(nm); m.use_nodes = True
    t = _T(m); P = t.Pw()
    jb, jt, jp = t.sep(attr(t, 'jenis').outputs['Vector'])
    kl, kb, air = t.sep(attr(t, 'kota').outputs['Vector'])
    tb, tk, _ = t.sep(attr(t, 'waktu').outputs['Vector'])
    ds = detik(t)
    nL = t.noise(P, 0.017, detail=3, rough=0.55).outputs[0]                    # ±60 m: rock type
    nM = t.noise(P, 0.30, detail=5, rough=0.64).outputs[0]                     # ±3 m
    nS = t.noise(P, 2.1, detail=4, rough=0.66).outputs[0]                      # ±0.5 m
    # gneiss foliation: inclined fibres (strike ±N 25 E, steep dip)
    q = t.v('MULTIPLY', t.v('DOT_PRODUCT', P, (0.86, -0.40, 0.32)), 1.0)
    pxy = t.comb(t.mul(q, 0.55), t.mul(t.v('DOT_PRODUCT', P, (0.42, 0.90, 0.0)), 0.05), t.mul(t.sep(P)[2], 0.10))
    fol = t.noise(pxy, 1.0, detail=4, rough=0.6, dist=0.6).outputs[0]
    # joints: angular blocks ±5 m and ±1.6 m; each cell a randomly tilted plane (facet), gaps open only in some places
    Pj = t.v('ADD', P, t.v('SCALE', t.v('SUBTRACT', t.noise(P, 0.35, detail=3).outputs[1], 0.5), scale=2.6))

    def blok(k, L, miring):
        q_ = t.v('MULTIPLY', Pj, k); c = t.vor(q_, 1.0, 'F1')
        nv = t.v('SUBTRACT', c.outputs['Color'], 0.5)
        h_ = t.mul(t.v('DOT_PRODUCT', t.v('SUBTRACT', q_, c.outputs['Position']), nv), L * miring)
        return h_, t.sep(c.outputs['Color'])[0], q_
    h1, r1a, q1 = blok((0.16, 0.24, 0.30), 4.4, 1.5)
    h2, r2a, q2 = blok((0.50, 0.78, 0.92), 1.4, 1.3)
    buka = t.ss(t.noise(P, 0.09, detail=3, rough=0.6).outputs[0], 0.50, 0.66)
    v1 = t.vor(q1, 1.0, 'DISTANCE_TO_EDGE').outputs['Distance']
    ck = t.mul(t.ss(v1, 0.030, 0.0), buka)
    # ---- outcrops
    f = t.add(t.mul(nM, 0.56), t.mul(fol, 0.30), t.mul(nS, 0.24), t.mul(r1a, 0.09), t.mul(r2a, 0.10), -0.145)
    rk = t.ramp(f, [(0.34, _lin((0.165, 0.140, 0.120))), (0.47, _lin((0.245, 0.208, 0.175))),
                    (0.58, _lin((0.335, 0.285, 0.235))), (0.72, _lin((0.460, 0.395, 0.325)))])
    rk = t.mix(t.mul(t.ss(nL, 0.46, 0.62), 0.55), rk, t.cmul(rk, (1.02, 0.86, 0.74)))        # reddish brown varnish
    rk = t.mix(t.mul(t.ss(nL, 0.46, 0.32), 0.45), rk, t.cmul(rk, (0.88, 0.95, 0.96)))        # greenish grey diorite
    nx, ny, nz = t.sep(t.Nw())
    rk = t.mix(t.mul(t.ss(nz, 0.80, 0.97), t.mad(nM, 0.9, 0.05)), rk, _lin((0.47, 0.395, 0.305)))   # dust on flat faces
    rk = t.mix(t.mul(ck, 0.55), rk, _lin((0.085, 0.072, 0.062)))
    # ---- talus: random boulders in fine scree
    Pt = t.v('ADD', P, t.v('SCALE', t.v('SUBTRACT', t.noise(P, 1.1, detail=2).outputs[1], 0.5), scale=0.7))
    c1 = t.vor(Pt, 0.62, 'F1'); c2 = t.vor(P, 1.9, 'F1')
    r1, g1, _ = t.sep(c1.outputs['Color']); r2, g2, _ = t.sep(c2.outputs['Color'])
    b1 = t.mul(t.ss(c1.outputs['Distance'], 0.46, 0.26), t.m('LESS_THAN', g1, 0.42))
    b2 = t.mul(t.ss(c2.outputs['Distance'], 0.48, 0.28), t.m('LESS_THAN', g2, 0.60))
    tl = t.mix(t.ss(nM, 0.35, 0.65), _lin((0.375, 0.315, 0.250)), _lin((0.470, 0.395, 0.305)))
    tl = t.mix(t.mul(b2, 0.8), tl, t.ramp(r2, [(0.0, _lin((0.20, 0.17, 0.145))), (0.6, _lin((0.31, 0.265, 0.22))), (1.0, _lin((0.47, 0.41, 0.34)))]))
    tl = t.mix(t.mul(b1, 0.9), tl, t.ramp(r1, [(0.0, _lin((0.17, 0.145, 0.125))), (0.7, _lin((0.28, 0.24, 0.20))), (1.0, _lin((0.44, 0.38, 0.315)))]))
    # ---- sand and city ground
    sd, hs = wadi(t, P)
    nr = t.add(t.mul(t.m('SUBTRACT', nM, 0.5), 0.9), t.mul(t.m('SUBTRACT', nS, 0.5), 0.35))
    fb = t.ss(t.add(jb, nr), 0.38, 0.58); fs = t.ss(t.add(jp, t.mul(nr, 0.8)), 0.42, 0.72)
    col = t.mix(fb, tl, rk)
    fs = t.mul(fs, t.mad(fb, -0.75, 1.0))
    col = t.mix(fs, col, sd)
    padat = t.mix(t.ss(nM, 0.32, 0.68), _lin((0.488, 0.401, 0.302)), _lin((0.532, 0.438, 0.328)))
    col = t.mix(t.mul(kl, t.mul(fs, 0.7)), col, padat)
    # ---- cleared ground: pale and dusty, rubble, wheel ruts; then modern city ground (concrete, dusty asphalt)
    ps = t.v('MULTIPLY', P, (1.0, 1.0, 0.0))
    roda = t.noise(t.v('MULTIPLY', t.v('ADD', ps, t.v('SCALE', t.noise(ps, 0.03, detail=2, dims='2D').outputs[1], scale=26.0)),
                                       (0.035, 0.55, 1.0)), 1.0, detail=4, rough=0.6, dims='2D').outputs[0]
    pu = t.vor(t.v('ADD', ps, t.v('SCALE', t.v('SUBTRACT', t.noise(P, 1.7, detail=2).outputs[1], 0.5), scale=0.9)), 1.9, 'F1', dims='2D'); pr, pg, _ = t.sep(pu.outputs['Color'])
    puing = t.mul(t.mul(t.ss(pu.outputs['Distance'], 0.40, 0.20), t.m('LESS_THAN', pg, 0.30)), t.ss(nL, 0.42, 0.56))
    gu = t.mix(t.ss(nM, 0.35, 0.65), _lin((0.50, 0.425, 0.335)), _lin((0.60, 0.525, 0.425)))
    gu = t.mix(t.mul(t.mul(t.ss(roda, 0.55, 0.68), t.ss(nL, 0.58, 0.44)), 0.30), gu, _lin((0.40, 0.335, 0.265)))
    gu = t.mix(t.mul(puing, 0.55), gu, t.ramp(pr, [(0.0, _lin((0.33, 0.30, 0.27))), (0.55, _lin((0.52, 0.47, 0.40))), (1.0, _lin((0.70, 0.66, 0.59)))]))
    fg = t.mul(kl, t.ss(t.m('SUBTRACT', ds, t.add(tb, t.mul(nr, 1.2))), -0.3, 0.5))
    fg = t.mul(fg, t.m('LESS_THAN', tb, 79.0))
    col = t.mix(fg, col, gu)
    ur = t.mix(t.ss(nM, 0.36, 0.66), _lin((0.400, 0.368, 0.325)), _lin((0.480, 0.438, 0.380)))
    ur = t.cmul(ur, t.mad(nL, 0.4, 0.80))
    fu = t.mul(kb, t.ss(t.m('SUBTRACT', ds, t.add(tk, t.mul(nr, 1.5))), 0.0, 1.0))
    fu = t.mul(fu, t.ss(t.add(jb, nr), 0.9, 0.5))
    col = t.mix(fu, col, ur)
    # ---- bump relief
    hr = t.add(t.mul(nM, 0.95), t.mul(nS, 0.24), t.mul(ck, -0.25), t.mul(fol, 0.30), h1, h2)
    ht = t.add(t.mul(nM, 0.35), t.mul(b1, 0.42), t.mul(b2, 0.16), t.mul(nS, 0.06))
    h = t.mixf(fs, t.mixf(fb, ht, hr), hs)
    h = t.mixf(t.m('MAXIMUM', fg, fu), h, t.add(t.mul(nM, 0.05), t.mul(puing, 0.05), t.mul(roda, 0.04)))
    nrm = t.bump(h, 1.0)
    t.out(col, t.mixf(fb, 0.97, t.mad(nS, 0.18, 0.74)), nrm, spec=t.mixf(fb, 0.08, 0.16))   # dust: almost no blue sky sheen
    m.diffuse_color = (*_lin((0.33, 0.28, 0.23)), 1)
    return m


def mat_bongkah():
    """Slope boulders: the same gneiss as the terrain outcrops, per-instance hue, dust on the top side."""
    import bpy
    nm = NAME + '_bongkah'; m = bpy.data.materials.get(nm)
    if m is not None:
        return m
    m = bpy.data.materials.new(nm); m.use_nodes = True; t = _T(m); P = t.jit(t.P(), 9.0); v = t.rnd()
    n1 = t.noise(P, 2.6, detail=4, rough=0.62).outputs[0]; n2 = t.noise(P, 11.0, detail=3, rough=0.6).outputs[0]
    f = t.add(t.mul(n1, 0.72), t.mul(n2, 0.22), t.mul(v, 0.26), -0.10)
    c = t.ramp(f, [(0.32, _lin((0.165, 0.142, 0.122))), (0.48, _lin((0.265, 0.225, 0.188))),
                   (0.62, _lin((0.365, 0.312, 0.256))), (0.78, _lin((0.475, 0.41, 0.335)))])
    nz = t.sep(t.Nw())[2]
    c = t.mix(t.mul(t.ss(nz, 0.72, 0.98), t.mad(n1, 0.7, 0.0)), c, _lin((0.49, 0.415, 0.32)))
    t.out(c, 0.84, t.bump(t.add(t.mul(n1, 0.10), t.mul(n2, 0.03)), 1.0), spec=0.2)
    m.diffuse_color = (*_lin((0.30, 0.255, 0.21)), 1)
    return m


def mat_puing():
    """Demolition rubble: brown wall stone, brick, pale plaster, concrete; per-instance hue."""
    import bpy
    nm = NAME + '_puing'; m = bpy.data.materials.get(nm)
    if m is not None:
        return m
    m = bpy.data.materials.new(nm); m.use_nodes = True; t = _T(m); P = t.jit(t.P(), 9.0); v = t.rnd()
    n1 = t.noise(P, 3.0, detail=4, rough=0.65).outputs[0]
    c = t.ramp(v, [(0.0, _lin((0.33, 0.29, 0.25))), (0.30, _lin((0.47, 0.40, 0.32))), (0.55, _lin((0.56, 0.485, 0.39))),
                   (0.72, _lin((0.50, 0.365, 0.275))), (0.84, _lin((0.70, 0.66, 0.59))), (1.0, _lin((0.56, 0.54, 0.50)))])
    c = t.cmul(c, t.mad(n1, 0.6, 0.82))
    nz = t.sep(t.Nw())[2]
    c = t.mix(t.mul(t.ss(nz, 0.6, 0.98), 0.45), c, _lin((0.55, 0.475, 0.375)))
    t.out(c, 0.93, t.bump(t.mul(n1, 0.07), 1.0), spec=0.1)
    m.diffuse_color = (*_lin((0.50, 0.43, 0.35)), 1)
    return m


# ============================================================================== assemble terrain

def _mesh(name, V, loops, start, attrs, mat, coll, smooth=True):
    import bpy
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', np.round(np.asarray(V, np.float64), 3).astype(np.float32).ravel())
    me.loops.add(len(loops)); me.loops.foreach_set('vertex_index', np.asarray(loops, np.int32))
    me.polygons.add(len(start)); me.polygons.foreach_set('loop_start', np.asarray(start, np.int32))
    me.update(calc_edges=True)
    if smooth:
        me.shade_smooth()
    for nm, A in attrs.items():
        a = me.attributes.new(nm, 'FLOAT_VECTOR', 'POINT')
        a.data.foreach_set('vector', (np.round(np.asarray(A) * 64) / 64).astype(np.float32).ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    return ob


def _subset(loops, start, keep):
    """Selected faces from the loop list: (indices of used points, new loops, new starts)."""
    ln = np.diff(np.append(start, len(loops))); lk = np.repeat(keep, ln)
    L = loops[lk]; used = np.unique(L); S = np.concatenate([[0], np.cumsum(ln[keep])[:-1]])
    return used, np.searchsorted(used, L), S


def sembunyikan(ob):
    """Shared terrain objects (build_animatic) are not rendered anywhere in the film; they stay for other modules."""
    from lib import era
    if ob is None:
        return False
    ad = ob.animation_data
    if ad and ad.action:
        for fc in era._fcurves(ad.action):
            if fc.data_path == 'hide_render':
                for kp in fc.keyframe_points:
                    kp.co.y = 1.0; kp.handle_left.y = 1.0; kp.handle_right.y = 1.0
    ob.hide_render = True; ob.hide_viewport = True
    return True


def build_medan(coll, H):
    """Modern terrain + two old hill caps, replacing medan_dekat, medan_jauh, bukit_bulbul, bukit_omar."""
    import bpy
    from lib import era
    t0 = time.time(); D = medan_points(H); F = D['F']; x, y = D['x'], D['y']
    W = waktu(); r = F['r']
    kl = 1 - _ss(2.0, 13.0, F['d_lama']); kb = 1 - _ss(2.0, 10.0, np.minimum(F['d_baru'], F['d_jalan']))
    kb = np.where(r > M_HALF - 60, 0.6 * (1 - _ss(28.0, 55.0, F['rel'])), kb)          # distant city: valley floor
    wx, wy = x + 9 * _perlin(x, y, 26.0, SEED + 130), y + 9 * _perlin(x, y, 26.0, SEED + 131)
    tb, tk = W['bersih'].at(wx, wy, 80.0), W['kota'].at(wx, wy, 66.0)
    tb = np.where(r < 175.0, np.maximum(tb, 55.4), tb)                  # covered by tanah_detail until 55 s
    attrs = dict(jenis=np.stack([F['batu'], F['talus'], F['pasir']], 1), kota=np.stack([kl, kb, F['air']], 1),
                 waktu=np.stack([tb, tk, 0 * tb], 1))
    mat = mat_medan(); out = {}
    out['medan'] = _mesh('medan_detail', np.stack([x, y, D['zm']], 1), D['loops'], D['start'], attrs, mat, coll)
    ln = np.diff(np.append(D['start'], len(D['loops'])))
    for k in D['zc']:
        old = bpy.data.objects.get('bukit_' + k)
        if old is None:
            continue
        on = D['zc'][k] > D['zm'] + 1e-4
        keep = np.add.reduceat(on[D['loops']], D['start']) > 0
        used, L, S = _subset(D['loops'], D['start'], keep)
        z = np.where(on, D['zc'][k], D['zm'] - 0.4)[used]
        ob = _mesh(f'bukit_{k}_detail', np.stack([x[used], y[used], z], 1), L, S, {a: A[used] for a, A in attrs.items()}, mat, coll)
        era.span(ob, t_out=float(old['t_out']), mode_out='drop', dur_out={'bulbul': 2.0, 'omar': 3.5}.get(k, 2.0), height=70.0)
        out[k] = ob
    for nm in ['medan_dekat', 'medan_jauh', 'lantai_marmer'] + ['bukit_' + k for k in D['zc']]:
        sembunyikan(bpy.data.objects.get(nm))
    tri = int((ln - 2).sum())
    print(f'[terrain_detail] terrain {len(x)} points / {tri} triangles, levels {np.bincount(D["lv"].ravel()).tolist()}, '
          f'{time.time() - t0:.0f} s', flush=True)
    return out


# ============================================================================== Saudi floor (replaces lantai_marmer)

P_HALF, P_CELL = 460.0, 1.0           # floor plan raster, mosque axes (u, v) around plan.MASJID_C
APRON = 13.0                          # floor width outside the buildings (m)
PANEL = 6.0                           # bay laid at once (m)
Z_LANTAI = 0.012                      # above the terrain (0 in the mosque footprint): below the courtyard floor (0.02-0.06) and OSM plazas (0.25)
STEP_H = 2.7                          # height of one retaining wall step


def _uv(x, y):
    r = math.radians(plan.ROT); dx, dy = np.asarray(x) - plan.MASJID_C[0], np.asarray(y) - plan.MASJID_C[1]
    return dx * math.cos(r) + dy * math.sin(r), -dx * math.sin(r) + dy * math.cos(r)


def _xy(u, v):
    r = math.radians(plan.ROT)
    return (plan.MASJID_C[0] + u * math.cos(r) - v * math.sin(r), plan.MASJID_C[1] + u * math.sin(r) + v * math.cos(r))


def _ring_uv(ring):
    a = np.asarray(ring, float); return np.stack(_uv(a[:, 0], a[:, 1]), 1)


def denah_lantai():
    """Stone floor plan on the (u, v) raster: 'isi' (fill degree 0-1, boundary at 0.5), 'tahap' (stage, > 0 first stage), 'waktu'
    and 'waktu2' (second laid, first and second stage), 'jauh' (distance to floor + courtyard, m).
    Fill = mosque footprint + 13 m, and the street between the mosque and the north buildings; not the courtyard (plan.COURT), not OSM plazas."""
    sig = _sig('source/greybox/saudi.py', 'source/lib/plan.py', 'cache/terrain_scene.npz', extra=f'lantai v7 {APRON} {P_HALF}')

    def make():
        from greybox import saudi as S
        G = lambda: Grid(P_HALF, P_CELL)
        r1, r2, r3 = [_ring_uv(r) for r in osm.multipolygon_outers('1472531')[:3]]
        M = plan.MASA; ms = lambda w: _ring_uv([(M['x'] - w / 2, M['y_safa']), (M['x'] + w / 2, M['y_safa']),
                                                (M['x'] + w / 2, M['y_marwah']), (M['x'] - w / 2, M['y_marwah'])])
        O, Cq = plan.OUTER, plan.COURT; box = lambda o: [(o['u0'], o['v0']), (o['u1'], o['v0']), (o['u1'], o['v1']), (o['u0'], o['v1'])]
        P = S.polar()
        gal = [S._pt(th, P.val(th)['o1']) for th in P.ths]                      # outer edge of the first gallery
        g1 = G(); g1.poly(_ring_uv(gal)); g1.poly(ms(M['width_1'])); g1.poly(box(O)); g1.poly(_ring_uv(S._annex()))
        gt = G(); gt.a = g1.a.copy(); gt.poly(r1); gt.poly(ms(M['width_3']))
        nu = G(); nu.poly(r2)
        for r in osm.multipolygon_outers('9331009'):
            nu.poly(_ring_uv(r))
        pl = G(); pl.poly(r2); pl.poly(r3)
        for rid in ('9331006', '9331009'):
            for r in osm.multipolygon_outers(rid):
                pl.poly(_ring_uv(r))
        d1 = _dist(g1.a > 0.5, P_CELL, 60.0); dt = _dist(gt.a > 0.5, P_CELL, 60.0); dn = _dist(nu.a > 0.5, P_CELL, 60.0)
        # OSM plaza cut-out: the floor reaches 1.5 m in under its edge
        dalam = _dist(pl.a < 0.5, P_CELL, 4.0) > 1.6
        X, Y = _xy(*np.meshgrid(gt.c, gt.c)); z = dem_at(terrain.grid()[0], X, Y, False)
        on = (dt < APRON) | ((dt + dn < 62.0) & (dt < 50.0) & (dn < 50.0))
        on &= (z < 4.0)
        isi = _blur(_blur(on.astype(np.float32), 3), 3); isi = np.where(dalam, 0.0, isi)
        U_, V_ = np.meshgrid(gt.c, gt.c)
        isi = np.where((U_ > Cq['u0']) & (U_ < Cq['u1']) & (V_ > Cq['v0']) & (V_ < Cq['v1']), 0.0, isi)
        # timing: follows the first gallery segments (55-57.6 s), the Fahd wing, then the third expansion
        th = (np.degrees(np.arctan2(Y - plan.MASJID_C[1], X - plan.MASJID_C[0])) - S.LO) % 360.0 + S.LO
        k = np.zeros(th.shape)
        for i, (_, a, b) in enumerate(S.SEGS1):
            k = np.where((th >= a) & (th < b), i, k)
        w = np.maximum(55.05, S.T_SEG1 + S.DT_SEG1 * k + 0.7) + 0.9 * np.clip(d1 / APRON, 0, 1)
        kf = (th >= P.kfa) & (th <= P.kfc)
        fahd = plan.FAHD['t0'] + 2.4 + 0.7 * np.clip(dt / APRON, 0, 1)
        utara = plan.NORTH_EXP['t0'] + 1.5 + 1.0 * np.clip((th - 60.0) / 120.0, 0, 1) + 0.4 * np.clip(dt / 40.0, 0, 1)
        timur = plan.MASA['t_wide'] + 1.6 + 0.6 * np.clip(dt / APRON, 0, 1)
        # two stages with a tidy boundary (not a staircase of bays): around the first gallery (55-58 s), then the expansions
        tahap = _blur(_blur(APRON - d1, 2), 2)
        w2 = np.where(kf, fahd, np.where(X > 100.0, timur, utara))
        # 'dalam' (inside) = floor + courtyard: outward distance is measured from here (no steps in the courtyard)
        dl = (isi > 0.5) | ((U_ > Cq['u0'] - 1) & (U_ < Cq['u1'] + 1) & (V_ > Cq['v0'] - 1) & (V_ < Cq['v1'] + 1))
        return dict(isi=isi.astype(np.float32), waktu=w.astype(np.float32), waktu2=w2.astype(np.float32),
                    tahap=tahap.astype(np.float32), jauh=_dist(dl, P_CELL, 40.0))
    d = _cached('lantai', sig, make)
    return {k: Grid(P_HALF, P_CELL, v) for k, v in d.items()}


def _clip(poly, f):
    """Clip a convex polygon [(x, y, a, b, ...)] to f >= 0 (f linear in the point); cut points are flagged."""
    out = []; n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]; a, b = f(p), f(q)
        if a >= 0:
            out.append(p)
        if (a >= 0) != (b >= 0):
            t = a / (a - b); out.append(tuple(pi + (qi - pi) * t for pi, qi in zip(p, q)))
    return out


def _potong(V, k, tanda=1.0):
    """V (N, 3 points, m: u, v, f...): triangles are clipped to all f >= 0 in columns k (a flag negates the last column).
    Returns (list of polygons [(u, v)], boundary segments per column {column: [(a, b)]})."""
    polys, segs = [], {c: [] for c in k}
    for tri in V:
        p = [tuple(q) for q in tri]
        for c in k:
            g = tanda if c == k[-1] else 1.0
            p = _clip(p, lambda q: g * q[c]) if p else p
        if len(p) < 3:
            continue
        polys.append([(q[0], q[1]) for q in p])
        for i in range(len(p)):
            a, b = p[i], p[(i + 1) % len(p)]
            for c in k:
                if abs(a[c]) < 1e-9 and abs(b[c]) < 1e-9 and math.dist(a[:2], b[:2]) > 1e-4:
                    segs[c].append((a[:2], b[:2]))
    return polys, segs


class _Acc:
    """Collector of loose polygons (no shared points; flat shading) with time attributes per face."""

    def __init__(self):
        self.V, self.n, self.t, self.m, self.o = [], [], [], [], []
        self.akhir = 999.0                     # second the next face is removed

    def add(self, pts, t=0.0, m=0):
        self.V.extend(pts); self.n.append(len(pts)); self.t.append(t); self.m.append(m); self.o.append(self.akhir)

    def wall(self, a, b, z0a, z0b, z1a, z1b, t=0.0, m=0):
        self.add([(a[0], a[1], z0a), (b[0], b[1], z0b), (b[0], b[1], z1b), (a[0], a[1], z1a)], t, m)

    def box(self, c, ax, hx, hy, z0, z1, t=0.0, m=0):
        """Box: centre c (x, y), axis direction ax, half sizes hx (along ax), hy."""
        nx, ny = -ax[1], ax[0]
        q = [(c[0] + s * hx * ax[0] + r * hy * nx, c[1] + s * hx * ax[1] + r * hy * ny) for s, r in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            self.wall(q[i], q[(i + 1) % 4], z0, z0, z1, z1, t, m)
        self.add([(p[0], p[1], z1) for p in q], t, m)

    def build(self, name, mats, coll):
        import bpy
        if not self.n:
            return None
        n = np.array(self.n); start = np.concatenate([[0], np.cumsum(n)[:-1]])
        ob = _mesh(name, np.array(self.V), np.arange(len(self.V)), start, {}, mats[0], coll, smooth=False)
        for m in mats[1:]:
            ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index', np.array(self.m, np.int32))
        ob.data.polygons.foreach_set('use_smooth', np.zeros(len(n), bool))
        for nm, A in (('t_in', self.t), ('t_out', self.o)):
            a = ob.data.attributes.new(nm, 'FLOAT', 'FACE'); a.data.foreach_set('value', np.array(A, np.float32))
        return ob


def _muncul(ob):
    """Geometry Nodes: only faces with t_in <= film second < t_out exist (the floor is laid bay by bay)."""
    import bpy
    from lib import era
    nm = NAME + '_muncul'; ng = bpy.data.node_groups.get(nm)
    if ng is None:
        ng = bpy.data.node_groups.new(nm, 'GeometryNodeTree')
        ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        N, L = ng.nodes, ng.links
        gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
        st = N.new('GeometryNodeInputSceneTime'); hasil = []
        for at, op in (('t_in', 'LESS_THAN'), ('t_out', 'GREATER_EQUAL')):
            na = N.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = at
            mt = N.new('ShaderNodeMath'); mt.operation = 'MULTIPLY_ADD'
            L.new(na.outputs['Attribute'], mt.inputs[0]); mt.inputs[1].default_value = era.FPS; mt.inputs[2].default_value = 1.0
            cp = N.new('FunctionNodeCompare'); cp.data_type = 'FLOAT'; cp.operation = op
            L.new(st.outputs['Frame'], cp.inputs[0]); L.new(mt.outputs[0], cp.inputs[1]); hasil.append(cp.outputs['Result'])
        orr = N.new('FunctionNodeBooleanMath'); orr.operation = 'OR'
        L.new(hasil[0], orr.inputs[0]); L.new(hasil[1], orr.inputs[1])
        de = N.new('GeometryNodeDeleteGeometry'); de.domain = 'FACE'
        L.new(gi.outputs['Geometry'], de.inputs['Geometry']); L.new(orr.outputs['Boolean'], de.inputs['Selection'])
        L.new(de.outputs['Geometry'], go.inputs['Geometry'])
    ob.modifiers.new('muncul', 'NODES').node_group = ng


def lantai_saudi(coll, H):
    """Paved stone floor, tidy edge with kerb. Retaining walls up to higher terrain: teras()."""
    from lib import era
    t0 = time.time(); D = denah_lantai(); G = D['isi'].like(D['isi'].a - 0.5); K1 = D['tahap']; C_ = plan.COURT
    zg = lambda x, y: np.maximum(dem_at(H.z, x, y, False), 0.0)
    c = G.c[::2]; U_, V_ = np.meshgrid(c, c); A = np.stack([U_, V_, G.a[::2, ::2], K1.a[::2, ::2]], -1)
    ada = G.a[::2, ::2] > 0; q = ada[:-1, :-1] | ada[1:, :-1] | ada[:-1, 1:] | ada[1:, 1:]
    j, i = np.nonzero(q); Q = np.stack([A[j, i], A[j, i + 1], A[j + 1, i + 1], A[j + 1, i]], 1)      # 2 m cell, 4 points
    acc, ka = _Acc(), _Acc()

    def pasang(W, u, v):
        """Second of the PANEL bay containing (u, v)."""
        p, r = np.floor(np.asarray(u) / PANEL), np.floor(np.asarray(v) / PANEL)
        return W.at((p + 0.5) * PANEL, (r + 0.5) * PANEL) + 0.30 * (_hash(p + 999, r + 999, SEED + 150) - 0.5)

    def tinggi(x, y):
        z = zg(x, y); return z + Z_LANTAI + 0.04 * _ss(0.0, 0.3, z)
    for g, W in ((1.0, D['waktu']), (-1.0, D['waktu2'])):
        f1 = g * Q[..., 3]; penuh = (Q[..., 2] > 0).all(1) & (f1 > 0).all(1)
        P = Q[penuh]; x, y = _xy(P[..., 0], P[..., 1]); z = tinggi(x, y); tq = pasang(W, P[..., 0].mean(1), P[..., 1].mean(1))
        for k in range(len(P)):
            acc.add([(x[k, e], y[k, e], z[k, e]) for e in range(4)], float(tq[k]))
        S = Q[~penuh & (f1 > 0).any(1)]
        polys, segs = _potong(np.concatenate([S[:, [0, 1, 2]], S[:, [0, 2, 3]]]), (2, 3), g)
        for p in polys:
            u, v = np.array([e[0] for e in p]), np.array([e[1] for e in p]); x, y = _xy(u, v)
            acc.add(list(zip(x, y, tinggi(x, y))), float(pasang(W, u.mean(), v.mean())))
        # kerb on the outer edge (not on the courtyard edge, not inside OSM plazas); at the stage boundary only until the second stage
        for kol, SG in segs.items():
            if kol == 3 and g < 0:
                continue
            for p, r in SG:
                mu, mv = (p[0] + r[0]) / 2, (p[1] + r[1]) / 2
                if C_['u0'] - 2 < mu < C_['u1'] + 2 and C_['v0'] - 2 < mv < C_['v1'] + 2:
                    continue
                gu = float(G.at(mu + 1, mv) - G.at(mu - 1, mv)); gv = float(G.at(mu, mv + 1) - G.at(mu, mv - 1))
                if kol == 2 and math.hypot(gu, gv) > 0.75:             # sharp edge = OSM plaza boundary
                    continue
                (xa, ya), (xb, yb) = _xy(*p), _xy(*r); L = math.dist((xa, ya), (xb, yb))
                if L < 0.02:
                    continue
                m = ((xa + xb) / 2, (ya + yb) / 2); zz = float(zg(*m))
                ka.akhir = float(pasang(D['waktu2'], mu, mv)) if kol == 3 else 999.0
                ka.box(m, ((xb - xa) / L, (yb - ya) / L), L / 2 + 0.03, 0.22, zz - 0.5, zz + 0.20, float(pasang(W, mu, mv)) + 0.15)
    for ob in (acc.build('lantai_saudi', [mat_lantai()], coll), ka.build('kansteen_saudi', [mat_penahan()], coll)):
        _muncul(ob); era.span(ob, t_in=54.9, mode_in='pop')
    print(f'[terrain_detail] Saudi floor {len(acc.n)} faces, kerb {len(ka.n)} faces, {time.time() - t0:.0f} s', flush=True)
    return D


# ============================================================================== modern terraces and retaining walls

def teras(coll, H, D):
    """Modern steps at the slope foot: at the edge of the Saudi floor and behind modern city buildings and roads. Each step =
    a flat surface at a fixed elevation with a retaining wall following the terrain contour (fill on top of the terrain, never cutting it)."""
    from lib import era
    t0 = time.time(); W = waktu(); n_all = 0
    zs = lambda x, y: dem_at(H.z, x, y, True)
    groups = {}

    def undak(X, Y, Z, M, step, tfun, mat_top):
        """Point grid X, Y (ny, nx), height Z, boundary field M (> 0 = allowed)."""
        nonlocal n_all
        q = (M[:-1, :-1] > 0) | (M[1:, :-1] > 0) | (M[:-1, 1:] > 0) | (M[1:, 1:] > 0)
        J, I = np.nonzero(q)
        P = np.stack([X, Y, Z, M], -1)
        for j, i in zip(J, I):
            a, b, c, d = (tuple(P[j, i]), tuple(P[j, i + 1]), tuple(P[j + 1, i + 1]), tuple(P[j + 1, i]))
            for tri in ((a, b, c), (a, c, d)):
                lo, hi = min(p[2] for p in tri), max(p[2] for p in tri)
                poly = _clip(list(tri), lambda p: p[3])
                if len(poly) < 3:
                    continue
                for k in range(int(math.floor(lo / step)), int(math.floor(hi / step)) + 1):
                    L = k * step; r = _clip(_clip(poly, lambda p: p[2] - L), lambda p: L + step - p[2])
                    if len(r) < 3:
                        continue
                    t = tfun(r[0][0], r[0][1]); acc = groups.setdefault(round(t * 2) / 2, _Acc()); top = L + step
                    acc.add([(p[0], p[1], top) for p in r], 0.0, mat_top); n_all += 1
                    for e in range(len(r)):
                        p, s = r[e], r[(e + 1) % len(r)]
                        depan = abs(p[2] - L) < 1e-6 and abs(s[2] - L) < 1e-6
                        sisi = abs(p[3]) < 1e-7 and abs(s[3]) < 1e-7
                        if depan or sisi:
                            pr = 0.9 if depan else 0.35                       # parapet
                            acc.wall(p, s, p[2] - 0.8, s[2] - 0.8, top + pr, top + pr, 0.0, 0)

    # 1. Saudi floor edge: two steps at the hill foot
    g = 2.0; c = np.arange(-300.0, 340.0, g); X, Y = np.meshgrid(c + 0.0, c + 60.0)
    u, v = _uv(X, Y); isi = D['isi'].at(u, v) - 0.5
    d_l = D['jauh'].at(u, v, 40.0)
    dj, db = H.M['jalan'].at(X, Y, 40.0), H.M['baru'].at(X, Y, 40.0)
    pl = plaza_mask(); dp = pl.at(u, v, 40.0)
    Z = zs(X, Y)
    M = np.minimum.reduce([d_l - 0.4, 24.0 - d_l, dj - 2.0, dp - 1.0, np.where(db < 40, db, 40.0) - 2.0 + 6.0 * (d_l < 14.0), (Z - 0.45) * 3.0])
    undak(X, Y, np.maximum(Z, 0.02), M, STEP_H, lambda x, y: 57.0 if y < 60 else 67.5, 1)
    # 2. modern city: between the buildings and the rocky slopes
    g = 3.0; R = 1500.0; c = np.arange(-R, R + g, g); X, Y = np.meshgrid(c, c); r = np.hypot(X, Y)
    Z = zs(X, Y); dj, db = H.M['jalan'].at(X, Y, 40.0), H.M['baru'].at(X, Y, 40.0); d = np.minimum(dj, db)
    S = dem_at(H.slope_m, X, Y, False); n = _perlin(X, Y, 70.0, SEED + 161) + 0.5 * _perlin(X, Y, 28.0, SEED + 162)
    M = np.minimum.reduce([dj - 1.5, db - 1.5, 11.0 + 10.0 * n - d, (S - 17.0) * 0.8, (43.0 - S) * 0.8, (n - 0.20) * 12.0,
                           (R - 20 - r) * 0.1, (r - 430.0) * 0.1, d_far(D, X, Y) - 26.0])       # > 430 m: Abu Qubays near the camera at 64.5 s stays natural rock
    M = _blur(M.astype(np.float32), 1)
    undak(X, Y, Z, M, 2.6, lambda x, y: float(np.clip(W['kota'].at(x, y) + 0.4, 56.0, 69.5)), 1)
    mats = [mat_penahan(), mat_teras()]
    for t, acc in sorted(groups.items()):
        ob = acc.build(f'teras_{t:04.1f}', mats, coll)
        zmin = min(p[2] for p in acc.V); ob.data.transform(_tr(-zmin)); ob.location.z = zmin
        era.span(ob, t_in=t, mode_in='rise', dur_in=1.0, height=9.0)
    print(f'[terrain_detail] terraces {n_all} bays, {sum(len(a.n) for a in groups.values())} faces, {len(groups)} objects, '
          f'{time.time() - t0:.0f} s', flush=True)


def _tr(dz):
    from mathutils import Matrix
    return Matrix.Translation((0, 0, dz))


def d_far(D, X, Y):
    u, v = _uv(X, Y)
    return D['jauh'].at(u, v, 40.0)


def plaza_mask():
    """Distance to the OSM plazas and north buildings (u, v raster)."""
    G = Grid(P_HALF, P_CELL)
    for r in osm.multipolygon_outers('1472531')[1:3] + osm.multipolygon_outers('9331006') + osm.multipolygon_outers('9331009'):
        G.poly(_ring_uv(r))
    return G.like(_dist(G.a > 0.5, P_CELL, 40.0))


def mat_lantai():
    """Worn pale marble and granite: 1.2 x 1.2 m bays with grout, grey granite bands every 9.6 m, dust and wear.
    Albedo ±0.45 and roughness 0.45-0.65: bright but not glaring in the afternoon sun."""
    import bpy
    nm = NAME + '_lantai'; m = bpy.data.materials.get(nm)
    if m is not None:
        return m
    m = bpy.data.materials.new(nm); m.use_nodes = True; t = _T(m); P = t.Pw()
    r = math.radians(plan.ROT)
    u = t.v('DOT_PRODUCT', P, (math.cos(r), math.sin(r), 0)); v = t.v('DOT_PRODUCT', P, (-math.sin(r), math.cos(r), 0))
    q = t.comb(u, v, 0.0)
    br = t.brick(q, 1.2, 1.2, 0.012, (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), (0.5, 0.5, 0.5), smooth=0.1, offset=0.0)
    rn = t.sep(br.outputs['Color'])[0]; nat = br.outputs['Factor']; dk = t.near(90.0, 420.0)
    nL = t.noise(P, 0.055, detail=3, rough=0.55, dims='2D').outputs[0]; nM = t.noise(P, 0.6, detail=4, rough=0.6, dims='2D').outputs[0]
    pa = t.white(t.v('SNAP', q, (9.6, 9.6, 1.0))).outputs[0]
    c = t.mix(rn, _lin((0.695, 0.685, 0.655)), _lin((0.755, 0.745, 0.715)))
    c = t.cmul(c, t.mad(pa, 0.09, 0.955))
    gar = lambda w: t.m('LESS_THAN', t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', w, 9.6)), 0.5)), 0.0625)
    c = t.mix(t.mul(t.m('MAXIMUM', gar(u), gar(v)), 0.85), c, _lin((0.545, 0.530, 0.500)))         # granite bands
    c = t.mix(t.mul(t.ss(nL, 0.44, 0.66), 0.45), c, _lin((0.615, 0.565, 0.485)))                    # dust
    c = t.cmul(c, t.mad(nM, 0.16, 0.92))
    c = t.mix(t.mul(t.mul(nat, 0.6), dk), c, _lin((0.42, 0.395, 0.355)))
    h = t.mul(t.mul(nat, dk), -0.004)
    t.out(c, t.mixf(t.ss(nL, 0.4, 0.65), t.mad(nM, 0.15, 0.42), 0.68), t.bump(h, 1.0), spec=0.35)
    m.diffuse_color = (*_lin((0.72, 0.71, 0.68)), 1)
    return m


def mat_penahan():
    """Retaining walls: partly grey sprayed concrete (shotcrete), partly stone; run-off stains, expansion joints every 4 m."""
    import bpy
    nm = NAME + '_penahan'; m = bpy.data.materials.get(nm)
    if m is not None:
        return m
    m = bpy.data.materials.new(nm); m.use_nodes = True; t = _T(m); P = t.Pw()
    q = t.wall_uv(P, t.node('ShaderNodeNewGeometry').outputs['True Normal'])
    nL = t.noise(P, 0.02, detail=2).outputs[0]; nM = t.noise(P, 0.5, detail=4, rough=0.6).outputs[0]
    al = t.noise(t.v('MULTIPLY', q, (1.3, 0.12, 1.0)), 1.0, detail=3, dims='2D').outputs[0]
    br = t.brick(q, 1.1, 0.45, 0.02, _lin((0.36, 0.305, 0.25)), _lin((0.45, 0.39, 0.32)), _lin((0.29, 0.255, 0.22)), smooth=0.3)
    be = t.mix(nM, _lin((0.33, 0.295, 0.255)), _lin((0.43, 0.385, 0.33)))
    c = t.mix(t.ss(nL, 0.47, 0.53), be, br.outputs['Color'])
    c = t.mix(t.mul(t.ss(al, 0.52, 0.72), 0.5), c, _lin((0.30, 0.27, 0.235)))
    u = t.sep(q)[0]
    jn = t.m('LESS_THAN', t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, 4.0)), 0.5)), 0.012)
    c = t.mix(t.mul(jn, 0.6), c, _lin((0.22, 0.205, 0.185)))
    t.out(c, 0.9, t.bump(t.add(t.mul(nM, 0.08), t.mul(jn, -0.05)), 1.0), spec=0.3)
    m.diffuse_color = (*_lin((0.47, 0.44, 0.39)), 1)
    return m


def mat_teras():
    """Flat step surfaces: compact soil, gravel, and some dusty concrete paving."""
    import bpy
    nm = NAME + '_teras'; m = bpy.data.materials.get(nm)
    if m is not None:
        return m
    m = bpy.data.materials.new(nm); m.use_nodes = True; t = _T(m); P = t.Pw()
    nL = t.noise(P, 0.03, detail=3).outputs[0]; nM = t.noise(P, 0.4, detail=4, rough=0.62).outputs[0]
    c = t.mix(t.ss(nM, 0.35, 0.65), _lin((0.44, 0.375, 0.295)), _lin((0.545, 0.47, 0.375)))
    c = t.mix(t.mul(t.ss(nL, 0.50, 0.56), 0.8), c, _lin((0.46, 0.44, 0.405)))
    t.out(c, 0.94, t.bump(t.mul(nM, 0.10), 1.0), spec=0.3)
    m.diffuse_color = (*_lin((0.49, 0.43, 0.345)), 1)
    return m
