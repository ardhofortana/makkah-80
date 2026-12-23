"""Saudi expansions, final quality (stage 5, 50-80 s): 2- and 4-storey Mas'a, first gallery, King Fahd wing, one-row
Ottoman portico and Saudi Riwaq at the edge of the mataf, north building, gates, 13 minarets, bridges, OSM plazas, night lights.
Full replacement for greybox/saudi.py.

Plan, schedule, heights and the division into parts (permanent / demolished at 66 s / edge on the Fahd line) are IMPORTED from
greybox.saudi (GB) and lib.plan: Polar, SEGS1, T_SEG1, _fahd_parts, _t_masa, _wedge, _piece, _t_clear, _plaza, NIGHT, heights H_*, etc.
Mesh object names are the same as in the grey-box (galeri1_utara, masa_4lantai_2, ...); their instances are named inst_<name> and
use the same time keys. Only the content is new:

  - building bodies (Denah) = the same polar bands / prisms, with window or inner-wall material on the outer side;
  - in front of them instanced facade bays (detail/saudi_parts.py) along every OSM edge: `_sisi`;
  - roofs: jointed slab material (saudi_atap*) on the same roof planes, parapets, skylights, air-handling units, stair
    heads, lamp posts: `_atap_grid`. Footprints of roof objects are recorded in HALANGAN (used by crowd if it wants to avoid them);
  - plazas: tiles follow the terrain on a 6.5 m grid (not large triangles that the terrain pokes through), kerbed edges, floodlight poles.

The floor inside plan.COURT and the modern mataf floor up to the edge of the opening (Polar 'm') belong to the courtyard module; this module
lays floor from the edge of the opening outwards. Data (c) OpenStreetMap contributors, ODbL.
"""
import math, random
from collections import namedtuple
import bpy, bmesh
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from lib import era, geo, plan, osm, terrain
from greybox import saudi as GB
from detail import saudi_parts as SP
from detail import arcades_parts as AP
from detail.saudi_parts import Denah, Protos

NAME = 'saudi'
SEED = 1955
C, MS = GB.C, GB.MS
H1, PAR = GB.H1, GB.PAR
BK, JD, BT, MR = 'saudi_bukaan', 'saudi_jendela', 'saudi_batu', 'saudi_marmer'
HALANGAN = []                # (x, y, radius, roof z, start s, removal s) roof objects, filled by build()
Kunci = namedtuple('Kunci', 'nama t d t_out mo do bz mi')


def K(nama, t, d=1.0, t_out=None, mo='pop', do=0.5, bz=0.0, mi='grow'):
    return Kunci(nama, t, d, t_out, mo, do, bz, mi)


class Site:
    """Instance points and plan meshes per time key."""

    def __init__(self):
        self.pr, self.pts, self.bag = Protos(), {}, {}
        self.rnd = random.Random(SEED)

    def put(self, key, name, fn, x, y, z=0.0, rz=0.0, scl=(1.0, 1.0, 1.0)):
        """One instance; absolute z (prototype base)."""
        self.pts.setdefault(key, []).append((x, y, z, rz, scl, self.pr.get(name, fn), 0.001 + 0.998 * self.rnd.random()))

    def mesh(self, key):
        return self.bag.setdefault(key, Denah())

    def emit(self, coll):
        ng = self.pr.group()
        for k in sorted(set(self.pts) | set(self.bag), key=lambda k: (k.t, k.nama, k.bz)):
            P, B, obs = self.pts.get(k), self.bag.get(k), []
            if B is not None and B.F:
                obs.append(B.bangun(k.nama, coll, k.bz if k.bz else None))
            if P:
                c = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P), k.bz)
                obs.append(AP.points_object('inst_' + k.nama, P, ng, coll, c))
            g = _gelombang(k)
            for ob in obs:
                era.span(ob, t_in=k.t, t_out=k.t_out, mode_in='pop' if g else k.mi, mode_out=k.mo, dur_in=k.d, dur_out=k.do)
                if g:
                    _naik(ob, k, *g)


# ================================================================================================= buildings rising in a wave

def _gelombang(k):
    """(delay(x, y), spread) for large parts: the building rises as a wave travelling along its segment, not as one
    roof slab that appears all at once on the ground. spread = time difference end to end (s); rise duration = k.d - spread, so the finish
    time does not change. None = rise simultaneously (small objects)."""
    def sudut(a0, a1, jeda, c=C):                               # from angle a0 (first) to a1 (last) around c, degrees
        m, h = (a0 + a1) / 2, (a1 - a0) / 2
        def f(x, y):
            d = (math.degrees(math.atan2(y - c[1], x - c[0])) - m + 180.0) % 360.0 - 180.0
            return jeda * min(max(0.5 + 0.5 * d / h, 0.0), 1.0)
        return f, jeda
    def utara(y0, y1, jeda):
        return (lambda x, y: jeda * min(max((y - y0) / (y1 - y0), 0.0), 1.0)), jeda
    n = k.nama; ekor = n.rsplit('_', 1)[-1]; P = GB.polar(); ys, ym = MS['y_safa'], MS['y_marwah']
    if n.startswith('galeri1_') and n != 'galeri1_muka_safa':
        a, b = next((a, b) for nama, a, b in GB.SEGS1 if n.endswith('_' + nama))
        return sudut(b, a, GB.DT_SEG1)
    if n.startswith('fahd_sayap_'):
        a, b, _ = GB._fahd_parts(P)[int(ekor)]; return sudut(b, a, 0.4)
    if n == 'fahd_atap_kubah':
        return sudut(P.kfc, P.kfa, 0.35)
    if n.startswith('gedung_utara_') and ekor.isdigit():        # from the mosque side outwards: slices that start together stay joined
        r = [math.hypot(*q) for q in GB._clean(osm.multipolygon_outers('1472531')[2 if 'luar' in n else 1])]; r0, r1 = min(r), max(r)
        return (lambda x, y: 0.45 * min(max((math.hypot(x, y) - r0) / (r1 - r0), 0.0), 1.0)), 0.45
    if n == 'gedung_utara_atap':
        return sudut(75, 178, 0.45, (0.0, 0.0))
    if n.startswith('masa_2lantai_'):
        i = int(ekor); return utara(ys + (ym - ys) * i / 6, ys + (ym - ys) * (i + 1) / 6, 0.25)
    if n.startswith('masa_4lantai_'):
        i = int(ekor); return utara(ys + (ym - ys) * (i + 1) / 4, ys + (ym - ys) * i / 4, 0.35)
    return None


def _grup_naik(titik):
    """Node: z' = z * rise(t - t_in - delay) and 3 m below ground before its turn; titik=True (points) also scales the instance 'scl'."""
    nama = 'saudi_naik_titik' if titik else 'saudi_naik'; ng = bpy.data.node_groups.get(nama)
    if ng:
        return ng
    ng = bpy.data.node_groups.new(nama, 'GeometryNodeTree'); N, Lk = ng.nodes, ng.links
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for q in ('t_in', 'lama'):
        ng.interface.new_socket(q, in_out='INPUT', socket_type='NodeSocketFloat')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    def m(op, a, b):
        n = N.new('ShaderNodeMath'); n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                Lk.new(v, n.inputs[i])
        return n.outputs[0]
    def attr(name, typ):
        a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = typ; a.inputs['Name'].default_value = name
        return a.outputs['Attribute']
    tm = N.new('GeometryNodeInputSceneTime'); t = m('DIVIDE', m('SUBTRACT', tm.outputs['Frame'], 1.0), era.FPS)
    d = m('SUBTRACT', m('SUBTRACT', t, gi.outputs['t_in']), attr('tunda', 'FLOAT'))
    u = m('MINIMUM', m('MAXIMUM', m('DIVIDE', d, gi.outputs['lama']), 0.0), 1.0)
    f = m('MAXIMUM', m('MULTIPLY', m('MULTIPLY', u, u), m('SUBTRACT', 3.0, m('MULTIPLY', 2.0, u))), 0.001)
    off = m('MULTIPLY', m('MINIMUM', m('MAXIMUM', m('DIVIDE', m('MULTIPLY', d, -1.0), 0.04), 0.0), 1.0), -3.0)
    ps = N.new('GeometryNodeInputPosition'); sp = N.new('ShaderNodeSeparateXYZ'); Lk.new(ps.outputs[0], sp.inputs[0])
    cb = N.new('ShaderNodeCombineXYZ'); Lk.new(sp.outputs[0], cb.inputs[0]); Lk.new(sp.outputs[1], cb.inputs[1]); Lk.new(m('ADD', m('MULTIPLY', sp.outputs[2], f), off), cb.inputs[2])
    st = N.new('GeometryNodeSetPosition'); Lk.new(gi.outputs['Geometry'], st.inputs['Geometry']); Lk.new(cb.outputs[0], st.inputs['Position']); akhir = st.outputs[0]
    if titik:
        s1 = N.new('ShaderNodeSeparateXYZ'); Lk.new(attr('scl', 'FLOAT_VECTOR'), s1.inputs[0])
        c1 = N.new('ShaderNodeCombineXYZ'); Lk.new(s1.outputs[0], c1.inputs[0]); Lk.new(s1.outputs[1], c1.inputs[1]); Lk.new(m('MULTIPLY', s1.outputs[2], f), c1.inputs[2])
        sa = N.new('GeometryNodeStoreNamedAttribute'); sa.data_type = 'FLOAT_VECTOR'; sa.domain = 'POINT'; sa.inputs['Name'].default_value = 'scl'
        Lk.new(gi.outputs['Geometry'], sa.inputs['Geometry']); Lk.new(c1.outputs[0], sa.inputs['Value']); Lk.new(sa.outputs[0], st.inputs['Geometry'])
    Lk.new(akhir, go.inputs[0])
    return ng


