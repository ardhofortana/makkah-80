"""Abbasid - Ottoman - modern mosque courtyard detail (stage 5), full replacement for greybox/courtyard.py. Materials, buildings, lamp
posts and gravel grains are in detail/courtyard_parts.py; plan, schedule and footprints are imported from greybox.courtyard + lib.plan.

Floors (all inside plan.COURT, from 22 s on; outside it belongs to terrain_detail):
  22-26.9 s     Abbasid gravel spreading with a natural edge (time-dependent transparency per point, formula
                greybox.courtyard.t_gravel without rounding; the al-Mansur / al-Mahdi sector boundary is made to wander)
  26.9-55 s     opaque undulating gravel z 0.060-0.077, tread paths (attribute 'injak'), 3D grains in 0.5 m patches in the
                part near the camera (30.9-33 s), fading to bump in the distance
  30.5 s        marble mataf (slabs parallel to the Ka'bah walls), 30.6 second floor (rings of rough slabs + edge stones), 30.7
                building strip (rough flat stones under a sand cover); each slab appears on its own within ±0.45 s
  30.9 s        7 stone paths grow over 0.5 s: edge stones, worn slabs in the middle
  53.9-55.2 s   modern marble spreads from the Ka'bah to the edge, slab by slab (T_SAPU [sweep time]). New slabs lie ABOVE all
                old floors (z 0.028 in the mataf, ramping gently to 0.084 outside it), so there is no z-fighting; stone paths and
                grains vanish exactly when a new slab covers their point. Old floors go off at 55.35 s, then the new floor settles
                level to z 0.028 (55.5-57 s), slightly above the shared marble floor (z 0.02).
  55.35-80 s    modern mataf floor: union of plan.COURT and the greybox.saudi.mataf_ring() opening; slabs = polar shader.
The mataf floor is <= z 0.028 so that the Hijr floor (kaaba.py, z 0.045) stays above it; the crowd stands at z 0.

Everything appears / vanishes through hide_render keys, Z scale, or f_in / f_out attributes with Geometry Nodes 'Scene Time'
(no frame handlers, no external files). Randomness seeded with SEED.
"""
import math, random, time
import numpy as np
import bpy
from lib import camera, era, plan
from greybox import courtyard as GH
from greybox import saudi as GS
from detail import courtyard_parts as HP

NAME = 'halaman'
SEED = 5522
TAU = 2 * math.pi
F = lambda t: 1.0 + t * era.FPS

T_GR_PADAT = 26.9                              # gravel transparent -> opaque (same shape and colour)
T_SAPU, D_SAPU = 53.9, 1.2                     # modern marble: start, duration
T_LAMA_OUT = 55.35                             # old floors go off (already fully covered at 55.2 s)
T_RATA = (55.5, 57.0)
Z_BARU, NAIK = 0.028, 0.056
Z_GR0, Z_GR1 = 0.060, 0.077

_U = np.array(GH.W(1.0, 0.0)); _V = np.array(GH.W(0.0, 1.0))


def ke_dunia(u, v):
    return u * _U[0] + v * _V[0], u * _U[1] + v * _V[1]


def ke_lokal(x, y):
    return x * _U[0] + y * _U[1], x * _V[0] + y * _V[1]


# ================================================================================================= helpers

def _hash(ix, iy, s):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + s * 974711) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff) / 65535.0


def derau(x, y, f, s, okt=1):
    """Smooth 2D value noise, roughly -1..1 (f = frequency per metre)."""
    x, y = np.asarray(x, float), np.asarray(y, float); out = 0.0; a, n = 1.0, 0.0
    for o in range(okt):
        X, Y = x * f, y * f; ix, iy = np.floor(X), np.floor(Y); fx, fy = X - ix, Y - iy
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy); S = SEED + s * 17 + o
        v = (_hash(ix, iy, S) * (1 - fx) + _hash(ix + 1, iy, S) * fx) * (1 - fy) + (_hash(ix, iy + 1, S) * (1 - fx) + _hash(ix + 1, iy + 1, S) * fx) * fy
        out = out + a * (2 * v - 1); n += a; a *= 0.5; f *= 2.03
    return out / n


def halus(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0); return t * t * (3 - 2 * t)


def rho(u, v, R):
    """Radial distance / radius of ellipse R in that direction (1 at the ellipse edge)."""
    return np.sqrt((u / R[0]) ** 2 + (v / R[1]) ** 2)


