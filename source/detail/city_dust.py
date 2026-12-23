"""Debu pembongkaran dan pembangunan sesudah dtk 12, serasi dengan runtuhan physika dtk 8-11.

Rumah yang dibongkar sesudah dtk 12 tidak disimulasikan (hanya turun ke tanah), jadi debunya dibuat dengan mencap ulang
rekaman debu physika yang sudah ada (cache/bake/physika_fx/final-*/dust, 23 runtuhan rumah) ke titik-titik yang benar-benar
dibongkar atau dibangun di adegan:

  1. KEJADIAN dibaca dari adegan yang sudah dirakit, bukan disusun tangan (`kumpulkan`): setiap objek modul early, hijaz,
     arcades, saudi, dan bukit lama yang turun/menyusut sesudah dtk 12 dipecah per petak ±12-20 m menurut luas atapnya;
     begitu juga bangunan yang naik (termasuk gelombang `tunda` di saudi), dengan debu jauh lebih tipis;
  2. CAP: setiap kejadian memakai satu rekaman (acak tapi tetap), diputar kelipatan 90 derajat, diskala menurut tinggi
     bangunan, umur rekaman = umur kejadian x P['laju'], habis dalam 1,5-2 dtk film;
  3. semua cap dijumlahkan ke satu volume dunia per frame (voxel 2 m dekat, 3 m saat kamera jauh), dibatasi lembut, lalu
     dikali masker: tidak ada debu di atas Ka'bah, Hijr, Maqam, dan mataf; halaman dalam hampir bersih; garis pandang
     kamera ke Ka'bah dan ruang di depan lensa ikut dibersihkan.

Hasil: cache/bake/debu_kota/<hash>/debu_<frame>.vdb. Hash = parameter + kejadian + kamera; folder yang kejadiannya sama
dalam toleransi kecil dipakai juga (pembulatan antarmesin). Kunci lingkungan sama dengan physika_fx: PHYSIKA_FX_BAKE=0
melarang bake, PHYSIKA_FX_STRICT=1 membuat bake yang hilang menghentikan perakitan. DEBU_KOTA=0 melewati modul ini.
Berkas ini juga dijalankan sebagai proses pekerja:
  blender -b --factory-startup --python city_dust.py -- pangkalan|frame TUGAS.json I N
"""
import glob, hashlib, json, math, os, subprocess, sys, time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))
from detail.physika_dust import sebar, smooth, ubah_kisi

NAME = 'debu_kota'
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
FPS = 24
SUMBER = 'final-cafd5e0b5d68b925'              # rekaman debu physika yang dicap ulang
P = dict(
    versi=1, seed=812,
    t_awal=18.0, t_akhir=74.0,
    ganti=58.7,                                # dtk: sebelum ini volume dekat, sesudahnya volume jauh
    h=(2.0, 3.0), petak=(12.0, 18.0),          # voxel dan petak kejadian (m), dekat dan jauh
    laju=2.0, k0=10,                           # frame rekaman = k0 + laju * umur (frame)
    umur=(1.6, 2.1),                           # masa hidup debu satu kejadian (dtk)
    kelas=((1.0, 1.3), (1.4, 1.9), (1.8, 2.6), (1.9, 1.2)),   # (skala mendatar, tegak): bangunan < 6,5 m, < 12 m, lebih; bukit
    sig_h=(1.3, 2.3), sig_z=(0.8, 1.3),        # sebaran tambahan (m): a + b * umur
    angin=(1.6, 0.9, 0.55),                    # m/dtk
    tau=dict(bongkar=(2.1, 0.62), bangun=(0.36, 0.18), bukit=(0.36, 0.36)),   # ketebalan optis di atas luas atap yang hilang/naik: dekat, jauh
    ext_max=(0.100, 0.040),                    # /m, batas lembut
    potong=0.0008,                             # /m: di bawah ini ruang kosong
    bersih=(33.0, 52.0),                       # m dari Ka'bah: 0 di dalam, penuh di luar
    halaman=(0.10, 9.0, 27.0),                 # sisa debu di dalam halaman, lebar peralihan (m), sejak dtk
    pandang=(13.0, 11.0, 0.12),                # garis kamera-Ka'bah: jari-jari di Ka'bah, peralihan, sisa debu
    lensa=(25.0, 70.0),                        # m dari kamera: 0 di dalam, penuh di luar
    serambi=0.45,                              # pengali serambi masjid (dtk 22-35): dekat halaman yang dipakai salat
    menara=(1000.0, 12.0),                     # kota modern: hanya bangunan di dalam radius ini dan setinggi ini yang berdebu
)


