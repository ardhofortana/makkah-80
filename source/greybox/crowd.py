"""Jamaah kotak abu-abu (BRIEF bagian 8): tawaf, pelataran (+ sai di Mas'a), galeri.

Jumlah figur mengikuti tabel atlas `jamaah` per bingkai (interpolasi linear antarbaris, dibulatkan). Tidak ada
Python per bingkai: setiap kelompok adalah satu awan titik (mesh berisi verteks saja) dengan atribut per titik,
dan satu node group Geometry Nodes bersama (`crowd_gn`) yang
    - menghapus titik di luar masa hidupnya (t < tb atau t >= td; t = (frame - 1) / 24),
    - memutar titik tawaf di sekitar pusat Ka'bah: theta = a0 + om_d * T_dense + om_f * T_free
      (T_dense / T_free = input modifier berkunci: waktu terlipat untuk laju padat dan laju bebas),
    - mendorong lingkar tawaf keluar dari Hijr dan Ka'bah + 1 m lewat tabel batas B(theta) (objek `crowd_batas`),
    - menggeser titik pelataran/sai di sepanjang lajur satu arah (muncul dan hilang di ujung lajur),
    - membelokkan lingkar tawaf secara radial di sekitar Maqam, bangunan Zamzam, dan kamera rendah (sudut tidak
      pernah diubah, jadi kecepatan sudut selalu > 0),
    - menaruh tubuh kapsul polos (tanpa kepala, tanpa wajah) dengan tiga bahan: ihram putih, campuran, gelap.
Waktu lahir dipilih saat build oleh simulasi serakah per bingkai sehingga jumlah hidup = tabel atlas.
"""
import json, math, os
import numpy as np
import bpy, bmesh
from lib import era, geo, osm, plan, camera, terrain
from lib.coords import KAABA_CORNERS
from lib.mats import M

NAME = 'crowd'
SEED = 80630
FPS = era.FPS
NF = era.FRAME_END                     # 1920 bingkai, k = 0..1919, t = k / 24
NEVER = NF + 1000                      # indeks bingkai 'tidak pernah mati'
EPS = 0.25 / FPS                       # lahir/mati sedikit sebelum waktu bingkai
R_IN, W_FALL, DR, DS = 7.0, 40.0, 0.68, 0.56   # lingkar tawaf: jari-jari dalam, lebar peluruhan dorongan, jarak lingkar, jarak dalam lingkar
NLOOK = 720
CLR_KAABA, CLR_HIJR = 1.25, 0.6        # jarak pusat figur ke dinding Ka'bah / dinding Hijr (badan 0,225 m)
BODY_W, BODY_D, BODY_H = 0.45, 0.30, 1.70
GROW = 0.6                             # detik tumbuh / susut saat lahir / mati
L_FAC = 7.0                            # panjang peluruhan jalan pintas sisi luar = L_FAC x jari-jari rintangan
BUMP_W = 2.0                           # setengah lebar tonjolan jalan pintas = BUMP_W x jari-jari rintangan (lebih lebar = lebih landai)

# jari-jari luar nominal lingkar tawaf per detik film (lantai terbuka per zaman; BRIEF 2, 5, 8)
R_TAWAF = [(0, 17.5), (8.5, 19.5), (12.5, 22.5), (20, 24.5), (26, 26.5), (34, 28.5), (45, 30.5), (50, 32.5),
           (55, 39.0), (58, 43.0), (63, 48.0), (66, 50.0), (70, 56.0), (80, 58.0)]
# bagian kerumunan yang berjalan bebas (<=0,5 orang/m2: 1,15 m/s) terhadap laju padat menurut jari-jari
FREE = [(0, 1.0), (28, 1.0), (36, 0.6), (44, 0.2), (50, 0.0), (80, 0.0)]
V_DENSE = ([7, 10, 20, 30, 40, 60], [0.25, 0.33, 0.6, 0.8, 1.05, 1.15])
V_FREE = 1.15
PATHS = [15, 45, 100, 150, 200, 245, 290, 335]   # bearing jalur pelataran ke pintu (menghindari kamera dtk 0-4)


def _tab(tab, t):
    return np.interp(t, [a for a, _ in tab], [b for _, b in tab])


def atlas():
    d = json.load(open(os.path.join(osm.ROOT, 'refs', 'atlas', 'atlas_data.json')))
    return d['jamaah']


def target(col):
    """Jumlah figur per bingkai (k = 0..NF-1) untuk kolom atlas 'tawaf' | 'pelataran' | 'galeri'."""
    j = atlas(); ci = j['kolom'].index(col)
    ts = [r[0] for r in j['baris']]; vs = [r[ci] for r in j['baris']]
    return np.rint(np.interp(np.arange(NF) / FPS, ts, vs)).astype(int)


# ---------------------------------------------------------------- geometri 2D (numpy)

def _inpoly(x, y, poly):
    x = np.asarray(x, float); y = np.asarray(y, float); inside = np.zeros(x.shape, bool)
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if y1 == y2:
            continue
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        inside ^= c
    return inside


def _segdist(x, y, poly, closed=True):
    d = np.full(np.shape(x), np.inf)
    n = len(poly)
    for i in range(n if closed else n - 1):
        ax, ay = poly[i]; bx, by = poly[(i + 1) % n]
        dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy + 1e-12
        u = np.clip(((x - ax) * dx + (y - ay) * dy) / l2, 0, 1)
        d = np.minimum(d, np.hypot(x - ax - u * dx, y - ay - u * dy))
    return d


