"""Grey-box open courtyard of the Abbasid-Ottoman mosque (22-58 s): floor, mataf, lamp posts, stone paths,
courtyard buildings (docs/research/E_ottoman_mosque.md, the section on the courtyard contents, Burckhardt ±1814; lib/plan.py).

All inside plan.COURT (portico face). Ellipses on the mosque axis (plan.ROT), centred on the Ka'bah (0, 0).
  22-26 s     Abbasid gravel in the courtyard, growing bay by bay after the houses of module early that sink (formula
              early._schedule: al-Mansur sector 60-250 degrees at 22 s, al-Mahdi at 24 s, radial 46-116 m). Inside
              the strip ellipse (plan.MATAF_OTT, 41.5 x 39.5 m) the shared sand floor (build_animatic) stays visible.
  30.5 s      Ottoman arrangement: marble mataf (22 x 20 m), second floor (6 m), building strip (13.5 m); 32 gilded
              lamp posts with chains and 7 glass lamps per span; 7 stone paths from the courtyard edge to the strip, toward
              the plan.CAUSEWAYS doors; the Ottoman Maqam Ibrahim building (6 columns, iron railing, pyramidal roof) + its stone.
  30.5-36 s   the plan.COURT_BLDG courtyard buildings grow at their own t_in, sink at t_out.
  55.0 s      all courtyard floors vanish as the shared marble floor appears (build_animatic);
              the lamp posts sink at 56.5-57 s.
Height: z 0 = mataf floor (lib/coords; the Ka'bah, Hijr, Maqam and crowd stand at z 0) and the shared sand floor
(build_animatic) peaks at z 0.01, so the mataf cannot be lowered below z 0.01. Other modules take the courtyard
to be at z ±0 (arcades: Abbasid portico floor 0, Ottoman 0.3; open-ground crowd at z 0), so the courtyard is made thin at z 0.06
and the mataf at z 0.02 (a 4 cm step, not 0.2 m). The stone paths are 0.23 m above the gravel (z 0.29, flush with the Ottoman
portico floor). Z_COURT = 0.22 gives the full 0.2 m step if arcades and crowd are raised by 0.2 m too.
plan.COURT_BLDG['rot'] is read as the bearing of axis w (clockwise from north), not degrees from +X: with that
reading the Maqam Hanafi is parallel to the Hijr wall and the inner Bab al-Salam arch faces the Ka'bah exactly.
The wheeled stair is shifted out of the Maqam building (plan.COURT_BLDG footprint overlaps OSM Maqam 473301379).
"""
import math
import bpy, bmesh
from lib import era, plan, osm
from lib.mats import M, PALETTE

NAME = 'halaman'

MO, CB, CO, A = plan.MATAF_OTT, plan.COURT_BLDG, plan.COURT, plan.ABBASID
Z_MATAF = 0.02            # top of the marble mataf (shared sand floor: z 0.01)
Z_COURT = 0.06            # top of the second floor, strip, gravel (0.22 = mataf 0.2 m lower, see docstring)
H_CAUSE, W_CAUSE = 0.23, 3.5
T_OTT = 30.5
T_FLOOR_OUT = 55.0        # build_animatic: lantai_marmer appears (pop) at 55 s
T_POLE_IN, T_POLE_OUT = 30.6, 56.5
T_MAQAM = (30.5, 56.0)    # kaaba.py: maqam_batu vanishes at 30.5 s, maqam_kini grows at 56-56.8 s
T_STONE_OUT = 56.5        # the stone stays until the maqam_kini cylinder (r 0.75 m) is tall enough to cover it
D_IN, D_OUT = 0.8, 0.6
N_ANG, N_RAD = 160, 5     # polar angles of the floor rings, radial divisions of the gravel
POLE_OFF, POLE_CLR = 0.35, 0.9   # posts just outside the mataf edge; clearance to building footprints

KX, KY = plan.to_local(0.0, 0.0)          # Ka'bah in mosque axes (plan local)
CU0, CU1, CV0, CV1 = CO['u0'] - KX, CO['u1'] - KX, CO['v0'] - KY, CO['v1'] - KY   # courtyard relative to the Ka'bah
R_M = (MO['rx'], MO['ry'])
R_P = (MO['rx'] + MO['pave2'], MO['ry'] + MO['pave2'])
R_B = (R_P[0] + MO['band'], R_P[1] + MO['band'])


# ---------------------------------------------------------------- base geometry (relative to Ka'bah, mosque axes)

def W(u, v):
    return plan.to_world(u, v, c=(0.0, 0.0))


def Lc(x, y):
    return plan.to_local(x, y, c=(0.0, 0.0))


def r_ell(r, phi):
    return 1.0 / math.sqrt((math.cos(phi) / r[0]) ** 2 + (math.sin(phi) / r[1]) ** 2)


def r_rect(phi):
    c, s = math.cos(phi), math.sin(phi); out = []
    if c > 1e-9: out.append(CU1 / c)
    if c < -1e-9: out.append(CU0 / c)
    if s > 1e-9: out.append(CV1 / s)
    if s < -1e-9: out.append(CV0 / s)
    return min(out)