def h01(*k):
    return int(hashlib.sha1('|'.join(map(str, k)).encode()).hexdigest()[:12], 16) / float(16 ** 12)


def F(t):
    return 1 + int(round(t * FPS))


def log(s):
    print('[debu_kota] ' + s, flush=True)


# ================================================================================================= kejadian (di Blender)

def _kunci(ob):
    """{(jalur, indeks): [(dtk, nilai), ...]} kunci animasi objek."""
    from lib import era
    out = {}; ad = ob.animation_data
    for fc in (era._fcurves(ad.action) if ad and ad.action else []):
        out[(fc.data_path, fc.array_index)] = [((k.co[0] - 1) / FPS, k.co[1]) for k in fc.keyframe_points]
    return out


def _keluar(ob, Q):
    """(dtk mulai, lama, jarak turun) bila objek turun atau menyusut di akhir masanya; None bila hanya hilang."""
    t1 = float(ob.get('t_out', 999.0))
    if not 0 < t1 < 900:
        return None
    for jalur in (('location', 2), ('scale', 2)):
        k = [(t, v) for t, v in Q.get(jalur, []) if t > t1 - 0.03]
        if len(k) >= 2 and k[-1][1] < k[0][1] - 1e-3:
            return t1, k[-1][0] - t1, (k[0][1] - k[-1][1]) if jalur[0] == 'location' else 0.0
    return None


def _masuk(ob, Q):
    """(dtk mulai, lama) bila objek naik atau tumbuh; None bila hanya muncul."""
    t0 = float(ob.get('t_in', -1.0))
    if t0 <= 0:
        return None
    for jalur in (('scale', 2), ('location', 2)):
        k = [(t, v) for t, v in Q.get(jalur, []) if t < t0 + 6.0]
        if len(k) >= 2 and k[1][1] > k[0][1] + 1e-3:
            return t0, k[1][0] - t0
    return None


def _istirahat(ob, Q):
    """Matriks dunia objek pada posisi berdiri (lokasi dan skala Z terbesar dari kuncinya)."""
    M = np.array(ob.matrix_basis, float)
    z = [v for _, v in Q.get(('location', 2), [])]
    if z:
        M[2, 3] = max(z)
    s = [v for _, v in Q.get(('scale', 2), [])]
    if s:                                       # skala Z kini bisa 0,001 (objek belum tumbuh)
        M[:3, 2] = np.array(ob.rotation_euler.to_matrix() if ob.rotation_mode != 'QUATERNION' else ob.rotation_quaternion.to_matrix())[:, 2]
    return M


def _muka(ob, Q):
    """(titik tengah, luas mendatar, normal z, tunda) semua muka mesh objek dalam koordinat dunia."""
    me = ob.data; n = len(me.polygons)
    if not n:
        return None
    M = _istirahat(ob, Q)
    c = np.empty(3 * n, np.float32); me.polygons.foreach_get('center', c); c = c.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    nz = np.empty(3 * n, np.float32); me.polygons.foreach_get('normal', nz); nz = nz.reshape(-1, 3)[:, 2]
    a = np.empty(n, np.float32); me.polygons.foreach_get('area', a)
    td = None
    if 'tunda' in me.attributes and me.attributes['tunda'].domain == 'POINT':
        v = np.empty(len(me.vertices), np.float32); me.attributes['tunda'].data.foreach_get('value', v)
        ls = np.empty(n, np.int32); me.polygons.foreach_get('loop_start', ls)
        vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi)
        td = v[vi[ls]]
    return c, a, nz, td


def _petak(c, a, nz, td, s, terrain):
    """Petak bersisi s yang ditempati bangunan: [(x, y, tanah, tinggi, luas atap, tunda)]. Muka yang lebar disebar rata
    ke petak yang diliputnya lewat titik tengah saja; luas satu petak paling banyak s^2."""
    atap = nz > 0.6
    if not atap.any():
        return []
    ij = np.floor(c[:, :2] / s).astype(int); kunci = (ij[:, 0] + 5000) * 10000 + ij[:, 1] + 5000
    u, inv = np.unique(kunci, return_inverse=True); m = len(u)
    A = np.bincount(inv, a * atap, m); W = np.maximum(A, 1e-6)
    x = np.bincount(inv, a * atap * c[:, 0], m) / W; y = np.bincount(inv, a * atap * c[:, 1], m) / W
    zt = np.full(m, -1e9); np.maximum.at(zt, inv, c[:, 2]); zb = np.full(m, 1e9); np.minimum.at(zb, inv, c[:, 2])
    T = np.zeros(m) if td is None else np.bincount(inv, td, m) / np.bincount(inv, minlength=m)
    out = []
    for i in range(m):
        if A[i] < 8.0:
            continue
        g = float(terrain.height(np.array([x[i]]), np.array([y[i]]))[0]); g = max(g, min(zb[i], g + 30.0)) if zb[i] > g else g
        out.append((float(x[i]), float(y[i]), g, float(zt[i] - g), float(min(A[i], s * s)), float(T[i])))
    return out


