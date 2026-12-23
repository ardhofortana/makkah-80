"""Ka'bah detail (stage 5): building, door, Hijr, roof, mizab, and Maqam at final quality for the whole film (0-80 s).

Replaces source/greybox/kaaba.py when 'kaaba' is named in --detail. All grey-box states and timings stay
(plan(), height(), T_ZUBAIR, T_HAJJAJ are reused from greybox.kaaba; other modules still import greybox.kaaba).

Quraysh (0 -> 12.6 s, BRIEF 3; NOT changed since stage 4 because act 1 is already rendered): 8.73 m high, plastered
walls, projecting foundation, flat roof, one teak door in the NE (sill 1.94 m), timber mizab, Hajar Aswad without silver.
Ibn al-Zubayr (12.6 -> 18.3 s, close shot at 33 m, 1 4K px = 8-9 mm): real stonework in perimeter coordinates
(s, y, z): courses of varying height, long blocks, staggered joints, corner stones folding round the corners, the face of
each block a sculpted grid (chips, worn edges), gypsum mortar behind the joints. Max projection MUKA_MAKS = 2.4 cm. Two
teak doors at ground level in the NE and SW with lintel beams. The NW end (3.1 m longer) consists of one 'drawer' object
per course: each course slides out as soon as the hem of the white cloth passes it (done at 13.5) and from 18.3 goes back
in, 5 cm behind the red cloth. The schedule is read from the cloth simulation in detail.kiswah (_kain_ujung), not from
copied numbers. The part above Z_BELAH, with roof and mizab, RISES (Z location) 12.6 -> 13.6, it is not stretched, so the
stones do not elongate; its top height equals the Z scale of the grey-box.
Al-Hajjaj to today (18.3 s ->): 13.1 m, today's plan. Real blocks only in the bands that can be seen (wall foot and
around the NE door); the rest is mortar surface behind the kiswah. Marble roof, moulded parapet, kiswah binding beams
with rings, stair hatch, shadharwan with rings on three sides (not the Hijr side). Transition at 18.3: roof tiles are
laid one by one over clay (18.3 -> 19.7) and the shadharwan rises from the ground (18.3 -> 18.9).
NE door: iron-studded teak (18.3) -> gilded silver (T_PINTU_LOGAM) -> gold (T_PINTU_EMAS); purely geometric ornament.
Hajar Aswad from 12.6: abstract dark stone inside an oval silver frame at the east corner. Gold mizab from 18.3.
Hijr: stone (0 -> 23; both ends sink as the NW wall extends and rise again after that wall retreats), panelled marble with rounded top and
marble floor (23 ->).
Maqam: stone block on a slab (0 -> 30.5), building owned by the courtyard module (30.5 -> 56), brass-and-glass enclosure (56 ->).
The Ka'bah, Hijr, and Maqam never enter physika and have no collision modifiers (rule 13).
"""
import math, random
import bpy, bmesh
import numpy as np
from lib import era, geo, osm
from lib.coords import CUBIT
from lib.mats import M
from greybox import kaaba as gk
from detail.materials import _T

NAME = 'kaaba'
plan, height = gk.plan, gk.height                 # same interface as the grey-box
H_QURAISY, H_NOW, T_ZUBAIR, T_HAJJAJ, EXT = gk.H_QURAISY, gk.H_NOW, gk.T_ZUBAIR, gk.T_HAJJAJ, gk.EXT
TQ = T_ZUBAIR + 0.6                               # 12.6: Quraysh -> Ibn al-Zubayr
TH = T_HAJJAJ + 0.8                               # 18.3: Ibn al-Zubayr -> today

# --- Quraysh dimensions (meters; also used by detail/kiswah.py) ---
Z_ROOF = 8.28            # roof surface
Z_COPE = 8.55            # base of the teak cornice (the top edge of the kiswah cloth is tucked under it)
COPE_OUT = 0.16          # cornice projection from the wall face
PARAPET_T = 0.42         # thickness of the roof parapet
PLINTH_H = 0.36          # foundation stone course
DOOR_Q = dict(u=0.82, w=1.9, z0=1.94, h=2.9, fr=0.16, proud=0.10)   # Quraysh door (u as in the grey-box)
ASWAD_Z = 1.30           # centre of the Hajar Aswad above the floor
MIZAB = dict(u=0.5, w=0.26, h=0.23, z0=8.22, out=2.0, inn=0.58, tilt=4.0)
T_HIJR_MARMER = 23.0     # Hijr wall faced with marble (Abbasid period, BRIEF 7: marble 709 ->)
# --- Ibn al-Zubayr ---
Z_ROOF_Z = 12.85
CORE_IN = 0.32           # wall core (mortar) behind the stone face
DOOR_Z = dict(w=1.9, z0=0.05, h=11 * CUBIT, fr=0.17)
BALOK_H = 0.36           # timber lintel beam above the door
Z_BELAH = 8.2            # joint between the lower part (static) and the upper part that rises 12.6 -> 13.6
# --- al-Hajjaj to today (also used by detail/kiswah.py where needed) ---
Z_ROOF_N = 12.50         # roof surface; parapet up to H_NOW
PARAPET_N = 0.42
# The outer envelope of the door is the same in every era: x +-(w/2 + fr + 0.07), z from z0 - 0.10 to z0 + tinggi (height), projecting
# proud + 0.05.
# Sill 1.94 m (al-Hajjaj, 4 cubits); today's gold leaf starts at 2.22 m. h = leaf height.
DOOR_N = dict(u=0.82, w=1.9, z0=1.94, h=3.10, fr=0.20, tinggi=3.60, proud=0.12)
T_PINTU_LOGAM, T_PINTU_EMAS = 30.75, 58.5   # teak -> gilded silver (behind the curtain, fully closed from 30.6) -> gold (1979 in BRIEF 2)


# ---------------------------------------------------------------- basic geometry

class Buf:
    """Mesh container (vertices, faces, material indices) so that many parts become one object."""
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def add(self, verts, faces, mi=0):
        o = len(self.v)
        self.v += [tuple(p) for p in verts]
        self.f += [tuple(i + o for i in f) for f in faces]
        self.m += [mi] * len(faces)

    def obj(self, name, mats, coll, origin=(0.0, 0.0, 0.0), smooth=False, recalc=False):
        ox, oy, oz = origin
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x - ox, y - oy, z - oz) for x, y, z in self.v], [], self.f)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.m)
        if recalc:
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me); bm.free()
        me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
        me.update()
        ob = bpy.data.objects.new(name, me); ob.location = origin
        coll.objects.link(ob)
        return ob


def walls(poly):
    """For a clockwise ring: list of (a, b, length, unit t, outward n)."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        L = math.dist(a, b); t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        out.append((a, b, L, t, (-t[1], t[0])))
    return out


def offset(poly, d):
    """Convex polygon offset outward by d (d < 0 inward), sharp corners (miter)."""
    W = walls(poly); out = []
    for i in range(len(poly)):
        n1, n2 = W[i - 1][4], W[i][4]
        k = d / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((poly[i][0] + (n1[0] + n2[0]) * k, poly[i][1] + (n1[1] + n2[1]) * k))
    return out


def ring_prism(buf, outer, inner, z0, z1, mi=0):
    """Thick ring between two polygons (same number of points), from z0 to z1."""
    n = len(outer)
    vs = [(*p, z0) for p in outer] + [(*p, z1) for p in outer] + [(*p, z0) for p in inner] + [(*p, z1) for p in inner]
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [(i, n + i, n + j, j), (2 * n + j, 2 * n + i, 3 * n + i, 3 * n + j),
              (n + i, 3 * n + i, 3 * n + j, n + j), (i, j, 2 * n + j, 2 * n + i)]
    buf.add(vs, f, mi)


def prism(buf, poly, z0, z1, mi=0, top=True, bottom=True):
    n = len(poly)
    vs = [(*p, z0) for p in poly] + [(*p, z1) for p in poly]
    f = [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]      # clockwise ring -> outward normals
    if top: f.append(tuple(n + i for i in reversed(range(n))))
    if bottom: f.append(tuple(range(n)))
    buf.add(vs, f, mi)


def wall_pt(a, t, n, x, y, z):
    """Point in the wall's local coordinates: x along the wall, y outward, z up."""
    return (a[0] + t[0] * x + n[0] * y, a[1] + t[1] * x + n[1] * y, z)


def box_local(buf, a, t, n, x0, x1, y0, y1, z0, z1, mi=0):
    P = lambda x, y, z: wall_pt(a, t, n, x, y, z)
    vs = [P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0),
          P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)]
    buf.add(vs, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mi)


def block(buf, a, t, n, x0, x1, z0, z1, depth, prot, ch, tilt=(0.0, 0.0), bulge=0.0, mi=0):
    """Stone block with chiselled edges: the front face projects prot from the wall face, the front edge is chamfered by ch,
    slightly tilted and convex (bulge). Closed shell (normals recalculated in Buf.obj)."""
    xc, zc = (x0 + x1) / 2, (z0 + z1) / 2
    fy = lambda x, z: prot + tilt[0] * (x - xc) + tilt[1] * (z - zc)
    P = lambda x, y, z: wall_pt(a, t, n, x, y, z)
    q = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    c = min(ch, (x1 - x0) * 0.3, (z1 - z0) * 0.3)
    qi = [(x0 + c, z0 + c), (x1 - c, z0 + c), (x1 - c, z1 - c), (x0 + c, z1 - c)]
    vs = [P(x, -depth, z) for x, z in q]                       # 0-3 back
    vs += [P(x, fy(x, z) - c, z) for x, z in q]                # 4-7 edge ring
    vs += [P(x, fy(x, z), z) for x, z in qi]                   # 8-11 front face
    vs.append(P(xc, fy(xc, zc) + bulge, zc))                   # 12 centre
    f = [(0, 1, 2, 3)]                                                   # face order: outward normals
    f += [(i, 4 + i, 4 + (i + 1) % 4, (i + 1) % 4) for i in range(4)]
    f += [(4 + i, 8 + i, 8 + (i + 1) % 4, 4 + (i + 1) % 4) for i in range(4)]
    f += [(8 + (i + 1) % 4, 8 + i, 12) for i in range(4)]
    buf.add(vs, f, mi)


def courses_between(rng, z0, z1, hmin, hmax):
    """Split [z0, z1] into courses hmin..hmax high (random, the total fits exactly)."""
    k = max(1, round((z1 - z0) / ((hmin + hmax) / 2)))
    w = [rng.uniform(0.8, 1.2) for _ in range(k)]; s = sum(w)
    out, z = [], z0
    for x in w:
        h = (z1 - z0) * x / s; out.append((z, z + h)); z += h
    out[-1] = (out[-1][0], z1)
    return out


def split_course(rng, L, lmin, lmax, breaks, x_start=0.0):
    """Joint positions of one course along wall [x_start, L]; points in `breaks` must be joints."""
    br = sorted(b for b in breaks if x_start + 0.05 < b < L - 0.05)
    xs = [x_start]; x = x_start
    while x < L - 1e-6:
        nx = x + rng.uniform(lmin, lmax)
        nb = next((b for b in br if b > x + 1e-6), None)
        if nb is not None and nb < nx + lmin * 0.5:
            nx = nb
        if L - nx < lmin * 0.6:
            nx = L
        xs.append(min(nx, L)); x = xs[-1]
    return xs


def masonry(buf, poly, courses, rng, doors=(), lmin=0.55, lmax=1.25, depth=0.34, prot=(0.0, 0.025), ch=(0.018, 0.035),
            gap=0.012, mats=(0, 0, 0, 0, 0, 0, 1), lintel_ext=0.45, z_skip=None):
    """Masonry on the outer face of all four walls. doors: [(wall index, centre x, opening width, top z of opening)].
    Corners interlock (alternating per course). mats: material indices picked at random per block."""
    W = walls(poly)
    for k, (z0, z1) in enumerate(courses):
        if z_skip and z_skip(z0, z1):
            continue
        for i, (a, b, L, t, n) in enumerate(W):
            own = (k + i) % 2 == 0
            xs0 = -0.035 if own else 0.0
            L1 = L + (0.0 if own else 0.0)
            breaks, holes = [], []
            for (wi, xd, wd, ztop) in doors:
                if wi != i:
                    continue
                if z0 < ztop - 0.01:
                    breaks += [xd - wd / 2, xd + wd / 2]; holes.append((xd - wd / 2, xd + wd / 2))
                elif abs(z0 - ztop) < 0.02:                     # lintel course: one long stone
                    breaks += [xd - wd / 2 - lintel_ext, xd + wd / 2 + lintel_ext]
            xs = split_course(rng, L1, lmin, lmax, breaks, xs0)
            # no joints inside the lintel stone
            for (wi, xd, wd, ztop) in doors:
                if wi == i and abs(z0 - ztop) < 0.02:
                    xs = [x for x in xs if not (xd - wd / 2 - lintel_ext + 0.01 < x < xd + wd / 2 + lintel_ext - 0.01)]
            for x0, x1 in zip(xs, xs[1:]):
                xm = (x0 + x1) / 2
                if any(h0 - 1e-3 <= xm <= h1 + 1e-3 for h0, h1 in holes):
                    continue
                g0 = gap / 2 if x0 > xs0 + 1e-6 else 0.0
                g1 = gap / 2 if x1 < L1 - 1e-6 else 0.0
                block(buf, a, t, n, x0 + g0, x1 - g1, z0 + gap / 2, z1 - gap / 2, depth, rng.uniform(*prot), rng.uniform(*ch),
                      (rng.uniform(-0.008, 0.008), rng.uniform(-0.01, 0.01)), rng.uniform(0.002, 0.008), rng.choice(mats))


def roof_grid(buf, poly, z, nx=14, ny=14, slope_to=None, slope=0.0, noise=0.006, rng=None, mi=0):
    """Roof surface: bilinear grid inside a 4-point polygon, sloping slightly towards point slope_to, slightly uneven."""
    rng = rng or random.Random(5)
    p0, p1, p2, p3 = poly
    vs = []
    span = max(math.dist(p0, p2), math.dist(p1, p3))
    for j in range(ny + 1):
        v = j / ny
        for i in range(nx + 1):
            u = i / nx
            x = (1 - v) * ((1 - u) * p0[0] + u * p1[0]) + v * ((1 - u) * p3[0] + u * p2[0])
            y = (1 - v) * ((1 - u) * p0[1] + u * p1[1]) + v * ((1 - u) * p3[1] + u * p2[1])
            zz = z
            if slope_to is not None:
                zz += slope * math.dist((x, y), slope_to) / span
            if 0 < i < nx and 0 < j < ny:
                zz += rng.uniform(-noise, noise)
            vs.append((x, y, zz))
    f = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
         for j in range(ny) for i in range(nx)]
    cz = (p1[0] - p0[0]) * (p3[1] - p0[1]) - (p1[1] - p0[1]) * (p3[0] - p0[0])
    if cz < 0:                                    # roof normal points up
        f = [tuple(reversed(q)) for q in f]
    buf.add(vs, f, mi)


def door_leaves(buf, a, t, n, xd, w, z0, h, y_front, rng, mi_wood=0, mi_iron=1, planks=6, battens=3, thick=0.08):
    """Two teak plank door leaves: vertical planks with gaps, horizontal battens, abstract iron rings."""
    for side in (-1, 1):
        lx0 = xd if side > 0 else xd - w / 2
        lw = w / 2
        pw = lw / planks
        for p in range(planks):
            x0 = lx0 + p * pw + 0.004; x1 = lx0 + (p + 1) * pw - 0.004
            yf = y_front + rng.uniform(-0.004, 0.003)
            box_local(buf, a, t, n, x0, x1, yf - thick, yf, z0 + 0.005, z0 + h - 0.005, mi_wood)
        for k in range(battens):
            zb = z0 + h * (0.14 + 0.72 * k / max(1, battens - 1))
            box_local(buf, a, t, n, lx0 + 0.03, lx0 + lw - 0.03, y_front, y_front + 0.028, zb - 0.06, zb + 0.06, mi_wood)
        # pull ring (abstract): small ring made of 8 boxes
        cx = xd + side * 0.16; cz = z0 + h * 0.48; r = 0.07
        for s in range(8):
            a0 = 2 * math.pi * s / 8; a1 = 2 * math.pi * (s + 1) / 8
            xa, za = cx + r * math.cos(a0), cz + r * math.sin(a0); xb, zb2 = cx + r * math.cos(a1), cz + r * math.sin(a1)
            box_local(buf, a, t, n, min(xa, xb) - 0.008, max(xa, xb) + 0.008, y_front + 0.03, y_front + 0.045,
                      min(za, zb2) - 0.008, max(za, zb2) + 0.008, mi_iron)
        box_local(buf, a, t, n, cx - 0.025, cx + 0.025, y_front + 0.02, y_front + 0.035, cz + r - 0.03, cz + r + 0.03, mi_iron)


def door_frame(buf, a, t, n, xd, w, z0, h, fr, y0, y1, mi=0, sill=True):
    """Door frame: two posts, lintel, and (optional) sill, from y0 to y1."""
    box_local(buf, a, t, n, xd - w / 2 - fr, xd - w / 2, y0, y1, z0 - (0.08 if sill else 0), z0 + h + fr, mi)
    box_local(buf, a, t, n, xd + w / 2, xd + w / 2 + fr, y0, y1, z0 - (0.08 if sill else 0), z0 + h + fr, mi)
    box_local(buf, a, t, n, xd - w / 2 - fr - 0.06, xd + w / 2 + fr + 0.06, y0, y1 + 0.02, z0 + h, z0 + h + fr, mi)
    if sill:
        box_local(buf, a, t, n, xd - w / 2 - fr - 0.04, xd + w / 2 + fr + 0.04, y0, y1 + 0.03, z0 - 0.08, z0, mi)


def mizab(buf, a, t, n, xc, z0, w, h, out, inn, tilt, mi=0, strut=True):
    """Timber spout with a U cross-section, projecting outward and falling slightly, with one slanting strut."""
    th = 0.035
    prof = [(-w / 2, h), (-w / 2, 0), (w / 2, 0), (w / 2, h), (w / 2 - th, h), (w / 2 - th, th), (-w / 2 + th, th), (-w / 2 + th, h)]
    tg = math.tan(math.radians(tilt))
    ys = (-inn, out)
    vs = [wall_pt(a, t, n, xc + px, y, z0 + pz - tg * (y + inn)) for y in ys for px, pz in prof]
    m = len(prof)
    f = [(i, m + i, m + (i + 1) % m, (i + 1) % m) for i in range(m)]
    # the U end is not convex: three faces per end
    f += [(0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5), (m + 7, m + 6, m + 1, m), (m + 6, m + 5, m + 2, m + 1), (m + 5, m + 4, m + 3, m + 2)]
    buf.add(vs, f, mi)
    if strut:   # strut: from the wall 0.9 m below the spout to the underside of the spout 0.8 m from the wall
        zs = z0 - tg * (0.8 + inn)
        P = lambda y, z, dx=0.0: wall_pt(a, t, n, xc + dx, y, z)
        s = 0.035
        v2 = [P(0.02, z0 - 0.9 - s, -s), P(0.02, z0 - 0.9 - s, s), P(0.02, z0 - 0.9 + s, s), P(0.02, z0 - 0.9 + s, -s),
              P(0.8, zs - s, -s), P(0.8, zs - s, s), P(0.8, zs + s, s), P(0.8, zs + s, -s)]
        buf.add(v2, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mi)


# ---------------------------------------------------------------- local materials

