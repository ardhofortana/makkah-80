"""Pustaka figur jamaah (tahap 5): varian busana per zaman, kepala polos, hiasan kepala, barang bawaan, LOD, bahan.

Isi:
    - badan, tangan, telapak, dan KAIN HASIL SIMULASI datang dari detail/figures_cloth.py (RESEP; satu bake npz per resep di
      cache/bake/crowd/, dibuat otomatis oleh proses anak bila belum ada),
    - VARIAN: satu baris per busana lengkap = resep + bahan tiap lapis + hiasan kepala + barang + bobot per zaman
      (indeks zaman = greybox.crowd.ZAMAN: 0 abad ke-7, 1 abad ke-8..16, 2 Utsmani/1880, 3 1950-an..70-an, 4 kini),
    - satu mesh per (varian, LOD) dengan topologi tetap; posisi tiap pose = atribut titik 'pNN' (FLOAT_VECTOR). Tiap pose satu
      objek dengan modifier 'crowd_pose' (Named Attribute -> Set Position), jadi pustaka 32 varian tetap kecil di .blend.

Pose: 0..NW-1 siklus langkah panjang, NW..2NW-1 langkah pendek, 2NW.. pose diam (santai, bersedekap, berdoa, bertumpu).
LOD (jarak setara lensa 35 mm, lihat detail/crowd.py): 0 penuh, 1 +-2.200, 2 +-520, 3 +-120 segitiga; pose jalan yang
disimpan per LOD tiap 1, 2, 3, 6 langkah (LANGKAH_LOD). LOD0 hanya untuk varian yang bisa dekat kamera (zaman 0-1).

Aturan isi (mutlak): semua kepala lewat kepala_polos(): elips halus tanpa mata, hidung, mulut, telinga. Rambut hanya
bayangan warna halus di tempurung kepala; tidak ada janggut.
Sumbu lokal: +X arah hadap, +Y kiri, +Z atas, asal di tanah di bawah panggul; tinggi model 1,70 m.
"""
import hashlib, json, math, os, time
import numpy as np
import bpy
from detail import figures_cloth as FK