def _naik(ob, k, tunda, jeda):
    """Attach the wave to one plan object or instance point object."""
    me = ob.data; L = ob.location; titik = 'scl' in me.attributes
    me.attributes.new('tunda', 'FLOAT', 'POINT').data.foreach_set('value', [tunda(v.co.x + L.x, v.co.y + L.y) for v in me.vertices])
    mod = ob.modifiers.new('naik', 'NODES'); mod.node_group = _grup_naik(titik)
    ids = {i.name: i.identifier for i in mod.node_group.interface.items_tree if i.in_out == 'INPUT'}
    for q, v in (('t_in', k.t), ('lama', max(k.d - jeda, 0.2))):
        getattr(mod.properties.inputs, ids[q]).value = float(v)
    if titik:
        ob.modifiers.move(len(ob.modifiers) - 1, 0)             # before the points are replaced by instances


# ================================================================================================= edges and facade bays

def _rapi(pts, tol, tutup=True):
    """Remove nearly collinear points and segments < 0.5 m."""
    p = [tuple(q) for q in pts]
    while len(p) > (3 if tutup else 2):
        n = len(p); best = None
        for i in range(n) if tutup else range(1, n - 1):
            a, b, c = p[i - 1], p[i], p[(i + 1) % n]
            L = math.dist(a, c)
            d = math.dist(a, b) if L < 1e-6 else abs((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / L
            if min(math.dist(a, b), math.dist(b, c)) < 0.5:
                d = min(d, 0.5 * tol)
            if d < tol and (best is None or d < best[0]):
                best = (d, i)
        if best is None:
            break
        p.pop(best[1])
    return p


def _sisi(S, kunci, pts, t, L0, petak, polos=None, z=0.0, minL=2.6, tutup=True, tol=0.35, lampu=None, tiang=None):
    """Facade bays along a polygon/polyline (CCW, outside on the right). petak (bay), polos (plain) = (name, builder function); petak has
    nominal width L0, polos is 1 m wide, both stretched along x. kunci(x, y) -> Kunci or None (not built).
    Corners are mitred by the thickness t. lampu = (every n bays, inset m, z). tiang = (roof z, parapet height, distance of the
    parapet axis from the edge): stone posts at corners that close the parapet gap."""
    p = _rapi(pts, tol, tutup); n = len(p); m = n if tutup else n - 1
    E = []
    for i in range(m):
        a, b = p[i], p[(i + 1) % n]; L = math.dist(a, b)
        E.append((a, b, L, (b[0] - a[0]) / L, (b[1] - a[1]) / L))
    def miter(e0, e1):                                          # extension of a segment at a corner: t tan(turn / 2)
        cr = e0[3] * e1[4] - e0[4] * e1[3]; dt = e0[3] * e1[3] + e0[4] * e1[4]
        return max(-1.2 * t, min(1.2 * t, t * math.tan(math.atan2(cr, dt) / 2) if dt > -0.95 else 0.0))
    jl = 0
    for i in range(m) if tiang else ():
        if i == 0 and not tutup:
            continue
        e0, e1 = E[i - 1], E[i]; bx, by = e0[4] + e1[4], -(e0[3] + e1[3]); q = math.hypot(bx, by)       # outward bisector
        if q < 0.3 or abs(e0[3] * e1[4] - e0[4] * e1[3]) < 0.12:
            continue
        o = tiang[2] * 2.0 / q; x, y = e1[0][0] + bx / q * o, e1[0][1] + by / q * o; key = kunci(x, y)
        if key is not None:
            S.put(key, f'tiang_parapet_{tiang[1]:.1f}', lambda: SP.tiang_parapet(tiang[1]), x, y, tiang[0], math.atan2(by, bx) - 0.5 * math.pi)
    for i, (a, b, L, dx, dy) in enumerate(E):
        s0 = -miter(E[i - 1], E[i]) if (tutup or i > 0) else 0.0
        s1 = L + (miter(E[i], E[(i + 1) % m]) if (tutup or i < m - 1) else 0.0)
        W = s1 - s0
        if W < 0.05:
            continue
        rz = math.atan2(-dy, -dx)
        bays = max(1, round(W / L0)) if W >= minL else 0
        q = petak if bays else (polos or petak); w = W / max(bays, 1); sc = w / (L0 if bays else 1.0)
        if not bays and polos is None:
            continue
        for k in range(max(bays, 1)):
            s = s0 + (k + 0.5) * w; x, y = a[0] + dx * s, a[1] + dy * s
            key = kunci(x, y)
            if key is None:
                continue
            S.put(key, q[0], q[1], x, y, z, rz, (sc, 1.0, 1.0))
            jl += 1
            if lampu and bays and jl % lampu[0] == 0:
                S.put(key, 'lampu_atap', SP.lampu_atap, x - dy * lampu[1], y + dx * lampu[1], lampu[2], rz)


def _potong(poly, z0, h, planes=()):
    """Like GB._piece (polygon prism cut by vertical planes), but uses constrained Delaunay triangulation:
    the OSM ring of the north building touches itself at a notch, and ordinary triangulation closes that notch with a flipped
    triangle (visible as a brown hole in the grey-box). bmesh or None if empty."""
    poly = GB._clean(poly); n = len(poly)
    vs, _, fs, *_ = delaunay_2d_cdt([Vector(p) for p in poly], [(i, (i + 1) % n) for i in range(n)], [], 0, 1e-4)
    bm = bmesh.new(); V = [bm.verts.new((v.x, v.y, z0)) for v in vs]
    for f in fs:
        if GB._inside(sum(vs[i].x for i in f) / len(f), sum(vs[i].y for i in f) / len(f), poly):
            bm.faces.new([V[i] for i in f])
    for (px, py), (nx, ny) in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(px, py, z0), plane_no=(nx, ny, 0.0), clear_outer=True)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    if not bm.faces:
        bm.free(); return None
    bm.normal_update()
    for f in bm.faces:
        if (f.normal.z > 0) == (h > 0):
            f.normal_flip()
    if h > 0:
        top = [g for g in bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=top, vec=(0, 0, h)); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _jarak(x, y, poly):
    n = len(poly); best = 1e18
    for i in range(n):
        ax, ay = poly[i]; bx, by = poly[(i + 1) % n]; ex, ey = bx - ax, by - ay; l2 = ex * ex + ey * ey + 1e-12
        u = max(0.0, min(1.0, ((x - ax) * ex + (y - ay) * ey) / l2)); d = (x - ax - u * ex) ** 2 + (y - ay - u * ey) ** 2
        best = min(best, d)
    return math.sqrt(best)


def _dalam(x, y, poly, tepi=0.0):
    return GB._inside(x, y, poly) and (tepi <= 0.0 or _jarak(x, y, poly) > tepi)


def _benda(S, daerah, name, fn, x, y, rz, lx, ly, z, halang=True):
    """Place one roof object if its whole footprint (lx x ly, rotated rz) is in one area. daerah (area) (x, y) -> Kunci."""
    c, s = math.cos(rz), math.sin(rz); keys = set()
    for a in (-0.5, 0.0, 0.5):
        for b in (-0.5, 0.0, 0.5):
            k = daerah(x + a * lx * c - b * ly * s, y + a * lx * s + b * ly * c)
            if k is None:
                return False
            keys.add(k)
    if len(keys) != 1:
        return False
    k = keys.pop(); S.put(k, name, fn, x, y, z, rz)
    if halang:
        HALANGAN.append((x, y, 0.5 * math.hypot(lx, ly), z, k.t, 999.0 if k.t_out is None else k.t_out))
    return True


# ================================================================================================= Mas'a

def _blok_masa(S, key, x0, x1, y0, y1, H, levels, pitch, dep, petak, atap, ujung):
    """One Mas'a segment (greybox._arcade_block): core with lit inner walls, floor slabs, portico bays on the east
    and west faces, and at the north / south end if the segment is the end of the building."""
    mb = S.mesh(key)
    ya, yb = y0 + (dep if ujung[0] else 0.0), y1 - (dep if ujung[1] else 0.0)
    cx0, cx1 = x0 + dep, x1 - dep
    mb.quad((cx1, ya), (cx1, yb), 0.0, H, BK); mb.quad((cx0, yb), (cx0, ya), 0.0, H, BK)
    mb.quad((cx0, ya), (cx1, ya), 0.0, H, BK if ujung[0] else BT); mb.quad((cx1, yb), (cx0, yb), 0.0, H, BK if ujung[1] else BT)
    mb.f([mb.v((x, y, H)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], atap)
    for z in list(levels) + [H - 0.5]:
        a, b = z - 0.5, (z + 0.5 if z < H - 1.0 else H - 0.02)
        for xa, xb in ((x0 + 0.02, cx0 + 0.02), (cx1 - 0.02, x1 - 0.02)):
            mb.prism([(xa, y0), (xb, y0), (xb, y1), (xa, y1)], a, b, BT, MR)
        for e, u0, u1 in ((ujung[0], y0 + 0.02, ya + 0.02), (ujung[1], yb - 0.02, y1 - 0.02)):
            if e:
                mb.prism([(cx0, u0), (cx1, u0), (cx1, u1), (cx0, u1)], a, b, BT, MR)
    mb.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], 0.0, 0.06, MR, MR)
    n = max(1, round((y1 - y0) / pitch)); L = (y1 - y0) / n
    for x, rz in ((x1, -math.pi / 2), (x0, math.pi / 2)):
        for k in range(n):
            S.put(key, *petak, x, y0 + (k + 0.5) * L, 0.0, rz, (L / pitch, 1.0, 1.0))
    m = max(1, round((x1 - x0) / pitch)); W = (x1 - x0) / m
    for e, y, rz in ((ujung[0], y0, math.pi), (ujung[1], y1, 0.0)):
        if e:
            for k in range(m):
                S.put(key, *petak, x0 + (k + 0.5) * W, y, 0.0, rz, (W / pitch, 1.0, 1.0))


