"""Early settlement and enclosures (0-27 s): 7th-century houses around an open forecourt, the demolition waves
Umar -> Uthman -> Ibn al-Zubayr -> al-Walid -> Abbasid, Umar's low wall with lamps, the wooden porticoes of Uthman and
Ibn al-Zubayr, al-Walid's marble columns (BRIEF sections 2, 4, 5, 6).

Plan from lib/plan.py: forecourt COURT_630 (a wavy circle, no wall), the UMAR/UTSMAN/ZUBAIR/WALID ellipses
(slightly uneven walls), the Abbasid-Ottoman footprint OUTER (revision of 20 Dec 2026, elongated east-west) and two
added courtyards. Houses fill the ring from the forecourt edge out to r = 110 m (never on the Mas'a street); beyond
that belongs to the hijaz module. Houses that disappear at the same moment are merged into one object. After 26.5 s this
collection has no houses (the arcades module builds the Abbasid mosque, hijaz takes over the town at 26-27 s).

Demolition for the Abbasid mosque (mosque-edge geometry from greybox.hijaz: mosque_rects, gate_alleys,
minaret_rects): houses that cut into the al-Mansur footprint (west OR north of the Ka'bah) or a gateway lane/minaret footprint in
that part are gone exactly at plan.ABBASID['t_mansur'] (start sinking at 20.8-21.4, from the inside out); the
al-Mahdi part (southeast) is gone at t_mahdi; Ziyadah at its t (25.4-26.0), Bab Ibrahim at 25.9-26.5. Other houses stay
until 25.9-26.5, when hijaz grows houses within 110 m.

Figures marked C (reasoned estimate, BRIEF 5-6): houses 4.5-17 m (trapezoids following the radial direction), storey height
3-3.9 m, lanes 2-3.4 m (camera lane 4.6 m), portico depth 3.5-3.6 m and clear height 3.4-3.9 m, Umar's wall
1.65 +- 0.12 m (B/C), Uthman's and later walls as high as the portico roof (±4.3 m, C), 6 gates on the main lanes (C).
The camera path (lib/camera) is read: the camera lane at 1.4-6 s, and houses under the camera path are lowered/removed.
Edge houses that vanish in Umar's wave get the property physika='runtuh_debu' (collapse with dust) for the physika_fx module.
"""
import math, random
import numpy as np
import bpy
from lib import era, geo, plan, terrain, camera
from lib.mats import M
from greybox.hijaz import mosque_rects, gate_alleys, minaret_rects, sat_hits, KAABA_UV, MASA_X0, ZONE_M

NAME = 'early'
SEED = 630
R_MAX = 110.0                 # houses beyond this belong to the hijaz module
CELL = 0.5                    # occupancy grid for placing houses (m)
SEAM = 0.3                    # minimum gap between houses (m)
INSET = 0.06                  # houses shrunk slightly so walls do not coincide
BURY = 0.15                   # house bases and walls slightly below the terrain
STOREY1 = (3.0, 3.9)          # C, BRIEF 6: 3-4 m per storey
STOREY2 = (2.8, 3.5)
P_TWO = 0.42                  # chance of a two-storey house
MATS = (('mud', 0.45), ('stone_dark', 0.30), ('plaster', 0.25))

# Enclosures (rx, ry from plan.py). th = wall thickness; portico: depth, clear height, roof thickness.
UMAR_WALL = dict(th=0.6, h=1.65, dh=0.12, lamp_step=8.0)      # BRIEF 4: 1.5-1.8 m, lamps on top
PORTICO = {
    'utsman': dict(plan=plan.UTSMAN_646, depth=3.5, clear=3.4, roof=0.35, post=3.0, wall='stone_dark', roof_mat='mud', col='wood'),
    'zubair': dict(plan=plan.ZUBAIR_684, depth=3.6, clear=3.6, roof=0.35, post=3.0, wall='plaster', roof_mat='mud', col='wood'),
    'walid':  dict(plan=plan.WALID_709, depth=3.6, clear=3.9, roof=0.40, post=3.0, wall='plaster', roof_mat='wood', col='marble'),
}
ENC_ORDER = ('umar', 'utsman', 'zubair', 'walid')
ENC_PLAN = {'umar': plan.UMAR_638, 'utsman': plan.UTSMAN_646, 'zubair': plan.ZUBAIR_684, 'walid': plan.WALID_709}
HOUSE_MARGIN = 1.0            # houses that remain stand >= 1 m outside the wall line (+ half the thickness)

