"""Helpers of the detail saudi module (stage 5): local 'saudi_*' materials, mesh container, instance prototypes (facade bays, porticoes,
minarets, gates, domes, roof objects, lamp posts) and point scatterer. Plan and schedule are in detail/saudi.py.

The level of detail follows the camera distance (lib/camera, computed with rays from the camera):
  - first-gallery roof on the northeast side 25-60 m (60.5-62.5 s, about 100 pixels/m at 4K), the rest 100-250 m (57-63 s),
  - inner portico of the first gallery (west, south, southeast) 160-250 m (15-23 pixels/m), closest 89 m minaret 125 m,
  - Mas'a 120-200 m (51-63 s), Fahd wing >= 285 m, everything that grows after 66 s >= 670 m (<= 5.5 pixels/m),
  - night (72-80 s) >= 1,150 m (<= 3 pixels/m): night light through materials is enough.

Prototypes: origin at the base, x along the facade, +y outwards (the face people see). Facade bays have nominal width L and
are stretched along x (scl) to fit the length of the building edge. The building body stands behind the bays and its material is
latticed windows / inner walls that light up at night, so the openings have real depth.

Night light: a Value node 'malam' in every glowing material, keyed 0 -> 1 at greybox.saudi.NIGHT (without drivers
and without frame handlers). Point attribute 'sorot' (0-1) on prototypes = facade floodlight: soft emission at the foot of each
storey that fades upwards. Material emission is not used as a light source (emission_sampling NONE): free of noise and does not
burden the light tree; the real illumination comes from the lamps in detail/saudi.py.

Ornament is geometric only (star lattices, rhombi, frames). No inscriptions or letter-like patterns.
"""
import math, random
import numpy as np
import bpy
from lib import era, plan
from lib.mats import M, PALETTE
from detail import materials as DM
from detail import arcades_parts as AP
from greybox import saudi as GB

TAU = 2 * math.pi
lin = DM.lin
RR = math.radians(plan.ROT)
SLAB = (2 * plan.BAY_U, 2 * plan.BAY_V)                  # first-gallery roof slab = 2 x 2 portico bays
HANGAT, HANGAT2 = (1.0, 0.66, 0.34), (1.0, 0.76, 0.48)  # about 2,700 K and 3,200 K


# ================================================================================================= materials

def _malam(t):
    """0 day -> 1 night, keyed at GB.NIGHT (same as the grey-box)."""
    def mk():
        n = t.node('ShaderNodeValue'); n.name = 'malam'; s = n.outputs[0]
        s.default_value = 0.0; s.keyframe_insert('default_value', frame=era.frame(GB.NIGHT[0]))
        s.default_value = 1.0; s.keyframe_insert('default_value', frame=era.frame(GB.NIGHT[1]))
        return s
    return t._once('malam', mk)


def _sorot(t):
    return t._once('sorot', lambda: t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='sorot')).outputs['Fac']


def _uvw(t):
    """(u, v) of a wall with a per-instance offset."""
    u, v, _ = t.sep(t.wall_uv(t.P()))
    return t.comb(t.add(u, t.mul(t.rnd(), 53.0)), v, 0.0)


def _mesjid(t):
    """World coordinates on the mosque axes, origin at the plan.COURT corner."""
    x, y, z = t.sep(t.Pw()); c, s = math.cos(RR), math.sin(RR); cx, cy = plan.MASJID_C
    x, y = t.add(x, -cx), t.add(y, -cy)
    return (t.add(t.mul(x, c), t.mul(y, s), -plan.COURT['u0']), t.add(t.mul(x, -s), t.mul(y, c), -plan.COURT['v0']))


def _putar(t, deg):
    x, y, z = t.sep(t.Pw()); c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return t.add(t.mul(x, c), t.mul(y, s)), t.add(t.mul(x, -s), t.mul(y, c))


def _nat(t, a, w):
    """(cell number, distance to the cell edge in m) for coordinate a with cell width w."""
    q = t.m('DIVIDE', a, w); k = t.m('FLOOR', q); f = t.m('SUBTRACT', q, k)
    return k, t.mul(t.m('MINIMUM', f, t.m('SUBTRACT', 1.0, f)), w)


def _batu(col, col2, w=1.2, h=0.6, var=0.10, rough=0.66, joint=0.7, stain=1.0, wash=1.0, spec=0.42, vein=0.0):
    """Stone/marble slabs: fine joints, tone differences per slab, streak stains under mouldings, and night floodlight."""
    def b(t):
        r1, r2, e = AP._cell(t, _uvw(t), w, h)
        c = t.mix(t.mul(r1, 0.9), lin(col), lin(col2))
        c = t.cmul(c, t.mad(r2, var, 1.0 - var / 2))
        Pw = t.Pw()
        a = t.noise(Pw, 0.21, detail=4, rough=0.6).outputs[0]
        s = t.noise(t.v('MULTIPLY', Pw, (1.0, 1.0, 0.06)), 1.9, detail=3, rough=0.6).outputs[0]
        nz = t.sep(t.Nw())[2]
        vert = t.m('SUBTRACT', 1.0, t.ss(t.m('ABSOLUTE', nz), 0.4, 0.8))
        c = t.cmul(c, t.mad(a, 0.30 * stain, 1.0 - 0.155 * stain))
        c = t.mix(t.mul(t.mul(t.ss(s, 0.48, 0.70), vert), 0.42 * stain), c, t.cmul(c, lin((0.80, 0.77, 0.72))))
        c = t.mix(t.mul(t.ss(nz, 0.6, 0.9), 0.35 * stain), c, t.cmul(c, lin((0.86, 0.83, 0.77))))
        if vein:
            n = t.noise(t.jit(t.P(), 19.0), 0.8, detail=5, rough=0.6, dist=1.4).outputs[0]
            ve = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', n, 0.5)), 0.03, 0.003)
            c = t.mix(t.mul(ve, vein), c, lin((0.55, 0.555, 0.56)))
        j = t.mul(t.ss(e, 0.013, 0.004), t.near(110.0, 45.0))
        c = t.mix(t.mul(j, joint), c, t.cmul(c, 0.5))
        em = t.v('MULTIPLY', c, HANGAT2)
        t.out(c, rough, t.bump(t.add(t.mul(j, -0.006), t.mul(r2, 0.003)), 1.0), spec=spec, emit=em,
              emit_s=t.mul(t.mul(_malam(t), _sorot(t)), E_SOROT * wash))
    return b


def _atap(col, col2, uv, slab, tile, joint_w=0.16, stain=1.0, border=0.0):
    """Roof floor: large slabs with dark expansion joints, tiles inside (fading with distance), tone differences per slab,
    dust patches and stains along the joints, foot-traffic marks. uv(t) -> (u, v) metres."""
    def b(t):
        u, v = uv(t)
        ku, eu = _nat(t, u, slab[0]); kv, ev = _nat(t, v, slab[1])
        e = t.m('MINIMUM', eu, ev)
        w1 = t.white(t.comb(ku, kv, 2.0)); r1, r2, r3 = t.sep(w1.outputs['Color'])
        tu, fu = _nat(t, u, tile[0]); tv, fv = _nat(t, v, tile[1])
        f = t.m('MINIMUM', fu, fv)
        rt = t.white(t.comb(tu, tv, 7.0)).outputs[0]
        Pw = t.Pw()
        a = t.noise(Pw, 0.045, detail=4, rough=0.62).outputs[0]
        n = t.noise(Pw, 0.42, detail=5, rough=0.66).outputs[0]
        c = t.mix(r1, lin(col), lin(col2))
        c = t.cmul(c, t.mad(r2, 0.13, 0.935))
        c = t.cmul(c, t.add(1.0, t.mul(t.mul(t.m('SUBTRACT', rt, 0.5), 0.16), t.near(420.0, 160.0))))
        c = t.cmul(c, t.mad(a, 0.36 * stain, 1.0 - 0.19 * stain))
        c = t.mix(t.mul(t.ss(n, 0.50, 0.74), 0.38 * stain), c, t.cmul(c, lin((0.80, 0.76, 0.70))))
        dirt = t.mul(t.ss(e, 0.95, 0.10), t.ss(n, 0.36, 0.62))                    # dust along the expansion joints
        c = t.mix(t.mul(dirt, 0.50 * stain), c, t.cmul(c, lin((0.74, 0.70, 0.64))))
        jt = t.mul(t.ss(f, 0.022, 0.008), t.near(120.0, 50.0))
        c = t.mix(t.mul(jt, 0.55), c, t.cmul(c, 0.55))
        js = t.mul(t.ss(e, joint_w / 2 + 0.02, joint_w / 2 - 0.03), t.near(1500.0, 700.0))
        c = t.mix(t.mul(js, 0.78), c, lin((0.36, 0.35, 0.33)))
        t.out(c, t.mad(n, 0.18, 0.62), t.bump(t.add(t.mul(js, -0.012), t.mul(jt, -0.004), t.mul(n, 0.012), t.mul(r3, 0.006)), 1.0), spec=0.38)
    return b


def _kipas(t):
    """Fan coordinates of the north building: (arc at radius 480 m, radius) around the Ka'bah."""
    x, y, z = t.sep(t.Pw())
    return t.mul(t.m('ARCTAN2', y, x), 480.0), t.m('SQRT', t.add(t.mul(x, x), t.mul(y, y)))


def _plaza(lajur_v):
    """Plaza floor: grey granite walking lanes every 9 m (empty pilgrim lanes in greybox.crowd: 4.5 + 9 k on the mosque
    axes), pale marble between them with thin prayer-row lines and large slabs, fine joints."""
    def b(t):
        x, y, z = t.sep(t.Pw()); c0, s0 = math.cos(RR), math.sin(RR); cx, cy = plan.MASJID_C
        dx, dy = t.add(x, -cx), t.add(y, -cy)
        u, v = t.add(t.mul(dx, c0), t.mul(dy, s0)), t.add(t.mul(dx, -s0), t.mul(dy, c0))
        p, q = (u, v) if lajur_v else (v, u)                                       # q across the lane
        kq, eq = _nat(t, q, 9.0)                                                   # cell edges at 9 k; centre at 4.5 + 9 k
        dl = t.m('SUBTRACT', 4.5, eq)                                              # distance to the lane axis
        kp, ep = _nat(t, p, 18.0); k3, e3 = _nat(t, q, 1.125); tu, fu = _nat(t, p, 1.5); tv, fv = _nat(t, q, 0.75)
        r1, r2, _ = t.sep(t.white(t.comb(kp, kq, 4.0)).outputs['Color'])
        rt = t.white(t.comb(tu, tv, 9.0)).outputs[0]
        Pw = t.Pw()
        a = t.noise(Pw, 0.03, detail=4, rough=0.6).outputs[0]; n = t.noise(Pw, 0.35, detail=5, rough=0.66).outputs[0]
        lane = t.ss(dl, 1.30, 1.20); edge = t.mul(t.ss(dl, 1.62, 1.55), t.ss(dl, 1.30, 1.36))
        cross = t.ss(ep, 0.62, 0.55)
        c = t.mix(r1, lin((0.735, 0.71, 0.665)), lin((0.69, 0.665, 0.62)))
        saf = t.mul(t.ss(e3, 0.07, 0.03), t.near(700.0, 260.0))
        c = t.mix(t.mul(saf, 0.45), c, lin((0.56, 0.545, 0.52)))
        c = t.mix(t.mul(cross, 0.75), c, lin((0.55, 0.535, 0.51)))
        c = t.mix(t.mul(lane, 0.85), c, t.mix(r2, lin((0.615, 0.595, 0.555)), lin((0.65, 0.63, 0.59))))
        c = t.mix(t.mul(edge, 0.8), c, lin((0.50, 0.485, 0.46)))
        c = t.cmul(c, t.add(1.0, t.mul(t.mul(t.m('SUBTRACT', rt, 0.5), 0.14), t.near(420.0, 160.0))))
        c = t.cmul(c, t.mad(a, 0.40, 0.79))
        c = t.mix(t.mul(t.ss(n, 0.50, 0.76), 0.34), c, t.cmul(c, lin((0.80, 0.76, 0.70))))
        jt = t.mul(t.ss(t.m('MINIMUM', fu, fv), 0.02, 0.007), t.near(110.0, 45.0))
        c = t.mix(t.mul(jt, 0.5), c, t.cmul(c, 0.55))
        t.out(c, t.mad(n, 0.20, 0.50), t.bump(t.add(t.mul(jt, -0.004), t.mul(n, 0.008)), 1.0), spec=0.42)
    return b


