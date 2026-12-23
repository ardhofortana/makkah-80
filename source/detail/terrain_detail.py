"""All of the film's ground outside plan.COURT (stage 4: the near ground of act 1; stage 5: hills, valley floor, Saudi floor).
Assembled after the base terrain (build_animatic.terrain_objs) and before the other modules:
`--modules terrain_detail,kaaba,kiswah,early,...`. Parts 1-2 are in this file, parts 3-7 in detail/terrain_hills.py.

1. `tanah_detail`: ground mesh around the Ka'bah, the same surface as `lantai_pasir` (sand floor). Delaunay triangles
   with density by distance to the camera (±5 cm in front of the lens at 0-3 s, up to 3 m at the edge). Procedural
   micro relief 0.5-5.5 cm above the terrain: flat and compact on the tawaf circle and people's paths (greybox.crowd
   PATHS, early lanes), rougher and hummocky (loose sand) at the edge of the open ground, house wall feet and lane
   edges. Point attributes 'injak' (trodden), 'lorong' (outside the 630 open ground: compact lane soil), 'gundukan'
   (loose sand) and 'dekat' (dense 3D gravel) modify a copy of material M('sand') `terrain_detail_tanah` (packed_earth
   colour from detail.materials if present): colour, roughness, extra 2-scale bump (finer where trodden), and the
   density of the material's built-in voronoi gravel is lowered near the camera (3D gravel replaces it).
   Edge (attribute 'tepi', r ±90-150 m, wavy): the colour turns into the same wadi sand as medan_detail, then the
   mesh dives below the terrain and is trimmed; there is no circle. Present from the start, gone at 55 s ('pop'); from
   51.5 s its colour is already wadi sand, so the swap does not show. `lantai_pasir` is hidden.
   Height: z = terrain + 0.5 cm + relief. In the Ottoman mataf ellipse (+0.8 m; courtyard marble floor z 0.02 from
   30.5 s) the peak is <= 0.016 m, elsewhere <= 0.055 m (gravel, second floor, courtyard strip z 0.06): floors that
   appear later cover it without poke-through. Parts with terrain > 0.4 m (southeast hill foot) are removed (terrain rock shows).
2. Gravel (1-5 cm) and stones (5-25 cm, 3% up to 45 cm): points + Geometry Nodes Instance on Points from a shape
   collection (`terrain_detail_bentuk` [shapes], excluded from the view layer): 8 gravel shapes (water-worn round and
   angular), 10 faceted stone shapes, local materials `terrain_detail_batu` (dark) and `terrain_detail_batu_terang`
   (palette colours stone_dark/rock/stone_yellow, random per instance, dust on the top side). Gravel only inside the
   camera frame at 0-3 s and 12.5-16.5 s, dense up to 12 m from the lens then fading out to ±38 m; stones all over the
   open ground, lanes and roads up to r 160 m (sparser on the tawaf circle, more at wall feet). None on the Ka'bah,
   Hijr, Maqam, Zamzam well, early houses (greybox.early layout with the same seed), the Umar-al-Walid wall line, or
   hijaz plots already built. Each point stores 'f_out' (vanish frame); the node deletes the point when the scene
   frame >= f_out. f_out = the courtyard floor covering that point (mataf/second floor/strip at 30.5-30.7 s, Abbasid
   gravel per bay greybox.courtyard.t_gravel), the Abbasid mosque footprint outside the courtyard
   (al-Mansur/al-Mahdi/Ziyadah/Bab Ibrahim), hijaz plots that grow later (+0.5 s, the house rises from below
   ground), at the latest 55 s.
3. `medan_detail`, `bukit_bulbul_detail`, `bukit_omar_detail`: replace medan_dekat, medan_jauh, bukit_bulbul and
   bukit_omar from build_animatic (hidden; the objects remain because other modules read their t_out). Large silhouette
   = DEM; on top of it water channels, jointed outcrops and scree. House, building and road footprints stay = DEM.
4. Boulders (0.5-4.5 m) on slopes r 165-1,300 m, dense on outcrops, talus and channels. Those on the Bulbul/Omar caps
   go into separate objects that sink with their caps. None on hijaz plots already built, OSM buildings or OSM roads.
5. Cleared ground after the old houses are gone (terrain material) and instanced rubble heaps (`puing`, 52-70 s).
6. `lantai_saudi` + `kansteen_saudi` (Saudi floor and kerb): replace lantai_marmer (hidden), laid bay by bay at
   55-57.6 s around the first gallery, then following the Fahd wing and the third expansion.
7. `teras_*`: retaining walls and steps at the foot of the modern slopes.
No vegetation. Deterministic (SEED). Data (c) OpenStreetMap contributors, ODbL.
"""
import math, random, time
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt
from lib import era, geo, plan, terrain, camera, osm
from lib.mats import M, PALETTE
from detail import terrain_hills as TH
from detail.terrain_hills import _hash, _perlin, _ss, _blur

NAME = 'terrain_detail'
SEED = 6302
TAU = 2 * math.pi
T_SAND = 55.0                  # build_animatic: lantai_pasir vanishes, lantai_marmer appears (pop)
R_PATCH = 160.0                # = radius of lantai_pasir
Z0 = 0.005                     # ground above the terrain (base terrain z 0 in the Haram footprint)
Z_CAP_MATAF, Z_CAP = 0.016, 0.055
TEPI = (92.0, 140.0)           # tanah_detail edge: starts turning wadi colour, trimmed (distance + noise, m)
BASE_CUT = 0.4                 # triangles whose terrain is higher than this are removed (terrain rock shows)
K_SPASI, H_MIN, H_MAX = 0.018, 0.05, 3.0   # mesh point spacing = K x distance to camera, clamped
# times the camera is near the ground: 0-3 s (open ground), 12.5-16.5 s (stones and sill, red hem), 27.5-31 s (black cloth)
T_DEKAT = [round(t, 3) for t in np.arange(0.0, 3.01, 0.25)] + [round(t, 3) for t in np.arange(12.5, 16.51, 0.5)]
T_MESH = T_DEKAT + [round(t, 3) for t in np.arange(27.5, 31.01, 0.5)] + [round(t, 3) for t in np.arange(3.5, 11.01, 0.5)]

# gravel 1-5 cm
PEB_RHO, PEB_D0, PEB_D1, PEB_FADE = 110.0, 12.0, 30.0, 38.0     # per m2; dense up to D0, fading, gone at FADE
PEB_SIZE, PEB_POW = (0.012, 0.060), 2.1
# stones 5-25 cm (+ a few 25-45 cm)
STONE_RHO, STONE_SIZE, STONE_POW, ROCK_FRAC, ROCK_SIZE = 0.9, (0.05, 0.25), 2.4, 0.03, (0.25, 0.45)
# slope boulders
BOUL_R, BOUL_SIZE, BOUL_POW, BOUL_STEP = (165.0, 1300.0), (0.5, 4.5), 2.4, 2.0
LOT_M = 3.0                            # boulder clearance to hijaz plots


# ============================================================================== base geometry (noise: terrain_hills)

def _seg_d(px, py, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy + 1e-12), 0.0, 1.0)
    return np.hypot(px - a[0] - t * dx, py - a[1] - t * dy)


def _in_poly(px, py, poly):
    ins = np.zeros(np.shape(px), bool); n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        c = ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-12) + x1)
        ins ^= c
    return ins


def _poly_d(px, py, poly):
    """Distance to a polygon (0 inside)."""
    d = np.full(np.shape(px), np.inf)
    for i in range(len(poly)):
        d = np.minimum(d, _seg_d(px, py, poly[i], poly[(i + 1) % len(poly)]))
    return np.where(_in_poly(px, py, poly), 0.0, d)


def _powerlaw(rng, n, d0, d1, a):
    u = rng.random(n); e = 1.0 - a
    return (d0 ** e + u * (d1 ** e - d0 ** e)) ** (1.0 / e)


