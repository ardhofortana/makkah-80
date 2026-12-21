"""Kiswah detail (tahap 4): kain bergaris Yaman dan kain putih simulasi untuk babak 1; keadaan sesudahnya kotak abu-abu.

Pengganti source/greybox/kiswah.py bila 'kiswah' disebut di --detail. Jadwal tetap (atlas_data.json):
bergaris sejak awal sampai 9,2 -> putih turun 7,0-9,0 (simulasi kain, diam ~9,2) dan terangkat 12,6-13,4 -> merah,
hitam, sabuk emas, tirai pintu memakai pembuat kotak abu-abu (greybox.kiswah) dengan waktu yang sama.

Kain bergaris (dtk 0-9,2, kamera 21-95 m): satu lembar mengelilingi denah Quraisy dari kelim (+-0,3 m) sampai di
bawah lis atap (8,55 m), dijahit dari panel selebar +-1 m (kampuh tegak, lipatan tiap panel berbeda), lipatan tegak
yang membesar ke bawah, lipatan tarik yang menyebar seperti kipas dari setiap titik ikatan, sedikit menggelembung,
mengembang dan berkerut di kaki; angin halus (Displace bertekstur awan, hanya bagian bawah, <= 1,2 cm). Kelim diikat
tali ke pasak kayu di tanah setiap kampuh (pasak = instance Geometry Nodes); tali dan pasak tetap tampak sampai 12,6
(mengikat kain putih). Lubang untuk pintu, Hajar Aswad, dan mizab.
Koordinat untuk bahan M('kiswah_stripe') (konvensi detail/materials.py: garis MENDATAR mengikuti V): UV aktif
'UVMap' dalam METER, U = jarak keliling searah jarum jam dari sudut Syami (pada jarak 3 cm dari dinding), V = tinggi
dari kelim nominal 0,30 m ke atas. Kain putih sama (U keliling bentuk diam, V dari kelim putih), jadi garis dan
tenunan tidak berenang saat kain bergerak.

Kain putih (dtk 7,0-13,4): simulasi kain Blender sekali (blender -t 1), disimpan di cache/bake/kiswah/
putih_<hash>.npz (+ .json parameter). Hash = sha1 dari semua parameter geometri dan simulasi + versi Blender.
Awal: kain terlipat rapat (akordeon) di bawah lis atap; dilepas pada dtk 7,0, terurai turun menutupi kain bergaris,
bertumbukan dengan selubung kain bergaris (proksi, tak dirender) dan tanah. Hasil disimpan di .blend sebagai shape key
per frame (tidak bergantung berkas luar). Sesudah diam bentuknya ditahan; terangkat 12,6-13,4 dengan skala Z dari tepi
atas seperti kotak abu-abu (tepi atas ikut naik bersama bangunan Ibnu Zubair).
"""
import hashlib, json, math, os, random, time
import numpy as np
import bpy
from lib import era, geo
from lib.mats import M
from greybox import kaaba as gk
from greybox import kiswah as gkw
from detail import kaaba as dk

NAME = 'kiswah'
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BAKE_DIR = os.path.join(ROOT, 'cache', 'bake', 'kiswah')
VERSI = 5                         # naikkan bila kode simulasi atau geometri kain putih berubah

# --- kain bergaris ---
Z_TOP = dk.Z_COPE                 # tepi atas, terselip di bawah lis jati
Z_HEM0 = 0.30                     # kelim nominal (kotak abu-abu: BOTTOM 0,3)
D0 = 0.03                         # jarak kain ke muka dinding di tepi atas
PANEL = 1.0                       # lebar panel tenun (kampuh tegak)
T_STRIPE_OUT = 9.2
# --- kain putih ---
T_W_IN, T_W_SETTLE, T_W_OUT = 7.0, 9.8, 13.4
T_LIFT = (12.6, 13.4)
W_TOP, W_BOT = Z_TOP - 0.02, 0.33
W_DS, W_DZ = 0.12, 0.12           # jarak kisi kain putih (m)
W_GAP = 0.04                      # jarak kain putih di luar selubung kain bergaris
# bmodel LINEAR: model lentur ANGULAR mengambil sudut diam dari bentuk awal (akordeon), bukan dari shape key diam,
# jadi kain melipat kembali; LINEAR memakai panjang diam dari shape key 'lurus' (diuji tahap 4).
SIM = dict(quality=6, mass=0.25, air=0.6, tension=40.0, compression=20.0, shear=10.0, bending=0.3, bmodel='LINEAR',
           tdamp=5.0, sdamp=5.0, bdamp=0.5, pin=3.0, dist=0.012, cq=3, thick=0.015, friction=0.5,
           fold_dz=0.010, flat_rows=4)


