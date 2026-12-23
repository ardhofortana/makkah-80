"""Detailed crowd (stage 5): the grey-box solver is kept EXACTLY, the capsule bodies are replaced by posed figures from detail/figures.py.

Build order:
    1. greybox.crowd.build(scene) as is: point clouds, attributes, birth/death times, count per frame = atlas, tawaf
       counter-clockwise outside the Hijr, lanes, obstacles, modifier keys (T dense, T free, W, obstacle radii).
    2. The node group 'crowd_gn' is copied whole to 'crowd_gn_inti' (the solver), then the contents of 'crowd_gn' are replaced
       by a wrapper. The 'crowd_gn' interface is not changed (inputs are only added at the end), so all modifier keys still apply.
    3. Extra point attributes (own random generator, the grey-box random order is untouched):
           fig_v   clothing variant (figures.pilih_varian: from the point's clothing era, grey-box cloth class, mode, radius),
           fig_m   variant once the sun is low (umbrellas folded; same as fig_v for those without an umbrella), in effect
                   from second fig_t (random per person within T_PAYUNG, when a body is only a few pixels),
           fig_h   body height (men N(1.69, 0.075), women N(1.57, 0.07) m; BRIEF 8),
           col_var 0.001-0.999 per-figure colour selector for all figure materials (Attribute node of type Instancer),
           g_ph    walk phase / choice of standing pose, mirror +-1 (Y axis, only clothing that may be mirrored).

Wrapper (per frame, no Python):
    A = core(points)                         -> capsule instances; from these come the position (Instances to Points),
                                                 Z scale (= hs; size no longer changes at birth/death), grey-box yaw
                                                 and the 'tembus' attribute (fade in/out, see greybox.crowd: Lensa,
                                                 bahan_pudar),
    B = core(points, input + 'd input')      -> tawaf cloud only ('Arah tawaf'): position DELTA seconds ahead (warped
                                                 time, W and the obstacle radii advance too, so the ring shifts are
                                                 included); true walking direction = B - A (matched by pid with Sample
                                                 Nearest on the pid axis), so a figure faces its walking direction also where
                                                 the path bends in front of the Hijr or the Maqam. The Ka'bah is always on
                                                 the left of a tawaf figure (angular speed > 0 from the solver).
    steps: frequency BRIEF 8 f(v) = 1.95 Hz x (1 - 0.33 s), s = clamp((1.2 - v) / 0.9) (0.33 m/s -> step 0.25 m);
             cycles = f/2 per second. Tawaf: cycles_nom = f(v_dense)/2 x T dense + f(v_free)/2 x T free (the solver's
             warped time, so the phase is continuous), v = om x nominal r. The solver pushes the radius to
             r_eff = r + k (B(theta) - r_in), k = max(0, 1 - (r - r_in)/W), so the true distance per radian = r_eff:
             cycles = cycles_nom x (1 + k (B_mean - r_in)/r) + k G(theta) / (2 steps), G = integral (B - B_mean)
             (10-term Fourier series from the boundary table). Its derivative = f/2 x r_eff/r: step length stays fixed, feet
             do not slide (except on obstacle detours). Lanes: v = |off| x fq.
             pose = floor(frac(cycles + g_ph) x NW) (+ NW when v < V_SHORT: short-step set); standing points (lanes
             with fq = 0, galleries, standing on the open ground) use one of NI standing poses (g_ph).
    LOD: 35 mm-lens equivalent distance = distance to camera x 'Skala lensa' (35 / lens, per frame) x (1 +- 12 % per person,
    so that they do not switch all at once), LOD_D limits: LOD 0 < 32 m, 1 < 80 m, 2 < 260 m, the rest 3 (body height < 24 px at 4K).
    Poses are sparser per LOD (figures.LANGKAH_LOD); instance index = start[LOD][variant] + pose / step.
    Instance on Points (Pick Instance from the figures.LIB_NAME collection), yaw rotation + a small slowly swaying lean for those
    standing, scale = (f_scz / hs) x fig_h / 1.70 (x sqrt(ws) horizontally, y x mirror); the grey-box capsule bobbing is removed.
    Instance attribute 'id' = pid: stable ID for motion blur (instance birth/death does not shift the pairing between frames). Pose, LOD
    and variant are computed on whole frames (inputs '... c', kunci_tengah) so that the instanced object is the same over the shutter.
    Fading: 'tembus' is carried from the core points to the figure instances (Instances to Points -> Instance on Points passes
    attributes on); all figure library materials get greybox.crowd.bahan_pudar (Transparent BSDF with the instancer attribute
    'tembus' as factor; no attribute = opaque), so figures and their shadows fade in/out at full size.
"""
import math, os, time
import numpy as np
import bpy
from lib import camera, era, osm
from greybox import crowd as GB
from detail import figures as FG

