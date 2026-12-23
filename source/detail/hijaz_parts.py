"""Parts of the hijaz detail module (stage 5): local 'hijaz_*' materials, instance prototypes (windows, doors, rawashin, parapet
lattice, small domes, roof clutter, alley clutter), mesh containers, and the scatter Geometry Nodes.

One wall material for all houses ('hijaz_dinding'): local stone in mud mortar, partial plaster cover (mud or lime),
horizontal timber framing (takliilah) every 0.925 m, stains, a damp wall foot. What tells houses apart
is the mesh face attributes, so the variation runs continuously from house to house:
    hj_warna  rgb = plaster colour (or roof floor colour), linear; a = fraction of the wall still plastered, 0-1
    hj_batu   rgb = stone colour, linear; a = seed 0-1
    hj_sifat  r = timber frame strength, g = dirt, b = 1 for lime mouldings/piers, a = far pattern (1 window, 2 lattice, 3 both)
    hj_kaki   ground height in the v coordinate
    tepi      (point) 1 at the edge of the roof floor, 0 in the middle: dust and water collect at the parapet foot
UV in metres: u along the wall, v = height relative to the roof floor (0), so the timber frame and the far window pattern
line up with the house floors. Shape reference: Sadiq Bey's 1880 photo (refs/img/archive).

Prototypes: x axis along the wall, +y outwards, origin at the bottom centre of the opening on the wall face. Roof clutter reuses
the builders from early_parts (shade, drying laundry, mat, oven, water jar, ladder) so that both periods look uniform.
"""
import math, random
import numpy as np
import bpy
from lib.mats import M, PALETTE
from detail import materials as DM

TAU = 2 * math.pi
lin = DM.lin


# ================================================================================================= materials

def _at(t, name, typ='GEOMETRY'):
    n = t._once('at_' + typ + name, lambda: t.node('ShaderNodeAttribute', attribute_type=typ, attribute_name=name))
    return n.outputs['Color'], n.outputs['Fac'], n.outputs['Alpha']

def _uv(t):
    u, v, _ = t.sep(t._once('uvm', lambda: t.node('ShaderNodeUVMap')).outputs['UV'])
    return u, v

def _hsv_jit(t, c, a, k=0.10):
    """Slight warm-cool shift driven by a (0-1)."""
    return t.mix(a, t.cmul(c, (1.0 + k * 0.3, 1.0, 1.0 - k)), t.cmul(c, (1.0 - k * 0.5, 1.0, 1.0 + k * 0.5)))


