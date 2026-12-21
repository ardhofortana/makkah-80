"""Permukiman dan pagar awal, kualitas final (tahap 4): rumah abad ke-7 dan dinding Umar / serambi Utsman babak 1
(dtk 0-10,5). Menggantikan greybox.early bila disebut di --detail.

Denah, tapak rumah, masa hidup, jadwal pembongkaran, lorong (termasuk lorong kamera dtk 1,4-6) dan penjaga jalur
kamera diambil utuh dari greybox.early (fungsi yang sama dipanggil dengan urutan acak yang sama, jadi rumahnya
identik); modul ini hanya mengganti geometrinya (BRIEF 4, 6, 7):

- dinding tebal berkisi: miring ke dalam (batter) dan sedikit condong per sisi, sudut membulat, permukaan tidak
  rata, alas batu (sebagian rumah bata lumpur), kaki dinding terkikis, sisa plester lumpur, parapet tidak sama
  tinggi dengan puncak aus, atap datar lumpur dengan lubang naik;
- bahan menurut greybox MATS (proporsinya sama): 'mud' -> bata lumpur terbuka, 'stone_dark' -> batu kering (puncak
  sebagian ditutup lumpur), 'plaster' -> plester LUMPUR (BRIEF 7: plester kapur baru abad ke-10);
- ujung balok batang kurma menonjol di bawah atap (instans GN), talang kayu, ikat pelepah, naungan pelepah dan
  tangga di sebagian atap;
- pintu berceruk dengan ambang kayu dan daun papan (sebagian terbuka ke ruang gelap), jendela kecil tinggi, tenda
  pelepah/kain di atas sebagian pintu; sebagian rumah besar satu lantai punya halaman berdinding dengan gerbang;
- perabot jalan jarang (kendi, keranjang, bangku batu, batu naik, tiang tambat), di-instans.
Tingkat detail menurut jarak ke jalur kamera babak 1: < NEAR m penuh, selebihnya bentuk dan bukaan sederhana.

Kontrak physika: rumah gelombang Umar (physika='runtuh_debu') satu objek per rumah, semua bagiannya mesh nyata
(tanpa modifier), cangkang tertutup, asal di dasar, properti t_collapse (= t_out, detik film mulai hilang) dan
house_h (tinggi mesh m); era.span sama dengan kotak abu-abu (drop). Perabot di sekitarnya di objek
perabot_umar_<t> (tenggelam bersama rumahnya). Dinding Umar dtk 8,5 (lampu minyak di atasnya, instans), serambi
kayu Utsman dtk 10,2 (tiang batang kurma, balok, kasau, atap pelepah dan lumpur). Serambi Ibnu Zubair dan al-Walid
(sesudah babak 1) tetap kotak abu-abu (greybox.early).
"""
import math, random, time
import numpy as np
import bpy
from lib import era, geo, terrain, camera
from greybox import early as gb
from detail import early_parts as P

NAME = 'early'
SEED = gb.SEED
NEAR = 40.0                   # rumah sedekat ini ke jalur kamera babak 1 mendapat geometri penuh (README: dekat)
T_ACT = 10.5                  # akhir babak 1
CAM_CLEAR = 1.6               # tambahan di atas atap harus sejauh ini di bawah kamera
# bahan dinding per bahan kotak abu-abu (proporsi greybox MATS tetap). 'plaster' di babak 630 = plester LUMPUR
# (BRIEF 7: plester kapur baru abad ke-10), jadi tiga rupa: bata lumpur terbuka, batu kering, dinding berplester lumpur.
WALL_MAT = {'mud': 'mudbrick', 'stone_dark': 'dry_stone', 'plaster': 'mud'}
MID_ROOF = 80.0               # rumah menengah sedekat ini mendapat isi atap (instans) dan lubang atap
TAU = 2 * math.pi


# ---------------------------------------------------------------------------------------------------- konteks

def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))

def _ccw(poly):
    return list(poly) if _area(poly) > 0 else list(poly)[::-1]

def _q(z, step=0.05):
    return round(z / step) * step


class Ctx:
    """Indeks ruang rumah (untuk 'keterbukaan' sisi), sampel kamera babak 1 dan seluruh dtk 0-27."""

    def __init__(self, houses):
        self.houses = houses
        self.cell = 8.0; self.grid = {}
        for h in houses:
            xs = [p[0] for p in h['poly']]; ys = [p[1] for p in h['poly']]
            for i in range(int(math.floor(min(xs) / self.cell)), int(math.floor(max(xs) / self.cell)) + 1):
                for j in range(int(math.floor(min(ys) / self.cell)), int(math.floor(max(ys) / self.cell)) + 1):
                    self.grid.setdefault((i, j), []).append(h)
        self.ts = np.arange(0.0, T_ACT + 1e-6, 0.1)
        self.cams = np.array([camera.at(float(t))[0] for t in self.ts])
        self.ts27 = np.arange(0.0, 27.5, 0.05)
        self.cams27 = np.array([camera.at(float(t))[0] for t in self.ts27])
        low = self.cams[self.cams[:, 2] < 4.5]
        self.low_cams = low[:, :2]

    def occupied(self, x, y, skip):
        for h in self.grid.get((int(math.floor(x / self.cell)), int(math.floor(y / self.cell))), ()):
            if h is not skip and gb._inside(h['poly'], x, y, 0.05):
                return True
        return False

    def openness(self, p0, p1, n, h):
        """Jarak bebas (m, maks 5) di depan sisi p0-p1 ke arah normal luar n."""
        best = 5.0
        for u in (0.25, 0.5, 0.75):
            m = p0 + (p1 - p0) * u
            for dd in (0.4, 0.8, 1.2, 1.6, 2.0, 2.5, 3.0, 4.0):
                c = m + n * dd
                if self.occupied(c[0], c[1], h):
                    best = min(best, dd - 0.4); break
        return best

    def near_low_cam(self, x, y, r=2.2):
        """Titik di tanah dekat jalur kamera rendah (z < 4,5 m) babak 1."""
        if not len(self.low_cams):
            return False
        return bool((np.hypot(self.low_cams[:, 0] - x, self.low_cams[:, 1] - y) < r).any())


