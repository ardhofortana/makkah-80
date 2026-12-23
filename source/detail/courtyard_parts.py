"""Helpers for the courtyard detail module (stage 5): local 'halaman_*' materials, courtyard buildings (Zamzam + Maqam Shafi'i, Maqam
Hanafi, Maliki, Hanbali, Kubbatain, Maqam Ibrahim building, Bab Bani Shayba arch, minbar, wheeled stair), lamp
posts and gravel grains. Floors, schedule and scattering are in detail/courtyard.py.

Buildings are built in a local frame: origin at the footprint centre at z 0, x along axis w, y along axis d
(greybox.courtyard.Frame: s, t). Outer sizes, heights and massing = greybox.courtyard. Bag and the arches use
detail/arcades_parts.py. Building materials use OBJECT coordinates (buildings grow by Z scale: patterns do not swim);
floor materials use world coordinates.

Level of detail by closest distance (lib/camera, pixels per metre in 4K): kubbatain 29-34 m (100 px/m, 30.9-31.5 s),
inner arch 30 m (96), lamp posts ±28 m (105), Maqam ±38 m (80), minbar and stair 47 m (62), Zamzam and three maqams
180-210 m (20 px/m; seen close only in the 4K cutaway). Building-strip floor 15 m (187 px/m, 31 s).

Purely geometric ornament (lattices, stars, diamonds, mouldings); no writing.
"""
import math, random
import numpy as np
import bpy
from lib import era
from lib.mats import M, PALETTE
from greybox import courtyard as GH
from detail import materials as DM
from detail import arcades_parts as AP

TAU = 2 * math.pi
lin = DM.lin


# ================================================================================================= materials

def _attr(t, name, typ='GEOMETRY'):
    return t.node('ShaderNodeAttribute', attribute_type=typ, attribute_name=name).outputs['Fac']


def _pilih(t, r, cols):
    n = len(cols)
    return t.ramp(r, [(i / n, lin(c)) for i, c in enumerate(cols)], 'CONSTANT')


def _plester(col, spall=0.73, noda=1.0, batu=((0.50, 0.45, 0.37), (0.56, 0.50, 0.41), (0.46, 0.42, 0.36))):
    """Old lime plaster: mottled coats, rain runs, dirty foot, cracks, fallen patches showing stone."""
    def b(t):
        P0 = t.P(); P = t.jit(P0, 31.0)
        a = t.noise(P, 0.45, detail=4, rough=0.62).outputs[0]
        n = t.noise(P, 2.1, detail=5, rough=0.66).outputs[0]
        f = t.noise(P, 17.0, detail=3, rough=0.62).outputs[0]
        s = t.noise(t.v('MULTIPLY', P, (1.0, 1.0, 0.065)), 3.2, detail=4, rough=0.6).outputs[0]
        _, _, nz = t.sep(t.Nobj()); _, _, z = t.sep(P0)
        vert = t.m('SUBTRACT', 1.0, t.ss(t.m('ABSOLUTE', nz), 0.4, 0.8)); up = t.ss(nz, 0.6, 0.9)
        kaki = t.ss(t.add(z, t.mul(t.m('SUBTRACT', n, 0.5), 0.9)), 0.95, 0.05)
        c = t.cmul(lin(col), t.mad(a, 0.40, 0.80))
        c = t.mix(t.mul(t.ss(n, 0.45, 0.72), 0.5 * noda), c, t.cmul(c, lin((0.80, 0.755, 0.69))))
        c = t.mix(t.mul(t.mul(t.ss(s, 0.50, 0.70), vert), 0.62 * noda), c, t.cmul(c, lin((0.70, 0.65, 0.585))))
        c = t.mix(t.mul(kaki, 0.62 * noda), c, t.cmul(c, lin((0.74, 0.655, 0.555))))
        c = t.mix(t.mul(up, 0.40), c, lin((0.63, 0.565, 0.47)))
        c = t.cmul(c, t.mad(f, 0.16, 0.92))
        # fallen plaster: more likely at the wall foot
        sp = t.ss(t.add(n, t.mul(t.m('SUBTRACT', f, 0.5), 0.10), t.mul(kaki, 0.09)), spall, spall + 0.012)
        r1, r2, e = AP._cell(t, t.wall_uv(P), 0.46, 0.25)
        bc = t.cmul(_pilih(t, r1, batu), t.mad(f, 0.5, 0.72)); j = t.ss(e, 0.022, 0.006)
        bc = t.mix(t.mul(j, 0.8), bc, lin((0.60, 0.545, 0.45)))
        c = t.mix(sp, c, bc)
        ck = t.vor(t.v('ADD', P, t.v('SCALE', t.noise(P, 1.1, detail=2).outputs[1], scale=0.9)), 0.95, 'DISTANCE_TO_EDGE').outputs['Distance']
        crack = t.mul(t.mul(t.ss(ck, 0.010, 0.002), t.ss(a, 0.46, 0.60)), t.near(110.0, 50.0))
        c = t.mix(t.mul(crack, 0.55), c, t.cmul(c, 0.45))
        h = t.add(t.mul(n, 0.022), t.mul(f, 0.0045), t.mul(sp, -0.018), t.mul(t.mul(sp, j), -0.012), t.mul(crack, -0.006))
        t.out(c, 0.9, t.bump(h, 1.0), spec=0.3)
    return b


def _pahat(cols, nat, w=0.62, h=0.33, rough=0.86):
    """Coursed dressed stone (object coordinates): colour per block, speckles, grout, worn faces."""
    def b(t):
        P = t.jit(t.P(), 9.0); r1, r2, e = AP._cell(t, AP._uv(t, False), w, h)
        n = t.noise(P, 4.0, detail=5, rough=0.68).outputs[0]; a = t.noise(P, 0.6, detail=3, rough=0.6).outputs[0]
        c = t.cmul(_pilih(t, r1, cols), t.mad(r2, 0.18, 0.91)); c = t.cmul(c, t.mad(n, 0.55, 0.725))
        j = t.mul(t.ss(e, 0.016, 0.005), t.near(230.0, 110.0))
        c = t.mix(t.mul(j, 0.75), c, lin(nat))
        _, _, nz = t.sep(t.Nobj()); _, _, z = t.sep(t.P())
        s = t.noise(t.v('MULTIPLY', P, (1.0, 1.0, 0.07)), 2.8, detail=3, rough=0.6).outputs[0]
        vert = t.m('SUBTRACT', 1.0, t.ss(t.m('ABSOLUTE', nz), 0.4, 0.8))
        c = t.mix(t.mul(t.mul(t.ss(s, 0.48, 0.70), vert), 0.5), c, t.cmul(c, lin((0.70, 0.65, 0.59))))
        c = t.mix(t.mul(t.ss(t.add(z, a), 1.1, 0.45), 0.45), c, t.cmul(c, lin((0.76, 0.68, 0.58))))
        t.out(c, rough, t.bump(t.add(t.mul(j, -0.009), t.mul(n, 0.012), t.mul(r2, 0.004)), 1.0), spec=0.35)
    return b


def _marmer(cols, urat, kuat=0.4, noda=0.5, rough=0.42, skala=1.6):
    """Marble: wandering veins, colour per mesh part, dull low down and in hollows."""
    def b(t):
        P0 = t.P(); P = t.jit(P0, 23.0, island=True)
        nn = t.noise(P, skala, detail=5, rough=0.6, dist=1.4); a = nn.outputs[0]; g = t.sep(nn.outputs[1])[1]
        f = t.noise(P, 9.0, detail=4, rough=0.65).outputs[0]
        c = t.cmul(_pilih(t, t.isl(), cols), t.mad(g, 0.36, 0.82))
        ve = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', a, 0.5)), 0.030, 0.003)
        c = t.mix(t.mul(ve, kuat), c, lin(urat))
        _, _, z = t.sep(P0); s = t.noise(t.v('MULTIPLY', P, (1.0, 1.0, 0.09)), 4.0, detail=3, rough=0.6).outputs[0]
        c = t.mix(t.mul(t.ss(s, 0.50, 0.72), 0.55 * noda), c, t.cmul(c, lin((0.72, 0.665, 0.59))))
        c = t.mix(t.mul(t.ss(t.add(z, t.mul(f, 0.6)), 1.0, 0.25), 0.6 * noda), c, t.cmul(c, lin((0.74, 0.665, 0.57))))
        c = t.cmul(c, t.mad(f, 0.18, 0.91))
        t.out(c, t.mad(f, 0.22, rough - 0.10), t.bump(t.mul(f, 0.0035), 1.0), spec=0.4)
    return b


def _kubah(t):
    """Smooth dome lime: rain runs radiating from the apex, recoating mottles, dirty foot (point attribute 'kaki' [foot])."""
    P0 = t.P(); P = t.jit(P0, 41.0); x, y, z = t.sep(P0)
    a = t.noise(P, 0.75, detail=4, rough=0.62).outputs[0]; f = t.noise(P, 10.0, detail=3, rough=0.65).outputs[0]
    ang = t.m('ARCTAN2', y, x)
    s = t.noise(t.comb(t.mul(t.m('COSINE', ang), 3.4), t.mul(t.m('SINE', ang), 3.4), t.mul(z, 0.35)), 2.2, detail=4, rough=0.62).outputs[0]
    c = t.cmul(lin((0.775, 0.74, 0.665)), t.mad(a, 0.32, 0.84))
    c = t.mix(t.mul(t.ss(s, 0.46, 0.70), 0.48), c, t.cmul(c, lin((0.67, 0.62, 0.55))))
    c = t.mix(t.mul(t.ss(a, 0.60, 0.635), 0.45), c, lin((0.835, 0.82, 0.775)))
    kk = t.ss(t.add(_attr(t, 'kaki'), t.mul(t.m('SUBTRACT', s, 0.5), 0.9)), 0.25, 0.95)
    c = t.mix(t.mul(kk, 0.62), c, t.cmul(c, lin((0.64, 0.575, 0.485))))
    c = t.cmul(c, t.mad(f, 0.13, 0.935))
    t.out(c, 0.86, t.bump(t.add(t.mul(a, 0.05), t.mul(f, 0.009)), 1.0), spec=0.3)


def _logam(col, tua, rough, kotor=0.5, skala=7.0, metal=1.0):
    """Old metal: sheltered parts dull/patinated, exposed parts polished."""
    def b(t):
        P = t.jit(t.P(), 5.0)
        n = t.noise(P, skala, detail=4, rough=0.66).outputs[0]; s = t.noise(t.v('MULTIPLY', P, (1, 1, 0.12)), skala * 1.6, detail=3).outputs[0]
        k = t.mul(t.ss(t.add(t.mul(n, 0.6), t.mul(s, 0.4)), 0.42, 0.62), kotor)
        c = t.mix(k, lin(col), lin(tua)); c = t.cmul(c, t.mad(n, 0.24, 0.88))
        t.out(c, t.mad(k, 0.35, rough), t.bump(t.mul(n, 0.002), 1.0), metal=t.mad(k, -0.55 * metal, metal), spec=0.5)
    return b


def _timbal(t):
    """Pavilion roof lead sheet: upright seams following the slope, pale oxide running down."""
    P = t.P(); x, y, z = t.sep(P); _, _, nz = t.sep(t.Nobj()); nx, ny, _ = t.sep(t.Nobj())
    u = t.mixf(t.m('GREATER_THAN', t.m('ABSOLUTE', nx), t.m('ABSOLUTE', ny)), x, y)       # cross joints of the sloping face
    fr = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, 0.46)), 0.5)); seam = t.ss(fr, 0.44, 0.485)
    n = t.noise(t.v('MULTIPLY', t.jit(P, 7.0), (1.0, 1.0, 0.3)), 2.6, detail=4, rough=0.65).outputs[0]
    f = t.noise(P, 14.0, detail=2, rough=0.6).outputs[0]
    c = t.mix(t.ss(n, 0.36, 0.66), lin((0.36, 0.355, 0.345)), lin((0.545, 0.53, 0.50))); c = t.cmul(c, t.mad(f, 0.2, 0.9))
    c = t.cmul(c, t.mad(seam, -0.30, 1.0))
    t.out(c, 0.6, t.bump(t.add(t.mul(seam, 0.022), t.mul(n, 0.014), t.mul(f, 0.003)), 1.0), spec=0.45)


