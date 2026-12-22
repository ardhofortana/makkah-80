"""Pembantu geometri modul detail early (tahap 4-5): penampung mesh (Acc), badan rumah berkisi dengan bukaan, loft
dinding (dinding halaman), lembar kisi ber-UV (dinding lengkung dan atap serambi), purwarupa instans dan node
Geometry Nodes penyebarnya, serta bahan.

Purwarupa tahap 4 (balok kurma, kendi, keranjang, bangku, tiang tambat, lampu minyak, ikat pelepah, tangga, kasau,
talang, naungan) dipakai rumah babak 1 dan perabot rumah physika: bentuk, nama, dan nomor urutnya bagian dari kunci
bake physika_fx, jadi TIDAK boleh berubah. Purwarupa tahap 5 (tiang, balok, dan kasau serambi, rumbai pelepah,
batu puncak, tikar, kolom dan lengkung marmer, isi atap) ditambahkan di ujung KINDS.

Semua mesh dibuat langsung dari daftar titik dan muka (tanpa operator), normal ke luar, setiap bagian cangkang
tertutup (penting untuk rumah physika). Satuan meter, koordinat adegan.
"""
import math, random
import numpy as np
import bpy
from lib import era
from lib.mats import M

TAU = 2 * math.pi

# ---------------------------------------------------------------------------------------------------- bahan

# bahan tambahan dari detail/materials.py (agen bahan); bila belum ada jatuh ke nama palet atau bahan lokal early_*
EXTRA = {'mudbrick': 'mud', 'dry_stone': 'stone_dark', 'palm_wood': 'wood', 'palm_frond': 'early_pelepah',
         'lime_plaster': 'plaster', 'rope': 'early_tali'}
LOCAL = {   # nama: (warna sRGB a, warna sRGB b, kekasaran, skala derau, kuat bump)
    'early_gelap':      ((0.030, 0.026, 0.022), (0.045, 0.038, 0.030), 1.0, 3.0, 0.1),    # bagian dalam rumah
    'early_tanah_liat': ((0.50, 0.30, 0.19), (0.62, 0.42, 0.28), 0.85, 6.0, 0.25),        # kendi, lampu
    'early_pelepah':    ((0.42, 0.34, 0.21), (0.60, 0.52, 0.36), 0.9, 14.0, 0.5),          # pelepah kurma kering
    'early_tali':       ((0.45, 0.37, 0.26), (0.58, 0.50, 0.37), 0.95, 30.0, 0.4),
    'early_kain':       ((0.62, 0.56, 0.47), (0.74, 0.69, 0.60), 0.95, 9.0, 0.15),         # kain tenda tak dicelup
}
_mcache = {}

def _local(name):
    ca, cb, rough, sc, bump = LOCAL[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
    lin = lambda c: (*(x ** 2.2 for x in c), 1.0)
    noi = nt.nodes.new('ShaderNodeTexNoise'); noi.inputs['Scale'].default_value = sc
    if 'Detail' in noi.inputs: noi.inputs['Detail'].default_value = 6.0
    tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], noi.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = lin(ca); ramp.color_ramp.elements[1].color = lin(cb)
    nt.links.new(noi.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.01
    nt.links.new(noi.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    m.diffuse_color = lin(ca)
    return m

def mat(name):
    """Bahan menurut nama: palet lib.mats, tambahan dari detail.materials (dijaga), atau lokal early_*."""
    m = _mcache.get(name)
    if m is not None and m.name in bpy.data.materials:
        return m
    m = None
    if name in EXTRA:
        try:
            from detail import materials as _final
            m = _final.F(name)
        except Exception:
            m = None
        if m is None:
            fb = EXTRA[name]
            m = _local(fb) if fb.startswith('early_') else M(fb)
    elif name in SPECIAL:
        m = _special(name)
    elif name.startswith('early_'):
        m = _local(name)
    else:
        m = M(name)
    _mcache[name] = m
    return m


# ---------------------------------------------------------------------------------------------------- bahan serambi
# Bahan tahap 5, dirangkai dengan pembantu node detail/materials.py (_T). Dinding lengkung tidak bisa memakai
# (u, v) = P . arah dinding dari materials.py: titik nol objek ada di tengah lingkar, jadi pola batu akan berulang di
# setiap ruas 0,3 m. Bahan 'early_ring_*' memakai resep yang sama dengan peta UV meter (u = busur, v = tinggi).

def _uv(t):
    return t.node('ShaderNodeUVMap').outputs['UV']

def _attr(t, name):
    return t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name=name).outputs['Factor']

def _helai(t, lin, u, v):
    """Helai pelepah menyusur v (m): (warna, tinggi m)."""
    n = t.noise(t.comb(t.mul(u, 62.0), t.mul(v, 1.7)), 1.0, detail=2, rough=0.55)
    f = n.outputs[0]; _, g, _ = t.sep(n.outputs[1])
    w = t.noise(t.comb(t.mul(u, 2.2), t.mul(v, 0.8)), 1.0, detail=2, rough=0.6).outputs[0]
    pel = t.white(t.comb(t.m('FLOOR', t.add(t.mul(u, 3.4), t.mul(w, 0.9))), t.m('FLOOR', t.add(t.mul(v, 0.7), g)))).outputs['Value']
    gap = t.ss(f, 0.40, 0.29)
    c = t.mix(t.add(t.mul(pel, 0.7), t.mul(g, 0.3)), lin((0.62, 0.52, 0.35)), lin((0.41, 0.35, 0.27)))
    c = t.cmul(c, t.mad(f, 0.5, 0.74))
    c = t.mix(gap, c, t.cmul(c, 0.28))
    return c, t.add(t.mul(f, 0.006), t.mul(gap, -0.008), t.mul(pel, 0.006))

def _sm_atap_lumpur(t, MT):
    """Atap lumpur di atas pelepah: olesan tangan, retak susut, jerami, tambalan (atribut 'tambal', warna 'tamwarna'),
    bagian aus yang memperlihatkan pelepah (atribut 'aus'). UV = (busur, melintang) m."""
    lin = MT.lin
    P = t.P(); u, v, _ = t.sep(_uv(t))
    n0 = t.noise(P, 0.30, detail=3, rough=0.6).outputs[0]
    n1n = t.noise(P, 1.5, detail=4, rough=0.62); n1 = n1n.outputs[0]
    n2 = t.noise(P, 6.5, detail=3, rough=0.6).outputs[0]
    nS = t.noise(P, 21.0, detail=1, rough=0.5).outputs[0]
    tm = t.ss(t.add(_attr(t, 'tambal'), t.mad(n1, 0.7, -0.35), t.mad(n2, 0.3, -0.15)), 0.44, 0.54)
    wm = t.ss(t.add(_attr(t, 'aus'), t.mad(n1, 0.7, -0.35), t.mad(n2, 0.5, -0.25)), 0.45, 0.56)
    pw = t.v('ADD', P, t.v('SCALE', t.v('SUBTRACT', n1n.outputs[1], 0.5), scale=0.35))
    vc = t.vor(pw, 3.1, 'DISTANCE_TO_EDGE').outputs['Distance']
    crack = t.mul(t.ss(vc, 0.030, 0.006), t.mul(t.ss(n0, 0.42, 0.62), t.ss(n2, 0.36, 0.52)))
    crack = t.mul(crack, t.m('SUBTRACT', 1.0, t.mul(tm, 0.8)))
    c = t.mix(t.ss(t.add(t.mul(n0, 0.7), t.mul(n1, 0.45)), 0.40, 0.78), lin((0.415, 0.325, 0.23)), lin((0.565, 0.465, 0.34)))
    c = t.cmul(c, t.mad(n2, 0.40, 0.80))
    straw = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', nS, 0.5)), 0.016, 0.005), t.ss(n2, 0.45, 0.6))
    c = t.mix(t.mul(straw, 0.7), c, lin((0.68, 0.58, 0.40)))
    pc = t.mix(_attr(t, 'tamwarna'), lin((0.345, 0.26, 0.18)), lin((0.62, 0.53, 0.40)))
    c = t.mix(t.mul(tm, 0.85), c, t.cmul(pc, t.mad(n2, 0.3, 0.85)))
    c = t.cmul(c, t.mad(crack, -0.38, 1.0))
    fc, fh = _helai(t, lin, u, v)
    c = t.mix(wm, c, fc)
    lip = t.mul(t.mul(wm, t.m('SUBTRACT', 1.0, wm)), 4.0)                     # bibir lumpur yang patah: gelap tipis
    c = t.cmul(c, t.mad(lip, -0.25, 1.0))
    h = t.add(t.mul(n1, 0.030), t.mul(n2, 0.010), t.mul(crack, -0.010), t.mul(tm, 0.014), t.mul(wm, -0.035), t.mul(t.mul(wm, fh), 1.5))
    t.out(c, 0.94, t.bump(h, 1.0), spec=0.35)

def _sm_anyam(t, MT):
    """Lapis pelepah di bawah lumpur (UV: helai melintang serambi)."""
    u, v, _ = t.sep(_uv(t)); c, h = _helai(t, MT.lin, u, v)
    t.out(c, 0.82, t.bump(h, 1.0), spec=0.4)

def _sm_tikar(t, MT):
    """Tikar anyaman pelepah: anyaman halus dan pita warna abstrak melintang (jingga bata, nila, cokelat tua)."""
    lin = MT.lin; u, v, _ = t.sep(_uv(t)); r = t.rnd()
    w = t.mul(t.m('SINE', t.mul(u, TAU / 0.03)), t.m('SINE', t.mul(v, TAU / 0.03)))
    n = t.noise(t.jit(t.P(), 9.0), 2.0, detail=3, rough=0.6).outputs[0]
    base = t.ramp(r, [(0.0, lin((0.60, 0.49, 0.33))), (0.35, lin((0.50, 0.40, 0.27))), (0.7, lin((0.65, 0.55, 0.39)))], 'CONSTANT')
    band = t.ramp(t.m('FRACT', t.mul(r, 7.3)), [(0.0, lin((0.42, 0.19, 0.13))), (0.4, lin((0.18, 0.20, 0.27))), (0.7, lin((0.26, 0.17, 0.11)))], 'CONSTANT')
    av = t.m('ABSOLUTE', v)
    p = t.m('FRACT', t.m('DIVIDE', av, t.mad(t.m('FRACT', t.mul(r, 3.7)), 0.25, 0.22)))
    k = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', p, 0.5)), 0.16, 0.13), t.ss(av, 0.35, 0.42))
    c = t.mix(t.mul(k, t.mad(n, 0.9, 0.05)), base, band)
    c = t.cmul(c, t.mad(n, 0.6, 0.62)); c = t.cmul(c, t.mad(w, 0.12, 0.94))
    t.out(c, 0.85, t.bump(t.mul(w, 0.002), 1.0), spec=0.35)

def _sm_jati(t, MT):
    """Jati al-Walid: cokelat hangat berserat, sebagian lapuk ('teak' bersama punya varian cat hijau untuk rawashin)."""
    lin = MT.lin; P = t.jit(t.P(), 11.0, island=True); q, al = t.fiber(P, 0.8, 26.0)
    f = t.noise(q, 1.0, detail=3, rough=0.6).outputs[0]; grain = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', f, 0.5)), 0.04, 0.0)
    n = t.noise(P, 1.3, detail=3, rough=0.6).outputs[0]
    c = t.mix(t.isl(), lin((0.38, 0.255, 0.155)), lin((0.48, 0.335, 0.21))); c = t.mix(t.mul(t.ss(n, 0.5, 0.75), 0.5), c, lin((0.46, 0.41, 0.34)))
    c = t.cmul(c, t.mad(f, 0.4, 0.8)); c = t.cmul(c, t.mad(grain, -0.25, 1.0))
    t.out(c, 0.65, t.bump(t.add(t.mul(grain, -0.0015), t.mul(f, 0.0015)), 1.0), spec=0.45)

def _sm_jati_atap(t, MT):
    """Papan jati penutup atap al-Walid: papan melintang serambi, tiap papan berbeda warna, lapuk perak sebagian."""
    lin = MT.lin; u, v, _ = t.sep(_uv(t)); P = t.P()
    bu = t.m('DIVIDE', u, 0.30); k = t.m('FLOOR', bu); fu = t.m('FRACT', bu)
    w1 = t.white(t.comb(k, 3.0)).outputs['Value']
    kv = t.m('FLOOR', t.add(t.m('DIVIDE', v, 1.9), t.mul(w1, 3.0)))
    w2 = t.white(t.comb(k, kv, 7.0)).outputs['Value']
    f = t.noise(t.comb(t.mul(u, 34.0), t.add(t.mul(v, 1.1), t.mul(w2, 40.0))), 1.0, detail=3, rough=0.6).outputs[0]
    nl = t.noise(P, 0.45, detail=3, rough=0.6).outputs[0]
    c = t.mix(w2, lin((0.355, 0.265, 0.18)), lin((0.43, 0.33, 0.23)))
    c = t.mix(t.mul(t.ss(t.add(nl, t.mul(w1, 0.12)), 0.36, 0.66), 0.8), c, t.cmul(lin((0.475, 0.43, 0.365)), t.mad(w2, 0.2, 0.88)))
    c = t.cmul(c, t.mad(f, 0.5, 0.75))
    joint = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', fu, 0.5)), 0.455, 0.485)
    endj = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.add(t.m('DIVIDE', v, 1.9), t.mul(w1, 3.0))), 0.5)), 0.492, 0.498)
    j = t.m('MAXIMUM', joint, endj)
    c = t.cmul(c, t.mad(j, -0.72, 1.0))
    t.out(c, t.mad(nl, 0.2, 0.62), t.bump(t.add(t.mul(f, 0.003), t.mul(j, -0.012), t.mul(w2, 0.006)), 1.0), spec=0.45)