H_MODEL = 1.70
NW, NI = FK.NW, FK.NI
NP = 2 * NW + NI
LIB_NAME = 'crowd_figur_lib'
NLOD = 4
LANGKAH_LOD = (1, 2, 3, 6)                                 # pose jalan yang disimpan: tiap n pose
NPL = tuple(2 * (NW // n) + NI for n in LANGKAH_LOD)       # pose per LOD
ANGGARAN = {1: dict(kain=1500, kulit=300, kepala=150, hias=190, barang=190), 2: dict(kain=330, kulit=84, kepala=48, hias=44, barang=50),
            3: dict(kain=76, kulit=26, kepala=16, hias=12, barang=14)}         # segitiga per kelompok

V7 = ('leher', 'lengan', 'betis')
VARIAN = [
    # nama, resep, bahan per lapis kain, hiasan, barang; tampak = kulit badan yang terlihat; b = {zaman: (bobot putih, campuran, gelap)}
    dict(nama='ihram', resep='ihram', kain=('ihram', 'ihram'), hias='rambut', tampak=('dada',) + V7, b={0: (16, 0, 0), 1: (16, 0, 0), 2: (20, 0, 0), 3: (20, 0, 0), 4: (20, 0, 0)}),
    dict(nama='ihram_pegang', resep='ihram_pegang', kain=('ihram2', 'ihram2'), hias='rambut', tampak=('dada',) + V7, b={0: (12, 0, 0), 1: (12, 0, 0), 2: (12, 0, 0), 3: (10, 0, 0), 4: (10, 0, 0)}),
    dict(nama='ihram_idtiba', resep='ihram_idt', kain=('ihram', 'ihram'), hias='rambut', tampak=('dada', 'lenganR') + V7, tawaf=True, b={0: (22, 0, 0), 1: (22, 0, 0), 2: (22, 0, 0), 3: (22, 0, 0), 4: (22, 0, 0)}),
    dict(nama='ihram_idtiba2', resep='ihram_idt2', kain=('ihram2', 'ihram'), hias='rambut', tampak=('dada', 'lenganR') + V7, tawaf=True, b={0: (14, 0, 0), 1: (14, 0, 0), 2: (12, 0, 0), 3: (12, 0, 0), 4: (12, 0, 0)}),
    dict(nama='ihram_tongkat', resep='ihram_tongkat', kain=('ihram2', 'ihram2'), hias='rambut', barang='tongkat', tampak=('dada', 'lenganR') + V7, b={0: (4, 0, 0), 1: (4, 0, 0), 2: (3, 0, 0), 3: (1, 0, 0)}),
    dict(nama='wanita_putih', resep='w_khimar', kain=('linen', 'putih'), tampak=V7, b={0: (16, 0, 0), 1: (16, 0, 0), 2: (12, 0, 0), 3: (8, 0, 0), 4: (5, 0, 0)}),
    dict(nama='wanita_jalan', resep='w_ayun', kain=('putih', 'linen'), tampak=V7, b={0: (14, 0, 0), 1: (14, 0, 0), 2: (12, 0, 0), 3: (12, 0, 0), 4: (10, 0, 0)}),
    dict(nama='wanita_wol', resep='w_khimar', kain=('campuran', 'wol'), tampak=V7, b={0: (0, 20, 0), 1: (0, 18, 0), 2: (0, 8, 0)}),
    dict(nama='wanita_gelap', resep='w_ayun', kain=('gelap', 'gelap'), tampak=V7, b={0: (0, 0, 26), 1: (0, 0, 28), 2: (0, 0, 24), 3: (0, 0, 14), 4: (0, 0, 10)}),
    dict(nama='wanita_jilbab', resep='w_jilbab', kain=('gelap',), tangan=False, tampak=('leher', 'betis'), b={0: (0, 0, 24), 1: (0, 0, 28), 2: (0, 0, 44), 3: (0, 0, 14)}),
    dict(nama='wanita_bungkus', resep='w_bungkus', kain=('linen', 'campuran'), barang='bungkus', tampak=V7, b={0: (0, 12, 0), 1: (0, 11, 0), 2: (0, 7, 0)}),
    dict(nama='qamis_sorban', resep='gamis', kain=('linen',), hias='sorban', tampak=V7, b={0: (0, 15, 0), 1: (0, 16, 0), 2: (0, 7, 0)}),
    dict(nama='aba_wol', resep='aba', kain=('linen', 'campuran'), hias='sorban', tampak=V7, b={0: (0, 17, 0), 1: (0, 18, 0), 2: (0, 7, 0)}),
    dict(nama='aba_gelap', resep='aba', kain=('wol', 'gelap'), hias='sorban', tampak=V7, b={0: (0, 0, 34), 1: (0, 0, 30), 2: (0, 0, 14), 3: (0, 0, 7), 4: (0, 0, 2)}),
    dict(nama='aba_tongkat', resep='aba_tongkat', kain=('linen', 'wol'), hias='sorban', barang='tongkat', tampak=V7, b={0: (0, 6, 0), 1: (0, 5, 0), 2: (0, 3, 0)}),
    dict(nama='qamis_bungkus', resep='gamis_bungkus', kain=('campuran',), hias='sorban', barang='bungkus', tampak=V7, b={0: (0, 9, 0), 1: (0, 8, 0), 2: (0, 4, 0)}),
    dict(nama='qamis_air', resep='gamis_air', kain=('linen',), hias='sorban', barang='kantong_air', tampak=V7, b={0: (0, 5, 0), 1: (0, 5, 0), 2: (0, 3, 0)}),
    # Utsmani dan 1880
    dict(nama='jubah_fez', resep='aba', kain=('putih', 'kaftan'), hias='fez', tampak=V7, b={2: (0, 18, 0)}),
    dict(nama='jubah_sorban', resep='aba', kain=('kaftan', 'kaftan2'), hias='sorban', tampak=V7, b={1: (0, 4, 0), 2: (0, 12, 0)}),
    dict(nama='burnus', resep='burnus', kain=('linen', 'burnus'), tampak=V7, b={2: (2, 14, 0), 3: (0, 4, 0)}),
    dict(nama='sarung', resep='sarung', kain=('sarung', 'putih'), hias='kopiah', tampak=V7, b={2: (0, 15, 0), 3: (0, 22, 0), 4: (0, 14, 0)}),
    dict(nama='mukena', resep='w_mukena', kain=('sarung', 'putih'), tampak=V7, b={2: (4, 8, 0), 3: (8, 12, 0), 4: (12, 6, 0)}),
    # 1950-an sampai 1970-an
    dict(nama='thobe_ghutra', resep='ghutra', kain=('thobe', 'ghutra'), hias='agal', tampak=V7, b={3: (0, 34, 0), 4: (0, 12, 0)}),
    dict(nama='abaya', resep='w_abaya', kain=('abaya', 'abaya'), tampak=V7, b={3: (0, 0, 60), 4: (0, 0, 62)}),
    dict(nama='thobe_payung', resep='gamis_payung', kain=('thobe',), hias='kopiah_putih', barang='payung_hitam', tampak=V7, malam='thobe', b={3: (0, 6, 0)}),
    dict(nama='kurta', resep='kurta', kain=('kurta',), hias='kopiah_putih', barang='celana', tampak=V7, b={2: (0, 5, 0), 3: (0, 14, 0), 4: (0, 18, 0)}),
    # kini
    dict(nama='thobe', resep='gamis', kain=('thobe',), hias='kopiah_putih', tampak=V7, b={3: (0, 8, 0), 4: (0, 12, 0)}),
    dict(nama='abaya_putih', resep='w_abaya', kain=('thobe', 'putih'), tampak=V7, b={4: (12, 0, 0)}),
    dict(nama='abaya_warna', resep='w_ayun', kain=('kini', 'kini2'), tampak=V7, b={3: (0, 8, 0), 4: (0, 24, 0)}),
    dict(nama='abaya_payung', resep='w_payung', kain=('abaya', 'kini2'), barang='payung', tampak=V7, malam='abaya', b={4: (0, 10, 20)}),
    dict(nama='ihram_payung', resep='ihram_payung', kain=('ihram', 'ihram'), hias='rambut', barang='payung', tampak=('dada', 'lenganR') + V7, malam='ihram_idtiba', b={4: (14, 0, 0)}),
    dict(nama='kursi_roda', resep='dorong', kain=('kurta',), hias='kopiah_putih', barang='kursi_roda', tampak=V7, b={}),
]
NV = len(VARIAN)
NAMA = [v['nama'] for v in VARIAN]
WANITA = np.array([FK.RESEP[v['resep']]['wanita'] for v in VARIAN])
MALAM = np.array([NAMA.index(v['malam']) if 'malam' in v else i for i, v in enumerate(VARIAN)])      # pengganti sesudah payung dilipat
LOD0 = np.array([bool({0, 1} & set(v['b'])) for v in VARIAN])                                         # punya LOD0 (bisa dekat kamera)
SIMETRIS = np.array([v['resep'] not in ('ihram_idt', 'ihram_idt2', 'ihram_tongkat', 'ihram_payung') for v in VARIAN])      # boleh dicerminkan (idtiba' selalu bahu kanan)
HEIGHT = {False: (1.69, 0.075), True: (1.57, 0.070)}     # BRIEF 8: pria N(169; 7,5), wanita N(157; 7) cm
KURSI = 0.02                                              # bagian kursi roda di lingkar luar (zaman kini)


def pilih_varian(cloth, zaman, mode, r, rng):
    """Varian per titik dari kelas kain greybox (0 putih, 1 campuran, 2 gelap), zaman busana, dan mode (0 = tawaf). Varian
    idtiba' (bahu kanan terbuka) hanya untuk tawaf; kursi roda hanya di lingkar terluar tawaf zaman kini."""
    n = len(cloth); u = rng.random(n); u2 = rng.random(n); v = np.zeros(n, int); taw = np.asarray(mode) < 0.5; zaman = np.asarray(zaman, int); cloth = np.asarray(cloth, int)
    for z in range(5):
        for c in range(3):
            for tw in (False, True):
                m = (zaman == z) & (cloth == c) & (taw == tw)
                if not m.any(): continue
                w = np.array([x['b'].get(z, (0, 0, 0))[c] * (tw or not x.get('tawaf')) for x in VARIAN], float)
                v[m] = np.searchsorted(np.cumsum(w) / w.sum(), u[m], side='right').clip(0, NV - 1)
    m = taw & (zaman == 4)
    if m.any():
        luar = m & (np.asarray(r) > np.quantile(np.asarray(r)[m], 0.86)); v[luar & (u2 < KURSI / 0.14)] = NAMA.index('kursi_roda')
    return v


def tinggi(v, rng):
    """Tinggi badan (m) per figur menurut jenis kelamin varian, dipotong +-2 simpangan baku."""
    w = WANITA[np.asarray(v, int)]; z = np.clip(rng.standard_normal(len(w)), -2, 2)
    return np.where(w, HEIGHT[True][0] + HEIGHT[True][1] * z, HEIGHT[False][0] + HEIGHT[False][1] * z)


# ---------------------------------------------------------------- kepala polos (SATU-SATUNYA pembuat kepala)

def kepala_polos(wanita, nl=20, nb=32):
    """Kepala halus pada posisi rehat: elips telur (dagu menyempit, belakang tengkorak penuh), tanpa mata, hidung, mulut, atau
    telinga. Mengembalikan (V, F, rambut) dengan rambut = bobot halus 0..1 tempurung berambut (hanya warna, bukan bentuk)."""
    c, r = (np.array(q) for q in FK.BODY[wanita]['head']); lat = np.linspace(0, math.pi, nl + 1)[1:-1]; phi = np.linspace(0, 2 * math.pi, nb, endpoint=False)
    LA, PH = np.meshgrid(lat, phi, indexing='ij'); zn = np.cos(LA); s = np.where(zn > 0, (1 - np.abs(zn) ** 2.5) ** (1 / 2.3), np.sqrt(np.clip(1 - zn ** 2, 0, 1)))
    x, y = s * np.cos(PH), s * np.sin(PH); dn = np.clip(-zn - 0.05, 0, None); tp = 1 - 0.26 * dn ** 1.3
    x = x * np.where(x < 0, 1.06 - 0.16 * dn, 0.95) * tp; y = y * tp * (1 - 0.05 * np.clip(x, 0, 1))
    V = np.stack([x * r[0], y * r[1], zn * r[2]], -1).reshape(-1, 3); nr = len(lat)
    F = [(i * nb + j, (i + 1) * nb + j, (i + 1) * nb + (j + 1) % nb, i * nb + (j + 1) % nb) for i in range(nr - 1) for j in range(nb)]
    V = np.vstack([V, [0, 0, r[2]], [-0.004, 0, -r[2]]]); a, b = len(V) - 2, len(V) - 1; t = (nr - 1) * nb
    F += [(a, j, (j + 1) % nb) for j in range(nb)] + [(b, t + (j + 1) % nb, t + j) for j in range(nb)]
    q = V / r; g = np.where(q[:, 0] > 0.0, 0.46 + 0.10 * np.clip(q[:, 0], 0, 1), 0.46 - 1.05 * np.clip(-q[:, 0] - 0.05, 0, 0.9))      # garis batas: dahi tinggi, tengkuk rendah
    h = np.clip((q[:, 2] - g) / 0.16 + 0.5, 0, 1); return V + c, F, h * h * (3 - 2 * h)


def kepala_kolider(wanita):
    V, F, _ = kepala_polos(wanita, 12, 20); return V, F


# ---------------------------------------------------------------- bentuk bantu

def _catmull(pts, n=4):
    pts = [np.asarray(p, float) for p in pts]
    if len(pts) < 3: return np.array(pts)
    P = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]; out = []
    for i in range(1, len(P) - 2):
        for k in range(n):
            t = k / n; p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.array(out + [pts[-1]])


def _tabung(pts, r, M=8, n=1):
    C = _catmull(pts, n) if n > 1 else np.asarray(pts, float)
    return FK._anggota(C, np.interp(np.linspace(0, 1, len(C)), np.linspace(0, 1, np.size(r)), np.atleast_1d(r)) if np.size(r) > 1 else np.full(len(C), float(r)), M=M)


def _cincin(c, u, v, R, r, n=24, M=6, gel=None):
    """Torus: pusat c, sumbu bidang u dan v (panjang = jari-jari), penampang r (dalam bidang, tegak)."""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False); b = np.linspace(0, 2 * math.pi, M, endpoint=False); u, v, c = (np.asarray(q, float) for q in (u, v, c)); w = FK._n(np.cross(u, v)); V = []
    for q in a:
        p = u * math.cos(q) + v * math.sin(q); d = FK._n(p); rr = 1.0 if gel is None else gel(q); V.append(c + p * R + r[0] * rr * np.cos(b)[:, None] * d + r[1] * np.sin(b)[:, None] * w)
    V = np.concatenate(V); F = [(i * M + j, ((i + 1) % n) * M + j, ((i + 1) % n) * M + (j + 1) % M, i * M + (j + 1) % M) for i in range(n) for j in range(M)]
    return V, F


