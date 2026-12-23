"""Early settlement, enclosures and porticoes, final quality (stages 4 and 5): 7th-century houses, Umar's wall, Uthman's wooden
portico, Ibn al-Zubayr's enclosure and al-Walid's portico (0-26 s). Replaces greybox.early when named in --detail.

Plan, house footprints, lifetimes, demolition schedule, gates, lanes (including the 1.4-6 s camera lane) and the camera-path
guard are taken whole from greybox.early (the same functions called in the same random order, so the houses are
identical); this module only replaces their geometry (BRIEF 4, 6, 7).

Act 1 houses (stage 4, approved; do not change their look or timing):
- thick walls with character: inward batter and a slight lean per side, rounded corners, uneven
  surfaces, stone plinth (some houses mud brick), eroded wall foot, remains of mud plaster, parapets of uneven
  height with worn tops, flat mud roofs with a roof hatch;
- materials follow the grey-box MATS (same proportions): 'mud' -> exposed mud brick, 'stone_dark' -> dry stone (top
  partly covered with mud), 'plaster' -> MUD plaster (BRIEF 7: lime plaster only from the 10th century);
- date palm beam ends protrude below the roof (GN instances), wooden spouts, bundled palm fronds, frond shades and
  ladders on some roofs;
- recessed doors with wooden lintels and plank leaves (some open onto dark rooms), small high windows, frond/cloth
  awnings over some doors; some large one-storey houses have a walled yard with a gate;
- sparse street furniture (jars, baskets, stone benches, mounting stones, tethering posts), instanced.
Level of detail by distance to the act 1 camera path: < NEAR m full, otherwise simple shapes and openings.

Roof clutter (stage 5, _isi_atap): 'isi_atap_*' objects on top of houses still standing after act 1: patched mud
sheets, shades, drying laundry, palm mats, ovens, screens, frond lattice (instances). Houses visible in act 1 only get
them at P.T_TUMBUH. Has its own seed: the houses' random sequence is untouched.

Enclosures and porticoes (stage 5): Umar's wall at 8.5 s (dry stone, capstones, oil lamps); Uthman's portico at 10.2 s
(forked or corbelled date palm trunk posts, beams, frond rafters, sagging roof of fronds and mud with a fringed edge,
mats, water jars, lamps); Ibn al-Zubayr's enclosure at 12.5 s (mud-plastered wall, squared timber portico); al-Walid's
portico at 20-22 s sector by sector (marble columns, round arches, geometric mosaic with no lettering and no living beings, teak ceiling).
This module's own materials ('early_*') are in early_parts.SPECIAL; the ring walls use UVs along the arc.

physika contract: houses of Umar's wave (physika='runtuh_debu') are one object per house, all parts are real mesh
(no modifiers), closed shells, origin at the base, properties t_collapse (= t_out, film second they start to vanish) and
house_h (mesh height, m); era.span is the same as in the grey-box (drop). The furniture around them is in
perabot_umar_<t> objects (sinks with its house). The physika_fx bake key also includes the mesh faces of other houses within 7 m and
the perabot_umar prototypes: do not change the house meshes, the first 15 kinds of P.KINDS, or the tethering posts of Umar houses; additional objects
get ob['perabot'] = 1 and a name other than perabot_umar_ so they are not counted.
"""
import math, random, time
import numpy as np
import bpy
from lib import era, geo, terrain, camera
from greybox import early as gb
from detail import early_parts as P

NAME = 'early'
SEED = gb.SEED
NEAR = 40.0                   # houses this close to the act 1 camera path get full geometry (README: "dekat" [near])
T_ACT = 10.5                  # end of act 1
CAM_CLEAR = 1.6               # additions on a roof must be this far below the camera
# wall material per grey-box material (greybox MATS proportions unchanged). In the 630 act 'plaster' = MUD plaster
# (BRIEF 7: lime plaster only from the 10th century), so three looks: exposed mud brick, dry stone, mud-plastered wall.
WALL_MAT = {'mud': 'mudbrick', 'stone_dark': 'dry_stone', 'plaster': 'mud'}
MID_ROOF = 80.0               # medium-detail houses this close get roof clutter (instances) and roof hatches
TAU = 2 * math.pi


# ---------------------------------------------------------------------------------------------------- context

def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))

def _ccw(poly):
    return list(poly) if _area(poly) > 0 else list(poly)[::-1]

def _q(z, step=0.05):
    return round(z / step) * step


class Ctx:
    """Spatial index of houses (for the 'openness' of sides), camera samples of act 1 and of all of 0-27 s."""

    def __init__(self, houses):
        self.houses = houses
        self.cell = 8.0; self.grid = {}
        for h in houses:
            xs = [p[0] for p in h['poly']]; ys = [p[1] for p in h['poly']]
            for i in range(int(math.floor(min(xs) / self.cell)), int(math.floor(max(xs) / self.cell)) + 1):
                for j in range(int(math.floor(min(ys) / self.cell)), int(math.floor(max(ys) / self.cell)) + 1):
                    self.grid.setdefault((i, j), []).append(h)
        self.ts = np.arange(0.0, T_ACT + 1e-6, 0.1)
        self.cams = np.array([camera.at(float(t))[0] for t in self.ts])
        self.ts27 = np.arange(0.0, 27.5, 0.05)
        self.cams27 = np.array([camera.at(float(t))[0] for t in self.ts27])
        low = self.cams[self.cams[:, 2] < 4.5]
        self.low_cams = low[:, :2]

    def occupied(self, x, y, skip):
        for h in self.grid.get((int(math.floor(x / self.cell)), int(math.floor(y / self.cell))), ()):
            if h is not skip and gb._inside(h['poly'], x, y, 0.05):
                return True
        return False

    def openness(self, p0, p1, n, h):
        """Free distance (m, max 5) in front of side p0-p1 along the outward normal n."""
        best = 5.0
        for u in (0.25, 0.5, 0.75):
            m = p0 + (p1 - p0) * u
            for dd in (0.4, 0.8, 1.2, 1.6, 2.0, 2.5, 3.0, 4.0):
                c = m + n * dd
                if self.occupied(c[0], c[1], h):
                    best = min(best, dd - 0.4); break
        return best

    def near_low_cam(self, x, y, r=2.2):
        """Ground point near the low act 1 camera path (z < 4.5 m)."""
        if not len(self.low_cams):
            return False
        return bool((np.hypot(self.low_cams[:, 0] - x, self.low_cams[:, 1] - y) < r).any())


def _prep(ctx, houses):
    """Distance to the act 1 camera (level of detail), lowest camera over the house (limit for roof additions), ground."""
    for i, h in enumerate(houses):
        h['idx'] = i
        Pp = np.array(h['poly']); end = h['t_out'] + h['dur']
        lo = np.array([Pp[:, 0].min(), Pp[:, 1].min(), h['z0']]); hi = np.array([Pp[:, 0].max(), Pp[:, 1].max(), h['top']])
        m = ctx.ts < end
        h['dist'] = float(np.linalg.norm(np.maximum(0, np.maximum(lo - ctx.cams[m], ctx.cams[m] - hi)), axis=1).min())
        h['near'] = h['dist'] < NEAR
        m = (ctx.ts27 < end) & (ctx.cams27[:, 0] > lo[0] - 4) & (ctx.cams27[:, 0] < hi[0] + 4) \
            & (ctx.cams27[:, 1] > lo[1] - 4) & (ctx.cams27[:, 1] < hi[1] + 4)
        zc = [c[2] for c in ctx.cams27[m] if gb._inside(h['poly'], c[0], c[1], 3.5)]
        h['zcam'] = min(zc) if zc else 999.0
        g = terrain.height(Pp[:, 0], Pp[:, 1])
        h['zg'] = float(np.median(g)); h['zgmax'] = float(np.max(g))


# ---------------------------------------------------------------------------------------------------- openings

def _openings(rng, h, ctx, corners, rc, z0, zr, zfloor, near, th, door_edges=None, door_sill=None, win_edges=None):
    """Door and window plan for one body. door_edges/win_edges: allowed sides (None = by openness)."""
    Q, D, N, Ls = P.frame(corners); T = P.corner_t(corners, rc)
    rngs = [(T[i] + 0.4, Ls[i] - T[(i + 1) % 4] - 0.4) for i in range(4)]
    opn = [ctx.openness(Q[i], Q[(i + 1) % 4], N[i], h) for i in range(4)]
    used = {i: [] for i in range(4)}
    def place(i, w, margin=0.35):
        lo, hi = rngs[i][0], rngs[i][1] - w
        if hi <= lo:
            return None
        for _ in range(14):
            a0 = rng.uniform(lo, hi); a1 = a0 + w
            if all(a1 + margin < b0 or a0 - margin > b1 for b0, b1 in used[i]):
                used[i].append((a0, a1)); return a0, a1
        return None
    ops = []
    # doors: the most open side, the side facing the forecourt preferred
    c = np.mean(np.array(corners), axis=0); rad = c / max(np.linalg.norm(c), 1e-6)
    cand = door_edges if door_edges is not None else [i for i in range(4) if opn[i] >= 1.0]
    cand = sorted(cand, key=lambda i: -(opn[i] + 1.2 * max(0.0, -float(np.dot(N[i], rad)))))
    n_door = 1 + (1 if near and rng.random() < 0.25 and len(cand) > 1 else 0)
    for i in cand[:n_door]:
        w = rng.uniform(0.85, 1.1); ab = place(i, w)
        if not ab:
            continue
        a0, a1 = ab; pm = Q[i] + D[i] * (a0 + a1) / 2
        sill = door_sill if door_sill is not None else math.ceil((float(terrain.height(pm[0], pm[1])) + 0.04) / 0.05) * 0.05
        sill = max(sill, _q(z0 + 0.1))
        hd = min(_q(rng.uniform(1.75, 2.05)), _q(zr - 0.45 - sill))
        if hd < 1.5:
            used[i].pop(); continue
        open_ = rng.random() < 0.32
        if open_:
            dep = [(th, None), (rng.uniform(1.3, 1.8), 'early_gelap')]; back = 'early_gelap'
        elif near:
            dep = [(th * 0.55, None)]; back = 'early_gelap'
        else:
            dep = [(0.2, None)]; back = 'palm_wood'
        ops.append(dict(e=i, a0=a0, a1=a1, zb=sill, zt=_q(sill + hd), kind='door_open' if open_ else 'door',
                        depths=dep, back=back, opn=opn[i]))
    # small high windows, one sill height per body
    wb = _q(zfloor + rng.uniform(1.9, 2.35)); wt = _q(wb + rng.uniform(0.3, 0.45))
    if wt <= zr - 0.35:
        wcand = win_edges if win_edges is not None else [i for i in range(4) if opn[i] >= 1.0]
        nmax = 6 if near else 2
        for i in wcand:
            k = (1 + int((rngs[i][1] - rngs[i][0]) / 4.5)) if near else (1 if rng.random() < 0.6 else 0)
            for _ in range(k):
                if sum(1 for o in ops if o['kind'] == 'win') >= nmax:
                    break
                w = _q(rng.uniform(0.35, 0.55)); ab = place(i, w, 0.5)
                if ab:
                    shut = near and rng.random() < 0.25
                    ops.append(dict(e=i, a0=ab[0], a1=ab[1], zb=wb, zt=wt, kind='win',
                                    depths=[(0.14 if shut else th, None)], back='palm_wood' if shut else 'early_gelap', opn=opn[i]))
    return ops, opn