def _tesera(t, MT, u, v, c, metal):
    """Permukaan mosaik: kubus kaca 1,6 cm dengan kemiringan sendiri-sendiri (kilau berbintik)."""
    q = t.comb(t.m('DIVIDE', u, 0.016), t.m('DIVIDE', v, 0.016))
    w = t.white(t.v('FLOOR', q)); r1, r2, r3 = t.sep(w.outputs['Color'])
    c = t.cmul(c, t.mad(r1, 0.5, 0.75))
    N = t.Nw()
    tilt = t.v('SCALE', t.v('SUBTRACT', w.outputs['Color'], 0.5), scale=0.22)
    nrm = t.v('NORMALIZE', t.v('ADD', N, tilt))
    t.out(c, t.mad(r2, 0.12, 0.30), nrm, metal=metal, spec=0.6)

MOS = dict(emas=(0.64, 0.50, 0.27), nila=(0.17, 0.23, 0.33), hijau=(0.24, 0.36, 0.28), putih=(0.70, 0.64, 0.50), bata=(0.46, 0.27, 0.19))

def _sm_mosaik(t, MT):
    """Bidang mosaik lengkung al-Walid: dasar emas, deret lingkaran bertaut dengan mawar delapan kelopak dan belah
    ketupat di sela-selanya. Hanya geometri; tidak ada huruf atau makhluk. UV = (mendatar, tinggi) m."""
    lin = MT.lin; u, v, _ = t.sep(_uv(t)); s = 0.40
    a = t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, s)), 0.5); b = t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, s)), 0.5)
    r = t.v('LENGTH', t.comb(a, b)); ang = t.m('ARCTAN2', b, a)
    petal = t.m('ABSOLUTE', t.m('COSINE', t.mul(ang, 4.0)))
    ring = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', r, 0.44)), 0.055, 0.040)
    ros = t.ss(r, t.mad(petal, 0.16, 0.15), t.mad(petal, 0.16, 0.12))
    mid = t.ss(r, 0.085, 0.07)
    dia = t.add(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('ABSOLUTE', a), 0.5)), t.m('ABSOLUTE', t.m('SUBTRACT', t.m('ABSOLUTE', b), 0.5)))
    dm = t.ss(dia, 0.17, 0.14)
    alt = t.m('MODULO', t.m('ABSOLUTE', t.add(t.m('FLOOR', t.m('DIVIDE', u, s)), t.m('FLOOR', t.m('DIVIDE', v, s)))), 2.0)
    n = t.noise(t.P(), 1.7, detail=2, rough=0.6).outputs[0]; emas = t.cmul(lin(MOS['emas']), t.mad(n, 0.5, 0.75))
    c = t.mix(t.mul(ring, 0.75), emas, lin(MOS['nila']))
    c = t.mix(t.mul(ros, 0.8), c, t.mix(alt, lin(MOS['hijau']), lin(MOS['nila'])))
    c = t.mix(t.mul(mid, 0.5), c, lin(MOS['putih'])); c = t.mix(t.mul(dm, 0.75), c, t.mix(alt, lin(MOS['bata']), lin(MOS['hijau'])))
    met = t.mul(t.m('SUBTRACT', 1.0, t.m('MAXIMUM', t.m('MAXIMUM', ring, ros), dm)), 0.5)
    _tesera(t, MT, u, v, c, met)

def _sm_mosaik_pita(t, MT):
    """Pita mosaik di tepi lengkung: belah ketupat hijau dan nila bergantian di dasar putih, bingkai emas.
    UV = (busur, 0 di tepi lubang .. 0,2 di tepi luar) m."""
    lin = MT.lin; u, v, _ = t.sep(_uv(t)); s = 0.16
    a = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, s)), 0.5)); b = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('DIVIDE', v, 0.20), 0.5))
    alt = t.m('MODULO', t.m('ABSOLUTE', t.m('FLOOR', t.m('DIVIDE', u, s))), 2.0)
    d = t.ss(t.add(a, b), 0.36, 0.32); fr = t.ss(b, 0.36, 0.39)
    c = t.mix(t.mul(d, 0.85), lin(MOS['putih']), t.mix(alt, lin(MOS['nila']), lin(MOS['hijau'])))
    c = t.mix(fr, c, t.cmul(lin(MOS['emas']), 0.8))
    _tesera(t, MT, u, v, c, t.mul(fr, 0.55))

def _sm_atap_rumah(t, MT):
    """Lumpur atap rumah (lembar tipis di atas atap): warna dasar per rumah, tambalan, jalur aliran air ke talang, bagian aus.
    Atribut 'tambal', 'tamwarna', 'aus' seperti atap serambi, 'rona' 0-1 = warna dasar rumah."""
    lin = MT.lin; P = t.P(); u, v, _ = t.sep(_uv(t)); ro = _attr(t, 'rona')
    n0 = t.noise(P, 0.45, detail=3, rough=0.6).outputs[0]; n1n = t.noise(P, 1.8, detail=4, rough=0.62); n1 = n1n.outputs[0]
    n2 = t.noise(P, 7.0, detail=3, rough=0.6).outputs[0]
    tm = t.ss(t.add(_attr(t, 'tambal'), t.mad(n1, 0.7, -0.35), t.mad(n2, 0.3, -0.15)), 0.42, 0.54)
    wm = t.ss(t.add(_attr(t, 'aus'), t.mad(n1, 0.8, -0.4), t.mad(n2, 0.5, -0.25)), 0.45, 0.58)
    base = t.ramp(ro, [(0.0, lin((0.40, 0.31, 0.22))), (0.35, lin((0.50, 0.41, 0.30))), (0.7, lin((0.555, 0.465, 0.345))), (1.0, lin((0.61, 0.53, 0.41)))])
    c = t.cmul(base, t.add(t.mul(n0, 0.55), t.mul(n1, 0.35), 0.54))
    pc = t.mix(_attr(t, 'tamwarna'), t.cmul(base, 0.50), t.cmul(base, 1.30)); c = t.mix(t.mul(tm, 0.85), c, pc)
    fc, fh = _helai(t, lin, u, v); c = t.mix(wm, c, t.cmul(fc, 0.8)); c = t.cmul(c, t.mad(n2, 0.34, 0.83))
    h = t.add(t.mul(n1, 0.03), t.mul(n2, 0.008), t.mul(tm, 0.015), t.mul(wm, -0.03), t.mul(wm, fh))
    t.out(c, 0.94, t.bump(h, 1.0), spec=0.35)

T_TUMBUH = (10.4, 12.4)       # dtk: isi atap rumah yang sudah tampak di babak 1 muncul bertahap sesudahnya

def _sm_atap_rumah_t(t, MT):
    """Sama, tetapi memudar masuk selama T_TUMBUH (transparan sebelumnya: atap babak 1 terlihat apa adanya)."""
    _sm_atap_rumah(t, MT); nt = t.nt; o = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); b = o.inputs['Surface'].links[0].from_socket
    k = nt.nodes.new('ShaderNodeValue'); k.label = 'pudar'
    for q, val in zip(T_TUMBUH, (0.0, 1.0)):
        k.outputs[0].default_value = val; k.outputs[0].keyframe_insert('default_value', frame=era.frame(q))
    mx = nt.nodes.new('ShaderNodeMixShader'); nt.links.new(k.outputs[0], mx.inputs[0])
    nt.links.new(nt.nodes.new('ShaderNodeBsdfTransparent').outputs[0], mx.inputs[1]); nt.links.new(b, mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs['Surface'])

def _sm_kain_jemur(t, MT):
    """Kain di atap (jemuran, naungan): wol dan linen tak dicelup, cokelat, nila pudar, merah bata pudar per lembar."""
    lin = MT.lin; P = t.jit(t.P(), 7.0, island=True); r = t.m('FRACT', t.add(t.mul(t.isl(), 1.0), t.mul(t.rnd(), 5.3)))
    c = t.ramp(r, [(0.0, lin((0.70, 0.65, 0.55))), (0.30, lin((0.56, 0.47, 0.35))), (0.48, lin((0.36, 0.27, 0.19))), (0.62, lin((0.47, 0.25, 0.18))),
                   (0.74, lin((0.24, 0.27, 0.34))), (0.84, lin((0.76, 0.72, 0.64)))], 'CONSTANT')
    n = t.noise(P, 2.5, detail=3, rough=0.6).outputs[0]; c = t.cmul(c, t.mad(n, 0.5, 0.74))
    t.out(c, 0.93, t.bump(t.mul(n, 0.03), 1.0), spec=0.3, sheen=0.3)

def _sm_pelepah_tua(t, MT):
    """Pelepah kering lama (kisi parapet): cokelat kelabu, beda rona per helai."""
    lin = MT.lin; P = t.P(); n = t.noise(P, 9.0, detail=2, rough=0.6).outputs[0]
    c = t.ramp(t.isl(), [(0.0, lin((0.36, 0.30, 0.22))), (0.5, lin((0.46, 0.39, 0.28))), (1.0, lin((0.54, 0.47, 0.35)))])
    t.out(t.cmul(c, t.mad(n, 0.4, 0.8)), 0.85, t.bump(t.mul(n, 0.004), 1.0), spec=0.35)

def _sm_kurma(t, MT):
    """Hamparan kurma yang dijemur di atas tikar."""
    lin = MT.lin; q = t.vor(t.P(), 26.0); _, g, _ = t.sep(q.outputs['Color'])
    t.out(t.mix(g, lin((0.20, 0.09, 0.05)), lin((0.45, 0.24, 0.11))), 0.5, t.bump(t.mul(q.outputs['Distance'], -0.5), 0.03), spec=0.5)

def _sm_batu(t, MT):
    """Batu lepas setempat: abu-abu kecokelatan per batu, bopeng, debu pasir di sisi atas."""
    lin = MT.lin; P = t.jit(t.P(), 9.0, island=True); _, _, nz = t.sep(t.Nw())
    n = t.noise(P, 5.0, detail=4, rough=0.65).outputs[0]; r = t.m('FRACT', t.add(t.isl(), t.mul(t.rnd(), 3.1)))
    c = t.ramp(r, [(0.0, lin((0.33, 0.31, 0.28))), (0.3, lin((0.40, 0.36, 0.30))), (0.6, lin((0.27, 0.26, 0.245))), (0.8, lin((0.46, 0.385, 0.29)))], 'CONSTANT')
    c = t.cmul(c, t.mad(n, 0.7, 0.65)); c = t.mix(t.mul(t.ss(nz, 0.3, 0.9), t.mad(n, 0.6, 0.25)), c, lin((0.52, 0.44, 0.33)))
    t.out(c, 0.92, t.bump(t.mul(n, 0.02), 1.0), spec=0.4)

def _sm_kolom(t, MT):
    """Batang kolom pakai ulang: marmer putih, kelabu, atau granit merah pudar per kolom, berurat."""
    lin = MT.lin; P = t.jit(t.P(), 17.0)
    n = t.noise(P, 1.3, detail=4, rough=0.55, dist=1.6); a = n.outputs[0]; _, g, _ = t.sep(n.outputs[1])
    vein = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', a, 0.5)), 0.03, 0.004)
    base = t.ramp(t.rnd(), [(0.0, lin((0.84, 0.83, 0.80))), (0.55, lin((0.68, 0.68, 0.67))), (0.85, lin((0.62, 0.53, 0.48)))], 'CONSTANT')
    c = t.cmul(base, t.mad(g, 0.16, 0.92)); c = t.mix(t.mul(vein, 0.5), c, t.cmul(c, 0.62))
    gf = t.ground_fac(t.P(), 0.7, g); c = t.mix(t.mul(gf, 0.4), c, t.cmul(c, lin((0.80, 0.72, 0.62))))
    t.out(c, t.mad(g, 0.16, 0.24), None, spec=0.5)

SPECIAL = {
    'early_ring_batu': lambda t, MT: MT.m_stone_dark(t), 'early_ring_lumpur': lambda t, MT: MT.m_mud(t),
    'early_ring_kuning': lambda t, MT: MT.m_stone_yellow(t),
    'early_ring_plester': lambda t, MT: MT._mud(t, 0.45, (0.47, 0.40, 0.31), (0.40, 0.34, 0.265)),
    'early_atap_lumpur': _sm_atap_lumpur, 'early_anyam': _sm_anyam, 'early_tikar': _sm_tikar,
    'early_jati': _sm_jati, 'early_jati_atap': _sm_jati_atap, 'early_mosaik': _sm_mosaik, 'early_mosaik_pita': _sm_mosaik_pita, 'early_kolom': _sm_kolom, 'early_batu': _sm_batu,
    'early_atap_rumah': _sm_atap_rumah, 'early_atap_rumah_t': _sm_atap_rumah_t, 'early_kain_jemur': _sm_kain_jemur, 'early_kurma': _sm_kurma, 'early_pelepah_tua': _sm_pelepah_tua}

def _special(name):
    from detail import materials as MT

    class TU(MT._T):
        """_T dengan koordinat dinding dari peta UV meter (digeser acak per objek)."""
        def wall_uv(self, P, N=None):
            r = self.rnd()
            return self.v('ADD', _uv(self), self.comb(self.mul(r, 61.0), 0.0, 0.0))

    m = bpy.data.materials.new(name)
    if hasattr(m, 'use_nodes') and not m.use_nodes:
        m.use_nodes = True
    SPECIAL[name](TU(m), MT)
    m.diffuse_color = (*{'early_ring_batu': (0.05, 0.045, 0.04), 'early_mosaik': (0.4, 0.27, 0.06), 'early_kolom': (0.7, 0.7, 0.68)}
                       .get(name, (0.18, 0.12, 0.07)), 1.0)
    return m