def _gab(ls):
    V, F, n = [], [], 0
    for v, f in ls:
        V.append(np.asarray(v, float)); F += [tuple(int(i) + n for i in q) for q in f]; n += len(v)
    return np.concatenate(V), F


def _kubah(c, r, z0, nl=8, nb=24, p=2.0):
    """Kubah menutup kepala dari tinggi relatif z0 (x r) ke puncak."""
    a = np.linspace(0, 2 * math.pi, nb, endpoint=False); R = []
    for t in np.linspace(0, 1, nl)[:-1]:
        z = z0 + (1 - z0) * math.sin(t * math.pi / 2); s = (max(1 - abs(max(z, 0)) ** p, 0.0)) ** (1 / p); R.append(np.stack([c[0] + r[0] * s * np.cos(a), c[1] + r[1] * s * np.sin(a), np.full(nb, c[2] + r[2] * z)], -1))
    v, f = FK._loft(np.array(R), tutup=False); v = np.vstack([v, c + np.array([0, 0, r[2]])]); k = len(v) - 1; b = (len(R) - 1) * nb
    return v, f + [(k, b + j, b + (j + 1) % nb) for j in range(nb)]


# ---------------------------------------------------------------- hiasan kepala (posisi rehat, ikut tulang kepala)

def hiasan(jenis, wanita):
    """[(V, F, bahan)] di posisi rehat kepala."""
    c, r = (np.array(q) for q in FK.BODY[wanita]['head']); out = []
    if jenis == 'sorban':                                  # lilitan: tujuh putaran miring berselang-seling di atas kubah kain
        L = [_kubah(c + np.array([-0.004, 0, 0.004]), r + np.array([0.020, 0.018, 0.020]), 0.18, 7, 26, 2.3)]
        for k, (z, mr, lb, tb, g) in enumerate([(0.036, 10, 0.021, 0.020, 0.0), (0.048, -13, 0.024, 0.019, 0.004), (0.060, 17, 0.024, 0.018, 0.006), (0.072, -8, 0.026, 0.018, 0.002), (0.084, 12, 0.022, 0.017, -0.010), (0.094, -15, 0.018, 0.016, -0.026), (0.102, 5, 0.015, 0.015, -0.040)]):
            m = math.radians(mr); u = np.array([math.cos(0.12) * (r[0] + g + 0.012), 0, math.sin(0.12) * 0.09]); v = np.array([0, math.cos(m) * (r[1] + g + 0.014), math.sin(m) * (r[1] + g)])
            L.append(_cincin(c + np.array([-0.004, 0, z]), u, v, 1.0, (tb, lb), 30, 7, gel=lambda q, k=k: 1 + 0.16 * math.sin(3 * q + 1.7 * k) + 0.10 * math.sin(7 * q + k)))
        out.append(_gab(L) + ('sorban',))
    elif jenis == 'fez':
        a = np.linspace(0, 2 * math.pi, 26, endpoint=False); z0 = c[2] + 0.040; R = [np.stack([c[0] - 0.006 + (r[0] * f) * np.cos(a), (r[1] * f) * np.sin(a), z0 + dz + 0.012 * np.cos(a) * (1 - k / 4)], -1) for k, (f, dz) in enumerate([(1.035, 0), (1.02, 0.045), (0.95, 0.105), (0.92, 0.112), (0.55, 0.116)])]
        out.append(FK._loft(np.array(R)) + ('fez',)); p = np.array([c[0] - 0.006, 0, z0 + 0.117])
        out.append(_tabung([p, p + [-0.05, 0.03, 0.003], p + [-0.090, 0.050, -0.03], p + [-0.094, 0.052, -0.085]], [0.004, 0.004, 0.006, 0.010], 5, 3) + ('hitam',))
    elif jenis in ('kopiah', 'kopiah_putih'):
        a = np.linspace(0, 2 * math.pi, 26, endpoint=False); t = 0.095 if jenis == 'kopiah' else 0.070; z0 = c[2] + 0.042
        R = [np.stack([c[0] - 0.006 + r[0] * f * np.cos(a), r[1] * f * np.sin(a), z0 + dz + 0.010 * np.cos(a)], -1) for f, dz in ([(1.04, 0), (1.03, t * 0.6), (0.99, t * 0.97), (0.90, t), (0.5, t * 0.97)] if jenis == 'kopiah' else [(1.03, 0), (1.01, t * 0.5), (0.90, t * 0.88), (0.6, t * 1.06), (0.25, t * 1.12)])]
        out.append(FK._loft(np.array(R)) + ('hitam' if jenis == 'kopiah' else 'thobe',))
    elif jenis == 'agal':
        L = [_cincin(c + np.array([-0.012, 0, z]), [r[0] + 0.020, 0, -0.010], [0, r[1] + 0.020, 0], 1.0, (0.0075, 0.0075), 28, 6) for z in (0.058, 0.073)]
        out.append(_gab(L) + ('hitam',))
    return out


# ---------------------------------------------------------------- barang bawaan (posisi pose)

def _payung(P0, puncak, R=0.54):
    """Payung terbuka: gagang dari tangan ke puncak, kanopi 8 rusuk melengkung."""
    d = FK._n(puncak - P0); e1 = FK._n(np.cross(d, [0, 1, 0])); e2 = np.cross(d, e1); V = [puncak]; F = []; n = 5; M = 16
    for i in range(1, n + 1):
        t = i / n
        for j in range(M):
            a = 2 * math.pi * j / M; k = 1.0 if j % 2 == 0 else 1 - 0.075 * t; q = math.radians(62) * t
            V.append(puncak + (e1 * math.cos(a) + e2 * math.sin(a)) * R * k * math.sin(q) / math.sin(math.radians(62)) - d * (R * 0.60 * (1 - math.cos(q)) + (0.012 * t if j % 2 else 0)))
    F += [(0, 1 + j, 1 + (j + 1) % M) for j in range(M)] + [(1 + i * M + j, 1 + (i + 1) * M + j, 1 + (i + 1) * M + (j + 1) % M, 1 + i * M + (j + 1) % M) for i in range(n - 1) for j in range(M)]
    return (np.array(V), F), _tabung([P0 - d * 0.10, P0, puncak + d * 0.05], [0.009, 0.006, 0.005], 6)


