"""Pustaka figur jamaah detail (tahap 4): figur polos tanpa wajah dengan busana dipahat sebagai geometri.

Satu mesh per (LOD, varian, pose), dipakai bersama oleh semua instance (crowd.py memilihnya per titik per bingkai lewat
Geometry Nodes 'Pick Instance'). Urutan anak koleksi = urutan nama = indeks:
    indeks = (lod * NV + varian) * NP + pose,   pose 0..NW-1 jalan langkah panjang, NW..2NW-1 langkah pendek,
                                                2NW..2NW+NI-1 diam (berdiri, tangan bersedekap, berdoa).

Rangka: panggul, tungkai (paha 0,42 m, betis 0,41 m), lengan, badan elips bertingkat, kepala. Siklus jalan kinematik
(fase u, kaki kanan menapak di u = 0): kaki tumpu diam terhadap tanah (mundur Lc = 2 x langkah per siklus terhadap
badan, tumit menapak -> telapak rata -> tumit naik berputar di pangkal jari), kaki ayun melengkung ke depan, tinggi
panggul dari kaki tumpu (naik-turun alami +-4 cm), IK dua ruas untuk lutut, lengan berayun berlawanan dengan kaki.

Busana = selubung: pada tiap ketinggian dihitung selubung cembung irisan primitif tubuh yang ditutup kain (lewat fungsi
tumpu h(theta) = maks c.u + jari-jari elips, lalu jari-jari kutub rho(phi) = min h / cos), ditambah kelonggaran,
'jatuh kain' (kain hanya boleh menyempit pelan ke bawah, jadi menggantung dari bahu/pinggang/kepala), dihaluskan,
diberi lipatan vertikal (hanya ke luar, jadi tidak menembus badan), kelim bergelombang dan bibir kelim tebal. Kain
luar yang menggantung (khimar, jilbab, jubah, burd, rida') dicampur dengan selubung cembung 3D (spec 'hull3': kain
tegang lurus dari kepala ke bahu dan dari bahu ke kelim; untuk kerudung hanya di bawah garis telinga sehingga bulatan
kepala tetap terbaca, ubun-ubun ditutup kubah). Bukaan depan jubah berbentuk V halus (tepi kain tepat di +-a(z)).
Kain berlapis selalu >= 1,6 cm di luar kain di bawahnya. Karena selubung dihitung per pose, kelim dan kain bergeser
mengikuti kaki dan lengan di dalamnya.

Aturan BRIEF 13: kepala hanya dibuat oleh kepala_polos(): elips halus (dagu sedikit menyempit), tanpa mata, hidung,
mulut, atau telinga. Sorban, khimar, dan jilbab adalah kain di sekeliling kepala itu, bukan kepala.

Sumbu lokal figur: +X arah hadap, +Y kiri, +Z atas, asal di tanah di bawah panggul. Tinggi model H_MODEL = 1,70 m,
diskalakan per titik. UV dalam meter (U = keliling kain, V = tinggi), sesuai konvensi detail/materials.py.
"""
import hashlib, json, math, os
import numpy as np
import bpy

H_MODEL = 1.70
NW, NI = 12, 3                  # pose per siklus jalan (per jenis langkah), pose diam
NP = 2 * NW + NI
GAITS = ('panjang', 'pendek')
LIB_NAME = 'crowd_figur_lib'

# jenis langkah: panjang langkah (m), bagian tumpu dari siklus, angkat kaki ayun, ayun lengan, condong badan, puntir
GAIT = {
    'panjang': dict(step=0.62, beta=0.62, clear=0.060, arm=math.radians(16), elbow=math.radians(16),
                    lean=math.radians(4.0), twist=math.radians(4.0), sway=0.014),
    'pendek':  dict(step=0.38, beta=0.66, clear=0.040, arm=math.radians(8), elbow=math.radians(13),
                    lean=math.radians(2.5), twist=math.radians(2.5), sway=0.010),
}
L1, L2 = 0.42, 0.41             # paha, betis
HEEL_ANK = (0.055, 0.075)       # pergelangan kaki relatif tumit (maju, naik)
BALL, TOE = 0.17, 0.245         # pangkal jari / ujung jari dari tumit
HIP_STAND = 0.895

# badan berdiri (z mutlak saat panggul 0,90): (z, setengah tebal X, setengah lebar Y)
TORSO_M = [(0.80, 0.100, 0.150), (0.92, 0.112, 0.172), (1.04, 0.104, 0.148), (1.16, 0.112, 0.158),
           (1.27, 0.118, 0.168), (1.36, 0.112, 0.168), (1.42, 0.088, 0.148), (1.465, 0.060, 0.072), (1.53, 0.052, 0.054)]
TORSO_W = [(0.80, 0.105, 0.160), (0.92, 0.118, 0.184), (1.04, 0.100, 0.136), (1.16, 0.114, 0.146),
           (1.26, 0.122, 0.150), (1.35, 0.108, 0.152), (1.41, 0.085, 0.138), (1.455, 0.058, 0.068), (1.52, 0.048, 0.050)]
BODY = {False: dict(torso=TORSO_M, sh=(0.185, 1.415), hip_y=0.088, ua=0.30, fa=0.26, hand=0.10,
                    r_ua=(0.052, 0.042), r_fa=(0.040, 0.028), r_th=(0.085, 0.058), r_sh=(0.055, 0.038),
                    head=(1.593, (0.098, 0.079, 0.113))),
        True:  dict(torso=TORSO_W, sh=(0.168, 1.400), hip_y=0.094, ua=0.28, fa=0.24, hand=0.09,
                    r_ua=(0.046, 0.037), r_fa=(0.036, 0.026), r_th=(0.090, 0.058), r_sh=(0.052, 0.036),
                    head=(1.585, (0.093, 0.075, 0.108)))}

# resolusi per LOD: segmen keliling selubung, jarak cincin, kisi z, segmen tabung, kepala (lintang, bujur)
RES = {0: dict(M=36, ring=0.05, dz=0.02, mt=10, head=(14, 26), lip=True, fold=1.0, turban=(28, 11)),
       1: dict(M=12, ring=0.20, dz=0.05, mt=4, head=(5, 8), lip=False, fold=0.0, turban=(10, 3))}

# ---------------------------------------------------------------- varian busana (BRIEF 8, abad ke-7)
# bahan: 'putih' crowd_white, 'campuran' crowd_mixed, 'gelap' crowd_dark, 'linen', 'wol' (wool), lokal: 'kulit',
# 'rambut', 'sandal', 'yaman' (kain bergaris Yaman), 'nila'
VARIAN = [
    dict(nama='ihram_rida', wanita=False, rambut=True, sandal=True,
         busana=[('izar', 'putih'), ('rida', 'putih')]),
    dict(nama='ihram_idtiba', wanita=False, rambut=True, sandal=False,
         busana=[('izar', 'putih'), ('rida_idtiba', 'putih')]),
    dict(nama='wanita_putih', wanita=True, rambut=False, sandal=True,
         busana=[('gaun', 'putih'), ('lengan', 'putih'), ('khimar', 'linen')]),
    dict(nama='qamis_sorban', wanita=False, rambut=False, sandal=True,
         busana=[('qamis', 'linen'), ('lengan', 'linen'), ('sorban', 'putih')]),
    dict(nama='jubah_wol', wanita=False, rambut=False, sandal=True,
         busana=[('qamis', 'linen'), ('lengan', 'linen'), ('jubah', 'wol'), ('sorban', 'campuran')]),
    dict(nama='burd_yaman', wanita=False, rambut=False, sandal=False,
         busana=[('qamis', 'campuran'), ('lengan', 'campuran'), ('burd', 'yaman'), ('sorban', 'nila')]),
    dict(nama='khimar_jilbab', wanita=True, rambut=False, sandal=True,
         busana=[('gaun', 'wol'), ('lengan', 'wol'), ('khimar', 'campuran')]),
    dict(nama='jilbab_gelap', wanita=True, rambut=False, sandal=False,
         busana=[('jilbab', 'gelap')]),
    dict(nama='jubah_gelap', wanita=False, rambut=False, sandal=True,
         busana=[('qamis', 'campuran'), ('lengan', 'campuran'), ('jubah', 'gelap'), ('sorban', 'linen', 'ekor')]),
]
NV = len(VARIAN)
WANITA = np.array([v['wanita'] for v in VARIAN])
IDTIBA, RIDA = 1, 0
# bobot varian per kelas kain greybox (0 ihram putih, 1 campuran, 2 gelap): (abad ke-7: tb < 27 dtk, sesudahnya)
P_VAR = {0: ({0: 0.48, 1: 0.44, 2: 0.08}, {0: 0.40, 1: 0.35, 2: 0.25}),
         1: ({3: 0.25, 4: 0.20, 5: 0.12, 6: 0.43}, {3: 0.30, 4: 0.15, 5: 0.10, 6: 0.45}),
         2: ({7: 0.65, 8: 0.35}, {7: 0.88, 8: 0.12})}
