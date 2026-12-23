"""Geometry helpers of the detail arcades module (stage 5): mesh container (Bag), instance prototypes (columns, octagonal piers,
courtyard-face arches and inner arches, domes, roof bays, gates, minarets, lamps, windows), the Geometry Nodes
scatter node, and the local 'arcades_*' materials.

All prototypes have their origin at the base (local z 0 = scene floor, except domes, lamps and medallions, which are placed at
their own height), x axis along the wall and +y = FACE direction (towards the courtyard for porticoes, outwards for walls and gates).
The level of detail follows the closest camera distance (lib/camera): portico faces 78-125 m (45-55 pixels/m at 4K), domes 35-41 m
(about 100 pixels/m, 32.75 s and 61.5 s), minarets 70-160 m. Relief < 2 cm is done with bump.

Form references: Sadiq Bey's 1880 photograph (alternating voussoirs, scalloped moulding, plain medallions above the columns, thick
piers every few columns with upright mouldings up to the parapet, lily crown, low pointed domes like tents,
minarets with white rings and tiered balcony corbels) and drone footage (mixed yellow-brown stone, grey marble columns
with dark rings). Medallions and mouldings are WITHOUT inscriptions: only rings, stars and plain panels.
"""
import math, random
import numpy as np
import bpy
from lib import plan
from lib.mats import M, PALETTE
from detail import materials as DM

TAU = 2 * math.pi
lin = DM.lin


# ================================================================================================= materials

def _cell(t, uv, w, h):
    """Staggered ashlar blocks: (random per block, second random, distance to the joint in m)."""
    u, v, _ = t.sep(uv)
    row = t.m('FLOOR', t.m('DIVIDE', v, h))
    uu = t.add(t.m('DIVIDE', u, w), t.mul(t.m('MODULO', row, 2.0), 0.5), t.mul(row, 0.137))
    col = t.m('FLOOR', uu)
    wn = t.white(t.comb(col, row, t.mul(t.rnd(), 91.0)))
    fx = t.m('SUBTRACT', uu, col); fz = t.m('SUBTRACT', t.m('DIVIDE', v, h), row)
    ex = t.mul(t.m('MINIMUM', fx, t.m('SUBTRACT', 1.0, fx)), w)
    ez = t.mul(t.m('MINIMUM', fz, t.m('SUBTRACT', 1.0, fz)), h)
    r1, r2, _ = t.sep(wn.outputs['Color'])
    return r1, r2, t.m('MINIMUM', ex, ez)


def _uv(t, cyl):
    P = t.P()
    if cyl:                                                              # minaret: u = arc at r 1.4 m
        x, y, z = t.sep(P)
        return t.comb(t.mul(t.m('ARCTAN2', y, x), 1.4), z, 0.0)
    u, v, _ = t.sep(t.wall_uv(P))
    return t.comb(t.add(u, t.mul(t.rnd(), 53.0)), v, 0.0)


def _weather(t, c, amt=1.0):
    """Shared weathering (world coordinates, continuous across instances): large blotches, dust, and rain streaks from above."""
    Pw = t.Pw()
    a = t.noise(Pw, 0.33, detail=3, rough=0.6).outputs[0]
    s = t.noise(t.v('MULTIPLY', Pw, (1.0, 1.0, 0.07)), 2.6, detail=3, rough=0.6).outputs[0]
    _, _, nz = t.sep(t.Nw())
    vert = t.m('SUBTRACT', 1.0, t.ss(t.m('ABSOLUTE', nz), 0.4, 0.8))
    c = t.cmul(c, t.mad(a, 0.60 * amt, 1.0 - 0.31 * amt))
    st = t.mul(t.mul(t.ss(s, 0.46, 0.68), vert), t.ss(a, 0.28, 0.58))
    c = t.mix(t.mul(st, 0.65 * amt), c, t.cmul(c, lin((0.66, 0.61, 0.55))))
    up = t.ss(nz, 0.6, 0.9)
    c = t.mix(t.mul(up, 0.35), c, lin((0.62, 0.55, 0.45)))               # dust on flat surfaces
    return c, a


def _batu(t, cols, cm, w=0.52, h=0.27, cyl=False, var=1.0, rough=0.86, weather=1.0):
    """Ashlar with colours mixed per block; cols = 4 sRGB colours."""
    r1, r2, e = _cell(t, _uv(t, cyl), w, h)
    c = t.ramp(r1, [(0.0, lin(cols[0])), (0.38, lin(cols[1])), (0.68, lin(cols[2])), (0.88, lin(cols[3]))], 'CONSTANT')
    c = t.cmul(c, t.mad(r2, 0.15 * var, 1.0 - 0.075 * var))
    n = t.noise(t.jit(t.P(), 9.0), 5.0, detail=5, rough=0.68).outputs[0]
    c = t.cmul(c, t.mad(n, 0.62, 0.69))
    j = t.mul(t.ss(e, 0.016, 0.004), t.near(190.0, 90.0))
    c = t.mix(t.mul(j, 0.75), c, lin(cm))
    c, a = _weather(t, c, weather)
    hgt = t.add(t.mul(j, -0.008), t.mul(n, 0.012), t.mul(r2, 0.004))
    t.out(c, rough, t.bump(hgt, 1.0), spec=0.4)


def _cat(t, col, base, wear=0.75, cyl=False, w=0.52, h=0.27):
    """Faded coloured limewash over stone: partly peeled, showing the stone."""
    r1, r2, e = _cell(t, _uv(t, cyl), w, h)
    P = t.jit(t.P(), 21.0)
    n = t.noise(P, 1.1, detail=5, rough=0.62).outputs[0]
    peel = t.mul(t.ss(n, 0.44, 0.66), wear)
    b = t.cmul(lin(base), t.mad(r1, 0.3, 0.85))
    c = t.mix(peel, t.cmul(lin(col), t.mad(r2, 0.14, 0.93)), b)
    j = t.mul(t.ss(e, 0.014, 0.004), t.near(170.0, 80.0))
    c = t.mix(t.mul(j, 0.4), c, t.cmul(c, 0.6))
    c, a = _weather(t, c, 0.8)
    t.out(c, 0.88, t.bump(t.add(t.mul(j, -0.005), t.mul(n, 0.008), t.mul(peel, -0.004)), 1.0), spec=0.35)


def _kapur(t, col, stain=1.0, rough=0.87, warm=(0.74, 0.66, 0.54)):
    """Lime plaster in world coordinates (roofs, parapets, walls): recoating patches, stains, fine cracks."""
    Pw = t.Pw()
    a = t.noise(Pw, 0.22, detail=4, rough=0.62).outputs[0]
    b = t.noise(Pw, 1.3, detail=4, rough=0.65).outputs[0]
    f = t.noise(Pw, 14.0, detail=2, rough=0.6).outputs[0]
    ck = t.vor(t.v('ADD', Pw, t.v('SCALE', t.noise(Pw, 0.9, detail=2).outputs[1], scale=1.1)), 0.8,
               'DISTANCE_TO_EDGE').outputs['Distance']
    crack = t.mul(t.mul(t.ss(ck, 0.012, 0.003), t.ss(a, 0.45, 0.6)), t.near(130.0, 60.0))
    c = t.mix(t.mul(t.ss(a, 0.40, 0.68), 0.55 * stain), lin(col), t.cmul(lin(col), lin(warm)))
    c = t.mix(t.mul(t.ss(b, 0.52, 0.75), 0.40 * stain), c, t.cmul(c, lin((0.78, 0.74, 0.68))))
    c = t.cmul(c, t.mad(f, 0.14, 0.93))
    c = t.mix(t.mul(crack, 0.5), c, t.cmul(c, 0.45))
    return c, a, b, f, crack


def _mb_kapur(col, stain, rough=0.87):
    def b(t):
        c, a, n, f, ck = _kapur(t, col, stain, rough)
        c2, _ = _weather(t, c, 0.7)
        t.out(c2, rough, t.bump(t.add(t.mul(n, 0.02), t.mul(f, 0.003), t.mul(ck, -0.006)), 1.0), spec=0.35)
    return b


def _mb_atap(t):
    """Plaster roof between the domes: duller than the domes, dust in the valleys, a dirty ring at the drum foot, patches."""
    c, a, n, f, ck = _kapur(t, (0.70, 0.655, 0.57), 1.15)
    P = t.P()
    r = t.m('SQRT', t.add(t.mul(t.sep(P)[0], t.sep(P)[0]), t.mul(t.sep(P)[1], t.sep(P)[1])))
    rk = t.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='jari_kubah').outputs['Fac']
    has = t.m('GREATER_THAN', rk, 0.01)
    d = t.add(t.m('SUBTRACT', r, rk), t.mul(t.m('SUBTRACT', n, 0.5), 0.5))
    ring = t.mul(t.ss(d, 0.55, 0.05), has)
    c = t.mix(t.mul(ring, 0.55), c, t.cmul(c, lin((0.62, 0.57, 0.50))))
    z = t.sep(P)[2]
    low = t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='lembah').outputs['Fac']
    c = t.mix(t.mul(low, t.mad(n, 0.9, 0.1)), c, lin((0.47, 0.41, 0.33)))
    v = t.white(t.comb(t.m('FLOOR', t.mul(t.sep(t.Pw())[0], 0.31)), t.m('FLOOR', t.mul(t.sep(t.Pw())[1], 0.43)), 3.0))
    patch = t.mul(t.m('GREATER_THAN', v.outputs[0], 0.90), t.ss(n, 0.42, 0.50))
    c = t.mix(t.mul(patch, 0.5), c, lin((0.80, 0.77, 0.70)))
    t.out(c, 0.92, t.bump(t.add(t.mul(n, 0.03), t.mul(f, 0.005), t.mul(ck, -0.008)), 1.0), spec=0.3)


def _mb_atap_lama(t):
    """Flat Abbasid roof: pale mud-lime plaster, faint plank joints, dust streaks."""
    c, a, n, f, ck = _kapur(t, (0.645, 0.585, 0.485), 0.75, warm=(0.74, 0.64, 0.52))
    x, y, z = t.sep(t.Pw()); rr = math.radians(plan.ROT)
    u = t.add(t.mul(x, math.cos(rr)), t.mul(y, math.sin(rr))); v = t.add(t.mul(x, -math.sin(rr)), t.mul(y, math.cos(rr)))
    w = t.mul(t.m('SUBTRACT', n, 0.5), 0.35)                                # wavy plaster coat joints, about 1.5 x 3 m
    su = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.add(t.mul(u, 0.337), w)), 0.5)), 0.482, 0.496)
    sv = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.add(t.mul(v, 0.653), w)), 0.5)), 0.465, 0.492)
    pc = t.white(t.comb(t.m('FLOOR', t.add(t.mul(u, 0.337), w, 0.5)), t.m('FLOOR', t.add(t.mul(v, 0.653), w, 0.5)), 1.0)).outputs[0]
    c = t.cmul(c, t.mad(pc, 0.16, 0.92))
    sm = t.m('MAXIMUM', su, sv)
    c = t.mix(t.mul(sm, 0.35), c, t.cmul(c, 0.62))
    t.out(c, 0.94, t.bump(t.add(t.mul(n, 0.05), t.mul(f, 0.006), t.mul(ck, -0.01), t.mul(sm, -0.012), t.mul(pc, 0.012)), 1.0), spec=0.3)