def P(r, phi):
    return W(r * math.cos(phi), r * math.sin(phi))


def angles():
    tau = 2 * math.pi
    a = [tau * k / N_ANG for k in range(N_ANG)]
    for u, v in ((CU1, CV1), (CU0, CV1), (CU0, CV0), (CU1, CV0)):
        c = math.atan2(v, u) % tau
        if min(abs(c - x) for x in a) > 1e-4:
            a.append(c)
    return sorted(a)


def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def _in_poly(p, poly):
    x, y = p; ins = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            ins = not ins
    return ins


def _seg_d(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy + 1e-12)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def d_poly(p, poly):
    if _in_poly(p, poly):
        return 0.0
    return min(_seg_d(p, poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly)))


def d_polys(pa, pb):
    """Shortest distance between two polygons (0 if overlapping)."""
    if any(_in_poly(p, pb) for p in pa) or any(_in_poly(p, pa) for p in pb):
        return 0.0
    return min(min(d_poly(p, pb) for p in pa), min(d_poly(p, pa) for p in pb))


def clip_rect(poly, u0, u1, v0, v1):
    """Sutherland-Hodgman: polygon (u, v) clipped by an axis-aligned rectangle."""
    for axis, lim, keep_gt in ((0, u0, True), (0, u1, False), (1, v0, True), (1, v1, False)):
        out = []
        for i in range(len(poly)):
            a, b = poly[i - 1], poly[i]
            ina = (a[axis] >= lim) if keep_gt else (a[axis] <= lim)
            inb = (b[axis] >= lim) if keep_gt else (b[axis] <= lim)
            if inb:
                if not ina:
                    f = (lim - a[axis]) / (b[axis] - a[axis]); out.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
                out.append(b)
            elif ina:
                f = (lim - a[axis]) / (b[axis] - a[axis]); out.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
        poly = out
    return poly


class Frame:
    """Building frame: s along axis w, t along axis d. ang = degrees from +X (CCW)."""
    def __init__(self, cx, cy, ang):
        self.c = (cx, cy); a = math.radians(ang); self.ca, self.sa = math.cos(a), math.sin(a); self.ang = ang

    def p(self, s, t):
        return (self.c[0] + s * self.ca - t * self.sa, self.c[1] + s * self.sa + t * self.ca)

    def rect(self, s0, s1, t0, t1):
        return [self.p(s0, t0), self.p(s1, t0), self.p(s1, t1), self.p(s0, t1)]

    def flip(self):
        return Frame(self.c[0], self.c[1], self.ang + 180.0)


def bearing_to_math(b):
    return 90.0 - b


# ---------------------------------------------------------------- mesh collector

