"""Perpanjang adegan yang sudah jadi dari 80 ke 85 detik: orbit penutup ke kiri (lib/camera.py _orbit).

    blender -b adegan.blend --python source/extend_ending.py -- --out adegan85.blend

Tidak ada yang dirakit ulang: semua objek dan kunci sampai dtk 80 tetap, jadi bingkai 1-1921 yang sudah dirender menyambung
persis. Yang ditambahkan: kunci kamera, matahari dan langit, jam di Menara Jam, gerak jamaah, kawanan burung senja, angin kiswah, dan bagian kota yang
baru masuk bingkai (detail/city.py ekstra_orbit; tidak dibuat bila modul city tidak ada di adegan).
"""
import math, os, sys, time
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import camera, era, sun

A = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(A[A.index('--out') + 1])
T0, T1 = era.DURATION, camera.AKHIR; F0, F1 = era.frame(T0), era.frame(T1)
sc = bpy.context.scene; mulai = time.time()


def kurva(id_, akhir):
    """Semua kurva aksi id_ yang data_path-nya berakhir dengan `akhir`."""
    ad = id_.animation_data
    return [c for c in era._fcurves(ad.action) if c.data_path.endswith(akhir)] if ad and ad.action else []


def kamera():
    cam = sc.camera; tgt = next(c.target for c in cam.constraints if c.type == 'TRACK_TO')
    for f in range(F0, F1 + 2):
        pos, aim, lens = camera.at((f - 1) / era.FPS)
        cam.location = pos; cam.keyframe_insert('location', frame=f)
        tgt.location = aim; tgt.keyframe_insert('location', frame=f)
        cam.data.lens = lens; cam.data.keyframe_insert('lens', frame=f)


def matahari():
    """Sama dengan build_animatic.world_and_sun, tiap 1/4 detik; nilai lain (kekuatan langit, exposure) sudah tetap sejak dtk 79."""
    lo = next(o for o in sc.objects if o.type == 'LIGHT' and o.data.type == 'SUN'); nt = sc.world.node_tree
    sky = next(n for n in nt.nodes if n.type == 'TEX_SKY'); sund = nt.nodes['Combine XYZ']
    for k in range(1, int(4 * (T1 - T0)) + 1):
        t = T0 + k / 4.0; f = era.frame(t); e, a = sun.sun_at(t); d = Vector(sun.direction(t))
        q = d.to_track_quat('Z', 'Y'); q.make_compatible(lo.rotation_quaternion); lo.rotation_quaternion = q
        lo.keyframe_insert('rotation_quaternion', frame=f)
        lo.data.energy, lo.data.color = sun.light(e); lo.data.keyframe_insert('energy', frame=f); lo.data.keyframe_insert('color', frame=f)
        sky.sun_elevation = math.radians(max(e, -6.0)); sky.keyframe_insert('sun_elevation', frame=f)
        sky.sun_rotation = math.radians(a); sky.keyframe_insert('sun_rotation', frame=f)
        for i, v in ((0, math.sin(math.radians(a))), (1, math.cos(math.radians(a)))):
            sund.inputs[i].default_value = v; sund.inputs[i].keyframe_insert('default_value', frame=f)


def jarum_jam():
    """Jarum meneruskan perlambatannya: 17:51 (dtk 80) -> +2 menit per 2,5 dtk, tetap di dalam +-25 menit dari jam film."""
    n = 0
    for ob in sc.objects:
        if not ob.name.startswith('abraj_jarum_'): continue
        per = 720.0 if '_jam_' in ob.name else 60.0
        for t, m in ((82.5, 17 * 60 + 56), (85.0, 18 * 60)):
            ob.rotation_euler[1] = -2 * math.pi * m / per; ob.keyframe_insert('rotation_euler', index=1, frame=era.frame(t))
        n += 1
    return n


