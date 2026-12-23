"""Geometry helpers of the abraj detail module (stage 5): mesh container (Bag), facade instance prototypes, growth engine
(Geometry Nodes), and local 'abraj_*' materials.

Facade prototypes: origin at the base, x axis along the wall (middle = 0), +y = outwards, outermost wall face at y = 0,
glass at negative y. The floor unit inside a prototype is always LT = 3.6 m; the actual height is set by the point's Z scale, so
floor number in the glass material = floor(local z / LT).

Precision (lib/camera): 3.9 pixels/m at 4K at 65 s, 2.7 at 67, 1.4 at 77-80. Piers, glass recesses and floor
beams (>= 0.4 m) are geometry; stone panels, curtains and lit rooms are done in the materials.

Growth engine: the building grows from bottom to top WITHOUT stretching. Height z is mapped to
    z' = integral 0..z of clamp((f - x) / w, 0, 1) dx
that is, below f - w the building is already complete, in the band w new floors are unfolding, above f nothing exists yet. f is keyed per
frame so that the top is exactly the grey-box version's height (era.span 'grow' Z scale) at every frame.
"""
import math
import numpy as np
import bpy
from lib import era
from detail import materials as DM

TAU = 2 * math.pi
LT = 3.6
lin = DM.lin


# ================================================================================================= materials

HANGAT = (1.0, 0.60, 0.27)          # room lamp
DINGIN = (0.80, 0.90, 1.0)
AMBAR = (1.0, 0.43, 0.065)           # light trim on the tower crowns (dusk photo)
SEJUK = (0.66, 1.0, 0.76)           # clock face: slightly greenish white


def malam(t, peak=1.0):
    """Value node 0 (72 s) -> peak (78 s), same keys as greybox.city."""
    from greybox.city import _night_socket
    return t._once(('malam', peak), lambda: _night_socket(t.nt, peak))


def _attr(t, name, instancer=False):
    k = ('at', name, instancer)
    return t._once(k, lambda: t.node('ShaderNodeAttribute', attribute_type='INSTANCER' if instancer else 'GEOMETRY',
                                     attribute_name=name).outputs['Fac'])


def _batu(t, cols, rough=0.8, panel=(2.4, 1.2), kotor=1.0, metal=0.0, sorot_c=(1.0, 0.72, 0.42)):
    """Panelled building skin: colour per panel (fades out far away), large blotches, rain streaks, and floodlight
    (point attribute 'sorot' (floodlight), 0-1) that comes on at night."""
    P = t.Pw(); uv = t.wall_uv(P, t.Nw()); u, v, _ = t.sep(uv)
    col = t.m('FLOOR', t.m('DIVIDE', u, panel[0])); row = t.m('FLOOR', t.m('DIVIDE', v, panel[1]))
    wn = t.white(t.comb(col, row, 3.7)); r1, r2, _ = t.sep(wn.outputs['Color'])
    dekat = t.near(2300.0, 900.0)
    a = t.noise(P, 0.021, detail=3, rough=0.6).outputs[0]
    s = t.noise(t.comb(t.mul(u, 0.42), t.mul(v, 0.022), 0.0), 1.0, detail=3, rough=0.6, dims='2D').outputs[0]
    c = t.mix(t.ss(a, 0.35, 0.65), lin(cols[0]), lin(cols[1]))
    c = t.cmul(c, t.m('MULTIPLY_ADD', t.mul(t.m('SUBTRACT', r1, 0.5), dekat), 0.22, 1.0))
    c = t.mix(t.mul(t.ss(s, 0.48, 0.74), 0.55 * kotor), c, t.cmul(c, lin((0.80, 0.76, 0.72))))
    so = t.mul(_attr(t, 'sorot'), malam(t))
    e = t.cmul(c, sorot_c)
    t.out(c, t.mad(r2, 0.12, rough - 0.06), None, metal=metal, spec=0.4, emit=e, emit_s=so)


def _kaca(t, dasar=(0.115, 0.185, 0.170), gain=0.095, sewa=1.0, tirai=0.34):
    """Facade glass per (instance, floor) room: curtains by day, lamps lighting up one by one at 72-78 s.
    Instance attributes: col_var (room seed), huni (chance of being lit, 0-1)."""
    x, y, z = t.sep(t.P())
    lantai = t.m('FLOOR', t.mad(z, 1.0 / LT, 1e-3))
    v = _attr(t, 'col_var', True); hu = _attr(t, 'huni', True)
    w1 = t.white(t.comb(t.mul(v, 997.0), lantai, 3.1)); r1, r2, r3 = t.sep(w1.outputs['Color'])
    w2 = t.white(t.comb(t.mul(v, 613.0), lantai, 17.3)); q1, q2, q3 = t.sep(w2.outputs['Color'])
    # each floor has its own density (corridors, service floors): the same for the whole tower
    zw = t.sep(t.Pw())[2]
    fl = t.white(t.comb(t.m('FLOOR', t.m('DIVIDE', zw, LT)), 5.0, 1.0)).outputs[0]
    p = t.mul(t.mul(hu, sewa), t.mad(t.m('POWER', fl, 1.6), 1.7, 0.18))
    on = t.m('LESS_THAN', r1, p)
    n = malam(t); d = t.mul(q1, 0.72)
    nyala = t.mul(on, t.mr(t.m('SUBTRACT', n, d), 0.0, 0.16, smooth=True))
    # brightness of each room: mostly dim (desk lamp, curtains closed), a few bright
    terang = t.mad(t.m('POWER', r3, 5.0), 1.35, 0.17)
    zf = t.m('SUBTRACT', t.mad(z, 1.0 / LT, 0.0), lantai)
    isi = t.mr(zf, 0.30, 0.95, 0.75, 1.25)
    ec = t.mix(r2, HANGAT, (1.0, 0.76, 0.48)); ec = t.mix(t.m('GREATER_THAN', q2, 0.90), ec, DINGIN)
    redup = t.mul(n, 0.012)                                                # reflection of the dark interior
    es = t.add(t.mul(t.mul(t.mul(nyala, terang), isi), gain), t.mul(redup, t.mad(q3, 1.0, 0.2)))
    tr = t.mul(t.m('LESS_THAN', q3, tirai), t.mad(q2, 0.5, 0.35))
    c = t.mix(tr, t.cmul(lin(dasar), t.mad(r2, 0.7, 0.62)), lin((0.60, 0.56, 0.48)))
    t.out(c, t.mixf(tr, 0.13, 0.45), None, spec=0.6, emit=ec, emit_s=es)