def _prep(ctx, houses):
    """Jarak ke kamera babak 1 (tingkat detail), kamera terendah di atas rumah (batas tambahan atap), tanah."""
    for i, h in enumerate(houses):
        h['idx'] = i
        Pp = np.array(h['poly']); end = h['t_out'] + h['dur']
        lo = np.array([Pp[:, 0].min(), Pp[:, 1].min(), h['z0']]); hi = np.array([Pp[:, 0].max(), Pp[:, 1].max(), h['top']])
        m = ctx.ts < end
        h['dist'] = float(np.linalg.norm(np.maximum(0, np.maximum(lo - ctx.cams[m], ctx.cams[m] - hi)), axis=1).min())
        h['near'] = h['dist'] < NEAR
        m = (ctx.ts27 < end) & (ctx.cams27[:, 0] > lo[0] - 4) & (ctx.cams27[:, 0] < hi[0] + 4) \
            & (ctx.cams27[:, 1] > lo[1] - 4) & (ctx.cams27[:, 1] < hi[1] + 4)
        zc = [c[2] for c in ctx.cams27[m] if gb._inside(h['poly'], c[0], c[1], 3.5)]
        h['zcam'] = min(zc) if zc else 999.0
        g = terrain.height(Pp[:, 0], Pp[:, 1])
        h['zg'] = float(np.median(g)); h['zgmax'] = float(np.max(g))


# ---------------------------------------------------------------------------------------------------- bukaan

def _openings(rng, h, ctx, corners, rc, z0, zr, zfloor, near, th, door_edges=None, door_sill=None, win_edges=None):
    """Rencana pintu dan jendela satu badan. door_edges/win_edges: sisi yang boleh (None = menurut keterbukaan)."""
    Q, D, N, Ls = P.frame(corners); T = P.corner_t(corners, rc)
    rngs = [(T[i] + 0.4, Ls[i] - T[(i + 1) % 4] - 0.4) for i in range(4)]
    opn = [ctx.openness(Q[i], Q[(i + 1) % 4], N[i], h) for i in range(4)]
    used = {i: [] for i in range(4)}
    def place(i, w, margin=0.35):
        lo, hi = rngs[i][0], rngs[i][1] - w
        if hi <= lo:
            return None
        for _ in range(14):
            a0 = rng.uniform(lo, hi); a1 = a0 + w
            if all(a1 + margin < b0 or a0 - margin > b1 for b0, b1 in used[i]):
                used[i].append((a0, a1)); return a0, a1
        return None
    ops = []
    # pintu: sisi paling terbuka, sisi menghadap pelataran diutamakan
    c = np.mean(np.array(corners), axis=0); rad = c / max(np.linalg.norm(c), 1e-6)
    cand = door_edges if door_edges is not None else [i for i in range(4) if opn[i] >= 1.0]
    cand = sorted(cand, key=lambda i: -(opn[i] + 1.2 * max(0.0, -float(np.dot(N[i], rad)))))
    n_door = 1 + (1 if near and rng.random() < 0.25 and len(cand) > 1 else 0)
    for i in cand[:n_door]:
        w = rng.uniform(0.85, 1.1); ab = place(i, w)
        if not ab:
            continue
        a0, a1 = ab; pm = Q[i] + D[i] * (a0 + a1) / 2
        sill = door_sill if door_sill is not None else math.ceil((float(terrain.height(pm[0], pm[1])) + 0.04) / 0.05) * 0.05
        sill = max(sill, _q(z0 + 0.1))
        hd = min(_q(rng.uniform(1.75, 2.05)), _q(zr - 0.45 - sill))
        if hd < 1.5:
            used[i].pop(); continue
        open_ = rng.random() < 0.32
        if open_:
            dep = [(th, None), (rng.uniform(1.3, 1.8), 'early_gelap')]; back = 'early_gelap'
        elif near:
            dep = [(th * 0.55, None)]; back = 'early_gelap'
        else:
            dep = [(0.2, None)]; back = 'palm_wood'
        ops.append(dict(e=i, a0=a0, a1=a1, zb=sill, zt=_q(sill + hd), kind='door_open' if open_ else 'door',
                        depths=dep, back=back, opn=opn[i]))
    # jendela kecil tinggi, satu tinggi ambang per badan
    wb = _q(zfloor + rng.uniform(1.9, 2.35)); wt = _q(wb + rng.uniform(0.3, 0.45))
    if wt <= zr - 0.35:
        wcand = win_edges if win_edges is not None else [i for i in range(4) if opn[i] >= 1.0]
        nmax = 6 if near else 2
        for i in wcand:
            k = (1 + int((rngs[i][1] - rngs[i][0]) / 4.5)) if near else (1 if rng.random() < 0.6 else 0)
            for _ in range(k):
                if sum(1 for o in ops if o['kind'] == 'win') >= nmax:
                    break
                w = _q(rng.uniform(0.35, 0.55)); ab = place(i, w, 0.5)
                if ab:
                    shut = near and rng.random() < 0.25
                    ops.append(dict(e=i, a0=ab[0], a1=ab[1], zb=wb, zt=wt, kind='win',
                                    depths=[(0.14 if shut else th, None)], back='palm_wood' if shut else 'early_gelap', opn=opn[i]))
    return ops, opn


# ---------------------------------------------------------------------------------------------------- rumah

def _wall_prism(part, wp, e, poly_az, o_front, o_back, m):
    """Prisma tipis menempel di muka dinding (poligon dalam koordinat (a, z), CCW dilihat dari luar)."""
    k = len(poly_az)
    fr = [part.v(wp(e, a, z, o_front)) for a, z in poly_az]
    bk = [part.v(wp(e, a, z, o_back)) for a, z in poly_az]
    part.f(tuple(fr), m); part.f(tuple(reversed(bk)), m)
    for i in range(k):
        j = (i + 1) % k
        part.f((fr[j], fr[i], bk[i], bk[j]), m)

def _frame3(info, e):
    d = info['D'][e]; n = info['N'][e]
    return np.array([d[0], d[1], 0.0]), np.array([n[0], n[1], 0.0]), np.array([0.0, 0.0, 1.0])