# ---------------------------------------------------------------------------------------------------- houses

def _wall_prism(part, wp, e, poly_az, o_front, o_back, m):
    """Thin prism attached to a wall face (polygon in (a, z) coordinates, CCW seen from outside)."""
    k = len(poly_az)
    fr = [part.v(wp(e, a, z, o_front)) for a, z in poly_az]
    bk = [part.v(wp(e, a, z, o_back)) for a, z in poly_az]
    part.f(tuple(fr), m); part.f(tuple(reversed(bk)), m)
    for i in range(k):
        j = (i + 1) % k
        part.f((fr[j], fr[i], bk[i], bk[j]), m)

def _frame3(info, e):
    d = info['D'][e]; n = info['N'][e]
    return np.array([d[0], d[1], 0.0]), np.array([n[0], n[1], 0.0]), np.array([0.0, 0.0, 1.0])

def _body_spec(rng, h, near, mat, par_h, par_t, ops, zg):
    base = mat
    S = dict(mat=WALL_MAT[base], mat_roof='mud', par_h=par_h, par_t=par_t, openings=ops, seed=rng.randrange(1 << 30),
             bat={'mud': 0.03, 'stone_dark': 0.018, 'plaster': 0.025}[base])
    if base == 'mud':
        S['rc'] = rng.uniform(0.25, 0.42)
        if rng.random() < 0.5:
            if zg is not None:
                S['plinth'] = (zg + rng.uniform(0.45, 0.85), 'dry_stone')
        elif zg is not None:
            S['erode'] = zg                        # eroded wall foot (geometry)
    elif base == 'stone_dark':
        S['rc'] = rng.uniform(0.12, 0.24)
        if rng.random() < 0.6:
            S['mat_cap'] = 'mud'                   # parapet top covered with mud
    else:
        S['rc'] = rng.uniform(0.22, 0.4)
        if zg is not None:
            if rng.random() < 0.35:
                S['plinth'] = (zg + rng.uniform(0.35, 0.6), 'dry_stone')
            else:
                S['erode'] = zg
    if par_h > 0.25:
        S['edge_dz'] = [-rng.uniform(0.0, min(0.16, par_h - 0.14)) for _ in range(4)]
    S['edge_lean'] = [rng.uniform(-0.035, 0.035) for _ in range(4)]
    if near:
        S.update(nseg=3, sub=1.1, sub_z=1.0, jit=0.03, round_top=True)
    else:
        S.update(nseg=2, sub=0, sub_z=0, jit=0.0, round_top=False)
    return S

def _decorate(acc, put, info, ops, S, near, rng, th, mat_wall):
    """Wooden lintels, plank door leaves, open door leaves, plaster patches."""
    wp = info['wall_pt']
    for o in ops:
        e = o['e']; d3, n3, up = _frame3(info, e)
        a0, a1, zb, zt = o['a0'], o['a1'], o['zb'], o['zt']
        if o['kind'] != 'win' or near:
            ext = 0.18 if o['kind'] != 'win' else 0.1
            hz = 0.075 if o['kind'] != 'win' else 0.05
            c = wp(e, (a0 + a1) / 2, zt + hz, (0.035 - 0.3) / 2)
            P.box(acc, c, d3, n3, up, (a1 - a0) / 2 + ext, (0.035 + 0.3) / 2, hz, 'palm_wood')
        if o['kind'] == 'door' and near:
            dep = o['depths'][0][0]
            k = rng.randint(4, 5); w = (a1 - a0) / k
            for q in range(k):
                hh = (zt - zb) / 2 - 0.012 - rng.uniform(0, 0.03)
                c = wp(e, a0 + w * (q + 0.5), zb + 0.01 + hh, -(dep - 0.03))
                P.box(acc, c, d3, n3, up, w / 2 - 0.008, 0.022, hh, 'palm_wood')
        if o['kind'] == 'door_open':
            w = a1 - a0; dep = o['depths'][0][0]
            c = wp(e, a0 + 0.045, (zb + zt) / 2, -(dep + w / 2 - 0.02))
            P.box(acc, c, n3, d3, up, w / 2 - 0.04, 0.025, (zt - zb) / 2 - 0.02, 'palm_wood')
    # remains of mud plaster on mud brick and stone (near houses): irregular areas, spreading horizontally
    if near and S['mat'] in ('dry_stone', 'mudbrick'):
        T = info['T']; Ls = info['L']
        for _ in range(rng.randint(1, 3)):
            e = rng.randrange(4)
            lo, hi = T[e] + 0.25, Ls[e] - T[(e + 1) % 4] - 0.25
            ra, rz = rng.uniform(0.7, 1.6), rng.uniform(0.45, 1.0)
            zl, zh = info['z0'] + 0.25, info['z_roof'] - 0.15
            if hi - lo < 1.6 or zh - zl < 1.0:
                continue
            ra = min(ra, (hi - lo) / 2); rz = min(rz, (zh - zl) / 2)
            ac = rng.uniform(lo + ra * 0.7, hi - ra * 0.7); zc = rng.uniform(zl + rz * 0.6, zh - rz * 0.6)
            if any(o['e'] == e and ac + ra > o['a0'] - 0.15 and ac - ra < o['a1'] + 0.15 and zc + rz > o['zb'] - 0.15
                   and zc - rz < o['zt'] + 0.25 for o in ops):
                continue
            ph = [rng.uniform(0, TAU) for _ in range(3)]
            poly = []
            for k in range(14):
                a = TAU * k / 14
                f = 0.85 + 0.12 * math.sin(2 * a + ph[0]) + 0.08 * math.sin(3 * a + ph[1]) + 0.06 * math.sin(5 * a + ph[2])
                poly.append((min(hi, max(lo, ac + ra * f * math.cos(a))), min(zh, max(zl, zc + rz * f * math.sin(a)))))
            _wall_prism(acc, wp, e, poly, 0.03, -0.03, 'mud')

def _beam_ends(put, info, rng, z, phys_scale=1.0, edges=None):
    """Date palm beam ends on the two long sides at height z."""
    Ls = info['L']; T = info['T']
    if edges is None:
        edges = (0, 2) if Ls[0] + Ls[2] >= Ls[1] + Ls[3] else (1, 3)
    for e in edges:
        d3, n3, up = _frame3(info, e)
        lo, hi = T[e] + 0.35, Ls[e] - T[(e + 1) % 4] - 0.35
        a = lo + rng.uniform(0.05, 0.3); step = rng.uniform(0.55, 0.75)
        yaw = math.atan2(n3[1], n3[0])
        while a < hi:
            if rng.random() > 0.08:
                emb = 0.3; pr = rng.uniform(0.12, 0.45); r = rng.uniform(0.075, 0.11)
                p = info['wall_pt'](e, a, z + rng.uniform(-0.03, 0.03), -emb)
                put('balok' if rng.random() < 0.5 else 'balok_b', p,
                    (rng.uniform(0, TAU), rng.uniform(-0.05, 0.05), yaw + rng.uniform(-0.05, 0.05)), (emb + pr, r, r))
            a += step + rng.uniform(-0.06, 0.06)

def _awning(part, info, o, rng):
    """Frond or cloth awning over a door: sloping sheet + two poles."""
    e = o['e']; d3, n3, up = _frame3(info, e); wp = info['wall_pt']
    a0, a1, zt = o['a0'], o['a1'], o['zt']
    out = rng.uniform(0.95, 1.25); drop = rng.uniform(0.2, 0.35); w = (a1 - a0) / 2 + rng.uniform(0.35, 0.55)
    am = (a0 + a1) / 2
    v = n3 * out - up * drop; Lv = float(np.linalg.norm(v)); v /= Lv
    c = wp(e, am, zt + 0.4, 0.0) + v * Lv / 2
    m = 'palm_frond' if rng.random() < 0.7 else 'early_kain'
    P.box(part, c, d3, v, np.cross(d3, v), w, Lv / 2, 0.02, m)
    tip = wp(e, am, zt + 0.4, 0.0) + v * Lv
    for s in (-1, 1):
        q = tip + d3 * s * (w - 0.08)
        g = float(terrain.height(q[0], q[1])) - 0.05
        P.tube(part, (q[0], q[1], g), (0, 0, 1), [0, q[2] - g], [0.045, 0.04], 6, 'palm_wood')

def _ladder(put, info, e, a, z_ground, z_reach, rng):
    d3, n3, up = _frame3(info, e)
    b = rng.uniform(0.7, 0.95); hgt = z_reach - z_ground
    p = info['wall_pt'](e, a, z_ground, b)
    phi = math.atan2(b, hgt); ln = math.hypot(b, hgt)
    put('tangga', (p[0], p[1], z_ground - 0.03), (0.0, phi, math.atan2(-n3[1], -n3[0])), (1.0, 1.0, ln + 0.05))

def _in_poly(poly, x, y, g=0.0):
    return gb._inside(poly, x, y, -g)

def _hatch(acc, rng, roof, zr, upper_poly):
    """Hatch up to the roof: wooden frame and dark hole."""
    roof = _ccw([tuple(p) for p in roof])
    xs = [p[0] for p in roof]; ys = [p[1] for p in roof]
    for _ in range(20):
        x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
        if _in_poly(roof, x, y, 0.7) and not (upper_poly and gb._inside(upper_poly, x, y, 0.8)):
            a = rng.uniform(0, TAU); ax = (math.cos(a), math.sin(a), 0.0); ay = (-math.sin(a), math.cos(a), 0.0)
            P.box(acc, (x, y, zr + 0.04), ax, ay, (0, 0, 1), 0.42, 0.36, 0.045, 'palm_wood')
            P.box(acc, (x, y, zr + 0.05), ax, ay, (0, 0, 1), 0.3, 0.25, 0.045, 'early_gelap')
            return x, y