def _mb_kubah(t):
    """Dome lime: each dome's coat differs slightly in age, dirty foot, sooty rain streaks from the tip, whiter patches."""
    P = t.P(); x, y, z = t.sep(P)
    v = t.var(); v2 = t.m('FRACT', t.mul(v, 7.13)); v3 = t.m('FRACT', t.mul(v, 23.7))
    Pj = t.v('ADD', P, t.comb(t.mul(v, 61.0), t.mul(v2, 47.0), t.mul(v3, 29.0)))
    a = t.noise(Pj, 0.9, detail=4, rough=0.62).outputs[0]
    f = t.noise(Pj, 9.0, detail=3, rough=0.65).outputs[0]
    ang = t.m('ARCTAN2', y, x)
    r = t.m('SQRT', t.add(t.mul(x, x), t.mul(y, y)))
    cs = t.comb(t.mul(t.m('COSINE', ang), 1.7), t.mul(t.m('SINE', ang), 1.7), t.add(t.mul(r, 0.9), t.mul(v2, 40.0)))
    s = t.noise(cs, 2.0, detail=4, rough=0.62).outputs[0]                     # radial streaks
    base = t.mix(v2, lin((0.815, 0.80, 0.755)), lin((0.735, 0.705, 0.635)))
    base = t.mix(t.mul(t.m('GREATER_THAN', v3, 0.86), 0.55), base, lin((0.62, 0.56, 0.46)))   # a few old domes not limewashed
    c = t.cmul(base, t.mad(a, 0.36, 0.82))
    c = t.mix(t.mul(t.mul(t.ss(s, 0.47, 0.72), t.ss(a, 0.30, 0.60)), t.mad(v3, 0.45, 0.45)), c, t.cmul(c, lin((0.64, 0.59, 0.52))))
    foot = t.ss(t.add(z, t.mul(t.m('SUBTRACT', a, 0.5), 0.55), t.mul(t.m('SUBTRACT', s, 0.5), 0.4)), 0.62, 0.10)
    c = t.mix(t.mul(foot, 0.78), c, t.cmul(c, lin((0.62, 0.55, 0.46))))
    pt = t.mul(t.ss(a, 0.60, 0.64), t.m('GREATER_THAN', v3, 0.45))
    c = t.mix(t.mul(pt, 0.5), c, lin((0.85, 0.84, 0.805)))
    c = t.cmul(c, t.mad(f, 0.12, 0.94))
    t.out(c, 0.82, t.bump(t.add(t.mul(a, 0.07), t.mul(f, 0.012), t.mul(pt, 0.004)), 1.0), spec=0.35)


def _mb_marmer(cols, vein, dark=0.5, tegak=0.28):
    """Marble of reused columns: veins running along the shaft, colour per column."""
    def b(t):
        v = t.var()
        P = t.v('MULTIPLY', t.jit(t.P(), 23.0), (1.0, 1.0, tegak))
        n = t.noise(P, 2.2, detail=5, rough=0.62, dist=1.3)
        a = n.outputs[0]
        b2 = t.noise(P, 7.0, detail=3, rough=0.6, dist=0.6).outputs[0]
        k = 1.0 / len(cols)
        c = t.ramp(v, [(i * k, lin(q)) for i, q in enumerate(cols)], 'CONSTANT')
        c = t.cmul(c, t.mad(a, 0.55, 0.72))
        ve = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', a, 0.5)), 0.035, 0.004)
        c = t.mix(t.mul(ve, dark), c, lin(vein))
        c = t.cmul(c, t.mad(b2, 0.3, 0.85))
        z = t.sep(t.P())[2]
        c = t.mix(t.mul(t.ss(z, 1.9, 0.3), t.mad(b2, 0.6, 0.1)), c, t.cmul(c, lin((0.74, 0.66, 0.57))))  # dulled by hands
        t.out(c, t.mad(b2, 0.25, 0.30), t.bump(t.mul(b2, 0.002), 1.0), spec=0.5)
    return b


def _mb_polos(col, rough, metal=0.0, spec=0.5, n_amt=0.25, scale=6.0, bump=0.003):
    def b(t):
        n = t.noise(t.jit(t.P(), 5.0), scale, detail=3, rough=0.6).outputs[0]
        t.out(t.cmul(lin(col), t.mad(n, n_amt, 1.0 - n_amt / 2)), rough, t.bump(t.mul(n, bump), 1.0), metal=metal, spec=spec)
    return b


def _mb_timah(t):
    """Lead sheet of the minaret caps: standing seams, pale streaking oxide."""
    x, y, z = t.sep(t.P())
    ang = t.mul(t.m('ARCTAN2', y, x), 16.0 / TAU)
    fr = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', ang), 0.5))
    seam = t.ss(fr, 0.42, 0.48)
    row = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.mul(z, 0.9)), 0.5)), 0.46, 0.49)
    n = t.noise(t.v('MULTIPLY', t.P(), (1.0, 1.0, 0.25)), 2.4, detail=4, rough=0.65).outputs[0]
    c = t.mix(t.ss(n, 0.35, 0.68), lin((0.37, 0.365, 0.35)), lin((0.56, 0.545, 0.51)))
    c = t.cmul(c, t.mad(t.m('MAXIMUM', seam, t.mul(row, 0.7)), -0.35, 1.0))
    t.out(c, 0.55, t.bump(t.add(t.mul(seam, 0.02), t.mul(n, 0.012)), 1.0), metal=0.0, spec=0.45)


def _mb_ubin(t):
    """Portico floor: large worn stone tiles (world coordinates, aligned with the mosque axes)."""
    x, y, z = t.sep(t.Pw()); rr = math.radians(plan.ROT)
    u = t.add(t.mul(x, math.cos(rr)), t.mul(y, math.sin(rr))); v = t.add(t.mul(x, -math.sin(rr)), t.mul(y, math.cos(rr)))
    w, h = 0.92, 0.61
    row = t.m('FLOOR', t.m('DIVIDE', v, h)); uu = t.add(t.m('DIVIDE', u, w), t.mul(t.m('MODULO', row, 2.0), 0.5))
    col = t.m('FLOOR', uu); wn = t.white(t.comb(col, row, 5.0)); r1, r2, _ = t.sep(wn.outputs['Color'])
    fx = t.m('SUBTRACT', uu, col); fz = t.m('SUBTRACT', t.m('DIVIDE', v, h), row)
    e = t.m('MINIMUM', t.mul(t.m('MINIMUM', fx, t.m('SUBTRACT', 1.0, fx)), w), t.mul(t.m('MINIMUM', fz, t.m('SUBTRACT', 1.0, fz)), h))
    n = t.noise(t.Pw(), 1.1, detail=4, rough=0.62).outputs[0]
    c = t.ramp(r1, [(0.0, lin((0.55, 0.49, 0.40))), (0.4, lin((0.60, 0.54, 0.45))), (0.7, lin((0.50, 0.46, 0.40))),
                    (0.9, lin((0.66, 0.62, 0.55)))], 'CONSTANT')
    c = t.cmul(c, t.mad(n, 0.4, 0.8))
    j = t.ss(e, 0.014, 0.004)
    c = t.mix(t.mul(j, 0.7), c, lin((0.36, 0.31, 0.25)))
    t.out(c, t.mad(n, 0.25, 0.6), t.bump(t.add(t.mul(j, -0.008), t.mul(n, 0.01)), 1.0), spec=0.4)


def _mb_lis(cols, s=0.247):
    """Plain geometric decorative moulding: a row of rhombi and dots (not letters)."""
    def b(t):
        u, v, _ = t.sep(t.wall_uv(t.P()))
        a = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, s)), 0.5))
        d = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, s)), 0.5))
        dia = t.ss(t.add(a, d), 0.36, 0.30); core = t.ss(t.add(a, d), 0.15, 0.10)
        c = t.mix(dia, lin(cols[0]), lin(cols[1])); c = t.mix(core, c, lin(cols[2]))
        c, _a = _weather(t, c, 0.9)
        t.out(c, 0.88, t.bump(t.mul(t.m('SUBTRACT', dia, core), 0.012), 1.0), spec=0.35)
    return b


BATU = ((0.625, 0.495, 0.33), (0.585, 0.455, 0.30), (0.655, 0.53, 0.365), (0.595, 0.435, 0.305))      # yellow-brown Shumaysi
BATU_L = ((0.575, 0.49, 0.37), (0.545, 0.465, 0.35), (0.605, 0.52, 0.40), (0.52, 0.445, 0.345))     # walls, duller
BATU_A = ((0.54, 0.475, 0.37), (0.505, 0.445, 0.35), (0.575, 0.505, 0.395), (0.47, 0.42, 0.34))      # Abbasid walls
NAT = (0.68, 0.62, 0.52)
LOCAL = {
    'arcades_batu': lambda t: _batu(t, BATU, NAT),
    'arcades_batu_sil': lambda t: _batu(t, BATU, NAT, cyl=True),
    'arcades_dinding': lambda t: _batu(t, BATU_L, NAT, 0.58, 0.31),
    'arcades_dinding_abb': lambda t: _batu(t, BATU_A, NAT, 0.62, 0.34),
    'arcades_batu_abb_sil': lambda t: _batu(t, BATU_A, NAT, 0.5, 0.3, cyl=True),
    'arcades_vous_t': lambda t: _batu(t, ((0.755, 0.69, 0.57), (0.71, 0.64, 0.52), (0.785, 0.73, 0.62), (0.68, 0.60, 0.475)),
                                      (0.6, 0.55, 0.46), 9.0, 9.0),
    'arcades_vous_g': lambda t: _batu(t, ((0.505, 0.38, 0.27), (0.475, 0.355, 0.255), (0.535, 0.405, 0.285), (0.455, 0.34, 0.245)),
                                      (0.5, 0.45, 0.36), 9.0, 9.0),
    'arcades_vous_abb': lambda t: _batu(t, ((0.47, 0.41, 0.35), (0.50, 0.42, 0.34), (0.43, 0.38, 0.33), (0.53, 0.43, 0.34)),
                                        (0.5, 0.45, 0.36), 9.0, 9.0),
    'arcades_merah': lambda t: _cat(t, (0.60, 0.375, 0.29), (0.62, 0.52, 0.38)),
    'arcades_kuning': lambda t: _cat(t, (0.735, 0.595, 0.36), (0.62, 0.52, 0.38)),
    'arcades_biru': lambda t: _cat(t, (0.45, 0.50, 0.52), (0.62, 0.52, 0.38)),
    'arcades_putih': lambda t: _cat(t, (0.755, 0.71, 0.62), (0.62, 0.52, 0.38), wear=0.5),
    'arcades_merah_sil': lambda t: _cat(t, (0.60, 0.375, 0.29), (0.62, 0.52, 0.38), cyl=True),
    'arcades_kuning_sil': lambda t: _cat(t, (0.735, 0.595, 0.36), (0.62, 0.52, 0.38), cyl=True),
    'arcades_biru_sil': lambda t: _cat(t, (0.45, 0.50, 0.52), (0.62, 0.52, 0.38), cyl=True),
    'arcades_putih_sil': lambda t: _cat(t, (0.755, 0.71, 0.62), (0.62, 0.52, 0.38), wear=0.5, cyl=True),
    'arcades_kapur': _mb_kapur((0.755, 0.71, 0.62), 1.15),
    'arcades_kapur_tua': _mb_kapur((0.66, 0.595, 0.49), 1.2),
    'arcades_ambang': _mb_kapur((0.60, 0.535, 0.435), 1.2),
    'arcades_atap': _mb_atap,
    'arcades_atap_lama': _mb_atap_lama,
    'arcades_kubah': _mb_kubah,
    'arcades_marmer': _mb_marmer(((0.70, 0.69, 0.67), (0.62, 0.62, 0.61), (0.76, 0.75, 0.72), (0.66, 0.63, 0.58)),
                                 (0.42, 0.41, 0.40)),
    'arcades_marmer_abb': _mb_marmer(((0.76, 0.745, 0.71), (0.64, 0.63, 0.61), (0.72, 0.68, 0.61), (0.50, 0.49, 0.48),
                                      (0.80, 0.785, 0.75), (0.56, 0.44, 0.40)), (0.44, 0.42, 0.40), 0.45),
    'arcades_hias': _mb_marmer(((0.76, 0.72, 0.64), (0.71, 0.68, 0.62), (0.79, 0.76, 0.69)), (0.55, 0.50, 0.44), 0.3, 1.0),
    'arcades_cincin': _mb_polos((0.16, 0.145, 0.135), 0.55, metal=0.6),
    'arcades_besi': _mb_polos((0.15, 0.125, 0.11), 0.7, metal=0.3),
    'arcades_kaca': _mb_polos((0.72, 0.77, 0.70), 0.18, spec=0.6, n_amt=0.1),
    'arcades_kuningan': _mb_polos((0.62, 0.47, 0.22), 0.42, metal=0.9),
    'arcades_emas': _mb_polos((0.80, 0.60, 0.24), 0.33, metal=1.0, n_amt=0.12),
    'arcades_timah': _mb_timah,
    'arcades_ubin': _mb_ubin,
    'arcades_gelap': _mb_polos((0.075, 0.063, 0.052), 1.0, spec=0.1),
    'arcades_lis': _mb_lis(((0.575, 0.465, 0.32), (0.68, 0.59, 0.44), (0.53, 0.40, 0.28))),
    'arcades_lis_abb': _mb_lis(((0.72, 0.67, 0.57), (0.60, 0.53, 0.42), (0.72, 0.67, 0.57)), 0.30),
}
FLAT = {   # solid viewport colours (and fallback plain materials in greybox MODE)
    'arcades_kubah': (0.83, 0.82, 0.78), 'arcades_atap': (0.70, 0.66, 0.57), 'arcades_batu': (0.62, 0.49, 0.32)}