def _bintang(t, uv, s):
    """Eight-pointed star lattice lines: two square grids rotated 45 degrees to each other, cell s metres. 1 on a line."""
    u, v, _ = t.sep(uv)
    def g(a, b, w):
        fa = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', a, s)), 0.5))
        fb = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', b, s)), 0.5))
        return t.m('MINIMUM', fa, fb), t.m('MAXIMUM', fa, fb)
    k = math.sqrt(0.5)
    lo1, hi1 = g(u, v, s)
    lo2, hi2 = g(t.mul(t.add(u, v), k * math.sqrt(2)), t.mul(t.m('SUBTRACT', u, v), k * math.sqrt(2)), s)
    l1 = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', hi1, 0.33)), 0.075, 0.045)          # square
    l2 = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.add(lo1, hi1), 0.47)), 0.095, 0.055)   # rhombus
    l3 = t.ss(t.m('SUBTRACT', 0.5, hi1), 0.055, 0.03)                               # cell frame
    return t.m('MAXIMUM', t.m('MAXIMUM', l1, l2), l3)


def _kisi(garis, lubang, s=0.55, rough=0.6, em=0.0, metal=0.0):
    """Geometric lattice (light lines over a dark hole); far away -> its average colour. em = glow of the holes at night."""
    def b(t):
        uv = t.wall_uv(t.P()); L = _bintang(t, uv, s); nr = t.near(200.0, 480.0)
        L = t.mixf(nr, 0.46, L)
        c = t.mix(L, lin(lubang), lin(garis))
        n = t.noise(t.Pw(), 0.8, detail=3).outputs[0]
        c = t.cmul(c, t.mad(n, 0.24, 0.88))
        e_s = 0.0
        if em:
            e_s = t.mul(t.mul(_malam(t), t.mad(L, -0.65, 1.0)), em)
        t.out(c, rough, t.bump(t.mul(L, 0.03), t.mul(nr, 1.0)), metal=metal, spec=0.4, emit=HANGAT if em else None, emit_s=e_s)
    return b


def _jendela(t):
    """Building body behind the facade bays: brass-grey latticed windows over dark glass; at night each window
    glows with a different brightness (cells 2.25 x 5 m), some dim."""
    P = t.P(); uv = t.wall_uv(P); u, v, _ = t.sep(uv)
    nr = t.near(200.0, 480.0)
    L = t.mixf(nr, 0.40, _bintang(t, uv, 0.62))
    fu = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, 1.12)), 0.5))
    fv = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, 2.4)), 0.5))
    mull = t.m('MAXIMUM', t.ss(fu, 0.44, 0.47), t.ss(fv, 0.47, 0.485))
    cell = t.white(t.comb(t.m('FLOOR', t.m('DIVIDE', u, 2.25)), t.m('FLOOR', t.m('DIVIDE', v, 5.0)), 3.0)).outputs[0]
    c = t.mix(L, lin((0.115, 0.115, 0.12)), lin((0.47, 0.42, 0.33)))
    c = t.mix(t.mul(mull, 0.7), c, lin((0.42, 0.39, 0.33)))
    e_s = t.mul(t.mul(_malam(t), t.mad(L, -0.5, 1.0)), t.mul(t.mad(t.mul(cell, cell), 0.85, 0.25), E_JENDELA))
    t.out(c, t.mad(L, 0.35, 0.22), None, spec=0.5, emit=HANGAT, emit_s=e_s)


def _bukaan(t):
    """Inner wall behind the portico: dark door bays between stone pilasters (spacing 4.45 m); lit at night,
    brighter near the ceiling of each floor."""
    u, v, _ = t.sep(t.wall_uv(t.P()))
    f = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, 4.45)), 0.5))
    h = t.m('FRACT', t.m('DIVIDE', v, 9.4))
    door = t.mul(t.ss(f, 0.31, 0.29), t.ss(t.add(h, t.mul(t.mul(f, f), 2.2)), 0.72, 0.69))
    n = t.noise(t.Pw(), 0.5, detail=3).outputs[0]
    c = t.mix(door, lin((0.44, 0.41, 0.36)), lin((0.13, 0.115, 0.10)))
    c = t.cmul(c, t.mad(n, 0.4, 0.8))
    g = t.add(0.55, t.mul(t.ss(h, 0.35, 0.95), 0.75))
    e_s = t.mul(t.mul(_malam(t), t.mul(g, t.mad(door, -0.30, 1.0))), t.mul(t.mad(n, 0.5, 0.75), E_BUKAAN))
    t.out(c, 0.85, None, spec=0.3, emit=HANGAT, emit_s=e_s)


def _kaca(t):
    """Roof glass: dark blue-grey reflecting the sky; at night glows softly from the room below."""
    r = t.var()
    n = t.noise(t.jit(t.P(), 9.0), 0.7, detail=2).outputs[0]
    c = t.mix(r, lin((0.20, 0.245, 0.275)), lin((0.30, 0.335, 0.35)))
    c = t.cmul(c, t.mad(n, 0.3, 0.85))
    t.out(c, 0.16, None, spec=0.6, emit=HANGAT2, emit_s=t.mul(t.mul(_malam(t), t.mad(r, 0.9, 0.25)), E_KACA))


def _tepi(t):
    """Light line on roof edges and balconies: pale stone in daytime."""
    c = lin((0.77, 0.755, 0.72))
    t.out(c, 0.6, None, spec=0.4, emit=HANGAT2, emit_s=t.mul(_malam(t), E_TEPI))


def _lampu(t):
    t.out(lin((0.86, 0.86, 0.84)), 0.35, None, spec=0.5, emit=(1.0, 0.86, 0.68), emit_s=t.mul(_malam(t), E_LAMPU))


def _kubah(t):
    """Pale marble dome: upright ribs and raised rhombus lattice, lower part slightly duller."""
    x, y, z = t.sep(t.P())
    a = t.mul(t.m('ARCTAN2', y, x), 24.0 / TAU)
    fr = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', a), 0.5))
    rib = t.ss(fr, 0.40, 0.46)
    zz = t.mul(z, 0.42)
    d1 = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.add(a, zz)), 0.5)); d2 = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('SUBTRACT', a, zz)), 0.5))
    lat = t.ss(t.m('MINIMUM', d1, d2), 0.09, 0.045)
    n = t.noise(t.Pw(), 0.5, detail=4, rough=0.62).outputs[0]
    c = t.mix(lat, lin((0.70, 0.675, 0.625)), lin((0.80, 0.785, 0.745)))
    c = t.mix(rib, c, lin((0.83, 0.815, 0.775)))
    c = t.cmul(c, t.mad(n, 0.30, 0.84))
    t.out(c, 0.5, t.bump(t.add(t.mul(rib, 0.05), t.mul(lat, 0.03)), 1.0), spec=0.45, emit=t.v('MULTIPLY', c, HANGAT2),
          emit_s=t.mul(t.mul(_malam(t), _sorot(t)), E_SOROT))


def _logam(t):
    """Body of roof machines: ribbed grey sheet metal, each unit slightly different in age."""
    r = t.var(); u, v, _ = t.sep(t.wall_uv(t.P()))
    f = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.mul(u, 1.25)), 0.5))
    sm = t.ss(f, 0.465, 0.485)
    n = t.noise(t.jit(t.P(), 7.0), 1.6, detail=4, rough=0.65).outputs[0]
    c = t.mix(r, lin((0.60, 0.605, 0.60)), lin((0.50, 0.505, 0.505)))
    c = t.cmul(c, t.mad(n, 0.36, 0.82)); c = t.mix(t.mul(sm, 0.4), c, t.cmul(c, 0.55))
    t.out(c, 0.55, t.bump(t.mul(sm, 0.008), 1.0), metal=0.25, spec=0.45)


# full night emission strengths (multiplied by the build_animatic night exposure, +2 stops)
E_SOROT, E_JENDELA, E_BUKAAN, E_KACA, E_TEPI, E_LAMPU = 0.17, 0.80, 1.0, 0.10, 0.62, 5.0

LOCAL = {
    'saudi_batu': _batu((0.755, 0.725, 0.67), (0.715, 0.685, 0.63)),
    'saudi_batu_halus': _batu((0.785, 0.76, 0.71), (0.76, 0.735, 0.685), 9.0, 9.0, var=0.05),
    'saudi_batu_tua': _batu((0.60, 0.575, 0.53), (0.56, 0.535, 0.49), 1.2, 0.6, wash=0.8),
    'saudi_marmer': _batu((0.81, 0.79, 0.75), (0.775, 0.755, 0.72), 1.5, 0.9, var=0.07, rough=0.42, stain=0.7, spec=0.5, vein=0.45),
    'saudi_granit': _batu((0.42, 0.415, 0.41), (0.375, 0.37, 0.365), 1.2, 0.45, rough=0.45, spec=0.5, wash=0.8),
    'saudi_atap': _atap((0.665, 0.635, 0.58), (0.61, 0.58, 0.53), _mesjid, SLAB, (SLAB[0] / 6, SLAB[1] / 6)),
    'saudi_atap_masa': _atap((0.645, 0.62, 0.575), (0.59, 0.565, 0.525), lambda t: _putar(t, 0.0), (10.0, 8.0), (1.25, 1.0)),
    'saudi_atap_fahd': _atap((0.665, 0.64, 0.595), (0.61, 0.585, 0.545), lambda t: _putar(t, -58.6), (11.4, 11.4), (1.425, 1.425), 0.22),
    'saudi_atap_putih': _atap((0.745, 0.74, 0.72), (0.70, 0.695, 0.675), _mesjid, SLAB, (SLAB[0] / 6, SLAB[1] / 6), 0.14, stain=0.8),
    'saudi_atap_utara': _atap((0.625, 0.605, 0.57), (0.56, 0.54, 0.51), _kipas, (15.0, 12.0), (1.5, 1.5), 0.36),
    'saudi_plaza_barat': _plaza(True), 'saudi_plaza_utara': _plaza(False),
    'saudi_lis': AP._mb_lis(((0.60, 0.585, 0.55), (0.76, 0.75, 0.725), (0.44, 0.42, 0.38)), 0.42),
    'saudi_kisi': _kisi((0.72, 0.70, 0.66), (0.14, 0.13, 0.12), 0.5, em=0.12),
    'saudi_pintu': _kisi((0.56, 0.43, 0.22), (0.17, 0.12, 0.08), 0.8, rough=0.42, em=0.10, metal=0.35),
    'saudi_jendela': _jendela, 'saudi_bukaan': _bukaan, 'saudi_kaca': _kaca, 'saudi_tepi': _tepi, 'saudi_lampu': _lampu,
    'saudi_kubah': _kubah, 'saudi_logam': _logam,
    'saudi_hijau': AP._mb_polos((0.27, 0.41, 0.345), 0.38, spec=0.5, n_amt=0.3, scale=1.5),
    'saudi_emas': AP._mb_polos((0.83, 0.62, 0.25), 0.30, metal=1.0, n_amt=0.10, scale=1.0),
    'saudi_gelap': AP._mb_polos((0.10, 0.098, 0.095), 0.8, spec=0.2),
    'saudi_baja': AP._mb_polos((0.55, 0.555, 0.56), 0.45, metal=0.5, n_amt=0.15, scale=1.0),
}


def mat(name):
    if name not in LOCAL:
        return AP.mat(name)
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        if hasattr(m, 'use_nodes') and not m.use_nodes:
            m.use_nodes = True
        LOCAL[name](DM._T(m))
        m.diffuse_color = (*lin((0.72, 0.70, 0.66)), 1.0)
        if m.node_tree.nodes.get('malam'):
            m.cycles.emission_sampling = 'NONE'
    return m


# ================================================================================================= mesh container

