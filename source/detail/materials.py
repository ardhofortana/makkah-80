"""Final-quality materials (stage 4) for Cycles. Called by lib.mats.M(name) when MODE is 'final':

    from detail.materials import F;  F('sand')      # -> bpy.types.Material, or None if the name is unknown

One material per name (kept in _cache and marked with property 'makkah_final'); rebuilt if it has been removed.
All textures are procedural (noise, voronoi, brick, sine waves) with Bump nodes, without true displacement and
without image files. Base colour = palette lib.mats.PALETTE (sRGB^2.2 -> linear, as in mats.py); texture variation
is kept so the average albedo stays close to the palette (the stage 3 look is locked with that palette).

Palette names (lib.mats.PALETTE)
    rock           hill rock: weathered dark-brown diorite with greenish grey patches, cracks dusty brown,
                   sand dust on flat surfaces (world normal), 2-3 m bump relief for distant hills
    sand           open-ground soil 630 to the 16th century: trodden compact sand, fine mixed gravel (dark, light, reddish),
                   footprint dents through bump, fine grain
    stone_dark     dark grey local stone walls with mud mortar (irregular stones, partly Shumaysi)
    stone_yellow   yellow-reddish Shumaysi stone, dressed blocks (ashlar)
    plaster        bone-white to cream plaster/lime: mottled, dirt running down, dirty wall feet, a little
                   fallen plaster showing stone/mud, paler top surfaces
    mud            mud walls: mud plaster with straw, partly eroded to show mud brick; flat
                   roofs: sun-baked pale mud with shrinkage cracks
    wood           rough weathered wood (date palm, acacia): lengthwise grain, grain cracks, silver-grey where weathered
    marble         white marble with thin grey veins, half polished (roughness 0.2-0.35)
    dome_white     dome lime plaster: slightly dull white, light dirt
    saudi_stone    cream-grey artificial stone: 1.2 x 0.6 m panels with fine grout, variation per panel
    modern         cream-grey modern concrete/plaster facade, faint run-off stains
    modern_dark    dark glass/metal: panels with aluminium frames (1.5 x 3.5 m), slightly blurred reflections
    asphalt        asphalt: fine aggregate, darker/lighter patches
    kiswah_stripe  Yemeni striped cloth: horizontal red-brown, faint cream and dark brown stripes; cloth from 0.9 m
                   rolls sewn together (stripe phase shifts per roll), weave and fabric sheen
    kiswah_white   undyed white cloth (linen/cotton), slightly warm; weave, faint thick threads, sheen
    kiswah_red     red brocade with a faint diamond pattern (only a sheen difference, abstract)
    kiswah_black   black silk, silk sheen, fine diagonal twill (no letter-like patterns)
    gold           gold (metal): diamond lattice + circles + raised dots, slightly dull grooves. Purely geometric
                   ornament, never letter-shaped
    kaaba_stone    Ka'bah stone: layered blocks of grey granitic stone (course height 0.46 m), thin grout
    crowd_white    ihram/white cotton cloth: white-cream variation per figure, fabric sheen, dusty hem
    crowd_mixed    mixed 7th-century dress: cream-beige-brown wool/camel hair, indigo, red ochre, yellow ochre,
                   grey; ±12% of figures wear red-yellow striped cloth (horizontal stripes). Colour chosen per figure
    crowd_dark     dark cloth (black goat hair, charcoal, dark brown, dark indigo) per figure
    pigeon         bluish grey pigeon, feather speckles, variation per bird; optional attribute 'bulu' (feathers, see below)
    lamp_warm      warm lamp, emission 6 (same emission strength semantics as the palette)
    lamp_green     green lamp, emission 8
    water          dark water, fine ripples, roughness 0.08

Extra names (can be called directly through F)
    packed_earth   compact soil of lanes and house floors: browner and flatter than 'sand', a little gravel
    gravel         denser and larger gravel, brownish grey
    mudbrick       exposed sun-dried mud brick (±90% of bricks visible), straw, eroded brick edges, mud mortar
    dry_stone      dry stone wall without mortar: dark, deep gaps
    palm_wood      date palm trunk: coarse lengthwise fibre and old frond-base rings every ±12 cm
    palm_frond     dry date palm fronds/leaves (roofs, fences): elongated leaflets, straw brown to grey
    teak           teak (Umayyad, rawashin): fine grain, warm brown; some objects weathered grey or
                   with peeling faded green paint (chosen per object)
    rope           date palm fibre rope: diagonal twist, straw brown
    linen          undyed linen: warm white, weave and thick-thin threads, sheen
    wool           undyed wool: cream to brown per object, fuzzy sheen

Conventions for other modules
    - Texture coordinates = the object's LOCAL coordinates (metres), so patterns follow moving/scaled objects. Patterns are shifted
      per object/instance with Object Info -> Random (and Random Per Island for joined architecture), so
      identical instances do not look like twins.
    - 'col_var' (float 0-1, optional): mesh point/face attribute OR Geometry Nodes instance attribute. If present and > 0,
      it replaces Object Info -> Random as the per-instance colour selector (crowd_*, linen, wool, teak, pigeon,
      palm_frond). Value 0 or absent -> Random. Use values in (0, 1], for example 0.001 + 0.998 * random.
    - Dirt at wall feet / cloth hems uses the object's local Z (object origin at the base, greybox rule).
    - Walls: stone/brick patterns are mapped with (u, v) = (horizontal distance along the wall, local Z) from the object
      normal, so they work for walls of any direction without UVs; flat faces (|nz| > 0.7) use local (x, y).
    - KISWAH: the 'kiswah_stripe' stripes are HORIZONTAL, following coordinate V. If the mesh has a non-zero active UV map,
      UVs in METRES are used: U = distance around the Ka'bah (m), V = cloth height (m, upward). Without UVs,
      (wall u, object local Z) is used. For simulated (deforming) cloth make metre UVs so the stripes do not
      swim. Cloth rolls are 0.9 m (V), continuous around the perimeter; the stripe pattern repeats per roll. Other cloth (kiswah_white/red/black,
      linen, wool, crowd_*) uses the same UV/object rules for the weave.
    - Wood/frond/rope grain follows the object's local Z axis. For horizontal beams give the object property
      ob['serat'] = (1, 0, 0) (or instance attribute 'serat' [grain], grain direction vector in local coordinates).
    - 'pigeon': optional colour attribute 'bulu' (FLOAT_COLOR/BYTE_COLOR on points or corners): R = head and neck
      (darker + faint green-purple sheen via thin film), G = black wing bars and tail tip band,
      B = pink legs. Without the attribute: uniform bluish grey body.
    - 'gold' uses wall (u, v) with 0.25 m ornament cells.
"""
import math

import bpy

from lib.mats import PALETTE

VERSION = 1
_cache = {}
TAU = 2.0 * math.pi


def lin(c):
    """sRGB (as in the palette) -> linear, same as lib.mats."""
    return tuple(x ** 2.2 for x in c)


def pal(name):
    return lin(PALETTE[name][0])


# ----------------------------------------------------------------------------- node builder