def barang(jenis, wanita, gaya, pi):
    """[(V, F, bahan)] barang pada pose pi (topologi sama di semua pose)."""
    par = FK.param_pose(pi, wanita, gaya); T = FK.tulang(par, wanita); K = FK._kerangka(par, FK.BODY[wanita]); kd, u = FK.pose_list()[pi]; out = []
    dada = lambda v: FK.kulit(v, FK._bobot_satu(len(v), 'dada'), T); gen = lambda s: K['tangan' + s][0] + K['tangan' + s][2] * 0.075
    if jenis == 'tongkat':                                  # ujung menapak bersama kaki kiri, diam terhadap tanah selama tumpu
        h = gen('R'); g = FK.GAIT.get(kd); bx, bz = h[0] + 0.10, 0.0
        if g:
            Lc = 2 * g['step']; q = (u + 0.5) % 1.0; be = 0.66
            if q < be: bx = h[0] + Lc * be * 0.5 - Lc * q
            else: s = FK._ss((q - be) / (1 - be)); bx = h[0] - Lc * be * 0.5 + Lc * be * s; bz = 0.07 * math.sin(math.pi * s)
        b = np.array([bx, h[1] - 0.05, bz]); d = FK._n(h - b); out.append(_tabung([b, b + d * 0.5, h, h + d * 0.26], [0.011, 0.013, 0.014, 0.016], 7, 3) + ('kayu',))
    elif jenis == 'bungkus':
        rg = np.random.default_rng(4); a = np.linspace(0, 2 * math.pi, 16, endpoint=False); R = []
        for t in np.linspace(-0.97, 0.97, 9): s = (1 - abs(t) ** 2.6) ** (1 / 2.2); R.append(np.stack([t * 0.165 + 0 * a, 0.095 * s * np.cos(a) * (1 + 0.06 * np.sin(3 * a + 4 * t)), 0.110 * s * np.sin(a) * (1 + 0.07 * np.sin(2 * a - 5 * t))], -1))
        v, f = FK._loft(np.array(R)); v2, f2 = _tabung([(0.03, 0.02, 0.105), (0.05, 0.04, 0.145), (0.10, 0.05, 0.150)], [0.022, 0.026, 0.006], 6, 2); v, f = _gab([(v, f), (v2, f2)])
        v = v @ FK._ry(0.18).T + np.array([0.045, 0.262 if not wanita else 0.240, 1.115 if not wanita else 1.09]); out.append((dada(v), f, 'bungkusan'))
    elif jenis == 'kantong_air':                            # kirbat kulit di punggung, tali lewat bahu kanan ke tangan
        a = np.linspace(0, 2 * math.pi, 14, endpoint=False); R = []
        for t, s in ((0.0, 0.25), (0.05, 0.62), (0.16, 0.95), (0.30, 1.0), (0.42, 0.80), (0.50, 0.42), (0.55, 0.26), (0.60, 0.30)): R.append(np.stack([0.085 * s * np.cos(a) - 0.02 * math.sin(t * 5), 0.150 * s * np.sin(a) * (1 + 0.05 * np.cos(2 * a)), np.full(14, t)], -1))
        v, f = FK._loft(np.array(R)); v = v @ FK._rx(0.38).T + np.array([-0.225, 0.075, 0.93]); out.append((dada(v), f, 'kulit_kambing'))
        q = dada(np.array([(-0.17, -0.02, 1.49), (-0.10, -0.085, 1.500), (-0.01, -0.100, 1.492), (0.075, -0.100, 1.425)])); out.append(_tabung(list(q) + [gen('R')], 0.008, 5, 3) + ('sandal',))
    elif jenis in ('payung', 'payung_hitam'):
        h = gen('R'); (v, f), (v2, f2) = _payung(h, np.array([0.05, -0.03, 2.13 if not wanita else 2.09])); out += [(v, f, 'payung' if jenis == 'payung' else 'hitam'), (v2, f2, 'logam')]
    if jenis in ('celana', 'kursi_roda'): out += [celana(wanita, T, K, 'celana')]
    if jenis == 'kursi_roda': out += _kursi_roda()
    return out


def celana(wanita, T, K, bahan_):
    """Celana longgar: dua tabung per tungkai dengan bobot paha/betis."""
    K0 = FK._kerangka(FK.param_rehat(wanita), FK.BODY[wanita]); L = []
    for s in 'RL':
        hp, kn, an = K0['paha' + s][0], K0['betis' + s][0], K0['kaki' + s][0]; P = [hp + (kn - hp) * t for t in (0.45, 0.65, 0.85)] + [kn + (an - kn) * t for t in (0.0, 0.2, 0.4, 0.6, 0.8, 0.97)]
        v, f = FK._anggota(np.array(P), [0.088, 0.086, 0.082, 0.080, 0.080, 0.078, 0.076, 0.075, 0.074], M=14)
        d = FK._n(an - hp); t = np.clip((v - kn) @ d / 0.10 + 0.5, 0, 1); W = np.zeros((len(v), len(FK.TULANG))); W[:, FK.TULANG.index('paha' + s)] = 1 - t; W[:, FK.TULANG.index('betis' + s)] = t
        n = v - kn - ((v - kn) @ d)[:, None] * d; v = v + n * (0.10 * np.sin(5 * np.arctan2(n[:, 1], n[:, 0]) + 9 * v[:, 2]))[:, None]; L.append((FK.kulit(v, W, T), f))
    return _gab(L) + (bahan_,)


_KURSI = None
X_KURSI = 0.80