class Bag(AP.Bag):
    """AP.Bag with saudi materials and the attribute 'sorot' from the function self.sorot(x, y, z) -> 0-1."""

    def __init__(self, sorot=None):
        super().__init__(); self.sorot = sorot

    def mesh(self, name, off=(0.0, 0.0, 0.0)):
        me = bpy.data.meshes.new(name)
        V = np.asarray(self.v, float) - np.asarray(off, float)
        me.from_pydata(V.tolist(), [], self.f)
        names = list(dict.fromkeys(self.m)); idx = {n: i for i, n in enumerate(names)}
        for n in names:
            me.materials.append(mat(n))
        me.polygons.foreach_set('material_index', [idx[n] for n in self.m])
        me.polygons.foreach_set('use_smooth', self.s)
        if self.sorot:
            at = me.attributes.new('sorot', 'FLOAT', 'POINT')
            at.data.foreach_set('value', [float(self.sorot(*p)) for p in self.v])
        me.update()
        return me

    def obox(self, cx, cy, a, sx, sy, z0, z1, m):
        """Box sx x sy centred at (cx, cy), rotated a radians."""
        c, s = math.cos(a), math.sin(a)
        P = [(cx + x * c - y * s, cy + x * s + y * c) for x, y in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2))]
        self.add([(x, y, z0) for x, y in P] + [(x, y, z1) for x, y in P],
                 [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)

    def cyl(self, x, y, z0, z1, r0, r1, seg, m, smooth=True):
        self.lathe([(r0, z0), (r1, z1)], seg, m, cx=x, cy=y, smooth=smooth, phase=math.pi / seg)


class Denah(GB.MB):
    """Plan meshes (polar bands, prisms, slabs) using the grey-box builder, but the material index = material NAME."""

    def bangun(self, name, coll, bz=None):
        if not self.F:
            return None
        V = np.asarray(self.V, float)
        z0 = float(V[:, 2].min()) if bz is None else bz
        o = np.array([(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, z0])
        me = bpy.data.meshes.new(name)
        me.from_pydata((V - o).tolist(), [], self.F)
        names = list(dict.fromkeys(self.MI)); idx = {n: i for i, n in enumerate(names)}
        for n in names:
            me.materials.append(mat(n))
        me.polygons.foreach_set('material_index', [idx[n] for n in self.MI])
        me.update()
        ob = bpy.data.objects.new(name, me); ob.location = o.tolist(); coll.objects.link(ob)
        return ob

    def tris(self):
        return sum(len(f) - 2 for f in self.F)


# ================================================================================================= prototypes and points

class Protos(AP.Protos):
    """Prototypes in the 'saudi_purwa' collection (not linked to the scene)."""

    def __init__(self):
        old = bpy.data.collections.get('saudi_purwa')
        if old:
            bpy.data.collections.remove(old)
        self.coll = bpy.data.collections.new('saudi_purwa')
        self.id, self.tri, self.obs = {}, {}, {}

    def get(self, name, fn, props=None):
        i = self.id.get(name)
        if i is None:
            i = self.id[name] = len(self.id)
            B = fn(); self.tri[name] = B.tris()
            ob = bpy.data.objects.new(f'sau_{i:03d}_{name}', B.mesh(f'sau_{i:03d}_{name}'))
            self.coll.objects.link(ob); self.obs[name] = ob
        return i

    def group(self):
        ng = super().group(); ng.name = 'saudi_sebar'
        return ng


# ================================================================================================= facade elements

MR, BT, BH, TU, GR, TP, KS, JD = ('saudi_marmer', 'saudi_batu', 'saudi_batu_halus', 'saudi_batu_tua', 'saudi_granit', 'saudi_tepi', 'saudi_kisi',
                                  'saudi_jendela')


def wash(*zs):
    """Facade floodlight: bright at the foot of each storey (z in zs), fading upwards to the next storey."""
    zs = sorted(zs) + [1e9]
    def f(x, y, z):
        for a, b in zip(zs, zs[1:]):
            if z < b - 0.02:
                return max(0.10, 1.0 - 0.13 * max(0.0, z - a)) ** 1.3
        return 0.3
    return f


def tingkat(B, x0, x1, z0, z1, n, ow, sill, zs, rise, yb, yf, wall=BT, trim=MR, w=0.34, blok=0.7, hood=0.05, kisi=None, yk=None, ambang=True):
    """n pointed arched openings of equal width over x0..x1 on one storey z0..z1. Openings go through from yf to yb.
    kisi = lattice material filling the arch above the springing (at y = yk)."""
    d = (x1 - x0) / n; h = ow / 2
    for i in range(n):
        c = x0 + (i + 0.5) * d; lo, hi = c - d / 2, c + d / 2
        if sill > z0 + 0.01:
            B.box(lo, hi, yb, yf, z0, sill, wall)
            if ambang:
                B.box(c - h - 0.12, c + h + 0.12, yf - 0.05, yf + 0.09, sill - 0.10, sill + 0.05, trim)
        s = max(sill, z0)
        B.box(lo, c - h, yb, yf, s, zs, wall); B.box(c + h, hi, yb, yf, s, zs, wall)
        AP.arch(B, c - h, c + h, zs, rise, lo, hi, z1, yb, yf, wall, w=w, blok=blok, vous=(trim, trim), vp=0.03, hood=hood, hw=0.09,
                vous_back=False, hood_mat=trim)
        for sx in (-1, 1):                                          # moulding at the arch springing
            B.box(c + sx * (h + 0.14) - 0.20, c + sx * (h + 0.14) + 0.20, yf - 0.02, yf + 0.08, zs - 0.16, zs + 0.02, trim)
        if kisi:
            y = yb + 0.1 if yk is None else yk
            A = AP.full(c, h, zs, rise, 0.0, 6)
            B.add([(x, y, z) for x, z in A], [tuple(range(len(A)))], kisi)
            B.box(c - h, c + h, y - 0.08, y + 0.08, zs - 0.12, zs + 0.06, trim)


def pagar(B, x0, x1, y, z0, h, n, m=MR, t=0.12, post=0.0):
    """Stone balustrade: bottom and top rail, n flat bars, end posts if post > 0."""
    B.box(x0, x1, y - t / 2, y + t / 2, z0, z0 + 0.16, m)
    B.box(x0, x1, y - t * 0.8, y + t * 0.8, z0 + h - 0.14, z0 + h, m)
    d = (x1 - x0) / n
    for i in range(n):
        c = x0 + (i + 0.5) * d; w = d * 0.24
        B.box(c - w, c + w, y - t * 0.3, y + t * 0.3, z0 + 0.14, z0 + h - 0.12, m)
    if post:
        for x in (x0, x1):
            B.box(x - post / 2, x + post / 2, y - post / 2, y + post / 2, z0, z0 + h + 0.12, m)


def lis(B, x0, x1, y, prof, m=MR, yb=None):
    """Horizontal moulding: prof = [(projection from y, z)] from bottom to top."""
    yb = y - 0.3 if yb is None else yb
    V, F = [], []
    pts = [(yb, prof[0][1])] + [(y + p, z) for p, z in prof] + [(yb, prof[-1][1])]
    k = len(pts)
    V = [(x0, a, z) for a, z in pts] + [(x1, a, z) for a, z in pts]
    F = [(i + 1, i, k + i, k + i + 1) for i in range(k - 1)] + [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))]
    B.add(V, F, m)


def gerigi(B, x0, x1, y, z0, z1, pitch, d, m=MR, duty=0.5):
    """Row of small corbels under the top moulding (serrated shadow)."""
    n = max(1, round((x1 - x0) / pitch)); q = (x1 - x0) / n
    for i in range(n):
        c = x0 + (i + 0.5) * q
        B.box(c - q * duty / 2, c + q * duty / 2, y - 0.05, y + d, z0, z1, m)


def parapet(B, x0, x1, y0, y1, z, h, posts=2, m=BT, cap=MR, lampu=True, tembus=False, bev=0.0):
    """Roof parapet: body with niches (or small arched holes if pierced), a post per bay, coping, light line."""
    L = x1 - x0; d = L / posts; pw = 0.42; ym = (y0 + y1) / 2
    for i in range(posts):
        a, b = x0 + i * d, x0 + (i + 1) * d
        if tembus:
            n = max(2, round((b - a - pw) / 0.62)); q0, q1 = a + pw / 2, b - pw / 2
            tingkat(B, q0, q1, z, z + h - 0.10, n, (q1 - q0) / n - 0.24, z + 0.24, z + 0.62 * h, 0.26, ym - 0.09, ym + 0.09, m, m, w=0.05, blok=0.4, hood=0.0, ambang=False)
        else:
            B.box(a, b, ym - 0.16, ym + 0.16, z, z + h - 0.10, m)
            for yy, sg in ((ym + 0.16, 1), (ym - 0.16, -1)):
                B.box(a, b, min(yy, yy + sg * 0.07), max(yy, yy + sg * 0.07), z, z + 0.26, m)
                B.box(a, b, min(yy, yy + sg * 0.07), max(yy, yy + sg * 0.07), z + h - 0.36, z + h - 0.10, m)
        for x, half in ((a, 1), (b, -1)):
            xa, xb = (x, x + pw / 2) if half > 0 else (x - pw / 2, x)
            B.box(xa, xb, y0, y1, z, z + h - 0.10, m)
    B.box(x0, x1, y0 - 0.05, y1 + 0.05, z + h - 0.10, z + h, cap)
    if lampu:
        B.box(x0, x1, ym - 0.12, ym + 0.12, z + h, z + h + 0.15, TP)


# ================================================================================================= facade bays

def muka_dalam(L):
    """Inner portico of the first gallery (facing the mataf), one bay from pillar axis to pillar axis. y 0 = pillar face,
    y < 0 into the gallery; pillars 1.4 m. Below: tall pointed arch on pillars with small colonnettes; above: latticed
    arch with balustrade, rectangular frame, serrated moulding, pierced parapet (1969 photo)."""
    H1 = GB.H1; z1, z2 = GB.LV1
    B = Bag(wash(0.0, z2)); X = L / 2; p = 0.52; d = 1.4
    for s in (-1, 1):                                               # lower pillars: granite base, marble body, colonnettes
        x0, x1 = sorted((s * X, s * (X - 0.70)))
        B.box(x0, x1, -d, 0.0, 0.0, 9.3, BT)
        a0, a1 = sorted((s * X, s * (X - 0.76)))
        B.box(a0, a1, -d - 0.05, 0.07, 0.0, 0.85, GR, bev=0.05)
        cx = s * (X - 0.72)
        B.cyl(cx, -0.16, 0.85, 5.15, 0.155, 0.145, 10, MR)
        B.box(cx - 0.20, cx + 0.20, -0.36, 0.05, 5.10, 5.42, MR)
        b0, b1 = sorted((s * X, s * (X - 0.34)))
        B.box(b0, b1, 0.0, 0.09, 0.85, 8.55, MR)                    # thin pilaster
    h = X - 0.86
    AP.arch(B, -h, h, 5.42, h * 1.28, -X, X, 8.62, -1.25, 0.0, BT, w=0.44, blok=0.62, vous=(MR, TU), vp=0.035, hood=0.06, hw=0.10, hood_mat=MR)
    B.box(-X, X, -d, 0.02, 8.60, 9.3, BT)
    B.box(-X + 0.42, X - 0.42, 0.0, 0.05, 8.72, 9.18, 'saudi_lis')
    lis(B, -X, X, 0.0, [(0.04, 9.28), (0.10, 9.36), (0.10, 9.62), (0.22, 9.74), (0.22, 9.92), (0.05, 10.02), (0.05, 10.32)], MR, yb=-0.5)
    # first floor
    for s in (-1, 1):
        x0, x1 = sorted((s * X, s * (X - 0.46)))
        B.box(x0, x1, -1.0, -0.02, z2, H1 - 1.0, BT)
        b0, b1 = sorted((s * X, s * (X - 0.24)))
        B.box(b0, b1, -0.02, 0.07, z2, H1 - 1.0, MR)
        cx = s * (X - 0.50)
        B.cyl(cx, -0.20, z2, 14.45, 0.12, 0.11, 8, MR); B.box(cx - 0.17, cx + 0.17, -0.38, 0.02, 14.40, 14.66, MR)
    h = X - 0.62
    AP.arch(B, -h, h, 14.66, h * 1.22, -X, X, 17.55, -0.85, -0.02, BT, w=0.34, blok=0.55, vous=(MR, MR), vp=0.03, hood=0.05, hw=0.09, hood_mat=MR)
    A = AP.full(0.0, h, 14.66, h * 1.22, 0.0, 7)
    B.add([(x, -0.50, z) for x, z in A], [tuple(range(len(A)))], KS)  # geometric lattice in the arch
    B.box(-h, h, -0.60, -0.40, 14.50, 14.72, MR)
    B.box(-0.07, 0.07, -0.58, -0.42, z2, 14.6, MR)                   # middle post
    pagar(B, -h, h, -0.34, z2, 1.10, max(6, round(2 * h / 0.30)))
    B.box(-X, X, -0.95, -0.02, 17.5, H1 - 1.0, BT)
    B.box(-X + 0.30, X - 0.30, -0.02, 0.03, 17.62, 18.30, 'saudi_lis')
    lis(B, -X, X, 0.0, [(0.03, 18.45), (0.03, 18.72), (0.10, 18.80)], MR, yb=-0.5)
    gerigi(B, -X, X, 0.06, 18.80, 19.10, 0.56, 0.22)
    lis(B, -X, X, 0.0, [(0.10, 18.78), (0.10, 19.08), (0.34, 19.12), (0.34, 19.28), (0.42, 19.40), (0.42, H1 + 0.02)], MR, yb=-0.5)
    parapet(B, -X, X, -0.62, -0.18, H1, 1.2, posts=1, tembus=True)
    return B


