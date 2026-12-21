"""Jamaah detail (tahap 4): solver kotak abu-abu PERSIS, tubuh kapsul diganti figur berpose dari detail/figures.py.

Urutan build:
    1. greybox.crowd.build(scene) apa adanya: awan titik, atribut, waktu lahir/mati, jumlah per bingkai = atlas, tawaf
       berlawanan jarum jam di luar Hijr, lajur, rintangan, kunci modifier (T dense, T free, W, jari-jari rintangan).
    2. Node group 'crowd_gn' disalin utuh menjadi 'crowd_gn_inti' (solver), lalu isi 'crowd_gn' diganti pembungkus.
       Antarmuka 'crowd_gn' tidak diubah (hanya ditambah input di belakang), jadi semua kunci modifier tetap berlaku.
    3. Atribut titik tambahan (generator acak sendiri, urutan acak greybox tidak tersentuh):
           fig_v   varian busana (figures.pilih_varian: dari kelas kain greybox, waktu lahir, mode),
           fig_h   tinggi badan (pria N(1,69; 0,075), wanita N(1,57; 0,07) m; BRIEF 8),
           col_var 0,001-0,999 pemilih warna per figur untuk bahan crowd_*/linen/wool (Attribute node tipe Instancer),
           g_ph    fase langkah / pilihan pose diam.

Pembungkus (per bingkai, tanpa Python):
    A = inti(titik)                          -> instance kapsul; dari sini diambil posisi (Instances to Points),
                                                 skala Z (= hs; ukuran tidak lagi berubah saat lahir/mati), yaw greybox
                                                 dan atribut 'tembus' (pudar muncul/hilang dan ujung lajur, lihat
                                                 greybox.crowd: Lensa, bahan_pudar),
    B = inti(titik, T dense/T free + DELTA)  -> hanya awan tawaf ('Arah tawaf'): posisi sedikit ke depan di lintasan
                                                 yang sama; arah jalan nyata = B - A (dicocokkan lewat pid dengan Sample
                                                 Nearest pada sumbu pid), jadi figur menghadap arah jalan juga saat
                                                 lintasan membelok di depan Hijr, Maqam, atau kamera rendah. Ka'bah
                                                 selalu di kiri figur tawaf (kecepatan sudut > 0 dari solver).
    langkah: frekuensi BRIEF 8 f(v) = 1,95 Hz x (1 - 0,33 s), s = clamp((1,2 - v) / 0,9) (0,33 m/s -> langkah 0,25 m);
             siklus = f/2 per detik. Tawaf: siklus_nom = f(v_padat)/2 x T dense + f(v_bebas)/2 x T free (waktu
             terlipat solver, jadi fase menyambung), v = om x r nominal. Solver mendorong jari-jari ke
             r_eff = r + k (B(theta) - r_in), k = maks(0, 1 - (r - r_in)/W), jadi jarak nyata per radian = r_eff:
             siklus = siklus_nom x (1 + k (B_rata - r_in)/r) + k G(theta) / (2 langkah), G = integral (B - B_rata)
             (deret Fourier 10 suku dari tabel batas). Turunannya = f/2 x r_eff/r: panjang langkah tetap, kaki tidak
             meluncur (kecuali jalan pintas rintangan). Lajur: v = |off| x fq.
             pose = floor(frac(siklus + g_ph) x NW) (+ NW bila v < V_SHORT: set langkah pendek); titik diam (lajur
             dengan fq = 0, galeri, pelataran berdiri) memakai salah satu dari NI pose diam (g_ph).
    LOD: titik lebih jauh dari LOD distance (60 m) dari kamera 'kamera' memakai mesh LOD1 (+-400-750 segitiga).
    Instance on Points (Pick Instance dari koleksi figures.LIB_NAME), rotasi hanya yaw, skala = (f_scz / hs) x fig_h / 1,70
    (f_scz / hs = 1 selama hidup; x sqrt(ws) mendatar), goyang naik-turun kapsul greybox dibuang (naik-turun panggul ada di pose).
    Atribut instance 'id' = pid: ID tetap untuk motion blur (instance lahir/mati tidak menggeser pasangan bingkai).
    Pudar: 'tembus' ikut dari titik inti ke instance figur (Instances to Points -> Instance on Points meneruskan atribut);
    semua bahan pustaka figur diberi greybox.crowd.bahan_pudar (Transparent BSDF dengan faktor atribut instancer
    'tembus'; tanpa atribut = buram), jadi figur dan bayangannya pudar masuk/keluar dengan ukuran penuh.
"""
import math, os, time
import numpy as np
import bpy
from lib import osm
from greybox import crowd as GB
from detail import figures as FG