def _mb_dinding(t):
    W, _, cover = _at(t, 'hj_warna'); B, _, seed = _at(t, 'hj_batu'); S, _, pola = _at(t, 'hj_sifat')
    rangka, kotor, lis = t.sep(S); _, kaki, _ = _at(t, 'hj_kaki')
    u, v = _uv(t); off = t.mul(seed, 173.0)
    p = t.comb(t.add(u, off), t.add(v, t.mul(seed, 61.0)), 0.0)
    nb = t.noise(p, 0.30, detail=4, rough=0.60, dims='2D').outputs[0]
    nmn = t.noise(p, 1.55, detail=4, rough=0.62, dims='2D'); nm = nmn.outputs[0]
    nf = t.noise(p, 8.0, detail=2, rough=0.6, dims='2D').outputs[0]
    dekat = t.near(130.0, 300.0)
    # --- stone: irregular courses, mud mortar
    q = t.v('ADD', t.v('MULTIPLY', p, (2.0, 3.9, 1.0)), t.v('SCALE', t.v('SUBTRACT', nmn.outputs[1], 0.5), scale=0.14))
    v1 = t.vor(q, 1.0, 'F1', dims='2D', rand=0.62); r1, r2, r3 = t.sep(v1.outputs['Color'])
    e = t.vor(q, 1.0, 'DISTANCE_TO_EDGE', dims='2D', rand=0.62).outputs['Distance']
    batu = t.cmul(B, t.add(t.mul(r1, 0.55), t.mul(nm, 0.40), 0.56))
    batu = t.mix(t.mul(t.m('GREATER_THAN', r2, 0.84), 0.75), batu, t.cmul(B, (1.40, 1.16, 0.86)))       # inset Syumaisi stones
    nat = t.mul(t.ss(e, 0.085, 0.025), t.mad(dekat, 0.75, 0.10))
    batu = t.mix(nat, batu, t.mix(0.45, t.cmul(B, 0.62), lin((0.47, 0.40, 0.31))))
    # --- partial plaster cover; its edges are finely stepped, patches newer or older
    x = t.add(t.mul(nb, 0.62), t.mul(nm, 0.30), t.mul(nf, 0.08))
    th = t.mad(cover, -0.40, 0.70)
    tutup = t.ss(x, t.add(th, -0.018), t.add(th, 0.018))
    np_ = t.noise(t.v('ADD', p, (31.0, 7.0, 0.0)), 0.55, detail=3, rough=0.55, dims='2D').outputs[0]
    plas = t.cmul(W, t.add(t.mul(nb, 0.55), t.mul(nm, 0.42), t.mul(nf, 0.14), 0.45))
    plas = t.mix(t.mul(t.ss(np_, 0.57, 0.62), 0.55), plas, t.cmul(W, (1.13, 1.12, 1.10)))
    plas = t.mix(t.mul(t.ss(np_, 0.41, 0.35), 0.55), plas, t.cmul(W, (0.74, 0.70, 0.64)))
    c = t.mix(tutup, batu, plas)
    # --- horizontal timber frame: beams visible in stone walls, crack lines and stains in plaster
    row = t.m('FLOOR', t.m('DIVIDE', v, 0.925)); fr = t.mul(t.m('FRACT', t.m('DIVIDE', v, 0.925)), 0.925)
    dl = t.m('ABSOLUTE', t.add(fr, -0.10, t.mul(t.m('SUBTRACT', nm, 0.5), 0.05)))
    putus = t.noise(t.comb(t.mul(t.add(u, off), 0.42), t.mul(row, 7.7), 0.0), 1.0, detail=2, rough=0.55, dims='2D').outputs[0]
    balok = t.mul(t.mul(t.ss(dl, 0.065, 0.040), t.ss(putus, 0.40, 0.46)), rangka)
    c = t.mix(t.mul(balok, t.mixf(tutup, 0.92, 0.50)), c, t.mix(r1, lin((0.25, 0.18, 0.12)), lin((0.36, 0.28, 0.20))))
    # --- running stains, wall foot, damp patches under the parapet
    ns = t.noise(t.comb(t.mul(t.add(u, off), 1.9), t.mul(v, 0.085), 0.0), 1.0, detail=4, rough=0.62, dims='2D').outputs[0]
    alir = t.mul(t.mul(t.ss(ns, 0.50, 0.70), kotor), t.ss(nb, 0.30, 0.58))
    c = t.mix(t.mul(alir, 0.62), c, t.cmul(c, lin((0.68, 0.62, 0.55))))
    h = t.add(v, t.mul(kaki, -1.0), t.mul(t.m('SUBTRACT', nm, 0.5), 1.4))
    c = t.mix(t.mul(t.ss(h, 2.6, 0.3), t.mad(kotor, 0.35, 0.25)), c, t.cmul(lin((0.50, 0.42, 0.32)), t.mad(nm, 0.5, 0.65)))
    pr = t.mul(t.ss(v, -0.9, 0.1), t.mul(t.ss(ns, 0.42, 0.62), kotor))
    c = t.mix(t.mul(pr, 0.35), c, t.cmul(c, lin((0.70, 0.65, 0.58))))
    # --- lime mouldings and piers
    c = t.mix(t.mul(lis, t.mad(t.ss(nm, 0.30, 0.42), 0.35, 0.60)), c, t.cmul(W, t.add(t.mul(nm, 0.40), t.mul(nb, 0.3), 0.72)))
    # --- pattern for far houses: windows per storey, lattice in the parapet
    jd = t.m('GREATER_THAN', t.m('MODULO', pola, 2.0), 0.5); ks = t.m('GREATER_THAN', pola, 1.5)
    uu = t.m('DIVIDE', t.add(u, off), t.mad(seed, 0.9, 1.75)); iu = t.m('FLOOR', uu); fu = t.m('SUBTRACT', uu, iu)
    vv = t.m('DIVIDE', v, 3.7); iv = t.m('FLOOR', vv); fv = t.m('SUBTRACT', vv, iv)
    wn = t.white(t.comb(iu, iv, t.mul(seed, 50.0))); w1, w2, w3 = t.sep(wn.outputs['Color'])
    ada = t.m('LESS_THAN', w1, t.mad(t.m('FRACT', t.mul(seed, 9.7)), 0.45, 0.40))
    lebar = t.mad(w2, 0.10, 0.15)
    rj = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', fu, 0.5)), t.add(lebar, 0.03), lebar),
               t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', fv, 0.47)), t.mad(w3, 0.12, 0.13), t.mad(w3, 0.12, 0.10)))
    rj = t.mul(t.mul(rj, ada), t.mul(jd, t.m('LESS_THAN', v, -0.2)))
    c = t.mix(t.mul(rj, 0.88), c, t.mix(w2, lin((0.17, 0.13, 0.10)), lin((0.34, 0.26, 0.19))))
    ku = t.m('FRACT', t.m('DIVIDE', t.add(u, off), 1.55))
    rk = t.mul(t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', ku, 0.5)), 0.40, 0.37), ks),
               t.mul(t.ss(v, 0.22, 0.28), t.ss(v, 0.98, 0.90)))
    dia = t.add(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.mul(u, 3.1)), 0.5)), t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.mul(v, 3.1)), 0.5)))
    kisi = t.mix(t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', dia, 0.5)), 0.17, 0.10), 0.75), lin((0.30, 0.21, 0.16)), t.cmul(W, 0.86))
    c = t.mix(t.mul(rk, 0.9), c, kisi)
    # dust on flat surfaces (parapet tops)
    _, _, nz = t.sep(t.Nw())
    c = t.mix(t.mul(t.ss(nz, 0.6, 0.9), 0.45), c, t.cmul(lin((0.60, 0.53, 0.43)), t.mad(nm, 0.6, 0.68)))
    hgt = t.add(t.mul(tutup, 0.018), t.mul(nm, 0.022), t.mul(nf, 0.005),
                t.mul(t.mul(t.ss(e, 0.0, 0.16), t.m('SUBTRACT', 1.0, tutup)), 0.022), t.mul(balok, -0.012))
    t.out(c, 0.92, t.bump(hgt, 1.0, 0.9), spec=0.3)


def _mb_atap(t):
    """Roof floor: mud or lime-ash mortar, recoating per patch of surface, repairs, cracks, dust at the parapet foot."""
    W, _, _ = _at(t, 'hj_warna'); _, _, seed = _at(t, 'hj_batu'); _, tepi, _ = _at(t, 'tepi')
    u, v = _uv(t); p = t.comb(t.add(u, t.mul(seed, 211.0)), t.add(v, t.mul(seed, 87.0)), 0.0)
    n0 = t.noise(p, 0.22, detail=3, rough=0.55, dims='2D').outputs[0]
    n1n = t.noise(p, 0.95, detail=5, rough=0.64, dims='2D'); n1 = n1n.outputs[0]
    n2 = t.noise(p, 5.5, detail=3, rough=0.62, dims='2D').outputs[0]
    c = t.cmul(W, t.add(t.mul(n0, 0.62), t.mul(n1, 0.52), t.mul(n2, 0.22), 0.33))
    # patches: irregular areas from warped cells
    q = t.v('ADD', p, t.v('SCALE', t.v('SUBTRACT', n1n.outputs[1], 0.5), scale=1.5))
    vc = t.vor(q, 0.42, 'F1', dims='2D'); r1, r2, r3 = t.sep(vc.outputs['Color'])
    tm = t.mul(t.m('LESS_THAN', r1, 0.34), t.ss(n2, 0.34, 0.50))
    c = t.mix(t.mul(tm, 0.62), c, t.cmul(W, t.ramp(r2, [(0.0, (0.60, 0.56, 0.51)), (0.35, (0.80, 0.76, 0.70)), (0.65, (1.18, 1.17, 1.15)), (0.86, (1.34, 1.35, 1.36))], 'CONSTANT')))
    # centred dark stains, water trails
    nd = t.ss(t.add(t.mul(n0, 0.5), t.mul(n1, 0.5)), 0.44, 0.34)
    c = t.mix(t.mul(nd, 0.55), c, t.cmul(c, lin((0.72, 0.66, 0.59))))
    tp = t.ss(t.add(tepi, t.mul(t.m('SUBTRACT', n1, 0.5), 1.3)), 0.30, 0.95)
    c = t.mix(t.mul(tp, 0.50), c, t.cmul(lin((0.43, 0.36, 0.28)), t.mad(n2, 0.6, 0.7)))
    ck = t.vor(t.v('ADD', p, t.v('SCALE', n1n.outputs[1], scale=0.5)), 0.85, 'DISTANCE_TO_EDGE', dims='2D').outputs['Distance']
    rt = t.mul(t.mul(t.ss(ck, 0.035, 0.012), t.ss(n1, 0.46, 0.60)), t.near(110.0, 260.0))
    c = t.cmul(c, t.mad(rt, -0.42, 1.0))
    t.out(c, 0.95, t.bump(t.add(t.mul(n1, 0.05), t.mul(n2, 0.012), t.mul(tm, 0.015), t.mul(rt, -0.01)), 1.0, 0.8), spec=0.25)


_KAYU = [(0.0, (0.37, 0.265, 0.18)), (0.20, (0.31, 0.215, 0.15)), (0.38, (0.44, 0.33, 0.225)), (0.54, (0.40, 0.335, 0.265)),
         (0.70, (0.46, 0.39, 0.30)), (0.86, (0.39, 0.40, 0.31)), (0.92, (0.34, 0.27, 0.215))]

def _kayu(t):
    P = t.P(); r = t.var()
    c = t.ramp(r, [(q, lin(k)) for q, k in _KAYU], 'CONSTANT')
    n = t.noise(t.v('MULTIPLY', t.jit(P, 13.0), (9.0, 9.0, 0.9)), 1.0, detail=3, rough=0.6).outputs[0]
    nl = t.noise(t.jit(P, 5.0), 0.9, detail=3, rough=0.6).outputs[0]
    c = t.cmul(c, t.add(t.mul(n, 0.50), t.mul(nl, 0.45), 0.52))
    c = t.mix(t.mul(t.ss(nl, 0.52, 0.72), 0.45), c, t.cmul(lin((0.50, 0.46, 0.39)), t.mad(n, 0.5, 0.7)))      # sun weathering
    return c, n, r

def _mb_kayu(t):
    c, n, _ = _kayu(t)
    t.out(c, t.mad(n, 0.12, 0.70), t.bump(t.mul(n, 0.006), 1.0), spec=0.35)

def _mb_kisi_kayu(t):
    """Rawashin lattice: a weave of turned wooden slats at 8 cm, dark holes; far away -> their average."""
    c, n, r = _kayu(t); x, y, z = t.sep(t.P())
    a = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', t.add(x, y), 0.105)), 0.5))
    b = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', z, 0.105)), 0.5))
    lub = t.mul(t.ss(a, 0.36, 0.28), t.ss(b, 0.36, 0.28))
    lub = t.mixf(t.near(60.0, 150.0), 0.44, lub)
    c = t.mix(t.mul(lub, 0.90), t.cmul(c, 0.92), lin((0.075, 0.060, 0.050)))
    t.out(c, 0.75, None, spec=0.3)

def _mb_gelap(t):
    t.out(lin((0.085, 0.072, 0.062)), 0.95, None, spec=0.1)

def _mb_kapur(t):
    """Worn cream lime moulding on doors, small domes, ovens."""
    Pw = t.Pw(); n = t.noise(Pw, 0.8, detail=4, rough=0.62).outputs[0]; f = t.noise(Pw, 6.0, detail=2, rough=0.6).outputs[0]
    c = t.mix(t.var(), lin((0.70, 0.64, 0.54)), lin((0.63, 0.57, 0.48)))
    c = t.cmul(c, t.add(t.mul(n, 0.70), t.mul(f, 0.20), 0.52))
    s = t.noise(t.v('MULTIPLY', Pw, (1.0, 1.0, 0.1)), 2.4, detail=3, rough=0.6).outputs[0]
    c = t.mix(t.mul(t.ss(s, 0.50, 0.68), 0.5), c, t.cmul(c, lin((0.70, 0.64, 0.56))))
    t.out(c, 0.9, t.bump(t.add(t.mul(n, 0.02), t.mul(f, 0.004)), 1.0), spec=0.3)

def _mb_bata(t):
    """Parapet lattice brick: dull brick red to brown, partly limewashed."""
    P = t.P(); r = t.var(); n = t.noise(t.jit(P, 17.0), 3.0, detail=3, rough=0.6).outputs[0]
    c = t.ramp(r, [(0.0, lin((0.45, 0.31, 0.235))), (0.30, lin((0.40, 0.295, 0.23))), (0.55, lin((0.50, 0.38, 0.28))), (0.8, lin((0.42, 0.35, 0.285)))], 'CONSTANT')
    w = t.white(t.v('FLOOR', t.v('MULTIPLY', P, (4.2, 1.0, 11.0)))).outputs['Value']
    c = t.cmul(c, t.add(t.mul(n, 0.5), t.mul(w, 0.30), 0.60))
    t.out(c, 0.93, None, spec=0.25)

def _mb_kain(cols):
    def b(t):
        P = t.jit(t.P(), 7.0); r = t.m('FRACT', t.add(t.isl(), t.mul(t.var(), 5.3)))
        c = t.ramp(r, [(i / len(cols), lin(k)) for i, k in enumerate(cols)], 'CONSTANT')
        n = t.noise(P, 1.6, detail=3, rough=0.6).outputs[0]; x, _, _ = t.sep(t.P())
        s = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.mul(x, 1.7)), 0.5)), 0.22, 0.18), t.m('GREATER_THAN', t.m('FRACT', t.mul(t.var(), 3.9)), 0.62))
        c = t.mix(t.mul(s, 0.45), c, t.cmul(c, (0.62, 0.55, 0.50)))
        t.out(t.cmul(c, t.mad(n, 0.6, 0.68)), 0.93, t.bump(t.mul(n, 0.03), 1.0), spec=0.2)
    return b