# Schedule (film seconds). Houses: (start, end of the disappearance start range, disappearance duration)
T_HOUSE = {'umar': (8.0, 8.7, 0.9), 'utsman': (9.6, 10.0, 0.6), 'zubair': (12.0, 12.4, 0.6)}
T_UMAR_WALL = (8.5, 1.1, 10.0, 0.5)          # grows 8.5-9.6; sinks 10.0-10.5 (replaced by Uthman's wall)
T_UTSMAN = (10.2, 0.8, 12.3, 0.5)
T_ZUBAIR_IN = (12.5, 0.8)
N_SECT, TH_SECT0 = 8, math.radians(20.0)     # al-Walid replaces sector by sector, starting on the camera side, counter-clockwise
T_WALID0, T_WALID_STEP, D_WALID_IN = 20.0, 0.2, 0.7
T_WALID_OUT0, T_WALID_OUT_STEP, D_WALID_OUT = 24.0, 0.2, 0.6
T_MANSUR, T_MAHDI, D_ABB = plan.ABBASID['t_mansur'], plan.ABBASID['t_mahdi'], 0.6
# houses outside the mosque footprint (r < 110 m): sink at 25.9-26.5, when the hijaz module grows houses within
# 110 m (hijaz: 26-27 s). The Ziyadah footprint is empty before 26.0 s, the Bab Ibrahim footprint before 26.6 s.
T_LAST, D_LAST = 25.9, 0.6
ABB_LEAD = (1.2, 0.6)         # houses on the Abbasid footprint start sinking at t - 1.2 (inner) .. t - 0.6 (outer)

ROT = math.radians(plan.ROT)
TAU = 2 * math.pi


# ---------------------------------------------------------------- basic geometry

def _noise(rng, terms):
    comps = [(k, rng.uniform(0, TAU), a) for k, a in terms]
    def f(th):
        return sum(a * np.sin(k * th + p) for k, p, a in comps)
    return f

def _r_ell(rx, ry, th):
    return 1.0 / np.sqrt((np.cos(th) / rx) ** 2 + (np.sin(th) / ry) ** 2)

def _polar(r, th):
    """World point from local polar coordinates (angle th in mosque axes, centred on the Ka'bah)."""
    return (r * math.cos(th + ROT), r * math.sin(th + ROT))

def _th(x, y):
    """Local angle (mosque axes) and radius of a world point."""
    return np.arctan2(y, x) - ROT, np.hypot(x, y)

def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))

def _mesh(name, prisms, coll):
    """prisms: [(world XY polygon, z0, z1, material)] -> one object, origin at (centre, centre, lowest z)."""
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
    """An s x s square centred on c, sides parallel to direction t (unit vector)."""
    n = (-t[1], t[0]); h = s / 2
    return [(c[0] - t[0] * h - n[0] * h, c[1] - t[1] * h - n[1] * h), (c[0] + t[0] * h - n[0] * h, c[1] + t[1] * h - n[1] * h),
            (c[0] + t[0] * h + n[0] * h, c[1] + t[1] * h + n[1] * h), (c[0] - t[0] * h + n[0] * h, c[1] - t[1] * h + n[1] * h)]

def _oct(c, r, k=8):
    return [(c[0] + r * math.cos(TAU * i / k + 0.39), c[1] + r * math.sin(TAU * i / k + 0.39)) for i in range(k)]