class _T:
    """Small helper for wiring material nodes."""

    def __init__(self, m):
        self.mat = m
        self.nt = m.node_tree
        self.nt.nodes.clear()
        self.L = self.nt.links
        self._c = {}

    # basics
    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
            return
        if sock.type == 'RGBA':
            v = tuple(v) + (1.0,) if len(v) == 3 else tuple(v)
        elif sock.type == 'VECTOR' and isinstance(v, (int, float)):
            v = (v, v, v)
        sock.default_value = v

    def node(self, typ, ins=None, **props):
        n = self.nt.nodes.new(typ)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (ins or {}).items():
            self.put(n.inputs[k], v)
        return n

    # maths
    def m(self, op, a, b=0.0, c=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a); self.put(n.inputs[1], b)
        if c is not None:
            self.put(n.inputs[2], c)
        return n.outputs[0]

    def add(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.m('ADD', out, x)
        return out

    def mul(self, a, b):
        return self.m('MULTIPLY', a, b)

    def mad(self, a, k, c):
        """a * k + c"""
        return self.m('MULTIPLY_ADD', a, k, c)

    def v(self, op, a, b=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs[3], scale)
        return n.outputs[1] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs[0]

    def sep(self, vec):
        n = self.node('ShaderNodeSeparateXYZ'); self.put(n.inputs[0], vec)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z=0.0):
        n = self.node('ShaderNodeCombineXYZ')
        self.put(n.inputs[0], x); self.put(n.inputs[1], y); self.put(n.inputs[2], z)
        return n.outputs[0]

    def mr(self, val, a, b, c=0.0, d=1.0, smooth=False, clamp=True):
        """Map range a..b -> c..d (a > b allowed, reversed)."""
        n = self.node('ShaderNodeMapRange', clamp=clamp, interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR')
        self.put(n.inputs[0], val)
        for i, x in zip((1, 2, 3, 4), (a, b, c, d)):
            self.put(n.inputs[i], x)
        return n.outputs[0]

    def ss(self, val, a, b):
        """smoothstep from a (0) to b (1)."""
        return self.mr(val, a, b, smooth=True)

    def mix(self, fac, a, b, blend='MIX'):
        n = self.node('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True)
        self.put(n.inputs[0], fac); self.put(n.inputs[6], a); self.put(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        self.put(n.inputs[0], fac); self.put(n.inputs[2], a); self.put(n.inputs[3], b)
        return n.outputs[0]

    def mixv(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='VECTOR', clamp_factor=True)
        self.put(n.inputs[0], fac); self.put(n.inputs[4], a); self.put(n.inputs[5], b)
        return n.outputs[1]

    def cmul(self, col, f):
        return self.v('MULTIPLY', col, f)

    def ramp(self, fac, stops, interp='LINEAR'):
        n = self.node('ShaderNodeValToRGB'); self.put(n.inputs[0], fac)
        cr = n.color_ramp; cr.interpolation = interp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position = stops[0][0]; cr.elements[0].color = tuple(stops[0][1]) + (1.0,)
        for p, c in stops[1:]:
            e = cr.elements.new(p); e.color = tuple(c) + (1.0,)
        return n.outputs[0]

    # textures
    def noise(self, vec, scale, detail=2.0, rough=0.5, dist=0.0, dims='3D', lac=2.0):
        n = self.node('ShaderNodeTexNoise', noise_dimensions=dims)
        self.put(n.inputs['Vector'], vec)
        self.put(n.inputs['Scale'], scale); self.put(n.inputs['Detail'], detail)
        self.put(n.inputs['Roughness'], rough); self.put(n.inputs['Distortion'], dist)
        self.put(n.inputs['Lacunarity'], lac)
        return n

    def vor(self, vec, scale, feature='F1', dims='3D', rand=1.0):
        n = self.node('ShaderNodeTexVoronoi', voronoi_dimensions=dims, feature=feature)
        self.put(n.inputs['Vector'], vec); self.put(n.inputs['Scale'], scale)
        self.put(n.inputs['Randomness'], rand)
        return n

    def white(self, vec):
        n = self.node('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); self.put(n.inputs['Vector'], vec)
        return n

    def brick(self, vec, w, h, mortar, c1, c2, cm, smooth=0.2, bias=0.0, offset=0.5):
        n = self.node('ShaderNodeTexBrick', offset=offset, offset_frequency=2, squash=1.0, squash_frequency=2)
        self.put(n.inputs['Vector'], vec)
        for k, val in (('Color1', c1), ('Color2', c2), ('Mortar', cm), ('Scale', 1.0), ('Mortar Size', mortar),
                       ('Mortar Smooth', smooth), ('Bias', bias), ('Brick Width', w), ('Row Height', h)):
            self.put(n.inputs[k], val)
        return n

    def bump(self, h, dist=1.0, strength=1.0, normal=None):
        n = self.node('ShaderNodeBump')
        self.put(n.inputs['Height'], h); self.put(n.inputs['Distance'], dist)
        self.put(n.inputs['Strength'], strength); self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    # shared inputs (once per material)
    def _once(self, key, fn):
        if key not in self._c:
            self._c[key] = fn()
        return self._c[key]

    def tc(self):
        return self._once('tc', lambda: self.node('ShaderNodeTexCoord'))

    def P(self):
        """Object local coordinates (metres)."""
        return self.tc().outputs['Object']

    def Nobj(self):
        """Normal in object space."""
        return self.tc().outputs['Normal']

    def geo(self):
        return self._once('geo', lambda: self.node('ShaderNodeNewGeometry'))

    def Nw(self):
        return self.geo().outputs['Normal']

    def Pw(self):
        return self.geo().outputs['Position']

    def rnd(self):
        return self._once('obi', lambda: self.node('ShaderNodeObjectInfo')).outputs['Random']

    def isl(self):
        return self.geo().outputs['Random Per Island']

    def var(self):
        """Per-instance variation selector 0-1: attribute 'col_var' (> 0) if present, otherwise Object Info Random."""
        def mk():
            ag = self.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='col_var').outputs['Factor']
            ai = self.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='col_var').outputs['Factor']
            cv = self.add(ag, ai)
            has = self.m('GREATER_THAN', cv, 1e-4)
            return self.mixf(has, self.rnd(), self.m('FRACT', cv))
        return self._once('var', mk)

    def jit(self, P, amt=37.0, island=False):
        """Shift coordinates per object/instance (and per mesh island) so patterns are not identical."""
        r = self.rnd()
        if island:
            r = self.add(r, self.mul(self.isl(), 0.731))
        off = self.v('MULTIPLY', self.comb(r, self.m('FRACT', self.mul(r, 7.31)), self.m('FRACT', self.mul(r, 3.17))),
                     (amt, amt * 1.37, amt * 0.71))
        return self.v('ADD', P, off)

    def wall_uv(self, P, N=None):
        """(u, v, 0): u = horizontal distance along the wall, v = Z; flat faces -> (x, y)."""
        N = N if N is not None else self.Nobj()
        nx, ny, nz = self.sep(N)
        t = self.v('NORMALIZE', self.comb(self.mul(ny, -1.0), nx, 0.0))
        u = self.v('DOT_PRODUCT', P, t)
        px, py, pz = self.sep(P)
        flat = self.m('GREATER_THAN', self.m('ABSOLUTE', nz), 0.7)
        return self.comb(self.mixf(flat, u, px), self.mixf(flat, pz, py), 0.0)

    def has_uv(self):
        def mk():
            uv = self.node('ShaderNodeUVMap').outputs['UV']
            return uv, self.m('GREATER_THAN', self.v('LENGTH', uv), 1e-6)
        return self._once('uv', mk)

    def cloth_uv(self):
        """Active UV (metres) if present, otherwise (wall u, local Z)."""
        def mk():
            uv, has = self.has_uv()
            return self.mixv(has, self.wall_uv(self.P()), uv)
        return self._once('cuv', mk)

    def fiber(self, P, along, across):
        """Anisotropic coordinates: scale 'along' in the grain direction, 'across' transverse.
        Grain direction = object property / instance attribute 'serat' (grain), default local Z."""
        a = self.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='serat').outputs['Vector']
        ai = self.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='serat').outputs['Vector']
        d0 = self.v('ADD', a, ai)
        has = self.m('GREATER_THAN', self.v('LENGTH', d0), 1e-3)
        d = self.v('NORMALIZE', self.mixv(has, (0.0, 0.0, 1.0), d0))
        al = self.v('DOT_PRODUCT', P, d)
        cross = self.v('SUBTRACT', P, self.v('SCALE', d, scale=al))
        q = self.v('ADD', self.v('SCALE', cross, scale=across), self.v('SCALE', d, scale=self.mul(al, along)))
        return q, al

    def near(self, d0, d1):
        """1 near the camera -> 0 far (view distance d0..d1 m): fades detail below pixel size (moire).
        Argument order is free: the smaller distance is always taken as the near side."""
        d0, d1 = min(d0, d1), max(d0, d1)
        cam = self._once('cam', lambda: self.node('ShaderNodeCameraData'))
        return self.ss(cam.outputs['View Distance'], d1, d0)

    def tint(self, c, k=0.5):
        """Fabric sheen tint: colour c normalised to its largest channel, mixed with white (k = colour fraction)."""
        r, g, b = self.sep(c)
        mx = self.m('MAXIMUM', self.m('MAXIMUM', r, g), self.m('MAXIMUM', b, 1e-4))
        return self.mix(k, (1.0, 1.0, 1.0), self.v('DIVIDE', c, mx))

    def ground_fac(self, P, h=0.6, nz=None):
        """1 at the object's foot (local Z 0) -> 0 at height h (with a wavy edge)."""
        _, _, pz = self.sep(P)
        if nz is not None:
            pz = self.add(pz, self.mul(self.m('SUBTRACT', nz, 0.5), h * 0.6))
        return self.ss(pz, h, 0.0)

    def out(self, base, rough, normal=None, metal=0.0, spec=0.5, sheen=0.0, sheen_r=0.5, sheen_tint=None,
            emit=None, emit_s=0.0, coat=0.0, film=None, ior=1.5):
        b = self.node('ShaderNodeBsdfPrincipled')
        self.put(b.inputs['Base Color'], base); self.put(b.inputs['Roughness'], rough)
        self.put(b.inputs['Metallic'], metal); self.put(b.inputs['Specular IOR Level'], spec)
        self.put(b.inputs['IOR'], ior)
        if normal is not None:
            self.put(b.inputs['Normal'], normal)
        if sheen:
            self.put(b.inputs['Sheen Weight'], sheen); self.put(b.inputs['Sheen Roughness'], sheen_r)
            self.put(b.inputs['Sheen Tint'], sheen_tint or (1.0, 1.0, 1.0))
        if emit is not None:
            self.put(b.inputs['Emission Color'], emit); self.put(b.inputs['Emission Strength'], emit_s)
        if coat:
            self.put(b.inputs['Coat Weight'], coat)
        if film is not None:
            self.put(b.inputs['Thin Film Thickness'], film)
        o = self.node('ShaderNodeOutputMaterial', target='ALL')
        self.L.new(b.outputs[0], o.inputs['Surface'])
        return b