def _masa1(S):
    x0, x1 = MS['x'] - MS['width_1'] / 2, MS['x'] + MS['width_1'] / 2
    span = MS['y_marwah'] - MS['y_safa']
    ys = [MS['y_safa'] + span * k / 6 for k in range(7)]; y3 = [MS['y_safa'] + span * k / 4 for k in range(5)]
    for k in range(6):
        t_end = max(GB._t_masa(3, i) + GB.DUR_MASA3 for i in range(4) if y3[i] < ys[k + 1] - 1e-6 and y3[i + 1] > ys[k] + 1e-6)
        key = K(f'masa_2lantai_{k}', GB._t_masa(1, k), 0.8, t_end)
        _blok_masa(S, key, x0, x1, ys[k], ys[k + 1], GB.H_MASA1, (10.5,), 6.0, 2.5, ('muka_masa1', lambda: SP.muka_masa1(6.0)), 'saudi_atap_masa',
                   (k == 0, k == 5))
        H = GB.H_MASA1; n = 5
        for i in range(n):
            y = ys[k] + (i + 0.5) * (ys[k + 1] - ys[k]) / n
            S.put(key, 'sky_masa1', lambda: SP.sky_panjang(7.0, 2.6, 1.35, 7), MS['x'], y, H, math.pi / 2)
            S.put(key, 'ventilasi', SP.ventilasi, MS['x'] + (5.6 if i % 2 else -5.6), y + 4.0, H)
        S.put(key, 'tangga', SP.rumah_tangga, MS['x'] + (-6.2 if k % 2 else 6.2), ys[k] + 0.5 * (ys[k + 1] - ys[k]), H, math.pi / 2)
        for sx in (-1, 1):
            for i in range(4):
                S.put(key, 'lampu_atap', SP.lampu_atap, MS['x'] + sx * 8.6, ys[k] + (i + 0.5) * (ys[k + 1] - ys[k]) / 4, H, 0.0)


def _masa3(S):
    x0, x1 = MS['x'] - MS['width_3'] / 2, MS['x'] + MS['width_3'] / 2; H = GB.H_MASA3
    ys = [MS['y_safa'] + (MS['y_marwah'] - MS['y_safa']) * k / 4 for k in range(5)]
    for k in range(4):
        key = K(f'masa_4lantai_{k}', GB._t_masa(3, k), GB.DUR_MASA3)
        _blok_masa(S, key, x0, x1, ys[k], ys[k + 1], H, (9.5, 17.0, 23.5), 8.0, 3.0, ('muka_masa3', lambda: SP.muka_masa3(8.0)), 'saudi_atap_masa',
                   (k == 0, k == 3))
        n = 6; q = (ys[k + 1] - ys[k]) / n
        for i in range(n):
            y = ys[k] + (i + 0.5) * q
            if min(abs(y - MS['y_safa'] - 16.0), abs(y - MS['y_marwah'] + 16.0)) < 20.0:
                continue                                        # Safa and Marwah domes
            S.put(key, 'sky_besar', lambda: SP.sky_panjang(13.0, 4.2, 1.7, 8), MS['x'], y, H, math.pi / 2)
            for sx in (-1, 1):
                if (i + k + (sx > 0)) % 2:
                    S.put(key, 'ahu_0', lambda: SP.ahu(0), MS['x'] + sx * 13.0, y, H, math.pi / 2 * sx)
                else:
                    S.put(key, 'sky_kotak', SP.sky_kotak, MS['x'] + sx * 12.4, y, H)
        for sx in (-1, 1):
            for i in range(6):
                S.put(key, 'lampu_atap', SP.lampu_atap, MS['x'] + sx * 18.4, ys[k] + (i + 0.5) * (ys[k + 1] - ys[k]) / 6, H)
    for nm, y, k in (('safa', MS['y_safa'] + 16.0, 0), ('marwah', MS['y_marwah'] - 16.0, 3)):
        key = K(f'masa_kubah_{nm}', GB._t_masa(3, k) + GB.DUR_MASA3, 0.6, bz=H)
        S.put(key, 'kubah_masa', lambda: SP.kubah(13.0, 0.0, 4.0, seg=96, nj=28, puncak=2.5, alas=1.6), MS['x'], y, H)


# ================================================================================================= first gallery

def _ruas(th):
    return next((i for i, (_, a, b) in enumerate(GB.SEGS1) if a <= th < b), len(GB.SEGS1) - 1)


class Galeri:
    """Time key of a first-gallery part by point: permanent, demolished at 66 s, edge on the Fahd line (greybox._saudi1)."""

    def __init__(self, P):
        self.P = P

    def kunci(self, i, kelas):
        nama = GB.SEGS1[i][0]; t = GB.T_SEG1 + GB.DT_SEG1 * i
        if kelas == 'K':
            return K(f'galeri1_{nama}', t, GB.DUR_SEG1)
        if kelas == 'E':
            return K(f'galeri1_tepi_fahd_{nama}', t, GB.DUR_SEG1, plan.FAHD['t0'] + 1.6, 'sink', 0.6)
        return K(f'galeri1_dalam_{nama}', t, GB.DUR_SEG1, GB.T_OTT_OUT0, 'sink', GB.T_OTT_OUT1 - GB.T_OTT_OUT0)

    def di(self, x, y, masuk=0.6, luar=0.0):
        """Key at point (x, y): the radius is first shifted `masuk` towards the centre (for points on the outer face)."""
        th = GB._ang(x, y); r = math.dist((x, y), C) - masuk; v = self.P.val(th)
        if not v['ok']:
            return None
        pc = self.P.pieces(th)
        return self.kunci(_ruas(th), 'K' if pc['K'][0] <= r <= pc['K'][1] else 'R')

    def atap(self, x, y, m0=1.7, m1=2.2):
        """Key if (x, y) is on the gallery roof (radial distance m0 from the inner parapet, m1 from the outer edge)."""
        th = GB._ang(x, y); v = self.P.val(th); r = math.dist((x, y), C)
        if not v['ok'] or r < v['g'] + m0 or r > v['o1'] - m1:
            return None
        return self.di(x, y, 0.0)


def _pita(G, S, ths, i, kf):
    """Body of the first gallery for one angular range (greybox._gal_ring): a polar band per part."""
    P = G.P; V = [P.val(t) for t in ths]; PC = [P.pieces(t) for t in ths]
    g = [v['g'] for v in V]; o = [v['o1'] for v in V]; w = [v['g'] + v['ld'] for v in V]
    ws = [v['g'] + v['ld'] if v['ld'] > 0.3 else v['g'] for v in V]
    def band(a, b, z0, z1, mt, mi, mo):
        for q in ('R1', 'K', 'R2'):
            mb = S.mesh(G.kunci(i, 'K' if q == 'K' else 'R'))
            GB._clip_polar(mb, ths, a, b, [pc[q][0] for pc in PC], [pc[q][1] for pc in PC], z0, z1, mt, mi, mo)
    band(w, o, 0.0, H1, 'saudi_atap', BK, JD)
    band(g, ws, 0.0, 0.06, MR, MR, MR)
    band(g, ws, *GB.LV1, MR, BT, BT)
    band(g, ws, H1 - 1.0, H1 - 0.01, 'saudi_atap', BT, BT)
    sempit = [(t, v) for t, v in zip(ths, V) if v['ok'] and v['ld'] < 2.0]
    if len(sempit) > 1:                                         # narrow band without a portico: plain parapet on the inner face
        tt = [t for t, _ in sempit]; gg = [v['g'] for _, v in sempit]
        for a, b, z0, z1, m in ((0.15, 0.55, H1, H1 + 1.1, BT), (0.05, 0.65, H1 + 1.1, H1 + 1.2, MR)):
            GB._clip_polar(S.mesh(G.kunci(i, 'K')), tt, [x + a for x in gg], [x + b for x in gg], [-1e9] * len(tt), [1e9] * len(tt), z0, z1, m, m, m, 0.0)