def _mat(name, col, rough, metal=0.0, bump=0.0, scale=40.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if bump:
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 8
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.004
        nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
        # slight colour mottling
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = scale / 8
        mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value = 0.75; mr.inputs['To Max'].default_value = 1.15
        nt.links.new(nz2.outputs['Fac'], mr.inputs['Value'])
        mx.inputs['Factor'].default_value = 1.0; mx.inputs['A'].default_value = (*col, 1)
        cm = nt.nodes.new('ShaderNodeCombineColor')
        for k in ('Red', 'Green', 'Blue'):
            nt.links.new(mr.outputs['Result'], cm.inputs[k])
        nt.links.new(cm.outputs['Color'], mx.inputs['B']); nt.links.new(mx.outputs['Result'], b.inputs['Base Color'])
    m.diffuse_color = (*col, 1)
    return m


def X(name, fallback):
    """Extra material from detail/materials.py (e.g. 'teak', 'rope') when final materials are active; otherwise M(fallback)."""
    import lib.mats
    if lib.mats.MODE == 'final':
        try:
            from detail.materials import F
            m = F(name)
            if m is not None:
                return m
        except ImportError:
            pass
    return M(fallback)


def mat_stone():
    """Ka'bah block stone without painted joints (joint = geometric gap between blocks): grainy grey, a different colour per
    block (Random Per Island), fine speckles, a little dust at the foot. The final kaaba_stone paints its own joints (0.46 m
    courses) which would clash with the geometric blocks, so the blocks use this local material."""
    m = bpy.data.materials.get('kaaba_batu')
    if m:
        return m
    m = bpy.data.materials.new('kaaba_batu'); m.use_nodes = True
    nt = m.node_tree; L = nt.links.new; b = nt.nodes.get('Principled BSDF')
    col = tuple(c ** 2.2 for c in (0.31, 0.30, 0.28))
    geo_ = nt.nodes.new('ShaderNodeNewGeometry'); tc = nt.nodes.new('ShaderNodeTexCoord')
    # colour per block: grey to slightly brownish
    cr = nt.nodes.new('ShaderNodeValToRGB'); L(geo_.outputs['Random Per Island'], cr.inputs['Fac'])
    e = cr.color_ramp.elements
    e[0].position, e[0].color = 0.0, (col[0] * 0.62, col[1] * 0.63, col[2] * 0.68, 1)    # dark bluish
    e[1].position, e[1].color = 1.0, (col[0] * 1.30, col[1] * 1.20, col[2] * 1.05, 1)    # light brownish
    mid = e.new(0.5); mid.color = (*col, 1)
    br = e.new(0.82); br.color = (col[0] * 1.12, col[1] * 1.0, col[2] * 0.86, 1)         # occasional brown stone
    # granite speckles
    ns = nt.nodes.new('ShaderNodeTexNoise'); ns.inputs['Scale'].default_value = 160.0; ns.inputs['Detail'].default_value = 1.0
    L(tc.outputs['Object'], ns.inputs['Vector'])
    sp = nt.nodes.new('ShaderNodeMapRange'); sp.inputs['From Min'].default_value = 0.35; sp.inputs['From Max'].default_value = 0.65
    sp.inputs['To Min'].default_value = 0.7; sp.inputs['To Max'].default_value = 1.25; L(ns.outputs['Fac'], sp.inputs['Value'])
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 2.5; n2.inputs['Detail'].default_value = 3.0
    L(tc.outputs['Object'], n2.inputs['Vector'])
    s2 = nt.nodes.new('ShaderNodeMapRange'); s2.inputs['To Min'].default_value = 0.78; s2.inputs['To Max'].default_value = 1.15
    L(n2.outputs['Fac'], s2.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; L(sp.outputs[0], mul.inputs[0]); L(s2.outputs[0], mul.inputs[1])
    cm = nt.nodes.new('ShaderNodeCombineColor')
    for k in ('Red', 'Green', 'Blue'):
        L(mul.outputs[0], cm.inputs[k])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
    L(cr.outputs['Color'], mx.inputs['A']); L(cm.outputs['Color'], mx.inputs['B'])
    # dust at the foot (local Z < 0.6 m)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); L(tc.outputs['Object'], sep.inputs[0])
    dz = nt.nodes.new('ShaderNodeMapRange'); dz.inputs['From Min'].default_value = 0.6; dz.inputs['From Max'].default_value = 0.0
    dz.inputs['To Max'].default_value = 0.45; L(sep.outputs['Z'], dz.inputs['Value'])
    mx2 = nt.nodes.new('ShaderNodeMix'); mx2.data_type = 'RGBA'; L(dz.outputs[0], mx2.inputs['Factor'])
    L(mx.outputs['Result'], mx2.inputs['A']); mx2.inputs['B'].default_value = (0.30, 0.24, 0.17, 1)
    L(mx2.outputs['Result'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.84
    n3 = nt.nodes.new('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 14.0; n3.inputs['Detail'].default_value = 6.0
    L(tc.outputs['Object'], n3.inputs['Vector'])
    ad = nt.nodes.new('ShaderNodeMath'); ad.operation = 'MULTIPLY_ADD'; L(n3.outputs['Fac'], ad.inputs[0])
    ad.inputs[1].default_value = 1.0; L(ns.outputs['Fac'], ad.inputs[2])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.5; bp.inputs['Distance'].default_value = 0.004
    L(ad.outputs[0], bp.inputs['Height']); L(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = (*col, 1)
    return m


def teak(ob, serat=None):
    """Add attributes so that the final 'teak' material picks natural brown teak (not weathered grey or painted green) and the
    grain direction for horizontal parts."""
    me = ob.data
    if 'col_var' not in me.attributes:
        a = me.attributes.new('col_var', 'FLOAT', 'POINT'); a.data.foreach_set('value', [0.41] * len(me.vertices))
    if serat is not None:
        ob['serat'] = serat
    return ob


def mat_aswad():
    return _mat('kaaba_aswad', (0.018, 0.014, 0.013), 0.42, bump=0.7, scale=55.0)


def mat_iron():
    return _mat('kaaba_besi', (0.035, 0.033, 0.03), 0.55, metal=0.85, bump=0.3, scale=90.0)


def mat_silver():
    return _mat('kaaba_perak', (0.62, 0.62, 0.60), 0.3, metal=1.0, bump=0.2, scale=60.0)


# ---------------------------------------------------------------- stage 5 materials (using the node helpers of detail/materials.py)

def _bahan(name, build, warna):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    if hasattr(m, 'use_nodes') and not m.use_nodes:
        m.use_nodes = True
    build(_T(m)); m.diffuse_color = (*warna, 1)
    return m


def _atribut(t):
    bk = t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='bk')
    r, g, b = t.sep(bk.outputs['Color'])
    s, z, tepi = t.sep(t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='pw').outputs['Vector'])
    return r, g, b, bk.outputs['Alpha'], s, z, tepi


def mat_batu(nama='kaaba_batu_pahat', redup=None):
    """Dressed Ka'bah stone (grey granite and diorite of the Makkah hills): colour per block from a few closely related stone types,
    mineral and rust patches, point-chisel marks (1.5 cm grooves, different direction per block), edges lighter from wear,
    mortar remains along the margins, dust at the foot and on the top lip. Attributes 'bk' and 'pw' come from Kisi.
    redup: multiplier colour that fades to 1 via the Value node 'terang' (keyframed in build)."""
    def b_(t):
        nada, jenis, arah, kasar, s, z, tepi = _atribut(t)
        P = t.P(); Q = t.v('ADD', P, t.v('SCALE', (31.0, 17.0, 53.0), scale=t.add(jenis, t.mul(nada, 3.1))))
        c = t.ramp(jenis, [(0.0, (0.118, 0.112, 0.100)), (0.28, (0.166, 0.155, 0.135)), (0.50, (0.196, 0.180, 0.152)),
                           (0.66, (0.222, 0.190, 0.146)), (0.74, (0.146, 0.142, 0.126)), (1.0, (0.250, 0.226, 0.186))])
        n1 = t.noise(Q, 2.6, detail=6, rough=0.62, dist=0.4).outputs[0]
        n2 = t.noise(Q, 11.0, detail=4, rough=0.6).outputs[0]; n3 = t.noise(Q, 44.0, detail=3, rough=0.6).outputs[0]
        c = t.cmul(c, t.mad(n3, 0.50, 0.75)); c = t.cmul(c, t.mad(nada, 0.46, 0.77)); c = t.cmul(c, t.mad(n1, 0.62, 0.69)); c = t.cmul(c, t.mad(n2, 0.36, 0.82))
        # faint slanting veins and mineral layers
        ua = t.add(t.mul(s, 0.35), t.mul(z, 1.0))
        pita = t.noise(t.comb(t.mul(s, 0.7), t.mul(ua, 9.0), t.mul(jenis, 40.0)), 1.0, detail=3, rough=0.6, dist=0.6).outputs[0]
        c = t.cmul(c, t.mad(t.ss(pita, 0.35, 0.68), 0.16, 0.92))
        karat = t.mul(t.ss(t.noise(Q, 1.5, detail=4, rough=0.65).outputs[0], 0.56, 0.72), t.ss(jenis, 0.25, 0.75))
        c = t.mix(t.mul(karat, 0.42), c, (0.255, 0.165, 0.095))
        ns = t.noise(P, 170.0, detail=1, rough=0.5).outputs[0]                    # mineral grains 3-6 mm
        c = t.cmul(c, t.mad(ns, 0.70, 0.65))
        # point-chisel marks: short broken scratches (only on some faces, direction per block) and impact pits
        a = t.mad(arah, 2.4, 0.35); ca, sa = t.m('COSINE', a), t.m('SINE', a)
        u_ = t.add(t.mul(s, ca), t.mul(z, sa)); v_ = t.m('SUBTRACT', t.mul(z, ca), t.mul(s, sa))
        gor = t.noise(t.comb(t.mul(u_, 21.0), t.mul(v_, 52.0), t.mul(arah, 90.0)), 1.0, detail=2, rough=0.6, dist=0.7).outputs[0]
        bidang = t.ss(t.noise(Q, 4.2, detail=2, rough=0.5).outputs[0], 0.42, 0.62)
        alur = t.mul(t.ss(gor, 0.50, 0.66), t.mad(bidang, 0.85, 0.15))
        tumbuk = t.ss(t.noise(Q, 30.0, detail=2, rough=0.55).outputs[0], 0.50, 0.66)
        lub = t.noise(Q, 62.0, detail=3, rough=0.65).outputs[0]
        # hairline cracks in a small share of the blocks
        dq = t.v('ADD', Q, t.v('SCALE', t.noise(Q, 3.0, detail=3, rough=0.6).outputs[1], scale=0.30))
        rt = t.mul(t.ss(t.vor(dq, 1.5, feature='DISTANCE_TO_EDGE').outputs['Distance'], 0.0065, 0.0015), t.m('GREATER_THAN', arah, 0.93))
        c = t.cmul(c, t.mad(rt, -0.36, 1.0)); c = t.cmul(c, t.mad(lub, 0.34, 0.83))
        c = t.cmul(c, t.mad(t.mul(alur, kasar), 0.10, 0.96)); c = t.cmul(c, t.mad(t.mul(tumbuk, kasar), -0.10, 1.02))
        # edges: worn light; mortar remains
        pinggir = t.mul(t.ss(tepi, 0.022, 0.004), t.ss(n1, 0.45, 0.70))
        c = t.cmul(c, t.mad(pinggir, 0.16, 1.0))
        sisa = t.mul(t.ss(t.add(t.noise(P, 5.0, detail=4, rough=0.7).outputs[0], t.mul(t.ss(tepi, 0.055, 0.0), 0.22)), 0.66, 0.80), t.ss(tepi, 0.075, 0.010))
        c = t.mix(t.mul(sisa, 0.62), c, (0.36, 0.315, 0.245))
        # wall scale: large mottling, thin streaks from above
        big = t.noise(P, 0.33, detail=3, rough=0.55).outputs[0]; c = t.cmul(c, t.mad(big, 0.46, 0.66))
        alir = t.noise(t.comb(t.mul(s, 2.6), t.mul(z, 0.16), 3.0), 1.0, detail=4, rough=0.6).outputs[0]
        c = t.cmul(c, t.mad(t.ss(alir, 0.35, 0.65), 0.14, 0.90))
        # dust: wall foot and top lip of blocks
        _, _, nz = t.sep(t.Nw())
        kaki = t.mul(t.ss(t.add(z, t.mul(t.m('SUBTRACT', n1, 0.5), 0.8)), 0.85, 0.0), 0.55)
        debu = t.m('MAXIMUM', kaki, t.mul(t.ss(nz, 0.15, 0.75), t.mad(n1, 0.5, 0.12)))
        c = t.mix(debu, c, (0.31, 0.25, 0.175))
        h = t.add(t.mul(t.mul(alur, kasar), -0.0014), t.mul(t.mul(tumbuk, kasar), -0.0026), t.mul(lub, 0.0022), t.mul(rt, -0.0030), t.mul(n2, 0.0040), t.mul(ns, 0.0006))
        if redup:
            v = t.node('ShaderNodeValue'); v.name = v.label = 'terang'; v.outputs[0].default_value = 1.0
            c = t.mix(v.outputs[0], t.cmul(c, redup), c)
        t.out(c, t.mad(n2, 0.12, 0.74), t.bump(h, 1.0), spec=0.38)
    return _bahan(nama, b_, (0.17, 0.17, 0.16))


def mat_adukan():
    """Lime-gypsum mortar in the joints: pale cream, dull, sandy, partly darker and crumbled away."""
    def b_(t):
        P = t.P(); _, _, z = t.sep(P)
        n = t.noise(P, 1.1, detail=5, rough=0.65).outputs[0]; f = t.noise(P, 40.0, detail=3, rough=0.6).outputs[0]
        c = t.mix(t.ss(n, 0.36, 0.64), (0.215, 0.185, 0.145), (0.385, 0.340, 0.270))
        c = t.cmul(c, t.mad(f, 0.5, 0.75))
        c = t.mix(t.mul(t.ss(z, 0.7, 0.0), 0.6), c, (0.30, 0.24, 0.165))
        t.out(c, 0.93, t.bump(t.add(t.mul(f, 0.003), t.mul(n, 0.004)), 1.0), spec=0.25)
    return _bahan('kaaba_adukan', b_, (0.33, 0.29, 0.23))


def mat_jati():
    """Old teak of the Ka'bah doors and beams: a different tone per plank (mesh island), fine lengthwise grain (property 'serat'),
    parts faded greyish by the sun, dark stains, grain cracks, dust at the foot."""
    def b_(t):
        P0 = t.P(); P = t.jit(P0, 11.0, island=True); isl = t.isl(); q, al = t.fiber(P, 1.1, 46.0)
        f = t.noise(q, 1.0, detail=4, rough=0.62, dist=0.15).outputs[0]
        q2, _ = t.fiber(P, 0.5, 9.0); g = t.noise(q2, 1.0, detail=3, rough=0.55).outputs[0]
        c = t.mix(isl, (0.098, 0.052, 0.027), (0.165, 0.092, 0.048)); c = t.cmul(c, t.mad(f, 0.70, 0.62)); c = t.cmul(c, t.mad(g, 0.70, 0.64))
        lap = t.ss(t.add(t.noise(P, 1.4, detail=4, rough=0.6).outputs[0], t.mul(t.m('SUBTRACT', g, 0.5), 0.5)), 0.46, 0.72)
        c = t.mix(t.mul(lap, 0.50), c, t.cmul((0.205, 0.160, 0.115), t.mad(f, 0.5, 0.75)))
        rtk = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', f, 0.5)), 0.016, 0.003); c = t.cmul(c, t.mad(rtk, -0.45, 1.0))
        _, _, z = t.sep(P0); n = t.noise(P0, 3.0, detail=4, rough=0.6).outputs[0]
        c = t.mix(t.mul(t.ss(t.add(z, t.mul(n, 0.5)), 0.95, 0.25), 0.45), c, (0.27, 0.215, 0.15))
        t.out(c, t.mad(f, 0.14, 0.60), t.bump(t.add(t.mul(f, 0.0022), t.mul(rtk, -0.0020), t.mul(g, 0.0025)), 1.0), spec=0.38)
    return _bahan('kaaba_jati', b_, (0.13, 0.075, 0.04))


def mat_emas(name='kaaba_emas', dasar=(0.80, 0.50, 0.150), kotor=(0.20, 0.105, 0.035), kusam=0.30, sel=0.0):
    """Gilded metal/gold: slightly blurred reflections, darker grooves and corners (ambient occlusion via pointiness is not used:
    unstable on GPU), fine mottling; sel > 0: fine engraved lozenge grid (geometric, m per cell)."""
    def b_(t):
        P = t.P(); n = t.noise(P, 7.0, detail=4, rough=0.6).outputs[0]; f = t.noise(P, 60.0, detail=2, rough=0.5).outputs[0]
        c = t.mix(t.mul(t.ss(n, 0.52, 0.80), 0.55), dasar, kotor); h = t.mul(f, 0.0005)
        if sel:
            u, v, _ = t.sep(t.wall_uv(P))
            fu = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', t.add(u, v), sel)), 0.5))
            fv = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', t.m('SUBTRACT', u, v), sel)), 0.5))
            g = t.m('MAXIMUM', t.ss(fu, 0.40, 0.48), t.ss(fv, 0.40, 0.48))
            pusat = t.mul(t.ss(fu, 0.16, 0.05), t.ss(fv, 0.16, 0.05))
            c = t.mix(t.mul(g, 0.6), c, kotor); h = t.add(h, t.mul(g, -0.0022), t.mul(pusat, 0.0022))
        t.out(c, t.mad(n, 0.22, kusam - 0.08), t.bump(h, 1.0), metal=1.0)
    return _bahan(name, b_, dasar)


def mat_sepuh():
    return mat_emas('kaaba_sepuh', (0.66, 0.40, 0.125), (0.15, 0.085, 0.035), 0.40)


def mat_perak_tua(sel=0.0):
    return mat_emas('kaaba_perak_tua' + ('_ukir' if sel else ''), (0.56, 0.545, 0.50), (0.16, 0.145, 0.12), 0.40, sel)


def mat_perak_aswad():
    """Silver of the Hajar Aswad frame: oxidised and worn by touch; dark enough not to read as a white ring from a distance."""
    return mat_emas('kaaba_perak_aswad', (0.150, 0.145, 0.132), (0.045, 0.041, 0.035), 0.66)


def mat_kuningan():
    return mat_emas('kaaba_kuningan', (0.55, 0.36, 0.13), (0.13, 0.085, 0.035), 0.36)


def mat_marmer(name, dasar, urat, kuat=0.45, noda=0.0, kasar=0.32, dekat=0.0):
    """Marble per slab (mesh island): different tone and vein direction on each slab; noda = dust and dullness of age."""
    def b_(t):
        P0 = t.P(); P = t.jit(P0, 23.0, island=True); isl = t.isl()
        n = t.noise(P, 1.3, detail=6, rough=0.6, dist=1.1).outputs[0]
        v1 = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', n, 0.5)), 0.034, 0.0); v2 = t.noise(P, 0.55, detail=3, rough=0.5, dist=0.8).outputs[0]
        isb = t.m('FRACT', t.mul(isl, 7.77)); aw = t.noise(P, 2.7, detail=5, rough=0.62, dist=0.5).outputs[0]
        c = t.mix(t.mul(isb, 0.55), dasar, t.cmul(dasar, (0.93, 0.96, 1.03))); c = t.cmul(c, t.mad(isl, 0.24, 0.84)); c = t.cmul(c, t.mad(v2, 0.18, 0.91))
        c = t.mix(t.mul(t.ss(aw, 0.48, 0.70), t.mul(isb, 0.50)), c, t.cmul(urat, 1.25))                       # grey clouds on some slabs
        c = t.mix(t.mul(t.mul(v1, t.ss(v2, 0.42, 0.62)), kuat), c, urat)
        g = t.noise(P0, 1.7, detail=5, rough=0.65).outputs[0]
        if noda:
            x_, y_, z = t.sep(P0)
            al = t.noise(t.comb(t.mul(x_, 7.0), t.mul(y_, 7.0), t.mul(z, 0.7)), 1.0, detail=4, rough=0.6).outputs[0]     # vertical dirt streaks
            c = t.mix(t.mul(t.ss(g, 0.40, 0.75), noda), c, t.cmul(c, (0.74, 0.66, 0.54)))
            c = t.mix(t.mul(t.ss(al, 0.52, 0.74), noda * 0.8), c, t.cmul(c, (0.66, 0.60, 0.50)))
            c = t.mix(t.mul(t.ss(t.add(z, t.mul(g, 0.12)), 0.26, 0.02), noda * 0.8), c, (0.36, 0.30, 0.22))
        t.out(c, t.mad(g, 0.22, kasar - 0.08), t.bump(t.mul(g, 0.0012), 1.0), spec=0.45)
    return _bahan(name, b_, dasar)


def mat_marmer_tua():
    return mat_marmer('kaaba_marmer_tua', (0.60, 0.575, 0.52), (0.36, 0.355, 0.34), noda=0.55, kasar=0.45)


def mat_marmer_putih():
    return mat_marmer('kaaba_marmer_putih', (0.74, 0.735, 0.71), (0.47, 0.48, 0.48), noda=0.12, kasar=0.30)


def mat_marmer_hijr():
    return mat_marmer('kaaba_marmer_hijr', (0.66, 0.645, 0.60), (0.36, 0.365, 0.36), kuat=0.6, noda=0.38, kasar=0.36)


def mat_marmer_gelap():
    return mat_marmer('kaaba_marmer_gelap', (0.075, 0.095, 0.085), (0.24, 0.26, 0.24), noda=0.25, kasar=0.30)


def mat_nat():
    return _mat('kaaba_nat', (0.19, 0.17, 0.14), 0.9)


def mat_atap(ax):
    """Roof floor: 0.62 x 0.62 m marble slabs parallel to the walls (angle ax), dark grout, dust and water marks towards the mizab."""
    def b_(t):
        P = t.P(); x, y, _ = t.sep(P); ca, sa = math.cos(ax), math.sin(ax)
        u, v = t.add(t.mul(x, ca), t.mul(y, sa)), t.add(t.mul(x, -sa), t.mul(y, ca))
        br = t.brick(t.comb(u, v, 0.0), 0.62, 0.62, 0.010, (0.50, 0.48, 0.435), (0.62, 0.60, 0.555), (0.20, 0.18, 0.15), smooth=0.2, offset=0.0)
        v_ = v; sel = t.white(t.comb(t.m('FLOOR', t.m('DIVIDE', u, 0.62)), t.m('FLOOR', t.m('DIVIDE', v, 0.62)), 1.0)).outputs['Value']
        c = t.cmul(br.outputs['Color'], t.mad(sel, 0.20, 0.88))
        g = t.noise(P, 0.55, detail=5, rough=0.65).outputs[0]; k = t.noise(t.comb(t.mul(u, 1.8), t.mul(v, 0.35), 0.0), 1.0, detail=4, rough=0.6).outputs[0]
        c = t.mix(t.mul(t.ss(g, 0.38, 0.72), 0.50), c, (0.36, 0.30, 0.225)); c = t.cmul(c, t.mad(t.ss(k, 0.35, 0.65), 0.14, 0.90))
        v = t.node('ShaderNodeValue'); v.name = v.label = 'ubin'; v.outputs[0].default_value = 1.05
        urut = t.white(t.comb(t.m('FLOOR', t.m('DIVIDE', u, 0.62)), t.m('FLOOR', t.m('DIVIDE', v_, 0.62)), 7.0)).outputs['Value']
        # clay until the tiles are laid: linear, same as the flat fin_mud surface, so the roof does not change colour at 18.3
        ada = t.m('GREATER_THAN', v.outputs[0], urut); c = t.mix(ada, t.cmul((0.243, 0.163, 0.087), t.mad(g, 0.3, 0.83)), c)
        t.out(c, t.mixf(ada, 0.93, 0.62), t.bump(t.mul(t.mul(br.outputs['Factor'], ada), -0.004), 1.0), spec=0.35)
    return _bahan('kaaba_atap_marmer', b_, (0.55, 0.53, 0.48))


def mat_kaca():
    """Thin glass of the Maqam: see-through with Fresnel reflection (no refraction, cheap on GPU)."""
    def b_(t):
        lw = t.node('ShaderNodeFresnel', {'IOR': 1.5}).outputs[0]
        gl = t.node('ShaderNodeBsdfAnisotropic', {'Roughness': 0.03, 'Color': (0.95, 0.97, 0.96)})
        tr = t.node('ShaderNodeBsdfTransparent', {'Color': (0.86, 0.92, 0.89)})
        mx = t.node('ShaderNodeMixShader'); t.put(mx.inputs[0], t.m('MINIMUM', t.mad(lw, 1.4, 0.03), 0.9))
        t.L.new(tr.outputs[0], mx.inputs[1]); t.L.new(gl.outputs[0], mx.inputs[2])
        o = t.node('ShaderNodeOutputMaterial', target='ALL'); t.L.new(mx.outputs[0], o.inputs['Surface'])
    return _bahan('kaaba_kaca', b_, (0.8, 0.9, 0.87))


# ---------------------------------------------------------------- building parts

def quraisy_body(coll):
    """Quraysh body: plastered walls, stone foundation, roof, parapet, teak cornice."""
    P = plan('quraisy'); rng = random.Random(630)
    mats = [M('plaster'), mat_stone(), M('mud'), M('stone_dark')]
    b = Buf()
    prism(b, P, 0.0, Z_ROOF, 0, top=False, bottom=False)                     # walls (covered by cloth)
    ring_prism(b, P, offset(P, -PARAPET_T), Z_ROOF, Z_COPE, 0)                # roof parapet
    roof_grid(b, offset(P, -PARAPET_T), Z_ROOF, slope_to=_wall_mid(P, 0, -PARAPET_T), slope=0.05, rng=rng, mi=2)
    # foundation: one course of large projecting stones (visible below the cloth hem)
    masonry(b, P, [(0.0, PLINTH_H)], rng, lmin=0.7, lmax=1.5, depth=0.35, prot=(0.04, 0.075), ch=(0.025, 0.045),
            gap=0.016, mats=(1,))
    aswad_plates(b, P, 0.34, 0.34, 0.025, 3)                                  # dark backing; closes the whole opening in the cloth
    body = b.obj('kabah_quraisy', mats, coll)
    return [body] + coping(P, coll)


def coping(P, coll):
    """Teak cornice on top of the parapet: four beams mitred at the corners. Two objects (walls NE+SW, NW+SE)
    so that the teak grain direction ('serat') follows the beams."""
    O, I = offset(P, COPE_OUT), offset(P, -PARAPET_T - 0.05)
    W = walls(P); out = []
    for name, ws in (('kabah_quraisy_lis_a', (1, 3)), ('kabah_quraisy_lis_b', (0, 2))):
        q = Buf()
        for i in ws:
            j = (i + 1) % 4
            prism(q, [O[i], O[j], I[j], I[i]], Z_COPE, H_QURAISY, 0)
        ob = q.obj(name, [X('teak', 'wood')], coll)
        _bevel(ob, 0.015)
        t = W[ws[0]][3]
        out.append(teak(ob, (t[0], t[1], 0.0)))
    return out


def _wall_mid(P, i, d=0.0):
    a, bb, L, t, n = walls(P)[i]
    return ((a[0] + bb[0]) / 2 + n[0] * d, (a[1] + bb[1]) / 2 + n[1] * d)


def _bevel(ob, w, segs=1):
    """Bevel only the edges that really form an angle (flat edges are skipped)."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    ed = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.3]
    bmesh.ops.bevel(bm, geom=ed, offset=w, segments=segs, affect='EDGES', clamp_overlap=True)
    bm.to_mesh(ob.data); bm.free()


def aswad_frame(P):
    """(corner centre, outward bisector, NE wall normal, SE wall normal) at the Hajar Aswad corner."""
    W = walls(P); n1, n2 = W[1][4], W[2][4]
    bx, by = n1[0] + n2[0], n1[1] + n2[1]; bl = math.hypot(bx, by)
    return P[2], (bx / bl, by / bl), n1, n2


def aswad_plates(buf, P, w, hz, proud, mi):
    """Simple Hajar Aswad frame: two plates on both faces of the east corner (width w from the corner,
    height 2*hz around the stone centre, projecting `proud`)."""
    W = walls(P)
    a, b, L, t, n = W[1]                          # the NE wall ends at the Aswad corner
    box_local(buf, a, t, n, L - w, L + proud, -0.05, proud, ASWAD_Z - hz, ASWAD_Z + hz, mi)
    a, b, L, t, n = W[2]                          # the SE wall starts at the Aswad corner
    box_local(buf, a, t, n, -proud, w, -0.05, proud, ASWAD_Z - hz, ASWAD_Z + hz, mi)


def hajar_aswad(coll):
    """Abstract dark stone (oval, slightly undulating surface) set into the east corner."""
    P = plan('quraisy'); c, bis, n1, n2 = aswad_frame(P)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
    rng = random.Random(1)
    ph = [rng.uniform(0, 6.28) for _ in range(6)]
    for v in bm.verts:
        x, y, z = v.co
        r = 1 + 0.06 * math.sin(3 * x + ph[0]) * math.sin(4 * z + ph[1]) + 0.04 * math.sin(7 * y + ph[2] + 5 * z)
        v.co = (x * 0.15 * r, y * 0.13 * r, z * 0.19 * r)        # x: bisector direction (outward)
    me = bpy.data.meshes.new('hajar_aswad'); bm.to_mesh(me); bm.free()
    me.materials.append(mat_aswad())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = bpy.data.objects.new('hajar_aswad', me)
    ob.location = (c[0] + bis[0] * 0.02, c[1] + bis[1] * 0.02, ASWAD_Z)
    ob.rotation_euler = (0, 0, math.atan2(bis[1], bis[0]))
    coll.objects.link(ob)
    return ob


def door_quraisy(coll):
    P = plan('quraisy'); a, b, L, t, n = walls(P)[1]
    d = DOOR_Q; xd = d['u'] * L; rng = random.Random(631)
    buf = Buf()
    door_frame(buf, a, t, n, xd, d['w'], d['z0'], d['h'], d['fr'], -0.25, d['proud'], 0)
    door_leaves(buf, a, t, n, xd, d['w'], d['z0'], d['h'], 0.045, rng, 0, 1)
    return teak(buf.obj('pintu_quraisy', [X('teak', 'wood'), mat_iron()], coll))


# ---------------------------------------------------------------- high-resolution masonry (stage 5)
#
# Camera at 31-34 m from 13.5-15.4 s (1 4K pixel = 8 mm) and at 45 m at 28.7 s: every block has its own face (grid of
# +-4.5 cm, dense lines at the edges) with worn and chipped edges, an undulating face with chisel marks, joints that are not
# perfectly straight, and gypsum mortar behind. The walls are computed in (s, y, z) coordinates: s runs around the building
# clockwise seen from above starting at the Shami corner, y is outward from the wall face, z is height. Corner stones wrap their corner.

MUKA_MAKS = 0.024        # stones never project further than this (the kiswah cloth hangs 3-9 cm outside the wall)


def _hash(ix, iy, seed):
    n = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + int(seed) * 1274126177) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0


def vn(x, y, seed=0):
    """Smooth 2D value noise 0..1 (numpy)."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    ix, iy = np.floor(x), np.floor(y); fx, fy = x - ix, y - iy
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed); c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def _ss(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Keliling:
    """Closed clockwise ring -> world point from (s, y, z). Sharp corners (> 25 degrees) are rounded with an arc of
    radius rc; self.sc = s of every sharp corner, self.P = perimeter length."""

    def __init__(self, poly, rc=0.014):
        W = walls(poly); m = len(poly); pts, nrm, tengah = [], [], []
        for i in range(m):
            n0, n1 = W[i - 1][4], W[i][4]
            a0, a1 = math.atan2(n0[1], n0[0]), math.atan2(n1[1], n1[0])
            da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            k = 1 / (1 + n0[0] * n1[0] + n0[1] * n1[1]); mx, my = (n0[0] + n1[0]) * k, (n0[1] + n1[1]) * k
            if abs(da) > math.radians(25):
                r = rc if da < 0 else 0.0                    # convex (clockwise): the normal turns clockwise
                c = (poly[i][0] - mx * r, poly[i][1] - my * r)
                for q in range(5):
                    th = a0 + da * q / 4; d = (math.cos(th), math.sin(th))
                    if q == 2:
                        tengah.append(len(pts))
                    pts.append((c[0] + d[0] * r, c[1] + d[1] * r)); nrm.append(d)
            else:
                pts.append(poly[i]); nrm.append((mx, my))
        j0 = tengah[0] if tengah else 0
        pts = pts[j0:] + pts[:j0 + 1]; nrm = nrm[j0:] + nrm[:j0 + 1]
        self.p = np.array(pts); self.n = np.array(nrm)
        self.s = np.concatenate([[0.0], np.cumsum(np.maximum(np.linalg.norm(np.diff(self.p, axis=0), axis=1), 1e-7))])
        self.P = float(self.s[-1]); self.sc = [float(self.s[j - j0]) for j in tengah]

    def at(self, s, y, z):
        s = np.mod(s, self.P)
        x = np.interp(s, self.s, self.p[:, 0]) + np.interp(s, self.s, self.n[:, 0]) * y
        w = np.interp(s, self.s, self.p[:, 1]) + np.interp(s, self.s, self.n[:, 1]) * y
        return np.stack([x, w, np.broadcast_to(z, x.shape)], -1)

    def lipat(self, a, b):
        """s values of the corner arc points inside (a, b), for the grid lines of blocks that wrap a corner."""
        q = self.s[:-1]; out = []
        for k in (-1, 0, 1):
            out += [float(v) + k * self.P for v in q if a + 1e-3 < v + k * self.P < b - 1e-3]
        return out


class Puncak:
    """Top surface of a thick wall between two lines: s along the line, z across from the outer line inward."""

    def __init__(self, luar, dalam, h):
        self.a, self.b, self.h = np.array(luar), np.array(dalam), h
        self.s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff((self.a + self.b) / 2, axis=0), axis=1))])
        self.P = float(self.s[-1]); self.sc = []; self.lebar = float(np.linalg.norm(self.a - self.b, axis=1).mean())

    def at(self, s, y, z):
        u = z / self.lebar
        f = lambda A, k: np.interp(s, self.s, A[:, k])
        return np.stack([f(self.a, 0) * (1 - u) + f(self.b, 0) * u, f(self.a, 1) * (1 - u) + f(self.b, 1) * u, self.h + y], -1)

    def lipat(self, a, b):
        return []