# ----------------------------------------------------------------------------- ground

def _ground(t, base, warm, peb_den, peb_scale, peb_size, foot, rough, grain_amp=1.0, und=0.02):
    """Sand/compact soil/gravel. 2D in local XY (flat floor)."""
    P = t.P()
    Pj = t.jit(P, 41.0)
    a_f = t.noise(Pj, 0.13, detail=3, rough=0.55, dims='2D').outputs[0]     # patches ±8 m (colour only)
    n_t = t.noise(Pj, 0.55, detail=1, rough=0.5, dims='2D').outputs[0]
    trod = t.ss(n_t, 0.42, 0.66)                                             # more frequently trodden parts
    # gravel: voronoi cells, only some cells hold a stone
    vg = t.vor(Pj, peb_scale, 'F1', dims='2D')
    cr, cg, cb = t.sep(vg.outputs['Color'])
    rad = t.mad(cg, peb_size * 0.8, peb_size * 0.45)                         # radius in cell units
    q = t.m('DIVIDE', vg.outputs['Distance'], rad)
    dome = t.m('SQRT', t.m('MAXIMUM', t.m('SUBTRACT', 1.0, t.mul(q, q)), 0.0))
    present = t.m('LESS_THAN', cr, peb_den)
    peb = t.mul(dome, present)
    pm = t.ss(peb, 0.05, 0.3)
    # fine grain and footprints
    nF = t.noise(P, 260.0, detail=1, rough=0.6, dims='2D').outputs[0]
    Pf = t.v('MULTIPLY', P, (1.0, 2.3, 1.0))
    vf = t.vor(Pf, 2.3, 'F1', dims='2D', rand=0.85)
    dimple = t.mul(t.ss(vf.outputs['Distance'], 0.30, 0.06), t.mad(trod, 0.8, 0.2))
    h = t.add(t.mul(peb, t.mul(rad, 0.55 / peb_scale)),
              t.mul(t.m('SUBTRACT', nF, 0.5), 0.0022 * grain_amp),
              t.mul(dimple, -0.011 * foot),
              t.mul(t.m('SUBTRACT', n_t, 0.5), und))
    nrm = t.bump(h, 1.0)
    # albedo
    c = t.mix(t.ss(a_f, 0.5, 0.8), lin(base), lin(warm))
    c = t.cmul(c, t.mad(a_f, 0.26, 0.87))
    c = t.cmul(c, t.mad(trod, -0.07, 1.0))
    c = t.cmul(c, t.mad(nF, 0.22, 0.89))
    pc = t.ramp(cb, [(0.0, lin((0.29, 0.27, 0.25))), (0.40, lin((0.42, 0.39, 0.35))),
                     (0.70, lin((0.55, 0.51, 0.45))), (0.88, lin((0.47, 0.35, 0.27)))], 'CONSTANT')
    pc = t.cmul(pc, t.mad(nF, 0.3, 0.85))
    pc = t.mix(0.25, pc, c)                                                  # dusty gravel
    c = t.mix(pm, c, pc)
    r = t.mixf(pm, t.mad(trod, -0.06, rough), 0.72)
    t.out(c, r, nrm, spec=0.4)


def m_sand(t):
    _ground(t, PALETTE['sand'][0], (0.57, 0.44, 0.31), peb_den=0.20, peb_scale=26.0, peb_size=0.36, foot=1.0,
            rough=0.95)


def m_packed_earth(t):
    _ground(t, (0.50, 0.41, 0.30), (0.53, 0.40, 0.28), peb_den=0.08, peb_scale=30.0, peb_size=0.33, foot=0.6,
            rough=0.92, grain_amp=0.7, und=0.012)