def _body_spec(rng, h, near, mat, par_h, par_t, ops, zg):
    base = mat
    S = dict(mat=WALL_MAT[base], mat_roof='mud', par_h=par_h, par_t=par_t, openings=ops, seed=rng.randrange(1 << 30),
             bat={'mud': 0.03, 'stone_dark': 0.018, 'plaster': 0.025}[base])
    if base == 'mud':
        S['rc'] = rng.uniform(0.25, 0.42)
        if rng.random() < 0.5:
            if zg is not None:
                S['plinth'] = (zg + rng.uniform(0.45, 0.85), 'dry_stone')
        elif zg is not None:
            S['erode'] = zg                        # kaki dinding terkikis (geometri)
    elif base == 'stone_dark':
        S['rc'] = rng.uniform(0.12, 0.24)
        if rng.random() < 0.6:
            S['mat_cap'] = 'mud'                   # puncak parapet ditutup lumpur
    else:
        S['rc'] = rng.uniform(0.22, 0.4)
        if zg is not None:
            if rng.random() < 0.35:
                S['plinth'] = (zg + rng.uniform(0.35, 0.6), 'dry_stone')
            else:
                S['erode'] = zg
    if par_h > 0.25:
        S['edge_dz'] = [-rng.uniform(0.0, min(0.16, par_h - 0.14)) for _ in range(4)]
    S['edge_lean'] = [rng.uniform(-0.035, 0.035) for _ in range(4)]
    if near:
        S.update(nseg=3, sub=1.1, sub_z=1.0, jit=0.03, round_top=True)
    else:
        S.update(nseg=2, sub=0, sub_z=0, jit=0.0, round_top=False)
    return S

def _decorate(acc, put, info, ops, S, near, rng, th, mat_wall):
    """Ambang kayu, daun pintu papan, daun pintu terbuka, tambalan plester."""
    wp = info['wall_pt']
    for o in ops:
        e = o['e']; d3, n3, up = _frame3(info, e)
        a0, a1, zb, zt = o['a0'], o['a1'], o['zb'], o['zt']
        if o['kind'] != 'win' or near:
            ext = 0.18 if o['kind'] != 'win' else 0.1
            hz = 0.075 if o['kind'] != 'win' else 0.05
            c = wp(e, (a0 + a1) / 2, zt + hz, (0.035 - 0.3) / 2)
            P.box(acc, c, d3, n3, up, (a1 - a0) / 2 + ext, (0.035 + 0.3) / 2, hz, 'palm_wood')
        if o['kind'] == 'door' and near:
            dep = o['depths'][0][0]
            k = rng.randint(4, 5); w = (a1 - a0) / k
            for q in range(k):
                hh = (zt - zb) / 2 - 0.012 - rng.uniform(0, 0.03)
                c = wp(e, a0 + w * (q + 0.5), zb + 0.01 + hh, -(dep - 0.03))
                P.box(acc, c, d3, n3, up, w / 2 - 0.008, 0.022, hh, 'palm_wood')
        if o['kind'] == 'door_open':
            w = a1 - a0; dep = o['depths'][0][0]
            c = wp(e, a0 + 0.045, (zb + zt) / 2, -(dep + w / 2 - 0.02))
            P.box(acc, c, n3, d3, up, w / 2 - 0.04, 0.025, (zt - zb) / 2 - 0.02, 'palm_wood')
    # sisa plester lumpur pada bata lumpur dan batu (rumah dekat): bidang tak beraturan, melebar mendatar
    if near and S['mat'] in ('dry_stone', 'mudbrick'):
        T = info['T']; Ls = info['L']
        for _ in range(rng.randint(1, 3)):
            e = rng.randrange(4)
            lo, hi = T[e] + 0.25, Ls[e] - T[(e + 1) % 4] - 0.25
            ra, rz = rng.uniform(0.7, 1.6), rng.uniform(0.45, 1.0)
            zl, zh = info['z0'] + 0.25, info['z_roof'] - 0.15
            if hi - lo < 1.6 or zh - zl < 1.0:
                continue
            ra = min(ra, (hi - lo) / 2); rz = min(rz, (zh - zl) / 2)
            ac = rng.uniform(lo + ra * 0.7, hi - ra * 0.7); zc = rng.uniform(zl + rz * 0.6, zh - rz * 0.6)
            if any(o['e'] == e and ac + ra > o['a0'] - 0.15 and ac - ra < o['a1'] + 0.15 and zc + rz > o['zb'] - 0.15
                   and zc - rz < o['zt'] + 0.25 for o in ops):
                continue
            ph = [rng.uniform(0, TAU) for _ in range(3)]
            poly = []
            for k in range(14):
                a = TAU * k / 14
                f = 0.85 + 0.12 * math.sin(2 * a + ph[0]) + 0.08 * math.sin(3 * a + ph[1]) + 0.06 * math.sin(5 * a + ph[2])
                poly.append((min(hi, max(lo, ac + ra * f * math.cos(a))), min(zh, max(zl, zc + rz * f * math.sin(a)))))
            _wall_prism(acc, wp, e, poly, 0.03, -0.03, 'mud')

def _beam_ends(put, info, rng, z, phys_scale=1.0, edges=None):
    """Ujung balok batang kurma di dua sisi panjang pada tinggi z."""
    Ls = info['L']; T = info['T']
    if edges is None:
        edges = (0, 2) if Ls[0] + Ls[2] >= Ls[1] + Ls[3] else (1, 3)
    for e in edges:
        d3, n3, up = _frame3(info, e)
        lo, hi = T[e] + 0.35, Ls[e] - T[(e + 1) % 4] - 0.35
        a = lo + rng.uniform(0.05, 0.3); step = rng.uniform(0.55, 0.75)
        yaw = math.atan2(n3[1], n3[0])
        while a < hi:
            if rng.random() > 0.08:
                emb = 0.3; pr = rng.uniform(0.12, 0.45); r = rng.uniform(0.075, 0.11)
                p = info['wall_pt'](e, a, z + rng.uniform(-0.03, 0.03), -emb)
                put('balok' if rng.random() < 0.5 else 'balok_b', p,
                    (rng.uniform(0, TAU), rng.uniform(-0.05, 0.05), yaw + rng.uniform(-0.05, 0.05)), (emb + pr, r, r))
            a += step + rng.uniform(-0.06, 0.06)

def _awning(part, info, o, rng):
    """Tenda pelepah atau kain di atas pintu: lembar miring + dua tiang."""
    e = o['e']; d3, n3, up = _frame3(info, e); wp = info['wall_pt']
    a0, a1, zt = o['a0'], o['a1'], o['zt']
    out = rng.uniform(0.95, 1.25); drop = rng.uniform(0.2, 0.35); w = (a1 - a0) / 2 + rng.uniform(0.35, 0.55)
    am = (a0 + a1) / 2
    v = n3 * out - up * drop; Lv = float(np.linalg.norm(v)); v /= Lv
    c = wp(e, am, zt + 0.4, 0.0) + v * Lv / 2
    m = 'palm_frond' if rng.random() < 0.7 else 'early_kain'
    P.box(part, c, d3, v, np.cross(d3, v), w, Lv / 2, 0.02, m)
    tip = wp(e, am, zt + 0.4, 0.0) + v * Lv
    for s in (-1, 1):
        q = tip + d3 * s * (w - 0.08)
        g = float(terrain.height(q[0], q[1])) - 0.05
        P.tube(part, (q[0], q[1], g), (0, 0, 1), [0, q[2] - g], [0.045, 0.04], 6, 'palm_wood')