def kumpulkan(scene):
    """Semua kejadian debu dari adegan: [jenis, dtk, x, y, z tanah, tinggi bangunan, luas, z awal, turun, lama turun]."""
    import bpy
    from lib import terrain
    ev = []; hit = {}
    for col in ('early', 'hijaz', 'arcades', 'saudi', 'city', 'terrain', 'terrain_detail'):
        if col not in bpy.data.collections:
            continue
        for ob in bpy.data.collections[col].all_objects:
            if ob.type != 'MESH' or ob.get('perabot') or ob.get('physika') or ob.name.startswith('inst_') or ob.hide_render and 't_in' not in ob:
                continue
            Q = _kunci(ob); out, masuk = _keluar(ob, Q), None
            naik = any(m.type == 'NODES' and m.name == 'naik' for m in ob.modifiers)
            if naik:
                masuk = (float(ob['t_in']), 1.0)
            else:
                masuk = _masuk(ob, Q)
            if out and not P['t_awal'] <= out[0] <= P['t_akhir']:
                out = None
            if masuk and not P['t_awal'] <= masuk[0] <= P['t_akhir']:
                masuk = None
            bukit = col.startswith('terrain')
            if bukit and (not out or not ob.name.startswith('bukit_')):
                continue
            if col == 'city' and not ob.name.startswith('kota_dekat'):
                continue
            if col == 'hijaz':                                 # kota lama tumbuh dan berganti generasi (dtk 17-45): bukan proyek
                masuk = None
            if not out and not masuk:
                continue
            q = _muka(ob, Q)
            if q is None:
                continue
            for jenis, w in (('bongkar', out), ('bangun', masuk)):
                if not w:
                    continue
                s = P['petak'][int(w[0] > P['ganti'] - 1.0)]
                for x, y, g, H, A, td in _petak(*q, s, terrain):
                    if bukit:
                        if H < 3.0:
                            continue
                        D, dur = w[2], w[1]                    # debu menumpang permukaan bukit yang turun, sampai terkubur
                        u = min(1.0, H / max(D, 1e-3)); te = dur * _balik(u)
                        for j in range(max(1, int(math.ceil(te / 0.55)))):
                            ev.append(['bukit', w[0] + 0.12 + 0.55 * j, x, y, g, H, A, g + H, D, dur, w[0]])
                        hit[col, 'bukit'] = hit.get((col, 'bukit'), 0) + 1
                        continue
                    if H < 2.4:                                # lantai, plaza, pagar rendah: tidak berdebu
                        continue
                    if col == 'city' and (math.hypot(x, y) > P['menara'][0] or H < P['menara'][1]):
                        continue
                    ev.append([jenis, w[0] + td, x, y, g, H, A * (P['serambi'] if col == 'arcades' and w[0] < 40 else 1.0), 0.0, 0.0, 0.0, 0.0])
                    hit[col, jenis] = hit.get((col, jenis), 0) + 1
    log('kejadian: ' + ', '.join(f'{c}/{j} {n}' for (c, j), n in sorted(hit.items())))
    return ev


def _balik(u):
    """Kebalikan smoothstep (kunci Bezier era.span): bagian waktu saat turun sudah mencapai u."""
    lo, hi = 0.0, 1.0
    for _ in range(30):
        m = (lo + hi) / 2
        if m * m * (3 - 2 * m) < u: lo = m
        else: hi = m
    return hi