def m_gravel(t):
    _ground(t, (0.49, 0.44, 0.38), (0.52, 0.44, 0.35), peb_den=0.70, peb_scale=17.0, peb_size=0.42, foot=0.25,
            rough=0.9, grain_amp=1.2)


# ----------------------------------------------------------------------------- hill rock

def m_rock(t):
    P = t.jit(t.P(), 53.0, island=True)
    a = t.noise(P, 0.022, detail=3, rough=0.55).outputs[0]                   # patches ±45 m (colour only)
    b = t.noise(P, 0.38, detail=4, rough=0.62).outputs[0]                    # relief ±2.5 m
    nc = t.noise(P, 1.1, detail=3, rough=0.6).outputs[0]                     # cracks = noise contour lines (cheap)
    nF = t.noise(P, 9.0, detail=2, rough=0.6).outputs[0]
    crack = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', nc, 0.5)), 0.008, 0.0), t.ss(b, 0.38, 0.6))
    _, _, nz = t.sep(t.Nw())
    flat = t.mul(t.ss(nz, 0.74, 0.94), t.mad(a, 0.7, 0.3))
    c = t.ramp(b, [(0.30, lin((0.17, 0.17, 0.16))), (0.46, lin((0.26, 0.27, 0.245))),
                   (0.58, lin((0.32, 0.28, 0.23))), (0.72, lin((0.37, 0.31, 0.25)))])
    c = t.mix(t.ss(a, 0.35, 0.7), t.cmul(c, 0.92), t.cmul(c, 1.08))         # brown weathered vs fresh
    c = t.cmul(c, t.mad(nF, 0.4, 0.8))
    c = t.mix(t.mul(crack, 0.6), c, lin((0.40, 0.32, 0.23)))                # brown dust in the gaps
    c = t.mix(t.mul(flat, 0.6), c, lin((0.46, 0.37, 0.28)))                # sand dust on flat surfaces
    h = t.add(t.mul(b, 0.9), t.mul(nF, 0.03), t.mul(crack, -0.04))
    nrm = t.bump(h, 1.0)
    r = t.mixf(flat, t.mad(nF, 0.1, 0.84), 0.95)
    t.out(c, r, nrm, spec=0.45)

def _mud(t, cover, brick_c=(0.50, 0.41, 0.30), brick_c2=(0.39, 0.315, 0.235)):
    """Mud: cover = plaster threshold (the higher, the more brick shows)."""
    P0 = t.P()
    P = t.jit(P0, 29.0, island=True)
    _, _, nz = t.sep(t.Nobj())
    top = t.ss(t.m('ABSOLUTE', nz), 0.6, 0.85)
    e = t.noise(P, 0.9, detail=3, rough=0.6).outputs[0]                      # plaster erosion, large patches
    nM = t.noise(P, 3.5, detail=3, rough=0.6).outputs[0]                     # hand smears, brick surface
    uv = t.wall_uv(P)
    uv = t.v('ADD', uv, t.v('MULTIPLY', t.comb(t.m('SUBTRACT', nM, 0.5), t.m('SUBTRACT', e, 0.5), 0.0),
                            (0.05, 0.05, 0.0)))                              # wavy courses, eroded edges
    br = t.brick(uv, 0.36, 0.115, 0.024, lin(brick_c), lin(brick_c2), lin((0.40, 0.32, 0.24)), smooth=0.9, bias=0.0)
    gf = t.ground_fac(P0, 0.55, e)
    expose = t.ss(e, cover + 0.05, cover - 0.05)
    expose = t.mul(t.m('MAXIMUM', expose, t.mul(gf, 0.6)), t.m('SUBTRACT', 1.0, top))
    nS = t.noise(P, 20.0, detail=1, rough=0.5).outputs[0]
    straw = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', nS, 0.5)), 0.016, 0.005), t.ss(nM, 0.5, 0.62))
    vc = t.vor(uv, 2.6, 'DISTANCE_TO_EDGE', dims='2D')
    crack = t.mul(t.ss(vc.outputs['Distance'], 0.035, 0.0), t.mad(top, 0.7, 0.25))
    crack = t.mul(crack, t.ss(e, 0.25, 0.55))
    mortar = t.ss(br.outputs['Factor'], 0.2, 0.8)
    plaster = t.mix(t.ss(t.add(e, t.mul(nM, 0.5)), 0.55, 1.05), pal('mud'), lin((0.54, 0.45, 0.34)))
    plaster = t.mix(top, plaster, lin((0.53, 0.44, 0.33)))
    plaster = t.cmul(plaster, t.mad(nM, 0.3, 0.85))
    bc = t.cmul(br.outputs['Color'], t.mad(nM, 0.36, 0.82))
    c = t.mix(expose, plaster, bc)
    c = t.mix(t.mul(straw, 0.75), c, lin((0.66, 0.56, 0.37)))
    c = t.cmul(c, t.mad(crack, -0.45, 1.0))
    c = t.mix(t.mul(gf, 0.45), c, t.cmul(c, lin((0.62, 0.58, 0.55))))
    h = t.add(t.mul(expose, t.add(t.mul(mortar, -0.016), -0.008)),
              t.mul(e, 0.012), t.mul(nM, 0.007), t.mul(crack, -0.004))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(expose, 0.93, 0.96), nrm, spec=0.4)


def m_mud(t):
    _mud(t, 0.43)


def m_mudbrick(t):
    _mud(t, 0.68)


def _stone_wall(t, gap_c, gap_w, gap_d, base_scale=1.0):
    """Irregular stone wall: anisotropic voronoi on wall (u, v)."""
    P0 = t.P()
    P = t.jit(P0, 23.0, island=True)
    uv = t.v('MULTIPLY', t.wall_uv(P), (3.0 * base_scale, 4.6 * base_scale, 1.0))
    nw = t.noise(uv, 0.9, detail=1, rough=0.5, dims='2D')
    uv = t.v('ADD', uv, t.v('SCALE', t.v('SUBTRACT', nw.outputs[1], 0.5), scale=0.55))   # irregular stones
    v1 = t.vor(uv, 1.0, 'F1', dims='2D')
    v2 = t.vor(uv, 1.0, 'DISTANCE_TO_EDGE', dims='2D')
    e = v2.outputs['Distance']
    nS = t.noise(P, 7.0, detail=3, rough=0.65).outputs[0]
    gw = t.mul(t.mad(nw.outputs[0], 1.2, 0.4), gap_w)                       # varying joint width
    joint = t.ss(e, gw, t.mul(gw, 0.3))
    joint = t.m('MAXIMUM', joint, t.ss(v1.outputs['Distance'], 0.40, 0.52))  # rounded stone corners
    bulge = t.ss(e, 0.0, 0.14)
    cr, cg, _ = t.sep(v1.outputs['Color'])
    sc = t.ramp(cr, [(0.0, lin((0.20, 0.19, 0.18))), (0.30, pal('stone_dark')), (0.62, lin((0.28, 0.27, 0.25))),
                     (0.86, lin((0.26, 0.26, 0.24))), (0.95, lin((0.40, 0.33, 0.25)))], 'CONSTANT')
    sc = t.cmul(sc, t.mad(cg, 0.24, 0.88))
    sc = t.cmul(sc, t.mad(nS, 0.5, 0.75))
    sc = t.mix(t.mul(t.ss(nS, 0.45, 0.3), 0.5), sc, lin((0.36, 0.30, 0.23)))   # dust in the stone hollows
    c = t.mix(joint, sc, lin(gap_c))
    gf = t.ground_fac(P0, 0.5, nS)
    c = t.mix(t.mul(gf, 0.4), c, t.cmul(c, lin((0.75, 0.68, 0.60))))
    h = t.add(t.mul(bulge, 0.02), t.mul(nS, 0.018), t.mul(joint, -gap_d))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(joint, 0.86, 0.95), nrm, spec=0.45)


