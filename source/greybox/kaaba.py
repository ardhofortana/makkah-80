"""Ka'bah kotak abu-abu: tiga keadaan bangunan, pintu per zaman, Hijr, mizab, Maqam, Zamzam (BRIEF bagian 3-4).

Denah kini dari OSM (lib/coords.KAABA_CORNERS). Ibnu Zubair: dinding NE dan SW diperpanjang 3,1 m ke NW.
Ka'bah tidak pernah masuk physika dan tidak pernah rusak (aturan 13).
"""
import math
import bpy
from lib import era, geo, osm
from lib.coords import KAABA_CORNERS as C, CUBIT
from lib.mats import M

NAME = 'kaaba'
H_QURAISY, H_NOW = 18 * CUBIT, 13.1
T_ZUBAIR, T_HAJJAJ = 12.0, 17.5          # pergantian bentuk (detik film)
EXT = 3.1                                # perpanjangan Ibnu Zubair ke arah NW

def _add(p, b, d):
    r = math.radians(b); return (p[0] + d * math.sin(r), p[1] + d * math.cos(r))

def plan(state):
    """Cincin denah (searah jarum jam dari atas): shami, iraqi, aswad, yamani."""
    sh, iq, aw, ym = C['shami'], C['iraqi'], C['aswad'], C['yamani']
    if state == 'zubair':
        iq = _add(iq, 326.3, EXT); sh = _add(sh, 326.4, EXT)
    return [sh, iq, aw, ym]

def height(state):
    return H_QURAISY if state == 'quraisy' else H_NOW

def _lerp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

def _door(name, wall_a, wall_b, u, width, z0, h, mat, coll, depth=0.5):
    """Kotak pintu menempel di dinding antara wall_a -> wall_b, pada posisi u (0..1)."""
    c = _lerp(wall_a, wall_b, u)
    dx, dy = wall_b[0] - wall_a[0], wall_b[1] - wall_a[1]
    ang = math.degrees(math.atan2(dy, dx))
    nx, ny = dy / math.hypot(dx, dy), -dx / math.hypot(dx, dy)   # normal keluar (cincin searah jarum jam)
    ob = geo.box(name, width, depth, h, (c[0] + nx * 0.12, c[1] + ny * 0.12, z0), ang, mat, coll)
    return ob

def _key_vis(ob, t_in, t_out):
    era.span(ob, t_in=t_in, t_out=t_out, mode_in='pop', mode_out='pop')