class Kisi:
    """Container for a large quad mesh (numpy) with per-vertex attributes:
    'bk' (color): R tone, G stone type, B chisel direction, A chisel roughness; 'pw' (vector): s, z, distance to block edge (m)."""

    def __init__(self):
        self.V, self.F, self.M, self.B, self.W, self.n = [], [], [], [], [], 0

    def add(self, V, F, mi, bk, pw):
        self.V.append(V.reshape(-1, 3)); self.F.append(F.reshape(-1, 4) + self.n); self.M.append(np.full(len(self.F[-1]), mi))
        k = len(self.V[-1]); self.B.append(np.tile(np.asarray(bk, float), (k, 1))); self.W.append(pw.reshape(-1, 3)); self.n += k

    def obj(self, name, mats, coll, origin=(0.0, 0.0, 0.0)):
        V = np.concatenate(self.V) - np.array(origin); F = np.concatenate(self.F).astype(np.int32)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel())
        me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.ravel())
        me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, 4, dtype=np.int32))
        me.update(calc_edges=True)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', np.concatenate(self.M).astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
        a = me.attributes.new('bk', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.concatenate(self.B).astype(np.float32).ravel())
        a = me.attributes.new('pw', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.concatenate(self.W).astype(np.float32).ravel())
        ob = bpy.data.objects.new(name, me); ob.location = origin; coll.objects.link(ob)
        return ob


def _grid_faces(m, n, buang_sudut=False, keep=None):
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n - 1), indexing='ij')
    ok = np.ones(i.shape, bool)
    if buang_sudut:
        ok[0, 0] = ok[0, -1] = ok[-1, 0] = ok[-1, -1] = False
    if keep is not None:
        ok &= keep
    i, j = i[ok], j[ok]
    return np.stack([i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j], -1)      # outward normals


def _garis(a, b, ds, tepi, extra=()):
    L = b - a; e = [t for t in tepi if t < L * 0.3]
    k = max(1, int(math.ceil((L - 2 * e[-1]) / ds)))
    xs = [a + t for t in e] + list(np.linspace(a + e[-1], b - e[-1], k + 1)[1:-1]) + [b - t for t in reversed(e)]
    for x in extra:
        xs += [x]
        for t in (0.012, 0.03, 0.055):
            xs += [x - t, x + t]
    xs = sorted(x for x in xs if a - 1e-9 <= x <= b + 1e-9)
    out = [xs[0]]
    for x in xs[1:]:
        if x - out[-1] > 0.0015:
            out.append(x)
    return np.array(out)


TEPI_HALUS, TEPI_KASAR = (0.0, 0.004, 0.010, 0.020, 0.036), (0.0, 0.015, 0.04)


def _ombak(K, s, z):
    """Course lines are not perfectly straight: +-6 mm, continuous around the perimeter and shared by neighbouring courses."""
    w = 0.0
    for m, ph in ((3, 1.3), (7, 4.1), (13, 0.4), (22, 2.2)):
        w = w + np.sin(2 * math.pi * m * np.asarray(s) / K.P + ph * (1 + 1.7 * z)) * 0.0022
    return w


def blok(K, kisi, rng, b, halus=True, ds=0.045, mi=0, gelombang=True):
    """One stone block. b: dict(s0, s1, z0, z1, tipe, jenis, nada). tipe (type): 'biasa' (ordinary), 'kasar' (rough), 'sudut'
    (corner, edges dressed flat), 'ambang' (lintel, long smooth stone beam)."""
    tipe = b.get('tipe', 'biasa'); sd = rng.randrange(1 << 20)
    g = lambda: rng.uniform(0.003, 0.0085) if rng.random() < 0.72 else rng.uniform(0.0085, 0.016)
    a, c, lo, hi = b['s0'] + g(), b['s1'] - g(), b['z0'] + g(), b['z1'] - g()
    tepi = TEPI_HALUS if halus else TEPI_KASAR
    lip = K.lipat(a, c)
    su, zv = _garis(a, c, ds, tepi, lip if halus else ()), _garis(lo, hi, ds, tepi)
    if not halus and lip:
        su = np.array(sorted(set(su.tolist() + lip)))
    S, Z = np.meshgrid(su, zv, indexing='ij'); u, v = (S - a) / (c - a), (Z - lo) / (hi - lo)
    dx, dz = np.minimum(S - a, c - S), np.minimum(Z - lo, hi - Z)
    rk = rng.uniform(0.010, 0.030)                                       # rounded block corners
    q, p = np.maximum(rk - dx, 0), np.maximum(rk - dz, 0)
    d = np.where((q > 0) | (p > 0), rk - np.hypot(q, p), np.minimum(dx, dz))
    r0 = dict(biasa=rng.uniform(0.010, 0.018), kasar=rng.uniform(0.014, 0.026), sudut=0.011, ambang=0.010)[tipe]
    r = r0 * (0.55 + 0.9 * vn(S * 6, Z * 6, sd))
    if halus:                                                            # chips on the edges
        r = r + rng.uniform(0.012, 0.040) * _ss(vn(S * 9 + 3, Z * 9, sd + 1), 0.72, 0.88) * (0.5 if tipe in ('sudut', 'ambang') else 1.0)
    turun = np.where(d < r, 0.65 * r * (1 - np.sqrt(np.clip(1 - (1 - np.maximum(d, 0) / r) ** 2, 0, 1))), 0.0) + np.maximum(-d, 0) * 1.5
    am = dict(biasa=1.0, kasar=1.9, sudut=0.8, ambang=0.5)[tipe]
    y = dict(biasa=rng.uniform(-0.005, 0.011), kasar=rng.uniform(0.0, 0.015), sudut=rng.uniform(0.003, 0.009), ambang=0.007)[tipe]
    Y = y + rng.uniform(-0.006, 0.006) * (u - 0.5) * 2 + rng.uniform(-0.005, 0.005) * (v - 0.5) * 2
    Y = Y + rng.uniform(0.0, 0.005) * am * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2)
    if halus:
        Y = Y + am * 0.0046 * (vn(S * 4.5, Z * 4.5, sd + 2) - 0.5) * 2 + am * 0.0026 * (vn(S * 14, Z * 14, sd + 3) - 0.5) * 2
        if tipe == 'sudut':                                              # 3.5 cm flat margin at the edges, central field higher
            Y = Y + 0.006 * _ss(d, 0.034, 0.052)
    Y = np.minimum(np.maximum(Y, -0.007) - turun, MUKA_MAKS)                # the block face is always in front of the mortar
    if halus:                                                            # block edges slightly wavy
        w = 0.0042
        S = S + w * ((vn(Z * 8, 1.5, sd + 4) - 0.5) * 2 * (1 - u) + (vn(Z * 8, 9.5, sd + 5) - 0.5) * 2 * u) * (1 if not lip else 0.3)
        Z = Z + w * ((vn(S * 6, 1.5, sd + 6) - 0.5) * 2 * (1 - v) + (vn(S * 6, 9.5, sd + 7) - 0.5) * 2 * v)
    if gelombang:
        Z = Z + _ombak(K, S, b['z0']) * (1 - v) + _ombak(K, S, b['z1']) * v
    pad = lambda A: np.pad(A, 1, mode='edge')
    S, Z, d, Y = pad(S), pad(Z), pad(d), pad(Y)
    Y[0, :] = Y[-1, :] = -0.055; Y[:, 0] = Y[:, -1] = -0.055
    kasar = dict(biasa=0.62, kasar=1.0, sudut=0.5, ambang=0.35)[tipe] * rng.uniform(0.35, 1.25)
    kisi.add(K.at(S, Y, Z), _grid_faces(*S.shape, buang_sudut=True), mi,
             (b.get('nada', 0.5), b.get('jenis', 0.0), rng.random(), kasar), np.stack([S, Z, np.clip(d, 0, 0.3)], -1))