def _mb_goni(t):
    P = t.jit(t.P(), 7.0, island=True); n = t.noise(P, 4.0, detail=3, rough=0.6).outputs[0]
    c = t.mix(t.isl(), lin((0.56, 0.47, 0.33)), lin((0.45, 0.36, 0.25)))
    t.out(t.cmul(c, t.mad(n, 0.6, 0.68)), 0.95, t.bump(t.mul(n, 0.02), 1.0), spec=0.2)

LOCAL = {
    'hijaz_dinding': _mb_dinding, 'hijaz_atap': _mb_atap, 'hijaz_kayu': _mb_kayu, 'hijaz_kisi': _mb_kisi_kayu, 'hijaz_gelap': _mb_gelap,
    'hijaz_kapur': _mb_kapur, 'hijaz_bata': _mb_bata, 'hijaz_goni': _mb_goni,
    'hijaz_tenda': _mb_kain([(0.62, 0.55, 0.44), (0.55, 0.46, 0.34), (0.68, 0.62, 0.52), (0.48, 0.41, 0.33), (0.52, 0.34, 0.25), (0.60, 0.51, 0.38)]),
}
FLAT = {'hijaz_dinding': (0.55, 0.49, 0.41), 'hijaz_atap': (0.55, 0.48, 0.38), 'hijaz_kayu': (0.36, 0.27, 0.19), 'hijaz_gelap': (0.08, 0.07, 0.06),
        'hijaz_kisi': (0.25, 0.19, 0.14), 'hijaz_bata': (0.44, 0.32, 0.25)}


def mat(name):
    """Material by name: local hijaz_*, early_* materials (builders shared with early_parts), otherwise the palette."""
    if name not in LOCAL:
        if name.startswith('early_'):
            from detail import early_parts as EP
            return EP.mat(name)
        return M(name) if name in PALETTE else DM.F(name)
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        if hasattr(m, 'use_nodes') and not m.use_nodes:
            m.use_nodes = True
        LOCAL[name](DM._T(m))
        m.diffuse_color = (*lin(FLAT.get(name, (0.58, 0.51, 0.41))), 1.0)
    return m


# ================================================================================================= mesh containers