def jamaah():
    """Input awan titik jamaah: waktu tawaf diteruskan dengan laju terakhir, posisi kamera (pilihan LOD) mengikuti orbit."""
    n = 0
    for ob in [o for o in sc.objects if o.name.startswith('crowd_') and o.modifiers.get('crowd_gn') and o.animation_data]:
        nama = {i.identifier: i.name for i in ob.modifiers['crowd_gn'].node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT'}
        for fc in era._fcurves(ob.animation_data.action):
            k = next((v for i, v in nama.items() if 'properties.inputs' in fc.data_path and i in fc.data_path.replace(']', '.').replace('"', '.').split('.')), None)
            if k in ('T dense', 'T free'):                     # kunci linear sampai F0: teruskan lajunya
                a, b = fc.keyframe_points[-2].co, fc.keyframe_points[-1].co; v = b[1] + (b[1] - a[1]) / (b[0] - a[0]) * (F1 + 2 - F0)
                fc.keyframe_points.insert(F1 + 2, v, options={'FAST'}).interpolation = 'LINEAR'
            elif k in ('T dense c', 'T free c'):               # tangga CONSTANT di f - 0,5 (detail/crowd.py kunci_tengah)
                P = fc.keyframe_points; b = P[-1].co[1]; laju = (b - P[-2].co[1]) if P[-1].co[0] > F0 - 1 else 0.0
                if laju:
                    for f in range(F0 + 1, F1 + 2): P.insert(f - .5, b + laju * (f - F0), options={'FAST'}).interpolation = 'CONSTANT'
            elif k == 'Kamera c':
                for f in range(F0 + 1, F1 + 2):
                    fc.keyframe_points.insert(f - .5, camera.at((f - 1) / era.FPS)[0][fc.array_index], options={'FAST'}).interpolation = 'CONSTANT'
            else:
                continue
            fc.update(); n += 1
    return n


# Kawanan Senja sesudah dtk 80: berbelok dari arah tenggara ke barat daya dan terbang menjauh ke matahari terbenam, naik pelan.
# Titik di dtk 80 = nilai jalur lama di detik itu, jadi jalur sampai dtk 80 tidak berubah.
SENJA_LANJUT = dict(v=[(82.0, 11.5), (90, 12.0)], h=[(80.4, 125.0), (81.2, 140.0), (83.0, 196.0), (84.2, 224.0), (85.0, 234.0), (90, 238.0)],
                    vz=[(81.0, -.4), (82.5, 1.0), (90, 1.0)])


# Jalur pusat kawanan di layar (x, y pecahan bingkai dari kiri atas; jarak m): melambat di kanan Menara Jam, lalu mengecil.
SENJA_LAYAR = [(81.0, .50, .300, 35.5), (82.2, .45, .295, 44.0), (83.6, .465, .260, 64.0), (85.0, .50, .225, 92.0)]


def rencana_senja():
    """Burung kawanan Senja sampai dtk 85: (burung dengan posisi dan rot dari terbangnya sendiri, geseran kawanan (N, 3)).
    Kamera mengorbit 137 m/dtk sedangkan kawanan hanya ~35 m darinya; tanpa geseran burung terlempar mundur ke kanan. Jadi
    sesudah dtk 80 pusat kawanan mengikuti SENJA_LAYAR (kecepatan awal = kecepatan di layar pada dtk 80); arah badan, kemiringan,
    dan susunan burung tetap dari terbangnya sendiri."""
    import numpy as np
    from greybox import pigeons as gb
    gb.NF = F1 + 2; jadwal = [dict(f, t1=T1) if f['name'] == 'Senja' else f for f in gb.schedule()]; gb.schedule = lambda: jadwal
    sp = gb.FLIGHTS['Senja']
    for k, baru in SENJA_LANJUT.items():
        lama = [q for q in sp[k] if q[0] <= T0]
        sp[k] = lama + ([(T0, float(np.interp(T0, *zip(*sp[k]))))] if lama[-1][0] < T0 else []) + baru
    B = [b for b in gb.plan() if b['flock'] == 'Senja']; k = B[0]['k']; t = k / era.FPS
    G = np.mean([b['P'] for b in B], 0); i0 = int(np.flatnonzero(k == round(T0 * era.FPS))[0])
    S = np.array([[float(np.squeeze(v)) for v in gb.project(t[i], G[i:i + 1])] for i in (i0 - 2, i0)])
    asp = 9 / 16; X = [[T0, *S[1]]] + [[q[0], q[1] - .5, (.5 - q[2]) * asp, q[3]] for q in SENJA_LAYAR]
    X = np.array(X); T, X = X[:, 0], X[:, 1:]; h = np.diff(T); M = np.zeros_like(X); M[0] = (S[1] - S[0]) * era.FPS / 2
    d = np.diff(X, axis=0) / h[:, None]; M[1:-1] = (d[:-1] * h[1:, None] + d[1:] * h[:-1, None]) / (h[:-1] + h[1:])[:, None]; M[-1] = d[-1]
    N = G.copy()
    for i in range(i0 + 1, len(t)):
        u = min(t[i], T[-1]); j = min(int(np.searchsorted(T, u, 'right')) - 1, len(T) - 2); w = (u - T[j]) / h[j]
        q = ((2 * w**3 - 3 * w**2 + 1) * X[j] + (w**3 - 2 * w**2 + w) * h[j] * M[j] + (3 * w**2 - 2 * w**3) * X[j + 1] + (w**3 - w**2) * h[j] * M[j + 1])
        N[i] = gb.unproject(u, *q)
    return gb, B, N - G


def kawanan():
    import re
    from detail import pigeons as dp
    gb, B, C = rencana_senja(); n = 0
    for b in B:
        ob = bpy.data.objects.get(b['name'])
        if ob is None: continue
        fr = (b['k'] + 1).astype(float); P = b['P'] + C
        for fc in era._fcurves(ob.animation_data.action):
            if fc.data_path == 'location': gb._set_curve(fc, fr, P[:, fc.array_index])
            elif fc.data_path == 'rotation_euler': gb._set_curve(fc, fr, b['rot'][:, fc.array_index])
        kepak, lain = dp.extra_keys(b); nilai = {f'kepak_{i}': kepak[:, i] for i in range(len(dp.POSES))}; nilai.update(lain)
        for fc in era._fcurves(ob.data.shape_keys.animation_data.action):
            m = re.search(r"key_blocks\[[\"'](.+?)[\"']\]", fc.data_path)
            if m and m.group(1) in nilai: gb._set_curve(fc, fr, nilai[m.group(1)], dp.KEPAK_INTERP)
        n += 1
    return n


kamera(); matahari(); nj = jarum_jam(); nc = jamaah(); nk = kawanan(); na = 0
for ob in sc.objects:
    if ob.name.startswith('kiswah_angin'):
        for c in kurva(ob, 'location'):
            if c.keyframe_points[-1].co[0] >= F0 - 1: c.extrapolation = 'LINEAR'; na += 1
sc.frame_end = F1
print(f'[perpanjang] kunci f{F0}-f{F1}: {nj} jarum jam, {nc} kurva jamaah, {na} kurva angin, {nk} burung; {time.time() - mulai:.0f} dtk', flush=True)
if 'city' in bpy.data.collections and '--tanpa-kota' not in A:
    sc.frame_set(1); from detail import city; city.ekstra_orbit(sc)
sc.frame_set(F0)
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print(f'[perpanjang] tersimpan {OUT}, {time.time() - mulai:.0f} dtk', flush=True)