def _seg(u, v, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; t = np.clip(((u - a[0]) * dx + (v - a[1]) * dy) / (dx * dx + dy * dy), 0, 1)
    return np.hypot(u - a[0] - t * dx, v - a[1] - t * dy)


class Kamera:
    """Shortest distance of a floor point to the camera while that point is visible in frame (t0..t1)."""
    def __init__(self, t0, t1, dt=0.08, tepi=1.12):
        self.S = []
        for t in np.arange(t0, t1, dt):
            p, g, lens = camera.at(float(t)); p, g = np.array(p, float), np.array(g, float); f = g - p; f /= np.linalg.norm(f)
            r = np.cross(f, (0, 0, 1.0)); r /= np.linalg.norm(r); self.S.append((p, f, r, np.cross(r, f), 18.0 / lens * tepi))

    def jarak(self, x, y):
        D = np.full(np.shape(x), 1e9)
        for p, f, r, u, h in self.S:
            dx, dy, dz = x - p[0], y - p[1], -p[2]
            z = dx * f[0] + dy * f[1] + dz * f[2]; a = np.abs(dx * r[0] + dy * r[1] + dz * r[2]); b = np.abs(dx * u[0] + dy * u[1] + dz * u[2])
            ok = (z > 0.5) & (a < h * z) & (b < h * z * 0.5625 + 1.0); d = np.sqrt(dx * dx + dy * dy + dz * dz); D = np.where(ok & (d < D), d, D)
        return D


def t_sapu(x, y):
    """Second the modern marble covers this point (spreading from the Ka'bah; edge jagged by noise)."""
    d = np.hypot(x, y) / 100.0
    return T_SAPU + D_SAPU * np.clip(0.06 + 0.84 * d ** 0.9 + 0.055 * derau(x, y, 0.09, 40, 2), 0.0, 0.93)


def tinggi_baru(x, y):
    """Height of the new slab above z 0.028 during the sweep: 0 in the mataf, ramping up to NAIK before the second floor's edge."""
    u, v = ke_lokal(x, y); q = rho(u, v, GH.R_M); r = np.hypot(u, v)
    return NAIK * halus(r - r / np.maximum(q, 1e-6), -4.0, -0.25)


# ---------------------------------------------------------------- Geometry Nodes

def _tree(nm):
    ng = bpy.data.node_groups.new(nm, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links; gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')

    def attr(name, typ='FLOAT'):
        a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = typ; a.inputs['Name'].default_value = name; return a.outputs['Attribute']

    def buang(dom):
        st = N.new('GeometryNodeInputSceneTime'); s = []
        for op, k in (('LESS_THAN', 'f_in'), ('GREATER_EQUAL', 'f_out')):
            c = N.new('FunctionNodeCompare'); c.data_type = 'FLOAT'; c.operation = op; L.new(st.outputs['Frame'], c.inputs[0]); L.new(attr(k), c.inputs[1]); s.append(c.outputs[0])
        o = N.new('FunctionNodeBooleanMath'); o.operation = 'OR'; L.new(s[0], o.inputs[0]); L.new(s[1], o.inputs[1])
        d = N.new('GeometryNodeDeleteGeometry'); d.domain = dom; L.new(gi.outputs[0], d.inputs['Geometry']); L.new(o.outputs[0], d.inputs['Selection']); return d.outputs[0]
    return ng, N, L, gi, go, attr, buang


def ng_muka():
    """Mesh faces show only when f_in <= scene frame < f_out (face attributes)."""
    ng = bpy.data.node_groups.get('halaman_muka')
    if ng is None:
        ng, N, L, gi, go, attr, buang = _tree('halaman_muka'); L.new(buang('FACE'), go.inputs[0])
    return ng


class Purwa:
    """Named prototypes in collection 'halaman_purwa' (courtyard prototypes; not linked to the scene); index = name order."""
    def __init__(self):
        old = bpy.data.collections.get('halaman_purwa')
        if old:
            bpy.data.collections.remove(old)
        self.coll = bpy.data.collections.new('halaman_purwa'); self.tri, self.obs = [], []

    def tambah(self, me):
        i = len(self.obs); ob = bpy.data.objects.new(f'hal_{i:03d}', me); self.coll.objects.link(ob); self.obs.append(ob)
        self.tri.append(sum(len(p.vertices) - 2 for p in me.polygons)); return i

    def group(self):
        ng, N, L, gi, go, attr, buang = _tree('halaman_sebar')
        ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'; ci.inputs['Collection'].default_value = self.coll
        ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
        io = N.new('GeometryNodeInstanceOnPoints'); L.new(buang('POINT'), io.inputs['Points']); L.new(ci.outputs[0], io.inputs['Instance'])
        io.inputs['Pick Instance'].default_value = True; L.new(attr('pid', 'INT'), io.inputs['Instance Index'])
        e = N.new('FunctionNodeEulerToRotation'); L.new(attr('rot', 'FLOAT_VECTOR'), e.inputs[0]); L.new(e.outputs[0], io.inputs['Rotation'])
        L.new(attr('scl', 'FLOAT_VECTOR'), io.inputs['Scale']); L.new(io.outputs['Instances'], go.inputs[0])
        self.ng = ng; return ng

    def sebar(self, name, coll, P, pid, rz, scl, f_in=-1e6, f_out=1e6):
        n = len(P); me = bpy.data.meshes.new(name); me.vertices.add(n); me.vertices.foreach_set('co', np.asarray(P, np.float32).ravel())
        rot = np.zeros((n, 3), np.float32); rot[:, 2] = rz; at = me.attributes
        at.new('id', 'INT', 'POINT').data.foreach_set('value', np.arange(n, dtype=np.int32)); at.new('pid', 'INT', 'POINT').data.foreach_set('value', np.asarray(pid, np.int32))
        at.new('rot', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', rot.ravel()); at.new('scl', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.broadcast_to(np.asarray(scl, np.float32), (n, 3)).ravel())
        for k, a in (('f_in', f_in), ('f_out', f_out)):
            at.new(k, 'FLOAT', 'POINT').data.foreach_set('value', np.broadcast_to(np.asarray(a, np.float32), (n,)))
        me.update(); ob = bpy.data.objects.new(name, me); coll.objects.link(ob); ob.modifiers.new('sebar', 'NODES').node_group = self.ng
        return ob


# ================================================================================================= gravel

def _pintu_uv():
    """Sill point of each mosque door at the courtyard edge (u, v relative to the Ka'bah)."""
    out = {}
    for g in plan.GATES:
        u, v = plan.wall_point(g[1], g[2]); du, dv = u - GH.KX, v - GH.KY
        out[g[0]] = (min(max(du, GH.CU0), GH.CU1), min(max(dv, GH.CV0), GH.CV1))
    return out


class Kerikil:
    def __init__(self):
        self.pintu = _pintu_uv(); self.garis = []; rnd = random.Random(SEED)
        el = lambda phi, k: (k * GH.r_ell(GH.R_B, phi) * math.cos(phi), k * GH.r_ell(GH.R_B, phi) * math.sin(phi))
        for k, (u, v) in self.pintu.items():                                   # shortcuts from each door to the strip, two diverging directions
            ph = math.atan2(v, u)
            for d in (-1, 1):
                self.garis.append(((u, v), el(ph + d * rnd.uniform(0.22, 0.55), 1.02), rnd.uniform(1.3, 2.3), rnd.uniform(0.25, 0.60)))
            if k not in plan.CAUSEWAYS:
                self.garis.append(((u, v), el(ph, 1.0), 1.8, 0.7))
        ks = sorted(self.pintu, key=lambda k: math.atan2(self.pintu[k][1], self.pintu[k][0]))
        for a, b in zip(ks, ks[1:] + ks[:1]):                                  # between neighbouring doors, parallel to the portico
            pa, pb = self.pintu[a], self.pintu[b]
            if math.dist(pa, pb) > 12:
                self.garis.append(((pa[0] * .93, pa[1] * .93), (pb[0] * .93, pb[1] * .93), 1.6, rnd.uniform(0.25, 0.5)))
        self.jalur = [(phi, poly) for _, poly, phi in GH.causeway_polys()]

    def injak(self, u, v):
        """Tread path 0..1: shortcut lines, around the strip, in front of the portico, sides of the stone paths; made to wander by noise."""
        U = u + 2.6 * derau(u, v, 0.07, 1, 3); V = v + 2.6 * derau(u, v, 0.07, 2, 3); out = np.zeros(np.shape(u))
        g = lambda d, w, k: k * np.exp(-(d / w) ** 2)
        for a, b, w, k in self.garis:
            out = np.maximum(out, g(_seg(U, V, a, b), w, k))
        r = np.hypot(U, V); re = r / np.maximum(rho(U, V, GH.R_B), 1e-6)
        out = np.maximum(out, g(r - re - 1.6, 1.3, 0.85))
        tepi = np.minimum.reduce([U - GH.CU0, GH.CU1 - U, V - GH.CV0, GH.CV1 - V]); out = np.maximum(out, g(tepi - 2.6, 1.3, 0.75))
        for phi, _ in self.jalur:
            s = U * math.cos(phi) + V * math.sin(phi); d = np.abs(-U * math.sin(phi) + V * math.cos(phi)); out = np.maximum(out, np.where(s > 0, g(d - 2.5, 0.8, 0.62), 0))
        return np.clip(out * (0.80 + 0.35 * derau(u, v, 0.35, 3, 2)), 0, 1)

    def tinggi(self, u, v, inj):
        """Surface z 0.060-0.077; at the strip edge it drops under the strip slabs with an irregular edge line."""
        z = 0.5 + 0.34 * derau(u, v, 0.11, 5, 2) + 0.26 * derau(u, v, 0.6, 6, 2) - 0.30 * inj
        z = Z_GR0 + (Z_GR1 - Z_GR0) * np.clip(z, 0, 1)
        r = np.hypot(u, v); d = r - r / np.maximum(rho(u, v, GH.R_B), 1e-6) + self.gelombang(u, v)
        z = z + 0.007 * np.exp(-((d - 0.3) / 0.7) ** 2) * (1 - z / 0.1)
        return np.where(d < 0.45, 0.040 + (z - 0.040) * halus(d, -0.95, 0.45), z)

    def gelombang(self, u, v):
        return 0.55 * derau(u, v, 0.16, 7, 2) + 0.30 * derau(u, v, 0.9, 8, 2) + 0.22

    def tin(self, u, v):
        x, y = ke_dunia(u, v); pu, pv = u + GH.KX, v + GH.KY                      # plan.to_local = relative to the mosque centre
        ang = np.degrees(np.arctan2(pv, pu)) % 360; A = GH.A
        ang = ang + 26 * derau(u, v, 0.035, 31, 3)                                  # wandering sector boundary
        m = halus(ang, 50, 72) * (1 - halus(ang, 240, 262)); t0 = A['t_mahdi'] + (A['t_mansur'] - A['t_mahdi']) * m
        return t0 + 1.4 * np.clip((np.hypot(pu, pv) - 46) / 70, 0, 1) + 0.50 + 0.30 * derau(u, v, 0.12, 32, 3)

    def mesh(self, na=720, nr=66):
        """Polar grid from the strip ellipse to the courtyard edge."""
        A = sorted(set([TAU * k / na for k in range(na)] + [math.atan2(v, u) % TAU for u in (GH.CU0, GH.CU1) for v in (GH.CV0, GH.CV1)])); n = len(A)
        a = np.array(A); r0 = np.array([GH.r_ell(GH.R_B, q) for q in A]) - 1.9; r1 = np.array([GH.r_rect(q) for q in A])
        f = np.linspace(0, 1, nr + 1)[:, None] ** 1.12; r = r0 + (r1 - r0) * f
        u, v = r * np.cos(a), r * np.sin(a); inj = self.injak(u, v); z = self.tinggi(u, v, inj); x, y = ke_dunia(u, v)
        i = np.arange(n); j = np.arange(nr)[:, None]; q = np.stack([j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i], -1)[..., [0, 3, 2, 1]].reshape(-1, 4)
        me = bpy.data.meshes.new('halaman_kerikil'); me.from_pydata(np.stack([x, y, z], -1).reshape(-1, 3).tolist(), [], q.tolist())
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        d = np.hypot(u, v); d = d - d / np.maximum(rho(u, v, GH.R_B), 1e-6) + self.gelombang(u, v)
        for k, w in (('injak', inj), ('tin', self.tin(u, v)), ('tepi', 1 - halus(d, 0.0, 6.0))):
            me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', w.ravel().astype(np.float32))
        me.update(); return me


# ================================================================================================= stone slabs

def _inset(P, d):
    """Convex polygon (CCW) offset d inward; None if nothing is left."""
    n = len(P); L = []
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]; dx, dy = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dy)
        if l < 1e-6: return None
        nx, ny = -dy / l, dx / l; L.append((nx, ny, nx * a[0] + ny * a[1] + d))
    out = []
    for i in range(n):
        a, b = L[i - 1], L[i]; det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 1e-4:
            out.append((P[i][0] + b[0] * d, P[i][1] + b[1] * d)); continue
        out.append(((a[2] * b[1] - a[1] * b[2]) / det, (a[0] * b[2] - a[2] * b[0]) / det))
    if GH._area(out) < 0.35 * GH._area(P) - 1e-4 or any(((out[(i + 1) % n][0] - out[i][0]) * (P[(i + 1) % n][0] - P[i][0]) + (out[(i + 1) % n][1] - out[i][1]) * (P[(i + 1) % n][1] - P[i][1])) < 0 for i in range(n)):
        return None
    return out


def _potong(poly, hp):
    """Clip a convex polygon with half planes [(nx, ny, c)] : n.p <= c."""
    for nx, ny, c in hp:
        out = []; n = len(poly)
        for i in range(n):
            a, b = poly[i - 1], poly[i]; da, db = nx * a[0] + ny * a[1] - c, nx * b[0] + ny * b[1] - c
            if da * db < 0:
                f = da / (da - db); out.append((a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1])))
            if db <= 0: out.append(b)
        poly = out
        if len(poly) < 3: return []
    return [p for i, p in enumerate(poly) if math.dist(p, poly[i - 1]) > 0.012]


