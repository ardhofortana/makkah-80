"""Kota modern, kualitas final (tahap 5, gelombang 3): bangunan, jalan, lampu, lalu lintas. Mengganti greybox/city.py
untuk seluruh film. Tata letak, tinggi, dan waktu tumbuh setiap bangunan serta garis jalan diimpor dari greybox.city
(urutan rng yang sama), jadi massa dan siluet yang disetujui di animatic tidak berubah; yang bertambah adalah detail.

Isi (bahan dan pembantu di detail/city_parts.py):
1. Bangunan. Satu mesh per (ubin 500 m, ember waktu 0,5 dtk) seperti kotak abu-abu, tumbuh dengan era.span 'grow'.
   Detail menurut ukuran piksel terbesar selama tampak (`ppm`, piksel 4K per meter dari camera.at):
     tak pernah tampak : prisma polos
     semua yang tampak : fasad (bahan: jendela per petak sejajar dinding, lantai, balkon, pilar, kaca), kepala tangga
     ppm > 0,9         : podium, mahkota mundur, badan bertingkat, menara bulat, parapet, paviliun atap
     ppm > 1,2 / 1,7 / 2: tandon air, unit AC, parabola; ppm > 2,2: pilar tegak menonjol di menara
2. Jalan: pita aspal menempel medan dengan median, kansteen, trotoar, dinding penahan di lereng, jembatan dengan pelat,
   pagar, dan tiang, mulut terowongan di tempat jalan OSM masuk ke lereng.
3. Lampu jalan: bola kecil di puncak tiang, diameter >= 1,5 piksel 4K dari kamera akhir (tidak berkedip), natrium atau
   LED per ruas. Genangan cahaya di aspal dan di kaki fasad dihitung di bahan.
4. Lalu lintas: titik di atas jalur (ruas OSM disambung), digerakkan Geometry Nodes dari Scene Time; lajur kanan,
   30-70 km/jam, kecepatan sama dalam satu lajur; lampu putih di depan, merah di belakang. Mobil parkir di tepi jalan.
Malam dtk 72-78 (greybox.city.NIGHT). Deterministik (SEED). Data (c) OpenStreetMap contributors, ODbL.
"""
import math, random, time
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon
from lib import era, geo, osm, terrain, camera
from greybox import city as C
from detail import city_parts as K

NAME = 'city'
SEED = 6181
PX4K = 3840.0 / 36.0                                   # piksel 4K per mm lensa
PX_AKHIR = PX4K * camera.FINAL_LENS                    # piksel fokus kamera akhir
CAM = np.array(camera.FINAL_CAM, float)
F4 = np.float32
lin = lambda c: np.asarray(c, float) ** 2.2

# ============================================================================== ukuran di layar

def piksel(x, y, z, t0, times=np.arange(55.0, 80.01, 0.25), pad=30.0):
    """Piksel 4K per meter terbesar selama titik ada di bingkai pada `times` (0 = tidak pernah tampak)."""
    X = np.stack([x, y, z], 1).astype(float); best = np.zeros(len(X)); t0 = np.broadcast_to(t0, (len(X),))
    for t in times:
        p, tgt, lens = camera.at(float(t)); p = np.array(p); f = np.array(tgt) - p; f /= np.linalg.norm(f)
        r = np.cross(f, (0, 0, 1.0)); r /= np.linalg.norm(r); u = np.cross(r, f)
        d = X - p; zc = d @ f; hx, hy = 18.0 / lens, 10.125 / lens
        v = (zc > 5) & (np.abs(d @ r) < hx * zc + pad) & (np.abs(d @ u) < hy * zc + pad * 1.4) & (t0 <= t)
        best = np.maximum(best, np.where(v, PX4K * lens / np.maximum(np.linalg.norm(d, axis=1), 1.0), 0.0))
    return best

_ZB = None

def dem_halus(x, y):
    """DEM dikaburkan (+-20 m): sumbu jalan yang mulus dan sama di simpul pertemuan ruas."""
    global _ZB
    z, x0, y0, dx = terrain.grid()
    if _ZB is None:
        b = z.astype(float)
        for _ in range(3):
            for ax in (0, 1):
                b = 0.25 * np.roll(b, 1, ax) + 0.5 * b + 0.25 * np.roll(b, -1, ax)
        _ZB = b
    i = (np.asarray(x) - x0) / dx; j = (y0 - np.asarray(y)) / dx
    i0 = np.clip(np.floor(i).astype(int), 0, z.shape[1] - 2); j0 = np.clip(np.floor(j).astype(int), 0, z.shape[0] - 2)
    fx = np.clip(i - i0, 0, 1); fy = np.clip(j - j0, 0, 1); A = _ZB
    return A[j0, i0] * (1 - fx) * (1 - fy) + A[j0, i0 + 1] * fx * (1 - fy) + A[j0 + 1, i0] * (1 - fx) * fy + A[j0 + 1, i0 + 1] * fx * fy

class Peta:
    """Raster kecil untuk cahaya lampu jalan di sekitar bangunan."""
    def __init__(self, half=4900.0, cell=8.0):
        self.h, self.c, self.n = half, cell, int(2 * half / cell); self.a = np.zeros((self.n, self.n), F4)
    def ij(self, x, y):
        return (np.clip(((np.asarray(x) + self.h) / self.c).astype(int), 0, self.n - 1), np.clip(((np.asarray(y) + self.h) / self.c).astype(int), 0, self.n - 1))
    def tambah(self, x, y, w):
        i, j = self.ij(x, y); np.add.at(self.a, (j, i), w)
    def kabur(self, k):
        for _ in range(k):
            for ax in (0, 1):
                self.a = 0.25 * np.roll(self.a, 1, ax) + 0.5 * self.a + 0.25 * np.roll(self.a, -1, ax)
    def di(self, x, y):
        i, j = self.ij(x, y); return self.a[j, i]

# ============================================================================== jalan

# trotoar/bahu (m), kuat lampu, tinggi tiang (m), warna aspal (sRGB)
KELAS = {
    'motorway': (1.2, 1.0, 11, .255), 'motorway_link': (1.0, .9, 10, .25), 'trunk': (1.4, 1.0, 11, .255), 'trunk_link': (1.0, .9, 10, .25),
    'primary': (2.4, .95, 10, .26), 'primary_link': (1.6, .85, 9, .26), 'secondary': (2.4, .85, 9, .27), 'secondary_link': (1.6, .8, 9, .27),
    'tertiary': (2.2, .70, 8.5, .28), 'tertiary_link': (1.4, .7, 8.5, .28), 'unclassified': (1.5, .5, 7.5, .29), 'residential': (1.3, .42, 7, .30),
    'road': (1.3, .42, 7, .30), 'living_street': (1.0, .42, 6, .33), 'service': (.5, 0, 6, .30), 'pedestrian': (.3, .24, 5, .40),
}
URUT = ['motorway', 'trunk', 'motorway_link', 'trunk_link', 'primary', 'primary_link', 'secondary', 'secondary_link', 'tertiary', 'tertiary_link',
        'unclassified', 'residential', 'road', 'living_street', 'service', 'pedestrian']

_MEDAN = [None]

def siapkan_medan():
    """BVH medan final (`medan_detail` dari terrain_detail, dirakit sebelum city). Tanpa modul itu: DEM saja."""
    ob = bpy.data.objects.get('medan_detail'); _MEDAN[0] = None
    if ob:
        bpy.context.view_layer.update(); _MEDAN[0] = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())

def tanah(x, y, dem):
    """Tinggi permukaan medan final di (x, y); `dem` di luar medan atau bila medan final tidak ada."""
    if _MEDAN[0] is None:
        return dem
    q = [_MEDAN[0].ray_cast(Vector((a, b, 3000.0)), Vector((0, 0, -1)))[0] for a, b in zip(x, y)]
    return np.array([d if c is None else c.z for c, d in zip(q, dem)])