NAME = GB.NAME
SEED = GB.SEED + 7                     # generator varian/tinggi/warna (terpisah dari urutan acak solver)
LOD_D = 60.0
DELTA = 0.04                           # langkah waktu terlipat untuk arah jalan tawaf (detik)
V_SHORT = 0.80                         # di bawah laju ini dipakai set langkah pendek (langkah <= 0,48 m)
CACHE = os.path.join(osm.ROOT, 'cache', 'bake', 'crowd')
EXTRA = [('Figures', 'NodeSocketCollection', None), ('Arah tawaf', 'NodeSocketBool', False),
         ('LOD distance', 'NodeSocketFloat', LOD_D)]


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
    """fig_v, fig_h, col_var, g_ph untuk satu awan titik greybox."""
    me = ob.data; n = len(me.vertices)
    cloth, tb, mode = _get(me, 'cloth'), _get(me, 'tb'), _get(me, 'mode')
    v = FG.pilih_varian(cloth, tb, mode, rng)
    _set(me, 'fig_v', v); _set(me, 'fig_h', FG.tinggi(v, rng))
    _set(me, 'col_var', 0.001 + 0.998 * rng.random(n)); _set(me, 'g_ph', rng.random(n))
    return np.bincount(v, minlength=FG.NV)


def _piecewise(g, t, tab):
    """Fungsi linear sepotong-sepotong tab [(t, v), ...] dari node matematika (sama dengan np.interp, ujung datar)."""
    out = float(tab[0][1])
    for (t0, v0), (t1, v1) in zip(tab[:-1], tab[1:]):
        if v1 == v0 or t1 <= t0:
            continue
        seg = g.m('MINIMUM', g.m('MAXIMUM', g.m('SUBTRACT', t, t0), 0.0), t1 - t0)
        out = g.m('MULTIPLY_ADD', seg, (v1 - v0) / (t1 - t0), out)
    return out


def _fourier_G(B, nh=10):
    """Koefisien deret G(theta) = integral (B - B_rata) dtheta: [(n, a_n, b_n)] dengan G = sum a_n sin + b_n cos."""
    B = np.asarray(B[:GB.NLOOK], float); th = np.arange(len(B)) * 2 * math.pi / len(B); d = B - B.mean()
    out = []
    for n in range(1, nh + 1):
        c = 2 * np.mean(d * np.cos(n * th)); s_ = 2 * np.mean(d * np.sin(n * th))
        out.append((n, c / n, -s_ / n))
    return float(B.mean()), out