NAME = GB.NAME
SEED = GB.SEED + 7                     # variant/height/colour generator (separate from the solver's random order)
LOD_D = (32.0, 80.0, 260.0)             # LOD limits 0|1|2|3 (m, 35 mm-lens equivalent)
T_PAYUNG = (69.0, 73.5)                # umbrellas folded, random per person (sun 13 -> 5 degrees; body < 4 px)
DELTA = 0.08                           # time step for the tawaf walking direction (s)
V_SHORT = 0.80                         # below this speed the short-step set is used (step <= 0.48 m)
CACHE = os.path.join(osm.ROOT, 'cache', 'bake', 'crowd')
MAJU = ('T dense', 'T free', 'W', 'Radius 1', 'Radius 2')      # solver inputs that vary with time: 'd x' = x(t + DELTA) - x(t)
TENGAH = ('T dense', 'T free', 'W')     # solver inputs the pose reads at mid-shutter: 'x c' = x(whole frame)
EXTRA = [('Figures', 'NodeSocketCollection', None), ('Arah tawaf', 'NodeSocketBool', False),
         ('Skala lensa', 'NodeSocketFloat', 1.0), ('Kamera c', 'NodeSocketVector', None)] + [(k + ' c', 'NodeSocketFloat', 0.0) for k in TENGAH] + [('d ' + k, 'NodeSocketFloat', 0.0) for k in MAJU]


def _get(me, name):
    a = np.zeros(len(me.vertices), np.float32)
    if len(a):
        me.attributes[name].data.foreach_get('value', a)
    return a.astype(float)


def _set(me, name, v):
    at = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', 'POINT')
    if len(v):
        at.data.foreach_set('value', np.asarray(v, np.float32))


def point_attrs(ob, rng):
    """fig_v, fig_m, fig_t, fig_h, col_var, g_ph, cermin (mirror) for one grey-box point cloud."""
    me = ob.data; n = len(me.vertices)
    v = FG.pilih_varian(_get(me, 'cloth'), _get(me, 'zaman'), _get(me, 'mode'), _get(me, 'r'), rng)
    # s 0-10: no single person stands out in front of the Ka'bah (content rule 13): opening tawaf walkers carry no stick
    buka = (_get(me, 'mode') < 0.5) & (_get(me, 'tb') < 12.0)
    for a, b in (('aba_tongkat', 'aba_wol'), ('ihram_tongkat', 'ihram_idtiba')): v[buka & (v == FG.NAMA.index(a))] = FG.NAMA.index(b)
    _set(me, 'fig_v', v); _set(me, 'fig_m', FG.MALAM[v]); _set(me, 'fig_t', rng.uniform(*T_PAYUNG, n)); _set(me, 'fig_h', FG.tinggi(v, rng))
    _set(me, 'col_var', 0.001 + 0.998 * rng.random(n)); _set(me, 'g_ph', rng.random(n))
    _set(me, 'cermin', np.where(FG.SIMETRIS[v] & FG.SIMETRIS[FG.MALAM[v]] & (rng.random(n) < 0.5), -1.0, 1.0))
    return np.bincount(v, minlength=FG.NV)


def _piecewise(g, t, tab):
    """Piecewise linear function tab [(t, v), ...] built from math nodes (same as np.interp, flat ends)."""
    out = float(tab[0][1])
    for (t0, v0), (t1, v1) in zip(tab[:-1], tab[1:]):
        if v1 == v0 or t1 <= t0:
            continue
        seg = g.m('MINIMUM', g.m('MAXIMUM', g.m('SUBTRACT', t, t0), 0.0), t1 - t0)
        out = g.m('MULTIPLY_ADD', seg, (v1 - v0) / (t1 - t0), out)
    return out


def _fourier_G(B, nh=10):
    """Series coefficients of G(theta) = integral (B - B_mean) dtheta: [(n, a_n, b_n)] with G = sum a_n sin + b_n cos."""
    B = np.asarray(B[:GB.NLOOK], float); th = np.arange(len(B)) * 2 * math.pi / len(B); d = B - B.mean()
    out = []
    for n in range(1, nh + 1):
        c = 2 * np.mean(d * np.cos(n * th)); s_ = 2 * np.mean(d * np.sin(n * th))
        out.append((n, c / n, -s_ / n))
    return float(B.mean()), out