def _lobi(t):
    """Large glass of the podium arcade and shops: evenly warm, some lit."""
    x, y, z = t.sep(t.P())
    v = _attr(t, 'col_var', True); hu = _attr(t, 'huni', True)
    r1, r2, r3 = t.sep(t.white(t.comb(t.mul(v, 991.0), t.m('FLOOR', t.m('DIVIDE', z, LT)), 1.0)).outputs['Color'])
    nl = t.mr(t.m('SUBTRACT', malam(t), t.mul(r1, 0.6)), 0.0, 0.25, smooth=True)
    s = t.mul(t.mul(nl, hu), t.mad(r2, 0.12, 0.05))
    c = t.cmul((0.030, 0.045, 0.045), t.mad(r3, 0.6, 0.7))
    t.out(c, 0.12, None, spec=0.6, emit=t.mix(r3, (1.0, 0.56, 0.22), (1.0, 0.74, 0.45)), emit_s=s)


def _lampu(col, peak, base=(0.55, 0.50, 0.42)):
    def b(t):
        n = t.noise(t.Pw(), 0.11, detail=1).outputs[0]
        t.out(lin(base), 0.6, None, emit=col, emit_s=t.mul(malam(t), t.mad(n, 0.7 * peak, 0.65 * peak)))
    return b


def _emas(t):
    n = t.noise(t.Pw(), 0.35, detail=3, rough=0.6).outputs[0]
    c = t.cmul(lin((0.80, 0.60, 0.27)), t.mad(n, 0.5, 0.72))
    t.out(c, t.mad(n, 0.2, 0.30), None, metal=0.85, spec=0.5)


def _sabit(t):
    n = t.noise(t.Pw(), 0.5, detail=2).outputs[0]
    c = t.cmul(lin((0.86, 0.66, 0.28)), t.mad(n, 0.3, 0.85))
    t.out(c, 0.30, None, metal=0.8, spec=0.5, emit=(1.0, 0.68, 0.24), emit_s=malam(t, 0.030))


def _jam(t):
    """Clock face: milky white glass; at night slightly greenish white, brighter in the middle, dimming at the edge, fine radial joints."""
    r = _attr(t, 'rjam')
    n = t.noise(t.Pw(), 0.16, detail=2).outputs[0]
    e = t.mul(malam(t), t.mul(t.mr(r, 0.0, 1.0, 0.082, 0.056), t.mad(n, 0.24, 0.88)))
    t.out(lin((0.88, 0.89, 0.85)), 0.35, None, spec=0.5, emit=SEJUK, emit_s=e)


def _polos(col, rough, metal=0.0, spec=0.4, amt=0.25, scale=0.12, emit=None, peak=0.0):
    def b(t):
        n = t.noise(t.Pw(), scale, detail=3, rough=0.6).outputs[0]
        c = t.cmul(lin(col), t.mad(n, 2 * amt, 1.0 - amt))
        t.out(c, rough, None, metal=metal, spec=spec, emit=emit, emit_s=malam(t, peak) if emit is not None else 0.0)
    return b


def _atap(t):
    """Flat roof: dusty grey concrete, waterproofing patches, stains."""
    x, y, _ = t.sep(t.Pw())
    a = t.noise(t.Pw(), 0.05, detail=4, rough=0.65).outputs[0]
    q = t.white(t.comb(t.m('FLOOR', t.mul(x, 0.085)), t.m('FLOOR', t.mul(y, 0.11)), 2.0)).outputs[0]
    c = t.mix(t.ss(a, 0.35, 0.68), lin((0.55, 0.52, 0.47)), lin((0.42, 0.405, 0.38)))
    t.out(t.cmul(c, t.mad(q, 0.24, 0.88)), 0.9, None, spec=0.3)


def _tenda(t):
    """Taut white membrane on the tower roofs."""
    z = t.sep(t.P())[2]
    n = t.noise(t.Pw(), 0.14, detail=3).outputs[0]
    c = t.cmul(lin((0.86, 0.835, 0.775)), t.mul(t.mad(n, 0.24, 0.86), t.mr(z, 0.0, 3.0, 0.86, 1.0)))
    t.out(c, 0.62, None, spec=0.35)