T_ERA = 27.0
HEIGHT = {False: (1.69, 0.075), True: (1.57, 0.070)}     # BRIEF 8: pria N(169; 7,5), wanita N(157; 7) cm


def pilih_varian(cloth, tb, mode, rng):
    """Varian per titik dari kelas kain greybox, waktu lahir, dan mode (idtiba' hanya saat tawaf, mode 0)."""
    n = len(cloth); v = np.zeros(n, int); u = rng.random(n)
    for c in (0, 1, 2):
        for era_i, sel in ((0, tb < T_ERA), (1, tb >= T_ERA)):
            m = (np.rint(cloth) == c) & sel
            if not m.any():
                continue
            ks = list(P_VAR[c][era_i].keys()); ps = np.cumsum(list(P_VAR[c][era_i].values())); ps /= ps[-1]
            v[m] = np.array(ks)[np.searchsorted(ps, u[m], side='right').clip(0, len(ks) - 1)]
    v[(v == IDTIBA) & (mode > 0.5)] = RIDA
    return v


def tinggi(v, rng):
    w = WANITA[v]
    h = np.where(w, rng.normal(*HEIGHT[True], len(v)), rng.normal(*HEIGHT[False], len(v)))
    return np.clip(h, np.where(w, 1.42, 1.52), np.where(w, 1.74, 1.90))


# ---------------------------------------------------------------- rangka dan pose

def _rot2(v, a):
    c, s = math.cos(a), math.sin(a)
    return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


