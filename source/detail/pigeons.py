"""Merpati kualitas final (tahap 4; BRIEF bagian 9): model merpati batu, jadwal dan terbang persis kotak abu-abu.

Semua jalur, jadwal, jeda pengikut, guling, frekuensi kepak, dan pemilihan pose diambil apa adanya dari
`greybox.pigeons.plan()` (berkas itu tidak diubah). Yang diganti hanya mesh dan bahan burung:

- Badan gemuk, panjang 0,32 m (kepala bulat polos sampai ujung ekor), rentang sayap 0,66 m. Kepala dibuat oleh satu
  fungsi kepala polos (`_kepala_polos`): bentuk bulat licin, sedikit meruncing, tanpa mata dan tanpa paruh.
- Sayap tertutup (penampang airfoil, tebal di pangkal), tepi sekunder bergerigi (10 bulu sekunder), 7 bulu primer
  terpisah di ujung (siluet berjari). Ekor kipas 12 bulu bertumpuk. Kaki merah muda terlipat ke belakang saat terbang.
- Pose: Basis = luncur (6 derajat, terbentang), `kepak_0`..`kepak_7` dengan indeks yang sama seperti kotak abu-abu
  (sudut dan lipatan sama: kepak turun lurus dengan ujung tertekuk ke atas, kepak naik dengan pergelangan terlipat dan
  tangan tertinggal ke bawah). Kerangka sayap: bahu (angkat, sapu), pergelangan (lipat, tekuk, puntir), ujung (lentur);
  bobot sudut halus per verteks, jadi permukaan tidak sobek.
- Kunci bentuk tambahan (tidak mengubah urutan pose): `tepuk` (sayap bertepuk di atas punggung) menggantikan `kepak_0`
  selama jendela lepas landas; `ekor_buka` (kipas ekor membuka saat berbelok, lepas landas, dan meluncur turun);
  `kaki` (kaki turun saat duduk dan sesaat sesudah lepas landas); `duduk` (sayap terlipat, badan turun ke tanah;
  dipakai selama burung kawanan Pagi masih di lantai, di bawah tepi bingkai, apa pun indeks kepaknya).
- Kunci pose diinterpolasi LINEAR antarbingkai (kotak abu-abu: CONSTANT). Nilai di setiap bingkai bulat sama persis;
  dengan motion blur setengah shutter, kabur sayap menutup ±0,25 bingkai = sepertiga putaran kepak pada 8,6 Hz,
  sama seperti kamera sungguhan (CONSTANT membuat bayangan ganda antara dua pose yang berjauhan).
- Bahan lokal `pigeons_bulu`: abu-abu kebiruan, kepala dan leher lebih gelap, kilau leher hijau-ungu tipis (warna
  menurut sudut pandang + thin film), dua garis hitam di sayap, ujung primer gelap, pita hitam di ujung ekor, sayap
  bawah pucat, kaki merah muda. Ragam per burung (deterministik): biasa, bercorak papan catur, gelap; terang +-.

Setiap burung punya mesh sendiri (salinan templat dengan kunci bentuk sendiri, 2.720 segitiga): kunci bentuk tidak
bisa dibagi antar-instance dengan waktu kepak berbeda. 67 ekor x 2.720 = ±182 ribu segitiga, ringan. Build < 1 dtk.
"""
import math, re
import numpy as np
from greybox import pigeons as gb

NAME = 'pigeons'
SEED = 80672                     # ragam warna per burung (jalur tetap memakai gb.SEED)
FPS = gb.FPS
POSES = gb.POSES
GLIDE = gb.GLIDE
KEPAK_INTERP = 'LINEAR'

# ---------------------------------------------------------------- ukuran (meter, kerangka burung: +X maju, +Y kiri, +Z atas)

Y_HINGE, Z_HINGE = 0.024, 0.021          # engsel bahu (sejajar X)
X_SHOULDER = 0.046
X_WRIST, S_WRIST = 0.070, 0.112          # pergelangan di tepi depan, jarak bentang dari engsel
S_TIP = 0.200                            # sendi lentur ujung (bulu primer)
S_MEMB = 0.285                           # ujung selaput sayap; bulu primer sampai ±0,306
TAIL_PIVOT = np.array([-0.076, 0.0, 0.011])
TAIL_SPREAD = (40.0, 120.0)              # sudut kipas ekor tertutup / terbuka (derajat, total)
HIP = np.array([-0.004, 0.0130, -0.022])
BODY_DROP = 0.05                         # badan turun saat duduk (asal burung 0,12 m di atas tanah, lihat greybox)

# Parameter sayap per pose: angkat bahu, sapu bahu (+ ke belakang), lipat pergelangan (+ ke belakang),
# tekuk tangan (+ ujung naik), lentur ujung (+ naik), puntir tangan (+ tepi depan turun), sebaran primer (1 = biasa),
# [pampatan bentang, hanya untuk duduk: bulu bertumpuk saat sayap terlipat]
PARAM_GLIDE = (GLIDE[0], 0.0, 0.0, 0.0, 4.0, 0.0, 0.85)
PARAM_POSES = [                        # sudut/lipatan sama dengan gb.POSES; lipatan -> sudut pergelangan
    (62.0, -4.0, 4.0, 14.0, 10.0, -4.0, 1.00),     # (62, 1.0)  puncak, awal kepak turun
    (32.0, -2.0, 0.0, 10.0, 12.0, 2.0, 1.00),      # (32, 1.0)
    (2.0, 0.0, 0.0, 8.0, 12.0, 6.0, 1.00),         # (2, 1.0)   tengah kepak turun, ujung tertekuk naik
    (-28.0, 2.0, 2.0, 6.0, 9.0, 6.0, 0.92),        # (-28, 1.0)
    (-42.0, 4.0, 24.0, -6.0, 2.0, 2.0, 0.75),      # (-42, 0.95) dasar, mulai melipat
    (-22.0, -6.0, 58.0, -22.0, -8.0, -10.0, 0.45),  # (-22, 0.7)  kepak naik, tangan tertinggal ke bawah
    (8.0, -10.0, 68.0, -28.0, -10.0, -12.0, 0.40),  # (8, 0.6)
    (40.0, -8.0, 52.0, -18.0, -4.0, -8.0, 0.60),    # (40, 0.75)
]
PARAM_TEPUK = (93.0, 6.0, 8.0, 2.0, 4.0, -4.0, 0.9)          # sayap bertepuk di atas punggung (lepas landas)
PARAM_DUDUK = (-10.0, 72.0, 20.0, -10.0, 0.0, 0.0, 0.30, 0.52)   # sayap terlipat (bentang dimampatkan) di sisi badan


