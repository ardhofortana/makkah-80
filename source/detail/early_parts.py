"""Pembantu geometri modul detail early (tahap 4): penampung mesh (Acc), badan rumah berkisi dengan bukaan, loft
dinding (pagar Umar, dinding serambi, dinding halaman), purwarupa instans (balok kurma, kendi, keranjang, bangku,
tiang tambat, lampu minyak, ikat pelepah, tangga, kasau, talang) dan node Geometry Nodes penyebarnya, serta bahan.

Semua mesh dibuat langsung dari daftar titik dan muka (tanpa operator), normal ke luar, setiap bagian cangkang
tertutup (penting untuk rumah physika). Satuan meter, koordinat adegan.
"""
import math, random
import numpy as np
import bpy
from lib.mats import M

TAU = 2 * math.pi

# ---------------------------------------------------------------------------------------------------- bahan

# bahan tambahan dari detail/materials.py (agen bahan); bila belum ada jatuh ke nama palet atau bahan lokal early_*
EXTRA = {'mudbrick': 'mud', 'dry_stone': 'stone_dark', 'palm_wood': 'wood', 'palm_frond': 'early_pelepah',
         'lime_plaster': 'plaster', 'rope': 'early_tali'}
LOCAL = {   # nama: (warna sRGB a, warna sRGB b, kekasaran, skala derau, kuat bump)
    'early_gelap':      ((0.030, 0.026, 0.022), (0.045, 0.038, 0.030), 1.0, 3.0, 0.1),    # bagian dalam rumah
    'early_tanah_liat': ((0.50, 0.30, 0.19), (0.62, 0.42, 0.28), 0.85, 6.0, 0.25),        # kendi, lampu
    'early_pelepah':    ((0.42, 0.34, 0.21), (0.60, 0.52, 0.36), 0.9, 14.0, 0.5),          # pelepah kurma kering
    'early_tali':       ((0.45, 0.37, 0.26), (0.58, 0.50, 0.37), 0.95, 30.0, 0.4),
    'early_kain':       ((0.62, 0.56, 0.47), (0.74, 0.69, 0.60), 0.95, 9.0, 0.15),         # kain tenda tak dicelup
}
_mcache = {}