class Bag:
    """Points and faces of a prototype."""

    def __init__(self):
        self.v, self.f, self.m, self.s = [], [], [], []

    def add(self, V, F, m, smooth=False):
        b = len(self.v); self.v.extend(tuple(map(float, p)) for p in V)
        for i, fc in enumerate(F):
            self.f.append(tuple(b + k for k in fc)); self.m.append(m if isinstance(m, str) else m[i]); self.s.append(smooth)

    def box(self, x0, x1, y0, y1, z0, z1, m, skip=''):
        """Box; skip: letters of the faces left out (b bottom, t top, d front +y, k back -y)."""
        V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        F = {'b': (3, 2, 1, 0), 't': (4, 5, 6, 7), 'k': (0, 1, 5, 4), 'r': (1, 2, 6, 5), 'd': (2, 3, 7, 6), 'l': (3, 0, 4, 7)}
        self.add(V, [f for k, f in F.items() if k not in skip], m)

    def quad(self, a, b, c, d, m):
        self.add([a, b, c, d], [(0, 1, 2, 3)], m)

    def plat(self, tepi, y0, y1, m):
        """Upright slab from an outline [(x, z)], counter-clockwise seen from +y (front face y1)."""
        n = len(tepi); V = [(x, y1, z) for x, z in tepi] + [(x, y0, z) for x, z in tepi]
        F = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))] + [((i + 1) % n, n + (i + 1) % n, n + i, i)[::-1] for i in range(n)]
        self.add(V, F, m)

    def slab(self, prof, x0, x1, m):
        """Extrude a counter-clockwise (y, z) outline (seen from +x) along x."""
        k = len(prof); V = [(x, y, z) for x in (x0, x1) for y, z in prof]
        F = [tuple(reversed(range(k))), tuple(k + i for i in range(k))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
        self.add(V, F, m)

    def lathe(self, prof, seg, m, cx=0.0, cy=0.0, smooth=True, sy=1.0):
        V = [(cx + r * math.cos(TAU * k / seg), cy + sy * r * math.sin(TAU * k / seg), z) for r, z in prof for k in range(seg)]
        F = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(prof) - 1) for k in range(seg)]
        self.add(V, F, m, smooth); n = (len(prof) - 1) * seg
        self.add(V[n:], [tuple(range(seg))], m)

    def tube(self, a, b, r0, r1, n, m):
        a, b = np.asarray(a, float), np.asarray(b, float); ax = b - a; ax /= np.linalg.norm(ax)
        h = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0]); p = np.cross(h, ax); p /= np.linalg.norm(p); w = np.cross(ax, p)
        V = [c + (p * math.cos(TAU * k / n) + w * math.sin(TAU * k / n)) * r for c, r in ((a, r0), (b, r1)) for k in range(n)]
        self.add(V, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))], m, n > 5)

    def kain(self, C, m):
        """Cloth sheet from a grid of points C (I x J x 3)."""
        C = np.asarray(C, float); I, J = C.shape[:2]
        self.add(C.reshape(-1, 3), [(i * J + j, (i + 1) * J + j, (i + 1) * J + j + 1, i * J + j + 1) for i in range(I - 1) for j in range(J - 1)], m, True)

    def gabung(self, o, x=0.0, y=0.0, z=0.0, rz=0.0, s=1.0):
        c, n = math.cos(rz), math.sin(rz); b = len(self.v)
        self.v.extend((x + s * (c * p[0] - n * p[1]), y + s * (n * p[0] + c * p[1]), z + s * p[2]) for p in o.v)
        self.f.extend(tuple(b + i for i in f) for f in o.f); self.m.extend(o.m); self.s.extend(o.s); return self

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def mesh(self, name):
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f)
        names = list(dict.fromkeys(self.m)); idx = {n: i for i, n in enumerate(names)}
        for n in names:
            me.materials.append(mat(n))
        me.polygons.foreach_set('material_index', [idx[n] for n in self.m]); me.polygons.foreach_set('use_smooth', self.s); me.update()
        return me


# ================================================================================================= windows and doors

JW, JH = 0.9, 1.6             # nominal window opening (scaled to the actual opening)
K, G, KS, KP = 'hijaz_kayu', 'hijaz_gelap', 'hijaz_kisi', 'hijaz_kapur'

def _daun(B, x0, x1, y, z0, z1, rot=0.0, hinge=0):
    """Panelled window shutter; rot = opening angle (radians) on the left (0) or right (1) side hinge."""
    w = x1 - x0; D = Bag(); D.box(0, w, -0.02, 0.02, z0, z1, K)
    for a, b in ((0.06, 0.47), (0.53, 0.94)):
        za, zb = z0 + (z1 - z0) * a, z0 + (z1 - z0) * b
        for u0, u1, v0, v1 in ((0.05, w - 0.05, za, za + 0.05), (0.05, w - 0.05, zb - 0.05, zb), (0.05, 0.10, za, zb), (w - 0.10, w - 0.05, za, zb)):
            D.box(u0, u1, 0.018, 0.038, v0, v1, K, 'k')
    if hinge:
        D.v = [(-p[0], p[1], p[2]) for p in D.v]; D.f = [tuple(reversed(f)) for f in D.f]
        B.gabung(D, x1, y, 0, -rot)
    else:
        B.gabung(D, x0, y, 0, rot)

def _ambang(B, w, h, m=K):
    B.box(-w / 2 - 0.16, w / 2 + 0.16, -0.05, 0.045, h, h + 0.13, m, 'k')
    B.box(-w / 2 - 0.08, w / 2 + 0.08, -0.05, 0.075, -0.07, 0.0, m, 'k')

def jendela(k):
    """0 closed, 1 one leaf open, 2 lattice above and two leaves below, 3 two leaves open, 4 full lattice, 5 projecting lattice box."""
    B = Bag(); w, h = JW, JH; x = w / 2
    B.quad((-x, -0.30, 0), (x, -0.30, 0), (x, -0.30, h), (-x, -0.30, h), G); B.f[-1] = B.f[-1][::-1]
    _ambang(B, w, h)
    for a, b, c, d in ((-x, -x + 0.06, 0, h), (x - 0.06, x, 0, h), (-x, x, h - 0.06, h), (-x, x, 0, 0.05)):      # frame
        B.box(a, b, -0.17, -0.06, c, d, K)
    if k == 0:
        _daun(B, -x + 0.05, -0.005, -0.10, 0.05, h - 0.06); _daun(B, 0.005, x - 0.05, -0.10, 0.05, h - 0.06)
    elif k == 1:
        _daun(B, -x + 0.05, -0.005, -0.10, 0.05, h - 0.06); _daun(B, 0.005, x - 0.05, -0.02, 0.05, h - 0.06, 1.75, 1)
    elif k == 2:
        B.box(-x + 0.05, x - 0.05, -0.13, -0.10, h * 0.58, h - 0.05, KS); B.box(-x, x, -0.15, -0.06, h * 0.55, h * 0.59, K)
        _daun(B, -x + 0.05, -0.005, -0.10, 0.05, h * 0.55); _daun(B, 0.005, x - 0.05, -0.10, 0.05, h * 0.55)
    elif k == 3:
        _daun(B, -x + 0.05, -0.005, -0.02, 0.05, h - 0.06, 2.6, 0); _daun(B, 0.005, x - 0.05, -0.02, 0.05, h - 0.06, 2.2, 1)
        for xx in (-0.2, 0.0, 0.2):
            B.box(xx - 0.012, xx + 0.012, -0.15, -0.126, 0.05, h * 0.62, K)
        B.box(-x, x, -0.155, -0.12, h * 0.61, h * 0.645, K)
    elif k == 4:
        B.box(-x + 0.05, x - 0.05, -0.13, -0.10, 0.05, h - 0.05, KS)
        for q in (0.35, 0.68):
            B.box(-x, x, -0.15, -0.07, h * q - 0.02, h * q + 0.02, K)
        B.box(-0.02, 0.02, -0.15, -0.075, 0.0, h, K)
    else:
        d = 0.34; X = x + 0.10
        B.box(-X, X, 0.0, d, -0.06, 0.02, K, 'k'); B.box(-X + 0.03, X - 0.03, 0.0, d - 0.03, 0.02, h * 0.38, K, 'kb')
        B.box(-X + 0.05, X - 0.05, 0.0, d - 0.05, h * 0.38, h * 0.94, KS, 'kb')
        for xx in (-X + 0.03, -0.03, X - 0.09):
            B.box(xx, xx + 0.06, d - 0.08, d - 0.02, h * 0.36, h * 0.96, K)
        B.box(-X + 0.02, X - 0.02, 0.0, d - 0.01, h * 0.36, h * 0.41, K, 'k')
        B.slab([(0.0, h * 0.94), (d + 0.16, h * 0.94), (d + 0.16, h * 0.97), (0.0, h * 1.10)], -X - 0.08, X + 0.08, K)
        for xx in (-X + 0.10, X - 0.16):
            B.slab([(0.0, -0.34), (0.06, -0.34), (d - 0.06, -0.06), (0.0, -0.06)], xx, xx + 0.07, K)
    return B