def _papan(col, tua, lebar=0.19):
    """Faded painted wooden boards (pavilion roofs, fascias): board lines, peeling paint."""
    def b(t):
        P = t.P(); x, y, z = t.sep(P); nx, ny, nz = t.sep(t.Nobj())
        u = t.mixf(t.m('GREATER_THAN', t.m('ABSOLUTE', nx), t.m('ABSOLUTE', ny)), x, y)
        q = t.m('DIVIDE', u, lebar); fr = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', q), 0.5)); gap = t.ss(fr, 0.45, 0.49)
        w = t.white(t.comb(t.m('FLOOR', q), t.m('GREATER_THAN', t.m('ABSOLUTE', nx), t.m('ABSOLUTE', ny)), t.rnd())).outputs[0]
        n = t.noise(t.jit(P, 3.0), 3.0, detail=5, rough=0.66).outputs[0]
        c = t.mix(t.mul(t.ss(n, 0.47, 0.62), 0.8), t.cmul(lin(col), t.mad(w, 0.35, 0.82)), t.cmul(lin(tua), t.mad(w, 0.3, 0.85)))
        c = t.cmul(c, t.mad(gap, -0.6, 1.0)); c = t.cmul(c, t.mad(n, 0.4, 0.8))
        t.out(c, 0.78, t.bump(t.add(t.mul(gap, -0.012), t.mul(n, 0.004)), 1.0), spec=0.35)
    return b


def _hias(dasar, motif, inti, s=0.30):
    """Geometric ornament field: dotted diamond lattice (raised through bump)."""
    def b(t):
        P = t.P(); u, v, _ = t.sep(t.wall_uv(P))
        a = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, s)), 0.5))
        d = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, s)), 0.5))
        q = t.add(a, d); garis = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', q, 0.5)), 0.07, 0.04); titik = t.ss(q, 0.18, 0.13)
        n = t.noise(t.jit(P, 9.0), 6.0, detail=4, rough=0.65).outputs[0]
        c = t.mix(garis, lin(dasar), lin(motif)); c = t.mix(titik, c, lin(inti)); c = t.cmul(c, t.mad(n, 0.5, 0.75))
        t.out(c, 0.8, t.bump(t.add(t.mul(garis, 0.012), t.mul(titik, 0.012), t.mul(n, 0.004)), 1.0), spec=0.35)
    return b


def _voussoir(cols):
    """Alternating arch stones (colour already per face)."""
    return _pahat(cols, (0.60, 0.55, 0.46), 9.0, 9.0)


# ---------------------------------------------------------------- floor (world coordinates)

def _butir_warna(t, r):
    """Makkah gravel grain colours: cream, light grey, a little dark diorite and reddish stone."""
    return t.ramp(r, [(0.0, lin((0.62, 0.565, 0.475))), (0.26, lin((0.56, 0.53, 0.475))), (0.48, lin((0.68, 0.63, 0.545))),
                      (0.66, lin((0.50, 0.465, 0.41))), (0.80, lin((0.72, 0.695, 0.635))), (0.88, lin((0.40, 0.385, 0.355))),
                      (0.94, lin((0.585, 0.465, 0.36)))], 'CONSTANT')


def _kerikil(tumbuh=False):
    """Dry gravel courtyard: fine sand and cream-grey gravel, large mottling, tread paths (attribute 'injak') more
    compact and lighter, loose gravel piled between them. Relief through multi-scale bump; 3D grains near the camera =
    'halaman_butir' (courtyard grains). tumbuh (grow): spreads by attribute 'tin' (s) and keyed Value node 'waktu' (time, 22-26.4 s)."""
    def b(t):
        P = t.Pw(); inj = _attr(t, 'injak')
        n1 = t.noise(P, 0.042, detail=3, rough=0.55, dims='2D').outputs[0]
        n2 = t.noise(P, 0.21, detail=4, rough=0.6, dims='2D', dist=0.6).outputs[0]
        n3 = t.noise(P, 1.25, detail=6, rough=0.68, dims='2D').outputs[0]
        nk = t.noise(P, 4.6, detail=4, rough=0.72, dims='2D').outputs[0]
        tr = t.ss(t.add(inj, t.mul(t.m('SUBTRACT', n3, 0.5), 0.55), t.mul(t.m('SUBTRACT', n2, 0.5), 0.45)), 0.30, 0.78)
        halus = t.mix(t.ss(n1, 0.36, 0.64), lin((0.64, 0.55, 0.425)), lin((0.61, 0.54, 0.435)))
        kasar = t.mix(t.ss(n1, 0.40, 0.66), lin((0.57, 0.505, 0.405)), lin((0.535, 0.465, 0.36)))
        batu = t.ss(t.add(t.mul(n2, 0.62), t.mul(n3, 0.38)), 0.37, 0.60)                    # 1 = dense gravel, 0 = sand
        batu = t.mul(batu, t.mad(tr, -0.80, 1.0))
        c = t.mix(batu, halus, kasar)
        c = t.mix(t.mul(tr, 0.62), c, t.cmul(lin((0.64, 0.555, 0.435)), t.mad(n2, 0.24, 0.88)))
        tp = t.ss(t.add(_attr(t, 'tepi'), t.mul(t.m('SUBTRACT', n3, 0.5), 0.9), t.mul(t.m('SUBTRACT', n2, 0.5), 0.6)), 0.25, 0.80)      # blends into the mataf sand
        c = t.mix(tp, c, t.cmul(lin((0.54, 0.452, 0.352)), t.mad(n3, 0.3, 0.85)))
        c = t.cmul(c, t.mad(n3, 0.62, 0.69)); c = t.cmul(c, t.mad(n2, 0.34, 0.83))
        c = t.cmul(c, t.mad(t.mul(t.m('SUBTRACT', nk, 0.5), t.mad(batu, 0.75, 0.25)), 1.05, 1.0))
        # grains: two sizes, fading when smaller than a pixel
        hs = []
        for sk, rad, den, d0, d1 in ((21.0, 0.40, 0.80, 120.0, 45.0), (7.0, 0.30, 0.16, 260.0, 130.0)):
            v = t.vor(P, sk, 'F1', dims='2D'); r1, r2, r3 = t.sep(v.outputs['Color'])
            jr = t.mad(r2, rad * 0.7, rad * 0.5); q = t.m('DIVIDE', v.outputs['Distance'], jr)
            kub = t.m('SQRT', t.m('MAXIMUM', t.m('SUBTRACT', 1.0, t.mul(q, q)), 0.0))
            ada = t.m('LESS_THAN', r1, t.mul(t.mad(batu, 0.85, 0.15), den)); k = t.mul(t.mul(kub, ada), t.near(d0, d1))
            c = t.mix(t.mul(t.ss(k, 0.04, 0.35), 0.80), c, t.cmul(_butir_warna(t, r3), t.mad(nk, 0.4, 0.78)))
            hs.append(t.mul(t.mul(k, jr), 0.62 / sk))
        gel = t.noise(P, 0.55, detail=3, rough=0.55, dims='2D').outputs[0]                 # mounds and tread marks
        h = t.add(t.mul(gel, 0.075), t.mul(n3, t.mad(tr, -0.022, 0.036)), t.mul(t.mul(nk, t.mad(batu, 0.8, 0.2)), 0.010), *hs)
        B = t.out(c, t.mad(tr, -0.04, 0.95), t.bump(h, 1.0), spec=0.25)
        if tumbuh:
            w = t.node('ShaderNodeValue'); w.name = 'waktu'
            tt = t.add(_attr(t, 'tin'), t.mul(t.m('SUBTRACT', n3, 0.5), 0.9), t.mul(t.m('SUBTRACT', n2, 0.5), 0.5))
            t.put(B.inputs['Alpha'], t.ss(t.m('SUBTRACT', w.outputs[0], tt), 0.0, 0.16))
    return b


def _butir(t):
    """3D gravel grain: colour per mesh island and per instance, dust on the top side."""
    r = t.m('FRACT', t.add(t.isl(), t.mul(t.rnd(), 7.7))); r2 = t.m('FRACT', t.mul(r, 57.3))
    n = t.noise(t.P(), 60.0, detail=3, rough=0.6).outputs[0]
    c = t.cmul(_butir_warna(t, r), t.mad(r2, 0.28, 0.84)); c = t.cmul(c, t.mad(n, 0.4, 0.8))
    _, _, nz = t.sep(t.Nw())
    c = t.mix(t.mad(t.ss(nz, 0.2, 0.95), 0.22, 0.16), c, lin((0.63, 0.565, 0.46)))
    t.out(c, 0.92, t.bump(t.mul(n, 0.0025), 1.0), spec=0.3)


def _ubin(cols, pasir, tutup, aus, rough, urat=0.0, kontras=0.5, bump=0.010, hangus=0.0):
    """Floor stone slab (mesh per slab, attribute 'var' 0-1): colour per slab, speckles, veins, worn middle,
    dust and sand partly covering it (tutup [cover] = 0..1), stains."""
    def b(t):
        P = t.Pw(); v = _attr(t, 'var'); v2 = t.m('FRACT', t.mul(v, 17.31)); v3 = t.m('FRACT', t.mul(v, 91.7))
        Pj = t.v('ADD', P, t.comb(t.mul(v, 83.0), t.mul(v2, 57.0), 0.0))
        n = t.noise(Pj, 2.4, detail=6, rough=0.68, dims='2D', dist=0.5).outputs[0]
        f = t.noise(Pj, 23.0, detail=4, rough=0.7, dims='2D').outputs[0]
        a = t.noise(P, 0.16, detail=4, rough=0.6, dims='2D').outputs[0]
        m = t.noise(P, 0.75, detail=5, rough=0.66, dims='2D', dist=0.7).outputs[0]
        c = t.cmul(_pilih(t, v, cols), t.mad(v2, 0.24, 0.88)); c = t.cmul(c, t.mad(n, kontras, 1.0 - 0.5 * kontras))
        c = t.cmul(c, t.mad(f, 0.30, 0.85))
        if urat:
            u = t.noise(Pj, 1.1, detail=5, rough=0.62, dims='2D', dist=1.5).outputs[0]
            ve = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', u, 0.5)), 0.028, 0.003)
            c = t.mix(t.mul(ve, urat), c, lin((0.50, 0.495, 0.485)))
        c = t.mix(t.mul(t.ss(a, 0.36, 0.64), aus), c, t.cmul(c, lin((0.80, 0.745, 0.665))))          # dulled by dust, by area
        debu = t.ss(t.add(t.mul(m, 0.75), t.mul(f, 0.25), t.mul(v3, 0.05), t.mul(_attr(t, 'pasir'), 0.34)), 0.60 - 0.16 * tutup, 0.72 - 0.10 * tutup)
        c = t.mix(t.mul(debu, 0.16 + 0.76 * tutup), c, t.cmul(lin(pasir), t.mad(f, 0.45, 0.78)))
        pit = t.mul(t.ss(f, 0.40, 0.30), t.near(70.0, 30.0))                                          # small holes
        c = t.cmul(c, t.mad(pit, -0.30, 1.0))
        h = t.add(t.mul(n, bump), t.mul(f, bump * 0.35), t.mul(debu, bump * 0.4), t.mul(pit, -bump * 0.3))
        t.out(c, t.mixf(debu, t.mad(n, 0.20, rough - 0.10), 0.95), t.bump(h, 1.0), spec=0.35)
    return b


def _nat(t):
    """Slab joint fill: compacted sand and dust, fine gravel."""
    P = t.Pw(); n = t.noise(P, 1.7, detail=5, rough=0.68, dims='2D').outputs[0]; f = t.noise(P, 40.0, detail=2, rough=0.6, dims='2D').outputs[0]
    c = t.cmul(t.mix(t.ss(n, 0.38, 0.62), lin((0.47, 0.41, 0.325)), lin((0.565, 0.505, 0.405))), t.mad(f, 0.5, 0.75))
    t.out(c, 0.96, t.bump(t.add(t.mul(n, 0.012), t.mul(f, 0.004)), 1.0), spec=0.2)


LEBAR_CINCIN = 1.2            # width of one modern marble slab ring (m); also the width of the 55 s sweep bay