class _Raster:
    """Square grid (cell `cell` m, ±half m) for fast point tests. Row j increases with y."""

    def __init__(self, half, cell, fill):
        self.half, self.cell = half, cell
        self.n = int(math.ceil(2 * half / cell))
        self.a = np.full((self.n, self.n), fill, np.float32)
        self.c = -half + cell * (np.arange(self.n) + 0.5)

    def _box(self, xs, ys, g):
        f = lambda v: int(math.floor((v + self.half) / self.cell))
        i0, i1 = max(0, f(min(xs) - g)), min(self.n, f(max(xs) + g) + 1)
        j0, j1 = max(0, f(min(ys) - g)), min(self.n, f(max(ys) + g) + 1)
        return (i0, i1, j0, j1) if i0 < i1 and j0 < j1 else None

    def convex(self, poly, g, val, op):
        """Fill a convex polygon (either winding) enlarged by g m."""
        b = self._box([p[0] for p in poly], [p[1] for p in poly], g)
        if b is None:
            return
        i0, i1, j0, j1 = b
        GX, GY = np.meshgrid(self.c[i0:i1], self.c[j0:j1])
        s = 1.0 if sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                       for i in range(len(poly))) > 0 else -1.0
        m = np.ones(GX.shape, bool)
        for k in range(len(poly)):
            a, c = poly[k], poly[(k + 1) % len(poly)]
            ex, ey = c[0] - a[0], c[1] - a[1]; L = math.hypot(ex, ey) or 1e-9
            m &= s * ((GY - a[1]) * ex - (GX - a[0]) * ey) / L >= -g
        sub = self.a[j0:j1, i0:i1]; sub[m] = op(sub[m], val)

    def polygon(self, poly, val, op):
        b = self._box([p[0] for p in poly], [p[1] for p in poly], 0.0)
        if b is None:
            return
        i0, i1, j0, j1 = b
        GX, GY = np.meshgrid(self.c[i0:i1], self.c[j0:j1])
        m = _in_poly(GX, GY, poly)
        sub = self.a[j0:j1, i0:i1]; sub[m] = op(sub[m], val)

    def segment(self, a, b, r, fn, op=np.maximum):
        """fn(distance) -> value, for cells up to r m from segment a-b."""
        bb = self._box([a[0], b[0]], [a[1], b[1]], r)
        if bb is None:
            return
        i0, i1, j0, j1 = bb
        GX, GY = np.meshgrid(self.c[i0:i1], self.c[j0:j1])
        d = _seg_d(GX, GY, a, b); m = d < r
        sub = self.a[j0:j1, i0:i1]; sub[m] = op(sub[m], fn(d[m]))

    def at(self, x, y, fill=None):
        i = np.floor((np.asarray(x) + self.half) / self.cell).astype(int)
        j = np.floor((np.asarray(y) + self.half) / self.cell).astype(int)
        ok = (i >= 0) & (i < self.n) & (j >= 0) & (j < self.n)
        out = np.full(np.shape(x), self.a[0, 0] if fill is None else fill, np.float32)
        out[ok] = self.a[j[ok], i[ok]]
        return out

    def bilin(self, x, y):
        u = (np.asarray(x) + self.half) / self.cell - 0.5; v = (np.asarray(y) + self.half) / self.cell - 0.5
        i0 = np.clip(np.floor(u).astype(int), 0, self.n - 2); j0 = np.clip(np.floor(v).astype(int), 0, self.n - 2)
        fu = np.clip(u - i0, 0, 1); fv = np.clip(v - j0, 0, 1)
        A = self.a
        return (A[j0, i0] * (1 - fu) * (1 - fv) + A[j0, i0 + 1] * fu * (1 - fv)
                + A[j0 + 1, i0] * (1 - fu) * fv + A[j0 + 1, i0 + 1] * fu * fv)


# ============================================================================== camera

def _cams(times):
    out = []
    for t in times:
        pos, tgt, lens = camera.at(float(t))
        p = np.array(pos, float); f = np.array(tgt, float) - p; f /= np.linalg.norm(f)
        r = np.cross(f, (0.0, 0.0, 1.0)); r /= np.linalg.norm(r); u = np.cross(r, f)
        out.append((p, f, r, u, float(lens)))
    return out


def _dist_cam(x, y, z, cams, chunk=200000):
    d = np.full(len(x), np.inf)
    for s in range(0, len(x), chunk):
        sl = slice(s, s + chunk)
        for p, *_ in cams:
            d[sl] = np.minimum(d[sl], np.sqrt((x[sl] - p[0]) ** 2 + (y[sl] - p[1]) ** 2 + (z[sl] - p[2]) ** 2))
    return d


def _in_frame(x, y, z, cams, m=1.15):
    vis = np.zeros(len(x), bool)
    for p, f, r, u, lens in cams:
        dx, dy, dz = x - p[0], y - p[1], z - p[2]
        zc = dx * f[0] + dy * f[1] + dz * f[2]
        xc = dx * r[0] + dy * r[1] + dz * r[2]; yc = dx * u[0] + dy * u[1] + dz * u[2]
        vis |= (zc > 0.3) & (np.abs(xc) < 18.0 / lens * m * zc) & (np.abs(yc) < 10.125 / lens * m * zc)
    return vis


# ============================================================================== context from other modules

class _Ctx:
    """Layout read from the grey-box modules (without creating objects)."""

    def __init__(self):
        t0 = time.time()
        from greybox import early as E, kaaba as KB, courtyard as HL, crowd as CR
        rng = random.Random(E.SEED)                       # call order same as early.build
        self.E = E
        self.L = E.Layout(rng)
        self.alleys, _ = E._alleys(rng, self.L)
        self.houses = E._pack(rng, self.L, self.alleys)
        self.zones = E._zones()                           # [(plan-local rectangle, second it stands)]
        self.kaaba = KB.plan('zubair')                    # largest footprint (Quraysh + Ibn al-Zubayr's extension)
        self.kaaba_q = KB.plan('quraisy')
        self.hijr = osm.way_xy(315911894)
        mq = osm.way_xy(473301379)
        self.maqam = (sum(p[0] for p in mq) / len(mq), sum(p[1] for p in mq) / len(mq))
        self.zamzam = plan.COURT_BLDG['zamzam']['xy']
        self.paths = list(CR.PATHS)
        self.HL = HL
        self._halaman_table()
        t1 = time.time()
        self._hijaz()
        self.t_layout = (t1 - t0, time.time() - t1)
        self._rasters()

    # ---------------------------------------------------------------- hijaz
    def _hijaz(self):
        from greybox import hijaz as H
        self.H = H
        lots, _, _ = H.plan_city(verbose=False)
        self.lots = []
        for Lt in lots:
            tins = [Lt[g][0] for g in ('low', 'tall') if Lt.get(g)]
            if tins:
                self.lots.append((Lt['corners'], float(min(tins))))

    # ---------------------------------------------------------------- courtyard (floor per bay)
    def _halaman_table(self):
        HL = self.HL
        self.ANG = np.array(HL.angles()); n = len(self.ANG); nr = HL.N_RAD
        tab = np.zeros((n, nr))
        for k in range(n):
            a0 = self.ANG[k]; a1 = self.ANG[(k + 1) % n] + (TAU if k == n - 1 else 0.0)
            ri = (HL.r_ell(HL.R_B, a0), HL.r_ell(HL.R_B, a1)); ro = (HL.r_rect(a0), HL.r_rect(a1))
            for j in range(nr):
                f0, f1 = j / nr, (j + 1) / nr
                rr = lambda i, f: ri[i] + (ro[i] - ri[i]) * f
                cell = [HL.P(rr(0, f0), a0), HL.P(rr(1, f0), a1), HL.P(rr(1, f1), a1), HL.P(rr(0, f1), a0)]
                tab[k, j] = HL.t_gravel(sum(p[0] for p in cell) / 4, sum(p[1] for p in cell) / 4)
        self.gravel_t = tab

    def local_k(self, x, y):
        """Mosque axis coordinates relative to the Ka'bah (greybox.courtyard.Lc)."""
        r = math.radians(plan.ROT)
        return x * math.cos(r) + y * math.sin(r), -x * math.sin(r) + y * math.cos(r)

    @staticmethod
    def _rell(R, phi):
        return 1.0 / np.sqrt((np.cos(phi) / R[0]) ** 2 + (np.sin(phi) / R[1]) ** 2)

    def _rrect(self, phi):
        HL = self.HL; c, s = np.cos(phi), np.sin(phi); out = np.full(np.shape(phi), np.inf)
        with np.errstate(divide='ignore', invalid='ignore'):
            out = np.where(c > 1e-9, np.minimum(out, HL.CU1 / c), out)
            out = np.where(c < -1e-9, np.minimum(out, HL.CU0 / c), out)
            out = np.where(s > 1e-9, np.minimum(out, HL.CV1 / s), out)
            out = np.where(s < -1e-9, np.minimum(out, HL.CV0 / s), out)
        return out

    def in_mataf(self, x, y, grow=0.8):
        u, v = self.local_k(x, y); phi = np.arctan2(v, u)
        R = (self.HL.R_M[0] + grow, self.HL.R_M[1] + grow)
        return np.hypot(u, v) < self._rell(R, phi)

    def t_cover(self, x, y):
        """Second a floor/building covers this point (inf if none before the marble floor at 55 s)."""
        HL = self.HL
        u, v = self.local_k(x, y); rr = np.hypot(u, v); phi = np.arctan2(v, u) % TAU
        n = len(self.ANG)
        k = np.searchsorted(self.ANG, phi, side='right') - 1
        k = np.where(k < 0, n - 1, k)
        a0 = self.ANG[k]; a1 = np.where(k == n - 1, self.ANG[0] + TAU, self.ANG[(k + 1) % n])
        ph2 = np.where(phi < a0, phi + TAU, phi)
        s = np.clip((ph2 - a0) / (a1 - a0), 0, 1)
        ri = self._rell(HL.R_B, a0) * (1 - s) + self._rell(HL.R_B, a1) * s
        ro = self._rrect(a0) * (1 - s) + self._rrect(a1) * s
        j = np.clip(np.floor((rr - ri) / np.maximum(ro - ri, 1e-6) * HL.N_RAD), 0, HL.N_RAD - 1).astype(int)
        court = (u > HL.CU0) & (u < HL.CU1) & (v > HL.CV0) & (v < HL.CV1)
        t = np.where(court, self.gravel_t[k, j], np.inf)
        t = np.where(rr < self._rell(HL.R_B, phi), HL.T_OTT + 0.2, t)
        t = np.where(rr < self._rell(HL.R_P, phi), HL.T_OTT + 0.1, t)
        t = np.where(rr < self._rell(HL.R_M, phi), HL.T_OTT, t)
        # Abbasid mosque footprint outside the courtyard: vanishes when that part stands
        ux, vx = self._to_local(x, y)
        tz = np.full(np.shape(x), np.inf)
        for (u0, u1, v0, v1), tt in self.zones:
            m = (ux > u0) & (ux < u1) & (vx > v0) & (vx < v1)
            tz = np.where(m, np.minimum(tz, tt), tz)
        return np.where(court, t, np.minimum(t, tz))

    @staticmethod
    def _to_local(x, y):
        r = math.radians(plan.ROT); dx = x - plan.MASJID_C[0]; dy = y - plan.MASJID_C[1]
        return dx * math.cos(r) + dy * math.sin(r), -dx * math.sin(r) + dy * math.cos(r)

    # ---------------------------------------------------------------- raster
    def _rasters(self):
        E, L = self.E, self.L
        # early houses and hijaz plots already standing at 0 s (occupancy without margin, for sand mounds)
        self.occ = _Raster(R_PATCH + 6, 0.25, 0.0)
        self.house_m = _Raster(R_PATCH + 6, 0.25, 0.0)     # house + 0.45 m (stone points rejected)
        for h in self.houses:
            self.occ.convex(h['poly'], 0.0, 1.0, np.maximum)
            self.house_m.convex(h['poly'], 0.45, 1.0, np.maximum)
        self.lot_t = _Raster(R_PATCH + 6, 0.25, 999.0)     # second a hijaz plot stands (min), + 0.45 m
        self.lot_far = _Raster(BOUL_R[1] + 20, 1.0, 999.0)  # same for boulders, + LOT_M
        for corners, tin in self.lots:
            cx = sum(p[0] for p in corners) / 4; cy = sum(p[1] for p in corners) / 4
            r = math.hypot(cx, cy)
            if r < R_PATCH + 30:
                self.lot_t.convex(corners, 0.45, tin, np.minimum)
                if tin <= 0:
                    self.occ.convex(corners, 0.0, 1.0, np.maximum)
            if BOUL_R[0] - 40 < r < BOUL_R[1] + 40:
                self.lot_far.convex(corners, LOT_M, tin, np.minimum)
        self.occ_b = _Raster(R_PATCH + 6, 0.25, 0.0); self.occ_b.a = _blur(self.occ.a, 4)   # ±1 m
        # early lanes: 1 at the centreline, 0 at the walls
        self.alley = _Raster(R_PATCH + 6, 0.25, 0.0)
        for pts, w in self.alleys:
            for a, b in zip(pts[:-1], pts[1:]):
                self.alley.segment(a, b, w / 2 + 0.3, lambda d, w=w: 1.0 - _ss(0.15 * w, 0.5 * w, d))

    # ---------------------------------------------------------------- scatter point rejection test
    def blocked(self, x, y, rad):
        """True if the point (with object radius rad) falls on the Ka'bah, Hijr, Maqam, Zamzam, a house, the enclosure wall."""
        bad = _poly_d(x, y, self.kaaba) < 0.5 + rad
        bad |= _poly_d(x, y, self.hijr) < 0.4 + rad
        bad |= np.hypot(x - self.maqam[0], y - self.maqam[1]) < 1.3 + rad
        bad |= np.hypot(x - self.zamzam[0], y - self.zamzam[1]) < 2.0 + rad
        bad |= self.house_m.at(x, y, 0.0) > 0.5
        th = np.arctan2(y, x) - math.radians(plan.ROT); r = np.hypot(x, y)
        for key in ('umar', 'utsman', 'zubair', 'walid'):
            half = (self.E.UMAR_WALL['th'] if key == 'umar' else 0.8) / 2 + 0.25
            bad |= np.abs(r - self.L.r_wall(key, th)) < half + rad
        return bad

    def f_out(self, x, y):
        """Vanish frame of each near scatter point; -1 = reject (hijaz plot standing from the start)."""
        t = np.minimum(self.t_cover(x, y), T_SAND)
        tl = self.lot_t.at(x, y, 999.0)
        t = np.where(tl < 900, np.minimum(t, tl + 0.5), t)
        f = 1 + np.round(t * era.FPS)
        return np.where(tl <= 0, -1.0, f)