def pilar_sudut():
    """Corner pillar of the inner portico (1.5 x 1.5 m), body height, with the same base and mouldings."""
    B = Bag(wash(0.0, 10.3)); H1 = GB.H1
    B.box(-0.80, 0.80, -0.80, 0.80, 0.0, H1 - 0.4, BT); B.box(-0.88, 0.88, -0.88, 0.88, 0.0, 0.85, GR, bev=0.05)
    B.stack([(-0.88, 0.88, -0.88, 0.88, 9.36), (-0.90, 0.90, -0.90, 0.90, 9.62), (-1.0, 1.0, -1.0, 1.0, 9.74), (-1.0, 1.0, -1.0, 1.0, 9.92),
             (-0.85, 0.85, -0.85, 0.85, 10.02), (-0.85, 0.85, -0.85, 0.85, 10.32)], MR)
    B.stack([(-0.9, 0.9, -0.9, 0.9, 19.08), (-1.12, 1.12, -1.12, 1.12, 19.12), (-1.2, 1.2, -1.2, 1.2, 19.40), (-1.2, 1.2, -1.2, 1.2, H1 + 0.02)], MR)
    B.box(-0.5, 0.5, -0.5, 0.5, H1, H1 + 1.45, BT); B.stack([(-0.58, 0.58, -0.58, 0.58, H1 + 1.4), (-0.58, 0.58, -0.58, 0.58, H1 + 1.55), (-0.1, 0.1, -0.1, 0.1, H1 + 1.85)], MR)
    return B


def muka_luar(L, H, bands, par=1.5, t=0.45, tumpang=True):
    """Outer facade of the 2-storey gallery (first gallery, west Mas'a wing, Fahd wing, escalator buildings).
    y 0 = body face, the bay projects t. bands = grey-box window bands [(z0, z1), ...]."""
    (a0, a1), (b0, b1) = bands[0], bands[-1]
    zm = (a1 + b0) / 2 - 0.2
    B = Bag(wash(0.0, zm + 0.6)); X = L / 2
    B.box(-X, X, 0.0, t + 0.10, 0.0, 1.0, GR, bev=0.06)
    ow = min(L * 0.58, 2.9)
    tingkat(B, -X, X, 1.0, zm, 1, ow, max(1.2, a0 - 1.6), a1 - 1.6, ow / 2 * 1.35, 0.0, t, w=0.40, kisi=None)
    lis(B, -X, X, t, [(0.02, zm), (0.12, zm + 0.10), (0.12, zm + 0.34), (0.22, zm + 0.42), (0.22, zm + 0.58), (0.04, zm + 0.66)], MR, yb=0.0)
    tingkat(B, -X, X, zm + 0.6, H - 1.3, 2, L * 0.27, b0, b1 - 1.0, L * 0.27 / 2 * 1.35, 0.0, t, w=0.22, blok=0.45)
    for s in (-1, 1):                                               # full-height pilaster on the bay axis
        x0, x1 = sorted((s * X, s * (X - 0.30)))
        B.box(x0, x1, t, t + 0.10, 1.0, H - 1.3, MR)
    B.box(-X + 0.42, X - 0.42, t, t + 0.05, H - 2.25, H - 1.62, 'saudi_lis')
    B.box(-X, X, 0.0, t, H - 1.3, H, BT)
    gerigi(B, -X, X, t, H - 0.95, H - 0.55, 0.64, 0.22)
    lis(B, -X, X, t, [(0.03, H - 1.30), (0.10, H - 1.0), (0.10, H - 0.55), (0.34, H - 0.48), (0.42, H - 0.22), (0.42, H)], MR, yb=0.0)
    if par:
        parapet(B, -X, X, t - 0.65, t - 0.15, H, par, posts=2)
    return B


def polos(H, par=1.5, t=0.45, mid=(9.4,)):
    """Plain 1 m bay for short edge segments: base, wall, continuous moulding, parapet."""
    B = Bag(wash(0.0, *mid)); X = 0.5
    B.box(-X, X, 0.0, t + 0.10, 0.0, 1.0, GR); B.box(-X, X, 0.0, t, 0.9, H, BT)
    for z in mid:
        lis(B, -X, X, t, [(0.02, z), (0.12, z + 0.10), (0.12, z + 0.34), (0.22, z + 0.42), (0.22, z + 0.58), (0.04, z + 0.66)], MR, yb=0.0)
    lis(B, -X, X, t, [(0.03, H - 1.30), (0.10, H - 1.0), (0.10, H - 0.55), (0.34, H - 0.48), (0.42, H - 0.22), (0.42, H)], MR, yb=0.0)
    if par:
        B.box(-X, X, t - 0.56, t - 0.24, H, H + par - 0.1, BT); B.box(-X, X, t - 0.70, t - 0.10, H + par - 0.10, H + par, MR)
        B.box(-X, X, t - 0.52, t - 0.28, H + par, H + par + 0.15, TP)
    return B


def tiang_parapet(h):
    """Stone post at a parapet corner (z 0 = roof), slightly taller than the parapet."""
    B = Bag(lambda x, y, z: 0.2); q = 0.50
    B.box(-q, q, -q, q, -0.05, h + 0.12, BT); B.stack([(-q - 0.1, q + 0.1, -q - 0.1, q + 0.1, h + 0.10), (-q - 0.1, q + 0.1, -q - 0.1, q + 0.1, h + 0.26), (-0.08, 0.08, -0.08, 0.08, h + 0.52)], MR)
    return B


def muka_masa1(L):
    """1955 Mas'a: two storeys, 1.2 m pillars, pointed arches below and shorter balustraded arches above."""
    H = GB.H_MASA1; B = Bag(wash(0.0, 11.0)); X = L / 2; q = 0.60
    for s in (-1, 1):
        x0, x1 = sorted((s * X, s * (X - q)))
        B.box(x0, x1, -1.2, 0.0, 0.0, H - 1.0, BT)
        a0, a1 = sorted((s * X, s * (X - q - 0.06))); B.box(a0, a1, -1.26, 0.07, 0.0, 0.8, GR, bev=0.05)
        b0, b1 = sorted((s * X, s * (X - 0.26))); B.box(b0, b1, 0.0, 0.10, 0.8, H - 1.0, MR)
        c0, c1 = sorted((s * X, s * (X - q - 0.10))); B.box(c0, c1, -1.2, 0.08, 5.55, 5.90, MR); B.box(c0, c1, -1.2, 0.08, 14.05, 14.30, MR)
    h = X - q
    AP.arch(B, -h, h, 5.9, h * 1.16, -X, X, 9.9, -1.0, 0.0, BT, w=0.46, blok=0.7, vous=(MR, TU), vp=0.035, hood=0.06, hw=0.11, hood_mat=MR)
    lis(B, -X, X, 0.0, [(0.03, 9.88), (0.12, 10.0), (0.12, 10.35), (0.24, 10.45), (0.24, 10.70), (0.04, 10.80), (0.04, 11.02)], MR, yb=-1.0)
    AP.arch(B, -h, h, 14.3, min(h * 0.86, 1.95), -X, X, H - 1.0, -0.9, 0.0, BT, w=0.24, blok=0.7, vous=(MR, MR), vp=0.03, hood=0.0, hood_mat=MR)
    for i in (-1, 1):
        B.box(i * h / 3 - 0.09, i * h / 3 + 0.09, -0.62, -0.44, 11.0, 14.4, MR)
    B.box(-h, h, -0.64, -0.42, 14.2, 14.42, MR)
    A = AP.full(0.0, h, 14.3, min(h * 0.86, 1.95), 0.0, 6); B.add([(x, -0.53, z) for x, z in A], [tuple(range(len(A)))], KS)
    pagar(B, -h, h, -0.32, 11.0, 1.10, max(8, round(2 * h / 0.32)))
    B.box(-X, X, -1.0, 0.0, H - 1.0, H, BT)
    gerigi(B, -X, X, 0.0, H - 0.80, H - 0.45, 0.6, 0.22)
    lis(B, -X, X, 0.0, [(0.03, H - 1.0), (0.10, H - 0.85), (0.10, H - 0.45), (0.34, H - 0.38), (0.40, H - 0.15), (0.40, H)], MR, yb=-0.6)
    parapet(B, -X, X, -0.62, -0.14, H, 1.3, posts=2)
    return B


def muka_masa3(L):
    """40 m Mas'a, four storeys: giant two-storey arches below (first-floor balustrade inside them), twin arches
    on the second floor, a row of three windows on the top floor (dusk photo: rows of lit arches along the Mas'a)."""
    H = GB.H_MASA3; B = Bag(wash(0.0, 17.4)); X = L / 2; q = 0.95; t = 1.2
    for s in (-1, 1):
        x0, x1 = sorted((s * X, s * (X - q))); B.box(x0, x1, -t, 0.0, 0.0, H - 1.0, BT)
        a0, a1 = sorted((s * X, s * (X - q - 0.08))); B.box(a0, a1, -t, 0.12, 0.0, 1.3, GR)
        b0, b1 = sorted((s * X, s * (X - 0.45))); B.box(b0, b1, 0.0, 0.16, 1.3, H - 1.0, MR)
        c0, c1 = sorted((s * X, s * (X - q - 0.16))); B.box(c0, c1, -t, 0.12, 10.9, 11.4, MR)
    h = X - q
    AP.arch(B, -h, h, 11.4, h * 1.22, -X, X, 16.5, -t, 0.0, BT, w=0.62, blok=1.0, vous=(MR, MR), vp=0.05, hood=0.10, hw=0.16, hood_mat=MR)
    B.box(-h, h, -t, -0.5, 8.9, 10.0, MR); pagar(B, -h, h, -0.7, 10.0, 1.1, 12)
    lis(B, -X, X, 0.0, [(0.05, 16.4), (0.18, 16.6), (0.18, 17.1), (0.32, 17.2), (0.32, 17.5), (0.06, 17.6)], MR, yb=-t)
    tingkat(B, -X, X, 17.4, 23.2, 2, L * 0.31, 17.6, 20.8, L * 0.155 * 1.2, -t, 0.0, w=0.32, blok=0.8, kisi=KS, yk=-0.6)
    lis(B, -X, X, 0.0, [(0.03, 23.1), (0.14, 23.25), (0.14, 23.6), (0.24, 23.7), (0.24, 23.95), (0.04, 24.0)], MR, yb=-t)
    tingkat(B, -X, X, 24.0, 29.0, 3, L * 0.19, 25.0, 27.1, L * 0.095 * 1.2, -t, 0.0, w=0.2, blok=0.8)
    B.box(-X, X, -t, 0.0, 29.0, H, BT); gerigi(B, -X, X, 0.0, 29.05, 29.5, 0.82, 0.30)
    lis(B, -X, X, 0.0, [(0.05, 28.9), (0.14, 29.05), (0.14, 29.5), (0.46, 29.58), (0.52, 29.85), (0.52, H)], MR, yb=-t)
    parapet(B, -X, X, -0.66, -0.14, H, 1.3, posts=2)
    return B