class MB:
    """World vertices/faces with a material name per face -> one object."""
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, verts, faces, mat):
        o = len(self.v); self.v.extend(verts)
        self.f.extend(tuple(o + i for i in fc) for fc in faces); self.m.extend([mat] * len(faces))

    def prism(self, poly, z0, z1, mat):
        if _area(poly) < 0:
            poly = poly[::-1]
        n = len(poly)
        verts = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
        faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(verts, faces, mat)

    def loft(self, rings, mat, cap0=True, cap1=True):
        """rings = [(poly xy, z)] with equal point counts; a one-point polygon = apex."""
        verts, faces, idx = [], [], []
        for poly, z in rings:
            if len(poly) > 2 and _area(poly) < 0:
                poly = poly[::-1]
            idx.append(list(range(len(verts), len(verts) + len(poly))))
            verts += [(x, y, z) for x, y in poly]
        for a, b in zip(idx[:-1], idx[1:]):
            if len(a) == 1:
                faces += [(a[0], b[(k + 1) % len(b)], b[k]) for k in range(len(b))]
            elif len(b) == 1:
                faces += [(a[k], a[(k + 1) % len(a)], b[0]) for k in range(len(a))]
            else:
                n = len(a); faces += [(a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]) for k in range(n)]
        if cap0 and len(idx[0]) > 2: faces.append(tuple(idx[0][::-1]))
        if cap1 and len(idx[-1]) > 2: faces.append(tuple(idx[-1]))
        self.add(verts, faces, mat)

    def box(self, F, s0, s1, t0, t1, z0, z1, mat):
        self.prism(F.rect(s0, s1, t0, t1), z0, z1, mat)

    def cyl(self, x, y, r, z0, z1, mat, seg=8, r1=None, phase=0.0):
        ring = lambda rr: [(x + rr * math.cos(phase + 2 * math.pi * k / seg), y + rr * math.sin(phase + 2 * math.pi * k / seg))
                           for k in range(seg)]
        r1 = r if r1 is None else r1
        self.loft([(ring(r), z0), (ring(r1) if r1 > 1e-4 else [(x, y)], z1)], mat)

    def dome(self, x, y, r, z0, mat, seg=12, rings=4, point=0.0):
        R = []
        for k in range(rings):
            a = 0.5 * math.pi * k / rings; rr = r * math.cos(a)
            R.append(([(x + rr * math.cos(2 * math.pi * i / seg), y + rr * math.sin(2 * math.pi * i / seg)) for i in range(seg)],
                      z0 + r * math.sin(a)))
        R.append(([(x, y)], z0 + r * (1.0 + point)))
        self.loft(R, mat)

    def side(self, F, profile, s0, s1, mat):
        """Profile (t, z) in the vertical plane of frame F, extruded from s0 to s1."""
        n = len(profile)
        if _area(profile) < 0:
            profile = profile[::-1]
        verts = [(*F.p(s0, t), z) for t, z in profile] + [(*F.p(s1, t), z) for t, z in profile]
        faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self.add(verts, faces, mat)

    def beam(self, p, q, w, h, mat):
        """Slender bar from 3D point p to q (section w horizontal x h vertical)."""
        dx, dy = q[0] - p[0], q[1] - p[1]; ln = math.hypot(dx, dy)
        nx, ny = (-dy / ln * w / 2, dx / ln * w / 2) if ln > 1e-6 else (w / 2, 0.0)
        e = h / 2
        verts = []
        for c in (p, q):
            verts += [(c[0] - nx, c[1] - ny, c[2] - e), (c[0] + nx, c[1] + ny, c[2] - e),
                      (c[0] + nx, c[1] + ny, c[2] + e), (c[0] - nx, c[1] - ny, c[2] + e)]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self.add(verts, faces, mat)

    def hcyl(self, c, axis, r, half, mat, seg=10):
        """Horizontal cylinder (wheel): centre c (x, y, z), horizontal axis (unit), half length half."""
        ax, ay = axis; nx, ny = -ay, ax
        verts = []
        for sgn in (-1, 1):
            for k in range(seg):
                a = 2 * math.pi * k / seg; ca, sa = math.cos(a) * r, math.sin(a) * r
                verts.append((c[0] + sgn * half * ax + ca * nx, c[1] + sgn * half * ay + ca * ny, c[2] + sa))
        faces = [tuple(range(seg - 1, -1, -1)), tuple(range(seg, 2 * seg))]
        faces += [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)]
        self.add(verts, faces, mat)

    def band(self, a, b, outline, thick, mat):
        """Upright slab from world point a to b; outline [(s, z)] with s the distance from a."""
        dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy)
        ux, uy = dx / ln, dy / ln; nx, ny = -uy * thick / 2, ux * thick / 2
        n = len(outline)
        verts = [(a[0] + ux * s + nx, a[1] + uy * s + ny, z) for s, z in outline]
        verts += [(a[0] + ux * s - nx, a[1] + uy * s - ny, z) for s, z in outline]
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        self.add(verts, faces, mat)


_local = {}
LOCAL_MATS = {   # name: (sRGB colour, roughness)
    'gravel':     ((0.42, 0.38, 0.32), 0.95),
    'pave2':      ((0.80, 0.78, 0.72), 0.8),
    'band':       ((0.66, 0.60, 0.49), 0.85),
    'iron':       ((0.07, 0.07, 0.07), 0.6),
    'lamp_glass': ((0.92, 0.88, 0.74), 0.3),
}


def _mat(name):
    if name in PALETTE:
        return M(name)
    if name not in _local or _local[name].name not in bpy.data.materials:
        col, rough = LOCAL_MATS[name]
        col = tuple(c ** 2.2 for c in col)
        m = bpy.data.materials.new('gb_halaman_' + name); m.use_nodes = True
        b = m.node_tree.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
        m.diffuse_color = (*col, 1)
        _local[name] = m
    return _local[name]


def _make(name, mb, coll):
    xs = [p[0] for p in mb.v]; ys = [p[1] for p in mb.v]; z0 = min(p[2] for p in mb.v)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - cx, y - cy, z - z0) for x, y, z in mb.v], [], mb.f)
    names = list(dict.fromkeys(mb.m)); idx = {n: i for i, n in enumerate(names)}
    for n in names:
        me.materials.append(_mat(n))
    me.polygons.foreach_set('material_index', [idx[n] for n in mb.m])
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free(); me.update()
    ob = bpy.data.objects.new(name, me); ob.location = (cx, cy, z0)
    coll.objects.link(ob)
    return ob


def _emit(name, mb, coll, t_in, t_out, mode_in='grow', mode_out='sink', d_in=D_IN, d_out=D_OUT):
    ob = _make(name, mb, coll)
    era.span(ob, t_in, t_out, mode_in, mode_out, d_in, d_out)
    return ob


# ---------------------------------------------------------------- floor

def t_gravel(x, y):
    """Gravel appears after the early-module house at this point sinks (copy of formula early._schedule + D_ABB)."""
    u, v = plan.to_local(x, y)
    ang = math.degrees(math.atan2(v, u)) % 360
    t0 = A['t_mansur'] if 60 <= ang <= 250 else A['t_mahdi']
    f = min(1.0, max(0.0, (math.hypot(u, v) - 46) / 70))
    return round((t0 + 1.4 * f + 0.7) / 0.2) * 0.2