# ============================================================================== ground fields (attributes + relief)

def _fields(ctx, x, y):
    """Ground attributes at points (x, y): injak (trodden), lorong (lane), gundukan (mound), bank (wall foot)."""
    L = ctx.L
    r = np.hypot(x, y); th = np.arctan2(y, x) - math.radians(plan.ROT)
    rc = L.r_court(th)
    lorong = 0.65 * _ss(rc - 2.0, rc + 6.0, r)
    # tawaf circle: from the Ka'bah/Hijr wall outward, ending at the circle's edge (greybox.crowd R_TAWAF at 0 s: 17.5 m)
    dk = np.minimum(_poly_d(x, y, ctx.kaaba_q), _poly_d(x, y, ctx.hijr))
    tawaf = (1.0 - _ss(14.5, 21.0, r)) * _ss(0.2, 1.4, dk)
    # open-ground paths to the lanes (bearings greybox.crowd.PATHS) and lane centrelines
    path = np.zeros_like(x)
    for b in ctx.paths:
        a = math.radians(b); ux, uy = math.sin(a), math.cos(a)
        d = _seg_d(x, y, (14 * ux, 14 * uy), (48 * ux, 48 * uy))
        path = np.maximum(path, (1.0 - _ss(0.9, 2.6, d)) * (1.0 - _ss(40.0, 52.0, r)))
    alley = ctx.alley.bilin(x, y)
    nz = 0.5 + 0.5 * _perlin(x, y, 9.0, SEED + 1)
    injak = np.clip(np.maximum.reduce([tawaf, 0.8 * path, 0.7 * alley]) * (0.75 + 0.5 * nz), 0, 1)
    # loose sand mounds: house wall feet, open ground edge, wind channels in little-trodden parts
    occ = ctx.occ.at(x, y, 0.0); ob = ctx.occ_b.bilin(x, y)
    bank = _ss(0.02, 0.45, ob) * (occ < 0.5)
    edge = _ss(rc - 5.0, rc - 0.5, r) * (1.0 - lorong * 0.5)
    drift = _ss(0.15, 0.6, _perlin(x, y, 6.5, SEED + 2)) * (0.6 + 0.4 * lorong)
    gund = np.clip(np.maximum.reduce([bank, 0.55 * edge, 0.6 * drift]) * (1.0 - 0.85 * injak), 0, 1)
    return dict(injak=injak, lorong=lorong, gund=gund, bank=bank)


def _relief(ctx, x, y, h, F):
    """Relief (m) above the terrain; octaves finer than 3x the mesh point spacing are dropped (h = point spacing)."""
    def w(lam):
        return np.clip((lam / np.maximum(h, 1e-3) - 2.5) / 1.5, 0, 1)
    loose = 1.0 - F['injak']
    micro = np.zeros_like(x)
    for k, (lam, amp) in enumerate(((3.1, 0.45), (1.2, 0.30), (0.45, 0.17), (0.17, 0.08))):
        micro += amp * w(lam) * _perlin(x, y, lam, SEED + 10 + k)
    A = 0.005 + 0.011 * loose                                    # 5-16 mm
    z = A * np.clip(0.5 + 0.55 * micro, 0, 1)
    z += 0.022 * F['gund'] * np.clip(0.55 + 0.6 * _perlin(x, y, 1.7, SEED + 20) * w(1.7), 0, 1)
    z += 0.018 * F['bank']
    cap = np.where(ctx.in_mataf(x, y), Z_CAP_MATAF, Z_CAP) - Z0
    z = cap - np.logaddexp(0.0, (cap - z) / 0.002) * 0.002       # soft clamp from above
    return Z0 + np.maximum(z, 0.0)


# ============================================================================== ground mesh