def _ladder(put, info, e, a, z_ground, z_reach, rng):
    d3, n3, up = _frame3(info, e)
    b = rng.uniform(0.7, 0.95); hgt = z_reach - z_ground
    p = info['wall_pt'](e, a, z_ground, b)
    phi = math.atan2(b, hgt); ln = math.hypot(b, hgt)
    put('tangga', (p[0], p[1], z_ground - 0.03), (0.0, phi, math.atan2(-n3[1], -n3[0])), (1.0, 1.0, ln + 0.05))

def _in_poly(poly, x, y, g=0.0):
    return gb._inside(poly, x, y, -g)

def _hatch(acc, rng, roof, zr, upper_poly):
    """Lubang naik ke atap: bingkai kayu dan lubang gelap."""
    roof = _ccw([tuple(p) for p in roof])
    xs = [p[0] for p in roof]; ys = [p[1] for p in roof]
    for _ in range(20):
        x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
        if _in_poly(roof, x, y, 0.7) and not (upper_poly and gb._inside(upper_poly, x, y, 0.8)):
            a = rng.uniform(0, TAU); ax = (math.cos(a), math.sin(a), 0.0); ay = (-math.sin(a), math.cos(a), 0.0)
            P.box(acc, (x, y, zr + 0.04), ax, ay, (0, 0, 1), 0.42, 0.36, 0.045, 'palm_wood')
            P.box(acc, (x, y, zr + 0.05), ax, ay, (0, 0, 1), 0.3, 0.25, 0.045, 'early_gelap')
            return

def _roof_items(put, rng, h, inner, zr, upper_poly, zcam, shade=True):
    """Ikat pelepah, kendi dan naungan pelepah di atap bawah."""
    inner = _ccw([tuple(p) for p in inner])
    xs = [p[0] for p in inner]; ys = [p[1] for p in inner]
    def free(x, y, g):
        if not _in_poly(inner, x, y, g):
            return False
        return not (upper_poly and gb._inside(upper_poly, x, y, g))
    def sample(g, tries=30):
        for _ in range(tries):
            x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
            if free(x, y, g):
                return x, y
        return None
    if rng.random() < 0.6:
        for _ in range(rng.randint(1, 3)):
            p = sample(0.5)
            if p:
                yaw = rng.uniform(0, TAU); s = rng.uniform(0.6, 0.85); L = 2.4 * s
                ex = (p[0] + math.cos(yaw) * L, p[1] + math.sin(yaw) * L)
                if free(*ex, 0.3):
                    put('pelepah', (p[0], p[1], zr + 0.02), (0, 0, yaw), (s, 1, 1))
    if rng.random() < 0.15:
        p = sample(0.5)
        if p:
            put('kendi_b', (p[0], p[1], zr + 0.02), (0, 0, rng.uniform(0, TAU)), (0.9, 0.9, 0.9))
    if shade and rng.random() < 0.35 and zr + 2.15 < zcam - CAM_CLEAR:
        for _ in range(10):
            p = sample(1.0)
            if not p:
                break
            yaw = rng.uniform(0, TAU); s = rng.uniform(0.8, 1.0)
            cs, sn = math.cos(yaw), math.sin(yaw)
            pts = [(p[0] + cs * x * s - sn * y * s, p[1] + sn * x * s + cs * y * s) for x, y in ((-1.3, -0.9), (1.3, -0.9), (1.3, 0.9), (-1.3, 0.9))]
            if all(free(x, y, 0.15) for x, y in pts):
                put('naungan', (p[0], p[1], zr), (0, 0, yaw), (s, s, rng.uniform(0.95, 1.08)))
                break

def _street_items(put, rng, ctx, info, ops, opn_e):
    """Perabot jalan di samping pintu: kendi, keranjang, bangku batu, batu naik, tiang tambat."""
    wp = info['wall_pt']
    for o in ops:
        if o['kind'] == 'win' or o['opn'] < 1.2:
            continue
        e = o['e']; d3, n3, up = _frame3(info, e)
        T, Ls = info['T'], info['L']; lo, hi = T[e] + 0.3, Ls[e] - T[(e + 1) % 4] - 0.3
        busy = [(q['a0'], q['a1']) for q in ops if q['e'] == e and q['kind'] != 'win']
        def spot(width, side=None):
            for _ in range(8):
                s = side if side is not None else rng.choice((-1, 1))
                a = (o['a1'] + 0.25 + rng.uniform(0, 0.6) + width / 2) if s > 0 else (o['a0'] - 0.25 - rng.uniform(0, 0.6) - width / 2)
                if lo + width / 2 < a < hi - width / 2 and all(a + width / 2 + 0.15 < b0 or a - width / 2 - 0.15 > b1 for b0, b1 in busy):
                    busy.append((a - width / 2, a + width / 2)); return a
            return None
        def ground_put(kind, a, out, yaw, scl=(1, 1, 1)):
            p = wp(e, a, 0.0, out); g = float(terrain.height(p[0], p[1]))
            if ctx.near_low_cam(p[0], p[1]):
                return
            put(kind, (p[0], p[1], g - 0.02), (0, 0, yaw), scl)
        if rng.random() < 0.6:
            a = spot(0.5)
            if a is not None:
                k = 'kendi' if rng.random() < 0.6 else 'kendi_b'; s = rng.uniform(0.85, 1.1)
                ground_put(k, a, 0.32, rng.uniform(0, TAU), (s, s, s))
                if rng.random() < 0.4:
                    ground_put('kendi', a + rng.choice((-0.45, 0.45)), 0.3, rng.uniform(0, TAU), (0.9, 0.9, 0.9))
        if rng.random() < 0.25:
            a = spot(0.5)
            if a is not None:
                ground_put('keranjang', a, 0.35, rng.uniform(0, TAU))
        if rng.random() < 0.22:
            a = spot(1.45)
            if a is not None:
                ground_put('bangku', a, 0.3, math.atan2(d3[1], d3[0]))
        elif rng.random() < 0.12:
            a = spot(0.8)
            if a is not None:
                ground_put('batu_naik', a, 0.36, math.atan2(d3[1], d3[0]))
        if o['opn'] >= 2.6 and rng.random() < 0.12:
            ground_put('tiang_tambat', (o['a0'] + o['a1']) / 2 + rng.uniform(-1.5, 1.5), rng.uniform(1.0, 1.4), rng.uniform(0, TAU))