def adukan(K, kisi, z0, z1, lubang=(), ds=0.08, dalam=0.018, mi=1, s0=0.0, s1=None):
    """Gypsum mortar: an uneven blanket behind the blocks, 1.0-2.6 cm behind the stone face; holes (s0, s1, z0, z1)."""
    s1 = K.P if s1 is None else s1
    q = [s0, s1] + K.lipat(s0, s1) + [x for h in lubang for x in h[:2]]
    su = np.array(sorted(set(np.round(np.concatenate([np.linspace(s0, s1, max(2, int((s1 - s0) / ds)) + 1), q]), 5))))
    zq = [x for h in lubang for x in h[2:] if z0 < x < z1]
    zv = np.array(sorted(set(np.round(np.concatenate([np.linspace(z0, z1, max(1, int((z1 - z0) / ds)) + 1), zq]), 5))))
    S, Z = np.meshgrid(su, zv, indexing='ij')
    Y = -dalam + 0.0055 * (vn(S * 2.3, Z * 2.3, 71) - 0.5) * 2 + 0.0025 * (vn(S * 10, Z * 10, 72) - 0.5) * 2
    sm, zm = (su[1:] + su[:-1])[:, None] / 2, (zv[1:] + zv[:-1])[None, :] / 2
    keep = np.ones((len(su) - 1, len(zv) - 1), bool)
    for a, b, c, d in lubang:
        keep &= ~((sm > a) & (sm < b) & (zm > c) & (zm < d))
    kisi.add(K.at(S, Y, Z), _grid_faces(len(su), len(zv), keep=keep), mi, (0.5, 0.5, 0.5, 1.0), np.stack([S, Z, 0 * S], -1))


def lapis(rng, z0, z1, rata=0.48):
    """Real course heights: 0.30-0.64 m, not alternating regularly."""
    k = max(1, round((z1 - z0) / rata)); w = []
    for i in range(k):
        x = rng.choice((0.62, 0.78, 0.9, 1.0, 1.05, 1.15, 1.28, 1.42)) * rng.uniform(0.95, 1.05)
        if w and abs(x - w[-1]) < 0.06:
            x += rng.choice((-0.12, 0.12))
        w.append(x)
    f = (z1 - z0) / sum(w); out, z = [], z0
    for x in w:
        out.append((z, z + x * f)); z += x * f
    out[-1] = (out[-1][0], z1)
    return out


def susun(rng, K, cs, lubang=(), paksa=(), lompat=0.08, belah=0.08, skala=1.0, batas=(), sd=0):
    """Randomly bonded block layout on ring K for courses cs [(z0, z1)]: corner stones alternate long and short, block
    lengths vary, vertical joints do not line up with the course below, occasionally one stone two courses high or two
    thin stacked stones. lubang: holes (s0, s1, z0, z1); paksa: forced blocks (s0, s1, z0, z1, tipe); batas: z that
    two-course stones may not cross."""
    out, bawa, bawah = [], [], []
    nc = len(K.sc)

    def tambah(a, b, z0, z1, tipe):
        jn = 0.62 * rng.random() + 0.38 * float(vn((a + b) * 0.16 + 5, (z0 + z1) * 0.3, 90 + sd))
        nd = 0.55 * rng.random() + 0.45 * float(vn((a + b) * 0.13 + 50, (z0 + z1) * 0.2, 91 + sd))
        out.append(dict(s0=a, s1=b, z0=z0, z1=z1, tipe=tipe, jenis=jn, nada=nd))

    for k, (z0, z1) in enumerate(cs):
        h = z1 - z0; sambung = []
        obs = [(a, b) for a, b, za, zb in lubang if za < z1 - 0.01 and zb > z0 + 0.01] + bawa
        bawa = []
        for a, b, za, zb, tp in paksa:
            if za < z1 - 0.01 and zb > z0 + 0.01:
                obs.append((a, b))
                if abs(za - z0) < 0.01:
                    tambah(a, b, za, zb, tp)
        if nc:
            lengan = []
            for i in range(nc):
                L, S_ = rng.uniform(0.95, 1.4) * skala, rng.uniform(0.46, 0.66) * skala
                a, b = (L, S_) if (k + i) % 2 else (S_, L)
                for p, q in obs:                                  # corner stones stop exactly at the door opening
                    if q <= K.sc[i] + 1e-6 or (i == 0 and q > K.P * 0.6):
                        r_ = K.sc[i] + (K.P if i == 0 else 0.0) - q
                        a = r_ if r_ < a + 0.36 * skala else a
                    if p >= K.sc[i] - 1e-6:
                        b = p - K.sc[i] if p - K.sc[i] < b + 0.36 * skala else b
                lengan.append((a, b)); tambah(K.sc[i] - a, K.sc[i] + b, z0, z1, 'sudut'); sambung += [K.sc[i] - a, K.sc[i] + b]
            bebas = [(K.sc[i] + lengan[i][1], (K.sc[i + 1] if i + 1 < nc else K.P) - lengan[(i + 1) % nc][0]) for i in range(nc)]
        else:
            bebas = [(0.0, K.P)]
        for p0, q0 in bebas:
            sub, x = [], p0
            for a, b in sorted(obs):
                if b <= p0 or a >= q0:
                    continue
                if a - x > 0.03:
                    sub.append((x, a))
                x = max(x, b)
            if q0 - x > 0.03:
                sub.append((x, q0))
            for p, q in sub:
                x = p; lmin = 0.40 * skala; lmax = (1.60 + 1.2 * (h - 0.4)) * skala
                while q - x > 1e-6:
                    sisa = q - x
                    for coba in range(8):
                        L = min(max(rng.lognormvariate(math.log((0.58 + 0.62 * h) * skala), 0.42), lmin), lmax)
                        if sisa <= lmax and (sisa < 2 * lmin or rng.random() < 0.3):
                            L = sisa
                        elif sisa - L < lmin:
                            L = sisa * rng.uniform(0.42, 0.58)
                        if L == sisa or all(abs(x + L - j) > 0.11 * skala for j in bawah):
                            break
                    a, b = x, x + L; x = b; sambung.append(b)
                    if q - x < 1e-6:
                        b = x = q
                    nx = cs[k + 1] if k + 1 < len(cs) else None
                    dekat = min([abs(m - c) for m in (a, b) for c in K.sc + [K.P]], default=9.0) if nc else 9.0
                    if (nx and rng.random() < lompat and 0.42 < L < 0.95 and nx[1] - z0 < 1.02 and dekat > 1.6 * skala
                            and not any(abs(z1 - m) < 0.01 for m in batas)
                            and not any(za < nx[1] and zb > z1 + 0.01 and a < sb + 0.3 and b > sa - 0.3
                                        for sa, sb, za, zb in list(lubang) + [w[:4] for w in paksa])
                            and not any(a < sb and b > sa for sa, sb in bawa)):
                        tambah(a, b, z0, nx[1], rng.choice(('biasa', 'kasar'))); bawa.append((a, b))
                    elif h > 0.45 and L > 0.55 and rng.random() < belah:
                        zs = z0 + h * rng.uniform(0.40, 0.60); tambah(a, b, z0, zs, 'biasa')
                        if L > 0.9:
                            m = a + L * rng.uniform(0.35, 0.65); tambah(a, m, zs, z1, 'biasa'); tambah(m, b, zs, z1, 'biasa')
                        else:
                            tambah(a, b, zs, z1, 'biasa')
                    else:
                        tambah(a, b, z0, z1, 'kasar' if rng.random() < 0.3 else 'biasa')
        bawah = sambung
    return out


def _di_dinding(K, b, dinding):
    """Does the block touch one of the walls (index 0..3) that the camera sees."""
    m = ((b['s0'] + b['s1']) / 2) % K.P; e = (b['s0'] % K.P, b['s1'] % K.P)
    for i in dinding:
        lo, hi = K.sc[i], (K.sc[i + 1] if i + 1 < len(K.sc) else K.P)
        if any(lo <= x <= hi for x in (m,) + e):
            return True
    return False


# ---------------------------------------------------------------- Ibn al-Zubayr (12.6-18.3 s)

def dinding_zubair():
    """(Keliling, courses, holes, forced blocks, door openings) of Ibn al-Zubayr's building."""
    P = plan('zubair'); K = Keliling(P); W = walls(P); d = DOOR_Z
    zb = d['z0'] + d['h'] + d['fr']                                    # top of the frame opening
    lub, paksa = [], []
    for i, u in ((1, 0.86), (3, 0.14)):
        s = K.sc[i] + u * W[i][2]; hw = d['w'] / 2 + d['fr']
        lub.append((s - hw, s + hw, 0.0, zb))
        lub.append((s - hw - 0.42, s + hw + 0.42, zb, zb + BALOK_H))          # timber lintel beam, placed by door_zubair
        paksa.append((s - hw - 0.55, s + 0.12, zb + BALOK_H, zb + BALOK_H + 0.52, 'ambang'))   # two lintel stones above it
        paksa.append((s + 0.12, s + hw + 0.42, zb + BALOK_H, zb + BALOK_H + 0.52, 'ambang'))
    rng = random.Random(6841)
    cs = [(0.0, 0.58)] + lapis(rng, 0.58, zb) + [(zb, zb + BALOK_H), (zb + BALOK_H, zb + BALOK_H + 0.52)]
    cs += lapis(rng, cs[-1][1], Z_BELAH) + lapis(rng, Z_BELAH, H_NOW - 0.40) + [(H_NOW - 0.40, H_NOW)]
    return P, K, cs, lub, paksa


def _batas_ujung(K):
    """s range of the static body (the side that does not extend) on Ibn al-Zubayr's perimeter; outside it = the 3.1 m north-west end.
    The joint is 0.45 m inside the old corner: the white cloth near that corner curves inward by up to 0.36 m when pulled."""
    return K.sc[1] + EXT + 0.45, K.P - EXT - 0.45


def zubair_body(coll):
    """Ibn al-Zubayr's building as a static body on the old footprint plus one 'drawer' per course for the 3.1 m extension to
    the north-west. Body: lower part (up to Z_BELAH, static) and upper part with the roof, rising like a telescope 12.6 -> 13.6
    (top height equals the Z scale of the grey-box, stones never stretch). Drawers: the blocks of each course that touch the
    extension with their mortar and bed; they slide out and in following jadwal_ujung(). In the final position every stone is
    exactly where a single whole building would have it (same random sequence).
    Returns: dict(bawah, inti0, gigi_bawah, atas, inti1, gigi_atas, laci, atap)."""
    P, K, cs, lub, paksa = dinding_zubair(); rng = random.Random(684); Pn = plan('now')
    bl = susun(rng, K, cs, lub, paksa, batas=(Z_BELAH, H_NOW - 0.40))
    cen = (sum(p[0] for p in P) / 4, sum(p[1] for p in P) / 4)
    mats = [mat_batu(), mat_adukan(), M('mud')]
    sa, sb = _batas_ujung(K); laci = [Kisi() for _ in cs]; badan = lambda b: b['s0'] >= sa - 1e-3 and b['s1'] <= sb + 1e-3
    lap = lambda z: next(k for k, (a, b) in enumerate(cs) if a - 1e-3 <= z < b - 1e-3)
    a0, _, _, _, n0 = walls(Pn)[0]                                     # plane of the old NW wall (d = 0)
    dal = lambda q: (q[0] - a0[0]) * n0[0] + (q[1] - a0[1]) * n0[1]
    def temu(p, q, d=0.0):                                          # point of line p-q at distance d from the old NW plane
        u = (d - dal(p)) / (dal(q) - dal(p)); return (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u)
    out = {}; atap = Buf(); n1 = np.array([*walls(P)[1][4], 0.0])
    for nama, ki_, ia, za, zb in (('kabah_zubair', 'bawah', 'inti0', 0.0, Z_BELAH), ('kabah_zubair_atas', 'atas', 'inti1', Z_BELAH, H_NOW)):
        ki, gigi = Kisi(), Kisi()
        for b in bl:
            if za - 0.01 < b['z0'] < zb - 0.01:
                hero = _di_dinding(K, b, (0, 1)); tj = ki if badan(b) else laci[lap(b['z0'])]
                blok(K, tj, rng, b, halus=hero, ds=0.045 if hero else 0.5)
                if tj is not ki and sa < b['s1'] < K.sc[2]:           # part of the long blocks that reaches into the body: static copy (2 mm deeper)
                    V, W_ = tj.V[-1], tj.W[-1]; F = tj.F[-1] - (tj.n - len(V)); F = F[W_[F, 0].mean(1) > sa]      # fills its place while the drawer is sliding
                    if len(F):
                        pakai, F = np.unique(F, return_inverse=True); gigi.add(V[pakai] - n1 * 0.002, F.reshape(-1, 4), 0, tj.B[-1][0], W_[pakai])
        adukan(K, ki, za, zb, lub, ds=0.08, s0=sa, s1=sb)
        b2 = Buf(); core = offset(P, -CORE_IN)
        if za:                                                     # top of the parapet: stones laid crosswise, seen from above
            O, I = offset(P, -0.035), offset(P, -PARAPET_T)
            for i in range(4):
                T = Puncak([O[i], O[(i + 1) % 4]], [I[i], I[(i + 1) % 4]], H_NOW - 0.010)
                for c in susun(rng, T, [(0.0, T.lebar)], belah=0.0, sd=7 + i):
                    c['tipe'] = 'biasa'; tetap = i == 2 or (i == 1 and c['s0'] >= EXT) or (i == 3 and c['s1'] <= T.P - EXT)
                    blok(T, ki if tetap else laci[-1], rng, c, halus=True, ds=0.12, gelombang=False)
            # parapet (core) and roof: cut at the old NW plane
            O, I = offset(P, -0.03), offset(P, -PARAPET_T); O1, I1, O3, I3 = temu(O[1], O[2]), temu(I[1], I[2]), temu(O[3], O[0]), temu(I[3], I[0])
            for bf, segi in ((b2, ((O1, O[2], I[2], I1), (O[2], O[3], I[3], I[2]), (O[3], O3, I3, I[3]))),
                             (atap, ((O[0], O[1], I[1], I[0]), (O[1], O1, I1, I[1]), (O3, O[0], I[0], I3)))):
                for q in segi:
                    prism(bf, q, Z_ROOF_Z - 0.2, H_NOW - 0.034, 1)
            ta = Buf(); roof_grid(ta, core, Z_ROOF_Z, slope_to=_wall_mid(P, 0, -CORE_IN), slope=0.05, rng=rng, mi=2)
            for q in ta.f:
                luar = dal(tuple(np.mean([ta.v[i][:2] for i in q], 0))) > -0.2
                (atap if luar else b2).add([ta.v[i] for i in q], [(0, 1, 2, 3)], 2)
        inti_ = [temu(core[3], core[0], -0.95), temu(core[1], core[2], -0.95), core[2], core[3]]          # behind the waiting drawer
        prism(b2, inti_, za - (1.0 if za else 0.0), Z_ROOF_Z - 0.1 if za else zb, 1, top=False, bottom=False)
        out[ki_] = ki.obj(nama, mats, coll, origin=(cen[0], cen[1], 0.0))
        out['gigi_' + ki_] = gigi.obj(nama + '_gigi', mats, coll, origin=(cen[0], cen[1], 0.0))
        out[ia] = b2.obj(nama + '_inti', mats, coll, origin=(cen[0], cen[1], 0.0))
    out['laci'] = []; A, B = offset(P, -0.03)[:2]; C, D = temu(B, offset(P, -0.03)[2], -0.35), temu(offset(P, -0.03)[3], A, -0.35)
    for k, (z0, z1) in enumerate(cs):
        adukan(K, laci[k], z0, z1, (), ds=0.08, s0=sb - K.P, s1=sa)
        if k < len(cs) - 1:                                         # mortar bed on top of the course: visible while the course above has not yet come out
            u, v = np.meshgrid(np.linspace(0, 1, 41), np.linspace(0, 1, 15), indexing='ij'); A_, B_, C_, D_ = map(np.array, (A, B, C, D))
            q = (A_ * (1 - u)[..., None] + B_ * u[..., None]) * (1 - v)[..., None] + (D_ * (1 - u)[..., None] + C_ * u[..., None]) * v[..., None]
            zz = z1 - 0.022 + 0.014 * (vn(u * 24, v * 9, 300 + k) - 0.5) * 2
            F = _grid_faces(41, 15); laci[k].add(np.concatenate([q, zz[..., None]], -1), F, 1, (0.5, 0.5, 0.5, 1.0), np.stack([u * 10, zz, 0 * u], -1))
        ob = laci[k].obj(f'kabah_zubair_ujung_{k:02d}', mats, coll, origin=(cen[0], cen[1], 0.0))
        out['laci'].append((ob, z0, z1, z0 > Z_BELAH - 0.01))
    out['atap'] = atap.obj('kabah_zubair_ujung_atap', mats, coll, origin=(cen[0], cen[1], 0.0))
    return out


# --- schedule of the north-west end: taken from the cloth simulation result, not from copied numbers ---

T_RAPAT = 13.5                   # all courses are in place before the wall is held for the close shot


def _kain_ujung():
    """Cloth in front of the NW wall per frame, straight from the detail/kiswah.py bake (the same cache file that the cloth
    module uses, so the schedule follows if the simulation changes). Returns: putih (white) {frame: (lowest hem z on the NW
    side, z, d)}, merah (red) {frame: (z, d)}; (z, d) = cloth face points with d = distance from today's NW wall plane."""
    from detail import kiswah as kw                                 # imported here: kiswah itself imports this module
    a, _, L, t, n = walls(plan('now'))[0]; f_out = era.frame(kw.T_W_OUT)
    d_ = lambda x, y: (x - a[0]) * n[0] + (y - a[1]) * n[1]
    w = kw.White(kw.Stripe()); A = w.arrays(); c0, h, _ = kw.white_frames(w, A); ca, f0, _ = kw.angkat_bake(w, A, c0[-1], h)
    putih = {}; nw = np.isin(np.broadcast_to(w.ring.wall[None], (len(w.z), w.ring.N)).ravel()[A['used']], (0,))
    for i, q in enumerate(ca):
        x = (q[:, 0] - a[0]) * t[0] + (q[:, 1] - a[1]) * t[1]; m = (d_(q[:, 0], q[:, 1]) > -0.35) & (x > -0.6) & (x < L + 0.6)
        if f0 + i < f_out:
            putih[f0 + i] = (float(q[m, 2].min()) if m.any() else 99.0, q[nw, 2], d_(q[nw, 0], q[nw, 1]))
    J, Q, _, (_, g0), _ = kw.merah_bake(); kol = J.ring.wall == 0; co = Q['pindah'][:, :, :, kol]
    muka = J.alive[:, kol] & (d_(co[0, 0], co[0, 1]) > EXT + 0.01)        # without the rows folded behind the roof wall
    return putih, {g0 + k: (q[2][muka], d_(q[0], q[1])[muka]) for k, q in enumerate(co)}