class Layout:
    """Forecourt and enclosure boundary: the plan.py ellipse times smooth noise (same for all enclosures, so they run parallel)."""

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


# ---------------------------------------------------------------- lanes

def _alleys(rng, L):
    """Radial lanes from the forecourt edge outwards (main), branches starting at r 45-70, and two broken circular lanes.
    Result: [(world points [...], width)]; also the gate angles (main lanes that pierce the walls)."""
    out, gates = [], []
    # camera lane: at 1.6-6 s the camera flies low from the forecourt to the northeast above this lane (BRIEF 10, 4.5 s)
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
    for base in (64.0, 90.0):                              # circular lanes, not complete rings
        p1, p2 = rng.uniform(0, TAU), rng.uniform(0, TAU)
        th = rng.uniform(0, TAU); end = th + TAU
        while th < end:
            span = rng.uniform(0.5, 1.1); gap = rng.uniform(0.4, 0.9)
            arc = np.arange(th, min(th + span, end), 2.5 / base)
            pts = [_polar(base + 3 * math.sin(3 * a + p1) + 2 * math.sin(5 * a + p2), a) for a in arc]
            if len(pts) > 1:
                out.append((pts, rng.uniform(2.3, 3.0)))
            th += span + gap
    gates = mains[::2]                                      # 6 gates: every other main lane
    return out, gates


# ---------------------------------------------------------------- house placement

class Grid:
    """0.5 m occupancy grid: forecourt, lanes, beyond 110 m, and houses already placed (+ gap)."""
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
        """Cells inside a convex CCW polygon enlarged by g m."""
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
    """Convex polygon shrunk inwards by q m (edge lines shifted, corners intersected)."""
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
    """Point inside a convex CCW polygon enlarged by g m."""
    for k in range(len(poly)):
        a, b = poly[k], poly[(k + 1) % len(poly)]
        ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1e-9
        if ((y - a[1]) * ex - (x - a[0]) * ey) / L < -g:
            return False
    return True