def _modern(t):
    """Modern mataf floor: white marble slabs in rings concentric with the Ka'bah (0, 0) with staggered joints, a thin light
    grey band every six rings, subtle colour difference per slab, thin veins, dull on the tawaf track. Albedo ±0.5 and
    roughness 0.5 so that the low western sun (55-65 s) does not blow it out."""
    P = t.Pw(); x, y, _ = t.sep(P)
    r = t.m('SQRT', t.add(t.mul(x, x), t.mul(y, y))); q = t.m('DIVIDE', r, LEBAR_CINCIN); i = t.m('FLOOR', q)
    ni_ = t.m('MAXIMUM', t.m('ROUND', t.mul(t.m('ADD', i, 0.5), TAU * LEBAR_CINCIN / 1.15)), 6.0)
    u = t.add(t.mul(t.m('DIVIDE', t.m('ARCTAN2', y, x), TAU), ni_), t.mul(t.m('MODULO', i, 2.0), 0.5), 4000.0); j = t.m('FLOOR', u)
    wn = t.white(t.comb(i, j, 2.0)).outputs['Color']; r1, r2, r3 = t.sep(wn)
    fr = t.m('SUBTRACT', q, i); fu = t.m('SUBTRACT', u, j)
    er = t.mul(t.m('MINIMUM', fr, t.m('SUBTRACT', 1.0, fr)), LEBAR_CINCIN)
    eu = t.m('DIVIDE', t.mul(t.mul(t.m('MINIMUM', fu, t.m('SUBTRACT', 1.0, fu)), TAU), r), ni_)
    Pj = t.v('ADD', P, t.comb(t.mul(r1, 71.0), t.mul(r2, 53.0), 0.0))
    n = t.noise(Pj, 0.9, detail=5, rough=0.6, dims='2D', dist=1.2).outputs[0]
    a = t.noise(P, 0.055, detail=4, rough=0.6, dims='2D').outputs[0]; m = t.noise(P, 0.4, detail=4, rough=0.62, dims='2D').outputs[0]
    c = t.mix(r3, lin((0.76, 0.75, 0.72)), lin((0.79, 0.775, 0.735)))
    c = t.cmul(c, t.mad(r1, 0.13, 0.925)); c = t.cmul(c, t.mad(t.m('LESS_THAN', r2, 0.10), -0.07, 1.0))
    c = t.cmul(c, t.mad(n, 0.16, 0.92))
    ve = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', n, 0.5)), 0.022, 0.003); c = t.mix(t.mul(ve, 0.35), c, lin((0.60, 0.605, 0.61)))
    k6 = t.m('LESS_THAN', t.m('ABSOLUTE', t.m('SUBTRACT', t.m('MODULO', i, 6.0), 5.0)), 0.5)          # band every 6 rings
    pita = t.mul(k6, t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', fr, 0.5)), 0.13, 0.11)); c = t.mix(t.mul(pita, 0.80), c, t.cmul(lin((0.57, 0.565, 0.55)), t.mad(n, 0.3, 0.85)))
    jo = t.m('MAXIMUM', t.ss(er, 0.026, 0.010), t.mul(t.ss(eu, 0.020, 0.008), 0.75))
    c = t.mix(t.mul(jo, 0.62), c, lin((0.47, 0.465, 0.45)))
    tw = t.mul(t.ss(r, 34.0, 12.0), t.mad(m, 0.7, 0.25))                                               # tawaf track slightly dull
    c = t.mix(t.mul(tw, 0.40), c, t.cmul(c, lin((0.90, 0.875, 0.835))))
    c = t.cmul(c, t.mad(a, 0.22, 0.89)); c = t.cmul(c, t.mad(m, 0.12, 0.94))
    t.out(c, t.add(t.mad(m, 0.05, 0.50), t.mul(r1, 0.05)), t.bump(t.add(t.mul(jo, -0.004), t.mul(r2, 0.0015)), 1.0), spec=0.25)


ABU = ((0.60, 0.565, 0.50), (0.555, 0.525, 0.47), (0.645, 0.605, 0.535), (0.52, 0.485, 0.43))
LOCAL = {
    'halaman_plester': _plester((0.745, 0.685, 0.58)),
    'halaman_plester_bersih': _plester((0.765, 0.72, 0.63), spall=0.80, noda=0.75),
    'halaman_batu': _pahat(((0.62, 0.55, 0.44), (0.58, 0.51, 0.405), (0.655, 0.59, 0.48), (0.55, 0.475, 0.37)), (0.66, 0.60, 0.50)),
    'halaman_batu_abu': _pahat(((0.62, 0.59, 0.53), (0.57, 0.545, 0.49), (0.665, 0.635, 0.57), (0.53, 0.50, 0.45)), (0.70, 0.66, 0.58)),
    'halaman_lis': _pahat(((0.695, 0.635, 0.53), (0.66, 0.60, 0.495), (0.72, 0.665, 0.565)), (0.55, 0.50, 0.41), 1.1, 0.7),
    'halaman_vous_t': _voussoir(((0.73, 0.685, 0.595), (0.69, 0.64, 0.55), (0.755, 0.715, 0.635))),
    'halaman_vous_m': _voussoir(((0.56, 0.415, 0.335), (0.525, 0.39, 0.32), (0.59, 0.44, 0.35))),
    'halaman_vous_g': _voussoir(((0.49, 0.46, 0.41), (0.455, 0.425, 0.38), (0.52, 0.49, 0.44))),
    'halaman_marmer': _marmer(((0.765, 0.755, 0.72), (0.735, 0.725, 0.69), (0.785, 0.775, 0.745)), (0.53, 0.525, 0.515), 0.42, 0.55),
    'halaman_marmer_tiang': _marmer(((0.70, 0.685, 0.65), (0.64, 0.63, 0.60), (0.735, 0.715, 0.67)), (0.45, 0.44, 0.425), 0.5, 0.6),
    'halaman_kubah': _kubah,
    'halaman_perunggu': _logam((0.70, 0.50, 0.24), (0.25, 0.225, 0.155), 0.36, 0.70),
    'halaman_sepuh': _logam((0.80, 0.585, 0.29), (0.42, 0.30, 0.15), 0.38, 0.62, 5.0),
    'halaman_besi': _logam((0.20, 0.185, 0.175), (0.17, 0.125, 0.095), 0.62, 0.7, 9.0, 0.6),
    'halaman_kaca': None,
    'halaman_timbal': _timbal,
    'halaman_papan': _papan((0.385, 0.27, 0.185), (0.45, 0.405, 0.345)),
    'halaman_papan_hijau': _papan((0.36, 0.42, 0.33), (0.45, 0.395, 0.32)),
    'halaman_hias': _hias((0.60, 0.545, 0.45), (0.73, 0.685, 0.59), (0.52, 0.34, 0.26)),
    'halaman_hias_marmer': _hias((0.66, 0.65, 0.615), (0.78, 0.77, 0.735), (0.60, 0.585, 0.55), 0.24),
    'halaman_hias_kayu': _hias((0.33, 0.23, 0.15), (0.46, 0.335, 0.21), (0.56, 0.42, 0.24), 0.22),
    'halaman_gelap': AP._mb_polos((0.10, 0.085, 0.07), 1.0, spec=0.1),
    'halaman_kerikil': _kerikil(False),
    'halaman_kerikil_tumbuh': _kerikil(True),
    'halaman_butir': _butir,
    'halaman_mataf': _ubin(((0.645, 0.615, 0.56), (0.595, 0.575, 0.53), (0.675, 0.645, 0.585), (0.625, 0.585, 0.515), (0.565, 0.545, 0.505)),
                           (0.60, 0.53, 0.42), 0.02, 0.35, 0.50, urat=0.35, kontras=0.26, bump=0.005),
    'halaman_lantai2': _ubin(((0.64, 0.575, 0.475), (0.585, 0.53, 0.44), (0.67, 0.61, 0.51), (0.56, 0.495, 0.40)),
                             (0.605, 0.54, 0.435), 0.42, 0.6, 0.72, kontras=0.55, bump=0.010),
    'halaman_pita': _ubin(((0.60, 0.525, 0.415), (0.55, 0.485, 0.39), (0.635, 0.565, 0.455), (0.52, 0.455, 0.365), (0.585, 0.495, 0.375)),
                          (0.61, 0.54, 0.43), 0.80, 0.6, 0.84, kontras=0.62, bump=0.016),
    'halaman_jalur': _ubin(((0.68, 0.615, 0.51), (0.64, 0.58, 0.48), (0.705, 0.645, 0.54), (0.61, 0.545, 0.445)),
                           (0.63, 0.56, 0.45), 0.30, 0.45, 0.72, kontras=0.42, bump=0.011),
    'halaman_nat': _nat,
    'halaman_modern': _modern,
}


def _kaca(t):
    """Oil lamp glass: thin, slightly greenish, partly transparent."""
    n = t.noise(t.P(), 14.0, detail=2).outputs[0]
    B = t.out(t.cmul(lin((0.84, 0.84, 0.74)), t.mad(n, 0.2, 0.9)), 0.12, None, spec=0.6, ior=1.45)
    B.inputs['Transmission Weight'].default_value = 0.55
    B.inputs['Alpha'].default_value = 0.72


LOCAL['halaman_kaca'] = _kaca
FLAT = {'halaman_kerikil': (0.60, 0.55, 0.46), 'halaman_modern': (0.75, 0.745, 0.725), 'halaman_mataf': (0.70, 0.69, 0.65)}


def mat(name):
    """Material by name: 'halaman_*' local, 'arcades_*' from the portico module, otherwise palette/detail.materials."""
    if name not in LOCAL:
        return AP.mat(name)
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        if hasattr(m, 'use_nodes') and not m.use_nodes:
            m.use_nodes = True
        LOCAL[name](DM._T(m)); m.diffuse_color = (*lin(FLAT.get(name, (0.62, 0.56, 0.46))), 1.0)
    return m


# ================================================================================================= mesh collector

class Bag(AP.Bag):
    """Portico Bag with 'halaman_*' materials and point attribute 'kaki' (foot: dirt at the dome foot)."""

    def __init__(self):
        super().__init__(); self.kaki = {}

    def merge(self, o, x, y, z, rz):
        b = len(self.v); super().merge(o, x, y, z, rz)
        for i, k in getattr(o, 'kaki', {}).items():
            self.kaki[b + i] = k

    def mesh(self, name, off=(0.0, 0.0, 0.0)):
        me = bpy.data.meshes.new(name)
        me.from_pydata((np.asarray(self.v, float) - np.asarray(off, float)).tolist(), [], self.f)
        names = list(dict.fromkeys(self.m)); idx = {n: i for i, n in enumerate(names)}
        for n in names:
            me.materials.append(mat(n))
        me.polygons.foreach_set('material_index', [idx[n] for n in self.m]); me.polygons.foreach_set('use_smooth', self.s)
        if self.kaki:
            me.attributes.new('kaki', 'FLOAT', 'POINT').data.foreach_set('value', [self.kaki.get(i, 0.0) for i in range(len(self.v))])
        me.update(); return me

    # building helpers
    def beam(self, p, q, w, h, m):
        """Straight 3D beam from p to q; w = horizontal width, h = section height."""
        p, q = np.array(p, float), np.array(q, float); d = q - p; d /= np.linalg.norm(d)
        s = np.cross(d, (0, 0, 1.0)); s = np.array((1.0, 0, 0)) if np.linalg.norm(s) < 1e-6 else s / np.linalg.norm(s); u = np.cross(s, d)
        V = [tuple(c + s * a * w / 2 + u * b * h / 2) for c in (p, q) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        self.add(V, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)][::1], m)

    def dome(self, r, z0, tip, m='halaman_kubah', seg=56, n=20, cx=0.0, cy=0.0, rusuk=0, amp=0.0, wob=0.010, seed=1):
        """Smooth dome: hemispherical body tapering gently to apex z0 + r (1 + tip), with a lip at the foot."""
        rnd = random.Random(seed); ph = [(rnd.uniform(0, TAU), rnd.randint(2, 5), rnd.uniform(0.5, 1.5)) for _ in range(4)]
        prof = [(r + 0.07, z0 - 0.02), (r + 0.085, z0 + 0.03), (r + 0.06, z0 + 0.075), (r + 0.004, z0 + 0.09)]
        for k in range(1, n + 1):
            a = 0.5 * math.pi * k / n; s = math.sin(a)
            prof.append((max(r * max(math.cos(a), 0.0) ** 0.96, 0.035), z0 + 0.09 * (1 - s) + r * (s + tip * s ** 5)))
        def w(a, z, rr):
            e = sum(math.sin(q * a + p + f * z) for p, q, f in ph) / 4.0
            return rr + wob * e * min(1.0, rr / 0.4) + (amp * abs(math.cos(rusuk * a / 2)) ** 8 * min(1.0, rr / 0.5) if rusuk and z > z0 + 0.1 else 0.0)
        b = len(self.v); self.lathe(prof, seg, m, cx, cy, wob=w)
        for i in range(b, len(self.v)):
            self.kaki[i] = max(0.0, 1.0 - (self.v[i][2] - z0) / (0.30 * r))

    def alem(self, x, y, z0, z1, s=1.0, m='halaman_sepuh', sabit=True):
        """Gilded finial: stacked balls and (if tall) a crescent; tip exactly at z1."""
        H = z1 - z0; k = H * (0.62 if sabit else 0.96); R = 0.19 * H
        self.lathe([(0.10 * s, z0 - 0.06), (0.11 * s, z0), (0.04 * s, z0 + 0.10 * k), (0.035 * s, z0 + 0.18 * k), (0.115 * s, z0 + 0.32 * k), (0.12 * s, z0 + 0.40 * k),
                    (0.08 * s, z0 + 0.52 * k), (0.03 * s, z0 + 0.58 * k), (0.028 * s, z0 + 0.64 * k), (0.075 * s, z0 + 0.73 * k), (0.06 * s, z0 + 0.82 * k),
                    (0.02 * s, z0 + 0.90 * k), (0.012 * s, z0 + k)], 12, m, x, y)
        if sabit:
            zc, n = z1 - R, 12
            out = [(R * math.cos(a), R * math.sin(a)) for a in [math.radians(-235 + 290 * i / n) for i in range(n + 1)]]
            inn = [(0.78 * R * math.cos(a), 0.20 * R + 0.78 * R * math.sin(a)) for a in [math.radians(-222 + 264 * i / n) for i in range(n + 1)]]
            V = [(x + a, y + o, zc + z) for o in (-0.018, 0.018) for a, z in out + inn]; q = n + 1
            F = [(i, i + 1, q + i + 1, q + i) for i in range(n)] + [(2 * q + i + 1, 2 * q + i, 3 * q + i, 3 * q + i + 1) for i in range(n)]
            F += [(i + 1, i, 2 * q + i, 2 * q + i + 1) for i in range(n)] + [(q + i, q + i + 1, 3 * q + i + 1, 3 * q + i) for i in range(n)]
            self.add(V, F, m)

    def sisi(self, A, k, hw, hd):
        """Attach panel A (x along the wall, y = 0 wall face, +y outward) on side k: 0 +y, 1 +x, 2 -y, 3 -x."""
        self.merge(A, *((0.0, hd), (hw, 0.0), (0.0, -hd), (-hw, 0.0))[k], 0.0, (0.0, -0.5 * math.pi, math.pi, 0.5 * math.pi)[k])

    def keliling(self, a, b, prof, m):
        """Moulding around a rectangle: prof = [(projection, z)] beyond half size a x b."""
        self.stack([(-a - o, a + o, -b - o, b + o, z) for o, z in prof], m)

    def tiang(self, x, y, z0, z1, r, seg=12, m='halaman_marmer_tiang', kap='halaman_marmer', alas=None, segi=False):
        """Slender column: pedestal, moulded base, tapering shaft, flaring capital, abacus."""
        H = z1 - z0; u = min(0.30, 0.09 * H); a = alas or r * 1.75
        self.box(x - a, x + a, y - a, y + a, z0, z0 + u, kap, bev=0.02)
        self.lathe([(r * 1.55, z0 + u), (r * 1.6, z0 + u + 0.35 * r), (r * 1.25, z0 + u + 0.6 * r), (r * 1.3, z0 + u + 0.85 * r), (r * 1.03, z0 + u + 1.1 * r)], seg, kap, x, y, cap=False)
        zk = z1 - 3.2 * r
        self.lathe([(r * 1.03, z0 + u + 1.1 * r), (r, z0 + 0.4 * H), (r * 0.88, zk)], seg, m, x, y, cap=False, smooth=not segi)
        self.lathe([(r * 1.05, zk), (r * 1.10, zk + 0.2 * r), (r * 0.95, zk + 0.45 * r), (r * 1.10, zk + 1.0 * r), (r * 1.55, zk + 2.3 * r), (r * 1.6, zk + 2.45 * r)], seg, kap, x, y)
        self.box(x - 1.65 * r, x + 1.65 * r, y - 1.65 * r, y + 1.65 * r, z1 - 0.8 * r, z1, kap)


