"""Grey-box kiswah: a cloth shell per state, dropping from above (object origin at the roof edge).

Schedule (atlas_data.json): striped from the start -> white drops 7-9 -> white lifts +-13 -> red drops 14.7-16.5
-> (plan changes 17.5-18.3) -> black drops 27.3-29.2, the abstract gold belt and door curtain follow.
"""
import math
import bmesh
import bpy
from lib import era, geo
from lib.mats import M
from greybox import kaaba

NAME = 'kiswah'
GAP = 0.06          # shell thickness outside the wall
BOTTOM = 0.3        # cloth stops above the syadzarwan [shadharwan]

def _shell(name, state, mat, coll, z_lo=BOTTOM, z_hi=None, gap=GAP):
    poly = kaaba.plan(state); h = kaaba.height(state)
    cx = sum(p[0] for p in poly) / 4; cy = sum(p[1] for p in poly) / 4
    k = 1 + gap / 7.3
    big = [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in poly]
    top = (z_hi if z_hi is not None else h + 0.03)
    ob = geo.prism(name, big, top - z_lo, z0=0.0, mat=mat, collection=coll)
    # the cloth covers only the walls: no top or bottom cap. A top cap coinciding with another shell or the roof
    # makes the roof look pitch black (they block each other's light), seen in the stage 3 still at 7.5 s.
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal.z) > 0.9], context='FACES')
    bm.to_mesh(ob.data); bm.free()
    for v in ob.data.vertices:          # object origin at the top edge -> dropping = Z scale from 0 to 1
        v.co.z -= (top - z_lo)
    ob.location.z = top
    return ob

def _drop(ob, t0, t1):
    ob.scale.z = 0.001; ob.keyframe_insert('scale', index=2, frame=era.frame(t0))
    ob.scale.z = 1.0; ob.keyframe_insert('scale', index=2, frame=era.frame(t1))

def _lift(ob, t0, t1):
    ob.scale.z = 1.0; ob.keyframe_insert('scale', index=2, frame=era.frame(t0))
    ob.scale.z = 0.001; ob.keyframe_insert('scale', index=2, frame=era.frame(t1))

def _vis(ob, t_in, t_out):
    era.span(ob, t_in=t_in, t_out=t_out, mode_in='pop', mode_out='pop')

def build(scene):
    coll = geo.coll(NAME)
    tz, th = kaaba.T_ZUBAIR + 0.6, kaaba.T_HAJJAJ + 0.8
    s = _shell('kiswah_bergaris', 'quraisy', M('kiswah_stripe'), coll); _vis(s, None, 9.2)
    w = _shell('kiswah_putih', 'quraisy', M('kiswah_white'), coll, z_lo=BOTTOM - 0.02, gap=0.09)
    _vis(w, 7.0, 13.4); _drop(w, 7.0, 9.0); _lift(w, 12.6, 13.4)
    r1 = _shell('kiswah_merah_zubair', 'zubair', M('kiswah_red'), coll); _vis(r1, 14.7, th); _drop(r1, 14.7, 16.5)
    r2 = _shell('kiswah_merah', 'now', M('kiswah_red'), coll); _vis(r2, th, 29.8)
    b = _shell('kiswah_hitam', 'now', M('kiswah_black'), coll, z_lo=BOTTOM - 0.02, gap=0.09); _vis(b, 27.3, None); _drop(b, 27.3, 29.2)
    belt = _shell('sabuk_emas', 'now', M('gold'), coll, z_lo=8.95, z_hi=9.9, gap=0.13)
    _vis(belt, 29.6, None)
    # abstract door curtain (sitara) in front of the present-day door, following the black cloth
    sh, iq, aw, ym = kaaba.plan('now')
    c = (iq[0] + (aw[0] - iq[0]) * 0.82, iq[1] + (aw[1] - iq[1]) * 0.82)
    ang = math.degrees(math.atan2(aw[1] - iq[1], aw[0] - iq[0]))
    sit = geo.box('sitara', 2.6, 0.08, 4.4, (c[0] + 0.75 * 0.83, c[1] + 0.75 * 0.55, 1.6), ang, M('gold'), coll)
    _vis(sit, 29.8, None)