def _roof_items(put, rng, h, inner, zr, upper_poly, zcam, shade=True):
    """Frond bundles, jars and a frond shade on the lower roof."""
    inner = _ccw([tuple(p) for p in inner])
    xs = [p[0] for p in inner]; ys = [p[1] for p in inner]
    def free(x, y, g):
        if not _in_poly(inner, x, y, g):
            return False
        return not (upper_poly and gb._inside(upper_poly, x, y, g))
    def sample(g, tries=30):
        for _ in range(tries):
            x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
            if free(x, y, g):
                return x, y
        return None
    if rng.random() < 0.6:
        for _ in range(rng.randint(1, 3)):
            p = sample(0.5)
            if p:
                yaw = rng.uniform(0, TAU); s = rng.uniform(0.6, 0.85); L = 2.4 * s
                ex = (p[0] + math.cos(yaw) * L, p[1] + math.sin(yaw) * L)
                if free(*ex, 0.3):
                    put('pelepah', (p[0], p[1], zr + 0.02), (0, 0, yaw), (s, 1, 1))
    if rng.random() < 0.15:
        p = sample(0.5)
        if p:
            put('kendi_b', (p[0], p[1], zr + 0.02), (0, 0, rng.uniform(0, TAU)), (0.9, 0.9, 0.9))
    if shade and rng.random() < 0.35 and zr + 2.15 < zcam - CAM_CLEAR:
        for _ in range(10):
            p = sample(1.0)
            if not p:
                break
            yaw = rng.uniform(0, TAU); s = rng.uniform(0.8, 1.0)
            cs, sn = math.cos(yaw), math.sin(yaw)
            pts = [(p[0] + cs * x * s - sn * y * s, p[1] + sn * x * s + cs * y * s) for x, y in ((-1.3, -0.9), (1.3, -0.9), (1.3, 0.9), (-1.3, 0.9))]
            if all(free(x, y, 0.15) for x, y in pts):
                put('naungan', (p[0], p[1], zr), (0, 0, yaw), (s, s, rng.uniform(0.95, 1.08)))
                break

def _street_items(put, rng, ctx, info, ops, opn_e, tambat=True):
    """Street furniture beside a door: jar, basket, stone bench, mounting stone, tethering post."""
    wp = info['wall_pt']
    for o in ops:
        if o['kind'] == 'win' or o['opn'] < 1.2:
            continue
        e = o['e']; d3, n3, up = _frame3(info, e)
        T, Ls = info['T'], info['L']; lo, hi = T[e] + 0.3, Ls[e] - T[(e + 1) % 4] - 0.3
        busy = [(q['a0'], q['a1']) for q in ops if q['e'] == e and q['kind'] != 'win']
        def spot(width, side=None):
            for _ in range(8):
                s = side if side is not None else rng.choice((-1, 1))
                a = (o['a1'] + 0.25 + rng.uniform(0, 0.6) + width / 2) if s > 0 else (o['a0'] - 0.25 - rng.uniform(0, 0.6) - width / 2)
                if lo + width / 2 < a < hi - width / 2 and all(a + width / 2 + 0.15 < b0 or a - width / 2 - 0.15 > b1 for b0, b1 in busy):
                    busy.append((a - width / 2, a + width / 2)); return a
            return None
        def ground_put(kind, a, out, yaw, scl=(1, 1, 1)):
            p = wp(e, a, 0.0, out); g = float(terrain.height(p[0], p[1]))
            if ctx.near_low_cam(p[0], p[1]):
                return
            put(kind, (p[0], p[1], g - 0.02), (0, 0, yaw), scl)
        if rng.random() < 0.6:
            a = spot(0.5)
            if a is not None:
                k = 'kendi' if rng.random() < 0.6 else 'kendi_b'; s = rng.uniform(0.85, 1.1)
                ground_put(k, a, 0.32, rng.uniform(0, TAU), (s, s, s))
                if rng.random() < 0.4:
                    ground_put('kendi', a + rng.choice((-0.45, 0.45)), 0.3, rng.uniform(0, TAU), (0.9, 0.9, 0.9))
        if rng.random() < 0.25:
            a = spot(0.5)
            if a is not None:
                ground_put('keranjang', a, 0.35, rng.uniform(0, TAU))
        if rng.random() < 0.22:
            a = spot(1.45)
            if a is not None:
                ground_put('bangku', a, 0.3, math.atan2(d3[1], d3[0]))
        elif rng.random() < 0.12:
            a = spot(0.8)
            if a is not None:
                ground_put('batu_naik', a, 0.36, math.atan2(d3[1], d3[0]))
        if o['opn'] >= 2.6 and rng.random() < 0.12:
            a, out, yaw = (o['a0'] + o['a1']) / 2 + rng.uniform(-1.5, 1.5), rng.uniform(1.0, 1.4), rng.uniform(0, TAU)
            if tambat:                             # stage 5: posts in the lanes are removed except the furniture of physika houses (bake key)
                ground_put('tiang_tambat', a, out, yaw)


def _house(acc, perab, h, ctx, stats):
    """One house into acc (mesh) and perab (furniture of physika houses; None = same as acc, as instances).
    Records the roof and yard surfaces in h['atap'] = [(polygon, z, obstacle, kind)] and the things already there in
    h['isi'] = [(x, y, r)] for _isi_atap."""
    rng = random.Random(SEED * 1000 + h['idx'])
    near = h['near']; phys = h['wave'] == 'umar'
    side = perab if perab is not None else acc
    def put_body(kind, pos, rot=(0, 0, 0), scl=(1, 1, 1)):       # attached to the house: real when physika
        if phys:
            acc.put(P.part(kind), pos, rot, scl)
        else:
            acc.inst(P.K[kind], pos, rot, scl)
    h['atap'], h['isi'] = [], []
    def put_side(kind, pos, rot=(0, 0, 0), scl=(1, 1, 1)):       # detached from the house: always instances
        side.inst(P.K[kind], pos, rot, scl)
        if kind in ('naungan', 'pelepah', 'kendi_b'):
            e = 1.2 if kind == 'pelepah' else 0.0
            h['isi'].append((pos[0] + e * math.cos(rot[2]), pos[1] + e * math.sin(rot[2]), {'naungan': 1.7, 'pelepah': 1.2}.get(kind, 0.4)))
    z0, h1, top = h['z0'], h['h1'], h['top']
    q = h['quad']; cw = _area(q) < 0
    up = h['upper']
    full_up = bool(up) and abs(_area(up[0])) > 0.8 * abs(_area(h['poly']))
    th = rng.uniform(0.45, 0.6)
    # walled yard: large one-storey house, not physika
    yard = (not phys and not up and abs(_area(q)) > 80 and min(np.hypot(*(np.array(q[3]) - q[0])), np.hypot(*(np.array(q[2]) - q[1]))) > 8.0
            and rng.random() < 0.55)
    if yard:
        f = rng.uniform(0.5, 0.62)
        Qf = lambda u, v: tuple((1 - v) * ((1 - u) * np.array(q[0]) + u * np.array(q[1])) + v * ((1 - u) * np.array(q[3]) + u * np.array(q[2])))
        corners = _ccw([Qf(0, 0), Qf(1, 0), Qf(1, f), Qf(0, f)])
    else:
        corners = _ccw(q)
    # lower body
    if full_up:
        par_h, par_t = 0.0, 0.0
    elif rng.random() < 0.2:
        par_h, par_t = 0.15, 0.2
    else:
        par_h, par_t = rng.uniform(0.3, 0.6), rng.uniform(0.22, 0.3)
    if h1 - par_h - z0 < 2.7:
        par_h = max(0.0, min(par_h, h1 - z0 - 2.7)); par_t = 0.2 if par_h > 0 else 0.0
    zr = h1 - par_h
    S = _body_spec(rng, h, near, h['mat'], par_h, par_t, [], h['zg'])
    ops, opn = _openings(rng, h, ctx, corners, S['rc'], z0, zr, h['zg'], near, th)
    for o in ops:
        o['depths'] = [(dp, mm or S['mat']) for dp, mm in o['depths']]
    S['openings'] = ops
    if near and par_h > 0.2:
        S['dips'] = [(s0, s0 + rng.uniform(0.6, 1.6), -rng.uniform(0.06, 0.18)) for s0 in [rng.uniform(0, 30) for _ in range(rng.randint(0, 3))]]
    info = P.house_body(acc, corners, z0, h1, S); info['z0'] = z0
    _decorate(acc, put_body, info, ops, S, near, rng, th, S['mat'])
    stats['doors'] += sum(1 for o in ops if o['kind'] != 'win'); stats['wins'] += sum(1 for o in ops if o['kind'] == 'win')
    if near:
        _beam_ends(put_body, info, rng, (h1 - 0.22) if full_up else (zr - 0.22))
        if par_h > 0:                                          # spouts on the open sides
            es = [i for i in range(4) if opn[i] >= 1.0] or [int(np.argmax(opn))]
            e = rng.choice(es); T, Ls = info['T'], info['L']
            lo, hi = T[e] + 0.5, Ls[e] - T[(e + 1) % 4] - 0.5
            if hi > lo:
                d3, n3, _ = _frame3(info, e)
                p = info['wall_pt'](e, rng.uniform(lo, hi), zr + 0.05, -0.32)
                put_body('talang', p, (0, rng.uniform(0.04, 0.12), math.atan2(n3[1], n3[0])), (0.32 + rng.uniform(0.35, 0.6), 1, 1))
        for o in ops:
            if o['kind'] != 'win' and o['opn'] >= 2.0 and rng.random() < 0.2 and o['zt'] + 0.45 < h['zcam'] - CAM_CLEAR:
                _awning(perab if phys else acc, info, o, rng)
                stats['awnings'] += 1
        _street_items(put_side, rng, ctx, info, ops, opn, tambat=phys or h['idx'] % 4 == 0)
    # upper body
    upper_poly = None
    if up:
        uc = _ccw(up[0]); upper_poly = uc
        z0u = (h1 - 0.05) if full_up else (zr - 0.05)
        par_u = rng.uniform(0.25, 0.5); par_tu = rng.uniform(0.2, 0.26)
        if top - par_u - z0u < 2.4:
            par_u = max(0.12, top - z0u - 2.4)
        umat = h.get('umat', h['mat'])
        Su = _body_spec(rng, h, near, umat, par_u, par_tu, [], None)
        zru = top - par_u
        Qu, Du, Nu, Lu = P.frame(uc)
        ext = []; roof_e = []
        for i in range(4):
            m = (Qu[i] + Qu[(i + 1) % 4]) / 2 + Nu[i] * 0.4
            (ext if not gb._inside(h['poly'], m[0], m[1], 0.0) else roof_e).append(i)
        if full_up:
            opsu, _ = _openings(rng, h, ctx, uc, Su['rc'], z0u, zru, z0u + 0.05 - 0.6, near, th * 0.85, door_edges=[], win_edges=ext)
        else:
            opsu, _ = _openings(rng, h, ctx, uc, Su['rc'], z0u, zru, z0u + 0.05 - 0.6, near, th * 0.85,
                                door_edges=roof_e, door_sill=_q(zr + 0.05), win_edges=ext)
        for o in opsu:
            o['depths'] = [(dp, mm or Su['mat']) for dp, mm in o['depths']]
        Su['openings'] = opsu
        if near:
            Su['dips'] = [(s0, s0 + rng.uniform(0.5, 1.2), -rng.uniform(0.05, 0.14)) for s0 in [rng.uniform(0, 20) for _ in range(rng.randint(0, 2))]]
        infu = P.house_body(acc, uc, z0u, top, Su); infu['z0'] = z0u
        _decorate(acc, put_body, infu, opsu, Su, near, rng, th * 0.85, Su['mat'])
        if near:
            _beam_ends(put_body, infu, rng, zru - 0.2)
        h['atap'].append((infu['roof'], zru, None, 'atas'))
    if not full_up:
        h['atap'].append((info['roof'], zr, upper_poly, 'bawah'))
    # lower roof: roof hatch, fronds, jar, shade; ladder
    if (near or h['dist'] < MID_ROOF) and not full_up and par_h > 0:
        if rng.random() < 0.35:
            p = _hatch(acc, rng, info['roof'], zr, upper_poly)
            if p:
                h['isi'].append((*p, 0.8))
        _roof_items(put_side, rng, h, info['roof'], zr, upper_poly, h['zcam'],
                    shade=near)
    if near and not full_up:
        if rng.random() < 0.3:
            reach = h1 + 0.45
            cand = [i for i in range(4) if opn[i] >= 1.6]
            if cand and reach < h['zcam'] - CAM_CLEAR:
                e = rng.choice(cand); T, Ls = info['T'], info['L']
                lo, hi = T[e] + 0.6, Ls[e] - T[(e + 1) % 4] - 0.6
                busy = [(o['a0'] - 0.5, o['a1'] + 0.5) for o in ops if o['e'] == e]
                for _ in range(8):
                    a = rng.uniform(lo, hi) if hi > lo else None
                    if a is not None and all(a < b0 or a > b1 for b0, b1 in busy):
                        p = info['wall_pt'](e, a, 0.0); g = float(terrain.height(p[0], p[1]))
                        _ladder(put_side, info, e, a, g, reach, rng); stats['ladders'] += 1
                        break
    if yard:
        h['atap'].append((P.inset_poly(_ccw([Qf(0, f), Qf(1, f), tuple(q[2]), tuple(q[3])]), 0.6), h['zg'], None, 'halaman'))
        _yard(acc, rng, h, q, f, near, cw, ctx, S['mat'])
        stats['yards'] += 1