def floors(coll, ANG):
    n = len(ANG); tau = 2 * math.pi
    nxt = lambda k: ANG[(k + 1) % n] + (tau if k == n - 1 else 0.0)
    out = []
    # gravel: from the strip ellipse to the courtyard edge, per polar bay, grouped by appearance second
    groups = {}
    for k in range(n):
        a0, a1 = ANG[k], nxt(k)
        ri = (r_ell(R_B, a0), r_ell(R_B, a1)); ro = (r_rect(a0), r_rect(a1))
        for j in range(N_RAD):
            f0, f1 = j / N_RAD, (j + 1) / N_RAD
            rr = lambda i, f: ri[i] + (ro[i] - ri[i]) * f
            cell = [P(rr(0, f0), a0), P(rr(1, f0), a1), P(rr(1, f1), a1), P(rr(0, f1), a0)]
            cx = sum(p[0] for p in cell) / 4; cy = sum(p[1] for p in cell) / 4
            groups.setdefault(t_gravel(cx, cy), MB()).prism(cell, 0.0, Z_COURT, 'gravel')
    for t in sorted(groups):
        out.append(_emit(f'halaman_kerikil_{t:05.2f}', groups[t], coll, t, T_FLOOR_OUT, 'pop', 'pop'))
    # Ottoman arrangement: marble mataf, second floor, building strip (rings with the same angles as the gravel)
    mb = MB(); mb.prism([P(r_ell(R_M, a), a) for a in ANG], 0.0, Z_MATAF, 'marble')
    out.append(_emit('halaman_mataf_marmer', mb, coll, T_OTT, T_FLOOR_OUT, 'pop', 'pop'))
    for nm, r0, r1, mat, t in (('halaman_lantai_kedua', R_M, R_P, 'pave2', T_OTT + 0.1),
                               ('halaman_pita_bangunan', R_P, R_B, 'band', T_OTT + 0.2)):
        mb = MB()
        for k in range(n):
            a0, a1 = ANG[k], nxt(k)
            mb.prism([P(r_ell(r0, a0), a0), P(r_ell(r0, a1), a1), P(r_ell(r1, a1), a1), P(r_ell(r1, a0), a0)],
                     0.0, Z_COURT, mat)
        out.append(_emit(nm, mb, coll, t, T_FLOOR_OUT, 'pop', 'pop'))
    return out


def causeway_polys():
    """7 stone paths: line Ka'bah -> door (plan.gate + wall_point), from the courtyard edge to the outer edge of the strip."""
    res = []
    for key in plan.CAUSEWAYS:
        _, side, pos, _, _ = plan.gate(key)
        gu, gv = plan.wall_point(side, pos)
        du, dv = gu - KX, gv - KY; phi = math.atan2(dv, du)
        r0, r1 = r_ell(R_B, phi) - 0.5, r_rect(phi) + 3.0
        c, s = math.cos(phi), math.sin(phi); nu, nv = -s * W_CAUSE / 2, c * W_CAUSE / 2
        poly = [(r0 * c - nu, r0 * s - nv), (r1 * c - nu, r1 * s - nv), (r1 * c + nu, r1 * s + nv), (r0 * c + nu, r0 * s + nv)]
        poly = clip_rect(poly, CU0, CU1, CV0, CV1)
        res.append((key, [W(u, v) for u, v in poly], phi))
    return res


def causeways(coll):
    mb = MB()
    for key, poly, _ in causeway_polys():
        mb.prism(poly, 0.0, Z_COURT + H_CAUSE, 'pave2')
    return _emit('halaman_jalur_batu', mb, coll, T_OTT + 0.4, T_FLOOR_OUT, 'grow', 'pop', 0.5, 0.0)


# ---------------------------------------------------------------- courtyard buildings

def maqam_xy():
    mq = osm.way_xy(473301379)
    return (sum(p[0] for p in mq) / len(mq), sum(p[1] for p in mq) / len(mq))


MQ_R = 1.5                # radius of the Maqam's column circle
MQ_PLINTH = 1.85


def maqam_poly():
    mx, my = maqam_xy(); a0 = math.radians(bearing_to_math(56.3))
    return [(mx + MQ_PLINTH * math.cos(a0 + k * math.pi / 3), my + MQ_PLINTH * math.sin(a0 + k * math.pi / 3)) for k in range(6)]


def bldg_frames():
    """Frame of each plan.COURT_BLDG building (rot = bearing of axis w). The stair is shifted out of the Maqam if needed."""
    fr = {}
    for k, d in CB.items():
        fr[k] = Frame(d['xy'][0], d['xy'][1], bearing_to_math(d['rot']))
    # stair: the plan footprint overlaps the Maqam building (OSM Maqam 2.2 m from the stair centre): shift away from the Maqam
    d = CB['tangga']; mq = maqam_xy(); mpoly = maqam_poly()
    ux, uy = d['xy'][0] - mq[0], d['xy'][1] - mq[1]; L = math.hypot(ux, uy); ux, uy = ux / L, uy / L
    F = fr['tangga']; step = 0.0
    while d_polys(F.rect(-d['w'] / 2, d['w'] / 2, -d['d'] / 2, d['d'] / 2), mpoly) < 0.6 and step < 8.0:
        step += 0.1
        F = Frame(d['xy'][0] + ux * step, d['xy'][1] + uy * step, F.ang)
    fr['tangga'] = F
    return fr