def _ss(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _kaki(p, g):
    """Tumit (x, z), pergelangan (x, z), sudut telapak (+ = jari naik), tumpu? untuk fase kaki p (0 = tumit menapak).
    x relatif sendi panggul (badan bergerak maju Lc per siklus)."""
    Lc, be = 2 * g['step'], g['beta']
    x_hs = Lc * be / 2 - HEEL_ANK[0] - 0.05
    p1, p2 = 0.07, be - 0.22
    a_hs, a_to = math.radians(14), math.radians(-36)

    def stance(p):
        if p < p1:
            a = a_hs * (1 - p / p1) ** 2; heel = np.array([x_hs - Lc * p, 0.0])
        elif p < p2:
            a = 0.0; heel = np.array([x_hs - Lc * p, 0.0])
        else:
            s = (p - p2) / (be - p2); a = a_to * s ** 1.6
            ball = np.array([x_hs + BALL - Lc * p, 0.0])
            heel = ball - BALL * np.array([math.cos(a), math.sin(a)])
        return heel, heel + _rot2(HEEL_ANK, a), a
    if p < be:
        h, an, a = stance(p)
        return h, an, a, True
    s = (p - be) / (1 - be)
    _, A0, _ = stance(be)
    A1 = np.array([x_hs, 0.0]) + _rot2(HEEL_ANK, a_hs)
    sm = _ss(s)
    an = np.array([A0[0] + (A1[0] - A0[0]) * sm, A0[1] + (A1[1] - A0[1]) * s + g['clear'] * math.sin(math.pi * s) ** 1.2])
    a = a_to + (a_hs - a_to) * _ss(s * 1.5)
    return an - _rot2(HEEL_ANK, a), an, a, False


_HIPZ = {}


def _hip_curve(gname):
    """Tinggi panggul sepanjang siklus: dibatasi kaki tumpu (hampir lurus), dihaluskan."""
    if gname not in _HIPZ:
        g = GAIT[gname]; us = np.arange(120) / 120; z = np.zeros(120); Lk = 0.995 * (L1 + L2)
        for i, u in enumerate(us):
            zz = [HIP_STAND]
            for off in (0.0, 0.5):
                _, an, _, st = _kaki((u + off) % 1.0, g)
                if st:
                    zz.append(an[1] + math.sqrt(max(Lk * Lk - an[0] ** 2, 1e-6)))
            z[i] = min(zz)
        k = np.exp(-0.5 * (np.arange(-8, 9) / 3.0) ** 2); k /= k.sum()
        z = np.convolve(np.concatenate([z[-8:], z, z[:8]]), k, 'valid')
        _HIPZ[gname] = (us, z)
    return _HIPZ[gname]


def _ik(hip, ank, fwd=np.array([1.0, 0.0, 0.0])):
    """Lutut / siku dua ruas (L1, L2): bengkok ke arah fwd."""
    return _ik2(hip, ank, L1, L2, fwd)


def _ik2(a, b, la, lb, pole):
    d = b - a; D = float(np.linalg.norm(d))
    D = min(max(D, 1e-4), la + lb - 1e-4)
    e = d / max(np.linalg.norm(d), 1e-9)
    x = (la * la - lb * lb + D * D) / (2 * D); h = math.sqrt(max(la * la - x * x, 0.0))
    n = pole - e * float(pole @ e); n /= max(np.linalg.norm(n), 1e-9)
    return a + e * x + n * h, a + e * D


class Pose:
    """Rangka satu pose: badan (irisan elips), kepala, kapsul tungkai dan lengan, kaki."""

    def __init__(self, kind, u=0.0, wanita=False):
        B = BODY[wanita]; self.wanita = wanita; self.kind = kind; self.u = u
        walk = kind in GAIT
        if walk:
            g = GAIT[kind]; us, zc = _hip_curve(kind)
            hz = float(np.interp(u, us, zc, period=1.0))
            lean, twist = g['lean'], g['twist'] * math.cos(2 * math.pi * u)
            sway = -g['sway'] * math.sin(2 * math.pi * u)
        else:
            hz = HIP_STAND; lean = math.radians(1.0); twist = 0.0; sway = 0.012 * (1 if kind == 'diam0' else 0.4)
        self.dz = hz - 0.90
        self.lean = lean
        # badan: irisan (z, cx, cy, a, b, psi)
        T = []
        for z0, a, b in B['torso']:
            z = z0 + self.dz; f = (z0 - 0.90) / 0.53
            psi = twist * (1 - 1.7 * min(max(f, 0), 1))           # panggul memuntir, bahu berlawanan
            T.append((z, (z - hz) * math.tan(lean), sway * (1 - 0.6 * max(f, 0)), a, b, psi))
        self.torso = np.array(T)
        cx_at = lambda z: float(np.interp(z, self.torso[:, 0], self.torso[:, 1]))
        cy_at = lambda z: float(np.interp(z, self.torso[:, 0], self.torso[:, 2]))
        hz_head, hr = B['head']
        zc = hz_head + self.dz
        pitch = math.radians(-9) if kind in ('diam1', 'diam2') else math.radians(-5)
        self.head = (np.array([cx_at(zc - 0.06) + 0.022, cy_at(1.5), zc]), np.array(hr), pitch)
        self.caps = {}
        # tungkai
        self.feet = {}
        for side, sg, off in (('R', -1, 0.0), ('L', 1, 0.5)):
            hip = np.array([0.0, sg * B['hip_y'] + sway, hz])
            if walk:
                heel, an, a, _ = _kaki((u + off) % 1.0, GAIT[kind])
                fy = sg * 0.085
            else:
                st = {'R': (-0.04, -0.11), 'L': (-0.01, 0.105)}[side]
                heel = np.array([st[0], 0.0]); a = 0.0; an = heel + np.array(HEEL_ANK); fy = st[1]
            ank = np.array([an[0], fy, an[1]])
            knee, ank2 = _ik(hip, ank)
            self.caps['paha' + side] = (hip, knee, *B['r_th'])
            self.caps['betis' + side] = (knee, ank2, *B['r_sh'])
            yaw_f = sg * math.radians(6 if walk else 10)
            self.feet[side] = (np.array([heel[0], fy, heel[1]]) + (ank2 - ank), a, yaw_f)
            self.caps['kaki' + side] = (ank2 + np.array([-0.04, 0, -0.035]), ank2 + np.array([0.17 * math.cos(a), 0, -0.05 + 0.17 * math.sin(a)]), 0.042, 0.035)
            setattr(self, 'ank' + side, ank2)
        # lengan
        sw, sz = B['sh']
        for side, sg in (('R', -1), ('L', 1)):
            z = sz + self.dz
            sh = np.array([cx_at(z) - sg * sw * math.sin(twist * -0.7), sg * sw + sway * 0.4, z])
            if walk:
                g = GAIT[kind]; ankx = getattr(self, 'ank' + side)[0]
                th = -g['arm'] * ankx / 0.33; ab = math.radians(9)
                d1 = np.array([math.sin(th) * math.cos(ab), sg * math.sin(ab), -math.cos(th) * math.cos(ab)])
                el = sh + B['ua'] * d1
                fl = g['elbow'] + max(th, 0) * 0.9
                d2 = _rot_about(d1, np.array([0.0, 1.0, 0.0]), -fl)
                wr = el + B['fa'] * d2
            elif kind == 'diam0':
                ab = math.radians(7); d1 = np.array([0.02, sg * math.sin(ab), -math.cos(ab)]); d1 /= np.linalg.norm(d1)
                el = sh + B['ua'] * d1; d2 = _rot_about(d1, np.array([0.0, 1.0, 0.0]), -math.radians(10)); wr = el + B['fa'] * d2
            else:
                tgt = (np.array([0.20 + cx_at(1.1), -sg * 0.02, 1.08 + self.dz]) if kind == 'diam1'
                       else np.array([0.27 + cx_at(1.2), sg * 0.13, 1.20 + self.dz]))
                pole = np.array([-0.3, sg * 1.0, -1.0])
                el, wr = _ik2(sh, tgt, B['ua'], B['fa'], pole)
            d2 = (wr - el) / max(np.linalg.norm(wr - el), 1e-9)
            if kind == 'diam2':
                d2 = d2 + np.array([0.0, 0.0, 0.25]); d2 /= np.linalg.norm(d2)
            tip = wr + B['hand'] * d2
            self.caps['lenganAtas' + side] = (sh, el, *B['r_ua'])
            self.caps['bahu' + side] = (sh, sh + (el - sh) * 0.3, B['r_ua'][0] + 0.004, B['r_ua'][0])
            self.caps['lenganBawah' + side] = (el, wr, *B['r_fa'])
            self.caps['tangan' + side] = (wr, tip, 0.030, 0.022)
            setattr(self, 'sh' + side, sh)


def _rot_about(v, axis, a):
    axis = axis / np.linalg.norm(axis); c, s = math.cos(a), math.sin(a)
    return v * c + np.cross(axis, v) * s + axis * float(axis @ v) * (1 - c)


# ---------------------------------------------------------------- irisan primitif dan selubung cembung

TH = np.linspace(0, 2 * math.pi, 72, endpoint=False)
HEAD_P = 2.6                    # eksponen superelips separuh atas kepala (ubun-ubun penuh seperti tengkorak)


def head_frac(zn):
    """Jari-jari mendatar relatif kepala pada tinggi ternormalisasi zn (-1..1): elips di bawah, superelips di atas."""
    zn = np.clip(np.abs(zn) * np.sign(zn), -1, 1)
    return np.where(zn > 0, (1 - np.abs(zn) ** HEAD_P) ** (1 / HEAD_P), np.sqrt(np.clip(1 - zn * zn, 0, 1)))


def _sections(P, names, zs, K=9):
    """Elips irisan per tingkat z: E (L, n, 5) = cx, cy, a, b, psi; valid (L, n)."""
    Es, Vs = [], []
    L = len(zs)
    for nm in names:
        if nm == 'badan':
            T = P.torso; zt = T[:, 0]
            ins = (zs >= zt[0]) & (zs <= zt[-1])
            cols = np.stack([np.interp(zs, zt, T[:, k]) for k in (1, 2, 3, 4, 5)], -1)
            Es.append(cols[:, None, :]); Vs.append(ins[:, None])
        elif nm == 'kepala':
            c, r, _ = P.head
            d = (zs - c[2]) / r[2]; ins = np.abs(d) < 1; s = head_frac(d)
            e = np.stack([np.full(L, c[0]), np.full(L, c[1]), r[0] * s, r[1] * s, np.zeros(L)], -1)
            Es.append(e[:, None, :]); Vs.append(ins[:, None])
        else:
            infl = 0.03 if nm.endswith('+') else 0.0
            p0, p1, r0, r1 = P.caps[nm.rstrip('+')]; r0 += infl; r1 += infl
            ss = np.linspace(0, 1, K); Pt = p0[None] + (p1 - p0)[None] * ss[:, None]; R = r0 + (r1 - r0) * ss
            dz = zs[:, None] - Pt[None, :, 2]; ins = np.abs(dz) < R[None]
            rr = np.sqrt(np.clip(R[None] ** 2 - dz ** 2, 0, None))
            e = np.stack([np.broadcast_to(Pt[None, :, 0], (L, K)), np.broadcast_to(Pt[None, :, 1], (L, K)), rr, rr,
                          np.zeros((L, K))], -1)
            Es.append(e); Vs.append(ins)
    return np.concatenate(Es, 1), np.concatenate(Vs, 1)


def _env_z(H, sweeps=4):
    """Selubung cekung terkecil tiap kolom H (L, MT) sepanjang z (grid seragam): iterasi titik tengah berbagai bentang
    (galat < 0,2 mm untuk tinggi kain biasa)."""
    H = H.copy(); n = len(H)
    spans = [s for s in (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64) if 2 * s < n]
    for _ in range(sweeps):
        for s in spans[::-1] + spans:
            H[s:n - s] = np.maximum(H[s:n - s], 0.5 * (H[:n - 2 * s] + H[2 * s:]))
    return H


def _hull_rho(E, V, C, PH, a3=None):
    """Jari-jari kutub selubung cembung (terhadap pusat C per tingkat) pada sudut PH; NaN bila tingkat kosong.
    a3 (L,): bobot selubung cembung 3D (0 = per tingkat saja, 1 = kain tegang di antara tingkat, mis. kerudung yang
    jatuh lurus dari kepala ke bahu); NaN = tingkat di luar ranah selubung 3D (mis. di atas garis telinga: kerudung
    tetap membungkus bulatan kepala). Fungsi tumpu irisan 3D = selubung cekung fungsi tumpu per tingkat terhadap z."""
    ct, st = np.cos(TH), np.sin(TH)
    dx = E[..., 0] - C[:, None, 0]; dy = E[..., 1] - C[:, None, 1]
    D = TH[None, None, :] - E[..., 4, None]
    h = dx[..., None] * ct + dy[..., None] * st + np.sqrt((E[..., 2, None] * np.cos(D)) ** 2 + (E[..., 3, None] * np.sin(D)) ** 2)
    h = np.where(V[..., None], h, -np.inf).max(1)                         # (L, MT)
    if a3 is not None:
        a3 = np.asarray(a3, float)
        good = np.flatnonzero(V.any(1) & ~np.isnan(a3))
        if len(good) > 2:
            k0, k1 = good[0], good[-1] + 1; idx = np.arange(k0, k1)
            Hb = np.stack([np.interp(idx, good, h[good, j]) for j in range(h.shape[1])], 1)
            Hb = Hb + np.asarray(a3)[k0:k1, None] * (_env_z(Hb) - Hb)
            h[k0:k1] = Hb; V = V.copy(); V[k0:k1, 0] = True
    cd = np.cos(TH[None, :] - PH[:, None])                                # (M, MT)
    ok = cd > 0.25
    with np.errstate(invalid='ignore', divide='ignore'):
        r = np.where(ok[None], h[:, None, :] / np.where(ok, cd, 1.0)[None], np.inf).min(-1)
    r[~V.any(1)] = np.nan
    return np.maximum(r, 0.01)


def _centres(E, V):
    w = np.where(V, E[..., 2] * E[..., 3] + 1e-6, 0.0); ws = w.sum(1)
    C = np.stack([(w * E[..., 0]).sum(1), (w * E[..., 1]).sum(1)], -1) / np.maximum(ws, 1e-9)[:, None]
    good = ws > 0
    if not good.any():
        return np.zeros((len(ws), 2))
    idx = np.arange(len(ws))
    for k in (0, 1):
        C[:, k] = np.interp(idx, idx[good], C[good, k])
    ker = np.array([1, 2, 3, 2, 1], float); ker /= ker.sum()
    for k in (0, 1):
        C[:, k] = np.convolve(np.pad(C[:, k], 2, mode='edge'), ker, 'valid')
    return C


def _smooth_phi(R, n=2):
    for _ in range(n):
        R = 0.25 * np.roll(R, 1, 1) + 0.5 * R + 0.25 * np.roll(R, -1, 1)
    return R


def _smooth_z(R, n=2):
    for _ in range(n):
        Rp = np.pad(R, ((1, 1), (0, 0)), mode='edge')
        R = 0.25 * Rp[:-2] + 0.5 * Rp[1:-1] + 0.25 * Rp[2:]
    return R


# ---------------------------------------------------------------- perakit mesh

class Mesh:
    def __init__(self):
        self.V, self.F, self.M, self.UV, self.n, self.keys = [], [], [], [], 0, []

    def key(self, k):
        if k not in self.keys:
            self.keys.append(k)
        return self.keys.index(k)

    def add(self, V, F, mat, UV=None):
        """mat: kunci bahan untuk semua muka, atau daftar kunci per muka."""
        V = np.asarray(V, float)
        mis = [self.key(mat)] * len(F) if isinstance(mat, str) else [self.key(k) for k in mat]
        for i, f in enumerate(F):
            self.F.append(tuple(int(a) + self.n for a in f)); self.M.append(mis[i])
            self.UV.append(UV[i] if UV is not None else [(0.0, 0.0)] * len(f))
        self.V.append(V); self.n += len(V)

    def tris(self):
        return sum(len(f) - 2 for f in self.F)

    def to_bpy(self, name):
        V = np.concatenate(self.V) if self.V else np.zeros((0, 3))
        used = np.zeros(len(V), bool)
        for f in self.F:
            used[list(f)] = True
        remap = np.cumsum(used) - 1
        V = V[used]; F = [tuple(int(remap[a]) for a in f) for f in self.F]
        me = bpy.data.meshes.new(name)
        me.from_pydata(V.tolist(), [], F)
        me.polygons.foreach_set('material_index', np.array(self.M, np.int32))
        me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
        uvl = me.uv_layers.new(name='UVMap')
        uvl.data.foreach_set('uv', np.array([c for uv in self.UV for c in uv], np.float32).ravel())
        me['slot'] = ','.join(self.keys)
        for _ in self.keys:
            me.materials.append(None)
        me.validate(clean_customdata=False)
        return me


def _grid_faces(nr, M, closed=True, skip=None):
    """Kotak cincin (nr x M), cincin atas -> bawah, sudut berlawanan jarum jam; normal ke luar."""
    F, UV = [], []
    for i in range(nr - 1):
        for j in range(M if closed else M - 1):
            if skip is not None and skip(i, j):
                continue
            j1 = (j + 1) % M
            F.append((i * M + j, (i + 1) * M + j, (i + 1) * M + j1, i * M + j1))
            UV.append(((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)))
    return F, UV


def _uv_meter(UVidx, U, Vz):
    """Indeks (cincin, kolom tak-dimodulo) -> UV meter dari larik U (nr, M+1) dan Vz (nr, M+1)."""
    return [[(float(U[i, j]), float(Vz[i, j])) for i, j in f] for f in UVidx]


# ---------------------------------------------------------------- kepala polos (SATU-SATUNYA pembuat kepala)

def kepala_polos(mesh, P, res, rambut=False):
    """Kepala + leher halus: elips telur (dagu menyempit, belakang tengkorak penuh), tanpa mata, hidung, mulut, atau
    telinga. rambut=True: muka di atas garis rambut memakai bahan 'rambut' (kepala terbuka pria berihram)."""
    c, r, pitch = P.head
    nl, nb = res['head']
    lat = np.linspace(0, math.pi, nl + 1)[1:-1]                       # tanpa kutub
    phi = np.linspace(0, 2 * math.pi, nb, endpoint=False)
    LA, PHI = np.meshgrid(lat, phi, indexing='ij')
    zn = np.cos(LA); s = head_frac(zn)
    x = s * np.cos(PHI); y = s * np.sin(PHI)
    taper = 1 - 0.22 * np.clip(-zn - 0.2, 0, None) ** 1.3            # rahang/dagu menyempit
    x = x * np.where(x < 0, 1.04, 0.97) * taper; y = y * taper
    X = np.stack([x * r[0], y * r[1], zn * r[2]], -1).reshape(-1, 3)
    cp, sp = math.cos(pitch), math.sin(pitch)                          # angguk (pitch < 0 = menunduk)
    Xr = X.copy(); Xr[:, 0] = X[:, 0] * cp - X[:, 2] * sp; Xr[:, 2] = X[:, 0] * sp + X[:, 2] * cp
    V = Xr + c
    nr = len(lat)
    F, _ = _grid_faces(nr, nb)
    V = np.vstack([V, c + np.array([-sp * r[2], 0, cp * r[2]])]); it = len(V) - 1
    F += [(it, j, (j + 1) % nb) for j in range(nb)]
    # leher: cincin dari dalam kepala turun ke dalam badan
    neck_r = 0.046 if P.wanita else 0.052
    nm = max(nb // 2, 6); a = np.linspace(0, 2 * math.pi, nm, endpoint=False); base = len(V)
    for k, dz in enumerate((0.075, 0.12, 0.19)):
        V = np.vstack([V, np.stack([c[0] - 0.012 - 0.01 * k + neck_r * 0.95 * np.cos(a), c[1] + neck_r * np.sin(a),
                                    np.full(nm, c[2] - dz)], -1)])
    Fn, _ = _grid_faces(3, nm)
    F += [tuple(q + base for q in f) for f in Fn]
    mats = 'kulit'
    if rambut:
        rel = V - c
        hair = (rel[:, 2] > 0.012 + 0.07 * np.clip(rel[:, 0] / r[0], 0, 1)) | ((rel[:, 0] < -0.02) & (rel[:, 2] > -0.055))
        hair[base:] = False
        mats = ['rambut' if hair[list(f)].mean() > 0.5 else 'kulit' for f in F]
    mesh.add(V, F, mats)


# ---------------------------------------------------------------- tabung (anggota badan, lengan baju)

def _catmull(pts, n=4):
    pts = [np.asarray(p, float) for p in pts]
    if len(pts) < 3:
        return np.array(pts)
    P = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]
    out = []
    for i in range(1, len(P) - 2):
        for k in range(n):
            t = k / n; p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return np.array(out)


def tube(mesh, pts, radii, mat, M, up=(0, 0, 1), flat=None, cap0=True, cap1=True, open_lip=None, uv=False):
    """Tabung halus sepanjang polyline (dihaluskan Catmull-Rom) dengan jari-jari per titik kontrol.
    flat: rasio pipih per titik kontrol (sumbu B). open_lip: tebal bibir ujung terbuka (lengan baju)."""
    n_sub = 3 if M >= 8 else 1
    C = _catmull(pts, n_sub) if len(pts) >= 3 else np.asarray(pts, float)
    tc = np.linspace(0, 1, len(pts)); tt = np.linspace(0, 1, len(C))
    R = np.interp(tt, tc, radii); Fl = np.interp(tt, tc, flat) if flat is not None else np.ones(len(C))
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    n0 = np.cross(T[0], up)
    if np.linalg.norm(n0) < 1e-6:
        n0 = np.cross(T[0], (1, 0, 0))
    N = [n0 / np.linalg.norm(n0)]
    for i in range(1, len(C)):
        v = N[-1] - T[i] * float(N[-1] @ T[i]); N.append(v / (np.linalg.norm(v) + 1e-12))
    N = np.array(N); Bv = np.cross(T, N)
    a = np.linspace(0, 2 * math.pi, M, endpoint=False)
    rings = [C[i] + R[i] * (np.cos(a)[:, None] * N[i] + Fl[i] * np.sin(a)[:, None] * Bv[i]) for i in range(len(C))]
    if cap0:
        rings = [C[0] - T[0] * R[0] * 0.55 + 0.6 * R[0] * (np.cos(a)[:, None] * N[0] + Fl[0] * np.sin(a)[:, None] * Bv[0])] + rings
    if cap1:
        rings = rings + [C[-1] + T[-1] * R[-1] * 0.55 + 0.6 * R[-1] * (np.cos(a)[:, None] * N[-1] + Fl[-1] * np.sin(a)[:, None] * Bv[-1])]
    if open_lip:
        rings = rings + [C[-1] - T[-1] * 0.02 + (R[-1] - open_lip) * (np.cos(a)[:, None] * N[-1] + Fl[-1] * np.sin(a)[:, None] * Bv[-1])]
    V = np.concatenate(rings); nr = len(rings)
    F = []
    for i in range(nr - 1):
        for j in range(M):
            j1 = (j + 1) % M
            F.append((i * M + j, i * M + j1, (i + 1) * M + j1, (i + 1) * M + j))
    extra = []
    if cap0:
        extra.append(('s', C[0] - T[0] * R[0] * 0.95))
    if cap1:
        extra.append(('e', C[-1] + T[-1] * R[-1] * 0.95))
    nV = len(V)
    for kind, p in extra:
        V = np.vstack([V, p]); pi = len(V) - 1
        if kind == 's':
            F += [(pi, (j + 1) % M, j) for j in range(M)]
        else:
            b = (nr - 1) * M; F += [(pi, b + j, b + (j + 1) % M) for j in range(M)]
    UV = None
    if uv:
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
        UV = [[(0.0, 0.0)] * len(f) for f in F]
    mesh.add(V, F, mat, UV)


def foot(mesh, P, side, res, sandal):
    """Telapak kaki (tumit -> jari) dengan dasar rata; sandal: alas kulit tipis di bawahnya."""
    heel, a, yaw = P.feet[side]
    M = 8 if res['mt'] >= 8 else 4
    secs = [(-0.005, 0.030, 0.040, 0.012), (0.02, 0.060, 0.070, 0.0), (0.08, 0.070, 0.072, 0.0), (0.15, 0.090, 0.050, 0.0),
            (0.20, 0.090, 0.034, 0.0), (0.24, 0.070, 0.020, 0.002), (0.255, 0.030, 0.012, 0.004)]
    if M == 4:
        secs = [secs[0], secs[2], secs[4], secs[6]]
    ca, sa = math.cos(a), math.sin(a); cy, sy = math.cos(yaw), math.sin(yaw)

    def place(x, y, z):
        xr, zr = x * ca - z * sa, x * sa + z * ca                   # angguk telapak di tumit
        return np.array([heel[0] + xr * cy - y * sy, heel[1] + xr * sy + y * cy, heel[2] + zr])
    ang = np.linspace(0, 2 * math.pi, M, endpoint=False)
    rings = []
    for x, w, h, z0 in secs:
        ring = []
        for t in ang:
            cz = math.sin(t); yy = 0.5 * w * math.cos(t)
            zz = z0 + 0.5 * h * (1 + abs(cz) ** 0.8) if cz > 0 else z0 + 0.5 * h * (1 - abs(cz) ** 0.35)
            ring.append(place(x, yy, max(zz, 0.004)))
        rings.append(ring)
    V = np.array([p for r in rings for p in r]); nr = len(rings)
    F = []
    for i in range(nr - 1):
        for j in range(M):
            j1 = (j + 1) % M
            F.append((i * M + j, i * M + j1, (i + 1) * M + j1, (i + 1) * M + j))
    V = np.vstack([V, place(-0.012, 0, 0.03), place(0.262, 0, 0.008)])
    F += [(len(V) - 2, (j + 1) % M, j) for j in range(M)]
    b = (nr - 1) * M; F += [(len(V) - 1, b + j, b + (j + 1) % M) for j in range(M)]
    mesh.add(V, F, 'kulit')
    if sandal:
        pts = [(-0.015, 0.06), (0.05, 0.075), (0.17, 0.10), (0.255, 0.075), (0.27, 0.04)]
        top = [place(x, s * w / 2, 0.003) for x, w in pts for s in (1, -1)]
        bot = [place(x, s * w / 2, -0.010) for x, w in pts for s in (1, -1)]
        V = np.array(top + bot); n = len(pts); F = []
        for i in range(n - 1):
            l0, r0, l1, r1 = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
            F += [(l0, r0, r1, l1), (2 * n + l0, 2 * n + l1, 2 * n + r1, 2 * n + r0),
                  (l0, l1, 2 * n + l1, 2 * n + l0), (r0, 2 * n + r0, 2 * n + r1, r1)]
        F += [(0, 2 * n, 2 * n + 1, 1), (2 * n - 2, 2 * n - 1, 4 * n - 1, 4 * n - 2)]
        mesh.add(V, F, 'sandal')


# ---------------------------------------------------------------- selubung kain

def _inner_r(rec, zs, C, PH):
    """Jari-jari kain dalam (rekaman selubung sebelumnya) dilihat dari pusat C pada tingkat zs dan sudut PH; NaN di
    luar rentang tingginya."""
    out = np.full((len(zs), len(PH)), np.nan)
    k = np.flatnonzero((zs >= rec['zlo']) & (zs <= rec['zhi']))
    if not len(k):
        return out
    zr = rec['zs'][::-1]; Ri = rec['rho'][::-1]; Ci = rec['C'][::-1]; PHi = rec['PH']
    Rk = np.stack([np.interp(zs[k], zr, Ri[:, j]) for j in range(Ri.shape[1])], 1)
    X = np.interp(zs[k], zr, Ci[:, 0])[:, None] + Rk * np.cos(PHi)[None] - C[k, 0][:, None]
    Y = np.interp(zs[k], zr, Ci[:, 1])[:, None] + Rk * np.sin(PHi)[None] - C[k, 1][:, None]
    r = np.hypot(X, Y); a = np.mod(np.arctan2(Y, X), 2 * math.pi)
    for i, kk in enumerate(k):
        o = np.argsort(a[i]); out[kk] = np.interp(PH, a[i][o], r[i][o], period=2 * math.pi)
    return out


def selubung(mesh, P, spec, res, seed, u, inner=()):
    """Kain selubung (lihat docstring modul). spec: prims, ztop(phi), zhem(phi), ease(z), taper, fold (amp, panjang),
    mat; opsional slit (z_buka, w0, w1), face (dz, hz, hw), lip_top, lip_bot, hem_lift."""
    M = res['M']; dz = res['dz']
    PH = np.linspace(0, 2 * math.pi, M, endpoint=False)
    zt = spec['ztop'](PH) + P.dz * spec.get('bob_top', 1.0)
    zh = spec['zhem'](PH) + P.dz * spec.get('bob_hem', 1.0)
    zh = np.maximum(zh, 0.012)
    z_hi = float(zt.max()) + 0.03; z_lo = float(zh.min()) - 0.03
    zs = np.arange(z_hi, z_lo - dz, -dz)
    E, Vd = _sections(P, spec['prims'], zs)
    C = _centres(E, Vd)
    a3 = spec.get('hull3')
    if a3 is not None:
        a3, zcut = a3 if isinstance(a3, tuple) else (a3, 9.0)
        a3 = np.where(zs - P.dz <= zcut, np.asarray(a3(zs - P.dz), float), np.nan)
    rho = _hull_rho(E, Vd, C, PH, a3)
    rho = rho + np.asarray(spec['ease'](zs))[:, None]
    rho[zs[:, None] > zt[None, :] + 0.02] = np.nan                        # di atas titik gantung: kosong
    tp = spec['taper'] * dz
    for k in range(1, len(zs)):                                          # jatuh kain: menyempit pelan ke bawah
        prev = rho[k - 1] - tp
        rho[k] = np.fmax(rho[k], prev)
    zf = np.full(M, zs[0])                                                # tingkat isi teratas per kolom
    for j in range(M):                                                    # isi NaN di atas dengan tingkat pertama
        col = rho[:, j]; good = ~np.isnan(col)
        if good.any():
            col[:np.argmax(good)] = col[np.argmax(good)]; zf[j] = zs[np.argmax(good)]
        else:
            col[:] = 0.1
    rho = _smooth_z(_smooth_phi(rho, 2), 2)
    for rec in inner:                                                     # selalu di luar kain yang lebih dalam
        rho = np.fmax(rho, _inner_r(rec, zs, C, PH) + 0.016)
    # lipatan vertikal (hanya ke luar)
    rng = np.random.default_rng(seed)
    amp, flen = spec.get('fold', (0.012, 0.5)); amp *= res['fold']
    if amp > 0:
        ks = rng.choice([5, 6, 7, 8, 9, 10, 11], 3, replace=False); ph = rng.uniform(0, 2 * math.pi, 3)
        wt = np.array([1.0, 0.6, 0.35]); dr = rng.uniform(-0.8, 0.8, 3)
        hang = np.clip((zt[None, :] - zs[:, None]) / flen, 0, 1) ** 0.7
        rid = np.zeros_like(rho)
        for k, p, w, d in zip(ks, ph, wt, dr):
            arg = k * PH[None, :] + p + d * (zt[None, :] - zs[:, None]) * 4 + 0.35 * math.sin(2 * math.pi * u + p)
            rid += w * (0.5 + 0.5 * np.sin(arg)) ** 2
        rid /= wt.sum()
        rho = rho + amp * hang * rid
        rid_h = np.array([np.interp(zh[j], zs[::-1], rid[::-1, j]) for j in range(M)])
        dzh = -spec.get('hem_wave', 0.016) * (rid_h - 0.4) + 0.006 * np.sin(3 * PH + ph[0])
        for _ in range(3):
            dzh = 0.25 * np.roll(dzh, 1) + 0.5 * dzh + 0.25 * np.roll(dzh, -1)
        zh = np.maximum(zh + res['fold'] * dzh, 0.008)
    # cincin verteks
    height = float(np.mean(zt - zh)); nr = max(3, int(round(height / res['ring'])) + 1)
    s = np.linspace(0, 1, nr)
    if spec.get('cap_top'):                                               # puncak kerudung: cincin rapat di atas
        nr += 3 if res['lip'] else 1; s = np.linspace(0, 1, nr) ** 1.7
    Z = zt[None, :] + (zh - zt)[None, :] * s[:, None]                     # (nr, M)
    zr = zs[::-1]
    Rr = np.stack([np.interp(Z[:, j], zr, rho[::-1, j]) for j in range(M)], 1)
    if spec.get('cap_top'):                                               # kubah ubun-ubun (bukan puncak datar)
        q = np.clip((Z - zf[None]) / np.maximum(zt - zf, 1e-3)[None], 0, 1)
        Rr = np.where(Z > zf[None], Rr * np.sqrt(np.clip(1 - q * q, 0.0016, 1)), Rr)
    Ang = np.broadcast_to(PH, (nr, M)).copy()
    sl = spec.get('slit')
    if sl:                                 # bukaan depan: tepi kain tepat di +-a(z), sudut kolom lain dirapatkan
        z0 = sl[0] + P.dz; zf0 = Z[:, 0]
        a = np.where(zf0 < z0, np.maximum(2 * math.pi / M, sl[1] + sl[2] * (z0 - zf0)), 2 * math.pi / M)
        Ang[:, 1:] = a[:, None] + (2 * math.pi - 2 * a)[:, None] * (np.arange(M - 1) / (M - 2))[None]
        Rr = np.stack([np.interp(Ang[i], PH, Rr[i], period=2 * math.pi) for i in range(nr)])
        Z = np.stack([np.interp(Ang[i], PH, Z[i], period=2 * math.pi) for i in range(nr)])
    Cx = np.interp(Z, zr, C[::-1, 0]); Cy = np.interp(Z, zr, C[::-1, 1])
    X = Cx + Rr * np.cos(Ang); Y = Cy + Rr * np.sin(Ang)
    rings = [np.stack([X[i], Y[i], Z[i]], -1) for i in range(nr)]
    if res['lip'] and spec.get('lip_top', False):
        rings.insert(0, np.stack([Cx[0] + (Rr[0] - 0.010) * np.cos(Ang[0]), Cy[0] + (Rr[0] - 0.010) * np.sin(Ang[0]), Z[0] - 0.018], -1))
    if res['lip'] and spec.get('lip_bot', True):
        rings.append(np.stack([Cx[-1] + (Rr[-1] - 0.011) * np.cos(Ang[-1]), Cy[-1] + (Rr[-1] - 0.011) * np.sin(Ang[-1]), Z[-1] + 0.022], -1))
    V = np.concatenate(rings); NR = len(rings)
    off = 1 if (res['lip'] and spec.get('lip_top', False)) else 0
    ZV = np.stack([r[:, 2] for r in rings])
    skip = None
    if spec.get('slit') or spec.get('face'):
        def skip(i, j):
            jm = (j + 0.5) / M * 2 * math.pi; jm = jm - 2 * math.pi if jm > math.pi else jm
            zc = 0.25 * (ZV[i, j] + ZV[i + 1, j] + ZV[i, (j + 1) % M] + ZV[i + 1, (j + 1) % M])
            if sl and (j == 0 or j == M - 1) and min(ZV[i + 1, j], ZV[i + 1, (j + 1) % M]) < sl[0] + P.dz - 0.01:
                return True
            fc = spec.get('face')
            if fc:
                hz0 = P.head[0][2] + fc[0]
                if (jm / fc[2]) ** 2 + ((zc - hz0) / fc[1]) ** 2 < 1.0:
                    return True
            return False
    F, UVi = _grid_faces(NR, M, True, skip)
    if spec.get('cap_top'):
        V = np.vstack([V, [Cx[0].mean(), Cy[0].mean(), Z[0].max() + 0.001]]); pi = len(V) - 1
        F += [(pi, j, (j + 1) % M) for j in range(M)]
        UVi += [((0, 0), (0, 1), (0, 2))] * M
    # UV meter: U = panjang busur kumulatif sepanjang cincin, V = z
    Vr = V[:NR * M].reshape(NR, M, 3)
    seg = np.linalg.norm(np.roll(Vr, -1, 1) - Vr, axis=2)
    U = np.concatenate([np.zeros((NR, 1)), np.cumsum(seg, 1)], 1)
    if spec.get('uv_col'):                 # garis kain mengikuti kolom (garis burd tetap tegak, tidak membentuk V)
        U = np.broadcast_to(U.mean(0), U.shape)
    Vz = np.concatenate([Vr[:, :, 2], Vr[:, :1, 2]], 1)
    mesh.add(V, F, spec['mat'], _uv_meter(UVi, U, Vz))
    return dict(zs=zs, C=C, rho=rho, PH=PH, zlo=float(zh.min()), zhi=float(zt.max()))


def _cos(phi, a, b, c=0.0, d=0.0):
    """a + b cos(phi) + c |sin(phi)| + d sin(phi)."""
    return lambda ph: a + b * np.cos(ph) + c * np.abs(np.sin(ph)) + d * np.sin(ph)


def _ease(pairs):
    zz = np.array([p[0] for p in pairs]); vv = np.array([p[1] for p in pairs])
    return lambda z: np.interp(z, zz, vv)


ARMS = ['lenganAtasR', 'lenganAtasL', 'lenganBawahR', 'lenganBawahL']
LEGS = ['pahaR', 'pahaL', 'betisR', 'betisL']


def garment_spec(kind, mat, P):
    w = P.wanita
    if kind == 'izar':                 # kain pinggang ihram: pinggang -> betis tengah, lilitan bertumpuk di depan kiri
        return dict(prims=['badan'] + LEGS, ztop=_cos(0, 1.03, 0.012), zhem=_cos(0, 0.31, 0.02), taper=0.18,
                    ease=_ease([(0.2, 0.05), (0.6, 0.035), (1.0, 0.018), (1.1, 0.016)]), fold=(0.016, 0.45), mat=mat,
                    lip_top=True)
    if kind in ('rida', 'rida_idtiba'):  # selendang ihram dari bahu ke pinggul; idtiba': bahu kanan terbuka
        arms = ['lenganAtasL'] + ([] if kind == 'rida_idtiba' else ['lenganAtasR']) + LEGS
        zt = (_cos(0, 1.355, -0.02, 0.0, 0.125) if kind == 'rida_idtiba' else _cos(0, 1.48, -0.035))
        zh = _cos(0, 0.96, 0.03, 0.07, 0.03 if kind == 'rida_idtiba' else 0.0)
        return dict(prims=['badan'] + arms, ztop=zt, zhem=zh, taper=0.38,
                    ease=_ease([(0.8, 0.03), (1.2, 0.027), (1.42, 0.02), (1.55, 0.012)]), fold=(0.013, 0.35), mat=mat,
                    lip_top=True, hull3=_ease([(0.9, 0.5), (1.3, 0.5), (1.45, 0.2)]))
    if kind == 'qamis':                # kemeja panjang sampai mata kaki
        return dict(prims=['badan', 'bahuR', 'bahuL'] + LEGS, ztop=_cos(0, 1.50, -0.02), zhem=_cos(0, 0.10, 0.012), taper=0.14,
                    ease=_ease([(0.1, 0.06), (0.5, 0.045), (0.9, 0.03), (1.3, 0.022), (1.55, 0.010)]),
                    fold=(0.014, 0.7), mat=mat, lip_top=True, hull3=_ease([(0.3, 0.35), (1.3, 0.35), (1.5, 0.0)]))
    if kind == 'gaun':                 # gaun/jilbab wanita sampai tanah
        return dict(prims=['badan', 'bahuR', 'bahuL'] + LEGS, ztop=_cos(0, 1.48, -0.02), zhem=_cos(0, 0.025, 0.008), taper=0.10,
                    ease=_ease([(0.0, 0.075), (0.5, 0.055), (0.95, 0.04), (1.3, 0.025), (1.55, 0.012)]),
                    fold=(0.018, 0.8), mat=mat, lip_top=True, hull3=_ease([(0.3, 0.45), (1.3, 0.45), (1.5, 0.0)]))
    if kind == 'jubah':                # jubah wol terbuka di depan, di atas qamis, sampai di bawah lutut
        return dict(prims=['badan', 'lenganAtasR+', 'lenganAtasL+'] + LEGS, ztop=_cos(0, 1.505, -0.025),
                    zhem=_cos(0, 0.46, 0.03), taper=0.26,
                    ease=_ease([(0.3, 0.07), (0.8, 0.05), (1.2, 0.04), (1.45, 0.025), (1.56, 0.015)]),
                    fold=(0.016, 0.6), mat=mat, slit=(1.40, 0.10, 0.22), lip_top=True,
                    hull3=_ease([(0.4, 0.35), (1.35, 0.35), (1.5, 0.2)]))
    if kind == 'burd':                 # kain bergaris Yaman disampirkan di bahu sampai lutut
        return dict(prims=['badan', 'lenganAtasR+', 'lenganAtasL+'] + LEGS, ztop=_cos(0, 1.485, -0.04),
                    zhem=_cos(0, 0.58, 0.06, -0.05), taper=0.30,
                    ease=_ease([(0.4, 0.05), (0.9, 0.035), (1.3, 0.028), (1.5, 0.018)]), fold=(0.016, 0.45),
                    mat=mat, lip_top=True, hull3=_ease([(0.5, 0.6), (1.35, 0.6), (1.5, 0.3)]), uv_col=True)
    if kind == 'khimar':               # kerudung: kepala (muka terbuka) jatuh ke dada dan lengan atas
        c = P.head[0]; top = c[2] + P.head[1][2] - P.dz + 0.014
        return dict(prims=['kepala', 'badan', 'lenganAtasR+', 'lenganAtasL+'], ztop=_cos(0, top, 0.0),
                    zhem=_cos(0, 1.16, -0.05, 0.02), taper=0.38,
                    ease=_ease([(1.0, 0.03), (1.3, 0.03), (1.45, 0.022), (1.55, 0.016), (1.8, 0.013)]),
                    fold=(0.009, 0.4), mat=mat, face=(-0.012, 0.082, 0.80), lip_bot=True, cap_top=True, hem_wave=0.008,
                    hull3=(_ease([(1.0, 0.8), (1.35, 1.0)]), c[2] - P.dz - 0.005))
    if kind == 'jilbab':               # jilbab gelap dari kepala sampai tanah, muka terbuka
        c = P.head[0]; top = c[2] + P.head[1][2] - P.dz + 0.015
        return dict(prims=['kepala', 'badan'] + ARMS + LEGS, ztop=_cos(0, top, 0.0), zhem=_cos(0, 0.022, 0.008),
                    taper=0.14, ease=_ease([(0.0, 0.07), (0.5, 0.05), (1.0, 0.04), (1.4, 0.03), (1.55, 0.018), (1.8, 0.014)]),
                    fold=(0.020, 0.9), mat=mat, face=(-0.012, 0.082, 0.78), cap_top=True,
                    hull3=(_ease([(0.3, 0.55), (1.2, 0.6), (1.38, 1.0)]), c[2] - P.dz - 0.005))
    raise KeyError(kind)


def sleeve(mesh, P, side, mat, res, wanita):
    """Lengan baju longgar bahu -> pergelangan, ujung melebar, bibir terbuka."""
    p0, p1, r0, _ = P.caps['lenganAtas' + side]; _, p2, r1, r2 = P.caps['lenganBawah' + side]
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    pts = [p0 + d * 0.03 - np.array([0, 0, 0.005]), p1, p2 + (p2 - p1) / np.linalg.norm(p2 - p1) * -0.01]
    tube(mesh, pts, [r0 + 0.008, r1 + 0.026, r2 + (0.05 if wanita else 0.042)], mat, max(res['mt'] - 2, 4),
         cap0=True, cap1=False, open_lip=0.008 if res['lip'] else None)


def turban(mesh, P, mat, res, tail=False):
    """Sorban: lilitan di atas garis alis sampai di atas ubun-ubun, pita lilitan miring, bibir bawah."""
    c, r, _ = P.head
    M, nr = res['turban']
    PH = np.linspace(0, 2 * math.pi, M, endpoint=False)
    zb = c[2] + 0.012 + 0.022 * np.cos(PH) - 0.004 * np.abs(np.sin(PH))     # depan tinggi (dahi), belakang rendah
    wb = np.arcsin(np.clip((zb - c[2]) / (r[2] + 0.03), -0.95, 0.95))
    rings = []
    for i in range(nr):
        t = i / (nr - 1)
        w = wb + (math.radians(84) - wb) * t
        th = 0.030 + 0.028 * math.sin(math.pi * t) ** 0.7
        coil = 0.0
        if res['lip']:
            coil = 0.008 * (0.5 + 0.5 * np.sin(2 * math.pi * (w * 0.12 / 0.03) + PH)) * (1 - t ** 2)
        R = np.stack([(r[0] + th + coil) * np.cos(w) * np.cos(PH), (r[1] + th + coil) * np.cos(w) * np.sin(PH),
                      (r[2] + th * 0.9) * np.sin(w)], -1)
        rings.append(R + c)
    if res['lip']:
        r0 = rings[0]; inner = c + (r0 - c) * np.array([0.93, 0.93, 1.0]) + np.array([0, 0, 0.012])
        rings.insert(0, inner)
    V = np.concatenate(rings); NR = len(rings)
    F, UVi = _grid_faces(NR, M)
    # urutan cincin di sini bawah -> atas: balik muka supaya normal ke luar
    F = [tuple(reversed(f)) for f in F]
    UVi = [tuple(reversed(x)) for x in UVi]
    V = np.vstack([V, c + np.array([0, 0, r[2] + 0.034])]); pi = len(V) - 1; b = (NR - 1) * M
    F += [(pi, b + j, b + (j + 1) % M) for j in range(M)]
    UVi += [((0, 0), (0, 0), (0, 0))] * M
    U = np.tile(np.linspace(0, 0.75, M + 1), (NR + 1, 1)); Vz = np.tile(np.linspace(0, 0.2, NR + 1)[:, None], (1, M + 1))
    mesh.add(V, F, mat, _uv_meter(UVi, U, Vz))
    if tail and res['lip']:
        tor = P.torso
        zz = np.linspace(c[2] - 0.02, c[2] - 0.32, 6)
        ax = np.interp(zz, tor[:, 0], tor[:, 3]); cx = np.interp(zz, tor[:, 0], tor[:, 1])
        xs = np.where(zz > c[2] - 0.12, c[0] - r[0] - 0.025, cx - ax - 0.03)
        pts = [(x, y, z) for x, z in zip(xs, zz) for y in (0.035, -0.035)]
        V = np.array(pts); F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(zz) - 1)]
        mesh.add(V, F, mat)