def _yard(acc, rng, h, q, f, near, cw, ctx, mw):
    """Yard wall on the back part of the footprint (from v = f to the back side), plank gate on the back side."""
    A, B, C, D = (np.array(p, float) for p in q)
    Qf = lambda u, v: (1 - v) * ((1 - u) * A + u * B) + v * ((1 - u) * D + u * C)
    path = [Qf(1, f - 0.5), C, D, Qf(0, f - 0.5)]            # side B -> C -> D -> side A (the ends run into the house body)
    if cw:
        path = path[::-1]                                    # make CCW: right normal = outside
    dense = [path[0]]; seg_id = [0]
    for k in range(3):
        a, b = path[k], path[k + 1]; L = float(np.linalg.norm(b - a)); n = max(1, int(math.ceil(L / (1.0 if near else 50))))
        for i in range(1, n + 1):
            dense.append(a + (b - a) * i / n); seg_id.append(k)
    # gate in the middle of the back side (segment 1)
    gm = (path[1] + path[2]) / 2; dgate = (path[2] - path[1]) / np.linalg.norm(path[2] - path[1]); gw = 1.1
    g0, g1 = gm - dgate * gw / 2, gm + dgate * gw / 2
    run1, run2 = [], []
    for i, p in enumerate(dense):
        if seg_id[i] == 0 or (seg_id[i] == 1 and np.dot(p - gm, dgate) < -gw / 2):
            run1.append(p)
        elif seg_id[i] == 2 or (seg_id[i] == 1 and np.dot(p - gm, dgate) > gw / 2):
            run2.append(p)
    run1.append(g0); run2.insert(0, g1)
    hy = rng.uniform(1.9, 2.35); zb0 = h['z0']
    prof = [(0.0, 'b', 0.0), (0.0, 't', -0.06), (-0.06, 't', 0.0), (-0.34, 't', 0.0), (-0.4, 't', -0.06), (-0.4, 'b', 0.0)]
    cap = 'mud'
    mats = [mw, cap, cap, cap, mw, mw]
    for run in (run1, run2):
        if len(run) < 2:
            continue
        nr = P.miter_normals(run)
        zt = [float(terrain.height(p[0], p[1])) + hy + (rng.uniform(-0.08, 0.05) if near else 0.0) for p in run]
        P.loft(acc, run, nr, prof, [zb0] * len(run), zt, mats)
    # plank gate
    d3 = np.array([dgate[0], dgate[1], 0.0]); n2 = np.array([dgate[1], -dgate[0]]); n3 = np.array([n2[0], n2[1], 0.0])
    gz = float(terrain.height(gm[0], gm[1]))
    for k in range(4):
        c = np.array([gm[0], gm[1], gz]) + d3 * (-gw / 2 + gw * (k + 0.5) / 4) - n3 * 0.2 + np.array([0, 0, 0.9])
        P.box(acc, c, d3, n3, (0, 0, 1), gw / 8 - 0.01, 0.025, 0.9 - 0.015 * (k % 3), 'palm_wood')
    P.box(acc, np.array([gm[0], gm[1], gz + 1.9]) - n3 * 0.2, d3, n3, (0, 0, 1), gw / 2 + 0.25, 0.2, 0.07, 'palm_wood')
    # yard contents
    if near:
        poly = _ccw([tuple(Qf(0, f + 0.05)), tuple(Qf(1, f + 0.05)), tuple(C), tuple(D)])
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        for kind in rng.sample(['kendi_b', 'kendi', 'keranjang', 'pelepah', 'bangku'], rng.randint(1, 3)):
            for _ in range(15):
                x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
                g = 0.6 if kind not in ('pelepah', 'bangku') else 1.4
                if gb._inside(poly, x, y, -g):
                    acc.inst(P.K[kind], (x, y, float(terrain.height(x, y)) - 0.02), (0, 0, rng.uniform(0, TAU)),
                             (0.7, 1, 1) if kind == 'pelepah' else (1, 1, 1))
                    break


# ---------------------------------------------------------------------------------------------------- enclosures and porticoes

class Ring:
    """Wall line `key` as a path parameterised by arc length s (m, counter-clockwise): points, outward normals, doors."""

    def __init__(self, L, key, gates, n=2880):
        self.key = key; self.th = np.linspace(0, TAU, n + 1)
        r = np.asarray(L.r_wall(key, self.th), float); a = self.th + gb.ROT
        X = np.stack([r * np.cos(a), r * np.sin(a)], 1); X[-1] = X[0]
        T = np.roll(X[:-1], -1, axis=0) - np.roll(X[:-1], 1, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
        N = np.stack([T[:, 1], -T[:, 0]], 1)
        self.X, self.N = X, np.concatenate([N, N[:1]])
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]); self.len = float(self.s[-1])
        skip = gb._wall_skip(L, key, gates); no = np.array([skip(float(t)) for t in self.th[:-1]])
        st = [i for i in range(n) if no[i] and not no[i - 1]]
        self.gates = []                                   # (s start, s end) of the door openings
        for i in st:
            j = i
            while no[j % n]:
                j += 1
            self.gates.append((float(self.s[i]), float(self.s[j % n]) + (self.len if j >= n else 0.0)))

    def at(self, s):
        q = np.mod(s, self.len)
        x = np.stack([np.interp(q, self.s, self.X[:, k]) for k in (0, 1)], -1); m = np.stack([np.interp(q, self.s, self.N[:, k]) for k in (0, 1)], -1)
        return x, m / np.linalg.norm(m, axis=-1, keepdims=True)

    def xyz(self, s, v, z):
        """Points (I x J x 3) from arc s (I), outward offset v and height z (I x J)."""
        x, n = self.at(s); v = np.broadcast_to(v, (len(s), np.shape(v)[-1])); z = np.broadcast_to(z, v.shape)
        return np.concatenate([x[:, None, :] + n[:, None, :] * v[..., None], z[..., None]], -1)

    def one(self, s, v):
        """(point, tangent direction, outward normal) of one place."""
        x, n = self.at(np.array([s])); n = n[0]; return x[0] + n * v, np.array([-n[1], n[0]]), n

    def s_of(self, th):
        return float(np.interp(th % TAU, self.th, self.s))

    def s_near(self, c, v):
        """s whose offset line v is closest to point c."""
        q = self.X + self.N * v; return float(self.s[int(np.argmin((q[:, 0] - c[0]) ** 2 + (q[:, 1] - c[1]) ** 2))])

    def walls(self, s0, s1):
        """Pieces of [s0, s1] without the door openings; s1 may exceed the loop length."""
        cut = sorted((a + k * self.len, b + k * self.len) for a, b in self.gates for k in (-1, 0, 1, 2))
        out, s = [], s0
        for a, b in cut:
            if b <= s or a >= s1:
                continue
            if a > s: out.append((s, a))
            s = max(s, b)
        if s < s1: out.append((s, s1))
        return [(a, b) for a, b in out if b - a > 0.05]

    def gate_dist(self, s):
        return min(abs((s - (a + b) / 2 + self.len / 2) % self.len - self.len / 2) for a, b in self.gates)

def _yaw(v):
    return math.atan2(v[1], v[0])