def _patch_points(cams):
    """Delaunay points: jittered nested grid (spacing 5 cm x 2^L), each level used where the target spacing
    K x camera-distance falls in [s, 2s). Only grid blocks close enough to the camera are evaluated."""
    rng = np.random.default_rng(SEED)
    camp = np.array([c[0] for c in cams])
    levels = [H_MIN * 2 ** L for L in range(7)]
    X, Y, Hs = [], [], []
    for L, s in enumerate(levels):
        last = L == len(levels) - 1
        Dhi = (2 * s) / K_SPASI
        B = 32 * s
        nb = int(math.ceil(2 * R_PATCH / B))
        bc = -R_PATCH + B * (np.arange(nb) + 0.5)
        BX, BY = np.meshgrid(bc, bc); BX = BX.ravel(); BY = BY.ravel()
        keep = np.hypot(BX, BY) < R_PATCH + B
        if not last:
            dmin = np.full(BX.shape, np.inf)
            for p in camp:
                dmin = np.minimum(dmin, np.sqrt((BX - p[0]) ** 2 + (BY - p[1]) ** 2 + p[2] ** 2))
            keep &= dmin < Dhi + B * 0.75
        BX, BY = BX[keep], BY[keep]
        if not len(BX):
            continue
        g = s * (np.arange(32) - 15.5)
        GX, GY = np.meshgrid(g, g)
        px = (BX[:, None] + GX.ravel()[None, :]).ravel(); py = (BY[:, None] + GY.ravel()[None, :]).ravel()
        px = px + rng.uniform(-0.35, 0.35, px.shape) * s; py = py + rng.uniform(-0.35, 0.35, py.shape) * s
        ok = np.hypot(px, py) < R_PATCH - 0.4 * s
        px, py = px[ok], py[ok]
        D = _dist_cam(px, py, np.zeros_like(px), cams)
        hh = np.clip(K_SPASI * D, H_MIN, H_MAX)
        sel = ((hh >= s) | (L == 0)) & ((hh < 2 * s) | last)
        X.append(px[sel]); Y.append(py[sel]); Hs.append(hh[sel])
    n_edge = int(TAU * R_PATCH / 1.0)
    a = TAU * np.arange(n_edge) / n_edge
    X.append(R_PATCH * np.cos(a)); Y.append(R_PATCH * np.sin(a)); Hs.append(np.full(n_edge, 1.0))
    return np.concatenate(X), np.concatenate(Y), np.concatenate(Hs)


class _Surf:
    """Base terrain surface (medan_dekat mesh and hill caps) via raycast, same as the render tessellation."""

    def __init__(self):
        dg = bpy.context.evaluated_depsgraph_get()
        self.trees = {}
        for nm in ('medan_dekat', 'bukit_bulbul', 'bukit_omar'):
            ob = bpy.data.objects.get(nm)
            if ob is not None:
                self.trees[nm] = (BVHTree.FromObject(ob, dg), ob.matrix_world.copy())

    def hit(self, x, y, names=None):
        """(z, normal, name) of the highest surface; z = nan if nothing is hit."""
        n = len(x); Z = np.full(n, np.nan); N = np.zeros((n, 3)); W = np.empty(n, object)
        down = Vector((0, 0, -1))
        for nm, (tr, mw) in self.trees.items():
            if names and nm not in names:
                continue
            inv = mw.inverted()
            for i in range(n):
                o = inv @ Vector((float(x[i]), float(y[i]), 3000.0))
                loc, nrm, _, _ = tr.ray_cast(o, (inv.to_3x3() @ down).normalized())
                if loc is not None:
                    wl = mw @ loc
                    if not (wl.z <= Z[i]):
                        Z[i] = wl.z; N[i] = (mw.to_3x3() @ nrm).normalized(); W[i] = nm
        return Z, N, W


def _patch(ctx, coll, surf):
    cams = _cams(T_MESH)
    X, Y, Hs = _patch_points(cams)
    t0 = time.time()
    res = delaunay_2d_cdt([Vector((float(a), float(b))) for a, b in zip(X, Y)], [], [], 0, 1e-6, True)
    V2 = np.array([v[:2] for v in res[0]], float)
    T = np.array(res[2], np.int32)
    # point spacing for output vertices (original index; merged vertices use the first one)
    hv = np.full(len(V2), 1.0)
    for i, orig in enumerate(res[3]):
        if orig:
            hv[i] = Hs[orig[0]]
    x, y = V2[:, 0], V2[:, 1]
    base = terrain.height(x, y)
    near = (base > 1e-4) | (terrain.height(x + 10, y) > 1e-4) | (terrain.height(x - 10, y) > 1e-4) \
        | (terrain.height(x, y + 10) > 1e-4) | (terrain.height(x, y - 10) > 1e-4)
    if near.any() and 'medan_dekat' in surf.trees:
        zt, _, _ = surf.hit(x[near], y[near], ('medan_dekat',))
        base[near] = np.where(np.isnan(zt), base[near], zt)
    F = _fields(ctx, x, y)
    F['dekat'] = _peb_fade(x, y, np.zeros_like(x), _cams(T_DEKAT))
    z = base + _relief(ctx, x, y, hv, F)
    keep = ~np.all(base[T] > BASE_CUT, axis=1)
    T = T[keep]
    full = (np.stack([x, y, z], 1).astype(np.float32), T.copy())      # intact surface: scattered stones stay in place
    # irregular edge: r 125-150 m sinks below medan_detail (z -3 cm) and is trimmed; there is no circle
    q = np.hypot(x, y) + 15.0 * _perlin(x, y, 70.0, SEED + 143) + 11.0 * _perlin(x, y, 37.0, SEED + 140) \
        + 5.0 * _perlin(x, y, 12.0, SEED + 141) \
        + 1.5 * _perlin(x, y, 4.0, SEED + 142)
    r_ = np.hypot(x, y); q = q + 40.0 * _ss(145.0, 157.0, r_)        # always trimmed before the mesh edge (r 160)
    z = z + (np.minimum(base, z) - 0.08 - z) * _ss(TEPI[1] - 6.0, TEPI[1], q)
    F['tepi'] = _ss(TEPI[0], TEPI[1] - 6.0, q) * _ss(82.0, 100.0, r_)
    T = T[~np.all(q[T] > TEPI[1] + 0.5, axis=1)]
    used = np.zeros(len(x), bool); used[T.ravel()] = True
    remap = -np.ones(len(x), np.int64); remap[used] = np.arange(used.sum())
    T = remap[T].astype(np.int32)
    V = np.stack([x, y, z], 1)[used].astype(np.float32)
    me = bpy.data.meshes.new('tanah_detail')
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(T.size); me.loops.foreach_set('vertex_index', T.ravel())
    me.polygons.add(len(T)); me.polygons.foreach_set('loop_start', (np.arange(len(T)) * 3).astype(np.int32))
    me.update(calc_edges=True)
    if hasattr(me, 'shade_smooth'):
        me.shade_smooth()
    else:
        me.polygons.foreach_set('use_smooth', np.ones(len(T), bool))
    for nm, key in (('injak', 'injak'), ('lorong', 'lorong'), ('gundukan', 'gund'), ('dekat', 'dekat'), ('tepi', 'tepi')):
        a = me.attributes.new(nm, 'FLOAT', 'POINT'); a.data.foreach_set('value', F[key][used].astype(np.float32))
    me.materials.append(_mat_tanah())
    ob = bpy.data.objects.new('tanah_detail', me)
    coll.objects.link(ob)
    era.span(ob, t_out=T_SAND, mode_out='pop')
    return ob, full, (len(V), len(T)), time.time() - t0


def _hide_lantai_pasir():
    """lantai_pasir (build_animatic) = the same surface; tanah_detail replaces it for the whole sand period."""
    lp = bpy.data.objects.get('lantai_pasir')
    if lp is None:
        return False
    era._key(lp, 'hide_render', None, 0.0, True, 'CONSTANT')
    era._key(lp, 'hide_render', None, T_SAND - 1.0 / era.FPS, True, 'CONSTANT')
    lp.hide_viewport = True
    return True


# ============================================================================== materials

def _F(name):
    try:
        from detail import materials as dm
    except Exception:
        return None
    try:
        return dm.F(name) if hasattr(dm, 'F') else None
    except Exception:
        return None


def _sock(socks, name, typ):
    for s in socks:
        if s.name == name and s.type == typ:
            return s
    return socks[name]