BATU = ((0.780, 0.635, 0.520), (0.740, 0.595, 0.480))
BATU_T = ((0.700, 0.555, 0.445), (0.660, 0.515, 0.410))
PERUNGGU = ((0.500, 0.325, 0.235), (0.450, 0.285, 0.205))
LOCAL = {
    'abraj_batu': lambda t: _batu(t, BATU),
    'abraj_batu_tua': lambda t: _batu(t, BATU_T, 0.82),
    'abraj_balok': lambda t: _batu(t, ((0.560, 0.535, 0.450), (0.525, 0.505, 0.430)), 0.7, kotor=0.5),
    'abraj_perunggu': lambda t: _batu(t, PERUNGGU, 0.48, panel=(2.0, 2.0), kotor=0.6, metal=0.25),
    'abraj_perunggu_tua': lambda t: _batu(t, ((0.300, 0.200, 0.150), (0.260, 0.172, 0.130)), 0.55, kotor=0.6, metal=0.2),
    'abraj_emas': _emas,
    'abraj_sabit': _sabit,
    'abraj_kaca': _kaca,
    'abraj_kaca_jam': lambda t: _kaca(t, dasar=(0.105, 0.165, 0.150), gain=0.10, sewa=0.85),
    'abraj_lobi': _lobi,
    'abraj_jam': _jam,
    'abraj_jam_tanda': _polos((0.115, 0.150, 0.130), 0.5),
    'abraj_enamel': _polos((0.105, 0.245, 0.190), 0.30, spec=0.6, emit=(0.18, 0.80, 0.44), peak=0.009),
    'abraj_kaca_mahkota': _polos((0.095, 0.215, 0.175), 0.16, spec=0.7, amt=0.3, emit=(0.20, 0.85, 0.52), peak=0.004),
    'abraj_ornamen': _polos((0.80, 0.83, 0.76), 0.45, emit=(0.74, 1.0, 0.83), peak=0.052),
    'abraj_kisi': _polos((0.72, 0.60, 0.33), 0.42, metal=0.55, emit=(0.72, 1.0, 0.66), peak=0.010),
    'abraj_lampu_ambar': _lampu(AMBAR, 0.19, (0.62, 0.52, 0.40)),
    'abraj_lampu_ambar_podium': _lampu(AMBAR, 0.085, (0.62, 0.52, 0.40)),
    'abraj_lampu_putih': _lampu((1.0, 0.90, 0.70), 0.075),
    'abraj_lampu_rusuk': _lampu((1.0, 0.93, 0.74), 0.032, (0.80, 0.62, 0.30)),
    'abraj_atap': _atap,
    'abraj_tenda': _tenda,
    'abraj_gelap': _polos((0.115, 0.105, 0.095), 0.7),
    'abraj_mesin': _polos((0.58, 0.57, 0.55), 0.6, amt=0.35, scale=0.09),
}
_mats = {}


def mat(name):
    """Local 'abraj_*' material (no light sampling: its emission is only seen, not used as a light source)."""
    m = _mats.get(name)
    if m is None or m.name not in bpy.data.materials:
        m = bpy.data.materials.new(name); m.use_nodes = True
        LOCAL[name](DM._T(m))
        m.cycles.emission_sampling = 'NONE'
        m.diffuse_color = (0.6, 0.55, 0.45, 1)
        _mats[name] = m
    return m


# ================================================================================================= mesh container

class Bag:
    """Points and faces with materials, smooth flags, and cap flags (roofs that follow the top while growing)."""

    def __init__(self):
        self.v, self.f, self.m, self.s, self.c = [], [], [], [], []
        self.at = {}                                                       # point attribute name -> {index: value}

    def add(self, V, F, m, smooth=False, tutup=False, at=None):
        b = len(self.v); self.v.extend(V); one = isinstance(m, str)
        for i, fc in enumerate(F):
            self.f.append(tuple(b + k for k in fc)); self.m.append(m if one else m[i]); self.s.append(smooth); self.c.append(tutup)
        for k, vals in (at or {}).items():
            self.at.setdefault(k, {}).update({b + i: x for i, x in enumerate(vals) if x})
        return b

    def quad(self, a, b, c, d, m):
        self.add([a, b, c, d], [(0, 1, 2, 3)], m)

    def box(self, x0, x1, y0, y1, z0, z1, m, bawah=False, at=None):
        V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        F = [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)] + ([(3, 2, 1, 0)] if bawah else [])
        self.add(V, F, m, at=at)

    def loft(self, secs, m, smooth=False, cap=True, tutup=False, at=None):
        """secs = [ring3d]: rings with the same point count (CCW seen from above), bottom to top. m: one or one per segment."""
        n = len(secs[0]); V = [p for s in secs for p in s]; F, M = [], []
        for k in range(len(secs) - 1):
            for i in range(n):
                a, b = k * n + i, k * n + (i + 1) % n
                F.append((a, b, b + n, a + n)); M.append(m if isinstance(m, str) else m[k])
        self.add(V, F, M, smooth, tutup, at)
        if cap:
            b = len(self.v) - n
            self.f.append(tuple(range(b, b + n))); self.m.append(m if isinstance(m, str) else m[-1]); self.s.append(False); self.c.append(tutup)

    def lathe(self, prof, seg, m, cx=0.0, cy=0.0, smooth=True, phase=0.0, cap=True, wob=None):
        """Solid of revolution [(r, z)] or [(r, z, material)] (material of the segment after the point)."""
        secs, M, cur = [], [], m
        for k, p in enumerate(prof):
            r, z = p[0], p[1]; cur = p[2] if len(p) > 2 else cur
            if k < len(prof) - 1: M.append(cur)
            S = []
            for i in range(seg):
                a = phase + TAU * i / seg; q = wob(a, z, r) if wob else r
                S.append((cx + q * math.cos(a), cy + q * math.sin(a), z))
            secs.append(S)
        self.loft(secs, M, smooth, cap)

    def plate(self, outline, y0, y1, m, mside=None):
        """Upright slab: outline [(x, z)] counter-clockwise seen from +y, front face at y1."""
        n = len(outline)
        V = [(x, y1, z) for x, z in outline] + [(x, y0, z) for x, z in outline]
        F = [tuple(range(n))] + [((i + 1) % n, i, n + i, n + (i + 1) % n) for i in range(n)]
        self.add(V, F, [m] + [mside or m] * n)

    def merge(self, o, x=0.0, y=0.0, z=0.0, rz=0.0, sx=1.0):
        c, s = math.cos(rz), math.sin(rz); b = len(self.v)
        self.v.extend((x + c * p[0] * sx - s * p[1], y + s * p[0] * sx + c * p[1], z + p[2]) for p in o.v)
        self.f.extend(tuple(b + i for i in f) for f in o.f); self.m.extend(o.m); self.s.extend(o.s); self.c.extend(o.c)
        for k, d in o.at.items():
            self.at.setdefault(k, {}).update({b + i: q for i, q in d.items()})

    def mesh(self, name, off=(0.0, 0.0, 0.0)):
        me = bpy.data.meshes.new(name)
        me.from_pydata((np.asarray(self.v, float) - np.asarray(off, float)).tolist(), [], self.f)
        names = list(dict.fromkeys(self.m)); idx = {n: i for i, n in enumerate(names)}
        for n in names:
            me.materials.append(mat(n))
        me.polygons.foreach_set('material_index', [idx[n] for n in self.m])
        me.polygons.foreach_set('use_smooth', self.s)
        me.attributes.new('tutup', 'BOOLEAN', 'FACE').data.foreach_set('value', self.c)
        z = [p[2] - off[2] for p in self.v]                                 # bottom edge of each face (growth engine)
        me.attributes.new('dasar', 'FLOAT', 'FACE').data.foreach_set('value', [min(z[i] for i in f) for f in self.f])
        for k, d in self.at.items():
            a = np.zeros(len(self.v), np.float32); a[list(d)] = list(d.values())
            me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', a)
        me.update()
        return me

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