def _hull(pts):
    p = sorted(set(map(tuple, pts)))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for q in p:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(up) >= 2 and cr(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return lo[:-1] + up[:-1]


def kaaba_poly():
    return [KAABA_CORNERS[k] for k in ('shami', 'iraqi', 'aswad', 'yamani')]


def hijr_zone():
    """Hijr berisi: selubung cembung dinding Hijr (OSM 315911894) + sudut Syami dan Iraqi."""
    return _hull(osm.way_xy(315911894) + [KAABA_CORNERS['shami'], KAABA_CORNERS['iraqi']])


def boundary_table():
    """B(theta): jari-jari terkecil yang boleh ditempati pusat figur tawaf, NLOOK+1 nilai (indeks NLOOK = indeks 0).
    Selubung atas dengan kemiringan terbatas supaya lingkar membelok halus di depan dan belakang Hijr."""
    kb, hz = kaaba_poly(), hijr_zone()
    th = np.arange(NLOOK) * 2 * math.pi / NLOOK
    rs = np.arange(0.0, 26.0, 0.02)
    TH, RS = np.meshgrid(th, rs, indexing='ij')
    X, Y = RS * np.cos(TH), RS * np.sin(TH)
    blocked = (_inpoly(X, Y, kb) | (_segdist(X, Y, kb) < CLR_KAABA) | _inpoly(X, Y, hz) | (_segdist(X, Y, hz) < CLR_HIJR))
    last = blocked.shape[1] - 1 - np.argmax(blocked[:, ::-1], axis=1)
    B = rs[last] + 0.03
    dth = np.abs(th[:, None] - th[None, :]); dth = np.minimum(dth, 2 * math.pi - dth)
    Bs = (B[None, :] - 0.5 * dth * B[None, :]).max(1)
    return np.append(Bs, Bs[0])


# ---------------------------------------------------------------- rintangan dan posisi lingkar tawaf

def obstacles():
    """Rintangan di mataf: (nama, pusat, kunci jari-jari (detik, m)). Jari-jari = setengah diagonal + badan 0,25 m.
    Bentuk dan jadwal dari greybox/kaaba.py (Maqam OSM 473301379; Zamzam +-21 m arah 100 derajat)."""
    mq = osm.way_xy(473301379); mq = (sum(p[0] for p in mq) / len(mq), sum(p[1] for p in mq) / len(mq))
    zz = (21 * math.sin(math.radians(100)), 21 * math.cos(math.radians(100)))
    return [('maqam', mq, [(0, 0.95), (30.5, 0.95), (31.5, 2.6), (56.0, 2.6), (56.8, 1.05), (80, 1.05)]),
            ('zamzam', zz, [(0, 0.0), (31.0, 0.0), (32.0, 5.9), (57.0, 5.9), (57.8, 0.0), (80, 0.0)])]


def radial_map(r_cur, r_nom, th, c, R, split, S_in, B):
    """Jalan pintas radial (terhadap pusat Ka'bah) di sekitar rintangan bundar c, jari-jari R. Sudut tidak berubah,
    jadi kecepatan sudut tawaf tetap > 0. Lingkar nominal < split lewat sisi dalam, >= split lewat sisi luar
    (sisi tiap titik tetap, tidak pernah melompat). S_in = jari-jari nyata lingkar split pada sudut ini;
    B = batas Ka'bah/Hijr. Replika persis fungsi radial() di node group."""
    rc = math.hypot(*c); d = th - math.atan2(c[1], c[0]); cs, sn = np.cos(d), np.sin(d)
    R = np.asarray(R, float); y = rc * sn; s_c = rc * cs; Rm = np.maximum(R, 1e-3)
    u = np.abs(y) / (BUMP_W * Rm); on = (cs > 0) & (R > 1e-3)
    h = R * np.maximum(0, 1 - u * u) * on
    v = np.clip((u - 1) / 0.5, 0, 1); w = (1 - v * v * (3 - 2 * v)) * on
    t_in = np.maximum(s_c - h, B + 0.3 * (S_in - B))
    inm = B + (r_cur - B) * (t_in - B) / np.maximum(S_in - B, 1e-3)
    t_out = s_c + h; L = np.maximum(L_FAC * R, t_out - S_in + 3 * R) + 1e-3
    lin = t_out + (r_cur - S_in) * (S_in + L - t_out) / L
    outm = np.where(r_cur > S_in + L, r_cur, lin)
    phi = np.where(r_nom > split - 1e-4, outm, inm)
    return r_cur + w * (phi - r_cur)


class Field:
    """Replika numpy dari posisi lingkar tawaf di node group (batas Hijr/Ka'bah + jalan pintas rintangan)."""
    def __init__(self, B):
        self.B = B
        self.obs = obstacles()
        self.split = []
        rings = np.arange(R_IN, 60, DR)
        cand = (rings[:-1] + rings[1:]) / 2
        for _, c, keys in self.obs:
            # lingkar split (di antara dua lingkar): pemadatan sisi dalam = pemadatan sisi luar pada jari-jari maksimum
            th = math.atan2(c[1], c[0]); rc = math.hypot(*c); R = max(v for _, v in keys)
            B = float(self.bound(th)); Se = self.r_eff(cand, th)
            t_in = np.maximum(rc - R, B + 0.3 * (Se - B)); t_out = rc + R
            inner = (t_in - B) / np.maximum(Se - B, 1e-3)
            L = np.maximum(L_FAC * R, t_out - Se + 3 * R)
            score = np.where((Se < rc) & (Se > B + 1.0), np.minimum(inner, (Se + L - t_out) / L), -1.0)
            self.split.append(float(cand[np.argmax(score)]))

    def bound(self, theta):
        fi = np.mod(np.asarray(theta, float) / (2 * math.pi), 1.0) * NLOOK
        i0 = np.minimum(np.floor(fi).astype(int), NLOOK - 1); fr = fi - i0
        return self.B[i0] + (self.B[i0 + 1] - self.B[i0]) * fr

    def r_eff(self, r, theta):
        return r + (self.bound(theta) - R_IN) * np.maximum(0.0, 1 - (np.asarray(r, float) - R_IN) / W_FALL)

    def place(self, r_nom, theta, t):
        """Jari-jari nyata titik tawaf (tanpa dorongan kamera) pada detik t."""
        theta = np.asarray(theta, float); B = self.bound(theta)
        rc = self.r_eff(r_nom, theta)
        S = [self.r_eff(sp, theta) for sp in self.split]
        for i, (_, c, keys) in enumerate(self.obs):
            R = _tab(keys, t)
            for j in range(i + 1, len(S)):       # lingkar split rintangan berikutnya ikut dipetakan
                S[j] = radial_map(S[j], self.split[j], theta, c, R, self.split[i], S[i], B)
            rc = radial_map(rc, r_nom, theta, c, R, self.split[i], S[i], B)
        return rc

    def outer(self, theta, t):
        """Tepi luar lingkar tawaf (pusat figur) pada sudut theta, detik t."""
        return self.place(_tab(R_TAWAF, t) + 0.1, theta, t)

    def t_swallow(self, r, theta, margin, dt=0.25):
        """Detik pertama ketika tepi luar tawaf + margin mencapai jari-jari r (inf = tidak pernah, -inf = sejak awal)."""
        r = np.asarray(r, float); theta = np.asarray(theta, float)
        out = np.full(r.shape, np.inf); todo = np.ones(r.shape, bool)
        for t in np.arange(0, 80.0 + 1e-6, dt):
            idx = np.flatnonzero(todo)
            if not len(idx):
                break
            hit = self.outer(theta[idx], t) + margin >= r[idx]
            out[idx[hit]] = -np.inf if t == 0 else t
            todo[idx[hit]] = False
        return out


def warp_tables():
    """Waktu terlipat T_dense, T_free pada kisi 0,5 dtk (dikunci linear di modifier)."""
    tt = np.arange(0, 80.001, 1 / FPS)
    g = _tab(FREE, tt)
    td = np.concatenate([[0], np.cumsum((1 - g[1:] + 1 - g[:-1]) / 2 / FPS)])
    tf = np.concatenate([[0], np.cumsum((g[1:] + g[:-1]) / 2 / FPS)])
    tk = np.arange(0, 80.001, 0.5)
    return tk, np.interp(tk, tt, td), np.interp(tk, tt, tf)


# ---------------------------------------------------------------- simulasi lahir

def greedy(fa, fd, tgt, weight, rng, minlife=36, exclude=None, cap=None):
    """Pilih waktu lahir sehingga jumlah hidup per bingkai = tgt (bila kandidat cukup).
    fa, fd: jendela bingkai yang boleh (fa <= k < fd). weight(k, idx) -> bobot.
    cap[k]: pertambahan bersih maksimum per bingkai (yang mati boleh selalu diganti).
    Mengembalikan (born, kb, kd, kekurangan terbesar)."""
    n = len(fa)
    born = np.zeros(n, bool); kb = np.full(n, -1); kd = np.full(n, NEVER)
    deaths = np.zeros(NF + 2, int); alive = 0
    short = 0
    for k in range(NF):
        alive -= deaths[k]
        need = tgt[k] - alive
        if cap is not None:
            need = min(need, int(cap[k]) + int(deaths[k]))
        if need <= 0:
            continue
        av = np.flatnonzero(~born & (fa <= k) & (fd > min(k + minlife, NF)))
        if exclude is not None and len(av):
            av = exclude(k, av)
        if len(av) == 0:
            short = max(short, need); continue
        m = min(need, len(av)); short = max(short, need - m)
        w = np.maximum(weight(k, av), 1e-9)
        keys = np.log(rng.random(len(av))) / w
        pick = av[np.argpartition(-keys, m - 1)[:m]]
        born[pick] = True; kb[pick] = k; kd[pick] = np.minimum(fd[pick], NEVER)
        np.add.at(deaths, np.minimum(kd[pick], NF + 1), 1)
        alive += m
    return born, kb, kd, int(short)


def _times(kb, kd):
    tb = np.where(kb <= 0, -1.0, kb / FPS - EPS)
    td = np.where(kd >= NF, 999.0, kd / FPS - EPS)
    return tb, td


def _alive_counts(b):
    born, kb, kd, _ = b
    c = np.zeros(NF + 2, int)
    np.add.at(c, np.maximum(kb[born], 0), 1); np.add.at(c, np.minimum(kd[born], NF + 1), -1)
    return np.cumsum(c)[:NF]


def cloth_for(group, tb, rng):
    """0 = ihram putih, 1 = campuran (wol/katun tak dicelup, busana negeri asal), 2 = gelap (abaya, kain luar gelap)."""
    tab = {
        'tawaf':     [(27, (0.62, 0.33, 0.05)), (50, (0.68, 0.17, 0.15)), (60, (0.70, 0.08, 0.22)), (999, (0.66, 0.06, 0.28))],
        'pelataran': [(27, (0.25, 0.62, 0.13)), (50, (0.40, 0.35, 0.25)), (60, (0.50, 0.15, 0.35)), (999, (0.45, 0.17, 0.38))],
        'galeri':    [(999, (0.50, 0.15, 0.35))],
    }[group]
    u = rng.random(len(tb)); out = np.zeros(len(tb))
    for i, t in enumerate(tb):
        p = next(pp for lim, pp in tab if t < lim)
        out[i] = 0 if u[i] < p[0] else (1 if u[i] < p[0] + p[1] else 2)
    return out


def _body_attrs(n, rng):
    hs = np.clip(rng.normal(1.665, 0.045, n), 1.58, 1.76) / BODY_H
    ws = rng.uniform(0.92, 1.06, n)
    return hs, ws


def _to_k(t):
    return np.clip(np.ceil(np.asarray(t, float) * FPS), -1, NEVER).astype(int)


def _cam_path(t0=0.0, t1=3.6, dt=0.1):
    return np.array([camera.at(t)[0][:2] for t in np.arange(t0, t1 + 1e-6, dt)])


# ---------------------------------------------------------------- tawaf

def tawaf(rng, F, cam):
    rings = np.arange(R_IN, _tab(R_TAWAF, 80) + 0.3, DR)
    r, a0, ring = [], [], []
    for j, rj in enumerate(rings):
        n = int(2 * math.pi * rj / DS)
        off = rng.random() * 2 * math.pi
        k = np.arange(n)
        a = off + 2 * math.pi * (k + rng.uniform(-0.05, 0.05, n)) / n
        jr = rng.uniform(0.0, 0.05, n) if j == 0 else rng.uniform(-0.03, 0.03, n)
        r.append(rj + jr); a0.append(a); ring.append(np.full(n, j))
    r = np.concatenate(r); a0 = np.concatenate(a0); ring = np.concatenate(ring)
    om_d = np.interp(rings, *V_DENSE) / rings * rng.uniform(0.96, 1.04, len(rings))
    om_f = V_FREE / rings * rng.uniform(0.92, 1.08, len(rings))
    om_d, om_f = om_d[ring], om_f[ring]
    # boleh lahir setelah lantai terbuka mencapai lingkarnya
    ts = np.array([a for a, _ in R_TAWAF]); Rs = np.array([b for _, b in R_TAWAF])
    t_ok = np.where(r <= Rs[0], 0.0, np.interp(r, Rs, ts))
    fa = np.ceil(t_ok * FPS).astype(int); fd = np.full(len(r), NEVER)
    tk, wd, wf = warp_tables()

    def pos(idx, t):
        th = a0[idx] + om_d[idx] * np.interp(t, tk, wd) + om_f[idx] * np.interp(t, tk, wf)
        re = F.r_eff(r[idx], th)
        return re * np.cos(th), re * np.sin(th)

    def weight(k, idx):
        L = 7.0 if k < 30 * FPS else 7.0 + 11.0 * min(1.0, (k / FPS - 30) / 30)
        return np.exp(-(r[idx] - R_IN) / L)

    # basis kamera pada kisi 0,125 dtk untuk aturan 0-10 dtk: tidak ada figur dekat yang lama di tengah bingkai
    tg = np.arange(0.0, 6.0 + 1e-6, 0.125); CB = []
    for t in tg:
        p, tgt, lens = camera.at(t)
        p = np.array(p, float); f = np.array(tgt, float) - p; f /= np.linalg.norm(f)
        rr = np.cross(f, [0, 0, 1.0]); rr /= np.linalg.norm(rr)
        CB.append((p, f, rr, lens / 36.0))

    def centred(idx, t0, span=2.0, box=0.12, depth=10.0):
        """Lama (dtk) tiap titik berada di kotak tengah |sx| < box dan lebih dekat dari depth, selama [t0, t0 + span]."""
        dur = np.zeros(len(idx))
        for i in np.flatnonzero((tg >= t0 - 1e-6) & (tg <= t0 + span + 1e-6)):
            p, f, rr, kk = CB[i]; x, y = pos(idx, tg[i])
            D = np.stack([x - p[0], y - p[1], np.full(len(x), 1.0 - p[2])], 1); z = D @ f
            dur += 0.125 * ((z > 0.3) & (z < depth) & (np.abs(D @ rr) < box * z / kk))
        return dur

    def exclude(k, idx):
        if k > 3.5 * FPS:
            return idx
        t = k / FPS; c = cam(t); x, y = pos(idx, t)
        dmin = 2.6 if k == 0 else 10.0          # tidak ada yang tumbuh dari lantai di depan lensa
        idx = idx[np.hypot(x - c[0], y - c[1]) > dmin]
        return idx[centred(idx, t) <= 0.4]

    born, kb, kd, short = greedy(fa, fd, target('tawaf'), weight, rng, exclude=exclude)
    s = np.flatnonzero(born)
    tb, td = _times(kb[s], kd[s])
    n = len(s); hs, ws = _body_attrs(n, rng)
    return dict(n=n, short=short, mode=np.zeros(n), r=r[s], a0=a0[s], om_d=om_d[s], om_f=om_f[s], tb=tb, td=td,
                hs=hs, ws=ws, cloth=cloth_for('tawaf', tb, rng),
                P=np.stack([r[s] * np.cos(a0[s]), r[s] * np.sin(a0[s]), np.zeros(n)], 1),
                off=np.zeros((n, 3)), fq=np.zeros(n), ph=np.full(n, 0.5), fw=np.full(n, 1e-3),
                yaw=rng.uniform(-0.12, 0.12, n), bob=np.full(n, 0.02))


# ---------------------------------------------------------------- pelataran

def _ell(x, y, rx, ry):
    r = math.radians(plan.ROT); u = x * math.cos(r) + y * math.sin(r); v = -x * math.sin(r) + y * math.cos(r)
    return (u / rx) ** 2 + (v / ry) ** 2 <= 1.0


def _rect(x, y, d, inset=1.5):
    u, v = plan.to_local(x, y)
    return (u > d['u0'] + inset) & (u < d['u1'] - inset) & (v > d['v0'] + inset) & (v < d['v1'] - inset)


_MP = {}


def _mp(rid):
    """(luar, [dalam]) cincin relasi multipolygon OSM."""
    if rid not in _MP:
        _MP[rid] = (osm.multipolygon_outers(rid, 'outer'), osm.multipolygon_outers(rid, 'inner'))
    return _MP[rid]


def _in_mp(x, y, mp):
    outs, ins = mp
    a = np.zeros(np.shape(x), bool)
    for o in outs: a |= _inpoly(x, y, o)
    for i in ins: a &= ~_inpoly(x, y, i)
    return a


def epochs():
    """Wilayah pelataran per zaman (fungsi x, y -> bool). Batas waktu dari lib/plan.py; plaza dari OSM
    (Western Haram Square r9331006 setelah Raja Fahd, North Haram Square r9331009 setelah perluasan utara)."""
    P = plan
    west, north = _mp(9331006), _mp(9331009)
    court = lambda d, ins=1.0: (lambda x, y: _ell(x, y, d['rx'] - ins, d['ry'] - ins))
    ott = lambda x, y: _rect(x, y, P.OTTOMAN)
    annex = lambda x, y: _rect(x, y, P.DAR_NADWA, 1.0) | _rect(x, y, P.BAB_IBRAHIM, 1.0)
    return [
        (0.0, P.UMAR_638['t'], court(P.COURT_630)),
        (P.UMAR_638['t'], P.UTSMAN_646['t'], court(P.UMAR_638, 1.3)),
        (P.UTSMAN_646['t'], P.ZUBAIR_684['t'], court(P.UTSMAN_646, 1.3)),
        (P.ZUBAIR_684['t'], P.WALID_709['t'], court(P.ZUBAIR_684, 1.3)),
        (P.WALID_709['t'], P.ABBASID['t_mansur'] + 1.0, court(P.WALID_709, 1.3)),
        (P.ABBASID['t_mansur'] + 1.0, P.DAR_NADWA['t'], lambda x, y: _rect(x, y, P.ABBASID)),
        (P.DAR_NADWA['t'], P.OTTOMAN['t0'] + 1.0, lambda x, y: _rect(x, y, P.ABBASID) | annex(x, y)),
        (P.OTTOMAN['t0'] + 1.0, 55.0, lambda x, y: ott(x, y) | annex(x, y)),
        (55.0, P.FAHD['t0'] + 2.0, ott),
        (P.FAHD['t0'] + 2.0, P.NORTH_EXP['t0'] + 3.0, lambda x, y: ott(x, y) | _in_mp(x, y, west)),
        (P.NORTH_EXP['t0'] + 3.0, 80.5, lambda x, y: ott(x, y) | _in_mp(x, y, west) | _in_mp(x, y, north)),
    ]


def _window(inside, E):
    """Jendela [a, d) detik dari deretan pertama zaman yang memuat titik."""
    n = inside.shape[1]; a = np.full(n, np.inf); d = np.full(n, np.inf)
    started = np.zeros(n, bool); done = np.zeros(n, bool)
    for e, (t0, t1, _) in enumerate(E):
        ins = inside[e]
        st = ins & ~started & ~done
        a[st] = t0; started |= st
        stop = started & ~done & ~ins
        d[stop] = t0; done |= stop
    d[started & ~done] = 999.0
    return a, d


def _lane_slots(lanes, rng, spacing):
    """Slot pejalan di lajur (awal, akhir, t0, t1, laju): semua slot satu lajur bergerak bersama dengan jarak tetap
    >= spacing, jadi tidak saling tabrak. Tinggi mengikuti medan secara linear dari awal ke akhir lajur."""
    P, off, fq, ph, fw, fa, fd = [], [], [], [], [], [], []
    for (a, b, t0, t1, v) in lanes:
        L = math.dist(a, b)
        n = int(L / spacing)
        if n < 1:
            continue
        k = np.arange(n)
        za, zb = float(terrain.height(*a)), float(terrain.height(*b))
        P.append(np.tile([a[0], a[1], za], (n, 1))); off.append(np.tile([b[0] - a[0], b[1] - a[1], zb - za], (n, 1)))
        fq.append(np.full(n, v / L)); ph.append((k + rng.uniform(0, 0.3, n)) / n); fw.append(np.full(n, min(0.3, 1.2 / L)))
        fa.append(np.full(n, _to_k(t0))); fd.append(np.full(n, _to_k(t1)))
    cat = np.concatenate
    return dict(n=sum(len(x) for x in fq), P=cat(P), off=cat(off), fq=cat(fq), ph=cat(ph), fw=cat(fw), fa=cat(fa), fd=cat(fd))


def pelataran(rng, F):
    E = epochs()
    camxy = _cam_path()
    tgt = target('pelataran')

    # --- sai: lajur lurus satu arah di Mas'a, sejak dtk 52 (lebar 40 m sejak dtk 66)
    ms = plan.MASA
    lanes = []
    for dx, t0 in [(2.0, 52), (4.5, 52), (7.0, 52), (-2.0, 52), (-4.5, 52), (-7.0, 52),
                   (10.0, 66), (13.0, 66), (16.0, 66), (-10.0, 66), (-13.0, 66), (-16.0, 66)]:
        ya, yb = (ms['y_safa'] + 3, ms['y_marwah'] - 3) if dx > 0 else (ms['y_marwah'] - 3, ms['y_safa'] + 3)
        lanes.append(((ms['x'] + dx, ya), (ms['x'] + dx, yb), t0 + rng.uniform(0, 1.0), 999.0, rng.uniform(1.0, 1.3)))
    sai = _lane_slots(lanes, rng, spacing=1.6)
    tt = np.arange(NF) / FPS
    t_sai = np.where(tt < 52, 0, np.rint(tgt * 0.08 * np.clip((tt - 52) / 2.0, 0, 1))).astype(int)

    # --- pejalan: jalur radial dari pintu ke tepi tawaf (dua lajur berlawanan arah), plaza: kisi lajur
    lanes = []
    for e, (t0, t1, reg) in enumerate(E):
        if t0 >= 55.0:          # sejak perluasan mataf: pejalan hanya di plaza dan Mas'a
            continue
        t1c = min(t1, 55.0); cuts = [t0]
        while cuts[-1] < t1c - 1e-6:          # lajur diperbarui tiap tepi tawaf maju 3 m
            ta = tn = cuts[-1]
            while tn < t1c and _tab(R_TAWAF, tn) - _tab(R_TAWAF, ta) < 3.0:
                tn += 0.25
            cuts.append(min(tn, t1c))
        for ca, cb in zip(cuts[:-1], cuts[1:]):
            for bdeg in PATHS:
                th = math.radians(90 - bdeg); c, s = math.cos(th), math.sin(th)
                ra = float(np.max(F.outer(np.full(9, th), np.linspace(ca, cb, 9)))) + 1.6
                rr = np.arange(ra, 260, 0.25)
                ok = reg(rr * c, rr * s)
                if not ok[0]:
                    continue
                rb = rr[np.argmin(ok)] - 1.0 if not ok.all() else rr[-1]
                if rb - ra < 4.0:
                    continue
                nx, ny = -s, c
                tend = cb - rng.uniform(0, 0.6)
                for o, (r0, r1) in ((0.45, (rb, ra)), (-0.45, (ra, rb))):
                    lanes.append(((r0 * c + o * nx, r0 * s + o * ny), (r1 * c + o * nx, r1 * s + o * ny),
                                  ca - 0.7 if ca > t0 else ca, tend, rng.uniform(0.5, 0.85)))
    for rid, t0, axis in ((9331006, plan.FAHD['t0'] + 2.0, 'u'), (9331009, plan.NORTH_EXP['t0'] + 3.0, 'v')):
        mp = _mp(rid)
        s_ = np.arange(-700, 700, 0.5)
        for k in range(-80, 80):
            c0 = 9.0 * k + 4.5
            uu, vv = (s_, np.full_like(s_, c0)) if axis == 'u' else (np.full_like(s_, c0), s_)
            xs, ys = plan.to_world(uu, vv)
            ins = _in_mp(xs, ys, mp)
            if not ins.any():
                continue
            edges = np.flatnonzero(np.diff(np.concatenate([[0], ins.astype(int), [0]])))
            for i0, i1 in zip(edges[::2], edges[1::2]):
                if (i1 - i0) * 0.5 < 12:
                    continue
                for o, rev in ((0.45, False), (-0.45, True)):
                    a_ = (uu[i0] + 0.5, vv[i0] + o) if axis == 'u' else (uu[i0] + o, vv[i0] + 0.5)
                    b_ = (uu[i1 - 1] - 0.5, vv[i1 - 1] + o) if axis == 'u' else (uu[i1 - 1] + o, vv[i1 - 1] - 0.5)
                    pa, pb = plan.to_world(*a_), plan.to_world(*b_)
                    if rev: pa, pb = pb, pa
                    lanes.append((pa, pb, t0 + rng.uniform(0, 1.5), 999.0, rng.uniform(0.7, 1.1)))
    walk = _lane_slots(lanes, rng, spacing=1.5)
    near = np.zeros(walk['n'], bool)          # tidak ada pejalan yang lewat dekat kamera rendah (dtk 0-3,6)
    for u in np.linspace(0, 1, 9):
        p = walk['P'][:, :2] + walk['off'][:, :2] * u
        near |= np.min(np.hypot(p[:, None, 0] - camxy[None, :, 0], p[:, None, 1] - camxy[None, :, 1]), 1) < 8.0
    walk['fa'] = np.where(near, np.maximum(walk['fa'], _to_k(3.7)), walk['fa'])

    # --- diam: kisi bergetar di halaman (sumbu masjid) + plaza, menjauhi garis jalur
    uu, vv = np.meshgrid(np.arange(-102, 78, 0.9), np.arange(-98, 142, 0.9))
    uu = uu.ravel() + rng.uniform(-0.17, 0.17, uu.size); vv = vv.ravel() + rng.uniform(-0.17, 0.17, vv.size)
    xs, ys = plan.to_world(uu, vv)
    pts = [np.stack([xs, ys], 1)]
    for rid, (x0, x1, y0, y1) in ((9331006, (-540, 64, -390, 178)), (9331009, (-476, 26, 130, 550))):
        gx, gy = np.meshgrid(np.arange(x0, x1, 1.6), np.arange(y0, y1, 1.6))
        gx = gx.ravel() + rng.uniform(-0.3, 0.3, gx.size); gy = gy.ravel() + rng.uniform(-0.3, 0.3, gy.size)
        m = _in_mp(gx, gy, _mp(rid))
        pts.append(np.stack([gx[m], gy[m]], 1))
    pts = np.concatenate(pts); x, y = pts[:, 0], pts[:, 1]
    rr = np.hypot(x, y); th = np.arctan2(y, x)
    keep = rr > 9.0
    for bdeg in PATHS:            # jauh dari garis jalur radial
        a = math.radians(90 - bdeg); along = x * math.cos(a) + y * math.sin(a); perp = np.abs(-x * math.sin(a) + y * math.cos(a))
        keep &= ~((along > 5) & (perp < 1.3))
    ul, vl = plan.to_local(x, y)  # jauh dari lajur plaza
    lane_d = lambda c: np.abs((c - 4.5) - 9.0 * np.round((c - 4.5) / 9.0))
    keep &= ~(_in_mp(x, y, _mp(9331006)) & (lane_d(vl) < 1.3)) & ~(_in_mp(x, y, _mp(9331009)) & (lane_d(ul) < 1.3))
    x, y, rr, th = x[keep], y[keep], rr[keep], th[keep]
    inside = np.array([reg(x, y) for _, _, reg in E])
    a, d = _window(inside, E)
    tsw = np.full(len(rr), np.inf); m = rr < 75
    tsw[m] = F.t_swallow(rr[m], th[m], 1.35)
    d = np.minimum(d, np.where(np.isneginf(tsw), -1.0, tsw))
    nearcam = np.min(np.hypot(x[:, None] - camxy[None, :, 0], y[:, None] - camxy[None, :, 1]), 1) < 8.0
    a = np.where(nearcam, np.maximum(a, 3.7), a)
    stat = dict(n=len(x), P=np.stack([x, y, np.zeros(len(x))], 1), fa=_to_k(a), fd=_to_k(d), r=rr, th=th)
    plaza = rr > 110

    # --- simulasi: sai -> pejalan (22 %) -> diam (sisanya). Sai dan pejalan hanya mengambil pertambahan jumlah,
    #     jadi kelompok diam tidak pernah perlu dikurangi.
    grow = np.maximum(np.diff(np.concatenate([[0], tgt])), 0); grow[0] = tgt[0]
    b_sai = greedy(sai['fa'], sai['fd'], t_sai, lambda k, i: np.ones(len(i)), rng, cap=grow)
    al_sai = _alive_counts(b_sai)
    t_walk = np.rint((tgt - al_sai) * 0.22).astype(int)
    cap_w = np.maximum(grow - np.maximum(np.diff(np.concatenate([[0], al_sai])), 0), 0); cap_w[0] = t_walk[0]
    b_walk = greedy(walk['fa'], walk['fd'], t_walk, lambda k, i: np.ones(len(i)), rng, cap=cap_w)
    al_walk = _alive_counts(b_walk)

    def w_stat(k, idx):
        edge = F.outer(stat['th'][idx], k / FPS)
        w = 1.0 + 3.0 * np.exp(-np.maximum(stat['r'][idx] - edge, 0) / 5.0)
        return np.where(plaza[idx], 0.35, w)

    b_stat = greedy(stat['fa'], stat['fd'], tgt - al_sai - al_walk, w_stat, rng)
    out = []
    for grp, b in ((sai, b_sai), (walk, b_walk), (stat, b_stat)):
        born, kb, kd, short = b
        s = np.flatnonzero(born); tb, td = _times(kb[s], kd[s]); n = len(s)
        P = grp['P'][s].copy()
        if 'off' in grp:
            off = grp['off'][s]; fq = grp['fq'][s]; ph = grp['ph'][s]; fw = grp['fw'][s]
            yaw = np.arctan2(off[:, 1], off[:, 0]); bob = np.full(n, 0.02)
        else:
            P[:, 2] = terrain.height(P[:, 0], P[:, 1]) if n else 0
            off = np.zeros((n, 3)); fq = np.zeros(n); ph = np.full(n, 0.5); fw = np.full(n, 1e-3)
            yaw = np.arctan2(-P[:, 1], -P[:, 0]) + rng.normal(0, 0.45, n); bob = np.zeros(n)
        hs, ws = _body_attrs(n, rng)
        out.append(dict(n=n, short=short, mode=np.ones(n), r=np.zeros(n), a0=np.zeros(n), om_d=np.zeros(n), om_f=np.zeros(n),
                        tb=tb, td=td, hs=hs, ws=ws, cloth=cloth_for('pelataran', tb, rng), P=P, off=off, fq=fq, ph=ph, fw=fw,
                        yaw=yaw, bob=bob))
    res = {k: np.concatenate([o[k] for o in out]) for k in out[0] if k not in ('n', 'short')}
    res['n'] = sum(o['n'] for o in out); res['short'] = [o['short'] for o in out]
    res['parts'] = [o['n'] for o in out]
    return res


# ---------------------------------------------------------------- galeri

def galeri(rng):
    """Lantai atas galeri Saudi (z 10 dan 20 m): pita Saudi pertama r 80-150 m di luar serambi Utsmani (OSM r12795517),
    sayap Raja Fahd (r18852997), gedung utara (r13020659). Duduk/berdiri menghadap Ka'bah."""
    out_, in_ = _mp(12795517)
    fahd, north = _mp(18852997), _mp(13020659)
    uu, vv = np.meshgrid(np.arange(-300, 200, 1.1), np.arange(-260, 420, 1.1))
    uu = uu.ravel() + rng.uniform(-0.1, 0.1, uu.size); vv = vv.ravel() + rng.uniform(-0.1, 0.1, vv.size)
    x, y = plan.to_world(uu, vv)
    rr = np.hypot(x, y)
    in_fahd = _in_mp(x, y, fahd); in_north = _in_mp(x, y, north)
    band = _in_mp(x, y, (out_, [])) & ~_in_mp(x, y, (in_, [])) & (rr >= 80) & (rr <= 150) & ~in_fahd
    t0 = np.where(band, 55.0, np.where(in_fahd, plan.FAHD['t1'] - 0.5, np.where(in_north, plan.NORTH_EXP['t1'] - 1.0, np.inf)))
    m = np.isfinite(t0)
    x, y, rr, t0 = x[m], y[m], rr[m], t0[m]
    x = np.concatenate([x, x]); y = np.concatenate([y, y]); rr = np.concatenate([rr, rr]); t0 = np.concatenate([t0, t0])
    z = np.concatenate([np.full(m.sum(), 10.0), np.full(m.sum(), 20.0)])
    fa = _to_k(t0); fd = np.full(len(x), NEVER)
    born, kb, kd, short = greedy(fa, fd, target('galeri'), lambda k, i: 1.0 + 1.5 * np.exp(-(rr[i] - 80) / 30.0), rng)
    s = np.flatnonzero(born); n = len(s); tb, td = _times(kb[s], kd[s]); hs, ws = _body_attrs(n, rng)
    P = np.stack([x[s], y[s], z[s]], 1)
    return dict(n=n, short=short, mode=np.ones(n), r=np.zeros(n), a0=np.zeros(n), om_d=np.zeros(n), om_f=np.zeros(n),
                tb=tb, td=td, hs=hs, ws=ws, cloth=cloth_for('galeri', tb, rng), P=P, off=np.zeros((n, 3)), fq=np.zeros(n),
                ph=np.full(n, 0.5), fw=np.full(n, 1e-3), yaw=np.arctan2(-P[:, 1], -P[:, 0]) + rng.normal(0, 0.2, n), bob=np.zeros(n))


# ---------------------------------------------------------------- Blender: tubuh, tabel, node group

def _body(name, mat, coll):
    """Kapsul elips polos: lebar 0,45 m (sumbu Y lokal), tebal 0,30 m (X = arah hadap), tinggi 1,70 m. Tanpa kepala."""
    prof = [(0.0, 0.90), (0.12, 1.0), (1.30, 1.0), (1.44, 0.94), (1.56, 0.80), (1.64, 0.56), (1.69, 0.25)]
    seg = 8
    bm = bmesh.new(); rings = []
    for z, s in prof:
        rings.append([bm.verts.new((BODY_D / 2 * s * math.cos(2 * math.pi * i / seg), BODY_W / 2 * s * math.sin(2 * math.pi * i / seg), z))
                      for i in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bm.faces.new(list(reversed(rings[0])))
    top = bm.verts.new((0, 0, BODY_H))
    for i in range(seg):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % seg], top))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    ob.hide_render = True; ob.hide_viewport = True
    return ob


