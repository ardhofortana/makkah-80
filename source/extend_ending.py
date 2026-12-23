"""Extend the finished scene from 80 to 85 seconds: the closing orbit to the left (lib/camera.py _orbit).

    blender -b adegan.blend --python source/extend_ending.py -- --out adegan85.blend

Nothing is rebuilt: all objects and keys up to 80 s stay, so the already rendered frames 1-1921 join
exactly. What is added: keys for the camera, sun and sky, the clock on the Clock Tower, crowd motion, the dusk flock, kiswah wind, and the
parts of the city that newly enter the frame (detail/city.py ekstra_orbit; not made when the city module is not in the scene).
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
    """All curves of id_'s action whose data_path ends with `akhir` [suffix]."""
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
    """Same as build_animatic.world_and_sun, every 1/4 second; the other values (sky strength, exposure) have been constant since 79 s."""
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
    """The hands continue their slow-down: 17:51 (80 s) -> +2 minutes per 2.5 s, staying within +-25 minutes of the film clock."""
    n = 0
    for ob in sc.objects:
        if not ob.name.startswith('abraj_jarum_'): continue
        per = 720.0 if '_jam_' in ob.name else 60.0
        for t, m in ((82.5, 17 * 60 + 56), (85.0, 18 * 60)):
            ob.rotation_euler[1] = -2 * math.pi * m / per; ob.keyframe_insert('rotation_euler', index=1, frame=era.frame(t))
        n += 1
    return n


def jamaah():
    """Inputs of the crowd point clouds: tawaf time continues at its last rate, camera position (LOD choice) follows the orbit."""
    n = 0
    for ob in [o for o in sc.objects if o.name.startswith('crowd_') and o.modifiers.get('crowd_gn') and o.animation_data]:
        nama = {i.identifier: i.name for i in ob.modifiers['crowd_gn'].node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT'}
        for fc in era._fcurves(ob.animation_data.action):
            k = next((v for i, v in nama.items() if 'properties.inputs' in fc.data_path and i in fc.data_path.replace(']', '.').replace('"', '.').split('.')), None)
            if k in ('T dense', 'T free'):                     # linear keys up to F0: continue at the same rate
                a, b = fc.keyframe_points[-2].co, fc.keyframe_points[-1].co; v = b[1] + (b[1] - a[1]) / (b[0] - a[0]) * (F1 + 2 - F0)
                fc.keyframe_points.insert(F1 + 2, v, options={'FAST'}).interpolation = 'LINEAR'
            elif k in ('T dense c', 'T free c'):               # CONSTANT steps at f - 0.5 (detail/crowd.py kunci_tengah)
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


# Senja [dusk] flock after 80 s: turns from the southeast to the southwest and flies off towards the sunset, climbing slowly.
# The point at 80 s = the value of the old path at that second, so the path up to 80 s does not change.
SENJA_LANJUT = dict(v=[(82.0, 11.5), (90, 12.0)], h=[(80.4, 125.0), (81.2, 140.0), (83.0, 196.0), (84.2, 224.0), (85.0, 234.0), (90, 238.0)],
                    vz=[(81.0, -.4), (82.5, 1.0), (90, 1.0)])


# Path of the flock centre on screen (x, y as frame fractions from the top left; distance m): slows right of the Clock Tower, then shrinks.
SENJA_LAYAR = [(81.0, .50, .300, 35.5), (82.2, .45, .295, 44.0), (83.6, .465, .260, 64.0), (85.0, .50, .225, 92.0)]


def rencana_senja():
    """Birds of the Senja [dusk] flock up to 85 s: (birds with position and rot from their own flight, flock shift (N, 3)).
    The camera orbits at 137 m/s while the flock is only ~35 m from it; without a shift the birds are flung back to the right. So
    after 80 s the flock centre follows SENJA_LAYAR [screen path] (initial velocity = velocity on screen at 80 s); body direction, bank,
    and the arrangement of the birds still come from their own flight."""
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
print(f'[perpanjang] keys f{F0}-f{F1}: {nj} clock hands, {nc} crowd curves, {na} wind curves, {nk} birds; {time.time() - mulai:.0f} s', flush=True)
if 'city' in bpy.data.collections and '--tanpa-kota' not in A:
    sc.frame_set(1); from detail import city; city.ekstra_orbit(sc)
sc.frame_set(F0)
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print(f'[perpanjang] saved {OUT}, {time.time() - mulai:.0f} s', flush=True)