def susun(ev):
    """Kejadian mentah -> cap: posisi, waktu dengan jitter tetap, rekaman, putaran, kelas ukuran, bobot; hanya yang terlihat
    kamera. Dibulatkan supaya hash stabil."""
    from lib import camera
    cam = {}
    def kam(t):
        k = round(t * 4) / 4
        if k not in cam:
            p, a, l = camera.at(min(max(k, 0.0), 80.0)); p, a = np.array(p, float), np.array(a, float)
            f = (a - p) / np.linalg.norm(a - p); r = np.cross(f, (0, 0, 1.0)); r /= np.linalg.norm(r)
            cam[k] = (p, f, r, np.cross(r, f), l / 18.0)
        return cam[k]
    out = []
    for jenis, t, x, y, g, H, A, z0, D, dur, tb in ev:
        k = f'{jenis}{round(x)}{round(y)}{round(t, 1)}{P["seed"]}'
        t += (h01(k, 't') - 0.5) * 0.24; L = P['umur'][0] + (P['umur'][1] - P['umur'][0]) * h01(k, 'L')
        if jenis == 'bukit':
            kls = 3
        else:
            kls = 0 if H < 6.5 else 1 if H < 12.0 else 2
        if jenis == 'bangun':
            kls = min(kls, 1)
        w = P['tau'][jenis][int(t > P['ganti'] - 0.8)] * A * (0.25 + 1.5 * h01(k, 'w')) * (min(1.0, H / 5.0) if jenis != 'bukit' else 1.0)
        if jenis == 'bongkar':
            w *= min(1.5, 0.8 + H / 22.0)
        lihat = False
        for q in (t + 0.2, t + 0.8, t + L * 0.8):
            p, f, r, up, kl = kam(q); d = np.array([x, y, g + 6.0]) - p; zc = d @ f
            if zc > 5 and abs(d @ r) / zc * kl < 1.12 + 30 / zc and abs(d @ up) / zc * kl < 0.70 + 30 / zc:
                lihat = True; break
        if lihat and w > 2.0:
            out.append([round(t, 2), round(x, 1), round(y, 1), round(g, 1), round(L, 2), round(w, 1), kls,
                        int(h01(k, 'rek') * 1e6), int(h01(k, 'rot') * 4), round(z0, 1), round(D, 1), round(dur, 2), round(tb, 2)])
    out.sort()
    return out


# ================================================================================================= pekerja: pangkalan dan frame

NB = (34, 34, 24)                              # kisi pangkalan 1 m di sekitar satu runtuhan


def pangkalan(T, i, N):
    """Rekaman i, i+N, ...: setiap frame yang dipakai diratakan ke kisi 1 m berpusat di debunya; massa puncak = 1."""
    import openvdb as vdb
    for j, r in enumerate(T['rekaman']):
        out = os.path.join(T['out'], 'pangkalan', '%02d.npy' % j)
        if j % N != i or os.path.exists(out):
            continue
        G = np.zeros((len(T['ks']),) + NB, np.float32); c = r['pusat']; t0 = time.time()
        for a, k in enumerate(T['ks']):
            g = vdb.read(os.path.join(r['dir'], 'dust_%07d.vdb' % (min(k, r['n'] - 1) + 1)), 'density')
            vs = g.transform.voxelSize()[0]; lo = np.array([c[0] - NB[0] / 2, c[1] - NB[1] / 2, -2.0])
            i0 = np.floor(lo / vs).astype(int); m = [int(math.ceil(v / vs)) + 1 for v in (NB[0], NB[1], NB[2] + 2.0)]
            A = np.zeros(m, np.float32); g.copyToArray(A, ijk=tuple(int(v) for v in i0))
            s0 = i0 * vs - vs / 2
            nb = int(math.ceil((-s0[2]) / vs)); A[:, :, nb] += A[:, :, :nb].sum(2); A = A[:, :, nb:]; s0[2] = 0.0
            for ax, n, d0 in ((2, NB[2], 0.0), (0, NB[0], lo[0]), (1, NB[1], lo[1])):
                A = ubah_kisi(A, ax, s0[ax], vs, n, d0, 1.0)
            G[a] = A
        for ax in (1, 2):                       # tepi kisi memudar: tidak ada dinding lurus
            x = np.arange(NB[0]) + .5; w = smooth(x / 4) * smooth((NB[0] - x) / 4)
            G *= w.reshape([-1 if b == ax else 1 for b in range(4)]).astype(np.float32)
        G /= G.sum((1, 2, 3)).max()
        np.save(out + '.tmp.npy', G); os.replace(out + '.tmp.npy', out)
        print(f'[debu_kota] pangkalan {j} {time.time() - t0:.0f} dtk', flush=True)