# ---------------------------------------------------------------- figur lengkap

def figure(vi, kind, u, lod):
    """Mesh (perakit) satu varian dalam satu pose."""
    var = VARIAN[vi]; res = RES[lod]; w = var['wanita']
    P = Pose(kind, u, w)
    m = Mesh()
    kinds = [b[0] for b in var['busana']]
    kepala_polos(m, P, res, rambut=var['rambut'])
    mt = res['mt']
    # tungkai: betis + kaki (betis terlihat di bawah izar, kaki selalu)
    for s in 'RL':
        k0, k1, rk, ra = P.caps['betis' + s]
        tube(m, [k0, (k0 + k1) / 2, k1], [rk, (rk + ra) / 2 + 0.004, ra], 'kulit', max(mt - 2, 4), cap0=True, cap1=False)
        foot(m, P, s, res, var['sandal'])
    # lengan: kulit dari siku (tertutup kain) atau dari bahu (terbuka), tangan pipih
    covered_full = 'jilbab' in kinds
    for s in 'RL':
        sh = P.caps['lenganAtas' + s][0]; el = P.caps['lenganBawah' + s][0]; wr = P.caps['tangan' + s][0]
        tip = P.caps['tangan' + s][1]
        ra, rb = P.caps['lenganAtas' + s][2:]; fa, fb = P.caps['lenganBawah' + s][2:]
        if covered_full:
            continue
        bare_upper = ('rida_idtiba' in kinds and s == 'R')
        if bare_upper:
            pts = [sh + np.array([0, 0, 0.0]), el, wr, (wr + tip) / 2, tip]; rr = [ra, rb, fb, 0.032, 0.018]
            fl = [1, 1, 0.9, 0.6, 0.55]
        else:
            pts = [el, wr, (wr + tip) / 2, tip]; rr = [fa, fb, 0.032, 0.018]; fl = [1, 0.9, 0.6, 0.55]
        tube(m, pts, rr, 'kulit', mt, up=(0, 1, 0), flat=fl, cap0=True, cap1=True)
    if 'rida_idtiba' in kinds:          # dada kanan dan bahu kanan terbuka: badan berkulit di bawah selendang
        T = P.torso; sel = T[:, 0] > 1.0 + P.dz
        Ms = max(res['M'] // 2, 8); a = np.linspace(0, 2 * math.pi, Ms, endpoint=False)
        rings = [np.stack([t[1] + t[3] * 0.97 * np.cos(a), t[2] + t[4] * 0.97 * np.sin(a), np.full(Ms, t[0])], -1) for t in T[sel][::-1]]
        V = np.concatenate(rings); F, _ = _grid_faces(len(rings), Ms)
        m.add(V, F, 'kulit')
    layers = []
    for b in var['busana']:
        k, mat = b[0], b[1]
        if k == 'lengan':
            for s in 'RL':
                sleeve(m, P, s, mat, res, w)
        elif k == 'sorban':
            turban(m, P, mat, res, tail=(len(b) > 2))
        else:
            layers.append(selubung(m, P, garment_spec(k, mat, P), res, seed=1000 * vi + hash_str(k), u=u, inner=layers))
    return m


def hash_str(s):
    return int(hashlib.md5(s.encode()).hexdigest()[:6], 16)


def pose_list():
    """(jenis, u) untuk indeks pose 0..NP-1."""
    out = [(g, k / NW) for g in GAITS for k in range(NW)]
    return out + [('diam%d' % k, 0.0) for k in range(NI)]


# ---------------------------------------------------------------- bahan

def bahan(key):
    """Bahan untuk kunci slot. Palet lewat lib.mats.M (bahan final bila --mats final); nama tambahan (linen, wool)
    dan bahan lokal 'crowd_*' dibuat di sini bila palet tidak punya."""
    from lib.mats import M
    pal = {'putih': 'crowd_white', 'campuran': 'crowd_mixed', 'gelap': 'crowd_dark', 'linen': 'linen', 'wol': 'wool'}
    if key in pal:
        try:
            return M(pal[key])
        except KeyError:
            pass
    return _local(key)


def _local(key):
    name = 'crowd_' + {'linen': 'linen', 'wol': 'wol'}.get(key, key)
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links
    bsdf = N.get('Principled BSDF')
    lin = lambda c: tuple(x ** 2.2 for x in c) + (1.0,)
    att = N.new('ShaderNodeAttribute'); att.attribute_type = 'INSTANCER'; att.attribute_name = 'col_var'
    ramp = N.new('ShaderNodeValToRGB'); L.new(att.outputs['Fac'], ramp.inputs['Fac'])
    cr = ramp.color_ramp
    stops = {
        'kulit': [(0.0, (0.56, 0.42, 0.32)), (0.5, (0.43, 0.31, 0.23)), (1.0, (0.29, 0.20, 0.15))],
        'rambut': [(0.0, (0.035, 0.03, 0.025)), (1.0, (0.09, 0.06, 0.04))],
        'sandal': [(0.0, (0.30, 0.20, 0.12)), (1.0, (0.18, 0.12, 0.07))],
        'nila': [(0.0, (0.12, 0.15, 0.30)), (1.0, (0.20, 0.24, 0.40))],
        'linen': [(0.0, (0.82, 0.78, 0.69)), (1.0, (0.74, 0.69, 0.58))],
        'wol': [(0.0, (0.64, 0.55, 0.42)), (0.5, (0.50, 0.40, 0.29)), (1.0, (0.36, 0.28, 0.20))],
        'yaman': [(0.0, (0.70, 0.62, 0.48)), (1.0, (0.58, 0.49, 0.36))],
    }[key]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], lin(stops[0][1])
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], lin(stops[-1][1])
    for p, c in stops[1:-1]:
        e = cr.elements.new(p); e.color = lin(c)
    col = ramp.outputs['Color']
    if key == 'yaman':                  # garis lungsin merah-kuning-nila di atas dasar wol tak dicelup (U meter)
        uv = N.new('ShaderNodeUVMap'); sep = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs['UV'], sep.inputs[0])
        mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 1 / 0.16
        L.new(sep.outputs['X'], mul.inputs[0])
        fr = N.new('ShaderNodeMath'); fr.operation = 'FRACT'; L.new(mul.outputs[0], fr.inputs[0])
        sr = N.new('ShaderNodeValToRGB'); sr.color_ramp.interpolation = 'CONSTANT'; L.new(fr.outputs[0], sr.inputs['Fac'])
        el = sr.color_ramp.elements
        el[0].position, el[0].color = 0.0, (0, 0, 0, 0)
        for p, c, a in ((0.62, (0.47, 0.19, 0.13), 1), (0.68, (0.64, 0.51, 0.25), 1), (0.71, (0.47, 0.19, 0.13), 1),
                        (0.76, (0, 0, 0), 0), (0.88, (0.19, 0.21, 0.32), 1), (0.91, (0, 0, 0), 0)):
            e = el.new(p); e.color = lin(c)[:3] + (float(a),)
        el[-1].position = 0.91
        mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
        L.new(sr.outputs['Alpha'], mix.inputs['Factor']); L.new(col, mix.inputs['A']); L.new(sr.outputs['Color'], mix.inputs['B'])
        col = mix.outputs['Result']
    L.new(col, bsdf.inputs['Base Color'])
    rough = {'kulit': 0.55, 'rambut': 0.6, 'sandal': 0.7}.get(key, 0.9)
    bsdf.inputs['Roughness'].default_value = rough
    if key == 'kulit':
        bsdf.inputs['Subsurface Weight'].default_value = 0.12
        bsdf.inputs['Subsurface Radius'].default_value = (0.01, 0.004, 0.002)
    elif key not in ('rambut', 'sandal'):
        bsdf.inputs['Sheen Weight'].default_value = 0.35
        bsdf.inputs['Sheen Roughness'].default_value = 0.5
    m.diffuse_color = lin(stops[0][1])
    return m