def m_stone_dark(t):
    _stone_wall(t, (0.30, 0.25, 0.19), 0.07, 0.025)


def m_dry_stone(t):
    _stone_wall(t, (0.08, 0.07, 0.06), 0.055, 0.05, base_scale=0.9)


def _plaster(t, base, dirt=1.0, streak=1.0, spall=1.0, rough=0.88):
    P0 = t.P()
    P = t.jit(P0, 31.0, island=True)
    _, _, nz = t.sep(t.Nobj())
    up = t.ss(nz, 0.6, 0.9)
    vert = t.m('SUBTRACT', 1.0, t.ss(t.m('ABSOLUTE', nz), 0.5, 0.8))
    a = t.noise(P, 0.5, detail=3, rough=0.6).outputs[0]                      # large mottling
    Ps = t.v('MULTIPLY', P, (1.0, 1.0, 0.08))
    n2 = t.noise(Ps, 3.0, detail=3, rough=0.55).outputs[0]                   # run-off stains (elongated in Z)
    streaks = t.mul(t.mul(t.mul(t.ss(n2, 0.52, 0.72), vert), streak), t.ss(a, 0.35, 0.6))
    gf = t.mul(t.ground_fac(P0, 0.9, a), dirt)
    sp = t.mul(t.ss(a, 0.75, 0.79), spall)                                   # fallen plaster (mottling peaks)
    nf = t.noise(P, 80.0, detail=1, rough=0.6).outputs[0]
    c = t.cmul(lin(base), t.mad(a, 0.14, 0.98))
    c = t.mix(t.mul(t.ss(n2, 0.35, 0.65), 0.5), c, t.cmul(c, lin((1.0, 0.96, 0.90))))
    c = t.mix(t.mul(streaks, 0.45), c, t.cmul(c, lin((0.80, 0.77, 0.73))))
    c = t.mix(t.mul(up, 0.5), c, t.cmul(c, 1.06))
    c = t.mix(t.mul(gf, 0.6), c, t.cmul(c, lin((0.72, 0.64, 0.55))))
    c = t.mix(sp, c, lin((0.42, 0.35, 0.27)))
    c = t.cmul(c, t.mad(nf, 0.06, 0.97))
    h = t.add(t.mul(a, 0.004), t.mul(nf, 0.0008), t.mul(sp, -0.01))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(sp, rough, 0.95), nrm, spec=0.45)


def m_plaster(t):
    _plaster(t, PALETTE['plaster'][0])


def m_lime_plaster(t):
    _plaster(t, (0.83, 0.80, 0.73), dirt=0.8, streak=0.8, spall=0.7, rough=0.86)


def m_dome_white(t):
    _plaster(t, PALETTE['dome_white'][0], dirt=0.25, streak=0.5, spall=0.0, rough=0.72)


def m_modern(t):
    _plaster(t, PALETTE['modern'][0], dirt=0.35, streak=0.6, spall=0.0, rough=0.75)


def _ashlar(t, c1, c2, cm, w=0.8, hgt=0.46, speck=0.0, rough=0.85, mortar=0.012, dirt=0.4):
    """Coursed dressed blocks (Ka'bah, Shumaysi, Saudi stone)."""
    P0 = t.P()
    P = t.jit(P0, 19.0, island=True)
    uv = t.wall_uv(P)
    br = t.brick(uv, w, hgt, mortar, lin(c1), lin(c2), lin(cm), smooth=0.25, bias=0.0)
    n1 = t.noise(P, 1.6, detail=3, rough=0.6).outputs[0]
    c = t.cmul(br.outputs['Color'], t.mad(n1, 0.2, 0.9))
    hs = 0.0
    if speck:
        ns = t.noise(P, 140.0, detail=1, rough=0.5).outputs[0]
        dk = t.ss(ns, 0.42, 0.32); lt = t.ss(ns, 0.62, 0.72)
        c = t.mix(t.mul(dk, speck), c, t.cmul(c, 0.45))
        c = t.mix(t.mul(lt, speck * 0.6), c, t.cmul(c, 1.5))
        hs = t.mul(ns, 0.0004)
    gf = t.ground_fac(P0, 0.6, n1)
    c = t.mix(t.mul(gf, dirt), c, t.cmul(c, lin((0.78, 0.72, 0.66))))
    mor = t.ss(br.outputs['Factor'], 0.1, 0.9)
    h = t.add(t.mul(mor, -0.006), t.mul(n1, 0.003), hs)
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(mor, rough, 0.93), nrm, spec=0.45)


def m_kaaba_stone(t):
    _ashlar(t, (0.32, 0.31, 0.29), (0.27, 0.26, 0.245), (0.36, 0.34, 0.31), w=0.85, hgt=0.46, speck=0.7, rough=0.82)


def m_stone_yellow(t):
    _ashlar(t, (0.61, 0.50, 0.34), (0.54, 0.44, 0.31), (0.62, 0.55, 0.44), w=0.55, hgt=0.32, rough=0.85)


def m_saudi_stone(t):
    _ashlar(t, (0.76, 0.72, 0.64), (0.71, 0.67, 0.60), (0.58, 0.55, 0.50), w=1.2, hgt=0.6, mortar=0.006,
            rough=0.68, dirt=0.25)


def m_marble(t):
    P = t.jit(t.P(), 17.0, island=True)
    n = t.noise(P, 0.9, detail=4, rough=0.55, dist=1.6)
    a = n.outputs[0]
    _, g, _ = t.sep(n.outputs[1])
    vein = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', a, 0.5)), 0.018, 0.003)
    c = t.cmul(pal('marble'), t.mad(g, 0.08, 0.96))
    c = t.mix(t.mul(vein, 0.55), c, lin((0.55, 0.56, 0.57)))
    nr = t.noise(P, 3.0, detail=2, rough=0.5).outputs[0]
    r = t.mad(nr, 0.14, 0.2)
    nrm = t.bump(t.mul(nr, 0.0006), 1.0)
    t.out(c, r, nrm, spec=0.5)


def m_modern_dark(t):
    P = t.P()
    uv = t.wall_uv(P)
    u, v, _ = t.sep(uv)
    fu = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, 1.5)), 0.5))
    fv = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, 3.5)), 0.5))
    mull = t.m('MAXIMUM', t.ss(fu, 0.47, 0.485), t.ss(fv, 0.485, 0.493))
    cell = t.comb(t.m('FLOOR', t.m('DIVIDE', u, 1.5)), t.m('FLOOR', t.m('DIVIDE', v, 3.5)), t.rnd())
    w = t.white(cell).outputs['Value']
    c = t.cmul(pal('modern_dark'), t.mad(w, 0.25, 0.85))
    c = t.mix(mull, c, lin((0.50, 0.50, 0.52)))
    t.out(c, t.mixf(mull, t.mad(w, 0.12, 0.3), 0.45), None, metal=t.mul(mull, 0.7), spec=0.5)