def _cap(T, B, simpan, j, kls, a, h):
    """Cap rekaman j, kelas ukuran, indeks umur a pada voxel h: (larik, setengah lebar sel); massa 1 m^3 per puncak."""
    q = (j, kls, a, h)
    if q not in simpan:
        p = T['p']; s, sz = p['kelas'][kls]; umur = a / FPS
        sh = (p['sig_h'][0] + p['sig_h'][1] * umur) * s; zs = (p['sig_z'][0] + p['sig_z'][1] * umur) * s
        nx = 2 * int(math.ceil((NB[0] / 2 * s + 2.2 * sh) / h)); nz = int(math.ceil((NB[2] * 0.75 * sz + 2 * zs) / h))
        A = B[j][a] / (s * s * sz)
        A = ubah_kisi(A, 2, 0.0, sz, nz, 0.0, h)
        for ax in (0, 1):
            A = ubah_kisi(A, ax, -NB[0] / 2 * s, s, nx, -nx / 2 * h, h)
        A = sebar(sebar(sebar(A, 0, sh / h), 1, sh / h), 2, zs / h, pantul=True)
        A[A < A.max() * 2e-4] = 0
        simpan[q] = A.astype(np.float32)
    return simpan[q]


def frame_grid(T, B, simpan, f, W):
    """(pemadaman /m, sudut bawah kotak) satu frame; W = jendelanya (h, ext_max). Kotak mengikuti cap yang hidup."""
    p = T['p']; h = W['h']; t = (f - 1) / FPS; aktif = [c for c in T['cap'] if 0 <= t - c[0] < c[4]]
    if not aktif:
        return np.zeros((1, 1, 1), np.float32), [0.0, 0.0, 0.0]
    C = np.array([[c[1], c[2], c[3], max(c[3], c[9])] for c in aktif])
    lo = np.floor(np.array([C[:, 0].min() - 55, C[:, 1].min() - 55, C[:, 2].min() - 2]) / h) * h      # kisi menempel kelipatan h
    n = np.ceil((np.array([C[:, 0].max() + 60, C[:, 1].max() + 60, C[:, 3].max() + 65]) - lo) / h).astype(int); G = np.zeros(n, np.float32)
    for te, x, y, g, L, w, kls, rj, rot, z0, D, dur, tb in aktif:
        umur = t - te
        a = int(round(umur * FPS))
        env = float(smooth(umur / 0.16) * (1 - smooth((umur - 0.32 * L) / (0.68 * L))))
        if env < 0.004:
            continue
        A = np.rot90(_cap(T, B, simpan, rj % len(B), kls, a, h), rot)
        z = g - 0.5
        if D > 0:                                # bukit: ikut permukaan yang turun
            u = min(max((t - tb) / max(dur, 1e-3), 0.0), 1.0); z = max(z, z0 - D * u * u * (3 - 2 * u) - 0.5)
        c = np.array([x + p['angin'][0] * umur, y + p['angin'][1] * umur, z + p['angin'][2] * umur])
        c = (c - lo) / h - np.array([A.shape[0] / 2, A.shape[1] / 2, 0.0]); i = np.floor(c).astype(int); fr = c - i
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    q = w * env * abs(1 - dx - fr[0]) * abs(1 - dy - fr[1]) * abs(1 - dz - fr[2])
                    if q < 1e-6:
                        continue
                    k = i + (dx, dy, dz); a0 = np.maximum(k, 0); a1 = np.minimum(k + A.shape, n)
                    if (a1 <= a0).any():
                        continue
                    s0, s1 = a0 - k, a1 - k
                    G[a0[0]:a1[0], a0[1]:a1[1], a0[2]:a1[2]] += np.float32(q) * A[s0[0]:s1[0], s0[1]:s1[1], s0[2]:s1[2]]
    G = W['ext_max'] * (1 - np.exp(-G / W['ext_max']))
    ix = np.nonzero(G.any((1, 2)))[0]
    if len(ix):
        X, Y, Z = (np.float32(lo[a]) + (np.arange(n[a], dtype=np.float32) + np.float32(.5)) * np.float32(h) for a in range(3))
        X, Y, Z = X[:, None, None], Y[None, :, None], Z[None, None, :]
        r = np.sqrt(X * X + Y * Y); M = smooth((r - p['bersih'][0]) / (p['bersih'][1] - p['bersih'][0]))
        if t > p['halaman'][2] - 1.0:           # halaman masjid Abbasiyah-Utsmani dan sesudahnya
            H = T['halaman']; c_, s_ = math.cos(math.radians(H['rot'])), math.sin(math.radians(H['rot']))
            u = (X - H['c'][0]) * c_ + (Y - H['c'][1]) * s_; v = -(X - H['c'][0]) * s_ + (Y - H['c'][1]) * c_
            d = np.minimum(np.minimum(u - H['u0'], H['u1'] - u), np.minimum(v - H['v0'], H['v1'] - v))
            M = M * (1 - (1 - p['halaman'][0]) * smooth(d / p['halaman'][1]) * smooth(t - p['halaman'][2] + 1.0))
        G *= M.astype(np.float32)
        C = [float(v) for v in T['kam'][str(f)]]; d = [-C[0], -C[1], 6.0 - C[2]]; L2 = sum(v * v for v in d)
        s = np.clip(((X - C[0]) * d[0] + (Y - C[1]) * d[1] + (Z - C[2]) * d[2]) / L2, 0, 1).astype(np.float32)
        q = np.sqrt((X - C[0] - s * d[0]) ** 2 + (Y - C[1] - s * d[1]) ** 2 + (Z - C[2] - s * d[2]) ** 2)
        R0, R1, sisa = p['pandang']; sk = 0.25 + 0.75 * s
        G *= (sisa + (1 - sisa) * smooth((q - R0 * sk) / (R1 * sk))).astype(np.float32); del q, s
        q = np.sqrt((X - C[0]) ** 2 + (Y - C[1]) ** 2 + (Z - C[2]) ** 2)
        G *= smooth((q - p['lensa'][0]) / (p['lensa'][1] - p['lensa'][0])).astype(np.float32)
    G[G < p['potong']] = 0
    return G, [float(v) for v in lo]