def _dinding(acc, R, s0, s1, st, seed, zb=-0.1, ds=0.34):
    """Closed wall segment: uneven layered faces, protruding plinth, rounded top of uneven height.
    st: t2 (thickness/2), top(s, x, y) -> z, alas (plinth height), bat (batter), amp (relief m), bahan (plinth, body, top)."""
    I = max(2, int(math.ceil((s1 - s0) / ds)) + 1); s = np.linspace(s0, s1, I); x, n = R.at(s)
    zt = np.asarray(st['top'](s, x[:, 0], x[:, 1]), float); t2, bat, al = st['t2'], st['bat'], st['alas']
    z_m = float(zt.mean()); body = np.arange(al + 0.05, z_m - 0.28, st.get('dz', 0.42))
    lev = [(zb, 'b')] + ([(al * 0.55, 'b'), (al, 'b')] if zb < al else []) + [(z, 'b') for z in body if z > zb + 0.05] + [(-0.15, 't'), (-0.04, 't')]
    m_al, m_bd, m_pk = st['bahan']; amp = st['amp']
    def side(sg, sd):
        V, Z, mats = [], [], []
        for k, (z, md) in enumerate(lev):
            zz = np.full(I, z) if md == 'b' else zt + z
            o = t2 + (0.045 if (md == 'b' and z <= al + 1e-6) else 0.0) - bat * np.maximum(zz, 0) - (0.03 if z == -0.04 else 0.0)
            j = amp * (0.6 * P.vnoise(s, zz * 1.4, 0.9, sd) + 0.4 * P.vnoise(s, zz * 1.6, 0.36, sd + 1)) * (0.4 if zb < al and k == 0 else 1.0)
            V.append(sg * (o + j)); Z.append(zz)
        return V, Z
    Vo, Zo = side(1, seed); Vi, Zi = side(-1, seed + 7)
    V = np.stack(Vo + [Vo[-1] * 0.4] + Vi[::-1], 1); Z = np.stack(Zo + [zt + 0.02] + Zi[::-1], 1); J = V.shape[1]; nl = len(lev)
    bh = []
    for j in range(J - 1):
        q = j if j < nl - 1 else (nl - 1 if j <= nl else J - 2 - j)          # layer numbers (symmetric outside-inside)
        lo = lev[q][0] if q < nl - 1 else 9
        bh.append(m_pk if q >= nl - 2 else (m_al if (zb < al and q < nl - 1 and lev[q][1] == 'b' and lo < al - 1e-6) else m_bd))
    U = np.stack([np.repeat(s[:, None], J, 1), Z], -1); U[:, nl - 1:nl + 2, 1] = Z[:, nl - 1:nl + 2] + V[:, nl - 1:nl + 2]
    b = len(acc.V); acc.sheet(R.xyz(s, V, Z), bh, U, smooth=False)
    acc.f(tuple(b + j for j in range(J)), m_bd); acc.f(tuple(b + (I - 1) * J + j for j in reversed(range(J))), m_bd)
    if zb > 0:                                                                 # segment above a door: the underside
        for i in range(I - 1):
            acc.f((b + i * J, b + i * J + J - 1, b + (i + 1) * J + J - 1, b + (i + 1) * J), m_bd)
    return s, zt

def _batu_puncak(acc, R, s, zt, rng, p=0.72, step=0.46):
    """Irregular stones on top of the wall (instances)."""
    q = s[0] + 0.3
    while q < s[-1] - 0.25:
        if rng.random() < p:
            x, t, n = R.one(q, rng.uniform(-0.09, 0.09)); k = rng.uniform(0.75, 1.15)
            acc.inst(P.K[f'batu_puncak{rng.randrange(3)}'], (x[0], x[1], float(np.interp(q, s, zt)) + rng.uniform(-0.03, 0.035)),
                     (rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), _yaw(t) + rng.uniform(-0.3, 0.3)), (k, k, k * rng.uniform(0.8, 1.2)))
        q += step * rng.uniform(0.75, 1.3)

def _finish(acc, name, coll, wave, span):
    ob = acc.to_object(name, coll); z = np.array([v[2] for v in acc.V])
    t_in, t_out, d_in, d_out = span
    era.span(ob, t_in, t_out, 'grow', 'sink', d_in, d_out, height=float(z.max() - z.min())); ob['wave'] = wave
    return ob

def _umar(L, gates, coll, rng):
    """Umar's low wall, 1.5-1.8 m: local stone with rough mud plaster, stone plinth, rounded top with loose stones,
    stone piers either side of the doors, small oil lamps on top of them (instances; positions from the grey-box)."""
    W = gb.UMAR_WALL; R = Ring(L, 'umar', gates); skip = gb._wall_skip(L, 'umar', gates); ph = [rng.uniform(0, TAU) for _ in range(2)]
    def ztop(th):
        return W['h'] + W['dh'] * L.wall_h(th) + 0.03 * np.sin(41 * th + ph[0]) + 0.02 * np.sin(113 * th + ph[1])
    st = dict(t2=W['th'] / 2, top=lambda s, x, y: ztop(np.interp(np.mod(s, R.len), R.s, R.th)), alas=0.42, bat=0.03, amp=0.035, dz=0.36,
              bahan=('early_ring_batu', 'early_ring_lumpur', 'early_ring_lumpur'))
    acc = P.Acc()
    a0 = R.gates[0][1]
    for k, (a, b) in enumerate(R.walls(a0, a0 + R.len)):
        s, zt = _dinding(acc, R, a, b, st, 638 + 20 * k); _batu_puncak(acc, R, s, zt, rng, 0.4, 0.55)
        for q in (a, b):                                                       # door piers: stacks of large stones
            x, t, n = R.one(q, 0.0)
            for i in range(4):
                P.rock(acc, (x[0], x[1], 0.16 + 0.40 * i), 0.36 - 0.015 * i, 0.38 - 0.015 * i, 0.215, 900 + 11 * k + i + int(q), yaw=_yaw(t), n=8)
    for c, t, th in gb._along(L, 'umar', 0.0, W['lamp_step'], skip=skip):
        acc.inst(P.K['lampu'], (c[0], c[1], float(ztop(th)) + 0.012), (0, 0, _yaw(t) + rng.uniform(-0.3, 0.3)))
    t_in, d_in, t_out, d_out = gb.T_UMAR_WALL
    return _finish(acc, 'umar_dinding', coll, 'umar', (t_in, t_out, d_in, d_out))


# Wooden portico style. dz: height difference from Uthman; rusak: chance of patches/wear per bay; rumbai: fringe length.
KAYU = {
    'utsman': dict(dz=0.0, tiang=[f'tiang_u{i}' for i in range(6)], h_tiang=3.31, balok=['balok_u0', 'balok_u1', 'balok_u2'], goyang=0.065,
                   rusak=1.0, rumbai=1.0, bahan=('early_ring_batu', 'early_ring_batu', 'early_ring_lumpur'), amp=0.042, puncak=0.75, lampu=2),
    'zubair': dict(dz=0.20, tiang=['tiang_z0', 'tiang_z1'], h_tiang=3.51, balok=['balok_z0', 'balok_z1'], goyang=0.02,
                   rusak=0.7, rumbai=0.7, bahan=('early_ring_batu', 'early_ring_plester', 'early_ring_lumpur'), amp=0.022, puncak=0.35, lampu=2),
}

def _posts(L, R, key):
    """Posts identical to the grey-box: [(point, s, angle)] around the whole loop."""
    Pp = gb.PORTICO[key]; v = -Pp['depth'] + 0.05
    return [(np.array(c), R.s_near(c, v), th) for c, t, th in gb._along(L, key, v, Pp['post'])]

