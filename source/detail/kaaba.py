"""Ka'bah detail (tahap 4): bangunan Quraisy dan Ibnu Zubair kualitas final; keadaan sesudahnya dari kotak abu-abu.

Pengganti source/greybox/kaaba.py bila 'kaaba' disebut di --detail. Semua keadaan dan waktu kotak abu-abu tetap
(plan(), height(), T_ZUBAIR, T_HAJJAJ dipakai ulang dari greybox.kaaba; modul lain tetap mengimpor greybox.kaaba).

Quraisy (dtk 0 -> 12,6, BRIEF 3): tinggi 8,73 m sampai puncak lis atap, denah OSM. Dinding diplester (selang-seling
batu dan jati tertutup plester dan kain), satu lapis batu fondasi besar yang menjorok di kaki (tampak di bawah kelim
kain), atap datar sedikit miring ke mizab, tembok pembatas rendah dengan lis jati yang menjorok (tepi atas kain kiswah
diselipkan di bawahnya). Satu pintu jati di dinding NE, ambang 1,94 m. Mizab kayu di tengah puncak dinding NW.
Hajar Aswad: batu gelap abstrak di sudut timur dalam dudukan batu gelap sederhana (bingkai perak sesudah dtk 12,6).
Maqam (sampai dtk 30,5): balok batu kapur kusam bersudut bulat di atas lempeng batu (tapak kotak abu-abu 0,9 m).
Ibnu Zubair (dtk 12,6 -> 18,3): susunan batu nyata (lapis 0,42-0,62 m, blok bertepi pahat), dua pintu kayu setinggi
tanah di dinding NE dan SW (hanya satu yang tampak dari satu arah), mizab kayu. Tumbuh dari 8,73 ke 13,1 m seperti
kotak abu-abu (skala Z 12,6 -> 13,6).
Hijr: dinding batu rendah berbentuk U (tapak OSM sama dengan kotak abu-abu), puncak membulat; marmer sejak dtk 23.
Ka'bah, Hijr, dan Maqam tidak pernah masuk physika dan tidak punya pengubah tabrakan (aturan 13).
"""
import math, random
import bpy, bmesh
from lib import era, geo, osm
from lib.coords import CUBIT
from lib.mats import M
from greybox import kaaba as gk

NAME = 'kaaba'
plan, height = gk.plan, gk.height                 # antarmuka sama dengan kotak abu-abu
H_QURAISY, H_NOW, T_ZUBAIR, T_HAJJAJ, EXT = gk.H_QURAISY, gk.H_NOW, gk.T_ZUBAIR, gk.T_HAJJAJ, gk.EXT
TQ = T_ZUBAIR + 0.6                               # 12,6: Quraisy -> Ibnu Zubair
TH = T_HAJJAJ + 0.8                               # 18,3: Ibnu Zubair -> kini

# --- ukuran Quraisy (meter; dipakai juga oleh detail/kiswah.py) ---
Z_ROOF = 8.28            # permukaan atap
Z_COPE = 8.55            # dasar lis jati (tepi atas kain kiswah diselipkan di bawahnya)
COPE_OUT = 0.16          # lis menjorok dari muka dinding
PARAPET_T = 0.42         # tebal tembok pembatas atap
PLINTH_H = 0.36          # lapis batu fondasi
DOOR_Q = dict(u=0.82, w=1.9, z0=1.94, h=2.9, fr=0.16, proud=0.10)   # pintu Quraisy (u seperti kotak abu-abu)
ASWAD_Z = 1.30           # pusat Hajar Aswad dari lantai
MIZAB = dict(u=0.5, w=0.26, h=0.23, z0=8.22, out=2.0, inn=0.58, tilt=4.0)
T_HIJR_MARMER = 23.0     # dinding Hijr berlapis marmer (masa Abbasiyah, BRIEF 7: marmer 709 ->)
# --- Ibnu Zubair ---
Z_ROOF_Z = 12.85
CORE_IN = 0.32           # inti dinding (spesi) di belakang muka batu
DOOR_Z = dict(w=1.9, z0=0.05, h=11 * CUBIT, fr=0.12)