# ================================================================================================= growth engine

class Purwa:
    """Named prototype in the collection 'abraj_purwa' (prototypes; not linked to the scene); index = name order."""

    def __init__(self):
        old = bpy.data.collections.get('abraj_purwa')
        if old:
            bpy.data.collections.remove(old)
        self.coll = bpy.data.collections.new('abraj_purwa'); self.id, self.tri = {}, {}

    def get(self, name, fn):
        i = self.id.get(name)
        if i is None:
            i = self.id[name] = len(self.id); B = fn(); self.tri[name] = B.tris()
            self.coll.objects.link(bpy.data.objects.new(f'abj_{i:03d}_{name}', B.mesh(f'abj_{i:03d}_{name}')))
        return i


class _G:
    """Geometry Nodes wiring helper."""

    def __init__(self, name):
        self.ng = ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
        ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        for n, v in (('Depan', 1e6), ('Lebar', 14.0)):
            ng.interface.new_socket(n, in_out='INPUT', socket_type='NodeSocketFloat').default_value = v
        ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        self.gi, self.go = ng.nodes.new('NodeGroupInput'), ng.nodes.new('NodeGroupOutput')
        self.f, self.w = self.gi.outputs[1], self.gi.outputs[2]

    def n(self, typ, **props):
        x = self.ng.nodes.new(typ)
        for k, v in props.items():
            setattr(x, k, v)
        return x

    def lk(self, a, b):
        if isinstance(a, bpy.types.NodeSocket): self.ng.links.new(a, b)
        else: b.default_value = a

    def m(self, op, a, b=0.0):
        x = self.n('ShaderNodeMath', operation=op); self.lk(a, x.inputs[0]); self.lk(b, x.inputs[1]); return x.outputs[0]

    def attr(self, name, typ):
        a = self.n('GeometryNodeInputNamedAttribute', data_type=typ); a.inputs['Name'].default_value = name
        return a.outputs['Attribute']

    def posz(self):
        s = self.n('ShaderNodeSeparateXYZ'); self.lk(self.n('GeometryNodeInputPosition').outputs[0], s.inputs[0])
        return s.outputs

    def A(self, z):
        """Antiderivative of clamp((f - x) / w, 0, 1) at z."""
        q = self.m('MINIMUM', self.m('MAXIMUM', self.m('SUBTRACT', z, self.m('SUBTRACT', self.f, self.w)), 0.0), self.w)
        return self.m('SUBTRACT', self.m('MINIMUM', z, self.f), self.m('DIVIDE', self.m('MULTIPLY', q, q), self.m('MULTIPLY', self.w, 2.0)))

    def peta(self, z):
        if not hasattr(self, 'a0'): self.a0 = self.A(0.0)
        q = self.m('SUBTRACT', self.A(z), self.a0)
        # the parts not yet grown fold up at the top: offset by 4 per mille so the roof caps do not coincide
        return self.m('ADD', q, self.m('MULTIPLY', self.m('SUBTRACT', z, q), 0.004))


def grup_mesh():
    """Mesh: faces above the growth front are removed except roof caps; other points are mapped to their grown height."""
    G = _G('abraj_tumbuh_mesh'); geo = G.gi.outputs[0]
    P = G.posz()
    cmpn = G.n('FunctionNodeCompare', data_type='FLOAT', operation='GREATER_THAN'); G.lk(G.attr('dasar', 'FLOAT'), cmpn.inputs[0]); G.lk(G.f, cmpn.inputs[1])
    nt = G.n('FunctionNodeBooleanMath', operation='NIMPLY'); G.lk(cmpn.outputs[0], nt.inputs[0]); G.lk(G.attr('tutup', 'BOOLEAN'), nt.inputs[1])
    de = G.n('GeometryNodeDeleteGeometry', domain='FACE', mode='ALL'); G.lk(geo, de.inputs['Geometry']); G.lk(nt.outputs[0], de.inputs['Selection'])
    cx = G.n('ShaderNodeCombineXYZ'); G.lk(P[0], cx.inputs[0]); G.lk(P[1], cx.inputs[1]); G.lk(G.peta(P[2]), cx.inputs[2])
    sp = G.n('GeometryNodeSetPosition'); G.lk(de.outputs[0], sp.inputs['Geometry']); G.lk(cx.outputs[0], sp.inputs['Position'])
    _selesai(G, sp.outputs[0], geo)
    return G.ng


def _selesai(G, tumbuh, utuh):
    c = G.n('FunctionNodeCompare', data_type='FLOAT', operation='GREATER_THAN'); G.lk(G.f, c.inputs[0]); G.lk(9e4, c.inputs[1])
    s = G.n('GeometryNodeSwitch', input_type='GEOMETRY'); G.lk(c.outputs[0], s.inputs[0]); G.lk(tumbuh, s.inputs[1]); G.lk(utuh, s.inputs[2])
    G.lk(s.outputs[0], G.go.inputs[0])