def m_asphalt(t):
    P = t.P()
    na = t.noise(P, 0.25, detail=3, rough=0.55).outputs[0]
    nf = t.noise(P, 150.0, detail=1, rough=0.5).outputs[0]
    c = t.cmul(pal('asphalt'), t.mad(na, 0.35, 0.83))
    c = t.mix(t.ss(nf, 0.66, 0.74), c, lin((0.30, 0.29, 0.27)))
    nrm = t.bump(t.mul(nf, 0.002), 1.0)
    t.out(c, t.mad(na, 0.08, 0.86), nrm, spec=0.45)


def m_water(t):
    P = t.P()
    n = t.noise(P, 2.5, detail=3, rough=0.5).outputs[0]
    nrm = t.bump(t.mul(n, 0.004), 1.0)
    t.out(pal('water'), 0.08, nrm, spec=0.5, ior=1.33)


# ----------------------------------------------------------------------------- wood and fibre

def _wood(t, base, grey, rough, ring=0.0, along=1.5, across=40.0, crack=1.0):
    P = t.jit(t.P(), 13.0, island=True)
    q, al = t.fiber(P, along, across)
    f = t.noise(q, 1.0, detail=4, rough=0.62).outputs[0]
    cracks = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', f, 0.5)), 0.010, 0.003), crack)   # grain cracks (contour lines)
    nw = t.noise(P, 1.2, detail=2, rough=0.5).outputs[0]
    wv = t.mul(t.ss(t.add(nw, t.mul(t.rnd(), 0.3)), 0.55, 0.95), 0.8)      # silver-grey weathering
    c = t.mix(wv, lin(base), lin(grey))
    c = t.cmul(c, t.mad(f, 0.45, 0.78))
    c = t.cmul(c, t.mad(cracks, -0.6, 1.0))
    h = t.add(t.mul(f, 0.004), t.mul(cracks, -0.003))
    if ring:
        rg = t.m('ABSOLUTE', t.m('SINE', t.add(t.mul(al, TAU / ring), t.mul(nw, 2.0))))
        rgm = t.ss(rg, 0.2, 0.0)
        c = t.cmul(c, t.mad(rgm, -0.18, 1.0))
        h = t.add(h, t.mul(rgm, -0.006))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mad(f, 0.08, rough), nrm, spec=0.4)


def m_wood(t):
    _wood(t, (0.30, 0.23, 0.17), (0.34, 0.32, 0.29), 0.82)


def m_palm_wood(t):
    _wood(t, (0.34, 0.26, 0.18), (0.37, 0.34, 0.30), 0.9, ring=0.12, along=2.0, across=55.0, crack=0.6)


def m_teak(t):
    P = t.jit(t.P(), 11.0, island=True)
    q, al = t.fiber(P, 0.8, 26.0)
    f = t.noise(q, 1.0, detail=3, rough=0.6).outputs[0]
    grain = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', f, 0.5)), 0.04, 0.0)        # grain lines
    var = t.var()
    weath = t.m('GREATER_THAN', var, 0.62)                                   # ±38% of objects weathered grey
    paint = t.m('LESS_THAN', var, 0.2)                                       # ±20% faded green paint
    np_ = t.noise(P, 4.0, detail=2, rough=0.6).outputs[0]
    pm = t.mul(paint, t.ss(np_, 0.38, 0.46))                                 # peeling paint
    c = t.cmul(lin((0.45, 0.30, 0.18)), t.mad(f, 0.3, 0.85))
    c = t.cmul(c, t.mad(grain, -0.25, 1.0))
    c = t.mix(t.mul(weath, t.mad(np_, 0.4, 0.4)), c, t.cmul(lin((0.47, 0.43, 0.37)), t.mad(f, 0.3, 0.85)))
    c = t.mix(pm, c, t.cmul(lin((0.37, 0.45, 0.39)), t.mad(np_, 0.2, 0.9)))
    h = t.add(t.mul(grain, -0.0015), t.mul(f, 0.0015), t.mul(pm, 0.0006))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(pm, t.mixf(weath, 0.6, 0.78), 0.55), nrm, spec=0.45)


def m_palm_frond(t):
    P = t.jit(t.P(), 7.0, island=True)
    q, _ = t.fiber(P, 0.6, 90.0)
    nl = t.noise(q, 1.0, detail=2, rough=0.5)
    f = nl.outputs[0]
    _, g, _ = t.sep(nl.outputs[1])
    gap = t.ss(f, 0.36, 0.28)                                                # gaps between leaflets
    var = t.var()
    c = t.mix(t.add(t.mul(var, 0.7), t.mul(g, 0.3)), lin((0.60, 0.50, 0.33)), lin((0.42, 0.37, 0.30)))
    c = t.cmul(c, t.mad(f, 0.3, 0.85))
    c = t.mix(gap, c, t.cmul(c, 0.35))
    nrm = t.bump(t.mul(f, 0.002), 1.0)
    t.out(c, 0.78, nrm, spec=0.45, sheen=0.2, sheen_r=0.5)


def m_rope(t):
    P = t.jit(t.P(), 5.0)
    q, al = t.fiber(P, 1.0, 1.0)
    px, py, pz = t.sep(q)
    tw = t.m('SINE', t.mul(t.add(al, t.mul(t.add(px, py), 0.8)), TAU / 0.018))
    n = t.noise(t.v('MULTIPLY', q, (120.0, 120.0, 12.0)), 1.0, detail=2, rough=0.5).outputs[0]
    c = t.cmul(lin((0.52, 0.42, 0.28)), t.mad(n, 0.3, 0.85))
    c = t.cmul(c, t.mad(tw, 0.12, 0.92))
    nrm = t.bump(t.add(t.mul(tw, 0.0006), t.mul(n, 0.0004)), 1.0)
    t.out(c, 0.85, nrm, spec=0.35, sheen=0.4, sheen_r=0.4)


# ----------------------------------------------------------------------------- cloth

def _weave(t, period, amp, slub_amp=0.06, slub_scale=1.0):
    """Plain weave (sine) + thick-thin threads (elongated noise) on cloth coordinates. -> (height, slub 0-1)."""
    cuv = t.cloth_uv()
    u, v, _ = t.sep(cuv)
    wu = t.m('SINE', t.mul(u, TAU / period))
    wv = t.m('SINE', t.mul(v, TAU / period))
    weave = t.mul(t.mul(wu, wv), t.near(1.5, 4.0))                          # only up close (moire)
    sl = t.noise(t.comb(t.mul(u, 1.5 * slub_scale), t.mul(v, 70.0 * slub_scale), t.rnd()), 1.0, detail=2,
                 rough=0.5).outputs[0]
    h = t.add(t.mul(weave, amp), t.mul(sl, amp * 1.5))
    return h, sl, cuv


def _hem(t, h=0.3):
    """Dust at the cloth hem (local Z; figure origin at the feet)."""
    _, _, pz = t.sep(t.P())
    return t.ss(pz, h, 0.0)


def _cloth_out(t, c, rough, sheen, sheen_r, nrm, hem=0.0, spec=0.3, tint=0.5):
    if hem:
        hm = t.mul(_hem(t), hem)
        c = t.mix(hm, c, t.mix(0.5, c, lin((0.52, 0.44, 0.33)), 'MULTIPLY'))
    t.out(c, rough, nrm, spec=spec, sheen=sheen, sheen_r=sheen_r, sheen_tint=t.tint(c, tint) if tint else None)


