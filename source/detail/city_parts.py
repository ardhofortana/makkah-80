"""Modern city parts (used by detail/city.py): mesh collector, materials, and traffic nodes.

Mesh. `Soup` holds loose quads and triangles (no shared vertices) with their owner (object index), then
makes one mesh per owner. All facade patterns live in the materials, so every wall carries its own coordinates:
  uv_kota (FLOAT2, point)  : walls: u = window bay number (integer at both ends of a wall, so no
                             window is cut off or stretched), v = floor number (0 = ground). Roads: u = m across
                             from the axis, v = m along the segment.
  fA (FLOAT_COLOR, face)   : walls: window width / bay, window height / floor, facade style (GAYA), top v
                             roads: asphalt half-width, median half-width, lamp phase (m), lamp spacing (m)
                             lamps: switch-on threshold 0..1, -, -, -
  fB                       : linear base colour (rgb) and a per-building random; lamps: colour x strength (rgb), -
  fC                       : walls: chance a window is lit, street light at the foot of the wall, chance a shop is lit
                             (+2 = light trim on the crown), floor height (m); roads: lamp colour (rgb), strength
All light from streets, shops and lamp pools is computed in the materials (emission = albedo x irradiance), not Blender lamps, so
there is no noise and no flicker; emissive materials are not registered as light sources (emission_sampling NONE).
"""
import math
import numpy as np
import bpy
from lib import era

F4 = np.float32
STOREY = 3.5
# facade style
TITIK, BALKON, PILAR, KACA, PITA, HARAM = 0, 1, 2, 3, 4, 5      # HARAM: cream stone hotel with tall arched recesses


# ============================================================================== mesh