def _kursi_roda():
    """Kursi roda dorong di depan pendorong dan orang yang duduk di atasnya (berihram, kepala polos). Statis di semua pose."""
    global _KURSI
    if _KURSI is not None: return _KURSI
    out = []; g, w = FK.RESEP['duduk']['gaya'], False; par = FK.param_duduk(w, g); T = FK.tulang(par, w); K = FK._kerangka(par, FK.BODY[w]); o = np.array([X_KURSI, 0, -FK.TURUN_DUDUK])
    M, H = [], []
    for sg in (-1, 1):
        y = sg * 0.285
        H.append(_cincin((-0.06, y, 0.305), (1, 0, 0), (0, 0, 1), 0.285, (0.017, 0.015), 24, 6)); H.append(_cincin((0.42, sg * 0.25, 0.09), (1, 0, 0), (0, 0, 1), 0.075, (0.016, 0.014), 12, 5))
        M.append(_tabung([(-0.40, sg * 0.21, 1.00), (-0.27, sg * 0.23, 0.99), (-0.22, sg * 0.24, 0.85), (-0.20, sg * 0.24, 0.47), (0.24, sg * 0.24, 0.45), (0.40, sg * 0.20, 0.20), (0.44, sg * 0.18, 0.11)], 0.012, 6, 2))
        M.append(_tabung([(-0.20, sg * 0.25, 0.70), (0.18, sg * 0.25, 0.70), (0.22, sg * 0.25, 0.46)], 0.011, 5, 2)); M.append(_tabung([(-0.06, y, 0.305), (-0.06, sg * 0.23, 0.305), (-0.20, sg * 0.23, 0.47)], 0.010, 5)); M.append(_tabung([(0.42, sg * 0.25, 0.09), (0.40, sg * 0.24, 0.45)], 0.010, 5))
        for a in np.linspace(0, math.pi, 4, endpoint=False): d = np.array([math.cos(a), 0, math.sin(a)]) * 0.28; M.append(_tabung([np.array([-0.06, y, 0.305]) - d, np.array([-0.06, y, 0.305]) + d], 0.0028, 4))
        M.append(_tabung([(0.40, sg * 0.10, 0.10), (0.56, sg * 0.10, 0.12)], [0.03, 0.03], 5))
    k = lambda x0, x1, y0, y1, z0, z1: (np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]), [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    S = [k(-0.20, 0.24, -0.23, 0.23, 0.425, 0.455), k(-0.235, -0.215, -0.23, 0.23, 0.50, 0.93)]
    for L, b in ((M, 'logam'), (H, 'hitam'), (S, 'hitam')): v, f = _gab(L); out.append((v + np.array([X_KURSI, 0, 0]), f, b))
    for r in _KAIN['duduk']: out.append((r['P'][-1] + o, r['F'], 'ihram'))
    v, f, _ = kepala_polos(w, 12, 18); out.append((FK.kulit(v, FK._bobot_satu(len(v), 'kepala'), T) + o, f, 'kulit'))
    for s in 'RL':
        v, f = FK.tangan(w, s, False); out.append((FK.kulit(v, FK._bobot_satu(len(v), 'tangan' + s), T) + o, f, 'kulit'))
        for v, f, m in FK.telapak(w, s, False, True): out.append((FK.pose_telapak(v, par, s, K) + o, f, m))
        a = [K['betis' + s][0], K['kaki' + s][0]]; v, f = _tabung([a[0], (a[0] + a[1]) / 2, a[1]], [0.052, 0.050, 0.036], 8); out.append((v + o, f, 'kulit'))
    _KURSI = out
    return out


# ---------------------------------------------------------------- perakitan satu varian: bagian = (P (pose, n, 3), F, uv, bahan, rambut, kelompok)

_KAIN = {}
_KULIT = {}


def _kulit_tampak(wanita, tampak):
    """Badan yang terlihat di luar kain (leher, dada, lengan kanan, lengan bawah, betis): V, F, W."""
    key = (wanita, tampak)
    if key in _KULIT: return _KULIT[key]
    B = FK.badan(wanita, 0.016); V, W = B['V'], B['W']; K = FK._kerangka(FK.param_rehat(wanita), FK.BODY[wanita]); m = np.zeros(len(V), bool); w = lambda k: W[:, FK.TULANG.index(k)]
    tr = w('dada') + w('kepala') + w('panggul')
    if 'leher' in tampak: m |= (tr > 0.5) & (V[:, 2] > FK.BODY[wanita]['sh'][1] - 0.02) & (np.abs(V[:, 1]) < 0.12)
    if 'dada' in tampak: m |= (tr > 0.4) & (V[:, 2] > 1.06)
    for s in 'RL':
        o, _, d = K['lenganBawah' + s]
        if 'lengan' in tampak: m |= (w('lenganBawah' + s) + w('tangan' + s) > 0.5) & ((V - o) @ d > 0.09)
        if 'lengan' + s in tampak: m |= (w('lenganAtas' + s) + w('lenganBawah' + s) + w('tangan' + s) > 0.15)
        o, _, d = K['betis' + s]
        if 'betis' in tampak: m |= (w('betis' + s) > 0.5) & ((V - o) @ d > 0.10)
    V = V.copy()                                            # bagian yang tertutup kain dirampingkan supaya tidak menembus kain
    for s in 'RL':
        for nm, t0, t1, on, kc in (('betis', 0.25, 0.34, True, 0.52), ('lenganBawah', 0.13, 0.20, 'lengan' + s not in tampak, 0.30)):
            o, _, d = K[nm + s]; a = (V - o) @ d; k = 1 - kc * w(nm + s) * (1 - np.clip((a - t0) / (t1 - t0), 0, 1)) * on; ax = o + a[:, None] * d; V = np.where((w(nm + s) > 0.02)[:, None], ax + (V - ax) * k[:, None], V)
    F = [f for f in B['F'] if m[list(f)].all()]; u = np.unique(np.array([i for f in F for i in f], int)); idx = np.full(len(V), -1); idx[u] = np.arange(len(u))
    _KULIT[key] = (V[u], [tuple(int(idx[i]) for i in f) for f in F], W[u]); return _KULIT[key]


def _tutup(P, F, K, s, st=(0.11, 0.14, 0.17)):
    """Bagian keliling (0-1) sumbu lengan bawah s yang tertutup kain (P, F) pada stasiun st (m dari siku), nilai terkecil."""
    from mathutils.bvhtree import BVHTree
    from mathutils import Vector
    o, _, d = K['lenganBawah' + s]; d = np.asarray(d, float); u = np.cross(d, [0.3, 0.5, 0.8]); u /= np.linalg.norm(u); v = np.cross(d, u); tr = BVHTree.FromPolygons(P.tolist(), F)
    return min(sum(tr.ray_cast(Vector(o + a * d), Vector(u * math.cos(k * math.pi / 6) + v * math.sin(k * math.pi / 6)), 0.16)[0] is not None for k in range(12)) / 12 for a in st)


def _lengan_ikut(nama, lapis):
    """Ayunan cepat (3-4 pose per siklus) membuat lengan bawah lolos dari lengan baju di simulasi. Pada pose itu ujung
    lengan baju diambil dari pose baik sebelum dan sesudahnya, disilang-pudar dalam kerangka lengan bawah."""
    R = FK.RESEP[nama]; w, gaya = R['wanita'], R['gaya']
    if gaya.get('duduk'): return lapis
    par = [FK.param_pose(p, w, gaya) for p in range(2 * FK.NW)]; T = [FK.tulang(q, w) for q in par]; K = [FK._kerangka(q, FK.BODY[w]) for q in par]
    for (nm, buat, _), L in zip(R['lapis'], lapis):
        try: lg = buat(FK.BODY[w], None, None).get('lengan')
        except (TypeError, KeyError, IndexError): continue       # pola lilit / kerudung: tidak berlengan
        if lg is None or not lg.any(): continue
        P = L['P']; asal = P.copy(); assert len(lg) == P.shape[1], nm
        for s, sg in (('R', -1), ('L', 1)):
            i = np.flatnonzero(lg == sg); F = [f for f in L['F'] if all(lg[k] == sg for k in f)]; lok = np.zeros((2 * FK.NW, len(i), 3)); jauh = np.zeros((2 * FK.NW, len(i)))
            for p in range(2 * FK.NW):
                Rb, o0, o1 = T[p]['lenganBawah' + s]; lok[p] = (asal[p, i] - o1) @ Rb + o0; o, _, d = K[p]['lenganBawah' + s]; jauh[p] = (asal[p, i] - o) @ d
            for g in range(len(FK.GAITS)):
                b = np.array([_tutup(asal[g * FK.NW + k], F, K[g * FK.NW + k], s) < 0.8 for k in range(FK.NW)])
                if not b.any() or b.all(): continue
                b = b | np.roll(b, 1) | np.roll(b, -1); baik = np.flatnonzero(~b)
                for k in np.flatnonzero(b):
                    a, c = baik[np.argmin((k - baik) % FK.NW)], baik[np.argmin((baik - k) % FK.NW)]; n0, n1 = (k - a) % FK.NW, (c - k) % FK.NW; t = n0 / (n0 + n1); p, a, c = (g * FK.NW + x for x in (k, a, c))
                    q = (1 - t) * lok[a] + t * lok[c]; e = np.clip(((1 - t) * jauh[a] + t * jauh[c] + 0.01) / 0.09, 0, 1); e = (e * e * (3 - 2 * e))[:, None]; Rb, o0, o1 = T[p]['lenganBawah' + s]
                    P[p, i] = (1 - e) * asal[p, i] + e * ((q - o0) @ Rb.T + o1)
    return lapis


def bagian(vi, halus=True):
    """Semua bagian varian vi pada NP pose."""
    v = VARIAN[vi]; R = FK.RESEP[v['resep']]; w, gaya = R['wanita'], R['gaya']; out = []; par = [FK.param_pose(p, w, gaya) for p in range(NP)]; T = [FK.tulang(q, w) for q in par]; K = [FK._kerangka(q, FK.BODY[w]) for q in par]
    kul = lambda V, W: np.array([FK.kulit(V, W, t) for t in T], np.float32); nol = lambda V: np.zeros((len(V), 2), np.float32); satu = lambda V, k: FK._bobot_satu(len(V), k)
    for r, m in zip(_KAIN[v['resep']], v['kain']): out.append((r['P'], r['F'], np.asarray(r['uv'], np.float32), m, None, 'kain'))
    V, F, W = _kulit_tampak(w, v['tampak']); out.append((kul(V, W), F, nol(V), 'kulit', None, 'kulit'))
    V, F, h = kepala_polos(w, 20 if halus else 12, 32 if halus else 18); out.append((kul(V, satu(V, 'kepala')), F, nol(V), 'kulit', h if v.get('hias') == 'rambut' else None, 'kepala'))
    for V, F, m in hiasan(v.get('hias'), w): out.append((kul(V, satu(V, 'kepala')), F, np.stack([np.arctan2(V[:, 1], V[:, 0]) * 0.1, V[:, 2]], 1).astype(np.float32), m, None, 'hias'))
    for s in 'RL':
        if v.get('tangan', True): V, F = FK.tangan(w, s, halus); out.append((kul(V, satu(V, 'tangan' + s)), F, nol(V), 'kulit', None, 'tangan'))
        for V, F, m in FK.telapak(w, s, halus, True): out.append((np.array([FK.pose_telapak(V, q, s, k) for q, k in zip(par, K)], np.float32), F, nol(V), m, None, 'telapak'))
    if v.get('barang'):
        B = [barang(v['barang'], w, gaya, p) for p in range(NP)]
        for i, (V, F, m) in enumerate(B[0]): out.append((np.array([b[i][0] for b in B], np.float32), F, np.asarray(V[:, :2], np.float32), m, None, 'barang'))
    return out


# ---------------------------------------------------------------- LOD: desimasi di satu pose acuan, pose lain lewat koordinat barisentris

def _desimasi(P, F, uv, h, sasaran, acuan):
    """Bagian (P, F, uv, h) dengan +-sasaran segitiga."""
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform
    from mathutils import Vector
    tri = sum(len(f) - 2 for f in F)
    if sasaran >= tri: return P, F, uv, h
    me = FK._mesh('crowd_lod_tmp', P[acuan], F); ob = bpy.data.objects.new('crowd_lod_tmp', me); bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('d', 'DECIMATE'); md.ratio = max(sasaran / tri, 1e-4); md.use_collapse_triangulate = True; dg = bpy.context.evaluated_depsgraph_get(); dg.update(); e = ob.evaluated_get(dg); m2 = e.to_mesh()
    V = np.zeros(len(m2.vertices) * 3, np.float32); m2.vertices.foreach_get('co', V); V = V.reshape(-1, 3); G = [tuple(p.vertices) for p in m2.polygons]; e.to_mesh_clear(); bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    if not G: return None
    A = P[acuan].astype(float); Ft = [t for f in F for t in ((f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1))]; tr = BVHTree.FromPolygons(A.tolist(), Ft); ex = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))]; I = np.zeros((len(V), 3), int); B = np.zeros((len(V), 3))
    for i, p in enumerate(V.tolist()):
        q, _, t, _ = tr.find_nearest(Vector(p)); a, b, c = (Vector(A[k]) for k in Ft[t]); b_ = barycentric_transform(q, a, b, c, *ex); b_ = np.clip([b_.x, b_.y, b_.z], 0, 1); s = b_.sum(); I[i] = Ft[t]; B[i] = b_ / s if s > 1e-6 else (1, 0, 0)
    ambil = lambda X: (X[..., I, :] * B[..., None]).sum(-2).astype(np.float32); off = V - ambil(P[acuan]); P2 = ambil(P)
    if len(P) > 1: P2 = P2 + off * 0.0
    return P2, G, ambil(uv), None if h is None else (h[I] * B).sum(1)