# ---------------------------------------------------------------------------------------------------- penampung mesh

def rot_mat(rx, ry, rz):
    """Matriks rotasi Euler XYZ Blender (R = Rz Ry Rx)."""
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


class Part:
    """Kumpulan titik dan muka (dengan nama bahan dan tanda halus per muka)."""

    def __init__(self):
        self.V, self.F, self.FM, self.FS = [], [], [], []

    def v(self, p):
        self.V.append((float(p[0]), float(p[1]), float(p[2]))); return len(self.V) - 1

    def f(self, idx, m, smooth=False):
        self.F.append(tuple(idx)); self.FM.append(m); self.FS.append(smooth)

    def add(self, V, F, m, smooth=False):
        b = len(self.V)
        self.V += [(float(p[0]), float(p[1]), float(p[2])) for p in V]
        ms = m if isinstance(m, (list, tuple)) else [m] * len(F)
        for f, mm in zip(F, ms):
            self.F.append(tuple(b + i for i in f)); self.FM.append(mm); self.FS.append(smooth)
        return self

    def put(self, part, pos, rot=(0, 0, 0), scl=(1, 1, 1)):
        """Salin bagian lain dengan transformasi yang sama dengan instans GN (T * R * S)."""
        V = np.asarray(part.V) * np.asarray(scl, float)
        V = V @ rot_mat(*rot).T + np.asarray(pos, float)
        b = len(self.V)
        self.V += [tuple(map(float, p)) for p in V]
        for f, mm, sm in zip(part.F, part.FM, part.FS):
            self.F.append(tuple(b + i for i in f)); self.FM.append(mm); self.FS.append(sm)


class Acc(Part):
    """Penampung satu objek: mesh + titik instans (dirender lewat modifier GN 'early_sebar')."""

    def __init__(self):
        super().__init__()
        self.IP = []     # (x, y, z, jenis, rx, ry, rz, sx, sy, sz)
        self.UVB = []    # blok muka segi empat ber-UV sendiri: (muka pertama, larik F x 4 x 2)
        self.AT = {}     # atribut titik: nama -> [(titik pertama, larik nilai)]

    def sheet(self, P, m, uv=None, smooth=True, attrs=None):
        """Lembar kisi P[i, j] (I x J x 3); i menyusur dinding berlawanan jarum jam, j menyusur profil (muka luar naik,
        puncak ke dalam, muka dalam turun), jadi normal selalu ke luar. m: nama bahan atau daftar per kolom j.
        uv: I x J x 2 (meter). attrs: nama -> I x J (atribut titik)."""
        P = np.asarray(P, float); I, J = P.shape[:2]
        b = len(self.V); f0 = len(self.F)
        self.V += list(map(tuple, P.reshape(-1, 3).tolist()))
        i, j = np.meshgrid(np.arange(I - 1), np.arange(J - 1), indexing='ij'); i = i.ravel(); j = j.ravel()
        idx = np.stack([i * J + j, (i + 1) * J + j, (i + 1) * J + j + 1, i * J + j + 1], 1) + b
        self.F += list(map(tuple, idx.tolist()))
        ms = m if isinstance(m, (list, tuple)) else [m] * (J - 1)
        self.FM += [ms[k] for k in j.tolist()]; self.FS += [smooth] * len(j)
        if uv is not None:
            U = np.asarray(uv, float).reshape(-1, 2)
            self.UVB.append((f0, U[idx - b]))
        for k, a in (attrs or {}).items():
            self.AT.setdefault(k, []).append((b, np.asarray(a, float).ravel()))

    def inst(self, kind, pos, rot=(0, 0, 0), scl=(1, 1, 1)):
        self.IP.append((pos[0], pos[1], pos[2], kind, *rot, *scl))

    def to_object(self, name, coll, origin=None, mulai=None):
        """Buat objek; asal di (tengah x, tengah y, z terendah) titik mesh kecuali origin diberikan.
        mulai: frame mulai tumbuh per instans (0,5 dtk, di tempatnya); None = instans tetap."""
        V = np.asarray(self.V, float).reshape(-1, 3)
        IP = np.asarray(self.IP, float).reshape(-1, 10)
        if origin is None:
            A = V if len(V) else IP[:, :3]
            origin = ((A[:, 0].min() + A[:, 0].max()) / 2, (A[:, 1].min() + A[:, 1].max()) / 2, A[:, 2].min())
        org = np.asarray(origin, float)
        nF = len(self.F)
        tot = np.fromiter((len(f) for f in self.F), np.int32, nF)
        start = np.zeros(nF, np.int32)
        if nF:
            start[1:] = np.cumsum(tot)[:-1]
        loops = np.fromiter((i for f in self.F for i in f), np.int32, int(tot.sum()))
        me = bpy.data.meshes.new(name)
        nP = len(IP)
        allv = np.concatenate([V - org, IP[:, :3] - org]) if nP else V - org
        me.vertices.add(len(allv)); me.vertices.foreach_set('co', allv.astype(np.float32).ravel())
        me.loops.add(len(loops)); me.loops.foreach_set('vertex_index', loops)
        me.polygons.add(nF); me.polygons.foreach_set('loop_start', start)
        names = []
        for m in self.FM:
            if m not in names:
                names.append(m)
        for n in names:
            me.materials.append(mat(n))
        lut = {n: i for i, n in enumerate(names)}
        me.polygons.foreach_set('material_index', np.fromiter((lut[m] for m in self.FM), np.int32, nF))
        me.polygons.foreach_set('use_smooth', np.asarray(self.FS, bool))
        if nF:
            uv = _box_uv(V, loops, start, tot)
            for f0, U in self.UVB:
                a = start[f0]; uv[a:a + 4 * len(U)] = U.reshape(-1, 2)
            ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', uv.astype(np.float32).ravel())
        me.update(calc_edges=True)
        me.validate(verbose=False)
        for k, blocks in self.AT.items():
            val = np.zeros(len(V) + nP, np.float32)
            for b, a in blocks:
                val[b:b + len(a)] = a
            me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', val)
        if nP:
            nv = len(V)
            a = me.attributes.new('early_inst', 'BOOLEAN', 'POINT')
            a.data.foreach_set('value', np.concatenate([np.zeros(nv, bool), np.ones(nP, bool)]))
            a = me.attributes.new('inst_id', 'INT', 'POINT')
            a.data.foreach_set('value', np.concatenate([np.full(nv, -1), IP[:, 3]]).astype(np.int32))
            for key, sl, fill in (('inst_rot', slice(4, 7), 0.0), ('inst_scl', slice(7, 10), 1.0)):
                a = me.attributes.new(key, 'FLOAT_VECTOR', 'POINT')
                a.data.foreach_set('vector', np.concatenate([np.full((nv, 3), fill), IP[:, sl]]).astype(np.float32).ravel())
        ob = bpy.data.objects.new(name, me); ob.location = tuple(org)
        coll.objects.link(ob)
        if nP:
            md = ob.modifiers.new('sebar', 'NODES'); md.node_group = PROTO['group' if mulai is None else 'group_tumbuh']
            if mulai is not None:
                me.attributes.new('mulai', 'FLOAT', 'POINT').data.foreach_set('value', np.concatenate([np.zeros(len(V)), mulai]).astype(np.float32))
        return ob


def _box_uv(V, loops, start, tot):
    """UV metrik proyeksi kotak per muka: muka datar -> (x, y), muka tegak -> (jarak mendatar, z)."""
    nF = len(start)
    fi = np.repeat(np.arange(nF), tot)
    nxt = np.arange(len(loops)) + 1
    last = start + tot - 1
    nxt[last] = start
    P = V[loops]; Pn = V[loops[nxt]]
    cr = np.stack([(P[:, 1] - Pn[:, 1]) * (P[:, 2] + Pn[:, 2]), (P[:, 2] - Pn[:, 2]) * (P[:, 0] + Pn[:, 0]),
                   (P[:, 0] - Pn[:, 0]) * (P[:, 1] + Pn[:, 1])], 1)
    N = np.zeros((nF, 3)); np.add.at(N, fi, cr)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    Nl = N[fi]
    flat = np.abs(Nl[:, 2]) > 0.6
    t = np.stack([-Nl[:, 1], Nl[:, 0]], 1); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    u = np.where(flat, P[:, 0], P[:, 0] * t[:, 0] + P[:, 1] * t[:, 1])
    v = np.where(flat, P[:, 1], P[:, 2])
    return np.stack([u, v], 1)


# ---------------------------------------------------------------------------------------------------- bentuk dasar

def box(part, c, ax, ay, az, hx, hy, hz, m, smooth=False):
    """Kotak tertutup berpusat c, sumbu satuan ax, ay, az (setengah ukuran hx, hy, hz)."""
    c, ax, ay, az = (np.asarray(x, float) for x in (c, ax, ay, az))
    if np.dot(np.cross(ax, ay), az) < 0:
        ay = -ay
    V = [c + ax * hx * (2 * (i & 1) - 1) + ay * hy * (2 * ((i >> 1) & 1) - 1) + az * hz * (2 * ((i >> 2) & 1) - 1) for i in range(8)]
    F = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    part.add(V, F, m, smooth)

def tube(part, p0, axis, xs, rs, n, m, smooth=True, phase=0.0, wob=None):
    """Silinder tertutup sepanjang axis: cincin di jarak xs dengan jari-jari rs (n sisi)."""
    p0 = np.asarray(p0, float); ax = np.asarray(axis, float); ax /= np.linalg.norm(ax)
    hint = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(hint, ax); u /= np.linalg.norm(u); w = np.cross(ax, u)
    b = len(part.V); V = []
    for i, (x, r) in enumerate(zip(xs, rs)):
        for k in range(n):
            a = phase + TAU * k / n
            rr = r * (1 + (wob[i][k] if wob is not None else 0.0))
            V.append(p0 + ax * x + (u * math.cos(a) + w * math.sin(a)) * rr)
    F = []
    for i in range(len(xs) - 1):
        for k in range(n):
            kn = (k + 1) % n
            F.append((i * n + k, i * n + kn, (i + 1) * n + kn, (i + 1) * n + k))
    F.append(tuple(reversed(range(n))))
    j = (len(xs) - 1) * n; F.append(tuple(j + k for k in range(n)))
    part.add(V, F, m, smooth)
    # tutup ujung datar: tandai tidak halus supaya tidak berbayang aneh
    part.FS[-1] = False; part.FS[-2] = False

def lathe(part, prof, n, m, smooth=True, c=(0, 0, 0)):
    """Benda putar sumbu Z dari profil [(r, z)] (r > 0), tutup bawah dan atas."""
    c = np.asarray(c, float)
    V = [c + np.array([r * math.cos(TAU * k / n), r * math.sin(TAU * k / n), z]) for r, z in prof for k in range(n)]
    F = []
    for i in range(len(prof) - 1):
        for k in range(n):
            kn = (k + 1) % n
            F.append((i * n + k, i * n + kn, (i + 1) * n + kn, (i + 1) * n + k))
    F.append(tuple(reversed(range(n))))
    j = (len(prof) - 1) * n; F.append(tuple(j + k for k in range(n)))
    part.add(V, F, m, smooth)
    part.FS[-1] = False; part.FS[-2] = False