class Soup:
    """Loose quads / triangles with per-face attributes and an owner (object index)."""

    def __init__(self):
        self.P = {3: [], 4: []}

    def add(self, co, uv, A, B, C, mat, own):
        co = np.asarray(co, F4); Q, k = co.shape[:2]
        if Q == 0:
            return
        bc = lambda a: np.broadcast_to(np.asarray(a, F4), (Q, 4))
        uv = np.broadcast_to(np.asarray(0.0 if uv is None else uv, F4), (Q, k, 2))
        self.P[k].append((co, uv, bc(A), bc(B), bc(C), np.broadcast_to(np.asarray(mat, np.uint8), (Q,)),
                          np.broadcast_to(np.asarray(own, np.int32), (Q,))))

    def tris(self):
        return 2 * sum(len(p[0]) for p in self.P[4]) + sum(len(p[0]) for p in self.P[3])

    def build(self, names, mats, coll):
        """One object per owner; object origin at (centre xy, lowest z). Returns {owner: object}."""
        D = {}
        for k in (4, 3):
            if self.P[k]:
                cat = [np.concatenate([p[i] for p in self.P[k]]) for i in range(7)]
                o = np.argsort(cat[6], kind='stable')
                D[k] = [c[o] for c in cat]
            self.P[k] = []
        out = {}
        for ow, name in enumerate(names):
            part = []
            for k in (4, 3):
                if k in D:
                    a, b = np.searchsorted(D[k][6], [ow, ow + 1])
                    if b > a:
                        part.append((k, [c[a:b] for c in D[k][:6]]))
            if not part:
                continue
            V = np.concatenate([p[0].reshape(-1, 3) for _, p in part])
            org = np.array([(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, V[:, 2].min()], float)
            size = np.concatenate([np.full(len(p[0]), k, np.int32) for k, p in part])
            me = bpy.data.meshes.new(name)
            me.vertices.add(len(V)); me.vertices.foreach_set('co', (V - org.astype(F4)).ravel())
            me.loops.add(len(V)); me.loops.foreach_set('vertex_index', np.arange(len(V), dtype=np.int32))
            me.polygons.add(len(size))
            me.polygons.foreach_set('loop_start', np.concatenate([[0], np.cumsum(size)[:-1]]).astype(np.int32))
            me.polygons.foreach_set('material_index', np.concatenate([p[5] for _, p in part]).astype(np.int32))
            me.polygons.foreach_set('use_smooth', np.zeros(len(size), bool))
            me.update(calc_edges=True)
            at = me.attributes
            at.new('uv_kota', 'FLOAT2', 'POINT').data.foreach_set('vector', np.concatenate([p[1].reshape(-1, 2) for _, p in part]).ravel())
            for i, nm in ((2, 'fA'), (3, 'fB'), (4, 'fC')):
                at.new(nm, 'FLOAT_COLOR', 'FACE').data.foreach_set('color', np.concatenate([p[i] for _, p in part]).ravel())
            for m in mats:
                me.materials.append(m)
            ob = bpy.data.objects.new(name, me); ob.location = org
            coll.objects.link(ob); out[ow] = ob
        return out


def inset(R, e):
    """Ring (N, n, 2), counter-clockwise, inset by e (N,), mitred corners."""
    d1 = R - np.roll(R, 1, axis=1); d2 = np.roll(R, -1, axis=1) - R
    n1 = np.stack([-d1[..., 1], d1[..., 0]], -1); n2 = np.stack([-d2[..., 1], d2[..., 0]], -1)
    n1 = n1 / np.maximum(np.linalg.norm(n1, axis=-1, keepdims=True), 1e-6)
    n2 = n2 / np.maximum(np.linalg.norm(n2, axis=-1, keepdims=True), 1e-6)
    k = 1 + (n1 * n2).sum(-1, keepdims=True)
    return R + (n1 + n2) / np.maximum(k, 0.5) * np.asarray(e, float).reshape(-1, 1, 1)


def ring_box(x, y, w, d, ang):
    """Box ring (N, 4, 2)."""
    c, s = np.cos(ang), np.sin(ang)
    lx = np.array([-0.5, 0.5, 0.5, -0.5])[None] * np.asarray(w)[:, None]; ly = np.array([-0.5, -0.5, 0.5, 0.5])[None] * np.asarray(d)[:, None]
    return np.stack([x[:, None] + lx * c[:, None] - ly * s[:, None], y[:, None] + lx * s[:, None] + ly * c[:, None]], -1)


def z3(R, z):
    """(N, n, 2) + z (N,) -> (N, n, 3)."""
    return np.concatenate([R, np.broadcast_to(np.asarray(z, float).reshape(-1, 1, 1), R.shape[:2] + (1,))], -1)


def side_quads(R, z0, z1, R1=None):
    """Outer walls of a CCW ring: (N * n, 4, 3), order bottom-left, bottom-right, top-right, top-left seen from outside."""
    a = z3(R, z0); b = np.roll(a, -1, axis=1); c = z3(R if R1 is None else R1, z1); d = np.roll(c, -1, axis=1)
    return np.stack([a, b, d, c], 2).reshape(-1, 4, 3)


def boxes(S, x, y, w, d, ang, z0, z1, B, mat, own, A=0.0, C=0.0):
    """Many plain boxes at once (5 faces)."""
    if len(x) == 0:
        return
    R = ring_box(x, y, w, d, ang); n = len(R)
    rep = lambda a, k: np.repeat(np.broadcast_to(np.asarray(a, F4), (n, 4)), k, axis=0)
    ow = np.broadcast_to(np.asarray(own), (n,))
    S.add(side_quads(R, z0, z1), None, rep(A, 4), rep(B, 4), rep(C, 4), mat, np.repeat(ow, 4))
    S.add(z3(R, z1), None, rep(A, 1), rep(B, 1), rep(C, 1), mat, ow)


# ============================================================================== nodes

class G:
    """Compact helper for wiring nodes."""

    def __init__(self, nt):
        self.nt = nt; self.N = nt.nodes; self.L = nt.links

    def put(self, s, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, s); return
        if s.type == 'RGBA' and not isinstance(v, (int, float)) and len(v) == 3:
            v = (*v, 1.0)
        if s.type in ('VECTOR', 'RGBA') and isinstance(v, (int, float)):
            v = (v, v, v) if s.type == 'VECTOR' else (v, v, v, 1.0)
        s.default_value = v

    def n(self, typ, ins=(), **kw):
        x = self.N.new(typ)
        for k, v in kw.items():
            setattr(x, k, v)
        for k, v in (ins.items() if isinstance(ins, dict) else enumerate(ins)):
            self.put(x.inputs[k], v)
        return x

    def m(self, op, *a, clamp=False):
        return self.n('ShaderNodeMath', a, operation=op, use_clamp=clamp).outputs[0]

    def add(self, *a):
        r = a[0]
        for b in a[1:]:
            r = self.m('ADD', r, b)
        return r

    def mul(self, *a):
        r = a[0]
        for b in a[1:]:
            r = self.m('MULTIPLY', r, b)
        return r

    def sub(self, a, b): return self.m('SUBTRACT', a, b)
    def gt(self, a, b): return self.m('GREATER_THAN', a, b)
    def lt(self, a, b): return self.m('LESS_THAN', a, b)
    def eq(self, a, b): return self.m('COMPARE', a, b, 0.25)
    def mx(self, *a):
        r = a[0]
        for b in a[1:]:
            r = self.m('MAXIMUM', r, b)
        return r

    def inv(self, a): return self.m('SUBTRACT', 1.0, a)
    def between(self, x, a, b): return self.mul(self.gt(x, a), self.lt(x, b))

    def ss(self, x, a, b):
        """smoothstep a -> b (a may be > b)."""
        n = self.n('ShaderNodeMapRange', (x, a, b, 0.0, 1.0), interpolation_type='SMOOTHSTEP')
        return n.outputs[0]

    def vm(self, op, *a):
        n = self.n('ShaderNodeVectorMath', a, operation=op)
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs[0]

    def scale(self, v, k):
        n = self.n('ShaderNodeVectorMath', operation='SCALE'); self.put(n.inputs[0], v); self.put(n.inputs['Scale'], k)
        return n.outputs[0]

    def sep(self, v): return self.n('ShaderNodeSeparateXYZ', (v,)).outputs
    def comb(self, x=0.0, y=0.0, z=0.0): return self.n('ShaderNodeCombineXYZ', (x, y, z)).outputs[0]

    def mix(self, f, a, b, blend='MIX'):
        x = self.N.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = blend
        self.put(x.inputs[0], f); self.put(x.inputs[6], a); self.put(x.inputs[7], b)
        return x.outputs[2]

    def mixf(self, f, a, b):
        x = self.N.new('ShaderNodeMix'); self.put(x.inputs[0], f); self.put(x.inputs[2], a); self.put(x.inputs[3], b)
        return x.outputs[0]

    def attr(self, name, kind='GEOMETRY'):
        return self.n('ShaderNodeAttribute', attribute_name=name, attribute_type=kind).outputs

    def white(self, x, y, z=0.0):
        """(value, (r, g, b)) white noise per cell."""
        o = self.n('ShaderNodeTexWhiteNoise', (self.comb(x, y, z),), noise_dimensions='3D').outputs
        return o['Value'], self.sep(o['Color'])

    def noise(self, v, scale, detail=2, rough=0.5):
        n = self.n('ShaderNodeTexNoise', noise_dimensions='3D')
        self.put(n.inputs['Vector'], v)
        for k, x in (('Scale', scale), ('Detail', detail), ('Roughness', rough)):
            n.inputs[k].default_value = x
        return n.outputs[0]


def material(name):
    """New material (or an existing one of the same name emptied, so it can be rebuilt in an already assembled .blend)."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.node_tree.nodes.clear()
    if m.node_tree.animation_data:
        m.node_tree.animation_data_clear()
    m.cycles.emission_sampling = 'NONE'
    return m


def out(g, base, rough, emit=None, emit_c=None, normal=None, spec=0.4, metal=0.0):
    b = g.n('ShaderNodeBsdfPrincipled')
    b.inputs['IOR'].default_value = 1.5
    for k, v in (('Base Color', base), ('Roughness', rough), ('Specular IOR Level', spec), ('Metallic', metal),
                 ('Emission Color', emit_c), ('Emission Strength', emit if emit is not None else 0.0), ('Normal', normal)):
        g.put(b.inputs[k], v)
    o = g.n('ShaderNodeOutputMaterial'); g.L.new(b.outputs[0], o.inputs[0])


def malam(g, t0, t1):
    """Value node 0 -> 1, linear from t0 to t1 (s, linear keys): the dusk clock for each lamp's switch-on threshold."""
    v = g.n('ShaderNodeValue'); v.label = 'malam'; s = v.outputs[0]
    for t, x in ((t0, 0.0), (t1, 1.0)):
        s.default_value = x; s.keyframe_insert('default_value', frame=era.frame(t))
    for fc in era._fcurves(g.nt.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    return s


# ============================================================================== materials

HANGAT, NETRAL, DINGIN = (1.0, 0.56, 0.24), (1.0, 0.77, 0.49), (0.74, 0.89, 1.0)
NATRIUM, LED = (1.0, 0.44, 0.12), (1.0, 0.80, 0.56)


def mat_fasad(night, k_win=0.105, k_glow=0.105, k_shop=0.17, k_crown=0.17):
    """Walls of all buildings; style, colour, window rhythm and lights from the attributes."""
    m = material('city_fasad'); g = G(m.node_tree); night = night(g)
    uv = g.sep(g.attr('uv_kota')['Vector']); u, v = uv[0], uv[1]
    a = g.attr('fA'); A = g.sep(a['Vector']); wf, hf, st, vtop = A[0], A[1], A[2], a['Alpha']
    b = g.attr('fB'); wall0, seed = b['Color'], b['Alpha']
    c = g.attr('fC'); Cc = g.sep(c['Vector']); lit, glow, shop2, sth = Cc[0], Cc[1], Cc[2], c['Alpha']
    crown = g.gt(shop2, 1.5); shop = g.sub(shop2, g.mul(crown, 2.0))
    fu, fv = g.m('FLOOR', u), g.m('FLOOR', v); cu, cv = g.sub(u, fu), g.sub(v, fv)
    s7 = g.mul(seed, 977.0)
    r1, rc = g.white(fu, fv, s7); r2, r3, r4 = rc[0], rc[1], rc[2]
    q1, qc = g.white(fu, 311.0, s7)                                   # per window column
    x = g.m('ABSOLUTE', g.sub(cu, 0.5))
    inb = g.mul(g.gt(v, 0.0), g.lt(v, vtop)); gf = g.mul(inb, g.lt(v, 1.0)); up = g.mul(inb, g.inv(g.lt(v, 1.0)))
    has = g.gt(wf, 0.01)
    is_b, is_p, is_k, is_r = g.eq(st, 1.0), g.eq(st, 2.0), g.eq(st, 3.0), g.eq(st, 4.0)
    # ordinary window
    sill = g.add(0.10, g.mul(g.inv(hf), 0.42))
    w_up = g.mul(up, g.lt(x, g.mul(wf, 0.5)), g.between(cv, sill, g.add(sill, hf)))
    # balcony column: light railing, dark recess with glass door, floor slab
    kb = g.mul(is_b, up, g.lt(q1, 0.62), g.lt(x, 0.46))
    rail = g.mul(kb, g.between(cv, 0.04, 0.31)); rec = g.mul(kb, g.between(cv, 0.31, 0.90))
    pintu = g.mul(rec, g.lt(x, 0.27))
    win = g.mx(g.mul(w_up, g.inv(kb)), pintu)
    # ground floor: wide shops
    w_gf = g.mul(gf, has, g.lt(x, 0.43), g.between(cv, 0.06, 0.74))
    win = g.mx(win, w_gf)
    # stone hotel at the edge of the Haram: at every 7th bay an 8-floor arched recess, repeated every 13 floors from the top
    tv = g.m('FLOORED_MODULO', g.sub(vtop, v), 13.0); ym = g.mul(g.sub(tv, 1.7), sth); xm = g.mul(x, 3.5)
    ruang = g.mul(g.eq(st, 5.0), g.eq(g.m('FLOORED_MODULO', fu, 7.0), 3.0), g.gt(v, 3.0), g.lt(tv, 9.8))
    def lengkung(ra): return g.mul(g.lt(xm, ra), g.gt(ym, g.sub(1.25, g.m('SQRT', g.m('MAXIMUM', g.sub(ra * ra, g.mul(xm, xm)), 0.0)))))
    relung = g.mul(ruang, lengkung(1.25)); bingkai = g.mul(ruang, lengkung(1.68), g.inv(relung))
    win = g.mul(g.mx(win, relung), g.inv(bingkai)); lis = g.mul(g.eq(st, 5.0), g.gt(tv, 12.45), g.gt(v, 3.0))
    # strip between windows (pier style): darker than the pier
    strip = g.mul(is_p, up, g.lt(x, g.add(g.mul(wf, 0.5), 0.05)), g.inv(win))
    spand = g.mul(g.mx(is_k, is_r), up, g.inv(win))
    # AC unit under the window
    ac = g.mul(up, g.lt(st, 0.5), g.lt(g.m('FRACT', g.mul(r2, 7.0)), 0.34), g.lt(g.m('ABSOLUTE', g.sub(cu, 0.62)), 0.12), g.between(cv, 0.09, 0.25), has)
    # wall colour: large stains, vertical dust streaks, floor lines, dusty wall base
    P = g.n('ShaderNodeTexCoord').outputs['Object']
    n1 = g.noise(P, 0.11, 3, 0.6); n2 = g.noise(g.vm('MULTIPLY', P, (0.9, 0.9, 0.05)), 1.0, 2, 0.6)
    val = g.mul(g.add(0.80, g.mul(n1, 0.40)), g.add(0.86, g.mul(n2, 0.28)))
    line = g.mul(inb, g.gt(cv, 0.93), g.lt(st, 2.5)); val = g.mul(val, g.sub(1.0, g.mul(line, 0.22)))
    val = g.mul(val, g.sub(1.0, g.mul(g.ss(v, 1.2, 0.0), 0.18)))
    val = g.mul(val, g.mixf(rail, 1.0, 1.16), g.mixf(rec, 1.0, 0.30), g.mixf(strip, 1.0, 0.55), g.mixf(spand, 1.0, 0.80), g.mixf(ac, 1.0, 0.55), g.mixf(g.mx(bingkai, lis), 1.0, 1.2))
    wall = g.scale(wall0, val)
    # glass: dark brownish or bluish per building, some with curtains
    tint = g.mix(g.m('FRACT', g.mul(seed, 13.0)), (0.042, 0.030, 0.021), (0.024, 0.030, 0.034))
    tir = g.mul(g.lt(r4, 0.38), g.inv(is_k), g.gt(cv, g.add(0.30, g.mul(r2, 0.35))))
    kaca = g.mix(g.mul(tir, 0.75), tint, (0.20, 0.165, 0.125))
    kaca = g.scale(kaca, g.sub(1.15, g.mul(g.ss(cv, 0.55, 0.85), 0.55)))   # lintel shadow
    base = g.mix(win, wall, kaca)
    rough = g.mixf(win, 0.85, g.add(0.10, g.mul(r3, 0.16)))
    # every pane slightly tilted: the sky reflection differs between windows
    ge = g.n('ShaderNodeNewGeometry').outputs
    tilt = g.scale(g.vm('SUBTRACT', g.comb(r2, r3, r4), (0.5, 0.5, 0.5)), g.mul(win, 0.045))
    nrm = g.vm('NORMALIZE', g.vm('ADD', ge['Normal'], tilt))
    # ---- night
    on = g.ss(night, g.add(0.06, g.mul(r2, 0.80)), g.add(0.12, g.mul(r2, 0.80)))
    p_lit = g.mixf(w_gf, g.mul(lit, g.mixf(pintu, 1.0, 1.3)), shop)
    is_on = g.mul(win, g.lt(r1, p_lit), on, g.sub(1.0, g.mul(relung, 0.9)))
    br = g.add(0.20, g.mul(g.m('POWER', r3, 5.0), 1.9))
    br = g.mul(br, g.add(0.62, g.mul(cv, 0.62)))                       # ceiling lamp: brighter at the top
    col = g.mix(g.gt(r4, 0.60), HANGAT, NETRAL); col = g.mix(g.gt(r4, 0.86), col, DINGIN)
    e_win = g.scale(col, g.mul(is_on, br, g.mixf(w_gf, k_win, k_shop)))
    # street lamp light at the foot of the wall (albedo x irradiance), sodium colour when fC.y > 0
    nl = g.ss(night, 0.02, 0.35); hm = g.mul(g.m('MAXIMUM', v, 0.0), sth)
    gl = g.mul(g.m('ABSOLUTE', glow), g.m('EXPONENT', g.mul(hm, -1.0 / 8.5)), nl, k_glow)
    lampc = g.mix(g.gt(glow, 0.0), LED, NATRIUM)
    e_glow = g.scale(g.mix(1.0, base, lampc, 'MULTIPLY'), g.mul(gl, 4.0))
    # light trim on the hotel crown
    cr = g.mul(crown, g.between(v, g.sub(vtop, 0.34), g.add(vtop, 0.06)), g.ss(night, 0.12, 0.30), k_crown)
    e = g.vm('ADD', g.vm('ADD', e_win, e_glow), g.scale((1.0, 0.52, 0.17), cr))
    out(g, base, rough, 1.0, e, nrm, spec=g.mixf(win, 0.25, 0.6))
    return m


def mat_atap(night):
    """Roofs, tanks, AC units, satellite dishes, slabs: colour from fB, with stains, joints and dust."""
    m = material('city_atap'); g = G(m.node_tree); night = night(g)
    b = g.attr('fB'); P = g.n('ShaderNodeTexCoord').outputs['Object']
    n1 = g.noise(P, 0.16, 3, 0.62); n2 = g.noise(P, 1.1, 2, 0.6)
    val = g.mul(g.add(0.68, g.mul(n1, 0.64)), g.add(0.88, g.mul(n2, 0.24)))
    base = g.mix(g.mul(g.ss(n1, 0.52, 0.72), 0.5), g.scale(b['Color'], val), (0.30, 0.235, 0.165))
    glow = g.sep(g.attr('fC')['Vector'])[1]
    e = g.scale(g.mix(1.0, base, g.mix(g.gt(glow, 0.0), LED, NATRIUM), 'MULTIPLY'), g.mul(g.m('ABSOLUTE', glow), g.ss(night, 0.02, 0.35)))
    out(g, base, 0.88, 1.0, e, spec=0.25)
    return m


def mat_jalan(night, k=0.19):
    """Road ribbon: asphalt with lanes, thin marking lines, median, kerb, pavement; street lamp pools at night."""
    m = material('city_jalan'); g = G(m.node_tree); night = night(g)
    uv = g.sep(g.attr('uv_kota')['Vector']); u, s = uv[0], uv[1]
    a = g.attr('fA'); A = g.sep(a['Vector']); hw, med, ph, spc = A[0], A[1], A[2], a['Alpha']
    fb = g.attr('fB'); c = g.attr('fC')
    au = g.m('ABSOLUTE', u); P = g.n('ShaderNodeTexCoord').outputs['Object']
    n1 = g.noise(P, 0.05, 3, 0.6); n2 = g.noise(P, 0.7, 2, 0.6)
    lane = 3.4
    lu = g.m('DIVIDE', g.sub(hw, au), lane); trk = g.m('COSINE', g.mul(lu, 4 * math.pi))      # two wheel tracks per lane
    val = g.mul(g.add(0.72, g.mul(n1, 0.56)), g.add(0.9, g.mul(n2, 0.2)), g.add(1.0, g.mul(trk, 0.07)))
    asp = g.scale(fb['Color'], val)
    asp = g.mix(g.mul(g.ss(g.sub(hw, au), 1.6, 0.2), 0.45), asp, (0.135, 0.108, 0.078))       # dust at the edges
    lf = g.sub(lu, g.m('ROUND', lu)); inner = g.mul(g.gt(lu, 0.5), g.gt(au, g.add(med, 0.6)))
    dash = g.mul(g.lt(g.m('ABSOLUTE', lf), 0.035), inner, g.lt(g.m('FRACT', g.m('DIVIDE', s, 9.0)), 0.42), g.gt(hw, 4.4))
    tepi = g.mul(g.lt(g.m('ABSOLUTE', g.sub(g.sub(hw, au), 0.42)), 0.10), g.gt(hw, 4.4))
    asp = g.mix(g.mul(g.mx(dash, tepi), 0.75), asp, (0.40, 0.38, 0.33))
    trot = g.gt(au, hw); kan = g.mx(g.mul(g.lt(g.m('ABSOLUTE', g.sub(au, g.add(hw, 0.12))), 0.17), g.gt(hw, 3.0)), 0.0)
    paving = g.scale((0.150, 0.130, 0.104), g.add(0.72, g.mul(n2, 0.56)))
    base = g.mix(trot, asp, paving); base = g.mix(kan, base, (0.22, 0.20, 0.165))
    md = g.lt(au, med); base = g.mix(md, base, g.scale((0.17, 0.145, 0.105), g.add(0.7, g.mul(n2, 0.6))))
    # lamp pools: poles on both edges, spacing spc, phase ph
    d = g.mul(g.m('ABSOLUTE', g.sub(g.m('FRACT', g.add(g.m('DIVIDE', g.sub(s, ph), g.m('MAXIMUM', spc, 1.0)), 0.5)), 0.5)), spc)
    pool = g.add(0.13, g.mul(g.m('EXPONENT', g.mul(-1.0, g.m('POWER', g.m('DIVIDE', d, 10.0), 2.0))), 0.95))
    pool = g.mul(pool, g.gt(spc, 1.0), g.add(0.65, g.mul(g.ss(au, 0.0, hw), 0.45)))
    e = g.scale(g.mix(1.0, base, c['Color'], 'MULTIPLY'), g.mul(pool, c['Alpha'], g.ss(night, 0.02, 0.30), k * 4.0))
    out(g, base, 0.86, 1.0, e, spec=0.3)
    return m


def mat_lampu(night):
    """Street lamp head: grey by day; at night lit with the colour and strength from fB (radiance at the camera).
    Only camera rays see the emission, so there are no noise fireflies on asphalt and walls."""
    m = material('city_lampu'); g = G(m.node_tree); night = night(g)
    th = g.sep(g.attr('fA')['Vector'])[0]; b = g.attr('fB')
    on = g.ss(night, th, g.add(th, 0.05)); cam = g.n('ShaderNodeLightPath').outputs['Is Camera Ray']
    out(g, (0.16, 0.155, 0.145), 0.8, 1.0, g.scale(b['Color'], g.mul(on, cam)), spec=0.2)
    return m


def mat_mobil(night):
    """Car paint from the instance attribute 'warna' (colour); glass and tyres from the face attribute 'bagian' (part: 0 paint, 1 glass, 2 rubber)."""
    m = material('city_mobil'); g = G(m.node_tree); night = night(g)
    w = g.attr('warna', 'INSTANCER')['Color']; k = g.attr('bagian')['Factor']
    base = g.mix(g.gt(k, 0.5), w, (0.012, 0.014, 0.017)); base = g.mix(g.gt(k, 1.5), base, (0.012, 0.011, 0.010))
    s = g.attr('sinar', 'INSTANCER')['Factor']                          # lit by the same street lamps as the asphalt
    e = g.scale(g.mix(1.0, base, g.mix(g.gt(s, 0.0), LED, NATRIUM), 'MULTIPLY'), g.mul(g.m('ABSOLUTE', s), g.ss(night, 0.02, 0.30), 0.30))
    out(g, base, g.mixf(g.gt(k, 0.5), 0.35, 0.12), 1.0, e, spec=0.5)
    return m


def mat_lampu_mobil(night):
    """Car light ball: bright only towards its facing direction ('arah'), colour x strength from 'cahaya' (light), threshold 'tn'."""
    m = material('city_lampu_mobil'); g = G(m.node_tree); night = night(g)
    ar = g.attr('arah', 'INSTANCER')['Vector']; ch = g.attr('cahaya', 'INSTANCER')['Color']; tn = g.attr('tn', 'INSTANCER')['Factor']
    f = g.vm('DOT_PRODUCT', g.n('ShaderNodeNewGeometry').outputs['Incoming'], ar)
    on = g.ss(night, tn, g.add(tn, 0.03)); cam = g.n('ShaderNodeLightPath').outputs['Is Camera Ray']
    e = g.scale(ch, g.mul(g.ss(f, 0.0, 0.40), on))
    em = g.n('ShaderNodeEmission', {'Color': e, 'Strength': 1.0}); tr = g.n('ShaderNodeBsdfTransparent')
    mix = g.n('ShaderNodeMixShader'); vis = g.mul(cam, on, g.ss(f, -0.02, 0.10))
    g.put(mix.inputs[0], vis); g.L.new(tr.outputs[0], mix.inputs[1]); g.L.new(em.outputs[0], mix.inputs[2])
    o = g.n('ShaderNodeOutputMaterial'); g.L.new(mix.outputs[0], o.inputs[0])
    return m


def mat_sorot(night):
    """Headlight pool on the asphalt: a transparent card that only adds light."""
    m = material('city_sorot'); g = G(m.node_tree); night = night(g)
    P = g.sep(g.attr('uv_kota')['Vector']); u, v = P[0], P[1]                 # u 0..1 forwards, v -1..1 across
    tn = g.attr('tn', 'INSTANCER')['Factor']; on = g.ss(night, tn, g.add(tn, 0.03))
    cam = g.n('ShaderNodeLightPath').outputs['Is Camera Ray']
    I = g.mul(g.ss(u, 0.0, 0.18), g.m('POWER', g.inv(u), 1.6, clamp=True), g.ss(g.m('ABSOLUTE', v), 1.0, 0.15), on, cam)
    em = g.n('ShaderNodeEmission', {'Color': (1.0, 0.86, 0.66, 1), 'Strength': g.mul(I, 0.030)}); tr = g.n('ShaderNodeBsdfTransparent')
    ad = g.n('ShaderNodeAddShader'); g.L.new(tr.outputs[0], ad.inputs[0]); g.L.new(em.outputs[0], ad.inputs[1])
    o = g.n('ShaderNodeOutputMaterial'); g.L.new(ad.outputs[0], o.inputs[0])
    return m


# ============================================================================== vehicles

def _mesh(name, V, F, bagian=None, mat=None, uv=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], F); me.update()
    if bagian is not None:
        me.attributes.new('bagian', 'FLOAT', 'FACE').data.foreach_set('value', np.asarray(bagian, F4))
    if uv is not None:
        me.attributes.new('uv_kota', 'FLOAT2', 'POINT').data.foreach_set('vector', np.asarray(uv, F4).ravel())
    if mat:
        me.materials.append(mat)
    return me


def _loft(sec, part_side, part_top):
    """Vehicle body from slices (x0, x1, half-width, z), bottom to top."""
    V, F, B = [], [], []
    for x0, x1, hw, z in sec:
        V += [(x0, -hw, z), (x1, -hw, z), (x1, hw, z), (x0, hw, z)]
    for k in range(len(sec) - 1):
        a = 4 * k
        for i in range(4):
            F.append((a + i, a + (i + 1) % 4, a + 4 + (i + 1) % 4, a + 4 + i)); B.append(part_side[k])
    a = 4 * (len(sec) - 1); F.append((a, a + 1, a + 2, a + 3)); B.append(part_top)
    return V, F, B


def kendaraan(mat, coll):
    """Collection of vehicle types (in name order): sedan, SUV, minibus, bus, pickup. Facing +X, origin on the asphalt."""
    T = [
        ('mobil_0_sedan', [(-2.2, 2.2, .85, .18), (-2.2, 2.2, .85, .30), (-2.25, 2.25, .90, .72), (-2.15, 2.05, .88, .92), (-1.35, .55, .70, 1.42)], [2, 0, 0, 1], 0),
        ('mobil_1_suv', [(-2.35, 2.35, .92, .22), (-2.35, 2.35, .92, .36), (-2.4, 2.4, .97, .95), (-2.35, 1.35, .95, 1.10), (-2.15, .75, .82, 1.80)], [2, 0, 0, 1], 0),
        ('mobil_2_minibus', [(-2.6, 2.6, .95, .22), (-2.6, 2.6, .95, .36), (-2.65, 2.65, .98, 1.10), (-2.65, 2.15, .97, 1.85), (-2.6, 1.9, .90, 2.15)], [2, 0, 1, 0], 0),
        ('mobil_3_bus', [(-6.0, 6.0, 1.22, .30), (-6.0, 6.0, 1.22, .50), (-6.0, 6.0, 1.27, 1.45), (-6.0, 5.95, 1.27, 2.70), (-5.95, 5.8, 1.22, 3.35)], [2, 0, 1, 0], 0),
        ('mobil_4_pikap', [(-2.6, 2.6, .90, .25), (-2.6, 2.6, .90, .40), (-2.6, 2.6, .94, 1.00), (-.55, 1.35, .90, 1.05), (-.45, .75, .78, 1.75)], [2, 0, 0, 1], 0),
    ]
    for name, sec, ps, pt in T:
        V, F, B = _loft(sec, ps, pt)
        coll.objects.link(bpy.data.objects.new(name, _mesh(name, V, F, B, mat)))
    return len(T)


OKTA_V = np.array([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
OKTA_F = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)]


def bola(name, mat):
    """Icosahedron of radius 1: vehicle light speck."""
    p = (1 + 5 ** .5) / 2
    V = np.array([(-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p),
                  (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1)]) / math.sqrt(1 + p * p)
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    return bpy.data.objects.new(name, _mesh(name, V, F, None, mat))


def kartu_sorot(name, mat):
    V = [(0.2, -0.8, 0), (11.0, -2.6, 0), (11.0, 2.6, 0), (0.2, 0.8, 0)]
    return bpy.data.objects.new(name, _mesh(name, V, [(0, 1, 2, 3)], None, mat, uv=[(0, -1), (1, -1), (1, 1), (0, 1)]))


# ============================================================================== Geometry Nodes

def _group(name):
    t = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return t, G(t)


def _named(g, name, dt='FLOAT'):
    return g.n('GeometryNodeInputNamedAttribute', {'Name': name}, data_type=dt).outputs['Attribute']


def _store(g, geo, name, val, dt, dom='INSTANCE'):
    s = g.n('GeometryNodeStoreNamedAttribute', data_type=dt, domain=dom)
    g.put(s.inputs['Geometry'], geo); s.inputs['Name'].default_value = name; g.put(s.inputs['Value'], val)
    return s.outputs[0]


def _titik(ob, attrs):
    """Fill a point mesh with attributes {name: (type, array)}."""
    at = ob.data.attributes
    for k, (dt, a) in attrs.items():
        d = at.new(k, dt, 'POINT').data
        d.foreach_set('value' if dt in ('FLOAT', 'INT') else ('color' if dt == 'FLOAT_COLOR' else 'vector'), np.asarray(a, np.int32 if dt == 'INT' else F4).ravel())


def titik(name, n, co=None):
    me = bpy.data.meshes.new(name); me.vertices.add(n)
    me.vertices.foreach_set('co', (np.zeros((n, 3), F4) if co is None else np.asarray(co, F4)).ravel()); me.update()
    return bpy.data.objects.new(name, me)


def node_parkir(koleksi):
    """Parked cars: points with rot (radians), type, colour -> static instances."""
    t, g = _group('city_parkir'); gi = g.n('NodeGroupInput'); go = g.n('NodeGroupOutput')
    ci = g.n('GeometryNodeCollectionInfo', transform_space='ORIGINAL')
    ci.inputs[0].default_value = koleksi; ci.inputs[1].default_value = True; ci.inputs[2].default_value = True
    pts = g.n('GeometryNodeMeshToPoints', {'Mesh': gi.outputs[0]}).outputs[0]
    rt = g.n('FunctionNodeEulerToRotation', (g.comb(0.0, 0.0, _named(g, 'rot')),)).outputs[0]
    ins = g.n('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': ci.outputs[0], 'Pick Instance': True, 'Instance Index': _named(g, 'jenis', 'INT'), 'Rotation': rt})
    g.L.new(ins.outputs[0], go.inputs[0])
    return t