# ---------------------------------------------------------------- pustaka (koleksi pose) dengan cache

def _src_hash():
    src = open(os.path.abspath(__file__), 'rb').read()
    return hashlib.sha1(src + f'{NV}/{NP}'.encode()).hexdigest()[:16]


def obj_name(lod, vi, pi):
    return f'crowd_fig_L{lod}_V{vi:02d}_P{pi:02d}'


def library(cache_dir=None, log=print):
    """Koleksi LIB_NAME berisi 2 x NV x NP objek pose (tidak ditaut ke adegan; dipakai lewat Collection Info).
    Mesh disimpan di cache_dir/figur_<hash>.blend (bahan dipasang ulang saat dimuat); tanpa cache dibuat ulang."""
    import time
    t0 = time.time()
    coll = bpy.data.collections.get(LIB_NAME) or bpy.data.collections.new(LIB_NAME)
    names = [obj_name(l, v, p) for l in (0, 1) for v in range(NV) for p in range(NP)]
    h = _src_hash(); path = os.path.join(cache_dir, f'figur_{h}.blend') if cache_dir else None
    meshes = {}
    if path and os.path.exists(path):
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.meshes = [n for n in src.meshes if n in names]
        meshes = {me.name: me for me in dst.meshes if me is not None}
        if len(meshes) != len(names):
            meshes = {}
        else:
            log(f'[crowd] pustaka figur dari cache {os.path.basename(path)}')
    stats = {}
    if not meshes:
        poses = pose_list()
        for l in (0, 1):
            for v in range(NV):
                for p, (kind, u) in enumerate(poses):
                    fm = figure(v, kind, u, l)
                    nm = obj_name(l, v, p)
                    meshes[nm] = fm.to_bpy(nm)
                    stats.setdefault((l, v), []).append(fm.tris())
        if path:
            os.makedirs(cache_dir, exist_ok=True)
            for f in os.listdir(cache_dir):
                if f.startswith('figur_') and f.endswith(('.blend', '.json')):
                    os.remove(os.path.join(cache_dir, f))
            bpy.data.libraries.write(path, set(meshes.values()), fake_user=True)
            json.dump({'hash': h, 'tris': {f'L{l}V{v}': [min(t), max(t)] for (l, v), t in stats.items()}},
                      open(path[:-6] + '.json', 'w'), indent=1)
        log(f'[crowd] pustaka figur dibuat: {len(meshes)} mesh, {time.time() - t0:.1f} dtk')
    mats = {}
    for nm in names:
        me = meshes[nm]; me.name = nm
        for i, k in enumerate(me['slot'].split(',')):
            if k not in mats:
                mats[k] = bahan(k)
            me.materials[i] = mats[k]
        ob = bpy.data.objects.get(nm)
        if ob is None:
            ob = bpy.data.objects.new(nm, me)
        else:
            ob.data = me
        if ob.name not in coll.objects:
            coll.objects.link(ob)
        ob.hide_render = False
    tris = [sum(len(pl.vertices) - 2 for pl in meshes[obj_name(0, v, p)].polygons) for v in range(NV) for p in range(NP)]
    tris_lo = [sum(len(pl.vertices) - 2 for pl in meshes[obj_name(1, v, p)].polygons) for v in range(NV) for p in range(NP)]
    log(f'[crowd] pustaka figur: {NV} varian x {NP} pose x 2 LOD, segitiga per pose LOD0 {min(tris)}-{max(tris)}, '
        f'LOD1 {min(tris_lo)}-{max(tris_lo)}, {time.time() - t0:.1f} dtk')
    return coll