def prism(part, poly, z0, z1, m):
    """Prisma tertutup dari poligon XY cembung (arah bebas)."""
    a = 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))
    if a < 0:
        poly = poly[::-1]
    k = len(poly)
    V = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
    F = [tuple(reversed(range(k))), tuple(k + i for i in range(k))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    part.add(V, F, m)


# ---------------------------------------------------------------------------------------------------- badan rumah

def _smooth_noise(rng, amp):
    p = [rng.uniform(0, TAU) for _ in range(4)]
    def f(s, z):
        return amp * (0.55 * math.sin(1.3 * s + p[0] + 0.8 * z) + 0.3 * math.sin(3.7 * s + p[1] - 2.1 * z)
                      + 0.15 * math.sin(7.9 * s + p[2] + 4.3 * z))
    return f

def frame(corners):
    """Data sisi poligon cembung CCW: titik Q, arah d, normal luar n, panjang L."""
    Q = [np.asarray(c, float) for c in corners]
    D, N, Ls = [], [], []
    for i in range(len(Q)):
        e = Q[(i + 1) % len(Q)] - Q[i]; L = float(np.hypot(*e)); d = e / max(L, 1e-9)
        D.append(d); N.append(np.array([d[1], -d[0]])); Ls.append(L)
    return Q, D, N, Ls

def corner_t(corners, rc):
    """Jarak singgung lengkung sudut tiap pojok (dipakai juga untuk menaruh bukaan di bagian lurus)."""
    Q, D, N, Ls = frame(corners)
    T = []
    for i in range(len(Q)):
        din, dout = D[i - 1], D[i]
        th = math.acos(float(np.clip(np.dot(-din, dout), -1, 1)))
        t = rc / math.tan(th / 2)
        T.append(min(t, 0.3 * Ls[i - 1], 0.3 * Ls[i]))
    return T

def house_body(acc, corners, z0, z_top, S):
    """Badan rumah tertutup: dinding berkisi (miring ke dalam, sudut membulat, tidak rata), bukaan berceruk,
    parapet dengan atap datar di dalamnya (atau tutup datar bila par_h = 0), tutup bawah.

    corners: 4 titik CCW. S: rc, nseg, sub (jarak kolom maks, 0 = tanpa), sub_z, jit, bat, par_h, par_t, mat,
    mat_roof, mat_cap, plinth (z, bahan) atau None, erode (z tanah) atau None, mat_erode, openings, round_top,
    dips [(s0, s1, dz)], seed. Bukaan: dict(e, a0, a1, zb, zt, kind, depths [(kedalaman, bahan)], back).
    Mengembalikan info sisi, fungsi titik dinding, z atap, cincin dalam atap (2D)."""
    rng = random.Random(S['seed'])
    Q, D, NR, LEN = frame(corners)
    T = corner_t(corners, S['rc'])
    nseg = S['nseg']; ops = S.get('openings', [])
    ARC = []
    for i in range(4):
        din, dout = D[i - 1], D[i]
        th = math.acos(float(np.clip(np.dot(-din, dout), -1, 1)))
        rc = T[i] * math.tan(th / 2)
        bis = -din + dout; bis /= np.linalg.norm(bis)
        ARC.append((Q[i] + bis * (rc / math.sin(th / 2)), rc))
    cols = []
    for i in range(4):
        C, rc = ARC[i]
        T1 = Q[i] - D[i - 1] * T[i]; T2 = Q[i] + D[i] * T[i]
        a1 = math.atan2(T1[1] - C[1], T1[0] - C[0]); a2 = math.atan2(T2[1] - C[1], T2[0] - C[0])
        while a2 <= a1:
            a2 += TAU
        for k in range(1, nseg):
            a = a1 + (a2 - a1) * k / nseg; nn = np.array([math.cos(a), math.sin(a)])
            cols.append(dict(p=C + rc * nn, n=nn, e=-1, a=0.0, arc=i))
        A0, A1 = T[i], LEN[i] - T[(i + 1) % 4]
        req = sorted({A0, A1} | {o['a0'] for o in ops if o['e'] == i} | {o['a1'] for o in ops if o['e'] == i})
        av = []
        for x0, x1 in zip(req[:-1], req[1:]):
            av.append(x0)
            inside = any(o['e'] == i and o['a0'] - 1e-6 <= x0 and x1 <= o['a1'] + 1e-6 for o in ops)
            if S['sub'] > 0 and not inside and x1 - x0 > S['sub']:
                k = int(math.ceil((x1 - x0) / S['sub']))
                av += [x0 + (x1 - x0) * q / k for q in range(1, k)]
        av.append(req[-1])
        for a in av:
            arc = i if abs(a - A0) < 1e-9 else ((i + 1) % 4 if abs(a - A1) < 1e-9 else -1)
            cols.append(dict(p=Q[i] + D[i] * a, n=NR[i], e=i, a=a, arc=arc))
    Cn = len(cols)
    s = [0.0]
    for j in range(1, Cn):
        s.append(s[-1] + float(np.hypot(*(cols[j]['p'] - cols[j - 1]['p']))))
    # baris
    req = sorted({z0, z_top} | {o['zb'] for o in ops} | {o['zt'] for o in ops})
    opt = []
    if S.get('plinth'):
        opt += [S['plinth'][0], S['plinth'][0] + 0.03]
    if S.get('erode') is not None:
        opt += [S['erode'] + 0.02, S['erode'] + 0.32]
    if S.get('round_top'):
        opt += [z_top - 0.07]
    if S.get('par_h', 0) > 0:
        opt += [z_top - S['par_h']]                 # batas parapet (bahan puncak)
    zs = list(req)
    for z in opt:
        if z0 < z < z_top and all(abs(z - q) > 0.05 for q in zs):
            zs.append(z)
    zs.sort()
    if S['sub_z'] > 0:
        out = [zs[0]]
        for z in zs[1:]:
            g = z - out[-1]
            if g > S['sub_z']:
                k = int(math.ceil(g / S['sub_z'])); out += [out[-1] + g * q / k for q in range(1, k)]
            out.append(z)
        zs = out
    R = len(zs)
    H = max(z_top - z0, 0.5)
    noise = _smooth_noise(rng, S['jit'])
    dzt = [0.0] * Cn
    for s0, s1, dz in S.get('dips', []):
        for j in range(Cn):
            if s0 <= s[j] <= s1:
                w = math.sin(math.pi * (s[j] - s0) / max(s1 - s0, 1e-6))
                dzt[j] = min(dzt[j], dz * w)
    # parapet tidak sama tinggi per sisi dan dinding sedikit condong per sisi (lengkung sudut: rata-rata dua sisi)
    edz = S.get('edge_dz', (0.0,) * 4); elean = S.get('edge_lean', (0.0,) * 4)
    def per_edge(vals, c):
        return vals[c['e']] if c['e'] >= 0 else 0.5 * (vals[c['arc'] - 1] + vals[c['arc']])
    for j, c in enumerate(cols):
        dzt[j] += per_edge(edz, c)
    lean = [per_edge(elean, c) for c in cols]
    def off_b(z):
        return -S['bat'] * (z - z0)               # bat: kemiringan per meter tinggi
    def extra(z):
        e = 0.0
        if S.get('erode') is not None and z < S['erode'] + 0.3:
            e -= 0.05
        if S.get('plinth') and z <= S['plinth'][0] + 1e-6:
            e += 0.03
        return e
    vid = np.zeros((R, Cn), int)
    top_band = z_top - 0.075
    for k, z in enumerate(zs):
        ex = extra(z)
        for j, c in enumerate(cols):
            o = off_b(z) + ex + noise(s[j], z) + lean[j] * (z - z0) / H
            zz = z
            if z >= top_band and k > 0:
                zz = z + dzt[j]
                if k == R - 1 and S.get('round_top'):
                    o -= 0.035
            P = c['p'] + c['n'] * o
            vid[k, j] = acc.v((P[0], P[1], zz))
    # kisi dan lubang
    hole = np.zeros((R - 1, Cn), bool); oidx = []
    for o in ops:
        j0 = next(j for j, c in enumerate(cols) if c['e'] == o['e'] and abs(c['a'] - o['a0']) < 1e-9)
        j1 = next(j for j, c in enumerate(cols) if c['e'] == o['e'] and abs(c['a'] - o['a1']) < 1e-9)
        k0 = zs.index(o['zb']); k1 = zs.index(o['zt'])
        hole[k0:k1, j0:j1] = True; oidx.append((j0, j1, k0, k1))
    zr = z_top - S.get('par_h', 0)
    def wmat(zm):
        if S.get('plinth') and zm < S['plinth'][0]:
            return S['plinth'][1]
        if S.get('erode') is not None and zm < S['erode'] + 0.3 and S.get('mat_erode'):
            return S['mat_erode']
        if S.get('mat_cap') and zm > zr - 0.02 and S.get('par_h', 0) > 0:
            return S['mat_cap']
        return S['mat']
    for k in range(R - 1):
        mk = wmat((zs[k] + zs[k + 1]) / 2)
        for j in range(Cn):
            if hole[k, j]:
                continue
            jn = (j + 1) % Cn
            acc.f((vid[k, j], vid[k, jn], vid[k + 1, jn], vid[k + 1, j]), mk)
    for o, (j0, j1, k0, k1) in zip(ops, oidx):
        loop = [vid[k0, j] for j in range(j0, j1 + 1)] + [vid[k, j1] for k in range(k0 + 1, k1 + 1)]
        loop += [vid[k1, j] for j in range(j1 - 1, j0 - 1, -1)] + [vid[k, j0] for k in range(k1 - 1, k0, -1)]
        n3 = np.array([NR[o['e']][0], NR[o['e']][1], 0.0])
        base = [np.asarray(acc.V[v]) for v in loop]
        prev = loop; nl = len(loop)
        for dep, mm in o['depths']:
            ring = [acc.v(p - n3 * dep) for p in base]
            for q in range(nl):
                acc.f((prev[q], prev[(q + 1) % nl], ring[(q + 1) % nl], ring[q]), mm)
            prev = ring
        acc.f(tuple(prev), o['back'])
    # parapet, atap, tutup bawah
    top = vid[R - 1]
    inner = []
    if S.get('par_h', 0) > 0:
        pt = S['par_t']; it, ib = [], []
        for j, c in enumerate(cols):
            Po = np.asarray(acc.V[top[j]])
            dep = pt
            if c['arc'] >= 0:                  # lengkung sudut: jari-jari dalam tidak boleh negatif (lipatan)
                r_out = float(np.dot(Po[:2] - ARC[c['arc']][0], c['n']))
                dep = r_out - max(r_out - pt, 0.03)
            Pi = Po[:2] - c['n'] * dep
            it.append(acc.v((Pi[0], Pi[1], Po[2]))); ib.append(acc.v((Pi[0], Pi[1], zr))); inner.append(Pi)
        mc = S.get('mat_cap') or S['mat']
        for j in range(Cn):
            jn = (j + 1) % Cn
            acc.f((top[j], top[jn], it[jn], it[j]), mc)
            acc.f((it[j], it[jn], ib[jn], ib[j]), S['mat'])
        cx = sum(p[0] for p in inner) / Cn; cy = sum(p[1] for p in inner) / Cn
        ci = acc.v((cx, cy, zr + 0.03))
        for j in range(Cn):
            acc.f((ib[j], ib[(j + 1) % Cn], ci), S['mat_roof'])
    else:
        P = [np.asarray(acc.V[v]) for v in top]
        cx = sum(p[0] for p in P) / Cn; cy = sum(p[1] for p in P) / Cn
        ci = acc.v((cx, cy, z_top + 0.02))
        for j in range(Cn):
            acc.f((top[j], top[(j + 1) % Cn], ci), S['mat_roof'])
        inner = [p[:2] for p in P]
    cx = sum(c['p'][0] for c in cols) / Cn; cy = sum(c['p'][1] for c in cols) / Cn
    cb = acc.v((cx, cy, z0))
    for j in range(Cn):
        acc.f((vid[0, (j + 1) % Cn], vid[0, j], cb), S['mat'])

    def wall_pt(e, a, z, out=0.0):
        """Titik di muka dinding sisi e (jarak a dari pojok e) pada tinggi z, digeser out ke luar."""
        p = Q[e] + D[e] * a + NR[e] * (off_b(z) + elean[e] * (z - z0) / H + out)
        return np.array([p[0], p[1], z])
    roof = inset_poly([tuple(q) for q in Q], S.get('par_t', 0.0) - off_b(z_top) + 0.04)
    return dict(Q=Q, D=D, N=NR, L=LEN, T=T, z_roof=zr, wall_pt=wall_pt, inner=inner, roof=roof, off_b=off_b)


def inset_poly(poly, q):
    """Poligon cembung CCW diperkecil q m (garis sisi digeser ke dalam)."""
    n = len(poly); lines = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]; L = math.hypot(ex, ey) or 1e-9
        lines.append(((a[0] - ey / L * q, a[1] + ex / L * q), (ex, ey)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            out.append(p2); continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


# ---------------------------------------------------------------------------------------------------- loft dinding

def loft(acc, path, normals, prof, zb, zt, mats, closed=False, jit=None):
    """Dinding sepanjang lintasan 2D. prof: [(offset, 'b'|'t'|'f', dz)] urut: muka luar naik, puncak, muka dalam turun
    (offset > 0 ke arah normal; 'b' dz dari dasar, 't' dz dari puncak, 'f' pecahan tinggi). zb, zt: z dasar dan
    puncak per titik lintasan. mats: bahan per segmen profil
    (len(prof) segmen, segmen terakhir = alas). jit: fungsi (j, m) -> geser offset tambahan."""
    np_ = len(prof); rings = []
    for j, (p, n) in enumerate(zip(path, normals)):
        r = []
        for m, (o, mode, dz) in enumerate(prof):
            z = (zb[j] + dz) if mode == 'b' else (zt[j] + dz) if mode == 't' else (zb[j] + dz * (zt[j] - zb[j]))
            oo = o + (jit(j, m) if jit else 0.0)
            r.append(acc.v((p[0] + n[0] * oo, p[1] + n[1] * oo, z)))
        rings.append(r)
    J = len(rings)
    for j in range(J if closed else J - 1):
        a, b = rings[j], rings[(j + 1) % J]
        for m in range(np_):
            mn = (m + 1) % np_
            mm = mats[m](j) if callable(mats[m]) else mats[m]
            acc.f((a[m], b[m], b[mn], a[mn]), mm)
    if not closed:
        m0 = mats[1](0) if callable(mats[1]) else mats[1]
        acc.f(tuple(rings[0]), m0)
        acc.f(tuple(reversed(rings[-1])), m0)

def miter_normals(path, closed=False):
    """Normal kanan (luar untuk lintasan CCW) per titik, disambung miter."""
    P = [np.asarray(p, float) for p in path]; n = len(P); out = []
    for j in range(n):
        if closed:
            a, b, c = P[j - 1], P[j], P[(j + 1) % n]
        else:
            a = P[j - 1] if j > 0 else None; b = P[j]; c = P[j + 1] if j < n - 1 else None
        ns = []
        for u, v in ((a, b), (b, c)):
            if u is None or v is None:
                continue
            d = v - u; d /= max(np.linalg.norm(d), 1e-9); ns.append(np.array([d[1], -d[0]]))
        m = sum(ns); m /= max(np.linalg.norm(m), 1e-9)
        cs = max(0.5, float(np.dot(m, ns[0])))
        out.append(m / cs)
    return out


# ---------------------------------------------------------------------------------------------------- purwarupa

KINDS = ['balok', 'balok_b', 'kendi', 'kendi_b', 'keranjang', 'bangku', 'batu_naik', 'tiang_tambat', 'lampu',
         'pelepah', 'tangga', 'kasau', 'tiang_serambi', 'talang', 'naungan']
# purwarupa tahap 5: hanya ditambah di ujung (nomor yang lama bagian dari kunci bake physika_fx)
KINDS += ['tiang_u0', 'tiang_u1', 'tiang_u2', 'tiang_u3', 'tiang_u4', 'tiang_u5', 'balok_u0', 'balok_u1', 'balok_u2', 'kasau_u0', 'kasau_u1',
          'kasau_u2', 'rumbai0', 'rumbai1', 'rumbai2', 'batu_puncak0', 'batu_puncak1', 'batu_puncak2', 'tikar0', 'tikar1', 'tikar_gulung',
          'lampu_gantung', 'gentong', 'tiang_z0', 'tiang_z1', 'balok_z0', 'balok_z1', 'kolom', 'lengkung', 'plafon', 'pilaster', 'bilah', 'ambang', 'pelepah_ikat',
          'naungan_kain', 'naungan_b', 'jemuran', 'kurma_jemur', 'kayu_bakar', 'tannur', 'sekat', 'pagar_pelepah', 'tumpuk_bata', 'lubang']
K = {k: i for i, k in enumerate(KINDS)}
PROTO = {}

def _p_balok(seed):
    """Ujung balok batang kurma: sepanjang +X dari 0 ke 1, jari-jari 1, sedikit tidak bulat."""
    rng = random.Random(seed); p = Part(); n = 7
    xs = [0.0, 0.5, 0.92, 1.0]; rs = [1.0, 1.0, 0.97, 0.86]
    wob = [[rng.uniform(-0.08, 0.08) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, 0), (1, 0, 0), xs, rs, n, 'palm_wood', True, rng.uniform(0, 1), wob)
    return p

def _p_kendi():
    p = Part()
    prof = [(0.07, 0.0), (0.13, 0.05), (0.20, 0.18), (0.22, 0.30), (0.19, 0.42), (0.10, 0.52), (0.065, 0.56),
            (0.065, 0.62), (0.085, 0.65)]
    lathe(p, prof, 12, 'early_tanah_liat')
    return p

def _p_kendi_b():
    p = Part()
    prof = [(0.12, 0.0), (0.24, 0.08), (0.31, 0.25), (0.30, 0.42), (0.22, 0.55), (0.15, 0.60), (0.16, 0.64)]
    lathe(p, prof, 14, 'early_tanah_liat')
    return p

def _p_keranjang():
    p = Part()
    prof = [(0.17, 0.0), (0.21, 0.04), (0.25, 0.26), (0.26, 0.30)]
    lathe(p, prof, 12, 'palm_frond', smooth=True)
    lathe(p, [(0.22, 0.26), (0.24, 0.36), (0.18, 0.40)], 10, 'palm_frond')        # isi menggunung (kurma, jerami)
    return p

def _p_bangku():
    p = Part()
    box(p, (0, 0, 0.21), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.65, 0.24, 0.21, 'dry_stone')
    box(p, (0.0, 0.0, 0.44), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.70, 0.27, 0.03, 'dry_stone')
    return p

def _p_batu_naik():
    p = Part()
    box(p, (0, 0, 0.17), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.38, 0.32, 0.17, 'dry_stone')
    box(p, (0.12, 0, 0.42), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.24, 0.30, 0.10, 'dry_stone')
    return p

def _p_tiang_tambat():
    rng = random.Random(7); p = Part(); n = 7
    xs = [0.0, 0.6, 1.1, 1.15]; rs = [0.075, 0.07, 0.06, 0.045]
    wob = [[rng.uniform(-0.1, 0.1) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, -0.2), (0.03, 0.0, 1.0), xs, rs, n, 'palm_wood', True, 0.0, wob)
    tube(p, (-0.09, 0, 0.82), (1, 0, 0), [0, 0.18], [0.035, 0.035], 6, 'rope')       # lilitan tali
    return p

def _p_lampu():
    """Lampu minyak tanah liat kecil di atas alas batu (dinding Umar)."""
    p = Part()
    box(p, (0, 0, 0.05), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.10, 0.10, 0.05, 'dry_stone')
    lathe(p, [(0.03, 0.10), (0.075, 0.115), (0.08, 0.135), (0.05, 0.155), (0.025, 0.165), (0.03, 0.175)], 10,
          'early_tanah_liat')
    tube(p, (0.05, 0, 0.14), (1, 0, 0.15), [0.0, 0.07], [0.022, 0.016], 6, 'early_tanah_liat')   # cucuk sumbu
    return p

def _p_pelepah():
    """Ikat pelepah kurma tergeletak: beberapa bilah pipih panjang 2,4 m sepanjang +X."""
    rng = random.Random(11); p = Part()
    for k in range(7):
        y = rng.uniform(-0.25, 0.25); z = 0.03 + 0.04 * k; a = rng.uniform(-0.12, 0.12)
        c = (1.2 + rng.uniform(-0.1, 0.1), y, z)
        ax = (math.cos(a), math.sin(a), 0.0); ay = (-math.sin(a), math.cos(a), 0.0)
        box(p, c, ax, ay, (0, 0, 1), 1.2, rng.uniform(0.10, 0.18), 0.02, 'palm_frond')
    return p

def _p_tangga():
    """Tangga kayu satuan: tinggi 1 (diskala), dua ibu tangga di y +-0,22, 8 anak tangga."""
    p = Part()
    for y in (-0.22, 0.22):
        box(p, (0, y, 0.5), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.035, 0.035, 0.5, 'palm_wood')
    for k in range(8):
        box(p, (0, 0, (k + 0.7) / 8.6), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.022, 0.24, 0.012, 'palm_wood')
    return p

def _p_kasau():
    """Kasau/balok kasar satuan: sepanjang +X 0..1, penampang +-1 (diskala)."""
    rng = random.Random(5); p = Part(); n = 6
    xs = [0.0, 0.35, 0.7, 1.0]; rs = [1.0] * 4
    wob = [[rng.uniform(-0.1, 0.1) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, 0), (1, 0, 0), xs, rs, n, 'palm_wood', False, 0.4, wob)
    return p

def _p_tiang_serambi():
    """Tiang batang kurma serambi Utsman (tinggi 3,22 m) dengan bantalan kayu di atasnya."""
    rng = random.Random(3); p = Part(); n = 8
    xs = [0.0, 0.4, 1.2, 2.0, 2.8, 3.07]; rs = [0.155, 0.15, 0.145, 0.14, 0.135, 0.13]
    wob = [[rng.uniform(-0.06, 0.06) for _ in range(n)] for _ in xs]
    tube(p, (0, 0, -0.1), (0, 0, 1), xs, rs, n, 'palm_wood', True, 0.0, wob)
    box(p, (0, 0, 3.045), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.17, 0.17, 0.075, 'palm_wood')          # kepala
    box(p, (0, 0, 3.16), (0, 1, 0), (-1, 0, 0), (0, 0, 1), 0.36, 0.12, 0.06, 'palm_wood')           # bantalan
    return p

def _p_talang():
    """Talang kayu atap: palung sepanjang +X 0..1 (diskala panjangnya)."""
    p = Part()
    box(p, (0.5, 0, 0.0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.5, 0.09, 0.025, 'palm_wood')
    for y in (-0.075, 0.075):
        box(p, (0.5, y, 0.05), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.5, 0.015, 0.035, 'palm_wood')
    return p

def _p_naungan():
    """Naungan pelepah di atap ('arisy): 4 tiang + tikar pelepah 2,4 x 1,8 m, tinggi 1,9 m (diskala)."""
    rng = random.Random(9); p = Part()
    for x, y in ((-1.1, -0.8), (1.1, -0.8), (1.1, 0.8), (-1.1, 0.8)):
        tube(p, (x, y, -0.05), (rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), 1), [0, 1.95], [0.06, 0.05], 6,
             'palm_wood', True)
    for y in (-0.8, 0.8):
        box(p, (0, y, 1.93), (1, 0, 0), (0, 1, 0), (0, 0, 1), 1.25, 0.05, 0.05, 'palm_wood')
    for k in range(9):
        x = -1.2 + 2.4 * (k + 0.5) / 9
        a = rng.uniform(-0.06, 0.06)
        box(p, (x, rng.uniform(-0.05, 0.05), 2.0 + 0.012 * (k % 2)), (math.cos(a + math.pi / 2), math.sin(a + math.pi / 2), 0),
            (math.cos(a), math.sin(a), 0), (0, 0, 1), 1.0, 0.15, 0.02, 'palm_frond')
    return p

# ---------------------------------------------------------------------------------------------------- purwarupa tahap 5

def vnoise(x, y, scale, seed=0):
    """Derau nilai halus 2D (-1..1) pada koordinat dunia; deterministik, jadi sambungan sektor dan cincin tertutup pas."""
    x = np.asarray(x, float) / scale; y = np.asarray(y, float) / scale
    i, j = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64); fx, fy = x - i, y - j
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    def h(a, b):
        n = (a * 374761393 + b * 668265263 + seed * 974634777) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 32767.5 - 1.0
    return (h(i, j) * (1 - fx) + h(i + 1, j) * fx) * (1 - fy) + (h(i, j + 1) * (1 - fx) + h(i + 1, j + 1) * fx) * fy

def _frames(pts):
    """Kerangka (u, w) tegak lurus lintasan pada tiap titik, tanpa puntiran."""
    P = np.asarray(pts, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    hint = np.array([0, 0, 1.0]) if abs(T[0][2]) < 0.9 else np.array([0, 1.0, 0])
    U = np.cross(hint, T); U /= np.linalg.norm(U, axis=1, keepdims=True)
    return T, U, np.cross(T, U)

def _resample(pts, rad, step):
    P = np.asarray(pts, float); d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = max(1, int(round(d[-1] / step))); s = np.linspace(0, d[-1], n + 1)
    return np.stack([np.interp(s, d, P[:, k]) for k in range(3)], 1), np.interp(s, d, rad)

def trunk(part, pts, rad, seed, n=11, ring=0.115, lip=0.10, m='palm_wood', scale_yz=None):
    """Batang kurma: tiap 11 cm satu cincin bekas pangkal pelepah yang melebar ke atas lalu mundur (undak kecil),
    tepinya bergerigi berselang seperti susunan spiral. pts/rad: lintasan sumbu dan jari-jari (m)."""
    rng = random.Random(seed); C, R = _resample(pts, rad, ring); T, U, W = _frames(C)
    step = float(np.linalg.norm(C[1] - C[0])); N = len(C) - 1
    a = TAU * np.arange(n) / n; ph = rng.uniform(0, TAU)
    def off(j):
        return step * (0.30 * np.sin(3 * a + 2.1 * j + ph) + 0.10 * np.sin(5 * a - 1.3 * j)) if 0 < j < N else np.zeros(n)
    V, F = [], []
    lob = 1 + 0.05 * np.sin(2 * a + ph) + 0.03 * np.sin(3 * a + 2 * ph)
    for j in range(N):
        lp = lip * rng.uniform(0.6, 1.3)
        for k, (jj, f) in enumerate(((j, 0.97), (j + 1, 1.0 + lp))):
            c, r, t, u, w = C[jj], R[jj] * f * rng.uniform(0.98, 1.02), T[jj], U[jj], W[jj]
            o = off(jj) - (0.012 if k else 0.0) * (0 < jj < N)
            wob = lob * (1 + np.array([rng.uniform(-0.03, 0.03) for _ in range(n)]))
            V += [tuple(c + t * o[q] + (u * math.cos(a[q]) + w * math.sin(a[q])) * r * wob[q]) for q in range(n)]
    M = 2 * N
    for i in range(M - 1):
        for q in range(n):
            qn = (q + 1) % n; F.append((i * n + q, i * n + qn, (i + 1) * n + qn, (i + 1) * n + q))
    F.append(tuple(reversed(range(n)))); F.append(tuple((M - 1) * n + q for q in range(n)))
    b = len(part.FS); part.add(V, F, m, True)
    for i in range(M - 1):                                    # undak mundur dan tutup: datar (tepi tajam)
        if i % 2:
            for q in range(n): part.FS[b + i * n + q] = False
    part.FS[-1] = part.FS[-2] = False

def rock(part, c, hx, hy, hz, seed, m='early_batu', yaw=0.0, n=9):
    """Batu kasar tertutup: superelips pipih bersudut, tepi atas dan bawah patah."""
    rng = random.Random(seed); lay = ((-1.0, 0.80), (-0.55, 1.0), (0.45, 0.98), (1.0, 0.76)); V = []
    ph = [rng.uniform(0, TAU) for _ in range(2)]; cs, sn = math.cos(yaw), math.sin(yaw)
    kx = [1 + 0.12 * math.sin(TAU * k / n * 2 + ph[0]) + rng.uniform(-0.12, 0.10) for k in range(n)]
    for z, f in lay:
        for k in range(n):
            a = TAU * (k + 0.5) / n; ca, sa = math.cos(a), math.sin(a)
            q = (abs(ca) ** 4 + abs(sa) ** 4) ** -0.25 * f * kx[k] * (1 + rng.uniform(-0.04, 0.04))
            x, y = hx * q * ca, hy * q * sa
            V.append((c[0] + x * cs - y * sn, c[1] + x * sn + y * cs, c[2] + hz * (z + rng.uniform(-0.10, 0.10))))
    F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(3) for k in range(n)]
    F += [tuple(reversed(range(n))), tuple(3 * n + k for k in range(n))]
    part.add(V, F, m)

def slab(part, poly, x0, x1, m):
    """Ekstrusi poligon (y, z) berlawanan jarum jam (dilihat dari +X) sepanjang X dari x0 ke x1, tertutup."""
    k = len(poly); V = [(x, y, z) for x in (x0, x1) for y, z in poly]
    F = [tuple(reversed(range(k))), tuple(k + i for i in range(k))] + [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)]
    part.add(V, F, m)