def _lookup(B, coll):
    me = bpy.data.meshes.new('crowd_batas')
    co = np.stack([B, np.arange(len(B)) * 0.01, np.zeros(len(B))], 1).astype(np.float32)
    me.vertices.add(len(B)); me.vertices.foreach_set('co', co.ravel())
    ob = bpy.data.objects.new('crowd_batas', me); coll.objects.link(ob)
    ob.hide_render = True; ob.hide_viewport = True
    return ob


class _G:
    def __init__(s, ng):
        s.N, s.L = ng.nodes, ng.links

    def node(s, typ, **kw):
        n = s.N.new(typ)
        for k, v in kw.items(): setattr(n, k, v)
        return n

    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.L.new(v, sock)
        else: sock.default_value = v

    def m(s, op, a, b=None, c=None):
        n = s.node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None: s.put(n.inputs[i], v)
        return n.outputs[0]

    def v(s, op, a, b=None, sc=None):
        n = s.node('ShaderNodeVectorMath', operation=op)
        s.put(n.inputs[0], a)
        if b is not None: s.put(n.inputs[1], b)
        if sc is not None: s.put(n.inputs[3], sc)
        return n.outputs[1] if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT') else n.outputs[0]

    def attr(s, name, typ='FLOAT'):
        n = s.node('GeometryNodeInputNamedAttribute', data_type=typ); n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def xyz(s, x, y, z):
        n = s.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)): s.put(n.inputs[i], v)
        return n.outputs[0]

    def sep(s, vec):
        n = s.node('ShaderNodeSeparateXYZ'); s.put(n.inputs[0], vec); return n.outputs

    def c01(s, a):
        return s.m('MINIMUM', s.m('MAXIMUM', a, 0.0), 1.0)