def _luas(P, F):
    F3 = np.array([t for f in F for t in ((f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1))]); return 0.5 * np.linalg.norm(np.cross(P[F3[:, 1]] - P[F3[:, 0]], P[F3[:, 2]] - P[F3[:, 0]]), axis=1).sum()


def rakit(vi, lod):
    """Mesh Blender varian vi pada LOD: posisi dasar pose diam, atribut 'pNN' per pose tersimpan, 'rambut', UV meter, slot bahan."""
    bg = bagian(vi, halus=lod == 0); acu = 2 * NW; langkah = LANGKAH_LOD[lod]; simpan = [p for p in range(2 * NW) if p % langkah == 0] + [2 * NW + i for i in range(NI)]; L = []
    grup = {}
    for q in bg: grup.setdefault(q[5], []).append(q)
    for k, qs in grup.items():
        A = [_luas(q[0][acu], q[1]) for q in qs]
        for q, a in zip(qs, A):
            P, F, uv, m, h, _ = q; tri = sum(len(f) - 2 for f in F)
            if lod == 0: t = tri if k != 'kulit' else int(tri * 0.45)
            elif k == 'tangan': t = (90, 14, 0)[lod - 1]
            elif k == 'telapak': t = (44, 12, 4)[lod - 1] if m == 'kulit' else (28, 0, 0)[lod - 1]
            else: t = int(ANGGARAN[lod][k] * (3.0 if VARIAN[vi].get('barang') == 'kursi_roda' and k == 'barang' else 1.0) * a ** 0.8 / sum(x ** 0.8 for x in A))
            if t < 4 or (lod > 1 and a < 0.004 * lod and k in ('hias', 'barang')): continue
            r = _desimasi(P[simpan], F, uv, h, t, simpan.index(acu))
            if r is not None: L.append(r + (m,))
    keys = []; V, F, UV, M, H = [], [], [], [], []; n = 0
    for P, f, uv, h, m in L:
        if m not in keys: keys.append(m)
        V.append(P); F += [tuple(int(i) + n for i in q) for q in f]; UV.append(uv); M += [keys.index(m)] * len(f); H.append(np.zeros(P.shape[1]) if h is None else h); n += P.shape[1]
    V = np.concatenate(V, 1); UV = np.concatenate(UV); H = np.concatenate(H); nm = f'crowd_fig_L{lod}_V{vi:02d}'; me = FK._mesh(nm, V[simpan.index(acu)], F); me.name = nm
    me.polygons.foreach_set('material_index', np.array(M, np.int32)); me.polygons.foreach_set('use_smooth', np.ones(len(F), bool)); lp = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lp)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', UV[lp].astype(np.float32).ravel()); at = me.attributes.new('rambut', 'FLOAT', 'POINT'); at.data.foreach_set('value', H.astype(np.float32))
    for i in range(len(simpan)): me.attributes.new(f'p{i:02d}', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', V[i].astype(np.float32).ravel())
    me['slot'] = ','.join(keys); me['tri'] = sum(len(f) - 2 for f in F)
    for _ in keys: me.materials.append(None)
    return me


# ---------------------------------------------------------------- bahan

_lin = lambda c: tuple(x ** 2.2 for x in c) + (1.0,)
PALET = {  # jalan warna menurut col_var per figur (sRGB); (kasar, kilau kain)
    'kulit': ([(0.68, 0.52, 0.41), (0.58, 0.43, 0.33), (0.47, 0.34, 0.25), (0.31, 0.22, 0.165)], 0.55, 0), 'sandal': ([(0.30, 0.20, 0.12), (0.18, 0.12, 0.07)], 0.7, 0),
    'linen': ([(0.80, 0.76, 0.67), (0.72, 0.66, 0.55), (0.77, 0.73, 0.66)], 0.9, 0.3), 'wol': ([(0.64, 0.55, 0.42), (0.50, 0.40, 0.29), (0.36, 0.28, 0.20), (0.58, 0.50, 0.40)], 0.92, 0.4),
    'ihram': ([(0.86, 0.85, 0.82), (0.82, 0.80, 0.76), (0.88, 0.87, 0.85)], 0.9, 0.3), 'ihram2': ([(0.83, 0.80, 0.74), (0.87, 0.86, 0.83), (0.79, 0.76, 0.69)], 0.92, 0.35),
    'sorban': ([(0.82, 0.79, 0.72), (0.74, 0.68, 0.56), (0.85, 0.83, 0.79), (0.42, 0.40, 0.38), (0.80, 0.76, 0.68)], 0.92, 0.3),
    'kaftan': ([(0.30, 0.16, 0.13), (0.20, 0.24, 0.30), (0.36, 0.32, 0.20), (0.24, 0.29, 0.22), (0.46, 0.38, 0.28)], 0.85, 0.3), 'kaftan2': ([(0.58, 0.50, 0.38), (0.33, 0.35, 0.40), (0.42, 0.24, 0.18), (0.70, 0.64, 0.52)], 0.85, 0.3),
    'burnus': ([(0.78, 0.73, 0.63), (0.70, 0.63, 0.51), (0.46, 0.37, 0.28), (0.80, 0.77, 0.70)], 0.93, 0.4), 'fez': ([(0.42, 0.08, 0.08), (0.34, 0.06, 0.07)], 0.85, 0.5), 'hitam': ([(0.055, 0.055, 0.06), (0.09, 0.08, 0.08)], 0.7, 0.2),
    'sarung': ([(0.24, 0.28, 0.42), (0.42, 0.20, 0.18), (0.22, 0.34, 0.27), (0.38, 0.28, 0.20), (0.52, 0.45, 0.34)], 0.85, 0.2), 'thobe': ([(0.88, 0.88, 0.87), (0.85, 0.84, 0.81)], 0.8, 0.2),
    'ghutra': ([(0.88, 0.88, 0.87), (0.88, 0.88, 0.87)], 0.85, 0.2), 'abaya': ([(0.045, 0.045, 0.05), (0.07, 0.065, 0.07), (0.05, 0.05, 0.065)], 0.75, 0.35),
    'kurta': ([(0.80, 0.78, 0.72), (0.62, 0.66, 0.66), (0.50, 0.46, 0.40), (0.76, 0.70, 0.58), (0.38, 0.44, 0.52), (0.84, 0.83, 0.80)], 0.85, 0.2), 'celana': ([(0.70, 0.67, 0.61), (0.42, 0.40, 0.38), (0.22, 0.22, 0.24), (0.76, 0.74, 0.70)], 0.88, 0.2),
    'kini': ([(0.30, 0.34, 0.44), (0.52, 0.36, 0.38), (0.30, 0.42, 0.38), (0.66, 0.58, 0.48), (0.42, 0.34, 0.46), (0.74, 0.70, 0.64), (0.24, 0.24, 0.28)], 0.85, 0.25), 'kini2': ([(0.72, 0.66, 0.60), (0.36, 0.28, 0.34), (0.60, 0.68, 0.70), (0.86, 0.84, 0.80), (0.70, 0.52, 0.50), (0.42, 0.50, 0.44)], 0.85, 0.25),
    'payung': ([(0.82, 0.82, 0.80), (0.16, 0.22, 0.42), (0.10, 0.10, 0.11), (0.60, 0.70, 0.78), (0.55, 0.16, 0.18), (0.22, 0.42, 0.36), (0.78, 0.76, 0.70)], 0.6, 0.1),
    'bungkusan': ([(0.60, 0.50, 0.37), (0.44, 0.30, 0.22), (0.72, 0.66, 0.54)], 0.95, 0.3), 'kulit_kambing': ([(0.34, 0.23, 0.15), (0.24, 0.16, 0.11)], 0.6, 0.0), 'kayu': ([(0.36, 0.25, 0.16), (0.46, 0.34, 0.22)], 0.75, 0.0), 'logam': ([(0.55, 0.56, 0.58), (0.45, 0.46, 0.48)], 0.35, 0.0)}
LANGKAH_WARNA = {'kaftan', 'kaftan2', 'burnus', 'sarung', 'kurta', 'celana', 'kini', 'kini2', 'payung', 'sorban', 'bungkusan'}      # warna terpisah (bukan campuran)
BERSAMA = {'putih': 'crowd_white', 'campuran': 'crowd_mixed', 'gelap': 'crowd_dark'}      # bahan dari detail/materials.py lewat palet


def _kerut(m, kuat=0.20):
    """Lipatan halus (3-8 cm) dan kusut kain di atas lipatan simulasi: bump derau memanjang menurut koordinat objek, disisipkan
    sebelum normal yang sudah ada."""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = next((n for n in N if n.bl_idname == 'ShaderNodeBsdfPrincipled'), None)
    if b is None or m.get('crowd_kerut'): return m
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (15.0, 15.0, 4.5); L.new(tc.outputs['Object'], mp.inputs['Vector'])
    oi = N.new('ShaderNodeObjectInfo'); L.new(oi.outputs['Random'], mp.inputs['Rotation']); nz = N.new('ShaderNodeTexNoise'); nz.inputs['Detail'].default_value = 3.0; nz.inputs['Roughness'].default_value = 0.55; nz.inputs['Distortion'].default_value = 0.6; L.new(mp.outputs[0], nz.inputs['Vector'])
    bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = kuat; bp.inputs['Distance'].default_value = 0.016; L.new(nz.outputs[0], bp.inputs['Height']); s = b.inputs['Normal']
    if s.is_linked: L.new(s.links[0].from_socket, bp.inputs['Normal'])
    L.new(bp.outputs[0], s); m['crowd_kerut'] = 1; return m


def bahan(key):
    """Bahan slot: tiga kain bersama lewat palet lib.mats, sisanya bahan lokal 'crowd_<kunci>'."""
    from lib.mats import M
    if key in BERSAMA:
        try: return _kerut(M(BERSAMA[key]))
        except KeyError: key = {'putih': 'ihram', 'campuran': 'wol', 'gelap': 'abaya'}[key]
    return _lokal(key)


def _lokal(key):
    name = 'crowd_' + key; m = bpy.data.materials.get(name)
    if m is not None: return m
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; bsdf = N.get('Principled BSDF'); warna, kasar, kilau = PALET[key]
    att = N.new('ShaderNodeAttribute'); att.attribute_type = 'INSTANCER'; att.attribute_name = 'col_var'; ramp = N.new('ShaderNodeValToRGB'); L.new(att.outputs['Fac'], ramp.inputs['Fac']); cr = ramp.color_ramp; n = len(warna)

    def mt(op, a, b=0.0, c=None):
        q = N.new('ShaderNodeMath'); q.operation = op
        for i, x in enumerate((a, b) if c is None else (a, b, c)):
            if isinstance(x, (int, float)): q.inputs[i].default_value = x
            else: L.new(x, q.inputs[i])
        return q.outputs[0]

    def campur(f, a, b, mode='MIX'):
        q = N.new('ShaderNodeMix'); q.data_type = 'RGBA'; q.blend_type = mode
        for s, x in (('Factor', f), ('A', a), ('B', b)):
            t = next(i for i in q.inputs if i.name == s and (i.type == ('VALUE' if s == 'Factor' else 'RGBA')))
            if isinstance(x, (int, float, tuple)): t.default_value = x
            else: L.new(x, t)
        return next(o for o in q.outputs if o.type == 'RGBA')
    tegas = key in LANGKAH_WARNA; cr.interpolation = 'CONSTANT' if tegas else 'LINEAR'
    cr.elements[0].position, cr.elements[0].color = 0.0, _lin(warna[0]); cr.elements[1].position, cr.elements[1].color = ((n - 1) / n if tegas else 1.0), _lin(warna[-1])
    for i, c in enumerate(warna[1:-1], 1): e = cr.elements.new(i / n if tegas else i / (n - 1)); e.color = _lin(c)
    col = ramp.outputs['Color']; acak = mt('FRACT', mt('MULTIPLY', att.outputs['Fac'], 37.7))
    if tegas: col = campur(1.0, col, ramp_abu(N, L, acak, 0.78, 1.12), 'MULTIPLY')
    if key == 'kulit':                                      # rambut: hanya bayangan warna halus; sebagian orang bercukur (tipis)
        ra = N.new('ShaderNodeAttribute'); ra.attribute_name = 'rambut'; tebal = mt('MULTIPLY_ADD', mt('GREATER_THAN', acak, 0.45), 0.55, 0.35); col = campur(mt('MULTIPLY', ra.outputs['Fac'], tebal), col, _lin((0.11, 0.09, 0.08)))
        bsdf.inputs['Subsurface Weight'].default_value = 0.12; bsdf.inputs['Subsurface Radius'].default_value = (0.01, 0.004, 0.002)
    if key in ('sarung', 'ghutra'):                         # kotak-kotak tenunan (UV meter)
        uv = N.new('ShaderNodeUVMap'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(uv.outputs['UV'], sp.inputs[0]); p = 0.13 if key == 'sarung' else 0.022
        g = [mt('LESS_THAN', mt('FRACT', mt('DIVIDE', sp.outputs[k], p)), 0.36 if key == 'sarung' else 0.5) for k in 'XY']; q = mt('MULTIPLY', mt('ADD', g[0], g[1]), 0.5)
        if key == 'sarung': col = campur(mt('MULTIPLY', q, 0.55), col, _lin((0.70, 0.64, 0.52)))
        else: col = campur(mt('MULTIPLY', mt('MULTIPLY', q, mt('GREATER_THAN', acak, 0.45)), 0.75), col, _lin((0.62, 0.12, 0.13)))
    if kilau or key == 'kulit':                             # kelim berdebu, permukaan tidak rata warnanya
        tc = N.new('ShaderNodeTexCoord'); sz = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sz.inputs[0]); d = mt('MULTIPLY', mt('SUBTRACT', 1.0, mt('MINIMUM', mt('DIVIDE', mt('MAXIMUM', sz.outputs['Z'], 0.0), 0.45), 1.0)), 0.08 if key == 'abaya' else 0.22); col = campur(d, col, _lin((0.52, 0.43, 0.33)))
        bsdf.inputs['Sheen Weight'].default_value = kilau; bsdf.inputs['Sheen Roughness'].default_value = 0.5
    L.new(col, bsdf.inputs['Base Color']); bsdf.inputs['Roughness'].default_value = kasar; bsdf.inputs['Metallic'].default_value = 0.8 if key == 'logam' else 0.0; m.diffuse_color = _lin(warna[0])
    return _kerut(m, 0.20) if kilau and key not in ('fez', 'payung', 'hitam') else m


def ramp_abu(N, L, fac, a, b):
    """Warna abu a..b menurut fac (pengali terang per figur)."""
    q = N.new('ShaderNodeMapRange'); L.new(fac, q.inputs['Value']); q.inputs['To Min'].default_value = a; q.inputs['To Max'].default_value = b; c = N.new('ShaderNodeCombineColor')
    for i in range(3): L.new(q.outputs[0], c.inputs[i])
    return c.outputs[0]


# ---------------------------------------------------------------- pustaka (koleksi pose) dengan cache

_SRC = open(os.path.abspath(__file__), encoding='utf8').read()      # dibaca saat impor: hash selalu milik kode yang berjalan


def _sidik():
    src = _SRC.split('# ---------------------------------------------------------------- bahan\n')
    dipakai = sorted({v['resep'] for v in VARIAN} | {'duduk'})
    return hashlib.sha1((src[0] + ''.join(FK.sidik(n) for n in dipakai)).encode()).hexdigest()[:16]


def mulai_indeks():
    """(NLOD, NV) indeks anak koleksi pertama tiap (LOD, varian); LOD0 yang tidak dibuat menunjuk LOD1 lewat detail/crowd.py."""
    out = np.zeros((NLOD, NV), int); n = 0
    for l in range(NLOD):
        for v in range(NV):
            out[l, v] = n; n += NPL[l] if (l > 0 or LOD0[v]) else 0
    return out


def _grup_pose():
    ng = bpy.data.node_groups.get('crowd_pose')
    if ng: return ng
    ng = bpy.data.node_groups.new('crowd_pose', 'GeometryNodeTree'); ng.is_modifier = True; it = ng.interface
    it.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); it.new_socket('Pose', in_out='INPUT', socket_type='NodeSocketString'); it.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes, ng.links; gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput'); na = N.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT_VECTOR'; sp = N.new('GeometryNodeSetPosition')
    L.new(gi.outputs['Pose'], na.inputs['Name']); L.new(gi.outputs['Geometry'], sp.inputs['Geometry']); L.new(na.outputs['Attribute'], sp.inputs['Position']); L.new(sp.outputs[0], go.inputs[0]); return ng