def _kaki_batu(p, rng, r=0.27, k=6):
    """Batu ganjal di kaki tiang."""
    for i in range(k):
        a = TAU * i / k + rng.uniform(-0.2, 0.2); s = rng.uniform(0.09, 0.14)
        rock(p, (r * math.cos(a), r * math.sin(a), 0.02), s * 1.2, s, rng.uniform(0.06, 0.10), rng.randrange(1 << 20), yaw=a + 1.57, n=7)

def _lilit(p, z, r, k=3, m='rope'):
    for i in range(k):
        tube(p, (0, 0, z + 0.035 * i - 0.014), (0, 0, 1), [0, 0.008, 0.020, 0.028], [r, r + 0.016, r + 0.016, r], 12, m)

def _p_tiang_kurma(seed, kind):
    """Tiang serambi Utsman (tinggi 3,22 m, balok di 3,31): batang kurma bercincin (bantalan kayu, sengkang miring, atau
    lilitan tali) atau batang akasia bercabang dua yang menjepit balok. Balok menyusur sumbu X lokal."""
    rng = random.Random(seed); p = Part(); bx, by = rng.uniform(-0.05, 0.05), rng.uniform(-0.04, 0.05)
    bow = lambda z: (bx * math.sin(math.pi * min(z, 3.1) / 3.1) + 0.02 * math.sin(4.1 * z + seed), by * math.sin(math.pi * min(z, 3.1) / 3.1), z)
    if kind != 'cabang':
        top = 3.06; r0 = {'bantal': 0.145, 'sengkang': 0.135, 'tebal': 0.165}[kind]
        zs = np.linspace(-0.12, top, 14)
        rad = [r0 * (1.0 + 0.22 * math.exp(-max(z, 0) / 0.22) - 0.05 * z / 3) for z in zs]
        trunk(p, [bow(z) for z in zs], rad, seed)
        if kind == 'tebal':
            _lilit(p, 2.72, r0 * 1.03, 4)
        ey = rng.uniform(-0.12, 0.12)
        box(p, (0, 0, top + 0.03), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.17, 0.16, 0.05, 'palm_wood')                  # kepala
        box(p, (0.02, 0, top + 0.115), (math.cos(ey * .3), math.sin(ey * .3), 0), (-math.sin(ey * .3), math.cos(ey * .3), 0), (0, 0, 1),
            rng.uniform(0.44, 0.58), 0.115, 0.055, 'palm_wood')                                                       # bantalan
        if kind == 'sengkang':
            for s in (-1, 1):
                tube(p, (s * 0.09, 0, 2.42), (s * 0.62, 0, 0.78), [0, 0.45, 0.98], [0.048, 0.05, 0.042], 7, 'wood', True, 0.3)
    else:
        zs = np.linspace(-0.12, 2.55, 9); r0 = rng.uniform(0.115, 0.13)
        C = np.array([bow(z) for z in zs]) + np.array([[0.05 * math.sin(2.3 * z + seed), 0.04 * math.sin(3.1 * z + 2 * seed), 0] for z in zs])
        T, U, W = _frames(C); V = []; n = 9
        for i, z in enumerate(zs):
            r = r0 * (1.25 if i == 0 else 1.0) * (1 - 0.06 * i / 8)
            V += [tuple(C[i] + (U[i] * math.cos(TAU * k / n) + W[i] * math.sin(TAU * k / n)) * r * (1 + rng.uniform(-0.12, 0.12))) for k in range(n)]
        F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(8) for k in range(n)]
        F += [tuple(reversed(range(n))), tuple(8 * n + k for k in range(n))]
        p.add(V, F, 'wood', True); p.FS[-1] = p.FS[-2] = False
        c = C[-1]
        for s in (-1, 1):                                                       # dua cabang menjepit balok (sumbu Y)
            d = np.array([rng.uniform(-0.08, 0.08), s * rng.uniform(0.18, 0.22), 0.93])
            L = float(np.linalg.norm(d)) * rng.uniform(1.0, 1.12)
            tube(p, c - np.array([0, 0, 0.12]), d, [0, 0.3 * L, 0.7 * L, L], [0.095, 0.08, 0.065, 0.045], 8, 'wood', True, 0.2,
                 [[rng.uniform(-0.1, 0.1) for _ in range(8)] for _ in range(4)])
        box(p, (0, 0, 3.17), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.10, 0.22, 0.05, 'wood')                              # palang di sela cabang
        _lilit(p, 2.44, r0 * 1.0, 4)
    _kaki_batu(p, rng)
    return p