def _house(acc, perab, h, ctx, stats):
    """Satu rumah ke acc (mesh) dan perab (perabot rumah physika; None = sama dengan acc sebagai instans)."""
    rng = random.Random(SEED * 1000 + h['idx'])
    near = h['near']; phys = h['wave'] == 'umar'
    side = perab if perab is not None else acc
    def put_body(kind, pos, rot=(0, 0, 0), scl=(1, 1, 1)):       # menempel di rumah: nyata bila physika
        if phys:
            acc.put(P.part(kind), pos, rot, scl)
        else:
            acc.inst(P.K[kind], pos, rot, scl)
    def put_side(kind, pos, rot=(0, 0, 0), scl=(1, 1, 1)):       # lepas dari rumah: selalu instans
        side.inst(P.K[kind], pos, rot, scl)
    z0, h1, top = h['z0'], h['h1'], h['top']
    q = h['quad']; cw = _area(q) < 0
    up = h['upper']
    full_up = bool(up) and abs(_area(up[0])) > 0.8 * abs(_area(h['poly']))
    th = rng.uniform(0.45, 0.6)
    # halaman berdinding: rumah besar satu lantai, bukan physika
    yard = (not phys and not up and abs(_area(q)) > 80 and min(np.hypot(*(np.array(q[3]) - q[0])), np.hypot(*(np.array(q[2]) - q[1]))) > 8.0
            and rng.random() < 0.55)
    if yard:
        f = rng.uniform(0.5, 0.62)
        Qf = lambda u, v: tuple((1 - v) * ((1 - u) * np.array(q[0]) + u * np.array(q[1])) + v * ((1 - u) * np.array(q[3]) + u * np.array(q[2])))
        corners = _ccw([Qf(0, 0), Qf(1, 0), Qf(1, f), Qf(0, f)])
    else:
        corners = _ccw(q)
    # badan bawah
    if full_up:
        par_h, par_t = 0.0, 0.0
    elif rng.random() < 0.2:
        par_h, par_t = 0.15, 0.2
    else:
        par_h, par_t = rng.uniform(0.3, 0.6), rng.uniform(0.22, 0.3)
    if h1 - par_h - z0 < 2.7:
        par_h = max(0.0, min(par_h, h1 - z0 - 2.7)); par_t = 0.2 if par_h > 0 else 0.0
    zr = h1 - par_h
    S = _body_spec(rng, h, near, h['mat'], par_h, par_t, [], h['zg'])
    ops, opn = _openings(rng, h, ctx, corners, S['rc'], z0, zr, h['zg'], near, th)
    for o in ops:
        o['depths'] = [(dp, mm or S['mat']) for dp, mm in o['depths']]
    S['openings'] = ops
    if near and par_h > 0.2:
        S['dips'] = [(s0, s0 + rng.uniform(0.6, 1.6), -rng.uniform(0.06, 0.18)) for s0 in [rng.uniform(0, 30) for _ in range(rng.randint(0, 3))]]
    info = P.house_body(acc, corners, z0, h1, S); info['z0'] = z0
    _decorate(acc, put_body, info, ops, S, near, rng, th, S['mat'])
    stats['doors'] += sum(1 for o in ops if o['kind'] != 'win'); stats['wins'] += sum(1 for o in ops if o['kind'] == 'win')
    if near:
        _beam_ends(put_body, info, rng, (h1 - 0.22) if full_up else (zr - 0.22))
        if par_h > 0:                                          # talang di sisi terbuka
            es = [i for i in range(4) if opn[i] >= 1.0] or [int(np.argmax(opn))]
            e = rng.choice(es); T, Ls = info['T'], info['L']
            lo, hi = T[e] + 0.5, Ls[e] - T[(e + 1) % 4] - 0.5
            if hi > lo:
                d3, n3, _ = _frame3(info, e)
                p = info['wall_pt'](e, rng.uniform(lo, hi), zr + 0.05, -0.32)
                put_body('talang', p, (0, rng.uniform(0.04, 0.12), math.atan2(n3[1], n3[0])), (0.32 + rng.uniform(0.35, 0.6), 1, 1))
        for o in ops:
            if o['kind'] != 'win' and o['opn'] >= 2.0 and rng.random() < 0.2 and o['zt'] + 0.45 < h['zcam'] - CAM_CLEAR:
                _awning(perab if phys else acc, info, o, rng)
                stats['awnings'] += 1
        _street_items(put_side, rng, ctx, info, ops, opn)
    # badan atas
    upper_poly = None
    if up:
        uc = _ccw(up[0]); upper_poly = uc
        z0u = (h1 - 0.05) if full_up else (zr - 0.05)
        par_u = rng.uniform(0.25, 0.5); par_tu = rng.uniform(0.2, 0.26)
        if top - par_u - z0u < 2.4:
            par_u = max(0.12, top - z0u - 2.4)
        umat = h.get('umat', h['mat'])
        Su = _body_spec(rng, h, near, umat, par_u, par_tu, [], None)
        zru = top - par_u
        Qu, Du, Nu, Lu = P.frame(uc)
        ext = []; roof_e = []
        for i in range(4):
            m = (Qu[i] + Qu[(i + 1) % 4]) / 2 + Nu[i] * 0.4
            (ext if not gb._inside(h['poly'], m[0], m[1], 0.0) else roof_e).append(i)
        if full_up:
            opsu, _ = _openings(rng, h, ctx, uc, Su['rc'], z0u, zru, z0u + 0.05 - 0.6, near, th * 0.85, door_edges=[], win_edges=ext)
        else:
            opsu, _ = _openings(rng, h, ctx, uc, Su['rc'], z0u, zru, z0u + 0.05 - 0.6, near, th * 0.85,
                                door_edges=roof_e, door_sill=_q(zr + 0.05), win_edges=ext)
        for o in opsu:
            o['depths'] = [(dp, mm or Su['mat']) for dp, mm in o['depths']]
        Su['openings'] = opsu
        if near:
            Su['dips'] = [(s0, s0 + rng.uniform(0.5, 1.2), -rng.uniform(0.05, 0.14)) for s0 in [rng.uniform(0, 20) for _ in range(rng.randint(0, 2))]]
        infu = P.house_body(acc, uc, z0u, top, Su); infu['z0'] = z0u
        _decorate(acc, put_body, infu, opsu, Su, near, rng, th * 0.85, Su['mat'])
        if near:
            _beam_ends(put_body, infu, rng, zru - 0.2)
    # atap bawah: lubang atap, pelepah, kendi, naungan; tangga
    if (near or h['dist'] < MID_ROOF) and not full_up and par_h > 0:
        if rng.random() < 0.35:
            _hatch(acc, rng, info['roof'], zr, upper_poly)
        _roof_items(put_side, rng, h, info['roof'], zr, upper_poly, h['zcam'],
                    shade=near)
    if near and not full_up:
        if rng.random() < 0.3:
            reach = h1 + 0.45
            cand = [i for i in range(4) if opn[i] >= 1.6]
            if cand and reach < h['zcam'] - CAM_CLEAR:
                e = rng.choice(cand); T, Ls = info['T'], info['L']
                lo, hi = T[e] + 0.6, Ls[e] - T[(e + 1) % 4] - 0.6
                busy = [(o['a0'] - 0.5, o['a1'] + 0.5) for o in ops if o['e'] == e]
                for _ in range(8):
                    a = rng.uniform(lo, hi) if hi > lo else None
                    if a is not None and all(a < b0 or a > b1 for b0, b1 in busy):
                        p = info['wall_pt'](e, a, 0.0); g = float(terrain.height(p[0], p[1]))
                        _ladder(put_side, info, e, a, g, reach, rng); stats['ladders'] += 1
                        break
    if yard:
        _yard(acc, rng, h, q, f, near, cw, ctx, S['mat'])
        stats['yards'] += 1