def mat(name):
    """Material by name: local 'arcades_*', otherwise the lib.mats palette."""
    if name not in LOCAL:
        return M(name) if name in PALETTE else DM.F(name)
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        if hasattr(m, 'use_nodes') and not m.use_nodes:
            m.use_nodes = True
        LOCAL[name](DM._T(m))
        m.diffuse_color = (*lin(FLAT.get(name, (0.6, 0.52, 0.4))), 1.0)
    return m


# ================================================================================================= mesh container

class Bag:
    """A set of points and faces (material and smooth flag per face)."""

    def __init__(self):
        self.v, self.f, self.m, self.s = [], [], [], []
        self.lembah = {}                                        # roof points: 1 in a dusty valley

    def add(self, V, F, mats, smooth=False):
        b = len(self.v); self.v.extend(V)
        one = isinstance(mats, str)
        for i, fc in enumerate(F):
            self.f.append(tuple(b + k for k in fc)); self.m.append(mats if one else mats[i]); self.s.append(smooth)
        return b

    def box(self, x0, x1, y0, y1, z0, z1, m, bev=0.0):
        """Box; bev > 0 chamfers the top edges (light on the edge)."""
        if bev <= 0:
            V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
            self.add(V, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
        else:
            self.stack([(x0, x1, y0, y1, z0), (x0, x1, y0, y1, z1 - bev), (x0 + bev, x1 - bev, y0 + bev, y1 - bev, z1)], m)

    def stack(self, secs, m):
        """Stacked rectangular cross-sections [(x0, x1, y0, y1, z)] with top and bottom caps."""
        V, F = [], []
        for x0, x1, y0, y1, z in secs:
            V += [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
        for k in range(len(secs) - 1):
            for i in range(4):
                a, b = 4 * k + i, 4 * k + (i + 1) % 4
                F.append((a, b, b + 4, a + 4))
        n = 4 * (len(secs) - 1)
        F += [(3, 2, 1, 0), (n, n + 1, n + 2, n + 3)]
        self.add(V, F, m)

    def plate(self, outline, y0, y1, m, mside=None):
        """Upright slab from an outline [(x, z)] counter-clockwise seen from -y, thickness y0..y1."""
        n = len(outline)
        V = [(x, y0, z) for x, z in outline] + [(x, y1, z) for x, z in outline]
        F = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        self.add(V, F, [m, m] + [mside or m] * n)

    def lathe(self, prof, seg, m, cx=0.0, cy=0.0, smooth=True, phase=0.0, cap=True, wob=None):
        """Revolved solid from a profile [(r, z)] (or (r, z, material) = material of the segment AFTER the point). wob(a, z, r) -> r."""
        V, F, MT = [], [], []
        ang = [phase + TAU * k / seg for k in range(seg)]
        for p in prof:
            r, z = p[0], p[1]
            for a in ang:
                q = wob(a, z, r) if wob else r
                V.append((cx + q * math.cos(a), cy + q * math.sin(a), z))
        cur = m
        for k in range(len(prof) - 1):
            cur = prof[k][2] if len(prof[k]) > 2 else cur
            for i in range(seg):
                a, b = k * seg + i, k * seg + (i + 1) % seg
                F.append((a, b, b + seg, a + seg)); MT.append(cur)
        self.add(V, F, MT, smooth)
        if cap:
            n = len(self.v) - seg
            self.f.append(tuple(range(n, n + seg))); self.m.append(cur); self.s.append(False)

    def loft8(self, secs, m, cx=0.0, cy=0.0, smooth=False):
        """Square cross-sections with cut corners [(half side, cut, z)] (cut = h * 0.586 -> octagon)."""
        V, F = [], []
        for h, c, z in secs:
            V += [(cx + x, cy + y, z) for x, y in ((h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c),
                                                   (-h + c, -h), (h - c, -h))]
        for k in range(len(secs) - 1):
            for i in range(8):
                a, b = 8 * k + i, 8 * k + (i + 1) % 8
                F.append((a, b, b + 8, a + 8))
        n = 8 * (len(secs) - 1)
        F += [tuple(range(7, -1, -1)), tuple(range(n, n + 8))]
        self.add(V, F, m, smooth)

    def merge(self, o, x, y, z, rz):
        """Copy another Bag with rotation rz (radians) and translation."""
        c, s = math.cos(rz), math.sin(rz); b = len(self.v)
        self.v.extend((x + c * p[0] - s * p[1], y + s * p[0] + c * p[1], z + p[2]) for p in o.v)
        self.f.extend(tuple(b + i for i in f) for f in o.f); self.m.extend(o.m); self.s.extend(o.s)

    def mesh(self, name, off=(0.0, 0.0, 0.0)):
        me = bpy.data.meshes.new(name)
        V = np.asarray(self.v, float) - np.asarray(off, float)
        me.from_pydata(V.tolist(), [], self.f)
        names = list(dict.fromkeys(self.m)); idx = {n: i for i, n in enumerate(names)}
        for n in names:
            me.materials.append(mat(n))
        me.polygons.foreach_set('material_index', [idx[n] for n in self.m])
        me.polygons.foreach_set('use_smooth', self.s)
        if self.lembah:
            at = me.attributes.new('lembah', 'FLOAT', 'POINT')
            at.data.foreach_set('value', [self.lembah.get(i, 0.0) for i in range(len(self.v))])
        me.update()
        return me

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


# ================================================================================================= arches

def half(h, rise, w, n):
    """Half arch from the right foot to the apex, offset w outwards; n + 1 points (x from the axis, z from the springing)."""
    if rise > h * 1.001:                                        # two-centred pointed
        rho = (h * h + rise * rise) / (2 * h); pa = math.acos((rho - h) / (rho + w))
        return [(h - rho + (rho + w) * math.cos(pa * k / n), (rho + w) * math.sin(pa * k / n)) for k in range(n + 1)]
    return [((h + w) * math.cos(0.5 * math.pi * k / n), (rise + w) * math.sin(0.5 * math.pi * k / n)) for k in range(n + 1)]


def full(c, h, zs, rise, w, n):
    r = half(h, rise, w, n)
    return [(c + x, zs + z) for x, z in r] + [(c - x, zs + z) for x, z in r[-2::-1]]


def arch(B, x0, x1, zs, rise, lo, hi, zt, yb, yf, wall, back=None, w=0.34, blok=0.31, vous=('arcades_vous_t', 'arcades_vous_g'),
         vp=0.02, hood=0.0, hw=0.075, vous_back=True, hood_mat='arcades_vous_t', soffit=None):
    """Wall slab from zs to zt over x lo..hi with one arch x0..x1. Front face at yf (+y), back at yb.
    w = width of the voussoir ring (alternating), vp = its projection, hood = projection of the moulding on the outer voussoir edge."""
    c, h = (x0 + x1) / 2, (x1 - x0) / 2
    arc = (h + rise) * 0.80
    nb = max(2, round(arc / blok)); n = 2 * nb + 1               # 2 segments per stone, the keystone sits on the apex
    w = min(w, x0 - lo - 0.02, hi - x1 - 0.02) if min(x0 - lo, hi - x1) > 0.12 else min(w, 0.08)
    I, E = full(c, h, zs, rise, 0.0, n), full(c, h, zs, rise, w, n)
    N = 2 * n
    mt = [vous[((k + 1) // 2 - (n + 1) // 2) % 2] for k in range(N)]
    back = back or wall
    V = [(x, yf + vp, z) for x, z in I] + [(x, yb - (vp if vous_back else 0), z) for x, z in I]
    B.add(V, [(k, N + 1 + k, N + 2 + k, k + 1) for k in range(N)], [soffit or q for q in mt])
    V = [(x, yf + vp, z) for x, z in I] + [(x, yf + vp, z) for x, z in E] + [(x, yf, z) for x, z in E]
    B.add(V, [(k, k + 1, N + 2 + k, N + 1 + k) for k in range(N)] +
          [(N + 1 + k, N + 2 + k, 2 * N + 3 + k, 2 * N + 2 + k) for k in range(N)], mt + mt)
    y = yb - (vp if vous_back else 0)
    B.add([(x, y, z) for x, z in I] + [(x, y, z) for x, z in E], [(k + 1, k, N + 1 + k, N + 2 + k) for k in range(N)],
          mt if vous_back else back)
    if vous_back:
        B.add([(x, y, z) for x, z in E] + [(x, yb, z) for x, z in E], [(k + 1, k, N + 1 + k, N + 2 + k) for k in range(N)], mt)
    for yy, m, rev in ((yf, wall, False), (yb, back, True)):       # wall slab: upright strips above each segment + two sides
        V = [(x, yy, z) for x, z in E] + [(x, yy, zt) for x, z in E]
        F = [(k, k + 1, N + 2 + k, N + 1 + k) for k in range(N)]
        b = len(V); V += [(lo, yy, zs), (lo, yy, zt), (hi, yy, zs), (hi, yy, zt)]
        F += [(N, b, b + 1, 2 * N + 1), (b + 2, 0, N + 1, b + 3)]
        B.add(V, [f[::-1] for f in F] if rev else F, m)
    B.add([(lo, yf, zt), (hi, yf, zt), (hi, yb, zt), (lo, yb, zt)], [(0, 1, 2, 3)], back)
    B.add([(lo, yf, zs), (x0, yf, zs), (x0, yb, zs), (lo, yb, zs), (x1, yf, zs), (hi, yf, zs), (hi, yb, zs), (x1, yb, zs)],
          [(3, 2, 1, 0), (7, 6, 5, 4)], wall)
    if hood:
        E2 = full(c, h, zs, rise, w + hw, n)
        rows = [[(x, yf, z) for x, z in E], [(x, yf + hood, z) for x, z in E], [(x, yf + hood * 0.75, z) for x, z in E2],
                [(x, yf, z) for x, z in E2]]
        V = [p for r in rows for p in r]
        F = [(r * (N + 1) + k, r * (N + 1) + k + 1, (r + 1) * (N + 1) + k + 1, (r + 1) * (N + 1) + k)
             for r in range(3) for k in range(N)]
        B.add(V, F, hood_mat)
    return zs + half(h, rise, w + (hw if hood else 0), n)[-1][1]


# ---------------------------------------------------------------- parapet crown

def _mirror(hf):
    return [(x, z) for x, z in hf] + [(-x, z) for x, z in reversed(hf) if x > 1e-6]


LILI = [(0.150, 0.0), (0.110, 0.06), (0.060, 0.12), (0.075, 0.17), (0.150, 0.20), (0.178, 0.255), (0.150, 0.31), (0.080, 0.325),
        (0.098, 0.37), (0.062, 0.45), (0.0, 0.55)]
TANGGA = [(0.29, 0.0), (0.29, 0.20), (0.195, 0.20), (0.195, 0.40), (0.10, 0.40), (0.10, 0.60)]


def crown(B, x0, x1, pitch, z, y0, y1, hf, m, scale=1.0):
    """Row of crown merlons along x0..x1 (whole number, spacing ± pitch)."""
    n = max(1, round((x1 - x0) / pitch)); d = (x1 - x0) / n
    for k in range(n):
        c = x0 + (k + 0.5) * d
        B.plate([(c + x * scale, z + zz * scale) for x, zz in _mirror(hf)][::-1], y1, y0, m)


# ================================================================================================= portico prototypes

def column_ott(D, var):
    """Ottoman column: square plinth, chamfered base, dark ring, tapering marble shaft (round or octagonal),
    neck ring, flaring tiered capital, stone impost block."""
    B = Bag(); F, top, spr, imp = D['floor'], D['col_top'], D['spring'], D['imp']; r = D['col_r']
    B.box(-0.43, 0.43, -0.43, 0.43, F, F + 0.16, 'arcades_dinding', bev=0.02)
    k = 0.586
    zb = F + 0.95 + 0.12 * var
    B.loft8([(0.37, 0.05, F + 0.16), (0.37, 0.06, F + 0.42), (0.345, 0.10, F + 0.47), (0.33, 0.33 * k * 0.6, zb - 0.22),
             (0.30, 0.30 * k, zb - 0.05), (0.305, 0.305 * k, zb)], 'arcades_hias')
    ring = [(r + 0.025, 0), (r + 0.045, 0.03), (r + 0.045, 0.09), (r + 0.02, 0.12)]
    B.lathe([(a, zb + z) for a, z in ring], 20, 'arcades_cincin')
    zn = top - 0.62
    seg, sm = (8, False) if var == 1 else (24, True)
    ph = math.pi / 8 if seg == 8 else 0.0
    q = 1.0 / math.cos(math.pi / 8) * 0.96 if seg == 8 else 1.0
    B.lathe([(r * 1.0 * q, zb + 0.10), (r * 1.01 * q, zb + 1.2), (r * 0.97 * q, (zb + zn) / 2 + 0.5), (r * 0.90 * q, zn)], seg, 'arcades_marmer',
            smooth=sm, phase=ph, cap=False)
    if var == 2:                                                # jointed shaft: middle ring
        zm = zb + 2.15
        B.lathe([(a, zm + z * 0.7) for a, z in ring], 20, 'arcades_cincin')
    B.lathe([(a - 0.025, zn + z) for a, z in ring], 20, 'arcades_cincin')
    z = zn + 0.12
    if var == 1:                                                # tiered capital (simple muqarnas): octagon -> square
        B.loft8([(0.235, 0.235 * k, z), (0.27, 0.27 * k, z + 0.14), (0.262, 0.262 * k, z + 0.145), (0.315, 0.315 * k * 0.8, z + 0.29),
                 (0.305, 0.305 * k * 0.8, z + 0.295), (0.365, 0.365 * k * 0.5, z + 0.44), (0.40, 0.05, z + 0.50)], 'arcades_hias')
    else:
        B.loft8([(0.235, 0.235 * k, z), (0.24, 0.24 * k, z + 0.10), (0.285, 0.285 * k * 0.9, z + 0.27), (0.35, 0.35 * k * 0.55, z + 0.42),
                 (0.385, 0.06, z + 0.48), (0.385, 0.04, z + 0.50)], 'arcades_hias')
    h = imp / 2
    B.stack([(-0.41, 0.41, -0.41, 0.41, top), (-0.41, 0.41, -0.41, 0.41, top + 0.10), (-0.37, 0.37, -0.37, 0.37, top + 0.13),
             (-0.37, 0.37, -0.37, 0.37, spr - 0.13), (-h - 0.03, h + 0.03, -h - 0.03, h + 0.03, spr - 0.08),
             (-h - 0.03, h + 0.03, -h - 0.03, h + 0.03, spr)], 'arcades_batu')
    return B


def column_abb(D, var):
    """Reused marble column, Abbasid: plinths of differing height, moulded base (torus), tapering shaft of random colour,
    simplified Roman-style capital (two tiers of leaves and volutes), impost block."""
    B = Bag(); top, spr, imp = D['col_top'], D['spring'], D['imp']; r = D['col_r']
    ped = (0.18, 0.42, 0.10, 0.62)[var]
    B.box(-0.44, 0.44, -0.44, 0.44, 0.0, ped, 'arcades_hias' if var in (1, 3) else 'arcades_dinding_abb', bev=0.02)
    z = ped
    B.lathe([(0.41, z), (0.43, z + 0.05), (0.41, z + 0.10), (0.35, z + 0.13), (0.345, z + 0.17), (0.38, z + 0.205), (0.36, z + 0.25),
             (r + 0.02, z + 0.28)], 24, 'arcades_hias')
    zc = top - (0.72, 0.66, 0.80, 0.60)[var]
    rb, rt = ((0.30, 0.262), (0.285, 0.25), (0.31, 0.27), (0.275, 0.25))[var]
    B.lathe([(rb + 0.02, z + 0.28), (rb, z + 0.34), (rb * 1.005, z + 1.5), (rb * 0.97, (z + zc) / 2), (rt, zc - 0.05), (rt + 0.03, zc - 0.03),
             (rt + 0.03, zc)], 24, 'arcades_marmer_abb', cap=False)
    # capital: bell body, two tiers of leaves, abacus
    H = top - zc
    seg = 24
    def daun(a, z, rr):
        u = (z - zc) / H
        w1 = math.cos(8 * a) * 0.5 + 0.5; w2 = math.cos(8 * a + math.pi) * 0.5 + 0.5
        return rr + 0.045 * w1 * max(0.0, 1 - abs(u - 0.34) / 0.10) + 0.05 * w2 * max(0.0, 1 - abs(u - 0.66) / 0.10)
    B.lathe([(rt, zc), (rt + 0.01, zc + 0.20 * H), (rt + 0.035, zc + 0.34 * H), (rt + 0.015, zc + 0.37 * H), (rt + 0.035, zc + 0.52 * H),
             (rt + 0.065, zc + 0.66 * H), (rt + 0.045, zc + 0.69 * H), (rt + 0.10, zc + 0.84 * H)], seg, 'arcades_hias', smooth=False, wob=daun)
    for sx in (-1, 1):                                          # corner volutes
        for sy in (-1, 1):
            B.box(sx * 0.30 - 0.055, sx * 0.30 + 0.055, sy * 0.30 - 0.055, sy * 0.30 + 0.055, zc + 0.70 * H, zc + 0.86 * H, 'arcades_hias')
    B.stack([(-0.34, 0.34, -0.34, 0.34, zc + 0.85 * H), (-0.385, 0.385, -0.385, 0.385, zc + 0.92 * H), (-0.385, 0.385, -0.385, 0.385, top)],
            'arcades_hias')
    h = imp / 2
    B.stack([(-0.35, 0.35, -0.35, 0.35, top), (-0.35, 0.35, -0.35, 0.35, spr - 0.14), (-h, h, -h, h, spr - 0.09), (-h, h, -h, h, spr)],
            'arcades_kapur')
    return B


def pier_ott(D, var):
    """Octagonal pier: base, coursed stone body (lower part partly limewashed), middle moulding, impost block."""
    B = Bag(); F, spr = D['floor'], D['spring']; R = D['pier_r']; ap = R * math.cos(math.pi / 8); k = 0.586
    zi = spr - 0.4
    B.loft8([(ap + 0.10, (ap + 0.10) * k, F), (ap + 0.10, (ap + 0.10) * k, F + 0.30), (ap + 0.02, (ap + 0.02) * k, F + 0.38)], 'arcades_dinding')
    zk = F + 2.55
    B.loft8([(ap, ap * k, F + 0.38), (ap, ap * k, zk)], 'arcades_kapur' if var == 0 else 'arcades_batu')
    B.loft8([(ap + 0.03, (ap + 0.03) * k, zk), (ap + 0.05, (ap + 0.05) * k, zk + 0.05), (ap + 0.03, (ap + 0.03) * k, zk + 0.10)], 'arcades_vous_t')
    B.loft8([(ap, ap * k, zk + 0.10), (ap, ap * k, zi - 0.10), (ap + 0.05, (ap + 0.05) * k, zi - 0.04), (ap + 0.05, (ap + 0.05) * k, zi)], 'arcades_batu')
    h = D['pier_imp'] / 2
    B.stack([(-h + 0.10, h - 0.10, -h + 0.10, h - 0.10, zi), (-h + 0.02, h - 0.02, -h + 0.02, h - 0.02, zi + 0.12),
             (-h + 0.02, h - 0.02, -h + 0.02, h - 0.02, spr - 0.10), (-h - 0.03, h + 0.03, -h - 0.03, h + 0.03, spr - 0.05),
             (-h - 0.03, h + 0.03, -h - 0.03, h + 0.03, spr)], 'arcades_batu')
    return B


def rise_of(h, D, zs, zt):
    return min(h * D['rise_f'], zt - zs - 0.35)                 # formula of greybox._openings_outline


def facade_ott(D, ln, sa, sb):
    """One bay of the Ottoman courtyard face: pointed arch with alternating voussoirs and moulding, horizontal moulding, plain
    panels, drip cornice, parapet blocks, and 9 lily merlons. x from -ln/2 to ln/2, face at +y."""
    B = Bag(); T = D['band_t'] / 2; zs = D['spring']; zr = D['roof'][-1][1]; L2 = ln / 2
    x0, x1 = -L2 + sa, L2 - sb; rise = rise_of((x1 - x0) / 2, D, zs, D['band_top'])
    zt = zr - 0.08
    ap = arch(B, x0, x1, zs, rise, -L2, L2, zt, -T, T, 'arcades_batu', back='arcades_batu', w=0.28, hood=0.06, hw=0.06)
    c = (x0 + x1) / 2                                           # small crest at the top of the moulding
    B.plate([(c + x * 0.62, ap - 0.03 + z * 0.62) for x, z in _mirror(LILI)][::-1], T + 0.07, T, 'arcades_vous_t')
    for z0, z1, p in ((zr - 0.44, zr - 0.36, 0.055), (zr - 0.17, zr - 0.10, 0.07)):
        B.stack([(-L2, L2, T - 0.05, T + p * 0.5, z0), (-L2, L2, T - 0.05, T + p, z0 + 0.03), (-L2, L2, T - 0.05, T + p, z1)], 'arcades_vous_t')
    B.add([(-L2, T + 0.012, zr - 0.36), (L2, T + 0.012, zr - 0.36), (L2, T + 0.012, zr - 0.17), (-L2, T + 0.012, zr - 0.17)], [(1, 0, 3, 2)], 'arcades_lis')
    # drip cornice, projecting 0.14 m with a sloped upper side
    B.stack([(-L2, L2, 0.02, T + 0.05, zr - 0.10), (-L2, L2, 0.02, T + 0.14, zr - 0.03), (-L2, L2, 0.02, T + 0.14, zr + 0.02),
             (-L2, L2, 0.02, T + 0.02, zr + 0.07)], 'arcades_vous_t')
    B.box(-L2, L2, 0.05, T - 0.01, zr + 0.05, zr + 0.17, 'arcades_batu')
    crown(B, -L2, L2, 0.494, zr + 0.17, 0.10, 0.25, LILI, 'arcades_batu')
    B.box(x0 - 0.10, x1 + 0.10, -0.035, 0.035, zs + 0.02, zs + 0.09, 'arcades_besi')      # tie rod
    return B


def inner_ott(D, ln, sa, sb):
    B = Bag(); T = D['band_t'] / 2; zs = D['spring']; L2 = ln / 2
    x0, x1 = -L2 + sa, L2 - sb; rise = rise_of((x1 - x0) / 2, D, zs, D['band_top'])
    arch(B, x0, x1, zs, rise, -L2, L2, D['band_top'], -T, T, 'arcades_kapur_tua', w=0.25, blok=0.36, vp=0.015)
    B.box(x0 - 0.10, x1 + 0.10, -0.03, 0.03, zs + 0.02, zs + 0.08, 'arcades_besi')
    return B


def facade_abb(D, ln, sa, sb):
    """Bay of the Abbasid courtyard face: round arch with alternating voussoirs, plaster field, blind niche above the column,
    carved moulding, teak rafter ends, parapet with stepped merlons."""
    B = Bag(); T = D['band_t'] / 2; zs = D['spring']; zr = D['roof'][-1][1]; L2 = ln / 2
    x0, x1 = -L2 + sa, L2 - sb; h = (x1 - x0) / 2; rise = min(h * D['rise_f'], D['band_top'] - zs - 0.35)
    arch(B, x0, x1, zs, rise, -L2, L2, zr - 0.05, -T, T, 'arcades_kapur', back='arcades_kapur_tua', w=0.36, blok=0.34,
         vous=('arcades_vous_t', 'arcades_vous_abb'), hood=0.045, hw=0.06)
    z = D['band_top']
    B.stack([(-L2, L2, T - 0.05, T + 0.03, z - 0.34), (-L2, L2, T - 0.05, T + 0.05, z - 0.31), (-L2, L2, T - 0.05, T + 0.05, z - 0.28)], 'arcades_kapur')
    B.add([(-L2, T + 0.012, z - 0.28), (L2, T + 0.012, z - 0.28), (L2, T + 0.012, z - 0.02), (-L2, T + 0.012, z - 0.02)], [(1, 0, 3, 2)], 'arcades_lis_abb')
    n = max(1, round(ln / 0.55))
    for k in range(n):                                          # rafter ends
        c = -L2 + (k + 0.5) * ln / n
        B.box(c - 0.07, c + 0.07, T - 0.02, T + 0.27, z + 0.02, z + 0.18, 'teak')
    B.box(-L2, L2, T - 0.02, T + 0.34, z + 0.18, z + 0.25, 'teak')
    B.stack([(-L2, L2, 0.05, T + 0.30, z + 0.25), (-L2, L2, 0.05, T + 0.08, zr - 0.10), (-L2, L2, 0.05, T + 0.02, zr + 0.12)], 'arcades_kapur')
    crown(B, -L2, L2, 0.74, zr + 0.12, 0.08, T, TANGGA, 'arcades_kapur')
    B.box(x0 - 0.12, x1 + 0.12, -0.06, 0.06, zs + 0.0, zs + 0.13, 'teak')          # timber tie beam
    return B


def inner_abb(D, ln, sa, sb):
    B = Bag(); T = D['band_t'] / 2; zs = D['spring']; L2 = ln / 2
    x0, x1 = -L2 + sa, L2 - sb; h = (x1 - x0) / 2; rise = min(h * D['rise_f'], D['band_top'] - zs - 0.35)
    arch(B, x0, x1, zs, rise, -L2, L2, D['band_top'], -T, T, 'arcades_kapur_tua', w=0.30, blok=0.42, vous=('arcades_vous_t', 'arcades_vous_abb'), vp=0.015)
    B.box(x0 - 0.12, x1 + 0.12, -0.055, 0.055, zs, zs + 0.12, 'teak')
    return B


def strip_ott(D):
    """Upright moulding above a face pier: from the impost block to the parapet peg (breaks the merlon row, as in the 1880 photo)."""
    B = Bag(); T = D['band_t'] / 2; zs = D['spring']; zr = D['roof'][-1][1]
    B.box(-0.50, 0.50, T - 0.05, T + 0.13, zs, zr - 0.10, 'arcades_batu')
    for z in (zs + 0.55, zs + 1.75):
        B.box(-0.52, 0.52, T - 0.05, T + 0.16, z, z + 0.09, 'arcades_vous_t')
    B.stack([(-0.53, 0.53, 0.0, T + 0.17, zr - 0.10), (-0.60, 0.60, 0.0, T + 0.26, zr - 0.03), (-0.60, 0.60, 0.0, T + 0.26, zr + 0.03),
             (-0.50, 0.50, 0.0, T + 0.12, zr + 0.08)], 'arcades_vous_t')
    B.stack([(-0.46, 0.46, 0.0, T + 0.08, zr + 0.07), (-0.46, 0.46, 0.0, T + 0.08, zr + 0.62), (-0.52, 0.52, -0.05, T + 0.13, zr + 0.66),
             (-0.52, 0.52, -0.05, T + 0.13, zr + 0.73), (-0.10, 0.10, 0.10, T - 0.08, zr + 0.98)], 'arcades_kapur')
    return B


def medali(abb=False):
    """Plain medallion above a column: raised ring and flat eight-pointed star (no inscription)."""
    B = Bag(); r = 0.32
    V, F, MT = [], [], []
    for rr, y in ((r, 0.0), (r, 0.05), (r - 0.05, 0.055), (r - 0.06, 0.025)):
        V += [(rr * math.cos(TAU * k / 20), y, rr * math.sin(TAU * k / 20)) for k in range(20)]
    for j in range(3):
        F += [(j * 20 + (k + 1) % 20, j * 20 + k, j * 20 + 20 + k, j * 20 + 20 + (k + 1) % 20) for k in range(20)]
    MT = ['arcades_vous_t'] * 60
    F.append(tuple(range(79, 59, -1))); MT.append('arcades_vous_g' if not abb else 'arcades_vous_abb')
    B.add(V, F, MT)
    st = [((0.21 if k % 2 == 0 else 0.115) * math.cos(TAU * k / 16), (0.21 if k % 2 == 0 else 0.115) * math.sin(TAU * k / 16)) for k in range(16)]
    B.plate(st[::-1], 0.045, 0.02, 'arcades_vous_t')
    return B


def relung_abb():
    """Small blind niche in the plaster field between two Abbasid arches."""
    B = Bag(); h, H = 0.20, 0.55
    c = [(x, z) for x, z in full(0.0, h, H, h, 0.0, 5)]
    V = [(x, 0.02, z) for x, z in c] + [(-h, 0.02, 0.0), (h, 0.02, 0.0)]
    B.add(V, [tuple(range(len(V)))], 'arcades_gelap')
    o = full(0.0, h, H, h, 0.075, 5); i = c
    pin = i + [(-h, 0.0)]; pout = o + [(-h - 0.075, -0.02)]
    pin = [(h, 0.0)] + pin; pout = [(h + 0.075, -0.02)] + pout
    n = len(pin)
    V = [(x, 0.07, z) for x, z in pin] + [(x, 0.07, z) for x, z in pout] + [(x, 0.0, z) for x, z in pin] + [(x, 0.0, z) for x, z in pout]
    F = [(k + 1, k, n + k, n + k + 1) for k in range(n - 1)] + [(k, k + 1, 2 * n + k + 1, 2 * n + k) for k in range(n - 1)] + \
        [(n + k + 1, n + k, 3 * n + k, 3 * n + k + 1) for k in range(n - 1)]
    B.add(V, F, 'arcades_vous_t')
    B.box(-h - 0.12, h + 0.12, 0.0, 0.11, -0.08, 0.0, 'arcades_vous_t')
    return B


def dome(var, D, r=1.5):
    """Low pointed dome (1880 photo: like a tent, slightly convex) on a short drum, with a small tip.
    Height same as greybox: drum drum_h, body (dome_hf + dome_tip) * r."""
    B = Bag(); rnd = random.Random(90 + var); hd = D['drum_h']; H = (D['dome_hf'] + D['dome_tip']) * r
    ph = [(rnd.uniform(0, TAU), rnd.randint(2, 5), rnd.uniform(0.4, 1.0), rnd.uniform(1.5, 4.0)) for _ in range(5)]
    def wob(a, z, rr):
        s = sum(k * math.sin(n * a + p + q * z) for p, n, k, q in ph) / 3.0
        return rr + (0.022 + 0.008 * (var % 3)) * s * min(1.0, rr / 0.5)
    p = 1.34 + 0.08 * (var % 3)
    prof = [(r + 0.14, -0.10), (r + 0.10, 0.03), (r + 0.075, 0.09), (r + 0.07, hd - 0.05), (r + 0.10, hd - 0.015), (r + 0.085, hd + 0.02),
            (r + 0.0, hd + 0.05)]
    nz = 13
    for k in range(1, nz + 1):
        q = 1 - k / nz; rr = r * q ** 0.93
        z = hd + 0.05 + (H - 0.05) * (1 - (rr / r) ** p) if k < nz else hd + H
        prof.append((max(rr, 0.045), z))
    B.lathe(prof, 44, 'arcades_kubah', wob=wob)
    z = hd + H - 0.03
    B.lathe([(0.075, z), (0.06, z + 0.05), (0.022, z + 0.08), (0.02, z + 0.13), (0.055, z + 0.17), (0.06, z + 0.20), (0.045, z + 0.235),
             (0.016, z + 0.26), (0.016, z + 0.30), (0.036, z + 0.325), (0.03, z + 0.355), (0.010, z + 0.38), (0.003, z + 0.50)], 8,
            'arcades_timah' if var % 2 else 'arcades_kapur_tua')
    return B


def roof_tile(du, dv, z0, z1, r=0.0, m='arcades_atap', cols=None):
    """Roof bay du x dv: gently undulating plaster surface, ring rising to the drum foot (r > 0), valleys at the edges."""
    B = Bag(); n = 16 if r else 6
    V, F = [], []
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = -du / 2 + du * i / n, -dv / 2 + dv * j / n
            e = min(du / 2 - abs(x), dv / 2 - abs(y))
            z = z1
            if r:
                d = math.hypot(x, y) - r
                z += 0.085 * max(0.0, 1 - max(d, 0.0) / 0.42) ** 2 - 0.035 * max(0.0, 1 - e / 0.30)
                B.lembah[len(V)] = max(0.0, 1 - e / 0.32) * 0.8
            V.append((x, y, z))
    F = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    B.add(V, F, m, True)
    X, Y = du / 2, dv / 2; zb = z1 - 0.04 if r else z1
    cols = cols or [(z0, zb, 'arcades_kapur_tua')]
    for a, b, mm in cols:
        B.add([(-X, -Y, a), (X, -Y, a), (X, Y, a), (-X, Y, a), (-X, -Y, b), (X, -Y, b), (X, Y, b), (-X, Y, b)],
              [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mm)
    B.add([(-X, -Y, z0), (X, -Y, z0), (X, Y, z0), (-X, Y, z0)], [(3, 2, 1, 0)], cols[0][2])
    return B


def lampu(k):
    """Glass oil lamp on chains: 0 = small bowl in a row (short hanger), 1 = large lamp on three chains."""
    B = Bag()
    s, L = ((0.85, 1.15), (1.35, 2.3))[k]
    B.lathe([(0.012, -L + 0.30 * s), (0.012, 0.0)], 5, 'arcades_besi')
    for a in range(3):                                          # three chains to the lamp rim
        x, y = 0.105 * s * math.cos(TAU * a / 3), 0.105 * s * math.sin(TAU * a / 3); z0, z1 = -L + 0.10 * s, -L + 0.31 * s
        B.add([(x - 0.008, y, z0), (x + 0.008, y, z0), (0.008, 0, z1), (-0.008, 0, z1)], [(0, 1, 2, 3)], 'arcades_besi')
    B.lathe([(0.02, -L - 0.17 * s), (0.055 * s, -L - 0.15 * s), (0.10 * s, -L - 0.05 * s), (0.085 * s, -L + 0.02 * s), (0.115 * s, -L + 0.11 * s)], 12,
            'arcades_kaca', cap=False)
    B.lathe([(0.12 * s, -L + 0.10 * s), (0.125 * s, -L + 0.115 * s), (0.105 * s, -L + 0.12 * s)], 12, 'arcades_kuningan', cap=False)
    return B


def pilaster(D, m, w, d):
    """Support on the inner wall face; +y = away from the wall."""
    B = Bag(); F, spr = D['floor'], D['spring']
    B.box(-w / 2 - 0.04, w / 2 + 0.04, 0.0, d + 0.04, F, F + 0.35, 'arcades_dinding', bev=0.02)
    B.box(-w / 2, w / 2, 0.0, d, F + 0.3, spr - 0.12, m)
    B.stack([(-w / 2, w / 2, 0.0, d, spr - 0.16), (-w / 2 - 0.06, w / 2 + 0.06, 0.0, d + 0.06, spr - 0.08), (-w / 2 - 0.06, w / 2 + 0.06, 0.0, d + 0.06, spr)],
            'arcades_vous_t')
    return B


def jendela(k):
    """Outer wall window: stone sill, dark recess, wooden lattice; k 0 = pointed arch, 1 = small square (air vent)."""
    B = Bag()
    if k == 0:
        h, H = 0.48, 1.25; c = full(0.0, h, H, h * 1.25, 0.0, 6); o = full(0.0, h, H, h * 1.25, 0.14, 6)
        V = [(x, 0.01, z) for x, z in c] + [(-h, 0.01, 0.0), (h, 0.01, 0.0)]
        B.add(V, [tuple(range(len(V)))], 'arcades_gelap')
        pin = [(h, 0.0)] + c + [(-h, 0.0)]; pout = [(h + 0.14, 0.0)] + o + [(-h - 0.14, 0.0)]; n = len(pin)
        V = [(x, 0.09, z) for x, z in pin] + [(x, 0.09, z) for x, z in pout] + [(x, 0.0, z) for x, z in pin] + [(x, 0.0, z) for x, z in pout]
        F = [(q + 1, q, n + q, n + q + 1) for q in range(n - 1)] + [(q, q + 1, 2 * n + q + 1, 2 * n + q) for q in range(n - 1)] + \
            [(n + q + 1, n + q, 3 * n + q, 3 * n + q + 1) for q in range(n - 1)]
        B.add(V, F, 'arcades_vous_t')
        for x in (-0.32, -0.16, 0.0, 0.16, 0.32):
            B.box(x - 0.018, x + 0.018, 0.012, 0.045, 0.0, H + 0.18, 'teak')
        for z in (0.22, 0.44, 0.66, 0.88, 1.10):
            B.box(-h, h, 0.012, 0.04, z - 0.015, z + 0.015, 'teak')
        B.box(-h - 0.2, h + 0.2, 0.0, 0.16, -0.10, 0.0, 'arcades_vous_t')
    else:
        B.box(-0.28, 0.28, 0.0, 0.05, -0.06, 0.66, 'arcades_kapur')
        B.add([(-0.2, 0.055, 0.02), (0.2, 0.055, 0.02), (0.2, 0.055, 0.58), (-0.2, 0.055, 0.58)], [(1, 0, 3, 2)], 'arcades_gelap')
        for x in (-0.1, 0.0, 0.1):
            B.box(x - 0.015, x + 0.015, 0.055, 0.075, 0.02, 0.58, 'teak')
    return B


# ================================================================================================= gates

CORAK = [('arcades_batu', 'arcades_putih'), ('arcades_batu', 'arcades_merah'), ('arcades_dinding', 'arcades_biru'), ('arcades_batu', 'arcades_kuning')]


def gate(D, n, drop, corak, WT, abb=False):
    """A gate of n arches (dimensions of greybox._gate): projecting portal frame with base, moulding, and panel recesses; dividing
    piers with imposts; two-faced arched slab with voussoirs; faded colour bands; plain geometric moulding; cornice
    and crown; corner pegs with small domes; threshold at street level and steps down to the portico."""
    B = Bag(); g = D['gate']; W = n * plan.GATE_ARCH_W; pw, po, pp = g['pw'], g['po'], g['pp']
    ow = (W - (n - 1) * pp) / n; zs = drop + g['spring']; top = g['top']; F = D['floor']
    ba, c1 = CORAK[corak % len(CORAK)] if not abb else ('arcades_dinding_abb', 'arcades_kapur')
    yb, yf = -WT - 0.15, po
    s0 = -W / 2
    zb = [0.0, zs * 0.34, zs * 0.62, zs, zs + 0.45 * (top - zs), top]
    for sg in (-1, 1):                                           # portal frame
        xa, xb = sorted((sg * W / 2, sg * (W / 2 + pw)))
        B.box(xa - 0.06, xb + 0.06, yb - 0.05, yf + 0.08, 0.0, drop + 0.55, ba, bev=0.04)
        if abb:
            B.box(xa, xb, yb, yf, drop + 0.5, top, ba)
        else:                                                   # alternating faded coloured stone bands
            z, k = drop + 0.5, 0
            while z < top - 0.01:
                z1 = min(z + (0.81 if k % 2 == 0 else 0.27), top)
                B.box(xa, xb, yb, yf, z, z1, ba if k % 2 == 0 else c1); z = z1; k += 1
        xc = (xa + xb) / 2                                      # narrow panel recess
        for z0, z1 in ((drop + 1.1, zs - 0.4), (zs + 0.5, top - 1.6)):
            hh = 0.24; cc = full(xc, hh, z1 - hh * 1.3, hh * 1.3, 0.0, 5)
            for yy, sgn in ((yf + 0.012, 1), (yb - 0.012, -1)):
                V = [(x, yy, z) for x, z in cc] + [(xc - hh, yy, z0), (xc + hh, yy, z0)]
                f = tuple(range(len(V))); B.add(V, [f if sgn > 0 else f[::-1]], 'arcades_kapur_tua')
        B.box(xa - 0.05, xb + 0.05, yb - 0.05, yf + 0.06, zs - 0.10, zs + 0.06, 'arcades_vous_t')
    y0, y1 = -WT, 0.10
    for k in range(n):
        xa = s0 + k * (ow + pp); xb = xa + ow
        lo = s0 if k == 0 else xa - pp / 2; hi = s0 + W if k == n - 1 else xb + pp / 2
        if k:                                                   # dividing pier
            B.box(xa - pp - 0.05, xa + 0.05, y0 - 0.05, y1 + 0.05, 0.0, drop + 0.45, ba, bev=0.04)
            B.box(xa - pp, xa, y0, y1, drop + 0.4, zs - 0.14, ba)
            B.box(xa - pp - 0.05, xa + 0.05, y0 - 0.05, y1 + 0.05, zs - 0.16, zs, 'arcades_vous_t')
        h = ow / 2; rise = min(h * g['rise_f'], top - zs - 0.35)
        zz = top - (1.55 if not abb else 0.7)
        arch(B, xa, xb, zs, rise, lo, hi, max(zz, zs + rise + 0.62), y0 - 0.13, y1 + 0.02, ba, w=0.40, blok=0.36,
             vous=('arcades_vous_t', 'arcades_vous_abb' if abb else 'arcades_vous_g'), hood=0.06, vous_back=True)
    zz = max(top - (1.55 if not abb else 0.7), zs + min(ow / 2 * g['rise_f'], top - zs - 0.35) + 0.62)
    # upper field: moulding - plain geometric panel - moulding
    B.box(s0, s0 + W, y0 - 0.13, y1 + 0.02, zz - 0.02, top, ba)
    for yy, sg in ((y1 + 0.02, 1), (y0 - 0.13, -1)):
        a, b = sorted((yy, yy + sg * 0.07)); B.box(s0, s0 + W, a, b, zz, zz + 0.10, 'arcades_vous_t')
        if top - zz > 0.8:
            B.box(s0, s0 + W, a, b, top - 0.42, top - 0.32, 'arcades_vous_t')
            y = yy + sg * 0.012; V = [(s0, y, zz + 0.10), (s0 + W, y, zz + 0.10), (s0 + W, y, top - 0.42), (s0, y, top - 0.42)]
            B.add(V, [(1, 0, 3, 2) if sg > 0 else (0, 1, 2, 3)], 'arcades_lis')
    if g['cornice']:
        a, b = s0 - pw - 0.3, s0 + W + pw + 0.3
        B.stack([(a + 0.22, b - 0.22, yb - 0.08, yf + 0.08, top), (a, b, -WT - 0.45 + 0.15, yf + 0.3, top + 0.14), (a, b, -WT - 0.3, yf + 0.3, top + 0.26),
                 (a + 0.12, b - 0.12, -WT - 0.18, yf + 0.18, top + 0.35)], 'arcades_kapur')
        q = pw / 2 + 0.45
        crown(B, s0 - pw / 2 + q, s0 + W + pw / 2 - q, 0.56, top + 0.34, yf - 0.12, yf + 0.04, LILI, 'arcades_kapur', 1.1)
        crown(B, s0 - pw / 2 + q, s0 + W + pw / 2 - q, 0.56, top + 0.34, -WT - 0.06, -WT + 0.10, LILI, 'arcades_kapur', 1.1)
        yc = -WT / 2 + po / 2
        for x in (s0 - pw / 2, s0 + W + pw / 2):               # corner pegs
            B.stack([(x - 0.4, x + 0.4, yc - 0.4, yc + 0.4, top + 0.33), (x - 0.4, x + 0.4, yc - 0.4, yc + 0.4, top + 0.80),
                     (x - 0.46, x + 0.46, yc - 0.46, yc + 0.46, top + 0.85), (x - 0.46, x + 0.46, yc - 0.46, yc + 0.46, top + 0.92)], 'arcades_kapur')
            B.lathe([(0.36, top + 0.92), (0.35, top + 1.02), (0.27, top + 1.17), (0.14, top + 1.27), (0.04, top + 1.32), (0.04, top + 1.42), (0.004, top + 1.62)],
                    14, 'arcades_kubah', cx=x, cy=yc)
    else:
        B.stack([(s0 - pw - 0.08, s0 + W + pw + 0.08, yb - 0.08, yf + 0.08, top - 0.02), (s0 - pw - 0.08, s0 + W + pw + 0.08, yb - 0.08, yf + 0.08, top + 0.10)],
                'arcades_kapur')
        crown(B, s0 - pw, s0 + W + pw, 0.74, top + 0.10, yf - 0.25, yf - 0.02, TANGGA, 'arcades_kapur')
    if g['steps'] and drop > F:
        B.box(s0, s0 + W, -WT, 1.5, 0.0, drop, 'arcades_ambang', bev=0.02)
        ns = max(1, round((drop - F) / 0.16)); rs = (drop - F) / ns
        for k in range(1, ns):                                  # steps with nosing
            z = drop - k * rs
            B.box(s0, s0 + W, -WT - k * 0.32, -WT - (k - 1) * 0.32 + 0.01, 0.0, z - 0.035, 'arcades_ambang')
            B.box(s0, s0 + W, -WT - k * 0.32 - 0.025, -WT - (k - 1) * 0.32 + 0.01, z - 0.035, z, 'arcades_ambang', bev=0.008)
        for sg in (-1, 1):                                      # stair cheeks
            x = sg * (W / 2 + 0.17); ln = (ns - 1) * 0.32
            if ln > 0.3:
                B.stack([(x - 0.17, x + 0.17, -WT - ln - 0.1, -WT, 0.0), (x - 0.17, x + 0.17, -WT - ln - 0.1, -WT, F + 0.30),
                         (x - 0.17, x + 0.17, -WT - 0.25, -WT, drop + 0.35), (x - 0.17, x + 0.17, -WT - 0.20, -WT, drop + 0.36)], 'arcades_kapur')
    return B


def wide_arcade(D, WT, s0, s1, piers, flip, abb=False):
    """Wide opening to an annex courtyard (greybox._arcade): stone piers on the wall line and arches between them.
    x = s (or -s when flip), y = 0 at the outer wall face, inwards to -WT."""
    B = Bag(); hw = D['arcade_pier'] / 2; zs = D['spring']; top = D['wall_h']
    ba = 'arcades_dinding_abb' if abb else 'arcades_batu'
    q = [(-s if flip else s) for s in piers]; q.sort(); a, b = sorted((-s0, -s1) if flip else (s0, s1))
    for p in q:
        B.box(p - hw - 0.06, p + hw + 0.06, -WT - 0.06, 0.06, 0.0, 0.65, ba, bev=0.04)
        B.box(p - hw, p + hw, -WT, 0.0, 0.6, zs - 0.18, ba)
        B.box(p - hw - 0.06, p + hw + 0.06, -WT - 0.06, 0.06, zs - 0.20, zs, 'arcades_vous_t')
    ed = [a] + [p for p in q for _ in (0, 1)] + [b]
    kind_round = D['arch'] == 'round'
    for k in range(len(q) + 1):
        x0 = a if k == 0 else q[k - 1] + hw; x1 = b if k == len(q) else q[k] - hw
        lo = a - (0.4 if k == 0 else 0) if k == 0 else q[k - 1]; hi = b + 0.4 if k == len(q) else q[k]
        h = (x1 - x0) / 2; rise = min(h * D['rise_f'], top - zs - 0.35)
        arch(B, x0, x1, zs, rise, lo, hi, top, -WT, 0.0, ba, w=0.36, vous=('arcades_vous_t', 'arcades_vous_abb' if abb else 'arcades_vous_g'), hood=0.05)
    B.stack([(a, b, -WT - 0.10, 0.10, top - 0.02), (a, b, -WT - 0.10, 0.10, top + 0.10), (a, b, -WT + 0.05, -0.05, top + 0.18)], 'arcades_kapur')
    for y0, y1 in ((-0.20, -0.05), (-WT + 0.05, -WT + 0.20)):
        crown(B, a, b, 0.74 if abb else 0.5, top + 0.17, y0, y1, TANGGA if abb else LILI, 'arcades_kapur' if abb else 'arcades_batu')
    return B


# ================================================================================================= minarets

def _pintu_menara(B, r, z, w, h, n, ph=0.0, m='arcades_gelap'):
    """Dark arched opening in a round shaft, with a thin frame."""
    for k in range(n):
        a = ph + TAU * k / n; c, s = math.cos(a), math.sin(a)
        rr = math.sqrt(max(r * r - (w / 2) ** 2, 0.01))
        cc = full(0.0, w / 2, h - w * 0.62, w * 0.62, 0.0, 4)
        oo = full(0.0, w / 2, h - w * 0.62, w * 0.62, 0.09, 4)
        tr = lambda x, d, zz: ((rr + d) * c - x * s, (rr + d) * s + x * c, z + zz)
        V = [tr(x, 0.05, q) for x, q in cc] + [tr(-w / 2, 0.05, 0), tr(w / 2, 0.05, 0)]
        B.add(V, [tuple(range(len(V)))], m)
        pin = [(w / 2, 0.0)] + cc + [(-w / 2, 0.0)]; po = [(w / 2 + 0.09, 0.0)] + oo + [(-w / 2 - 0.09, 0.0)]; q = len(pin)
        V = [tr(x, 0.09, zz) for x, zz in pin] + [tr(x, 0.09, zz) for x, zz in po] + [tr(x, -0.10, zz) for x, zz in po]
        B.add(V, [(j, j + 1, q + j + 1, q + j) for j in range(q - 1)] + [(q + j, q + j + 1, 2 * q + j + 1, 2 * q + j) for j in range(q - 1)], 'arcades_vous_t')


def _balkon(B, r, zf, s, m, seg=16, rail=0.9):
    """Balcony: three tiers of serrated corbels (simple muqarnas), floor, balustrade with posts."""
    ro = r + 0.85 * s
    n = 2 * seg
    for k in range(3):                                          # corbel tiers: alternating stars
        a0, a1 = r + (ro - r) * (k / 3.0) ** 1.1, r + (ro - r) * ((k + 1) / 3.0) ** 1.1
        z0, z1 = zf - 0.95 * s + 0.30 * s * k, zf - 0.95 * s + 0.30 * s * (k + 1)
        ph = (k % 2) * math.pi / seg
        V = []
        for z, ra, rb in ((z0, a0 * 0.985, a0 * 0.985), (z0 + 0.12 * s, a0 + 0.02, a0 + (a1 - a0) * 0.55), (z1 - 0.03, a1 - 0.10 * s, a1), (z1, a1 - 0.10 * s, a1)):
            V += [((ra if i % 2 else rb) * math.cos(ph + TAU * i / n), (ra if i % 2 else rb) * math.sin(ph + TAU * i / n), z) for i in range(n)]
        F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(3) for i in range(n)]
        F.append(tuple(3 * n + i for i in range(n)))
        B.add(V, F, m if k % 2 == 0 else 'arcades_vous_t')
    B.lathe([(ro - 0.05, zf - 0.06), (ro + 0.06, zf - 0.02), (ro + 0.06, zf + 0.07), (ro - 0.02, zf + 0.10)], 2 * seg, 'arcades_vous_t')
    for i in range(seg):                                        # railing: posts, pierced panels
        a = TAU * (i + 0.5) / seg; c, q = math.cos(a), math.sin(a); rr = ro - 0.04
        P = lambda x, d, z: ((rr + d) * c - x * q, (rr + d) * q + x * c, z)
        def bx(x0, x1, d0, d1, z0, z1, mm):
            V = [P(x0, d0, z0), P(x1, d0, z0), P(x1, d1, z0), P(x0, d1, z0), P(x0, d0, z1), P(x1, d0, z1), P(x1, d1, z1), P(x0, d1, z1)]
            B.add(V, [(0, 1, 2, 3), (7, 6, 5, 4), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)], mm)
        wd = TAU * rr / seg
        bx(-0.055, 0.055, -0.06, 0.05, zf + 0.08, zf + rail + 0.10, m)
        bx(-wd / 2, wd / 2, -0.03, 0.03, zf + 0.08, zf + 0.30, m)
        bx(-wd / 2, wd / 2, -0.05, 0.05, zf + rail - 0.08, zf + rail, 'arcades_vous_t')
        for x in (-0.33 * wd, -0.17 * wd, 0.17 * wd, 0.33 * wd):
            bx(x - 0.022, x + 0.022, -0.02, 0.02, zf + 0.28, zf + rail - 0.06, m)


def _ujung(B, z0, z1, s=1.0, sabit=True):
    """Gilded finial: stacked balls and a small crescent."""
    H = z1 - z0; k = H / 1.6
    B.lathe([(0.10 * s, z0 - 0.15), (0.16 * s, z0), (0.06 * s, z0 + 0.06 * k), (0.05 * s, z0 + 0.16 * k), (0.17 * s, z0 + 0.27 * k), (0.19 * s, z0 + 0.36 * k),
             (0.14 * s, z0 + 0.46 * k), (0.045 * s, z0 + 0.54 * k), (0.045 * s, z0 + 0.62 * k), (0.12 * s, z0 + 0.70 * k), (0.11 * s, z0 + 0.79 * k),
             (0.035 * s, z0 + 0.88 * k), (0.03 * s, z0 + 1.10 * k)], 12, 'arcades_emas')
    if sabit:
        zc, R = z0 + 1.34 * k, 0.24 * k; n = 14
        out = [(R * math.cos(a), R * math.sin(a)) for a in [math.radians(-235 + 290 * i / n) for i in range(n + 1)]]
        inn = [(0.80 * R * math.cos(a), 0.17 * R + 0.80 * R * math.sin(a)) for a in [math.radians(-222 + 264 * i / n) for i in range(n + 1)]]
        V = [(x, y, zc + z) for y in (-0.03, 0.03) for x, z in out + inn]; q = n + 1
        F = [(i, i + 1, q + i + 1, q + i) for i in range(n)] + [(2 * q + i + 1, 2 * q + i, 3 * q + i, 3 * q + i + 1) for i in range(n)]
        F += [(i + 1, i, 2 * q + i, 2 * q + i + 1) for i in range(n)] + [(q + i, q + i + 1, 3 * q + i + 1, 3 * q + i) for i in range(n)]
        B.add(V, F, 'arcades_emas')


GAYA = {   # minaret key: shaft (two ring colours, course height), base, cap
    'salam':        dict(sil=('arcades_batu_sil', 'arcades_putih_sil'), lapis=(1.15, 0.36), kaki=('arcades_batu', 'arcades_putih'), tudung='arcades_timah', n=16),
    'ali':          dict(sil=('arcades_kuning_sil', 'arcades_merah_sil'), lapis=(0.95, 0.45), kaki=('arcades_batu', 'arcades_kuning'), tudung='arcades_timah', n=16),
    'qaitbay':      dict(sil=('arcades_batu_abb_sil', 'arcades_batu_sil'), lapis=(0.62, 0.62), kaki=('arcades_dinding', 'arcades_merah'), tudung='arcades_kapur', n=8),
    'wada':         dict(sil=('arcades_putih_sil', 'arcades_putih_sil'), lapis=(2.4, 0.3), kaki=('arcades_kapur', 'arcades_putih'), tudung='arcades_timah', n=24),
    'umrah':        dict(sil=('arcades_putih_sil', 'arcades_biru_sil'), lapis=(1.30, 0.42), kaki=('arcades_batu', 'arcades_biru'), tudung='arcades_kapur', n=16),
    'ziyadah':      dict(sil=('arcades_batu_sil', 'arcades_putih_sil'), lapis=(0.62, 0.40), kaki=('arcades_batu', 'arcades_putih'), tudung='arcades_timah', n=24),
    'sulaimaniyah': dict(sil=('arcades_putih_sil', 'arcades_merah_sil'), lapis=(1.70, 0.34), kaki=('arcades_kapur', 'arcades_merah'), tudung='arcades_timah', n=16),
}


def minaret_ott(nm, H, small=False):
    """Ottoman minaret (mass of greybox.minaret_ott): square base with niches, octagonal transition, shaft with rings of faded
    colour, 2-3 corbelled balconies, pointed lead cap, gilded finial. Seven different styles (GAYA)."""
    B = Bag(); g = GAYA[nm]; s = 0.78 if small else 1.0; zb = 0.26 * H; b = 2.4 * s
    k1, k2 = g['kaki']; m1, m2 = g['sil']; la, lb = g['lapis']; seg = g['n']; seg_s = max(seg, 24) if seg != 8 else 8
    # base
    B.box(-b - 0.12, b + 0.12, -b - 0.12, b + 0.12, 0.0, 1.0, 'arcades_dinding', bev=0.10)
    z, k = 0.9, 0
    while z < zb - 0.02:
        z1 = min(z + (1.62 if k % 2 == 0 else 0.31), zb); B.box(-b, b, -b, b, z, z1, k1 if k % 2 == 0 else k2); z = z1; k += 1
    B.stack([(-b - 0.02, b + 0.02, -b - 0.02, b + 0.02, zb - 0.35), (-b - 0.14, b + 0.14, -b - 0.14, b + 0.14, zb - 0.22), (-b - 0.14, b + 0.14, -b - 0.14, b + 0.14, zb - 0.10),
             (-b, b, -b, b, zb)], 'arcades_vous_t')
    zr = 5.6
    for a in range(4):                                          # arched niche on each face of the base, above the portico roof
        c, q = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
        for x0 in (-0.95 * s, 0.95 * s):
            hh = 0.42 * s; zt = zb - 0.75; cc = full(x0, hh, zt - hh * 1.3, hh * 1.3, 0.0, 5); oo = full(x0, hh, zt - hh * 1.3, hh * 1.3, 0.10, 5)
            P = lambda x, d, z: ((b + d) * c - x * q, (b + d) * q + x * c, z)
            z0 = max(zr, zt - 3.4)
            V = [P(x, 0.012, z) for x, z in cc] + [P(x0 - hh, 0.012, z0), P(x0 + hh, 0.012, z0)]
            B.add(V, [tuple(range(len(V)))], 'arcades_kapur_tua')
            zc = z0 + 0.9
            B.add([P(x0 - 0.13, 0.02, zc), P(x0 + 0.13, 0.02, zc), P(x0 + 0.13, 0.02, zc + 0.95), P(x0 - 0.13, 0.02, zc + 0.95)], [(0, 1, 2, 3)], 'arcades_gelap')
            pin = [(x0 + hh, z0)] + cc + [(x0 - hh, z0)]; po = [(x0 + hh + 0.1, z0)] + oo + [(x0 - hh - 0.1, z0)]; n = len(pin)
            V = [P(x, 0.06, z) for x, z in pin] + [P(x, 0.06, z) for x, z in po] + [P(x, 0.0, z) for x, z in po]
            B.add(V, [(j, j + 1, n + j + 1, n + j) for j in range(n - 1)] + [(n + j, n + j + 1, 2 * n + j + 1, 2 * n + j) for j in range(n - 1)], 'arcades_vous_t')
    # transition square -> octagon -> round
    r8 = 2.5 * s * math.cos(math.pi / 8)
    B.loft8([(b, 0.02, zb), (b * 0.99, b * 0.30, zb + 0.55 * s), (r8 * 0.97, r8 * 0.97 * 0.586, zb + 1.05 * s), (r8 * 0.90, r8 * 0.90 * 0.586, zb + 1.6 * s)], k1)
    balc = [0.50, 0.68, 0.82] if H >= 38 else [0.58, 0.78]
    r = 1.6 * s; z = zb + 1.6 * s
    B.lathe([(r + 0.28, z - 0.02), (r + 0.30, z + 0.10), (r + 0.12, z + 0.22), (r + 0.02, z + 0.30)], seg_s, 'arcades_vous_t', smooth=seg != 8, phase=math.pi / seg)
    zc = 0.88 * H
    for lv, f in enumerate(balc + [None]):
        zf = f * H if f else zc
        rt = r * 0.96
        prof, zz, k = [], z, 0
        while zz < zf - 0.01:                                    # colour rings
            dz = la if k % 2 == 0 else lb; z1 = min(zz + dz, zf)
            rr = r + (rt - r) * (zz - z) / (zf - z)
            bump = 0.0 if k % 2 == 0 else 0.02
            r1 = r + (rt - r) * (z1 - z) / (zf - z)
            prof += [(rr + bump, zz + 1e-3, m1 if k % 2 == 0 else m2), (r1 + bump, z1 - 1e-3, m2)]
            zz = z1; k += 1
        q = 1 / math.cos(math.pi / 8) if seg == 8 else 1.0
        B.lathe([(p[0] * q, *p[1:]) for p in prof], seg_s, m1, smooth=seg != 8, phase=math.pi / seg)
        if seg == 16 and lv < 2:                                 # fine vertical ribs
            for i in range(8):
                a = TAU * i / 8; B.lathe([(0.075, z + 0.3), (0.075, zf - 1.0)], 6, 'arcades_vous_t', cx=(r * 0.99) * math.cos(a), cy=(r * 0.99) * math.sin(a), cap=False)
        _pintu_menara(B, r, z + (0.12 if lv else 1.2), 0.62 * s, 1.75 * s, 4, ph=0.0 if lv % 2 == 0 else math.pi / 4)
        if lv == 0 and zf - z > 7:                               # stair light slit
            for i in range(5):
                a = 1.2 * i; zz = z + 3.4 + i * (zf - z - 5.0) / 5
                c, w = math.cos(a), math.sin(a); P = lambda x, d, q: ((r * 0.985 + d) * c - x * w, (r * 0.985 + d) * w + x * c, zz + q)
                B.add([P(-0.09, 0.03, 0), P(0.09, 0.03, 0), P(0.09, 0.03, 0.75), P(-0.09, 0.03, 0.75)], [(0, 1, 2, 3)], 'arcades_gelap')
        if f:
            _balkon(B, rt, zf, s, 'arcades_batu_sil' if m1 != 'arcades_putih_sil' else 'arcades_putih_sil', seg=16)
            r *= 0.84; z = zf + 0.02
    # cap
    rt = r * 0.96; zt = 0.975 * H
    B.lathe([(rt + 0.02, zc - 0.35), (rt + 0.10, zc - 0.25), (rt + 0.10, zc - 0.12), (rt + 0.22, zc - 0.03)], 24, 'arcades_vous_t')
    B.lathe([(rt + 0.24, zc - 0.05), (rt + 0.24, zc + 0.02), (rt + 0.12, zc + 0.10)] + [((rt + 0.12) * (1 - q) ** 0.94 + 0.05, zc + 0.10 + (zt - zc - 0.10) * q) for q in (0.15, 0.35, 0.55, 0.75, 0.9, 1.0)],
            24, g['tudung'])
    _ujung(B, zt - 0.12, H, s * 1.1)
    return B


def minaret_abb(H, b=4.6, var=0):
    """Abbasid minaret (mass of greybox.minaret_abb): tapering square shaft with mouldings, blind niches and slits, corbelled upper
    gallery with a stepped crown, arched muezzin room, pyramid cap."""
    B = Bag(); k = b / 5.4; h0, h1 = b / 2, 1.9 * k; ba = 'arcades_dinding_abb'
    B.box(-h0 - 0.1, h0 + 0.1, -h0 - 0.1, h0 + 0.1, 0.0, 0.9, ba, bev=0.1)
    B.box(-h0, h0, -h0, h0, 0.8, 10.2, ba)
    B.stack([(-h0 - 0.10, h0 + 0.10, -h0 - 0.10, h0 + 0.10, 9.95), (-h0 - 0.10, h0 + 0.10, -h0 - 0.10, h0 + 0.10, 10.15), (-h1, h1, -h1, h1, 10.6)], 'arcades_kapur_tua')
    B.box(-h1, h1, -h1, h1, 10.2, H - 4.7, ba)
    zs = [10.6 + (H - 5.2 - 10.6) * i / 3 for i in range(4)]
    for i in range(1, 4):
        z = zs[i]; B.box(-h1 - 0.07, h1 + 0.07, -h1 - 0.07, h1 + 0.07, z - 0.12, z + 0.10, 'arcades_kapur')
    for a in range(4):
        c, q = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2); P = lambda x, d, z: ((h1 + d) * c - x * q, (h1 + d) * q + x * c, z)
        for i in range(3):
            z0, z1 = zs[i] + 0.55, zs[i + 1] - 0.55
            cols = ((-0.72 * k, 0.50 * k), (0.72 * k, 0.50 * k)) if i != 1 else ((0.0, 0.62 * k),)
            for x0, hh in cols:
                cc = full(x0, hh, z1 - hh, hh, 0.0, 5); oo = full(x0, hh, z1 - hh, hh, 0.12, 5)
                B.add([P(x, 0.012, z) for x, z in cc] + [P(x0 - hh, 0.012, z0), P(x0 + hh, 0.012, z0)], [tuple(range(len(cc) + 2))], 'arcades_kapur_tua')
                n = len(cc) + 2; pin = [(x0 + hh, z0)] + cc + [(x0 - hh, z0)]; po = [(x0 + hh + 0.12, z0)] + oo + [(x0 - hh - 0.12, z0)]
                B.add([P(x, 0.07, z) for x, z in pin] + [P(x, 0.07, z) for x, z in po] + [P(x, 0.0, z) for x, z in po],
                      [(j, j + 1, n + j + 1, n + j) for j in range(n - 1)] + [(n + j, n + j + 1, 2 * n + j + 1, 2 * n + j) for j in range(n - 1)], 'arcades_vous_t')
                zm = (z0 + z1) / 2 - 0.3
                B.add([P(x0 - 0.10, 0.02, zm), P(x0 + 0.10, 0.02, zm), P(x0 + 0.10, 0.02, zm + 0.95), P(x0 - 0.10, 0.02, zm + 0.95)], [(0, 1, 2, 3)], 'arcades_gelap')
    e = 2.45 * k
    for i in range(7):                                          # upper gallery corbels
        x = -e + 0.18 + (2 * e - 0.36) * i / 6
        for a in range(4):
            c, q = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
            V = [((d) * c - y * q, (d) * q + y * c, z) for y in (x - 0.09, x + 0.09) for d, z in ((h1 - 0.05, H - 4.95), (h1 + 0.12, H - 4.90), (e - 0.05, H - 4.2), (h1 - 0.05, H - 4.2))]
            B.add(V, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2)], 'arcades_kapur_tua')
    B.box(-e, e, -e, e, H - 4.2, H - 3.8, 'arcades_kapur')
    for a in range(4):                                          # stepped crown
        c, q = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2); T = Bag()
        T.box(-e, e, e - 0.22, e, H - 3.8, H - 3.45, 'arcades_kapur'); crown(T, -e, e, 0.70, H - 3.46, e - 0.20, e - 0.02, TANGGA, 'arcades_kapur', 0.92)
        B.merge(T, 0, 0, 0, a * math.pi / 2)
    w = 1.2 * k
    B.box(-w, w, -w, w, H - 3.8, H - 1.25, 'arcades_kapur')
    for a in range(4):
        c, q = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2); P = lambda x, d, z: ((w + d) * c - x * q, (w + d) * q + x * c, z)
        cc = full(0.0, 0.42 * k, H - 2.3, 0.42 * k, 0.0, 5)
        B.add([P(x, 0.015, z) for x, z in cc] + [P(-0.42 * k, 0.015, H - 3.7), P(0.42 * k, 0.015, H - 3.7)], [tuple(range(len(cc) + 2))], 'arcades_gelap')
    B.stack([(-w - 0.10, w + 0.10, -w - 0.10, w + 0.10, H - 1.30), (-w - 0.14, w + 0.14, -w - 0.14, w + 0.14, H - 1.18), (-w - 0.05, w + 0.05, -w - 0.05, w + 0.05, H - 1.08),
             (-w * 0.55, w * 0.55, -w * 0.55, w * 0.55, H - 0.55), (-0.05, 0.05, -0.05, 0.05, H - 0.12)], 'arcades_kapur')
    B.lathe([(0.07, H - 0.15), (0.09, H - 0.05), (0.03, H + 0.03), (0.005, H + 0.22)], 8, 'arcades_kuningan')
    return B