def _parapet_polos():
    B = SP.Bag(); H = H1
    B.box(-0.5, 0.5, -0.62, -0.28, H, H + PAR - 0.1, BT); B.box(-0.5, 0.5, -0.72, -0.18, H + PAR - 0.1, H + PAR, MR)
    B.box(-0.5, 0.5, -0.56, -0.34, H + PAR, H + PAR + 0.15, 'saudi_tepi')
    return B


def _saudi1(S, P):
    G = Galeri(P); OU, GAP = GB.OUT, GB.GAP
    for i, (nama, a, b) in enumerate(GB.SEGS1):
        for p, q, kf in P.split_kf(a, b):
            _pita(G, S, P.sub(p, q), i, kf)
    # --- inner portico: bays between the pillar rows of greybox._piers (plan.BAY_U / BAY_V), corner pillars
    u0, u1, v0, v1 = OU['u0'] - GAP, OU['u1'] + GAP, OU['v0'] - GAP, OU['v1'] + GAP; sz = 1.4
    def grid(lo, hi, c, step):
        return [lo] + [c + k * step for k in range(math.ceil((lo + sz - c) / step), math.floor((hi - sz - c) / step) + 1)] + [hi]
    rot = math.radians(plan.ROT)
    sides = [('N', grid(u0, u1, plan.COURT['u0'], plan.BAY_U), plan.BAY_U, lambda s: (s, v1), -0.5 * math.pi),
             ('S', grid(u0, u1, plan.COURT['u0'], plan.BAY_U), plan.BAY_U, lambda s: (s, v0), 0.5 * math.pi),
             ('E', grid(v0, v1, plan.COURT['v0'], plan.BAY_V), plan.BAY_V, lambda s: (u1, s), math.pi),
             ('W', grid(v0, v1, plan.COURT['v0'], plan.BAY_V), plan.BAY_V, lambda s: (u0, s), 0.0)]
    def serambi(x, y):
        th = GB._ang(x, y); v = P.val(th)
        if not v['ok'] or v['ld'] < 2.0:
            return None
        return G.kunci(_ruas(th), 'R' if v['e'] > v['g'] + 0.7 else 'K')
    for sd, gr, step, f, a in sides:
        for s0, s1 in zip(gr, gr[1:]):
            if s1 - s0 < 1.0:
                continue
            x, y = plan.to_world(*f((s0 + s1) / 2)); key = serambi(x, y)
            if key:
                S.put(key, f'muka_dalam_{step:.2f}', lambda: SP.muka_dalam(step), x, y, 0.0, a - 0.5 * math.pi + rot, ((s1 - s0) / step, 1.0, 1.0))
    for u, su in ((u0, -1), (u1, 1)):
        for v, sv in ((v0, -1), (v1, 1)):
            x, y = plan.to_world(u + su * 0.55, v + sv * 0.55); key = serambi(x, y)
            if key:
                S.put(key, 'pilar_sudut', SP.pilar_sudut, x, y, 0.0, rot)
    # --- outer facade follows the OSM ring; plain parapet on the Mas'a side and the Fahd line
    ths = [t for t in P.ths]; runs = []
    for t0, t1 in zip(ths, ths[1:]):
        tm = (t0 + t1) / 2; v = P.val(tm)
        if not (v['ok'] and P.val(t0)['ok'] and P.val(t1)['ok']):
            jenis = None
        elif P.in_kf(tm):
            jenis = 'cut'
        else:
            jenis = 'masa' if v['o1'] < v['osm'] - 0.05 else 'osm'
        a, b = GB._pt(t0, P.val(t0)['o1']), GB._pt(t1, P.val(t1)['o1'])
        if runs and runs[-1][0] == jenis:
            runs[-1][1].append(b)
        else:
            runs.append((jenis, [a, b]))
    pita = [(3.5, 7.5), (12.5, 16.5)]
    luar = ('muka_luar_galeri', lambda: SP.muka_luar(4.6, H1, pita)); pol = ('polos_galeri', lambda: SP.polos(H1))
    tepi = lambda x, y: (lambda th: G.kunci(_ruas(th), 'E') if P.in_kf(th) else G.di(x, y))(GB._ang(x, y))
    for jenis, pts in runs:
        if jenis == 'osm':
            _sisi(S, G.di, pts, 0.45, 4.6, luar, pol, tutup=False, tol=0.25, lampu=(3, 2.2, H1), tiang=(H1, PAR, 0.05))
        elif jenis:
            if jenis == 'masa':                                 # Mas'a side south of Safa hill is not covered by the Mas'a: keeps its bays
                buka = [p for p in pts if p[1] < MS['y_safa'] + 1.0]
                if len(buka) > 1 and math.dist(buka[0], buka[-1]) > 2.5:
                    _sisi(S, G.di, buka, 0.45, 4.6, luar, pol, tutup=False, tol=0.25)
                    pts = [p for p in pts if p[1] >= MS['y_safa'] - 1.0]
                if len(pts) < 2:
                    continue
            _sisi(S, tepi, pts, 0.0, 1.0, ('parapet_polos', _parapet_polos), None, minL=0.3, tutup=False, tol=0.05)
    for t0, t1 in zip(ths, ths[1:]):                            # end face of the gallery (Safa): radial wall also gets bays
        a, b = P.val(t0), P.val(t1)
        if a['ok'] == b['ok']:
            continue
        th, v = (t1, b) if b['ok'] else (t0, a)
        if v['o1'] - v['g'] > 3.0:
            e = [GB._pt(th, v['g'] + v['ld']), GB._pt(th, v['o1'])]; d = 0.3 if b['ok'] else -0.3
            _sisi(S, lambda x, y: G.di(*GB._pt(th + d, math.dist((x, y), C)), 0.0), e if b['ok'] else e[::-1], 0.45, 4.6, luar, pol, tutup=False)
    for t0, t1 in zip(ths, ths[1:]):                            # cut face at Safa: exposed when the east side is demolished (66 s)
        a, b = P.val(t0), P.val(t1); k0, k1 = P.pieces(t0)['K'][1], P.pieces(t1)['K'][1]
        if not (a['ok'] and b['ok']) or (k0 >= a['o1']) == (k1 >= b['o1']) or abs(min(k0, a['o1']) - min(k1, b['o1'])) < 6.0:
            continue
        e = [GB._pt(t0, min(k0, a['o1'])), GB._pt(t1, min(k1, b['o1']))]
        ks = K('galeri1_muka_safa', GB.T_OTT_OUT0, GB.T_OTT_OUT1 - GB.T_OTT_OUT0)
        _sisi(S, lambda x, y: ks, e, 0.45, 4.6, luar, pol, tutup=False)
        print(f'[saudi] Safa cut face: angle {t0:.1f}, length {math.dist(*e):.0f} m')
    # --- west wing of the Mas'a at the Marwah end
    annex = GB._annex(); i8 = len(GB.SEGS1) - 1; XM = GB.X_MASA3
    for kel, planes in (('K', [((XM, 0.0), (1.0, 0.0))]), ('R', [((XM, 0.0), (-1.0, 0.0))])):
        bm = _potong(annex, 0.0, H1, planes)
        if bm is not None:
            S.mesh(G.kunci(i8, kel)).add_bm(bm, JD, 'saudi_atap', BT); bm.free()
    def sayap(x, y):
        if x > GB.X_MASA1 - 0.3 or (y < 161.0 and G.P.val(GB._ang(x, y))['o1'] > math.dist((x, y), C) - 0.5):
            return None
        return G.kunci(i8, 'K' if x < XM else 'R')
    _sisi(S, sayap, annex, 0.45, 4.6, luar, pol, tol=0.3, lampu=(3, 2.2, H1), tiang=(H1, PAR, 0.05))
    # --- gates and minarets
    for nama, pair in GB.GATES1.items():
        _gerbang(S, G.kunci(_ruas(GB._ang(*GB._mid(pair))), 'K'), pair, {}, GB.H_GATE)
    for pos in [p for pair in GB.GATES1.values() for p in pair] + GB.MIN_SAFA:
        t = GB.T_SEG1 + GB.DT_SEG1 * _ruas(GB._ang(*pos))
        _menara(S, 'menara89_saudi1', pos, 89.0, 1.0, min(t + GB.DUR_SEG1 + 0.1, plan.SAUDI1['t1'] - 1.0), 1.0)
    # --- roof objects on the slab grid (2 x 2 portico bays), mosque axes
    larang = GB.gate_polys()
    def daerah(x, y):
        k = G.atap(x, y)
        if k is None and _dalam(x, y, annex, 2.6) and x < GB.X_MASA1 - 2.0:
            k = G.kunci(i8, 'K' if x < XM else 'R')
        if k is None or any(GB._inside(x, y, p) or _jarak(x, y, p) < 1.0 for p in larang) or any(math.dist((x, y), m) < 6.5 for m in GB.minaret_points()):
            return None
        return k
    su, sv = SP.SLAB; u00, v00 = plan.COURT['u0'], plan.COURT['v0']; rnd = random.Random(SEED + 1)
    for i in range(-14, 34):
        for j in range(-14, 38):
            u, v = u00 + (i + 0.5) * su, v00 + (j + 0.5) * sv; x, y = plan.to_world(u, v); r = rnd.random(); e = rnd.random()
            if i % 2 == 0 and j % 2 == 0:
                if (i // 2 + j // 2) % 3:
                    _benda(S, daerah, 'sky_kotak', SP.sky_kotak, x, y, rot, 3.1, 3.1, H1)
            elif i % 6 == 1 and j % 2 and r < 0.8:
                _benda(S, daerah, 'tangga', SP.rumah_tangga, x, y, rot + (0.5 * math.pi if e < 0.5 else 0.0), 5.2, 4.0, H1)
            elif i % 3 == 0 and r < 0.25:
                _benda(S, daerah, 'ahu_1', lambda: SP.ahu(1), x, y, rot + (0.5 * math.pi if e < 0.5 else 0.0), 4.4, 2.8, H1)
            elif 0.4 < r < 0.55:
                _benda(S, daerah, 'ventilasi', SP.ventilasi, x + 1.4, y - 0.8, rot, 1.2, 1.2, H1)


def _gerbang(S, key, pair, kw, H):
    """Gate block at the position of greybox._gate (same depth, out, inset)."""
    depth, out, inset = kw.get('depth', 16.0), kw.get('out', 3.0), kw.get('inset', 7.5)
    mx, my, L, tx, ty, nx, ny = GB._gate_frame(*pair); w = L - inset
    S.put(key, f'gerbang_{w:.1f}_{depth:.0f}_{H:.0f}', lambda: SP.gerbang(w, depth, H), mx + nx * (out - depth / 2), my + ny * (out - depth / 2), 0.0,
          math.atan2(ny, nx) - 0.5 * math.pi)


def _menara(S, nama, pos, H, s, t, dur):
    n = sum(1 for k in S.pts if k.nama.startswith(nama))
    a = plan.ROT if s == 1.0 else math.degrees(math.atan2(pos[1], pos[0]))
    S.put(K(f'{nama}_{n}', t, dur), f'menara_{H:.0f}', lambda: SP.menara(H, s), pos[0], pos[1], 0.0, math.radians(a if s != 1.0 else plan.ROT))


# ================================================================================================= King Fahd wing

def _fahd(S, P):
    t0 = plan.FAHD['t0']; parts = GB._fahd_parts(P); keys = [K(f'fahd_sayap_{k}', t, 1.0) for k, (_, _, t) in enumerate(parts)]
    for key, (p, q, t) in zip(keys, parts):
        ths = P.sub(p, q)
        S.mesh(key).polar(ths, [P.val(t)['cut'] for t in ths], [P.val(t)['osm'] for t in ths], 0.0, H1, 'saudi_atap_fahd', BT, JD)
        if p <= GB._ang(*GB._mid(GB.GATE_FAHD)) < q:
            _gerbang(S, key, GB.GATE_FAHD, GB.GATE_ARGS[3][1], 30.0)
    def ruas(x, y):
        th = GB._ang(x, y)
        return next((k for k, (p, q, _) in zip(keys, parts) if p - 1e-6 <= th <= q + 1e-6), None)
    ths = P.sub(P.kfa, P.kfc); ring = [GB._pt(t, P.val(t)['osm']) for t in ths]
    pita = [(4.3, 9.0), (13.0, 17.0)]
    _sisi(S, ruas, ring, 0.45, 4.8, ('muka_luar_fahd', lambda: SP.muka_luar(4.8, H1, pita)), ('polos_galeri', lambda: SP.polos(H1)), tutup=False, tol=0.25,
          lampu=(3, 2.2, H1), tiang=(H1, PAR, 0.05))
    # tiered roof with clerestory windows, three domes
    z2 = 25.0; roof = GB._clean(osm.way_xy(GB.KF_ROOF)); kr = K('fahd_atap_kubah', t0 + 2.4, 0.6, bz=H1)
    S.mesh(kr).prism(roof, H1, z2, JD, 'saudi_atap_fahd')
    _sisi(S, lambda x, y: kr, roof, 0.35, 5.0, ('pita_fahd', lambda: SP.pita_jendela(5.0, z2 - H1, n=2, sill=1.6)), ('polos_pita_fahd', lambda: SP.polos_pita(z2 - H1)),
          z=H1, tol=0.4, lampu=(3, 1.8, z2))
    domes = []
    for wid in GB.KF_DOMES:
        xy = osm.way_xy(wid); cx = sum(p[0] for p in xy) / len(xy); cy = sum(p[1] for p in xy) / len(xy)
        r = 0.5 * max(max(p[0] for p in xy) - min(p[0] for p in xy), max(p[1] for p in xy) - min(p[1] for p in xy)); domes.append((cx, cy, r))
        S.put(kr, 'kubah_fahd', lambda: SP.kubah(r, 0.0, 27.0 - H1, seg=72, nj=16, puncak=2.0, alas=1.2), cx, cy, H1, 0.0)
    a = math.radians(-58.6); rnd = random.Random(SEED + 2); ca, sa = math.cos(a), math.sin(a)
    esk = [GB._clean(osm.way_xy(w)) for w in GB.ESCALATORS]
    def bebas(x, y):
        return not (any(math.dist((x, y), d[:2]) < d[2] + 2.4 for d in domes) or any(_jarak(x, y, g) < 1.0 or GB._inside(x, y, g) for g in GB.gate_polys() + esk)
                    or any(math.dist((x, y), m) < 6.5 for m in GB.minaret_points()))
    d25 = lambda x, y: kr if _dalam(x, y, roof, 1.6) and bebas(x, y) else None
    def d19(x, y):                                              # main roof (19.5 m) inside and outside the tiered band
        th = GB._ang(x, y)
        if not P.in_kf(th) or GB._inside(x, y, roof) or _jarak(x, y, roof) < 1.6 or not bebas(x, y):
            return None
        v = P.val(th); r = math.dist((x, y), C)
        return ruas(x, y) if v['cut'] + 2.2 < r < v['osm'] - 3.0 else None
    st = 11.4
    for i in range(-30, 30):
        for j in range(-30, 30):
            u, v = (i + 0.5) * st, (j + 0.5) * st; x, y = u * ca - v * sa, u * sa + v * ca; q = rnd.random()
            if GB._inside(x, y, roof):
                if (i + j) % 2 == 0:
                    _benda(S, d25, 'ahu_1', lambda: SP.ahu(1), x, y, a, 4.4, 2.8, z2)
            elif i % 3 == 0 and j % 2 == 0:
                _benda(S, d19, 'sky_fahd', lambda: SP.sky_panjang(6.4, 6.4, 2.0, 5), x, y, a, 7.0, 7.0, H1)
            elif i % 3 == 1 and q < 0.22:
                _benda(S, d19, 'ahu_0', lambda: SP.ahu(0), x, y, a, 6.4, 2.8, H1)
            elif i % 3 == 2 and j % 4 == 0:
                _benda(S, d19, 'tangga', SP.rumah_tangga, x, y, a, 5.2, 4.0, H1)
            elif q > 0.88:
                _benda(S, d19, 'ventilasi', SP.ventilasi, x, y, a, 1.2, 1.2, H1)
    # escalator buildings, minarets
    ke = K('fahd_eskalator', t0 + 2.2, 0.7)
    for wid in GB.ESCALATORS:
        xy = GB._clean(osm.way_xy(wid)); S.mesh(ke).prism(xy, 0.0, 25.0, JD, 'saudi_atap_fahd')
        _sisi(S, lambda x, y: ke, xy, 0.45, 4.8, ('muka_luar_esk', lambda: SP.muka_luar(4.8, 25.0, [(5.0, 9.0), (14.0, 18.0)], par=1.0)), ('polos_esk', lambda: SP.polos(25.0, 1.0)), tol=0.3)
        cx, cy = sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)
        S.put(ke, 'ahu_1', lambda: SP.ahu(1), cx, cy, 25.0, a); S.put(ke, 'sky_kotak', SP.sky_kotak, cx + 5.0 * ca, cy + 5.0 * sa, 25.0, a)
    for pos in GB.GATE_FAHD:
        _menara(S, 'menara89_fahd', pos, 89.0, 1.0, t0 + 2.2, 0.8)


