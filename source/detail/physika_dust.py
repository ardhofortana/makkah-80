"""Debu runtuhan: 23 rekaman debu physika digabung menjadi satu volume dunia per frame (dipakai physika_fx_core).

Rekaman mentah tidak dirender langsung karena dua hal: pusaran halus setiap rekaman terbaca seperti bulu, dan 23 volume
bertumpuk membuat satu frame 4K memakan sampai 8 menit. Di sini, per frame:
  1. setiap rekaman dibaca di sekitar rumahnya (KISAR m, tepi memudar), digeser angin, lalu dijumlahkan ke grid kasar
     dunia dengan massa tetap;
  2. disebar dengan Gauss yang melebar menurut umur debu (lebih lebar mendatar daripada tegak, memantul di tanah);
  3. diubah menjadi pemadaman /m dengan batas lembut EXT_MAX, dikali pudar dan masker Ka'bah/Hijr/Maqam.
Gumpalan halus datang dari noise di bahan (physika_fx_core.debu_gabung_material), bukan dari grid.

Hasil disimpan di cache/bake/physika_fx/debu-<hash>/debu_<frame>.vdb. Berkas ini juga dijalankan sebagai proses pekerja:
  blender -b --factory-startup --python physika_dust.py -- TUGAS.json I N
"""
import hashlib, json, math, os, subprocess, sys, time

import numpy as np

FPS = 24
P = dict(
    versi=3, h=0.4,                       # voxel dunia (m)
    lo=(-78.0, -78.0, -0.6), hi=(78.0, 78.0, 27.0),
    kisar=17.0, tepi=5.0,                 # m di luar kotak rumah yang dibaca; pita pudar di tepinya
    t0=8.0, sig_h=(0.45, 0.95), sig_z=(0.35, 0.40),   # sigma = a + b * umur (dtk)
    gain=0.20, ext_max=0.32,             # kepadatan physika -> pemadaman /m, batas lembut
    potong=0.0025,                        # /m: di bawah ini ruang kosong
)


def smooth(x):
    x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def ubah_kisi(A, ax, s0, ds, n, d0, dd):
    """Rata-rata sel sumber (awal s0, lebar ds) ke n sel tujuan (awal d0, lebar dd) sepanjang ax; massa tetap.
    Lewat jumlah kumulatif: numpy di Blender tidak memakai BLAS, perkalian matriks 10x lebih lambat."""
    A = np.moveaxis(A, ax, 0)
    C = np.concatenate([np.zeros((1,) + A.shape[1:], np.float32), np.cumsum(A, 0, dtype=np.float32)])
    x = np.clip((d0 + dd * np.arange(n + 1) - s0) / ds, 0, A.shape[0])
    i = np.minimum(x.astype(int), A.shape[0] - 1); w = (x - i).astype(np.float32).reshape((-1,) + (1,) * (A.ndim - 1))
    return np.moveaxis(np.diff(C[i] * (1 - w) + C[i + 1] * w, axis=0) * np.float32(ds / dd), 0, ax)


def sebar(G, ax, sig, pantul=False):
    """Gauss sepanjang ax lewat FFT (sig dalam sel). pantul: cermin di sisi bawah (lantai), selain itu ruang kosong."""
    G = np.moveaxis(G, ax, -1); n = G.shape[-1]; pad = int(4 * sig) + 2
    m = 2 * n + pad if pantul else n + pad
    B = np.zeros(G.shape[:-1] + (m,), np.float32); B[..., :n] = G
    if pantul:
        B[..., m - n:] = G[..., ::-1]
    q = np.exp(-2 * (np.pi * sig * np.fft.rfftfreq(m)) ** 2).astype(np.float32)
    B = np.fft.irfft(np.fft.rfft(B, axis=-1) * q, m, axis=-1)[..., :n]
    return np.moveaxis(np.maximum(B, 0).astype(np.float32), -1, ax)