def muka_riwaq(L):
    """Saudi Riwaq (white marble, three storeys, 26 m): 1.6 m pillars, pointed arch per storey, balustrade, parapet."""
    H = GB.H_RIWAQ; zf = (0.0, 10.4, 19.6); zt = (9.2, 18.4, H - 1.0); B = Bag(wash(*zf)); X = L / 2; q = 0.62; yf = 0.8
    for s in (-1, 1):
        x0, x1 = sorted((s * X, s * (X - q))); B.box(x0, x1, -0.8, yf, 0.0, H - 1.0, MR)
        b0, b1 = sorted((s * X, s * (X - 0.28))); B.box(b0, b1, yf, yf + 0.10, 0.0, H - 1.0, BH)
    h = X - q
    for k, (a, b) in enumerate(zip(zf, zt)):
        zs = a + (5.0, 4.4, 3.0)[k]; rise = min(h * 1.25, b - zs - 0.5)
        AP.arch(B, -h, h, zs, rise, -X, X, b, 0.0, yf, MR, w=0.36, blok=0.9, vous=(BH, BH), vp=0.04, hood=0.05, hood_mat=BH)
        if k:
            pagar(B, -h, h, yf - 0.3, a, 1.1, 8)
        A = AP.full(0.0, h, zs, rise, 0.0, 5); B.add([(x, 0.3, z) for x, z in A], [tuple(range(len(A)))], KS)
        lis(B, -X, X, yf, [(0.04, b), (0.12, b + 0.15), (0.12, b + 0.6), (0.26, b + 0.75), (0.26, b + 1.0)] + ([(0.05, b + 1.2)] if k < 2 else []), BH, yb=yf - 0.4)
    parapet(B, -X, X, yf - 0.60, yf - 0.15, H, 1.2, posts=1, m=MR)
    return B


def muka_utara(L, H, bands, t=0.9, tier=1, par=1.0):
    """North and outer buildings: giant arches as tall as two window bands, twin arches above them, a row of small
    windows under the top moulding. bands = grey-box window bands."""
    X = L / 2; zm = (bands[1][1] + bands[2][0]) / 2
    B = Bag(wash(0.0, zm + 0.5)); ow = L * 0.60
    B.box(-X, X, 0.0, t + 0.2, 0.0, 1.8, GR)
    zs = zm - 1.4 - ow / 2 * 1.3
    tingkat(B, -X, X, 1.8, zm, 1, ow, 2.0, zs, ow / 2 * 1.3, 0.0, t, w=0.7, blok=1.4, hood=0.12, ambang=False)
    zi = (bands[0][1] + bands[1][0]) / 2
    B.box(-ow / 2, ow / 2, 0.0, 0.35, zi - 0.5, zi + 0.5, MR)
    for s in (-1, 1):
        x0, x1 = sorted((s * X, s * (X - 0.55))); B.box(x0, x1, t, t + 0.18, 1.8, H - 1.6, MR)
        B.box(s * ow / 6 - 0.12, s * ow / 6 + 0.12, 0.0, 0.3, 2.0, zs + 0.8, MR)
    lis(B, -X, X, t, [(0.04, zm), (0.22, zm + 0.2), (0.22, zm + 0.6), (0.36, zm + 0.7), (0.36, zm + 1.0), (0.06, zm + 1.1)], MR, yb=0.0)
    if len(bands) > 3:
        z1 = (bands[2][1] + bands[3][0]) / 2
        tingkat(B, -X, X, zm + 1.0, z1, 2, L * 0.30, bands[2][0] + 0.3, bands[2][1] - 1.6, L * 0.15 * 1.3, 0.0, t, w=0.36, blok=1.1)
        tingkat(B, -X, X, z1, H - 1.6, 3, L * 0.17, bands[3][0] + 0.8, bands[3][1] - 1.4, L * 0.085 * 1.3, 0.0, t, w=0.22, blok=1.0)
    else:
        tingkat(B, -X, X, zm + 1.0, H - 1.6, 2, L * 0.30, bands[2][0], bands[2][1] - 1.6, L * 0.15 * 1.3, 0.0, t, w=0.36, blok=1.1)
    B.box(-X, X, 0.0, t, H - 1.6, H, BT); gerigi(B, -X, X, t, H - 1.35, H - 0.75, 1.0, 0.40)
    lis(B, -X, X, t, [(0.05, H - 1.65), (0.18, H - 1.4), (0.18, H - 0.7), (0.60, H - 0.6), (0.66, H - 0.2), (0.66, H)], MR, yb=0.0)
    parapet(B, -X, X, t - 0.75, t - 0.15, H, par, posts=2)
    return B


def polos_utara(H, t=0.9, par=1.0, zm=(16.7,)):
    return polos(H, par, t, mid=zm)


def pita_jendela(L, H, t=0.35, n=2, sill=1.0, par=1.0, zs=None):
    """Low one-storey bay (roof drums, bridges, clerestory): n windowed arches, moulding, small parapet."""
    B = Bag(wash(0.0)); X = L / 2; ow = L / n * 0.56; zs = H - 1.5 - ow / 2 * 1.25 if zs is None else zs
    tingkat(B, -X, X, 0.0, H - 0.7, n, ow, sill, zs, ow / 2 * 1.25, 0.0, t, w=0.24, blok=0.8)
    B.box(-X, X, 0.0, t, H - 0.7, H, BT)
    lis(B, -X, X, t, [(0.03, H - 0.7), (0.10, H - 0.5), (0.26, H - 0.4), (0.32, H - 0.12), (0.32, H)], MR, yb=0.0)
    if par:
        B.box(-X, X, t - 0.45, t - 0.12, H, H + par - 0.1, BT); B.box(-X, X, t - 0.52, t - 0.05, H + par - 0.1, H + par, MR)
    B.box(-X, X, t - 0.42, t - 0.15, H + par, H + par + 0.15, TP)
    return B


def polos_pita(H, t=0.35, par=1.0):
    B = Bag(wash(0.0)); X = 0.5
    B.box(-X, X, 0.0, t, 0.0, H, BT)
    lis(B, -X, X, t, [(0.03, H - 0.7), (0.10, H - 0.5), (0.26, H - 0.4), (0.32, H - 0.12), (0.32, H)], MR, yb=0.0)
    if par:
        B.box(-X, X, t - 0.45, t - 0.12, H, H + par - 0.1, BT); B.box(-X, X, t - 0.52, t - 0.05, H + par - 0.1, H + par, MR)
    B.box(-X, X, t - 0.42, t - 0.15, H + par, H + par + 0.15, TP)
    return B


# ================================================================================================= one-row Ottoman portico

def lengkung_serambi(L):
    """One arch of the reassembled Ottoman portico (brownish-yellow stone, 67-80 s): alternating voussoirs,
    low moulding and crown. y 0 = column line, +y towards the mataf."""
    Z = GB.PZ; B = Bag(lambda x, y, z: 0.55); X = L / 2
    h = X - 0.40
    AP.arch(B, -h, h, Z['spring'], Z['apex'] - Z['spring'], -X, X, Z['band'], -0.30, 0.30, 'arcades_batu', w=0.42, blok=0.42, vp=0.025, hood=0.05)
    B.stack([(-X, X, -0.34, 0.36, Z['band'] - 0.12), (-X, X, -0.34, 0.46, Z['band']), (-X, X, -0.34, 0.46, Z['band'] + 0.14)], 'arcades_vous_t')
    B.box(-X, X, 0.10, 0.34, Z['band'] + 0.1, Z['roof'] + 0.12, 'arcades_batu')
    return B


def tiang_serambi():
    Z = GB.PZ; B = Bag(lambda x, y, z: 0.5)
    B.box(-0.40, 0.40, -0.40, 0.40, 0.0, 0.30, 'saudi_granit', bev=0.03)
    B.lathe([(0.34, 0.30), (0.34, 0.42), (0.29, 0.50), (0.285, 1.6), (0.27, Z['shaft'] - 0.45)], 14, 'arcades_marmer')
    B.lathe([(0.30, Z['shaft'] - 0.45), (0.32, Z['shaft'] - 0.40), (0.32, Z['shaft'] - 0.28), (0.29, Z['shaft'] - 0.22)], 14, 'arcades_cincin')
    B.lathe([(0.32, 0.52), (0.33, 0.60), (0.31, 0.68)], 14, 'arcades_cincin')
    B.stack([(-0.29, 0.29, -0.29, 0.29, Z['shaft'] - 0.22), (-0.38, 0.38, -0.38, 0.38, Z['shaft'] + 0.12), (-0.38, 0.38, -0.38, 0.38, Z['shaft'] + 0.25),
             (-0.42, 0.42, -0.36, 0.36, Z['spring'] - 0.10), (-0.42, 0.42, -0.36, 0.36, Z['spring'])], 'arcades_hias')
    return B


def pilar_serambi():
    B = Bag(lambda x, y, z: 0.4); Z = GB.PZ
    B.box(-0.35, 0.35, -0.35, 0.35, 0.0, Z['spring'], 'arcades_batu'); B.box(-0.42, 0.42, -0.42, 0.42, Z['spring'] - 0.3, Z['spring'], 'arcades_vous_t')
    return B


def kubah_serambi():
    """Low white pointed dome (drum + 1.3 r, same as greybox._pdome) and a gold finial."""
    Z = GB.PZ; B = Bag(lambda x, y, z: 0.35); z0 = Z['roof'] - 0.05; zd = Z['drum']; r = 1.7; H = 1.3 * r
    prof = [(r + 0.14, z0), (r + 0.10, zd - 0.08), (r + 0.14, zd - 0.04), (r + 0.10, zd), (r, zd + 0.03)]
    for k in range(1, 9):
        q = 1 - k / 8; rr = r * q ** 0.86
        prof.append((max(rr, 0.05), zd + H * (1 - (rr / r) ** 1.45) if k < 8 else zd + H))
    B.lathe(prof, 20, 'arcades_kubah')
    z = zd + H - 0.04
    B.lathe([(0.05, z), (0.10, z + 0.12), (0.03, z + 0.22), (0.07, z + 0.32), (0.01, z + 0.50)], 6, 'saudi_emas')
    return B


# ================================================================================================= minarets

def sabit(B, z0, z1, s, m='saudi_emas'):
    """Gilded finial: stacked balls and a crescent open upwards."""
    H = z1 - z0; k = H / 1.6
    B.lathe([(0.10 * s, z0 - 0.15), (0.16 * s, z0), (0.06 * s, z0 + 0.06 * k), (0.05 * s, z0 + 0.16 * k), (0.17 * s, z0 + 0.27 * k), (0.19 * s, z0 + 0.36 * k),
             (0.14 * s, z0 + 0.46 * k), (0.045 * s, z0 + 0.54 * k), (0.045 * s, z0 + 0.62 * k), (0.12 * s, z0 + 0.70 * k), (0.11 * s, z0 + 0.79 * k),
             (0.035 * s, z0 + 0.88 * k), (0.03 * s, z0 + 1.10 * k)], 12, m)
    zc, R = z0 + 1.34 * k, 0.24 * k; n = 16; th = 0.05 * k
    out = [(R * math.cos(a), R * math.sin(a)) for a in [math.radians(-235 + 290 * i / n) for i in range(n + 1)]]
    inn = [(0.78 * R * math.cos(a), 0.19 * R + 0.78 * R * math.sin(a)) for a in [math.radians(-222 + 264 * i / n) for i in range(n + 1)]]
    V = [(x, y, zc + z) for y in (-th, th) for x, z in out + inn]; q = n + 1
    F = [(i, i + 1, q + i + 1, q + i) for i in range(n)] + [(2 * q + i + 1, 2 * q + i, 3 * q + i, 3 * q + i + 1) for i in range(n)]
    F += [(i + 1, i, 2 * q + i, 2 * q + i + 1) for i in range(n)] + [(q + i, q + i + 1, 3 * q + i + 1, 3 * q + i) for i in range(n)]
    B.add(V, F, m)


def _panel(B, a, r, w, z0, z1, rise, m, d=0.10, wall=MR, slit=0.0):
    """Blind arched niche on a flat face at distance r from the axis, facing angle a: raised frame d, infill m."""
    c, s = math.cos(a), math.sin(a); P = lambda x, o, z: ((r + o) * c - x * s, (r + o) * s + x * c, z)
    h = w / 2; f = 0.13 * max(1.0, w / 1.6)
    cc = AP.full(0.0, h, z1 - rise, rise, 0.0, 5); oo = AP.full(0.0, h, z1 - rise, rise, f, 5)
    B.add([P(x, 0.02, z) for x, z in cc] + [P(-h, 0.02, z0), P(h, 0.02, z0)], [tuple(range(len(cc) + 2))], m)
    pin = [(h, z0)] + cc + [(-h, z0)]; po = [(h + f, z0)] + oo + [(-h - f, z0)]; n = len(pin)
    B.add([P(x, d, z) for x, z in pin] + [P(x, d, z) for x, z in po] + [P(x, 0.0, z) for x, z in po] + [P(x, 0.0, z) for x, z in pin],
          [(j, j + 1, n + j + 1, n + j) for j in range(n - 1)] + [(n + j, n + j + 1, 2 * n + j + 1, 2 * n + j) for j in range(n - 1)] +
          [(j + 1, j, 3 * n + j, 3 * n + j + 1) for j in range(n - 1)], wall)
    if slit:
        q = slit / 2; zm = (z0 + z1) / 2
        for zz in ((zm - (z1 - z0) * 0.22, zm + (z1 - z0) * 0.12),) if z1 - z0 < 7 else ((z0 + (z1 - z0) * 0.14, z0 + (z1 - z0) * 0.36), (z0 + (z1 - z0) * 0.54, z0 + (z1 - z0) * 0.76)):
            B.add([P(-q, 0.05, zz[0]), P(q, 0.05, zz[0]), P(q, 0.05, zz[1]), P(0.0, 0.05, zz[1] + q * 1.6), P(-q, 0.05, zz[1])], [(0, 1, 2, 3, 4)], 'saudi_jendela')