def frame(T, i, N):
    import openvdb as vdb
    B = [np.load(os.path.join(T['out'], 'pangkalan', '%02d.npy' % j), mmap_mode='r') for j in range(len(T['rekaman']))]; simpan = {}
    tugas = [(f, k) for k, W in enumerate(T['jendela']) for f in range(W['fa'], W['fb'] + 1)]
    for f, k in tugas[i::N]:
        out = os.path.join(T['out'], 'debu_%04d.vdb' % f)
        if os.path.exists(out):
            continue
        W = T['jendela'][k]; t0 = time.time(); (G, lo) = frame_grid(T, B, simpan, f, W); h = W['h']
        g = vdb.FloatGrid(0.0); g.name = 'density'; g.copyFromArray(G, tolerance=1e-6)
        tr = vdb.createLinearTransform(h); tr.postTranslate([v + h / 2 for v in lo]); g.transform = tr; g.saveFloatAsHalf = True
        vdb.write(out + '.tmp.vdb', grids=[g]); os.replace(out + '.tmp.vdb', out); nz = G[G > 0]
        print(f'[debu_kota] f{f} {time.time() - t0:.1f} dtk, terisi {nz.size / 1e3:.0f} rb, rata {nz.mean() if nz.size else 0:.4f}, '
              f'maks {G.max():.4f} /m', flush=True)


# ================================================================================================= bake

def _jendela(cap):
    """Rentang frame berdebu yang bersambung, dipisah di P['ganti']: tiap rentang satu objek volume dengan voxelnya."""
    fg = F(P['ganti']); isi = np.zeros(F(80.0) + 60, bool)
    for c in cap:
        isi[int(math.ceil(c[0] * FPS + 1)):int(math.floor((c[0] + c[4]) * FPS + 1)) + 1] = True
    fs = np.nonzero(isi)[0]; W = []
    for f in map(int, fs):
        jauh = int(f >= fg)
        if W and f - W[-1]['fb'] <= 6 and W[-1]['jauh'] == jauh:
            W[-1]['fb'] = f
        else:
            W.append(dict(fa=f, fb=f, jauh=jauh))
    for w in W:
        h = P['h'][w['jauh']]; w.update(h=h, ext_max=P['ext_max'][w['jauh']])
    return W


def _sama(a, b):
    """Dua daftar cap sama dalam toleransi pembulatan antarmesin."""
    if len(a) != len(b):
        return False
    A, B = np.array(a, float), np.array(b, float); d = np.abs(A - B)
    return bool((d[:, [0, 4, 11, 12]] <= 0.021).all() and (d[:, [1, 2, 3, 9, 10]] <= 0.21).all() and (d[:, [6, 7, 8]] == 0).all()
                and (d[:, 5] <= 0.02 * A[:, 5] + 0.2).all())