def _ss(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _pchip(xk, yk, x):
    """Interpolasi kubik monoton (Fritsch-Carlson) tanpa scipy."""
    xk = np.asarray(xk, float); yk = np.asarray(yk, float); x = np.asarray(x, float)
    h = np.diff(xk); d = np.diff(yk) / h
    m = np.zeros_like(yk)
    for i in range(1, len(xk) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(xk, x) - 1, 0, len(h) - 1)
    t = (x - xk[i]) / h[i]
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * yk[i] + h10 * h[i] * m[i] + h01 * yk[i + 1] + h11 * h[i] * m[i + 1]


# ---------------------------------------------------------------- geometri dasar

class _Mesh:
    """Penampung geometri: verteks, muka, uv per verteks, bagian dan nilai acak per muka, kelompok verteks."""
    def __init__(self):
        self.V, self.F, self.UV, self.part, self.rnd, self.grp = [], [], [], [], [], []

    def add_verts(self, P, UV, grp):
        i0 = len(self.V)
        self.V += [tuple(p) for p in P]; self.UV += [tuple(u) for u in UV]; self.grp += [grp] * len(P)
        return i0

    def add_face(self, f, part, rnd=0.5):
        self.F.append(tuple(f)); self.part.append(part); self.rnd.append(rnd)


def _kepala_polos():
    """Satu-satunya pembuat kepala: stasiun (x, setengah lebar, tinggi atas, tinggi bawah, z tengah) bentuk bulat licin
    yang sedikit meruncing ke depan. Tanpa mata, tanpa paruh, tanpa lekuk wajah."""
    return [(0.1460, 0.0, 0.0, 0.0, 0.0300), (0.1442, 0.0062, 0.0060, 0.0058, 0.0302),
            (0.1400, 0.0112, 0.0110, 0.0105, 0.0306), (0.1330, 0.0158, 0.0155, 0.0150, 0.0310),
            (0.1240, 0.0182, 0.0182, 0.0175, 0.0312), (0.1130, 0.0190, 0.0190, 0.0185, 0.0300)]


# badan dari leher ke pangkal ekor (x, setengah lebar, tinggi atas, tinggi bawah, z tengah)
_BODY = [(0.1000, 0.0215, 0.0205, 0.0250, 0.0265), (0.0850, 0.0290, 0.0250, 0.0350, 0.0200),
         (0.0660, 0.0380, 0.0310, 0.0450, 0.0130), (0.0420, 0.0450, 0.0350, 0.0510, 0.0080),
         (0.0150, 0.0460, 0.0350, 0.0480, 0.0070), (-0.0130, 0.0425, 0.0320, 0.0400, 0.0070),
         (-0.0400, 0.0335, 0.0255, 0.0285, 0.0080), (-0.0630, 0.0225, 0.0165, 0.0170, 0.0090),
         (-0.0830, 0.0155, 0.0095, 0.0090, 0.0100), (-0.0970, 0.0100, 0.0050, 0.0050, 0.0105),
         (-0.1030, 0.0, 0.0, 0.0, 0.0105)]
N_AROUND = 16


def _body(m):
    st = _kepala_polos() + _BODY
    st = sorted(st, key=lambda r: -r[0])
    xs = np.array([r[0] for r in st])
    # stasiun padat: kepala dan ujung lebih rapat
    xq = np.concatenate([xs[:6], np.linspace(0.104, -0.090, 17), [-0.0990, -0.1030]])
    xq = np.unique(np.round(xq, 5))[::-1]
    cols = [np.array([r[j] for r in st]) for j in range(1, 5)]
    # interpolasi pada x menurun -> balik untuk pchip
    W, HT, HB, ZC = [_pchip(xs[::-1], c[::-1], xq) for c in cols]
    th = 2 * math.pi * np.arange(N_AROUND) / N_AROUND        # 0 = atas
    nose = m.add_verts([(xq[0], 0.0, ZC[0])], [(1.0, 0.0)], 'badan')
    rings = []
    for i in range(1, len(xq) - 1):
        s, c = np.sin(th), np.cos(th)
        # penampang superelips (sedikit persegi di dada, bulat di kepala)
        e = 0.85 if xq[i] < 0.105 else 1.0
        y = W[i] * np.sign(s) * np.abs(s) ** e
        h = np.where(c > 0, HT[i], HB[i])
        z = ZC[i] + h * np.sign(c) * np.abs(c) ** e
        u = (xq[i] - xq[-1]) / (xq[0] - xq[-1])
        v = np.minimum(th, 2 * math.pi - th) / math.pi            # 0 punggung, 0,5 sisi, 1 perut (simetris)
        P = np.stack([np.full(N_AROUND, xq[i]), y, z], 1)
        rings.append(m.add_verts(P, np.stack([np.full(N_AROUND, u), v], 1), 'badan'))
    tail = m.add_verts([(xq[-1], 0.0, ZC[-1])], [(0.0, 0.0)], 'badan')
    n = N_AROUND
    for j in range(n):
        m.add_face((nose, rings[0] + (j + 1) % n, rings[0] + j), 0)
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(n):
            m.add_face((a + j, a + (j + 1) % n, b + (j + 1) % n, b + j), 0)
    for j in range(n):
        m.add_face((rings[-1] + j, rings[-1] + (j + 1) % n, tail), 0)


def _wing_planform():
    """Stasiun bentang selaput sayap: s, tepi depan x, tepi belakang x halus, gerigi tepi belakang (sekunder dan primer
    dalam), tebal, lengkung."""
    p_sec = 0.0122                                     # lebar satu bulu sekunder
    s_sec = np.arange(0.0, 0.122 + 1e-9, p_sec / 2)     # dua stasiun per bulu: ujung bulu dan celah
    s_hand = np.array([0.136, 0.150, 0.164, 0.178, 0.192, 0.206, 0.220, 0.234, 0.248, 0.262, 0.274, S_MEMB])
    s = np.concatenate([s_sec, s_hand])
    le = _pchip([0, 0.05, 0.112, 0.16, 0.21, 0.25, S_MEMB], [0.054, 0.061, 0.068, 0.060, 0.044, 0.022, -0.004], s)
    te = _pchip([0, 0.06, 0.12, 0.16, 0.20, 0.24, 0.27, S_MEMB], [-0.044, -0.052, -0.058, -0.060, -0.054, -0.040, -0.022, -0.010], s)
    notch = np.zeros_like(s)
    k = np.arange(len(s_sec)); notch[:len(s_sec)] = np.where(k % 2 == 1, 0.0048, -0.0008) * _ss(s_sec, 0.0, 0.02)
    k2 = np.arange(len(s_hand)); notch[len(s_sec):] = np.where(k2 % 2 == 1, 0.0040, 0.0) * (s_hand < 0.20)
    thick = _pchip([0, 0.03, 0.112, 0.18, S_MEMB], [0.0105, 0.0085, 0.0042, 0.0022, 0.0008], s)
    camber = _pchip([0, 0.112, S_MEMB], [0.0075, 0.0060, 0.0025], s)
    return s, le, te, notch, thick, camber


def _upper_z(x, s):
    """Tinggi permukaan atas selaput di (x, s); bulu primer berbaring tepat di atasnya (di luar selaput: 0)."""
    s_, le, te, notch, thick, camber = _wing_planform()
    sc = np.clip(s, 0, S_MEMB)
    l, t, cb, th = (np.interp(sc, s_, a) for a in (le, te, camber, thick))
    c = np.clip((l - x) / np.maximum(l - t, 1e-4), 0, 1)
    out = s > S_MEMB
    return np.where(out, 0.0, cb * 4 * c * (1 - c) + th * np.sqrt(c) * (1 - c) / 0.385)


# penampang tertutup: (c sepanjang tali busur 0 depan..1 belakang, sisi +1 atas / -1 bawah)
_LOOP = [(1.0, 0), (0.90, 1), (0.64, 1), (0.30, 1), (0.09, 1), (0.0, 0), (0.12, -1), (0.48, -1), (0.88, -1)]


def _wing(m, side):
    """Satu sayap dalam koordinat datar (x, s, z), sisi kiri; sisi kanan dicerminkan nanti (side di kelompok)."""
    s, le, te, notch, thick, camber = _wing_planform()
    n = len(_LOOP); grp = 'sayap_L' if side > 0 else 'sayap_R'
    idx = []
    for i in range(len(s)):
        P, UV = [], []
        for c, up in _LOOP:
            x = le[i] + c * (te[i] - le[i]) + notch[i] * (c == 1.0)     # gerigi hanya di tepi belakang
            td = np.sqrt(max(c, 0.0)) * (1 - c) / 0.385          # sebaran tebal, maks. di c = 1/3
            zc = camber[i] * 4 * c * (1 - c)
            z = zc + (thick[i] * td * (1.0 if up >= 0 else -0.30))
            if up == 0 and c == 0.0:
                z = zc - 0.15 * thick[i] * 0.4
            P.append((x, s[i], z)); UV.append((s[i] / 0.304, c))
        idx.append(m.add_verts(P, UV, grp))
    for a, b in zip(idx[:-1], idx[1:]):
        for j in range(n):
            j1 = (j + 1) % n
            part = 1 if j <= 5 else 2                    # atas + tepi depan / bawah
            f = (a + j, b + j, b + j1, a + j1)
            m.add_face(f if side > 0 else f[::-1], part, 0.5)
    # tutup ujung selaput (tipis, di bawah bulu primer)
    last = idx[-1]
    m.add_face(tuple(last + j for j in range(n)) if side > 0 else tuple(last + j for j in reversed(range(n))), 1)
    return idx


# bulu primer: (akar x, akar s, ujung x, ujung s), dari P10 (terluar) ke P4; akar di dalam selaput, hanya ±3 cm
# ujungnya yang terpisah
_PRIM = [(0.030, 0.215, 0.000, 0.300), (0.024, 0.211, -0.010, 0.306), (0.016, 0.207, -0.021, 0.303),
         (0.007, 0.204, -0.032, 0.296), (-0.003, 0.201, -0.042, 0.285), (-0.013, 0.199, -0.051, 0.271),
         (-0.023, 0.197, -0.058, 0.254)]
_PRIM_L = np.array([0.0, 0.22, 0.44, 0.60, 0.74, 0.86, 0.95, 1.0])
_PRIM_W = np.array([0.0220, 0.0225, 0.0220, 0.0200, 0.0160, 0.0115, 0.0070, 0.0012])


def _primaries(m, side):
    grp = 'primer_L' if side > 0 else 'primer_R'
    out = []
    rng = np.random.default_rng(17 + side)
    for k, (xr, sr, xt, st) in enumerate(_PRIM):
        d = np.array([xt - xr, st - sr]); L = np.linalg.norm(d); d /= L
        nrm = np.array([d[1], -d[0]])                   # tegak lurus, mengarah ke depan (x+) untuk sayap kiri
        if nrm[0] < 0: nrm = -nrm
        emarg = 1.0 - 0.35 * (k < 3) * _ss(_PRIM_L, 0.5, 0.75)   # tepi luar menyempit di P10-P8
        z0 = 0.00020 * (6 - k)                          # bertumpuk tipis, luar di atas
        P, UV = [], []
        for li, l in enumerate(_PRIM_L):
            c = np.array([xr, sr]) + d * L * l
            w = _PRIM_W[li]
            for a, vv in ((0.36 * w * emarg[li], 0.0), (0.0, 0.5), (-0.64 * w, 1.0)):
                q = c + nrm * a
                z = float(_upper_z(q[0], q[1])) + 0.0003 + z0 + (0.0005 if vv == 0.5 else 0.0) - 0.004 * l ** 3
                P.append((q[0], q[1], z)); UV.append((l, vv))
        i0 = m.add_verts(P, UV, grp)
        r = float(rng.uniform())
        for li in range(len(_PRIM_L) - 1):
            for j in range(2):
                a = i0 + 3 * li + j; b = i0 + 3 * (li + 1) + j
                f = (a, a + 1, b + 1, b)
                m.add_face(f if side < 0 else f[::-1], 3, r)
        out.append((i0, np.array([xr, sr])))
    return out


_TAIL_L = np.array([0.0, 0.25, 0.50, 0.70, 0.86, 0.95, 1.0])
_TAIL_W = np.array([0.020, 0.027, 0.031, 0.033, 0.033, 0.028, 0.012])


def _tail(m):
    """12 bulu ekor dalam posisi lurus ke belakang (sudut 0); kipas diputar per bulu oleh _pose_tail."""
    rng = np.random.default_rng(31)
    out = []
    for k in range(12):
        rank = abs(k - 5.5) - 0.5                        # 0 tengah .. 5 terluar
        L = 0.100 - 0.0016 * rank
        z0 = -0.0005 * rank
        P, UV = [], []
        for li, l in enumerate(_TAIL_L):
            x = -L * l
            w = _TAIL_W[li]
            for a, vv in ((0.5 * w, 0.0), (0.0, 0.5), (-0.5 * w, 1.0)):
                z = z0 + (0.0008 if vv == 0.5 else 0.0) - 0.004 * l * l
                P.append((x, a, z)); UV.append((l, vv))
        i0 = m.add_verts(P, UV, 'ekor')
        r = float(rng.uniform())
        for li in range(len(_TAIL_L) - 1):
            for j in range(2):
                a = i0 + 3 * li + j; b = i0 + 3 * (li + 1) + j
                m.add_face((a, b, b + 1, a + 1), 4, r)
        out.append((i0, k))
    return out


def _leg(m, side):
    """Kaki terlipat (kerangka lokal: dari pinggul ke belakang-bawah), tabung lima sisi + tiga jari menggenggam."""
    grp = 'kaki_L' if side > 0 else 'kaki_R'
    n = 5
    P, UV = [], []
    rings = [(0.000, 0.0040), (0.022, 0.0032), (0.040, 0.0028), (0.045, 0.0025)]   # jarak dari pinggul, jari-jari
    for l, r in rings:
        for j in range(n):
            a = 2 * math.pi * j / n
            P.append((-l, r * math.cos(a), r * math.sin(a))); UV.append((l / 0.045, j / n))
    toes = []
    for ang in (-24.0, 0.0, 24.0):                    # jari depan dalam keadaan menggenggam (ke belakang)
        t0 = len(P)
        dirn = np.array([-math.cos(math.radians(ang)), math.sin(math.radians(ang)) * 0.6, -0.25])
        dirn /= np.linalg.norm(dirn)
        base = np.array([-0.045, 0.0, 0.0])
        for l, r in ((0.004, 0.0018), (0.013, 0.0014)):
            c = base + dirn * l
            for j in range(4):
                a = 2 * math.pi * j / 4
                P.append(tuple(c + np.array([0, r * math.cos(a), r * math.sin(a)]))); UV.append((1.0, j / 4))
        P.append(tuple(base + dirn * 0.019)); UV.append((1.0, 0.5))
        toes.append(t0)
    P = np.array(P)
    i0 = m.add_verts(P, UV, grp)
    for ri in range(len(rings) - 1):
        for j in range(n):
            a, b = i0 + ri * n + j, i0 + ri * n + (j + 1) % n
            f = (a, b, b + n, a + n)
            m.add_face(f if side > 0 else f[::-1], 5)
    end = i0 + (len(rings) - 1) * n
    m.add_face(tuple(end + j for j in range(n)) if side > 0 else tuple(end + j for j in reversed(range(n))), 5)
    for t0 in toes:
        a0 = i0 + t0
        for j in range(4):
            j1 = (j + 1) % 4
            f = (a0 + j, a0 + j1, a0 + 4 + j1, a0 + 4 + j)
            m.add_face(f if side > 0 else f[::-1], 5)
            f = (a0 + 4 + j, a0 + 4 + j1, a0 + 8)
            m.add_face(f if side > 0 else f[::-1], 5)
    return i0, len(P)


# ---------------------------------------------------------------- templat dan pose

def _rot(P, pivot, ang, axes):
    """Putar P (n,3) di sekitar pivot, sudut per verteks (radian), pada bidang sumbu axes=(i, j): i' = i cos - j sin."""
    i, j = axes
    Q = P.copy()
    di = P[:, i] - pivot[i]; dj = P[:, j] - pivot[j]
    c, s = np.cos(ang), np.sin(ang)
    Q[:, i] = pivot[i] + di * c - dj * s
    Q[:, j] = pivot[j] + di * s + dj * c
    return Q


class Template:
    """Geometri istirahat (sayap datar dalam koordinat (x, s, z)) dan fungsi pose."""
    def __init__(self):
        m = _Mesh()
        _body(m)
        self.wing = {}; self.prim = {}; self.leg = {}
        for side in (1, -1):
            a = len(m.V); _wing(m, side); self.wing[side] = np.arange(a, len(m.V))
            a = len(m.V); plist = _primaries(m, side)
            self.prim[side] = (np.arange(a, len(m.V)), plist)
        a = len(m.V); self.tail_feathers = _tail(m); self.tail = np.arange(a, len(m.V))
        for side in (1, -1):
            i0, n = _leg(m, side); self.leg[side] = np.arange(i0, i0 + n)
        self.m = m
        self.R = np.array(m.V, float)
        self.F = m.F
        self.UV = np.array(m.UV, float)
        self.part = np.array(m.part, float); self.rnd = np.array(m.rnd, float)
        # kaki dalam kerangka lokal pinggul (tungkai sepanjang -X), diputar dan dipindah oleh _leg_coords
        self.legR = {s_: self.R[self.leg[s_]].copy() for s_ in (1, -1)}

    # ---- sayap
    def _wing_coords(self, side, prm):
        elev, sweep, flex, hbend, tbend, twist, spread = prm[:7]
        squash = prm[7] if len(prm) > 7 else 1.0
        wi = self.wing[side]; pi_, plist = self.prim[side]
        P = self.R[np.concatenate([wi, pi_])].copy()           # (x, s, z) datar
        # sebaran primer: putar tiap bulu di sekitar akarnya (bidang x-s)
        nW = len(wi)
        ang_mean = np.mean([math.atan2(-(xt - xr), st - sr) for xr, sr, xt, st in _PRIM])
        for (i0, root), (xr, sr, xt, st) in zip(plist, _PRIM):
            ids = np.arange(i0, i0 + 3 * len(_PRIM_L)) - pi_[0] + nW
            a = math.atan2(-(xt - xr), st - sr)
            da = (spread - 1.0) * (a - ang_mean)
            P[ids] = _rot(P[ids], np.array([xr, sr, 0.0]), np.full(len(ids), da), (0, 1))
        s0 = np.concatenate([self.R[wi, 1], self.R[pi_, 1]])
        P[:, 1] *= squash
        w_tip = _ss(s0, S_TIP - 0.02, S_TIP + 0.05)
        w_hand = _ss(s0, S_WRIST - 0.022, S_WRIST + 0.018)
        w_root = _ss(s0, -0.010, 0.040)
        w_el = _ss(s0, -0.004, 0.030)
        r = math.radians
        P = _rot(P, np.array([0, S_TIP, 0.0]), w_tip * r(tbend), (1, 2))
        P = _rot(P, np.array([X_WRIST, 0, 0.0]), w_hand * r(-twist), (2, 0))
        P = _rot(P, np.array([0, S_WRIST, 0.0]), w_hand * r(hbend), (1, 2))
        P = _rot(P, np.array([X_WRIST, S_WRIST, 0.0]), w_hand * r(flex), (0, 1))
        P = _rot(P, np.array([X_SHOULDER, 0.0, 0.0]), w_root * r(sweep), (0, 1))
        P = _rot(P, np.array([0, 0, 0.0]), w_el * r(elev), (1, 2))
        out = np.stack([P[:, 0], side * (Y_HINGE + P[:, 1]), Z_HINGE + P[:, 2]], 1)
        return np.concatenate([wi, pi_]), out

    # ---- ekor
    def _tail_coords(self, spread_deg, pitch_deg):
        ids, out = [], []
        for i0, k in self.tail_feathers:
            n = 3 * len(_TAIL_L)
            P = self.R[i0:i0 + n].copy()
            a = math.radians((k - 5.5) / 5.5 * spread_deg / 2)
            # kipas: putar di sekitar sumbu Z melalui pangkal; cekung sedikit di tepi
            P = _rot(P, np.zeros(3), np.full(n, a), (0, 1))
            P[:, 2] += -0.0015 * abs(k - 5.5) / 5.5 * (-P[:, 0] / 0.1)
            P = _rot(P, np.zeros(3), np.full(n, math.radians(-pitch_deg)), (2, 0))
            ids.append(np.arange(i0, i0 + n)); out.append(P + TAIL_PIVOT)
        return np.concatenate(ids), np.concatenate(out)

    # ---- kaki
    def _leg_coords(self, down):
        """Kaki: lokal pinggul di 0, tungkai sepanjang -X. Terlipat ke belakang-bawah (10 derajat); turun hampir
        tegak dengan jari diputar ke depan."""
        ids, out = [], []
        th = math.radians(10.0 + (95.7 - 10.0) * down)          # putaran -X lokal di bidang x-z
        for side in (1, -1):
            P = self.legR[side].copy()
            if down > 0:
                toe = P[:, 0] < -0.0455
                P[toe] = _rot(P[toe], np.array([-0.045, 0.0, 0.0]), np.full(toe.sum(), math.radians(90.0 * down)), (0, 2))
            P = _rot(P, np.zeros(3), np.full(len(P), th), (0, 2))
            P += np.array([HIP[0], side * HIP[1], HIP[2]])
            ids.append(self.leg[side]); out.append(P)
        return np.concatenate(ids), np.concatenate(out)

    def coords(self, wing=PARAM_GLIDE, tail=0.0, legs=0.0, drop=0.0):
        """Posisi semua verteks: parameter sayap, bukaan ekor 0..1, kaki turun 0..1, badan turun (m)."""
        P = self.R.copy()
        for side in (1, -1):
            ids, Q = self._wing_coords(side, wing); P[ids] = Q
        sp = TAIL_SPREAD[0] + (TAIL_SPREAD[1] - TAIL_SPREAD[0]) * tail
        ids, Q = self._tail_coords(sp, 4.0 + 10.0 * tail); P[ids] = Q
        ids, Q = self._leg_coords(legs); P[ids] = Q
        P[:, 2] -= drop
        return P


_TPL = None


def template():
    global _TPL
    if _TPL is None:
        _TPL = Template()
    return _TPL


def shape_sets():
    """(nama, koordinat) dalam urutan kunci bentuk: Basis (luncur), kepak_0..7, tepuk, ekor_buka, kaki, duduk."""
    T = template()
    base = T.coords(PARAM_GLIDE)
    out = [('Basis', base)]
    for i, prm in enumerate(PARAM_POSES):
        out.append((f'kepak_{i}', T.coords(prm)))
    out.append(('tepuk', T.coords(PARAM_TEPUK)))
    out.append(('ekor_buka', T.coords(PARAM_GLIDE, tail=1.0)))
    out.append(('kaki', T.coords(PARAM_GLIDE, legs=1.0)))
    duduk = T.coords(PARAM_DUDUK, drop=BODY_DROP)
    kaki = T.coords(PARAM_GLIDE, legs=1.0)
    legs = np.concatenate([T.leg[1], T.leg[-1]])
    duduk[legs] = base[legs] - np.array([0, 0, BODY_DROP])       # kaki ditangani kunci `kaki`; turunkan saja
    out.append(('duduk', duduk))
    return out


# ---------------------------------------------------------------- bahan

def _material():
    """Bahan `pigeons_bulu`: masker dari atribut muka `pigeons_bagian` (0 badan, 1 sayap atas, 2 sayap bawah,
    3 primer, 4 ekor, 5 kaki), uv per bagian, dan properti objek `pigeons_ragam` / `pigeons_terang`."""
    import bpy
    name = 'pigeons_bulu'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree; N = nt.nodes; L = nt.links
    N.clear()
    out = N.new('ShaderNodeOutputMaterial')
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    L.new(bsdf.outputs[0], out.inputs['Surface'])

    def attr(nm, kind='GEOMETRY'):
        a = N.new('ShaderNodeAttribute'); a.attribute_name = nm; a.attribute_type = kind
        return a.outputs['Fac']

    def math_(op, a, b=None, clamp=False):
        n = N.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for k, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: L.new(v, n.inputs[k])
        return n.outputs[0]

    def ss(x, a, b):
        n = N.new('ShaderNodeMapRange'); n.interpolation_type = 'SMOOTHSTEP'; n.clamp = True
        L.new(x, n.inputs['Value']); n.inputs['From Min'].default_value = a; n.inputs['From Max'].default_value = b
        return n.outputs['Result']

    def band(x, a0, a1, b0, b1):
        return math_('MULTIPLY', ss(x, a0, a1), math_('SUBTRACT', 1.0, ss(x, b0, b1)))

    def srgb(c):
        return tuple(v ** 2.2 for v in c) + (1.0,)

    def mix(fac, A, B):
        n = N.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.clamp_factor = True
        if isinstance(fac, (int, float)): n.inputs['Factor'].default_value = fac
        else: L.new(fac, n.inputs['Factor'])
        for sock, v in ((n.inputs['A'], A), (n.inputs['B'], B)):
            if isinstance(v, tuple): sock.default_value = v
            else: L.new(v, sock)
        return n.outputs['Result']

    def mulc(A, f):
        n = N.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = 'MULTIPLY'; n.inputs['Factor'].default_value = 1.0
        L.new(A, n.inputs['A'])
        if isinstance(f, tuple): n.inputs['B'].default_value = f
        else:
            cmb = N.new('ShaderNodeCombineColor')
            for k in range(3): L.new(f, cmb.inputs[k])
            L.new(cmb.outputs[0], n.inputs['B'])
        return n.outputs['Result']

    part = attr('pigeons_bagian')
    rnd = attr('pigeons_acak')
    ragam = attr('pigeons_ragam', 'OBJECT')
    terang = attr('pigeons_terang', 'OBJECT')
    uvn = N.new('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'
    sep = N.new('ShaderNodeSeparateXYZ'); L.new(uvn.outputs['UV'], sep.inputs[0])
    u, v = sep.outputs['X'], sep.outputs['Y']
    geo = N.new('ShaderNodeNewGeometry')
    back = geo.outputs['Backfacing']
    lw = N.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
    facing = lw.outputs['Facing']

    def _cmp(k):
        n = N.new('ShaderNodeMath'); n.operation = 'COMPARE'
        L.new(part, n.inputs[0]); n.inputs[1].default_value = float(k); n.inputs[2].default_value = 0.5
        return n.outputs[0]

    noise = N.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 180.0; noise.inputs['Detail'].default_value = 3.0
    nz = noise.outputs['Fac']

    # --- badan: punggung abu-abu kebiruan, kepala dan leher lebih gelap, kilau leher hijau-ungu
    C_BACK = srgb((0.44, 0.46, 0.47)); C_HEAD = srgb((0.26, 0.28, 0.29)); C_BELLY = srgb((0.46, 0.48, 0.49))
    m_head = ss(u, 0.60, 0.72)
    m_neck = math_('MULTIPLY', math_('MULTIPLY', band(u, 0.54, 0.68, 0.76, 0.88), ss(v, 0.05, 0.50)), _cmp(0))
    body = mix(ss(v, 0.55, 0.85), C_BACK, C_BELLY)
    body = mix(m_head, body, C_HEAD)
    iri = mix(ss(facing, 0.2, 0.8), srgb((0.22, 0.37, 0.27)), srgb((0.37, 0.23, 0.39)))
    body = mix(math_('MULTIPLY', m_neck, 0.30), body, iri)
    rump = math_('MULTIPLY', band(u, 0.10, 0.16, 0.26, 0.32), math_('SUBTRACT', 1.0, ss(v, 0.12, 0.25)))
    body = mix(math_('MULTIPLY', rump, 0.45), body, srgb((0.68, 0.69, 0.71)))      # tungging pucat (samar)

    # --- sayap atas: penutup pucat, dua garis hitam, tangan gelap, tepi sekunder gelap, corak papan catur (ragam 1)
    C_COV = srgb((0.50, 0.52, 0.53)); C_HAND = srgb((0.32, 0.33, 0.35)); C_BAR = srgb((0.05, 0.05, 0.055))
    wing = mix(ss(u, 0.42, 0.62), C_COV, C_HAND)
    inner = math_('SUBTRACT', 1.0, ss(u, 0.36, 0.48))
    bar1 = math_('MULTIPLY', band(v, 0.52, 0.55, 0.61, 0.64), inner)
    bar2 = math_('MULTIPLY', band(v, 0.74, 0.77, 0.84, 0.87), inner)
    wing = mix(math_('MAXIMUM', bar1, bar2), wing, C_BAR)
    wing = mix(math_('MULTIPLY', ss(v, 0.90, 0.99), 0.15), wing, srgb((0.30, 0.31, 0.34)))
    vor = N.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 1.0
    mapv = N.new('ShaderNodeCombineXYZ'); L.new(math_('MULTIPLY', u, 22.0), mapv.inputs['X']); L.new(math_('MULTIPLY', v, 9.0), mapv.inputs['Y'])
    L.new(mapv.outputs[0], vor.inputs['Vector'])
    check = math_('MULTIPLY', ss(vor.outputs['Distance'], 0.52, 0.30),
                  math_('MULTIPLY', math_('SUBTRACT', 1.0, ss(v, 0.46, 0.52)), math_('SUBTRACT', 1.0, ss(u, 0.55, 0.65))))
    is_check = band(ragam, 0.5, 0.55, 1.45, 1.5)
    wing = mix(math_('MULTIPLY', check, math_('MULTIPLY', is_check, 0.85)), wing, srgb((0.12, 0.12, 0.14)))
    # --- sayap bawah pucat
    wlow = mix(ss(u, 0.55, 0.85), srgb((0.68, 0.69, 0.69)), srgb((0.47, 0.48, 0.49)))
    # --- primer: abu-abu gelap ke ujung hampir hitam; sisi bawah lebih terang
    prim = mix(ss(u, 0.25, 0.80), C_HAND, srgb((0.12, 0.12, 0.12)))
    prim = mix(back, prim, mix(ss(u, 0.5, 0.9), srgb((0.48, 0.49, 0.51)), srgb((0.27, 0.28, 0.30))))
    # --- ekor: abu-abu, pita hitam di ujung
    tail = mix(back, srgb((0.41, 0.43, 0.45)), srgb((0.49, 0.51, 0.52)))
    tail = mix(band(u, 0.70, 0.74, 0.955, 0.985), tail, C_BAR)
    tail = mix(ss(u, 0.975, 0.995), tail, srgb((0.30, 0.31, 0.33)))
    # --- kaki merah muda
    C_LEG = srgb((0.74, 0.46, 0.48))

    col = body
    col = mix(_cmp(1), col, wing)
    col = mix(_cmp(2), col, wlow)
    col = mix(_cmp(3), col, prim)
    col = mix(_cmp(4), col, tail)
    # variasi per bulu dan bintik halus
    var = math_('ADD', 0.93, math_('MULTIPLY', rnd, 0.14))
    var = math_('MULTIPLY', var, math_('ADD', 0.94, math_('MULTIPLY', nz, 0.12)))
    col = mulc(col, var)
    # ragam 2 = gelap (melanistik), terang per burung
    is_dark = ss(ragam, 1.5, 1.55)
    col = mix(math_('MULTIPLY', is_dark, 0.9), col, mulc(col, (0.22, 0.23, 0.24, 1.0)))
    col = mulc(col, terang)
    col = mix(_cmp(5), col, C_LEG)
    L.new(col, bsdf.inputs['Base Color'])

    rough = math_('ADD', 0.62, math_('MULTIPLY', m_neck, -0.22))
    L.new(rough, bsdf.inputs['Roughness'])
    for k, val in (('Specular IOR Level', 0.35), ('Sheen Weight', 0.35), ('Sheen Roughness', 0.45)):
        if k in bsdf.inputs: bsdf.inputs[k].default_value = val
    if 'Thin Film Thickness' in bsdf.inputs:              # kilau leher: lapisan tipis hanya di masker leher
        L.new(math_('MULTIPLY', m_neck, 420.0), bsdf.inputs['Thin Film Thickness'])
        bsdf.inputs['Thin Film IOR'].default_value = 1.5
    # tonjolan halus: bintik dan sisik bulu penutup
    bump = N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.06; bump.inputs['Distance'].default_value = 0.0005
    L.new(math_('ADD', nz, math_('MULTIPLY', vor.outputs['Distance'], 0.5)), bump.inputs['Height'])
    L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return mat


# ---------------------------------------------------------------- Blender

def _template_object(name='pigeons_templat'):
    """Mesh templat dengan semua kunci bentuk, uv, dan atribut muka."""
    import bpy
    T = template()
    sets = shape_sets()
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in sets[0][1]], [], [tuple(f) for f in T.F])
    me.update()
    uv = me.uv_layers.new(name='UVMap')
    lv = np.zeros(len(me.loops), int); me.loops.foreach_get('vertex_index', lv)
    uv.data.foreach_set('uv', T.UV[lv].astype(np.float32).ravel())
    for nm, vals in (('pigeons_bagian', T.part), ('pigeons_acak', T.rnd)):
        a = me.attributes.new(nm, 'FLOAT', 'FACE'); a.data.foreach_set('value', vals.astype(np.float32))
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    me.materials.append(_material())
    ob = bpy.data.objects.new(name, me)
    ob.shape_key_add(name='Basis', from_mix=False)
    for nm, co in sets[1:]:
        sk = ob.shape_key_add(name=nm, from_mix=False)
        sk.data.foreach_set('co', co.astype(np.float32).ravel())
        sk.value = 0.0                                  # Blender 5 memberi nilai awal 1,0
    return ob