def grup_instans(coll):
    """Points (pid, rz, scl, height, col_var, huni) -> prototype instances, position and Z scale following the growth mapping.
    Points are sorted by height, so points not yet visible are always at the tail and other instance numbers do not shift
    (Cycles with Persistent Data and motion blur)."""
    G = _G('abraj_tumbuh_instans'); geo = G.gi.outputs[0]
    m2p = G.n('GeometryNodeMeshToPoints'); G.lk(geo, m2p.inputs['Mesh'])
    P = G.posz()
    c = G.n('FunctionNodeCompare', data_type='FLOAT', operation='GREATER_THAN'); G.lk(P[2], c.inputs[0]); G.lk(G.m('SUBTRACT', G.f, 0.15), c.inputs[1])
    de = G.n('GeometryNodeDeleteGeometry', domain='POINT'); G.lk(m2p.outputs[0], de.inputs['Geometry']); G.lk(c.outputs[0], de.inputs['Selection'])
    h = G.attr('tinggi', 'FLOAT'); z0 = G.peta(P[2]); z1 = G.peta(G.m('ADD', P[2], h))
    k = G.m('MAXIMUM', G.m('DIVIDE', G.m('SUBTRACT', z1, z0), h), 0.001)
    def sebar(src, pos, faktor):
        iop = G.n('GeometryNodeInstanceOnPoints')
        if pos is not None:
            sp = G.n('GeometryNodeSetPosition'); G.lk(src, sp.inputs['Geometry']); G.lk(pos, sp.inputs['Position']); src = sp.outputs[0]
        G.lk(src, iop.inputs['Points'])
        ci = G.n('GeometryNodeCollectionInfo', transform_space='ORIGINAL'); ci.inputs['Collection'].default_value = coll
        ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
        G.lk(ci.outputs[0], iop.inputs['Instance']); iop.inputs['Pick Instance'].default_value = True
        G.lk(G.attr('pid', 'INT'), iop.inputs['Instance Index'])
        r = G.n('ShaderNodeCombineXYZ'); G.lk(G.attr('rz', 'FLOAT'), r.inputs[2])
        e = G.n('FunctionNodeEulerToRotation'); G.lk(r.outputs[0], e.inputs[0]); G.lk(e.outputs[0], iop.inputs['Rotation'])
        sc = G.attr('scl', 'FLOAT_VECTOR')
        if faktor is not None:
            s = G.n('ShaderNodeSeparateXYZ'); G.lk(sc, s.inputs[0]); q = G.n('ShaderNodeCombineXYZ')
            G.lk(s.outputs[0], q.inputs[0]); G.lk(s.outputs[1], q.inputs[1]); G.lk(G.m('MULTIPLY', s.outputs[2], faktor), q.inputs[2]); sc = q.outputs[0]
        G.lk(sc, iop.inputs['Scale'])
        return iop.outputs[0]
    # scale is computed from the original height: store it before the positions are moved
    st = G.n('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT'); G.lk(de.outputs[0], st.inputs['Geometry'])
    st.inputs['Name'].default_value = 'k_tumbuh'; G.lk(k, st.inputs['Value'])
    cx = G.n('ShaderNodeCombineXYZ'); G.lk(P[0], cx.inputs[0]); G.lk(P[1], cx.inputs[1]); G.lk(z0, cx.inputs[2])
    _selesai(G, sebar(st.outputs[0], cx.outputs[0], G.attr('k_tumbuh', 'FLOAT')), sebar(m2p.outputs[0], None, None))
    return G.ng


def depan(T, H, w):
    """Growth front f such that the top of a building of height H is mapped to T."""
    if T >= H - 1e-3: return 1e5
    if T <= w / 2: return math.sqrt(max(2 * w * T, 0.0))
    f = T + w / 2
    return f if f <= H else H + w - math.sqrt(2 * w * (H - T))