def lengkung(B, lo, hi, z0, zs, zt, x0, x1, rise, yb, yf, m, vous=('halaman_vous_t', 'halaman_vous_g'), w=0.26, blok=0.30, hood=0.0, vp=0.015, back=None):
    """Wall lo..hi from z0 to zt with one through arched opening x0..x1 (arch springing zs)."""
    if z0 < zs:
        B.box(lo, x0, yb, yf, z0, zs, m); B.box(x1, hi, yb, yf, z0, zs, m)
    B.add([(lo, yb, zs), (lo, yf, zs), (lo, yf, zt), (lo, yb, zt), (hi, yb, zs), (hi, yf, zs), (hi, yf, zt), (hi, yb, zt)], [(1, 0, 3, 2), (4, 5, 6, 7)], m)      # close both ends
    return AP.arch(B, x0, x1, zs, rise, lo, hi, zt, yb, yf, m, back=back or m, w=w, blok=blok, vous=vous, vp=vp, hood=hood, hw=0.05, hood_mat='halaman_lis')


def teralis(B, x0, x1, z0, z1, y, nx, nz, m='halaman_besi', r=0.014, silang=False):
    """Iron/wood grille in the y plane: upright and horizontal bars, or crossed."""
    if silang:
        s = (x1 - x0) / nx; k = max(1, round((z1 - z0) / s)); dz = (z1 - z0) / k
        for i in range(nx):
            for j in range(k):
                a, b, c, d = x0 + i * s, x0 + (i + 1) * s, z0 + j * dz, z0 + (j + 1) * dz
                B.beam((a, y, c), (b, y, d), 2 * r, 2 * r, m); B.beam((a, y, d), (b, y, c), 2 * r, 2 * r, m)
        return
    for i in range(1, nx):
        x = x0 + (x1 - x0) * i / nx; B.box(x - r, x + r, y - r, y + r, z0, z1, m)
    for j in range(1, nz):
        z = z0 + (z1 - z0) * j / nz; B.box(x0, x1, y - r * 1.2, y + r * 1.2, z - r, z + r, m)


def jendela_kisi(w, zs, z0, rise, dalam=0.42, bingkai='halaman_marmer', nx=5, nz=6):
    """Arched window: projecting frame, dark inner recess, iron bars (panel for Bag.sisi)."""
    A = Bag(); h = w / 2; c = AP.full(0.0, h, zs, rise, 0.0, 8); o = AP.full(0.0, h, zs, rise, 0.13, 8)
    pin = [(h, z0)] + c + [(-h, z0)]; pout = [(h + 0.13, z0)] + o + [(-h - 0.13, z0)]; n = len(pin)
    V = [(x, 0.05, z) for x, z in pin] + [(x, 0.05, z) for x, z in pout] + [(x, -dalam, z) for x, z in pin] + [(x, 0.0, z) for x, z in pout]
    F = [(q + 1, q, n + q, n + q + 1) for q in range(n - 1)] + [(q, q + 1, 2 * n + q + 1, 2 * n + q) for q in range(n - 1)] + [(n + q + 1, n + q, 3 * n + q, 3 * n + q + 1) for q in range(n - 1)]
    A.add(V, F, bingkai); A.add([(x, -dalam + 0.01, z) for x, z in pin], [tuple(range(n))], 'halaman_gelap')
    A.stack([(-h - 0.2, h + 0.2, -0.05, 0.06, z0 - 0.11), (-h - 0.2, h + 0.2, -0.05, 0.12, z0 - 0.07), (-h - 0.2, h + 0.2, -0.05, 0.12, z0)], bingkai)
    zt = zs + rise * 0.98
    for i in range(1, nx):
        x = -h + w * i / nx; zz = zs + rise * math.sqrt(max(0.0, 1 - (x / h) ** 2)) * (0.93 if rise > h else 1.0); A.box(x - 0.014, x + 0.014, -0.10, -0.07, z0, zz, 'halaman_besi')
    for j in range(1, nz):
        z = z0 + (zt - z0) * j / nz; hh = h if z < zs else h * math.sqrt(max(0.0, 1 - ((z - zs) / rise) ** 2)); A.box(-hh, hh, -0.105, -0.065, z - 0.013, z + 0.013, 'halaman_besi')
    return A


def lubangi(B, k, hw, hd, tebal, lebar, z0, z1, m, buka):
    """Wall on side k (length lebar [width], z0..z1) with openings [(x0, x1, zb, zs, rise, zt)] that go THROUGH to depth tebal
    [thickness]; the stretches between openings are solid. Openings use voussoir arches."""
    A = Bag(); x = -lebar / 2
    cuts = sorted(buka); batas = [-lebar / 2] + [(a[1] + b[0]) / 2 for a, b in zip(cuts, cuts[1:])] + [lebar / 2]
    for (x0, x1, zb, zs, rise), lo, hi in zip(cuts, batas, batas[1:]):
        if zb > z0:
            A.box(lo, hi, -tebal, 0.0, z0, zb, m)
        lengkung(A, lo, hi, zb, zs, z1, x0, x1, rise, -tebal, 0.0, m, hood=0.03)
    B.sisi(A, k, hw, hd)


# ================================================================================================= buildings

def kubbah(w, d, var=0):
    """Kubbatain: massive plastered storehouse (Burckhardt: 'heavy'), one wooden door, barred windows, blind recesses,
    stone corner pilasters, mouldings, short parapet with corner pegs, octagonal drum, faintly ribbed smooth dome."""
    B = Bag(); hw, hd = w / 2, d / 2; t = 0.55; e = 0.10; bw, bd = hw - e, hd - e
    B.keliling(hw, hd, [(0.02, 0.0), (0.02, 0.36), (-0.04, 0.44)], 'halaman_batu')
    pl = 'halaman_plester'
    pintu = var % 4
    for k in range(4):
        a, L = (bd, 2 * bw) if k % 2 == 0 else (bw, 2 * bd)
        if k == pintu:
            lubangi(B, k, bw, bd, t, L, 0.40, 4.3, pl, [(-0.68, 0.68, 0.40, 2.05, 0.92)])
            A = Bag(); y = -0.30                                          # wooden door leaves, bars, rings, fanlight grille
            for i in range(6):
                x = -0.68 + 1.36 * i / 6; A.box(x + 0.006, x + 1.36 / 6 - 0.006, y - 0.05, y + 0.012 * (i % 2), 0.40, 2.08, 'teak')
            for z in (0.62, 1.25, 1.88):
                A.box(-0.66, 0.66, y, y + 0.055, z - 0.06, z + 0.06, 'teak')
                for x in (-0.5, -0.28, 0.28, 0.5):
                    A.box(x - 0.02, x + 0.02, y + 0.05, y + 0.075, z - 0.02, z + 0.02, 'halaman_besi')
            A.box(-0.70, 0.70, y - 0.06, y + 0.10, 2.05, 2.17, 'teak')
            teralis(A, -0.62, 0.62, 2.17, 2.85, y, 7, 3, 'teak', 0.016)
            A.add([(-0.7, y - 0.2, 2.1), (0.7, y - 0.2, 2.1), (0.7, y - 0.2, 3.1), (-0.7, y - 0.2, 3.1)], [(1, 0, 3, 2)], 'halaman_gelap')
            A.box(-1.05, 1.05, -t, 0.42, 0.0, 0.20, 'halaman_batu', bev=0.02); A.box(-0.85, 0.85, -t, 0.12, 0.2, 0.40, 'halaman_batu', bev=0.02)
            B.sisi(A, k, bw, bd)
        else:                                                              # wall with a wide blind recess and windows
            A = Bag(); A.box(-L / 2, L / 2, -t, -0.16, 0.40, 4.3, pl)
            x1 = 1.25; zs, rise = 2.25, 1.35
            lengkung(A, -L / 2, L / 2, 0.40, zs, 4.3, -x1, x1, rise, -0.17, 0.0, pl, vous=(pl, pl), w=0.12, vp=0.0)
            A.stack([(-x1, x1, -0.17, -0.02, 0.40), (-x1, x1, -0.17, -0.02, 0.86), (-x1, x1, -0.17, -0.10, 0.92)], pl)
            J = jendela_kisi(0.86, 2.05, 1.22, 0.52, 0.10, 'halaman_lis', 5, 5); A.merge(J, 0.0, -0.155, 0.0, 0.0)
            B.sisi(A, k, bw, bd)
        A = Bag()                                                          # corner pilasters in alternating stone
        for sg in (-1, 1):
            xs = sorted((sg * (L / 2 + e), sg * (L / 2 - 0.42)))
            z, i = 0.40, 0
            while z < 3.72:
                q = 0.10 if i % 2 else 0.0; a0, a1 = (xs[0] + q, xs[1]) if sg > 0 else (xs[0], xs[1] - q)
                z1 = min(z + 0.335, 3.74); A.box(a0, a1, -0.06, e - 0.012, z + 0.006, z1, 'halaman_batu', bev=0.012); z = z1; i += 1
        B.sisi(A, k, bw, bd)
    B.keliling(hw, hd, [(-0.02, 3.72), (0.05, 3.78), (0.05, 3.90), (-0.05, 3.94)], 'halaman_lis')
    B.keliling(hw - 0.06, hd - 0.06, [(0.0, 3.92), (0.0, 4.26)], 'halaman_hias')
    B.keliling(hw, hd, [(-0.06, 4.24), (0.02, 4.30), (0.02, 4.36), (0.15, 4.46), (0.15, 4.58), (0.02, 4.62)], 'halaman_lis')
    B.keliling(bw, bd, [(-0.02, 4.58), (-0.05, 4.63)], pl)
    for s0, s1, u0, u1 in ((-hw + 0.02, hw - 0.02, -hd + 0.02, -hd + 0.26), (-hw + 0.02, hw - 0.02, hd - 0.26, hd - 0.02), (-hw + 0.02, -hw + 0.26, -hd, hd), (hw - 0.26, hw - 0.02, -hd, hd)):
        B.stack([(s0, s1, max(u0, -hd + .02), min(u1, hd - .02), 4.55), (s0, s1, max(u0, -hd + .02), min(u1, hd - .02), 4.80), (s0 + 0.05, s1 - 0.05, max(u0, -hd + .02) + 0.05, min(u1, hd - .02) - 0.05, 4.86)], pl)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (hw - 0.16), sy * (hd - 0.16)
            B.stack([(x - 0.19, x + 0.19, y - 0.19, y + 0.19, 4.6), (x - 0.19, x + 0.19, y - 0.19, y + 0.19, 4.98), (x - 0.23, x + 0.23, y - 0.23, y + 0.23, 5.02), (x - 0.23, x + 0.23, y - 0.23, y + 0.23, 5.08), (x - 0.03, x + 0.03, y - 0.03, y + 0.03, 5.36)], pl)
    r = min(hw, hd) - 0.5
    B.lathe([(r / math.cos(math.pi / 8) + 0.02, 4.58), (r / math.cos(math.pi / 8) + 0.02, 4.90), (r / math.cos(math.pi / 8) + 0.08, 4.94), (r / math.cos(math.pi / 8) + 0.08, 5.0)], 8, pl, smooth=False, phase=math.pi / 8)
    B.dome(r, 5.0, 0.2, seg=72, n=26, rusuk=16, amp=0.016, wob=0.014, seed=7 + var)
    z = 5.0 + 1.2 * r; B.alem(0, 0, z - 0.03, z + 0.5, 0.9)
    return B