def _mat_tanah():
    """Copy of M('sand') with colour and roughness driven by point attributes: 'lorong' -> compact lane soil colour
    (packed_earth), 'injak' -> slightly darker and smoother, 'gundukan' -> loose sand, lighter and rougher."""
    src = M('sand')
    m = src.copy(); m.name = NAME + '_tanah'
    nt = m.node_tree; N, Lk = nt.nodes, nt.links
    b = next((n for n in N if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None:
        return m
    sand = PALETTE['sand'][0]; pe = (0.50, 0.41, 0.30)
    fpe = _F('packed_earth')
    if fpe is not None and src.get('makkah_final'):
        pe = tuple(c ** (1 / 2.2) for c in fpe.diffuse_color[:3])
    k_lor = tuple((p / s) ** 2.2 for p, s in zip(pe, sand))

    def attr(nm):
        a = N.new('ShaderNodeAttribute'); a.attribute_type = 'GEOMETRY'; a.attribute_name = nm
        return a.outputs['Fac']

    ci = b.inputs['Base Color']
    if ci.is_linked:
        col = ci.links[0].from_socket
    else:
        rgb = N.new('ShaderNodeRGB'); rgb.outputs[0].default_value = ci.default_value; col = rgb.outputs[0]
    for nm, k in (('lorong', k_lor), ('injak', (0.93, 0.92, 0.91)), ('gundukan', (1.07, 1.055, 1.03))):
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        Lk.new(attr(nm), mx.inputs['Factor'])
        Lk.new(col, _sock(mx.inputs, 'A', 'RGBA'))
        _sock(mx.inputs, 'B', 'RGBA').default_value = (*k, 1.0)
        col = _sock(mx.outputs, 'Result', 'RGBA')
    Lk.new(col, ci)
    ri = b.inputs['Roughness']
    if ri.is_linked:
        rs = ri.links[0].from_socket
    else:
        v = N.new('ShaderNodeValue'); v.outputs[0].default_value = ri.default_value; rs = v.outputs[0]
    m1 = N.new('ShaderNodeMath'); m1.operation = 'MULTIPLY_ADD'
    Lk.new(attr('gundukan'), m1.inputs[0]); m1.inputs[1].default_value = 0.04; Lk.new(rs, m1.inputs[2])
    m2 = N.new('ShaderNodeMath'); m2.operation = 'MULTIPLY_ADD'; m2.use_clamp = True
    Lk.new(attr('injak'), m2.inputs[0]); m2.inputs[1].default_value = -0.05; Lk.new(m1.outputs[0], m2.inputs[2])
    Lk.new(m2.outputs[0], ri)
    # the sand material's bump gravel (voronoi cell holds a stone if random < density) is reduced where 3D gravel is dense
    for n in list(N):
        if n.type == 'MATH' and n.operation == 'LESS_THAN' and not n.inputs[1].is_linked \
                and 0.02 < n.inputs[1].default_value < 0.5:
            den = n.inputs[1].default_value
            k = N.new('ShaderNodeMath'); k.operation = 'MULTIPLY_ADD'
            Lk.new(attr('dekat'), k.inputs[0]); k.inputs[1].default_value = -0.8 * den; k.inputs[2].default_value = den
            Lk.new(k.outputs[0], n.inputs[1])
    # extra relief through bump (the mataf ellipse only gives 1 cm of geometric relief): tread waves 0.2-1.5 m,
    # stronger in loose sand; plus light-dark mottling ±2 m on the tawaf circle
    tc = N.new('ShaderNodeTexCoord')
    nzs = []
    for sc, det in ((0.7, 3.0), (2.6, 3.0)):
        nz = N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = sc; nz.inputs['Detail'].default_value = det
        if hasattr(nz, 'noise_dimensions'):
            nz.noise_dimensions = '2D'
        Lk.new(tc.outputs['Object'], nz.inputs['Vector']); nzs.append(nz.outputs['Fac'])
    h = N.new('ShaderNodeMath'); h.operation = 'MULTIPLY_ADD'
    Lk.new(nzs[1], h.inputs[0]); h.inputs[1].default_value = 0.45; Lk.new(nzs[0], h.inputs[2])
    loose = N.new('ShaderNodeMath'); loose.operation = 'MULTIPLY_ADD'
    Lk.new(attr('injak'), loose.inputs[0]); loose.inputs[1].default_value = -0.5; loose.inputs[2].default_value = 1.0
    hh = N.new('ShaderNodeMath'); hh.operation = 'MULTIPLY'
    Lk.new(h.outputs[0], hh.inputs[0]); Lk.new(loose.outputs[0], hh.inputs[1])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1.0; bp.inputs['Distance'].default_value = 0.008
    Lk.new(hh.outputs[0], bp.inputs['Height'])
    ni = b.inputs['Normal']
    if ni.is_linked:
        Lk.new(ni.links[0].from_socket, bp.inputs['Normal'])
    Lk.new(bp.outputs['Normal'], ni)
    mt = N.new('ShaderNodeMapRange'); mt.inputs['From Min'].default_value = 0.3; mt.inputs['From Max'].default_value = 0.7
    mt.inputs['To Min'].default_value = 1.04; mt.inputs['To Max'].default_value = 0.93
    Lk.new(nzs[0], mt.inputs['Value'])
    mm = N.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; Lk.new(attr('injak'), mm.inputs[0]); mm.inputs[1].default_value = 1.0
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    Lk.new(mm.outputs[0], mix.inputs['Factor'])
    Lk.new(ci.links[0].from_socket, _sock(mix.inputs, 'A', 'RGBA'))
    cmb = N.new('ShaderNodeCombineXYZ')
    for i in range(3):
        Lk.new(mt.outputs['Result'], cmb.inputs[i])
    Lk.new(cmb.outputs[0], _sock(mix.inputs, 'B', 'RGBA'))
    # to the edge: the same wadi sand colour as medan_detail (terrain_hills.wadi), so there is no boundary
    from detail.materials import _T
    t = _T.__new__(_T); t.mat, t.nt, t.L, t._c = m, nt, Lk, {}
    wd, _ = TH.wadi(t, t.Pw())
    # 51.5-54.5 s the whole ground turns that colour: when tanah_detail vanishes (55 s) the terrain below is the same
    te = t.m('MAXIMUM', attr('tepi'), t.ss(TH.detik(t), 51.5, 54.5))
    Lk.new(t.mix(te, _sock(mix.outputs, 'Result', 'RGBA'), wd), ci)
    sp = b.inputs['Specular IOR Level']                    # blue sky sheen also matches the terrain (0.08)
    Lk.new(t.mixf(te, sp.default_value, 0.08), sp)
    return m


def _mat_batu(name, stops, rough=(0.68, 0.9), speck=0.5):
    """Loose stones/gravel: per-instance colour (Object Info Random -> palette colour stops), grain mottling and speckles
    ('salt and pepper' diorite), sand dust on the top face and low down near the sand line, thin desert varnish sheen.
    Object coordinates (shapes of size 1), so the pattern follows the stone size."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, Lk = nt.nodes, nt.links; N.clear()
    lin = lambda c: tuple(v ** 2.2 for v in c)
    oi = N.new('ShaderNodeObjectInfo'); tc = N.new('ShaderNodeTexCoord')
    ramp = N.new('ShaderNodeValToRGB'); cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*lin(stops[0][1]), 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*lin(stops[-1][1]), 1)
    for p, c in stops[1:-1]:
        e = cr.elements.new(p); e.color = (*lin(c), 1)
    Lk.new(oi.outputs['Random'], ramp.inputs[0])
    # shift the pattern per instance
    off = N.new('ShaderNodeVectorMath'); off.operation = 'MULTIPLY_ADD'
    Lk.new(tc.outputs['Object'], off.inputs[0]); off.inputs[1].default_value = (1.0, 1.0, 1.0)
    rv = N.new('ShaderNodeCombineXYZ'); mr0 = N.new('ShaderNodeMath'); mr0.operation = 'MULTIPLY'
    Lk.new(oi.outputs['Random'], mr0.inputs[0]); mr0.inputs[1].default_value = 37.0
    for i in range(3):
        Lk.new(mr0.outputs[0], rv.inputs[i])
    Lk.new(rv.outputs[0], off.inputs[2])
    P = off.outputs[0]

    def noise(scale, detail):
        n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
        Lk.new(P, n.inputs['Vector']); return n.outputs['Fac']

    def rng_(v, a, b, c, d):
        r = N.new('ShaderNodeMapRange'); r.inputs['From Min'].default_value = a; r.inputs['From Max'].default_value = b
        r.inputs['To Min'].default_value = c; r.inputs['To Max'].default_value = d; Lk.new(v, r.inputs['Value'])
        return r.outputs['Result']

    def cmul(col, f):
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
        Lk.new(col, _sock(mx.inputs, 'A', 'RGBA'))
        cb = N.new('ShaderNodeCombineXYZ')
        for i in range(3):
            Lk.new(f, cb.inputs[i])
        Lk.new(cb.outputs[0], _sock(mx.inputs, 'B', 'RGBA'))
        return _sock(mx.outputs, 'Result', 'RGBA')

    def mixc(fac, a, bcol):
        mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; Lk.new(fac, mx.inputs['Factor'])
        Lk.new(a, _sock(mx.inputs, 'A', 'RGBA')); _sock(mx.inputs, 'B', 'RGBA').default_value = (*lin(bcol), 1)
        return _sock(mx.outputs, 'Result', 'RGBA')
    nA = noise(2.2, 3.0); nB = noise(9.0, 2.0); nS = noise(60.0, 1.0)
    col = cmul(ramp.outputs['Color'], rng_(nA, 0.3, 0.7, 0.82, 1.12))
    col = cmul(col, rng_(nS, 0.35, 0.65, 1.0 - 0.35 * speck, 1.0 + 0.25 * speck))      # mineral grains
    gn = N.new('ShaderNodeNewGeometry'); sep = N.new('ShaderNodeSeparateXYZ'); Lk.new(gn.outputs['Normal'], sep.inputs[0])
    so = N.new('ShaderNodeSeparateXYZ'); Lk.new(tc.outputs['Object'], so.inputs[0])
    top = rng_(sep.outputs['Z'], 0.6, 0.97, 0.0, 0.45)
    low = rng_(so.outputs['Z'], -0.25, 0.05, 0.55, 0.0)                                  # dusty lower part
    dust = N.new('ShaderNodeMath'); dust.operation = 'MAXIMUM'; dust.use_clamp = True
    Lk.new(top, dust.inputs[0]); Lk.new(low, dust.inputs[1])
    dm = N.new('ShaderNodeMath'); dm.operation = 'MULTIPLY'; Lk.new(dust.outputs[0], dm.inputs[0])
    Lk.new(rng_(nB, 0.3, 0.7, 0.6, 1.2), dm.inputs[1])
    col = mixc(dm.outputs[0], col, PALETTE['sand'][0])
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    Lk.new(col, bsdf.inputs['Base Color'])
    rr = rng_(nB, 0.25, 0.75, rough[0], rough[1])
    rd = N.new('ShaderNodeMath'); rd.operation = 'MAXIMUM'; Lk.new(rr, rd.inputs[0]); Lk.new(rng_(dm.outputs[0], 0, 1, 0, 0.95), rd.inputs[1])
    Lk.new(rd.outputs[0], bsdf.inputs['Roughness'])
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.45
    hgt = N.new('ShaderNodeMath'); hgt.operation = 'MULTIPLY_ADD'
    Lk.new(nB, hgt.inputs[0]); hgt.inputs[1].default_value = 0.6; Lk.new(nS, hgt.inputs[2])
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.25; bump.inputs['Distance'].default_value = 0.02
    Lk.new(hgt.outputs[0], bump.inputs['Height']); Lk.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    out = N.new('ShaderNodeOutputMaterial'); Lk.new(bsdf.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*lin(stops[len(stops) // 2][1]), 1)
    return m


def _mat_batu_gelap():
    """Local diorite and granodiorite (BRIEF 6): greenish grey to dark, weathered brown; rock/stone_dark palette."""
    return _mat_batu(NAME + '_batu', [(0.0, PALETTE['stone_dark'][0]), (0.3, (0.30, 0.30, 0.27)),
                                      (0.55, PALETTE['rock'][0]), (0.75, (0.40, 0.33, 0.26)), (1.0, (0.46, 0.43, 0.38))])


def _mat_batu_terang():
    """Light gravel/stones: yellow-reddish Shumaysi (palette stone_yellow), cream, reddish, a little quartz."""
    return _mat_batu(NAME + '_batu_terang', [(0.0, PALETTE['stone_yellow'][0]), (0.3, (0.64, 0.58, 0.49)),
                                             (0.55, (0.50, 0.37, 0.27)), (0.8, (0.47, 0.45, 0.41)),
                                             (1.0, (0.63, 0.60, 0.54))], rough=(0.72, 0.92), speck=0.3)


# ============================================================================== stone shapes (instance prototypes)

def _shape(name, rng, subdiv, lobes, cuts, aniso, mat, coll):
    """Irregular stone from an icosphere: low-frequency bumps, flattened, plane-cut facets (edges rounded by
    smooth shading). Largest dimension 1 (instance scale = size in metres), box centre at the origin."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    co = np.array([v.co[:] for v in bm.verts]); n = co / np.linalg.norm(co, axis=1)[:, None]
    r = np.ones(len(co))
    for amp, freq in lobes:
        d = rng.normal(size=3); d /= np.linalg.norm(d)
        r += amp * np.cos(freq * (n @ d) + rng.uniform(0, TAU))
    co = n * r[:, None] * np.array(aniso)
    for _ in range(cuts):
        d = rng.normal(size=3); d[2] *= 0.6; d /= np.linalg.norm(d)
        p = co @ d; off = np.quantile(p, rng.uniform(0.72, 0.9))
        co -= np.maximum(p - off, 0)[:, None] * d[None, :] * 0.93
    zl = co[:, 2].min(); zcut = zl + 0.18 * (co[:, 2].max() - zl)       # fairly flat base (buried)
    co[:, 2] = np.where(co[:, 2] < zcut, zcut - (zcut - co[:, 2]) * 0.3, co[:, 2])
    lo, hi = co.min(0), co.max(0); co -= (lo + hi) / 2; co /= (hi - lo).max()
    for v, c in zip(bm.verts, co):
        v.co = c
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if hasattr(me, 'shade_smooth'):
        me.shade_smooth()
    else:
        for p in me.polygons:
            p.use_smooth = True
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    return ob, float(co[:, 2].min()), float(co[:, 2].max())


def _proto_colls(coll, scene):
    pc = bpy.data.collections.new(NAME + '_bentuk'); coll.children.link(pc)
    subs = {}
    for k in ('kerikil', 'batu', 'bongkah', 'puing'):
        c = bpy.data.collections.new(f'{NAME}_bentuk_{k}'); pc.children.link(c); subs[k] = c

    def find(lc):
        if lc.collection == pc:
            return lc
        for ch in lc.children:
            f = find(ch)
            if f:
                return f
        return None
    for vl in scene.view_layers:
        lc = find(vl.layer_collection)
        if lc:
            lc.exclude = True
    return subs


def _make_protos(subs):
    rng = np.random.default_rng(SEED + 7)
    rock = TH.mat_bongkah(); dark = _mat_batu_gelap(); light = _mat_batu_terang()
    P = {'kerikil': [], 'batu': [], 'bongkah': [], 'puing': []}
    # gravel: 5 diorite (2 water-worn, 3 angular), 3 light (1 water-worn, 2 angular); wadi gravel is mostly angular
    for i in range(8):
        rounded = i in (0, 1, 5)
        P['kerikil'].append(_shape(f'{NAME}_kerikil_{i:02d}', rng, 3,
                                   [(0.10, 1.5), (0.06, 2.5)] if rounded else [(0.12, 1.5), (0.08, 3.0)],
                                   0 if rounded else int(rng.integers(2, 5)),
                                   (1.0, rng.uniform(0.7, 0.95), rng.uniform(0.5, 0.75)),
                                   dark if i < 5 else light, subs['kerikil']))
    # stones: 8 faceted diorite, 2 light (Shumaysi)
    for i in range(10):
        P['batu'].append(_shape(f'{NAME}_batu_{i:02d}', rng, 4, [(0.12, 1.4), (0.08, 2.6), (0.03, 5.0)],
                                int(rng.integers(3, 6)), (1.0, rng.uniform(0.65, 0.95), rng.uniform(0.5, 0.8)),
                                dark if i < 8 else light, subs['batu']))
    # boulders: 6 shapes, rougher
    for i in range(6):
        P['bongkah'].append(_shape(f'{NAME}_bongkah_{i:02d}', rng, 4, [(0.14, 1.3), (0.10, 2.4), (0.05, 4.5)],
                                   int(rng.integers(4, 8)), (1.0, rng.uniform(0.7, 0.95), rng.uniform(0.55, 0.85)),
                                   rock, subs['bongkah']))
    # demolition rubble (52-70 s): wall stones and plaster fragments, angular
    puing = TH.mat_puing()
    for i in range(6):
        P['puing'].append(_shape(f'{NAME}_puing_{i:02d}', rng, 3, [(0.10, 1.6), (0.05, 3.5)], int(rng.integers(6, 10)),
                                 (1.0, rng.uniform(0.6, 0.9), rng.uniform(0.35, 0.75)), puing, subs['puing']))
    return P


# ============================================================================== Geometry Nodes scatter

def _tree(proto_coll):
    """Node tree per shape collection (the collection is set on the Collection Info node, not via a modifier input)."""
    nm = NAME + '_tabur_' + proto_coll.name.split('_')[-1]
    ng = bpy.data.node_groups.get(nm)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(nm, 'GeometryNodeTree')
    it = ng.interface
    it.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    it.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')

    def named(name, typ):
        n = N.new('GeometryNodeInputNamedAttribute'); n.data_type = typ; n.inputs['Name'].default_value = name
        return n.outputs['Attribute']
    st = N.new('GeometryNodeInputSceneTime')
    cmp = N.new('FunctionNodeCompare'); cmp.data_type = 'FLOAT'; cmp.operation = 'GREATER_EQUAL'
    L.new(st.outputs['Frame'], cmp.inputs[0]); L.new(named('f_out', 'FLOAT'), cmp.inputs[1])
    # f_in (rubble only): absent before that frame; a missing attribute reads as 0
    cm2 = N.new('FunctionNodeCompare'); cm2.data_type = 'FLOAT'; cm2.operation = 'LESS_THAN'
    L.new(st.outputs['Frame'], cm2.inputs[0]); L.new(named('f_in', 'FLOAT'), cm2.inputs[1])
    orr = N.new('FunctionNodeBooleanMath'); orr.operation = 'OR'
    L.new(cmp.outputs['Result'], orr.inputs[0]); L.new(cm2.outputs['Result'], orr.inputs[1])
    de = N.new('GeometryNodeDeleteGeometry'); de.domain = 'POINT'
    L.new(gi.outputs['Geometry'], de.inputs['Geometry']); L.new(orr.outputs['Boolean'], de.inputs['Selection'])
    ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    ci.inputs['Collection'].default_value = proto_coll
    io = N.new('GeometryNodeInstanceOnPoints')
    L.new(de.outputs['Geometry'], io.inputs['Points']); L.new(ci.outputs['Instances'], io.inputs['Instance'])
    io.inputs['Pick Instance'].default_value = True
    L.new(named('jenis', 'INT'), io.inputs['Instance Index'])
    e2r = N.new('FunctionNodeEulerToRotation'); L.new(named('rot', 'FLOAT_VECTOR'), e2r.inputs[0])
    L.new(e2r.outputs[0], io.inputs['Rotation'])
    L.new(named('skala', 'FLOAT_VECTOR'), io.inputs['Scale'])
    L.new(io.outputs['Instances'], go.inputs['Geometry'])
    return ng


def _scatter_obj(name, coll, proto_coll, P, jenis, rot, skala, f_out, f_in=None):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(P)); me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel())
    for nm, typ, arr in (('jenis', 'INT', jenis), ('rot', 'FLOAT_VECTOR', rot), ('skala', 'FLOAT_VECTOR', skala),
                         ('f_out', 'FLOAT', f_out)) + ((('f_in', 'FLOAT', f_in),) if f_in is not None else ()):
        a = me.attributes.new(nm, typ, 'POINT')
        if typ == 'FLOAT_VECTOR':
            a.data.foreach_set('vector', np.asarray(arr, np.float32).ravel())
        elif typ == 'INT':
            a.data.foreach_set('value', np.asarray(arr, np.int32))
        else:
            a.data.foreach_set('value', np.asarray(arr, np.float32))
    me.update()
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    mod = ob.modifiers.new('tabur', 'NODES'); mod.node_group = _tree(proto_coll)
    return ob