class Lempeng:
    """Collection of stone slabs: flat grout base, sloped sides (blunt edges), slightly tilted top face; face attributes
    'var' (0-1 per slab), 'f_in', 'f_out'. Near the camera the edge lines are chipped irregularly."""
    def __init__(self, m, seed):
        self.m = m; self.r = random.Random(seed); self.v, self.f, self.mi, self.var, self.fi, self.fo = [], [], [], [], [], []; self.n = 0

    def _face(self, fc, mi, var, fi, fo):
        self.f.append(fc); self.mi.append(mi); self.var.append(var); self.fi.append(fi); self.fo.append(fo)

    def tambah(self, P, z_nat, z, celah=0.012, tumpul=0.012, miring=0.003, f_in=-1e6, f_out=1e6, kaki=None, gompal=0.0, zf=None):
        """P = cell (CCW, world); z = face height (or zf(x, y) extra); kaki [foot] = base z of the upright side (edge stones)."""
        r = self.r
        if GH._area(P) < 0: P = P[::-1]
        var = r.random(); b = len(self.v); n = len(P)
        if kaki is None:
            self.v += [(x, y, z_nat) for x, y in P]; self._face(tuple(range(b, b + n)), 1, var, f_in, f_out)
        Q = _inset(P, celah * r.uniform(0.6, 1.5))
        if Q is None: return
        if gompal > 0:
            R = []; cx, cy = sum(p[0] for p in Q) / n, sum(p[1] for p in Q) / n
            for i in range(n):
                a, c = Q[i], Q[(i + 1) % n]; L = math.dist(a, c); k = max(1, min(6, round(L / 0.16)))
                for j in range(k):
                    f = (j + (r.uniform(-0.25, 0.25) if j else 0)) / k; p = (a[0] + (c[0] - a[0]) * f, a[1] + (c[1] - a[1]) * f)
                    e = gompal * (r.random() ** 2.2) * (2.2 if j == 0 else 1.0) * (3.0 if r.random() < 0.06 else 1.0); l = math.dist(p, (cx, cy)) or 1.0
                    R.append((p[0] + (cx - p[0]) / l * e, p[1] + (cy - p[1]) / l * e))
            Q = R; T = [(p[0] + (cx - p[0]) / (math.dist(p, (cx, cy)) or 1) * tumpul * 1.3, p[1] + (cy - p[1]) / (math.dist(p, (cx, cy)) or 1) * tumpul * 1.3) for p in Q]
        else:
            T = _inset(Q, tumpul)
            if T is None: return
        n = len(Q); cx, cy = sum(p[0] for p in Q) / n, sum(p[1] for p in Q) / n; w = max(max(math.dist(p, (cx, cy)) for p in Q), 0.1)
        a1, a2 = r.gauss(0, miring) / w, r.gauss(0, miring) / w; h = z + r.uniform(-0.5, 0.5) * miring
        zz = lambda x, y: h + max(-1.6 * miring, min(1.6 * miring, a1 * (x - cx) + a2 * (y - cy))) + (zf(x, y) if zf else 0.0)
        b = len(self.v); zk = z_nat - 0.004 if kaki is None else kaki; rings = [[(x, y, zk) for x, y in Q]]
        if kaki is not None: rings.append([(x, y, zz(x, y) - tumpul * 0.8) for x, y in Q])
        rings.append([(x, y, zz(x, y)) for x, y in T])
        for R in rings: self.v += R
        for k in range(len(rings) - 1):
            for i in range(n):
                self._face((b + k * n + i, b + k * n + (i + 1) % n, b + (k + 1) * n + (i + 1) % n, b + (k + 1) * n + i), 0, var, f_in, f_out)
        q = b + (len(rings) - 1) * n; self._face(tuple(range(q, q + n)), 0, var, f_in, f_out); self.n += 1

    def objek(self, name, coll, pasir=None):
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f)
        me.materials.append(HP.mat(self.m)); me.materials.append(HP.mat('halaman_nat')); me.polygons.foreach_set('material_index', self.mi)
        for k, a in (('var', self.var), ('f_in', self.fi), ('f_out', self.fo)):
            me.attributes.new(k, 'FLOAT', 'FACE').data.foreach_set('value', np.asarray(a, np.float32))
        if pasir is not None:                                                  # sand covering the slab, per point
            X = np.array(self.v); me.attributes.new('pasir', 'FLOAT', 'POINT').data.foreach_set('value', pasir(*ke_lokal(X[:, 0], X[:, 1])).astype(np.float32))
        me.update(); ob = bpy.data.objects.new(name, me); coll.objects.link(ob); ob.modifiers.new('muka', 'NODES').node_group = ng_muka()
        self.tri = sum(len(f) - 2 for f in self.f); return ob