def _serambi_kayu(L, R, key, parts, coll, rng, span_of):
    """Single-row roofed portico: stone wall, wooden posts and beams, rafters, fronds, mud. parts: [(name, s0, s1)];
    one piece = one object. All per-bay randomness is drawn for the whole loop so that the joints between pieces match."""
    Pp = gb.PORTICO[key]; dep = Pp['depth']; G = KAYU[key]; dz = G['dz']; sd = {'utsman': 646, 'zubair': 684}[key]
    posts = _posts(L, R, key); n = len(posts); sp = np.array([p[1] for p in posts]); o = np.argsort(sp); posts = [posts[i] for i in o]; sp = sp[o]
    hz = np.array([rng.uniform(-1, 1) * G['goyang'] for _ in posts]); sg = np.array([rng.uniform(0.03, 0.10) * (1 if key == 'utsman' else 0.45) for _ in posts])
    se = np.concatenate([[sp[-1] - R.len], sp, [sp[0] + R.len]]); he = np.concatenate([hz[-1:], hz, hz[:1]]); ge = np.concatenate([sg[-1:], sg, sg[:1]])
    def front(s):
        """Height variation of the front edge: uneven post heads and sag between posts."""
        q = np.mod(s, R.len); i = np.clip(np.searchsorted(se, q, side='right') - 1, 0, len(se) - 2)
        f = (q - se[i]) / (se[i + 1] - se[i]); return he[i] * (1 - f) + he[i + 1] * f - ge[i] * np.sin(np.pi * f)
    # patches, worn areas, bays without mud: (s, u) ellipses around the whole loop; u = 0 wall .. 1 front edge
    ev = []; k = 0
    while k < n:
        w = sp[(k + 1) % n] - sp[k] + (R.len if k == n - 1 else 0); c = sp[k] + w / 2; r = rng.random()
        if r < 0.13 * G['rusak']:
            ev.append(('aus', c + rng.uniform(-0.5, 0.5), 0.55, w * rng.uniform(0.42, 0.62), 0.75, 1.0, 6))           # open frond bays
        elif r < 0.42:
            ev.append(('tambal', c, 0.5, w * rng.uniform(0.5, 1.0), 0.72, rng.random(), 6))                            # re-mudded bays
        for _ in range(rng.choice((0, 1, 1, 2))):
            ev.append(('tambal', c + rng.uniform(-1.5, 1.5), rng.uniform(0.1, 0.9), rng.uniform(0.35, 1.1), rng.uniform(0.14, 0.34), rng.random(), 2))
        if rng.random() < 0.40 * G['rusak']:
            ev.append(('aus', c + rng.uniform(-1.5, 1.5), rng.uniform(0.80, 1.05), rng.uniform(0.35, 0.95), rng.uniform(0.12, 0.30), 1.0, 2))
        if rng.random() < 0.16 * G['rusak']:
            ev.append(('aus', c + rng.uniform(-1.5, 1.5), rng.uniform(0.2, 0.7), rng.uniform(0.25, 0.6), rng.uniform(0.07, 0.16), 1.0, 2))
        k += 1
    def fields(s, u):
        A = {'tambal': np.zeros(u.shape), 'aus': np.zeros(u.shape), 'tamwarna': np.full(u.shape, 0.5)}
        for kind, c, uc, rs, ru, val, pw in ev:
            d = (s - c + R.len / 2) % R.len - R.len / 2
            if not (np.abs(d) < rs * 1.05).any(): continue
            f = np.clip(1.0 - ((np.abs(d / rs) ** pw)[:, None] + np.abs((u - uc) / ru) ** pw), 0, 1)
            if kind == 'tambal':
                w = f > A['tambal']; A['tamwarna'][w] = val
            A[kind] = np.maximum(A[kind], f)
        return A
    zw = Pp['clear'] + Pp['roof'] + 0.3
    st = dict(t2=0.4, top=lambda s, x, y: zw + 0.05 * P.vnoise(x, y, 1.9, sd) + 0.02 * P.vnoise(x, y, 0.5, sd + 1), alas=0.5, bat=0.012,
              amp=G['amp'], bahan=G['bahan'])
    kas = []; q = 0.25                                                         # rafters around the whole loop
    while q < R.len - 0.15:
        kas.append((q, rng.randrange(3), rng.uniform(0.18, 0.55), rng.uniform(-0.05, 0.05), rng.uniform(-0.01, 0.012))); q += rng.uniform(0.42, 0.60)
    objs = []
    for pi, (nm, s0, s1) in enumerate(parts):
        acc = P.Acc(); closed = s1 - s0 > R.len - 1e-3
        def mine(s, s0=s0):
            return (s - s0) % R.len < (s1 - s0) - 1e-9 or closed
        a0 = R.gates[0][1] if closed else s0
        for k, (a, b) in enumerate(R.walls(a0, a0 + (s1 - s0))):
            s, zt = _dinding(acc, R, a, b, st, sd + 20 * k + 200 * pi); _batu_puncak(acc, R, s, zt, rng, G['puncak'])
        for a, b in R.gates:                                                   # doors: date palm trunk frames, three lintel beams, wall above
            if not mine((a + b) / 2): continue
            s, zt = _dinding(acc, R, a, b, dict(st, alas=0.0, amp=0.02), sd + 5, zb=2.86); _batu_puncak(acc, R, s, zt, rng, G['puncak'])
            x0, t0, n0 = R.one(a, 0.0); x1, _, _ = R.one(b, 0.0); d = (x1 - x0) / np.linalg.norm(x1 - x0)
            for v in (-0.26, 0.0, 0.26):
                acc.inst(P.K[G['balok'][0]], (x0[0] + n0[0] * v, x0[1] + n0[1] * v, 2.76), (rng.uniform(-0.3, 0.3), 0, _yaw(d)),
                         (float(np.linalg.norm(x1 - x0)) / 3.0, 1.15, 1.15))
            for e, x in ((0.10, x0), (-0.10, x1)):
                for v in (-0.24, 0.24):
                    acc.inst(P.K['kasau_u0'], (x[0] + d[0] * e + n0[0] * v, x[1] + d[1] * e + n0[1] * v, -0.05), (0, -math.pi / 2, rng.uniform(0, TAU)), (2.72 / 3.75, 1.7, 1.7))
        # roof
        I = max(3, int(round((s1 - s0) / 0.17)) + 1); s = np.linspace(s0, s1, I); x, nn = R.at(s); fr = front(s)
        xf, yf = x[:, 0] - nn[:, 0] * dep, x[:, 1] - nn[:, 1] * dep
        rag = 0.17 * P.vnoise(xf, yf, 1.5, sd + 2) + 0.09 * P.vnoise(xf, yf, 0.45, sd + 3) + 0.04 * P.vnoise(xf, yf, 0.18, sd + 4)
        vf = -(dep + 0.17) + rag; J = 23; u = np.concatenate([np.linspace(0, 0.97, J - 1), [1.0]]); U = np.repeat(u[None], I, 0)
        A = fields(s, U); V = -0.33 + (vf[:, None] + 0.33) * U; X = R.xyz(s, V, 0 * V); px, py = X[..., 0], X[..., 1]
        wear = np.clip((A['aus'] - 0.25) / 0.5, 0, 1)
        gel = 0.042 * P.vnoise(px, py, 2.1, sd + 5) + 0.018 * P.vnoise(px, py, 0.62, sd + 6) + 0.006 * np.cos(TAU * s / 0.51)[:, None]
        Z = 3.785 + dz + fr[:, None] * U + gel - 0.055 * U + 0.022 * np.clip(A['tambal'] * 3 - 1, 0, 1) - 0.075 * wear + 0.07 * np.clip(1 - U / 0.06, 0, 1)
        zf = Z[:, -1]                                                          # front edge: rounded, down to the frond layer
        V2 = np.concatenate([V, np.stack([vf - 0.035, vf - 0.03, vf + 0.10], 1)], 1); Z2 = np.concatenate([Z, np.stack([zf - 0.035, zf - 0.10, zf - 0.17], 1)], 1)
        ext = lambda a: np.concatenate([a, np.repeat(a[:, -1:], 3, 1)], 1); UV = np.stack([np.repeat(s[:, None], J + 3, 1), V2 - (Z2 - 3.8) * (np.arange(J + 3) >= J)], -1)
        acc.sheet(R.xyz(s, V2, Z2), 'early_atap_lumpur', UV, True, {k: ext(a) for k, a in A.items()})
        vp = vf - 0.10 - 0.09 * (1 + P.vnoise(xf, yf, 0.5, sd + 8))              # frond layer: top, edge, underside
        wp = np.array([0.0, 0.35, 0.7, 1.0]); Vt = -0.31 + (vp[:, None] + 0.31) * wp; Zt = 3.615 + dz + fr[:, None] * wp - 0.02 * wp
        V3 = np.concatenate([Vt, Vt[:, ::-1]], 1); Z3 = np.concatenate([Zt, Zt[:, ::-1] - 0.055], 1)
        acc.sheet(R.xyz(s, V3, Z3), 'early_anyam', np.stack([np.repeat(s[:, None], 8, 1), V3], -1), False)
        if not closed:                                                         # cross-section at the sector boundaries
            for i in (0, I - 1):
                q = [acc.v(p) for p in R.xyz(s[i:i + 1], np.concatenate([V2[i:i + 1], V3[i:i + 1, 4:]], 1), np.concatenate([Z2[i:i + 1], Z3[i:i + 1, 4:]], 1))[0]]
                acc.f(tuple(q if i == 0 else q[::-1]), 'early_anyam')
        # fringe, rafters, posts, beams
        q = s0 + 0.3
        while q < s1 - 0.1:
            i = min(int((q - s0) / (s1 - s0) * (I - 1)), I - 1); xx, t, m = R.one(q, float(vp[i]) + 0.10); k = G['rumbai'] * rng.uniform(0.55, 1.25)
            acc.inst(P.K[f'rumbai{rng.randrange(3)}'], (xx[0], xx[1], 3.60 + dz + float(fr[i]) - rng.uniform(0.0, 0.03)), (rng.uniform(-0.12, 0.06), 0, _yaw(t) + rng.uniform(-0.12, 0.12)), (1.0, k, k))
            q += rng.uniform(0.50, 0.85)
        for q, kd, out, dy, dzz in kas:
            if not mine(q): continue
            xx, t, m = R.one(q, -dep - out); f = float(front(np.array([q]))[0]); L0 = dep + out - 0.2
            acc.inst(P.K[f'kasau_u{kd}'], (xx[0], xx[1], 3.475 + dz + f + dzz), (rng.uniform(0, TAU), math.atan2(f, L0), _yaw(m) + dy), (L0 / 3.75, 1, 1))
        for k, (c, sk, th) in enumerate(posts):
            if not mine(sk): continue
            c2 = posts[(k + 1) % n][0]; d = c2 - c; Lb = float(np.linalg.norm(d)); d /= Lb; h1, h2 = hz[k], hz[(k + 1) % n]
            acc.inst(P.K[rng.choice(G['tiang'])], (c[0], c[1], 0.0), (rng.uniform(-1, 1) * G['goyang'] * 0.35, rng.uniform(-1, 1) * G['goyang'] * 0.35, _yaw(d) + (math.pi if rng.random() < 0.5 else 0) + rng.uniform(-0.06, 0.06)),
                     (1, 1, (G['h_tiang'] + h1) / G['h_tiang']))
            lat = (0.045 if k % 2 else -0.045) if key == 'utsman' else 0.0; m = np.array([d[1], -d[0]])
            acc.inst(P.K[rng.choice(G['balok'])], (c[0] + m[0] * lat, c[1] + m[1] * lat, 3.31 + dz + h1 + (0.008 if k % 2 else 0.0)), (rng.uniform(-0.12, 0.12), -math.atan2(h2 - h1, Lb), _yaw(d)), (Lb / 3.0, 1, 1))
            # contents: hanging lamps, mats, water jars; the path in front of doors is left clear
            sm = sk + Lb / 2; gd = R.gate_dist(sm); g = lambda x: float(terrain.height(x[0], x[1]))
            if k % G['lampu'] == 0:
                xx, t, m = R.one(sm, -dep * 0.52); acc.inst(P.K['lampu_gantung'], (xx[0], xx[1], 3.42 + dz), (0, 0, rng.uniform(0, TAU)))
            if gd > 4.0:
                q = sm - Lb / 2 + rng.uniform(0.2, 0.7)
                while q < sm + Lb / 2 - 0.4:
                    if rng.random() < 0.72:
                        xx, t, m = R.one(q, rng.uniform(-2.35, -1.75)); acc.inst(P.K[f'tikar{rng.randrange(2)}'], (xx[0], xx[1], g(xx) + 0.05), (0, 0, _yaw(t) + rng.uniform(-0.10, 0.10) + (math.pi if rng.random() < 0.5 else 0)), (1, rng.uniform(0.9, 1.1), 1))
                    q += rng.uniform(1.18, 1.5)
                r = rng.random()
                if r < 0.16:
                    for e in range(rng.randint(1, 3)):
                        xx, t, m = R.one(sm + 0.75 * e - 0.6, -0.82); acc.inst(P.K['gentong'], (xx[0], xx[1], g(xx)), (0, 0, rng.uniform(0, TAU)), (1, 1, rng.uniform(0.9, 1.05)))
                elif r < 0.34:
                    xx, t, m = R.one(sm, -0.72); acc.inst(P.K['tikar_gulung'], (xx[0], xx[1], g(xx) + 0.03), (0, 0, _yaw(m) + rng.uniform(-0.1, 0.1)))
        # on the roof: frond bundles for repairs, weight stones at the edge, spouts
        q = s0 + rng.uniform(1, 6)
        while q < s1 - 2:
            r = rng.random(); i = min(int((q - s0) / (s1 - s0) * (I - 1)), I - 1)
            if r < 0.35:
                j = rng.randint(6, 13); xx = R.xyz(s[i:i + 1], V[i:i + 1, j:j + 1], Z[i:i + 1, j:j + 1])[0, 0]; _, t, m = R.one(q, 0)
                acc.inst(P.K['pelepah_ikat'], (xx[0], xx[1], xx[2] + 0.01), (0, 0, _yaw(t) + rng.uniform(-0.35, 0.35) + math.pi * rng.randrange(2)), (rng.uniform(0.8, 1.05), 1.2, 1))
            elif r < 0.75:
                for e in range(rng.randint(2, 5)):
                    ii = min(I - 1, i + int(e * rng.uniform(1.5, 3.5))); j = rng.randint(19, 21); xx = R.xyz(s[ii:ii + 1], V[ii:ii + 1, j:j + 1], Z[ii:ii + 1, j:j + 1])[0, 0]
                    kk = rng.uniform(0.45, 0.75); acc.inst(P.K[f'batu_puncak{rng.randrange(3)}'], (xx[0], xx[1], xx[2] + 0.03), (0, 0, rng.uniform(0, TAU)), (kk, kk, kk))
            else:
                xx, t, m = R.one(q, float(vf[i]) + 0.45); acc.inst(P.K['talang'], (xx[0], xx[1], float(Z[i, -2]) + 0.0), (0, 0.10, _yaw(-m)), (1.05, 1.3, 1.3))
            q += rng.uniform(2.5, 6.5)
        objs.append(_finish(acc, nm, coll, key, span_of(pi)))
    return objs