def _ray_patch(bvh, x, y):
    z = np.full(len(x), np.nan); down = Vector((0, 0, -1))
    for i in range(len(x)):
        loc, _, _, _ = bvh.ray_cast(Vector((float(x[i]), float(y[i]), 50.0)), down)
        if loc is not None:
            z[i] = loc.z
    return z


def _place(rng, protos, idx, size, flat, bury, zsurf, tilt):
    """Scale, rotation, centre z for instances: shape base buried `bury` x height below the surface."""
    n = len(idx)
    sx = size * rng.uniform(0.85, 1.15, n); sy = size * flat[0]; sz = size * flat[1]
    zlo = np.array([protos[i][1] for i in idx]); zhi = np.array([protos[i][2] for i in idx])
    z = zsurf - bury * (zhi - zlo) * sz - zlo * sz
    rot = np.stack([rng.uniform(-tilt, tilt, n), rng.uniform(-tilt, tilt, n), rng.uniform(0, TAU, n)], 1)
    return np.stack([sx, sy, sz], 1), rot, z


def _peb_fade(x, y, z, cams):
    """Gravel instance probability (0-1) by distance to the near camera and its frame. Also stored on the ground as
    attribute 'dekat': the sand material's bump gravel is reduced where 3D gravel is dense (seamless handover)."""
    D = _dist_cam(x, y, z, cams)
    p = np.where(D < PEB_D0, 1.0, (PEB_D0 / np.maximum(D, 1e-3)) ** 1.5) * (1.0 - _ss(PEB_D1, PEB_FADE, D))
    return p * _in_frame(x, y, z, cams)