def _yard(acc, rng, h, q, f, near, cw, ctx, mw):
    """Dinding halaman di bagian belakang tapak (dari v = f sampai sisi belakang), gerbang papan di sisi belakang."""
    A, B, C, D = (np.array(p, float) for p in q)
    Qf = lambda u, v: (1 - v) * ((1 - u) * A + u * B) + v * ((1 - u) * D + u * C)
    path = [Qf(1, f - 0.5), C, D, Qf(0, f - 0.5)]            # sisi B -> C -> D -> sisi A (ujung masuk badan rumah)
    if cw:
        path = path[::-1]                                    # jadikan CCW: normal kanan = luar
    dense = [path[0]]; seg_id = [0]
    for k in range(3):
        a, b = path[k], path[k + 1]; L = float(np.linalg.norm(b - a)); n = max(1, int(math.ceil(L / (1.0 if near else 50))))
        for i in range(1, n + 1):
            dense.append(a + (b - a) * i / n); seg_id.append(k)
    # gerbang di tengah sisi belakang (segmen 1)
    gm = (path[1] + path[2]) / 2; dgate = (path[2] - path[1]) / np.linalg.norm(path[2] - path[1]); gw = 1.1
    g0, g1 = gm - dgate * gw / 2, gm + dgate * gw / 2
    run1, run2 = [], []
    for i, p in enumerate(dense):
        if seg_id[i] == 0 or (seg_id[i] == 1 and np.dot(p - gm, dgate) < -gw / 2):
            run1.append(p)
        elif seg_id[i] == 2 or (seg_id[i] == 1 and np.dot(p - gm, dgate) > gw / 2):
            run2.append(p)
    run1.append(g0); run2.insert(0, g1)
    hy = rng.uniform(1.9, 2.35); zb0 = h['z0']
    prof = [(0.0, 'b', 0.0), (0.0, 't', -0.06), (-0.06, 't', 0.0), (-0.34, 't', 0.0), (-0.4, 't', -0.06), (-0.4, 'b', 0.0)]
    cap = 'mud'
    mats = [mw, cap, cap, cap, mw, mw]
    for run in (run1, run2):
        if len(run) < 2:
            continue
        nr = P.miter_normals(run)
        zt = [float(terrain.height(p[0], p[1])) + hy + (rng.uniform(-0.08, 0.05) if near else 0.0) for p in run]
        P.loft(acc, run, nr, prof, [zb0] * len(run), zt, mats)
    # gerbang papan
    d3 = np.array([dgate[0], dgate[1], 0.0]); n2 = np.array([dgate[1], -dgate[0]]); n3 = np.array([n2[0], n2[1], 0.0])
    gz = float(terrain.height(gm[0], gm[1]))
    for k in range(4):
        c = np.array([gm[0], gm[1], gz]) + d3 * (-gw / 2 + gw * (k + 0.5) / 4) - n3 * 0.2 + np.array([0, 0, 0.9])
        P.box(acc, c, d3, n3, (0, 0, 1), gw / 8 - 0.01, 0.025, 0.9 - 0.015 * (k % 3), 'palm_wood')
    P.box(acc, np.array([gm[0], gm[1], gz + 1.9]) - n3 * 0.2, d3, n3, (0, 0, 1), gw / 2 + 0.25, 0.2, 0.07, 'palm_wood')
    # isi halaman
    if near:
        poly = _ccw([tuple(Qf(0, f + 0.05)), tuple(Qf(1, f + 0.05)), tuple(C), tuple(D)])
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        for kind in rng.sample(['kendi_b', 'kendi', 'keranjang', 'pelepah', 'bangku'], rng.randint(1, 3)):
            for _ in range(15):
                x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
                g = 0.6 if kind not in ('pelepah', 'bangku') else 1.4
                if gb._inside(poly, x, y, -g):
                    acc.inst(P.K[kind], (x, y, float(terrain.height(x, y)) - 0.02), (0, 0, rng.uniform(0, TAU)),
                             (0.7, 1, 1) if kind == 'pelepah' else (1, 1, 1))
                    break


# ---------------------------------------------------------------------------------------------------- pagar dan serambi

def _runs(ths, ok):
    """Potong sudut-sudut berurutan menjadi rangkaian yang tidak dilewati (siklik)."""
    n = len(ths)
    if all(ok):
        return [list(range(n))], True
    i0 = next(i for i in range(n) if not ok[i])
    runs, cur = [], []
    for k in range(1, n + 1):
        i = (i0 + k) % n
        if ok[i]:
            cur.append(i)
        elif cur:
            runs.append(cur); cur = []
    if cur:
        runs.append(cur)
    return runs, False

def _lumpy(rng, amp):
    """Derau halus 2D (sudut th, baris profil m) untuk muka dinding yang bergelombang tak rata."""
    ph = [rng.uniform(0, TAU) for _ in range(6)]
    def f(th, m):
        return amp * (0.5 * math.sin(31 * th + ph[0] + 0.9 * m) + 0.3 * math.sin(83 * th + ph[1] - 1.7 * m)
                      + 0.2 * math.sin(151 * th + ph[2] + 2.9 * m))
    return f