INPUTS = [('Lookup', 'NodeSocketObject', None), ('Camera', 'NodeSocketObject', None),
          ('Body White', 'NodeSocketObject', None), ('Body Mixed', 'NodeSocketObject', None), ('Body Dark', 'NodeSocketObject', None),
          ('r_in', 'NodeSocketFloat', R_IN), ('W', 'NodeSocketFloat', W_FALL), ('N', 'NodeSocketFloat', float(NLOOK)),
          ('T dense', 'NodeSocketFloat', 0.0), ('T free', 'NodeSocketFloat', 0.0),
          ('Obstacle 1', 'NodeSocketVector', None), ('Radius 1', 'NodeSocketFloat', 0.0), ('Split 1', 'NodeSocketFloat', 0.0),
          ('Obstacle 2', 'NodeSocketVector', None), ('Radius 2', 'NodeSocketFloat', 0.0), ('Split 2', 'NodeSocketFloat', 0.0),
          ('Camera radius', 'NodeSocketFloat', 2.0)]


def node_group():
    ng = bpy.data.node_groups.get('crowd_gn')
    if ng:
        return ng
    ng = bpy.data.node_groups.new('crowd_gn', 'GeometryNodeTree')
    it = ng.interface
    it.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for nm, typ, dv in INPUTS:
        sk = it.new_socket(nm, in_out='INPUT', socket_type=typ)
        if dv is not None: sk.default_value = dv
    it.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    g = _G(ng); gi = g.node('NodeGroupInput'); go = g.node('NodeGroupOutput'); IN = gi.outputs
    TAU = 2 * math.pi
    t = g.m('DIVIDE', g.m('SUBTRACT', g.node('GeometryNodeInputSceneTime').outputs['Frame'], 1.0), float(FPS))
    tb, td = g.attr('tb'), g.attr('td')
    alive = g.m('MULTIPLY', g.m('LESS_THAN', tb, t), g.m('LESS_THAN', t, td))
    dele = g.node('GeometryNodeDeleteGeometry', domain='POINT')
    g.put(dele.inputs['Geometry'], IN['Geometry']); g.put(dele.inputs['Selection'], g.m('LESS_THAN', alive, 0.5))
    mode = g.attr('mode')
    # --- tawaf: putaran + batas Hijr/Ka'bah (tabel B) + jalan pintas radial di sekitar rintangan dan kamera
    theta = g.m('MULTIPLY_ADD', g.attr('om_d'), IN['T dense'], g.m('MULTIPLY_ADD', g.attr('om_f'), IN['T free'], g.attr('a0')))
    fi = g.m('MULTIPLY', g.m('FRACT', g.m('DIVIDE', theta, TAU)), IN['N'])
    i0 = g.m('FLOOR', fi); i1 = g.m('ADD', i0, 1.0); fr = g.m('SUBTRACT', fi, i0)
    oi = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.put(oi.inputs['Object'], IN['Lookup'])
    px = g.sep(g.node('GeometryNodeInputPosition').outputs[0])[0]
    Bv = []
    for idx in (i0, i1):
        si = g.node('GeometryNodeSampleIndex', data_type='FLOAT', domain='POINT', clamp=True)
        g.put(si.inputs['Geometry'], oi.outputs['Geometry']); g.put(si.inputs['Value'], px); g.put(si.inputs['Index'], idx)
        Bv.append(si.outputs[0])
    B = g.m('MULTIPLY_ADD', g.m('SUBTRACT', Bv[1], Bv[0]), fr, Bv[0])
    r = g.attr('r')

    def reff(x):          # jari-jari nyata lingkar nominal x setelah dorongan Hijr/Ka'bah (= Field.r_eff)
        kk = g.m('MAXIMUM', g.m('SUBTRACT', 1.0, g.m('DIVIDE', g.m('SUBTRACT', x, IN['r_in']), IN['W'])), 0.0)
        return g.m('MULTIPLY_ADD', g.m('SUBTRACT', B, IN['r_in']), kk, x)

    def radial(c, R, split, r_cur, r_nom, S_in):      # = radial_map()
        cx, cy, _ = g.sep(c)
        rc = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', cx, cx), g.m('MULTIPLY', cy, cy)))
        d = g.m('SUBTRACT', theta, g.m('ARCTAN2', cy, cx))
        cs, sn = g.m('COSINE', d), g.m('SINE', d)
        u = g.m('DIVIDE', g.m('ABSOLUTE', g.m('MULTIPLY', rc, sn)), g.m('MULTIPLY', g.m('MAXIMUM', R, 1e-3), BUMP_W))
        on = g.m('MULTIPLY', g.m('GREATER_THAN', cs, 0.0), g.m('GREATER_THAN', R, 1e-3))
        h = g.m('MULTIPLY', g.m('MULTIPLY', R, g.m('MAXIMUM', g.m('SUBTRACT', 1.0, g.m('MULTIPLY', u, u)), 0.0)), on)
        v = g.c01(g.m('DIVIDE', g.m('SUBTRACT', u, 1.0), 0.5))
        w = g.m('MULTIPLY', g.m('SUBTRACT', 1.0, g.m('MULTIPLY', g.m('MULTIPLY', v, v), g.m('SUBTRACT', 3.0, g.m('MULTIPLY', v, 2.0)))), on)
        s_c = g.m('MULTIPLY', rc, cs)
        sb = g.m('SUBTRACT', S_in, B)
        t_in = g.m('MAXIMUM', g.m('SUBTRACT', s_c, h), g.m('MULTIPLY_ADD', sb, 0.3, B))
        inm = g.m('MULTIPLY_ADD', g.m('SUBTRACT', r_cur, B), g.m('DIVIDE', g.m('SUBTRACT', t_in, B), g.m('MAXIMUM', sb, 1e-3)), B)
        t_out = g.m('ADD', s_c, h)
        L = g.m('ADD', g.m('MAXIMUM', g.m('MULTIPLY', R, L_FAC), g.m('MULTIPLY_ADD', R, 3.0, g.m('SUBTRACT', t_out, S_in))), 1e-3)
        lin = g.m('MULTIPLY_ADD', g.m('SUBTRACT', r_cur, S_in), g.m('DIVIDE', g.m('SUBTRACT', g.m('ADD', S_in, L), t_out), L), t_out)
        beyond = g.m('GREATER_THAN', r_cur, g.m('ADD', S_in, L))
        outm = g.m('MULTIPLY_ADD', g.m('SUBTRACT', r_cur, lin), beyond, lin)
        side = g.m('GREATER_THAN', r_nom, g.m('SUBTRACT', split, 1e-4))
        phi = g.m('MULTIPLY_ADD', g.m('SUBTRACT', outm, inm), side, inm)
        return g.m('MULTIPLY_ADD', g.m('SUBTRACT', phi, r_cur), w, r_cur)

    re = reff(r)
    S1 = reff(IN['Split 1']); S2 = reff(IN['Split 2'])
    S2 = radial(IN['Obstacle 1'], IN['Radius 1'], IN['Split 1'], S2, IN['Split 2'], S1)
    re = radial(IN['Obstacle 1'], IN['Radius 1'], IN['Split 1'], re, r, S1)
    re = radial(IN['Obstacle 2'], IN['Radius 2'], IN['Split 2'], re, r, S2)
    # kamera rendah (dtk 0-2): figur di dekat lensa menyingkir ke dalam (sisi Ka'bah)
    co = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.put(co.inputs['Object'], IN['Camera'])
    ccx, ccy, ccz = g.sep(co.outputs['Location'])
    rcam = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', ccx, ccx), g.m('MULTIPLY', ccy, ccy)))
    Rc = g.m('MULTIPLY', IN['Camera radius'], g.c01(g.m('SUBTRACT', 3.0, ccz)))
    Sc = reff(rcam)
    Sc = radial(IN['Obstacle 1'], IN['Radius 1'], IN['Split 1'], Sc, rcam, S1)
    Sc = radial(IN['Obstacle 2'], IN['Radius 2'], IN['Split 2'], Sc, rcam, S2)
    re = radial(co.outputs['Location'], Rc, rcam, re, r, Sc)
    p_orb = g.xyz(g.m('MULTIPLY', re, g.m('COSINE', theta)), g.m('MULTIPLY', re, g.m('SINE', theta)), 0.0)
    # --- pejalan / diam: lajur satu arah
    p0 = g.node('GeometryNodeInputPosition').outputs[0]
    frc = g.m('FRACT', g.m('MULTIPLY_ADD', t, g.attr('fq'), g.attr('ph')))
    p_walk = g.v('ADD', p0, g.v('SCALE', g.attr('off', 'FLOAT_VECTOR'), sc=frc))
    fwid = g.attr('fw')
    s_walk = g.m('MULTIPLY', g.c01(g.m('DIVIDE', frc, fwid)), g.c01(g.m('DIVIDE', g.m('SUBTRACT', 1.0, frc), fwid)))
    P = g.v('ADD', g.v('SCALE', p_orb, sc=g.m('SUBTRACT', 1.0, mode)), g.v('SCALE', p_walk, sc=mode))
    # --- langkah: naik turun kecil dan goyang badan
    hs, bob = g.attr('hs'), g.attr('bob')
    phase = g.m('MULTIPLY', hs, 137.0)
    P = g.v('ADD', P, g.xyz(0.0, 0.0, g.m('MULTIPLY', bob, g.m('ABSOLUTE', g.m('SINE', g.m('MULTIPLY_ADD', t, 11.94, phase))))))
    sp = g.node('GeometryNodeSetPosition'); g.put(sp.inputs['Geometry'], dele.outputs['Geometry']); g.put(sp.inputs['Position'], P)
    yaw = g.m('ADD', g.attr('yaw'), g.m('MULTIPLY', g.m('SUBTRACT', 1.0, mode), g.m('ADD', theta, math.pi / 2)))
    roll = g.m('MULTIPLY', g.m('MULTIPLY', bob, 2.0), g.m('SINE', g.m('MULTIPLY_ADD', t, 5.97, phase)))
    rot = g.node('FunctionNodeEulerToRotation'); g.put(rot.inputs[0], g.xyz(roll, 0.0, yaw))
    grow = g.c01(g.m('DIVIDE', g.m('SUBTRACT', t, tb), GROW)); shrink = g.c01(g.m('DIVIDE', g.m('SUBTRACT', td, t), GROW))
    sc = g.m('MULTIPLY', g.m('MINIMUM', grow, shrink), s_walk)
    wsc = g.m('MULTIPLY', g.attr('ws'), sc)
    scale = g.xyz(wsc, wsc, g.m('MULTIPLY', hs, sc))
    cloth = g.attr('cloth')
    join = g.node('GeometryNodeJoinGeometry')
    for kk, nm in enumerate(('Body White', 'Body Mixed', 'Body Dark')):
        bo = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.put(bo.inputs['Object'], IN[nm])
        iop = g.node('GeometryNodeInstanceOnPoints')
        g.put(iop.inputs['Points'], sp.outputs['Geometry']); g.put(iop.inputs['Instance'], bo.outputs['Geometry'])
        g.put(iop.inputs['Selection'], g.m('COMPARE', cloth, float(kk), 0.25))
        g.put(iop.inputs['Rotation'], rot.outputs[0]); g.put(iop.inputs['Scale'], scale)
        g.L.new(iop.outputs[0], join.inputs[0])
    g.L.new(join.outputs[0], go.inputs['Geometry'])
    return ng