# ================================================================================================= edge of the modern mataf

def _riwaq(S, P):
    H = GB.H_RIWAQ; pts = []
    for k, (nama, a, b) in enumerate(GB.SEGS1):
        key = K(f'riwaq_{nama}', GB.T_RIWAQ + 0.04 * k, 1.2); ths = P.sub(a, b); R = [GB.riwaq_radii(P.val(t)) for t in ths]
        g = [r[0] for r in R]; w = [r[1] for r in R]; o = [r[2] for r in R]; mb = S.mesh(key)
        mb.polar(ths, w, o, 0.0, H, 'saudi_atap_putih', BK, MR, minw=0.0)
        mb.polar(ths, [P.val(t)['m'] for t in ths], w, 0.0, 0.05, MR, MR, MR)      # portico floor, from the edge of the mataf opening
        for z0, z1 in ((9.2, 10.4), (18.4, 19.6), (H - 1.0, H - 0.01)):
            mb.polar(ths, [x + 0.1 for x in g], w, z0, z1, 'saudi_atap_putih' if z1 > 20 else MR, MR, MR)
        mb.polar(ths, [x - 0.55 for x in o], [x - 0.15 for x in o], H, H + 1.1, MR, MR, MR); mb.polar(ths, [x - 0.65 for x in o], [x - 0.05 for x in o], H + 1.1, H + 1.2, MR, MR, MR)
        pts += [(x, y, th) for x, y, _, th in GB._along(P, a, b, lambda v: v['off']['rp'], GB.PITCH)]
    pts.sort(key=lambda p: GB._ang(p[0], p[1]))                 # SEGS1 is ordered clockwise: sort so the segment joints are filled
    n = len(pts); rnd = random.Random(SEED + 3)
    for i in range(n):
        (x0, y0, t0), (x1, y1, t1) = pts[i], pts[(i + 1) % n]; L = math.dist((x0, y0), (x1, y1))
        if L > 30.0:
            continue
        nb = max(1, round(L / GB.PITCH))                        # at ring corners the distance between two points can be > one bay
        xm, ym = (x0 + x1) / 2, (y0 + y1) / 2; k = _ruas(GB._ang(xm, ym)); key = K(f'riwaq_{GB.SEGS1[k][0]}', GB.T_RIWAQ + 0.04 * k, 1.2)
        rz = math.atan2(y1 - y0, x1 - x0)                       # CCW: left = towards the mataf = +y
        for q in range(nb):
            u = (q + 0.5) / nb
            S.put(key, 'muka_riwaq', lambda: SP.muka_riwaq(GB.PITCH), x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, 0.0, rz, (L / nb / GB.PITCH, 1.0, 1.0))
        v = P.val(GB._ang(xm, ym)); r0 = v['off']['ri']; r1 = GB.riwaq_radii(v)[2]; a = math.atan2(ym - C[1], xm - C[0])
        at = lambda r: (C[0] + r * math.cos(a), C[1] + r * math.sin(a))
        if r1 - r0 > 7.0:
            if i % 2 == 0:
                S.put(key, 'lampu_atap', SP.lampu_atap, *at(r0 + 2.3), H, a); S.put(key, 'lampu_atap', SP.lampu_atap, *at(r1 - 2.0), H, a)
            if i % 5 == 2:
                S.put(key, 'ahu_1', lambda: SP.ahu(1), *at(r1 - 4.6), H, a + 0.5 * math.pi); HALANGAN.append((*at(r1 - 4.6), 2.7, H, key.t, 999.0))
            if r1 - r0 > 16.0 and i % 4 == 0:
                S.put(key, 'sky_kotak', SP.sky_kotak, *at((r0 + r1) / 2 + 1.0), H, a); HALANGAN.append((*at((r0 + r1) / 2 + 1.0), 2.2, H, key.t, 999.0))