def wrap(ng, core, B):
    """Replace the contents of node group ng with the figure wrapper around the solver copy core (see the module docstring)."""
    for n in list(ng.nodes):
        ng.nodes.remove(n)
    it = ng.interface
    have = {i.name for i in it.items_tree if getattr(i, 'in_out', '') == 'INPUT'}
    for nm, typ, dv in EXTRA:
        if nm not in have:
            sk = it.new_socket(nm, in_out='INPUT', socket_type=typ)
            if dv is not None:
                sk.default_value = dv
    g = GB._G(ng); gi = g.node('NodeGroupInput'); go = g.node('NodeGroupOutput'); IN = gi.outputs
    keys = set(IN.keys())

    def inti(shift):
        n = g.node('GeometryNodeGroup'); n.node_tree = core
        for s in n.inputs:
            if s.name not in keys:
                continue
            if shift and s.name in MAJU:
                g.put(s, g.m('ADD', IN[s.name], IN['d ' + s.name]))
            else:
                g.L.new(IN[s.name], s)
        return n.outputs[0]

    def store(geo, name, val, typ='FLOAT', domain='INSTANCE'):
        st = g.node('GeometryNodeStoreNamedAttribute', data_type=typ, domain=domain)
        st.inputs['Name'].default_value = name
        g.put(st.inputs['Geometry'], geo); g.put(st.inputs['Value'], val)
        return st.outputs[0]

    # --- path A: solver position, scale, yaw
    A = inti(False)
    A = store(A, 'f_scz', g.sep(g.node('GeometryNodeInputInstanceScale').outputs[0])[2])
    eul = g.node('FunctionNodeRotationToEuler'); g.put(eul.inputs[0], g.node('GeometryNodeInputInstanceRotation').outputs[0])
    A = store(A, 'f_yaw', g.sep(eul.outputs[0])[2])
    pa = g.node('GeometryNodeInstancesToPoints'); g.put(pa.inputs['Instances'], A)
    # --- path B (tawaf only): position slightly ahead, matched by pid
    sw = g.node('GeometryNodeSwitch', input_type='GEOMETRY')
    g.put(sw.inputs['Switch'], IN['Arah tawaf']); g.put(sw.inputs['True'], inti(True))
    pb = g.node('GeometryNodeInstancesToPoints'); g.put(pb.inputs['Instances'], sw.outputs[0])
    pid = g.attr('pid')
    b1 = g.node('GeometryNodeSetPosition'); g.put(b1.inputs['Geometry'], pb.outputs[0]); g.put(b1.inputs['Position'], g.xyz(pid, 0.0, 0.0))
    near = g.node('GeometryNodeSampleNearest', domain='POINT')
    g.put(near.inputs['Geometry'], b1.outputs[0]); g.put(near.inputs['Sample Position'], g.xyz(pid, 0.0, 0.0))
    pos = g.node('GeometryNodeInputPosition').outputs[0]
    sB = g.node('GeometryNodeSampleIndex', data_type='FLOAT_VECTOR', domain='POINT')
    g.put(sB.inputs['Geometry'], pb.outputs[0]); g.put(sB.inputs['Value'], pos); g.put(sB.inputs['Index'], near.outputs['Index'])
    sI = g.node('GeometryNodeSampleIndex', data_type='FLOAT', domain='POINT')
    g.put(sI.inputs['Geometry'], pb.outputs[0]); g.put(sI.inputs['Value'], pid); g.put(sI.inputs['Index'], near.outputs['Index'])
    dx, dy, _ = g.sep(g.v('SUBTRACT', sB.outputs[0], pos))
    mode = g.attr('mode'); is_t = g.m('LESS_THAN', mode, 0.5)
    ok = g.m('MULTIPLY', g.m('MULTIPLY', g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', sI.outputs[0], pid)), 0.5),
                             g.m('GREATER_THAN', g.m('ADD', g.m('MULTIPLY', dx, dx), g.m('MULTIPLY', dy, dy)), 1e-8)), is_t)
    f_yaw = g.attr('f_yaw')
    yaw_t = g.m('MULTIPLY_ADD', g.attr('yaw'), 0.3, g.m('ARCTAN2', dy, dx))
    yaw = g.m('MULTIPLY_ADD', ok, g.m('SUBTRACT', yaw_t, f_yaw), f_yaw)
    # --- time, capsule bobbing removed
    fr = g.node('GeometryNodeInputSceneTime').outputs['Frame']; t = g.m('DIVIDE', g.m('SUBTRACT', fr, 1.0), float(GB.FPS))
    tc = g.m('DIVIDE', g.m('SUBTRACT', g.m('FLOOR', g.m('ADD', fr, 0.5)), 1.0), float(GB.FPS))      # mid-shutter: pose, LOD, variant stay fixed over the shutter
    hs, bob = g.attr('hs'), g.attr('bob')
    zb = g.m('MULTIPLY', bob, g.m('ABSOLUTE', g.m('SINE', g.m('MULTIPLY_ADD', t, 11.94, g.m('MULTIPLY', hs, 137.0)))))
    sp = g.node('GeometryNodeSetPosition'); g.put(sp.inputs['Geometry'], pa.outputs[0])
    g.put(sp.inputs['Offset'], g.xyz(0.0, 0.0, g.m('MULTIPLY', zb, -1.0)))
    # --- steps and pose
    def freq(v):                       # steps per second (BRIEF 8)
        s = g.c01(g.m('DIVIDE', g.m('SUBTRACT', 1.2, v), 0.9))
        return g.m('MULTIPLY', g.m('MULTIPLY_ADD', s, -0.33, 1.0), 1.95)
    r = g.attr('r'); om_d, om_f = g.attr('om_d'), g.attr('om_f')
    vd = g.m('MULTIPLY', om_d, r); vf = g.m('MULTIPLY', om_f, r)
    free = _piecewise(g, tc, GB.FREE)
    cyc_n = g.m('MULTIPLY', g.m('MULTIPLY_ADD', freq(vd), IN['T dense c'], g.m('MULTIPLY', freq(vf), IN['T free c'])), 0.5)
    v_t = g.m('MULTIPLY_ADD', g.m('SUBTRACT', vf, vd), free, vd)
    Bm, coef = _fourier_G(B)
    theta = g.m('MULTIPLY_ADD', om_d, IN['T dense c'], g.m('MULTIPLY_ADD', om_f, IN['T free c'], g.attr('a0')))
    kk = g.m('MAXIMUM', g.m('SUBTRACT', 1.0, g.m('DIVIDE', g.m('SUBTRACT', r, IN['r_in']), IN['W c'])), 0.0)
    G = 0.0
    for n, an, bn in coef:
        nt = g.m('MULTIPLY', theta, float(n))
        G = g.m('MULTIPLY_ADD', g.m('SINE', nt), an, g.m('MULTIPLY_ADD', g.m('COSINE', nt), bn, G))
    step2 = g.m('MULTIPLY', g.m('DIVIDE', g.m('MAXIMUM', v_t, 0.05), freq(v_t)), 2.0)
    scale = g.m('MULTIPLY_ADD', kk, g.m('DIVIDE', g.m('SUBTRACT', Bm, IN['r_in']), g.m('MAXIMUM', r, 1.0)), 1.0)
    cyc_t = g.m('MULTIPLY_ADD', cyc_n, scale, g.m('DIVIDE', g.m('MULTIPLY', kk, G), step2))
    fq = g.attr('fq'); vl = g.m('MULTIPLY', g.v('LENGTH', g.attr('off', 'FLOAT_VECTOR')), fq)
    cyc_l = g.m('MULTIPLY', g.m('MULTIPLY', freq(vl), tc), 0.5)
    cyc = g.m('MULTIPLY_ADD', is_t, g.m('SUBTRACT', cyc_t, cyc_l), cyc_l)
    vel = g.m('MULTIPLY_ADD', is_t, g.m('SUBTRACT', v_t, vl), vl)
    gph = g.attr('g_ph')
    walk = g.m('MAXIMUM', is_t, g.m('GREATER_THAN', fq, 1e-6))
    pw = g.m('MULTIPLY_ADD', g.m('LESS_THAN', vel, V_SHORT), float(FG.NW),
             g.m('MINIMUM', g.m('FLOOR', g.m('MULTIPLY', g.m('FRACT', g.m('ADD', cyc, gph)), float(FG.NW))), FG.NW - 1.0))
    pi = g.m('ADD', g.m('MINIMUM', g.m('FLOOR', g.m('MULTIPLY', gph, float(FG.NI))), FG.NI - 1.0), 2.0 * FG.NW)
    # --- LOD by 35 mm-lens equivalent distance, limits shifted randomly per person
    jt = g.m('MULTIPLY_ADD', g.m('FRACT', g.m('MULTIPLY', gph, 53.7)), 0.24, 0.88)
    de = g.m('MULTIPLY', g.m('MULTIPLY', g.v('DISTANCE', pos, IN['Kamera c']), IN['Skala lensa']), jt)
    gt = [g.m('GREATER_THAN', de, d) for d in LOD_D]; lod = g.m('ADD', g.m('ADD', gt[0], gt[1]), gt[2])
    fv, fm = g.attr('fig_v'), g.attr('fig_m')
    var = g.m('MULTIPLY_ADD', g.m('GREATER_THAN', tc, g.attr('fig_t')), g.m('SUBTRACT', fm, fv), fv)

    def tabel(nilai, kunci):           # nilai[kunci] (value[key]) via Index Switch
        n = g.node('GeometryNodeIndexSwitch', data_type='FLOAT')
        while len(n.index_switch_items) < len(nilai): n.index_switch_items.new()
        g.put(n.inputs['Index'], kunci)
        for i, x in enumerate(nilai): n.inputs[i + 1].default_value = float(x)
        return n.outputs[0]
    ada0 = tabel(FG.LOD0, var); lod = g.m('MAXIMUM', lod, g.m('SUBTRACT', 1.0, ada0))          # variants without LOD0 start at LOD1
    awal = FG.mulai_indeks(); mul = tabel(awal[1], var)
    for l in (0, 2, 3):                # pick the LOD row
        eq = g.m('COMPARE', lod, float(l), 0.25); mul = g.m('MULTIPLY_ADD', eq, g.m('SUBTRACT', tabel(awal[l], var), mul), mul)
    lk = tabel(FG.LANGKAH_LOD, lod); n_jalan = g.m('DIVIDE', 2.0 * FG.NW, lk)
    ps = g.m('MULTIPLY_ADD', walk, g.m('SUBTRACT', g.m('FLOOR', g.m('DIVIDE', g.m('ADD', pw, 0.01), lk)), g.m('ADD', n_jalan, g.m('SUBTRACT', pi, 2.0 * FG.NW))),
             g.m('ADD', n_jalan, g.m('SUBTRACT', pi, 2.0 * FG.NW)))
    idx = g.m('ROUND', g.m('ADD', mul, ps))
    # --- rotation (those standing sway slowly by +-1 degree), scale, instance
    diam = g.m('SUBTRACT', 1.0, walk); ay = lambda w_, k: g.m('MULTIPLY', g.m('MULTIPLY', g.m('SINE', g.m('MULTIPLY_ADD', t, w_, g.m('MULTIPLY', gph, k))), 0.016), diam)
    rot = g.node('FunctionNodeEulerToRotation'); g.put(rot.inputs[0], g.xyz(ay(1.3, 91.0), ay(0.9, 57.0), yaw))
    s = g.m('MULTIPLY', g.m('DIVIDE', g.attr('f_scz'), g.m('MAXIMUM', hs, 1e-3)), g.m('DIVIDE', g.attr('fig_h'), FG.H_MODEL))
    sx = g.m('MULTIPLY', s, g.m('SQRT', g.m('MAXIMUM', g.attr('ws'), 0.5)))
    ci = g.node('GeometryNodeCollectionInfo', transform_space='ORIGINAL')
    g.put(ci.inputs['Collection'], IN['Figures']); ci.inputs['Separate Children'].default_value = True
    ci.inputs['Reset Children'].default_value = True
    iop = g.node('GeometryNodeInstanceOnPoints')
    g.put(iop.inputs['Points'], sp.outputs[0]); g.put(iop.inputs['Instance'], ci.outputs[0])
    iop.inputs['Pick Instance'].default_value = True
    g.put(iop.inputs['Instance Index'], idx); g.put(iop.inputs['Rotation'], rot.outputs[0])
    g.put(iop.inputs['Scale'], g.xyz(sx, g.m('MULTIPLY', sx, g.attr('cermin')), s))
    out = store(iop.outputs[0], 'id', pid, typ='INT')
    g.L.new(out, go.inputs[0])
    return ng