def node_lalin(jalur, koleksi, bola_ob, sorot_ob, cam, px):
    """Traffic: each point = one car on the lane (poly curve) numbered 'jalur' (lane).
    s = (s0 + v t) mod length; position and direction from Sample Curve, shifted 'lat' m to the right of travel. Curve radius =
    film time (s) that road appears. Light specks are enlarged with distance to the final camera (px = 4K focal pixels) so their
    diameter is never below 2 pixels (no flicker); their strength is reduced in proportion."""
    t, g = _group('city_lalin'); gi = g.n('NodeGroupInput'); go = g.n('NodeGroupOutput')
    det = g.m('DIVIDE', g.sub(g.n('GeometryNodeInputSceneTime').outputs['Frame'], 1.0), float(era.FPS))
    L = _named(g, 'panjang')
    s = g.m('FLOORED_MODULO', g.add(_named(g, 's0'), g.mul(_named(g, 'v'), det)), L)
    oi = g.n('GeometryNodeObjectInfo', transform_space='ORIGINAL'); oi.inputs[0].default_value = jalur
    sc = g.n('GeometryNodeSampleCurve', mode='LENGTH', use_all_curves=False, data_type='FLOAT')
    g.put(sc.inputs['Curves'], oi.outputs['Geometry']); g.put(sc.inputs['Value'], g.n('GeometryNodeInputRadius').outputs[0])
    g.put(sc.inputs['Length'], s); g.put(sc.inputs['Curve Index'], _named(g, 'jalur', 'INT'))
    T = g.vm('NORMALIZE', sc.outputs['Tangent']); kanan = g.vm('NORMALIZE', g.vm('CROSS_PRODUCT', T, (0, 0, 1)))
    pos = g.vm('ADD', sc.outputs['Position'], g.scale(kanan, _named(g, 'lat')))
    ada = g.mul(g.ss(g.sub(det, sc.outputs['Value']), 0.3, 1.1), g.ss(g.m('MINIMUM', s, g.sub(L, s)), 1.0, 14.0))
    besar = g.m('MAXIMUM', ada, 0.001)
    pts = g.n('GeometryNodeMeshToPoints', {'Mesh': gi.outputs[0]}).outputs[0]
    # capture all fields on the points so they can be used after the points are moved
    for nm, val, dt in (('arah', T, 'FLOAT_VECTOR'), ('besar', besar, 'FLOAT'), ('tujuan', pos, 'FLOAT_VECTOR')):
        pts = _store(g, pts, nm, val, dt, 'POINT')
    sp = g.n('GeometryNodeSetPosition', {'Geometry': pts, 'Position': _named(g, 'tujuan', 'FLOAT_VECTOR')}).outputs[0]
    ar = _named(g, 'arah', 'FLOAT_VECTOR'); bs = _named(g, 'besar'); jns = _named(g, 'jenis', 'INT')
    rot = g.n('FunctionNodeAxesToRotation', (ar, (0, 0, 1)), primary_axis='X', secondary_axis='Z').outputs[0]
    ci = g.n('GeometryNodeCollectionInfo', transform_space='ORIGINAL')
    ci.inputs[0].default_value = koleksi; ci.inputs[1].default_value = True; ci.inputs[2].default_value = True
    mob = g.n('GeometryNodeInstanceOnPoints', {'Points': sp, 'Instance': ci.outputs[0], 'Pick Instance': True, 'Instance Index': jns,
                                               'Rotation': rot, 'Scale': g.comb(bs, bs, bs)}).outputs[0]
    P = g.n('GeometryNodeInputPosition').outputs[0]
    D = g.vm('DISTANCE', P, cam); hl = _named(g, 'setengah')
    rmin = 0.5 * 2.2 / px                                                  # radius for a diameter of 2.2 px per metre of distance
    J = g.n('GeometryNodeJoinGeometry'); g.L.new(mob, J.inputs[0])
    for sg, nm, r0, warna in ((1.0, 'depan', 0.36, 'kepala'), (-1.0, 'belakang', 0.33, 'ekor')):
        r = g.m('MAXIMUM', g.mul(D, rmin), r0)
        off = g.vm('ADD', g.scale(ar, g.mul(hl, sg * 1.04)), (0, 0, 0.72))
        p2 = g.n('GeometryNodeSetPosition', {'Geometry': sp, 'Offset': off}).outputs[0]
        ob = g.n('GeometryNodeObjectInfo', transform_space='ORIGINAL'); ob.inputs[0].default_value = bola_ob; ob.inputs[1].default_value = True
        k = g.mul(g.m('POWER', g.m('DIVIDE', 1250.0, g.m('MAXIMUM', D, 700.0)), 0.8), 1.0)
        p2 = _store(g, p2, 'cahaya', g.scale(_named(g, warna, 'FLOAT_VECTOR'), k), 'FLOAT_VECTOR', 'POINT')
        p2 = _store(g, p2, 'arah', g.scale(ar, sg), 'FLOAT_VECTOR', 'POINT')
        q = g.mul(r, bs)
        ins = g.n('GeometryNodeInstanceOnPoints', {'Points': p2, 'Instance': ob.outputs['Geometry'], 'Scale': g.comb(q, q, q)}).outputs[0]
        g.L.new(ins, J.inputs[0])
    so = g.n('GeometryNodeObjectInfo', transform_space='ORIGINAL'); so.inputs[0].default_value = sorot_ob; so.inputs[1].default_value = True
    p3 = g.n('GeometryNodeSetPosition', {'Geometry': sp, 'Offset': g.vm('ADD', g.scale(ar, hl), (0, 0, 0.12))}).outputs[0]
    ins = g.n('GeometryNodeInstanceOnPoints', {'Points': p3, 'Selection': g.lt(D, 2600.0), 'Instance': so.outputs['Geometry'], 'Rotation': rot,
                                               'Scale': g.comb(bs, bs, bs)}).outputs[0]
    g.L.new(ins, J.inputs[0]); g.L.new(J.outputs[0], go.inputs[0])
    return t


def pasang(ob, tree):
    md = ob.modifiers.new('GN', 'NODES'); md.node_group = tree
    return ob