def bake(cap):
    import bpy
    from lib import camera, plan
    ketat = os.environ.get('PHYSIKA_FX_STRICT', '0') == '1'; boleh = os.environ.get('PHYSIKA_FX_BAKE', '1') != '0'
    W = _jendela(cap); akar = os.path.join(ROOT, 'cache', 'bake', NAME); fr = [f for w in W for f in range(w['fa'], w['fb'] + 1)]
    kam = {str(f): [round(float(v), 1) for v in camera.at(min((f - 1) / FPS, 80.0))[0]] for f in fr}
    inti = dict(p=P, sumber=SUMBER, kam=kam); hp = hashlib.sha1(json.dumps(inti, sort_keys=True).encode()).hexdigest()
    hh = hashlib.sha1((hp + json.dumps(cap)).encode()).hexdigest()[:12]; out = os.path.join(akar, hh)
    lengkap = lambda d, ff: all(os.path.exists(os.path.join(d, 'debu_%04d.vdb' % f)) for f in ff)
    if not lengkap(out, fr):
        for m in glob.glob(os.path.join(akar, '*', 'meta.json')):       # kejadian sama, pembulatan beda
            q = json.load(open(m))
            if q['hp'] == hp and _sama(q['cap'], cap) and lengkap(os.path.dirname(m), [f for w in q['jendela'] for f in range(w['fa'], w['fb'] + 1)]):
                log(f'bake {os.path.basename(os.path.dirname(m))} dipakai (kejadian sama dalam toleransi)')
                return os.path.dirname(m), q['jendela']
        src = os.path.join(ROOT, 'cache', 'bake', 'physika_fx', SUMBER)
        if not boleh or not os.path.exists(os.path.join(src, 'meta.json')):
            s = f'bake debu_kota {hh} tidak ada' + ('' if boleh else ' dan PHYSIKA_FX_BAKE=0') + f' (rekaman: {src})'
            if ketat:
                raise RuntimeError(s)
            log(s + ' -> film tanpa debu sesudah dtk 12'); return None, W
        meta = json.load(open(os.path.join(src, 'meta.json'))); rek = []
        for nama, r in sorted(meta['dust'].items()):
            if not r.get('first'):
                continue
            b = r['boxes'][0]; rek.append(dict(dir=os.path.join(src, r['dir']), n=int(r['count']), pusat=[(b[1][a] + b[2][a]) / 2 for a in (0, 1)]))
        umax = int(math.ceil(P['umur'][1] * FPS)) + 1
        T = dict(p=P, rekaman=rek, ks=[int(P['k0'] + P['laju'] * a) for a in range(umax + 1)], cap=cap, kam=kam, jendela=W, out=out,
                 halaman=dict(plan.COURT, c=plan.MASJID_C, rot=plan.ROT))
        os.makedirs(os.path.join(out, 'pangkalan'), exist_ok=True); tj = os.path.join(out, 'tugas.json'); json.dump(T, open(tj, 'w'))
        N = int(os.environ.get('DEBU_PROC', 0)) or max(1, min(12, os.cpu_count() or 2)); t0 = time.time()
        env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
        log(f'bake {hh}: {len(cap)} cap, {len(fr)} frame, {N} proses')
        lumbung = os.path.join(akar, 'pangkalan_' + hashlib.sha1(json.dumps([SUMBER, NB, T['ks']]).encode()).hexdigest()[:8])
        os.rmdir(os.path.join(out, 'pangkalan')) if os.path.isdir(os.path.join(out, 'pangkalan')) and not os.path.islink(os.path.join(out, 'pangkalan')) else None
        os.makedirs(lumbung, exist_ok=True)     # pangkalan tidak bergantung pada kejadian: dipakai ulang antar-bake
        if not os.path.islink(os.path.join(out, 'pangkalan')):
            os.symlink(os.path.relpath(lumbung, out), os.path.join(out, 'pangkalan'))
        for tahap in ('pangkalan', 'frame'):
            ps = [subprocess.Popen([bpy.app.binary_path, '-t', '1', '-b', '--factory-startup', '--python-exit-code', '1',
                                    '--python', os.path.abspath(__file__), '--', tahap, tj, str(i), str(N)], env=env) for i in range(N)]
            kode = [q.wait() for q in ps]
            if any(kode):
                raise RuntimeError(f'debu_kota: tahap {tahap} gagal, kode {kode}')
            log(f'tahap {tahap} selesai, {time.time() - t0:.0f} dtk')
        if not lengkap(out, fr):
            raise RuntimeError('debu_kota: ada frame yang tidak tertulis')
        json.dump(dict(hp=hp, cap=cap, jendela=W), open(os.path.join(out, 'meta.json'), 'w'))
        os.remove(tj); os.remove(os.path.join(out, 'pangkalan'))
    return out, W