def ss(e0, e1, x):
    """smoothstep (e0 boleh > e1)."""
    t = np.clip((np.asarray(x, dtype=float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- kolom keliling

class Ring:
    """Stasiun (kolom kisi) di sekeliling denah: sisi lurus + busur di setiap sudut. Posisi pada jarak d keluar dari
    muka dinding = B + N * d (N normal keluar, berputar di busur), jadi kolom tetap tegak walau d berubah per baris."""

    def __init__(self, poly, ds, breaks=None, K=4, d_ref=D0):
        self.W = dk.walls(poly); self.poly = poly
        breaks = breaks or {}
        st = []
        for i in range(4):
            a, b, L, t, n = self.W[i]
            fb = sorted(x for x in breaks.get(i, []) if 0.0 < x < L)
            xs = list(np.linspace(0.0, L, max(2, int(round(L / ds))) + 1))
            xs = [x for x in xs if all(abs(x - f) > 0.35 * ds for f in fb) or x in (0.0, L)] + fb
            for x in sorted(set(round(x, 6) for x in xs)):
                st.append((0, i, x))
            for k in range(1, K):
                st.append((1, (i + 1) % 4, k / K))
        self.st = st; self.N = len(st)
        B = np.zeros((self.N, 2)); Nn = np.zeros((self.N, 2)); self.wall = np.zeros(self.N, int); self.x = np.zeros(self.N)
        for j, (kind, idx, p) in enumerate(st):
            if kind == 0:
                a, b, L, t, n = self.W[idx]
                B[j] = (a[0] + t[0] * p, a[1] + t[1] * p); Nn[j] = n; self.wall[j] = idx; self.x[j] = p
            else:
                c = poly[idx]; n0 = self.W[idx - 1][4]; n1 = self.W[idx][4]
                a0 = math.atan2(n0[1], n0[0]); a1 = math.atan2(n1[1], n1[0])
                da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
                th = a0 + da * p
                B[j] = c; Nn[j] = (math.cos(th), math.sin(th)); self.wall[j] = -1 - idx; self.x[j] = p
        self.B, self.Nn = B, Nn
        q = self.pos(np.full(self.N, d_ref))
        seg = np.linalg.norm(np.roll(q, -1, axis=0) - q, axis=1)
        self.s = np.concatenate([[0.0], np.cumsum(seg)[:-1]]); self.P = float(seg.sum())
        # s pusat setiap sudut (stasiun busur tengah); s_c[i] = sudut poly[i]
        self.s_c = {idx: self.s[j] for j, (k, idx, p) in enumerate(st) if k == 1 and abs(p - 0.5) < 1e-6}
        self.s_corner = np.array([self.s_c[i] for i in range(4)])

    def pos(self, d):
        d = np.asarray(d, dtype=float)
        return self.B + self.Nn * d[..., None]

    def s_of(self, wall, x):
        j = next(j for j, (k, i, p) in enumerate(self.st) if k == 0 and i == wall)
        return self.s[j] + x

    def cdist(self, s, s0):
        """Jarak keliling (siklik)."""
        d = np.abs(np.asarray(s) - s0) % self.P
        return np.minimum(d, self.P - d)


def _walls_q():
    return dk.walls(gk.plan('quraisy'))


def holes(pad=0.0):
    """Lubang kain dalam (s pada jarak D0, z): pintu, Hajar Aswad, mizab. Dipakai kain bergaris (pad 0) dan putih."""
    W = _walls_q(); r = Ring(gk.plan('quraisy'), 1.0)
    d = dk.DOOR_Q
    xd = d['u'] * W[1][2]; hw = d['w'] / 2 + d['fr'] + 0.08
    sd = r.s_of(1, xd)
    s_aw = r.s_c[2]                                   # sudut Hajar Aswad = poly[2]
    xm = dk.MIZAB['u'] * W[0][2]; sm = r.s_of(0, xm)
    z_door = (d['z0'] - 0.10, d['z0'] + d['h'] + d['fr'] + 0.03)
    return [dict(name='pintu', s=(sd - hw - pad, sd + hw + pad), z=(z_door[0] - pad, z_door[1] + pad)),
            dict(name='aswad', s=(s_aw - 0.31 - pad, s_aw + 0.31 + pad), z=(dk.ASWAD_Z - 0.31 - pad, dk.ASWAD_Z + 0.31 + pad)),
            dict(name='mizab', s=(sm - 0.17 - pad, sm + 0.17 + pad), z=(dk.MIZAB['z0'] - 0.08 - pad, 99.0))]


def hole_breaks(hl, ring_tmp=None):
    """Titik sambung kolom wajib (per dinding, meter) di tepi lubang."""
    W = _walls_q(); r = ring_tmp or Ring(gk.plan('quraisy'), 1.0)
    out = {0: [], 1: [], 2: [], 3: []}
    for h in hl:
        for s in h['s']:
            # cari dinding yang memuat s
            for i in range(4):
                s0 = r.s_of(i, 0.0)
                if s0 - 1e-6 <= s <= s0 + W[i][2] + 1e-6:
                    out[i].append(s - s0)
    return out


def _panels(ring):
    """Untuk setiap stasiun: id panel, jarak ke kampuh terdekat, jarak ke ikatan terdekat. Kampuh setiap +-1 m per
    dinding dan di setiap sudut; ikatan di kampuh dalam dinding (tidak dekat sudut)."""
    seams, ties = list(ring.s_corner), []
    pid = np.zeros(ring.N, int)
    base = 0
    for i, (a, b, L, t, n) in enumerate(ring.W):
        npn = max(1, int(round(L / PANEL)))
        s0 = ring.s_of(i, 0.0)
        for k in range(1, npn):
            seams.append(s0 + k * L / npn); ties.append(s0 + k * L / npn)
        m = ring.wall == i
        pid[m] = base + np.minimum((ring.x[m] / (L / npn)).astype(int), npn - 1)
        base += npn
    pid[ring.wall < 0] = -1
    seams = np.array(seams); ties = np.array(ties)
    dseam = np.min(ring.cdist(ring.s[:, None], seams[None, :]), axis=1)
    dtie = np.min(ring.cdist(ring.s[:, None], ties[None, :]), axis=1)
    return pid, dseam, dtie, seams, ties


def seam_breaks(ring_tmp=None):
    r = ring_tmp or Ring(gk.plan('quraisy'), 1.0)
    out = {0: [], 1: [], 2: [], 3: []}
    for i, (a, b, L, t, n) in enumerate(r.W):
        npn = max(1, int(round(L / PANEL)))
        for k in range(1, npn):
            x = k * L / npn
            out[i] += [x - 0.022, x, x + 0.022]
    return out


# ---------------------------------------------------------------- kain bergaris

class Stripe:
    """Bentuk kain bergaris: jarak keluar e(s, z) dari muka dinding, tinggi kelim, dan kisi."""

    def __init__(self):
        P = gk.plan('quraisy')
        self.hl = holes()
        r0 = Ring(P, 1.0)
        br = {i: hole_breaks(self.hl, r0)[i] + seam_breaks(r0)[i] for i in range(4)}
        self.ring = Ring(P, 0.05, br)
        self.pid, self.dseam, self.dtie, self.seams, self.ties = _panels(self.ring)
        rng = np.random.default_rng(630)
        npid = self.pid.max() + 2
        self.ph1 = rng.uniform(0, 2 * np.pi, npid)[self.pid]
        self.ph2 = rng.uniform(0, 2 * np.pi, npid)[self.pid]
        self.prand = rng.uniform(0, 1, npid)[self.pid]
        self.lam = rng.uniform(0.85, 1.15, npid)[self.pid]
        s = self.ring.s
        self.w_seam = 1 - 0.55 * np.exp(-(self.dseam / 0.15) ** 2)       # kampuh sedikit lebih kaku (tanpa jalur rata yang mencolok)
        dc = np.min(self.ring.cdist(s[:, None], self.ring.s_corner[None, :]), axis=1)
        self.w_corner = 0.2 + 0.8 * ss(0.05, 0.5, dc)
        self.tie = np.exp(-(self.dtie / 0.22) ** 2)
        # jarak bertanda ke ikatan terdekat (untuk lipatan kipas dari titik ikatan)
        Pr = self.ring.P
        dd = (s[:, None] - self.ties[None, :] + Pr / 2) % Pr - Pr / 2
        self.stie = dd[np.arange(len(s)), np.argmin(np.abs(dd), axis=1)]
        self.z_hem = Z_HEM0 - 0.03 * self.tie + 0.015 * (1 - self.tie)
        # baris (z nominal): rapat di kaki untuk kelim dan kerut
        zb = list(np.arange(Z_HEM0, 1.2, 0.05)) + list(np.arange(1.2, Z_TOP, 0.1)) + [Z_TOP]
        forced = sorted({h['z'][0] for h in self.hl} | {h['z'][1] for h in self.hl if h['z'][1] < Z_TOP})
        zb = [z for z in zb if all(abs(z - f) > 0.03 for f in forced)] + forced
        self.zn = np.array(sorted(set(round(z, 5) for z in zb)))

    def zreal(self, zn):
        """Tinggi nyata: di bawah 0,9 m baris mengikuti kelim yang bergelombang (turun di ikatan)."""
        zn = np.asarray(zn)[..., None] if np.ndim(zn) else zn
        k = np.clip((0.9 - zn) / (0.9 - Z_HEM0), 0, 1)
        return zn + (self.z_hem - Z_HEM0) * k

    def hole_dist(self, s, z):
        """Jarak (m) ke lubang terdekat dalam bidang (s, z); 0 di dalam."""
        out = np.full(np.broadcast(s, z).shape, 9.0)
        for h in self.hl:
            ds_ = np.maximum(0, np.maximum(h['s'][0] - s, s - h['s'][1]))
            dz_ = np.maximum(0, np.maximum(h['z'][0] - z, z - h['z'][1]))
            out = np.minimum(out, np.hypot(ds_, dz_))
        return out

    def e(self, z):
        """Jarak keluar (R, N) untuk baris z nominal (R,)."""
        z = np.asarray(z)[:, None]; s = self.ring.s[None, :]
        t = np.clip((Z_TOP - z) / (Z_TOP - Z_HEM0), 0, 1)
        A = 0.005 + 0.020 * ss(0, 0.6, t) + 0.010 * ss(0.7, 1.0, t)
        phi = 1.3 * np.sin(0.45 * z + self.prand * 6.28) + 0.6 * np.sin(1.1 * z + 2 * self.prand)
        am = 0.55 + 0.45 * np.sin(2 * np.pi * s / 3.1 + self.ph2)          # bagian lebih rata / lebih berlipat
        f = am * (0.55 * np.sin(2 * np.pi * s / (0.95 * self.lam) + self.ph1 + phi) +
                  0.45 * np.sin(2 * np.pi * s / (0.34 * self.lam) + self.ph2 - 0.7 * phi))
        w_open = ss(0.0, 0.35, self.hole_dist(s, z))
        fold = A * self.w_seam * self.w_corner * w_open * (1 + f)
        # lipatan tarik: punggung lipatan menyebar ke atas dari setiap titik ikatan (kipas, +-60 derajat, s/d 1,2 m)
        dx = self.stie[None, :]; dy = np.maximum(z - (Z_HEM0 - 0.04), 0.02)
        rr = np.hypot(dx, dy); th = np.arctan2(dx, dy)
        fan = (0.017 * ss(0.04, 0.22, rr) * ss(1.25, 0.35, rr) * ss(1.1, 0.3, np.abs(th)) * self.w_corner * w_open *
               (0.5 + 0.5 * np.cos(13.0 * th + 0.9 * self.prand)))
        swag = 0.012 * (0.5 - 0.5 * np.cos(2 * np.pi * s / 0.5)) * ss(0.35, 0.0, Z_TOP - z)
        flare = 0.12 * ss(0.95, 0.30, z) ** 1.6 * (0.65 + 0.35 * self.tie)
        bunch = 0.011 * ss(0.9, 0.35, z) * (1 + np.sin(2 * np.pi * s / 0.23 + 3 * self.prand * 6.28 + 2 * z)) * (1 - self.tie) * self.w_corner
        crease = 0.004 * np.exp(-(self.dseam / 0.03) ** 2) * (1 - 0.5 * t) * w_open
        return np.maximum(D0 + 0.015 * t + fold + fan + swag + flare + bunch - crease, 0.014)

    def envelope(self):
        """Selubung terluar per baris: (z nominal, e maks) untuk kain putih dan proksi tabrakan."""
        e = self.e(self.zn)
        return self.zn, e.max(axis=1)

    def build(self, coll):
        r = self.ring; N = r.N; zn = self.zn; R = len(zn)
        E = self.e(zn)                                         # (R, N)
        Z = np.broadcast_to(self.zreal(zn), (R, N))
        XY = r.pos(E)                                          # (R, N, 2)
        # baris kelim terlipat ke dalam di bawah baris terbawah
        hem_xy = r.pos(E[0] - 0.02); hem_z = Z[0] - 0.006
        hem = np.concatenate([hem_xy, hem_z[:, None]], 1)[None]
        V = np.concatenate([hem, np.concatenate([XY, Z[..., None]], 2)], 0)         # (R+1, N, 3)
        RR = R + 1
        # muka quad; buang yang pusatnya di dalam lubang
        rows = np.arange(RR - 1)[:, None]; cols = np.arange(N)[None, :]
        i0 = rows * N + cols; i1 = rows * N + (cols + 1) % N; i2 = (rows + 1) * N + (cols + 1) % N; i3 = (rows + 1) * N + cols
        sc = (r.s + np.where(np.arange(N) == N - 1, r.P, np.roll(r.s, -1))) / 2
        zc = (np.concatenate([[Z_HEM0 - 0.01], zn])[:-1] + np.concatenate([[Z_HEM0 - 0.01], zn])[1:]) / 2
        inside = self.hole_dist(sc[None, :], zc[:, None]) <= 0.0
        keep = ~inside
        F = np.stack([i0, i3, i2, i1], -1)[keep]               # urutan: normal keluar
        # UV per sudut muka (U kolom terakhir membungkus ke 1)
        cf = np.stack([cols + 0 * rows, cols + 0 * rows, (cols + 1) + 0 * rows, (cols + 1) + 0 * rows], -1)[keep]
        rf = np.stack([rows + 0 * cols, rows + 1 + 0 * cols, rows + 1 + 0 * cols, rows + 0 * cols], -1)[keep]
        s_ext = np.concatenate([r.s, [r.P]])
        U = s_ext[cf]
        Zm = np.concatenate([hem_z[None], Z], 0)
        zm_loop = Zm[rf, cf % N]
        me = _mesh('kiswah_bergaris', V.reshape(-1, 3), F)
        _uv(me, 'UVMap', U, zm_loop - Z_HEM0)                    # meter (konvensi detail/materials.py)
        me.materials.append(M('kiswah_stripe'))
        ob = bpy.data.objects.new('kiswah_bergaris', me); coll.objects.link(ob)
        self.breeze(ob, np.concatenate([hem_z[None], Z], 0).ravel(), coll)
        sol = ob.modifiers.new('tebal', 'SOLIDIFY'); sol.thickness = 0.005; sol.offset = -1.0; sol.use_even_offset = False
        return ob

    def breeze(self, ob, zv, coll):
        """Angin halus: Displace ke luar saja (0-1,2 cm) dengan tekstur awan yang bergeser pelan, hanya di bagian bawah
        (bobot 0 di atas 2,6 m -> 1 di kelim, lebih kecil di ikatan). Tetap di dalam celah kain putih (>= 3 cm)."""
        N = self.ring.N
        w = ss(2.6, 0.5, zv) * np.tile(1 - 0.6 * self.tie, len(zv) // N)
        vg = ob.vertex_groups.new(name='angin')
        for val in np.unique(np.round(w, 2)):
            if val > 0:
                vg.add([int(i) for i in np.where(np.round(w, 2) == val)[0]], float(val), 'REPLACE')
        tx = bpy.data.textures.new('kiswah_angin', 'CLOUDS'); tx.noise_scale = 1.4; tx.noise_depth = 1
        emp = bpy.data.objects.new('kiswah_angin', None); coll.objects.link(emp)
        emp.hide_render = True; emp.hide_viewport = True
        for t, x in ((0.0, 0.0), (T_STRIPE_OUT, 5.5)):      # +-0,6 m/dtk menyusuri dinding, sedikit naik
            emp.location = (x, 0.45 * x, 0.08 * x); emp.keyframe_insert('location', frame=era.frame(t))
        ad = emp.animation_data
        for fc in era._fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
        md = ob.modifiers.new('angin', 'DISPLACE'); md.texture = tx; md.texture_coords = 'OBJECT'
        md.texture_coords_object = emp; md.vertex_group = 'angin'; md.strength = 0.012; md.mid_level = 0.0
        md.direction = 'NORMAL'

    def tie_points(self):
        """Ikatan: (titik kelim xyz, alas pasak xy, normal keluar) di setiap kampuh dalam dinding."""
        r = self.ring; out = []
        for st in self.ties:
            j = int(np.argmin(r.cdist(r.s, st)))
            if r.wall[j] < 0:
                continue
            zh = float(self.z_hem[j])
            e = float(self.e(np.array([Z_HEM0]))[0, j])
            n = r.Nn[j]; b = r.B[j]
            out.append(((b[0] + n[0] * (e + 0.004), b[1] + n[1] * (e + 0.004), zh + 0.012),
                        (b[0] + n[0] * 0.52, b[1] + n[1] * 0.52), (float(n[0]), float(n[1]))))
        return out


def _mesh(name, V, F):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', np.ascontiguousarray(V, np.float32).ravel())
    nl = F.shape[1]
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', np.ascontiguousarray(F, np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, nl, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    me.validate(clean_customdata=False)
    return me


def _uv(me, name, U, V):
    uv = me.uv_layers.new(name=name)
    uv.data.foreach_set('uv', np.stack([U, V], -1).astype(np.float32).ravel())


def _has_final(name):
    import lib.mats
    if lib.mats.MODE != 'final':
        return False
    try:
        from detail.materials import F
        return F(name) is not None
    except ImportError:
        return False


def rope_material():
    m = bpy.data.materials.get('kiswah_tali')
    if m:
        return m
    m = bpy.data.materials.new('kiswah_tali'); m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (0.26, 0.19, 0.11, 1); b.inputs['Roughness'].default_value = 0.92
    m.diffuse_color = (0.26, 0.19, 0.11, 1)
    return m


def build_ties(stripe, coll):
    """Tali dari kelim ke pasak kayu. Tali (berbeda tiap ikatan) satu mesh; pasak = instance GN dari satu contoh."""
    tp = stripe.tie_points()
    b = dk.Buf()
    for hem, peg, n in tp:
        top = (peg[0] - n[0] * 0.03, peg[1] - n[1] * 0.03, 0.115)
        pts = []
        for k in range(7):
            u = k / 6
            p = [hem[j] + (top[j] - hem[j]) * u for j in range(3)]
            p[2] -= 0.02 * math.sin(math.pi * u)                  # tali sedikit melendut
            pts.append(p)
        _tube(b, pts, 0.008, 6)
        _blob(b, hem, 0.02)                                       # simpul di kelim
        _ring(b, top, 0.03, 0.009)                                # lilitan di kepala pasak
    rope = dk.X('rope', 'wood') if _has_final('rope') else rope_material()
    tali = b.obj('kiswah_tali', [rope], coll, smooth=True)
    # contoh pasak: tirus, condong 12 derajat ke arah dinding (-y lokal)
    pb = dk.Buf(); seg = 8; h, sink = 0.20, 0.06
    vs = []
    tilt = math.radians(12)
    for zz, rr in ((-sink, 0.012), (h - sink, 0.026)):
        for k in range(seg):
            a = 2 * math.pi * k / seg
            x, y = rr * math.cos(a), rr * math.sin(a)
            vs.append((x, y * math.cos(tilt) - zz * math.sin(tilt), zz * math.cos(tilt) + y * math.sin(tilt)))
    f = [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)] + [tuple(seg + k for k in range(seg))]
    pb.add(vs, f, 0)
    peg_ob = pb.obj('kiswah_pasak_contoh', [M('wood')], coll, smooth=True)
    peg_ob.hide_render = True; peg_ob.hide_viewport = True
    # titik pasak + rotasi (yaw supaya +y lokal = normal keluar)
    me = bpy.data.meshes.new('kiswah_pasak')
    co = [(p[0], p[1], 0.0) for _, p, _ in tp]
    me.from_pydata(co, [], [])
    rot = me.attributes.new('rot', 'FLOAT_VECTOR', 'POINT')
    rot.data.foreach_set('vector', [v for _, _, n in tp for v in (0.0, 0.0, math.atan2(-n[0], n[1]))])
    ob = bpy.data.objects.new('kiswah_pasak', me); coll.objects.link(ob)
    ng = bpy.data.node_groups.new('kiswah_pasak', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = ng.nodes.new('NodeGroupInput'); go = ng.nodes.new('NodeGroupOutput')
    oi = ng.nodes.new('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = peg_ob
    ip = ng.nodes.new('GeometryNodeInstanceOnPoints')
    na = ng.nodes.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT_VECTOR'; na.inputs['Name'].default_value = 'rot'
    try:
        er = ng.nodes.new('FunctionNodeEulerToRotation'); ng.links.new(na.outputs['Attribute'], er.inputs[0]); rsock = er.outputs[0]
    except RuntimeError:
        rsock = na.outputs['Attribute']
    ng.links.new(gi.outputs[0], ip.inputs['Points']); ng.links.new(oi.outputs['Geometry'], ip.inputs['Instance'])
    ng.links.new(rsock, ip.inputs['Rotation']); ng.links.new(ip.outputs['Instances'], go.inputs[0])
    md = ob.modifiers.new('pasak', 'NODES'); md.node_group = ng
    return [tali, ob]


def _tube(buf, pts, r, seg):
    vs, f = [], []
    for k, p in enumerate(pts):
        q = pts[min(k + 1, len(pts) - 1)]; o = pts[max(k - 1, 0)]
        d = np.array(q) - np.array(o); d /= np.linalg.norm(d)
        a = np.cross(d, (0, 0, 1)); a = a / (np.linalg.norm(a) + 1e-9) if np.linalg.norm(a) > 1e-6 else np.array((1.0, 0, 0))
        c = np.cross(d, a)
        for j in range(seg):
            th = 2 * math.pi * j / seg
            vs.append(tuple(np.array(p) + r * (math.cos(th) * a + math.sin(th) * c)))
    for k in range(len(pts) - 1):
        for j in range(seg):
            f.append((k * seg + j, k * seg + (j + 1) % seg, (k + 1) * seg + (j + 1) % seg, (k + 1) * seg + j))
    buf.add(vs, f, 0)


def _blob(buf, c, r):
    vs = [(c[0] + r * x, c[1] + r * y, c[2] + r * z) for x, y, z in
          ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    f = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    buf.add(vs, f, 0)


def _ring(buf, c, R, r, seg=10, sides=5):
    vs, f = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(sides):
            b = 2 * math.pi * j / sides
            rr = R + r * math.cos(b)
            vs.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), c[2] + r * math.sin(b)))
    for i in range(seg):
        for j in range(sides):
            f.append((i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % seg) * sides + (j + 1) % sides, ((i + 1) % seg) * sides + j))
    buf.add(vs, f, 0)


# ---------------------------------------------------------------- kain putih (simulasi)

class White:
    """Kisi kain putih: bentuk diam (lurus, sedikit mengembang di kaki mengikuti selubung) dan bentuk awal terlipat."""

    def __init__(self, stripe):
        P = gk.plan('quraisy')
        self.hl = holes(pad=0.05)
        r0 = Ring(P, 1.0)
        self.ring = Ring(P, W_DS, hole_breaks(self.hl, r0))
        zs, emax = stripe.envelope()
        # selubung dihaluskan (tak ada lekukan untuk tersangkut)
        self.env_z, self.env_e = zs, _smooth_env(zs, emax)
        n_rows = int(round((W_TOP - W_BOT) / W_DZ))
        self.z = np.linspace(W_TOP, W_BOT, n_rows + 1)       # baris 0 = atas (dipin)
        self.d_rest = self.env(self.z) + W_GAP

    def env(self, z):
        return np.interp(z, self.env_z, self.env_e)

    def arrays(self):
        r = self.ring; N = r.N; R = len(self.z)
        rest = np.concatenate([r.pos(self.d_rest[:, None] * np.ones((1, N))), np.broadcast_to(self.z[:, None, None], (R, N, 1))], 2)
        init = rest.copy()
        kf = SIM['flat_rows']; dzf = SIM['fold_dz']
        for j in range(kf + 1, R):
            k = j - kf
            dz_rest = float(np.linalg.norm(rest[j, 0] - rest[j - 1, 0]))
            dr = math.sqrt(max(dz_rest ** 2 - dzf ** 2, 1e-6))
            d = self.d_rest[kf] + (dr if k % 2 else 0.0) + 0.002 * k      # akordeon, sedikit melebar ke bawah
            init[j, :, :2] = r.pos(np.full(N, d))
            init[j, :, 2] = self.z[kf] - k * dzf
        # muka (buang lubang), urutan normal keluar
        sc = (r.s + np.where(np.arange(N) == N - 1, r.P, np.roll(r.s, -1))) / 2
        zc = (self.z[:-1] + self.z[1:]) / 2
        inside = np.zeros((R - 1, N), bool)
        for h in self.hl:
            inside |= ((sc[None, :] > h['s'][0]) & (sc[None, :] < h['s'][1]) & (zc[:, None] > h['z'][0]) & (zc[:, None] < h['z'][1]))
        rows = np.arange(R - 1)[:, None]; cols = np.arange(N)[None, :]
        i0 = rows * N + cols; i1 = rows * N + (cols + 1) % N; i2 = (rows + 1) * N + (cols + 1) % N; i3 = (rows + 1) * N + cols
        keep = ~inside
        F = np.stack([i0, i1, i2, i3], -1)[keep]               # baris turun ke bawah -> urutan ini normal keluar
        cf = np.stack([cols + 0 * rows, cols + 1 + 0 * rows, cols + 1 + 0 * rows, cols + 0 * rows], -1)[keep]
        rf = np.stack([rows + 0 * cols, rows + 0 * cols, rows + 1 + 0 * cols, rows + 1 + 0 * cols], -1)[keep]
        # verteks yang tidak dipakai muka mana pun (di dalam lubang) dibuang
        used = np.zeros(R * N, bool); used[F.ravel()] = True
        remap = -np.ones(R * N, int); remap[used] = np.arange(used.sum())
        pin = np.zeros(R * N, bool); pin[:N] = True
        return dict(rest=rest.reshape(-1, 3)[used], init=init.reshape(-1, 3)[used], F=remap[F], pin=np.where(pin[used])[0],
                    Um=np.concatenate([r.s, [r.P]])[cf], Vm=self.z[rf] - W_BOT)

    def params(self, A):
        """Semua masukan simulasi untuk hash."""
        h = hashlib.sha1()
        for k in ('rest', 'init', 'F', 'pin'):
            h.update(np.ascontiguousarray(A[k]).tobytes())
        h.update(np.ascontiguousarray(self.env_e, np.float64).round(5).tobytes())
        meta = dict(versi=VERSI, sim=SIM, t=(T_W_IN, T_W_SETTLE), fps=era.FPS, blender=bpy.app.version[:2],
                    plan=gk.plan('quraisy'), ds=W_DS, dz=W_DZ, gap=W_GAP, geom=h.hexdigest())
        return meta, hashlib.sha1(json.dumps(meta, sort_keys=True).encode()).hexdigest()[:12]


def _smooth_env(z, e, win=0.6):
    """Selubung kain bergaris dilebarkan: maksimum dalam jendela +-0,6 m (lereng kembang kaki lebih landai, kain putih
    tidak tersangkut) dan tak pernah lebih kecil dari aslinya."""
    out = e.copy()
    for i in range(len(z)):
        out[i] = e[np.abs(z - z[i]) <= win].max()
    return out


def _proxy(white, sc):
    """Proksi tabrakan: tabung halus di selubung kain bergaris (tanpa lubang), plus tanah."""
    P = gk.plan('quraisy'); r = Ring(P, 0.15)
    zs = np.concatenate([[0.0], np.arange(0.2, W_TOP + 0.2, 0.2)])
    d = white.env(np.maximum(zs, Z_HEM0)) + 0.004
    R, N = len(zs), r.N
    V = np.concatenate([r.pos(d[:, None] * np.ones((1, N))), np.broadcast_to(zs[:, None, None], (R, N, 1))], 2).reshape(-1, 3)
    rows = np.arange(R - 1)[:, None]; cols = np.arange(N)[None, :]
    F = np.stack([rows * N + cols, (rows + 1) * N + cols, (rows + 1) * N + (cols + 1) % N, rows * N + (cols + 1) % N], -1).reshape(-1, 4)
    me = _mesh('kiswah_proksi', V, F)
    ob = bpy.data.objects.new('kiswah_proksi', me); sc.collection.objects.link(ob)
    ob.modifiers.new('tabrak', 'COLLISION')
    ob.collision.thickness_outer = SIM['thick']; ob.collision.cloth_friction = SIM['friction']; ob.collision.damping = 0.4
    gm = _mesh('kiswah_tanah', np.array([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], float), np.array([[0, 1, 2, 3]]))
    g = bpy.data.objects.new('kiswah_tanah', gm); sc.collection.objects.link(g)
    g.modifiers.new('tabrak', 'COLLISION'); g.collision.thickness_outer = 0.01; g.collision.cloth_friction = 5.0
    return [ob, g]


def bake_white(white, A):
    """Simulasi kain putih di adegan sementara; mengembalikan (F, V, 3) posisi dunia per frame."""
    f0, f1 = era.frame(T_W_IN), era.frame(T_W_SETTLE)
    sc = bpy.data.scenes.new('kiswah_bake')
    sc.render.fps = era.FPS; sc.frame_start = f0; sc.frame_end = f1
    me = _mesh('kiswah_putih_sim', A['init'], A['F'])
    ob = bpy.data.objects.new('kiswah_putih_sim', me); sc.collection.objects.link(ob)
    ob.shape_key_add(name='Basis')
    kr = ob.shape_key_add(name='lurus', from_mix=False)
    kr.data.foreach_set('co', np.ascontiguousarray(A['rest'], np.float32).ravel())
    kr.value = 0.0                                    # Blender 5: kunci baru bernilai 1; bentuk awal = Basis (terlipat)
    vg = ob.vertex_groups.new(name='pin'); vg.add([int(i) for i in A['pin']], 1.0, 'REPLACE')
    cols = _proxy(white, sc)
    md = ob.modifiers.new('kain', 'CLOTH'); s = md.settings; c = md.collision_settings
    s.quality = SIM['quality']; s.mass = SIM['mass']; s.air_damping = SIM['air']
    s.tension_stiffness = SIM['tension']; s.compression_stiffness = SIM['compression']
    s.shear_stiffness = SIM['shear']; s.bending_stiffness = SIM['bending']
    s.bending_model = SIM['bmodel']
    s.tension_damping = SIM['tdamp']; s.compression_damping = SIM['tdamp']; s.shear_damping = SIM['sdamp']; s.bending_damping = SIM['bdamp']
    s.vertex_group_mass = 'pin'; s.pin_stiffness = SIM['pin']; s.rest_shape_key = kr
    c.use_collision = True; c.distance_min = SIM['dist']; c.collision_quality = SIM['cq']; c.use_self_collision = False
    md.point_cache.frame_start = f0; md.point_cache.frame_end = f1
    out = np.zeros((f1 - f0 + 1, len(A['init']), 3), np.float32)
    t0 = time.time()
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        ev = ob.evaluated_get(sc.view_layers[0].depsgraph)
        co = np.empty(len(ev.data.vertices) * 3, np.float32); ev.data.vertices.foreach_get('co', co)
        out[f - f0] = co.reshape(-1, 3)
        if (f - f0) % 12 == 0:
            print(f'[kiswah] bake frame {f} ({time.time() - t0:.0f} dtk)', flush=True)
    for o in [ob] + cols:
        d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    bpy.data.scenes.remove(sc)
    return out, time.time() - t0


def white_frames(white, A):
    """Ambil hasil bake dari cache bila hash cocok, selain itu bake dan simpan."""
    meta, hsh = white.params(A)
    os.makedirs(BAKE_DIR, exist_ok=True)
    fn = os.path.join(BAKE_DIR, f'putih_{hsh}.npz')
    if os.path.exists(fn):
        co = np.load(fn)['co']
        if co.shape[1] == len(A['init']):
            print(f'[kiswah] bake kain putih dari cache {os.path.relpath(fn, ROOT)}', flush=True)
            return co, hsh, None
    co, dt = bake_white(white, A)
    np.savez_compressed(fn, co=co)
    meta.update(detik_bake=round(dt, 1), frame=[era.frame(T_W_IN), era.frame(T_W_SETTLE)], verteks=len(A['init']))
    with open(fn[:-4] + '.json', 'w') as fh:
        json.dump(meta, fh, indent=1, sort_keys=True)
    print(f'[kiswah] bake kain putih {dt:.0f} dtk -> {os.path.relpath(fn, ROOT)}', flush=True)
    return co, hsh, dt


def build_white(stripe, coll):
    white = White(stripe); A = white.arrays()
    co, hsh, dt = white_frames(white, A)
    poly = gk.plan('quraisy'); cx = sum(p[0] for p in poly) / 4; cy = sum(p[1] for p in poly) / 4
    org = np.array([cx, cy, W_TOP], np.float32)
    me = _mesh('kiswah_putih', co[0] - org, A['F'])
    _uv(me, 'UVMap', A['Um'], A['Vm'])                         # meter, dari bentuk diam
    me.materials.append(M('kiswah_white'))
    ob = bpy.data.objects.new('kiswah_putih', me); ob.location = tuple(org); coll.objects.link(ob)
    ob['bake_hash'] = hsh
    # shape key per frame; nilai 0-1-0 linear antar frame bertetangga, kunci terakhir ditahan
    ob.shape_key_add(name='Basis')
    f0 = era.frame(T_W_IN); keys = []
    for k in range(1, len(co)):
        kb = ob.shape_key_add(name=f'f{f0 + k:04d}', from_mix=False)
        kb.data.foreach_set('co', np.ascontiguousarray(co[k] - org).ravel())
        kb.value = 0.0
        keys.append(kb)
    for k, kb in enumerate(keys, start=1):
        f = f0 + k
        for ff, val in ((f - 1, 0.0), (f, 1.0)) + (((f + 1, 0.0),) if k < len(keys) else ()):
            kb.value = val; kb.keyframe_insert('value', frame=ff)
    ad = me.shape_keys.animation_data
    if ad and ad.action:
        for fc in era._fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    # angkat 12,6-13,4: skala Z dari tepi atas, tepi atas ikut naik bersama bangunan Ibnu Zubair (12,6-13,6)
    for t, sz in ((T_LIFT[0], 1.0), (T_LIFT[1], 0.001)):
        ob.scale.z = sz; ob.keyframe_insert('scale', index=2, frame=era.frame(t))
    for t, z in ((T_LIFT[0], W_TOP), (gk.T_ZUBAIR + 1.6, W_TOP + gk.H_NOW - gk.H_QURAISY)):
        ob.location.z = z; ob.keyframe_insert('location', index=2, frame=era.frame(t))
    ob.scale.z = 1.0; ob.location.z = W_TOP
    return ob, len(keys), dt


# ---------------------------------------------------------------- build

def build(scene):
    coll = geo.coll(NAME)
    t0 = time.time()
    st = Stripe()
    s = st.build(coll); gkw._vis(s, None, T_STRIPE_OUT)
    for o in build_ties(st, coll):
        gkw._vis(o, None, dk.TQ)          # tali tetap sampai bangunan Quraisy diganti: tampak mengikat kain putih
    print(f'[kiswah] kain bergaris {len(s.data.vertices)} verteks ({time.time() - t0:.0f} dtk)', flush=True)
    w, nk, dt = build_white(st, coll)
    gkw._vis(w, T_W_IN, T_W_OUT)
    print(f'[kiswah] kain putih {len(w.data.vertices)} verteks, {nk} shape key', flush=True)
    # keadaan sesudah babak 1: kotak abu-abu, waktu sama
    th = gk.T_HAJJAJ + 0.8
    r1 = gkw._shell('kiswah_merah_zubair', 'zubair', M('kiswah_red'), coll); gkw._vis(r1, 14.7, th); gkw._drop(r1, 14.7, 16.5)
    r2 = gkw._shell('kiswah_merah', 'now', M('kiswah_red'), coll); gkw._vis(r2, th, 29.8)
    b = gkw._shell('kiswah_hitam', 'now', M('kiswah_black'), coll, z_lo=gkw.BOTTOM - 0.02, gap=0.09)
    gkw._vis(b, 27.3, None); gkw._drop(b, 27.3, 29.2)
    belt = gkw._shell('sabuk_emas', 'now', M('gold'), coll, z_lo=8.95, z_hi=9.9, gap=0.13); gkw._vis(belt, 29.6, None)
    sh, iq, aw, ym = gk.plan('now')
    c = (iq[0] + (aw[0] - iq[0]) * 0.82, iq[1] + (aw[1] - iq[1]) * 0.82)
    ang = math.degrees(math.atan2(aw[1] - iq[1], aw[0] - iq[0]))
    sit = geo.box('sitara', 2.6, 0.08, 4.4, (c[0] + 0.75 * 0.83, c[1] + 0.75 * 0.55, 1.6), ang, M('gold'), coll)
    gkw._vis(sit, 29.8, None)