def footprints():
    """Courtyard building footprints {name: (world xy polygon, t_in, t_out)}, for other modules (e.g. crowds avoid them).
    The stair is already shifted; the Ottoman Maqam Ibrahim is included."""
    fr = bldg_frames()
    out = {k: (footprint(k, fr[k]), CB[k]['t_in'], CB[k]['t_out']) for k in CB}
    out['maqam_ibrahim'] = (maqam_poly(), T_MAQAM[0], T_MAQAM[1])
    return out


def footprint(key, F):
    d = CB[key]
    return F.rect(-d['w'] / 2, d['w'] / 2, -d['d'] / 2, d['d'] / 2)


def hanafi(mb, F, w, d):
    hw, hd = w / 2, d / 2
    mb.box(F, -hw, hw, -hd, hd, 0.0, 0.35, 'marble')
    S = [-hw + 0.4 + i * (w - 0.8) / 4 for i in range(5)]; T = [-hd + 0.4, 0.0, hd - 0.4]
    posts = [(s, t) for s in S for t in T if t != 0.0 or s in (S[0], S[-1])]          # 12 columns around
    for s, t in posts:
        x, y = F.p(s, t)
        mb.cyl(x, y, 0.17, 0.35, 4.1, 'marble', seg=8)
        mb.cyl(x, y, 0.14, 4.55, 7.3, 'marble', seg=8)
    mb.box(F, -hw - 0.15, hw + 0.15, -hd - 0.15, hd + 0.15, 4.1, 4.55, 'plaster')       # upper floor
    for s0, s1, t0, t1 in ((-hw, hw, -hd, -hd + 0.1), (-hw, hw, hd - 0.1, hd), (-hw, -hw + 0.1, -hd, hd), (hw - 0.1, hw, -hd, hd)):
        mb.box(F, s0, s1, t0, t1, 4.55, 5.4, 'plaster')                                   # upper floor balustrade
    mb.box(F, -hw - 0.25, hw + 0.25, -hd - 0.25, hd + 0.25, 7.3, 7.7, 'plaster')       # flat roof
    e = 0.15
    for s0, s1, t0, t1 in ((-hw - 0.25, hw + 0.25, -hd - 0.25, -hd - 0.25 + e), (-hw - 0.25, hw + 0.25, hd + 0.25 - e, hd + 0.25),
                           (-hw - 0.25, -hw - 0.25 + e, -hd - 0.25, hd + 0.25), (hw + 0.25 - e, hw + 0.25, -hd - 0.25, hd + 0.25)):
        mb.box(F, s0, s1, t0, t1, 7.7, 8.2, 'plaster')                                    # small parapet
    for s, t in ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)):                    # muezzin booth on the roof
        x, y = F.p(s, t); mb.cyl(x, y, 0.09, 7.7, 9.3, 'marble', seg=6)
    mb.loft([(F.rect(-1.35, 1.35, -1.35, 1.35), 9.3), (F.rect(-1.0, 1.0, -1.0, 1.0), 9.75), ([F.p(0, 0)], 11.0)], 'dome_white')
    x, y = F.p(0, 0); mb.cyl(x, y, 0.07, 10.9, 11.6, 'gold', seg=6, r1=0.0)


def pavilion(mb, F, w, d):
    """Maqam Maliki / Hanbali: 4 slender columns, light sloping roof with pointed tip (pagoda-like)."""
    hw, hd = w / 2, d / 2
    mb.box(F, -hw, hw, -hd, hd, 0.0, 0.3, 'marble')
    for s, t in ((-hw + 0.35, -hd + 0.35), (hw - 0.35, -hd + 0.35), (hw - 0.35, hd - 0.35), (-hw + 0.35, hd - 0.35)):
        x, y = F.p(s, t); mb.cyl(x, y, 0.13, 0.3, 3.4, 'marble', seg=8)
    i = 0.25
    for s0, s1, t0, t1 in ((-hw + i, hw - i, -hd + i, -hd + i + 0.2), (-hw + i, hw - i, hd - i - 0.2, hd - i),
                           (-hw + i, -hw + i + 0.2, -hd + i, hd - i), (hw - i - 0.2, hw - i, -hd + i, hd - i)):
        mb.box(F, s0, s1, t0, t1, 3.4, 3.6, 'wood')
    o = 0.5                                                                               # projecting eaves
    mb.loft([(F.rect(-hw - o, hw + o, -hd - o, hd + o), 3.6), (F.rect(-hw - o + 0.1, hw + o - 0.1, -hd - o + 0.1, hd + o - 0.1), 3.72),
             (F.rect(-hw * 0.72, hw * 0.72, -hd * 0.72, hd * 0.72), 4.3), (F.rect(-hw * 0.28, hw * 0.28, -hd * 0.28, hd * 0.28), 5.6),
             ([F.p(0, 0)], 6.6)], 'wood')
    x, y = F.p(0, 0); mb.cyl(x, y, 0.07, 6.4, 7.3, 'gold', seg=6, r1=0.0)