def _inp(mod, name):
    ident = next(i.identifier for i in mod.node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT' and i.name == name)
    return getattr(mod.properties.inputs, ident)


class Tahap:
    """One growth stage: ordinary mesh + instance points with the same growth front. puncak(t) (top) = height above the base."""

    def __init__(self, purwa, nama, x, y, z):
        self.p, self.nama, self.o, self.B, self.pts = purwa, nama, (x, y, z), Bag(), []

    def put(self, name, fn, x, y, z, rz, h, scl=(1.0, 1.0, 1.0), var=0.5, huni=0.0):
        """h = actual height (after Z scale)."""
        self.pts.append((x, y, z, rz, scl, self.p.get(name, fn), h, 0.001 + 0.998 * var, huni))

    def emit(self, coll, grup, t_in, t_out, puncak, w):
        """Create the objects and key their growth front from t_in to t_out (s)."""
        obs = []; o = self.o
        if self.B.v:
            obs.append((bpy.data.objects.new(self.nama, self.B.mesh(self.nama, o)), grup[0]))
        if self.pts:
            P = sorted(self.pts, key=lambda p: p[2]); nm = self.nama + '_fasad'
            me = bpy.data.meshes.new(nm); me.from_pydata([(p[0] - o[0], p[1] - o[1], p[2] - o[2]) for p in P], [], [])
            at = me.attributes
            at.new('pid', 'INT', 'POINT').data.foreach_set('value', [p[5] for p in P])
            for k, i in (('rz', 3), ('tinggi', 6), ('col_var', 7), ('huni', 8)):
                at.new(k, 'FLOAT', 'POINT').data.foreach_set('value', [p[i] for p in P])
            at.new('scl', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', [c for p in P for c in p[4]])
            obs.append((bpy.data.objects.new(nm, me), grup[1]))
        H = max([v[2] - o[2] for v in self.B.v] + [p[2] + p[6] - o[2] for p in self.pts])
        ks = H / puncak(t_out)                                             # roof ornaments 1-3 m above the grey-box massing come along smoothly
        assert 0.95 < ks < 1.05, (self.nama, H, puncak(t_out))
        for ob, ng in obs:
            ob.location = o; coll.objects.link(ob)
            md = ob.modifiers.new('tumbuh', 'NODES'); md.node_group = ng
            _inp(md, 'Lebar').value = w; s = _inp(md, 'Depan')
            f0, f1 = era.frame(t_in), era.frame(t_out)
            for f in range(f0, f1 + 1):
                s.value = depan(min(ks * puncak((f - 1) / era.FPS), H), H, w) if f < f1 else 1e5
                s.keyframe_insert('value', frame=f)
            for fc in era._fcurves(ob.animation_data.action):
                for i, kp in enumerate(fc.keyframe_points):               # the last key jumps to 'complete'
                    kp.interpolation = 'LINEAR' if kp.co[0] < f1 - 1 else 'CONSTANT'
            era.span(ob, t_in=t_in, mode_in='pop')
        return [ob for ob, _ in obs]


# ================================================================================================= polygons

def bersih(ring, eps=0.5):
    """CCW, without duplicate or collinear points."""
    R = [tuple(p) for p in ring]
    if sum(R[i][0] * R[(i + 1) % len(R)][1] - R[(i + 1) % len(R)][0] * R[i][1] for i in range(len(R))) < 0:
        R.reverse()
    ok = True
    while ok and len(R) > 3:
        ok = False
        for i in range(len(R)):
            a, b, c = R[i - 1], R[i], R[(i + 1) % len(R)]
            L1, L2 = math.dist(a, b), math.dist(b, c)
            cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if L1 < eps or abs(cr) < 0.03 * L1 * L2:
                R.pop(i); ok = True; break
    return R


def geser(ring, d):
    """Offset a CCW polygon outwards by d (miter)."""
    n = len(ring); out = []
    for i in range(n):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        l1, l2 = math.dist(a, b), math.dist(b, c)
        n1 = ((b[1] - a[1]) / l1, -(b[0] - a[0]) / l1); n2 = ((c[1] - b[1]) / l2, -(c[0] - b[0]) / l2)
        k = d / max(1 + n1[0] * n2[0] + n1[1] * n2[1], 0.35)
        out.append((b[0] + k * (n1[0] + n2[0]), b[1] + k * (n1[1] + n2[1])))
    return out


def dalam(x, y, ring):
    ins = False
    for i in range(len(ring)):
        x1, y1 = ring[i]; x2, y2 = ring[(i + 1) % len(ring)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            ins = not ins
    return ins


def cincin(ring, z):
    return [(p[0], p[1], z) for p in ring]


def balut(B, ring, prof, m, dalam_=2.0, at=None):
    """Moulding around a polygon: prof [(outward offset, z)] from bottom to top; closed inwards by dalam_."""
    secs = [cincin(geser(ring, -dalam_), prof[0][1])] + [cincin(geser(ring, d), z) for d, z in prof] + [cincin(geser(ring, -dalam_), prof[-1][1])]
    if isinstance(m, (list, tuple)): m = [m[0]] + list(m) + [m[-1]]
    n = len(ring)
    a = {k: [0.0] * n + [q for q in v for _ in range(n)] + [0.0] * n for k, v in at.items()} if at else None
    B.loft(secs, m, cap=False, at=a)


# ================================================================================================= facade prototypes

def petak(w, K, pw, sh, dp, wall='abraj_batu', balok='abraj_balok', kaca='abraj_kaca', sirip=1, bd=0.35):
    """Facade bay of width w, K floors: half a pier pw on the left and right, floor beam of height sh, glass at -dp."""
    B = Bag(); H = K * LT; a = w / 2 - pw
    for s in (-1, 1):
        x0, x1 = (s * w / 2, s * a) if s < 0 else (s * a, s * w / 2)
        B.add([(x0, 0, 0), (x1, 0, 0), (x1, 0, H), (x0, 0, H)], [(1, 0, 3, 2)], wall)
        xi = s * a; q = [(xi, 0, 0), (xi, -dp, 0), (xi, -dp, H), (xi, 0, H)]
        B.add(q, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], wall)
    B.add([(-a, -dp, 0), (a, -dp, 0), (a, -dp, H), (-a, -dp, H)], [(1, 0, 3, 2)], kaca)
    y1 = -dp + bd
    for k in range(K):
        z = k * LT
        V = [(-a, -dp, z), (a, -dp, z), (a, y1, z), (-a, y1, z), (-a, -dp, z + sh), (a, -dp, z + sh), (a, y1, z + sh), (-a, y1, z + sh)]
        B.add(V, [(4, 5, 6, 7), (2, 3, 7, 6)] + ([(3, 2, 1, 0)] if k else []), balok)
    for i in range(sirip):
        x = -a + 2 * a * (i + 1) / (sirip + 1)
        B.box(x - 0.11, x + 0.11, -dp, -dp + min(0.5, dp), 0.0, H, balok)
    return B


def _lengkung(a, zs, r, n=6):
    """Right half of a pointed arch: [(x, z)] from (a, zs) to (0, zs + r)."""
    c = max((r * r - a * a) / (2 * a), 0.0); R = a + c; th = math.asin(min(r / R, 1.0))
    return [(-c + R * math.cos(th * i / n), zs + R * math.sin(th * i / n)) for i in range(n)] + [(0.0, zs + r)]


def relung(w, H, pw, zs, r, dp, wall='abraj_batu', kaca='abraj_kaca', z0=0.0, balok=0, mb='abraj_balok', hias=None, at=None):
    """Pointed-arch bay: opening of width w - 2 pw, arch springing at zs, arch rise r; glass at -dp."""
    B = Bag(); a = w / 2 - pw; half = _lengkung(a, zs, r)
    full = [(x, z) for x, z in half] + [(-x, z) for x, z in reversed(half[:-1])]      # right -> apex -> left
    for s in (-1, 1):
        x0, x1 = sorted((s * w / 2, s * a))
        B.add([(x0, 0, 0), (x1, 0, 0), (x1, 0, zs), (x0, 0, zs)], [(1, 0, 3, 2)], wall)
        xi = s * a; B.add([(xi, 0, z0), (xi, -dp, z0), (xi, -dp, zs), (xi, 0, zs)], [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], wall)
        xs = [w / 2] + [x for x, _ in half]; zz = [zs] + [z for _, z in half]
        for i in range(len(xs) - 1):                                      # wedges between the arch and the top edge
            p = [(s * xs[i], 0, zz[i]), (s * xs[i], 0, H), (s * xs[i + 1], 0, H), (s * xs[i + 1], 0, zz[i + 1])]
            if i == 0: p[0] = (s * w / 2, 0, zs)
            B.add(p, [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)], wall)
    n = len(full)
    B.add([(x, 0, z) for x, z in full] + [(x, -dp, z) for x, z in full], [(i + 1, i, n + i, n + i + 1) for i in range(n - 1)], wall)
    B.add([(a, -dp, z0), (-a, -dp, z0)] + [(x, -dp, z) for x, z in reversed(full)], [tuple([0, 1] + list(range(2, 2 + n)))], kaca)
    if z0 > 0:
        B.add([(-a, 0, 0), (a, 0, 0), (a, 0, z0), (-a, 0, z0), (a, -dp, z0), (-a, -dp, z0)], [(1, 0, 3, 2), (2, 3, 5, 4)], wall)
    for k in range(1, balok + 1):
        z = zs * k / (balok + 0.0) if balok else 0
        B.add([(-a, -dp, z), (a, -dp, z), (a, -dp + 0.4, z), (-a, -dp + 0.4, z), (-a, -dp, z + 0.9), (a, -dp, z + 0.9), (a, -dp + 0.4, z + 0.9), (-a, -dp + 0.4, z + 0.9)],
              [(4, 5, 6, 7), (2, 3, 7, 6), (3, 2, 1, 0)], mb)
    B.box(-0.12, 0.12, -dp, -dp + 0.4, z0, zs + 0.8 * r, mb)
    if hias:                                                                # projecting arch frame
        t = hias[1]; o = [(x * (1 + t / a), zs + (z - zs) * (1 + t / r)) for x, z in full]
        V = [(x, 0.0, z) for x, z in full] + [(x, hias[2], z) for x, z in full] + [(x, hias[2], z) for x, z in o] + [(x, 0.0, z) for x, z in o]
        F = [(i + 1 + j * n, i + j * n, i + (j + 1) * n, i + 1 + (j + 1) * n) for j in range(3) for i in range(n - 1)]
        B.add(V, F, hias[0])
    if at:
        B.at.update({k: {i: fn(v) for i, v in enumerate(B.v)} for k, fn in at.items()})
    return B


def tenda(S=12.0, H=7.0, n=8):
    """One tent: peak in the middle, concave, lower edge curving up at the middle of each side."""
    B = Bag(); V = []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = 2 * i / n - 1, 2 * j / n - 1
            r = min(math.hypot(u, v) / 1.12, 1.0)
            e = max(abs(u), abs(v)) ** 6 * (1 - min(abs(u), abs(v)) ** 2) * 1.1
            V.append((u * S / 2, v * S / 2, 0.5 + (H - 0.5) * (1 - r) ** 1.55 + e))
    F = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    B.add(V, F, 'abraj_tenda', smooth=True)
    B.lathe([(0.35, H - 0.6), (0.25, H + 0.5), (0.02, H + 0.9)], 6, 'abraj_emas')
    return B


def mesin(k):
    """Rooftop equipment: chiller boxes, cooling towers, lift rooms."""
    B = Bag()
    if k == 0:
        B.box(-3.5, 3.5, -1.8, 1.8, 0.4, 3.0, 'abraj_mesin')
        for x in (-2.2, 0.0, 2.2):
            B.lathe([(0.85, 3.0), (0.85, 3.5)], 10, 'abraj_gelap', cx=x)
    elif k == 1:
        for x in (-2.6, 2.6):
            B.box(x - 2.2, x + 2.2, -2.4, 2.4, 0.0, 4.2, 'abraj_mesin'); B.lathe([(1.7, 4.2), (1.5, 5.4)], 12, 'abraj_mesin', cx=x)
            B.box(x - 2.0, x + 2.0, 2.4, 2.45, 0.5, 2.6, 'abraj_gelap')
    else:
        B.box(-4.5, 4.5, -3.5, 3.5, 0.0, 5.5, 'abraj_batu_tua'); B.box(-4.9, 4.9, -3.9, 3.9, 5.5, 6.1, 'abraj_batu')
    return B


def kubah_kaca(W=8.0, D=12.0):
    """Skylight: ribbed glass tube on the podium deck."""
    B = Bag(); n = 8; R = W / 2
    for j in range(6):
        y0, y1 = -D / 2 + D * j / 6, -D / 2 + D * (j + 1) / 6
        V = [(R * math.cos(math.pi * i / n), y, 1.0 + 0.55 * R * math.sin(math.pi * i / n)) for y in (y0 + 0.2, y1 - 0.2) for i in range(n + 1)]
        B.add(V, [(i, i + 1, n + 2 + i, n + 1 + i)[::-1] for i in range(n)], 'abraj_tenda', smooth=True)
        V = [(R * 1.02 * math.cos(math.pi * i / n), y, 1.0 + 0.57 * R * math.sin(math.pi * i / n)) for y in (y1 - 0.2, y1 + 0.2) for i in range(n + 1)]
        B.add(V, [(i, i + 1, n + 2 + i, n + 1 + i)[::-1] for i in range(n)], 'abraj_balok')
    for s in (-1, 1):
        V = [(R * math.cos(math.pi * i / n), s * D / 2, 1.0 + 0.55 * R * math.sin(math.pi * i / n)) for i in range(n + 1)]
        B.add(V, [tuple(range(n + 1))], 'abraj_kaca_mahkota')
    B.box(-R - 0.4, R + 0.4, -D / 2 - 0.4, D / 2 + 0.4, 0.0, 1.0, 'abraj_batu')
    return B


def bintang(n, R, r, ph=0.0):
    """Outline of an n-pointed star, CCW."""
    return [((R if i % 2 == 0 else r) * math.cos(ph + math.pi * i / n), (R if i % 2 == 0 else r) * math.sin(ph + math.pi * i / n)) for i in range(2 * n)]


def bingkai(B, luar, isi, y0, y1, m, cx=0.0, cz=0.0):
    """Slab ring between two outlines (same point count), face at y1."""
    n = len(luar); V = []
    for y, L in ((y0, luar), (y1, luar), (y1, isi), (y0, isi)):
        V += [(cx + p[0], y, cz + p[1]) for p in L]
    B.add(V, [((i + 1) % n + j * n, i + j * n, i + (j + 1) * n, (i + 1) % n + (j + 1) * n)[::-1] for j in range(3) for i in range(n)], m)


def lingkar(r, n=48):
    return [(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n)) for i in range(n)]