def jendela_kecil(k):
    """0.5 x 0.6 m vent: wooden lintel, bars (nominal JW x JH scaled)."""
    B = Bag(); w, h = 0.5, 0.6; x = w / 2
    B.quad((x, -0.28, 0), (-x, -0.28, 0), (-x, -0.28, h), (x, -0.28, h), G)
    B.box(-x - 0.12, x + 0.12, -0.05, 0.04, h, h + 0.09, K, 'k')
    if k == 0:
        for xx in (-0.12, 0.0, 0.12):
            B.box(xx - 0.014, xx + 0.014, -0.12, -0.09, 0, h, K)
        B.box(-x, x, -0.125, -0.085, h / 2 - 0.015, h / 2 + 0.015, K)
    else:
        B.box(-x + 0.01, x - 0.01, -0.10, -0.06, 0.01, h - 0.01, K); B.box(-0.012, 0.012, -0.062, -0.05, 0.01, h - 0.01, G, 'k')
    return B

def _busur(w, zs, naik, n=8, lebih=0.0):
    """Points of a pointed arch from right to left (x, z)."""
    out = []
    for i in range(2 * n + 1):
        a = math.pi * i / (2 * n); x = (w / 2 + lebih) * math.cos(a); z = zs + (naik + lebih) * (math.sin(a) ** 0.82)
        out.append((x, z))
    return out

def pintu(k):
    """0 plain plank door 1.0 x 2.1; 1 arched portal with lime frame 1.7 x 2.9; 2 shop 2.3 x 2.5 with folding leaves; 3 terrace door."""
    B = Bag()
    if k == 0:
        w, h = 1.0, 2.1; x = w / 2; B.quad((x, -0.3, 0), (-x, -0.3, 0), (-x, -0.3, h), (x, -0.3, h), G); _ambang(B, w, h)
        _daun(B, -x + 0.04, -0.005, -0.12, 0.02, h - 0.04); _daun(B, 0.005, x - 0.04, -0.12, 0.02, h - 0.04)
        B.box(-0.65, 0.65, -0.02, 0.42, -0.22, -0.02, KP)
    elif k == 1:
        w, h = 1.7, 2.9; zs = 1.95; x = w / 2
        B.quad((x, -0.3, 0), (-x, -0.3, 0), (-x, -0.3, h), (x, -0.3, h), G)
        A = _busur(1.35, zs, 0.62); O = [(-1.12, 0.0), (-1.12, 3.30), (1.12, 3.30), (1.12, 0.0)]
        inner = [(0.675, 0.0)] + A + [(-0.675, 0.0)]; n = len(inner)      # lime field around the arch
        sis = []
        for i, (a, z) in enumerate(inner):
            if i == 0: o = (1.12, 0.0)
            elif i == n - 1: o = (-1.12, 0.0)
            else:
                th = math.pi * (i - 1) / (n - 3); o = (1.12 * max(-1, min(1, 1.35 * math.cos(th))), zs + (3.30 - zs) * min(1.0, 1.35 * math.sin(th)))
            sis.append(o)
        for i in range(n - 1):
            a, b, c, d = inner[i], inner[i + 1], sis[i + 1], sis[i]
            B.quad((a[0], 0.07, a[1]), (d[0], 0.07, d[1]), (c[0], 0.07, c[1]), (b[0], 0.07, b[1]), KP)
            B.f[-1] = B.f[-1][::-1] if False else B.f[-1]
            B.quad((a[0], 0.07, a[1]), (b[0], 0.07, b[1]), (b[0], -0.16, b[1]), (a[0], -0.16, a[1]), KP)
        B.box(-1.12, 1.12, -0.02, 0.10, 3.30, 3.46, KP, 'k'); B.box(-1.20, 1.20, -0.02, 0.16, 3.46, 3.56, KP, 'k')
        for s in (-1, 1):
            B.box(min(s * 1.12, s * 1.02), max(s * 1.12, s * 1.02), 0.0, 0.12, 0.0, 3.30, KP, 'k')
        _daun(B, -0.70, -0.005, -0.14, 0.0, 2.02); _daun(B, 0.005, 0.70, -0.14, 0.0, 2.02)
        B.box(-0.72, 0.72, -0.19, -0.10, 2.02, 2.12, K); B.box(-0.70, 0.70, -0.17, -0.15, 2.12, 2.70, KS)
        for i in range(3):
            B.box(-1.25 + 0.12 * i, 1.25 - 0.12 * i, -0.02, 0.85 - 0.26 * i, -0.55 + 0.17 * i, -0.38 + 0.17 * i, KP)
    elif k == 2:
        w, h = 2.3, 2.5; x = w / 2
        B.quad((x, -1.2, 0), (-x, -1.2, 0), (-x, -1.2, h), (x, -1.2, h), G)
        for s in (-1, 1):
            B.quad((s * x, -1.2, 0), (s * x, 0, 0), (s * x, 0, h), (s * x, -1.2, h), G)
        B.quad((-x, -1.2, h), (-x, 0, h), (x, 0, h), (x, -1.2, h), G); B.quad((-x, 0, 0.0), (-x, -1.2, 0.0), (x, -1.2, 0.0), (x, 0, 0.0), G)
        B.box(-x - 0.2, x + 0.2, -0.05, 0.05, h, h + 0.2, K, 'k'); B.box(-x, x, -0.62, 0.28, 0.0, 0.62, K, 'b')          # shop bench
        rng = random.Random(5)
        for i in range(7):                                                                                            # merchandise
            q = -0.95 + 0.31 * i; r = rng.uniform(0.10, 0.15); B.lathe([(r, 0.62), (r * 1.15, 0.72), (r * 0.8, 0.80 + rng.uniform(0, 0.08)), (0.02, 0.88)], 8, 'hijaz_goni', q, rng.uniform(-0.35, 0.05))
        B.slab([(0.02, h - 0.02), (0.04, h + 0.03), (1.05, h - 0.22), (1.03, h - 0.27)][::-1], -x, x, K)                 # upper leaf propped up
        for s in (-1, 1):
            B.tube((s * (x - 0.1), 0.02, 1.75), (s * (x - 0.1), 0.98, h - 0.27), 0.025, 0.025, 5, K)
    else:
        w, h = 0.9, 1.9; x = w / 2; B.quad((x, -0.2, 0), (-x, -0.2, 0), (-x, -0.2, h), (x, -0.2, h), G)
        B.box(-x - 0.1, x + 0.1, -0.05, 0.04, h, h + 0.10, K, 'k'); _daun(B, -x + 0.03, x - 0.03, -0.05, 0.0, h - 0.02, 0.9, 0)
    return B


# ================================================================================================= rawashin

RW, RT, RD = 2.6, 3.1, 0.5    # nominal width, height, projection (greybox.hijaz.house_boxes: 2.4-2.8 x 3.1 x 0.5)