def _pack(rng, L, alleys):
    """Fill the ring from the forecourt to r 110 m with four-sided houses (trapezoids following the radial direction, facing
    the forecourt), from the inside out, sweeping the angle counter-clockwise. Not into the forecourt, lanes, or r > 110 m."""
    G = Grid()
    TH, R = _th(G.X, G.Y)
    G.occ |= R < L.r_court(TH) + 0.3
    G.occ |= R > R_MAX - 0.3
    G.occ |= G.X > MASA_X0 - 0.6                          # the Mas'a street (there from the start)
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
        ww, dd = w * fw, min(dep * fd, R_MAX - 0.4 - r - 0.8)   # near the 110 m edge houses are made shallow
        if ww < 4.5 or dd < 3.2 or (dd < 4.5 and r < R_MAX - 12) or ww * dd < 22:
            continue
        th2 = th + ww / r
        ra, rb = r, float(L.r_court(th2)) + d_ring
        A, B = _polar(ra, th), _polar(rb, th2)
        tm, rm = _th((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
        need = float(L.r_court(tm)) + d_ring - float(rm)     # a straight face must not cut into the circle of the forecourt
        if need > 0:
            ra += need; rb += need; A, B = _polar(ra, th), _polar(rb, th2)
        C = _polar(rb + max(3.0, min(dd + dd2 * fd, R_MAX - 0.4 - rb)), th2 + j2 / (rb + dd))
        D = _polar(ra + dd, th + j1 / (ra + dd))
        quad = [A, B, C, D]; poly = _ccw(quad)
        if not G.fits(poly):
            continue
        samp = quad + [((quad[i][0] + quad[(i + 1) % 4][0]) / 2, (quad[i][1] + quad[(i + 1) % 4][1]) / 2) for i in range(4)]
        if any(r_ < L.r_court(t_) + 0.05 or r_ > R_MAX for t_, r_ in (_th(x, y) for x, y in samp)):
            continue                                       # exact check: forecourt and the 110 m limit
        if max(p[0] for p in quad) > MASA_X0 - 0.2:
            continue                                       # exact check: the Mas'a street
        G.mark(poly, SEAM)
        q = _inset(quad, INSET)
        return dict(poly=_ccw(q), quad=q, r=r)
    return None


# ---------------------------------------------------------------- house schedule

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
    """[(local rectangle, second it stands)]: mosque footprint per part (al-Mansur, al-Mahdi, Ziyadah, Bab Ibrahim), door
    lanes and minaret footprints (following their wall section, or their added courtyard). From greybox.hijaz, so that early
    and hijaz houses use the same mosque edge."""
    Z = [(z, t) for _, z, t in mosque_rects()]
    Z += [(z, t0) for _, z, t0, t1 in gate_alleys()]
    Z += [(z, t) for _, z, t in minaret_rects()]
    return Z

def _schedule(rng, L, houses):
    """Set each house's wave and disappearance second: the first enclosure that touches it, then the Abbasid mosque
    footprint/added courtyards, door lanes, and minarets (the house is gone exactly when that part stands)."""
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
            if h['wave'] == 'umar':          # those touching the wall line fall first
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
        if hit and min(hit) <= A['t_mahdi'] + 1e-6:          # Abbasid part: from the inside out, gone at t0
            t0 = min(hit)
            uc, vc = plan.to_local(c[0], c[1])
            f = min(1.0, max(0.0, (math.hypot(uc - KAABA_UV[0], vc - KAABA_UV[1]) - 46) / 70))
            t = t0 - ABB_LEAD[0] + (ABB_LEAD[0] - ABB_LEAD[1]) * f + rng.uniform(-0.1, 0.1)
            t = min(t0 - ABB_LEAD[1], max(t0 - ABB_LEAD[0], round(t / 0.2) * 0.2))
            h['wave'] = 'mansur' if t0 < A['t_mahdi'] else 'mahdi'
            h['t_out'], h['dur'], h['mode'] = round(t, 1), D_ABB, 'sink'
        elif hit:                                           # added courtyard (or its door lane)
            t0 = min(hit)
            h['wave'] = 'nadwa' if abs(t0 - plan.ZIYADAH['t']) < 1e-6 else 'ibrahim'
            h['t_out'], h['dur'], h['mode'] = round(min(T_LAST, t0 - D_LAST), 2), D_LAST, 'sink'
        else:
            h['wave'], h['t_out'], h['dur'], h['mode'] = 'luar', T_LAST, D_LAST, 'sink'
        h['key'] = (h['wave'], h['t_out'])

def _massing(rng, houses):
    """Height, material, partial upper room; base on the terrain."""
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
                h['upper'] = (_inset(h['poly'], 0.12), h['h1'] - 0.05, h['h1'] + h2)   # thin floor line, without coinciding sides
            else:                                          # upper room on part of the roof (back or side)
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
    """Houses under the camera path (0-27 s) must be >= 1.5 m below the camera: lower to one storey or remove."""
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


# ---------------------------------------------------------------- enclosures and porticoes

def _wall_skip(L, key, gates, half=1.8):
    """Function: True if angle th falls in a gate (a main lane cuts the wall)."""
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
    """Strip segments along wall `key`; r_in/r_out = radius offset from the wall line; z1 may be a function of th."""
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
    """Evenly spaced points (±step m) along wall line `key` offset by off m: [(point, tangent direction, th)]."""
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
        pr.append((_sq(c, t, 0.09), z - 0.05, z + 0.55, 'wood'))       # small lamp post
        pr.append((_sq(c, t, 0.22), z + 0.55, z + 0.75, 'gold'))       # oil lamp (abstract)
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
            pr.append((_sq(c, t, 0.62), -0.1, 0.35, 'marble'))         # column base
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
    print(f'[early] houses {len(houses)} in {n_obj} objects; 630 forecourt {abs(_area(cp)):.0f} m2; waves {waves}', flush=True)