def _balkon(B, r0, ro, zf, s, atap=True, hk=3.0, rin=None):
    """Octagonal balcony: three tiers of serrated corbels, floor, balustrade, and (canopy) eight posts with a sloped
    green-tiled hood. r0 = shaft radius below, ro = floor radius (to the ribs, same as greybox)."""
    n = 32; ph = math.pi / 8; ap = math.cos(math.pi / 8)
    drop = 2.0 * s
    for k in range(3):                                              # corbel tiers (simplified muqarnas)
        a0, a1 = r0 + (ro - r0) * (k / 3.0) ** 0.9, r0 + (ro - r0) * ((k + 1) / 3.0) ** 0.9
        z0, z1 = zf - drop + drop * k / 3, zf - drop + drop * (k + 1) / 3
        sh = (k % 2) * math.pi / 16; V = []
        for z, ra, rb in ((z0, a0 * 0.98, a0 * 0.98), (z0 + 0.45 * drop / 3, a0 + 0.02, a0 + (a1 - a0) * 0.6), (z1 - 0.05, a1 - 0.16 * s, a1), (z1, a1 - 0.16 * s, a1)):
            V += [((ra if i % 2 else rb) * math.cos(sh + TAU * i / n), (ra if i % 2 else rb) * math.sin(sh + TAU * i / n), z) for i in range(n)]
        F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(3) for i in range(n)]
        F.append(tuple(3 * n + i for i in range(n)))
        B.add(V, F, MR if k % 2 == 0 else BT)
    B.lathe([(ro - 0.05, zf - 0.10), (ro + 0.12, zf - 0.02), (ro + 0.12, zf + 0.22), (ro, zf + 0.30)], 8, MR, smooth=False, phase=ph)
    B.lathe([(ro + 0.13, zf + 0.02), (ro + 0.13, zf + 0.18)], 8, TP, smooth=False, phase=ph, cap=False)
    side = 2 * ro * math.sin(math.pi / 8)
    for k in range(8):                                              # balustrade: corner posts, rail, bars
        a = ph + TAU * (k + 0.5) / 8; c, q = math.cos(a), math.sin(a); rr = ro * ap - 0.12
        P = lambda x: (rr * c - x * q, rr * q + x * c)
        B.obox(*P(0.0), a + math.pi / 2, side, 0.14, zf + 0.25, zf + 0.42, MR)
        B.obox(*P(0.0), a + math.pi / 2, side, 0.20, zf + 1.22, zf + 1.36, MR)
        for i in range(7):
            x = side * ((i + 0.5) / 7 - 0.5)
            B.obox(*P(x), a + math.pi / 2, side / 7 * 0.52, 0.07, zf + 0.40, zf + 1.24, MR)
        a = ph + TAU * k / 8
        B.obox((ro - 0.14) * math.cos(a), (ro - 0.14) * math.sin(a), a, 0.30, 0.30, zf + 0.25, zf + 1.55, MR)
    if atap:
        rc = ro - 0.42 * s; zt = zf + hk
        for k in range(8):
            a = ph + TAU * k / 8
            B.cyl(rc * math.cos(a), rc * math.sin(a), zf + 0.25, zt - 0.3, 0.13 * s, 0.12 * s, 8, MR)
            B.obox(rc * math.cos(a), rc * math.sin(a), a, 0.36 * s, 0.36 * s, zt - 0.35, zt, MR)
        ri = rin if rin else r0 * 0.9
        B.lathe([(ri, zt + 0.95 * s), (ro - 0.05, zt + 0.12), (ro + 0.10, zt + 0.02), (ro + 0.10, zt - 0.10)], 8, 'saudi_hijau', smooth=False, phase=ph, cap=False)
        B.lathe([(ro + 0.10, zt - 0.10), (rc - 0.2, zt - 0.12), (ri, zt - 0.02)], 8, BT, smooth=False, phase=ph, cap=False)
        B.lathe([(ri + 0.12, zt + 0.90 * s), (ri + 0.12, zt + 1.10 * s), (ri, zt + 1.2 * s)], 8, MR, smooth=False, phase=ph, cap=False)


def menara(H, s=1.0):
    """Saudi minaret of height H (89 m, s 1; 137.5 m, s 1.35) with the divisions of greybox._minaret: square base with cut
    corners faced in marble, octagonal shaft, three balconies with green hoods (1969 photo), pillared lantern, small ribbed
    dome, gilded finial and crescent. Attribute sorot: floodlights from each balcony upwards."""
    f = lambda k: H * k
    lv = [0.0, f(0.345), f(0.603), f(0.756), f(0.868), H]
    def sor(x, y, z):
        for a, b in zip(lv, lv[1:]):
            if z < b - 0.05 or b == H:
                return 2.0 * ((1.0 if a else 0.5) - 0.62 * min(1.0, max(0.0, z - a) / (b - a)) ** 0.8 * (1.0 if a else 0.5))
        return 0.4
    B = Bag(sor); b = 3.5 * s; ph = math.pi / 8; ap = math.cos(ph)
    zc = f(0.33)
    B.loft8([(b + 0.45, 0.5 * s, 0.0), (b + 0.45, 0.5 * s, 1.6), (b + 0.12, 0.45 * s, 2.0)], GR)
    B.loft8([(b, 0.55 * s, 1.9), (b * 0.965, 0.55 * s, zc - 1.8 * s)], MR)
    zz = [2.6, zc * 0.38, zc * 0.70, zc - 2.3 * s]
    for i in range(3):
        for k in range(4):
            a = k * math.pi / 2; w = 2.0 * s if i != 1 else 1.5 * s
            for x in ((0.0,) if i != 1 else (-1.25 * s, 1.25 * s)):
                a_, r_ = a, b * 0.985
                if x:                                               # two niches side by side: shift sideways
                    T = Bag(); _panel(T, 0.0, r_, w, zz[i] + 0.5, zz[i + 1] - 0.6, w * 0.62, BT, slit=0.34 * s)
                    T.v = [(px, py + x, pz) for px, py, pz in T.v]; B.merge(T, 0, 0, 0, a_)
                else:
                    _panel(B, a_, r_, w * 1.25, zz[i] + 0.5, zz[i + 1] - 0.6, w * 0.75, BT, slit=0.42 * s)
        q = b * (1.0 - 0.035 * zz[i + 1] / zc) + 0.10
        B.loft8([(q, 0.55 * s, zz[i + 1] - 0.18), (q + 0.10, 0.55 * s, zz[i + 1]), (q, 0.55 * s, zz[i + 1] + 0.22)], BT)
    # top of the square base widening into an octagon
    B.loft8([(b * 0.965, 0.55 * s, zc - 1.9 * s), (3.95 * s, 1.5 * s, zc - 0.75 * s), (4.25 * s * ap, 4.25 * s * ap * 0.586, zc - 0.1)], BT)
    r = [3.0 * s, 2.7 * s, 2.4 * s]; dk = [4.3 * s, 4.2 * s, 3.8 * s]
    z0s = [zc, f(0.585), f(0.74)]; z1s = [f(0.585), f(0.74), f(0.855)]
    _balkon(B, 3.7 * s, dk[0], zc, s, hk=3.3 * s, rin=r[0] * 0.98)
    for i in range(2):
        a0, a1 = z0s[i] + 0.2, z1s[i]
        B.lathe([(r[i], a0), (r[i] * 0.97, a1 - 1.8 * s)], 8, MR, smooth=False, phase=ph, cap=False)
        zb = a0 + 4.8 * s; zt = a1 - 2.6 * s
        for k in range(8):
            a = TAU * k / 8
            _panel(B, a, r[i] * 0.975 * ap, r[i] * 0.42, zb, zt, r[i] * 0.30, BT, slit=0.30 * s if k % 2 == 0 else 0.0, d=0.09)
            _panel(B, a, r[i] * 0.995 * ap, 0.95 * s, a0 + 0.1, a0 + 2.5 * s, 0.55 * s, 'saudi_pintu' if k % 2 == 0 else BT, d=0.07)
        B.lathe([(r[i] * 0.985, zt + 0.35 * s), (r[i] * 1.05, zt + 0.5 * s), (r[i] * 1.05, zt + 0.75 * s), (r[i] * 0.97, zt + 0.85 * s)], 8, BT, smooth=False, phase=ph, cap=False)
        _balkon(B, r[i] * 0.97, dk[i + 1], z1s[i], s * (0.95 if i == 0 else 0.85), hk=(3.0 if i == 0 else 2.6) * s, rin=r[i + 1] * 0.98)
    # lantern: narrow core, eight posts, small arches
    z0, z1 = z0s[2] + 0.2, z1s[2]; rc = 2.05 * s
    B.lathe([(r[2] * 0.98, z0), (r[2] * 0.98, z0 + 4.0 * s)], 8, MR, smooth=False, phase=ph, cap=False)
    B.lathe([(r[2] * 0.98, z0 + 4.0 * s), (r[2] * 1.06, z0 + 4.15 * s), (r[2] * 1.06, z0 + 4.4 * s), (1.35 * s, z0 + 4.5 * s), (1.35 * s, z1 - 0.8)], 12, MR, cap=False)
    for k in range(8):
        a = ph + TAU * k / 8
        B.cyl(rc * math.cos(a), rc * math.sin(a), z0 + 4.3 * s, z1 - 1.5 * s, 0.20 * s, 0.18 * s, 8, MR)
        T = Bag(); hw = rc * math.sin(math.pi / 8)
        AP.arch(T, -hw + 0.2 * s, hw - 0.2 * s, z1 - 1.5 * s, 0.7 * s, -hw, hw, z1 + 0.05, -0.16 * s, 0.16 * s, MR, w=0.1, blok=0.5, vous=(MR, MR), vp=0.02)
        T.v = [(x, y + rc * ap, z) for x, y, z in T.v]; B.merge(T, 0, 0, 0, TAU * k / 8)
    _balkon(B, 2.2 * s, 2.9 * s, z1 + 0.05, 0.55 * s, atap=False)
    # cap: drum, pointed ribbed dome, finial
    z0, z2 = f(0.868), f(0.962)
    B.lathe([(2.25 * s, z0 - 0.7), (2.25 * s, z0 + 0.9 * s), (2.42 * s, z0 + 1.0 * s), (2.42 * s, z0 + 1.25 * s), (2.2 * s, z0 + 1.35 * s)], 16, MR, smooth=False)
    prof = [(2.2, 0.0), (2.32, 0.10), (2.30, 0.20), (2.10, 0.33), (1.72, 0.46), (1.22, 0.59), (0.78, 0.71), (0.46, 0.83), (0.28, 0.93), (0.20, 1.0)]
    zb = z0 + 1.35 * s
    B.lathe([(a * s, zb + (z2 - zb) * q) for a, q in prof], 24, 'saudi_kubah', wob=lambda a, z, rr: rr * (1.0 + 0.035 * abs(math.cos(8 * a))))
    sabit(B, z2 - 0.15, H, 2.4 * s)
    return B


# ================================================================================================= gates