def rawashin(var, puncak, naik=3.7):
    """One-storey rawashin. var 0-3 = design; top: crown or canopy; otherwise the body continues to the storey above."""
    B = Bag(); X = RW / 2; D = RD; nb = (4, 3, 4, 5)[var]
    # supports (stepped corbels) and floor
    for i in range(nb if var != 3 else 3):
        x = -X + 0.16 + (RW - 0.32) * i / ((nb if var != 3 else 3) - 1)
        B.slab([(0.0, -0.46), (0.07, -0.46), (0.13, -0.32), (0.24, -0.27), (0.28, -0.12), (D - 0.04, -0.06), (D - 0.02, 0.0), (0.0, 0.0)], x - 0.055, x + 0.055, K)
    B.box(-X - 0.05, X + 0.05, 0.0, D + 0.07, 0.0, 0.07, K, 'k'); B.box(-X - 0.02, X + 0.02, 0.0, D + 0.035, 0.07, 0.15, K, 'kb')
    # body: core behind the panels, lower panel, lattice, upper panel
    zt = 2.72; B.box(-X + 0.05, X - 0.05, 0.0, D - 0.07, 0.15, zt, KS, 'kbt')
    B.box(-X + 0.03, X - 0.03, 0.0, D - 0.035, 0.15, 0.98, K, 'kbt')
    w = RW / nb
    for i in range(nb):
        a, b = -X + w * i + 0.10, -X + w * (i + 1) - 0.10; y = D - 0.035
        for (u0, u1, v0, v1) in ((a, b, 0.27, 0.32), (a, b, 0.84, 0.89), (a, a + 0.05, 0.32, 0.84), (b - 0.05, b, 0.32, 0.84)):
            B.box(u0, u1, y, y + 0.022, v0, v1, K, 'k')
        if var in (0, 2):                                                             # upper panel with small arches
            c = (a + b) / 2; h = (b - a) / 2
            pts = [(b, 2.30), (b, 2.66), (a, 2.66), (a, 2.30)] + [(c - h * math.cos(math.pi * j / 6) * 0.98, 2.30 + 0.24 * math.sin(math.pi * j / 6)) for j in range(1, 6)]
            B.plat(pts, y - 0.02, y + 0.015, K)
    for i in range(nb + 1):                                                           # upright posts
        x = min(max(-X + w * i, -X + 0.045), X - 0.045); B.box(x - 0.045, x + 0.045, D - 0.09, D, 0.15, zt, K, 'bt')
    for s in (-1, 1):                                                                # sides
        for y0 in (0.0, D - 0.09):
            B.box(min(s * (X - 0.05), s * X), max(s * (X - 0.05), s * X), y0, y0 + 0.09, 0.15, zt, K, 'bt')
    rel = (0.98, 1.64, 2.27) if var != 1 else (0.98, 2.27)
    for z in rel:
        B.box(-X, X, 0.0, D + 0.015, z - 0.035, z + 0.035, K, 'k')
    # lattice leaves propped up or slid aside
    if var == 1:
        for i in (0, 2):
            a, b = -X + w * i + 0.06, -X + w * (i + 1) - 0.06
            B.slab([(D - 0.02, 2.22), (D + 0.34, 1.72), (D + 0.36, 1.75), (D, 2.25)][::-1], a, b, K)
            B.box(a, b, D - 0.10, D - 0.066, 1.02, 2.22, G, 'bt')
    elif var == 2:
        a, b = -X + w + 0.05, -X + 2 * w - 0.05; B.box(a, b, D - 0.10, D - 0.064, 1.03, 1.60, G, 'bt')
    elif var == 3:                                                                   # small lattice box in the middle
        B.box(-0.42, 0.42, D - 0.05, D + 0.22, 1.02, 2.22, KS, 'k')
        for x in (-0.42, 0.36):
            B.box(x, x + 0.06, D + 0.15, D + 0.24, 0.98, 2.27, K)
        B.box(-0.47, 0.47, D - 0.02, D + 0.28, 0.94, 1.02, K, 'k'); B.box(-0.50, 0.50, D - 0.02, D + 0.32, 2.22, 2.29, K, 'k')
    # cornice
    B.box(-X - 0.03, X + 0.03, 0.0, D + 0.05, zt, zt + 0.09, K, 'k'); B.box(-X - 0.09, X + 0.09, 0.0, D + 0.12, zt + 0.09, zt + 0.17, K, 'k')
    zc = zt + 0.17
    if not puncak:                                                                    # neck up to the floor of the next rawashin
        B.box(-X + 0.08, X - 0.08, 0.0, D - 0.10, zc, naik - 0.46, K, 'kbt')
        for i in range(nb):
            a, b = -X + 0.08 + (RW - 0.16) * i / nb + 0.06, -X + 0.08 + (RW - 0.16) * (i + 1) / nb - 0.06
            B.box(a, b, D - 0.10, D - 0.08, zc + 0.06, naik - 0.50, K, 'k')
    elif var in (0, 3):                                                              # carved plank crown (scalloped outline)
        n = 36; H = (0.36, 0.30)[var == 3]
        top = [(X + 0.06 - (RW + 0.12) * i / n, zc + 0.10 + H * (0.35 + 0.65 * (1 - abs(2 * i / n - 1)) ** 1.3) * (0.80 + 0.20 * abs(math.cos(TAU * i / 9)))) for i in range(n + 1)]
        B.plat([(-X - 0.06, zc), (X + 0.06, zc)][::-1] + top[::-1][::-1], D + 0.02, D + 0.06, K)
        B.slab([(0.0, zc), (D + 0.02, zc), (D + 0.02, zc + 0.05), (0.0, zc + 0.30)], -X - 0.06, X + 0.06, K)
    else:                                                                             # sloping canopy with a hanging valance
        P = D + (0.62, 0.50)[var == 2]
        B.slab([(0.0, zc + 0.26), (P, zc - 0.02), (P, zc + 0.03), (0.0, zc + 0.33)], -X - 0.24, X + 0.24, K)
        n = 13
        for i in range(n):
            x = -X - 0.22 + (RW + 0.44) * (i + 0.5) / n; h = 0.16
            B.plat([(x - 0.10, zc + 0.02), (x - 0.10, zc - h * 0.6), (x, zc - h), (x + 0.10, zc - h * 0.6), (x + 0.10, zc + 0.02)][::-1], P - 0.03, P - 0.005, K)
        for x in (-X + 0.08, X - 0.08):
            B.slab([(D - 0.02, zc - 0.40), (D + 0.05, zc - 0.40), (P - 0.10, zc - 0.03), (D - 0.02, zc - 0.03)], x - 0.03, x + 0.03, K)
    return B

def rawashin_jauh(puncak, naik=3.7):
    """Simple rawashin for 300-800 m: body, lattice band, cornice."""
    B = Bag(); X = RW / 2; D = RD
    B.box(-X - 0.05, X + 0.05, 0.0, D + 0.07, -0.06, 0.14, K, 'k'); B.box(-X, X, 0.0, D, 0.14, 0.98, K, 'kbt')
    B.box(-X + 0.04, X - 0.04, 0.0, D - 0.06, 0.98, 2.30, KS, 'kbt'); B.box(-X, X, 0.0, D, 2.30, 2.74, K, 'kt')
    for i in range(1, 4):
        B.box(-X + RW * i / 4 - 0.05, -X + RW * i / 4 + 0.05, D - 0.06, D, 0.98, 2.30, K, 'kbt')
    B.box(-X - 0.10, X + 0.10, 0.0, D + 0.14, 2.74, 2.90, K, 'k')
    if puncak:
        B.slab([(0.0, 2.90), (D + 0.45, 2.90), (D + 0.45, 2.95), (0.0, 3.22)], -X - 0.2, X + 0.2, K)
    else:
        B.box(-X + 0.08, X - 0.08, 0.0, D - 0.08, 2.90, naik - 0.06, K, 'kbt')
    return B


# ================================================================================================= parapet lattice, dome, finial

PW, PH = 1.2, 1.1             # nominal lattice panel