def m_crowd_white(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.003, 0.00015)
    base = t.mix(t.ss(t.m('FRACT', t.mul(var, 5.7)), 0.3, 0.9), pal('crowd_white'), lin((0.84, 0.78, 0.67)))
    base = t.cmul(base, t.mad(var, 0.14, 0.89))
    base = t.cmul(base, t.mad(t.isl(), 0.06, 0.97))
    c = t.cmul(base, t.mad(sl, 0.06, 0.97))
    _cloth_out(t, c, 0.88, 0.5, 0.45, t.bump(h, 1.0), hem=0.7)


_MIXED = [(0.00, (0.72, 0.65, 0.53)), (0.10, (0.60, 0.51, 0.39)), (0.21, (0.50, 0.40, 0.28)),
          (0.32, (0.40, 0.30, 0.21)), (0.43, (0.30, 0.23, 0.16)), (0.52, (0.46, 0.43, 0.39)),
          (0.60, (0.21, 0.25, 0.37)), (0.67, (0.33, 0.38, 0.47)), (0.74, (0.54, 0.30, 0.20)),
          (0.81, (0.63, 0.50, 0.29)), (0.88, (0.35, 0.27, 0.20)), (0.94, (0.56, 0.47, 0.36))]


def m_crowd_mixed(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.004, 0.0002)
    base = t.ramp(var, [(p, lin(tuple(x * 0.82 for x in c))) for p, c in _MIXED], 'CONSTANT')
    base = t.cmul(base, t.mad(t.isl(), 0.12, 0.94))
    # ±12% of figures: red-yellow Yemeni striped cloth (horizontal stripes on local Z)
    v2 = t.m('FRACT', t.mul(var, 13.37))
    stripe_on = t.m('LESS_THAN', v2, 0.12)
    _, _, pz = t.sep(t.P())
    s = t.m('SINE', t.mul(pz, TAU / 0.09))
    sm = t.mul(t.ss(s, 0.35, 0.6), stripe_on)
    base = t.mix(sm, base, t.mix(t.m('FRACT', t.mul(var, 31.0)), lin((0.58, 0.22, 0.14)), lin((0.70, 0.55, 0.25))))
    c = t.cmul(base, t.mad(sl, 0.08, 0.96))
    _cloth_out(t, c, 0.9, 0.7, 0.4, t.bump(h, 1.0), hem=0.6)


def m_crowd_dark(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.004, 0.0002)
    base = t.ramp(var, [(0.0, lin((0.060, 0.060, 0.060))), (0.35, lin((0.095, 0.080, 0.068))),
                        (0.6, lin((0.060, 0.068, 0.095))), (0.8, lin((0.11, 0.11, 0.11)))], 'CONSTANT')
    c = t.cmul(base, t.mad(sl, 0.12, 0.94))
    _cloth_out(t, c, 0.8, 0.8, 0.35, t.bump(h, 1.0), hem=0.5)


def m_linen(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.0025, 0.00015, slub_amp=0.1)
    c = t.cmul(lin((0.80, 0.77, 0.70)), t.mad(var, 0.08, 0.96))
    c = t.cmul(c, t.mad(sl, 0.1, 0.95))
    _cloth_out(t, c, 0.86, 0.45, 0.45, t.bump(h, 1.0), hem=0.4)


def m_wool(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.006, 0.0003)
    base = t.ramp(var, [(0.0, lin((0.72, 0.65, 0.53))), (0.3, lin((0.62, 0.54, 0.42))),
                        (0.6, lin((0.50, 0.40, 0.29))), (0.85, lin((0.36, 0.28, 0.20)))])
    c = t.cmul(base, t.mad(sl, 0.12, 0.94))
    _cloth_out(t, c, 0.92, 0.9, 0.3, t.bump(h, 1.0), hem=0.5)


# Yemeni cloth stripes within one roll (0.9 m): red-brown ground, dark brown bands, faint cream lines (only
# in some rolls), dark red band; positions shift per roll. (position 0-1, sRGB colour)
_STRIPES = [(0.00, (0.43, 0.24, 0.19)), (0.40, (0.36, 0.22, 0.17)), (0.47, (0.43, 0.24, 0.19)),
            (0.50, (0.49, 0.40, 0.33)), (0.525, (0.46, 0.21, 0.165)), (0.74, (0.43, 0.24, 0.19))]
BOLT_V, BOLT_U = 0.9, 4.1


def m_kiswah_stripe(t):
    h, sl, cuv = _weave(t, 0.003, 0.00015)
    u, v, _ = t.sep(cuv)
    row = t.m('FLOOR', t.m('DIVIDE', v, BOLT_V))
    # Rolls run continuously around the perimeter (no stepped roll ends): stepped ends read as
    # brickwork and, with the cloth's vertical folds, as a lattice. The stripe phase is still random per roll (row).
    wn = t.white(t.comb(row, 0.0, 0.0)).outputs['Color']
    w1, w2, w3 = t.sep(wn)
    w = t.m('SUBTRACT', t.m('DIVIDE', v, BOLT_V), row)                       # 0-1 within the roll
    ne = t.noise(t.comb(t.mul(u, 2.0), t.mul(v, 40.0), 0.0), 1.0, detail=2, rough=0.5).outputs[0]
    s = t.m('FRACT', t.add(w, t.mul(w1, 0.6), t.mul(t.m('SUBTRACT', ne, 0.5), 0.012)))
    c = t.ramp(s, [(p, lin(col_)) for p, col_ in _STRIPES], 'CONSTANT')
    pale = t.mul(t.ss(s, 0.495, 0.5), t.ss(s, 0.53, 0.525))                  # cream lines
    c = t.mix(t.mul(pale, t.m('LESS_THAN', w3, 0.45)), c, lin((0.45, 0.25, 0.195)))   # not in every roll
    c = t.cmul(c, t.mad(w2, 0.10, 0.95))                                     # fade per roll
    c = t.mix(t.mul(w3, 0.5), c, t.cmul(c, lin((0.92, 1.0, 1.04))))          # some rolls browner/redder
    c = t.cmul(c, t.mad(sl, 0.08, 0.96))
    seam = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', w, 0.5)), 0.493, 0.4995)     # seams between rolls
    h = t.add(h, t.mul(seam, 0.0015))
    c = t.cmul(c, t.mad(seam, -0.12, 1.0))
    t.out(c, 0.86, t.bump(h, 1.0), spec=0.3, sheen=0.5, sheen_r=0.45, sheen_tint=t.tint(c, 0.6))


def m_kiswah_white(t):
    h, sl, cuv = _weave(t, 0.0028, 0.00015)
    _, v, _ = t.sep(cuv)
    c = t.cmul(lin((0.86, 0.835, 0.79)), t.mad(sl, 0.07, 0.965))
    seam = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, 0.9)), 0.5)), 0.494, 0.4995)
    h = t.add(h, t.mul(seam, 0.0012))
    c = t.cmul(c, t.mad(seam, -0.12, 1.0))
    t.out(c, 0.88, t.bump(h, 1.0), spec=0.3, sheen=0.5, sheen_r=0.45)