def _portico(S, P):
    """One-row Ottoman portico (greybox._portico): bays per OSM ring segment, columns on the front line, a dome per bay."""
    Z = GB.PZ; LO = GB.LO; rf = lambda v: v['off']['fr']
    kunci = lambda th: (lambda k: K(f'serambi_utsmani_baru_{GB.SEGS1[k][0]}', GB.T_PORT + 0.1 * k, 0.6))(_ruas((th - LO) % 360.0 + LO))
    brk = sorted({GB._ang(x, y) for x, y in P.inner}); brk.append(brk[0] + 360.0)
    for a, b in zip(brk, brk[1:]):
        aa, bb = (a, b) if b <= LO + 360.0 else (a - 360.0, b - 360.0)
        if aa < LO:
            pts = GB._along(P, LO + 360.0 + (aa - LO), LO + 360.0, rf, GB.BAY, ends=True)[:-1] + GB._along(P, LO, bb, rf, GB.BAY, ends=True)
        else:
            pts = GB._along(P, aa, bb, rf, GB.BAY, ends=True)
        for (x, y, ang, th), q in zip(pts, pts[1:]):
            key = kunci(th); L = math.dist((x, y), q[:2])
            S.put(key, 'tiang_serambi', SP.tiang_serambi, x, y, 0.0, math.radians(ang))
            bx, by = GB._pt(th, P.val(th)['off']['pb']); S.put(key, 'pilar_serambi', SP.pilar_serambi, bx, by, 0.0, math.radians(ang))
            if L < 1.3:
                continue
            rz = math.atan2(q[1] - y, q[0] - x)
            S.put(key, 'lengkung_serambi', lambda: SP.lengkung_serambi(GB.BAY), (x + q[0]) / 2, (y + q[1]) / 2, 0.0, rz, (L / GB.BAY, 1.0, 1.0))
            t1 = q[3] + (360.0 if q[3] < th - 180.0 else 0.0); tm = ((th + t1) / 2 - LO) % 360.0 + LO
            dx, dy = GB._pt(tm, P.val(tm)['off']['dome']); S.put(key, 'kubah_serambi', lambda: SP.kubah_serambi(), dx, dy, 0.0, S.rnd.uniform(0, 6.28))
    for k, (nama, a, b) in enumerate(GB.SEGS1):
        ths = P.sub(a, b); V = [P.val(t) for t in ths]; mb = S.mesh(K(f'serambi_utsmani_baru_{nama}', GB.T_PORT + 0.1 * k, 0.6))
        mb.polar(ths, [v['m'] + 0.1 for v in V], [v['off']['pd'] for v in V], Z['band'], Z['roof'], 'arcades_atap', 'arcades_batu', 'arcades_batu')
        mb.polar(ths, [v['off']['b0'] for v in V], [v['off']['b1'] for v in V], Z['spring'], Z['band'], 'arcades_batu', 'arcades_batu', 'arcades_batu')


# ================================================================================================= north building

def _persegi(xy):
    """(cx, cy, lx, ly, angle) from an OSM rectangular outline (long side = lx)."""
    p = _rapi(GB._clean(xy), 0.3); cx = sum(q[0] for q in p) / len(p); cy = sum(q[1] for q in p) / len(p)
    i = max(range(len(p)), key=lambda i: math.dist(p[i], p[(i + 1) % len(p)])); a, b = p[i], p[(i + 1) % len(p)]
    ang = math.atan2(b[1] - a[1], b[0] - a[0]); c, s = math.cos(ang), math.sin(ang)
    U = [(q[0] - cx) * c + (q[1] - cy) * s for q in p]; V = [-(q[0] - cx) * s + (q[1] - cy) * c for q in p]
    return cx, cy, max(U) - min(U), max(V) - min(V), ang


def _zm(zb):
    """Height of the main cornice of the north building: between the second and third window bands."""
    return (zb[1][1] + zb[2][0]) / 2