def kepadatan(roads, blds, fill):
    """rd['padat'] 0..1: jalan kecil yang melintasi bukit tanpa bangunan (kurang dari ~6 dalam petak 135 m) lampunya redup dan
    hampir tanpa mobil parkir, seperti di foto senja; jalan besar tidak berubah."""
    x = np.concatenate([[b['x'] for b in blds], fill['x']]); y = np.concatenate([[b['y'] for b in blds], fill['y']]); e = np.arange(-7200, 7201, 45.0)
    H = np.pad(np.histogram2d(x, y, [e, e])[0], 1); n = len(e) - 1; H = sum(H[1 + a:n + 1 + a, 1 + b:n + 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1))
    for rd in roads:
        if rd['hw'] in ('unclassified', 'residential', 'road', 'living_street', 'tertiary', 'service'):
            P, _ = C._resample(rd['xy'], 30.0); i, j = (np.clip(((P[:, k] + 7200) // 45).astype(int), 0, n - 1) for k in (0, 1))
            rd['padat'] = float(np.clip(H[i, j].mean() / 6.0, 0, 1))

def ruas(rd, excl_bb):
    """Geometri satu ruas jalan: titik P, jarak s, tinggi Z, normal kiri nm, ruas yang dibuang (masjid, plaza, Abraj)."""
    far = np.hypot(*rd['xy'].mean(0)) > 3300
    P, s = C._resample(rd['xy'], 12.0 if far else 7.0)
    if len(P) < 2:
        return None
    mid = (P[:-1] + P[1:]) / 2; drop = np.zeros(len(mid), bool)
    a, b = P.min(0), P.max(0)
    for (x0, y0, x1, y1), ring in excl_bb:
        if b[0] >= x0 and a[0] <= x1 and b[1] >= y0 and a[1] <= y1:
            drop |= C._inside(mid[:, 0], mid[:, 1], ring)
    d = np.diff(P, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    tg = np.zeros_like(P); tg[:-1] += d; tg[1:] += d; tg /= np.maximum(np.hypot(*tg.T), 1e-6)[:, None]
    nm = np.stack([-tg[:, 1], tg[:, 0]], 1)
    hw = rd['w'] / 2; ht = hw + KELAS[rd['hw']][0]
    up = 0.32 + 0.03 * (15 - URUT.index(rd['hw'])) / 15 + np.where(np.hypot(P[:, 0], P[:, 1]) > 2900, 0.9, 0.0)
    zt = np.stack([terrain.height(P[:, 0] + nm[:, 0] * o, P[:, 1] + nm[:, 1] * o) for o in (-ht, -ht / 2, 0, ht / 2, ht)], 1)
    # medan final (bukit batu terrain_detail) boleh berbeda dari DEM: jalan naik paling banyak 1,2 m di atas tonjolannya, dan
    # dinding, pelat, serta pilar turun sampai ke permukaan yang lebih rendah
    zf = zt if far else np.stack([tanah(P[:, 0] + nm[:, 0] * o, P[:, 1] + nm[:, 1] * o, zt[:, i]) for i, o in enumerate((-ht, -ht / 2, 0, ht / 2, ht))], 1)
    Z = np.maximum(dem_halus(P[:, 0], P[:, 1]), np.maximum(zt.max(1), np.minimum(zf.max(1), zt.max(1) + 1.2))) + up; zt = np.minimum(zt, zf)
    for _ in range(3):
        if len(Z) > 2:
            Z[1:-1] = np.maximum(Z[1:-1], 0.5 * (Z[:-2] + Z[2:]))
    if rd['bridge'] and s[-1] > 1:                         # sama dengan kotak abu-abu
        u = s / s[-1]
        Z = np.maximum(Z, Z[0] + (Z[-1] - Z[0]) * u + 6.0 * max(rd['layer'], 1) * np.sin(math.pi * u) * min(1.0, s[-1] / 120.0))
    if rd['hw'] == 'pedestrian' and np.hypot(*P.mean(0)) < 900:
        # jalur pejalan di Abu Qubais: di lapangan menembus bukit (Jembatan Safa) atau berupa tangga; pita selebar 5 m yang
        # memanjat bukit batu tidak masuk akal, jadi jalur yang lewat di bawah bukit atau lebih curam dari 28% tidak digambar
        curam = np.abs(np.diff(zt[:, 2])) / np.maximum(np.diff(s), .1) > .28
        if (zt[:, 2] - Z[0] - (Z[-1] - Z[0]) * s / s[-1]).max() > 7.0 or curam.mean() > .3:
            return None
        drop |= curam
    return dict(P=P, s=s, Z=Z, nm=nm, tg=tg, zt=zt, drop=drop, hw=hw, ht=ht, rd=rd)

def natrium(rd):
    """Jenis lampu satu jalan: natrium jingga atau LED putih hangat; sama untuk ruas berurutan di kawasan yang sama."""
    c = rd['xy'].mean(0)
    if rd['hw'].split('_')[0] in ('motorway', 'trunk', 'primary') and np.hypot(*c) < 1500:
        return True                                        # foto senja: jalan besar di sekitar Haram jingga natrium
    r = random.Random(f"{int(c[0] // 900)},{int(c[1] // 900)},{rd['hw'].split('_')[0]}").random()
    return r > {'motorway': .25, 'trunk': .3, 'primary': .3, 'pedestrian': .8}.get(rd['hw'].split('_')[0], .4)

def bangun_jalan(S, roads, excl_bb, own, rng):
    """Pita, dinding penahan, jembatan, tiang dan kepala lampu. Kembali (ruas untuk lalu lintas, lampu, peta cahaya)."""
    R = []; LM = []
    beton = (*lin((.52, .47, .40)), .5)
    for rd in roads:
        r = ruas(rd, excl_bb)
        if r is None or r['drop'].all():
            continue
        R.append(r)
        P, s, Z, nm, zt, hw, ht = (r[k] for k in ('P', 's', 'Z', 'nm', 'zt', 'hw', 'ht'))
        side, kl, tpole, asp = KELAS[rd['hw']]; kl *= .42 + .58 * rd.get('padat', 1.0)
        dua = hw * 2 > C.ROADS[rd['hw']][0] * 1.2
        sp, both = C.ROADS[rd['hw']][2], C.ROADS[rd['hw']][3]
        nat = natrium(rd); ph = rng.random() * sp if sp else 0.0
        k = np.nonzero(~r['drop'])[0]
        own_i = np.array([own((P[j, 0] + P[j + 1, 0]) / 2, (P[j, 1] + P[j + 1, 1]) / 2) for j in (k // 40 * 40 + 20).clip(0, len(P) - 2)])
        Le = np.column_stack([P + nm * ht, Z]); Ri = np.column_stack([P - nm * ht, Z])
        co = np.stack([Ri[k], Ri[k + 1], Le[k + 1], Le[k]], 1)
        uv = np.zeros((len(k), 4, 2)); uv[:, :2, 0] = -ht; uv[:, 2:, 0] = ht
        uv[:, 0, 1] = uv[:, 3, 1] = s[k]; uv[:, 1, 1] = uv[:, 2, 1] = s[k + 1]
        warna = K.NATRIUM if nat else K.LED
        S.add(co, uv, (hw, 1.1 if dua else 0.0, ph, sp), (*lin((asp, asp * .97, asp * .92)), 0), (*warna, kl), 0, own_i)
        # sisi: dinding penahan sampai ke medan, atau pelat dan pagar jembatan
        z_ed = {1: (Le, zt[:, 4]), -1: (Ri, zt[:, 0])}
        layang = rd['bridge'] and (Z - zt.max(1)).max() > 3.0
        for sg, (E, zg) in z_ed.items():
            zb = np.where(layang & (Z - zg > 2.5), Z - 1.4, zg - 1.0)
            j = k[(E[k, 2] - zg[k] > 0.45) | (E[k + 1, 2] - zg[k + 1] > 0.45)]
            if len(j):
                Eb = E.copy(); Eb[:, 2] = zb; tp = E.copy(); tp[:, 2] += 0.95 if layang else 0.35
                q = np.stack([Eb[j], Eb[j + 1], tp[j + 1], tp[j]], 1)
                S.add(q if sg < 0 else q[:, ::-1], None, 0, beton, (0, (.012 if nat else -.012) * kl, 0, 0), 1, own((P[j[0], 0]), P[j[0], 1]))
        if layang:
            hi = Z - zt[:, 2]
            for sj in np.arange(18.0, s[-1] - 10, 32.0):
                j = int(np.searchsorted(s, sj))
                if hi[j] > 4.0 and not r['drop'][min(j, len(r['drop']) - 1)]:
                    ang = math.atan2(r['tg'][j, 1], r['tg'][j, 0])
                    K.boxes(S, P[j:j + 1, 0], P[j:j + 1, 1], np.array([1.6]), np.array([min(hw * 1.1, 7.0)]), np.array([ang]), np.array([zt[j, 2] - 1]), np.array([Z[j] - 0.9]), beton, 1, own(P[j, 0], P[j, 1]))
        if sp:
            ls = np.arange(ph, s[-1], sp)
            for n_, q in enumerate(ls):
                j = min(max(int(np.searchsorted(s, q)) - 1, 0), len(s) - 2)
                if r['drop'][j]:
                    continue
                f = (q - s[j]) / max(s[j + 1] - s[j], 1e-6); p = P[j] * (1 - f) + P[j + 1] * f; n2 = nm[j]; z = Z[j] * (1 - f) + Z[j + 1] * f
                for sg in ((1, -1) if both else ((1,) if n_ % 2 == 0 else (-1,))):
                    LM.append((p[0] + n2[0] * sg * (hw + .5), p[1] + n2[1] * sg * (hw + .5), z, tpole, kl, nat))
    LM = np.array(LM, float); bad = np.zeros(len(LM), bool)
    for _, ring in excl_bb:
        bad |= C._inside(LM[:, 0], LM[:, 1], ring)
    LM = LM[~bad]
    ppm = piksel(LM[:, 0], LM[:, 1], LM[:, 2] + 8, 0, np.arange(58, 80.1, 0.5)); LMx = LM[ppm <= 0]; LM, ppm = LM[ppm > 0], ppm[ppm > 0]
    G = {1: Peta(), 0: Peta()}
    for q in (0, 1):
        m = LM[:, 5] == q; G[q].tambah(LM[m, 0], LM[m, 1], LM[m, 4]); G[q].kabur(5); G[q].a *= 14.0
    kepala_lampu(S, LM, ppm, own, rng)
    return R, LM, G, LMx

def kepala_lampu(S, LM, ppm, own, rng):
    """Kepala dan tiang lampu untuk baris LM (x, y, z, tinggi tiang, kuat, natrium)."""
    n = len(LM); own_l = np.array([own(x, y) for x, y in LM[:, :2]])
    D = np.linalg.norm(LM[:, :3] + (0, 0, 9) - CAM, axis=1); rad = np.maximum(0.5 * (1.7 + 1.2 * LM[:, 4]) * D / PX_AKHIR, 0.30)
    top = LM[:, :3] + np.stack([np.zeros(n), np.zeros(n), LM[:, 3]], 1)
    L0 = 1.25 * (0.12 + 0.88 * LM[:, 4]) * (1300.0 / np.maximum(D, 1000.0)) ** 0.7 * np.exp(rng.normal(0, .16, n))
    W = np.where(LM[:, 5:6] > .5, np.array([K.NATRIUM]), np.array([K.LED])) * L0[:, None]
    tri = (K.OKTA_V[np.array(K.OKTA_F)][None] * rad[:, None, None, None] + top[:, None, None, :]).reshape(-1, 3, 3)
    A = np.zeros((n, 4)); A[:, 0] = 0.01 + 0.22 * rng.random(n) ** 1.5
    r8 = lambda a: np.repeat(a, 8, axis=0)
    S.add(tri, None, r8(A), r8(np.column_stack([W, np.zeros(n)])), 0, 2, r8(own_l))
    m = ppm > 2.4                                          # tiang hanya di tempat lebarnya hampir satu piksel
    K.boxes(S, LM[m, 0], LM[m, 1], np.full(m.sum(), .22), np.full(m.sum(), .22), np.zeros(m.sum()), LM[m, 2] - 1, top[m, 2], (*lin((.45, .44, .42)), 0), 1, own_l[m])

# ============================================================================== mulut terowongan

def lampu_cakrawala(S, own, rng, yaw_=C.FAR_YAW, a0=170, a1=256, maks=26):
    """Titik lampu di luar isian jauh (r 6,3-8,9 km) sampai cakrawala: jalan antarkota di dasar lembah dan gugus kecil
    permukiman, di irisan pandang kamera akhir. Hanya titik cahaya; di siang hari tidak terlihat."""
    z, x0, y0, dx = terrain.grid(); rel = C.relief(); X = []
    def rendah(p):
        i, j = int(round((p[0] - x0) / dx)), int(round((y0 - p[1]) / dx))
        return 5 < i < z.shape[1] - 5 and 5 < j < z.shape[0] - 5 and rel[j, i] < 38
    def irisan(p):
        yaw = math.degrees(math.atan2(p[0] - CAM[0], p[1] - CAM[1])) % 360; return yaw_[0] < yaw < yaw_[1] and 6300 < math.hypot(*p) < 8900
    n = 0
    for _ in range(4000):
        if n >= maks: break
        a, r = rng.uniform(a0, a1), rng.uniform(5400, 8600); p = CAM[:2] + r * np.array([math.sin(math.radians(a)), math.cos(math.radians(a))])
        if not (irisan(p) and rendah(p)):
            continue
        n += 1; nat = rng.random() < .7
        if n % 3:                                          # jalan
            th = rng.uniform(0, 2 * math.pi); bel = 0.0
            for k in range(int(rng.uniform(25, 70))):
                bel = .8 * bel + rng.normal(0, .05); th += bel; p = p + rng.uniform(25, 95) * np.array([math.cos(th), math.sin(th)])
                if not (irisan(p) and rendah(p)): break
                if rng.random() < .68: X.append((p[0], p[1], nat, .62))
        else:                                              # gugus
            for k in range(int(rng.uniform(15, 45))):
                q = p + rng.normal(0, 230, 2)
                if irisan(q) and rendah(q): X.append((q[0], q[1], rng.random() < .5, .5))
    X = np.array(X); n = len(X); P = np.column_stack([X[:, 0], X[:, 1], terrain.height(X[:, 0], X[:, 1]) + 9]); D = np.linalg.norm(P - CAM, axis=1)
    W = np.where(X[:, 2:3] > .5, np.array([K.NATRIUM]), np.array([K.LED])) * (.55 * X[:, 3] * np.exp(rng.normal(0, .5, n)))[:, None]
    tri = (K.OKTA_V[np.array(K.OKTA_F)][None] * (.5 * 2.1 * D / PX_AKHIR)[:, None, None, None] + P[:, None, None, :]).reshape(-1, 3, 3); A = np.zeros((n, 4)); A[:, 0] = .02 + .3 * rng.random(n)
    S.add(tri, None, np.repeat(A, 8, 0), np.repeat(np.column_stack([W, np.zeros(n)]), 8, 0), 0, 2, own)
    return n

def portal(S, p, d, z, w, o, t=5.6):
    """Portal beton di titik p menghadap keluar lereng (d = arah masuk), bukaan w x t meter, dalamnya remang berlampu."""
    beton = (*lin((.60, .54, .46)), .5); ang = math.atan2(d[1], d[0]); nl = np.array([-d[1], d[0]])
    def kotak(a, lat, dx, dy, z0, z1):
        K.boxes(S, np.array([p[0] + d[0] * a + nl[0] * lat]), np.array([p[1] + d[1] * a + nl[1] * lat]), np.array([dx]), np.array([dy]), np.array([ang]), np.array([z0]), np.array([z1]), beton, 1, o)
    kotak(7, w / 2 + .9, 14, 1.8, z - 2, z + t + 2); kotak(7, -w / 2 - .9, 14, 1.8, z - 2, z + t + 2)          # dinding samping
    kotak(7, 0, 14, w + 3.6, z + t, z + t + 2.6); kotak(0.2, 0, 1.0, w + 6.0, z + t + .5, z + t + 3.2)         # balok atas, bibir
    a, b = p + d * 9 - nl * w / 2, p + d * 9 + nl * w / 2
    S.add(np.array([[(*a, z - .5), (*b, z - .5), (*b, z + t + .1), (*a, z + t + .1)]]), None, 0, (*lin((.30, .26, .20)), .5), (0, .45, 0, 0), 1, o)

def terowongan(S, R, own):
    """Portal beton di tempat jalan OSM masuk ke terowongan yang menembus lereng (medan naik > 5 m dalam 45 m)."""
    ujung = {}
    for r in R:
        for j, sg in ((0, 1), (len(r['P']) - 1, -1)):
            ujung.setdefault(tuple(np.round(r['P'][j]).astype(int)), []).append((r, j))
    n = 0
    for e in osm.overpass('osm_roads'):
        t = e.get('tags', {})
        if t.get('highway') not in C.ROADS or t.get('tunnel') in (None, 'no') or t.get('highway') in ('service', 'pedestrian'):
            continue
        xy = np.array(osm.element_xy(e), float)
        if len(xy) < 2:
            continue
        for p, seq in ((xy[0], xy), (xy[-1], xy[::-1])):
            key = tuple(np.round(p).astype(int)); hit = next((ujung[(key[0] + a, key[1] + b)] for a in (0, 1, -1) for b in (0, 1, -1) if (key[0] + a, key[1] + b) in ujung), None)
            if not hit:
                continue
            r, j = hit[0]; Q, sq = C._resample(seq, 5.0); k = min(len(Q) - 1, 9)
            d = Q[min(3, len(Q) - 1)] - Q[0]; d /= max(np.hypot(*d), 1e-6)
            z = r['Z'][j]
            if sq[-1] < 60 or terrain.height(*Q[k]) - terrain.height(*p) < 5.0:
                continue
            portal(S, p, d, z, C.ROADS[t['highway']][0] + 3.0, own(*p)); n += 1
    return n

# ============================================================================== bangunan

WARNA = {   # sRGB, bobot
    'menara': ([(.78, .69, .55), (.73, .63, .49), (.69, .61, .51), (.81, .75, .65), (.60, .53, .44), (.55, .47, .38), (.50, .42, .34), (.68, .65, .60), (.50, .47, .44)],
               [3, 3, 2.5, 2.4, 2, 1.4, .8, 1.5, .5]),
    'sedang': ([(.80, .73, .61), (.72, .63, .50), (.84, .81, .74), (.70, .57, .46), (.62, .57, .50), (.55, .47, .38), (.66, .55, .40), (.52, .49, .45), (.76, .68, .58)],
               [3, 3, 1.6, 1.5, 2, 1.5, 1.5, 1.2, 2.5]),
    'rendah': ([(.84, .80, .72), (.76, .68, .55), (.68, .57, .43), (.60, .45, .35), (.53, .48, .42), (.71, .60, .48), (.62, .55, .47), (.50, .40, .32), (.78, .73, .65)],
               [1.6, 3, 2.5, 1.8, 2.2, 2.5, 2.2, 1.2, 2.2]),
    'atap':   ([(.60, .55, .47), (.50, .45, .38), (.68, .64, .56), (.42, .38, .33), (.55, .43, .34), (.74, .71, .65), (.57, .52, .46)], [3, 2.5, 2, 1.6, 1.4, 1, 2]),
}

def pilih(rng, nama, n):
    c, w = WARNA[nama]; w = np.array(w, float); return np.array(c)[rng.choice(len(c), n, p=w / w.sum())]

HOTEL_HARAM = {142133172, 210564288, 210564287, 142133165, 142230841, 539477577, 660801228, 660801229, 660801979, 660801980, 187620395, 187627120, 457669763}

def info_osm():
    """{(x, y) titik rata-rata cincin: tag OSM + id} untuk mencocokkan bangunan dari greybox.city.osm_buildings."""
    out = {}
    for e in osm.overpass('osm_buildings'):
        if 'building' in e.get('tags', {}):
            R = C._clean_ring(osm.element_xy(e))
            if R:
                out[(round(sum(p[0] for p in R) / len(R), 1), round(sum(p[1] for p in R) / len(R), 1))] = {**e['tags'], 'id': e['id']}
    return out

class Bangunan:
    """Semua bangunan sebagai larik, dengan cincin per indeks dan daftar bagian (prisma) yang dirakit per jumlah sisi."""

    def __init__(self, blds, fill, far, own, rng):
        nb, nf, nr = len(blds), len(fill['x']), len(far['x']); N = self.N = nb + nf + nr
        cat = lambda k: np.concatenate([[b[k] for b in blds], fill[k], far[k]])
        self.x, self.y, self.z0, self.z1, self.t = (cat(k) for k in ('x', 'y', 'z0', 'z1', 't'))
        z = lambda k: np.concatenate([np.zeros(nb), fill[k], far[k]])
        self.w, self.d, self.ang = z('w'), z('d'), z('ang')
        self.src = np.concatenate([np.zeros(nb, int), np.ones(nf, int), np.full(nr, 2)])
        self.ring = [np.asarray(b['ring'], float) for b in blds] + list(K.ring_box(self.x[nb:], self.y[nb:], self.w[nb:], self.d[nb:], self.ang[nb:]))
        self.own = np.array([own(self.x[i], self.y[i], self.t[i], self.src[i] == 2) for i in range(N)])
        self.ppm = piksel(self.x, self.y, (self.z0 + self.z1) / 2, self.t)
        self.area = np.array([abs(0.5 * np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1])) for r in self.ring])
        h = self.h = self.z1 - self.z0; r = self.r = np.hypot(self.x, self.y)
        self.zg = self.z0 + np.where(self.src == 2, 2.5, 0.8); H = np.maximum(self.z1 - self.zg, 2.5)
        self.nst = np.maximum(np.round(H / K.STOREY), 1.0); self.sth = H / self.nst
        U = rng.random((N, 14)); self.U = U
        tower = self.tower = h > 60; mid = (h > 22) & ~tower; low = ~tower & ~mid
        st = np.where(tower, np.select([U[:, 0] < .48, U[:, 0] < .76, U[:, 0] < .83], [K.PILAR, K.TITIK, K.KACA], K.BALKON),
                      np.where(mid, np.select([U[:, 0] < .44, U[:, 0] < .72, U[:, 0] < .87, U[:, 0] < .96], [K.TITIK, K.BALKON, K.PILAR, K.PITA], K.KACA),
                               np.select([U[:, 0] < .72, U[:, 0] < .94], [K.TITIK, K.BALKON], K.PITA)))
        # hotel di tepi Haram (OSM) dan warna bangunan yang tercatat di OSM; Abraj As Safwah di depan Abraj al-Bait
        info = info_osm(); inf = [info.get((round(b['x'], 1), round(b['y'], 1)), {}) for b in blds] + [{}] * (nf + nr)
        haram = np.array([i < nb and h[i] > 62 and (inf[i].get('id') in HOTEL_HARAM or (r[i] < 760 and st[i] == K.KACA)) for i in range(N)]); st = np.where(haram, K.HARAM, st)
        self.style = st
        j = lambda a, b, k: a + (b - a) * U[:, k]
        self.wf = np.select([st == K.TITIK, st == K.BALKON, st == K.PILAR, st == K.KACA], [np.where(low, j(.26, .42, 1), j(.32, .54, 1)), j(.36, .50, 1), j(.46, .66, 1), j(.86, .93, 1)], np.where(st == K.HARAM, .40, 1.0))
        self.hf = np.select([st == K.TITIK, st == K.BALKON, st == K.PILAR, st == K.KACA], [np.where(low, j(.32, .44, 2), j(.38, .54, 2)), j(.42, .52, 2), j(.50, .64, 2), j(.70, .84, 2)], np.where(st == K.HARAM, .47, j(.34, .46, 2)))
        self.bay = np.where(low, j(2.8, 3.8, 3), np.where(mid, j(3.0, 4.2, 3), j(3.2, 4.4, 3)))
        self.bay = np.where(self.src == 2, j(3.6, 5.0, 3), np.where(haram, 3.5, self.bay))
        w = np.where(tower[:, None], pilih(rng, 'menara', N), np.where(mid[:, None], pilih(rng, 'sedang', N), pilih(rng, 'rendah', N)))
        kacah = (st == K.KACA)[:, None]; w = np.where(kacah, w * np.array([.78, .76, .74]), w)
        self.col = np.clip(lin(w) * np.exp(rng.normal(.02, .17, N))[:, None] * np.exp(rng.normal(0, .025, (N, 3))), .02, .68)
        for i in range(nb):
            c = inf[i].get('building:colour', '')
            if c.startswith('#') and len(c) == 7:
                self.col[i] = lin([int(c[k:k + 2], 16) / 255 for k in (1, 3, 5)])
            elif haram[i]:
                self.col[i] = lin((.75, .665, .55)) * (.9 + .2 * U[i, 6])
        g = self.col @ np.array([.30, .59, .11]); self.col = (self.col * .84 + g[:, None] * .16) * np.array([1.03, .985, 1.0])     # krem kemerahan, bukan kuning
        self.col = np.where(haram[:, None], self.col * .80, self.col)
        self.roof = np.clip(lin(pilih(rng, 'atap', N)) * np.exp(rng.normal(0, .15, N))[:, None], .03, .60)
        for c in (self.col, self.roof):                    # merah bata ditahan supaya tidak menjadi merah muda di senja
            q = c[:, 0] / c[:, 1]; c[:, 1] = c[:, 0] / np.where(q > 1.40, 1.40 + .35 * (q - 1.40), q)
        dekat = np.clip(1 - (r - 700) / 1700, 0, 1)
        lit = (.035 + .095 * dekat) * np.exp(rng.normal(0, .55, N)) * np.where(tower, 1.15, 1.0)
        self.lit = np.where(U[:, 4] < .13, lit * .12, np.clip(lit, 0, .30)) * np.where(haram, .45, 1.0)
        kios = np.array([inf[i].get('id') in (670985851, 670985852) for i in range(N)])     # bangunan servis kecil di pelataran: batu pucat, gelap
        self.col[kios] = lin((.80, .765, .70)); self.roof[kios] = lin((.78, .75, .69)); self.lit[kios] = 0
        self.crown = (h > 62) & (r < 1500) & (U[:, 5] < .20) & (self.ppm > 0)
        self.seed = U[:, 6]
        self.bagian = []

    def cincin(self, idx, k=None):
        """Cincin bangunan idx (dengan jumlah sisi sama), diskalakan k terhadap titik beratnya."""
        R = np.stack([self.ring[i] for i in idx])
        if k is None:
            return R
        c = R.mean(1, keepdims=True); return c + (R - c) * np.asarray(k, float).reshape(-1, 1, 1)

    def tambah(self, idx, R, zb, zt, par, blank=None):
        self.bagian.append((np.asarray(idx), R, np.asarray(zb, float), np.asarray(zt, float), np.broadcast_to(np.asarray(par, float), (len(idx),)), blank))

    # ---------------------------------------------------------------- massa
    def massa(self, rng):
        n = np.array([len(r) for r in self.ring]); cembung = np.ones(self.N, bool)
        for i in np.nonzero((self.src == 0) & (self.h > 40))[0]:
            R = self.ring[i]; a = np.roll(R, -1, 0) - R; b = np.roll(a, -1, 0); cr = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
            cembung[i] = (cr > -1.0).all() or n[i] > 40
        U, h, ppm = self.U, self.h, self.ppm; tampak = ppm > .9; kotak = self.src > 0
        par = np.where(ppm > 1.0, .9 + .4 * U[:, 7], 0.0)
        pod = tampak & (h > 48) & cembung & (U[:, 8] < .62) & (self.area > 320)
        mahk = tampak & (h > 48) & cembung & (U[:, 9] < .50)
        bulat = tampak & kotak & (h > 60) & (U[:, 10] < .17)
        belah = tampak & kotak & (h > 17) & ~pod & ~bulat & (U[:, 10] > .72) & (self.w > 11)
        self.top = [None] * self.N                                        # (cincin atap teratas, z)
        biasa = ~(pod | mahk | bulat | belah)
        for k in np.unique(n):
            for m, f in ((biasa, self._biasa), (belah, self._belah), (bulat, self._bulat), ((pod | mahk) & ~bulat, self._menara)):
                idx = np.nonzero(m & (n == k))[0]
                if len(idx):
                    f(idx, par[idx], pod[idx], mahk[idx], rng)

    def _catat(self, idx, R, z):
        for i, r, q in zip(idx, R, z):
            self.top[i] = (r, float(q))

    def _biasa(self, idx, par, pod, mahk, rng):
        R = self.cincin(idx); blank = None
        if self.src[idx[0]] or R.shape[1] == 4:                            # sebagian dinding samping hampir tanpa jendela
            blank = np.arange(R.shape[1])[None] == np.where((rng.random(len(idx)) < .5) & (self.h[idx] < 40), rng.integers(0, R.shape[1], len(idx)), -1)[:, None]
        self.tambah(idx, R, self.z0[idx], self.z1[idx], par, blank); self._catat(idx, R, self.z1[idx])

    def _belah(self, idx, par, pod, mahk, rng):
        """Dua massa bersambung: badan utama setinggi semula, sayap 0,55-0,85 x tinggi."""
        f = .52 + .2 * rng.random(len(idx)); sg = np.where(rng.random(len(idx)) < .5, 1, -1); c, s = np.cos(self.ang[idx]), np.sin(self.ang[idx])
        w, d = self.w[idx], self.d[idx]
        for a, lebar, dalam, tf in ((sg * (1 - f) / 2, f, 1.0, 1.0), (-sg * f / 2, 1 - f, .74 + .22 * rng.random(len(idx)), .55 + .3 * rng.random(len(idx)))):
            R = K.ring_box(self.x[idx] + a * w * c, self.y[idx] + a * w * s, lebar * w, dalam * d, self.ang[idx])
            fl = np.maximum(np.round(self.nst[idx] * tf), 1.0); zt = self.zg[idx] + fl * self.sth[idx]
            self.tambah(idx, R, self.z0[idx], zt, par)
            if np.ndim(tf) == 0:
                self._catat(idx, R, zt)

    def _bulat(self, idx, par, pod, mahk, rng):
        """Menara lonjong / bersudut bulat di dalam tapak yang sama."""
        th = np.arange(20) / 20 * 2 * math.pi; p = 2.0 / np.where(rng.random(len(idx)) < .5, 2.0, 3.6)[:, None]
        lx = np.sign(np.cos(th)) * np.abs(np.cos(th)) ** p * self.w[idx][:, None] / 2; ly = np.sign(np.sin(th)) * np.abs(np.sin(th)) ** p * self.d[idx][:, None] / 2
        c, s = np.cos(self.ang[idx])[:, None], np.sin(self.ang[idx])[:, None]
        R = np.stack([self.x[idx][:, None] + lx * c - ly * s, self.y[idx][:, None] + lx * s + ly * c], -1); cen = R.mean(1, keepdims=True)
        zp = self.zg[idx] + self.sth[idx] * 3
        self.tambah(idx, self.cincin(idx), self.z0[idx], zp, par); zc = self.z1[idx] - self.sth[idx] * 2
        self.tambah(idx, R, zp, zc, par); R2 = cen + (R - cen) * .80
        self.tambah(idx, R2, zc, self.z1[idx], par); self._catat(idx, R2, self.z1[idx])

    def _menara(self, idx, par, pod, mahk, rng):
        """Podium 2-4 lantai selebar tapak, badan sedikit lebih ramping, mahkota mundur 2 lantai."""
        fl = 2 + rng.integers(0, 3, len(idx)); zp = np.where(pod, self.zg[idx] + self.sth[idx] * fl, self.z0[idx]); kb = np.where(pod, .84 + .08 * rng.random(len(idx)), 1.0)
        for m in (pod,):
            if m.any():
                self.tambah(idx[m], self.cincin(idx[m]), self.z0[idx[m]], zp[m], par[m])
        zc = np.where(mahk, self.z1[idx] - self.sth[idx] * (1 + rng.integers(0, 3, len(idx))), self.z1[idx])
        R = self.cincin(idx, kb); self.tambah(idx, R, zp, zc, par)
        if mahk.any():
            q = idx[mahk]; Rc = self.cincin(q, kb[mahk] * (.74 + .12 * rng.random(len(q)))); self.tambah(q, Rc, zc[mahk], self.z1[q], par[mahk]); self._catat(q, Rc, self.z1[q])
        q = ~mahk
        if q.any():
            self._catat(idx[q], R[q], self.z1[idx[q]])

    # ---------------------------------------------------------------- mesh
    def _attr_dinding(self, i, vt, blank_wf=None):
        A = np.stack([self.wf[i] if blank_wf is None else blank_wf, self.hf[i], self.style[i].astype(float), vt], 1)
        return A, np.column_stack([self.col[i], self.seed[i]])

    def rakit(self, S, G):
        """Semua bagian -> dinding (berkoordinat petak jendela), parapet, atap."""
        for idx, R, zb, zt, par, blank in self.bagian:
            n = R.shape[1]; N = len(idx); r = lambda a: np.repeat(a, n, axis=0)
            E = np.roll(R, -1, axis=1) - R; L = np.linalg.norm(E, axis=-1); nr = np.stack([E[..., 1], -E[..., 0]], -1) / np.maximum(L, 1e-6)[..., None]
            nb = np.round(L / self.bay[idx][:, None]); nb = np.where(L < 1.25, 0, np.maximum(nb, 1)); u1 = np.cumsum(nb, 1); u0 = u1 - nb
            wf = np.repeat(self.wf[idx][:, None], n, 1); wf = np.where((nb == 0) | (blank if blank is not None else False), 0.0, wf)
            vb = (zb - self.zg[idx]) / self.sth[idx]; vt = (zt - self.zg[idx]) / self.sth[idx]; v2 = vt + par / self.sth[idx]
            co = K.side_quads(R, zb, zt + par); uv = np.zeros((N * n, 4, 2))
            uv[:, 0, 0] = uv[:, 3, 0] = u0.ravel(); uv[:, 1, 0] = uv[:, 2, 0] = u1.ravel(); uv[:, :2, 1] = r(vb)[:, None]; uv[:, 2:, 1] = r(v2)[:, None]
            A, B = self._attr_dinding(r(idx), r(vt), wf.ravel())
            m = R + E / 2 + nr * 7.0; g1, g0 = G[1].di(m[..., 0], m[..., 1]), G[0].di(m[..., 0], m[..., 1])
            gl = np.minimum(np.maximum(g1, g0), 1.0) * np.where(self.src[idx] == 2, .5, np.clip(1.15 - self.r[idx] / 6000, .6, 1))[:, None]; gs = np.where(g1 >= g0, gl, -gl)
            toko = np.clip(.05 + .85 * gl, 0, .80) * np.clip(1.25 - self.r[idx] / 4200, .35, 1)[:, None] * (.35 + .9 * self.U[idx, 11])[:, None]
            mk = (self.crown[idx] & (np.abs(zt - self.z1[idx]) < 8.0))[:, None] * 2.0
            Cc = np.stack([np.repeat(self.lit[idx][:, None], n, 1).ravel(), gs.ravel(), (np.minimum(toko, .9) + mk).ravel(), r(self.sth[idx])], 1)
            S.add(co, uv, A, B, Cc, 0, r(self.own[idx]))
            # atap dan parapet
            roofB = np.column_stack([self.roof[idx], self.seed[idx]]); p = par > 0; Ri = R
            if p.any():
                Ri = np.where(p[:, None, None], K.inset(R, np.full(N, .30)), R); q = np.nonzero(p)[0]; zz = (zt + par)[q]
                a, b = K.z3(R[q], zz), K.z3(Ri[q], zz)
                S.add(np.stack([a, np.roll(a, -1, 1), np.roll(b, -1, 1), b], 2).reshape(-1, 4, 3), None, 0, np.repeat(np.column_stack([self.col[idx[q]] * .95, self.seed[idx[q]]]), n, 0), 0, 1, np.repeat(self.own[idx[q]], n))
                S.add(K.side_quads(Ri[q], zt[q], zz)[:, ::-1], None, 0, np.repeat(np.column_stack([self.col[idx[q]] * .8, self.seed[idx[q]]]), n, 0), 0, 1, np.repeat(self.own[idx[q]], n))
            if n == 4:
                S.add(K.z3(Ri, zt), None, 0, roofB, 0, 1, self.own[idx])
            else:
                for i in range(N):
                    t = np.array(tessellate_polygon([[Vector((*v, 0)) for v in Ri[i]]])); q = Ri[i][t]
                    a = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0]); q[a < 0] = q[a < 0][:, ::-1]
                    S.add(np.concatenate([q, np.full(q.shape[:2] + (1,), zt[i])], -1), None, 0, roofB[i], 0, 1, self.own[idx[i]])
            # pilar tegak menonjol di menara dekat
            for i in np.nonzero((self.ppm[idx] > 2.2) & (self.style[idx] == K.PILAR) & (zt - zb > 14))[0]:
                b = idx[i]
                for w in np.nonzero(nb[i] >= 2)[0]:
                    k = np.arange(int(nb[i, w]) + 1)[:, None] / nb[i, w]; c = R[i, w] + E[i, w] * k + nr[i, w] * .18
                    K.boxes(S, c[:, 0], c[:, 1], np.full(len(c), .62), np.full(len(c), .74), np.full(len(c), math.atan2(E[i, w, 1], E[i, w, 0])),
                            np.full(len(c), zb[i]), np.full(len(c), zt[i] + par[i] * .7), (*(self.col[b] * 1.06), .5), 1, self.own[b], C=(0, gs[i, w] * .06, 0, 0))

    # ---------------------------------------------------------------- isi atap
    def atap(self, S, rng):
        """Kepala tangga, paviliun, tandon, unit AC, parabola di atap teratas."""
        X = {k: [] for k in ('kotak', 'dinding', 'tandon', 'piring')}
        for i in np.nonzero(self.ppm > 0)[0]:
            R, z = self.top[i]; pp = self.ppm[i]; o = self.own[i]; q = rng.random(24)
            c = R.mean(0); e = np.roll(R, -1, 0) - R; L = np.hypot(e[:, 0], e[:, 1]); k = int(L.argmax()); ax = e[k] / L[k]; ay = np.array([-ax[1], ax[0]])
            loc = (R - c) @ np.stack([ax, ay], 1); lo, hi = loc.min(0), loc.max(0); W, D = hi - lo; ang = math.atan2(ax[1], ax[0]); kotak = len(R) == 4
            if min(W, D) < 5 or self.area[i] < 60:
                continue
            def di(a, b, r):                                              # titik lokal; None bila di luar cincin (poligon)
                p = c + ax * (lo[0] + r + a * max(W - 2 * r, 0)) + ay * (lo[1] + r + b * max(D - 2 * r, 0))
                return p if kotak or bool(C._inside(p[0], p[1], R)) else None
            wall = (*(self.col[i] * (.86 + .2 * q[0])), q[1])
            if self.h[i] > 45:                                            # ruang mesin dan lift
                w, d, t = W * (.28 + .2 * q[2]), D * (.30 + .25 * q[3]), 3.2 + 2.6 * q[4]; p = di(.5, .5, 1)
                if p is not None:
                    X['kotak'].append((p[0], p[1], w, d, ang, z, z + t, *wall, o)); alas = [(p, z + t, w, d)]
                else:
                    alas = []
            else:
                w, d = min(3.2 + 1.4 * q[2], W * .5), min(4.2 + 1.8 * q[3], D * .55); p = di(round(q[4]), .15 + .7 * q[5], max(w, d) / 2 + .4)
                alas = []
                if p is not None:
                    X['kotak'].append((p[0], p[1], w, d, ang, z, z + 2.9, *wall, o)); alas = [(p, z + 2.9, w, d)]
                if self.src[i] and q[6] < .42 and W > 9 and D > 8:         # paviliun atap berjendela
                    w2, d2 = W * (.35 + .2 * q[7]), D * (.45 + .3 * q[8]); p = di(round(1 - q[4]), q[9], max(w2, d2) / 2 + .5)
                    X['dinding'].append((i, p[0], p[1], w2, d2, ang, z, z + self.sth[i]))
            if pp < 1.2:
                continue
            for j in range(1 + int(q[10] * 2.4) + (self.area[i] > 600) * 2):  # tandon, sebagian di atas kepala tangga
                rr = .75 + .55 * q[11 + j]; zz = z
                if j == 0 and alas and q[15] < .5:
                    p, zz = alas[0][0], alas[0][1]
                else:
                    p = di(rng.random(), rng.random(), 1.6)
                if p is not None:
                    X['tandon'].append((p[0], p[1], rr, zz, zz + 1.5 + .8 * q[16], [.72, .62, .46, .33][int(q[17 + j % 4] * 4)], o))
            if pp > 1.7:
                m = min(3 + int(self.area[i] / 90 * (.4 + q[18])), 22); a0, b0 = rng.random(2); tegak = q[19] < .5; big = 1.0 if self.h[i] < 45 else 1.7
                for j in range(m):                                        # deret unit AC
                    p = di((a0 + (0 if tegak else j * 2.0 * big / max(W, 1))) % 1, (b0 + (j * 2.0 * big / max(D, 1) if tegak else 0) + (j // 8) * .2) % 1, 1.2)
                    if p is not None:
                        X['kotak'].append((p[0], p[1], 1.0 * big, .9 * big, ang, z, z + 1.05 * big, .30 + .1 * q[20], .29 + .1 * q[20], .27 + .1 * q[20], .5, o))
            if pp > 2.0 and self.h[i] < 60 and q[21] < .6:
                for j in range(1 + int(q[22] * 2)):
                    p = di(rng.random(), rng.random(), 1.3)
                    if p is not None:
                        X['piring'].append((p[0], p[1], z + 1.3, .6 + .45 * q[23], o))
        a = np.array(X['kotak']); K.boxes(S, a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4], a[:, 5], a[:, 6], a[:, 7:11], 1, a[:, 11].astype(int))
        a = np.array(X['tandon']).reshape(-1, 7); th = np.arange(8) / 8 * 2 * math.pi; R = a[:, None, :2] + a[:, None, 2:3] * np.stack([np.cos(th), np.sin(th)], 1)[None]
        kol = np.column_stack([a[:, 5] * 1.0, a[:, 5] * .97, a[:, 5] * .90, np.full(len(a), .5)]); ow = a[:, 6].astype(int); top = K.z3(R, a[:, 4])
        S.add(K.side_quads(R, a[:, 3], a[:, 4]), None, 0, np.repeat(kol, 8, 0), 0, 1, np.repeat(ow, 8))
        S.add(np.concatenate([top[:, [0, 1, 2, 3]], top[:, [0, 3, 4, 7]], top[:, [4, 5, 6, 7]]]), None, 0, np.tile(kol, (3, 1)), 0, 1, np.tile(ow, 3))
        if X['piring']:
            a = np.array(X['piring']); az, el = math.radians(205), math.radians(52); n = np.array([math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)])
            e1 = np.cross(n, (0, 0, 1)); e1 /= np.linalg.norm(e1); e2 = np.cross(e1, n); hx = np.arange(8) / 8 * 2 * math.pi
            V = a[:, None, :3] + a[:, None, 3:4] * (np.cos(hx)[None, :, None] * e1 + np.sin(hx)[None, :, None] * e2)
            S.add(np.concatenate([V[:, [0, 1, 2, 3]], V[:, [0, 3, 4, 7]], V[:, [4, 5, 6, 7]]]), None, 0, (.52, .51, .48, .5), 0, 1, np.tile(a[:, 4].astype(int), 3))
        d = X['dinding']; self.bagian = []
        if not d: return {k: len(v) for k, v in X.items()}
        idx = np.array([v[0] for v in d]); a = np.array([v[1:] for v in d]); self.bagian = []
        self.tambah(idx, K.ring_box(a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4]), a[:, 5], a[:, 6], np.where(self.ppm[idx] > 1.6, .5, 0.0))
        return {k: len(v) for k, v in X.items()}

# ============================================================================== lalu lintas

# lajur per arah, jarak antarmobil per lajur (m), kecepatan km/jam (kanan -> kiri)
LALIN = {'motorway': (3, 62, (56, 70)), 'motorway_link': (1, 60, (40, 48)), 'trunk': (3, 58, (50, 66)), 'trunk_link': (1, 60, (38, 46)),
         'primary': (3, 56, (40, 56)), 'primary_link': (1, 60, (34, 42)), 'secondary': (2, 60, (38, 50)), 'secondary_link': (1, 60, (32, 40)),
         'tertiary': (2, 90, (30, 42)), 'tertiary_link': (1, 90, (30, 36)), 'unclassified': (1, 170, (30, 34)), 'residential': (1, 230, (30, 32))}

def arah_ruas(R):
    """Ruas berarah untuk lalu lintas: potongan yang tersisa di luar masjid, plaza, dan Abraj."""
    ow = {e['id']: e.get('tags', {}) for e in osm.overpass('osm_roads')}; out = []
    for r in R:
        hw = r['rd']['hw']
        if hw not in LALIN:
            continue
        tg = ow[r['rd']['id']]; o = tg.get('oneway'); satu = o in ('yes', '-1', '1', 'true') or tg.get('junction') == 'roundabout' or (hw.startswith('motorway') and o != 'no')
        k = np.nonzero(~r['drop'])[0]
        for g in np.split(k, np.nonzero(np.diff(k) > 1)[0] + 1):
            Q = np.column_stack([r['P'][g[0]:g[-1] + 2], r['Z'][g[0]:g[-1] + 2]])
            if len(Q) < 2:
                continue
            for bal in ((o == '-1',) if satu else (False, True)):
                out.append(dict(Q=Q[::-1] if bal else Q, hw=hw, nat=natrium(r['rd']), satu=satu, w=r['rd']['w'], pakai=False))
    return out

def rangkai(E):
    """Sambung ruas berarah menjadi jalur panjang: di setiap simpul pilih ruas berkelas sama yang paling lurus."""
    key = lambda p: (int(round(p[0])), int(round(p[1])))
    awal, akhir = {}, {}
    for e in E:
        awal.setdefault(key(e['Q'][0]), []).append(e); akhir.setdefault(key(e['Q'][-1]), []).append(e)
    def dekat(tab, p):
        x, y = key(p); return [e for a in (0, 1, -1) for b in (0, 1, -1) for e in tab.get((x + a, y + b), ())]
    def dirn(Q, ujung):
        d = Q[-1] - Q[-2] if ujung else Q[1] - Q[0]; return d[:2] / max(np.hypot(*d[:2]), 1e-6)
    def pilih_(cand, d, hw, ujung):
        best, bs = None, math.cos(math.radians(55))
        for e in cand:
            if e['pakai']:
                continue
            s = float(d @ dirn(e['Q'], ujung)) + (.25 if e['hw'].split('_')[0] == hw.split('_')[0] else 0)
            if float(d @ dirn(e['Q'], ujung)) > .57 and s > bs:
                best, bs = e, s
        return best
    J = []
    for e in sorted(E, key=lambda e: (URUT.index(e['hw']), -len(e['Q']))):
        if e['pakai']:
            continue
        e['pakai'] = True; rantai = [e]
        while True:
            n = pilih_(dekat(awal, rantai[-1]['Q'][-1]), dirn(rantai[-1]['Q'], True), rantai[-1]['hw'], False)
            if n is None: break
            n['pakai'] = True; rantai.append(n)
        while True:
            n = pilih_(dekat(akhir, rantai[0]['Q'][0]), dirn(rantai[0]['Q'], False), rantai[0]['hw'], True)
            if n is None: break
            n['pakai'] = True; rantai.insert(0, n)
        Q = np.concatenate([a['Q'] if i == 0 else a['Q'][1:] for i, a in enumerate(rantai)])
        ln = [np.linalg.norm(np.diff(a['Q'], axis=0), axis=1).sum() for a in rantai]; ut = rantai[int(np.argmax(ln))]
        J.append(dict(Q=Q, hw=ut['hw'], nat=ut['nat'], satu=ut['satu'], w=ut['w']))
    return J

CAT = [((.80, .79, .76), 46), ((.55, .55, .54), 14), ((.10, .10, .105), 13), ((.28, .28, .29), 10), ((.42, .36, .28), 5), ((.30, .05, .04), 3), ((.05, .09, .20), 4), ((.62, .56, .44), 5)]
SETENGAH = np.array([2.2, 2.35, 2.65, 6.0, 2.6])

def cat_mobil(rng, jenis):
    w = np.array([c[1] for c in CAT], float); c = np.array([c[0] for c in CAT])[rng.choice(len(CAT), len(jenis), p=w / w.sum())]
    c = np.where((jenis == 3)[:, None], np.array([(.74, .72, .66), (.70, .52, .20), (.62, .64, .62)])[rng.integers(0, 3, len(jenis))], c)
    return np.column_stack([lin(c), np.ones(len(jenis))])

def lalu_lintas(coll, bentuk, R, night, rng, orbit=None):
    """orbit: larik detik; hanya jalur yang baru tampak pada detik itu (belum pernah tampak sampai dtk 80), objek terpisah."""
    J = [j for j in rangkai(arah_ruas(R)) if np.linalg.norm(np.diff(j['Q'], axis=0), axis=1).sum() > 60]
    ak = '' if orbit is None else '_orbit'; cu = bpy.data.curves.new('city_jalur' + ak, 'CURVE'); cu.dimensions = '3D'; P = {k: [] for k in ('jalur', 's0', 'v', 'lat', 'panjang', 'jenis', 'tn', 'sinar')}
    nj = 0
    for j in J:
        Q = j['Q']; ln = np.linalg.norm(np.diff(Q, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(ln)]); L = s[-1]
        pp = piksel(Q[:, 0], Q[:, 1], Q[:, 2], 0, np.arange(60, 80.1, 2.0))
        if (pp.max() < .45) == (orbit is None):
            continue
        if orbit is not None and piksel(Q[:, 0], Q[:, 1], Q[:, 2], 0, orbit).max() < .45:
            continue
        sp = cu.splines.new('POLY'); sp.points.add(len(Q) - 1); sp.points.foreach_set('co', np.column_stack([Q, np.ones(len(Q))]).ravel())
        sp.points.foreach_set('radius', np.array([C.road_t(x, y) for x, y in Q[:, :2]]))
        nl, gap, (va, vb) = LALIN[j['hw']]; half = j['w'] / 2; lebar = (2 * half if j['satu'] else half - (.55 if j['w'] > 14 else 0)); nl = max(1, min(nl, int(lebar / 2.9)))
        lw = lebar / nl; r0 = -half if j['satu'] else half - lebar      # posisi tepi kiri lajur terkiri (m ke kanan sumbu)
        padat = np.exp(rng.normal(0, .35))
        for k in range(nl):                                               # k = 0 lajur terkiri (paling cepat)
            v = (vb - (vb - va) * (k / max(nl - 1, 1)) * (.8 + .4 * rng.random())) / 3.6 if nl > 1 else (va + (vb - va) * rng.random()) / 3.6
            jr = gap * padat * (1.15 if k == 0 else 1.0); m = int(L / jr)
            if m < 1:
                m = int(rng.random() < L / jr)
            if m:
                s0 = (np.arange(m) + .5 + rng.uniform(-.34, .34, m)) * L / m
                jen = rng.choice(5, m, p=[.50, .27, .09, .08, .06]) if k else rng.choice(5, m, p=[.58, .32, .06, 0, .04])
                P['jalur'].append(np.full(m, nj)); P['s0'].append(s0); P['v'].append(np.full(m, v)); P['lat'].append(np.full(m, r0 + (k + .5) * lw) + rng.normal(0, .12, m))
                P['panjang'].append(np.full(m, L)); P['jenis'].append(jen); P['tn'].append(.01 + .26 * rng.random(m)); P['sinar'].append(np.full(m, KELAS[j['hw']][1] * (1 if j['nat'] else -1)))
        nj += 1
    P = {k: np.concatenate(v) for k, v in P.items()}; n = len(P['s0']); jen = P['jenis']
    jalur = bpy.data.objects.new('city_jalur' + ak, cu); bentuk.objects.link(jalur)
    if orbit is None:
        mk = bpy.data.collections.new('city_kendaraan'); bentuk.children.link(mk); K.kendaraan(K.mat_mobil(night), mk)
        ml = K.mat_lampu_mobil(night); bl = K.bola('city_bola', ml); so = K.kartu_sorot('city_sorot', K.mat_sorot(night))
        for o in (bl, so):
            bentuk.objects.link(o)
    else:
        mk, bl, so = bpy.data.collections['city_kendaraan'], bpy.data.objects['city_bola'], bpy.data.objects['city_sorot']
    ob = K.titik('lalu_lintas' + ak, n); coll.objects.link(ob); e = np.exp(rng.normal(0, .22, (n, 1)))
    K._titik(ob, dict(jalur=('INT', P['jalur']), s0=('FLOAT', P['s0']), v=('FLOAT', P['v']), lat=('FLOAT', P['lat']), panjang=('FLOAT', P['panjang']), jenis=('INT', jen),
                      tn=('FLOAT', P['tn']), setengah=('FLOAT', SETENGAH[jen]), warna=('FLOAT_COLOR', cat_mobil(rng, jen)),
                      kepala=('FLOAT_VECTOR', np.where(rng.random((n, 1)) < .6, np.array([[1.0, .86, .66]]), np.array([[.92, .95, 1.0]])) * 1.0 * e),
                      ekor=('FLOAT_VECTOR', np.array([[1.0, .050, .028]]) * .75 * e), sinar=('FLOAT', P['sinar'])))
    K.pasang(ob, K.node_lalin(jalur, mk, bl, so, tuple(CAM), PX_AKHIR)); era.span(ob, t_in=C.ROAD_T0, mode_in='pop')
    return n, nj, mk

def parkir(coll, R, mk, own_t, rng, orbit=None):
    """Mobil parkir di tepi jalan kota yang cukup dekat untuk terlihat; satu objek per ember waktu jalan."""
    X = []
    for r in R:
        hw = r['rd']['hw']
        if hw not in ('residential', 'unclassified', 'tertiary', 'living_street', 'service', 'secondary') or r['rd']['bridge']:
            continue
        P, s, Z = r['P'], r['s'], r['Z']; isi = {'tertiary': .30, 'secondary': .12}.get(hw, .46) * (.4 + 1.2 * rng.random()) * (.06 + .94 * r['rd'].get('padat', 1.0))
        for sg in (1, -1):
            for q in np.arange(5 + 5 * rng.random(), s[-1] - 5, 5.9):
                if rng.random() > isi:
                    continue
                j = min(max(int(np.searchsorted(s, q)) - 1, 0), len(s) - 2)
                if r['drop'][j]:
                    continue
                f = (q - s[j]) / max(s[j + 1] - s[j], 1e-6); p = P[j] * (1 - f) + P[j + 1] * f + r['nm'][j] * sg * (r['hw'] - .75)
                X.append((p[0], p[1], Z[j] * (1 - f) + Z[j + 1] * f + .02, math.atan2(r['tg'][j, 1], r['tg'][j, 0]) + (math.pi if sg > 0 else 0) + rng.normal(0, .03), KELAS[hw][1] * .6 * r['rd'].get('padat', 1.0) * (1 if natrium(r['rd']) else -1)))
    X = np.array(X); pp = piksel(X[:, 0], X[:, 1], X[:, 2], 0, np.arange(60, 80.1, 1.0))
    X = X[pp > 1.05] if orbit is None else X[(pp <= 1.05) & (piksel(X[:, 0], X[:, 1], X[:, 2], 0, orbit) > 1.05)]
    if not len(X): return 0
    jen = rng.choice(5, len(X), p=[.54, .30, .06, .02, .08]); wr = cat_mobil(rng, jen); tk = np.array([own_t(x, y) for x, y in X[:, :2]]); tree = K.node_parkir(mk)
    for t in np.unique(tk):
        m = tk == t; ob = K.titik(f'parkir_{t:.1f}' + ('' if orbit is None else '_orbit'), int(m.sum()), X[m, :3]); coll.objects.link(ob)
        K._titik(ob, dict(rot=('FLOAT', X[m, 3]), jenis=('INT', jen[m]), warna=('FLOAT_COLOR', wr[m]), sinar=('FLOAT', X[m, 4]))); K.pasang(ob, tree); era.span(ob, t_in=t + 1.3, mode_in='pop')
    return len(X)

# ============================================================================== rakit

def malam(g):
    """Jam senja 0 (dtk 72) -> 1 (dtk 78,5), dibuat di dalam pohon node setiap bahan yang menyala."""
    return K.malam(g, C.NIGHT[0], C.NIGHT[1] + .5)

def buat_bahan():
    return {k: f(malam) for k, f in (('fasad', K.mat_fasad), ('atap', K.mat_atap), ('jalan', K.mat_jalan), ('lampu', K.mat_lampu))}

def build(scene):
    T0 = time.time(); lap = lambda s: print(f'[city] {s}; {time.time() - T0:.0f} dtk', flush=True)
    coll = geo.coll(NAME); rng0 = np.random.default_rng(C.SEED); rng = np.random.default_rng(SEED); terrain.grid()
    excl, abraj_rings, abraj_ids = C.exclusion_rings(); blds, _ = C.osm_buildings(excl, abraj_rings, abraj_ids); roads = C.osm_roads(excl)
    fill = C.fill_buildings(roads, blds, excl, abraj_rings, rng0); far = C.far_fill(rng0)        # urutan rng sama dengan kotak abu-abu
    kepadatan(roads, blds, fill); siapkan_medan()
    lap(f'tata letak: {len(blds)} OSM, {len(fill["x"])} isian, {len(far["x"])} jauh, {len(roads)} ruas jalan')
    MB = buat_bahan(); excl_bb = [((min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r)), r) for r in excl + abraj_rings]

    # --- jalan, lampu, terowongan
    SJ = K.Soup(); kj = {}
    tj = lambda x, y: C._tkey(C.road_t(x, y), C.ROAD_TBUCKET)
    def own_j(x, y):
        k = (int(math.floor(x / C.ROAD_TILE)), int(math.floor(y / C.ROAD_TILE)), tj(float(x), float(y))); return kj.setdefault(k, len(kj))
    R, LM, G, _ = bangun_jalan(SJ, roads, excl_bb, own_j, rng); nt = terowongan(SJ, R, own_j); nc = lampu_cakrawala(SJ, kj.setdefault(('cakrawala', 0, 69.25), len(kj)), rng); tri_j = SJ.tris(); keys = list(kj)
    obs = SJ.build([f'jalan_{a}_{b}_{t:.1f}' for a, b, t in keys], [MB['jalan'], MB['atap'], MB['lampu']], coll)
    for i, ob in obs.items():
        era.span(ob, t_in=keys[i][2], mode_in='rise', dur_in=1.3, height=13.0)
    lap(f'jalan: {len(obs)} objek, {tri_j} segitiga, {len(LM)} + {nc} lampu, {nt} mulut terowongan')

    # --- bangunan
    SB = K.Soup(); kb = {}
    def own_b(x, y, t, jauh):
        T, b = (C.FAR_TILE, C.FAR_TBUCKET) if jauh else (C.TILE, C.TBUCKET)
        return kb.setdefault((int(jauh), int(math.floor(x / T)), int(math.floor(y / T)), C._tkey(t, b)), len(kb))
    B = Bangunan(blds, fill, far, own_b, rng); B.massa(rng); B.rakit(SB, G); isi = B.atap(SB, rng); B.rakit(SB, G)
    tri_b = SB.tris(); keys = list(kb)
    obs = SB.build([f'kota_{"jauh" if j else "dekat"}_{a}_{b}_{t:.2f}' for j, a, b, t in keys], [MB['fasad'], MB['atap']], coll)
    for i, ob in obs.items():
        era.span(ob, t_in=keys[i][3], mode_in='grow', dur_in=C.GROW)
    lap(f'bangunan: {len(obs)} objek, {tri_b} segitiga, tampak {int((B.ppm > 0).sum())} dari {B.N}, atap {isi}')

    # --- kendaraan
    bentuk = bpy.data.collections.new('city_bentuk'); scene.collection.children.link(bentuk)
    lc = scene.view_layers[0].layer_collection.children.get('city_bentuk')
    if lc: lc.exclude = True
    n, nj, mk = lalu_lintas(coll, bentuk, R, malam, rng); np_ = parkir(coll, R, mk, tj, rng)
    lap(f'lalu lintas: {n} mobil di {nj} jalur, {np_} mobil parkir')


# ============================================================================== orbit penutup (dtk 80-85)

def ekstra_orbit(scene):
    """Isi kota yang baru masuk bingkai saat kamera mengorbit ke kiri (dtk 80-85, tepi kanan bergeser dari azimut 253 ke 268).
    Dipanggil oleh source/extend_ending.py pada adegan yang sudah jadi: tata letak dihitung ulang dengan benih yang sama (jadi
    bangunan dan jalan yang ada tidak berubah), lalu hanya yang belum pernah tampak sampai dtk 80 yang ditambahkan, dengan
    benih sendiri: isi atap, lampu jalan, lalu lintas, mobil parkir, permukiman jauh, dan lampu cakrawala."""
    T0 = time.time(); lap = lambda s: print(f'[city-orbit] {s}; {time.time() - T0:.0f} dtk', flush=True)
    X85 = np.arange(80.25, camera.AKHIR + .01, .25); IR = (C.FAR_YAW[1], C.FAR_YAW[1] + 26.0)
    coll = bpy.data.collections.new(NAME + '_orbit'); scene.collection.children.link(coll)
    rng0 = np.random.default_rng(C.SEED); rng = np.random.default_rng(SEED); rx = np.random.default_rng(SEED + 85); terrain.grid()
    excl, abraj_rings, abraj_ids = C.exclusion_rings(); blds, _ = C.osm_buildings(excl, abraj_rings, abraj_ids); roads = C.osm_roads(excl)
    fill = C.fill_buildings(roads, blds, excl, abraj_rings, rng0); far = C.far_fill(rng0); kepadatan(roads, blds, fill); siapkan_medan()
    MB = {k: bpy.data.materials['city_' + k] for k in ('fasad', 'atap', 'lampu')}; satu = lambda *a: 0
    excl_bb = [((min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r)), r) for r in excl + abraj_rings]
    buang = K.Soup(); R, LM, G, LMx = bangun_jalan(buang, roads, excl_bb, satu, rng); lampu_cakrawala(buang, 0, rng); del buang
    lap(f'tata letak ulang: {len(LM)} lampu lama')

    SL = K.Soup(); pl = piksel(LMx[:, 0], LMx[:, 1], LMx[:, 2] + 8, 0, X85); LMx, pl = LMx[pl > 0], pl[pl > 0]
    if len(LMx): kepala_lampu(SL, LMx, pl, satu, rx)
    nc = lampu_cakrawala(SL, 0, rx, yaw_=IR, a0=IR[0], a1=IR[1], maks=8)
    SL.build(['jalan_orbit'], [bpy.data.materials['city_jalan'], MB['atap'], MB['lampu']], coll)

    B = Bangunan(blds, fill, far, satu, rng); B.massa(rng)                # B.top = atap yang sama dengan adegan
    B.bagian = []; baru = piksel(B.x, B.y, (B.z0 + B.z1) / 2, 0, X85); B.ppm = np.where(B.ppm > 0, 0.0, baru)
    SB = K.Soup(); isi = B.atap(SB, rx); B.rakit(SB, G); nb = int((B.ppm > 0).sum())
    fx = C.far_fill(rx, irisan=IR); q = piksel(fx['x'], fx['y'], (fx['z0'] + fx['z1']) / 2, 0, X85) > 0; fx = {k: v[q] for k, v in fx.items()}
    BF = Bangunan([], {k: v[:0] for k, v in fill.items()}, fx, satu, rx); BF.ppm = piksel(BF.x, BF.y, (BF.z0 + BF.z1) / 2, 0, X85)
    BF.massa(rx); BF.rakit(SB, G); BF.atap(SB, rx); BF.rakit(SB, G)
    SB.build(['kota_orbit'], [MB['fasad'], MB['atap']], coll)
    lap(f'{len(LMx)} + {nc} lampu, isi atap {nb} bangunan {isi}, {BF.N} bangunan jauh')

    bentuk = bpy.data.collections['city_bentuk']
    n, nj, mk = lalu_lintas(coll, bentuk, R, malam, rx, orbit=X85); np_ = parkir(coll, R, mk, lambda x, y: C._tkey(C.road_t(x, y), C.ROAD_TBUCKET), rx, orbit=X85)
    lap(f'{n} mobil di {nj} jalur, {np_} mobil parkir')