def gerbang(w, d, H, tiga=True, wall=BT):
    """Gate block w x d x H centred at (0, 0), +y outwards. Pointed arched portal (height 0.62 H as in the grey-box)
    on two faces: deep recess, doors and geometric lattice, marble frame, two side niches, moulding, stepped crown,
    plain gold band, parapeted roof."""
    B = Bag(wash(0.0, 0.66 * H)); X, Y = w / 2, d / 2; k = H / 27.5
    zo = 0.62 * H; rel = 2.6 * k
    ow = 0.36 * w if tiga else 0.5 * w; sw = 0.15 * w
    B.box(-X, X, -Y + rel, Y - rel, 0.0, H, wall)
    zs = zo - ow / 2 * 1.35
    for sg in (1, -1):
        T = Bag(); y1 = Y; y0 = Y - rel
        c1 = ow / 2 + 0.9 * k; c2 = c1 + sw + 1.4 * k                # bay limits: middle, side, corner
        T.box(-X, X, y0, y1 + 0.18, 0.0, 1.4 * k, GR)
        T.box(-c1, -ow / 2, y0, y1, 0.0, zs, wall); T.box(ow / 2, c1, y0, y1, 0.0, zs, wall)
        AP.arch(T, -ow / 2, ow / 2, zs, ow / 2 * 1.35, -c1, c1, zo + 1.6 * k, y0, y1, wall, w=0.75 * k, blok=0.9 * k, vous=(MR, TU), vp=0.06, hood=0.12, hw=0.22, hood_mat=MR)
        A = AP.full(0.0, ow / 2, zs, ow / 2 * 1.35, 0.0, 9)
        T.add([(x, y0 + 0.25, z) for x, z in A], [tuple(range(len(A)))], KS)
        T.box(-ow / 2, ow / 2, y0, y0 + 0.4, zs - 0.35 * k, zs + 0.25 * k, MR)
        for i in range(3):                                          # three latticed door leaves below
            x = (i - 1) * ow / 3; h = ow / 6 - 0.35 * k
            T.box(x - h, x + h, y0, y0 + 0.25, 0.2, zs * 0.62, 'saudi_pintu')
            T.box(x - h - 0.2 * k, x + h + 0.2 * k, y0, y0 + 0.4, zs * 0.62, zs * 0.62 + 0.4 * k, MR)
            T.box(x - h, x + h, y0, y0 + 0.2, zs * 0.62 + 0.4 * k, zs - 0.35 * k, KS)
        for i in (-1, 0, 1, 2):
            x = (i - 0.5) * ow / 3; T.box(x - 0.22 * k, x + 0.22 * k, y0, y0 + 0.5, 0.0, zs - 0.35 * k, MR)
        zq = zs * 0.80
        for sx in (-1, 1):                                          # side bays: lower niche and upper window
            lo, hi = sorted((sx * c1, sx * c2)); xc = (lo + hi) / 2; h = sw / 2
            T.box(lo, xc - h, y0, y1, 0.0, zq, wall); T.box(xc + h, hi, y0, y1, 0.0, zq, wall)
            AP.arch(T, xc - h, xc + h, zq, h * 1.35, lo, hi, zo + 1.6 * k, y0, y1, wall, w=0.42 * k, blok=0.8 * k, vous=(MR, MR), vp=0.05, hood=0.08, hood_mat=MR)
            A = AP.full(xc, h, zq, h * 1.35, 0.0, 6)
            T.add([(x, y0 + 0.25, z) for x, z in A], [tuple(range(len(A)))], KS)
            T.box(xc - h, xc + h, y0, y0 + 0.25, 0.2, zq * 0.6, 'saudi_pintu'); T.box(xc - h, xc + h, y0, y0 + 0.4, zq * 0.6, zq * 0.6 + 0.5 * k, MR)
            T.box(xc - h, xc + h, y0, y0 + 0.2, zq * 0.6 + 0.5 * k, zq, KS)
            lo, hi = sorted((sx * c2, sx * X))
            if hi > lo + 0.05:
                T.box(lo, hi, y0, y1, 0.0, zo + 1.6 * k, wall)
                if hi - lo > 1.2 * k:
                    xm = (lo + hi) / 2; q = (hi - lo) * 0.28
                    for za, zb in ((2.2 * k, zo * 0.45), (zo * 0.52, zo * 0.96)):
                        T.box(xm - q, xm + q, y1, y1 + 0.08, za, zb, MR); T.box(xm - q * 0.6, xm + q * 0.6, y1 + 0.02, y1 + 0.12, za + 0.4 * k, zb - 0.4 * k, 'saudi_lis')
        zt = zo + 1.6 * k
        T.box(-X, X, y0, y1, zt, H, wall)
        lis(T, -X, X, y1, [(0.05, zt), (0.22, zt + 0.25 * k), (0.22, zt + 0.7 * k), (0.38, zt + 0.85 * k), (0.38, zt + 1.2 * k), (0.06, zt + 1.35 * k)], MR, yb=y0)
        za, zb = zt + 1.9 * k, H - 3.4 * k
        n = max(5, round(w / (3.2 * k)))
        for i in range(n):                                          # row of small niches above the portal
            x = -X + (i + 0.5) * w / n; q = w / n * 0.30
            A = AP.full(x, q, zb - q * 1.3, q * 1.2, 0.0, 5)
            T.add([(x_, y1 + 0.03, z) for x_, z in A] + [(x - q, y1 + 0.03, za), (x + q, y1 + 0.03, za)], [tuple(range(len(A) + 2))], KS)
            T.box(x - w / n / 2 - 0.12 * k, x - w / n / 2 + 0.12 * k, y1, y1 + 0.16, za - 0.3 * k, zb + 0.5 * k, MR)
        T.box(-0.25 * w, 0.25 * w, y1, y1 + 0.22, H - 2.6, H - 1.9, 'saudi_emas')   # plain gold band (at the greybox position)
        T.box(-0.25 * w - 0.3, 0.25 * w + 0.3, y1, y1 + 0.14, H - 2.85, H - 1.65, MR)
        gerigi(T, -X, X, y1, H - 1.35 * k, H - 0.8 * k, 1.0 * k, 0.45 * k)
        lis(T, -X, X, y1, [(0.05, H - 1.6 * k), (0.2, H - 1.35 * k), (0.2, H - 0.8 * k), (0.62 * k, H - 0.7 * k), (0.7 * k, H - 0.2), (0.7 * k, H)], MR, yb=y0)
        AP.crown(T, -X, X, 1.5 * k, H + 0.6 * k, y1 - 0.45 * k, y1, AP.TANGGA, BT, 1.75 * k)
        T.box(-X, X, y1 - 0.5 * k, y1 + 0.05, H - 0.05, H + 0.62 * k, MR)
        T.box(-X, X, y1 - 0.02, y1 + 0.12, H + 0.1, H + 0.3, TP)
        B.merge(T, 0, 0, 0, 0.0 if sg > 0 else math.pi)
    for sx in (-1, 1):                                              # short sides: three tall blind niches
        T = Bag()
        for i in range(3):
            y = -Y + (i + 0.5) * d / 3; q = d / 3 * 0.30
            A = AP.full(y, q, zo - q, q * 1.3, 0.0, 6)
            T.add([(y_, X + 0.03, z) for y_, z in A] + [(y - q, X + 0.03, 2.0 * k), (y + q, X + 0.03, 2.0 * k)], [tuple(range(len(A) + 2))], KS)
            T.box(y - d / 6 - 0.15, y - d / 6 + 0.15, X, X + 0.2, 1.4 * k, H - 1.5 * k, MR)
        lis(T, -Y, Y, X, [(0.05, zo + 1.6 * k), (0.25, zo + 2.0 * k), (0.38, zo + 2.6 * k), (0.06, zo + 2.9 * k)], MR, yb=X - 0.3)
        lis(T, -Y, Y, X, [(0.05, H - 1.6 * k), (0.2, H - 0.9 * k), (0.62 * k, H - 0.7 * k), (0.7 * k, H)], MR, yb=X - 0.3)
        T.box(-Y, Y, X - 0.45 * k, X, H - 0.05, H + 0.62 * k, MR); AP.crown(T, -Y, Y, 1.5 * k, H + 0.6 * k, X - 0.45 * k, X, AP.TANGGA, BT, 1.75 * k)
        B.merge(T, 0, 0, 0, -sx * math.pi / 2)
    B.box(-X + 0.6, X - 0.6, -Y + 0.6, Y - 0.6, H, H + 0.06, 'saudi_atap')
    B.box(-X * 0.5, X * 0.5, -Y * 0.3, Y * 0.3, H, H + 0.9 * k, BT); B.box(-X * 0.44, X * 0.44, -Y * 0.22, Y * 0.22, H + 0.9 * k, H + 1.0 * k, 'saudi_kaca')
    return B


# ================================================================================================= domes

def kubah(r, z0, zd, seg=64, nj=20, puncak=2.0, tinggi=None, alas=0.0):
    """Large dome of radius r: drum z0..zd with nj arched windows and lamp moulding, ribbed hemisphere
    (apex at zd + height, default r), crescent finial as tall as the apex. z relative to the prototype base."""
    B = Bag(lambda x, y, z: 0.9 if z < zd else max(0.25, 0.8 - 0.5 * (z - zd) / r)); h = r if tinggi is None else tinggi
    if alas:
        B.lathe([(r + alas, z0), (r + alas, z0 + 0.45), (r + 0.2, z0 + 0.5)], seg, MR, smooth=False)
    B.lathe([(r - 0.02, z0), (r - 0.02, zd - 0.7)], seg, JD, cap=False)
    zs = zd - 0.9; ww = TAU * r / nj
    for k in range(nj):                                             # arched drum bays
        T = Bag(); X = ww / 2 * 1.02; q = X * 0.52
        zz = max(z0 + 0.6, zs - q * 1.3 - 0.4)
        tingkat(T, -X, X, z0, zd - 0.6, 1, 2 * q, z0 + 0.5, zz, q * 1.15, 0.0, 0.34, w=0.18, blok=0.7, ambang=False)
        T.v = [(x, y + r - 0.06, z) for x, y, z in T.v]; B.merge(T, 0, 0, 0, TAU * k / nj)
    B.lathe([(r + 0.26, zd - 0.75), (r + 0.40, zd - 0.6), (r + 0.40, zd - 0.42), (r + 0.52, zd - 0.34), (r + 0.52, zd - 0.12)], seg, MR, smooth=False, cap=False)
    B.lathe([(r + 0.45, zd - 0.12), (r + 0.45, zd + 0.03), (r + 0.1, zd + 0.06)], seg, TP, smooth=False, cap=False)
    prof = [(r * 1.0, zd)] + [(r * math.cos(0.5 * math.pi * i / 14), zd + h * math.sin(0.5 * math.pi * i / 14)) for i in range(1, 14)] + [(0.12, zd + h)]
    nr = 24
    B.lathe(prof, nr * 4, 'saudi_kubah', wob=lambda a, z, rr: rr * (1.0 + (0.018 if round(a / TAU * nr * 4) % 4 == 0 else 0.0)))
    sabit(B, zd + h - 0.1, zd + h + puncak, 1.0 + r / 7.0)
    return B


def kubah_kaca(poly, zb, zt):
    """Low polygonal cone roof on the north building (greybox: pyramid): curved glass faces between marble ribs.
    poly = points relative to its centre; base zb, apex zt."""
    B = Bag(lambda x, y, z: 0.5); n = len(poly); rows = []
    for q in (0.0, 0.25, 0.5, 0.75, 1.0):
        sc = 1.0 - q; z = zb + (zt - zb) * math.sin(0.5 * math.pi * q) ** 0.85
        rows.append([(x * max(sc, 0.04), y * max(sc, 0.04), z) for x, y in poly])
    V = [p for r in rows for p in r]
    B.add(V, [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(4) for i in range(n)] + [tuple(range(4 * n, 5 * n))], 'saudi_kubah')
    for i in range(n):
        x, y = poly[i]
        for j in range(4):
            (xa, ya, za), (xb, yb, zb_) = rows[j][i], rows[j + 1][i]
            a = math.atan2(y, x) + math.pi / 2; c, s = 0.22 * math.cos(a), 0.22 * math.sin(a)
            B.add([(xa - c, ya - s, za + 0.12), (xa + c, ya + s, za + 0.12), (xb + c, yb + s, zb_ + 0.12), (xb - c, yb - s, zb_ + 0.12),
                   (xa - c, ya - s, za - 0.1), (xa + c, ya + s, za - 0.1), (xb + c, yb + s, zb_ - 0.1), (xb - c, yb - s, zb_ - 0.1)],
                  [(0, 1, 2, 3), (4, 5, 1, 0), (7, 3, 2, 6), (4, 0, 3, 7), (5, 6, 2, 1)], MR)
    return B


# ================================================================================================= roof objects