def _utara(S):
    rings = osm.multipolygon_outers('1472531'); r2, r3 = GB._clean(rings[1]), GB._clean(rings[2]); t0 = plan.NORTH_EXP['t0']; T3 = GB.T3_LAST
    H2, H3 = GB.H_N2, GB.H_N3; at = 'saudi_atap_utara'
    daftar = [(r2, H2, [75, 95, 110, 125, 140, 155, 178], t0 + 0.6, 'utara', [(3.5, 7.5), (11.0, 15.0), (18.5, 22.5), (26.0, 30.0)]),
              (r3, H3, [72, 95, 110, 125, 140, 172], t0 + 1.0, 'utara_luar', [(4.0, 8.0), (12.0, 16.0), (20.0, 24.0)])]
    kunci = {}
    for ring, H, cuts, ts, tag, zb in daftar:
        ks = []
        for k, (a0, a1) in enumerate(zip(cuts, cuts[1:])):
            planes = GB._wedge((0.0, 0.0), a0, a1); bm = _potong(ring, 0.0, H, planes)
            if bm is None:
                continue
            t = max(ts + 0.3 * k, GB._t_clear(GB._samples(ring, planes, 20.0), ts, T3)); key = K(f'gedung_{tag}_{k}', min(t, T3), 1.0)
            S.mesh(key).add_bm(bm, JD, at, BT); bm.free(); ks.append((a0, a1, key))
        kunci[tag] = ks
        def di(x, y, ks=ks):
            a = math.degrees(math.atan2(y, x)) % 360.0
            return next((k for a0, a1, k in ks if a0 <= a < a1), None)
        L0 = 9.0
        _sisi(S, di, ring, 0.9, L0, (f'muka_{tag}', lambda: SP.muka_utara(L0, H, zb)), (f'polos_{tag}', lambda: SP.polos_utara(H, zm=(_zm(zb),))), minL=5.5, tol=0.7,
              lampu=(4, 3.0, H), tiang=(H, 1.0, 0.45))
    di2 = lambda x, y: next((k for a0, a1, k in kunci['utara'] if a0 <= math.degrees(math.atan2(y, x)) % 360.0 < a1), None)
    di3 = lambda x, y: next((k for a0, a1, k in kunci['utara_luar'] if a0 <= math.degrees(math.atan2(y, x)) % 360.0 < a1), None)
    # north building roofs, glass pavilion, glass domes
    roof = GB._clean(osm.way_xy(GB.N_ROOF)); kr = K('gedung_utara_atap', T3, 0.8, bz=H2); ZR = 42.0; mb = S.mesh(kr)
    mb.prism(roof, H2, ZR, JD, at)
    _sisi(S, lambda x, y: kr, roof, 0.35, 5.6, ('pita_utara', lambda: SP.pita_jendela(5.6, ZR - H2, n=2, sill=1.2)), ('polos_pita_utara', lambda: SP.polos_pita(ZR - H2)), z=H2,
          minL=3.0, tol=0.5, lampu=(5, 2.6, ZR))
    pak = []
    for wid in GB.N_PAVILIONS:
        cx, cy, lx, ly, a = _persegi(osm.way_xy(wid)); pak.append(GB._clean(osm.way_xy(wid))); qx, qy = round(lx / 2) * 2.0, round(ly / 2) * 2.0
        S.put(kr, f'paviliun_{qx:.0f}_{qy:.0f}', lambda: SP.pavilion(qx, qy), cx, cy, ZR, a, (lx / qx, ly / qy, 1.0))
    for wid, z0, zb, zt in [(w, ZR, 45.0, 48.0) for w in GB.N_PYRAMIDS] + [(w, z0, z1 - 4.0, z1) for w, z0, z1 in GB.N_CENTRE]:
        xy = GB._clean(osm.way_xy(wid)); pak.append(xy); cx = sum(p[0] for p in xy) / len(xy); cy = sum(p[1] for p in xy) / len(xy)
        mb.prism(xy, z0, zb, JD, BT)
        _sisi(S, lambda x, y: kr, xy, 0.35, 5.0, (f'pita_lentera_{zb - z0:.1f}', lambda: SP.pita_jendela(5.0, zb - z0, n=2, sill=0.6, par=0.0)), (f'polos_lentera_{zb - z0:.1f}', lambda: SP.polos_pita(zb - z0, par=0.0)),
              z=z0, minL=3.0, tol=0.3)
        S.put(kr, f'kubah_kaca_{wid}', lambda: SP.kubah_kaca([(p[0] - cx, p[1] - cy) for p in xy], zb - H2, zt - H2), cx, cy, H2)
    # King Abdullah Gate, 137.5 m minarets
    _gerbang(S, K('gerbang_raja_abdullah', T3 - 0.2, 1.0), GB.GATE_ABDULLAH, GB.GATE_ARGS[4][1], 52.0)
    for k, pos in enumerate(GB.MIN137):
        _menara(S, 'menara137_utara', pos, 137.5, 1.35, T3 - 0.1 + 0.12 * k, 1.0)
    # bridges
    for wid in GB.BRIDGES:
        tg = osm.core()['ways'][wid][1]; z0, z1 = osm.num(tg.get('min_height'), 9.5), osm.num(tg.get('height'), 21.0)
        xy = GB._clean(osm.way_xy(wid)); kb = K('jembatan_utara', T3 + 0.4, 0.6, bz=9.5)
        S.mesh(kb).prism(xy, z0, z1, JD, at)
        def panjang(x, y, xy=xy):                               # long sides only; their ends abut the buildings
            return None if any(_jarak(x, y, r) < 2.0 for r in (r2, r3, GB._clean(rings[0]))) and _jarak(x, y, r2) + _jarak(x, y, r3) < 6.0 else kb
        _sisi(S, panjang, xy, 0.35, 6.4, (f'pita_jembatan_{z1 - z0:.1f}', lambda: SP.pita_jendela(6.4, z1 - z0, n=1, sill=2.2)), None, z=z0, minL=4.0, tol=0.3, lampu=(4, 2.2, z1))
    # roof objects: a fan around the Ka'bah, aligned with the joints of the roof material (15 m arcs at R 480, radial 12 m)
    larang = GB.gate_polys() + pak; mins = GB.minaret_points()
    def bebas(x, y, m=1.6):
        return not any(GB._inside(x, y, p) or _jarak(x, y, p) < m for p in larang) and not any(math.dist((x, y), q) < 9.0 for q in mins)
    d42 = lambda x, y: kr if _dalam(x, y, roof, 2.6) and bebas(x, y) else None
    d35 = lambda x, y: di2(x, y) if _dalam(x, y, r2, 3.0) and not GB._inside(x, y, roof) and _jarak(x, y, roof) > 1.6 and bebas(x, y) else None
    d30 = lambda x, y: di3(x, y) if _dalam(x, y, r3, 3.4) else None
    da = 15.0 / 480.0; dr = 12.0
    for ia in range(int(math.radians(70) / da), int(math.radians(176) / da) + 1):
        for ir in range(int(150 / dr), int(700 / dr)):
            a, r = (ia + 0.5) * da, (ir + 0.5) * dr; x, y = r * math.cos(a), r * math.sin(a); rz = a + 0.5 * math.pi; q = S.rnd.random()
            if GB._inside(x, y, r3):
                if ia % 6 == 0:                                 # low radial walls divide the large roof into terraces
                    aa = ia * da; _benda(S, d30, 'dinding_12', lambda: SP.dinding_rendah(12.0), r * math.cos(aa), r * math.sin(aa), aa, 12.0, 0.7, H3, False)
                if ir % 4 == 0:
                    lw = r * da; rr = ir * dr
                    _benda(S, d30, 'dinding_18', lambda: SP.dinding_rendah(18.0), rr * math.cos(a), rr * math.sin(a), rz, min(lw, 18.0), 0.7, H3, False)
                if ir % 4 == 2 and ia % 2 == 0 and q < 0.8:
                    _benda(S, d30, 'sky_raksasa', lambda: SP.sky_panjang(20.0, 6.5, 2.4, 10), x, y, rz, 20.8, 7.2, H3)
                elif ir % 4 == 1 and ia % 3 == 1 and q < 0.62:
                    _benda(S, d30, 'ahu_2', lambda: SP.ahu(2), x, y, rz, 14.4, 8.8, H3)
                elif ir % 4 == 3 and ia % 6 == 2:
                    _benda(S, d30, 'tangga_besar', lambda: SP.rumah_tangga(8.4, 5.6, 4.2), x, y, rz, 9.0, 6.2, H3)
                elif ir % 4 in (1, 3) and q < 0.30:
                    _benda(S, d30, 'ahu_0', lambda: SP.ahu(0), x, y, rz, 6.6, 2.8, H3)
            elif GB._inside(x, y, roof):
                if ir % 2 == 0 and ia % 2 == 0:
                    _benda(S, d42, 'sky_besar', lambda: SP.sky_panjang(13.0, 4.2, 1.7, 8), x, y, rz, 13.8, 5.0, ZR)
                elif ir % 3 == 1 and q < 0.45:
                    if not _benda(S, d42, 'ahu_2', lambda: SP.ahu(2), x, y, rz, 14.4, 8.8, ZR):
                        _benda(S, d42, 'ahu_0', lambda: SP.ahu(0), x, y, rz, 6.6, 2.8, ZR)
                elif q < 0.65:
                    _benda(S, d42, 'ahu_0', lambda: SP.ahu(0), x, y, rz, 6.6, 2.8, ZR)
                elif q > 0.9:
                    _benda(S, d42, 'tangga', SP.rumah_tangga, x, y, rz, 5.2, 4.0, ZR)
            elif GB._inside(x, y, r2):
                if ir % 2 == 0 and ia % 2 == 0:
                    _benda(S, d35, 'sky_fahd', lambda: SP.sky_panjang(6.4, 6.4, 2.0, 5), x, y, rz, 7.0, 7.0, H2)
                elif q < 0.35:
                    _benda(S, d35, 'ahu_0', lambda: SP.ahu(0), x, y, rz, 6.6, 2.8, H2)
                elif q > 0.92:
                    _benda(S, d35, 'tangga', SP.rumah_tangga, x, y, rz, 5.2, 4.0, H2)


# ================================================================================================= plazas

def _tz(x, y, r=4.0):
    """Highest terrain height around a point: so the terrain does not poke through the plaza floor."""
    return max(0.0, max(terrain.height(x + a, y + b) for a, b in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r))))