def frame_grid(T, f):
    import openvdb as vdb
    p = T['p']; h = p['h']; lo = np.array(p['lo']); n = [int(round((b - a) / h)) for a, b in zip(p['lo'], p['hi'])]
    G = np.zeros(n, np.float32)
    for r in T['rekaman']:
        k = f - r['f0']
        if not 0 <= k < r['n']:
            continue
        g = vdb.read(os.path.join(r['dir'], r['pola'] % (k + 1)), 'density')
        vs = g.transform.voxelSize()[0]
        bl = np.array(r['lo']) - p['kisar']; bh = np.array(r['hi']) + p['kisar']
        bl[2] = -1.0; bh[2] = p['hi'][2]
        i0 = np.floor(bl / vs).astype(int); m = np.ceil((bh - bl) / vs).astype(int)
        A = np.zeros(m, np.float32); g.copyToArray(A, ijk=tuple(int(v) for v in i0))
        for ax in (0, 1):               # tepi jendela baca memudar supaya tidak ada dinding debu lurus
            x = (np.arange(m[ax]) + .5) * vs
            w = smooth(x / p['tepi']) * smooth((m[ax] * vs - x) / p['tepi'])
            A *= w.reshape([-1 if a == ax else 1 for a in range(3)]).astype(np.float32)
        off = np.array(r['angin']) * k / max(1, r['n'])
        s0 = i0 * vs - vs / 2 + off
        a = np.clip(np.floor((s0 - lo) / h).astype(int), 0, n); b = np.clip(np.ceil((s0 + m * vs - lo) / h).astype(int), 0, n)
        for ax in (2, 0, 1):
            A = ubah_kisi(A, ax, s0[ax], vs, b[ax] - a[ax], lo[ax] + a[ax] * h, h)
        G[a[0]:b[0], a[1]:b[1], a[2]:b[2]] += A
    age = max(0.0, (f - 1) / FPS - p['t0'])
    sh = p['sig_h'][0] + p['sig_h'][1] * age; sz = p['sig_z'][0] + p['sig_z'][1] * age
    G = sebar(sebar(sebar(G, 0, sh / h), 1, sh / h), 2, sz / h, pantul=True)
    G = p['ext_max'] * (1 - np.exp(-G * p['gain'] / p['ext_max'])) * T['pudar'][str(f)]
    # masker zona terlindung
    c = [lo[a] + (np.arange(n[a]) + .5) * h for a in range(3)]
    d2 = np.full(n, 1e9, np.float32)
    for zl, zh in T['zona']:
        q = [np.maximum(0, np.maximum(zl[a] - c[a], c[a] - zh[a])) ** 2 for a in range(3)]
        d2 = np.minimum(d2, (q[0][:, None, None] + q[1][None, :, None] + q[2][None, None, :]).astype(np.float32))
    G *= smooth((np.sqrt(d2) - T['masker'][0]) / (T['masker'][1] - T['masker'][0]))
    G[G < p['potong']] = 0
    return G.astype(np.float32)


def kerja(T, i, N):
    import openvdb as vdb
    p = T['p']
    for f in range(T['fa'], T['fb'] + 1):
        out = os.path.join(T['out'], 'debu_%04d.vdb' % f)
        if (f - T['fa']) % N != i or os.path.exists(out):
            continue
        t = time.time(); G = frame_grid(T, f)
        g = vdb.FloatGrid(0.0); g.name = 'density'; g.copyFromArray(G, tolerance=1e-6)
        tr = vdb.createLinearTransform(p['h']); tr.postTranslate([v + p['h'] / 2 for v in p['lo']]); g.transform = tr
        g.saveFloatAsHalf = True
        vdb.write(out + '.tmp.vdb', grids=[g]); os.replace(out + '.tmp.vdb', out)
        nz = G[G > 0]
        print(f'[debu] f{f} {time.time() - t:.1f} dtk, terisi {nz.size / 1e3:.0f} rb, '
              f'rata {nz.mean() if nz.size else 0:.3f}, maks {G.max():.3f} /m', flush=True)


def gabung(d, meta, zona, masker, pudar, angin, f_akhir, root, n_proc=None):
    """Pastikan volume gabungan ada; kembalikan (folder, frame awal, frame akhir)."""
    import bpy
    rek = []
    for rec, info in sorted(meta['dust'].items()):
        if not info.get('first'):
            continue
        fa, n = int(info['frame_start']), int(info['count'])
        b = info['boxes'][0]
        rek.append(dict(dir=os.path.abspath(os.path.join(d, info['dir'])), pola='dust_%07d.vdb', f0=fa, n=n,
                        lo=[float(v) for v in b[1]], hi=[float(v) for v in b[2]],
                        angin=[angin[0] * n / FPS, angin[1] * n / FPS, 0.35 * n / FPS]))
    fa = min(r['f0'] for r in rek); fb = min(max(r['f0'] + r['n'] - 1 for r in rek), f_akhir)
    T = dict(p=P, rekaman=rek, zona=[[[float(v) for v in a], [float(v) for v in b]] for a, b in zona], masker=list(masker),
             pudar={str(f): float(pudar(f)) for f in range(fa, fb + 1)}, fa=fa, fb=fb)
    kunci = json.dumps(dict(T, rekaman=[dict(r, dir=os.path.basename(r['dir'])) for r in rek], sumber=os.path.basename(d)),
                       sort_keys=True)
    out = os.path.join(root, 'debu-' + hashlib.sha1(kunci.encode()).hexdigest()[:12]); T['out'] = os.path.abspath(out)
    ada = lambda: sum(os.path.exists(os.path.join(out, 'debu_%04d.vdb' % f)) for f in range(fa, fb + 1))
    if ada() < fb - fa + 1:
        os.makedirs(out, exist_ok=True); tj = os.path.join(out, 'tugas.json'); json.dump(T, open(tj, 'w'))
        N = n_proc or int(os.environ.get('DEBU_PROC', 0)) or max(1, min(12, (os.cpu_count() or 2) - 2))
        t = time.time(); print(f'[debu] menggabungkan {len(rek)} rekaman, f{fa}-{fb}, {N} proses', flush=True)
        env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
        ps = [subprocess.Popen([bpy.app.binary_path, '-t', '1', '-b', '--factory-startup', '--python-exit-code', '1',
                                '--python', os.path.abspath(__file__), '--', tj, str(i), str(N)], env=env) for i in range(N)]
        kode = [q.wait() for q in ps]
        if any(kode) or ada() < fb - fa + 1:
            raise RuntimeError(f'penggabungan debu gagal: kode {kode}, {ada()} dari {fb - fa + 1} frame')
        print(f'[debu] selesai {time.time() - t:.0f} dtk', flush=True)
    return out, fa, fb


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:]
    kerja(json.load(open(a[0])), int(a[1]), int(a[2]))