def _lozenge(t, cuv, size):
    u, v, _ = t.sep(cuv)
    a = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, size)), 0.5))
    b = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, size * 1.4)), 0.5))
    return t.add(a, b), a, b


def m_kiswah_red(t):
    h, sl, cuv = _weave(t, 0.0025, 0.00012)
    d, _, _ = _lozenge(t, cuv, 0.22)
    pat = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', d, 0.32)), 0.06, 0.03)        # faint diamond bands
    c = t.cmul(pal('kiswah_red'), t.mad(sl, 0.1, 0.95))
    c = t.cmul(c, t.mad(pat, 0.08, 0.97))
    t.out(c, t.mixf(pat, 0.78, 0.6), t.bump(h, 1.0), spec=0.35, sheen=0.7, sheen_r=t.mixf(pat, 0.45, 0.3),
          sheen_tint=t.tint(c, 0.6))


def m_kiswah_black(t):
    h, sl, cuv = _weave(t, 0.002, 0.0001)
    u, v, _ = t.sep(cuv)
    tw = t.mul(t.m('SINE', t.mul(t.add(u, v), TAU / 0.004)), t.near(1.5, 4.0))  # fine diagonal twill
    c = t.cmul(pal('kiswah_black'), t.mad(sl, 0.25, 0.88))
    h = t.add(h, t.mul(tw, 0.00008))
    t.out(c, t.mad(sl, 0.08, 0.5), t.bump(h, 1.0), spec=0.5, sheen=0.6, sheen_r=0.3,
          sheen_tint=(0.9, 0.9, 0.9))


def m_gold(t):
    """Gold with abstract geometric ornament (diamond lattice, rings, dots) - not letters."""
    P = t.P()
    uv = t.wall_uv(P)
    u, v, _ = t.sep(uv)
    s = 0.25
    a = t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, s)), 0.5)
    b = t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, s)), 0.5)
    dia = t.add(t.m('ABSOLUTE', a), t.m('ABSOLUTE', b))
    g1 = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', dia, 0.5)), 0.05, 0.02)
    r = t.v('LENGTH', t.comb(a, b, 0.0))
    g2 = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', r, 0.24)), 0.03, 0.012)
    boss = t.ss(r, 0.09, 0.05)
    groove = t.m('MAXIMUM', g1, g2)
    n = t.noise(t.jit(P, 3.0), 6.0, detail=3, rough=0.6).outputs[0]
    c = t.cmul(pal('gold'), t.mad(n, 0.16, 0.92))
    c = t.mix(t.mul(groove, 0.7), c, t.cmul(c, lin((0.55, 0.45, 0.35))))
    h = t.add(t.mul(boss, 0.003), t.mul(groove, -0.0018), t.mul(n, 0.0003))
    r_ = t.mixf(groove, t.mad(n, 0.12, 0.3), 0.55)
    t.out(c, r_, t.bump(h, 1.0), metal=1.0)


# ----------------------------------------------------------------------------- pigeons and lamps

def m_pigeon(t):
    var = t.var()
    P = t.P()
    n = t.noise(t.jit(P, 3.0), 60.0, detail=2, rough=0.55).outputs[0]
    base = t.ramp(var, [(0.0, lin((0.52, 0.53, 0.55))), (0.08, pal('pigeon')), (0.55, lin((0.34, 0.37, 0.40))),
                        (0.92, lin((0.25, 0.26, 0.29)))], 'CONSTANT')
    base = t.cmul(base, t.mad(n, 0.12, 0.94))
    at = t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='bulu').outputs['Color']
    br, bg, bb = t.sep(at)
    c = t.mix(br, base, t.cmul(base, lin((0.78, 0.80, 0.84))))
    c = t.mix(bg, c, lin((0.06, 0.06, 0.065)))
    c = t.mix(bb, c, lin((0.72, 0.40, 0.40)))
    nrm = t.bump(t.mul(n, 0.0003), 1.0)
    t.out(c, 0.7, nrm, spec=0.4, sheen=0.35, sheen_r=0.4, film=t.mul(br, 420.0))


def _lamp(name):
    def build(t):
        col, rough, emit = PALETTE[name]
        c = lin(col)
        t.out(c, rough, None, emit=c, emit_s=emit)
    return build


# ----------------------------------------------------------------------------- registry and F()

_BUILDERS = {
    'rock': m_rock, 'sand': m_sand, 'stone_dark': m_stone_dark, 'stone_yellow': m_stone_yellow,
    'plaster': m_plaster, 'mud': m_mud, 'wood': m_wood, 'marble': m_marble, 'dome_white': m_dome_white,
    'saudi_stone': m_saudi_stone, 'modern': m_modern, 'modern_dark': m_modern_dark, 'asphalt': m_asphalt,
    'kiswah_stripe': m_kiswah_stripe, 'kiswah_white': m_kiswah_white, 'kiswah_red': m_kiswah_red,
    'kiswah_black': m_kiswah_black, 'gold': m_gold, 'kaaba_stone': m_kaaba_stone,
    'crowd_white': m_crowd_white, 'crowd_mixed': m_crowd_mixed, 'crowd_dark': m_crowd_dark, 'pigeon': m_pigeon,
    'lamp_warm': _lamp('lamp_warm'), 'lamp_green': _lamp('lamp_green'), 'water': m_water,
    # extras
    'packed_earth': m_packed_earth, 'gravel': m_gravel, 'mudbrick': m_mudbrick, 'dry_stone': m_dry_stone,
    'palm_wood': m_palm_wood, 'palm_frond': m_palm_frond, 'teak': m_teak, 'rope': m_rope, 'linen': m_linen,
    'wool': m_wool, 'lime_plaster': m_lime_plaster,
}
NAMES = tuple(_BUILDERS)


def _alive(m):
    try:
        return m is not None and bpy.data.materials.get(m.name) == m
    except ReferenceError:
        return False


def F(name):
    """Final material for a palette/extra name; None if the name is unknown (M() then uses a plain material)."""
    build = _BUILDERS.get(name)
    if build is None:
        return None
    m = _cache.get(name)
    if _alive(m):
        return m
    m = bpy.data.materials.get('fin_' + name)
    if m is not None and m.get('makkah_final') == VERSION:
        _cache[name] = m
        return m
    m = bpy.data.materials.new('fin_' + name)
    if hasattr(m, 'use_nodes') and not m.use_nodes:
        m.use_nodes = True
    build(_T(m))
    m['makkah_final'] = VERSION
    col, rough, _ = PALETTE.get(name, ((0.5, 0.5, 0.5), 0.8, 0))
    if name not in PALETTE:
        col = {'packed_earth': (0.50, 0.41, 0.30), 'gravel': (0.49, 0.44, 0.38), 'mudbrick': (0.50, 0.40, 0.29),
               'dry_stone': (0.24, 0.23, 0.21), 'palm_wood': (0.36, 0.27, 0.18), 'palm_frond': (0.55, 0.46, 0.32),
               'teak': (0.45, 0.30, 0.18), 'rope': (0.52, 0.42, 0.28), 'linen': (0.80, 0.77, 0.70),
               'wool': (0.60, 0.52, 0.40), 'lime_plaster': (0.83, 0.80, 0.73)}[name]
    m.diffuse_color = (*lin(col), 1.0)
    m.roughness = rough
    _cache[name] = m
    return m