def _plaza(S, rid, nama, t_lo, t_hi, bahan, sumbu_v, g=6.5, z=0.25):
    """Plaza floor laid tile by tile (6.5 m) from the mosque outwards, never ahead of the demolition of the houses at that
    place; tiles are grouped per 2 frames. Follows the terrain; kerb at the edge; floodlight poles at GB._mast_points; lamp posts on
    the lane axes."""
    ring = GB._clean(osm.multipolygon_outers(rid)[0]); bangunan = [GB._clean(r) for r in osm.multipolygon_outers('1472531')]
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]; x0, y0 = min(xs), min(ys)
    ds = [math.hypot(*p) for p in ring]; d0, d1 = min(ds), max(ds); acak = random.Random(SEED + 9); geser = {}
    def at(x, y):
        """Time key at point (x, y): distance from the Ka'bah + a little randomness per tile, rounded to 2 frames."""
        q = (int((x - x0) // g), int((y - y0) // g)); r = geser.setdefault(q, acak.uniform(-0.05, 0.05))
        t = t_lo + (t_hi - t_lo) * min(max((math.hypot(x, y) - d0) / max(d1 - d0, 1.0) + r, 0.0), 1.0)
        n = round(max(t, GB._t_clear([(x, y)], t_lo, t_hi)) * 12); return K(f'{nama}_{n}', n / 12.0, mi='pop')
    bm = _potong(ring, 0.0, 0.0)
    for co, no, a, b in (((1, 0), (1, 0, 0), x0, max(xs)), ((0, 1), (0, 1, 0), y0, max(ys))):
        for k in range(1, int((b - a) / g) + 1):
            c = (co[0] * (a + g * k), co[1] * (a + g * k), 0.0)
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=c, plane_no=no)
    kelompok = {}
    for f in bm.faces:
        c = f.calc_center_median(); kelompok.setdefault(at(c.x, c.y), []).append([(v.co.x, v.co.y) for v in f.verts])
    bm.free(); tinggi = {}
    for key, muka in kelompok.items():
        b2 = bmesh.new(); vs = {}
        for m in muka:
            pts = []
            for q in m:
                r = (round(q[0], 3), round(q[1], 3))
                if r not in tinggi:
                    tinggi[r] = _tz(*q) + z
                if r not in vs:
                    vs[r] = b2.verts.new((q[0], q[1], tinggi[r]))
                if vs[r] not in pts:
                    pts.append(vs[r])
            if len(pts) > 2:
                try:
                    b2.faces.new(pts)
                except ValueError:
                    pass
        S.mesh(key).add_bm(b2, bahan, bahan); b2.free()
    # stone kerb on edges that do not touch a building
    m = len(ring)
    for i in range(m):
        a, b = ring[i], ring[(i + 1) % m]; L = math.dist(a, b); q = max(1, round(L / 5.0)); dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for k in range(q):
            s0, s1 = L * k / q, L * (k + 1) / q; p0, p1 = (a[0] + dx * s0, a[1] + dy * s0), (a[0] + dx * s1, a[1] + dy * s1); xm, ym = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
            if any(GB._inside(xm + dy * 1.5, ym - dx * 1.5, r) for r in bangunan):
                continue
            mb = S.mesh(at(xm, ym)); za, zb = _tz(*p0) + z, _tz(*p1) + z; o, w = 0.28, 0.28
            c = [(p0[0] + dy * o, p0[1] - dx * o), (p1[0] + dy * o, p1[1] - dx * o), (p1[0] - dy * w, p1[1] + dx * w), (p0[0] - dy * w, p0[1] + dx * w)]
            zt = (za + 0.42, zb + 0.42, zb + 0.42, za + 0.42); lo = [mb.v((x, y, min(za, zb) - 5.0)) for x, y in c]; hi = [mb.v((x, y, zz)) for (x, y), zz in zip(c, zt)]
            mb.f(hi, MR)
            for e in range(4):
                mb.f([lo[e], lo[(e + 1) % 4], hi[(e + 1) % 4], hi[e]], BT)
    for x, y in GB._mast_points(rid):
        k = at(x, y); S.put(K(k.nama + '_tiang', k.t + 0.2, 0.6), 'tiang_sorot', SP.tiang_sorot, x, y, _tz(x, y, 1.0) + z)
    rnd = random.Random(SEED + 5)
    us = [plan.to_local(*p) for p in ring]; ua, ub = min(p[0] for p in us), max(p[0] for p in us); va, vb = min(p[1] for p in us), max(p[1] for p in us)
    lo, hi, la, lb = (va, vb, ua, ub) if sumbu_v else (ua, ub, va, vb)       # lanes: q = 4.5 + 9 k
    for i in range(math.ceil((lo - 4.5) / 9.0), math.floor((hi - 4.5) / 9.0) + 1):
        if i % 3:
            continue
        for j in range(math.ceil(la / 27.0), math.floor(lb / 27.0) + 1):
            q, p = 4.5 + 9.0 * i, 27.0 * (j + (0.5 if i % 2 else 0.0)); x, y = plan.to_world(p, q) if sumbu_v else plan.to_world(q, p)
            if _dalam(x, y, ring, 2.5) and not any(GB._inside(x, y, r) or _jarak(x, y, r) < 3.0 for r in bangunan) and terrain.height(x, y) < 12.0:
                k = at(x, y); S.put(K(k.nama + '_tiang', k.t + 0.2, 0.6), 'lampu_plaza', SP.lampu_plaza, x, y, _tz(x, y, 1.0) + z, math.radians(plan.ROT) + (math.pi / 2 if sumbu_v else 0.0))


def _celah(S):
    """Stone courtyard between the first gallery, the Mas'a and the north building (a notch about 30 m wide that in the grey-box is bare
    terrain). Its north edge is a straight line from the north building corner to the Mas'a wing corner."""
    r1, r2 = [GB._clean(r) for r in osm.multipolygon_outers('1472531')[:2]]; annex = GB._annex()
    pa = max((p for p in r2 if p[0] > -90.0), key=lambda p: p[0] * 0.5 + p[1]); pb = max(annex, key=lambda p: p[1] - 0.2 * abs(p[0] - GB.X_MASA3))
    bm = _potong([(-150.0, 120.0), (GB.X_MASA3, 120.0), (GB.X_MASA3, pb[1] - 1.0), (pb[0], pb[1] - 1.0), (pa[0], pa[1] - 1.0), (-150.0, 200.0)], 0.0, 0.0)
    key = K('plaza_celah', GB.T3_LAST + 0.6, mi='pop')
    for k in range(-40, 90):
        for co, no in (((4.0 * k, 0, 0), (1, 0, 0)), ((0, 4.0 * k, 0), (0, 1, 0))):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no)
    isi = lambda v: GB._inside(v.co.x, v.co.y, r1) or GB._inside(v.co.x, v.co.y, r2) or GB._inside(v.co.x, v.co.y, annex)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(isi(v) for v in f.verts)], context='FACES')
    for v in bm.verts:
        v.co.z = _tz(v.co.x, v.co.y) + 0.2
    S.mesh(key).add_bm(bm, 'saudi_plaza_utara', 'saudi_plaza_utara'); bm.free()


# ================================================================================================= night lights

F_MATAF, F_MAST, F_ATAP = 0.9, 3.4, 0.8          # multipliers on the grey-box light strengths: plazas and the north forecourt are brightest


def _lampu(coll):
    """Night lights with the positions and time keys of greybox._lights (GB._light: energy 0 -> full at GB.NIGHT)."""
    GB._light(coll, 'lampu_mataf', 'AREA', (C[0], C[1], 70.0), GB.E_MATAF * F_MATAF, (1.0, 0.95, 0.88), shape='RECTANGLE', size=140.0, size_y=175.0, spread=math.radians(50.0))
    n = 0
    for rid in ('9331006', '9331009'):
        for x, y in GB._mast_points(rid):
            GB._light(coll, f'lampu_plaza_{n}', 'SPOT', (x, y, GB.H_MAST), GB.E_MAST * F_MAST, (1.0, 0.82, 0.62), spot_size=math.radians(150.0), spot_blend=0.8, shadow_soft_size=3.0)
            n += 1
    r1, r2, r3 = [GB._clean(r) for r in osm.multipolygon_outers('1472531')]; OU = GB.OUT; ring = GB.mataf_ring()
    def halaman(x, y):
        u, v = plan.to_local(x, y)
        return (OU['u0'] - 10 < u < OU['u1'] + 10 and OU['v0'] - 10 < v < OU['v1'] + 10) or GB._inside(x, y, ring)
    lamps = [(x, y, H1 + PAR, 1.0) for x, y in GB._samples(r1, (), 55.0) if not halaman(x, y)]
    lamps += [(x, y, 42.0, 1.0) for x, y in GB._samples(r2, (), 55.0)] + [(x, y, GB.H_N3, 0.6) for x, y in GB._samples(r3, (), 70.0)]
    for k, (x, y, z, f) in enumerate(lamps):
        GB._light(coll, f'lampu_atap_{k}', 'POINT', (x, y, z + GB.H_ROOFLAMP), GB.E_ROOFLAMP * f * F_ATAP, (1.0, 0.70, 0.42), shadow_soft_size=2.0)
    return n + 1 + len(lamps)


def build(scene):
    HALANGAN.clear()
    coll = geo.coll(NAME); P = GB.polar(); S = Site(); t0 = plan.NORTH_EXP['t0']
    _masa1(S); _saudi1(S, P); _fahd(S, P); _masa3(S); _portico(S, P); _riwaq(S, P); _utara(S)
    _plaza(S, '9331006', 'plaza_barat', plan.FAHD['t0'] + 1.0, plan.FAHD['t0'] + 4.8, 'saudi_plaza_barat', True)
    _plaza(S, '9331009', 'plaza_utara', t0 + 1.0, GB.T3_LAST + 1.0, 'saudi_plaza_utara', False)
    _celah(S)
    S.emit(coll); nl = _lampu(coll)
    GB._report_citytime()
    ninst = sum(len(p) for p in S.pts.values()); tp = sum(S.pr.tri.values()); tb = sum(b.tris() for b in S.bag.values()); names = {i: n for n, i in S.pr.id.items()}
    tv = sum(S.pr.tri[names[p[5]]] for q in S.pts.values() for p in q)
    print(f'[saudi] unique triangles {tp + tb} (prototypes {tp} in {len(S.pr.id)}, plan {tb}); instances {ninst} (= {tv / 1e6:.1f} million triangles shown); '
          f'{len(HALANGAN)} roof objects, {nl} lamps', flush=True)
    for n in sorted(S.pr.tri, key=S.pr.tri.get, reverse=True)[:8]:
        print(f'[saudi]   {n}: {S.pr.tri[n]} triangles', flush=True)