def zamzam(w, d):
    """Zamzam building: massive 8 x 8 m dressed-stone body, three bays per side with barred windows (where water is
    drawn) and a door, mouldings and openwork balustrade; above it the Maqam Shafi'i: open arched chamber, drum,
    smooth dome; two small domes at the front corners."""
    B = Bag(); hw, hd = w / 2, d / 2; e = 0.12; bw, bd = hw - e, hd - e; t = 0.6; st = 'halaman_batu_abu'
    B.keliling(hw, hd, [(0.03, 0.0), (0.03, 0.42), (-0.03, 0.52)], 'halaman_batu')
    for k in range(4):
        L = 2 * bw; q = L / 3; buka = []
        for i in (-1, 0, 1):
            pintu = (k == 0 and i == 0) or (k == 1 and i == 1); buka.append((i * q - (0.66 if pintu else 0.60), i * q + (0.66 if pintu else 0.60), 0.45 if pintu else 1.25, 2.45, 0.78))
        lubangi(B, k, bw, bd, t, L, 0.45, 4.05, st, buka)
        A = Bag()
        for i in (-1, 0, 1):
            pintu = (k == 0 and i == 0) or (k == 1 and i == 1); x = i * q
            if pintu:
                for s in (-1, 1):
                    A.box(min(0, s * 0.64) + x, max(0, s * 0.64) + x, -0.34, -0.28, 0.45, 2.5, 'halaman_hias_kayu')
                A.box(x - 0.68, x + 0.68, -0.36, -0.24, 2.42, 2.54, 'teak'); teralis(A, x - 0.6, x + 0.6, 2.54, 3.2, -0.30, 6, 3, 'teak', 0.018)
                A.box(x - 0.95, x + 0.95, -0.3, 0.45, 0.0, 0.22, 'halaman_marmer', bev=0.02); A.box(x - 0.8, x + 0.8, -0.3, 0.2, 0.22, 0.45, 'halaman_marmer', bev=0.02)
            else:
                teralis(A, x - 0.6, x + 0.6, 1.25, 3.2, -0.16, 6, 9, 'halaman_perunggu', 0.017)
                A.stack([(x - 0.78, x + 0.78, -0.3, 0.05, 1.13), (x - 0.78, x + 0.78, -0.3, 0.14, 1.18), (x - 0.78, x + 0.78, -0.3, 0.14, 1.27)], 'halaman_marmer')
                A.box(x - 0.55, x + 0.55, 0.0, 0.03, 0.62, 1.02, 'halaman_hias_marmer')
            A.add([(x - q / 2 + .1, -t + 0.02, 0.45), (x + q / 2 - .1, -t + 0.02, 0.45), (x + q / 2 - .1, -t + 0.02, 3.4), (x - q / 2 + .1, -t + 0.02, 3.4)], [(1, 0, 3, 2)], 'halaman_gelap')
        for x in (-1.5 * q, -0.5 * q, 0.5 * q, 1.5 * q):                    # pilasters
            hh = 0.20 if abs(x) < q else 0.28; xx = max(-L / 2 - e + hh, min(L / 2 + e - hh, x))
            A.box(xx - hh, xx + hh, -0.05, e - 0.01, 0.45, 3.86, 'halaman_batu'); A.stack([(xx - hh - 0.04, xx + hh + 0.04, -0.05, e + 0.02, 3.80), (xx - hh - 0.08, xx + hh + 0.08, -0.05, e + 0.05, 3.90), (xx - hh - 0.08, xx + hh + 0.08, -0.05, e + 0.05, 4.02)], 'halaman_lis')
        B.sisi(A, k, bw, bd)
    B.keliling(hw, hd, [(-0.04, 4.02), (0.06, 4.08), (0.06, 4.20), (-0.05, 4.24)], 'halaman_lis')
    B.keliling(hw - 0.08, hd - 0.08, [(0.0, 4.22), (0.0, 4.78)], 'halaman_hias')
    B.keliling(hw, hd, [(-0.08, 4.76), (0.0, 4.84), (0.0, 4.92), (0.20, 5.08), (0.20, 5.22), (0.10, 5.30), (-0.05, 5.31)], 'halaman_lis')
    for k in range(4):                                                      # openwork balustrade at the roof edge (0.75 m)
        A = Bag(); L = 2 * hw
        A.box(-L / 2, L / 2, -0.20, -0.04, 5.28, 5.40, 'halaman_marmer'); A.box(-L / 2, L / 2, -0.22, -0.02, 5.92, 6.02, 'halaman_marmer')
        n = 8
        for i in range(n + 1):
            x = -L / 2 + 0.12 + (L - 0.24) * i / n; A.box(x - 0.08, x + 0.08, -0.21, -0.03, 5.38, 5.95, 'halaman_marmer')
            if i % 4 == 0:
                A.lathe([(0.11, 6.02), (0.12, 6.08), (0.05, 6.13), (0.10, 6.22), (0.09, 6.30), (0.01, 6.40)], 10, 'halaman_marmer', x, -0.12)
            if i < n:
                teralis(A, x + 0.08, x + (L - 0.24) / n - 0.08, 5.40, 5.92, -0.12, 2, 2, 'halaman_marmer', 0.022, True)
        B.sisi(A, k, hw, hd)
    # Maqam Shafi'i: 4.4 m upper chamber, three arches per side on slender columns
    q = 2.2
    B.keliling(q, q, [(0.0, 5.28), (0.0, 5.62), (-0.03, 5.66)], 'halaman_marmer')
    for k in range(4):
        A = Bag(); b = 2 * q / 3
        for i in (-1, 0, 1):
            lengkung(A, i * b - b / 2, i * b + b / 2, 6.86, 6.86, 7.80, i * b - 0.60, i * b + 0.60, 0.62, -0.30, 0.0, 'halaman_plester_bersih', w=0.12, blok=0.16)
        A.box(-q, q, -0.24, -0.10, 6.10, 6.18, 'teak'); teralis(A, -q, q, 5.66, 6.10, -0.17, 12, 2, 'teak', 0.02, True)
        B.sisi(A, k, q, q)
    for i in range(4):
        for x, y in ((-q + 0.15 + i * (2 * q - 0.3) / 3, -q + 0.15), (-q + 0.15 + i * (2 * q - 0.3) / 3, q - 0.15), (-q + 0.15, -q + 0.15 + i * (2 * q - 0.3) / 3), (q - 0.15, -q + 0.15 + i * (2 * q - 0.3) / 3)):
            if i in (1, 2) or abs(x) == abs(y) and abs(y) == q - 0.15 and x == -q + 0.15 + i * (2 * q - 0.3) / 3:
                B.tiang(x, y, 5.64, 6.88, 0.085, 10)
    B.box(-1.9, 1.9, -1.9, 1.9, 7.62, 7.80, 'halaman_hias_kayu')
    B.keliling(q, q, [(0.0, 7.78), (0.06, 7.82), (0.15, 7.90), (0.15, 8.0), (0.0, 8.03)], 'halaman_lis')
    B.lathe([(2.02, 8.0), (2.02, 8.22), (2.06, 8.25), (2.06, 8.30)], 8, 'halaman_plester_bersih', smooth=False, phase=math.pi / 8)
    B.dome(1.85, 8.3, 0.25, seg=64, n=22, rusuk=16, amp=0.014, wob=0.009, seed=3); B.alem(0, 0, 10.58, 11.1, 0.9)
    for sx in (-1, 1):
        x, y = sx * (hw - 1.1), -hd + 1.1
        B.lathe([(1.0, 5.28), (1.0, 5.36), (0.96, 5.40)], 8, 'halaman_plester_bersih', x, y, smooth=False, phase=math.pi / 8)
        B.dome(0.9, 5.36, 0.13, seg=40, n=14, cx=x, cy=y, wob=0.006, seed=11 + sx); B.alem(x, y, 6.36, 6.62, 0.6, sabit=False)
    return B