def jadwal_ujung(laci, naik):
    """Inward shift in s (m, 0 = in place, EXT = behind the old wall) of every drawer per frame.
    12.6 ->: a course starts coming out as soon as the white cloth hem on the NW side passes above it, from the ground up;
    naik(f) = how far the upper part still is below its final place (m). 18.3 ->: every course stays 5 cm behind the red cloth
    face at its own height. Returns: (keluar (out) {frame: [s]}, masuk (in) {frame: [s]}, red cloth)."""
    putih, merah = _kain_ujung(); f0, f1, fr = era.frame(TQ), era.frame(T_ZUBAIR + 1.6), era.frame(T_RAPAT); n = len(laci)
    mulai = []
    for k, (_, z0, z1, atas) in enumerate(laci):
        m = f0 + 1
        for f in sorted(putih):
            if putih[f][0] < z1 + (naik(f) if atas else 0.0) + 0.03:
                m = f + 1
        mulai.append(max(min(max(m - 1, f0 + 1), fr - 6), mulai[-1] if mulai else 0))
    akhir = [min(m + 12 - 6 * k / (n - 1), fr) for k, m in enumerate(mulai)]
    def sembunyi(k, f):                                            # while still covered: 4.5 cm behind the white cloth at its height
        _, z0, z1, atas = laci[k]; dz = naik(f) if atas else 0.0; _, z, d = putih.get(f, (0, np.zeros(1), np.ones(1)))
        m = (z > z0 + dz - 0.08) & (z < z1 + dz + 0.08)
        return EXT + (max(0.0, 0.045 - float(d[m].min())) if m.any() else 0.0)
    keluar = {}; awal = [sembunyi(k, m) for k, m in enumerate(mulai)]
    for f in range(f0, f1 + 1):
        s = [sembunyi(k, f) if f <= m else awal[k] * (1 - float(_ss(f, m, e))) for k, (m, e) in enumerate(zip(mulai, akhir))]
        for k, (_, z0, z1, atas) in enumerate(laci):                # the upper courses are still nested inside the lower part: do not get ahead of them
            if atas:
                za, zb = z0 + naik(f), z1 + naik(f)
                s[k] = max([s[k]] + [s[j] for j, (_, a, b, at) in enumerate(laci) if not at and a < zb and b > za])
        keluar[f] = s
    masuk, x = {}, [EXT] * n
    for f in sorted(merah)[1:]:
        z, d = merah[f]; zr = float(z.min())
        for k, (_, z0, z1, atas) in enumerate(laci):
            a, b = (z0 - 0.15, z1 - 0.10) if k == n - 1 else (z0 - 0.05, z1 + 0.05)
            m = (z > a) & (z < b)
            if not m.any():
                m = z < zr + 0.4                                    # below the raised hem: follow the edge of the hem
            x[k] = max(min(x[k], float(d[m].min()) - 0.05), -0.03)
        masuk[f] = [EXT - q for q in x]
    return keluar, masuk, merah


def _kunci_laci(ob, asal, keluar, masuk, naik, susut, turun_masuk=0.0, tambah=None, hilang=None, tertutup=False):
    """Location and scale keys per frame for one drawer. asal = object origin; keluar/masuk (out/in) {frame: s}. While sliding the
    drawer is slightly slimmer (3.8 cm; going in 7 cm, inside the cloth) so its face stays behind the body face; tertutup = courses
    waiting behind the white cloth: 26 cm slimmer, because the cloth at both corners curves inward; susut(f) = scale of
    the nested upper part."""
    P = plan('zubair'); od = np.array(_wall_mid(P, 0)); c = np.array([sum(p[i] for p in P) / 4 for i in (0, 1)]); n = np.array(walls(plan('now'))[0][4])
    o = np.array(asal[:2]); jalur = {}
    def pasang(f, s, su, dz, penuh):
        si = 1 - (0.014 if penuh else 0.0075 * min(1.0, s / 0.08) + (0.045 * min(max(s - EXT + 0.25, 0.0) / 0.25, 1.0) if tertutup else 0.0))
        q = c + su * (od + si * (o - od) - s * n - c); jalur[f] = (q[0], q[1], asal[2] + dz, su * si)
    for f, s in keluar.items():
        pasang(f, s, susut(f), naik(f) + (tambah(f) if tambah else 0.0), False)
    if masuk:
        f0 = min(masuk); pasang(f0 - 1, 0.0, 1.0, 0.0, False)
        for f, s in masuk.items():
            if hilang is None or f <= hilang:
                pasang(f, s, 1.0, turun_masuk, True)
    for f, (x, y, z, s) in sorted(jalur.items()):
        ob.location = (x, y, z); ob.scale = (s, s, 1.0)
        ob.keyframe_insert('location', frame=f); ob.keyframe_insert('scale', index=0, frame=f); ob.keyframe_insert('scale', index=1, frame=f)
    for fc in era._fcurves(ob.animation_data.action):
        if fc.data_path in ('location', 'scale'):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'


def _tampak(ob, f0, f1):
    """Like gk._key_vis, but the limit is a frame number (f1 = first hidden frame)."""
    gk._key_vis(ob, (f0 - 1) / era.FPS, (f1 - 1) / era.FPS)


def pasir_kaki(coll):
    """Sand collected at the foot of Ibn al-Zubayr's walls (8-30 cm wide, 1-5 cm high), so that stone does not meet ground in
    a clean line; broken at the door sills."""
    P, K, cs, lub, paksa = dinding_zubair(); ki = Kisi(); n = int(K.P / 0.09); s = np.linspace(0, K.P, n + 1)
    pas = np.ones(n + 1)
    for a, b, za, zb in lub:
        if za == 0.0:
            pas *= 1 - _ss(s, a - 0.25, a) * (1 - _ss(s, b, b + 0.25))
    h = (0.012 + 0.045 * vn(s * 0.9, 1.0, 5) ** 2 + 0.012 * vn(s * 4, 2.0, 6)) * pas; w = 0.08 + 0.22 * vn(s * 0.7, 3.0, 7)
    h[-1], w[-1] = h[0], w[0]; u = np.linspace(0, 1, 7)
    S, U = np.meshgrid(s, u, indexing='ij'); Y = -0.03 + (w[:, None] + 0.03) * U; Z = h[:, None] * (1 - _ss(U, 0, 1)) - 0.004 * U - 0.012 * (1 - pas[:, None])
    V = K.at(S, Y, Z); F = _grid_faces(n + 1, 7)[:, ::-1]; sa, sb = _batas_ujung(K); out = []
    m = S.ravel()[F].mean(1); m = (m > sa) & (m < sb)                       # north-west end: grows once the lowest course is in place
    for nama, F_ in (('kabah_zubair_pasir', F[m]), ('kabah_zubair_pasir_ujung', F[~m])):
        ki = Kisi(); ki.add(V, F_, 0, (0.5, 0.5, 0.5, 0.0), np.stack([S, Z, 0 * S], -1)); out.append(ki.obj(nama, [M('sand')], coll))
    return out


# --- door parts in the wall's local coordinates (x along the wall, y outward, z height) ---

class Dinding:
    """Local frame of one wall + makers of small shapes into one Buf."""

    def __init__(self, buf, a, t, n):
        self.b, self.a, self.t, self.n = buf, a, t, n

    def p(self, x, y, z):
        return wall_pt(self.a, self.t, self.n, x, y, z)

    def kotak(self, x0, x1, y0, y1, z0, z1, c=0.004, mi=0):
        """Box with all four front edges chamfered by c."""
        q = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        c = min(c, (x1 - x0) * 0.4, (z1 - z0) * 0.4, abs(y1 - y0) * 0.9)
        qi = [(x0 + c, z0 + c), (x1 - c, z0 + c), (x1 - c, z1 - c), (x0 + c, z1 - c)]
        vs = [self.p(x, y0, z) for x, z in q] + [self.p(x, y1 - c, z) for x, z in q] + [self.p(x, y1, z) for x, z in qi]
        f = [(3, 2, 1, 0), (8, 9, 10, 11)]
        for i in range(4):
            j = (i + 1) % 4; f += [(i, j, 4 + j, 4 + i), (4 + i, 4 + j, 8 + j, 8 + i)]
        self.b.add(vs, f, mi)

    def poligon(self, pts, y0, y1, c=0.004, mi=0):
        """Notched (x, z) polygon (may be a star) extruded y0 -> y1 with edges sloping c towards the centre."""
        m = len(pts); cx = sum(p[0] for p in pts) / m; cz = sum(p[1] for p in pts) / m
        def dalam(x, z):
            L = math.hypot(x - cx, z - cz) or 1.0; k = max(0.0, 1 - c / L); return (cx + (x - cx) * k, cz + (z - cz) * k)
        vs = [self.p(x, y0, z) for x, z in pts] + [self.p(*(lambda q: (q[0], y1, q[1]))(dalam(x, z))) for x, z in pts] + [self.p(cx, y1, cz)]
        f = [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)] + [(m + i, m + (i + 1) % m, 2 * m) for i in range(m)]
        self.b.add(vs, f, mi)

    def bintang(self, cx, cz, r, y0, y1, n=8, dal=0.765, c=0.004, mi=0, putar=0.0):
        """n-pointed star (two stacked squares for n = 8)."""
        pts = []
        for i in range(2 * n):
            a = putar + math.pi * i / n; k = r if i % 2 == 0 else r * dal
            pts.append((cx + k * math.cos(a), cz + k * math.sin(a)))
        self.poligon(pts, y0, y1, c, mi)

    def gelang(self, cx, cz, R, r, y, seg=24, sisi=8, mi=0, miring=0.0):
        """Upright ring (torus) parallel to the wall; miring = lower part tilted away from the wall."""
        vs, f = [], []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            for j in range(sisi):
                b = 2 * math.pi * j / sisi; k = R + r * math.cos(b)
                z = k * math.sin(a)
                vs.append(self.p(cx + k * math.cos(a), y + r * math.sin(b) - miring * (z - R), cz + z))
        for i in range(seg):
            for j in range(sisi):
                i1, j1 = (i + 1) % seg, (j + 1) % sisi
                f.append((i * sisi + j, i1 * sisi + j, i1 * sisi + j1, i * sisi + j1))
        self.b.add(vs, f, mi)

    def paku(self, cx, cz, r, y, h=None, seg=8, mi=0):
        """Round-headed nail (flattened hemisphere)."""
        h = h or r * 0.6
        vs = [self.p(cx + r * math.cos(2 * math.pi * i / seg), y, cz + r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        vs += [self.p(cx + 0.7 * r * math.cos(2 * math.pi * i / seg), y + 0.7 * h, cz + 0.7 * r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
        vs.append(self.p(cx, y + h, cz))
        f = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)] + [(seg + i, seg + (i + 1) % seg, 2 * seg) for i in range(seg)]
        self.b.add(vs, f, mi)

    def bingkai(self, x0, x1, z0, z1, w, y0, y1, c=0.006, mi=0):
        """Rectangular frame (four strips) w wide inwards."""
        self.kotak(x0, x1, y0, y1, z1 - w, z1, c, mi); self.kotak(x0, x1, y0, y1, z0, z0 + w, c, mi)
        self.kotak(x0, x0 + w, y0, y1, z0 + w, z1 - w, c, mi); self.kotak(x1 - w, x1, y0, y1, z0 + w, z1 - w, c, mi)


def daun_jati(V, H, xd, w, z0, h, y, rng, palang=5, engsel=(0.12, 0.5, 0.88), papan=4, mi_besi=1, z_gelang=1.25):
    """Two teak plank leaves: vertical planks of unequal width, nailed horizontal battens, middle cover strip, iron strap hinges,
    pull rings and locking bar. V: Dinding for timber with vertical grain, H: for timber with horizontal grain and iron."""
    for sisi in (-1, 1):
        lw = w / 2 - 0.004; x0 = xd + (0.002 if sisi > 0 else -0.002 - lw)
        ws = [rng.uniform(0.8, 1.25) for _ in range(papan)]; f = lw / sum(ws); x = x0
        for q in ws:
            V.kotak(x + 0.002, x + q * f - 0.002, y - 0.07, y + rng.uniform(-0.004, 0.003), z0 + rng.uniform(0.004, 0.012), z0 + h - 0.006, 0.005, 0)
            x += q * f
        for k in range(palang):
            zb = z0 + h * (0.055 + 0.89 * k / (palang - 1)); t2 = 0.075 if k in (0, palang - 1) else 0.062
            H.kotak(x0 + 0.012, x0 + lw - 0.045 if sisi < 0 else x0 + lw - 0.012, y, y + 0.034, zb - t2, zb + t2, 0.007, 0) if sisi < 0 else \
                H.kotak(x0 + 0.045, x0 + lw - 0.012, y, y + 0.034, zb - t2, zb + t2, 0.007, 0)
            m = 7
            for i in range(m):
                for dz in (-0.028, 0.028):
                    H.paku(x0 + 0.075 + (lw - 0.15) * i / (m - 1) + rng.uniform(-0.004, 0.004), zb + dz + rng.uniform(-0.003, 0.003), 0.014, y + 0.034, 0.011, 8, mi_besi)
        tepi = x0 + lw if sisi > 0 else x0                         # hinge side
        for e in engsel:                                           # iron strap with a tapered end
            zb = z0 + h * e + 0.16; pj = lw * 0.82; hh = 0.032
            pts = [(tepi, zb - hh), (tepi - sisi * pj * 0.86, zb - hh * 0.75), (tepi - sisi * pj * 0.91, zb - hh * 1.5), (tepi - sisi * pj, zb),
                   (tepi - sisi * pj * 0.91, zb + hh * 1.5), (tepi - sisi * pj * 0.86, zb + hh * 0.75), (tepi, zb + hh)]
            vs = [H.p(px, y - 0.002, pz) for px, pz in pts] + [H.p(px, y + 0.009, pz) for px, pz in pts]; m = len(pts)
            fc = [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)] + [(m, m + 1, m + 5, m + 6), (m + 1, m + 2, m + 4, m + 5), (m + 2, m + 3, m + 4)]
            H.b.add(vs, fc, mi_besi)
            for i in range(5):
                H.paku(tepi - sisi * (0.05 + pj * 0.17 * i), zb, 0.013, y + 0.009, 0.009, 8, mi_besi)
        cx = xd + sisi * 0.17; zg = z0 + z_gelang                  # pull ring on a star plate
        H.bintang(cx, zg + 0.075, 0.062, y, y + 0.010, mi=mi_besi); H.paku(cx, zg + 0.075, 0.022, y + 0.010, 0.022, 10, mi_besi)
        H.gelang(cx, zg, 0.075, 0.0095, y + 0.030, mi=mi_besi, miring=0.12)
    V.kotak(xd - 0.046, xd + 0.046, y - 0.01, y + 0.028, z0 + 0.01, z0 + h - 0.008, 0.012, 0)          # cover strip over the meeting joint
    zk = z0 + z_gelang + 0.30                                      # locking bar
    H.kotak(xd - 0.30, xd + 0.26, y + 0.030, y + 0.052, zk - 0.022, zk + 0.022, 0.006, mi_besi)
    for x in (-0.24, -0.09, 0.09, 0.2):
        H.kotak(xd + x - 0.02, xd + x + 0.02, y, y + 0.066, zk - 0.036, zk + 0.036, 0.008, mi_besi)


def door_zubair(name, wall_i, u, coll, seed):
    """Ground-level door (leaf 11 cubits): stepped teak frame inside the stone opening, timber lintel beam embedded in the
    wall, stone sill. Two objects by grain direction (vertical, horizontal)."""
    P = plan('zubair'); a, b, L, t, n = walls(P)[wall_i]
    d = DOOR_Z; xd = u * L; rng = random.Random(seed); hw = d['w'] / 2; fr = d['fr']; z0, h = d['z0'], d['h']
    bv, bh = Buf(), Buf(); V, H = Dinding(bv, a, t, n), Dinding(bh, a, t, n)
    for sd in (-1, 1):                                             # two-step frame posts
        x0, x1 = (xd + hw, xd + hw + fr) if sd > 0 else (xd - hw - fr, xd - hw)
        luar = (x0 + fr * 0.45, x1 - 0.004) if sd > 0 else (x0 + 0.004, x1 - fr * 0.45)
        dal = (x0, x0 + fr * 0.45) if sd > 0 else (x1 - fr * 0.45, x1)
        V.kotak(*luar, -0.34, -0.012, 0.0, z0 + h + fr - 0.004, 0.008); V.kotak(*dal, -0.34, -0.060, 0.0, z0 + h + 0.02, 0.010)
    H.kotak(xd - hw - fr + 0.004, xd + hw + fr - 0.004, -0.34, -0.018, z0 + h + fr * 0.42, z0 + h + fr - 0.004, 0.008)
    H.kotak(xd - hw - 0.02, xd + hw + 0.02, -0.34, -0.062, z0 + h, z0 + h + fr * 0.44, 0.010)
    zb = z0 + h + fr                                               # lintel beam: two rough stacked timbers
    for k, (za, zc) in enumerate(((zb + 0.004, zb + BALOK_H * 0.53), (zb + BALOK_H * 0.53 + 0.006, zb + BALOK_H - 0.006))):
        H.kotak(xd - hw - fr - 0.41 + 0.05 * k, xd + hw + fr + 0.40 - 0.07 * k, -0.30, 0.004 + 0.006 * k, za, zc, 0.014)
    daun_jati(V, H, xd, d['w'], z0, h - 0.004, -0.19, rng, palang=7, papan=4, z_gelang=1.22)
    H.kotak(xd - hw - fr - 0.02, xd + hw + fr + 0.02, -0.40, 0.020, -0.05, z0 - 0.004, 0.014, 2)
    o1 = teak(bv.obj(name, [mat_jati(), mat_iron(), mat_batu()], coll, recalc=True))
    o2 = teak(bh.obj(name + '_palang', [mat_jati(), mat_iron(), mat_batu()], coll, recalc=True), (t[0], t[1], 0.0))
    return [o1, o2]

def hijr_mesh(name, coll, mat, z_side=1.02, h=1.3, flat=False):
    """Hijr wall as a swept cross-section (vertical sides, rounded top) along the centre line of the U.
    Footprint = OSM ring 315911894 (smoothed), same as the grey-box."""
    pts = osm.way_xy(315911894)[:-1]
    inner, outer = pts[:11], pts[11:][::-1]           # inner arc (near the Ka'bah) and outer arc, from the east end
    N = 64
    A, B = _resample(inner, N), _resample(outer, N)
    if flat:   # early stone wall: vertical sides, flat top with slightly chamfered edges
        c = 0.06
        prof = [(0.0, 0.0), (0.0, h - c), (c, h), (1.0 - c, h), (1.0, h - c), (1.0, 0.0)]
    else:      # marble: rounded top
        prof = [(0.0, 0.0), (0.0, z_side)]
        for k in range(1, 8):
            th = math.pi * k / 8
            prof.append((0.5 - 0.5 * math.cos(th), z_side + (h - z_side) * math.sin(th)))
        prof += [(1.0, z_side), (1.0, 0.0)]
    m = len(prof)
    vs = []
    for i in range(N):
        for u, z in prof:
            vs.append((A[i][0] + (B[i][0] - A[i][0]) * u, A[i][1] + (B[i][1] - A[i][1]) * u, z))
    f = [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(N - 1) for j in range(m - 1)]
    f += [tuple(reversed(range(m))), tuple((N - 1) * m + j for j in range(m))]
    b = Buf(); b.add(vs, f, 0)
    ob = b.obj(name, [mat], coll, origin=(0, 0, 0), smooth=not flat)
    return ob


def _resample(pts, N):
    """Points evenly spaced by arc length on a Catmull-Rom smoothed polyline."""
    dense = []
    P = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(8):
            s = k / 8
            dense.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * s + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * s * s
                                      + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * s ** 3) for j in range(2)))
    dense.append(pts[-1])
    cum = [0.0]
    for p, q in zip(dense, dense[1:]):
        cum.append(cum[-1] + math.dist(p, q))
    out, j = [], 0
    for i in range(N):
        s = cum[-1] * i / (N - 1)
        while j < len(cum) - 2 and cum[j + 1] < s:
            j += 1
        u = (s - cum[j]) / max(1e-9, cum[j + 1] - cum[j])
        out.append((dense[j][0] + (dense[j + 1][0] - dense[j][0]) * u, dense[j][1] + (dense[j + 1][1] - dense[j][1]) * u))
    return out