def kisi_bata(k):
    """See-through brick lattice panel (1880 photo): brick strips behind, lime lines in front; 0 diamonds, 1 zigzag, 2 tilted squares."""
    B = Bag(); w, h, t = PW / 2, PH, 0.05
    def batang(p, q, r, y0, y1, m):
        (x0, z0), (x1, z1) = p, q; L = math.hypot(x1 - x0, z1 - z0) or 1; nx, nz = -(z1 - z0) / L * r, (x1 - x0) / L * r
        B.plat([(x0 - nx, z0 - nz), (x1 - nx, z1 - nz), (x1 + nx, z1 + nz), (x0 + nx, z0 + nz)][::-1], y0, y1, m)
    def garis(sl, c):
        """Segment of the line z = sl * x + c inside the panel."""
        P = []
        for x in (-w, w):
            z = sl * x + c
            if 0 <= z <= h: P.append((x, z))
        for z in (0, h):
            x = (z - c) / sl
            if -w < x < w: P.append((x, z))
        return sorted(P)[:1] + sorted(P)[-1:] if len(P) >= 2 else None
    if k in (0, 2):
        sl = 1.0 if k == 0 else 1.55; d = 0.30 if k == 0 else 0.40
        for s in (sl, -sl):
            c = -2.4
            while c < 3.4:
                g = garis(s, c + (0.0 if s > 0 else 0.55))
                if g and math.hypot(g[0][0] - g[1][0], g[0][1] - g[1][1]) > 0.08:
                    batang(*g, 0.055, -t, t * 0.4, 'hijaz_bata'); batang(*g, 0.020, t * 0.4, t, KP)
                c += d
    else:
        n = 4
        for j in range(-1, 5):
            z = j * 0.27
            for i in range(n):
                a = -w + PW * i / n; b = -w + PW * (i + 1) / n; up = i % 2 == 0
                p = (a, z + (0.0 if up else 0.27)); q = (b, z + (0.27 if up else 0.0))
                if min(p[1], q[1]) >= -0.01 and max(p[1], q[1]) <= h + 0.01:
                    batang(p, q, 0.060, -t, t * 0.4, 'hijaz_bata'); batang(p, q, 0.022, t * 0.4, t, KP)
        B.box(-0.03, 0.03, -t, t * 0.6, 0, h, 'hijaz_bata')
    return B

def kubah(k):
    """Small plaster dome of radius 1 on a low drum."""
    B = Bag(); n = 24; hh = (0.95, 0.78)[k]; z0 = 0.22
    prof = [(1.06, 0.0), (1.06, z0 - 0.04), (1.0, z0)] + [(math.cos(a) * 1.0, z0 + hh * math.sin(a) ** (0.95 if k else 1.0)) for a in [math.pi / 2 * i / 9 for i in range(1, 9)]] + [(0.05, z0 + hh)]
    B.lathe(prof, n, KP); B.lathe([(0.05, z0 + hh - 0.01), (0.09, z0 + hh + 0.07), (0.03, z0 + hh + 0.13), (0.05, z0 + hh + 0.19), (0.008, z0 + hh + 0.32)], 6, KP)
    return B

def pasak():
    """Parapet corner pinnacle with a small dome (1880 photo, large houses)."""
    B = Bag(); B.box(-0.17, 0.17, -0.17, 0.17, 0, 0.42, KP, 'b'); B.box(-0.23, 0.23, -0.23, 0.23, 0.42, 0.50, KP)
    B.lathe([(0.15, 0.50), (0.17, 0.58), (0.10, 0.72), (0.02, 0.80), (0.012, 0.92)], 8, KP); return B


# ================================================================================================= roof and alley clutter

def _dari_early(kind):
    """An early_parts prototype as a Bag (same geometry and materials)."""
    from detail import early_parts as EP
    P = EP.BUILDERS[kind](); B = Bag()
    B.v = [tuple(map(float, p)) for p in P.V]; B.f = [tuple(f) for f in P.F]; B.m = list(P.FM); B.s = list(P.FS)
    return B

def tenda(k):
    """Shop awning on a wall: sagging cloth or mat, two poles, 3.2 x 1.7 m; origin on the wall at ground level."""
    B = Bag(); rng = random.Random(40 + k); w = 1.6; d = (1.7, 1.45)[k % 2]
    x = np.linspace(-w, w, 8); y = np.linspace(0.02, d, 5); X, Y = np.meshgrid(x, y, indexing='ij'); q = Y / d
    Z = 2.95 - 0.62 * q - 0.13 * np.sin(math.pi * q) * (1 - 0.5 * np.abs(np.cos(X * 2.2))) + 0.03 * np.sin(4 * X + k)
    B.kain(np.stack([X, Y, Z], -1), 'hijaz_tenda' if k < 2 else 'early_tikar')
    C = np.stack([np.stack([x, np.full(8, d), Z[:, -1]], -1), np.stack([x, np.full(8, d + 0.03), Z[:, -1] - 0.22 - 0.03 * np.sin(6 * x)], -1)], 1); B.kain(C, 'hijaz_tenda' if k < 2 else 'early_tikar')
    for s in (-1, 1):
        B.tube((s * (w - 0.08), d - 0.04, -0.1), (s * (w - 0.08) + rng.uniform(-0.04, 0.04), d - 0.04, 2.36), 0.04, 0.03, 6, K)
    B.tube((-w, d - 0.02, 2.33), (w, d - 0.02, 2.33), 0.03, 0.03, 5, K); return B

def karung():
    B = Bag(); rng = random.Random(51)
    for x, y, z, r in ((-0.62, 0.0, 0, 0), (0.0, 0.05, 0, 0.2), (0.60, -0.03, 0, -0.1), (-0.30, 0.02, 0.42, 0.1), (0.34, 0.0, 0.42, -0.2), (1.15, 0.15, 0, 1.2)):
        q = Bag(); s = rng.uniform(0.9, 1.1)
        q.lathe([(0.20, 0.0), (0.31, 0.06), (0.34, 0.22), (0.29, 0.38), (0.16, 0.45), (0.06, 0.47)], 9, 'hijaz_goni', sy=0.72); B.gabung(q, x, y, z, r, s)
    return B

def gerobak():
    """Two-wheeled goods cart, handles resting on the ground."""
    B = Bag()
    B.box(-0.55, 0.55, -0.95, 0.95, 0.62, 0.70, K)
    for s in (-1, 1):
        B.box(s * 0.55 - 0.02, s * 0.55 + 0.02, -0.95, 0.95, 0.70, 0.98, K); B.tube((s * 0.42, 0.9, 0.62), (s * 0.36, 2.25, 0.08), 0.035, 0.03, 5, K)
        n = 14; R = 0.52; pts = [(R * math.cos(TAU * i / n), R * math.sin(TAU * i / n)) for i in range(n)]
        for i in range(n):
            (a, b), (c, d) = pts[i], pts[(i + 1) % n]; B.tube((s * 0.68, a, 0.52 + b), (s * 0.68, c, 0.52 + d), 0.035, 0.035, 4, K)
        for i in range(0, n, 2):
            B.tube((s * 0.68, 0, 0.52), (s * 0.68, pts[i][0], 0.52 + pts[i][1]), 0.022, 0.022, 4, K)
    B.tube((-0.74, 0, 0.52), (0.74, 0, 0.52), 0.05, 0.05, 6, K)
    q = karung(); B.gabung(q, 0.0, -0.1, 0.70, 1.57, 0.8); return B

def peti():
    B = Bag(); rng = random.Random(61)
    for x, y, z, w, h in ((-0.45, 0, 0, 0.62, 0.45), (0.32, 0.05, 0, 0.7, 0.5), (-0.36, 0.02, 0.45, 0.55, 0.38)):
        q = Bag(); q.box(-w / 2, w / 2, -0.25, 0.25, 0, h, K)
        for zz in (0.02, h - 0.08): q.box(-w / 2 - 0.015, w / 2 + 0.015, -0.265, 0.265, zz, zz + 0.06, K)
        B.gabung(q, x, y, z, rng.uniform(-0.15, 0.15))
    for i in range(3): B.lathe([(0.17, 0), (0.22, 0.05), (0.25, 0.28), (0.20, 0.34), (0.03, 0.40)], 9, 'hijaz_goni', 0.95 + 0.1 * i, 0.5 * i - 0.35)
    return B