def _p_balok_kurma(seed):
    """Balok depan: batang kurma 3,4 m bercincin (x -0,2 .. 3,2; diskala ke jarak tiang), melendut 3-5 cm di tengah."""
    rng = random.Random(seed); p = Part(); sag = rng.uniform(0.025, 0.05)
    xs = np.linspace(-0.2, 3.2, 14)
    pts = [(x, 0.02 * math.sin(1.7 * x + seed), -sag * math.sin(math.pi * min(max(x / 3.0, 0), 1))) for x in xs]
    trunk(p, pts, [0.105 - 0.004 * x for x in xs], seed, n=10, lip=0.08)
    return p

def _p_kasau_kasar(seed):
    """Kasau 3,75 m dari ujung depan (x 0) ke dinding: kayu bulat bengkok, mengecil."""
    rng = random.Random(seed); p = Part(); n = 7; xs = [0, 0.05, 0.9, 1.9, 2.9, 3.75]
    C = np.array([(x, 0.035 * math.sin(1.1 * x + seed), 0.018 * math.sin(1.9 * x + 2 * seed)) for x in xs]); T, U, W = _frames(C)
    V = []
    for i, x in enumerate(xs):
        r = (0.05 if i == 0 else 0.066) - 0.004 * x
        V += [tuple(C[i] + (U[i] * math.cos(TAU * k / n) + W[i] * math.sin(TAU * k / n)) * r * (1 + rng.uniform(-0.1, 0.1))) for k in range(n)]
    N = len(xs) - 1
    F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(N) for k in range(n)]
    F += [tuple(reversed(range(n))), tuple(N * n + k for k in range(n))]
    p.add(V, F, 'wood' if seed % 2 else 'palm_wood', True); p.FS[-1] = p.FS[-2] = False
    return p

def _p_rumbai(seed):
    """Rumbai ujung pelepah sepanjang 1 m tepi atap (X menyusur tepi, -Y ke luar atap): tulang pelepah dan helai daun
    yang menjuntai tak sama panjang."""
    rng = random.Random(seed); p = Part(); gr = [(rng.uniform(-0.55, 0.55), rng.uniform(0.5, 1.5)) for _ in range(6)]
    def f(x):                                                                    # kelompok helai panjang dan pendek
        return min(gr, key=lambda g: abs(g[0] - x))[1]
    for _ in range(3):
        x = rng.uniform(-0.5, 0.5); L = rng.uniform(0.15, 0.40) * f(x); a = rng.uniform(-0.35, 0.35)
        tube(p, (x, 0.35, 0.0), (a, -1, rng.uniform(-0.25, 0.0)), [0, 0.35 + L], [0.012, 0.006], 4, 'palm_frond', False)
    for _ in range(70):
        x = rng.uniform(-0.58, 0.58); L = rng.uniform(0.08, 0.30) * f(x) * (1.5 if rng.random() < 0.1 else 1.0); a = rng.uniform(-0.7, 0.7)
        w = rng.uniform(0.010, 0.019); d1 = rng.uniform(-0.25, 0.05); d2 = d1 - rng.uniform(0.4, 1.6); z0 = rng.uniform(-0.035, 0.03)
        q = np.array([x, 0.12, z0]); e1 = np.array([a * 0.6, -1.0, d1]); e2 = np.array([a, -0.8, d2]); sd = np.array([1.0, a, rng.uniform(-0.8, 0.8)]) * w
        A = q; B = q + e1 * (0.12 + L * 0.5); C = B + e2 * L * 0.6
        p.add([A - sd, A + sd, B + sd, B - sd, C], [(0, 1, 2, 3), (3, 2, 4)], 'palm_frond')
    return p

def _p_pelepah_ikat():
    """Ikat pelepah kurma untuk perbaikan atap: tulang pelepah panjang 2,6 m dengan helai daun di kedua sisi, diikat."""
    rng = random.Random(41); p = Part()
    for k in range(11):
        y = rng.uniform(-0.16, 0.16); z = 0.03 + 0.10 * rng.random() * (1 - abs(y) / 0.2); a = rng.uniform(-0.10, 0.10) + y * 0.4; x0 = rng.uniform(0, 0.3); L = rng.uniform(1.9, 2.5)
        d = np.array([math.cos(a), math.sin(a), rng.uniform(-0.01, 0.015)]); tube(p, (x0, y, z), d, [0, 0.5 * L, L], [0.022, 0.014, 0.005], 5, 'palm_frond', False)
        for i in range(13):                                                      # helai: segitiga panjang miring ke ujung
            u = 0.30 + 0.70 * i / 13 + rng.uniform(-0.02, 0.02); q = np.array([x0, y, z]) + d * L * u; ln = rng.uniform(0.22, 0.40) * (1.1 - 0.5 * u)
            for sg in (-1, 1):
                b = a + sg * rng.uniform(0.35, 0.75); e = np.array([math.cos(b), math.sin(b), rng.uniform(-0.25, 0.12)]); w = d * 0.016
                p.add([q - w, q + w, q + e * ln], [(0, 1, 2)], 'palm_frond')
    for x in (0.45, 1.2):
        tube(p, (x, 0, 0.06), (1, 0, 0), [0, 0.03], [0.15, 0.15], 9, 'rope')
    return p

def _p_batu_puncak(seed):
    rng = random.Random(seed); p = Part(); rock(p, (0, 0, 0.0), rng.uniform(0.20, 0.27), rng.uniform(0.16, 0.24), rng.uniform(0.06, 0.09), seed)
    return p

def _p_tikar(seed):
    """Tikar anyaman 1,1 x 1,9 m tergelar: tepi sedikit bergelombang, satu sudut terangkat."""
    rng = random.Random(seed); a = Acc(); x = np.linspace(-0.55, 0.55, 5); y = np.linspace(-0.95, 0.95, 9); X, Y = np.meshgrid(x, y, indexing='ij')
    ph = [rng.uniform(0, TAU) for _ in range(3)]; cx, cy = rng.choice((-1, 1)), rng.choice((-1, 1))
    Z = 0.012 + 0.010 * np.sin(3.1 * X + ph[0]) * np.sin(2.3 * Y + ph[1]) + 0.07 * np.clip((X * cx / 0.55 + Y * cy / 0.95) - 1.35, 0, 1) ** 1.5
    a.sheet(np.stack([X + 0.02 * np.sin(5 * Y + ph[2]), Y, Z], -1)[::-1], 'early_tikar', np.stack([X, Y], -1)[::-1])
    return a

def _p_tikar_gulung():
    p = Part()
    for x, z, r in ((0.0, 0.09, 0.09), (0.19, 0.08, 0.08), (0.10, 0.235, 0.075)):
        tube(p, (x, -0.52 + 0.05 * x, z), (0.02, 1, 0), [0, 0.02, 1.04, 1.06], [r * 0.8, r, r, r * 0.8], 10, 'early_tikar')
        for y in (-0.3, 0.3):
            tube(p, (x, y, z), (0, 1, 0), [0, 0.03], [r + 0.008] * 2, 10, 'rope')
    return p

def _p_lampu_gantung():
    """Lampu minyak gantung (Z 0 = titik gantung, badan 0,55-0,72 m di bawah): mangkuk tanah liat pada tiga tali."""
    p = Part()
    for k in range(3):
        a = TAU * k / 3; q = np.array([0.085 * math.cos(a), 0.085 * math.sin(a), -0.58])
        tube(p, (0, 0, 0), q, [0, float(np.linalg.norm(q))], [0.006, 0.006], 4, 'rope')
    lathe(p, [(0.025, -0.73), (0.055, -0.70), (0.10, -0.62), (0.105, -0.575), (0.09, -0.57), (0.07, -0.62)], 12, 'early_tanah_liat')
    tube(p, (0.08, 0, -0.60), (1, 0, 0.25), [0, 0.07], [0.022, 0.014], 6, 'early_tanah_liat')
    return p

def _p_gentong():
    """Gentong air besar di atas dudukan batu, dengan tutup kayu dan gayung kecil."""
    p = Part(); rock(p, (0, 0, 0.09), 0.30, 0.28, 0.11, 77)
    lathe(p, [(0.12, 0.17), (0.25, 0.30), (0.32, 0.52), (0.31, 0.72), (0.22, 0.90), (0.18, 0.95), (0.20, 1.00)], 16, 'early_tanah_liat')
    lathe(p, [(0.20, 1.00), (0.205, 1.025), (0.05, 1.035)], 12, 'palm_wood')
    lathe(p, [(0.035, 1.035), (0.06, 1.06), (0.055, 1.10)], 8, 'early_tanah_liat', c=(0.05, 0.03, 0))
    return p

def _p_tiang_persegi(seed):
    """Tiang serambi Ibnu Zubair (tinggi 3,42 m): balok akasia persegi 26 cm berpingul, alas batu, konsol kiri-kanan."""
    rng = random.Random(seed); p = Part(); m = 'wood'
    rock(p, (0, 0, 0.06), 0.30, 0.30, 0.13, seed + 40, n=8)
    zs = [0.14, 0.7, 1.4, 2.1, 2.7, 3.02]; V = []; h = 0.13; c = 0.035
    prof = [(h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h), (h - c, -h)]
    for i, z in enumerate(zs):
        dx, dy = rng.uniform(-0.008, 0.008), rng.uniform(-0.008, 0.008); s = 1 - 0.05 * z / 3
        V += [(x * s + dx + rng.uniform(-.004, .004), y * s + dy + rng.uniform(-.004, .004), z) for x, y in prof]
    F = [(i * 8 + k, i * 8 + (k + 1) % 8, (i + 1) * 8 + (k + 1) % 8, (i + 1) * 8 + k) for i in range(5) for k in range(8)]
    F += [tuple(reversed(range(8))), tuple(40 + k for k in range(8))]; p.add(V, F, m)
    box(p, (0, 0, 3.08), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.17, 0.17, 0.06, m)
    kon = Part()                                                                 # konsol: profil lengkung dua undak
    slab(kon, [(0.0, 3.14), (0.26, 3.14), (0.36, 3.21), (0.50, 3.22), (0.58, 3.29), (0.70, 3.33), (0.70, 3.40), (0.0, 3.40)], -0.095, 0.095, m)
    for a in (-math.pi / 2, math.pi / 2):
        p.put(kon, (0, 0, 0), (0, 0, a))
    return p