ATTRS = ['mode', 'r', 'a0', 'om_d', 'om_f', 'tb', 'td', 'hs', 'ws', 'cloth', 'fq', 'ph', 'fw', 'yaw', 'bob', 'pid']


def _cloud(name, d, coll, pid0):
    n = d['n']
    me = bpy.data.meshes.new(name)
    me.vertices.add(n); me.vertices.foreach_set('co', d['P'].astype(np.float32).ravel())
    d = dict(d); d['pid'] = pid0 + np.arange(n)
    for a in ATTRS:
        at = me.attributes.new(a, 'FLOAT', 'POINT'); at.data.foreach_set('value', np.asarray(d[a], np.float32))
    at = me.attributes.new('off', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', d['off'].astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    return ob


def _inp(mod, name):
    ident = next(i.identifier for i in mod.node_group.interface.items_tree
                 if getattr(i, 'in_out', '') == 'INPUT' and i.name == name)
    return getattr(mod.properties.inputs, ident)


def _key(sock, f, v):
    sock.value = v; sock.keyframe_insert('value', frame=f)


def _set_interp(ob, interp='LINEAR'):
    ad = ob.animation_data
    if ad and ad.action:
        for fc in era._fcurves(ad.action):
            if 'properties.inputs' in fc.data_path:
                for kp in fc.keyframe_points: kp.interpolation = interp


def build(scene):
    import time
    t0 = time.time()
    coll = geo.coll(NAME)
    rng = np.random.default_rng(SEED)
    B = boundary_table(); F = Field(B)
    cam = lambda t: camera.at(t)[0]
    groups = [('crowd_tawaf', tawaf(rng, F, cam)), ('crowd_pelataran', pelataran(rng, F)), ('crowd_galeri', galeri(rng))]
    print(f'[crowd] titik dipilih {time.time() - t0:.1f} dtk: ' + ', '.join(f"{n} {d['n']} (kurang {d['short']})" for n, d in groups), flush=True)
    bodies = [_body('crowd_tubuh_putih', M('crowd_white'), coll), _body('crowd_tubuh_campuran', M('crowd_mixed'), coll),
              _body('crowd_tubuh_gelap', M('crowd_dark'), coll)]
    look = _lookup(B, coll)
    ng = node_group()
    tk, wd, wf = warp_tables()
    for gi, (name, d) in enumerate(groups):
        ob = _cloud(name, d, coll, gi * 1_000_000)
        mod = ob.modifiers.new('crowd_gn', 'NODES'); mod.node_group = ng
        _inp(mod, 'Lookup').value = look; _inp(mod, 'Camera').value = scene.camera
        for nm, bo in zip(('Body White', 'Body Mixed', 'Body Dark'), bodies):
            _inp(mod, nm).value = bo
        if name == 'crowd_tawaf':
            sd, sf = _inp(mod, 'T dense'), _inp(mod, 'T free')
            for tt, a, b in zip(tk, wd, wf):
                _key(sd, era.frame(tt), float(a)); _key(sf, era.frame(tt), float(b))
            for i, (_, c, keys) in enumerate(F.obs):
                _inp(mod, f'Obstacle {i + 1}').value = (c[0], c[1], 0.0)
                _inp(mod, f'Split {i + 1}').value = F.split[i]
                rk = _inp(mod, f'Radius {i + 1}')
                for tt, v in keys:
                    _key(rk, era.frame(tt), v)
            _set_interp(ob)
        t_first = float(np.min(d['tb'])) if d['n'] else 0.0
        era.span(ob, t_in=t_first if t_first > 0 else None, mode_in='pop')
        ob['jumlah_titik'] = int(d['n'])
    coll['atlas'] = 'jamaah'
    print(f'[crowd] selesai {time.time() - t0:.1f} dtk', flush=True)