def zamzam(mb, F, w, d):
    """Massive square Zamzam building; Maqam Shafi'i as a domed upper chamber."""
    hw, hd = w / 2, d / 2
    mb.box(F, -hw, hw, -hd, hd, 0.0, 5.0, 'plaster')
    mb.box(F, -hw - 0.2, hw + 0.2, -hd - 0.2, hd + 0.2, 5.0, 5.3, 'stone_yellow')
    mb.box(F, -2.2, 2.2, -2.2, 2.2, 5.3, 7.8, 'plaster')
    mb.box(F, -2.35, 2.35, -2.35, 2.35, 7.8, 8.0, 'stone_yellow')
    x, y = F.p(0, 0)
    mb.cyl(x, y, 1.85, 8.0, 8.3, 'plaster', seg=12)
    mb.dome(x, y, 1.85, 8.3, 'dome_white', seg=12, rings=4, point=0.25)
    mb.cyl(x, y, 0.07, 10.5, 11.1, 'gold', seg=6, r1=0.0)
    for s, t in ((-hw + 1.1, -hd + 1.1), (hw - 1.1, -hd + 1.1)):
        x, y = F.p(s, t); mb.dome(x, y, 0.9, 5.3, 'dome_white', seg=10, rings=3, point=0.2)


def kubbah(mb, F, w, d):
    hw, hd = w / 2, d / 2
    mb.box(F, -hw, hw, -hd, hd, 0.0, 4.4, 'plaster')
    mb.box(F, -hw - 0.15, hw + 0.15, -hd - 0.15, hd + 0.15, 4.4, 4.6, 'stone_yellow')
    x, y = F.p(0, 0); r = min(hw, hd) - 0.5
    mb.cyl(x, y, r, 4.6, 5.0, 'plaster', seg=12)
    mb.dome(x, y, r, 5.0, 'dome_white', seg=12, rings=4, point=0.2)
    mb.cyl(x, y, 0.07, 5.0 + 1.2 * r - 0.1, 5.0 + 1.2 * r + 0.5, 'gold', seg=6, r1=0.0)


def _arch_curve(s0, s1, zs, rise, n=8):
    h = (s1 - s0) / 2; c = (s0 + s1) / 2
    return [(c + h * math.cos(math.pi * k / n), zs + rise * math.sin(math.pi * k / n)) for k in range(n + 1)]


def bab_salam(mb, F, w, d):
    """Inner Bab al-Salam gate: free-standing round arch (4.6 m wide, 5.5 m high)."""
    hw = w / 2; op = 1.5                                                                  # 3.0 m opening
    outline = [(0.0, 5.5), (w, 5.5), (w, 0.0), (hw + op, 0.0)] + _arch_curve(hw - op, hw + op, 3.4, op) + [(hw - op, 0.0), (0.0, 0.0)]
    clean = []
    for p in outline:
        if not clean or abs(p[0] - clean[-1][0]) > 1e-4 or abs(p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)
    mb.band(F.p(-hw, 0.0), F.p(hw, 0.0), clean, d, 'plaster')
    mb.box(F, -hw - 0.15, hw + 0.15, -d / 2 - 0.15, d / 2 + 0.15, 5.5, 5.75, 'stone_yellow')


def _steps(t0, t1, z0, z1, n):
    """Stair step profile (t, z) from the top (t1, z1) down to the foot (t0, z0), without base."""
    pts = []
    for i in range(n, 0, -1):
        ti = t0 + (t1 - t0) * i / n; zi = z0 + (z1 - z0) * (i - 1) / (n - 1); tp = t0 + (t1 - t0) * (i - 1) / n
        pts += [(ti, zi), (tp, zi)]
    return pts