# ---------------------------------------------------------------- geometri dasar

class Buf:
    """Penampung mesh (verteks, muka, indeks bahan) supaya banyak bagian menjadi satu objek."""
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
    """Untuk cincin searah jarum jam: daftar (a, b, panjang, t satuan, n keluar)."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        L = math.dist(a, b); t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        out.append((a, b, L, t, (-t[1], t[0])))
    return out


def offset(poly, d):
    """Poligon cembung digeser keluar sejauh d (d < 0 ke dalam), sudut tajam (miter)."""
    W = walls(poly); out = []
    for i in range(len(poly)):
        n1, n2 = W[i - 1][4], W[i][4]
        k = d / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((poly[i][0] + (n1[0] + n2[0]) * k, poly[i][1] + (n1[1] + n2[1]) * k))
    return out


def ring_prism(buf, outer, inner, z0, z1, mi=0):
    """Cincin tebal antara dua poligon (jumlah titik sama), dari z0 ke z1."""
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
    f = [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]      # cincin searah jarum jam -> normal keluar
    if top: f.append(tuple(n + i for i in reversed(range(n))))
    if bottom: f.append(tuple(range(n)))
    buf.add(vs, f, mi)


def wall_pt(a, t, n, x, y, z):
    """Titik di koordinat lokal dinding: x sepanjang dinding, y keluar, z atas."""
    return (a[0] + t[0] * x + n[0] * y, a[1] + t[1] * x + n[1] * y, z)


def box_local(buf, a, t, n, x0, x1, y0, y1, z0, z1, mi=0):
    P = lambda x, y, z: wall_pt(a, t, n, x, y, z)
    vs = [P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0),
          P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)]
    buf.add(vs, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mi)


def block(buf, a, t, n, x0, x1, z0, z1, depth, prot, ch, tilt=(0.0, 0.0), bulge=0.0, mi=0):
    """Blok batu bertepi pahat: muka depan menjorok prot dari muka dinding, tepi depan dipahat ch, sedikit miring
    dan cembung (bulge). Cangkang tertutup (normal dihitung ulang di Buf.obj)."""
    xc, zc = (x0 + x1) / 2, (z0 + z1) / 2
    fy = lambda x, z: prot + tilt[0] * (x - xc) + tilt[1] * (z - zc)
    P = lambda x, y, z: wall_pt(a, t, n, x, y, z)
    q = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    c = min(ch, (x1 - x0) * 0.3, (z1 - z0) * 0.3)
    qi = [(x0 + c, z0 + c), (x1 - c, z0 + c), (x1 - c, z1 - c), (x0 + c, z1 - c)]
    vs = [P(x, -depth, z) for x, z in q]                       # 0-3 belakang
    vs += [P(x, fy(x, z) - c, z) for x, z in q]                # 4-7 cincin tepi
    vs += [P(x, fy(x, z), z) for x, z in qi]                   # 8-11 muka depan
    vs.append(P(xc, fy(xc, zc) + bulge, zc))                   # 12 pusat
    f = [(0, 1, 2, 3)]                                                   # urutan muka: normal keluar
    f += [(i, 4 + i, 4 + (i + 1) % 4, (i + 1) % 4) for i in range(4)]
    f += [(4 + i, 8 + i, 8 + (i + 1) % 4, 4 + (i + 1) % 4) for i in range(4)]
    f += [(8 + (i + 1) % 4, 8 + i, 12) for i in range(4)]
    buf.add(vs, f, mi)


def courses_between(rng, z0, z1, hmin, hmax):
    """Bagi [z0, z1] menjadi lapis setinggi hmin..hmax (acak, jumlahnya pas)."""
    k = max(1, round((z1 - z0) / ((hmin + hmax) / 2)))
    w = [rng.uniform(0.8, 1.2) for _ in range(k)]; s = sum(w)
    out, z = [], z0
    for x in w:
        h = (z1 - z0) * x / s; out.append((z, z + h)); z += h
    out[-1] = (out[-1][0], z1)
    return out


def split_course(rng, L, lmin, lmax, breaks, x_start=0.0):
    """Titik sambung satu lapis sepanjang dinding [x_start, L]; titik dalam `breaks` wajib jadi sambungan."""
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
    """Pasangan batu di muka luar keempat dinding. doors: [(indeks dinding, x tengah, lebar bukaan, z atas bukaan)].
    Pojok saling mengunci (bergantian per lapis). mats: indeks bahan yang dipilih acak per blok."""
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
                elif abs(z0 - ztop) < 0.02:                     # lapis ambang atas: satu batu panjang
                    breaks += [xd - wd / 2 - lintel_ext, xd + wd / 2 + lintel_ext]
            xs = split_course(rng, L1, lmin, lmax, breaks, xs0)
            # jangan ada sambungan di dalam batu ambang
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
    """Permukaan atap: kisi bilinear di dalam poligon 4 titik, sedikit miring ke titik slope_to, sedikit tidak rata."""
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
    if cz < 0:                                    # normal atap ke atas
        f = [tuple(reversed(q)) for q in f]
    buf.add(vs, f, mi)


def door_leaves(buf, a, t, n, xd, w, z0, h, y_front, rng, mi_wood=0, mi_iron=1, planks=6, battens=3, thick=0.08):
    """Dua daun pintu papan jati: papan tegak bercelah, palang mendatar, gelang besi abstrak."""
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
        # gelang tarik (abstrak): cincin kecil dari 8 kotak
        cx = xd + side * 0.16; cz = z0 + h * 0.48; r = 0.07
        for s in range(8):
            a0 = 2 * math.pi * s / 8; a1 = 2 * math.pi * (s + 1) / 8
            xa, za = cx + r * math.cos(a0), cz + r * math.sin(a0); xb, zb2 = cx + r * math.cos(a1), cz + r * math.sin(a1)
            box_local(buf, a, t, n, min(xa, xb) - 0.008, max(xa, xb) + 0.008, y_front + 0.03, y_front + 0.045,
                      min(za, zb2) - 0.008, max(za, zb2) + 0.008, mi_iron)
        box_local(buf, a, t, n, cx - 0.025, cx + 0.025, y_front + 0.02, y_front + 0.035, cz + r - 0.03, cz + r + 0.03, mi_iron)


def door_frame(buf, a, t, n, xd, w, z0, h, fr, y0, y1, mi=0, sill=True):
    """Kusen: dua tiang, ambang atas, dan (opsional) ambang bawah, dari y0 ke y1."""
    box_local(buf, a, t, n, xd - w / 2 - fr, xd - w / 2, y0, y1, z0 - (0.08 if sill else 0), z0 + h + fr, mi)
    box_local(buf, a, t, n, xd + w / 2, xd + w / 2 + fr, y0, y1, z0 - (0.08 if sill else 0), z0 + h + fr, mi)
    box_local(buf, a, t, n, xd - w / 2 - fr - 0.06, xd + w / 2 + fr + 0.06, y0, y1 + 0.02, z0 + h, z0 + h + fr, mi)
    if sill:
        box_local(buf, a, t, n, xd - w / 2 - fr - 0.04, xd + w / 2 + fr + 0.04, y0, y1 + 0.03, z0 - 0.08, z0, mi)


def mizab(buf, a, t, n, xc, z0, w, h, out, inn, tilt, mi=0, strut=True):
    """Talang kayu berpenampang U yang menjorok keluar dan sedikit menurun, dengan satu penopang miring."""
    th = 0.035
    prof = [(-w / 2, h), (-w / 2, 0), (w / 2, 0), (w / 2, h), (w / 2 - th, h), (w / 2 - th, th), (-w / 2 + th, th), (-w / 2 + th, h)]
    tg = math.tan(math.radians(tilt))
    ys = (-inn, out)
    vs = [wall_pt(a, t, n, xc + px, y, z0 + pz - tg * (y + inn)) for y in ys for px, pz in prof]
    m = len(prof)
    f = [(i, m + i, m + (i + 1) % m, (i + 1) % m) for i in range(m)]
    # ujung U bukan cembung: tiga muka per ujung
    f += [(0, 1, 6, 7), (1, 2, 5, 6), (2, 3, 4, 5), (m + 7, m + 6, m + 1, m), (m + 6, m + 5, m + 2, m + 1), (m + 5, m + 4, m + 3, m + 2)]
    buf.add(vs, f, mi)
    if strut:   # penopang: dari dinding 0,9 m di bawah talang ke bawah talang 0,8 m dari dinding
        zs = z0 - tg * (0.8 + inn)
        P = lambda y, z, dx=0.0: wall_pt(a, t, n, xc + dx, y, z)
        s = 0.035
        v2 = [P(0.02, z0 - 0.9 - s, -s), P(0.02, z0 - 0.9 - s, s), P(0.02, z0 - 0.9 + s, s), P(0.02, z0 - 0.9 + s, -s),
              P(0.8, zs - s, -s), P(0.8, zs - s, s), P(0.8, zs + s, s), P(0.8, zs + s, -s)]
        buf.add(v2, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], mi)


# ---------------------------------------------------------------- bahan lokal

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
        # sedikit belang warna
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
    """Bahan tambahan detail/materials.py (mis. 'teak', 'rope') saat bahan final aktif; selain itu M(fallback)."""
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
    """Batu blok Ka'bah tanpa nat lukisan (nat = celah geometri antarblok): abu-abu bergranit, warna berbeda per
    blok (Random Per Island), bintik halus, sedikit debu di kaki. kaaba_stone final melukis nat sendiri (lapis 0,46 m)
    yang akan bertabrakan dengan blok geometri, jadi blok memakai bahan lokal ini."""
    m = bpy.data.materials.get('kaaba_batu')
    if m:
        return m
    m = bpy.data.materials.new('kaaba_batu'); m.use_nodes = True
    nt = m.node_tree; L = nt.links.new; b = nt.nodes.get('Principled BSDF')
    col = tuple(c ** 2.2 for c in (0.31, 0.30, 0.28))
    geo_ = nt.nodes.new('ShaderNodeNewGeometry'); tc = nt.nodes.new('ShaderNodeTexCoord')
    # warna per blok: abu-abu sampai sedikit kecokelatan
    cr = nt.nodes.new('ShaderNodeValToRGB'); L(geo_.outputs['Random Per Island'], cr.inputs['Fac'])
    e = cr.color_ramp.elements
    e[0].position, e[0].color = 0.0, (col[0] * 0.62, col[1] * 0.63, col[2] * 0.68, 1)    # gelap kebiruan
    e[1].position, e[1].color = 1.0, (col[0] * 1.30, col[1] * 1.20, col[2] * 1.05, 1)    # terang kecokelatan
    mid = e.new(0.5); mid.color = (*col, 1)
    br = e.new(0.82); br.color = (col[0] * 1.12, col[1] * 1.0, col[2] * 0.86, 1)         # batu cokelat sesekali
    # bintik granit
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
    # debu di kaki (Z lokal < 0,6 m)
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
    """Pasang atribut supaya bahan 'teak' final memilih jati alami cokelat (bukan lapuk abu-abu atau bercat hijau) dan
    arah serat bila bagian mendatar."""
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


# ---------------------------------------------------------------- bagian bangunan

def quraisy_body(coll):
    """Badan Quraisy: dinding plester, fondasi batu, atap, tembok pembatas, lis jati."""
    P = plan('quraisy'); rng = random.Random(630)
    mats = [M('plaster'), mat_stone(), M('mud'), M('stone_dark')]
    b = Buf()
    prism(b, P, 0.0, Z_ROOF, 0, top=False, bottom=False)                     # dinding (tertutup kain)
    ring_prism(b, P, offset(P, -PARAPET_T), Z_ROOF, Z_COPE, 0)                # tembok pembatas atap
    roof_grid(b, offset(P, -PARAPET_T), Z_ROOF, slope_to=_wall_mid(P, 0, -PARAPET_T), slope=0.05, rng=rng, mi=2)
    # fondasi: satu lapis batu besar yang menjorok (tampak di bawah kelim kain)
    masonry(b, P, [(0.0, PLINTH_H)], rng, lmin=0.7, lmax=1.5, depth=0.35, prot=(0.04, 0.075), ch=(0.025, 0.045),
            gap=0.016, mats=(1,))
    aswad_plates(b, P, 0.34, 0.34, 0.025, 3)                                  # dudukan gelap; menutup seluruh lubang kain
    body = b.obj('kabah_quraisy', mats, coll)
    return [body] + coping(P, coll)


def coping(P, coll):
    """Lis jati di puncak tembok pembatas: empat balok bertemu miring di sudut. Dua objek (dinding NE+SW, NW+SE)
    supaya arah serat jati ('serat') mengikuti balok."""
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
    """Bevel tepi yang benar-benar menyudut (tepi datar dilewati)."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    ed = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.3]
    bmesh.ops.bevel(bm, geom=ed, offset=w, segments=segs, affect='EDGES', clamp_overlap=True)
    bm.to_mesh(ob.data); bm.free()


