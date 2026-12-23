"""Grey-box Ka'bah: three building states, doors per period, Hijr, mizab, Maqam, Zamzam (BRIEF sections 3-4).

Present-day plan from OSM (lib/coords.KAABA_CORNERS). Ibn al-Zubayr: NE and SW walls extended 3.1 m to the NW.
The Ka'bah never enters physika and is never damaged (rule 13).
"""
import math
import bpy
from lib import era, geo, osm
from lib.coords import KAABA_CORNERS as C, CUBIT
from lib.mats import M

NAME = 'kaaba'
H_QURAISY, H_NOW = 18 * CUBIT, 13.1
T_ZUBAIR, T_HAJJAJ = 12.0, 17.5          # change of form (film seconds)
EXT = 3.1                                # Ibn al-Zubayr's extension toward the NW

def _add(p, b, d):
    r = math.radians(b); return (p[0] + d * math.sin(r), p[1] + d * math.cos(r))

def plan(state):
    """Plan ring (clockwise from above): shami, iraqi, aswad, yamani."""
    sh, iq, aw, ym = C['shami'], C['iraqi'], C['aswad'], C['yamani']
    if state == 'zubair':
        iq = _add(iq, 326.3, EXT); sh = _add(sh, 326.4, EXT)
    return [sh, iq, aw, ym]

def height(state):
    return H_QURAISY if state == 'quraisy' else H_NOW

def _lerp(a, b, u):
    return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)

def _door(name, wall_a, wall_b, u, width, z0, h, mat, coll, depth=0.5):
    """Door box flush against the wall from wall_a -> wall_b, at position u (0..1)."""
    c = _lerp(wall_a, wall_b, u)
    dx, dy = wall_b[0] - wall_a[0], wall_b[1] - wall_a[1]
    ang = math.degrees(math.atan2(dy, dx))
    nx, ny = dy / math.hypot(dx, dy), -dx / math.hypot(dx, dy)   # outward normal (clockwise ring)
    ob = geo.box(name, width, depth, h, (c[0] + nx * 0.12, c[1] + ny * 0.12, z0), ang, mat, coll)
    return ob

def _key_vis(ob, t_in, t_out):
    era.span(ob, t_in=t_in, t_out=t_out, mode_in='pop', mode_out='pop')

def build(scene):
    coll = geo.coll(NAME)
    # Building body
    q = geo.prism('kabah_quraisy', plan('quraisy'), H_QURAISY, mat=M('kaaba_stone'), collection=coll)
    _key_vis(q, None, T_ZUBAIR + 0.6)
    z = geo.prism('kabah_zubair', plan('zubair'), H_NOW, mat=M('kaaba_stone'), collection=coll)
    # grows from the Qurayshi height to 13.1 m as the white cloth lifts
    _key_vis(z, T_ZUBAIR + 0.6, T_HAJJAJ + 0.8)
    z.scale.z = H_QURAISY / H_NOW; z.keyframe_insert('scale', index=2, frame=era.frame(T_ZUBAIR + 0.6))
    z.scale.z = 1.0; z.keyframe_insert('scale', index=2, frame=era.frame(T_ZUBAIR + 1.6))
    n = geo.prism('kabah_kini', plan('now'), H_NOW, mat=M('kaaba_stone'), collection=coll)
    _key_vis(n, T_HAJJAJ + 0.8, None)
    # Doors
    sh, iq, aw, ym = plan('now')
    d_q = _door('pintu_quraisy', iq, aw, 0.82, 1.9, 1.94, 2.9, M('wood'), coll); _key_vis(d_q, None, T_ZUBAIR + 0.6)
    szh, izq, _, _ = plan('zubair')
    d_ze = _door('pintu_zubair_timur', izq, aw, 0.86, 1.9, 0.0, 11 * CUBIT, M('wood'), coll)
    d_zw = _door('pintu_zubair_barat', ym, szh, 0.14, 1.9, 0.0, 11 * CUBIT, M('wood'), coll)
    for d in (d_ze, d_zw):
        _key_vis(d, T_ZUBAIR + 0.6, T_HAJJAJ + 0.8)
    d_h = _door('pintu_kini', iq, aw, 0.82, 1.9, 2.22, 3.1, M('wood'), coll); _key_vis(d_h, T_HAJJAJ + 0.8, 30.0)
    d_g = _door('pintu_emas', iq, aw, 0.82, 1.9, 2.22, 3.1, M('gold'), coll); _key_vis(d_g, 30.0, None)
    # Syadzarwan [shadharwan, base plinth] (three sides, not the Hijr side) from the time of al-Hajjaj
    base = []
    for a, b in ((iq, aw), (aw, ym), (ym, sh)):
        L = math.dist(a, b); c = _lerp(a, b, 0.5); ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        base.append(geo.box('syadzarwan', L, 0.6, 0.35, (c[0] + nx * 0.3, c[1] + ny * 0.3, 0), ang, M('marble'), coll))
    sz = geo.join(base, 'syadzarwan'); _key_vis(sz, T_HAJJAJ + 0.8, None)
    # Hajar Aswad [Black Stone]: small silver frame at the east corner
    geo.box('hajar_aswad', 0.5, 0.25, 0.5, (aw[0] + 0.1, aw[1] - 0.05, 1.1), 56.3, M('marble'), coll)
    # Hijr (OSM way 315911894), 1.3 m high, all periods
    geo.prism('hijr', osm.way_xy(315911894), 1.3, mat=M('marble'), collection=coll)
    # Mizab [roof spout] at the middle of the top of the NW wall, protruding 2 m
    m = _lerp(sh, iq, 0.5)
    for nm, hh, t_in, t_out in (('mizab_awal', H_QURAISY, None, T_ZUBAIR + 0.6), ('mizab', H_NOW, T_HAJJAJ + 0.8, None)):
        ob = geo.box(nm, 0.3, 2.6, 0.25, (m[0] - 0.9 * math.sin(math.radians(326.3)) * -1, m[1] + 0.9 * math.cos(math.radians(326.3)), hh - 0.4), 56.3, M('gold'), coll)
        _key_vis(ob, t_in, t_out)
    # Maqam Ibrahim (OSM way 473301379)
    mq = osm.way_xy(473301379); mx = sum(p[0] for p in mq) / len(mq); my = sum(p[1] for p in mq) / len(mq)
    s0 = geo.box('maqam_batu', 0.9, 0.9, 0.9, (mx, my, 0), 0, M('stone_dark'), coll); _key_vis(s0, None, 30.5)
    # The Ottoman Maqam Ibrahim building (30.5-56 s) is made by the courtyard module (plan.COURT_BLDG, note in plan.py)
    s2 = geo.cylinder('maqam_kini', 0.75, 2.6, (mx, my, 0), seg=8, mat=M('gold'), collection=coll)
    d2 = geo.dome('maqam_kini_kubah', 0.75, (mx, my, 2.6), seg=8, mat=M('gold'), collection=coll)
    for ob in (s2, d2):
        era.span(ob, t_in=56.0, mode_in='grow', dur_in=0.8)
    # The Zamzam building and Maqam Shafi'i (35.3-57 s) are made by the courtyard module (plan.COURT_BLDG['zamzam'])