def maqam_stone(coll, mx, my):
    """Maqam stone: a rough stone block +-0.40 x 0.38 x 0.50 m (rounded corners, worn surface) on a slab;
    footprint stays within the 0.9 m box of the grey-box."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    pn = 5.0                                               # p-norm: 2 = sphere, large = sharp cube
    for v in bm.verts:
        x, y, z = v.co
        q = (abs(x) ** pn + abs(y) ** pn + abs(z) ** pn) ** (1 / pn)
        x, y, z = x / q, y / q, z / q
        k = 1 + 0.035 * math.sin(3 * x + 1) * math.cos(4 * y + 2) + 0.025 * math.sin(6 * z + 3 * x) + 0.012 * math.sin(11 * y + 5 * z)
        v.co = (x * 0.20 * k, y * 0.19 * k, z * 0.25 * k + 0.12 + 0.25 - 0.01)
    me = bpy.data.meshes.new('maqam_batu'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('maqam_batu', me); ob.location = (mx, my, 0); coll.objects.link(ob)
    me.materials.append(_mat('kaaba_maqam', (0.23, 0.19, 0.13), 0.88, bump=0.6, scale=22.0))   # linear: dull yellowish limestone
    sb = Buf(); prism(sb, [(mx - 0.45, my - 0.45), (mx + 0.45, my - 0.45), (mx + 0.45, my + 0.45), (mx - 0.45, my + 0.45)], 0.0, 0.12, 0)
    s = sb.obj('maqam_lempeng', [mat_stone()], coll)
    _bevel(s, 0.02)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return geo.join([ob, s], 'maqam_batu')


# ---------------------------------------------------------------- al-Hajjaj's Ka'bah to today (18.3 s ->)

def kini_body(coll):
    """Today's body: real granite courses at the foot (up to 0.9 m, all walls: the strip below the cloth hem) and on the door
    wall up to above the lintel (around the door it is visible through the cloth opening); the rest is always covered by
    cloth, so a flat wall of the same material is enough. The former west door is blocked with smaller stones. Marble roof,
    parapet, teak cloth binding beams."""
    P = plan('now'); K = Keliling(P); W = walls(P); rng = random.Random(693); d = DOOR_N
    cen = (sum(p[0] for p in P) / 4, sum(p[1] for p in P) / 4)
    s = K.sc[1] + d['u'] * W[1][2]; hw = d['w'] / 2 + d['fr'] - 0.05
    zb = d['z0'] + d['tinggi']
    lub = [(s - hw, s + hw, d['z0'] - 0.10, zb)]
    paksa = [(s - hw - 0.5, s + hw + 0.45, zb, zb + 0.46, 'ambang')]
    sb = K.sc[3] + 0.14 * W[3][2]                                       # Ibn al-Zubayr's west door, blocked with stone
    cs = [(0.0, 0.55)] + lapis(rng, 0.55, d['z0'] - 0.10) + lapis(rng, d['z0'] - 0.10, zb) + [(zb, zb + 0.46)] + lapis(rng, zb + 0.46, 7.0)
    ki = Kisi(); bl = susun(rng, K, cs, lub, paksa)
    for b in bl:
        pintu = b['z0'] > d['z0'] - 1.2 and abs((b['s0'] + b['s1']) / 2 - s) < 3.2
        if b['z0'] < 0.9 or pintu:
            hero = _di_dinding(K, b, (1, 2)) and (b['z0'] < 0.5 or pintu)
            blok(K, ki, rng, b, halus=hero, ds=0.06 if hero else 0.6)
    for zz in range(2):                                                 # infill of the west door: smaller stones in the lowest courses
        for q in range(4):
            blok(K, ki, rng, dict(s0=sb - 0.95 + 0.475 * q, s1=sb - 0.475 + 0.475 * q, z0=0.02 + 0.44 * zz, z1=0.46 + 0.44 * zz, nada=0.3, jenis=0.6), halus=False, ds=0.4)
    adukan(K, ki, 0.0, 7.0, lub, ds=0.16)
    adukan(K, ki, 7.0, H_NOW, (), ds=1.2, mi=0)
    mats = [mat_batu(), mat_adukan()]
    ob = ki.obj('kabah_kini', mats, coll, origin=(cen[0], cen[1], 0.0))
    # core, parapet, roof floor
    b2 = Buf(); core = offset(P, -0.30); dal = offset(P, -PARAPET_N)
    prism(b2, core, 0.0, Z_ROOF_N - 0.05, 0, top=False, bottom=False)
    ring_prism(b2, offset(P, -0.03), dal, Z_ROOF_N - 0.05, H_NOW - 0.10, 1)
    roof_grid(b2, dal, Z_ROOF_N, slope_to=_wall_mid(P, 0, -PARAPET_N), slope=0.06, rng=rng, noise=0.003, mi=2)
    ax = math.atan2(W[1][3][1], W[1][3][0])
    inti = b2.obj('kabah_kini_atap', [mat_batu(), mat_marmer_tua(), mat_atap(ax)], coll, origin=(cen[0], cen[1], 0.0), recalc=False)
    out = [ob, inti] + atap_kelengkapan(P, coll, ax)
    return out


def atap_kelengkapan(P, coll, ax):
    """Parapet capping of marble slabs, teak kiswah binding beams on the inner side with iron rings, stair hatch
    cover near the Iraqi corner."""
    W = walls(P); out = []; rng = random.Random(1040)
    lem = Buf()
    for i, (a, b, L, t, n) in enumerate(W):                             # cover slabs, joints every +-0.9 m
        D = Dinding(lem, a, t, n); m = round((L - 0.9) / 0.9)
        xs = [0.45 + (L - 0.9) * k / m for k in range(m + 1)]
        for x0, x1 in zip(xs, xs[1:]):
            vs = [D.p(x, y, z) for x in (x0 + 0.003, x1 - 0.003) for y, z in ((-0.012, H_NOW - 0.105), (-0.012, H_NOW - 0.035), (-0.03, H_NOW - 0.018),
                                                                    (-PARAPET_N - 0.03, H_NOW - 0.030), (-PARAPET_N - 0.03, H_NOW - 0.105))]
            lem.add(vs, [(k, (k + 1) % 5, 5 + (k + 1) % 5, 5 + k) for k in range(5)] + [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)], 0)
        c = P[i]; n0 = W[i - 1][4]                                      # corner slab
        O, I = offset(P, -0.012)[i], offset(P, -PARAPET_N - 0.03)[i]
        t0 = W[i - 1][3]
        q = [O, (O[0] + t[0] * 0.435, O[1] + t[1] * 0.435), (I[0], I[1]), (O[0] - t0[0] * 0.435, O[1] - t0[1] * 0.435)]
        prism(lem, q, H_NOW - 0.105, H_NOW - 0.020, 0)
    out.append(lem.obj('kabah_kini_penutup', [mat_marmer_tua()], coll, recalc=True))
    for nama, ws in (('kabah_kini_balok_a', (1, 3)), ('kabah_kini_balok_b', (0, 2))):   # teak beam on the inner side of the parapet
        bb = Buf()
        for i in ws:
            a, b, L, t, n = W[i]; D = Dinding(bb, a, t, n); y1 = -PARAPET_N - 0.035
            D.kotak(PARAPET_N + 0.05, L - PARAPET_N - 0.05, y1 - 0.14, y1, H_NOW - 0.26, H_NOW - 0.10, 0.012, 0)
            for k in range(int(L / 0.6)):
                x = PARAPET_N + 0.35 + 0.6 * k
                if x < L - PARAPET_N - 0.2:
                    D.kotak(x - 0.022, x + 0.022, y1 - 0.15, y1 + 0.012, H_NOW - 0.27, H_NOW - 0.088, 0.004, 2)      # iron strap
                    # ring lying on top of the beam
                    vs, f = [], []
                    for g in range(12):
                        an = 2 * math.pi * g / 12
                        for j in range(5):
                            bj = 2 * math.pi * j / 5; rr = 0.042 + 0.007 * math.cos(bj)
                            vs.append(D.p(x + rr * math.cos(an), y1 - 0.07 + rr * math.sin(an), H_NOW - 0.080 + 0.007 * math.sin(bj)))
                    for g in range(12):
                        for j in range(5):
                            f.append((g * 5 + j, ((g + 1) % 12) * 5 + j, ((g + 1) % 12) * 5 + (j + 1) % 5, g * 5 + (j + 1) % 5))
                    bb.add(vs, f, 1)
        out.append(teak(bb.obj(nama, [mat_jati(), mat_kuningan(), mat_iron()], coll, recalc=True), (W[ws[0]][3][0], W[ws[0]][3][1], 0.0)))
    # cover of the roof stair hatch, near the Iraqi corner (NE wall, from the Iraqi end)
    a, b, L, t, n = W[1]; hb = Buf(); D = Dinding(hb, a, t, n)
    D.kotak(0.95, 2.25, -2.10, -1.02, Z_ROOF_N - 0.05, Z_ROOF_N + 0.16, 0.015, 0)
    for k in range(3):
        D.kotak(1.00 + 0.41 * k, 1.38 + 0.41 * k, -2.05, -1.07, Z_ROOF_N + 0.16, Z_ROOF_N + 0.195, 0.010, 1)
    out.append(hb.obj('kabah_kini_tingkap', [mat_marmer_tua(), mat_jati()], coll, recalc=True))
    return out


def syadzarwan_profil():
    """Profile (distance from wall face, height) of the sloping marble base; footprint 0.60 m and height 0.35 m as in the grey-box."""
    return [(0.60, 0.0), (0.60, 0.060), (0.585, 0.078), (0.10, 0.325), (0.045, 0.350), (-0.02, 0.350), (-0.02, 0.0)]


def cincin_syadzarwan():
    """Kiswah tie points: [(x, y, z), outward normal] of every brass ring on the shadharwan (three sides, +-0.75 m)."""
    out = []
    for i in (1, 2, 3):
        a, b, L, t, n = walls(plan('now'))[i]; m = round((L - 0.7) / 0.75)
        for k in range(m + 1):
            out.append((wall_pt(a, t, n, 0.35 + (L - 0.7) * k / m, 0.20, 0.300), n))
    return out


def syadzarwan(coll):
    """Sloping marble base on the NE, SE, SW sides (the Hijr side has none): +-0.95 m slabs tightly joined, mitred corners, dark
    grout bed, brass rings in round seats."""
    P = plan('now'); W = walls(P); pr = syadzarwan_profil(); b = Buf(); rng = random.Random(41); m = len(pr)
    for i in (1, 2, 3):
        a, bb, L, t, n = W[i]
        # miter: at a corner shared by two sides, the slab end extends in proportion to the y distance
        def ujung(j):          # miter slope at corner j
            n0, n1 = W[j - 1][4], W[j][4]; return math.tan(math.acos(max(-1, min(1, n0[0] * n1[0] + n0[1] * n1[1]))) / 2)
        e0 = ujung(i) if i > 1 else 0.0; e1 = ujung((i + 1) % 4) if i < 3 else 0.0
        k = round(L / 0.95); xs = [0.0]
        for q in range(k):
            xs.append(xs[-1] + rng.uniform(0.85, 1.15))
        xs = [x * L / xs[-1] for x in xs]
        for q in range(k):
            vs = []
            for u, (xx, sg) in enumerate(((xs[q], 1), (xs[q + 1], -1))):
                for y, z in pr:
                    x = xx + sg * 0.0025
                    if u == 0 and q == 0: x = xx - e0 * max(y, 0.0) + (0.0015 if e0 else 0)
                    if u == 1 and q == k - 1: x = xx + e1 * max(y, 0.0) - (0.0015 if e1 else 0)
                    vs.append(wall_pt(a, t, n, x, y, z + (0.0 if z == 0.0 else rng.uniform(-0.0012, 0.0012))))
            f = [(j, (j + 1) % m, m + (j + 1) % m, m + j) for j in range(m)] + [tuple(range(m)), tuple(reversed(range(m, 2 * m)))]
            b.add(vs, f, 0)
        D = Dinding(b, a, t, n)                                      # grout below the surface
        vs = [wall_pt(a, t, n, x, y * 0.985 - 0.004, z * 0.985) for x in (0.01, L - 0.01) for y, z in pr]
        b.add(vs, [(j, (j + 1) % m, m + (j + 1) % m, m + j) for j in range(m)] + [tuple(range(m)), tuple(reversed(range(m, 2 * m)))], 1)
    for (c, n) in cincin_syadzarwan():
        t = (n[1], -n[0]); sl = math.atan2(0.247, 0.485); up = (n[0] * math.sin(sl), n[1] * math.sin(sl), math.cos(sl))   # normal of the sloping face
        dn = (n[0] * math.cos(sl), n[1] * math.cos(sl), -math.sin(sl))
        c = (c[0], c[1], 0.325 - (0.20 - 0.10) * 0.247 / 0.485)
        Q = lambda x, y, h: tuple(c[j] + (t[j] if j < 2 else 0.0) * x + dn[j] * y + up[j] * h for j in range(3))
        sg = 12
        vs = [Q(0.034 * math.cos(2 * math.pi * k / sg), 0.034 * math.sin(2 * math.pi * k / sg), 0.0) for k in range(sg)]
        vs += [Q(0.026 * math.cos(2 * math.pi * k / sg), 0.026 * math.sin(2 * math.pi * k / sg), 0.014) for k in range(sg)] + [Q(0, 0, 0.020)]
        b.add(vs, [(k, (k + 1) % sg, sg + (k + 1) % sg, sg + k) for k in range(sg)] + [(sg + k, sg + (k + 1) % sg, 2 * sg) for k in range(sg)], 2)
        vs, f = [], []                                                # ring lying flat on the sloping face, slightly raised
        for g in range(20):
            an = 2 * math.pi * g / 20
            for j in range(7):
                bj = 2 * math.pi * j / 7; rr = 0.050 + 0.0065 * math.cos(bj)
                vs.append(Q(rr * math.cos(an), 0.050 + rr * math.sin(an), 0.012 + 0.0065 * math.sin(bj)))
        for g in range(20):
            for j in range(7):
                f.append((g * 7 + j, ((g + 1) % 20) * 7 + j, ((g + 1) % 20) * 7 + (j + 1) % 7, g * 7 + (j + 1) % 7))
        b.add(vs, f, 2)
    return b.obj('syadzarwan', [mat_marmer_tua(), mat_nat(), mat_kuningan()], coll, recalc=True)


# --- NE wall door per era: same outer envelope for all (DOOR_N), so one opening in the cloth is enough ---

def _kusen_kini(D, xd, mi, z_daun, h_daun, hias=None, lengkap=True):
    """Stepped frame projecting from the wall: three bands, lower the further in; sill; door head."""
    d = DOOR_N; hw = d['w'] / 2; fr = d['fr']; z0 = d['z0']; zt = z0 + d['tinggi']; pr = d['proud']
    for y1, w0, w1 in ((pr, 1.0, 0.52), (pr * 0.62, 0.52, 0.24), (pr * 0.25, 0.24, 0.0)):
        for sg in (-1, 1):
            xa, xb = sorted((xd + sg * (hw + fr * w1), xd + sg * (hw + fr * w0)))
            D.kotak(xa, xb, -0.28, y1, z0 - 0.02, zt - 0.02 - fr * (1 - w0), 0.007, mi)
        D.kotak(xd - hw - fr * w0, xd + hw + fr * w0, -0.28, y1 + 0.001, zt - fr * (1 - w1) - 0.02, zt - fr * (1 - w0) - 0.02, 0.007, mi)
    if hias is not None:                                          # row of studs on the outer board
        nk = round(d['tinggi'] / 0.115)
        for k in range(nk + 1):
            z = z0 + 0.05 + (d['tinggi'] - 0.14) * k / nk
            for sg in (-1, 1):
                D.paku(xd + sg * (hw + fr * 0.76), z, 0.020, pr, 0.013, 10, hias)
        nx = 16
        for k in range(1, nx):
            D.paku(xd - hw - fr * 0.76 + (2 * hw + fr * 1.52) * k / nx, zt - 0.02 - fr * 0.24, 0.020, pr, 0.013, 10, hias)


def door_jati_kini(coll):
    """Al-Hajjaj's door (18.3-30 s): teak frame, two teak plank leaves with iron straps, sill 1.94 m, stone lower sill."""
    P = plan('now'); a, b, L, t, n = walls(P)[1]; d = DOOR_N; xd = d['u'] * L; rng = random.Random(694); hw = d['w'] / 2; fr = d['fr']
    bv, bh = Buf(), Buf(); V, H = Dinding(bv, a, t, n), Dinding(bh, a, t, n); zt = d['z0'] + d['tinggi']
    for y1, w0, w1 in ((d['proud'], 1.0, 0.45), (d['proud'] * 0.45, 0.45, 0.0)):
        for sg in (-1, 1):
            xa, xb = sorted((xd + sg * (hw + fr * w1), xd + sg * (hw + fr * w0)))
            V.kotak(xa, xb, -0.28, y1, d['z0'], zt - 0.02, 0.009, 0)
    hd = d['z0'] + d['h']                                         # door head: lintel beam, sliding board, upper beam
    H.kotak(xd - hw - fr, xd + hw + fr, -0.28, d['proud'] + 0.012, zt - 0.15, zt, 0.012, 0)
    H.kotak(xd - hw, xd + hw, -0.28, d['proud'] * 0.45 + 0.004, hd, hd + 0.13, 0.010, 0)
    H.kotak(xd - hw, xd + hw, -0.28, -0.03, hd + 0.13, zt - 0.15, 0.006, 0)
    for k in range(5):
        H.bintang(xd - hw + 0.19 + 0.38 * k, (hd + 0.13 + zt - 0.15) / 2, 0.055, -0.03, -0.018, mi=0)
    daun_jati(V, H, xd, d['w'], d['z0'], d['h'], -0.06, rng, palang=5, papan=4, engsel=(0.10, 0.48, 0.83), z_gelang=1.15)
    H.kotak(xd - hw - fr - 0.07, xd + hw + fr + 0.07, -0.28, d['proud'] + 0.05, d['z0'] - 0.10, d['z0'], 0.014, 2)     # stone sill
    o1 = teak(bv.obj('pintu_kini', [mat_jati(), mat_iron(), mat_batu()], coll, recalc=True))
    o2 = teak(bh.obj('pintu_kini_palang', [mat_jati(), mat_iron(), mat_batu()], coll, recalc=True), (t[0], t[1], 0.0))
    return [o1, o2]