def _p_balok_persegi(seed):
    """Balok depan persegi 0,20 x 0,20, x -0,16 .. 3,16, sedikit melendut."""
    rng = random.Random(seed); p = Part(); xs = np.linspace(-0.16, 3.16, 8); V = []; h, c = 0.10, 0.02
    prof = [(h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h), (h - c, -h)]
    for x in xs:
        s = -0.018 * math.sin(math.pi * min(max(x / 3, 0), 1)); w = rng.uniform(-0.006, 0.006)
        V += [(x, y + w, z + s) for y, z in prof]
    N = len(xs) - 1; F = [(i * 8 + k, i * 8 + (k + 1) % 8, (i + 1) * 8 + (k + 1) % 8, (i + 1) * 8 + k) for i in range(N) for k in range(8)]
    F += [tuple(reversed(range(8))), tuple(N * 8 + k for k in range(8))]; p.add(V, F, 'wood')
    return p

ARC = dict(zs=2.60, R=1.17, pita=0.20, top=4.26, th=0.23, w=3.0)        # lengkung al-Walid (m): tinggi tumpuan, jari-jari, tebal/2

def _p_kolom():
    """Kolom marmer al-Walid pakai ulang (tinggi 2,60): plinth, alas dua torus, batang dengan entasis, kepala bergaya
    Korintus disederhanakan (dua baris daun polos dan sulur sudut), papan impos."""
    p = Part(); n = 16; O = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    box(p, (0, 0, 0.03), *O, 0.29, 0.29, 0.09, 'marble')
    lathe(p, [(0.25, 0.12), (0.272, 0.145), (0.272, 0.165), (0.235, 0.19), (0.215, 0.205), (0.235, 0.22), (0.235, 0.24), (0.19, 0.26)], n, 'marble')
    lathe(p, [(0.195, 0.26), (0.18, 0.29), (0.18, 0.9), (0.176, 1.5), (0.163, 2.00), (0.165, 2.02), (0.185, 2.035), (0.185, 2.055)], n, 'early_kolom')
    lathe(p, [(0.155, 2.05), (0.165, 2.2), (0.195, 2.33), (0.24, 2.41)], n, 'marble')                                       # lonceng kepala
    for row, (z0, h, r0, out, k, w) in enumerate(((2.06, 0.15, 0.165, 0.055, 8, 0.055), (2.10, 0.24, 0.170, 0.085, 8, 0.050))):
        for i in range(k):                                                       # daun: bilah melengkung ke luar, ujung terkulai
            a = TAU * (i + 0.5 * row) / k; e = np.array([math.cos(a), math.sin(a), 0]); s = np.array([-math.sin(a), math.cos(a), 0]); u = np.array([0, 0, 1.0])
            C = [(r0, 0.0, 1.0), (r0 + 0.012, 0.5 * h, 1.1), (r0 + 0.45 * out, 0.88 * h, 0.9), (r0 + out, h, 0.6), (r0 + 1.15 * out, 0.86 * h, 0.25)]
            V = []
            for r, z, f in C:
                for dw, dr in ((-w * f, 0.0), (0.0, 0.016), (w * f, 0.0)):
                    V.append(e * (r + dr) + s * dw + u * (z0 + z))
            F = [(3 * q + c, 3 * q + c + 1, 3 * q + c + 4, 3 * q + c + 3) for q in range(4) for c in range(2)]
            p.add(V, F, 'marble', True)
    for i in range(4):                                                           # sulur sudut
        a = TAU * (i + 0.5) / 4; e = np.array([math.cos(a), math.sin(a), 0])
        tube(p, e * 0.255 + np.array([0, 0, 2.385]) - np.array([-math.sin(a), math.cos(a), 0]) * 0.035, (-math.sin(a), math.cos(a), 0), [0, 0.07], [0.04, 0.04], 8, 'marble')
    box(p, (0, 0, 2.435), *O, 0.255, 0.255, 0.028, 'marble')                                                                  # abakus
    V = [(sx * a, sy * a, z) for z, a in ((2.463, 0.235), (2.565, 0.30), (2.60, 0.30)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]    # impos
    F = [(i * 4 + k, i * 4 + (k + 1) % 4, (i + 1) * 4 + (k + 1) % 4, (i + 1) * 4 + k) for i in range(2) for k in range(4)] + [(3, 2, 1, 0), (8, 9, 10, 11)]
    p.add(V, F, 'marble')
    return p

def _p_lengkung():
    """Satu petak lengkung bulat al-Walid, lebar 3,0 m (x +-1,5; -Y menghadap halaman): pita mosaik di tepi lengkung,
    bidang mosaik di atasnya, sisi belakang dan rusuk dalam batu; palang jati di tumpuan."""
    a = Acc(); A = ARC; W, R, zs, T, z1 = A['w'] / 2, A['R'], A['zs'], A['th'], A['top']; R2 = R + A['pita']; N = 22; st = 0.05
    ang = np.pi * (1 - np.arange(N + 1) / N)                                  # kiri -> kanan
    zc = zs + st
    def arc(r, y):
        P = np.stack([r * np.cos(ang), np.full(N + 1, y), zc + r * np.sin(ang)], 1)
        return np.concatenate([[[-r, y, zs]], P, [[r, y, zs]]])
    al = np.concatenate([[0], np.linspace(st, st + np.pi * R, N + 1), [2 * st + np.pi * R]])
    y0 = -T
    ri, ro = arc(R, y0 - 0.02), arc(R2, y0 - 0.02)
    a.sheet(np.stack([ri, ro], 1), 'early_mosaik_pita', np.stack([np.stack([al, 0 * al], 1), np.stack([al, 0 * al + 0.2], 1)], 1), False)
    a.sheet(np.stack([ro, arc(R2, y0)], 1), 'stone_yellow', None, False)
    x = np.clip(ro[:, 0], -W, W); up = np.stack([x, np.full(len(x), y0), np.full(len(x), z1)], 1); lo = arc(R2, y0); lo[0, 0] = lo[1, 0]
    mid = (lo + up) / 2
    P = np.stack([lo, mid, up], 1); a.sheet(P, 'early_mosaik', P[..., [0, 2]] + np.array([0.0, 0.14]), False)
    for s in (-1, 1):                                                          # sisa tepi kiri/kanan sampai sumbu kolom
        xs = np.array([-W, -R2]) if s < 0 else np.array([R2, W]); zz = np.array([zs, zs + 0.5, z1])
        P = np.array([[(xx, y0, z) for z in zz] for xx in xs]); a.sheet(P, 'early_mosaik', P[..., [0, 2]] + np.array([0.0, 0.14]), False)
    bk = arc(R, T); a.sheet(np.stack([bk, ri], 1)[::1], 'stone_yellow', np.stack([np.stack([al, 0 * al], 1), np.stack([al, 0 * al + 2 * T], 1)], 1), False)   # rusuk dalam
    x = np.clip(bk[:, 0], -W, W); up = np.stack([x, np.full(len(x), T), np.full(len(x), z1)], 1)
    P = np.stack([bk, up], 1)[::-1]; a.sheet(P, 'stone_yellow', P[..., [0, 2]], False)
    for s in (-1, 1):
        xs = np.array([W, R]) if s > 0 else np.array([-R, -W]); P = np.array([[(xx, T, z) for z in (zs, z1)] for xx in xs]); a.sheet(P, 'stone_yellow', P[..., [0, 2]], False)
    box(a, (0, 0, zs - 0.075), (1, 0, 0), (0, 1, 0), (0, 0, 1), W, 0.055, 0.06, 'early_jati')                                         # palang
    box(a, (0, -0.05, z1 + 0.06), (1, 0, 0), (0, 1, 0), (0, 0, 1), W, 0.42, 0.045, 'early_jati')                                       # lis atap jati
    box(a, (0, -0.02, z1 + 0.12), (1, 0, 0), (0, 1, 0), (0, 0, 1), W, 0.36, 0.03, 'early_jati')
    for k in range(6):                                                          # konsol di bawah lis
        x = -W + 2 * W * (k + 0.5) / 6
        slab(a, [(y0, z1 - 0.15), (y0, z1 + 0.02), (y0 - 0.22, z1 + 0.02), (y0 - 0.22, z1 - 0.03), (y0 - 0.14, z1 - 0.06), (y0 - 0.07, z1 - 0.15)], x - 0.045, x + 0.045, 'early_jati')
    return a

def _p_plafon():
    """Petak langit-langit jati berukir 3,0 x 3,2 m (Y ke dinding, Z 0 = sisi bawah papan): dua balok, tujuh rusuk, kotak
    berbingkai dengan belah ketupat timbul (geometri abstrak)."""
    p = Part(); O = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    for x in (-1.5, 0.0):
        box(p, (x, 1.6, -0.10), *O, 0.09, 1.6, 0.10, 'early_jati')
    for k in range(5):
        box(p, (0, 0.05 + 0.775 * k, -0.045), *O, 1.5, 0.045, 0.045, 'early_jati')
    for i in range(4):
        for j in range(4):
            c = np.array([-1.125 + 0.75 * i, 0.44 + 0.775 * j, 0.0]); r = 0.22
            V = [c + np.array([r * math.cos(TAU * q / 4), r * math.sin(TAU * q / 4), 0]) for q in range(4)] + [c + np.array([0, 0, -0.05])]
            p.add(V, [(1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)], 'early_jati')
    return p

def _p_pilaster():
    """Pilaster batu di muka luar dinding (X menyusur dinding, Y ke luar), tinggi 4,3 m."""
    p = Part(); O = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    box(p, (0, 0.0, 0.2), *O, 0.36, 0.19, 0.3, 'stone_yellow'); box(p, (0, 0, 2.3), *O, 0.29, 0.13, 1.85, 'stone_yellow'); box(p, (0, 0, 4.18), *O, 0.33, 0.17, 0.06, 'stone_yellow')
    return p

def _p_bilah():
    """Bilah jati 1 m sepanjang X (penutup sambungan papan atap, diskala)."""
    p = Part(); box(p, (0.5, 0, 0.02), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.5, 0.035, 0.03, 'early_jati'); return p

def _p_ambang():
    """Ambang batu pintu dinding al-Walid (X menyusur dinding, lebar 3,7 m, dasar z 0)."""
    p = Part(); O = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    for k in range(5):
        w = 0.42; x = -1.68 + 0.84 * k; box(p, (x, 0, 0.21), *O, w - 0.006, 0.43 if k != 2 else 0.46, 0.21, 'stone_yellow')
    box(p, (0, 0, 0.45), *O, 2.05, 0.47, 0.035, 'marble')
    return p

def _kain(a, C, m='early_kain_jemur'):
    """Lembar kain dari kisi titik C (I x J x 3), dua muka tipis."""
    a.sheet(np.asarray(C), m, None, True)

def _p_naungan_kain():
    """Naungan kain/wol di empat tiang (3,2 x 2,4 m), melendut di tengah, tepi menggantung."""
    a = Acc(); rng = random.Random(21); x = np.linspace(-1.6, 1.6, 9); y = np.linspace(-1.2, 1.2, 7); X, Y = np.meshgrid(x, y, indexing='ij')
    Z = 1.85 - 0.22 * np.cos(X / 1.6 * np.pi / 2) * np.cos(Y / 1.2 * np.pi / 2) - 0.05 * (np.abs(X) < 1.3) * (np.abs(Y) > 1.0) + 0.02 * np.sin(5 * X + 3 * Y)
    _kain(a, np.stack([X, Y, Z], -1))
    for sx in (-1, 1):
        for sy in (-1, 1):
            tube(a, (sx * 1.58, sy * 1.18, -0.03), (rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 1), [0, 1.95], [0.04, 0.03], 6, 'wood')
    return a

def _p_naungan_b():
    """Naungan pelepah besar ('arisy 3,6 x 2,6 m): enam tiang, balok, tikar pelepah bertumpuk tak rata."""
    p = Part(); rng = random.Random(22)
    for x in (-1.6, 0.0, 1.6):
        for y in (-1.1, 1.1):
            tube(p, (x, y, -0.05), (rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), 1), [0, 1.95], [0.065, 0.05], 6, 'palm_wood')
    for y in (-1.1, 1.1):
        tube(p, (-1.85, y, 1.90), (1, 0, 0), [0, 3.7], [0.055, 0.05], 6, 'palm_wood')
    for k in range(17):
        x = -1.8 + 3.6 * (k + 0.5) / 17; a = math.pi / 2 + rng.uniform(-0.12, 0.12); L = rng.uniform(1.25, 1.55)
        box(p, (x + rng.uniform(-0.05, 0.05), rng.uniform(-0.12, 0.12), 1.99 + 0.02 * (k % 3)), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1), L, rng.uniform(0.11, 0.17), 0.012, 'palm_frond')
    return p