def build(scene):
    coll = geo.coll(NAME)
    # Badan bangunan
    q = geo.prism('kabah_quraisy', plan('quraisy'), H_QURAISY, mat=M('kaaba_stone'), collection=coll)
    _key_vis(q, None, T_ZUBAIR + 0.6)
    z = geo.prism('kabah_zubair', plan('zubair'), H_NOW, mat=M('kaaba_stone'), collection=coll)
    # tumbuh dari tinggi Quraisy ke 13,1 m saat kain putih terangkat
    _key_vis(z, T_ZUBAIR + 0.6, T_HAJJAJ + 0.8)
    z.scale.z = H_QURAISY / H_NOW; z.keyframe_insert('scale', index=2, frame=era.frame(T_ZUBAIR + 0.6))
    z.scale.z = 1.0; z.keyframe_insert('scale', index=2, frame=era.frame(T_ZUBAIR + 1.6))
    n = geo.prism('kabah_kini', plan('now'), H_NOW, mat=M('kaaba_stone'), collection=coll)
    _key_vis(n, T_HAJJAJ + 0.8, None)
    # Pintu
    sh, iq, aw, ym = plan('now')
    d_q = _door('pintu_quraisy', iq, aw, 0.82, 1.9, 1.94, 2.9, M('wood'), coll); _key_vis(d_q, None, T_ZUBAIR + 0.6)
    szh, izq, _, _ = plan('zubair')
    d_ze = _door('pintu_zubair_timur', izq, aw, 0.86, 1.9, 0.0, 11 * CUBIT, M('wood'), coll)
    d_zw = _door('pintu_zubair_barat', ym, szh, 0.14, 1.9, 0.0, 11 * CUBIT, M('wood'), coll)
    for d in (d_ze, d_zw):
        _key_vis(d, T_ZUBAIR + 0.6, T_HAJJAJ + 0.8)
    d_h = _door('pintu_kini', iq, aw, 0.82, 1.9, 2.22, 3.1, M('wood'), coll); _key_vis(d_h, T_HAJJAJ + 0.8, 30.0)
    d_g = _door('pintu_emas', iq, aw, 0.82, 1.9, 2.22, 3.1, M('gold'), coll); _key_vis(d_g, 30.0, None)
    # Syadzarwan (tiga sisi, bukan sisi Hijr) dari masa al-Hajjaj
    base = []
    for a, b in ((iq, aw), (aw, ym), (ym, sh)):
        L = math.dist(a, b); c = _lerp(a, b, 0.5); ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        base.append(geo.box('syadzarwan', L, 0.6, 0.35, (c[0] + nx * 0.3, c[1] + ny * 0.3, 0), ang, M('marble'), coll))
    sz = geo.join(base, 'syadzarwan'); _key_vis(sz, T_HAJJAJ + 0.8, None)
    # Hajar Aswad: bingkai perak kecil di sudut timur
    geo.box('hajar_aswad', 0.5, 0.25, 0.5, (aw[0] + 0.1, aw[1] - 0.05, 1.1), 56.3, M('marble'), coll)
    # Hijr (OSM way 315911894), tinggi 1,3 m, semua zaman
    geo.prism('hijr', osm.way_xy(315911894), 1.3, mat=M('marble'), collection=coll)
    # Mizab di tengah puncak dinding NW, menjorok 2 m
    m = _lerp(sh, iq, 0.5)
    for nm, hh, t_in, t_out in (('mizab_awal', H_QURAISY, None, T_ZUBAIR + 0.6), ('mizab', H_NOW, T_HAJJAJ + 0.8, None)):
        ob = geo.box(nm, 0.3, 2.6, 0.25, (m[0] - 0.9 * math.sin(math.radians(326.3)) * -1, m[1] + 0.9 * math.cos(math.radians(326.3)), hh - 0.4), 56.3, M('gold'), coll)
        _key_vis(ob, t_in, t_out)
    # Maqam Ibrahim (OSM way 473301379)
    mq = osm.way_xy(473301379); mx = sum(p[0] for p in mq) / len(mq); my = sum(p[1] for p in mq) / len(mq)
    s0 = geo.box('maqam_batu', 0.9, 0.9, 0.9, (mx, my, 0), 0, M('stone_dark'), coll); _key_vis(s0, None, 30.5)
    b1 = geo.box('maqam_utsmani', 3.2, 3.2, 4.2, (mx, my, 0), 56.3, M('plaster'), coll)
    d1 = geo.dome('maqam_utsmani_kubah', 1.7, (mx, my, 4.2), seg=10, mat=M('dome_white'), collection=coll)
    for ob in (b1, d1):
        era.span(ob, t_in=30.5, t_out=56.0, mode_in='grow', mode_out='sink', dur_in=1.0, dur_out=0.8)
    s2 = geo.cylinder('maqam_kini', 0.75, 2.6, (mx, my, 0), seg=8, mat=M('gold'), collection=coll)
    d2 = geo.dome('maqam_kini_kubah', 0.75, (mx, my, 2.6), seg=8, mat=M('gold'), collection=coll)
    for ob in (s2, d2):
        era.span(ob, t_in=56.0, mode_in='grow', dur_in=0.8)
    # Bangunan Zamzam masa Utsmani (posisi perkiraan, BRIEF ✱): +-21 m arah 100°
    zx, zy = 21 * math.sin(math.radians(100)), 21 * math.cos(math.radians(100))
    zb = geo.box('zamzam', 8.0, 8.0, 6.0, (zx, zy, 0), 56.3, M('plaster'), coll)
    zd = geo.dome('zamzam_kubah', 3.2, (zx, zy, 6.0), seg=10, mat=M('dome_white'), collection=coll)
    for ob in (zb, zd):
        era.span(ob, t_in=31.0, t_out=57.0, mode_in='grow', mode_out='sink', dur_in=1.0, dur_out=0.8)