def _scatter_near(ctx, coll, subs, protos, bvh):
    """Gravel in front of the lens and stones over the whole ground."""
    rng = np.random.default_rng(SEED + 3)
    cams = _cams(T_DEKAT)
    camp = np.array([c[0] for c in cams])
    out = {}
    # ---- gravel
    x0, x1 = camp[:, 0].min() - PEB_FADE, camp[:, 0].max() + PEB_FADE
    y0, y1 = camp[:, 1].min() - PEB_FADE, camp[:, 1].max() + PEB_FADE
    n = rng.poisson((x1 - x0) * (y1 - y0) * PEB_RHO)
    x = rng.uniform(x0, x1, n); y = rng.uniform(y0, y1, n)
    ok = (rng.random(n) < _peb_fade(x, y, np.zeros(n), cams)) & (np.hypot(x, y) < R_PATCH - 1)
    x, y = x[ok], y[ok]
    F = _fields(ctx, x, y)
    cl = np.clip(0.5 + 0.6 * _perlin(x, y, 2.3, SEED + 31) + 0.35 * _perlin(x, y, 0.7, SEED + 32), 0, 1)
    keep = rng.random(len(x)) < (1.0 - 0.55 * F['injak']) * (1.0 - 0.6 * F['gund']) * (1.0 - 0.15 * F['lorong']) \
        * (0.15 + 1.25 * cl)
    x, y = x[keep], y[keep]
    size = _powerlaw(rng, len(x), *PEB_SIZE, PEB_POW)
    keep = ~ctx.blocked(x, y, size / 2)
    x, y, size = x[keep], y[keep], size[keep]
    f = ctx.f_out(x, y); keep = f > 0
    x, y, size, f = x[keep], y[keep], size[keep], f[keep]
    zs = _ray_patch(bvh, x, y); keep = ~np.isnan(zs)
    x, y, size, f, zs = x[keep], y[keep], size[keep], f[keep], zs[keep]
    m = len(x)
    idx = np.where(rng.random(m) < 0.85, rng.integers(0, 5, m), rng.integers(5, 8, m))
    flat = (rng.uniform(0.7, 1.0, m), rng.uniform(0.6, 0.95, m))
    sk, rot, z = _place(rng, protos['kerikil'], idx, size, flat, rng.uniform(0.3, 0.5, m), zs, 0.25)
    out['kerikil'] = _scatter_obj('kerikil_detail', coll, subs['kerikil'], np.stack([x, y, z], 1), idx, rot, sk, f)
    n_peb = m
    # ---- stones
    A = np.pi * R_PATCH ** 2
    n = rng.poisson(A * STONE_RHO * 2.0)
    rr = R_PATCH * np.sqrt(rng.random(n)); aa = rng.uniform(0, TAU, n)
    x = rr * np.cos(aa); y = rr * np.sin(aa)
    F = _fields(ctx, x, y)
    cl = 0.5 + 0.5 * _perlin(x, y, 7.0, SEED + 30)
    r = np.hypot(x, y)
    base = np.where(r < 112, 1.0, 0.4) * (0.35 + 1.3 * cl)
    dens = base * (1.0 - 0.7 * F['injak']) * (1.0 + 0.8 * F['bank']) * (1.0 - 0.35 * F['gund'] * (1 - F['bank']))
    D = _dist_cam(x, y, np.zeros(n), cams)
    dens *= 1.0 + 0.8 * (1.0 - _ss(8.0, 30.0, D))
    keep = rng.random(n) < dens * 0.5
    x, y = x[keep], y[keep]
    m = len(x)
    rockish = rng.random(m) < ROCK_FRAC
    size = np.where(rockish, _powerlaw(rng, m, *ROCK_SIZE, 2.0), _powerlaw(rng, m, *STONE_SIZE, STONE_POW))
    keep = ~ctx.blocked(x, y, size / 2)
    x, y, size = x[keep], y[keep], size[keep]
    f = ctx.f_out(x, y); keep = f > 0
    x, y, size, f = x[keep], y[keep], size[keep], f[keep]
    zs = _ray_patch(bvh, x, y); keep = ~np.isnan(zs)
    x, y, size, f, zs = x[keep], y[keep], size[keep], f[keep], zs[keep]
    m = len(x)
    idx = np.where(rng.random(m) < 0.85, rng.integers(0, 8, m), rng.integers(8, 10, m))
    flat = (rng.uniform(0.65, 1.0, m), rng.uniform(0.55, 0.9, m))
    sk, rot, z = _place(rng, protos['batu'], idx, size, flat, rng.uniform(0.25, 0.45, m), zs, 0.2)
    out['batu'] = _scatter_obj('batu_detail', coll, subs['batu'], np.stack([x, y, z], 1), idx, rot, sk, f)
    for ob in out.values():
        era.span(ob, t_out=T_SAND, mode_out='pop')
    return out, n_peb, m


# ============================================================================== slope boulders