# ================================================================================================= bahan dan adegan

def bahan(nama, skala, fa, fb):
    """Principled Volume pada grid (pemadaman /m), warna debu sama dengan physika_fx; noise ruang dunia menambah gumpalan."""
    import bpy
    from lib import era
    from detail.physika_fx_core import DUST_LINEAR
    m = bpy.data.materials.new(nama); nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; Lk = nt.links.new
    out = N('ShaderNodeOutputMaterial'); pv = N('ShaderNodeVolumePrincipled'); Lk(pv.outputs[0], out.inputs['Volume'])
    pv.inputs['Color'].default_value = (*DUST_LINEAR, 1); pv.inputs['Anisotropy'].default_value = 0.35
    pv.inputs['Density Attribute'].default_value = 'density'
    ge = N('ShaderNodeNewGeometry'); mp = N('ShaderNodeMapping'); Lk(ge.outputs['Position'], mp.inputs['Vector'])
    mp.inputs['Scale'].default_value = (1, 1, 1.3); loc = mp.inputs['Location']; d = (fb - fa) / FPS
    loc.default_value = (0, 0, 0); loc.keyframe_insert('default_value', frame=fa)
    loc.default_value = tuple(-v * d for v in P['angin'][:2]) + (-1.2 * d,); loc.keyframe_insert('default_value', frame=fb)
    nz = N('ShaderNodeTexNoise'); nz.noise_dimensions = '3D'; nz.inputs['Scale'].default_value = skala
    nz.inputs['Detail'].default_value = 4.0; nz.inputs['Roughness'].default_value = 0.56; nz.inputs['Distortion'].default_value = 0.6
    Lk(mp.outputs['Vector'], nz.inputs['Vector'])
    mr = N('ShaderNodeMapRange'); mr.clamp = True; mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.34, 0.68
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 0.12, 1.85
    Lk(nz.outputs['Fac'], mr.inputs['Value']); Lk(mr.outputs['Result'], pv.inputs['Density'])
    for fc in era._fcurves(nt.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    return m


def build(scene):
    import bpy
    from lib import geo
    coll = geo.coll(NAME); t0 = time.time()
    if os.environ.get('DEBU_KOTA', '1') == '0':
        log('dilewati (DEBU_KOTA=0)'); return
    cap = susun(kumpulkan(scene))
    if not cap:
        log('tidak ada pembongkaran atau pembangunan sesudah dtk 12 di adegan ini'); return
    d, W = bake(cap)
    if d is None:
        return
    for w in W:
        fa, fb = w['fa'], w['fb']; nm = f'debu_kota_{(fa - 1) / FPS:05.2f}'
        vd = bpy.data.volumes.new(nm); vd.filepath = os.path.join(d, 'debu_%04d.vdb' % fa); vd.is_sequence = True
        vd.frame_start = fa; vd.frame_duration = fb - fa + 1; vd.frame_offset = fa - 1; vd.sequence_mode = 'CLIP'
        vd.render.precision = 'HALF'; vd.render.space = 'WORLD'; vd.render.step_size = 0.75 * w['h']; vd.render.clipping = P['potong']
        vo = bpy.data.objects.new(nm, vd); coll.objects.link(vo); vd.materials.append(bahan(nm, 0.075 if w['jauh'] else 0.11, fa, fb))
        for path in ('hide_render', 'hide_viewport'):
            for f, v in ((1, True), (fa, False), (fb + 1, True)):
                setattr(vo, path, v); vo.keyframe_insert(path, frame=f)
        from lib import era
        for fc in era._fcurves(vo.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'
    scene.cycles.volume_biased = True             # sama dengan physika_fx: ray-marching bias, cukup untuk debu lembut
    mb = sum(e.stat().st_size for e in os.scandir(d) if e.name.endswith('.vdb')) / 2 ** 20
    log(f'{len(cap)} cap, jendela ' + ', '.join(f'dtk {(w["fa"] - 1) / FPS:.2f}-{(w["fb"] - 1) / FPS:.2f} (voxel {w["h"]:g} m)' for w in W)
        + f'; {mb:.0f} MB di {os.path.relpath(d, ROOT)}; {time.time() - t0:.0f} dtk')


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    dict(pangkalan=pangkalan, frame=frame)[a[0]](json.load(open(a[1])), int(a[2]), int(a[3]))