def _muncul(rnd, x, y, t0, lama, r0, r1):
    """Slab appearance frame: spreading from inside to outside, with randomness."""
    f = min(1.0, max(0.0, (math.hypot(x, y) - r0) / (r1 - r0))); return F(t0 + lama * min(1.0, max(0.0, 0.70 * f + 0.30 * rnd.random())))


def mataf(coll, kam):
    """Ottoman mataf: marble courses parallel to the Ka'bah walls (iraqi-aswad axis), cut by a 22 x 20 m ellipse; edge stones outside."""
    L = Lempeng('halaman_mataf', SEED + 1); r = random.Random(SEED + 2)
    a = math.radians(-56.3); c, s = math.cos(a), math.sin(a); W = lambda p, q: (p * c - q * s, p * s + q * c)
    el = [GH.P(GH.r_ell(GH.R_M, TAU * k / 120), TAU * k / 120) for k in range(120)]
    hp = []
    for i in range(120):
        p, q = el[i], el[(i + 1) % 120]; dx, dy = q[0] - p[0], q[1] - p[1]; l = math.hypot(dx, dy); hp.append((dy / l, -dx / l, (dy * p[0] - dx * p[1]) / l))
    kb = GH.Frame(0, 0, 0); q = -22.6
    while q < 22.6:
        h = r.uniform(0.72, 0.98); p = -22.6 - r.uniform(0, 1.0)
        while p < 22.6:
            w = r.uniform(0.75, 1.5); P = [W(p, q), W(p + w, q), W(p + w, q + h), W(p, q + h)]; m = W(p + w / 2, q + h / 2); p += w
            if math.hypot(*ke_lokal(*m)) > 23.6 or (abs(p - w / 2) < 5.3 and abs(q + h / 2) < 4.4):       # outside the ellipse / under the Ka'bah
                continue
            u, v = ke_lokal(*m)
            if rho(u, v, GH.R_M) > 0.93:
                P = _potong(P, hp)
                if len(P) < 3 or abs(GH._area(P)) < 0.004: continue
            d = float(kam.jarak(np.array(m[0]), np.array(m[1])))
            L.tambah(P, 0.0175, 0.0215, 0.005, 0.005, 0.0012, _muncul(r, *m, GH.T_OTT, 0.45, 6, 22), gompal=0.006 if d < 45 else 0.0)
        q += h
    ob = L.objek('halaman_mataf_marmer', coll); era.span(ob, GH.T_OTT, T_LAMA_OUT, 'pop', 'pop'); return L