def _arc_wall(acc, L, key, skip, prof, zb_f, zt_f, mat_f, step, jit_f):
    """Dinding lengkung mengikuti garis dinding `key`, terputus di gerbang. mat_f(th, m, z) -> bahan segmen profil m;
    jit_f(th, m) -> geser offset titik profil m (None = rata)."""
    ths = np.linspace(0, TAU, int(TAU * float(L.r_wall(key, 0.0)) / step), endpoint=False)
    ok = [not skip(t) for t in ths]
    runs, closed = _runs(ths, ok)
    for run in runs:
        if len(run) < 2:
            continue
        tt = [float(ths[i]) for i in run]
        path = [np.array(gb._polar(float(L.r_wall(key, t)), t)) for t in tt]
        nr = P.miter_normals(path, closed=closed)
        zb = [zb_f(t) for t in tt]; zt = [zt_f(t) for t in tt]
        def zprof(j, m):
            o, mode, dz = prof[m]
            return (zb[j] + dz) if mode == 'b' else (zt[j] + dz) if mode == 't' else (zb[j] + dz * (zt[j] - zb[j]))
        mm = [(lambda j, m=m: mat_f(tt[j], m, 0.5 * (zprof(j, m) + zprof(j, (m + 1) % len(prof))))) for m in range(len(prof))]
        jit = (lambda j, m: jit_f(tt[j], m)) if jit_f else None
        P.loft(acc, path, nr, prof, zb, zt, mm, closed=closed, jit=jit)

def _umar(L, gates, coll, rng):
    """Dinding rendah Umar 1,5-1,8 m: batu kasar berplester kasar (muka bergelombang, bercak plester lepas
    memperlihatkan batu), alas batu, puncak membulat, lampu minyak kecil di atasnya (instans)."""
    W = gb.UMAR_WALL; skip = gb._wall_skip(L, 'umar', gates)
    ph = [rng.uniform(0, TAU) for _ in range(2)]
    ztop = lambda th: W['h'] + W['dh'] * float(L.wall_h(th)) + 0.03 * math.sin(41 * th + ph[0]) + 0.02 * math.sin(113 * th + ph[1])
    acc = P.Acc()
    t2 = W['th'] / 2
    outer = [(t2, 'b', 0.0), (t2 + 0.015, 'b', 0.36), (t2 - 0.005, 'b', 0.42), (t2 - 0.015, 'f', 0.45), (t2 - 0.025, 'f', 0.62),
             (t2 - 0.035, 'f', 0.78), (t2 - 0.045, 't', -0.16), (t2 - 0.11, 't', -0.03), (0.09, 't', 0.0)]
    prof = outer + [(-o, md, dz) for o, md, dz in reversed(outer)]
    n = len(prof)
    lump_o, lump_i = _lumpy(rng, 0.035), _lumpy(rng, 0.035)
    def jit(th, m):
        if 2 <= m <= 7:
            return lump_o(th, m)
        if n - 8 <= m <= n - 3:
            return -lump_i(th, m)
        return 0.0
    def mat(th, m, z):                             # plester LUMPUR kasar (BRIEF 7: kapur baru abad ke-10), alas batu
        return 'stone_dark' if m in (0, 1, n - 3, n - 2, n - 1) else 'mud'
    _arc_wall(acc, L, 'umar', skip, prof, lambda t: -0.1, ztop, mat, 0.45, jit)
    for c, t, th in gb._along(L, 'umar', 0.0, W['lamp_step'], skip=skip):
        acc.inst(P.K['lampu'], (c[0], c[1], ztop(th) - 0.005), (0, 0, math.atan2(t[1], t[0]) + rng.uniform(-0.3, 0.3)))
    ob = acc.to_object('umar_dinding', coll)
    H = max(v[2] for v in acc.V) - min(v[2] for v in acc.V)
    t_in, d_in, t_out, d_out = gb.T_UMAR_WALL
    era.span(ob, t_in, t_out, 'grow', 'sink', d_in, d_out, height=H)
    ob['wave'] = 'umar'
    return ob

def _utsman(L, gates, coll, rng):
    """Serambi kayu Utsman: dinding batu, tiang batang kurma dengan bantalan, balok depan, kasau, tikar pelepah dan
    lapisan lumpur (dalam 3,5 m, tinggi bersih +-3,2 m di bawah balok)."""
    Pp = gb.PORTICO['utsman']; skip = gb._wall_skip(L, 'utsman', gates); dep = Pp['depth']
    acc = P.Acc()
    z_top = 3.80
    outer = [(0.4, 'b', 0.0), (0.42, 'b', 0.45), (0.395, 'b', 0.5), (0.385, 'f', 0.4), (0.375, 'f', 0.65), (0.365, 't', -0.12),
             (0.3, 't', 0.0)]
    prof = outer + [(-o, md, dz) for o, md, dz in reversed(outer)]
    n = len(prof)
    lump_o, lump_i = _lumpy(rng, 0.03), _lumpy(rng, 0.03)
    jit = lambda th, m: lump_o(th, m) if 2 <= m <= 5 else (-lump_i(th, m) if n - 6 <= m <= n - 3 else 0.0)
    def mat(th, m, z):                             # batu berspesi lumpur, puncak ditutup lumpur
        return 'mud' if m in (5, 6, 7) else 'stone_dark'
    _arc_wall(acc, L, 'utsman', skip, prof, lambda t: -0.1, lambda t: z_top + 0.3 + 0.03 * math.sin(37 * t), mat, 0.5, jit)
    # atap: lapisan lumpur dan tikar pelepah, cincin tertutup (melintasi gerbang seperti kotak abu-abu)
    ths = np.linspace(0, TAU, int(TAU * float(L.r_wall('utsman', 0.0)) / 0.5), endpoint=False)
    path = [np.array(gb._polar(float(L.r_wall('utsman', t)), t)) for t in ths]
    nr = P.miter_normals(path, closed=True)
    jr = [rng.uniform(-0.06, 0.06) for _ in ths]; jf = [rng.uniform(-0.1, 0.06) for _ in ths]
    zz = [0.0] * len(ths)
    mud = [(-0.25, 'b', 3.60), (-0.25, 'b', 3.80), (-dep - 0.15, 'b', 3.78), (-dep - 0.28, 'b', 3.70), (-dep - 0.28, 'b', 3.60)]
    P.loft(acc, path, nr, mud, zz, zz, ['mud'] * 5, closed=True, jit=lambda j, m: jr[j] if m >= 2 else 0.0)
    frond = [(-0.3, 'b', 3.54), (-0.3, 'b', 3.60), (-dep - 0.45, 'b', 3.60), (-dep - 0.45, 'b', 3.53)]
    P.loft(acc, path, nr, frond, zz, zz, ['palm_frond'] * 4, closed=True, jit=lambda j, m: jf[j] if m >= 2 else 0.0)
    # kasau dari depan ke dinding
    for c, t, th in gb._along(L, 'utsman', -dep - 0.38, 0.55):
        n = (t[1], -t[0]); yaw = math.atan2(n[1], n[0])
        acc.inst(P.K['kasau'], (c[0], c[1], 3.47 + rng.uniform(-0.01, 0.01)),
                 (rng.uniform(0, TAU), rng.uniform(-0.01, 0.01), yaw + rng.uniform(-0.03, 0.03)), (dep + 0.38 - 0.1, 0.07, 0.065))
    # tiang dan balok depan (sama letaknya dengan kotak abu-abu)
    posts = gb._along(L, 'utsman', -dep + 0.05, Pp['post'])
    for k, (c, t, th) in enumerate(posts):
        acc.inst(P.K['tiang_serambi'], (c[0], c[1], 0.0),
                 (rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012), math.atan2(t[1], t[0]) + rng.uniform(-0.1, 0.1)))
        c2 = posts[(k + 1) % len(posts)][0]
        dv = np.array(c2) - np.array(c); Lb = float(np.linalg.norm(dv)); dv /= Lb
        acc.inst(P.K['kasau'], (c[0] - dv[0] * 0.16, c[1] - dv[1] * 0.16, 3.31), (rng.uniform(-0.2, 0.2), 0.0, math.atan2(dv[1], dv[0])),
                 (Lb + 0.32, 0.12, 0.095))
    ob = acc.to_object('utsman_serambi', coll)
    H = max(v[2] for v in acc.V) - min(v[2] for v in acc.V)
    t_in, d_in, t_out, d_out = gb.T_UTSMAN
    era.span(ob, t_in, t_out, 'grow', 'sink', d_in, d_out, height=H); ob['wave'] = 'utsman'
    return ob