def _local(name):
    ca, cb, rough, sc, bump = LOCAL[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    lin = lambda c: (*(x ** 2.2 for x in c), 1.0)
    noi = nt.nodes.new('ShaderNodeTexNoise'); noi.inputs['Scale'].default_value = sc
    if 'Detail' in noi.inputs: noi.inputs['Detail'].default_value = 6.0
    tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], noi.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = lin(ca); ramp.color_ramp.elements[1].color = lin(cb)
    nt.links.new(noi.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.01
    nt.links.new(noi.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = lin(ca)
    return m

def mat(name):
    """Bahan menurut nama: palet lib.mats, tambahan dari detail.materials (dijaga), atau lokal early_*."""
    m = _mcache.get(name)
    if m is not None and m.name in bpy.data.materials:
        return m
    m = None
    if name in EXTRA:
        try:
            from detail import materials as _final
            m = _final.F(name)
        except Exception:
            m = None
        if m is None:
            fb = EXTRA[name]
            m = _local(fb) if fb.startswith('early_') else M(fb)
    elif name.startswith('early_'):
        m = _local(name)
    else:
        m = M(name)
    _mcache[name] = m
    return m


# ---------------------------------------------------------------------------------------------------- penampung mesh

def rot_mat(rx, ry, rz):
    """Matriks rotasi Euler XYZ Blender (R = Rz Ry Rx)."""
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


class Part:
    """Kumpulan titik dan muka (dengan nama bahan dan tanda halus per muka)."""

    def __init__(self):
        self.V, self.F, self.FM, self.FS = [], [], [], []

    def v(self, p):
        self.V.append((float(p[0]), float(p[1]), float(p[2]))); return len(self.V) - 1

    def f(self, idx, m, smooth=False):
        self.F.append(tuple(idx)); self.FM.append(m); self.FS.append(smooth)

    def add(self, V, F, m, smooth=False):
        b = len(self.V)
        self.V += [(float(p[0]), float(p[1]), float(p[2])) for p in V]
        ms = m if isinstance(m, (list, tuple)) else [m] * len(F)
        for f, mm in zip(F, ms):
            self.F.append(tuple(b + i for i in f)); self.FM.append(mm); self.FS.append(smooth)
        return self

    def put(self, part, pos, rot=(0, 0, 0), scl=(1, 1, 1)):
        """Salin bagian lain dengan transformasi yang sama dengan instans GN (T * R * S)."""
        V = np.asarray(part.V) * np.asarray(scl, float)
        V = V @ rot_mat(*rot).T + np.asarray(pos, float)
        b = len(self.V)
        self.V += [tuple(map(float, p)) for p in V]
        for f, mm, sm in zip(part.F, part.FM, part.FS):
            self.F.append(tuple(b + i for i in f)); self.FM.append(mm); self.FS.append(sm)


class Acc(Part):
    """Penampung satu objek: mesh + titik instans (dirender lewat modifier GN 'early_sebar')."""

    def __init__(self):
        super().__init__()
        self.IP = []     # (x, y, z, jenis, rx, ry, rz, sx, sy, sz)

    def inst(self, kind, pos, rot=(0, 0, 0), scl=(1, 1, 1)):
        self.IP.append((pos[0], pos[1], pos[2], kind, *rot, *scl))

    def to_object(self, name, coll, origin=None):
        """Buat objek; asal di (tengah x, tengah y, z terendah) titik mesh kecuali origin diberikan."""
        V = np.asarray(self.V, float).reshape(-1, 3)
        IP = np.asarray(self.IP, float).reshape(-1, 10)
        if origin is None:
            A = V if len(V) else IP[:, :3]
            origin = ((A[:, 0].min() + A[:, 0].max()) / 2, (A[:, 1].min() + A[:, 1].max()) / 2, A[:, 2].min())
        org = np.asarray(origin, float)
        nF = len(self.F)
        tot = np.fromiter((len(f) for f in self.F), np.int32, nF)
        start = np.zeros(nF, np.int32)
        if nF:
            start[1:] = np.cumsum(tot)[:-1]
        loops = np.fromiter((i for f in self.F for i in f), np.int32, int(tot.sum()))
        me = bpy.data.meshes.new(name)
        nP = len(IP)
        allv = np.concatenate([V - org, IP[:, :3] - org]) if nP else V - org
        me.vertices.add(len(allv)); me.vertices.foreach_set('co', allv.astype(np.float32).ravel())
        me.loops.add(len(loops)); me.loops.foreach_set('vertex_index', loops)
        me.polygons.add(nF); me.polygons.foreach_set('loop_start', start)
        names = []
        for m in self.FM:
            if m not in names:
                names.append(m)
        for n in names:
            me.materials.append(mat(n))
        lut = {n: i for i, n in enumerate(names)}
        me.polygons.foreach_set('material_index', np.fromiter((lut[m] for m in self.FM), np.int32, nF))
        me.polygons.foreach_set('use_smooth', np.asarray(self.FS, bool))
        if nF:
            uv = _box_uv(V, loops, start, tot)
            ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', uv.astype(np.float32).ravel())
        me.update(calc_edges=True)
        me.validate(verbose=False)
        if nP:
            nv = len(V)
            a = me.attributes.new('early_inst', 'BOOLEAN', 'POINT')
            a.data.foreach_set('value', np.concatenate([np.zeros(nv, bool), np.ones(nP, bool)]))
            a = me.attributes.new('inst_id', 'INT', 'POINT')
            a.data.foreach_set('value', np.concatenate([np.full(nv, -1), IP[:, 3]]).astype(np.int32))
            for key, sl, fill in (('inst_rot', slice(4, 7), 0.0), ('inst_scl', slice(7, 10), 1.0)):
                a = me.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
                a.data.foreach_set('vector', np.concatenate([np.full((nv, 3), fill), IP[:, sl]]).astype(np.float32).ravel())
        ob = bpy.data.objects.new(name, me); ob.location = tuple(org)
        coll.objects.link(ob)
        if nP:
            md = ob.modifiers.new('sebar', 'NODES'); md.node_group = PROTO['group']
        return ob


def _box_uv(V, loops, start, tot):
    """UV metrik proyeksi kotak per muka: muka datar -> (x, y), muka tegak -> (jarak mendatar, z)."""
    nF = len(start)
    fi = np.repeat(np.arange(nF), tot)
    nxt = np.arange(len(loops)) + 1
    last = start + tot - 1
    nxt[last] = start
    P = V[loops]; Pn = V[loops[nxt]]
    cr = np.stack([(P[:, 1] - Pn[:, 1]) * (P[:, 2] + Pn[:, 2]), (P[:, 2] - Pn[:, 2]) * (P[:, 0] + Pn[:, 0]),
                   (P[:, 0] - Pn[:, 0]) * (P[:, 1] + Pn[:, 1])], 1)
    N = np.zeros((nF, 3)); np.add.at(N, fi, cr)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    Nl = N[fi]
    flat = np.abs(Nl[:, 2]) > 0.6
    t = np.stack([-Nl[:, 1], Nl[:, 0]], 1); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    u = np.where(flat, P[:, 0], P[:, 0] * t[:, 0] + P[:, 1] * t[:, 1])
    v = np.where(flat, P[:, 1], P[:, 2])
    return np.stack([u, v], 1)


# ---------------------------------------------------------------------------------------------------- bentuk dasar

def box(part, c, ax, ay, az, hx, hy, hz, m, smooth=False):
    """Kotak tertutup berpusat c, sumbu satuan ax, ay, az (setengah ukuran hx, hy, hz)."""
    c, ax, ay, az = (np.asarray(x, float) for x in (c, ax, ay, az))
    if np.dot(np.cross(ax, ay), az) < 0:
        ay = -ay
    V = [c + ax * hx * (2 * (i & 1) - 1) + ay * hy * (2 * ((i >> 1) & 1) - 1) + az * hz * (2 * ((i >> 2) & 1) - 1) for i in range(8)]
    F = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    part.add(V, F, m, smooth)

def tube(part, p0, axis, xs, rs, n, m, smooth=True, phase=0.0, wob=None):
    """Silinder tertutup sepanjang axis: cincin di jarak xs dengan jari-jari rs (n sisi)."""
    p0 = np.asarray(p0, float); ax = np.asarray(axis, float); ax /= np.linalg.norm(ax)
    hint = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(hint, ax); u /= np.linalg.norm(u); w = np.cross(ax, u)
    b = len(part.V); V = []
    for i, (x, r) in enumerate(zip(xs, rs)):
        for k in range(n):
            a = phase + TAU * k / n
            rr = r * (1 + (wob[i][k] if wob is not None else 0.0))
            V.append(p0 + ax * x + (u * math.cos(a) + w * math.sin(a)) * rr)
    F = []
    for i in range(len(xs) - 1):
        for k in range(n):
            kn = (k + 1) % n
            F.append((i * n + k, i * n + kn, (i + 1) * n + kn, (i + 1) * n + k))
    F.append(tuple(reversed(range(n))))
    j = (len(xs) - 1) * n; F.append(tuple(j + k for k in range(n)))
    part.add(V, F, m, smooth)
    # tutup ujung datar: tandai tidak halus supaya tidak berbayang aneh
    part.FS[-1] = False; part.FS[-2] = False

def lathe(part, prof, n, m, smooth=True, c=(0, 0, 0)):
    """Benda putar sumbu Z dari profil [(r, z)] (r > 0), tutup bawah dan atas."""
    c = np.asarray(c, float)
    V = [c + np.array([r * math.cos(TAU * k / n), r * math.sin(TAU * k / n), z]) for r, z in prof for k in range(n)]
    F = []
    for i in range(len(prof) - 1):
        for k in range(n):
            kn = (k + 1) % n
            F.append((i * n + k, i * n + kn, (i + 1) * n + kn, (i + 1) * n + k))
    F.append(tuple(reversed(range(n))))
    j = (len(prof) - 1) * n; F.append(tuple(j + k for k in range(n)))
    part.add(V, F, m, smooth)
    part.FS[-1] = False; part.FS[-2] = False

def prism(part, poly, z0, z1, m):
    """Prisma tertutup dari poligon XY cembung (arah bebas)."""
    a = 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    if a < 0:
        poly = poly[::-1]
    k = len(poly)
    V = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    F = [tuple(reversed(range(k))), tuple(k + i for i in range(k))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    part.add(V, F, m)


# ---------------------------------------------------------------------------------------------------- badan rumah

def _smooth_noise(rng, amp):
    p = [rng.uniform(0, TAU) for _ in range(4)]
    def f(s, z):
        return amp * (0.55 * math.sin(1.3 * s + p[0] + 0.8 * z) + 0.3 * math.sin(3.7 * s + p[1] - 2.1 * z)
                      + 0.15 * math.sin(7.9 * s + p[2] + 4.3 * z))
    return f

def frame(corners):
    """Data sisi poligon cembung CCW: titik Q, arah d, normal luar n, panjang L."""
    Q = [np.asarray(c, float) for c in corners]
    D, N, Ls = [], [], []
    for i in range(len(Q)):
        e = Q[(i + 1) % len(Q)] - Q[i]; L = float(np.hypot(*e)); d = e / max(L, 1e-9)
        D.append(d); N.append(np.array([d[1], -d[0]])); Ls.append(L)
    return Q, D, N, Ls

def corner_t(corners, rc):
    """Jarak singgung lengkung sudut tiap pojok (dipakai juga untuk menaruh bukaan di bagian lurus)."""
    Q, D, N, Ls = frame(corners)
    T = []
    for i in range(len(Q)):
        din, dout = D[i - 1], D[i]
        th = math.acos(float(np.clip(np.dot(-din, dout), -1, 1)))
        t = rc / math.tan(th / 2)
        T.append(min(t, 0.3 * Ls[i - 1], 0.3 * Ls[i]))
    return T

def house_body(acc, corners, z0, z_top, S):
    """Badan rumah tertutup: dinding berkisi (miring ke dalam, sudut membulat, tidak rata), bukaan berceruk,
    parapet dengan atap datar di dalamnya (atau tutup datar bila par_h = 0), tutup bawah.

    corners: 4 titik CCW. S: rc, nseg, sub (jarak kolom maks, 0 = tanpa), sub_z, jit, bat, par_h, par_t, mat,
    mat_roof, mat_cap, plinth (z, bahan) atau None, erode (z tanah) atau None, mat_erode, openings, round_top,
    dips [(s0, s1, dz)], seed. Bukaan: dict(e, a0, a1, zb, zt, kind, depths [(kedalaman, bahan)], back).
    Mengembalikan info sisi, fungsi titik dinding, z atap, cincin dalam atap (2D)."""
    rng = random.Random(S['seed'])
    Q, D, NR, LEN = frame(corners)
    T = corner_t(corners, S['rc'])
    nseg = S['nseg']; ops = S.get('openings', [])
    ARC = []
    for i in range(4):
        din, dout = D[i - 1], D[i]
        th = math.acos(float(np.clip(np.dot(-din, dout), -1, 1)))
        rc = T[i] * math.tan(th / 2)
        bis = -din + dout; bis /= np.linalg.norm(bis)
        ARC.append((Q[i] + bis * (rc / math.sin(th / 2)), rc))
    cols = []
    for i in range(4):
        C, rc = ARC[i]
        T1 = Q[i] - D[i - 1] * T[i]; T2 = Q[i] + D[i] * T[i]
        a1 = math.atan2(T1[1] - C[1], T1[0] - C[0]); a2 = math.atan2(T2[1] - C[1], T2[0] - C[0])
        while a2 <= a1:
            a2 += TAU
        for k in range(1, nseg):
            a = a1 + (a2 - a1) * k / nseg; nn = np.array([math.cos(a), math.sin(a)])
            cols.append(dict(p=C + rc * nn, n=nn, e=-1, a=0.0, arc=i))
        A0, A1 = T[i], LEN[i] - T[(i + 1) % 4]
        req = sorted({A0, A1} | {o['a0'] for o in ops if o['e'] == i} | {o['a1'] for o in ops if o['e'] == i})
        av = []
        for x0, x1 in zip(req[:-1], req[1:]):
            av.append(x0)
            inside = any(o['e'] == i and o['a0'] - 1e-6 <= x0 and x1 <= o['a1'] + 1e-6 for o in ops)
            if S['sub'] > 0 and not inside and x1 - x0 > S['sub']:
                k = int(math.ceil((x1 - x0) / S['sub']))
                av += [x0 + (x1 - x0) * q / k for q in range(1, k)]
        av.append(req[-1])
        for a in av:
            arc = i if abs(a - A0) < 1e-9 else ((i + 1) % 4 if abs(a - A1) < 1e-9 else -1)
            cols.append(dict(p=Q[i] + D[i] * a, n=NR[i], e=i, a=a, arc=arc))
    Cn = len(cols)
    s = [0.0]
    for j in range(1, Cn):
        s.append(s[-1] + float(np.hypot(*(cols[j]['p'] - cols[j - 1]['p']))))
    # baris
    req = sorted({z0, z_top} | {o['zb'] for o in ops} | {o['zt'] for o in ops})
    opt = []
    if S.get('plinth'):
        opt += [S['plinth'][0], S['plinth'][0] + 0.03]
    if S.get('erode') is not None:
        opt += [S['erode'] + 0.02, S['erode'] + 0.32]
    if S.get('round_top'):
        opt += [z_top - 0.07]
    if S.get('par_h', 0) > 0:
        opt += [z_top - S['par_h']]                 # batas parapet (bahan puncak)
    zs = list(req)
    for z in opt:
        if z0 < z < z_top and all(abs(z - q) > 0.05 for q in zs):
            zs.append(z)
    zs.sort()
    if S['sub_z'] > 0:
        out = [zs[0]]
        for z in zs[1:]:
            g = z - out[-1]
            if g > S['sub_z']:
                k = int(math.ceil(g / S['sub_z'])); out += [out[-1] + g * q / k for q in range(1, k)]
            out.append(z)
        zs = out
    R = len(zs)
    H = max(z_top - z0, 0.5)
    noise = _smooth_noise(rng, S['jit'])
    dzt = [0.0] * Cn
    for s0, s1, dz in S.get('dips', []):
        for j in range(Cn):
            if s0 <= s[j] <= s1:
                w = math.sin(math.pi * (s[j] - s0) / max(s1 - s0, 1e-6))
                dzt[j] = min(dzt[j], dz * w)
    # parapet tidak sama tinggi per sisi dan dinding sedikit condong per sisi (lengkung sudut: rata-rata dua sisi)
    edz = S.get('edge_dz', (0.0,) * 4); elean = S.get('edge_lean', (0.0,) * 4)
    def per_edge(vals, c):
        return vals[c['e']] if c['e'] >= 0 else 0.5 * (vals[c['arc'] - 1] + vals[c['arc']])
    for j, c in enumerate(cols):
        dzt[j] += per_edge(edz, c)
    lean = [per_edge(elean, c) for c in cols]
    def off_b(z):
        return -S['bat'] * (z - z0)               # bat: kemiringan per meter tinggi
    def extra(z):
        e = 0.0
        if S.get('erode') is not None and z < S['erode'] + 0.3:
            e -= 0.05
        if S.get('plinth') and z <= S['plinth'][0] + 1e-6:
            e += 0.03
        return e
    vid = np.zeros((R, Cn), int)
    top_band = z_top - 0.075
    for k, z in enumerate(zs):
        ex = extra(z)
        for j, c in enumerate(cols):
            o = off_b(z) + ex + noise(s[j], z) + lean[j] * (z - z0) / H
            zz = z
            if z >= top_band and k > 0:
                zz = z + dzt[j]
                if k == R - 1 and S.get('round_top'):
                    o -= 0.035
            P = c['p'] + c['n'] * o
            vid[k, j] = acc.v((P[0], P[1], zz))
    # kisi dan lubang
    hole = np.zeros((R - 1, Cn), bool); oidx = []
    for o in ops:
        j0 = next(j for j, c in enumerate(cols) if c['e'] == o['e'] and abs(c['a'] - o['a0']) < 1e-9)
        j1 = next(j for j, c in enumerate(cols) if c['e'] == o['e'] and abs(c['a'] - o['a1']) < 1e-9)
        k0 = zs.index(o['zb']); k1 = zs.index(o['zt'])
        hole[k0:k1, j0:j1] = True; oidx.append((j0, j1, k0, k1))
    zr = z_top - S.get('par_h', 0)
    def wmat(zm):
        if S.get('plinth') and zm < S['plinth'][0]:
            return S['plinth'][1]
        if S.get('erode') is not None and zm < S['erode'] + 0.3 and S.get('mat_erode'):
            return S['mat_erode']
        if S.get('mat_cap') and zm > zr - 0.02 and S.get('par_h', 0) > 0:
            return S['mat_cap']
        return S['mat']
    for k in range(R - 1):
        mk = wmat((zs[k] + zs[k + 1]) / 2)
        for j in range(Cn):
            if hole[k, j]:
                continue
            jn = (j + 1) % Cn
            acc.f((vid[k, j], vid[k, jn], vid[k + 1, jn], vid[k + 1, j]), mk)
    for o, (j0, j1, k0, k1) in zip(ops, oidx):
        loop = [vid[k0, j] for j in range(j0, j1 + 1)] + [vid[k, j1] for k in range(k0 + 1, k1 + 1)]
        loop += [vid[k1, j] for j in range(j1 - 1, j0 - 1, -1)] + [vid[k, j0] for k in range(k1 - 1, k0, -1)]
        n3 = np.array([NR[o['e']][0], NR[o['e']][1], 0.0])
        base = [np.asarray(acc.V[v]) for v in loop]
        prev = loop; nl = len(loop)
        for dep, mm in o['depths']:
            ring = [acc.v(p - n3 * dep) for p in base]
            for q in range(nl):
                acc.f((prev[q], prev[(q + 1) % nl], ring[(q + 1) % nl], ring[q]), mm)
            prev = ring
        acc.f(tuple(prev), o['back'])
    # parapet, atap, tutup bawah
    top = vid[R - 1]
    inner = []
    if S.get('par_h', 0) > 0:
        pt = S['par_t']; it, ib = [], []
        for j, c in enumerate(cols):
            Po = np.asarray(acc.V[top[j]])
            dep = pt
            if c['arc'] >= 0:                  # lengkung sudut: jari-jari dalam tidak boleh negatif (lipatan)
                r_out = float(np.dot(Po[:2] - ARC[c['arc']][0], c['n']))
                dep = r_out - max(r_out - pt, 0.03)
            Pi = Po[:2] - c['n'] * dep
            it.append(acc.v((Pi[0], Pi[1], Po[2]))); ib.append(acc.v((Pi[0], Pi[1], zr))); inner.append(Pi)
        mc = S.get('mat_cap') or S['mat']
        for j in range(Cn):
            jn = (j + 1) % Cn
            acc.f((top[j], top[jn], it[jn], it[j]), mc)
            acc.f((it[j], it[jn], ib[jn], ib[j]), S['mat'])
        cx = sum(p[0] for p in inner) / Cn; cy = sum(p[1] for p in inner) / Cn
        ci = acc.v((cx, cy, zr + 0.03))
        for j in range(Cn):
            acc.f((ib[j], ib[(j + 1) % Cn], ci), S['mat_roof'])
    else:
        P = [np.asarray(acc.V[v]) for v in top]
        cx = sum(p[0] for p in P) / Cn; cy = sum(p[1] for p in P) / Cn
        ci = acc.v((cx, cy, z_top + 0.02))
        for j in range(Cn):
            acc.f((top[j], top[(j + 1) % Cn], ci), S['mat_roof'])
        inner = [p[:2] for p in P]
    cx = sum(c['p'][0] for c in cols) / Cn; cy = sum(c['p'][1] for c in cols) / Cn
    cb = acc.v((cx, cy, z0))
    for j in range(Cn):
        acc.f((vid[0, (j + 1) % Cn], vid[0, j], cb), S['mat'])

    def wall_pt(e, a, z, out=0.0):
        """Titik di muka dinding sisi e (jarak a dari pojok e) pada tinggi z, digeser out ke luar."""
        p = Q[e] + D[e] * a + NR[e] * (off_b(z) + elean[e] * (z - z0) / H + out)
        return np.array([p[0], p[1], z])
    roof = inset_poly([tuple(q) for q in Q], S.get('par_t', 0.0) - off_b(z_top) + 0.04)
    return dict(Q=Q, D=D, N=NR, L=LEN, T=T, z_roof=zr, wall_pt=wall_pt, inner=inner, roof=roof, off_b=off_b)


def inset_poly(poly, q):
    """Poligon cembung CCW diperkecil q m (garis sisi digeser ke dalam)."""
    n = len(poly); lines = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1e-9
        lines.append(((a[0] - ey / L * q, a[1] + ex / L * q), (ex, ey)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append(p2); continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


# ---------------------------------------------------------------------------------------------------- loft dinding

def loft(acc, path, normals, prof, zb, zt, mats, closed=False, jit=None):
    """Dinding sepanjang lintasan 2D. prof: [(offset, 'b'|'t'|'f', dz)] urut: muka luar naik, puncak, muka dalam turun
    (offset > 0 ke arah normal; 'b' dz dari dasar, 't' dz dari puncak, 'f' pecahan tinggi). zb, zt: z dasar dan
    puncak per titik lintasan. mats: bahan per segmen profil
    (len(prof) segmen, segmen terakhir = alas). jit: fungsi (j, m) -> geser offset tambahan."""
    np_ = len(prof); rings = []
    for j, (p, n) in enumerate(zip(path, normals)):
        r = []
        for m, (o, mode, dz) in enumerate(prof):
            z = (zb[j] + dz) if mode == 'b' else (zt[j] + dz) if mode == 't' else (zb[j] + dz * (zt[j] - zb[j]))
            oo = o + (jit(j, m) if jit else 0.0)
            r.append(acc.v((p[0] + n[0] * oo, p[1] + n[1] * oo, z)))
        rings.append(r)
    J = len(rings)
    for j in range(J if closed else J - 1):
        a, b = rings[j], rings[(j + 1) % J]
        for m in range(np_):
            mn = (m + 1) % np_
            mm = mats[m](j) if callable(mats[m]) else mats[m]
            acc.f((a[m], b[m], b[mn], a[mn]), mm)
    if not closed:
        m0 = mats[1](0) if callable(mats[1]) else mats[1]
        acc.f(tuple(rings[0]), m0)
        acc.f(tuple(reversed(rings[-1])), m0)

def miter_normals(path, closed=False):
    """Normal kanan (luar untuk lintasan CCW) per titik, disambung miter."""
    P = [np.asarray(p, float) for p in path]; n = len(P); out = []
    for j in range(n):
        if closed:
            a, b, c = P[j - 1], P[j], P[(j + 1) % n]
        else:
            a = P[j - 1] if j > 0 else None; b = P[j]; c = P[j + 1] if j < n - 1 else None
        ns = []
        for u, v in ((a, b), (b, c)):
            if u is None or v is None:
                continue
            d = v - u; d /= max(np.linalg.norm(d), 1e-9); ns.append(np.array([d[1], -d[0]]))
        m = sum(ns); m /= max(np.linalg.norm(m), 1e-9)
        cs = max(0.5, float(np.dot(m, ns[0])))
        out.append(m / cs)
    return out


# ---------------------------------------------------------------------------------------------------- purwarupa

KINDS = ['balok', 'balok_b', 'kendi', 'kendi_b', 'keranjang', 'bangku', 'batu_naik', 'tiang_tambat', 'lampu',
         'pelepah', 'tangga', 'kasau', 'tiang_serambi', 'talang', 'naungan']
K = {k: i for i, k in enumerate(KINDS)}
PROTO = {}

def _p_balok(seed):
    """Ujung balok batang kurma: sepanjang +X dari 0 ke 1, jari-jari 1, sedikit tidak bulat."""
    rng = random.Random(seed); p = Part(); n = 7
    xs = [0.0, 0.5, 0.92, 1.0]; rs = [1.0, 1.0, 0.97, 0.86]
    wob = [[rng.uniform(-0.08, 0.08) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, 0), (1, 0, 0), xs, rs, n, 'palm_wood', True, rng.uniform(0, 1), wob)
    return p

def _p_kendi():
    p = Part()
    prof = [(0.07, 0.0), (0.13, 0.05), (0.20, 0.18), (0.22, 0.30), (0.19, 0.42), (0.10, 0.52), (0.065, 0.56),
            (0.065, 0.62), (0.085, 0.65)]
    lathe(p, prof, 12, 'early_tanah_liat')
    return p

def _p_kendi_b():
    p = Part()
    prof = [(0.12, 0.0), (0.24, 0.08), (0.31, 0.25), (0.30, 0.42), (0.22, 0.55), (0.15, 0.60), (0.16, 0.64)]
    lathe(p, prof, 14, 'early_tanah_liat')
    return p

def _p_keranjang():
    p = Part()
    prof = [(0.17, 0.0), (0.21, 0.04), (0.25, 0.26), (0.26, 0.30)]
    lathe(p, prof, 12, 'palm_frond', smooth=True)
    lathe(p, [(0.22, 0.26), (0.24, 0.36), (0.18, 0.40)], 10, 'palm_frond')        # isi menggunung (kurma, jerami)
    return p

def _p_bangku():
    p = Part()
    box(p, (0, 0, 0.21), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.65, 0.24, 0.21, 'dry_stone')
    box(p, (0.0, 0.0, 0.44), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.70, 0.27, 0.03, 'dry_stone')
    return p

def _p_batu_naik():
    p = Part()
    box(p, (0, 0, 0.17), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.38, 0.32, 0.17, 'dry_stone')
    box(p, (0.12, 0, 0.42), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.24, 0.30, 0.10, 'dry_stone')
    return p

def _p_tiang_tambat():
    rng = random.Random(7); p = Part(); n = 7
    xs = [0.0, 0.6, 1.1, 1.15]; rs = [0.075, 0.07, 0.06, 0.045]
    wob = [[rng.uniform(-0.1, 0.1) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, -0.2), (0.03, 0.0, 1.0), xs, rs, n, 'palm_wood', True, 0.0, wob)
    tube(p, (-0.09, 0, 0.82), (1, 0, 0), [0, 0.18], [0.035, 0.035], 6, 'rope')       # lilitan tali
    return p

def _p_lampu():
    """Lampu minyak tanah liat kecil di atas alas batu (dinding Umar)."""
    p = Part()
    box(p, (0, 0, 0.05), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.10, 0.10, 0.05, 'dry_stone')
    lathe(p, [(0.03, 0.10), (0.075, 0.115), (0.08, 0.135), (0.05, 0.155), (0.025, 0.165), (0.03, 0.175)], 10,
          'early_tanah_liat')
    tube(p, (0.05, 0, 0.14), (1, 0, 0.15), [0.0, 0.07], [0.022, 0.016], 6, 'early_tanah_liat')   # cucuk sumbu
    return p

def _p_pelepah():
    """Ikat pelepah kurma tergeletak: beberapa bilah pipih panjang 2,4 m sepanjang +X."""
    rng = random.Random(11); p = Part()
    for k in range(7):
        y = rng.uniform(-0.25, 0.25); z = 0.03 + 0.04 * k; a = rng.uniform(-0.12, 0.12)
        c = (1.2 + rng.uniform(-0.1, 0.1), y, z)
        ax = (math.cos(a), math.sin(a), 0.0); ay = (-math.sin(a), math.cos(a), 0.0)
        box(p, c, ax, ay, (0, 0, 1), 1.2, rng.uniform(0.10, 0.18), 0.02, 'palm_frond')
    return p

def _p_tangga():
    """Tangga kayu satuan: tinggi 1 (diskala), dua ibu tangga di y +-0,22, 8 anak tangga."""
    p = Part()
    for y in (-0.22, 0.22):
        box(p, (0, y, 0.5), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.035, 0.035, 0.5, 'palm_wood')
    for k in range(8):
        box(p, (0, 0, (k + 0.7) / 8.6), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.022, 0.24, 0.012, 'palm_wood')
    return p

def _p_kasau():
    """Kasau/balok kasar satuan: sepanjang +X 0..1, penampang +-1 (diskala)."""
    rng = random.Random(5); p = Part(); n = 6
    xs = [0.0, 0.35, 0.7, 1.0]; rs = [1.0] * 4
    wob = [[rng.uniform(-0.1, 0.1) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, 0), (1, 0, 0), xs, rs, n, 'palm_wood', False, 0.4, wob)
    return p

def _p_tiang_serambi():
    """Tiang batang kurma serambi Utsman (tinggi 3,22 m) dengan bantalan kayu di atasnya."""
    rng = random.Random(3); p = Part(); n = 8
    xs = [0.0, 0.4, 1.2, 2.0, 2.8, 3.07]; rs = [0.155, 0.15, 0.145, 0.14, 0.135, 0.13]
    wob = [[rng.uniform(-0.06, 0.06) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, -0.1), (0, 0, 1), xs, rs, n, 'palm_wood', True, 0.0, wob)
    box(p, (0, 0, 3.045), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.17, 0.17, 0.075, 'palm_wood')          # kepala
    box(p, (0, 0, 3.16), (0, 1, 0), (-1, 0, 0), (0, 0, 1), 0.36, 0.12, 0.06, 'palm_wood')           # bantalan
    return p

def _p_talang():
    """Talang kayu atap: palung sepanjang +X 0..1 (diskala panjangnya)."""
    p = Part()
    box(p, (0.5, 0, 0.0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.5, 0.09, 0.025, 'palm_wood')
    for y in (-0.075, 0.075):
        box(p, (0.5, y, 0.05), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.5, 0.015, 0.035, 'palm_wood')
    return p

def _p_naungan():
    """Naungan pelepah di atap ('arisy): 4 tiang + tikar pelepah 2,4 x 1,8 m, tinggi 1,9 m (diskala)."""
    rng = random.Random(9); p = Part()
    for x, y in ((-1.1, -0.8), (1.1, -0.8), (1.1, 0.8), (-1.1, 0.8)):
        tube(p, (x, y, -0.05), (rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 1), [0, 1.95], [0.06, 0.05], 6,
             'palm_wood', True)
    for y in (-0.8, 0.8):
        box(p, (0, y, 1.93), (1, 0, 0), (0, 1, 0), (0, 0, 1), 1.25, 0.05, 0.05, 'palm_wood')
    for k in range(9):
        x = -1.2 + 2.4 * (k + 0.5) / 9
        a = rng.uniform(-0.06, 0.06)
        box(p, (x, rng.uniform(-0.05, 0.05), 2.0 + 0.012 * (k % 2)), (math.cos(a + math.pi / 2), math.sin(a + math.pi / 2), 0),
            (math.cos(a), math.sin(a), 0), (0, 0, 1), 1.0, 0.15, 0.02, 'palm_frond')
    return p

BUILDERS = {'balok': lambda: _p_balok(1), 'balok_b': lambda: _p_balok(2), 'kendi': _p_kendi, 'kendi_b': _p_kendi_b,
            'keranjang': _p_keranjang, 'bangku': _p_bangku, 'batu_naik': _p_batu_naik, 'tiang_tambat': _p_tiang_tambat,
            'lampu': _p_lampu, 'pelepah': _p_pelepah, 'tangga': _p_tangga, 'kasau': _p_kasau,
            'tiang_serambi': _p_tiang_serambi, 'talang': _p_talang, 'naungan': _p_naungan}

def part(kind):
    """Geometri purwarupa (untuk disalin nyata ke rumah physika)."""
    return PROTO['parts'][kind]

def make_protos():
    """Koleksi purwarupa 'early_proto' (tidak ditautkan ke adegan; hanya dirender lewat instans) dan node GN."""
    if PROTO.get('coll') and PROTO['coll'].name in bpy.data.collections:
        return PROTO
    coll = bpy.data.collections.new('early_proto')
    coll.use_fake_user = True
    parts = {}
    for i, k in enumerate(KINDS):
        pr = BUILDERS[k](); parts[k] = pr
        a = Acc(); a.V, a.F, a.FM, a.FS = list(pr.V), list(pr.F), list(pr.FM), list(pr.FS)
        ob = a.to_object(f'early_p{i:02d}_{k}', coll, origin=(0.0, 0.0, 0.0))
        if k in ('balok', 'balok_b', 'kasau', 'talang', 'pelepah'):
            ob['serat'] = (1.0, 0.0, 0.0)          # arah serat kayu/pelepah (konvensi detail/materials.py)
        elif k == 'naungan':
            ob['serat'] = (0.0, 1.0, 0.0)
    PROTO.update(coll=coll, parts=parts, group=_gn_group(coll))
    return PROTO

def _gn_group(coll):
    """Node 'early_sebar': titik lepas bertanda early_inst -> instans purwarupa (inst_id, inst_rot, inst_scl)."""
    ng = bpy.data.node_groups.new('early_sebar', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, Lk = ng.nodes, ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    def attr(name, typ):
        a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = typ; a.inputs['Name'].default_value = name
        return a.outputs['Attribute']
    sep = N.new('GeometryNodeSeparateGeometry'); sep.domain = 'POINT'
    Lk.new(gi.outputs[0], sep.inputs['Geometry']); Lk.new(attr('early_inst', 'BOOLEAN'), sep.inputs['Selection'])
    m2p = N.new('GeometryNodeMeshToPoints'); Lk.new(sep.outputs['Selection'], m2p.inputs['Mesh'])
    ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'
    ci.inputs['Collection'].default_value = coll
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    iop = N.new('GeometryNodeInstanceOnPoints')
    Lk.new(m2p.outputs['Points'], iop.inputs['Points']); Lk.new(ci.outputs[0], iop.inputs['Instance'])
    iop.inputs['Pick Instance'].default_value = True
    Lk.new(attr('inst_id', 'INT'), iop.inputs['Instance Index'])
    rot = attr('inst_rot', 'FLOAT_VECTOR')
    try:
        e2r = N.new('FunctionNodeEulerToRotation'); Lk.new(rot, e2r.inputs[0]); Lk.new(e2r.outputs[0], iop.inputs['Rotation'])
    except RuntimeError:
        Lk.new(rot, iop.inputs['Rotation'])
    Lk.new(attr('inst_scl', 'FLOAT_VECTOR'), iop.inputs['Scale'])
    join = N.new('GeometryNodeJoinGeometry')
    Lk.new(iop.outputs['Instances'], join.inputs[0]); Lk.new(sep.outputs['Inverted'], join.inputs[0])
    Lk.new(join.outputs[0], go.inputs[0])
    return ng