def hanafi(w, d):
    """Maqam Hanafi: the largest, two storeys, 12 columns around; arches on the ground floor, openwork wooden balustrade on the upper
    floor, beamed ceiling, flat roof with parapet, muezzin booth with a lead pyramidal roof."""
    B = Bag(); hw, hd = w / 2, d / 2; ma = 'halaman_marmer'
    B.keliling(hw, hd, [(0.0, 0.0), (0.0, 0.14), (-0.03, 0.17)], ma); B.keliling(hw - 0.32, hd - 0.32, [(0.0, 0.16), (0.0, 0.32), (-0.03, 0.35)], ma)
    S = [-hw + 0.4 + i * (w - 0.8) / 4 for i in range(5)]; T = [-hd + 0.4, 0.0, hd - 0.4]
    for s in S:
        for u in T:
            if u == 0.0 and s not in (S[0], S[-1]):
                continue
            B.tiang(s, u, 0.34, 3.05, 0.17, 14); B.box(s - 0.24, s + 0.24, u - 0.24, u + 0.24, 3.02, 3.14, 'halaman_lis')
            B.tiang(s, u, 4.55, 6.62, 0.12, 12); B.box(s - 0.17, s + 0.17, u - 0.17, u + 0.17, 6.60, 6.72, 'teak')
    ks = [(0, S, hd - 0.4), (2, S, hd - 0.4), (1, T, hw - 0.4), (3, T, hw - 0.4)]
    for k, X, off in ks:
        A = Bag(); X = [-x for x in X][::-1] if k in (1, 2) else X
        for a, b in zip(X, X[1:]):
            h = (b - a) / 2 - 0.20
            lengkung(A, a, b, 3.14, 3.14, 4.14, a + 0.20, b - 0.20, min(h * 0.72, 0.78), -0.18, 0.18, 'halaman_plester_bersih', vous=('halaman_vous_t', 'halaman_vous_m'), w=0.15, blok=0.24, hood=0.025)
            A.box(a, b, -0.05, 0.05, 6.62, 6.80, 'teak')                       # top beams and support brackets
            for x, sg in ((a, 1), (b, -1)):
                A.beam((x + sg * 0.12, 0.0, 6.15), (x + sg * 0.55, 0.0, 6.62), 0.07, 0.08, 'teak')
        B.sisi(A, k, off if k in (1, 3) else 0.0, off if k in (0, 2) else 0.0)
    B.keliling(hw, hd, [(-0.12, 4.10), (0.0, 4.16), (0.05, 4.24), (0.15, 4.32), (0.15, 4.46), (0.05, 4.55), (-0.02, 4.56)], 'halaman_lis')
    for k, L, o in ((0, w, hd), (2, w, hd), (1, d, hw), (3, d, hw)):            # openwork wooden balustrade
        A = Bag(); n = round(L / 1.35)
        A.box(-L / 2, L / 2, -0.10, 0.0, 4.55, 4.66, 'teak'); A.box(-L / 2, L / 2, -0.12, 0.02, 5.32, 5.42, 'teak')
        for i in range(n + 1):
            x = -L / 2 + 0.05 + (L - 0.1) * i / n; A.box(x - 0.045, x + 0.045, -0.10, 0.0, 4.60, 5.46, 'teak')
            if i < n:
                teralis(A, x + 0.04, x + (L - 0.1) / n - 0.04, 4.66, 5.32, -0.05, 5, 2, 'teak', 0.018, True)
        B.sisi(A, k, o if k in (1, 3) else 0.0, o if k in (0, 2) else 0.0)
    n = 12
    for i in range(n):                                                         # ceiling rafters
        x = -hw + 0.3 + (w - 0.6) * i / (n - 1); B.box(x - 0.05, x + 0.05, -hd - 0.1, hd + 0.1, 6.80, 6.96, 'teak'); B.box(x - 0.05, x + 0.05, -hd + 0.2, hd - 0.2, 3.98, 4.12, 'teak')
    B.box(-hw - 0.12, hw + 0.12, -hd - 0.12, hd + 0.12, 6.95, 7.03, 'halaman_papan')
    B.keliling(hw + 0.25, hd + 0.25, [(-0.18, 7.02), (-0.06, 7.10), (-0.06, 7.24), (0.0, 7.32), (0.0, 7.62), (0.04, 7.68), (-0.02, 7.72)], 'halaman_hias')
    a, b = hw + 0.25, hd + 0.25; B.box(-a + 0.05, a - 0.05, -b + 0.05, b - 0.05, 7.70, 7.74, 'halaman_plester_bersih')
    for s0, s1, u0, u1 in ((-a, a, -b, -b + 0.15), (-a, a, b - 0.15, b), (-a, -a + 0.15, -b + 0.15, b - 0.15), (a - 0.15, a, -b + 0.15, b - 0.15)):
        B.box(s0, s1, u0, u1, 7.70, 8.03, 'halaman_plester_bersih', bev=0.02)
    for k, L, o in ((0, 2 * a, b), (2, 2 * a, b), (1, 2 * b, a), (3, 2 * b, a)):
        A = Bag(); AP.crown(A, -L / 2, L / 2, 0.44, 8.02, -0.13, -0.02, AP.LILI, 'halaman_plester_bersih', 0.42)
        B.sisi(A, k, o if k in (1, 3) else 0.0, o if k in (0, 2) else 0.0)
    B.keliling(1.25, 1.25, [(0.0, 7.70), (0.0, 7.88), (-0.05, 7.92)], 'halaman_plester_bersih')
    for x in (-1.0, 1.0):
        for y in (-1.0, 1.0):
            B.tiang(x, y, 7.9, 9.02, 0.085, 10)
    for k in range(4):
        A = Bag(); lengkung(A, -1.1, 1.1, 8.98, 8.98, 9.34, -0.88, 0.88, 0.26, -0.18, 0.0, 'halaman_plester_bersih', w=0.06, blok=0.2)
        teralis(A, -0.95, 0.95, 7.95, 8.40, -0.10, 6, 2, 'teak', 0.016, True); B.sisi(A, k, 1.1, 1.1)
    _atap_lengkung(B, 1.35, 1.35, [(1.0, 9.30), (1.02, 9.36), (0.90, 9.50), (0.70, 9.78), (0.42, 10.25), (0.20, 10.70), (0.05, 11.0)], 'halaman_timbal')
    B.alem(0, 0, 10.98, 11.6, 0.8)
    return B


def _atap_lengkung(B, a, b, prof, m, n=6, bawah='halaman_papan'):
    """Concave-sloped pyramidal roof (square): prof = [(factor, z)] from eaves to apex."""
    V, F, sm = [], [], []
    for f, z in prof:
        V += [(-a * f, -b * f, z), (a * f, -b * f, z), (a * f, b * f, z), (-a * f, b * f, z)]
    for k in range(len(prof) - 1):
        F += [(4 * k + i, 4 * k + (i + 1) % 4, 4 * k + 4 + (i + 1) % 4, 4 * k + 4 + i) for i in range(4)]
    B.add(V, F, m); q = 4 * (len(prof) - 1); B.add(V[q:q + 4], [(0, 1, 2, 3)], m)
    f, z = prof[0]; B.add([(-a * f, -b * f, z), (a * f, -b * f, z), (a * f, b * f, z), (-a * f, b * f, z)], [(3, 2, 1, 0)], bawah)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):                       # hip ridges
        for (f0, z0), (f1, z1) in zip(prof[1:], prof[2:]):
            B.beam((sx * a * f0, sy * b * f0, z0 + 0.012), (sx * a * f1, sy * b * f1, z1 + 0.012), 0.07, 0.05, m)


def paviliun(w, d, m='halaman_papan'):
    """Maqam Maliki / Hanbali: two-step marble base, four slender columns, thin wooden arches, bracketed eaves with serrated
    fascia, concave tapering roof (pagoda-like) and gilded finial; low railing on three sides."""
    B = Bag(); hw, hd = w / 2, d / 2; ma = 'halaman_marmer'
    B.keliling(hw, hd, [(0.0, 0.0), (0.0, 0.13), (-0.03, 0.155)], ma); B.keliling(hw - 0.18, hd - 0.18, [(0.0, 0.15), (0.0, 0.28), (-0.02, 0.30)], ma)
    px, py = hw - 0.35, hd - 0.35
    for x in (-px, px):
        for y in (-py, py):
            B.tiang(x, y, 0.29, 3.05, 0.125, 14); B.box(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 3.03, 3.12, 'teak')
    for k, L, o in ((0, px, py), (2, px, py), (1, py, px), (3, py, px)):
        A = Bag(); lengkung(A, -L, L, 3.10, 3.10, 3.44, -L + 0.13, L - 0.13, 0.22, -0.05, 0.05, 'halaman_hias_kayu', vous=('teak', 'teak'), w=0.05, blok=0.3, vp=0.01)
        A.box(-L - 0.12, L + 0.12, -0.09, 0.09, 3.42, 3.62, 'teak')
        if k:
            A.box(-L, L, -0.035, 0.035, 0.94, 1.02, 'teak'); teralis(A, -L + 0.1, L - 0.1, 0.36, 0.94, 0.0, 9, 2, 'teak', 0.016, True)
        B.sisi(A, k, o if k in (1, 3) else 0.0, o if k in (0, 2) else 0.0)
    o = 0.5
    for i in range(9):                                                         # eaves brackets and rafters
        f = -1 + 2 * i / 8
        for (x0, y0), (x1, y1) in ((((px + .1) * f, py), ((hw + o - .1) * f, hd + o - .08)), (((px + .1) * f, -py), ((hw + o - .1) * f, -hd - o + .08)), ((px, (py + .1) * f), (hw + o - .08, (hd + o - .1) * f)), ((-px, (py + .1) * f), (-hw - o + .08, (hd + o - .1) * f))):
            B.beam((x0, y0, 3.60), (x1, y1, 3.565), 0.07, 0.08, 'teak')
    for k, L, q in ((0, hw + o, hd + o), (2, hw + o, hd + o), (1, hd + o, hw + o), (3, hd + o, hw + o)):   # serrated fascia
        A = Bag(); A.box(-L, L, -0.05, 0.0, 3.56, 3.72, 'halaman_papan_hijau'); n = round(2 * L / 0.2)
        for i in range(n):
            x = -L + (i + 0.5) * 2 * L / n; A.plate([(x - 0.075, 3.57), (x, 3.44), (x + 0.075, 3.57)], -0.04, -0.012, 'halaman_papan_hijau')
        B.sisi(A, k, q if k in (1, 3) else 0.0, q if k in (0, 2) else 0.0)
    a = hw + o; g = lambda f: f * hw / a
    prof = [(1.0, 3.70), (0.985, 3.74), (0.90, 3.83), (g(0.86), 4.02), (g(0.72), 4.30), (g(0.52), 4.78), (g(0.38), 5.18), (g(0.28), 5.60), (g(0.17), 6.02), (g(0.08), 6.38), (g(0.03), 6.58)]
    _atap_lengkung(B, a, hd + o, prof, m)
    B.alem(0, 0, 6.54, 7.3, 0.85)
    return B


def bab_salam(w, d):
    """Inner Bab Bani Shayba arch: free-standing 4.6 m gate, 3 m round opening; stone foot, faded red-white
    voussoirs, mouldings, corner columns, geometric moulding field, cornice, small crown, three hanging lamps."""
    B = Bag(); hw = w / 2; h = d / 2; op = 1.5; zs = 3.4
    for sg in (-1, 1):
        a, b = sorted((sg * op, sg * hw))
        B.box(a - 0.07, b + 0.07, -h - 0.07, h + 0.07, 0.0, 0.55, 'halaman_batu', bev=0.05)
        z, i = 0.5, 0
        while z < zs - 0.16:                                                   # stone courses and faded red lime lines
            z1 = min(z + (0.66 if i % 2 == 0 else 0.20), zs - 0.14); B.box(a, b, -h, h, z, z1, 'halaman_plester' if i % 2 == 0 else 'halaman_vous_m'); z = z1; i += 1
        B.stack([(a - 0.03, b + 0.03, -h - 0.03, h + 0.03, zs - 0.16), (a - 0.09, b + 0.09, -h - 0.09, h + 0.09, zs - 0.07), (a - 0.09, b + 0.09, -h - 0.09, h + 0.09, zs)], 'halaman_lis')
        for sy in (-1, 1):                                                     # engaged columns and panel recesses
            x = sg * (op + 0.40); y = sy * (h + 0.012)
            cc = AP.full(x, 0.22, 2.45, 0.30, 0.0, 6); V = [(xx, y, z) for xx, z in cc] + [(x - 0.22, y, 0.85), (x + 0.22, y, 0.85)]
            f = tuple(range(len(V))); B.add(V, [f if sy > 0 else f[::-1]], 'halaman_hias')
            B.tiang(sg * (hw - 0.02), sy * (h - 0.02), 0.52, zs - 0.12, 0.085, 12, alas=0.12)
    B.add([(sx * hw, y, z) for sx in (-1, 1) for y, z in ((-h, zs), (h, zs), (h, 5.12), (-h, 5.12))], [(1, 0, 3, 2), (4, 5, 6, 7)], 'halaman_plester')
    AP.arch(B, -op, op, zs, op, -hw, hw, 5.12, -h, h, 'halaman_plester', w=0.42, blok=0.36, vous=('halaman_vous_t', 'halaman_vous_m'), vp=0.03, hood=0.05, hw=0.07, hood_mat='halaman_lis')
    B.box(-hw + 0.02, hw - 0.02, -h + 0.02, h - 0.02, 5.10, 5.44, 'halaman_hias')
    B.stack([(-hw - 0.02, hw + 0.02, -h - 0.02, h + 0.02, 5.08), (-hw - 0.05, hw + 0.05, -h - 0.05, h + 0.05, 5.12), (-hw - 0.05, hw + 0.05, -h - 0.05, h + 0.05, 5.18), (-hw, hw, -h, h, 5.20)], 'halaman_lis')
    B.stack([(-hw, hw, -h, h, 5.42), (-hw - 0.07, hw + 0.07, -h - 0.07, h + 0.07, 5.52), (-hw - 0.15, hw + 0.15, -h - 0.15, h + 0.15, 5.60), (-hw - 0.15, hw + 0.15, -h - 0.15, h + 0.15, 5.72), (-hw - 0.02, hw + 0.02, -h - 0.02, h + 0.02, 5.77)], 'halaman_lis')
    for y0, y1 in ((h - 0.14, h - 0.02), (-h + 0.02, -h + 0.14)):
        AP.crown(B, -hw, hw, 0.46, 5.75, y0, y1, AP.LILI, 'halaman_plester_bersih', 0.55)
    B.box(-hw + 0.1, hw - 0.1, -0.35, 0.35, 5.74, 5.90, 'halaman_plester', bev=0.05); B.alem(0, 0, 5.88, 6.45, 0.7)
    B.box(-op - 0.05, op + 0.05, -0.022, 0.022, zs + 0.03, zs + 0.075, 'halaman_besi')
    for x in (-0.8, 0.0, 0.8):
        lampu_ke(B, x, 0.0, zs + 0.03, 0.55 if x else 0.75, 1.25)
    return B