def _later_porticos(L, gates, coll):
    """Serambi Ibnu Zubair dan al-Walid per sektor: kotak abu-abu (sesudah babak 1), nama dan waktu sama."""
    for s in range(gb.N_SECT):
        keep = lambda th, s=s: gb._sector(th) == s
        ts = gb.T_WALID0 + gb.T_WALID_STEP * s
        ob, H = gb._mesh(f'zubair_serambi_{s}', gb._portico_parts(L, 'zubair', gates, keep), coll)
        era.span(ob, gb.T_ZUBAIR_IN[0], ts - 0.3, 'grow', 'sink', gb.T_ZUBAIR_IN[1], 0.4, height=H); ob['wave'] = 'zubair'
        ob, H = gb._mesh(f'walid_serambi_{s}', gb._portico_parts(L, 'walid', gates, keep), coll)
        era.span(ob, ts, gb.T_WALID_OUT0 + gb.T_WALID_OUT_STEP * s, 'grow', 'sink', gb.D_WALID_IN, gb.D_WALID_OUT, height=H)
        ob['wave'] = 'walid'


# ---------------------------------------------------------------------------------------------------- build

def _height(acc):
    z = [v[2] for v in acc.V] + [p[2] for p in acc.IP]
    return (max(z) - min(z)) if z else 1.0

def build(scene):
    t0 = time.time()
    rng = random.Random(SEED)                # urutan acak sama persis dengan greybox.early.build
    coll = geo.coll(NAME)
    L = gb.Layout(rng)
    alleys, gates = gb._alleys(rng, L)
    houses = gb._pack(rng, L, alleys)
    gb._schedule(rng, L, houses)
    gb._massing(rng, houses)
    houses = gb._camera_guard(houses)
    P.make_protos()
    ctx = Ctx(houses); _prep(ctx, houses)
    stats = dict(doors=0, wins=0, awnings=0, ladders=0, yards=0)
    groups = {}
    for h in houses:
        groups.setdefault(h['key'], []).append(h)
    n_obj = 0; phys = []
    for key, hs in sorted(groups.items(), key=lambda kv: (kv[1][0]['t_out'], str(kv[0]))):
        h0 = hs[0]
        nm = f'rumah_{h0["wave"]}_{h0["t_out"]:05.2f}' + (f'_s{key[1]}' if h0['wave'] == 'walid' else '')
        if h0['wave'] == 'umar':
            perab = P.Acc()
            for k, h in enumerate(hs):
                acc = P.Acc()
                _house(acc, perab, h, ctx, stats)
                ob = acc.to_object(f'{nm}_{k:02d}', coll)
                H = _height(acc)
                era.span(ob, None, h['t_out'], mode_out=h['mode'], dur_out=h['dur'], height=H + 0.2)
                ob['wave'] = 'umar'; ob['n_rumah'] = 1; ob['physika'] = 'runtuh_debu'
                ob['t_collapse'] = float(h['t_out']); ob['house_h'] = round(float(H), 2)
                phys.append((ob.name, h['t_out'], len(acc.F)))
                n_obj += 1
            if perab.IP or perab.F:
                ob = perab.to_object(nm.replace('rumah_', 'perabot_'), coll)
                era.span(ob, None, h0['t_out'], mode_out='sink', dur_out=h0['dur'], height=max(_height(perab), 1.0))
                ob['wave'] = 'umar'; ob['perabot'] = 1
        else:
            acc = P.Acc()
            for h in hs:
                _house(acc, None, h, ctx, stats)
            ob = acc.to_object(nm, coll)
            era.span(ob, None, h0['t_out'], mode_out=h0['mode'], dur_out=h0['dur'], height=_height(acc) + 0.2)
            ob['wave'] = h0['wave']; ob['n_rumah'] = len(hs)
            n_obj += 1
    rng2 = random.Random(SEED + 638)
    _umar(L, gates, coll, rng2)
    _utsman(L, gates, coll, rng2)
    _later_porticos(L, gates, coll)
    waves = {}
    for h in houses:
        waves[h['wave']] = waves.get(h['wave'], 0) + 1
    nf = sum(len(o.data.polygons) for o in coll.all_objects if o.type == 'MESH')
    print(f'[early] rumah {len(houses)} dalam {n_obj} objek (dekat {sum(1 for h in houses if h["near"])}); '
          f'{len(coll.all_objects)} objek koleksi; {nf} muka; gelombang {waves}; {stats}; {time.time() - t0:.0f} dtk', flush=True)
    for nm, t, f in phys:
        print(f'[early] physika {nm} t_collapse {t:.2f} muka {f}', flush=True)