def pita(w=8.0, H=9.0):
    """Ornamental band bay under the clock balcony: dark green enamel, geometric lattice (eight-pointed stars, lozenges, lines). Not letters."""
    B = Bag()
    B.add([(-w / 2, -0.5, 0), (w / 2, -0.5, 0), (w / 2, -0.5, H), (-w / 2, -0.5, H)], [(1, 0, 3, 2)], 'abraj_enamel')
    for z in (0.0, H - 0.9):
        B.box(-w / 2, w / 2, -0.5, 0.0, z, z + 0.9, 'abraj_emas', bawah=True)
    m = H / 2; R = H / 2 - 1.35
    b8 = lambda k: bintang(8, R * k, R * 0.76 * k, math.pi / 8)
    bingkai(B, b8(1.0), b8(0.80), -0.5, -0.15, 'abraj_kisi', cz=m)
    B.plate([(x, m + z) for x, z in bintang(8, R * 0.50, R * 0.30)], -0.5, -0.12, 'abraj_ornamen', 'abraj_emas')
    for s in (-1, 1):                                                       # lozenges at the joints between bays
        k = [(s * w / 2, m - 2.3), (s * (w / 2 - 0.85), m), (s * w / 2, m + 2.3)]
        B.plate(k if s < 0 else k[::-1], -0.5, -0.15, 'abraj_kisi')
    return B