def _morphs(n):
    """Ragam warna per burung (deterministik): 0 biasa (garis sayap), 1 papan catur, 2 gelap; terang 0,86-1,08."""
    rng = np.random.default_rng(SEED)
    r = rng.uniform(size=n)
    ragam = np.where(r < 0.66, 0.0, np.where(r < 0.88, 1.0, 2.0))
    return ragam, rng.uniform(0.86, 1.08, n)


def _smooth(x, n=5):
    if len(x) < n:
        return x
    return np.convolve(np.pad(x, n // 2, mode='edge'), np.ones(n) / n, mode='valid')


def extra_keys(b):
    """Nilai per bingkai kunci tambahan untuk satu burung dari gb.plan(): tepuk, ekor_buka, kaki, duduk, dan nilai kepak.
    Pose (b['pose']) tidak diubah; `tepuk` hanya menggantikan tampilan kepak_0 selama jendela lepas landas, dan burung
    yang masih di tanah tampil duduk (sayap terlipat) apa pun indeks kepaknya (hanya kawanan Pagi, di bawah bingkai)."""
    t = b['k'] / FPS; t_rel = t - b['t0']
    pose = b['pose']; sp = b['speed']
    # duduk = masih di tanah (kawanan dengan `ground`; kotak abu-abu menjepit z di ground + 0,12). Goyangan formasi
    # membuat laju burung yang duduk berkedip di sekitar 1 m/s, jadi tanah dipakai, bukan laju.
    ground = gb.FLIGHTS[b['flock']].get('ground')
    sit = (b['P'][:, 2] < ground + 0.12 + 0.03) if ground is not None else np.zeros(len(t), bool)
    tko = (t_rel < b['takeoff']) & ~sit
    kepak = np.stack([(pose == i).astype(float) for i in range(len(POSES))], 1)
    tepuk = (tko & (pose == 0)).astype(float)
    kepak[:, 0] *= (1.0 - tepuk)
    kepak[sit] = 0.0                                   # burung di tanah tampil terlipat, bukan mengepak
    bank = np.abs(b['rot'][:, 0])
    vz = np.gradient(b['P'][:, 2], 1.0 / FPS)
    tail = np.maximum.reduce([np.clip(bank / math.radians(28.0), 0, 1),
                              0.75 * tko, 0.5 * ((pose == -1) & (vz < -0.5)), np.clip((6.0 - sp) / 5.0, 0, 1)])
    tail = np.where(sit, 0.15, _smooth(tail, 5))
    # kaki turun saat duduk, terangkat dalam ±0,3 dtk setelah lepas landas
    since = np.full(len(t), 99.0); last = None
    for i in range(len(t)):
        if sit[i]: last = t[i]
        if last is not None: since[i] = t[i] - last
    legs = np.where(sit, 1.0, np.clip(1.0 - since / 0.3, 0, 1))
    duduk = sit.astype(float)
    return kepak, dict(tepuk=tepuk, ekor_buka=np.clip(tail, 0, 1), kaki=legs, duduk=duduk)


def build(scene):
    import time
    import bpy
    from lib import era, geo
    t_start = time.time()
    coll = geo.coll(NAME)
    tpl = _template_object()
    birds = gb.plan()
    ragam, terang = _morphs(len(birds))
    names = [kb.name for kb in tpl.data.shape_keys.key_blocks][1:]
    for bi, b in enumerate(birds):
        me = tpl.data.copy(); me.name = b['name']
        if me.shape_keys is None:                       # salinan mesh harus membawa kunci bentuknya sendiri
            raise RuntimeError('salinan mesh merpati tanpa kunci bentuk')
        ob = bpy.data.objects.new(b['name'], me); coll.objects.link(ob)
        ob.rotation_mode = 'XYZ'
        fr = (b['k'] + 1).astype(float)        # bingkai Blender = k + 1
        ob.location = b['P'][0]; ob.keyframe_insert('location', frame=fr[0])
        ob.rotation_euler = b['rot'][0]; ob.keyframe_insert('rotation_euler', frame=fr[0])
        for fc in era._fcurves(ob.animation_data.action):
            if fc.data_path == 'location': gb._set_curve(fc, fr, b['P'][:, fc.array_index])
            elif fc.data_path == 'rotation_euler': gb._set_curve(fc, fr, b['rot'][:, fc.array_index])
        kepak, extra = extra_keys(b)
        vals = {f'kepak_{i}': kepak[:, i] for i in range(len(POSES))}; vals.update(extra)
        keys = me.shape_keys
        for nm in names:
            kb = keys.key_blocks[nm]; kb.value = 0.0; kb.keyframe_insert('value', frame=fr[0])
        for fc in era._fcurves(keys.animation_data.action):
            mm = re.search(r"key_blocks\[[\"'](.+?)[\"']\]", fc.data_path)
            if mm and mm.group(1) in vals:
                gb._set_curve(fc, fr, vals[mm.group(1)], KEPAK_INTERP)
        # tumbuh/susut 0,3 dtk di tepi jendela, sama seperti kotak abu-abu
        sk = [(b['t0'], 0.02), (b['t0'] + gb.RAMP, 1.0)] + ([(b['t1'] - gb.RAMP, 1.0), (b['t1'], 0.02)] if b['t1'] < 80.0 else [])
        for tt, v in sk:
            ob.scale = (v, v, v); ob.keyframe_insert('scale', frame=era.frame(tt))
        era.span(ob, t_in=b['t0'], t_out=b['t1'] if b['t1'] < 80.0 else None, mode_in='pop', mode_out='pop')
        ob['kawanan'] = b['flock']; ob['jeda'] = b['lag']
        ob['pigeons_ragam'] = float(ragam[bi]); ob['pigeons_terang'] = float(terang[bi])
    bpy.data.objects.remove(tpl)
    coll['atlas'] = 'merpati'
    ntri = sum(len(p.vertices) - 2 for p in bpy.data.meshes[birds[0]['name']].polygons)
    print(f'[pigeons] {len(birds)} ekor, {len({b["flock"] for b in birds})} kawanan, {ntri} segitiga/ekor, '
          f'{time.time() - t_start:.1f} dtk', flush=True)