# ================================================================================================= prototypes and scatterer

class Protos:
    """Named prototypes in the 'arcades_purwa' collection (not linked to the scene); index = name order."""

    def __init__(self):
        old = bpy.data.collections.get('arcades_purwa')
        if old:
            bpy.data.collections.remove(old)
        self.coll = bpy.data.collections.new('arcades_purwa')
        self.id, self.tri, self.obs = {}, {}, {}

    def get(self, name, fn, props=None):
        i = self.id.get(name)
        if i is None:
            i = self.id[name] = len(self.id)
            B = fn(); self.tri[name] = B.tris()
            ob = bpy.data.objects.new(f'arc_{i:03d}_{name}', B.mesh(f'arc_{i:03d}_{name}'))
            for k, v in (props or {}).items():
                ob[k] = v
            self.coll.objects.link(ob); self.obs[name] = ob
        return i

    def group(self):
        """'arcades_sebar' node: points (pid, rz, scl, col_var) -> instances of prototype number pid."""
        ng = bpy.data.node_groups.new('arcades_sebar', 'GeometryNodeTree')
        ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        N, Lk = ng.nodes, ng.links
        gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
        def attr(name, typ):
            a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = typ; a.inputs['Name'].default_value = name
            return a.outputs['Attribute']
        ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'; ci.inputs['Collection'].default_value = self.coll
        ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
        m2p = N.new('GeometryNodeMeshToPoints'); Lk.new(gi.outputs[0], m2p.inputs['Mesh'])
        iop = N.new('GeometryNodeInstanceOnPoints'); Lk.new(m2p.outputs['Points'], iop.inputs['Points']); Lk.new(ci.outputs[0], iop.inputs['Instance'])
        iop.inputs['Pick Instance'].default_value = True; Lk.new(attr('pid', 'INT'), iop.inputs['Instance Index'])
        cx = N.new('ShaderNodeCombineXYZ'); Lk.new(attr('rz', 'FLOAT'), cx.inputs[2])
        e2r = N.new('FunctionNodeEulerToRotation'); Lk.new(cx.outputs[0], e2r.inputs[0]); Lk.new(e2r.outputs[0], iop.inputs['Rotation'])
        Lk.new(attr('scl', 'FLOAT_VECTOR'), iop.inputs['Scale'])
        Lk.new(iop.outputs['Instances'], go.inputs[0])
        return ng


def points_object(name, pts, ng, coll, loc):
    """Scatter point object. pts = [(x, y, z, rz, (sx, sy, sz), pid, col_var)] in world coordinates."""

    me = bpy.data.meshes.new(name)
    me.from_pydata([(p[0] - loc[0], p[1] - loc[1], p[2] - loc[2]) for p in pts], [], [])
    at = me.attributes
    at.new('pid', 'INT', 'POINT').data.foreach_set('value', [p[5] for p in pts])
    at.new('rz', 'FLOAT', 'POINT').data.foreach_set('value', [p[3] for p in pts])
    at.new('col_var', 'FLOAT', 'POINT').data.foreach_set('value', [p[6] for p in pts])
    at.new('scl', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', [c for p in pts for c in p[4]])
    ob = bpy.data.objects.new(name, me); ob.location = loc; coll.objects.link(ob)
    mod = ob.modifiers.new('sebar', 'NODES'); mod.node_group = ng
    return ob