def _sektor(R, s):
    """Arc of sector s (same angular bounds as the grey-box)."""
    a = R.s_of(gb.TH_SECT0 + TAU * s / gb.N_SECT); b = R.s_of(gb.TH_SECT0 + TAU * (s + 1) / gb.N_SECT)
    return a, b if b > a else b + R.len

def _utsman(L, gates, coll, rng):
    R = Ring(L, 'utsman', gates); t_in, d_in, t_out, d_out = gb.T_UTSMAN
    return _serambi_kayu(L, R, 'utsman', [('utsman_serambi', 0.0, R.len)], coll, rng, lambda k: (t_in, t_out, d_in, d_out))

def _zubair(L, gates, coll, rng):
    R = Ring(L, 'zubair', gates); parts = [(f'zubair_serambi_{s}', *_sektor(R, s)) for s in range(gb.N_SECT)]
    return _serambi_kayu(L, R, 'zubair', parts, coll, rng, lambda k: (gb.T_ZUBAIR_IN[0], gb.T_WALID0 + gb.T_WALID_STEP * k - 0.3, gb.T_ZUBAIR_IN[1], 0.4))

def _walid(L, gates, coll, rng):
    """al-Walid's portico (709): reused marble columns, round arches with abstract mosaic facing the courtyard, teak plank
    ceiling and roof, Syumaisi stone wall with pilasters. Columns where the grey-box posts are, same roof height (4.3 m)."""
    Pp = gb.PORTICO['walid']; dep = Pp['depth']; R = Ring(L, 'walid', gates); posts = sorted(_posts(L, R, 'walid'), key=lambda p: p[1]); n = len(posts)
    zw = Pp['clear'] + Pp['roof'] + 0.3; z1 = Pp['clear'] + Pp['roof']
    st = dict(t2=0.4, top=lambda s, x, y: zw - 0.05 + 0.006 * P.vnoise(x, y, 1.5, 709), alas=0.55, bat=0.004, amp=0.008, dz=0.8,
              bahan=('early_ring_kuning', 'early_ring_kuning', 'early_ring_plester'))
    for s in range(gb.N_SECT):
        s0, s1 = _sektor(R, s); ts = gb.T_WALID0 + gb.T_WALID_STEP * s; acc = P.Acc()
        mine = lambda q, s0=s0, s1=s1: (q - s0) % R.len < (s1 - s0) - 1e-9
        for k, (a, b) in enumerate(R.walls(s0, s1)):
            _dinding(acc, R, a, b, st, 709 + 20 * k + 200 * s, ds=0.5)
            m = max(1, int(round((b - a) / 6.0)))
            for i in range(m + 1):
                xx, t, nn = R.one(a + 0.36 + (b - a - 0.72) * i / m, 0.42); acc.inst(P.K['pilaster'], (xx[0], xx[1], 0.0), (0, 0, _yaw(-t)))
        for a, b in R.gates:
            if not mine((a + b) / 2): continue
            _dinding(acc, R, a, b, dict(st, alas=0.0), 709, zb=3.02, ds=0.5)
            x0, _, _ = R.one(a, 0); x1, _, _ = R.one(b, 0); d = x1 - x0; acc.inst(P.K['ambang'], (*((x0 + x1) / 2), 2.62), (0, 0, _yaw(d)), (float(np.linalg.norm(d)) / 3.62, 1, 1))
        I = max(3, int(round((s1 - s0) / 0.5)) + 1); q = np.linspace(s0, s1, I)      # roof planks (top) and ceiling planks (bottom)
        V = np.repeat(np.array([[-0.34, -1.3, -2.3, -dep - 0.12, -dep - 0.12, -0.34]]), I, 0); x, nn = R.at(q)
        lift = 0.012 * P.vnoise(x[:, 0], x[:, 1], 2.3, 710)[:, None]
        Z = np.concatenate([z1 + 0.03 + lift - np.array([[0.0, 0.01, 0.02, 0.03]]), np.full((I, 2), 4.05)], 1)
        acc.sheet(R.xyz(q, V, Z), ['early_jati_atap', 'early_jati_atap', 'early_jati_atap', 'early_jati_atap', 'early_jati_atap'], np.stack([np.repeat(q[:, None], 6, 1), V], -1), False)
        for i in (0, I - 1):
            f = [acc.v(p) for p in R.xyz(q[i:i + 1], V[i:i + 1], Z[i:i + 1])[0]]; acc.f(tuple(f if i == 0 else f[::-1]), 'early_jati')
        for k, (c, sk, th) in enumerate(posts):
            if not mine(sk): continue
            c2 = posts[(k + 1) % n][0]; d = c2 - c; Lb = float(np.linalg.norm(d)); d /= Lb; yaw = _yaw(-d); mid = (c + c2) / 2
            acc.inst(P.K['kolom'], (c[0], c[1], 0.0), (0, 0, yaw + (math.pi / 2) * rng.randrange(4)))
            acc.inst(P.K['lengkung'], (mid[0], mid[1], 0.0), (0, 0, yaw), (Lb / 3.0 + 0.004, 1, 1))
            m = np.array([d[1], -d[0]]); acc.inst(P.K['plafon'], (mid[0] + m[0] * 0.2, mid[1] + m[1] * 0.2, 4.05), (0, 0, yaw), (Lb / 3.0, (dep - 0.6) / 3.2, 1))
            if k % 2 == 0:
                xx, t, nn = R.one(sk + Lb / 2, -dep * 0.52); acc.inst(P.K['lampu_gantung'], (xx[0], xx[1], 3.98), (0, 0, rng.uniform(0, TAU)), (1, 1, 1.25))
            if R.gate_dist(sk + Lb / 2) > 4.0:
                for e in (0.55, 1.75):
                    if rng.random() < 0.7:
                        xx, t, nn = R.one(sk + e, -1.95); acc.inst(P.K[f'tikar{rng.randrange(2)}'], (xx[0], xx[1], float(terrain.height(xx[0], xx[1])) + 0.05), (0, 0, _yaw(t) + rng.uniform(-0.05, 0.05)))
        i0 = int(math.ceil(s0 / 0.9)); 
        for i in range(i0, int(math.ceil(s1 / 0.9))):                          # cover battens over the plank joints
            xx, t, nn = R.one(0.9 * i, -0.4); acc.inst(P.K['bilah'], (xx[0], xx[1], z1 + 0.028), (0, 0, _yaw(-nn)), (dep - 0.32, 1, 1))
        _finish(acc, f'walid_serambi_{s}', coll, 'walid', (ts, gb.T_WALID_OUT0 + gb.T_WALID_OUT_STEP * s, gb.D_WALID_IN, gb.D_WALID_OUT))


# ---------------------------------------------------------------------------------------------------- roof clutter (10-26 s)

# things on roofs: (kind, weight, space radius m); 'halaman' (yard) = also in house yards
ISI_ATAP = [('naungan_kain', 0.7, 2.0), ('naungan_b', 0.9, 2.2), ('naungan', 0.6, 1.6), ('jemuran', 1.1, 1.5), ('kurma_jemur', 1.1, 1.0), ('tikar0', 1.3, 1.0),
            ('tikar1', 1.0, 1.0), ('kayu_bakar', 0.9, 0.8), ('pelepah_ikat', 1.2, 1.3), ('tannur', 0.4, 0.7), ('sekat', 0.9, 1.6), ('tumpuk_bata', 0.7, 0.7),
            ('gentong', 0.6, 0.5), ('kendi_b', 1.3, 0.4), ('kendi', 0.9, 0.35), ('keranjang', 1.2, 0.4), ('lubang', 1.0, 1.0), ('tikar_gulung', 0.5, 0.7)]
DI_TANAH = ('naungan_kain', 'naungan_b', 'jemuran', 'kayu_bakar', 'pelepah_ikat', 'tannur', 'gentong', 'kendi_b', 'keranjang', 'tumpuk_bata', 'tikar0')

def _tampak(t, h, m=1.06):
    """True if the box of house h (with 2.2 m of roof clutter) touches the film camera frame at second t."""
    pos, aim, lens = camera.at(float(t)); pos = np.array(pos); fw = np.array(aim) - pos; fw /= np.linalg.norm(fw)
    rt = np.cross(fw, (0, 0, 1.0)); rt /= np.linalg.norm(rt); up = np.cross(rt, fw); pts = []
    Q = [np.array(p, float) for p in h['poly']]; Q += [(a + b) / 2 for a, b in zip(Q, Q[1:] + Q[:1])]
    for p in Q:
        for z in (h['z0'], h['top'] + 2.2):
            d = np.array([p[0], p[1], z]) - pos; w = float(d @ fw)
            if w > 0.5: pts.append((float(d @ rt) / w * lens / 18.0, float(d @ up) / w * lens / 18.0 * 16 / 9))
    if not pts: return False
    x, y = zip(*pts); return min(x) < m and max(x) > -m and min(y) < m and max(y) > -m