def jemuran_panjang():
    """5 m clothes line with six pieces of cloth."""
    B = _dari_early('jemuran'); o = _dari_early('jemuran'); return B.gabung(o, 3.45, 0.05, 0.0, 0.06)

def deret_gentong():
    B = Bag(); q = _dari_early('kendi_b')
    for i, (x, y, s) in enumerate(((-0.75, 0, 1.25), (-0.1, 0.05, 1.05), (0.45, -0.04, 1.3), (1.05, 0.03, 0.95), (0.2, 0.55, 1.1))):
        B.gabung(q, x, y, 0.0, i * 1.1, s)
    return B

def dipan():
    """Rope bed for sleeping on the roof, sometimes with a cloth cover."""
    B = Bag()
    for x in (-0.95, 0.95):
        for y in (-0.42, 0.42): B.tube((x, y, 0), (x, y, 0.52), 0.035, 0.03, 5, K)
    for y in (-0.42, 0.42): B.tube((-1.0, y, 0.42), (1.0, y, 0.42), 0.03, 0.03, 5, K)
    for x in (-0.95, 0.95): B.tube((x, -0.45, 0.42), (x, 0.45, 0.42), 0.03, 0.03, 5, K)
    x = np.linspace(-0.92, 0.92, 6); y = np.linspace(-0.40, 0.40, 4); X, Y = np.meshgrid(x, y, indexing='ij')
    B.kain(np.stack([X, Y, 0.45 - 0.05 * np.cos(X * 1.6) * np.cos(Y * 3)], -1), 'hijaz_tenda'); return B

def tumpuk_kayu():
    """Building timber laid flat: a stack of long beams."""
    B = Bag(); rng = random.Random(71)
    for i in range(9):
        z = 0.06 + 0.11 * (i // 4); y = -0.24 + 0.15 * (i % 4) + rng.uniform(-0.03, 0.03); a = rng.uniform(-0.07, 0.07); L = rng.uniform(1.0, 1.7)
        B.tube((-L * math.cos(a), y - L * math.sin(a), z), (L * math.cos(a), y + L * math.sin(a), z + 0.02), 0.06, 0.05, 5, K)
    return B


EARLY = ('naungan', 'naungan_b', 'naungan_kain', 'jemuran', 'tikar0', 'tikar1', 'kurma_jemur', 'kayu_bakar', 'tannur', 'gentong', 'lubang', 'tangga',
         'tumpuk_bata', 'balok', 'keranjang')
PEMBUAT = {}
for _k in range(6): PEMBUAT[f'jendela{_k}'] = lambda k=_k: jendela(k)
for _k in range(2):
    PEMBUAT[f'jkecil{_k}'] = lambda k=_k: jendela_kecil(k)
    PEMBUAT[f'kubah{_k}'] = lambda k=_k: kubah(k)
    PEMBUAT[f'rawjauh{_k}'] = lambda k=_k: rawashin_jauh(bool(k))
for _k in range(4):
    PEMBUAT[f'pintu{_k}'] = lambda k=_k: pintu(k)
    PEMBUAT[f'raw{_k}_0'] = lambda k=_k: rawashin(k, False)
    PEMBUAT[f'raw{_k}_1'] = lambda k=_k: rawashin(k, True)
for _k in range(3):
    PEMBUAT[f'panel{_k}'] = lambda k=_k: kisi_bata(k)
    PEMBUAT[f'tenda{_k}'] = lambda k=_k: tenda(k)
for _k in EARLY: PEMBUAT[_k] = lambda k=_k: _dari_early(k)
PEMBUAT.update(pasak=pasak, karung=karung, gerobak=gerobak, peti=peti, jemuran_panjang=jemuran_panjang, deret_gentong=deret_gentong, dipan=dipan, tumpuk_kayu=tumpuk_kayu)


class Purwa:
    """Prototypes in the 'hijaz_purwa' collection (not linked to the scene), built on first use; index = order of names."""

    def __init__(self):
        old = bpy.data.collections.get('hijaz_purwa')
        if old:
            bpy.data.collections.remove(old)
        self.coll = bpy.data.collections.new('hijaz_purwa'); self.id, self.tri = {}, {}

    def get(self, name):
        i = self.id.get(name)
        if i is None:
            i = self.id[name] = len(self.id); B = PEMBUAT[name](); self.tri[name] = B.tris()
            ob = bpy.data.objects.new(f'hj_{i:03d}_{name}', B.mesh(f'hj_{i:03d}_{name}')); self.coll.objects.link(ob)
            if name in ('balok', 'kayu_bakar'): ob['serat'] = (1.0, 0.0, 0.0)
            elif name in ('naungan', 'naungan_b'): ob['serat'] = (0.0, 1.0, 0.0)
        return i

    def group(self):
        """Node group 'hijaz_sebar': points (pid, rz, scl, col_var) -> instance of prototype number pid."""
        ng = bpy.data.node_groups.new('hijaz_sebar', 'GeometryNodeTree')
        ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        N, Lk = ng.nodes, ng.links; gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
        def attr(name, typ):
            a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = typ; a.inputs['Name'].default_value = name; return a.outputs['Attribute']
        ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'; ci.inputs['Collection'].default_value = self.coll
        ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
        m2p = N.new('GeometryNodeMeshToPoints'); Lk.new(gi.outputs[0], m2p.inputs['Mesh'])
        iop = N.new('GeometryNodeInstanceOnPoints'); Lk.new(m2p.outputs['Points'], iop.inputs['Points']); Lk.new(ci.outputs[0], iop.inputs['Instance'])
        iop.inputs['Pick Instance'].default_value = True; Lk.new(attr('pid', 'INT'), iop.inputs['Instance Index'])
        cx = N.new('ShaderNodeCombineXYZ'); Lk.new(attr('rz', 'FLOAT'), cx.inputs[2])
        e2r = N.new('FunctionNodeEulerToRotation'); Lk.new(cx.outputs[0], e2r.inputs[0]); Lk.new(e2r.outputs[0], iop.inputs['Rotation'])
        Lk.new(attr('scl', 'FLOAT_VECTOR'), iop.inputs['Scale']); Lk.new(iop.outputs['Instances'], go.inputs[0])
        return ng


def titik(name, pts, ng, coll, loc):
    """Scatter point object. pts = [(x, y, z, rz, sx, sy, sz, pid, col_var)] in world coordinates."""
    A = np.asarray(pts, float); me = bpy.data.meshes.new(name); me.vertices.add(len(A))
    me.vertices.foreach_set('co', (A[:, :3] - np.asarray(loc)).astype(np.float32).ravel()); at = me.attributes
    at.new('pid', 'INT', 'POINT').data.foreach_set('value', A[:, 7].astype(np.int32))
    at.new('rz', 'FLOAT', 'POINT').data.foreach_set('value', A[:, 3].astype(np.float32))
    at.new('col_var', 'FLOAT', 'POINT').data.foreach_set('value', A[:, 8].astype(np.float32))
    at.new('scl', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', A[:, 4:7].astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me); ob.location = loc; coll.objects.link(ob)
    ob.modifiers.new('sebar', 'NODES').node_group = ng
    return ob
