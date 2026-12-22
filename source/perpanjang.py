"""Perpanjang adegan yang sudah jadi dari 80 ke 85 detik: orbit penutup ke kiri (lib/camera.py _orbit).

    blender -b adegan.blend --python source/perpanjang.py -- --out adegan85.blend

Tidak ada yang dirakit ulang: semua objek dan kunci sampai dtk 80 tetap, jadi bingkai 1-1921 yang sudah dirender menyambung
persis. Yang ditambahkan: kunci kamera, matahari dan langit, jam di Menara Jam, gerak jamaah, angin kiswah, dan bagian kota yang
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


kamera(); matahari(); nj = jarum_jam(); nc = jamaah(); na = 0
for ob in sc.objects:
    if ob.name.startswith('kiswah_angin'):
        for c in kurva(ob, 'location'):
            if c.keyframe_points[-1].co[0] >= F0 - 1: c.extrapolation = 'LINEAR'; na += 1
sc.frame_end = F1
print(f'[perpanjang] kunci f{F0}-f{F1}: {nj} jarum jam, {nc} kurva jamaah, {na} kurva angin; {time.time() - mulai:.0f} dtk', flush=True)
if 'city' in bpy.data.collections and '--tanpa-kota' not in A:
    sc.frame_set(1); from detail import city; city.ekstra_orbit(sc)
sc.frame_set(F0)
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print(f'[perpanjang] tersimpan {OUT}, {time.time() - mulai:.0f} dtk', flush=True)