def lampu_ke(B, x, y, z, L, s=1.0, hal=10):
    """Glass oil lamp: hook and hanger, brass neck, rounded glass body, bottom knob."""
    zb = z - L; B.lathe([(0.007, zb + 0.15 * s), (0.007, z)], 4, 'halaman_perunggu', x, y)
    B.lathe([(0.005, zb - 0.045 * s), (0.022 * s, zb - 0.03 * s), (0.030 * s, zb - 0.012 * s), (0.018 * s, zb + 0.002)], hal, 'halaman_perunggu', x, y)
    B.lathe([(0.022 * s, zb), (0.066 * s, zb + 0.022 * s), (0.085 * s, zb + 0.062 * s), (0.078 * s, zb + 0.105 * s), (0.052 * s, zb + 0.142 * s), (0.070 * s, zb + 0.195 * s)], hal, 'halaman_kaca', x, y, cap=False)
    B.lathe([(0.055 * s, zb + 0.136 * s), (0.060 * s, zb + 0.146 * s), (0.055 * s, zb + 0.156 * s)], hal, 'halaman_perunggu', x, y, cap=False)
    for k in range(3):
        a = TAU * k / 3 + x * 7; B.beam((x + 0.068 * s * math.cos(a), y + 0.068 * s * math.sin(a), zb + 0.19 * s), (x, y, zb + 0.33 * s), 0.007, 0.007, 'halaman_perunggu')


def mimbar(w, d):
    """Marble minbar (gift of Sultan Suleiman): crowned gate at the foot, straight stair between two panelled cheeks with openwork
    balustrade, arched tower under the platform, four-column canopy, drum, and gilded octagonal spire
    up to 11.2 m (greybox height). +y = top."""
    B = Bag(); hd = d / 2; ma = 'halaman_marmer'; y0, y1 = -hd + 0.5, hd - 1.5       # foot and upper end of the stair
    n = 12
    for i in range(n):                                                         # steps with nosing
        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n; z = 0.3 + 2.7 * (i + 1) / n
        B.box(-0.56, 0.56, a, y1 + 0.01, max(0.0, z - 0.45), z - 0.035, ma); B.box(-0.56, 0.56, a - 0.025, b + 0.02, z - 0.035, z, ma, bev=0.008)
    B.box(-0.62, 0.62, y1, hd - 0.02, 2.86, 3.0, ma)
    for sg in (-1, 1):
        A = Bag(); g = (lambda y: -y) if sg > 0 else (lambda y: y)                  # side panel: local x = -y (+x side) / +y (-x side)
        ln = lambda y: 0.30 + (y - y0) / (y1 - y0) * 2.70
        def pl(pts, a, b, m):
            q = [(g(y), z) for y, z in pts]
            if GH._area(q) < 0: q = q[::-1]
            A.plate(q, a, b, m)
        pl([(y0, 0.0), (y1, 0.0), (y1, 3.0), (y0, 0.30)], -0.20, -0.03, ma)          # triangular cheek
        pl([(y0, 0.0), (hd, 0.0), (hd, 0.22), (y0, 0.22)], -0.22, 0.03, ma)
        k = 2.70 / (y1 - y0)
        bingkai = [((y0 + 0.75, 0.42), (y1 - 0.12, 0.42)), ((y1 - 0.12, 0.42), (y1 - 0.12, 2.52)), ((y1 - 0.12, 2.52), (y0 + 0.75, 0.42))]
        for (ya, za), (yb, zb) in bingkai:
            A.beam((g(ya), -0.03, za), (g(yb), -0.03, zb), 0.05, 0.075, ma)
        pl([(y0 + 0.86, 0.46), (y1 - 0.16, 0.46), (y1 - 0.16, 2.36)], -0.05, -0.018, 'halaman_hias_marmer')
        for yc, zc, r in ((0.42, 0.98, 0.30), (-0.42, 0.72, 0.17)):               # star medallion
            st = [((r if j % 2 == 0 else r * 0.62) * math.cos(TAU * j / 16), (r if j % 2 == 0 else r * 0.62) * math.sin(TAU * j / 16)) for j in range(16)]
            A.plate([(g(yc) + a, zc + b) for a, b in st], -0.02, 0.012, ma); A.plate([(g(yc) + a * 0.45, zc + b * 0.45) for a, b in st], 0.0, 0.03, ma)
        # sloping openwork balustrade
        A.beam((g(y0), -0.12, ln(y0) + 0.06), (g(y1), -0.12, ln(y1) + 0.06), 0.18, 0.11, ma); A.beam((g(y0), -0.12, ln(y0) + 0.86), (g(y1), -0.12, ln(y1) + 0.86), 0.20, 0.09, ma)
        for i in range(8):
            y = y0 + (y1 - y0) * i / 7; A.box(g(y) - 0.045, g(y) + 0.045, -0.19, -0.05, ln(y) + 0.05, ln(y) + 0.88, ma)
            if i < 7:
                yb = y0 + (y1 - y0) * (i + 1) / 7
                A.beam((g(y), -0.12, ln(y) + 0.12), (g(yb), -0.12, ln(yb) + 0.80), 0.06, 0.035, ma); A.beam((g(y), -0.12, ln(y) + 0.80), (g(yb), -0.12, ln(yb) + 0.12), 0.06, 0.035, ma)
        # tower under the platform: through arches and upper balustrade
        lo, hi = sorted((g(y1), g(hd)))
        lengkung(A, lo, hi, 0.2, 1.75, 3.0, lo + 0.26, hi - 0.26, 0.66, -0.20, 0.0, ma, vous=(ma, 'halaman_vous_g'), w=0.13, blok=0.16, hood=0.02)
        A.stack([(lo - 0.02, hi + 0.02, -0.22, 0.02, 2.90), (lo - 0.05, hi + 0.05, -0.24, 0.05, 2.97), (lo - 0.05, hi + 0.05, -0.24, 0.05, 3.05)], ma)
        A.box(lo, hi, -0.19, -0.03, 3.05, 3.80, 'halaman_hias_marmer'); A.box(lo - 0.02, hi + 0.02, -0.22, 0.0, 3.80, 3.90, ma)
        B.sisi(A, 1 if sg > 0 else 3, 0.8, 0.0)
    A = Bag(); A.box(-0.62, 0.62, -0.18, 0.0, 3.0, 3.80, 'halaman_hias_marmer'); A.box(-0.8, 0.8, -0.20, 0.0, 3.80, 3.90, ma)      # back
    lengkung(A, -0.62, 0.62, 0.0, 1.75, 3.0, -0.42, 0.42, 0.62, -0.18, 0.0, ma, vous=(ma, 'halaman_vous_g'), w=0.13, blok=0.16); B.sisi(A, 0, 0.0, hd)
    # foot gate
    yk = -hd + 0.225
    for sg in (-1, 1):
        B.tiang(sg * 0.68, yk, 0.0, 2.2, 0.10, 14, alas=0.14)
    A = Bag(); lengkung(A, -0.8, 0.8, 1.72, 1.72, 2.42, -0.54, 0.54, 0.52, -0.40, 0.0, ma, vous=(ma, ma), w=0.12, blok=0.2, hood=0.02)
    A.stack([(-0.82, 0.82, -0.42, 0.02, 2.40), (-0.90, 0.90, -0.50, 0.10, 2.55), (-0.90, 0.90, -0.50, 0.10, 2.66), (-0.80, 0.80, -0.40, 0.0, 2.70)], 'halaman_hias_marmer')
    AP.crown(A, -0.86, 0.86, 0.29, 2.68, -0.10, -0.02, AP.LILI, ma, 0.62); AP.crown(A, -0.86, 0.86, 0.29, 2.68, -0.38, -0.30, AP.LILI, ma, 0.62)
    for s in (-1, 1):
        A.box(min(0, s * 0.53), max(0, s * 0.53), -0.24, -0.19, 0.06, 1.78, 'halaman_hias_kayu')
    B.sisi(A, 2, 0.0, hd)
    B.lathe([(0.26, 2.70), (0.27, 2.76), (0.20, 2.80), (0.12, 2.98), (0.05, 3.18), (0.06, 3.22), (0.02, 3.27), (0.0, 3.5)], 12, 'halaman_sepuh', 0.0, yk)
    # canopy
    yc = hd - 0.75
    for x in (-0.62, 0.62):
        for y in (hd - 1.38, hd - 0.14):
            B.tiang(x, y, 3.0, 4.62, 0.065, 12, alas=0.11)
    A = Bag(); lengkung(A, -0.78, 0.78, 4.60, 4.60, 5.02, -0.55, 0.55, 0.32, -0.16, 0.0, ma, vous=(ma, 'halaman_vous_g'), w=0.09, blok=0.13)
    for k in range(4):
        B.merge(A, *((0.0, yc + 0.72), (0.78, yc), (0.0, yc - 0.72), (-0.78, yc))[k], 0.0, (0.0, -0.5 * math.pi, math.pi, 0.5 * math.pi)[k])
    B.box(-0.7, 0.7, yc - 0.66, yc + 0.66, 4.92, 5.0, ma)
    for z0, z1, o0, o1 in ((4.98, 5.06, 0.0, 0.06), (5.06, 5.20, 0.06, 0.10), (5.20, 5.27, 0.10, 0.02)):
        B.stack([(-0.78 - o0, 0.78 + o0, yc - 0.72 - o0, yc + 0.72 + o0, z0), (-0.78 - o1, 0.78 + o1, yc - 0.72 - o1, yc + 0.72 + o1, z1)], ma)
    ph = math.pi / 8; R = 0.76
    B.lathe([(R, 5.25), (R + 0.03, 5.30), (R - 0.03, 5.36), (R - 0.05, 5.70), (R + 0.01, 5.75), (R + 0.02, 5.80), (R - 0.05, 5.84)], 8, 'halaman_sepuh', 0.0, yc, smooth=False, phase=ph)
    for k in range(8):                                                         # drum niches and spire ribs
        a = TAU * k / 8; c, s = math.cos(a), math.sin(a); ap = (R - 0.045) * math.cos(ph) + 0.012
        pts = AP.full(0.0, 0.15, 5.52, 0.15, 0.0, 4) + [(-0.15, 5.41), (0.15, 5.41)]
        B.add([(ap * c - x * s, yc + ap * s + x * c, z) for x, z in pts], [tuple(range(len(pts)))], 'halaman_gelap')
    sp = [(0.70, 5.84), (0.66, 6.05), (0.575, 6.75), (0.585, 6.79), (0.56, 6.84), (0.43, 7.80), (0.44, 7.84), (0.415, 7.89), (0.29, 8.85), (0.30, 8.89), (0.275, 8.94), (0.145, 9.85), (0.06, 10.25)]
    B.lathe(sp, 8, 'halaman_sepuh', 0.0, yc, smooth=False, phase=ph)
    for k in range(8):
        a = ph + TAU * k / 8
        for (r0, z0), (r1, z1) in ((sp[1], sp[2]), (sp[4], sp[5]), (sp[7], sp[8]), (sp[10], sp[12])):
            B.beam((r0 * math.cos(a), yc + r0 * math.sin(a), z0), (r1 * math.cos(a), yc + r1 * math.sin(a), z1), 0.035, 0.035, 'halaman_sepuh')
    B.alem(0.0, yc, 10.2, 11.2, 1.0)
    return B