def _cincin(L, r, R0, R1, lebar, panjang, z_nat, z, t0, lama, kam, celah, tumpul, miring, gompal, acak, tepi=None):
    """Slabs in the elliptical ring from R0 to R1 (axis radii); random ring width and slab length."""
    tot = R1[0] - R0[0]; e = [0.0]
    if tepi:
        L_k = tepi
        n = round(TAU * (R0[0] + R0[1]) / 2 / 0.95)                              # edge stones along the inner ellipse
        for k in range(n):
            A = [TAU * (k + f) / n for f in (0, 0.5, 1)]; ri = [GH.r_ell(R0, x) for x in A]
            P = [GH.P(ri[j] - 0.02, A[j]) for j in (0, 1, 2)] + [GH.P(ri[j] + 0.26, A[j]) for j in (2, 1, 0)]; m = P[1]
            L_k.tambah(P, z_nat, z + 0.004, celah * 0.7, 0.014, 0.0015, _muncul(r, *m, t0, 0.12, R0[1] - 1, R0[0] + 1), kaki=0.0)
        e = [0.26]
    while e[-1] < tot - 0.4 * lebar[0]:
        e.append(min(tot, e[-1] + r.uniform(*lebar)))
    e[-1] = tot
    for a, b in zip(e, e[1:]):
        A0 = r.uniform(0, 1); rm = (R0[0] + R0[1]) / 2 + (a + b) / 2; ph = [0.0]
        while ph[-1] < TAU: ph.append(ph[-1] + r.uniform(*panjang) / rm)
        k = TAU / ph[-1]; ph = [A0 + x * k for x in ph]
        for p, q in zip(ph, ph[1:]):
            ra, rb = GH.r_ell(R0, p), GH.r_ell(R0, q); g = lambda: r.gauss(0, acak)
            P = [GH.P(ra + a, p), GH.P(ra + b, p), GH.P(rb + b, q), GH.P(rb + a, q)]
            P = [P[0], P[3], P[2], P[1]] if GH._area(P) < 0 else P
            m = GH.P((ra + rb) / 2 + (a + b) / 2, (p + q) / 2); d = float(kam.jarak(np.array(m[0]), np.array(m[1])))
            Q = [(x + g(), y + g()) for x, y in P]
            L.tambah(Q, z_nat, z, celah * (1.0 + r.random()), tumpul, miring, _muncul(r, *m, t0, lama, R0[1], R1[0]), gompal=gompal if d < 60 else 0.0)


def lantai_utsmani(coll, kam):
    r = random.Random(SEED + 3); L2, LB = Lempeng('halaman_lantai2', SEED + 4), Lempeng('halaman_pita', SEED + 5)
    _cincin(L2, r, GH.R_M, GH.R_P, (0.62, 0.95), (0.65, 1.35), 0.0575, 0.0625, GH.T_OTT + 0.1, 0.45, kam, 0.011, 0.010, 0.0022, 0.013, 0.008, tepi=L2)
    _cincin(LB, r, GH.R_P, GH.R_B, (0.60, 1.10), (0.60, 1.60), 0.0575, 0.0630, GH.T_OTT + 0.2, 0.5, kam, 0.017, 0.014, 0.0030, 0.026, 0.020, tepi=L2)
    for nm, L, t in (('halaman_lantai_kedua', L2, GH.T_OTT + 0.1), ('halaman_pita_bangunan', LB, GH.T_OTT + 0.2)):
        def pasir(u, v, R=GH.R_B if L is LB else GH.R_P):
            r_ = np.hypot(u, v); d = r_ / np.maximum(rho(u, v, R), 1e-6) - r_ + 1.6 * derau(u, v, 0.22, 21, 2)      # distance to the outer edge
            return np.clip((1.0 if L is LB else 0.35) * np.exp(-(np.maximum(d, 0) / 1.7) ** 2) + 0.55 * halus(derau(u, v, 0.12, 22, 3), 0.05, 0.5), 0, 1)
        era.span(L.objek(nm, coll, pasir), t, T_LAMA_OUT, 'pop', 'pop')
    return L2, LB