def wrap(ng, core, B):
    """Ganti isi node group ng dengan pembungkus figur di sekitar salinan solver core (lihat docstring modul)."""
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
            if shift and s.name in ('T dense', 'T free'):
                g.put(s, g.m('ADD', IN[s.name], DELTA))
            else:
                g.L.new(IN[s.name], s)
        return n.outputs[0]

    def store(geo, name, val, typ='FLOAT', domain='INSTANCE'):
        st = g.node('GeometryNodeStoreNamedAttribute', data_type=typ, domain=domain)
        st.inputs['Name'].default_value = name
        g.put(st.inputs['Geometry'], geo); g.put(st.inputs['Value'], val)
        return st.outputs[0]

    # --- lintasan A: posisi, skala, yaw solver
    A = inti(False)
    A = store(A, 'f_scz', g.sep(g.node('GeometryNodeInputInstanceScale').outputs[0])[2])
    eul = g.node('FunctionNodeRotationToEuler'); g.put(eul.inputs[0], g.node('GeometryNodeInputInstanceRotation').outputs[0])
    A = store(A, 'f_yaw', g.sep(eul.outputs[0])[2])
    pa = g.node('GeometryNodeInstancesToPoints'); g.put(pa.inputs['Instances'], A)
    # --- lintasan B (hanya tawaf): posisi sedikit ke depan, dicocokkan lewat pid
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
    # --- waktu, goyang kapsul dibuang
    t = g.m('DIVIDE', g.m('SUBTRACT', g.node('GeometryNodeInputSceneTime').outputs['Frame'], 1.0), float(GB.FPS))
    hs, bob = g.attr('hs'), g.attr('bob')
    zb = g.m('MULTIPLY', bob, g.m('ABSOLUTE', g.m('SINE', g.m('MULTIPLY_ADD', t, 11.94, g.m('MULTIPLY', hs, 137.0)))))
    sp = g.node('GeometryNodeSetPosition'); g.put(sp.inputs['Geometry'], pa.outputs[0])
    g.put(sp.inputs['Offset'], g.xyz(0.0, 0.0, g.m('MULTIPLY', zb, -1.0)))
    # --- langkah dan pose
    def freq(v):                       # langkah per detik (BRIEF 8)
        s = g.c01(g.m('DIVIDE', g.m('SUBTRACT', 1.2, v), 0.9))
        return g.m('MULTIPLY', g.m('MULTIPLY_ADD', s, -0.33, 1.0), 1.95)
    r = g.attr('r'); om_d, om_f = g.attr('om_d'), g.attr('om_f')
    vd = g.m('MULTIPLY', om_d, r); vf = g.m('MULTIPLY', om_f, r)
    free = _piecewise(g, t, GB.FREE)
    cyc_n = g.m('MULTIPLY', g.m('MULTIPLY_ADD', freq(vd), IN['T dense'], g.m('MULTIPLY', freq(vf), IN['T free'])), 0.5)
    v_t = g.m('MULTIPLY_ADD', g.m('SUBTRACT', vf, vd), free, vd)
    Bm, coef = _fourier_G(B)
    theta = g.m('MULTIPLY_ADD', om_d, IN['T dense'], g.m('MULTIPLY_ADD', om_f, IN['T free'], g.attr('a0')))
    kk = g.m('MAXIMUM', g.m('SUBTRACT', 1.0, g.m('DIVIDE', g.m('SUBTRACT', r, IN['r_in']), IN['W'])), 0.0)
    G = 0.0
    for n, an, bn in coef:
        nt = g.m('MULTIPLY', theta, float(n))
        G = g.m('MULTIPLY_ADD', g.m('SINE', nt), an, g.m('MULTIPLY_ADD', g.m('COSINE', nt), bn, G))
    step2 = g.m('MULTIPLY', g.m('DIVIDE', g.m('MAXIMUM', v_t, 0.05), freq(v_t)), 2.0)
    scale = g.m('MULTIPLY_ADD', kk, g.m('DIVIDE', g.m('SUBTRACT', Bm, IN['r_in']), g.m('MAXIMUM', r, 1.0)), 1.0)
    cyc_t = g.m('MULTIPLY_ADD', cyc_n, scale, g.m('DIVIDE', g.m('MULTIPLY', kk, G), step2))
    fq = g.attr('fq'); vl = g.m('MULTIPLY', g.v('LENGTH', g.attr('off', 'FLOAT_VECTOR')), fq)
    cyc_l = g.m('MULTIPLY', g.m('MULTIPLY', freq(vl), t), 0.5)
    cyc = g.m('MULTIPLY_ADD', is_t, g.m('SUBTRACT', cyc_t, cyc_l), cyc_l)
    vel = g.m('MULTIPLY_ADD', is_t, g.m('SUBTRACT', v_t, vl), vl)
    gph = g.attr('g_ph')
    walk = g.m('MAXIMUM', is_t, g.m('GREATER_THAN', fq, 1e-6))
    pw = g.m('MULTIPLY_ADD', g.m('LESS_THAN', vel, V_SHORT), float(FG.NW),
             g.m('MINIMUM', g.m('FLOOR', g.m('MULTIPLY', g.m('FRACT', g.m('ADD', cyc, gph)), float(FG.NW))), FG.NW - 1.0))
    pi = g.m('ADD', g.m('MINIMUM', g.m('FLOOR', g.m('MULTIPLY', gph, float(FG.NI))), FG.NI - 1.0), 2.0 * FG.NW)
    pose = g.m('MULTIPLY_ADD', walk, g.m('SUBTRACT', pw, pi), pi)
    # --- LOD menurut jarak ke kamera
    co = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.put(co.inputs['Object'], IN['Camera'])
    lod = g.m('GREATER_THAN', g.v('DISTANCE', pos, co.outputs['Location']), IN['LOD distance'])
    idx = g.m('MULTIPLY_ADD', g.m('MULTIPLY_ADD', lod, float(FG.NV), g.attr('fig_v')), float(FG.NP), pose)
    # --- rotasi, skala, instance
    rot = g.node('FunctionNodeEulerToRotation'); g.put(rot.inputs[0], g.xyz(0.0, 0.0, yaw))
    s = g.m('MULTIPLY', g.m('DIVIDE', g.attr('f_scz'), g.m('MAXIMUM', hs, 1e-3)), g.m('DIVIDE', g.attr('fig_h'), FG.H_MODEL))
    sx = g.m('MULTIPLY', s, g.m('SQRT', g.m('MAXIMUM', g.attr('ws'), 0.5)))
    ci = g.node('GeometryNodeCollectionInfo', transform_space='ORIGINAL')
    g.put(ci.inputs['Collection'], IN['Figures']); ci.inputs['Separate Children'].default_value = True
    ci.inputs['Reset Children'].default_value = True
    iop = g.node('GeometryNodeInstanceOnPoints')
    g.put(iop.inputs['Points'], sp.outputs[0]); g.put(iop.inputs['Instance'], ci.outputs[0])
    iop.inputs['Pick Instance'].default_value = True
    g.put(iop.inputs['Instance Index'], idx); g.put(iop.inputs['Rotation'], rot.outputs[0])
    g.put(iop.inputs['Scale'], g.xyz(sx, sx, s))
    out = store(iop.outputs[0], 'id', pid, typ='INT')
    g.L.new(out, go.inputs[0])
    return ng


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
    tot = np.zeros(FG.NV, int)
    for ob in sorted(bpy.data.collections[NAME].objects, key=lambda o: o.name):
        mod = ob.modifiers.get('crowd_gn')
        if mod is None or mod.node_group is not ng:
            continue
        tot += point_attrs(ob, rng)
        GB._inp(mod, 'Figures').value = lib
        GB._inp(mod, 'Arah tawaf').value = (ob.name == 'crowd_tawaf')
    print(f'[crowd] figur detail: varian ' + ', '.join(f'{FG.VARIAN[i]["nama"]} {tot[i]}' for i in range(FG.NV)) +
          f'; pembungkus {time.time() - t1:.1f} dtk, total {time.time() - t0:.1f} dtk', flush=True)