def library(cache_dir=None, log=print, varian=None, lods=None):
    """Koleksi LIB_NAME berisi objek pose (tidak ditaut ke adegan; dipakai lewat Collection Info). Mesh disimpan di
    cache_dir/figur_<hash>.blend; tanpa cache dibuat ulang (simulasi kain dulu bila npz-nya belum ada)."""
    from greybox import crowd as GB
    t0 = time.time(); coll = bpy.data.collections.get(LIB_NAME) or bpy.data.collections.new(LIB_NAME); folder = cache_dir or os.path.join(bpy.app.tempdir, 'crowd_bake')
    names = {(l, v): f'crowd_fig_L{l}_V{v:02d}' for l in range(NLOD) for v in range(NV) if (l > 0 or LOD0[v]) and (varian is None or v in varian) and (lods is None or l in lods)}
    h = _sidik(); path = os.path.join(cache_dir, f'figur_{h}.blend') if cache_dir and varian is None and lods is None else None; meshes = {}
    if path and os.path.exists(path):
        with bpy.data.libraries.load(path, link=False) as (src, dst): dst.meshes = [n for n in src.meshes if n in names.values()]
        meshes = {me.name: me for me in dst.meshes if me is not None}; meshes = meshes if len(meshes) == len(names) else {}
        if meshes: log(f'[crowd] pustaka figur dari cache {os.path.basename(path)}')
    if not meshes:
        perlu = sorted({VARIAN[v]['resep'] for _, v in names} | ({'duduk'} if any(VARIAN[v].get('barang') == 'kursi_roda' for _, v in names) else set())); FK.siapkan(folder, perlu, log=log)
        for n in perlu: _KAIN[n] = _lengan_ikut(n, FK.muat(n, folder))
        for (l, v), nm in names.items(): meshes[nm] = rakit(v, l)
        if path:
            for f in os.listdir(cache_dir):
                if f.startswith('figur_') and f.endswith(('.blend', '.json')): os.remove(os.path.join(cache_dir, f))
            bpy.data.libraries.write(path, set(meshes.values()), fake_user=True, compress=True)
        log(f'[crowd] pustaka figur dibuat: {len(meshes)} mesh, {time.time() - t0:.1f} dtk')
    mats = {}; ng = _grup_pose(); sid = next(i.identifier for i in ng.interface.items_tree if i.name == 'Pose')
    for (l, v), nm in names.items():
        me = meshes[nm]; me.name = nm
        for i, k in enumerate(me['slot'].split(',')):
            if k not in mats: mats[k] = bahan(k)
            me.materials[i] = mats[k]
        for p in range(NPL[l]):
            on = f'{nm}_P{p:02d}'; ob = bpy.data.objects.get(on) or bpy.data.objects.new(on, me); ob.data = me
            if ob.name not in coll.objects: coll.objects.link(ob)
            md = ob.modifiers.get('crowd_pose') or ob.modifiers.new('crowd_pose', 'NODES'); md.node_group = ng; GB._inp(md, 'Pose').value = f'p{p:02d}'
    tr = {l: [meshes[nm]['tri'] for (a, _), nm in names.items() if a == l] for l in range(NLOD)}
    log(f'[crowd] pustaka figur: {NV} varian, segitiga per LOD ' + ', '.join(f'L{l} {min(t)}-{max(t)}' for l, t in tr.items() if t) + f', {len(coll.objects)} pose, {time.time() - t0:.1f} dtk')
    return coll