def mimbar(mb, F, w, d):
    """White marble minbar: stair with a door at the foot, small canopy, tall gilded spire. +t = top."""
    hd = d / 2
    prof = [(-hd + 0.5, 0.0), (hd, 0.0), (hd, 3.0)] + _steps(-hd + 0.5, hd - 1.5, 0.3, 3.0, 9)
    mb.side(F, prof, -0.55, 0.55, 'marble')
    side = [(-hd + 0.5, 0.0), (hd, 0.0), (hd, 3.9), (hd - 1.5, 3.9), (-hd + 0.5, 1.2)]
    for s0, s1 in ((-0.8, -0.6), (0.6, 0.8)):
        mb.side(F, side, s0, s1, 'marble')
    mb.box(F, -0.8, -0.55, -hd, -hd + 0.45, 0.0, 2.6, 'marble')                         # door at the stair foot
    mb.box(F, 0.55, 0.8, -hd, -hd + 0.45, 0.0, 2.6, 'marble')
    mb.box(F, -0.8, 0.8, -hd, -hd + 0.45, 2.2, 2.75, 'marble')
    x, y = F.p(0, -hd + 0.22); mb.cyl(x, y, 0.3, 2.75, 3.5, 'gold', seg=6, r1=0.0)
    for s, t in ((-0.6, hd - 1.35), (0.6, hd - 1.35), (0.6, hd - 0.15), (-0.6, hd - 0.15)):
        x, y = F.p(s, t); mb.cyl(x, y, 0.07, 3.0, 5.0, 'marble', seg=6)
    mb.box(F, -0.8, 0.8, hd - 1.5, hd, 5.0, 5.25, 'marble')
    x, y = F.p(0, hd - 0.75)
    mb.loft([([(x + 0.78 * math.cos(math.pi * k / 4 + math.pi / 8), y + 0.78 * math.sin(math.pi * k / 4 + math.pi / 8)) for k in range(8)], 5.25),
             ([(x + 0.70 * math.cos(math.pi * k / 4 + math.pi / 8), y + 0.70 * math.sin(math.pi * k / 4 + math.pi / 8)) for k in range(8)], 5.75),
             ([(x, y)], 11.2)], 'gold')


def tangga(mb, F, w, d):
    """Wheeled wooden stair to the Ka'bah door. +t = upper end."""
    hw, hd = w / 2, d / 2
    for s in (-hw + 0.15, hw - 0.15):
        for t in (-hd + 0.7, hd - 0.7):
            x, y = F.p(s, t); mb.hcyl((x, y, 0.28), (F.ca, F.sa), 0.28, 0.08, 'iron', seg=10)
    mb.box(F, -hw + 0.3, hw - 0.3, -hd, hd, 0.42, 0.62, 'wood')                          # chassis
    prof = [(-hd + 0.2, 0.62), (hd, 0.62), (hd, 2.62)] + _steps(-hd + 0.2, hd - 1.4, 0.82, 2.62, 10)
    mb.side(F, prof, -0.8, 0.8, 'wood')
    rail = [(-hd + 0.2, 0.62), (hd, 0.62), (hd, 3.5), (hd - 1.4, 3.5), (-hd + 0.2, 1.5)]
    for s0, s1 in ((-0.92, -0.82), (0.82, 0.92)):
        mb.side(F, rail, s0, s1, 'wood')


def maqam_bldg(mb):
    """Ottoman Maqam Ibrahim building: 6 columns ±2.4 m, iron railing between them, pyramidal roof."""
    mx, my = maqam_xy(); a0 = math.radians(bearing_to_math(56.3))
    hexa = lambda r: [(mx + r * math.cos(a0 + k * math.pi / 3), my + r * math.sin(a0 + k * math.pi / 3)) for k in range(6)]
    mb.prism(hexa(MQ_PLINTH), 0.0, 0.3, 'marble')
    cols = hexa(MQ_R)
    for x, y in cols:
        mb.cyl(x, y, 0.12, 0.3, 2.4, 'marble', seg=8)
    for k in range(6):
        p, q = cols[k], cols[(k + 1) % 6]
        for z in (0.45, 1.25, 1.95):
            mb.beam((p[0], p[1], z), (q[0], q[1], z), 0.04, 0.05, 'iron')
        for f in (0.25, 0.5, 0.75):
            x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
            mb.cyl(x, y, 0.022, 0.3, 2.0, 'iron', seg=4)
    mb.prism(hexa(MQ_R + 0.3), 2.4, 2.65, 'plaster')
    mb.loft([(hexa(MQ_R + 0.45), 2.65), (hexa(MQ_R + 0.3), 2.8), ([(mx, my)], 4.3)], 'dome_white')
    mb.cyl(mx, my, 0.06, 4.2, 4.8, 'gold', seg=6, r1=0.0)


BUILDERS = dict(hanafi=hanafi, maliki=pavilion, hanbali=pavilion, zamzam=zamzam, kubbah_1=kubbah, kubbah_2=kubbah,
                bab_salam_dalam=bab_salam, mimbar=mimbar, tangga=tangga)
NAMES = dict(hanafi='maqam_hanafi', maliki='maqam_maliki', hanbali='maqam_hanbali', zamzam='zamzam_maqam_syafii',
             kubbah_1='kubbatain_1', kubbah_2='kubbatain_2', bab_salam_dalam='bab_salam_dalam', mimbar='mimbar',
             tangga='tangga_beroda')


def _toward_kaaba(F, target=(0.0, 0.0)):
    """Flip the frame so that +t points to the end nearer the target."""
    a, b = F.p(0, 1.0), F.p(0, -1.0)
    return F if math.dist(a, target) <= math.dist(b, target) else F.flip()