def _boulders(ctx, coll, subs, protos, H):
    """Granite boulders on slopes: dense below outcrops and in channels, sparse on sand. Height and slope from
    terrain_hills.Heights (same as medan_detail)."""
    rng = np.random.default_rng(SEED + 5)
    s = BOUL_STEP; g = np.arange(-BOUL_R[1], BOUL_R[1] + s, s)
    X, Y = np.meshgrid(g, g); x = X.ravel() + rng.uniform(-0.5, 0.5, X.size) * s
    y = Y.ravel() + rng.uniform(-0.5, 0.5, X.size) * s
    r = np.hypot(x, y); ok = (r > BOUL_R[0]) & (r < BOUL_R[1]); x, y, r = x[ok], y[ok], r[ok]
    F = H.fields(x, y)
    cl = 0.5 + 0.5 * _perlin(x, y, 38.0, SEED + 40) + 0.35 * _perlin(x, y, 11.0, SEED + 41)
    dens = F['hill'] * (0.030 * F['batu'] + 0.050 * F['talus'] + 0.05 * F['air']) * np.clip(0.15 + 1.4 * cl, 0, 2.2)
    dens += 0.004 * _ss(0.0, 0.5, F['kipas']) + 0.0006 * (1 - F['hill'])
    dens *= np.minimum(1.0, 520.0 / r) ** 1.5
    keep = rng.random(len(x)) < dens * s * s
    keep &= (F['d_baru'] > 3.0) & (F['d_jalan'] > 1.5)
    x, y = x[keep], y[keep]
    tl = ctx.lot_far.at(x, y, 999.0); keep = tl > 0
    x, y, tl = x[keep], y[keep], tl[keep]
    size = _powerlaw(rng, len(x), *BOUL_SIZE, BOUL_POW)
    far = np.minimum(1.0, 420.0 / np.hypot(x, y))                      # far: only those still visible
    keep = size > 0.5 / far * 0.8
    x, y, tl, size = x[keep], y[keep], tl[keep], size[keep]; m = len(x)
    t = np.where(tl < 900, tl + 0.5, 999.0)
    f = np.where(t < 900, 1 + np.round(t * era.FPS), 1e6)
    e = 1.0; h = np.full(m, 1.25); F = H.fields(x, y)
    zm, zc, _, _ = H.main(x, y, h, F)
    who = np.zeros(m, int); zs = zm.copy(); names = sorted(zc)
    for k, nm in enumerate(names):
        up = (zc[nm] > zs) & (H.capsum(x, y)[nm] > 0.6); who[up] = k + 1; zs = np.where(up, zc[nm], zs)
    zo = lambda a, b: dem_old(H, a, b)
    gx = (zo(x + e * 3, y) - zo(x - e * 3, y)) / (6 * e); gy = (zo(x, y + e * 3) - zo(x, y - e * 3)) / (6 * e)
    idx = rng.integers(0, len(protos['bongkah']), m)
    flat = (rng.uniform(0.7, 1.0, m), rng.uniform(0.5, 0.85, m))
    sk, rot, z = _place(rng, protos['bongkah'], idx, size, flat, rng.uniform(0.28, 0.45, m), zs, 0.0)
    up = Vector((0, 0, 1))
    for i in range(m):                                                  # tilted to follow the slope (halfway)
        nv = Vector((-gx[i], -gy[i], 1.0)).normalized()
        q = up.rotation_difference(nv.lerp(up, 0.5).normalized())
        e_ = (q.to_matrix() @ Matrix.Rotation(rot[i, 2], 3, 'Z')).to_euler('XYZ')
        rot[i] = (e_.x, e_.y, e_.z)
    out = {}
    from greybox.hijaz import CAP_DEFAULT, CAP_DROP_H
    for k, key in enumerate(['medan'] + names):
        ii = np.nonzero(who == k)[0]
        if not len(ii):
            continue
        ob = _scatter_obj(f'bongkah_{key}', coll, subs['bongkah'], np.stack([x[ii], y[ii], z[ii]], 1), idx[ii],
                          rot[ii], sk[ii], f[ii])
        if key == 'medan':
            era.span(ob)
        else:
            cap = bpy.data.objects.get('bukit_' + key)
            t_out, dur = CAP_DEFAULT.get(key, (999.0, 1.0))
            if cap is not None and 0 < cap.get('t_out', 999) < 900:
                t_out = float(cap['t_out'])
            era.span(ob, t_out=t_out, mode_out='drop', dur_out=dur, height=CAP_DROP_H)
        out[key] = (ob, len(ii))
    return out


def _puing(coll, subs, protos, H, D):
    """Rubble heaps on cleared ground: appear after the house at that point is gone (citytime.trad_out), hauled away
    before a floor, plaza or modern city covers them."""
    rng = np.random.default_rng(SEED + 9); W = TH.waktu(); n = 5200
    a = rng.uniform(0, TAU, n); r = np.sqrt(rng.uniform(95.0 ** 2, 620.0 ** 2, n)); x, y = r * np.cos(a), r * np.sin(a)
    tb = W['bersih'].at(x, y, 80.0); dl = H.M['lama'].at(x, y, 40.0)
    ok = (tb < 68.0) & (dl < 2.0) & (rng.random(n) < np.minimum(1.0, 300.0 / r) ** 1.3 * 0.62)
    x, y, tb, r = x[ok], y[ok], tb[ok], r[ok]
    X, Y, S, Zp, FI, FO = [], [], [], [], [], []
    u, v = TH._uv(x, y); isi, tl = D['isi'].at(u, v), np.where(D['tahap'].at(u, v) > 0, D['waktu'].at(u, v, 99.0), D['waktu2'].at(u, v, 99.0)); tk = W['kota'].at(x, y, 70.0)
    plz = TH.plaza_mask().at(u, v, 40.0) < 4.0
    for i in range(len(x)):
        R = 1.6 + 6.0 * rng.random() ** 1.6; hh = R * rng.uniform(0.14, 0.30); m = int(rng.uniform(11, 17) * R)
        q = rng.uniform(0, TAU, m); rr = R * rng.power(1.5, m) * np.where(rng.random(m) < 0.12, 2.2, 1.0)      # 12% strewn about
        el = rng.uniform(0.55, 1.0); b = rng.uniform(0, TAU)
        px, py = rr * np.cos(q), rr * np.sin(q) * el
        X.append(x[i] + px * math.cos(b) - py * math.sin(b)); Y.append(y[i] + px * math.sin(b) + py * math.cos(b))
        S.append(np.maximum(_powerlaw(rng, m, 0.18, 1.1, 2.2), 0.0012 * r[i]) * (1.15 - 0.4 * rr / R))
        Zp.append(hh * np.clip(1 - rr / R, 0, 1) ** 1.2 * rng.uniform(0.6, 1.0, m))
        t1 = min(tl[i] - 0.15 if isi[i] > 0.4 else 99.0, 60.8 if plz[i] and x[i] < 0 else 99.0, 66.6 if plz[i] else 99.0, tk[i] + 0.3)
        FI.append(np.full(m, 1 + round((tb[i] + 0.35) * era.FPS))); FO.append(np.full(m, 1 + round(max(t1, tb[i] + 0.5) * era.FPS)))
    if not X:
        return 0
    X, Y, S, Zp, FI, FO = map(np.concatenate, (X, Y, S, Zp, FI, FO)); m = len(X)
    zs = H.main(X, Y, np.full(m, 2.5))[0]; idx = rng.integers(0, len(protos['puing']), m)
    sk, rot, z = _place(rng, protos['puing'], idx, S, (rng.uniform(0.7, 1.0, m), rng.uniform(0.6, 1.0, m)), 0.3, np.maximum(zs, 0.0) + Zp, 0.55)
    ob = _scatter_obj('puing', coll, subs['puing'], np.stack([X, Y, z], 1), idx, rot, sk, FO, FI)
    era.span(ob, t_in=50.0, mode_in='pop', t_out=71.0, mode_out='pop')
    return m


def dem_old(H, x, y):
    return TH.dem_at(H.old, x, y, False)


# ============================================================================== build

def build(scene):
    t0 = time.time()
    coll = geo.coll(NAME)
    ctx = _Ctx()
    t1 = time.time()
    surf = _Surf()
    patch, (V, T), n_patch, t_dt = _patch(ctx, coll, surf)
    del surf
    hid = _hide_lantai_pasir()
    t2 = time.time()
    subs = _proto_colls(coll, scene)
    protos = _make_protos(subs)
    bvh = BVHTree.FromPolygons(V.tolist(), T.tolist())
    near, n_peb, n_stone = _scatter_near(ctx, coll, subs, protos, bvh)
    del bvh
    t3 = time.time()
    H = TH.Heights()
    TH.build_medan(coll, H)
    D = TH.lantai_saudi(coll, H)
    TH.teras(coll, H, D)
    t4 = time.time()
    bould = _boulders(ctx, coll, subs, protos, H)
    n_pu = _puing(coll, subs, protos, H, D)
    t5 = time.time()
    nb = ', '.join(f'{k} {n}' for k, (_, n) in bould.items())
    print(f'[terrain_detail] ground {n_patch[0]} points / {n_patch[1]} triangles; gravel {n_peb}, stones {n_stone}, '
          f'boulders {nb}, rubble {n_pu}; lantai_pasir hidden={hid}; time: early layout {ctx.t_layout[0]:.0f} + hijaz '
          f'{ctx.t_layout[1]:.0f} + raster {t1 - t0 - sum(ctx.t_layout):.0f}, ground {t2 - t1:.0f} (delaunay '
          f'{t_dt:.0f}), scatter {t3 - t2:.0f}, terrain {t4 - t3:.0f}, boulders {t5 - t4:.0f}, total {t5 - t0:.0f} s', flush=True)