def aswad_frame(P):
    """(pusat sudut, arah bagi dua keluar, normal dinding NE, normal dinding SE) di sudut Hajar Aswad."""
    W = walls(P); n1, n2 = W[1][4], W[2][4]
    bx, by = n1[0] + n2[0], n1[1] + n2[1]; bl = math.hypot(bx, by)
    return P[2], (bx / bl, by / bl), n1, n2


def aswad_plates(buf, P, w, hz, proud, mi):
    """Bingkai sederhana Hajar Aswad: dua pelat yang menempel di kedua muka sudut timur (lebar w dari sudut,
    tinggi 2*hz di sekitar pusat batu, menjorok `proud`)."""
    W = walls(P)
    a, b, L, t, n = W[1]                          # dinding NE berakhir di sudut Aswad
    box_local(buf, a, t, n, L - w, L + proud, -0.05, proud, ASWAD_Z - hz, ASWAD_Z + hz, mi)
    a, b, L, t, n = W[2]                          # dinding SE berawal di sudut Aswad
    box_local(buf, a, t, n, -proud, w, -0.05, proud, ASWAD_Z - hz, ASWAD_Z + hz, mi)


def hajar_aswad(coll):
    """Batu gelap abstrak (lonjong, permukaan sedikit bergelombang) tertanam di sudut timur."""
    P = plan('quraisy'); c, bis, n1, n2 = aswad_frame(P)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.0)
    rng = random.Random(1)
    ph = [rng.uniform(0, 6.28) for _ in range(6)]
    for v in bm.verts:
        x, y, z = v.co
        r = 1 + 0.06 * math.sin(3 * x + ph[0]) * math.sin(4 * z + ph[1]) + 0.04 * math.sin(7 * y + ph[2] + 5 * z)
        v.co = (x * 0.15 * r, y * 0.13 * r, z * 0.19 * r)        # x: arah bagi dua (keluar)
    me = bpy.data.meshes.new('hajar_aswad'); bm.to_mesh(me); bm.free()
    me.materials.append(mat_aswad())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = bpy.data.objects.new('hajar_aswad', me)
    ob.location = (c[0] + bis[0] * 0.02, c[1] + bis[1] * 0.02, ASWAD_Z)
    ob.rotation_euler = (0, 0, math.atan2(bis[1], bis[0]))
    coll.objects.link(ob)
    # bingkai perak (sesudah kebakaran 683, dari dtk 12,6): pelat di kedua muka sudut, berbibir
    b = Buf()
    aswad_plates(b, P, 0.27, 0.27, 0.04, 0)
    fr = b.obj('hajar_aswad_perak', [mat_silver()], coll)
    _bevel(fr, 0.01)
    gk._key_vis(fr, TQ, None)
    return ob