def jalur_batu(coll, kam):
    """Seven 3.5 m stone paths: long edge stones on both sides, slabs in transverse rows, middle worn by 1.5 cm; each slab
    vanishes as the modern marble passes."""
    L = Lempeng('halaman_jalur', SEED + 6); r = random.Random(SEED + 7); top = GH.Z_COURT + GH.H_CAUSE
    lim = [(1, 0, GH.CU1), (-1, 0, -GH.CU0), (0, 1, GH.CV1), (0, -1, -GH.CV0)]
    for key, poly, phi in GH.causeway_polys():
        c, s = math.cos(phi), math.sin(phi); G = lambda a, b: (a * c - b * s, a * s + b * c); hw = GH.W_CAUSE / 2
        r0, r1 = GH.r_ell(GH.R_B, phi) - 0.5, GH.r_rect(phi) + 3.0
        def taruh(a0, a1, b0, b1, kaki, z, **kw):
            P = _potong([G(a0, b0), G(a1, b0), G(a1, b1), G(a0, b1)], lim)
            if len(P) < 3 or abs(GH._area(P)) < 0.01: return
            P = [GH.W(*p) for p in P]; m = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P)); d = float(kam.jarak(np.array(m[0]), np.array(m[1])))
            aus = lambda x, y: -0.016 * math.exp(-((-ke_lokal(x, y)[0] * s + ke_lokal(x, y)[1] * c) / 0.75) ** 2)
            L.tambah(P, top - 0.036, z, f_out=F(float(t_sapu(*m)) + 0.03), kaki=kaki, gompal=(0.020 if d < 80 else 0.0), zf=None if kaki == 0.0 else aus, **kw)
        for sg in (-1, 1):                                                       # edge stones
            a = r0 - 0.2
            while a < r1:
                w = r.uniform(0.8, 1.5); b = sorted((sg * hw, sg * (hw - 0.34))); taruh(a, a + w, b[0] - r.uniform(0, .012), b[1], 0.0, top + 0.004, celah=0.009, tumpul=0.016, miring=0.004); a += w
        taruh(r0 - 0.22, r0 + 0.1, -hw + 0.34, hw - 0.34, 0.0, top, celah=0.008, tumpul=0.018, miring=0.003)       # end stone at the strip
        a = r0 + 0.1
        while a < r1:
            w = r.uniform(0.50, 0.92); n = r.choice((2, 3, 3, 4)); X = sorted(-hw + 0.34 + (2 * hw - 0.68) * (i + r.uniform(-0.2, 0.2)) / n for i in range(1, n)); X = [-hw + 0.34] + X + [hw - 0.34]
            for b0, b1 in zip(X, X[1:]):
                taruh(a, a + w, b0, b1, None, top, celah=0.011, tumpul=0.013, miring=0.0035)
            a += w
    ob = L.objek('halaman_jalur_batu', coll, lambda u, v: 0.30 * halus(derau(u, v, 0.2, 23, 3), 0.0, 0.5)); era.span(ob, GH.T_OTT + 0.4, T_LAMA_OUT, 'grow', 'pop', 0.5, 0.0); return L


# ================================================================================================= modern marble

def _tepi_modern():
    """Angles and radii of the modern floor edge (union of plan.COURT and the modern mataf opening), star-shaped about the Ka'bah."""
    R = GS.mataf_ring(); n = len(R)
    def r_ring(a):
        c, s = math.cos(a), math.sin(a); best = 0.0
        for i in range(n):
            (x1, y1), (x2, y2) = R[i], R[(i + 1) % n]; dx, dy = x2 - x1, y2 - y1; det = c * -dy + s * dx
            if abs(det) < 1e-9: continue
            t = (x1 * -dy + y1 * dx) / det; w = (c * y1 - s * x1) / det
            if t > 0 and -1e-9 <= w <= 1 + 1e-9: best = max(best, t)
        return best
    ph0 = math.atan2(_U[1], _U[0])
    return lambda a: max(r_ring(a), GH.r_rect((a - ph0) % TAU))


def marmer_modern(coll):
    rt = _tepi_modern(); lb = HP.LEBAR_CINCIN; rnd = random.Random(SEED + 8)
    # 1) sweep slabs: exactly follow the bays of shader 'halaman_modern' (ring i, ni slabs, half offset)
    V, FC, FI = [], [], []; i = 0; rmax = max(rt(TAU * k / 360) for k in range(360)); nmax = int(rmax / lb) + 1
    for i in range(nmax):
        ni = max(6, round((i + 0.5) * TAU * lb / 1.15)); r0, r1 = i * lb, (i + 1) * lb; m = 3 if i < 14 else 1; sag = r1 * (1 - math.cos(math.pi / ni / m)) + 0.004
        for j in range(ni):
            u0 = (j - 0.5 * (i % 2)) / ni; am = TAU * (u0 + 0.5 / ni); rr = rt(am)
            if r0 > rr + 0.4: continue
            A = [TAU * (u0 + q / m / ni) for q in range(m + 1)]; lim = [rt(a) for a in A]
            P = [(min(r0, l) * math.cos(a), min(r0, l) * math.sin(a)) for a, l in zip(A, lim)] if i else [(0.0, 0.0)]
            P += [(min(r1 + sag, l) * math.cos(a), min(r1 + sag, l) * math.sin(a)) for a, l in zip(A[::-1], lim[::-1])]
            if abs(GH._area(P)) < 0.01: continue
            x, y = sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P); b = len(V)
            V += [(px, py, 0.0) for px, py in P]; FC.append(tuple(range(b, b + len(P)))[::1]); FI.append((x, y, i % 2, len(P)))
    Vn = np.array(V); z = tinggi_baru(Vn[:, 0], Vn[:, 1]); par = np.repeat([f[2] for f in FI], [f[3] for f in FI]); Vn[:, 2] = z + 0.0005 * par
    xy = np.array([f[:2] for f in FI]); ts = np.minimum(t_sapu(xy[:, 0], xy[:, 1]) + np.array([rnd.uniform(-0.05, 0.07) for _ in FI]), 55.2)
    FC = [f if GH._area([V[k][:2] for k in f]) > 0 else f[::-1] for f in FC]
    me = bpy.data.meshes.new('halaman_modern_sapu'); me.from_pydata(Vn.tolist(), [], FC); me.materials.append(HP.mat('halaman_modern'))
    for k, a in (('f_in', F(ts)), ('f_out', np.full(len(FC), 1e6))):
        me.attributes.new(k, 'FLOAT', 'FACE').data.foreach_set('value', a.astype(np.float32))
    me.update(); sapu = bpy.data.objects.new('halaman_modern_sapu', me); sapu.location = (0, 0, Z_BARU); coll.objects.link(sapu); sapu.modifiers.new('muka', 'NODES').node_group = ng_muka()
    era.span(sapu, T_SAPU, T_LAMA_OUT, 'pop', 'pop')
    # 2) continuous floor after the sweep
    ph0 = math.atan2(_U[1], _U[0])
    A = sorted(set([TAU * k / 540 for k in range(540)] + [math.atan2(y, x) % TAU for x, y in GS.mataf_ring()] + [(math.atan2(v, u) + ph0) % TAU for u in (GH.CU0, GH.CU1) for v in (GH.CV0, GH.CV1)]))
    n = len(A); a = np.array(A); lim = np.array([rt(q) for q in A]); Rr = [3.0, 9.0, 14.0] + [15.0 + 0.5 * k for k in range(17)] + [30.0, 42.0, 60.0, 1e3]
    r = np.minimum(np.array(Rr)[:, None], lim); x, y = r * np.cos(a), r * np.sin(a); z = tinggi_baru(x, y)
    Vt = [(0.0, 0.0, 0.0)] + np.stack([x, y, z], -1).reshape(-1, 3).tolist(); FC = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    for j in range(len(Rr) - 1):
        FC += [(1 + j * n + k, 1 + (j + 1) * n + k, 1 + (j + 1) * n + (k + 1) % n, 1 + j * n + (k + 1) % n) for k in range(n) if r[j + 1, k] > r[j, k] + 1e-4 or r[j + 1, (k + 1) % n] > r[j, (k + 1) % n] + 1e-4]
    m2 = bpy.data.meshes.new('halaman_modern'); m2.from_pydata(Vt, [], FC); m2.materials.append(HP.mat('halaman_modern')); m2.update()
    ob = bpy.data.objects.new('halaman_modern', m2); ob.location = (0, 0, Z_BARU); coll.objects.link(ob); era.span(ob, T_LAMA_OUT, None, 'pop', 'pop')
    era._key(ob, 'scale', 2, T_RATA[0], 1.0); era._key(ob, 'scale', 2, T_RATA[1], 0.001)
    return len(xy), sum(len(p.vertices) - 2 for m in (me, m2) for p in m.polygons)