def _p_jemuran():
    """Tali jemuran 3,4 m dengan empat helai kain di antara dua tiang."""
    a = Acc(); rng = random.Random(23)
    for sx in (-1, 1):
        tube(a, (sx * 1.7, 0, -0.03), (sx * 0.05, 0, 1), [0, 1.65], [0.035, 0.028], 6, 'wood')
    x = np.linspace(-1.75, 1.75, 9); zt = lambda q: 1.55 - 0.10 * (1 - (q / 1.75) ** 2)
    for p, q in zip(x[:-1], x[1:]):
        d = np.array([q - p, 0, zt(q) - zt(p)]); tube(a, (p, 0, zt(p)), d, [0, float(np.linalg.norm(d))], [0.008, 0.008], 4, 'rope')
    x0 = -1.5
    for k in range(4):
        w = rng.uniform(0.45, 0.85); h = rng.uniform(0.7, 1.25); X = np.linspace(x0, min(x0 + w, 1.55), 6); T = np.linspace(-1, 1, 9)
        C = np.array([[(xx, 0.012 * np.sign(tt) + 0.10 * tt * abs(tt) * math.sin(6 * xx + k), zt(xx) - abs(tt) * h * (1.0 if tt < 0 else 0.85)) for tt in T] for xx in X]); _kain(a, C)
        x0 += w + rng.uniform(0.04, 0.2)
        if x0 > 1.2: break
    return a

def _p_kurma_jemur():
    a = _p_tikar(92); rng = random.Random(24); n = 11; V = [(0, 0, 0.075)] + [(0.40 * math.cos(TAU * k / n) * rng.uniform(0.85, 1.1), 0.72 * math.sin(TAU * k / n) * rng.uniform(0.85, 1.1), 0.02) for k in range(n)]
    a.add(V, [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)], 'early_kurma', True)
    return a

def _p_kayu_bakar():
    """Tumpukan kayu bakar dan ranting."""
    p = Part(); rng = random.Random(25)
    for k in range(26):
        y = rng.uniform(-0.5, 0.5); z = 0.05 + 0.5 * rng.random() * (1 - abs(y) / 0.62); a = rng.uniform(-0.25, 0.25); L = rng.uniform(0.7, 1.25); r = rng.uniform(0.02, 0.045)
        tube(p, (-L / 2 + rng.uniform(-0.1, 0.1), y, z), (math.cos(a), math.sin(a), rng.uniform(-0.08, 0.08)), [0, L], [r, r * 0.7], 5, 'wood' if k % 3 else 'palm_wood')
    return p

def _p_tannur():
    """Tungku roti tanah liat di atas alas lumpur, mulut berjelaga."""
    p = Part(); lathe(p, [(0.55, -0.02), (0.52, 0.10), (0.40, 0.14), (0.42, 0.30), (0.38, 0.55), (0.28, 0.70), (0.25, 0.72)], 14, 'mud')
    lathe(p, [(0.24, 0.715), (0.22, 0.73)], 14, 'early_gelap'); return p

def _p_sekat():
    """Dinding sekat rendah di atap (3 m, tinggi +-0,8 m), puncak tak rata."""
    a = Acc(); rng = random.Random(26); x = np.linspace(-1.5, 1.5, 9); P0 = []
    for q in x:
        h = 0.78 + 0.05 * math.sin(2.7 * q) + rng.uniform(-0.03, 0.03) - (0.16 if q > 1.2 else 0); w = 0.11 + rng.uniform(-0.01, 0.01)
        P0.append([(q, -w - 0.02, -0.02), (q, -w, 0.4), (q, -w + 0.02, h - 0.04), (q, 0, h), (q, w - 0.02, h - 0.04), (q, w, 0.4), (q, w + 0.02, -0.02)])
    a.sheet(np.array(P0), 'mud', None, False)
    b = len(a.V); a.f(tuple(range(b - 63, b - 56)), 'mud'); a.f(tuple(reversed(range(b - 7, b))), 'mud'); return a

def _p_pagar_pelepah():
    """Kisi pelepah penutup pandangan di atas parapet (2,2 m x 0,9 m), helai tegak tak sama tinggi."""
    p = Part(); rng = random.Random(27)
    for k in range(30):
        x = -1.1 + 2.2 * (k + 0.5) / 30; h = rng.uniform(0.72, 1.0); a = rng.uniform(-0.05, 0.05)
        box(p, (x + a * h / 2, rng.uniform(-0.01, 0.01), h / 2 - 0.05), (1, 0, 0), (0, 1, 0), (a, 0, 1), 0.030, 0.007, h / 2, 'early_pelepah_tua')
    for z in (0.18, 0.60):
        tube(p, (-1.15, 0.02, z), (1, 0, 0), [0, 2.3], [0.016, 0.014], 5, 'palm_wood')
    return p

def _p_tumpuk_bata():
    """Tumpukan bata lumpur untuk perbaikan."""
    p = Part(); rng = random.Random(28)
    for lz in range(4):
        for i in range(4):
            for j in range(2):
                if lz == 3 and rng.random() < 0.5: continue
                a = rng.uniform(-0.05, 0.05); box(p, (-0.38 + 0.25 * i + rng.uniform(-.01, .01), -0.2 + 0.4 * j, 0.055 + 0.11 * lz), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1), 0.115, 0.19, 0.052, 'mud')
    return p

def _p_lubang():
    """Lubang naik ke atap: bibir lumpur, bukaan gelap, tutup papan terbuka, ujung tangga."""
    p = Part(); O = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    for c, h in (((0, -0.55, 0.09), (0.62, 0.09, 0.12)), ((0, 0.55, 0.09), (0.62, 0.09, 0.12)), ((-0.55, 0, 0.09), (0.09, 0.5, 0.12)), ((0.55, 0, 0.09), (0.09, 0.5, 0.12))):
        box(p, c, *O, *h, 'mud')
    box(p, (0, 0, 0.03), *O, 0.47, 0.47, 0.03, 'early_gelap')
    box(p, (0.0, 0.72, 0.36), (1, 0, 0), (0, 0.45, 0.89), (0, -0.89, 0.45), 0.48, 0.42, 0.022, 'palm_wood')
    for x in (-0.2, 0.2):
        tube(p, (x, -0.25, 0.0), (0, 0.18, 1), [0, 0.85], [0.028, 0.025], 6, 'palm_wood')
    for z in (0.25, 0.55):
        tube(p, (-0.24, -0.25 + 0.18 * z, z), (1, 0, 0), [0, 0.48], [0.018, 0.018], 5, 'palm_wood')
    return p

BUILDERS = {'balok': lambda: _p_balok(1), 'balok_b': lambda: _p_balok(2), 'kendi': _p_kendi, 'kendi_b': _p_kendi_b,
            'keranjang': _p_keranjang, 'bangku': _p_bangku, 'batu_naik': _p_batu_naik, 'tiang_tambat': _p_tiang_tambat,
            'lampu': _p_lampu, 'pelepah': _p_pelepah, 'tangga': _p_tangga, 'kasau': _p_kasau,
            'tiang_serambi': _p_tiang_serambi, 'talang': _p_talang, 'naungan': _p_naungan}
for _i, _k in enumerate(('bantal', 'cabang', 'sengkang', 'tebal', 'cabang', 'bantal')):
    BUILDERS[f'tiang_u{_i}'] = lambda i=_i, k=_k: _p_tiang_kurma(31 + 7 * i, k)
for _i in range(3):
    BUILDERS[f'balok_u{_i}'] = lambda i=_i: _p_balok_kurma(50 + i)
    BUILDERS[f'kasau_u{_i}'] = lambda i=_i: _p_kasau_kasar(60 + i)
    BUILDERS[f'rumbai{_i}'] = lambda i=_i: _p_rumbai(70 + i)
    BUILDERS[f'batu_puncak{_i}'] = lambda i=_i: _p_batu_puncak(80 + i)
for _i in range(2):
    BUILDERS[f'tikar{_i}'] = lambda i=_i: _p_tikar(90 + i)
    BUILDERS[f'tiang_z{_i}'] = lambda i=_i: _p_tiang_persegi(95 + i)
    BUILDERS[f'balok_z{_i}'] = lambda i=_i: _p_balok_persegi(98 + i)
BUILDERS.update(tikar_gulung=_p_tikar_gulung, lampu_gantung=_p_lampu_gantung, gentong=_p_gentong, kolom=_p_kolom, lengkung=_p_lengkung,
                plafon=_p_plafon, pilaster=_p_pilaster, bilah=_p_bilah, ambang=_p_ambang, pelepah_ikat=_p_pelepah_ikat,
                naungan_kain=_p_naungan_kain, naungan_b=_p_naungan_b, jemuran=_p_jemuran, kurma_jemur=_p_kurma_jemur, kayu_bakar=_p_kayu_bakar,
                tannur=_p_tannur, sekat=_p_sekat, pagar_pelepah=_p_pagar_pelepah, tumpuk_bata=_p_tumpuk_bata, lubang=_p_lubang)
SERAT_X = ('balok', 'balok_b', 'kasau', 'talang', 'pelepah', 'balok_u0', 'balok_u1', 'balok_u2', 'kasau_u0', 'kasau_u1', 'kasau_u2',
           'balok_z0', 'balok_z1', 'lengkung', 'bilah', 'pelepah_ikat', 'kayu_bakar')          # serat kayu menyusur X lokal
SERAT_Y = ('naungan', 'naungan_b', 'rumbai0', 'rumbai1', 'rumbai2', 'plafon')

def part(kind):
    """Geometri purwarupa (untuk disalin nyata ke rumah physika)."""
    return PROTO['parts'][kind]

def make_protos():
    """Koleksi purwarupa 'early_proto' (tidak ditautkan ke adegan; hanya dirender lewat instans) dan node GN."""
    if PROTO.get('coll') and PROTO['coll'].name in bpy.data.collections:
        return PROTO
    coll = bpy.data.collections.new('early_proto')
    coll.use_fake_user = True
    parts = {}
    for i, k in enumerate(KINDS):
        pr = BUILDERS[k](); parts[k] = pr
        a = Acc(); a.V, a.F, a.FM, a.FS = list(pr.V), list(pr.F), list(pr.FM), list(pr.FS)
        a.UVB, a.AT = getattr(pr, 'UVB', []), getattr(pr, 'AT', {})
        ob = a.to_object(f'early_p{i:02d}_{k}', coll, origin=(0.0, 0.0, 0.0))
        if k in SERAT_X:
            ob['serat'] = (1.0, 0.0, 0.0)          # arah serat kayu/pelepah (konvensi detail/materials.py)
        elif k in SERAT_Y:
            ob['serat'] = (0.0, 1.0, 0.0)
    PROTO.update(coll=coll, parts=parts, group=_gn_group(coll), group_tumbuh=_gn_group(coll, True))
    return PROTO

def _gn_group(coll, tumbuh=False):
    """Node 'early_sebar': titik lepas bertanda early_inst -> instans purwarupa (inst_id, inst_rot, inst_scl).
    tumbuh: 'early_sebar_tumbuh', skala instans naik 0 -> 1 selama 12 frame sejak atribut 'mulai' (node Scene Time)."""
    ng = bpy.data.node_groups.new('early_sebar_tumbuh' if tumbuh else 'early_sebar', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, Lk = ng.nodes, ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    def attr(name, typ):
        a = N.new('GeometryNodeInputNamedAttribute'); a.data_type = typ; a.inputs['Name'].default_value = name
        return a.outputs['Attribute']
    sep = N.new('GeometryNodeSeparateGeometry'); sep.domain = 'POINT'
    Lk.new(gi.outputs[0], sep.inputs['Geometry']); Lk.new(attr('early_inst', 'BOOLEAN'), sep.inputs['Selection'])
    m2p = N.new('GeometryNodeMeshToPoints'); Lk.new(sep.outputs['Selection'], m2p.inputs['Mesh'])
    ci = N.new('GeometryNodeCollectionInfo'); ci.transform_space = 'ORIGINAL'
    ci.inputs['Collection'].default_value = coll
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    iop = N.new('GeometryNodeInstanceOnPoints')
    Lk.new(m2p.outputs['Points'], iop.inputs['Points']); Lk.new(ci.outputs[0], iop.inputs['Instance'])
    iop.inputs['Pick Instance'].default_value = True
    Lk.new(attr('inst_id', 'INT'), iop.inputs['Instance Index'])
    rot = attr('inst_rot', 'FLOAT_VECTOR')
    try:
        e2r = N.new('FunctionNodeEulerToRotation'); Lk.new(rot, e2r.inputs[0]); Lk.new(e2r.outputs[0], iop.inputs['Rotation'])
    except RuntimeError:
        Lk.new(rot, iop.inputs['Rotation'])
    scl = attr('inst_scl', 'FLOAT_VECTOR')
    if tumbuh:
        fr = N.new('GeometryNodeInputSceneTime').outputs['Frame']
        d = N.new('ShaderNodeMath'); d.operation = 'SUBTRACT'; Lk.new(fr, d.inputs[0]); Lk.new(attr('mulai', 'FLOAT'), d.inputs[1])
        mr = N.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; mr.inputs['From Max'].default_value = 12.0
        Lk.new(d.outputs[0], mr.inputs['Value'])
        gt = N.new('FunctionNodeCompare'); gt.data_type = 'FLOAT'; gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.01
        Lk.new(mr.outputs[0], gt.inputs[0]); Lk.new(gt.outputs[0], iop.inputs['Selection'])
        vm = N.new('ShaderNodeVectorMath'); vm.operation = 'SCALE'; Lk.new(scl, vm.inputs[0]); Lk.new(mr.outputs[0], vm.inputs['Scale']); scl = vm.outputs[0]
    Lk.new(scl, iop.inputs['Scale'])
    join = N.new('GeometryNodeJoinGeometry')
    Lk.new(iop.outputs['Instances'], join.inputs[0]); Lk.new(sep.outputs['Inverted'], join.inputs[0])
    Lk.new(join.outputs[0], go.inputs[0])
    return ng