def door_logam(name, coll, dasar, hias, ukir, ambang, panel, z_daun):
    """Metal-clad door (Ottoman: silver with gilded ornament; from 58.5 s: gold). Purely geometric raised ornament:
    stepped frames, eight-pointed stars, circles, studs, lozenges. panel: relative height of each panel."""
    P = plan('now'); a, b, L, t, n = walls(P)[1]; d = DOOR_N; xd = d['u'] * L; hw = d['w'] / 2
    bf = Buf(); D = Dinding(bf, a, t, n); zt = d['z0'] + d['tinggi']; fr = d['fr']
    _kusen_kini(D, xd, 0, z_daun, d['h'], hias=1)
    za, zb = z_daun, z_daun + d['h']; y = -0.055
    if za > d['z0'] + 0.03:                                       # panel below the door (the sill is now higher)
        D.kotak(xd - hw, xd + hw, -0.28, 0.0, d['z0'], za - 0.012, 0.010, 0); D.bingkai(xd - hw + 0.03, xd + hw - 0.03, d['z0'] + 0.03, za - 0.045, 0.022, 0.0, 0.012, mi=1)
    kep = zt - 0.02 - fr
    if kep - zb > 0.06:                                           # head board
        D.kotak(xd - hw, xd + hw, -0.28, -0.01, zb + 0.006, kep + 0.02, 0.006, 2)
        for k in range(9):
            zc = (zb + kep) / 2; r = min(0.05, (kep - zb) * 0.36)
            D.bintang(xd - hw + 0.095 + (2 * hw - 0.19) * k / 8, zc, r, -0.01, 0.006, n=4 if k % 2 else 8, dal=0.6 if k % 2 else 0.765, mi=1)
    for sg in (-1, 1):
        lw = hw - 0.004; x0 = xd + (0.004 if sg > 0 else -hw); x1 = x0 + lw
        D.kotak(x0, x1, y - 0.06, y, za, zb, 0.004, 2)
        D.bingkai(x0 + 0.004, x1 - 0.004, za + 0.006, zb - 0.006, 0.075, y, y + 0.020, 0.007, 0)
        nk = 24                                                    # studs on the leaf frame
        for k in range(nk):
            for xx in (x0 + 0.042, x1 - 0.042):
                D.paku(xx, za + 0.045 + (zb - za - 0.09) * k / (nk - 1), 0.013, y + 0.020, 0.010, 8, 1)
        z = za + 0.095; tot = zb - za - 0.19 - 0.055 * (len(panel) - 1); s_ = sum(panel); cx = (x0 + x1) / 2
        for q, f in enumerate(panel):
            hh = tot * f / s_; z2 = z + hh; xa, xb = x0 + 0.095, x1 - 0.095; w2 = xb - xa
            D.bingkai(xa, xb, z, z2, 0.026, y, y + 0.026, 0.008, 1); D.bingkai(xa + 0.034, xb - 0.034, z + 0.034, z2 - 0.034, 0.010, y, y + 0.012, 0.004, 0)
            if q < len(panel) - 1:
                D.kotak(x0 + 0.08, x1 - 0.08, y, y + 0.016, z2 + 0.012, z2 + 0.043, 0.006, 0)
            cz = (z + z2) / 2; R = min(w2, hh) * 0.5 - 0.052
            if hh < w2 * 0.62:                                     # horizontal panel: row of small stars
                for k in range(3):
                    D.bintang(xa + w2 * (0.2 + 0.3 * k), cz, min(R, 0.085), y, y + 0.016, n=8, mi=1); D.paku(xa + w2 * (0.2 + 0.3 * k), cz, 0.022, y + 0.016, 0.014, 10, 0)
            else:                                                  # medallion: ring, eight-pointed star, inner ring, small dome
                D.gelang(cx, cz, R, 0.010, y + 0.002, 40, 6, 1); D.bintang(cx, cz, R * 0.92, y, y + 0.014, n=8, mi=0)
                D.gelang(cx, cz, R * 0.60, 0.008, y + 0.014, 32, 6, 1); D.bintang(cx, cz, R * 0.52, y + 0.010, y + 0.026, n=8, putar=math.pi / 8, mi=1)
                D.paku(cx, cz, R * 0.24, y + 0.024, R * 0.13, 16, 0)
                for sx in (-1, 1):                                 # panel corners: quarter flowers
                    for sz in (-1, 1):
                        ux, uz = cx + sx * (w2 / 2 - 0.078), cz + sz * (hh / 2 - 0.078)
                        D.bintang(ux, uz, 0.036, y, y + 0.012, n=4, dal=0.5, mi=1); D.paku(ux, uz, 0.012, y + 0.012, 0.008, 8, 0)
                if hh > w2 * 1.35:                                 # tall panel: lozenges above and below the medallion
                    for sz in (-1, 1):
                        zz = cz + sz * (R + (hh / 2 - R) * 0.46); D.bintang(cx, zz, min(0.09, (hh / 2 - R) * 0.36), y, y + 0.016, n=4, dal=0.62, mi=1)
                        for sx in (-1, 1):
                            D.bintang(cx + sx * w2 * 0.26, zz, 0.036, y, y + 0.012, n=8, mi=0)
            z = z2 + 0.055
        cxg = xd + sg * 0.20; zg = za + d['h'] * 0.44              # pull ring
        D.bintang(cxg, zg + 0.09, 0.075, y + 0.018, y + 0.034, n=8, mi=1); D.paku(cxg, zg + 0.09, 0.030, y + 0.034, 0.030, 12, 0)
        D.gelang(cxg, zg, 0.088, 0.011, y + 0.060, 28, 8, 1, miring=0.10)
    D.kotak(xd - 0.040, xd + 0.040, y, y + 0.032, za + 0.004, zb - 0.004, 0.014, 0)                 # middle strip
    for k in range(18):
        D.bintang(xd, za + 0.09 + (d['h'] - 0.18) * k / 17, 0.024, y + 0.032, y + 0.042, n=4, dal=0.6, mi=1)
    zk = za + d['h'] * 0.535                                       # bar lock
    D.kotak(xd - 0.27, xd + 0.27, y + 0.034, y + 0.066, zk - 0.026, zk + 0.026, 0.010, 1)
    for x in (-0.22, 0.0, 0.22):
        D.kotak(xd + x - 0.028, xd + x + 0.028, y, y + 0.082, zk - 0.045, zk + 0.045, 0.010, 0)
    D.kotak(xd - hw - fr - 0.07, xd + hw + fr + 0.07, -0.28, d['proud'] + 0.05, d['z0'] - 0.10, d['z0'], 0.014, 3)
    return bf.obj(name, [dasar, hias, ukir, ambang], coll, recalc=True)


def aswad_bingkai(coll):
    """Hajar Aswad in a silver frame (12.6 s ->) at the east corner: a shallow oval shell folding round the corner with a
    nailed lip, an oval opening 26 x 30 cm, inside it an abstract dark stone, slightly hollow and worn. Two objects."""
    P = plan('quraisy'); K = Keliling(P, rc=0.09); sc = K.sc[2]; ki = Buf()
    # profile from the outer lip to the opening: (relative radius, projection in m)
    pr = [(1.0, -0.03), (1.0, 0.024), (0.985, 0.034), (0.955, 0.038), (0.925, 0.034), (0.90, 0.035), (0.80, 0.050), (0.68, 0.062), (0.58, 0.068),
          (0.525, 0.068), (0.495, 0.060), (0.48, 0.045), (0.475, -0.03)]
    # outline with 9 cm rounded corner; siku = distance from that arc to the real stone corner, so the corner stone does not poke through
    siku = lambda s: 0.09 * (1 / np.cos(np.maximum(math.pi / 4 - np.abs(s - sc) / 0.09, 0.0)) - 1)
    N = 64; A, B = 0.32, 0.31                                     # half width (along the perimeter), half height
    s = np.array([[sc + A * r * math.cos(2 * math.pi * k / N) for r, _ in pr] for k in range(N)])
    z = np.array([[ASWAD_Z + B * r * math.sin(2 * math.pi * k / N) for r, _ in pr] for k in range(N)])
    y = np.array([[h for _, h in pr] for _ in range(N)])
    V = K.at(s, y + siku(s), z).reshape(-1, 3); m = len(pr)
    f = [(k * m + j, k * m + j + 1, ((k + 1) % N) * m + j + 1, ((k + 1) % N) * m + j) for k in range(N) for j in range(m - 1)]
    ki.add(V, f, 0)
    for k in range(24):                                           # nails on the lip
        a = 2 * math.pi * (k + 0.5) / 24
        sp = np.array([sc + A * 0.955 * math.cos(a)]); c = K.at(sp, 0.036 + siku(sp), np.array([ASWAD_Z + B * 0.955 * math.sin(a)]))[0]
        geo_ = [(c[0] + 0.011 * x, c[1] + 0.011 * w, c[2] + 0.011 * q) for x, w, q in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        ki.add(geo_, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)], 0)
    fr = ki.obj('hajar_aswad_perak', [mat_perak_aswad()], coll, smooth=True)
    kb = Buf(); M_ = 14                                           # stone surface: disc (r, angle), concave in the middle, undulating
    r = np.linspace(0.0, 0.50, M_)[None, :] * np.ones((N, 1)); th = 2 * math.pi * np.arange(N)[:, None] / N * np.ones((1, M_))
    s, z = sc + A * r * np.cos(th), ASWAD_Z + B * r * np.sin(th)
    y = 0.044 - 0.010 * (1 - (r / 0.5) ** 2) + 0.010 * (vn(s * 16, z * 16, 11) - 0.5) + 0.005 * (vn(s * 40, z * 40, 12) - 0.5)
    y[:, 0] = y[:, 0].mean()
    kb.add(K.at(s, y + siku(s), z).reshape(-1, 3), [(((k + 1) % N) * M_ + j, ((k + 1) % N) * M_ + j + 1, k * M_ + j + 1, k * M_ + j) for k in range(N) for j in range(1, M_ - 1)]
           + [(((k + 1) % N) * M_ + 1, k * M_ + 1, k * M_) for k in range(N)], 0)
    return [fr, kb.obj('hajar_aswad_batu', [mat_aswad()], coll, smooth=True)]


def mizab_emas(coll):
    """Gilded mizab (18.3 s ->): 26 x 23 cm trough projecting 2.0 m, rounded lip, sides with geometric engraved panels,
    a row of small spikes on the lip, a beard at the end, a support."""
    P = plan('now'); a, b, L, t, n = walls(P)[0]; bf = Buf(); D = Dinding(bf, a, t, n); xc = L / 2
    z0 = H_NOW - 0.40; tg = math.tan(math.radians(3.0)); w, h, th = 0.16, 0.25, 0.028
    prof = [(-w, h), (-w, 0.03), (-w + 0.03, 0.0), (w - 0.03, 0.0), (w, 0.03), (w, h), (w - th, h), (w - th, 0.045), (-w + th, 0.045), (-w + th, h)]
    ys = (-0.58, 2.00); m = len(prof); zt = lambda y: z0 - tg * (y + 0.58)
    vs = [D.p(xc + px, y, zt(y) + pz) for y in ys for px, pz in prof]
    f = [(i, m + i, m + (i + 1) % m, (i + 1) % m) for i in range(m)]
    for o in (0, m):
        f += [(o + 0, o + 1, o + 8, o + 9), (o + 1, o + 2, o + 3, o + 4), (o + 1, o + 4, o + 7, o + 8), (o + 4, o + 5, o + 6, o + 7)]
    bf.add(vs, f, 0)
    def batang(y0, y1, x0, x1, za, zb, mi=0):                     # small beams following the slope of the trough
        vs = [D.p(x, y, zt(y) + z) for y in (y0, y1) for x, z in ((x0, za), (x1, za), (x1, zb), (x0, zb))]
        bf.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mi)
    for sg in (-1, 1):
        xa, xb = sorted((xc + sg * (w - 0.034), xc + sg * (w + 0.016)))
        batang(-0.02, 2.015, xa, xb, h - 0.012, h + 0.022, 1)      # lip
        xa, xb = sorted((xc + sg * w, xc + sg * (w + 0.010))); batang(0.0, 2.0, xa, xb, 0.03, 0.052, 1); batang(0.0, 2.0, xa, xb, h - 0.06, h - 0.04, 1)
        for k in range(8):                                        # panel divider on the side, lozenge in its middle
            y = 0.02 + 1.96 * k / 7; batang(y - 0.010, y + 0.010, xa, xb, 0.05, h - 0.05, 1)
            if k < 7:
                yc = y + 0.14; c = xc + sg * (w + 0.009); x0 = xc + sg * w
                q = [(yc - 0.085, 0.125), (yc, 0.065), (yc + 0.085, 0.125), (yc, 0.185)]
                bf.add([D.p(x0, yy, zt(yy) + zz) for yy, zz in q] + [D.p(c, yc, zt(yc) + 0.125)], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], 1)
        for k in range(14):                                       # lip spikes
            y = 0.10 + 1.84 * k / 13; c = xc + sg * (w - 0.010)
            bf.add([D.p(c + dx, y + dy, zt(y) + h + 0.020) for dx, dy in ((-0.012, -0.012), (0.012, -0.012), (0.012, 0.012), (-0.012, 0.012))] + [D.p(c, y, zt(y) + h + 0.085)],
                   [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (3, 2, 1, 0)], 1)
    zz = zt(2.0)                                                  # beard at the end: notched plate with a frame
    pts = [(-0.175, 0.03), (-0.175, -0.13), (-0.12, -0.20), (-0.06, -0.17), (0.0, -0.27), (0.06, -0.17), (0.12, -0.20), (0.175, -0.13), (0.175, 0.03)]
    k = len(pts); vs = [D.p(xc + x, y, zz + z) for y in (1.985, 2.012) for x, z in pts]
    bf.add(vs, [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)] + [(o + 0, o + i, o + i + 1) for o in (0, k) for i in range(1, k - 1)], 0)
    D2 = Dinding(bf, a, t, n); D2.bintang(xc, zz - 0.085, 0.055, 2.011, 2.026, n=8, mi=1); D2.paku(xc, zz - 0.085, 0.018, 2.025, 0.012, 10, 0)
    # support: curved arm under the trough
    q = [(0.0, -0.46), (0.10, -0.33), (0.28, -0.20), (0.52, -0.11), (0.80, -0.07)]
    for (y0, za), (y1, zb) in zip(q, q[1:]):
        vs = [D.p(xc + dx, y, z0 + z + dz) for y, z in ((y0, za), (y1, zb)) for dx, dz in ((-0.03, -0.028), (0.03, -0.028), (0.03, 0.028), (-0.03, 0.028))]
        bf.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], 0)
    return bf.obj('mizab', [mat_emas(), mat_sepuh()], coll, recalc=True)


# ---------------------------------------------------------------- Hijr per era

def _garis_hijr(N=72):
    """Outer and inner lines of the U (footprint OSM 315911894 same as the grey-box), from the east end to the west end."""
    pts = osm.way_xy(315911894)[:-1]; inner, outer = pts[:11], pts[11:][::-1]
    return _resample(outer, N), _resample(inner, N)


def _potong(A, B, ambil):
    """Parts of a line that satisfy ambil(midpoint), with ends exactly on the limit (interpolated)."""
    M = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(A, B)]; v = [ambil(p) for p in M]
    ia = next(i for i, x in enumerate(v) if x > 0); ib = len(v) - 1 - next(i for i, x in enumerate(reversed(v)) if x > 0)
    lerp = lambda Q, i, j, u: (Q[i][0] + (Q[j][0] - Q[i][0]) * u, Q[i][1] + (Q[j][1] - Q[i][1]) * u)
    oa, ob = list(A[ia:ib + 1]), list(B[ia:ib + 1])
    if ia > 0:
        u = v[ia] / (v[ia] - v[ia - 1]); oa.insert(0, lerp(A, ia, ia - 1, u)); ob.insert(0, lerp(B, ia, ia - 1, u))
    if ib < len(v) - 1:
        u = v[ib] / (v[ib] - v[ib + 1]); oa.append(lerp(A, ib, ib + 1, u)); ob.append(lerp(B, ib, ib + 1, u))
    return oa, ob


def hijr_batu_detail(name, coll, A, B, h, seed, res=0.06, bahan=None):
    """Stone Hijr wall: roughly dressed stonework on both faces and the ends, top capped with flat stones."""
    ring = list(B) + list(reversed(A))                            # inner (east -> west) then outer back
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:] + ring[:1]))
    if area > 0:
        ring.reverse()                                            # Keliling needs clockwise order
    K = Keliling(ring, rc=0.03); rng = random.Random(seed); ki = Kisi()
    cs = [(0.0, h * 0.40), (h * 0.40, h * 0.74), (h * 0.74, h - 0.09)]
    for b in susun(rng, K, cs, skala=0.62, lompat=0.05, belah=0.10, sd=3):
        b['tipe'] = 'kasar'; blok(K, ki, rng, b, halus=True, ds=res, gelombang=False)
    adukan(K, ki, 0.0, h - 0.05, ds=0.10)
    T = Puncak(A, B, h - 0.012) if area <= 0 else Puncak(A, B, h - 0.012)
    lb = T.lebar
    for b in susun(rng, T, [(-0.03, lb * 0.5), (lb * 0.5, lb + 0.03)], skala=0.8, lompat=0.12, belah=0.0, sd=5):
        b['tipe'] = 'kasar'; blok(T, ki, rng, b, halus=True, ds=res, gelombang=False)
    k = len(A)                                                    # mortar bed under the capping stones
    V = np.array([(*p, h - 0.045) for p in A] + [(*p, h - 0.045) for p in B])
    F = np.array([(i, i + 1, k + i + 1, k + i) for i in range(k - 1)])
    ki.add(V, F, 1, (0.5, 0.5, 0.5, 1.0), np.zeros((2 * k, 3)) + (0, 1, 0))
    return ki.obj(name, [bahan or mat_batu(), mat_adukan()], coll)


def hijr_marmer(coll):
    """Marble Hijr wall (23 s ->): base, panelled body with thin frames, moulding, and rounded top; separate slabs
    +-1 m (different veins per slab), thin joints offset between body and top. Footprint and 1.3 m height unchanged."""
    N = 200; A, B = _garis_hijr(N); wd = math.dist(A[0], B[0]); b = Buf()
    cum = np.concatenate([[0], np.cumsum([math.dist(p, q) for p, q in zip(A, A[1:])])]); S = float(cum[-1])
    def tt(s, u, z):                                              # u: 0 outer .. 1 inner
        ax, ay = np.interp(s, cum, [p[0] for p in A]), np.interp(s, cum, [p[1] for p in A])
        bx, by = np.interp(s, cum, [p[0] for p in B]), np.interp(s, cum, [p[1] for p in B])
        return (float(ax + (bx - ax) * u), float(ay + (by - ay) * u), z)
    def sapu(s0, s1, pr, mi, ds=0.22):
        k = max(1, int(math.ceil((s1 - s0) / ds))); m = len(pr)
        vs = [tt(s0 + (s1 - s0) * i / k, u, z) for i in range(k + 1) for u, z in pr]
        f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(k) for j in range(m)]
        f += [tuple(reversed(range(m))), tuple(k * m + j for j in range(m))]
        b.add(vs, f, mi)
    e = lambda x: x / wd                                          # meters -> u
    alas = [(0.0, 0.0), (0.0, 0.135), (e(0.03), 0.165), (1 - e(0.03), 0.165), (1.0, 0.135), (1.0, 0.0)]
    badan = [(e(0.035), 0.165), (e(0.035), 0.965), (1 - e(0.035), 0.965), (1 - e(0.035), 0.165)]
    pel = [(e(0.035), 0.965), (e(0.020), 0.985), (0.0, 1.000), (0.0, 1.050), (e(0.015), 1.062)]
    kub = [(0.5 - 0.485 * math.cos(math.pi * k / 14), 1.062 + 0.238 * math.sin(math.pi * k / 14) ** 0.9) for k in range(1, 14)]
    puncak = pel + kub + [(1 - u, z) for u, z in reversed(pel)]
    nat = [(e(0.045), 0.0), (e(0.045), 1.055)] + [(0.5 + (u - 0.5) * 0.985, z - 0.006) for u, z in kub] + [(1 - e(0.045), 1.055), (1 - e(0.045), 0.0)]
    np_ = round(S / 1.02); g = 0.0022
    for k in range(np_):
        s0, s1 = S * k / np_, S * (k + 1) / np_
        sapu(s0 + (g if k else 0), s1 - (g if k < np_ - 1 else 0), badan, 0)
        for u0, u1 in ((e(0.035), e(0.023)), (1 - e(0.035), 1 - e(0.023))):      # thin frame on every panel, both faces
            for za, zc, sa, sc in ((0.235, 0.262, s0 + 0.075, s1 - 0.075), (0.868, 0.895, s0 + 0.075, s1 - 0.075), (0.262, 0.868, s0 + 0.075, s0 + 0.10), (0.262, 0.868, s1 - 0.10, s1 - 0.075)):
                pr = [(u0, za), (u1, za + 0.006), (u1, zc - 0.006), (u0, zc)]
                sapu(sa, sc, pr if u0 < 0.5 else list(reversed(pr)), 0)
    for k in range(np_ + 1):
        s0, s1 = max(0.0, S * (k - 0.5) / np_), min(S, S * (k + 0.5) / np_)
        sapu(s0 + (g if k else 0), s1 - (g if k < np_ else 0), alas, 0); sapu(s0 + (g if k else 0), s1 - (g if k < np_ else 0), puncak, 0)
    sapu(0.004, S - 0.004, nat, 1)
    ob = b.obj('hijr', [mat_marmer_hijr(), mat_nat()], coll, recalc=True)
    return ob