def _isi_atap(houses, asal, coll):
    """Patched mud sheets and roof furniture (instances) for houses still standing after act 1, so that their roofs
    read from 100-260 m. Separate 'isi_atap_*' objects with the same origin and sinking schedule as their house objects.
    Act 1 does not change: houses seen at any time in 0-10.2 s only get clutter afterwards; the mud sheets fade
    in and the things grow one by one during P.T_TUMBUH. ob['perabot'] = 1: not a physika_fx collider, so the bake
    key does not change."""
    t1 = np.arange(0.0, 10.21, 0.1); T0, T1 = P.T_TUMBUH; grup = {}; n_it = 0
    nama = [k for k, _, _ in ISI_ATAP]; bobot = [w for _, w, _ in ISI_ATAP]; jari = {k: r for k, _, r in ISI_ATAP}
    for h in houses:
        if h['wave'] in ('umar', 'utsman'): continue
        tumbuh = any(_tampak(t, h) for t in t1)
        if tumbuh and h['t_out'] < T1 + 1.0: continue
        acc = grup.setdefault((h['key'], tumbuh), P.Acc()); rng = random.Random(SEED * 77 + h['idx'])
        rona = rng.random(); pas = list(h['isi'])
        for poly, z, rintang, jenis in h['atap']:
            poly = _ccw([tuple(p) for p in poly]); A = abs(_area(poly))
            if A < 4: continue
            q = [np.array(p) for p in poly]; tanah = jenis == 'halaman'
            if not tanah:                                                      # mud sheet
                lu, lv = np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[3] - q[0]); I, J = max(4, int(lu / 0.6)), max(4, int(lv / 0.6))
                U, V = np.meshgrid(np.linspace(0, 1, I + 1), np.linspace(0, 1, J + 1), indexing='ij'); e = 0.985
                U2, V2 = 0.5 + (U - 0.5) * e, 0.5 + (V - 0.5) * e
                XY = ((1 - V2) * (1 - U2))[..., None] * q[0] + ((1 - V2) * U2)[..., None] * q[1] + (V2 * U2)[..., None] * q[2] + (V2 * (1 - U2))[..., None] * q[3]
                x, y = XY[..., 0], XY[..., 1]; tam, aus, wrn = np.zeros(x.shape), np.zeros(x.shape), np.full(x.shape, 0.5)
                for _ in range(rng.randint(2, 5) + int(A / 45)):
                    cx, cy = rng.random(), rng.random(); ru, rv = rng.uniform(0.5, 2.6) / lu, rng.uniform(0.5, 2.2) / lv
                    f = np.clip(1 - ((U - cx) / ru) ** 2 - ((V - cy) / rv) ** 2, 0, 1); w = f > tam; wrn[w] = rng.random(); tam = np.maximum(tam, f)
                for _ in range(rng.choice((0, 1, 1, 2))):
                    cx, cy = rng.random(), rng.random(); ru, rv = rng.uniform(0.3, 1.2) / lu, rng.uniform(0.3, 1.0) / lv; aus = np.maximum(aus, np.clip(1 - ((U - cx) / ru) ** 2 - ((V - cy) / rv) ** 2, 0, 1))
                Z = z + 0.05 + 0.012 * P.vnoise(x, y, 1.4, h['idx']) + 0.05 * np.clip(1 - np.minimum(np.minimum(U, 1 - U) * lu, np.minimum(V, 1 - V) * lv) / 0.35, 0, 1)
                acc.sheet(np.stack([x, y, Z], -1), 'early_atap_rumah_t' if tumbuh else 'early_atap_rumah', np.stack([U * lu, V * lv], -1), True, dict(tambal=tam, aus=aus, tamwarna=wrn, rona=np.full(x.shape, 0.02 + 0.96 * rona)))
            xs, ys = [p[0] for p in poly], [p[1] for p in poly]; k = int(round(A / rng.uniform(9, 17))) + rng.randint(0, 2); sudah = {}
            for _ in range(min(k, 16)):
                kind = rng.choices(nama, bobot)[0]
                if (tanah and kind not in DI_TANAH) or (kind in ('naungan', 'naungan_b', 'naungan_kain') and (A < 28 or z + 2.3 > h['zcam'] - CAM_CLEAR or sudah.get('teduh'))) or sudah.get(kind, 0) >= 3: continue
                r = jari[kind]
                for _ in range(14):
                    x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys)); g = min(r * 0.8, 1.5)
                    if not _in_poly(poly, x, y, g) or (rintang and gb._inside(rintang, x, y, g)) or any(math.hypot(x - a, y - b) < r + c for a, b, c in pas): continue
                    pas.append((x, y, r)); e = q[1] - q[0]; yaw = _yaw(e) + rng.choice((0, math.pi / 2, math.pi, -math.pi / 2)) + rng.uniform(-0.12, 0.12)
                    zz = float(terrain.height(x, y)) if tanah else z + 0.055; s = rng.uniform(0.88, 1.08); acc.inst(P.K[kind], (x, y, zz), (0, 0, yaw), (s, s, s)); n_it += 1
                    sudah[kind] = sudah.get(kind, 0) + 1; sudah['teduh'] = sudah.get('teduh') or kind.startswith('naungan'); break
            if not tanah and rng.random() < 0.30 and z + 1.7 < h['zcam'] - CAM_CLEAR:                       # frond lattice along one side of the parapet
                i = rng.randrange(4); a, b = q[i], q[(i + 1) % 4]; L = float(np.linalg.norm(b - a)); d = (b - a) / max(L, 1e-6); nn = np.array([-d[1], d[0]]); m = int((L - 0.6) / 2.25)
                if m >= 1 and not (rintang and gb._inside(rintang, *((a + b) / 2 + nn * 0.4), 0.3)):
                    for j in range(rng.randint(1, m)):
                        c = a + d * (1.45 + 2.25 * j) + nn * 0.10; acc.inst(P.K['pagar_pelepah'], (c[0], c[1], z + 0.05), (rng.uniform(-0.05, 0.05), 0, _yaw(d)), (1, 1, rng.uniform(0.95, 1.25))); n_it += 1
    n = 0; seg = 0
    for (key, tumbuh), acc in sorted(grup.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        rumah = asal.get(key)
        if rumah is None or not (acc.F or acc.IP): continue
        r2 = random.Random(SEED + len(acc.IP)); mulai = [era.frame(T0) + (T1 - T0 - 0.5) * era.FPS * r2.random() for _ in acc.IP] if tumbuh else None
        ob = acc.to_object('isi_atap_' + rumah.name.replace('rumah_', '') + ('_t' if tumbuh else ''), coll, origin=rumah.location, mulai=mulai)
        h0 = next(h for h in houses if h['key'] == key)
        era.span(ob, T0 if tumbuh else None, h0['t_out'], mode_in='pop', mode_out=h0['mode'], dur_out=h0['dur'], height=_height(acc) + 0.2); ob['wave'] = h0['wave']; ob['perabot'] = 1
        n += 1; seg += len(acc.F)
    print(f'[early] roof clutter: {n} objects, {n_it} items (instances), {seg} roof sheet faces', flush=True)


# ---------------------------------------------------------------------------------------------------- build

def _height(acc):
    z = [v[2] for v in acc.V] + [p[2] for p in acc.IP]
    return (max(z) - min(z)) if z else 1.0

def build(scene):
    t0 = time.time()
    rng = random.Random(SEED)                # random order exactly the same as greybox.early.build
    coll = geo.coll(NAME)
    L = gb.Layout(rng)
    alleys, gates = gb._alleys(rng, L)
    houses = gb._pack(rng, L, alleys)
    gb._schedule(rng, L, houses)
    gb._massing(rng, houses)
    houses = gb._camera_guard(houses)
    P.make_protos()
    ctx = Ctx(houses); _prep(ctx, houses)
    stats = dict(doors=0, wins=0, awnings=0, ladders=0, yards=0)
    groups = {}
    for h in houses:
        groups.setdefault(h['key'], []).append(h)
    n_obj = 0; phys = []; asal = {}
    for key, hs in sorted(groups.items(), key=lambda kv: (kv[1][0]['t_out'], str(kv[0]))):
        h0 = hs[0]
        nm = f'rumah_{h0["wave"]}_{h0["t_out"]:05.2f}' + (f'_s{key[1]}' if h0['wave'] == 'walid' else '')
        if h0['wave'] == 'umar':
            perab = P.Acc()
            for k, h in enumerate(hs):
                acc = P.Acc()
                _house(acc, perab, h, ctx, stats)
                ob = acc.to_object(f'{nm}_{k:02d}', coll)
                H = _height(acc)
                era.span(ob, None, h['t_out'], mode_out=h['mode'], dur_out=h['dur'], height=H + 0.2)
                ob['wave'] = 'umar'; ob['n_rumah'] = 1; ob['physika'] = 'runtuh_debu'
                ob['t_collapse'] = float(h['t_out']); ob['house_h'] = round(float(H), 2)
                phys.append((ob.name, h['t_out'], len(acc.F)))
                n_obj += 1
            if perab.IP or perab.F:
                ob = perab.to_object(nm.replace('rumah_', 'perabot_'), coll)
                era.span(ob, None, h0['t_out'], mode_out='sink', dur_out=h0['dur'], height=max(_height(perab), 1.0))
                ob['wave'] = 'umar'; ob['perabot'] = 1
        else:
            acc = P.Acc()
            for h in hs:
                _house(acc, None, h, ctx, stats)
            ob = acc.to_object(nm, coll)
            era.span(ob, None, h0['t_out'], mode_out=h0['mode'], dur_out=h0['dur'], height=_height(acc) + 0.2)
            ob['wave'] = h0['wave']; ob['n_rumah'] = len(hs); asal[key] = ob
            n_obj += 1
    _isi_atap(houses, asal, coll)
    rng2 = random.Random(SEED + 638)
    _umar(L, gates, coll, rng2)
    _utsman(L, gates, coll, rng2)
    _zubair(L, gates, coll, random.Random(SEED + 684))
    _walid(L, gates, coll, random.Random(SEED + 709))
    waves = {}
    for h in houses:
        waves[h['wave']] = waves.get(h['wave'], 0) + 1
    nf = sum(len(o.data.polygons) for o in coll.all_objects if o.type == 'MESH')
    print(f'[early] houses {len(houses)} in {n_obj} objects (near {sum(1 for h in houses if h["near"])}); '
          f'{len(coll.all_objects)} collection objects; {nf} faces; waves {waves}; {stats}; {time.time() - t0:.0f} s', flush=True)
    for nm, t, f in phys:
        print(f'[early] physika {nm} t_collapse {t:.2f} faces {f}', flush=True)