def door_quraisy(coll):
    P = plan('quraisy'); a, b, L, t, n = walls(P)[1]
    d = DOOR_Q; xd = d['u'] * L; rng = random.Random(631)
    buf = Buf()
    door_frame(buf, a, t, n, xd, d['w'], d['z0'], d['h'], d['fr'], -0.25, d['proud'], 0)
    door_leaves(buf, a, t, n, xd, d['w'], d['z0'], d['h'], 0.045, rng, 0, 1)
    return teak(buf.obj('pintu_quraisy', [X('teak', 'wood'), mat_iron()], coll))


def door_zubair(name, wall_i, u, coll, seed):
    P = plan('zubair'); a, b, L, t, n = walls(P)[wall_i]
    d = DOOR_Z; xd = u * L; rng = random.Random(seed)
    buf = Buf()
    # kusen di dalam relung batu, daun pintu 0,16 m di belakang muka dinding, ambang batu di kaki
    door_frame(buf, a, t, n, xd, d['w'], d['z0'], d['h'], d['fr'] - 0.001, -0.30, -0.10, 0, sill=False)
    door_leaves(buf, a, t, n, xd, d['w'], d['z0'], d['h'] - 0.01, -0.15, rng, 0, 1, planks=7, battens=5)
    box_local(buf, a, t, n, xd - d['w'] / 2 - d['fr'], xd + d['w'] / 2 + d['fr'], -0.32, 0.02, 0.0, d['z0'], 2)
    return teak(buf.obj(name, [X('teak', 'wood'), mat_iron(), mat_stone()], coll))