def balustrade(w=4.0, H=3.4):
    B = Bag()
    B.box(-w / 2, w / 2, -0.9, 0.0, 0.0, 0.7, 'abraj_perunggu'); B.box(-w / 2, w / 2, -0.8, 0.1, H - 0.6, H, 'abraj_perunggu', bawah=True)
    for i in range(3):
        x = -w / 2 + w * (i + 0.5) / 3; B.box(x - 0.28, x + 0.28, -0.7, -0.15, 0.7, H - 0.6, 'abraj_perunggu')
    B.box(-w / 2 - 0.4, -w / 2 + 0.4, -1.0, 0.2, 0.0, H + 0.6, 'abraj_perunggu')
    return B


def konsol(w=2.2, secs=((0.0, 0.0), (1.4, 3.0), (2.8, 7.0), (4.4, 11.0))):
    """Stepped corbel (like muqarnas) under the balcony: each tier juts out, with dark slots beside it."""
    B = Bag(); hw = w * 0.34
    for i in range(len(secs) - 1):
        o0, z0 = secs[i]; o1, z1 = secs[i + 1]; zm = z0 + 0.62 * (z1 - z0)
        V = []
        for z, o in ((z0, o0), (zm, o1), (z1, o1)):
            V += [(-hw, o, z), (hw, o, z)]
        B.add(V, [(1, 0, 2, 3), (3, 2, 4, 5)], 'abraj_perunggu')
        for s in (-1, 1):
            q = [(s * hw, -1.5, z0), (s * hw, o0, z0), (s * hw, o1, zm), (s * hw, o1, z1), (s * hw, -1.5, z1)]
            B.add(q, [tuple(range(5)) if s < 0 else tuple(range(4, -1, -1))], 'abraj_perunggu')
        B.box(-hw * 1.12, hw * 1.12, -1.5, o1 + 0.18, z1 - 0.45, z1, 'abraj_emas' if i == len(secs) - 2 else 'abraj_perunggu', bawah=True)
    return B


def paviliun(R=3.0, H=9.0, atap='abraj_perunggu', tiang='abraj_batu', seg=8):
    """Octagonal crown pavilion: base, eight columns, moulding, gold-tipped pointed dome."""
    B = Bag(); hs = 0.46 * H; ph = math.pi / 8
    B.lathe([(R * 1.06, 0.0), (R * 1.06, 0.7), (R * 0.95, 0.7)], seg, tiang, smooth=False, phase=ph)
    B.lathe([(R * 0.62, 0.6), (R * 0.62, hs)], seg, 'abraj_gelap', smooth=False, phase=ph, cap=False)
    for i in range(seg):
        a = ph + TAU * i / seg; x, y = R * 0.86 * math.cos(a), R * 0.86 * math.sin(a); q = R * 0.13
        B.box(x - q, x + q, y - q, y + q, 0.7, hs, tiang)
    B.lathe([(R * 0.7, hs - 0.1), (R * 1.12, hs), (R * 1.18, hs + 0.6), (R * 0.95, hs + 0.9)], seg, tiang, smooth=False, phase=ph)
    z = hs + 0.9; h = H - z - 1.4
    B.lathe([(R * 0.92, z), (R * 0.98, z + 0.16 * h), (R * 0.86, z + 0.42 * h), (R * 0.55, z + 0.70 * h), (R * 0.20, z + 0.92 * h), (0.16, z + h)], 12, atap)
    B.lathe([(0.12, z + h - 0.2), (0.34, z + h + 0.35), (0.10, z + h + 0.75), (0.02, H)], 6, 'abraj_emas')
    return B