def _kurva(ob, mod, nama):
    """{input name: its animation curve or None}."""
    ids = {i.name: i.identifier for i in mod.node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT'}
    ad = ob.animation_data; F = era._fcurves(ad.action) if ad and ad.action else []
    return {k: next((fc for fc in F if 'properties.inputs' in fc.data_path and ids[k] in fc.data_path.replace(']', '.').replace('"', '.').split('.')), None) for k in nama}


def kunci_tengah(ob, mod, kam):
    """Inputs '... c': value at the whole frame, held over the whole shutter (CONSTANT key at f - 0.5). Without this the pose or LOD
    changes inside the shutter, Cycles no longer finds the instanced object, and with Persistent Data its motion
    is left over from an old frame (people see-through and smeared). kam: camera position and 35 / lens per frame (NF + 1, 4)."""
    f = np.arange(1, GB.NF + 2); sumber = _kurva(ob, mod, TENGAH); isi = {}
    for k in TENGAH:
        v = GB._inp(mod, k).value; isi[k + ' c'] = [np.array([sumber[k].evaluate(x) for x in f]) if sumber[k] else np.full(len(f), v)]
    isi['Skala lensa'] = [kam[:, 3]]; isi['Kamera c'] = [kam[:, i] for i in range(3)]
    for k, X in isi.items():
        sk = GB._inp(mod, k); sk.value = X[0][0] if len(X) == 1 else tuple(x[0] for x in X); sk.keyframe_insert('value', frame=0.5)
    ids = {i.name: i.identifier for i in mod.node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT'}
    for k, X in isi.items():
        for fc in [c for c in era._fcurves(ob.animation_data.action) if 'properties.inputs' in c.data_path and ids[k] in c.data_path.replace(']', '.').replace('"', '.').split('.')]:
            x = X[fc.array_index if len(X) > 1 else 0]; ada = np.concatenate([[True], np.abs(np.diff(x)) > 1e-7]); q = np.stack([f[ada] - 0.5, x[ada]], 1); n = len(q)
            fc.keyframe_points.add(n - len(fc.keyframe_points)); fc.keyframe_points.foreach_set('co', q.astype(np.float32).ravel())
            fc.keyframe_points.foreach_set('interpolation', np.zeros(n, np.int32)); fc.update()      # 0 = CONSTANT


def kunci_maju(ob, mod):
    """Key the 'd x' inputs of the tawaf cloud from the curve of input x: x(t + DELTA) - x(t), sampled every 3 frames."""
    fcs = _kurva(ob, mod, MAJU)
    for k, fc in fcs.items():
        if fc is None:
            continue
        sk = GB._inp(mod, 'd ' + k); dl = DELTA * GB.FPS; v = [(f, fc.evaluate(f + dl) - fc.evaluate(f)) for f in range(1, GB.NF + 1, 3)]
        for i, (f, x) in enumerate(v):
            if i in (0, len(v) - 1) or abs(x - v[i - 1][1]) > 1e-6 or abs(x - v[i + 1][1]) > 1e-6: GB._key(sk, f, x)
    print('[crowd] heading keys: ' + ', '.join(f'{k} {"present" if fc else "constant"}' for k, fc in fcs.items()), flush=True)


def build(scene):
    t0 = time.time()
    GB.build(scene)
    t1 = time.time()
    lib = FG.library(CACHE, log=lambda m: print(m, flush=True))
    mats = {m for ob in lib.objects if ob.type == 'MESH' for m in ob.data.materials if m is not None}
    for m in sorted(mats, key=lambda m: m.name):
        GB.bahan_pudar(m)
    ng = bpy.data.node_groups['crowd_gn']
    core = bpy.data.node_groups.get('crowd_gn_inti')
    if core is None:
        core = ng.copy(); core.name = 'crowd_gn_inti'
    look = bpy.data.objects['crowd_batas'].data
    B = np.array([v.co.x for v in look.vertices])
    wrap(ng, core, B)
    rng = np.random.default_rng(SEED)
    tot = np.zeros(FG.NV, int); kam = np.array([[*c[0], 35.0 / c[2]] for c in (camera.at((f - 1) / GB.FPS) for f in range(1, GB.NF + 2))], float)
    for ob in sorted(bpy.data.collections[NAME].objects, key=lambda o: o.name):
        mod = ob.modifiers.get('crowd_gn')
        if mod is None or mod.node_group is not ng:
            continue
        tot += point_attrs(ob, rng)
        GB._inp(mod, 'Figures').value = lib
        GB._inp(mod, 'Arah tawaf').value = (ob.name == 'crowd_tawaf')
        if ob.name == 'crowd_tawaf': kunci_maju(ob, mod)
        GB._set_interp(ob); kunci_tengah(ob, mod, kam)
    print(f'[crowd] detail figures: variants ' + ', '.join(f'{FG.NAMA[i]} {tot[i]}' for i in range(FG.NV)) +
          f'; wrapper {time.time() - t1:.1f} s, total {time.time() - t0:.1f} s', flush=True)