def buildings(coll, fr):
    out = []
    for key, fn in BUILDERS.items():
        d = CB[key]; F = fr[key]
        if key == 'mimbar':
            F = _toward_kaaba(F)
        elif key == 'tangga':
            from lib.coords import KAABA_DOOR
            F = _toward_kaaba(F, KAABA_DOOR)
        mb = MB(); fn(mb, F, d['w'], d['d'])
        out.append(_emit(NAMES[key], mb, coll, d['t_in'], d['t_out']))
    mb = MB(); maqam_bldg(mb)
    out.append(_emit('maqam_ibrahim_utsmani', mb, coll, *T_MAQAM))
    mx, my = maqam_xy(); mb = MB()                     # Maqam stone inside (kaaba.py: maqam_batu until 30.5 s)
    mb.prism([(mx - 0.45, my - 0.45), (mx + 0.45, my - 0.45), (mx + 0.45, my + 0.45), (mx - 0.45, my + 0.45)], 0.0, 0.9, 'stone_dark')
    out.append(_emit('maqam_batu_utsmani', mb, coll, T_MAQAM[0], T_STONE_OUT, mode_in='pop', mode_out='pop'))
    return out


# ---------------------------------------------------------------- mataf lamp posts

def pole_positions(fr):
    """32 posts on the mataf edge; the arcs occupied by buildings are skipped, posts spread evenly over the free arcs.
    Returns a list of arcs, each a list of world points (chains only within one arc)."""
    blocks = [footprint(k, fr[k]) for k in CB] + [maqam_poly()]
    NS = 2880; tau = 2 * math.pi
    pts = [P(r_ell(R_M, tau * i / NS) + POLE_OFF, tau * i / NS) for i in range(NS)]
    free = [all(d_poly(p, b) >= POLE_CLR for b in blocks) for p in pts]
    seg = [math.dist(pts[i], pts[(i + 1) % NS]) for i in range(NS)]
    n = MO['poles']
    if all(free):
        L = sum(seg); cum = [0.0]
        for s in seg: cum.append(cum[-1] + s)
        return [[pts[min(range(NS), key=lambda j: abs(cum[j] - L * k / n))] for k in range(n)]], True
    i0 = free.index(False)                       # start at a blocked point so that no arc is split at 0
    arcs, cur = [], []
    for j in range(1, NS + 1):
        i = (i0 + j) % NS
        if free[i]:
            cur.append(i)
        elif cur:
            arcs.append(cur); cur = []
    if cur: arcs.append(cur)
    arcs = [a for a in arcs if len(a) > 2]
    lens = [sum(seg[i] for i in a[:-1]) for a in arcs]
    spans = n - len(arcs); tot = sum(lens)
    share = [spans * L / tot for L in lens]; k_i = [int(s) for s in share]
    for j in sorted(range(len(arcs)), key=lambda j: -(share[j] - k_i[j]))[:spans - sum(k_i)]:
        k_i[j] += 1
    res = []
    for a, L, k in zip(arcs, lens, k_i):
        cum = [0.0]
        for i in a[:-1]: cum.append(cum[-1] + seg[i])
        res.append([pts[a[min(range(len(a)), key=lambda j: abs(cum[j] - L * m / max(k, 1)))]] for m in range(k + 1)])
    return res, False


def lamp_poles(coll, fr):
    arcs, closed = pole_positions(fr)
    mb = MB(); H, Z_CH, SAG = 4.6, 4.2, 0.28
    allp = [p for a in arcs for p in a]
    for x, y in allp:
        mb.cyl(x, y, 0.16, 0.0, Z_COURT + 0.2, 'marble', seg=8)
        mb.cyl(x, y, 0.065, Z_COURT + 0.2, H, 'gold', seg=6)
        mb.dome(x, y, 0.11, H, 'gold', seg=6, rings=2, point=1.5)
    spans = []
    for a in arcs:
        spans += list(zip(a[:-1], a[1:]))
        if closed:
            spans.append((a[-1], a[0]))
    zc = lambda f: Z_CH - SAG * 4 * f * (1 - f)
    for p, q in spans:
        pt = lambda f: (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, zc(f))
        for f0, f1 in ((0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.0)):
            mb.beam(pt(f0), pt(f1), 0.035, 0.035, 'gold')
        for i in range(7):                                  # 7 glass lamps per span
            x, y, z = pt((i + 1) / 8)
            mb.cyl(x, y, 0.01, z - 0.25, z, 'iron', seg=4)
            mb.cyl(x, y, 0.085, z - 0.45, z - 0.24, 'lamp_glass', seg=6)
    ob = _emit('halaman_tiang_lampu', mb, coll, T_POLE_IN, T_POLE_OUT, 'grow', 'sink', 0.8, 0.5)
    ob['n_poles'] = len(allp); ob['n_spans'] = len(spans)
    return ob


# ---------------------------------------------------------------- build

def build(scene):
    coll = bpy.data.collections.get(NAME) or bpy.data.collections.new(NAME)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    ANG = angles()
    fr = bldg_frames()
    floors(coll, ANG)
    causeways(coll)
    buildings(coll, fr)
    lp = lamp_poles(coll, fr)
    dt = math.dist(fr['tangga'].c, CB['tangga']['xy'])
    print(f'[halaman] lamp posts {lp["n_poles"]}, spans {lp["n_spans"]}, stair shifted {dt:.1f} m', flush=True)