def sky_kotak(s=2.6, h=1.25):
    """Square skylight: stone sill, framed glass pyramid."""
    B = Bag(); q = s / 2
    B.stack([(-q - 0.22, q + 0.22, -q - 0.22, q + 0.22, 0.0), (-q - 0.22, q + 0.22, -q - 0.22, q + 0.22, 0.45), (-q - 0.12, q + 0.12, -q - 0.12, q + 0.12, 0.52)], MR)
    V = [(-q, -q, 0.5), (q, -q, 0.5), (q, q, 0.5), (-q, q, 0.5), (0, 0, h)]
    B.add(V, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], 'saudi_kaca')
    for i in range(4):
        x, y = V[i][:2]; a = math.atan2(y, x); c, k = -math.sin(a) * 0.05, math.cos(a) * 0.05
        B.add([(x - c, y - k, 0.56), (x + c, y + k, 0.56), (c, k, h + 0.06), (-c, -k, h + 0.06)], [(0, 1, 2, 3)], MR)
        a = i * math.pi / 2; c, k = math.cos(a), math.sin(a)
        for u in (-0.33, 0.33):
            p = lambda r, z, o: (r * c - (u * s * (r / q) + o) * k, r * k + (u * s * (r / q) + o) * c, z)
            B.add([p(q, 0.54, -0.03), p(q, 0.54, 0.03), p(0.35 * q, h - 0.35 * (h - 0.5) + 0.03, 0.03), p(0.35 * q, h - 0.35 * (h - 0.5) + 0.03, -0.03)], [(0, 1, 2, 3)], MR)
    return B


def sky_panjang(lx, ly, h=1.7, n=6):
    """Elongated gabled skylight: sill, two glass faces, ribs every n parts."""
    B = Bag(); X, Y = lx / 2, ly / 2
    B.box(-X - 0.25, X + 0.25, -Y - 0.25, Y + 0.25, 0.0, 0.6, MR)
    V = [(-X, -Y, 0.6), (X, -Y, 0.6), (X, 0, h), (-X, 0, h), (X, Y, 0.6), (-X, Y, 0.6)]
    B.add(V, [(0, 1, 2, 3), (3, 2, 4, 5), (1, 4, 2), (0, 3, 5)], 'saudi_kaca')
    for i in range(n + 1):
        x = -X + lx * i / n
        for y in (-Y, Y):
            B.add([(x - 0.08, y, 0.66), (x + 0.08, y, 0.66), (x + 0.08, 0, h + 0.07), (x - 0.08, 0, h + 0.07)], [(0, 1, 2, 3)], MR)
    B.box(-X, X, -0.12, 0.12, h - 0.02, h + 0.12, MR)
    return B


def _kipas_mesin(B, x, y, z, r):
    B.lathe([(r, z), (r, z + 0.18), (r * 0.9, z + 0.18), (r * 0.9, z + 0.05)], 14, 'saudi_logam', cx=x, cy=y, smooth=False, cap=False)
    B.lathe([(r * 0.9, z + 0.06), (0.05, z + 0.06)], 14, 'saudi_gelap', cx=x, cy=y, smooth=False)


def ahu(v=0):
    """Air-handling unit: 0 = long unit with three fans and ducts, 1 = four condensers, 2 = screened plant yard."""
    B = Bag()
    if v == 0:
        B.box(-2.7, 2.7, -1.2, 1.2, 0.0, 0.25, TU); B.box(-2.6, 2.6, -1.1, 1.1, 0.25, 2.1, 'saudi_logam', bev=0.06)
        for x in (-1.7, 0.0, 1.7):
            _kipas_mesin(B, x, 0.0, 2.1, 0.72)
        B.box(2.6, 3.7, -0.5, 0.5, 0.5, 1.4, 'saudi_logam'); B.box(3.1, 3.7, -0.5, 0.5, 0.0, 1.4, 'saudi_logam')
        for i in range(5):
            B.box(-2.5 + i, -1.75 + i, -1.13, -1.08, 0.6, 1.7, 'saudi_gelap')
    elif v == 1:
        B.box(-2.1, 2.1, -1.3, 1.3, 0.0, 0.2, TU)
        for x in (-1.0, 1.0):
            for y in (-0.65, 0.65):
                B.box(x - 0.6, x + 0.6, y - 0.45, y + 0.45, 0.2, 1.35, 'saudi_logam', bev=0.05); _kipas_mesin(B, x, y, 1.35, 0.38)
        B.box(-2.1, 2.1, -0.09, 0.09, 0.3, 0.5, 'saudi_baja')
    else:
        X, Y = 7.0, 4.2
        for y in (-Y, Y):
            B.box(-X, X, y - 0.12, y + 0.12, 0.0, 2.6, BT); B.box(-X - 0.1, X + 0.1, y - 0.2, y + 0.2, 2.6, 2.75, MR)
        for x in (-X, X):
            B.box(x - 0.12, x + 0.12, -Y, Y, 0.0, 2.6, BT); B.box(x - 0.2, x + 0.2, -Y, Y, 2.6, 2.75, MR)
        B.box(-X, X, -Y, Y, 0.0, 0.12, 'saudi_gelap')
        for i in range(4):
            x = -5.1 + 3.4 * i
            B.box(x - 1.35, x + 1.35, -3.2, 3.2, 0.12, 2.0, 'saudi_logam', bev=0.08)
            for y in (-2.0, 0.0, 2.0):
                _kipas_mesin(B, x, y, 2.0, 0.85)
    return B


def rumah_tangga(lx=4.6, ly=3.4, h=3.0):
    """Roof stair head: small building with an arched door, moulding, low parapet."""
    B = Bag(lambda x, y, z: 0.12); X, Y = lx / 2, ly / 2
    B.box(-X, X, -Y, Y, 0.0, h, BT); B.box(-X - 0.08, X + 0.08, -Y - 0.08, Y + 0.08, 0.0, 0.3, GR)
    B.stack([(-X - 0.05, X + 0.05, -Y - 0.05, Y + 0.05, h - 0.4), (-X - 0.25, X + 0.25, -Y - 0.25, Y + 0.25, h - 0.15), (-X - 0.25, X + 0.25, -Y - 0.25, Y + 0.25, h)], MR)
    B.box(-X + 0.2, X - 0.2, -Y + 0.2, Y - 0.2, h, h + 0.05, TU)
    for sg in (1, -1):
        A = AP.full(0.0, 0.7, 1.7, 0.75, 0.0, 5)
        B.add([(x, sg * (Y + 0.03), z) for x, z in A] + [(-0.7, sg * (Y + 0.03), 0.1), (0.7, sg * (Y + 0.03), 0.1)], [tuple(range(len(A) + 2))], 'saudi_pintu')
        A = AP.full(0.0, 0.45, 1.6, 0.5, 0.0, 4)
        B.add([(sg * (X + 0.03), x, z) for x, z in A] + [(sg * (X + 0.03), -0.45, 0.8), (sg * (X + 0.03), 0.45, 0.8)], [tuple(range(len(A) + 2))], KS)
    return B


def ventilasi():
    B = Bag(); B.box(-0.45, 0.45, -0.45, 0.45, 0.0, 0.7, BT); B.box(-0.38, 0.38, -0.38, 0.38, 0.7, 0.9, 'saudi_gelap'); B.box(-0.58, 0.58, -0.58, 0.58, 0.9, 1.0, MR)
    return B


def lampu_atap(h=4.2):
    """Roof lamp post with four white globes (drone footage 01:06)."""
    B = Bag(); B.box(-0.28, 0.28, -0.28, 0.28, 0.0, 0.5, MR); B.cyl(0, 0, 0.5, h, 0.07, 0.05, 8, 'saudi_baja')
    for k in range(4):
        a = TAU * k / 4 + 0.4; x, y = 0.48 * math.cos(a), 0.48 * math.sin(a)
        B.obox(x / 2, y / 2, a, 0.48, 0.06, h - 0.10, h - 0.04, 'saudi_baja')
        B.lathe([(0.06, h - 0.06), (0.20, h + 0.05), (0.24, h + 0.20), (0.18, h + 0.36), (0.04, h + 0.44)], 10, 'saudi_lampu', cx=x, cy=y)
    return B


def tiang_sorot(h=GB.H_MAST):
    """Plaza floodlight mast: tapering steel pole, ring with ten tilted lamps above the lamp point."""
    B = Bag(); B.box(-0.9, 0.9, -0.9, 0.9, 0.0, 0.9, MR, bev=0.1); B.cyl(0, 0, 0.9, h + 0.9, 0.42, 0.16, 12, 'saudi_baja')
    B.lathe([(1.5, h + 0.55), (1.6, h + 0.55), (1.6, h + 0.75), (1.5, h + 0.75)], 20, 'saudi_baja', smooth=False, cap=False)
    for k in range(10):
        a = TAU * k / 10; c, s = math.cos(a), math.sin(a)
        if k % 2 == 0:
            B.obox(0.8 * c, 0.8 * s, a, 1.6, 0.08, h + 0.6, h + 0.7, 'saudi_baja')
        B.obox(1.75 * c, 1.75 * s, a, 0.45, 0.62, h + 0.35, h + 0.95, 'saudi_baja')
        B.obox(1.80 * c, 1.80 * s, a, 0.50, 0.52, h + 0.30, h + 0.40, 'saudi_lampu')
    return B


def lampu_plaza(h=7.5):
    """Pedestrian lamp post on the plaza lane axes: pole, two arms, two lamp heads."""
    B = Bag(); B.box(-0.3, 0.3, -0.3, 0.3, 0.0, 0.8, GR); B.cyl(0, 0, 0.8, h, 0.11, 0.07, 8, 'saudi_baja')
    B.box(-1.1, 1.1, -0.05, 0.05, h - 0.12, h - 0.02, 'saudi_baja')
    for x in (-1.0, 1.0):
        B.box(x - 0.34, x + 0.34, -0.22, 0.22, h - 0.14, h - 0.02, 'saudi_baja'); B.box(x - 0.30, x + 0.30, -0.18, 0.18, h - 0.22, h - 0.13, 'saudi_lampu')
    return B


def dinding_rendah(L=10.0, h=1.1):
    B = Bag(lambda x, y, z: 0.05); B.box(-L / 2, L / 2, -0.25, 0.25, 0.0, h, BT); B.box(-L / 2, L / 2, -0.34, 0.34, h, h + 0.14, MR)
    for x in (-L / 2, 0.0):
        B.box(x - 0.3, x + 0.3, -0.36, 0.36, 0.0, h + 0.05, MR)
    return B


def pavilion(lx, ly, h=4.0):
    """Glass pavilion on the north building roof (greybox: lit box with a dark roof): framed glass walls, serrated
    skylight roof inside a marble frame. h total."""
    B = Bag(lambda x, y, z: 0.5); X, Y = lx / 2, ly / 2
    B.box(-X, X, -Y, Y, 0.0, h - 0.7, 'saudi_jendela')
    for x0, x1, y0, y1 in ((-X, X, -Y - 0.1, -Y + 0.3), (-X, X, Y - 0.3, Y + 0.1), (-X - 0.1, -X + 0.3, -Y, Y), (X - 0.3, X + 0.1, -Y, Y)):
        B.box(x0, x1, y0, y1, 0.0, 0.5, MR); B.box(x0, x1, y0, y1, h - 0.9, h, MR)
    nx, ny = max(2, round(lx / 4.0)), max(2, round(ly / 4.0))
    for i in range(nx + 1):
        x = -X + lx * i / nx
        for y in (-Y, Y):
            B.box(x - 0.18, x + 0.18, y - 0.16, y + 0.16, 0.0, h - 0.5, MR)
    for j in range(1, ny):
        y = -Y + ly * j / ny
        for x in (-X, X):
            B.box(x - 0.16, x + 0.16, y - 0.18, y + 0.18, 0.0, h - 0.5, MR)
    for i in range(nx):                                             # serrated glass roof
        a, b = -X + 0.3 + (lx - 0.6) * i / nx, -X + 0.3 + (lx - 0.6) * (i + 1) / nx; m = (a + b) / 2
        B.add([(a, -Y + 0.3, h - 0.65), (m, -Y + 0.3, h - 0.05), (m, Y - 0.3, h - 0.05), (a, Y - 0.3, h - 0.65), (b, -Y + 0.3, h - 0.65), (b, Y - 0.3, h - 0.65)],
              [(0, 1, 2, 3), (1, 4, 5, 2)], 'saudi_kaca')
        B.box(a - 0.10, a + 0.10, -Y + 0.3, Y - 0.3, h - 0.70, h - 0.45, MR)
    for j in range(1, ny):
        y = -Y + ly * j / ny; B.box(-X + 0.3, X - 0.3, y - 0.07, y + 0.07, h - 0.40, h - 0.02, MR)
    return B