def zubair_body(coll):
    P = plan('zubair'); rng = random.Random(683)
    W = walls(P)
    zt = DOOR_Z['z0'] + DOOR_Z['h'] + DOOR_Z['fr']                    # puncak bukaan pintu
    cs = [(0.0, 0.62)] + courses_between(rng, 0.62, zt, 0.44, 0.6) + courses_between(rng, zt, Z_ROOF_Z, 0.44, 0.62)
    cs.append((Z_ROOF_Z, H_NOW))                                       # lapis penutup (tembok pembatas)
    wo = DOOR_Z['w'] + 2 * DOOR_Z['fr']
    doors = [(1, 0.86 * W[1][2], wo, zt), (3, 0.14 * W[3][2], wo, zt)]
    b = Buf()
    masonry(b, P, cs, rng, doors=doors, mats=(1,))
    core = offset(P, -CORE_IN)
    prism(b, core, 0.0, Z_ROOF_Z, 0, top=False, bottom=False)
    roof_grid(b, core, Z_ROOF_Z, slope_to=_wall_mid(P, 0, -CORE_IN), slope=0.05, rng=rng, mi=2)
    ob = b.obj('kabah_zubair', [M('plaster'), mat_stone(), M('mud')], coll)
    return ob


def hijr_mesh(name, coll, mat, z_side=1.02, h=1.3, flat=False):
    """Dinding Hijr sebagai sapuan penampang (sisi tegak, puncak membulat) di sepanjang garis tengah huruf U.
    Tapak = cincin OSM 315911894 (dihaluskan), sama dengan kotak abu-abu."""
    pts = osm.way_xy(315911894)[:-1]
    inner, outer = pts[:11], pts[11:][::-1]           # lengkung dalam (dekat Ka'bah) dan luar, dari ujung timur
    N = 64
    A, B = _resample(inner, N), _resample(outer, N)
    if flat:   # dinding batu awal: sisi tegak, puncak datar dengan tepi sedikit dipangkas
        c = 0.06
        prof = [(0.0, 0.0), (0.0, h - c), (c, h), (1.0 - c, h), (1.0, h - c), (1.0, 0.0)]
    else:      # marmer: puncak membulat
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
    """Titik merata menurut panjang busur pada polyline yang dihaluskan Catmull-Rom."""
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
    """Batu Maqam: balok batu kasar +-0,40 x 0,38 x 0,50 m (sudut membulat, permukaan aus) di atas lempeng;
    tapak tetap di dalam kotak 0,9 m kotak abu-abu."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    pn = 5.0                                               # norma-p: 2 = bola, besar = kubus tajam
    for v in bm.verts:
        x, y, z = v.co
        q = (abs(x) ** pn + abs(y) ** pn + abs(z) ** pn) ** (1 / pn)
        x, y, z = x / q, y / q, z / q
        k = 1 + 0.035 * math.sin(3 * x + 1) * math.cos(4 * y + 2) + 0.025 * math.sin(6 * z + 3 * x) + 0.012 * math.sin(11 * y + 5 * z)
        v.co = (x * 0.20 * k, y * 0.19 * k, z * 0.25 * k + 0.12 + 0.25 - 0.01)
    me = bpy.data.meshes.new('maqam_batu'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('maqam_batu', me); ob.location = (mx, my, 0); coll.objects.link(ob)
    me.materials.append(_mat('kaaba_maqam', (0.23, 0.19, 0.13), 0.88, bump=0.6, scale=22.0))   # linear: batu kapur kuning kusam
    sb = Buf(); prism(sb, [(mx - 0.45, my - 0.45), (mx + 0.45, my - 0.45), (mx + 0.45, my + 0.45), (mx - 0.45, my + 0.45)], 0.0, 0.12, 0)
    s = sb.obj('maqam_lempeng', [mat_stone()], coll)
    _bevel(s, 0.02)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return geo.join([ob, s], 'maqam_batu')


# ---------------------------------------------------------------- build

def build(scene):
    coll = geo.coll(NAME)
    # --- Quraisy (dtk 0 -> 12,6) ---
    for q in quraisy_body(coll):
        gk._key_vis(q, None, TQ)
    dq = door_quraisy(coll); gk._key_vis(dq, None, TQ)
    P = plan('quraisy'); a, b, L, t, n = walls(P)[0]
    mb = Buf(); mizab(mb, a, t, n, MIZAB['u'] * L, MIZAB['z0'], MIZAB['w'], MIZAB['h'], MIZAB['out'], MIZAB['inn'], MIZAB['tilt'])
    mz = teak(mb.obj('mizab_awal', [X('teak', 'wood')], coll), (n[0], n[1], 0.0)); gk._key_vis(mz, None, TQ)
    # --- Ibnu Zubair (dtk 12,6 -> 18,3), tumbuh dari tinggi Quraisy seperti kotak abu-abu ---
    z = zubair_body(coll)
    gk._key_vis(z, TQ, TH)
    z.scale.z = H_QURAISY / H_NOW; z.keyframe_insert('scale', index=2, frame=era.frame(TQ))
    z.scale.z = 1.0; z.keyframe_insert('scale', index=2, frame=era.frame(T_ZUBAIR + 1.6))
    de = door_zubair('pintu_zubair_timur', 1, 0.86, coll, 684)
    dw = door_zubair('pintu_zubair_barat', 3, 0.14, coll, 685)
    for d in (de, dw):
        gk._key_vis(d, TQ, TH)
    Pz = plan('zubair'); a, b, L, t, n = walls(Pz)[0]
    mb = Buf(); mizab(mb, a, t, n, 0.5 * L, Z_ROOF_Z - 0.06, MIZAB['w'], MIZAB['h'], MIZAB['out'], 0.4, MIZAB['tilt'])
    mzz = teak(mb.obj('mizab_zubair', [X('teak', 'wood')], coll), (n[0], n[1], 0.0)); gk._key_vis(mzz, TQ, TH)
    # mizab ikut tumbuh bersama bangunan
    mzz.scale.z = H_QURAISY / H_NOW; mzz.keyframe_insert('scale', index=2, frame=era.frame(TQ))
    mzz.scale.z = 1.0; mzz.keyframe_insert('scale', index=2, frame=era.frame(T_ZUBAIR + 1.6))
    # --- kini (dtk 18,3 ->): kotak abu-abu, selalu tertutup kain ---
    nw = geo.prism('kabah_kini', plan('now'), H_NOW, mat=M('kaaba_stone'), collection=coll)
    gk._key_vis(nw, TH, None)
    sh, iq, aw, ym = plan('now')
    d_h = gk._door('pintu_kini', iq, aw, 0.82, 1.9, 2.22, 3.1, M('wood'), coll); gk._key_vis(d_h, TH, 30.0)
    d_g = gk._door('pintu_emas', iq, aw, 0.82, 1.9, 2.22, 3.1, M('gold'), coll); gk._key_vis(d_g, 30.0, None)
    base = []
    for p0, p1 in ((iq, aw), (aw, ym), (ym, sh)):
        Lw = math.dist(p0, p1); c = gk._lerp(p0, p1, 0.5); ang = math.degrees(math.atan2(p1[1] - p0[1], p1[0] - p0[0]))
        nx, ny = (p1[1] - p0[1]) / Lw, -(p1[0] - p0[0]) / Lw
        base.append(geo.box('syadzarwan', Lw, 0.6, 0.35, (c[0] + nx * 0.3, c[1] + ny * 0.3, 0), ang, M('marble'), coll))
    sz = geo.join(base, 'syadzarwan'); gk._key_vis(sz, TH, None)
    m = gk._lerp(sh, iq, 0.5)
    ob = geo.box('mizab', 0.3, 2.6, 0.25, (m[0] - 0.9 * math.sin(math.radians(326.3)) * -1, m[1] + 0.9 * math.cos(math.radians(326.3)),
                 H_NOW - 0.4), 56.3, M('gold'), coll)
    gk._key_vis(ob, TH, None)
    # --- Hajar Aswad (semua zaman) ---
    hajar_aswad(coll)
    # --- Hijr: batu sampai dtk 23, lalu marmer; tapak sama ---
    hb = hijr_mesh('hijr_batu', coll, M('stone_dark'), h=1.1, flat=True); gk._key_vis(hb, None, T_HIJR_MARMER)
    hm = hijr_mesh('hijr', coll, M('marble'))
    hm.material_slots[0].link = 'OBJECT'; hm.material_slots[0].material = M('marble')
    gk._key_vis(hm, T_HIJR_MARMER, None)
    # --- Maqam Ibrahim ---
    mq = osm.way_xy(473301379); mx = sum(p[0] for p in mq) / len(mq); my = sum(p[1] for p in mq) / len(mq)
    s0 = maqam_stone(coll, mx, my); gk._key_vis(s0, None, 30.5)
    s2 = geo.cylinder('maqam_kini', 0.75, 2.6, (mx, my, 0), seg=8, mat=M('gold'), collection=coll)
    d2 = geo.dome('maqam_kini_kubah', 0.75, (mx, my, 2.6), seg=8, mat=M('gold'), collection=coll)
    for o in (s2, d2):
        era.span(o, t_in=56.0, mode_in='grow', dur_in=0.8)