def hijr_lantai(coll):
    """Marble Hijr floor (23 s ->): cream-white slabs with dark marble bands following the curve and an octagon-cornered square
    field in the middle; 3-4 cm above the mataf, up to the foot of the NW wall and the end line of the Hijr wall."""
    N = 60; A, B = _garis_hijr(N); P = plan('now'); W = walls(P); b = Buf()
    a, bb, L, t, n = W[0]                                         # NW wall: x from the Shami to the Iraqi corner, y towards the Hijr
    loc = [((p[0] - a[0]) * t[0] + (p[1] - a[1]) * t[1], (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]) for p in B]   # inner side of the curve
    loc = [(L if i == 0 else 0.0, 0.0) for i in (0,)] + [(loc[0][0], loc[0][1])] + loc[1:] + [(0.0, 0.0)]
    cx = sum(p[0] for p in loc) / len(loc); z1, z0 = 0.045, 0.0
    c = (L / 2, 3.4)
    def cincin(k0, k1, zt, mi):                                   # band between two scalings about point c
        m = len(loc)
        for i in range(m):
            p, q = loc[i], loc[(i + 1) % m]
            f = lambda r, k: (c[0] + (r[0] - c[0]) * k, c[1] + (r[1] - c[1]) * k)
            seg = [f(p, k0), f(q, k0), f(q, k1), f(p, k1)]
            b.add([wall_pt(a, t, n, x, y, zt) for x, y in seg], [(0, 1, 2, 3)], mi)
    cincin(1.0, 0.955, z1, 1); cincin(0.955, 0.945, z1, 2)
    # 0.55 m square slabs within the band
    lim = [(c[0] + (x - c[0]) * 0.945, c[1] + (y - c[1]) * 0.945) for x, y in loc]
    def potong(poly, clip):                                       # Sutherland-Hodgman (approximate convex clip)
        ar = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(clip, clip[1:] + clip[:1])); sg = 1 if ar > 0 else -1
        for p, q in zip(clip, clip[1:] + clip[:1]):
            out = []; ins = lambda r: sg * ((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])) >= -1e-9
            for u, v in zip(poly, poly[1:] + poly[:1]):
                iu, iv = ins(u), ins(v)
                if iu: out.append(u)
                if iu != iv:
                    d1 = (q[0] - p[0]) * (u[1] - p[1]) - (q[1] - p[1]) * (u[0] - p[0]); d2 = (q[0] - p[0]) * (v[1] - p[1]) - (q[1] - p[1]) * (v[0] - p[0])
                    k = d1 / (d1 - d2); out.append((u[0] + (v[0] - u[0]) * k, u[1] + (v[1] - u[1]) * k))
            poly = out
            if len(poly) < 3: return []
        return poly
    s = 0.55; rng = random.Random(785)
    x0 = L / 2 - 12 * s
    for i in range(24):
        for j in range(18):
            xa, ya = x0 + i * s, j * s; g = 0.0025
            q = potong([(xa + g, ya + g), (xa + s - g, ya + g), (xa + s - g, ya + s - g), (xa + g, ya + s - g)], lim)
            if len(q) >= 3:
                di, dj = abs(i - 11.5), abs(j - 6.0)
                mi = 1 if (abs(max(di, dj * 1.0) - 3.5) < 0.6 and (i + j) % 1 == 0 and max(di, dj) > 3.0) else 0
                b.add([wall_pt(a, t, n, x, y, z1) for x, y in q], [tuple(range(len(q)))], mi)
    m = len(loc)                                                  # grout bed and edge
    b.add([wall_pt(a, t, n, x, y, z1 - 0.004) for x, y in loc], [tuple(range(m))], 2)
    b.add([wall_pt(a, t, n, x, y, z) for z in (z0, z1) for x, y in loc], [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)], 0)
    ob = b.obj('hijr_lantai', [mat_marmer_tua(), mat_marmer_gelap(), mat_nat()], coll)
    me = ob.data; bm = bmesh.new(); bm.from_mesh(me)              # all flat faces point up
    bm.normal_update()
    bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.normal.z < -0.5])
    bm.to_mesh(me); bm.free()
    return ob


# ---------------------------------------------------------------- Maqam Ibrahim after 1967 (56 s ->)

def _putar(buf, prof, seg, cx, cy, mi, fase=0.0, tutup=False):
    """Body of revolution from a profile (r, z)."""
    m = len(prof); vs = [(cx + r * math.cos(fase + 2 * math.pi * k / seg), cy + r * math.sin(fase + 2 * math.pi * k / seg), z) for k in range(seg) for r, z in prof]
    f = [(k * m + j, ((k + 1) % seg) * m + j, ((k + 1) % seg) * m + j + 1, k * m + j + 1) for k in range(seg) for j in range(m - 1)]
    if tutup:
        f.append(tuple(k * m + m - 1 for k in range(seg)))
    buf.add(vs, f, mi)


def maqam_kini(coll, mx, my):
    """Maqam Ibrahim enclosure: dark granite base, panelled brass foot, glass tube with eight posts and brass lattice, stepped
    moulding, small ribbed dome, round finial; 3.5 m high, 1.7 m diameter. The Maqam stone sits inside on a gilded pedestal.
    Object origin at the base (grows like the grey-box)."""
    b = Buf(); s = 48
    _putar(b, [(0.0, 0.0), (0.88, 0.0), (0.88, 0.20), (0.855, 0.235), (0.80, 0.25)], s, 0, 0, 0)
    _putar(b, [(0.80, 0.25), (0.80, 0.33), (0.765, 0.36), (0.75, 0.40), (0.75, 0.86), (0.775, 0.885), (0.80, 0.90), (0.80, 0.955), (0.77, 0.97), (0.62, 0.97), (0.0, 0.97)], s, 0, 0, 1)
    _putar(b, [(0.695, 0.965), (0.695, 2.44)], s, 0, 0, 2)
    _putar(b, [(0.66, 2.42), (0.73, 2.42), (0.745, 2.45), (0.745, 2.52), (0.80, 2.56), (0.845, 2.60), (0.845, 2.665), (0.80, 2.69), (0.72, 2.71)], s, 0, 0, 1)
    kub = [(0.70 * math.cos(a) ** 0.9 if a < 1.5 else 0.03, 2.71 + 0.52 * math.sin(a)) for a in [math.pi / 2 * k / 12 for k in range(12)]] + [(0.03, 3.235)]
    _putar(b, [(0.72, 2.70)] + kub, 64, 0, 0, 3)
    _putar(b, [(0.03, 3.22), (0.055, 3.245), (0.055, 3.262), (0.025, 3.28), (0.05, 3.32), (0.062, 3.355), (0.05, 3.39), (0.02, 3.42), (0.012, 3.44), (0.0, 3.50)], 16, 0, 0, 3)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8; x, y = 0.715 * math.cos(a), 0.715 * math.sin(a)
        _putar(b, [(0.048, 0.965), (0.048, 1.02), (0.030, 1.05), (0.030, 2.32), (0.048, 2.36), (0.048, 2.43)], 10, x, y, 1)
        th = 2 * math.pi * k / 8
        def Q(u, z, r): return (r * math.cos(th + u), r * math.sin(th + u), z)
        for u0, u1, z0, z1 in ((-0.30, 0.30, 0.44, 0.465), (-0.30, 0.30, 0.795, 0.82), (-0.30, -0.27, 0.465, 0.795), (0.27, 0.30, 0.465, 0.795)):
            m = 5; vs = [Q(u0 + (u1 - u0) * i / m, z, r) for i in range(m + 1) for z, r in ((z0, 0.745), (z0, 0.768), (z1, 0.768), (z1, 0.745))]
            b.add(vs, [(i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + (j + 1) % 4, (i + 1) * 4 + j) for i in range(m) for j in range(4)] + [(0, 1, 2, 3), (4 * m + 3, 4 * m + 2, 4 * m + 1, 4 * m)], 3)
        pts = [(0.115 * (1 if i % 2 == 0 else 0.6) * math.cos(math.pi * i / 8), 0.115 * (1 if i % 2 == 0 else 0.6) * math.sin(math.pi * i / 8)) for i in range(16)]
        b.add([Q(px / 0.75, 0.63 + pz, 0.748) for px, pz in pts] + [Q(0, 0.63, 0.785)], [(i, (i + 1) % 16, 16) for i in range(16)], 3)
        for u in (-0.20, 0.0, 0.20):                              # thin brass lattice outside the glass
            vs = []
            for z in (1.0, 2.40):
                vs += [Q(u - 0.009, z, 0.700), Q(u + 0.009, z, 0.700), Q(u + 0.009, z, 0.716), Q(u - 0.009, z, 0.716)]
            b.add(vs, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (3, 2, 1, 0), (4, 5, 6, 7)], 1)
        for k2 in range(2):                                       # dome ribs
            a2 = 2 * math.pi * (k + 0.5 * k2) / 8
            for (r0, z0), (r1, z1) in zip(kub[:-1], kub[1:]):
                w = 0.012; c, sn = math.cos(a2), math.sin(a2)
                vs = [((r + o) * c - w * q * sn, (r + o) * sn + w * q * c, z + o * 0.6) for r, z in ((r0, z0), (r1, z1)) for q, o in ((-1, -0.004), (-0.6, 0.013), (0.6, 0.013), (1, -0.004))]
                b.add(vs, [(j, j + 1, 5 + j, 4 + j) for j in range(3)], 1)
    for z in (1.32, 1.70, 2.08):
        _putar(b, [(0.698, z - 0.010), (0.716, z - 0.008), (0.716, z + 0.008), (0.698, z + 0.010)], s, 0, 0, 1)
    _putar(b, [(0.0, 0.965), (0.34, 0.965), (0.34, 1.02), (0.30, 1.05), (0.27, 1.22), (0.31, 1.26), (0.0, 1.26)], 24, 0, 0, 3)     # pedestal
    prism(b, [(-0.21, -0.19), (0.21, -0.19), (0.21, 0.19), (-0.21, 0.19)], 1.26, 1.60, 4)
    ob = b.obj('maqam_kini', [mat_marmer_gelap(), mat_kuningan(), mat_kaca(), mat_sepuh(), _mat('kaaba_maqam', (0.23, 0.19, 0.13), 0.88, bump=0.6, scale=22.0)],
               coll, recalc=True)
    ob.location = (mx, my, 0.0)
    halus = np.array([p.material_index in (1, 2, 3) for p in ob.data.polygons]); ob.data.polygons.foreach_set('use_smooth', halus)
    ob.data.set_sharp_from_angle(angle=math.radians(38))
    return ob


# ---------------------------------------------------------------- build

def _kunci(ob, jalur, idx, kunci, interp='BEZIER'):
    for tt, v in kunci:
        era._key(ob, jalur, idx, tt, v, interp)


def _kunci_node(mat, nama, kunci):
    """Keyframe the value of the Value node named nama in material mat: ((s, value), ...)."""
    s = mat.node_tree.nodes[nama].outputs[0]
    for tt, v in kunci:
        s.default_value = v; s.keyframe_insert('default_value', frame=era.frame(tt))


def build(scene):
    coll = geo.coll(NAME); vis = gk._key_vis
    # --- Quraysh (0 -> 12.6 s): unchanged since stage 4 ---
    for q in quraisy_body(coll):
        vis(q, None, TQ)
    vis(door_quraisy(coll), None, TQ)
    P = plan('quraisy'); a, b, L, t, n = walls(P)[0]
    mb = Buf(); mizab(mb, a, t, n, MIZAB['u'] * L, MIZAB['z0'], MIZAB['w'], MIZAB['h'], MIZAB['out'], MIZAB['inn'], MIZAB['tilt'])
    vis(teak(mb.obj('mizab_awal', [X('teak', 'wood')], coll), (n[0], n[1], 0.0)), None, TQ)
    # --- Ibn al-Zubayr (12.6 -> 18.3 s); the upper part rises from the Quraysh height to 13.1 m (12.6 -> 13.6) ---
    Z = zubair_body(coll); atas, inti1, laci = Z['atas'], Z['inti1'], Z['laci']; F = era.frame
    for o in door_zubair('pintu_zubair_timur', 1, 0.86, coll, 684) + door_zubair('pintu_zubair_barat', 3, 0.14, coll, 685):
        vis(o, TQ, TH)
    a, b, L, t, n = walls(plan('zubair'))[0]
    mb = Buf(); mizab(mb, a, t, n, 0.5 * L, Z_ROOF_Z - 0.06, MIZAB['w'], MIZAB['h'], MIZAB['out'], 0.4, MIZAB['tilt'])
    mzz = teak(mb.obj('mizab_zubair', [mat_jati()], coll), (n[0], n[1], 0.0)); ps, ps_ujung = pasir_kaki(coll)
    for o in (Z['bawah'], Z['inti0'], atas, inti1, mzz, ps):
        vis(o, TQ, TH)
    turun = H_QURAISY - H_NOW
    for o in (Z['gigi_bawah'], Z['gigi_atas']):
        _tampak(o, F(TQ), F(T_ZUBAIR + 1.6) + 1)
    for o in (atas, inti1, Z['gigi_atas']):
        _kunci(o, 'location', 2, ((TQ, o.location.z + turun), (T_ZUBAIR + 1.6, o.location.z)))
        for i in (0, 1):                          # slightly slimmer while still inside the lower part (faces do not coincide)
            _kunci(o, 'scale', i, ((TQ, 0.9925), (T_ZUBAIR + 1.42, 0.9925), (T_ZUBAIR + 1.6, 1.0)))
    # 3.1 m north-west end: comes out course by course under the white cloth hem, goes in with the red cloth
    kv = {(c.data_path, c.array_index): c for c in era._fcurves(atas.animation_data.action)}
    naik, susut = (lambda f: kv['location', 2].evaluate(f)), (lambda f: kv['scale', 0].evaluate(f))
    keluar, masuk, merah = jadwal_ujung(laci, naik); nl = len(laci); nol, satu = (lambda f: 0.0), (lambda f: 1.0)
    hilang = [next((f for f in sorted(masuk) if EXT - masuk[f][k] <= 0.055), max(masuk)) for k in range(nl)]
    for k, (ob, z0, z1, at) in enumerate(laci + [(Z['atap'], 0, 0, True)]):
        j = min(k, nl - 1); puncak = j == nl - 1
        _kunci_laci(ob, tuple(ob.location), {f: s[j] for f, s in keluar.items()}, {f: s[j] for f, s in masuk.items()}, naik if at else nol,
                    susut if at else satu, turun_masuk=min(0.0, Z_ROOF_N - 0.06 - (z1 if not puncak else H_NOW)), hilang=hilang[j], tertutup=not puncak)       # goes in below the marble roof
        _tampak(ob, F(TQ), hilang[j])
    # the timber mizab follows the top course; it starts where the Quraysh spout was (21 cm lower)
    _kunci_laci(mzz, (0.0, 0.0, 0.0), {f: s[-1] for f, s in keluar.items()}, {}, naik, susut, tambah=lambda f: -0.21 * (1 - float(_ss(f, F(TQ), F(T_RAPAT)))))
    f_kaki = next(f for f in sorted(keluar) if keluar[f][0] < 0.01)              # the lowest course is already in place
    _tampak(ps_ujung, f_kaki, F(TH)); ps_ujung.scale.z = 0.02; ps_ujung.keyframe_insert('scale', index=2, frame=f_kaki)
    ps_ujung.scale.z = 1.0; ps_ujung.keyframe_insert('scale', index=2, frame=f_kaki + 10)
    # --- al-Hajjaj to today (18.3 s ->) ---
    for o in kini_body(coll):
        vis(o, TH, None)
    sy = syadzarwan(coll); vis(sy, TH, None); _kunci(sy, 'location', 2, ((TH, -0.37), (TH + 0.6, 0.0)))       # rises from the ground
    mz = mizab_emas(coll); vis(mz, TH, None); n = walls(plan('now'))[0][4]                                   # goes in together with the cloth face
    for f in sorted(masuk):
        d = max(EXT - masuk[f][-1], 0.0) if f < hilang[-1] else 0.0
        mz.location = (n[0] * d, n[1] * d, 0.0); mz.keyframe_insert('location', frame=f)
    for fc in era._fcurves(mz.animation_data.action):
        if fc.data_path == 'location':
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    _kunci_node(mat_atap(math.atan2(walls(plan('now'))[1][3][1], walls(plan('now'))[1][3][0])), 'ubin', ((TH, 0.0), (TH + 1.4, 1.05)))
    for o in door_jati_kini(coll):
        vis(o, TH, T_PINTU_LOGAM)
    vis(door_logam('pintu_perak', coll, mat_perak_tua(), mat_sepuh(), mat_perak_tua(0.07), mat_marmer_tua(), (0.8, 1.7, 0.8), DOOR_N['z0'] + 0.02), T_PINTU_LOGAM, T_PINTU_EMAS)
    vis(door_logam('pintu_emas', coll, mat_emas(), mat_emas('kaaba_emas_terang', (0.88, 0.58, 0.19), (0.30, 0.16, 0.05), 0.24), mat_emas('kaaba_emas_ukir', sel=0.06),
                   mat_marmer_putih(), (1.0, 0.45, 1.6), DOOR_N['z0'] + 0.28), T_PINTU_EMAS, None)
    # --- Hajar Aswad (all eras), silver frame from 12.6 s ---
    vis(hajar_aswad(coll), None, TQ)
    for o in aswad_bingkai(coll):
        vis(o, TQ, None)
    # --- Hijr: stone until 23 s (Ibn al-Zubayr's time: its ends are shortened, part of the Hijr is inside the building), then marble ---
    hb = hijr_mesh('hijr_batu', coll, M('stone_dark'), h=1.1, flat=True); vis(hb, None, TQ)
    A, B = _garis_hijr(); az, bz, Lz, tz, nz = walls(plan('zubair'))[0]; bh = mat_batu('kaaba_batu_hijr', (0.34, 0.29, 0.25))
    _kunci_node(bh, 'terang', ((TQ, 0.0), (TQ + 1.2, 1.0)))                   # from the old dark stone to Ibn al-Zubayr's stone
    jarak = lambda p: (p[0] - az[0]) * nz[0] + (p[1] - az[1]) * nz[1] - 1.25                 # 1.25 m gap from the new NW wall
    vis(hijr_batu_detail('hijr_batu_zubair', coll, *_potong(A, B, jarak), 1.1, 6851, bahan=bh), TQ, T_HIJR_MARMER)
    # both ends of the U's legs (1.4 m): sink before the new wall arrives, rise again after the wall and the red cloth have passed
    N_ = len(A) // 2; f_naik = next(f for f in sorted(merah) if merah[f][1][merah[f][0] < 1.6].size and merah[f][1][merah[f][0] < 1.6].max() < 2.7)
    for i, (Ai, Bi) in enumerate(((A[:N_], B[:N_]), (A[N_:], B[N_:]))):
        o = hijr_batu_detail(f'hijr_batu_ujung_{"ab"[i]}', coll, *_potong(Ai, Bi, lambda p: -jarak(p)), 1.1, 6861 + i, bahan=bh)
        vis(o, TQ, T_HIJR_MARMER)
        for f, z in ((F(TQ), 0.0), (F(TQ) + 10, -1.15), (f_naik, -1.15), (f_naik + 16, 0.0)):
            o.location.z = z; o.keyframe_insert('location', index=2, frame=f)
    vis(hijr_marmer(coll), T_HIJR_MARMER, None)
    vis(hijr_lantai(coll), T_HIJR_MARMER, None)
    # --- Maqam Ibrahim: stone until 30.5 s (the Ottoman building belongs to the courtyard module), small enclosure from 56 s ---
    mq = osm.way_xy(473301379); mx = sum(p[0] for p in mq) / len(mq); my = sum(p[1] for p in mq) / len(mq)
    vis(maqam_stone(coll, mx, my), None, 30.5)
    era.span(maqam_kini(coll, mx, my), t_in=56.0, mode_in='grow', dur_in=0.8)
    nt = sum(len(p.vertices) - 2 for o in coll.objects if o.type == 'MESH' for p in o.data.polygons)
    print(f'[kaaba] {len(coll.objects)} objects, {nt} triangles', flush=True)