def tangga(w, d):
    """Wheeled wooden stair to the Ka'bah door: barred teak frame, iron-spoked wheels, ten steps with nosing, openwork
    side panels, post-mounted handrails, top platform. +y = upper end."""
    B = Bag(); hw, hd = w / 2, d / 2; kj = 'teak'; y0, y1 = -hd + 0.2, hd - 1.4; n = 10
    for sx in (-1, 1):                                                         # wheels and axles
        for y in (-hd + 0.7, hd - 0.7):
            x = sx * (hw - 0.15); seg = 20
            A = Bag(); A.lathe([(0.205, -0.045), (0.28, -0.045), (0.28, 0.045), (0.205, 0.045), (0.205, -0.045)], seg, 'halaman_besi', smooth=False, cap=False)
            A.lathe([(0.065, -0.07), (0.065, 0.07), (0.02, 0.09)], 10, 'halaman_besi')
            for j in range(4):
                a = math.pi * j / 4; A.beam((-0.22 * math.cos(a), -0.22 * math.sin(a), 0.0), (0.22 * math.cos(a), 0.22 * math.sin(a), 0.0), 0.05, 0.05, kj)
            b = len(B.v); B.v.extend((x + q[2], y + q[0], 0.28 + q[1]) for q in A.v); B.f.extend(tuple(b + i for i in f) for f in A.f); B.m.extend(A.m); B.s.extend(A.s)
    for y in (-hd + 0.7, hd - 0.7):
        B.box(-hw + 0.1, hw - 0.1, y - 0.05, y + 0.05, 0.24, 0.34, 'halaman_besi'); B.box(-hw + 0.32, hw - 0.32, y - 0.09, y + 0.09, 0.34, 0.46, kj)
    for x in (-0.80, 0.80):
        B.box(x - 0.08, x + 0.08, -hd, hd, 0.44, 0.62, kj)
    for i in range(7):
        y = -hd + 0.15 + (d - 0.3) * i / 6; B.box(-0.72, 0.72, y - 0.05, y + 0.05, 0.47, 0.58, kj)
    rz = lambda y: 0.82 + (y - y0) / (y1 - y0) * 1.80
    for i in range(n):
        a = y0 + (y1 - y0) * i / n; b = y0 + (y1 - y0) * (i + 1) / n; z = 0.62 + 2.0 * (i + 1) / n
        B.box(-0.76, 0.76, a - 0.03, b + 0.02, z - 0.045, z, kj, bev=0.008); B.box(-0.76, 0.76, a + 0.01, a + 0.035, z - 0.20, z - 0.045, 'halaman_papan')
    for i in range(6):
        y = y1 + 1.4 * i / 6; B.box(-0.80, 0.80, y + 0.004, y + 1.4 / 6 - 0.004, 2.57, 2.62, kj)
    for sx in (-1, 1):
        x = sx * 0.87
        B.beam((x, y0, 0.70), (x, y1, 2.50), 0.09, 0.20, kj); B.beam((x, y0, rz(y0) + 0.66), (x, y1, 3.42), 0.09, 0.075, kj)
        B.box(x - 0.045, x + 0.045, y1, hd, 3.42, 3.50, kj); B.box(x - 0.045, x + 0.045, y1, hd, 2.45, 2.60, kj)
        for y, zt in ((y0, 1.52), (y0 + 1.1, None), (y0 + 2.2, None), (y1 - 1.1, None), (y1, 3.56), (hd - 0.05, 3.56), (hd - 0.72, None)):
            z1 = zt or (3.45 if y > y1 else rz(y) + 0.66); B.box(x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0.60, z1, kj)
            if zt:
                B.lathe([(0.055, zt), (0.06, zt + 0.03), (0.03, zt + 0.06), (0.06, zt + 0.11), (0.045, zt + 0.16), (0.005, zt + 0.19)], 10, 'halaman_perunggu', x, y)
        for i in range(14):                                                    # openwork cross bracing following the slope
            a = y0 + (y1 - y0) * i / 14; b = y0 + (y1 - y0) * (i + 1) / 14; lo, hi = (lambda y: rz(y) + 0.02), (lambda y: rz(y) + 0.62)
            B.beam((x, a, lo(a)), (x, b, hi(b)), 0.03, 0.03, kj); B.beam((x, a, hi(a)), (x, b, lo(b)), 0.03, 0.03, kj)
        for i in range(6):
            a = y1 + 1.4 * i / 6; b = a + 1.4 / 6; B.beam((x, a, 2.62), (x, b, 3.42), 0.03, 0.03, kj); B.beam((x, a, 3.42), (x, b, 2.62), 0.03, 0.03, kj)
        B.beam((x, y1 - 1.1, 0.62), (x, hd - 0.1, 2.45), 0.07, 0.09, kj); B.beam((x, y1 - 1.1, 1.9), (x, hd - 0.1, 0.62), 0.07, 0.09, kj)
    return B


def maqam(r_t, r_a):
    """Ottoman Maqam Ibrahim building: stepped hexagonal base, six marble columns, star-lattice iron railing, arched
    beams, moulded cornice, lead pyramidal roof with gilded finial. Origin at the centre, first corner at +x."""
    B = Bag(); ma = 'halaman_marmer'; c6 = math.cos(math.pi / 6)
    B.lathe([(r_a, 0.0), (r_a, 0.13), (r_a - 0.03, 0.15), (r_a - 0.17, 0.15), (r_a - 0.17, 0.28), (r_a - 0.20, 0.30)], 6, ma, smooth=False)
    P = [(r_t * math.cos(TAU * k / 6), r_t * math.sin(TAU * k / 6)) for k in range(6)]
    for x, y in P:
        B.tiang(x, y, 0.29, 2.06, 0.095, 14, alas=0.15); B.box(x - 0.13, x + 0.13, y - 0.13, y + 0.13, 2.04, 2.12, ma)
    ap = r_t * c6
    for k in range(6):
        A = Bag(); h = r_t / 2
        lengkung(A, -h, h, 2.10, 2.10, 2.46, -h + 0.13, h - 0.13, 0.24, -0.09, 0.09, 'halaman_plester_bersih', vous=('halaman_vous_t', 'halaman_vous_m'), w=0.08, blok=0.14)
        x0, x1 = -h + 0.12, h - 0.12                                          # iron railing: frame, speared bars, row of stars
        for z in (0.36, 1.12, 1.72, 1.98):
            A.box(x0, x1, -0.022, 0.022, z - 0.018, z + 0.018, 'halaman_besi')
        for i in range(8):
            x = x0 + (x1 - x0) * i / 7; A.box(x - 0.011, x + 0.011, -0.011, 0.011, 0.30, 1.98, 'halaman_besi')
        teralis(A, x0, x1, 1.12, 1.72, 0.0, 4, 2, 'halaman_perunggu', 0.012, True)
        for i in range(4):
            x = x0 + (x1 - x0) * (i + 0.5) / 4
            for z in (1.42,):
                A.plate([(x + (0.075 if j % 2 == 0 else 0.034) * math.cos(TAU * j / 12), z + (0.075 if j % 2 == 0 else 0.034) * math.sin(TAU * j / 12)) for j in range(12)], -0.018, 0.018, 'halaman_perunggu')
        a = TAU * (k + 0.5) / 6; B.merge(A, ap * math.cos(a), ap * math.sin(a), 0.0, a - 0.5 * math.pi)
    R = r_t + 0.12
    B.lathe([(R, 2.42), (R + 0.03, 2.46), (R + 0.03, 2.52), (R + 0.16, 2.60), (r_t + 0.45, 2.66), (r_t + 0.45, 2.74), (r_t + 0.38, 2.78)], 6, 'halaman_lis', smooth=False)
    B.lathe([(r_t + 0.40, 2.76), (r_t + 0.30, 2.84), (1.24, 3.12), (0.78, 3.52), (0.36, 3.94), (0.10, 4.22), (0.05, 4.30)], 6, 'halaman_timbal', smooth=False)
    for k in range(6):
        a = TAU * k / 6; pr = [(r_t + 0.31, 2.85), (1.25, 3.13), (0.79, 3.53), (0.37, 3.95), (0.08, 4.25)]
        for (r0, z0), (r1, z1) in zip(pr, pr[1:]):
            B.beam((r0 * math.cos(a), r0 * math.sin(a), z0), (r1 * math.cos(a), r1 * math.sin(a), z1), 0.055, 0.05, 'halaman_timbal')
    B.lathe([(r_t + 0.1, 2.40), (0.05, 2.41)], 6, 'halaman_hias_kayu', smooth=False)
    B.alem(0, 0, 4.24, 4.8, 0.75)
    return B


def maqam_batu():
    """Maqam stone inside the railing: chest covered in trimmed red cloth (no writing) on a marble stand."""
    B = Bag(); B.stack([(-0.45, 0.45, -0.45, 0.45, 0.0), (-0.45, 0.45, -0.45, 0.45, 0.42), (-0.40, 0.40, -0.40, 0.40, 0.45)], 'halaman_marmer')
    B.stack([(-0.40, 0.40, -0.40, 0.40, 0.44), (-0.37, 0.37, -0.37, 0.37, 0.72), (-0.35, 0.35, -0.35, 0.35, 0.86), (-0.27, 0.27, -0.27, 0.27, 0.90)], 'kiswah_red')
    B.stack([(-0.402, 0.402, -0.402, 0.402, 0.47), (-0.397, 0.397, -0.397, 0.397, 0.52)], 'halaman_sepuh')
    return B


# ================================================================================================= lamp posts

def tiang_lampu(var, H, z0):
    """Slender bronze post on a marble pedestal: rings, knuckles, chain hooks, ball and spear tip (greybox height)."""
    B = Bag()
    B.box(-0.17, 0.17, -0.17, 0.17, 0.0, z0 + 0.10, 'halaman_marmer', bev=0.02)
    B.lathe([(0.15, z0 + 0.10), (0.155, z0 + 0.14), (0.11, z0 + 0.20)], 14, 'halaman_marmer')
    pr = [(0.095, z0 + 0.20), (0.10, z0 + 0.24), (0.075, z0 + 0.30), (0.068, z0 + 0.42), (0.066, 1.45)]
    for zk in (1.50, 2.85) if var == 0 else (1.35, 2.35, 3.30):
        pr += [(0.064, zk - 0.05), (0.086, zk - 0.03), (0.092, zk + 0.01), (0.086, zk + 0.05), (0.062, zk + 0.07)]
    pr = sorted(set(pr), key=lambda p: p[1]) + [(0.054, H - 0.55), (0.076, H - 0.52), (0.078, H - 0.47), (0.054, H - 0.44), (0.052, H - 0.06), (0.085, H - 0.04), (0.09, H)]
    B.lathe(pr, 14, 'halaman_perunggu')
    B.lathe([(0.03, H), (0.035, H + 0.02), (0.085, H + 0.07), (0.09, H + 0.11), (0.05, H + 0.165), (0.022, H + 0.185), (0.036, H + 0.21), (0.012, H + 0.245), (0.002, H + 0.275)], 12, 'halaman_sepuh')
    B.lathe([(0.105, H - 0.42), (0.115, H - 0.40), (0.105, H - 0.38)], 14, 'halaman_perunggu')
    return B


def lampu(var):
    B = Bag(); lampu_ke(B, 0.0, 0.0, 0.0, (0.36, 0.40, 0.33)[var], (1.08, 0.98, 1.16)[var], 12); return B


def rantai(B, p, q, zc, m='halaman_perunggu', step=0.052):
    """Alternating-link chain (flattened octahedra, alternately upright and flat) following curve zc(f)."""
    L = math.dist(p, q); n = max(8, round(L / step)); ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    pt = lambda f: np.array((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f, zc(f)))
    for i in range(n):
        a, b = pt((i - 0.12) / n), pt((i + 1.12) / n); c = (a + b) / 2; s = np.array((-uy, ux, 0.0)); u = np.array((0.0, 0.0, 1.0))
        w, h = (0.021, 0.008) if i % 2 else (0.008, 0.021)
        V = [tuple(a), tuple(c + s * w), tuple(c + u * h), tuple(c - s * w), tuple(c - u * h), tuple(b)]
        B.add(V, [(0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4), (5, 1, 2), (5, 2, 3), (5, 3, 4), (5, 4, 1)], m)


# ================================================================================================= gravel grains

def _bentuk(rng, n=7):
    """Base grain shape: 42-point icosphere, flattened and dented."""
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    V0 = np.array([v.co[:] for v in bm.verts]); F = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
    out = []
    for i in range(n):
        V = V0.copy(); r = np.ones(len(V))
        for amp, fr in ((0.16, 1.4), (0.10, 2.6), (0.05, 4.5)):
            d = rng.normal(size=3); d /= np.linalg.norm(d); r += amp * np.cos(fr * (V0 @ d) * 1.6 + rng.uniform(0, TAU))
        V = V0 * r[:, None] * np.array((1.0, rng.uniform(0.62, 0.95), rng.uniform(0.42, 0.72)))
        for _ in range(rng.integers(1, 5)):
            d = rng.normal(size=3); d /= np.linalg.norm(d); p = V @ d; o = np.quantile(p, rng.uniform(0.70, 0.88)); V -= np.maximum(p - o, 0)[:, None] * d * 0.95
        out.append(V / np.ptp(V, axis=0).max())
    return out, F


UBIN = 0.5                    # side of the grain scatter patch (m)


def petak_butir(rng, bentuk, F, n, d0, d1, pw, name):
    """0.5 m patch mesh with n grains (size d0..d1 m, power law pw), partly buried; z 0 = surface."""
    V, FF = [], []; o = 0
    k = 1 - pw; u = rng.random(n); S = (d0 ** k + u * (d1 ** k - d0 ** k)) ** (1 / k)
    for i in range(n):
        s = S[i]; B = bentuk[rng.integers(len(bentuk))]; a, tx, ty = rng.uniform(0, TAU), rng.normal(0, 0.22), rng.normal(0, 0.22)
        c, q = math.cos(a), math.sin(a); R = np.array(((c, -q, 0), (q, c, 0), (0, 0, 1.0))) @ np.array(((1, 0, tx), (0, 1, ty), (-tx, -ty, 1.0)))
        W = (B @ R.T) * s; z0, z1 = W[:, 2].min(), W[:, 2].max()
        W += np.array((rng.uniform(-UBIN / 2, UBIN / 2), rng.uniform(-UBIN / 2, UBIN / 2), -z0 - rng.uniform(0.25, 0.45) * (z1 - z0)))
        V.append(W); FF.append(F + o); o += len(W)
    me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(V).tolist(), [], np.concatenate(FF).tolist())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); me.materials.append(mat('halaman_butir')); me.update()
    return me