# ================================================================================================= buildings and posts

def bangunan(coll, fr):
    from lib.coords import KAABA_DOOR
    buat = dict(hanafi=HP.hanafi, maliki=lambda w, d: HP.paviliun(w, d, 'halaman_papan'), hanbali=lambda w, d: HP.paviliun(w, d, 'halaman_timbal'), zamzam=HP.zamzam,
                kubbah_1=lambda w, d: HP.kubbah(w, d, 3), kubbah_2=lambda w, d: HP.kubbah(w, d, 1), bab_salam_dalam=HP.bab_salam, mimbar=HP.mimbar, tangga=HP.tangga)
    tri = {}
    def pasang(nm, B, x, y, a, t0, t1, mi='grow', mo='sink'):
        ob = bpy.data.objects.new(nm, B.mesh(nm)); ob.location = (x, y, 0.0); ob.rotation_euler = (0, 0, a); coll.objects.link(ob)
        era.span(ob, t0, t1, mi, mo, GH.D_IN, GH.D_OUT, height=5.0); tri[nm] = B.tris()
    for k, fn in buat.items():
        d = GH.CB[k]; G = fr[k]
        G = GH._toward_kaaba(G) if k == 'mimbar' else GH._toward_kaaba(G, KAABA_DOOR) if k == 'tangga' else G
        pasang(GH.NAMES[k], fn(d['w'], d['d']), *G.c, math.radians(G.ang), d['t_in'], d['t_out'])
    mx, my = GH.maqam_xy(); a0 = math.radians(GH.bearing_to_math(56.3))
    pasang('maqam_ibrahim_utsmani', HP.maqam(GH.MQ_R, GH.MQ_PLINTH), mx, my, a0, *GH.T_MAQAM)
    pasang('maqam_batu_utsmani', HP.maqam_batu(), mx, my, a0, GH.T_MAQAM[0], GH.T_STONE_OUT, 'pop', 'pop')
    return tri


def tiang(coll, fr, pr):
    """32 bronze posts, linked chains, 7 glass lamps per span (positions from greybox.courtyard.pole_positions)."""
    arcs, closed = GH.pole_positions(fr); H, ZC, SAG = 4.6, 4.2, 0.28; rnd = random.Random(SEED + 9)
    allp = [p for a in arcs for p in a]; spans = [s for a in arcs for s in zip(a, a[1:])] + ([(a[-1], a[0]) for a in arcs] if closed else [])
    it = [pr.tambah(HP.tiang_lampu(k, H, GH.Z_COURT).mesh(f'hal_tiang_{k}')) for k in (0, 1)]; il = [pr.tambah(HP.lampu(k).mesh(f'hal_lampu_{k}')) for k in (0, 1, 2)]
    P = [(x, y, 0.0) for x, y in allp]; pid = [it[i % 2] for i in range(len(P))]; rz = [math.atan2(y, x) for x, y in allp]; zc = lambda f: ZC - SAG * 4 * f * (1 - f); B = HP.Bag()
    for p, q in spans:
        HP.rantai(B, p, q, zc)
        for i in range(7):
            f = (i + 1) / 8; P.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, zc(f) - 0.012)); pid.append(il[rnd.choice((0, 0, 1, 2))]); rz.append(rnd.uniform(0, TAU))
    pr.lampu = (P, pid, rz); ob = bpy.data.objects.new('halaman_rantai', B.mesh('halaman_rantai')); coll.objects.link(ob)
    era.span(ob, GH.T_POLE_IN, GH.T_POLE_OUT, 'grow', 'sink', 0.8, 0.5, height=5.0)
    return len(allp), len(spans), B.tris()


# ================================================================================================= gravel grains

def butir(coll, kam, G, pr):
    """3D grains in 0.5 m patches: dense on gravel near the camera, thinning with distance; a few on the strip and stone paths."""
    rng = np.random.default_rng(SEED + 10); bentuk, Fc = HP._bentuk(rng, 9)
    kelas = {}
    for nm, n, d0, d1, pw, nv in (('rapat', 200, 0.013, 0.055, 2.5, 4), ('sedang', 80, 0.013, 0.050, 2.6, 4), ('jarang', 16, 0.012, 0.045, 2.4, 4), ('besar', 5, 0.045, 0.11, 2.0, 3)):
        kelas[nm] = [pr.tambah(HP.petak_butir(rng, bentuk, Fc, n, d0, d1, pw, f'hal_butir_{nm}_{k}')) for k in range(nv)]
    s = HP.UBIN; gu = np.arange(GH.CU0 + s / 2, GH.CU1, s); gv = np.arange(GH.CV0 + s / 2, GH.CV1, s); u, v = [a.ravel() for a in np.meshgrid(gu, gv)]
    x, y = ke_dunia(u, v); D = kam.jarak(x, y); q = rho(u, v, GH.R_B); r = np.hypot(u, v); dl = r - r / np.maximum(q, 1e-6)
    inj = G.injak(u, v); b = np.clip(0.5 + 0.55 * derau(u, v, 0.21, 11, 3), 0, 1); acak = rng.random(len(u))
    jl = np.full(len(u), 1e9)
    for phi, _ in G.jalur:
        ss = u * math.cos(phi) + v * math.sin(phi); jl = np.minimum(jl, np.where(ss > 0, np.abs(-u * math.sin(phi) + v * math.cos(phi)), 1e9))
    luar = (dl + G.gelombang(u, v) > 0.25) & (jl > GH.W_CAUSE / 2 + 0.28); pita = (dl < -0.3) & (rho(u, v, GH.R_P) > 1.02) & (jl > 2.0)
    pd = np.clip((70 - D) / 38, 0, 1) ** 1.3; K = np.full(len(u), '', dtype=object); rapat = b * (1 - 0.85 * inj)
    K[luar & (acak < pd)] = 'sedang'; K[luar & (acak < pd) & (rapat > 0.46)] = 'rapat'; K[luar & (acak < pd) & (rapat < 0.20)] = 'jarang'
    K[pita & (acak < pd * np.clip(0.75 + 0.6 * derau(u, v, 0.3, 12, 2), 0.1, 1))] = 'jarang'
    big = luar & (D < 160) & (rng.random(len(u)) < 0.030 * (1 - 0.7 * inj))
    P, pid = [], []; z = np.where(luar, G.tinggi(u, v, inj) - 0.002, 0.0625)
    for nm in ('rapat', 'sedang', 'jarang', 'besar'):
        m = big if nm == 'besar' else K == nm; n = int(m.sum()); P.append(np.stack([x[m], y[m], z[m]], -1)); pid.append(np.array(kelas[nm])[rng.integers(0, len(kelas[nm]), n)])
    P, pid = np.concatenate(P), np.concatenate(pid); n = len(P); ph = math.atan2(_U[1], _U[0])
    fl = np.where(ke_lokal(P[:, 0], P[:, 1])[0] * 0 + rho(*ke_lokal(P[:, 0], P[:, 1]), GH.R_B) < 1.0, F(GH.T_OTT + 0.75), F(T_GR_PADAT))
    return P, pid, ph + rng.integers(0, 4, n) * math.pi / 2, fl, F(t_sapu(P[:, 0], P[:, 1]) + 0.02)


# ================================================================================================= build

def _kunci(m, nama, kunci):
    s = m.node_tree.nodes[nama].outputs[0]
    for t, v in kunci:
        s.default_value = v; s.keyframe_insert('default_value', frame=era.frame(t))
    for c in era._fcurves(m.node_tree.animation_data.action):
        for k in c.keyframe_points: k.interpolation = 'LINEAR'


def build(scene):
    t0 = time.time(); coll = bpy.data.collections.get(NAME) or bpy.data.collections.new(NAME)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    fr = GH.bldg_frames(); kam = Kamera(30.2, 33.6); G = Kerikil(); pr = Purwa()
    # gravel: grows (transparent), then opaque
    me = G.mesh(); ug = sum(len(p.vertices) - 2 for p in me.polygons); me.materials.append(HP.mat('halaman_kerikil')); mt = me.copy(); mt.name = 'halaman_kerikil_tumbuh'
    mt.materials.clear(); mt.materials.append(HP.mat('halaman_kerikil_tumbuh')); _kunci(HP.mat('halaman_kerikil_tumbuh'), 'waktu', ((21.0, 21.0), (28.0, 28.0)))
    a = bpy.data.objects.new('halaman_kerikil_tumbuh', mt); b = bpy.data.objects.new('halaman_kerikil', me); coll.objects.link(a); coll.objects.link(b)
    era.span(a, 21.8, T_GR_PADAT, 'pop', 'pop'); era.span(b, T_GR_PADAT, T_LAMA_OUT, 'pop', 'pop')
    # Ottoman floor, paths, modern marble
    Ls = [mataf(coll, kam), *lantai_utsmani(coll, kam), jalur_batu(coll, kam)]; nm, tm = marmer_modern(coll)
    tri = bangunan(coll, fr); np_, ns, tr = tiang(coll, fr, pr); P, pid, rz, fi, fo = butir(coll, kam, G, pr)
    pr.group()
    ob = pr.sebar('halaman_tiang_lampu', coll, pr.lampu[0], pr.lampu[1], pr.lampu[2], 1.0); era.span(ob, GH.T_POLE_IN, GH.T_POLE_OUT, 'grow', 'sink', 0.8, 0.5, height=5.0)
    ob['n_poles'] = np_; ob['n_spans'] = ns
    era.span(pr.sebar('halaman_butir', coll, P, pid, rz, 1.0, fi, fo), T_GR_PADAT, T_LAMA_OUT, 'pop', 'pop')
    dt = math.dist(fr['tangga'].c, GH.CB['tangga']['xy']); tl = sum(L.tri for L in Ls); tp = sum(pr.tri); tb = sum(tri.values())
    print(f'[halaman] lamp posts {np_}, spans {ns}, stair shifted {dt:.1f} m; slabs {[L.n for L in Ls]}, modern slabs {nm}', flush=True)
    print(f'[halaman] unique triangles {2 * ug + tl + tm + tp + tb + tr}: gravel 2 x {ug}, slabs {tl}, modern marble {tm}, prototypes {tp}, buildings {tb}, chains {tr}; '
          f'instances {len(P) + len(pr.lampu[0])} ({sum(pr.tri[i] for i in pid) / 1e6:.1f} million grain triangles visible); {time.time() - t0:.1f} s', flush=True)
    print('[halaman] ' + ', '.join(f'{k} {v}' for k, v in sorted(tri.items(), key=lambda q: -q[1])), flush=True)
