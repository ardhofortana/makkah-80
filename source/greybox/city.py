"""Modern city grey-box (BRIEF sections 6, 7, 10, 13): OSM buildings, procedural infill, roads, night lights.

Contents:
- Every OSM building outside the mosque and plaza (relations 1472531, 9331006, 9331009) and outside Abraj (abraj module)
  is extruded to `height`, or `building:levels` x 3.5 m, or a default height by distance from the Ka'bah.
- Procedural infill for the unmapped city: blocks in the gaps between OSM roads, out to r = R_FILL, not on roads,
  not on slopes > MAX_SLOPE, not in mosque/plaza/Abraj. Height by distance, plus tower clusters (TOWER_CLUSTERS,
  placed by projecting an HD dusk photo used as reference with the matchmove camera) and the density of tall OSM buildings.
  Outside R_FILL, within the view wedge of the final camera, there is a sparser far infill (FAR_*), so the carpet of lights
  reaches the horizon as in the dusk photo.
- Roads: thin dark ribbons following OSM roads (layer >= 0, not tunnels), width by class, draped on the terrain;
  bridges are straight between their ends. They appear from 55 s (the OSM geometry itself is not a perfect ring).
- Night 72-78 s: local materials with emission keyed 0 -> full: warm windows (random pattern per floor on the facade),
  orange sodium street lamps mixed with white LED (small dots at the road edge).
Appearance time per point from lib/citytime.modern_in. citytime treats the whole box Z_WEST_PLAZA/Z_NORTH/... as
plaza; OSM buildings that really stand there (Jabal Omar hotels) get a fallback time (city_t).
Buildings under a lowered hill cap (bulbul 63-65, omar 66-69.5; build_animatic.terrain_objs) wait for the cap to come down.
Merged per (0.5 s time bucket, TILE m tile), object origin at the lowest base; far infill and roads use larger tiles.
Data © OpenStreetMap contributors, ODbL.
"""
import math, random
import numpy as np
import bpy
from lib import era, geo, osm, terrain, citytime
from lib.mats import M

NAME = 'city'
SEED = 6180
R_FILL = 3000.0          # radius of the procedural infill (m from the Ka'bah)
CELL = 4.0               # infill raster cell
MAX_SLOPE = 23.0         # degrees
RELIEF = (35.0, 55.0)    # height above the nearest valley floor (min. terrain within r 300 m): the infill thins out then stops.
                         # The rocky hills near the Haram (Abu Qubais, Khandama) are empty as in the dusk photo.
TILE = 500.0             # building merge tile
TBUCKET = 0.5            # time bucket (s)
FAR_TILE, FAR_TBUCKET = 2000.0, 1.0      # far infill: larger tile and bucket
ROAD_TILE, ROAD_TBUCKET = 1500.0, 1.0    # roads only 'pop', so a 1 s bucket is enough
STOREY = 3.5
GROW = 1.5               # growth duration (s)
NIGHT = (72.0, 78.0)     # lights come on
ROAD_T0 = 55.0
T_LATEST = 69.8          # the whole modern city has appeared before 70 s
MOSQUE_RELS = ('1472531', '9331006', '9331009')
CAPS_DROP = {'bulbul': (63.0, 2.0), 'omar': (66.0, 3.5)}   # build_animatic.terrain_objs: (t_out, dur), drop 70 x 1.05 m
CAP_DEPTH = 70.0 * 1.05
# final camera (lib/camera.FINAL_*): view wedge for the far infill
FAR_R = 6500.0
FAR_YAW = (170.0, 256.0)
FAR_SPACING = 34.0

# full width (m), material (0 asphalt, 1 pedestrian street: 'modern'), lamp spacing (m, 0 = none), both sides?, white LED share
ROADS = {
    'motorway':      (13.0, 0, 38, True, 0.85), 'motorway_link': (8.0, 0, 38, False, 0.85),
    'trunk':         (12.0, 0, 36, True, 0.6),  'trunk_link':    (7.0, 0, 36, False, 0.6),
    'primary':       (12.0, 0, 34, True, 0.35), 'primary_link':  (7.0, 0, 34, False, 0.35),
    'secondary':     (10.0, 0, 36, True, 0.3),  'secondary_link': (7.0, 0, 36, False, 0.3),
    'tertiary':      (9.0, 0, 40, True, 0.25),  'tertiary_link': (6.0, 0, 40, False, 0.25),
    'unclassified':  (7.0, 0, 55, False, 0.2),  'residential':   (6.5, 0, 55, False, 0.2),
    'road':          (6.5, 0, 55, False, 0.2),  'living_street': (5.0, 0, 60, False, 0.2),
    'service':       (4.5, 0, 0, False, 0.2),   'pedestrian':    (5.0, 1, 30, False, 0.7),
}
SETBACK = 3.0            # pavement: infill does not reach the road edge

# Tower clusters (x, y, sigma m, weight). From the HD dusk photo: cluster pixel points -> ground through the matchmove camera.
TOWER_CLUSTERS = [
    (-40.0, -980.0, 260.0, 0.85),    # Misfalah / Ibrahim al-Khalil street: towers left of the Clock Tower
    (760.0, -260.0, 260.0, 0.45),    # Ajyad al-Masafi: mid-rise blocks at the lower left of the photo
    (330.0, -1950.0, 320.0, 0.35),   # far south-east slopes, left middle of the photo
    (-1150.0, -250.0, 320.0, 0.5),   # Kudai / west, right of the photo
    (-1150.0, 600.0, 300.0, 0.45),   # Jarwal (OSM hotels 50-125 m)
    (2600.0, -600.0, 420.0, 0.5),    # Aziziyah
]

# ---------------------------------------------------------------- utilities

def _inside(px, py, ring):
    """Point-in-polygon test (even-odd), numpy vector. px, py arrays of the same shape."""
    r = np.asarray(ring, float)
    x1, y1 = r[:, 0], r[:, 1]; x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
    px = np.asarray(px, float); py = np.asarray(py, float)
    out = np.zeros(px.shape, bool)
    flat_x, flat_y, flat_o = px.ravel(), py.ravel(), out.ravel()
    step = max(1, 2_000_000 // max(len(r), 1))
    for a in range(0, len(flat_x), step):
        X = flat_x[a:a + step, None]; Y = flat_y[a:a + step, None]
        c = (y1 > Y) != (y2 > Y)
        xi = (x2 - x1) * (Y - y1) / (y2 - y1 + 1e-12) + x1
        flat_o[a:a + step] = (np.count_nonzero(c & (X < xi), axis=1) % 2) == 1
    return flat_o.reshape(px.shape)

def _jit(x, y, k=1.0):
    h = math.sin(x * 12.9898 + y * 78.233) * 43758.5453
    return (2 * (h - math.floor(h)) - 1) * k

def _clean_ring(xy, min_area=6.0):
    pts = []
    for p in xy:
        if not pts or math.dist(p, pts[-1]) > 0.3:
            pts.append((float(p[0]), float(p[1])))
    if len(pts) > 2 and math.dist(pts[0], pts[-1]) <= 0.3:
        pts.pop()
    if len(pts) < 3:
        return None
    a = 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if abs(a) < min_area:
        return None
    return pts if a > 0 else pts[::-1]

def _smoothstep_inv(a):
    a = min(max(a, 0.0), 1.0)
    return 0.5 - math.sin(math.asin(1 - 2 * a) / 3)

_RELIEF = None

def relief():
    """Grid (same as terrain.grid) of terrain height above the lowest point within +-300 m."""
    global _RELIEF
    if _RELIEF is None:
        z = terrain.grid()[0]
        lo = z.copy()
        for ax in (0, 1):
            b = lo.copy()
            for s in range(1, 31):
                np.minimum(b, np.roll(lo, s, axis=ax), out=b); np.minimum(b, np.roll(lo, -s, axis=ax), out=b)
            lo = b
        _RELIEF = z - lo
    return _RELIEF

def _hill_keep(x, y, u):
    """True if a point may be filled with a procedural building (not a rocky hill); u random 0..1."""
    z, x0, y0, dx = terrain.grid()
    rel = relief()
    i = np.clip(np.round((x - x0) / dx).astype(int), 0, z.shape[1] - 1)
    j = np.clip(np.round((y0 - y) / dx).astype(int), 0, z.shape[0] - 1)
    k = np.clip((rel[j, i] - RELIEF[0]) / (RELIEF[1] - RELIEF[0]), 0, 1)
    return u >= k

def cap_clear(x, y):
    """Film time (s) the old hill cap at this point has dropped below the modern terrain (0 if there is no cap)."""
    z, x0, y0, dx = terrain.grid()
    i = int(round((x - x0) / dx)); j = int(round((y0 - y) / dx))
    t = 0.0
    for name, (t0, dur) in CAPS_DROP.items():
        cap = terrain.CAPS.get(name)
        if cap is None or not (0 <= j < cap.shape[0] and 0 <= i < cap.shape[1]):
            continue
        c = float(cap[max(j - 1, 0):j + 2, max(i - 1, 0):i + 2].max())
        if c > 0.5:
            t = max(t, t0 + dur * _smoothstep_inv((c + 2.0) / CAP_DEPTH))
    return t

def city_t(x, y, osm_building=False):
    """Film time (s) a modern building at (x, y) appears, or None if never (citytime mosque/plaza zones).
    osm_building=True: a building recorded in OSM stands today, so it gets a fallback time inside citytime plaza zones."""
    t = citytime.modern_in(x, y)
    if t > 900:
        if not osm_building:
            if not citytime._in_poly(x, y, citytime.Z_OMAR) or citytime._in_poly(x, y, citytime.Z_NORTH):
                return None
        if citytime._in_poly(x, y, citytime.Z_OMAR):
            t = 67.4 + abs(_jit(x + 3, y + 11, 1.4))
        else:
            t = citytime.trad_out(x, y) + 0.8 + abs(_jit(x + 7, y - 3, 0.6))
    t = max(t, cap_clear(x, y) - 0.2)
    return min(t, T_LATEST - GROW * 0.5)

def road_t(x, y):
    """Roads appear after the traditional house at their point is demolished, from 55 s; the outer city (no old houses)
    gets roads gradually from the inside out."""
    if citytime.trad_in(x, y) < 900:
        t = max(ROAD_T0, citytime.trad_out(x, y) + 0.3)
    else:
        t = ROAD_T0 + max(0.0, math.hypot(x, y) - 300.0) / 250.0
    t = max(t, cap_clear(x, y) - 0.4)
    return min(max(t, ROAD_T0), T_LATEST - 0.8)

# ---------------------------------------------------------------- fast mesh

class _Acc:
    """Mesh collector (numpy) for one merged object."""
    def __init__(self):
        self.V, self.L, self.S, self.Mi = [], [], [], []
        self.nv = 0
        self.zmin = 1e9

    def add(self, verts, loops, sizes, mats):
        self.V.append(verts); self.L.append(loops + self.nv); self.S.append(sizes); self.Mi.append(mats)
        self.nv += len(verts)

    def prism(self, ring, z0, z1, m_wall, m_roof):
        n = len(ring); r = np.asarray(ring, float)
        v = np.empty((2 * n, 3)); v[:n, :2] = r; v[n:, :2] = r; v[:n, 2] = z0; v[n:, 2] = z1
        i = np.arange(n); j = (i + 1) % n
        loops = np.concatenate([np.stack([i, j, j + n, i + n], 1).ravel(), np.arange(n, 2 * n)])
        sizes = np.concatenate([np.full(n, 4), [n]])
        mats = np.concatenate([np.full(n, m_wall), [m_roof]])
        self.add(v, loops, sizes, mats)
        self.zmin = min(self.zmin, z0)

    def boxes(self, cx, cy, w, d, ang, z0, z1, m_wall, m_roof):
        """Many boxes at once (arrays of length N). Four walls + roof, no bottom."""
        N = len(cx)
        if N == 0:
            return
        c, s = np.cos(ang), np.sin(ang)
        lx = np.array([-0.5, 0.5, 0.5, -0.5]); ly = np.array([-0.5, -0.5, 0.5, 0.5])
        X = cx[:, None] + (lx[None] * w[:, None]) * c[:, None] - (ly[None] * d[:, None]) * s[:, None]
        Y = cy[:, None] + (lx[None] * w[:, None]) * s[:, None] + (ly[None] * d[:, None]) * c[:, None]
        v = np.empty((N, 8, 3))
        v[:, :4, 0] = X; v[:, :4, 1] = Y; v[:, :4, 2] = z0[:, None]
        v[:, 4:, 0] = X; v[:, 4:, 1] = Y; v[:, 4:, 2] = z1[:, None]
        base = np.array([[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]])
        loops = (base[None] + 8 * np.arange(N)[:, None, None]).ravel()
        sizes = np.full(N * 5, 4)
        mats = np.empty((N, 5), int); mats[:, :4] = m_wall[:, None]; mats[:, 4] = m_roof
        self.add(v.reshape(-1, 3), loops, sizes, mats.ravel())
        self.zmin = min(self.zmin, float(z0.min()))

    def quads(self, verts, m):
        """verts (N, 4, 3) counter-clockwise seen from above."""
        N = len(verts)
        if N == 0:
            return
        self.add(verts.reshape(-1, 3), np.arange(4 * N), np.full(N, 4), np.full(N, m))

    def strip(self, R, L, m):
        """Ribbon from two point series (n, 3): right and left of the road direction."""
        n = len(R)
        if n < 2:
            return
        v = np.concatenate([R, L])
        i = np.arange(n - 1)
        loops = np.stack([i, i + 1, n + i + 1, n + i], 1).ravel()
        self.add(v, loops, np.full(n - 1, 4), np.full(n - 1, m))
        self.zmin = min(self.zmin, float(v[:, 2].min()))

    def build(self, name, mats, origin, coll):
        if not self.V:
            return None
        V = (np.concatenate(self.V) - np.asarray(origin, float)).astype(np.float32)
        L = np.concatenate(self.L).astype(np.int32)
        S = np.concatenate(self.S).astype(np.int32)
        Mi = np.concatenate(self.Mi).astype(np.int32)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
        me.loops.add(len(L)); me.loops.foreach_set('vertex_index', L)
        me.polygons.add(len(S))
        me.polygons.foreach_set('loop_start', np.concatenate([[0], np.cumsum(S)[:-1]]).astype(np.int32))
        me.polygons.foreach_set('material_index', Mi)
        me.polygons.foreach_set('use_smooth', np.zeros(len(S), bool))
        me.update(calc_edges=True)
        for m in mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        ob.location = origin
        coll.objects.link(ob)
        return ob

# ---------------------------------------------------------------- night materials (local)

def _night_socket(nt, peak):
    """Value node keyed 0 (72 s) -> peak (78 s), Bezier curve (slow-fast-slow)."""
    v = nt.nodes.new('ShaderNodeValue'); v.label = 'malam'
    s = v.outputs[0]
    s.default_value = 0.0; s.keyframe_insert('default_value', frame=era.frame(NIGHT[0]))
    s.default_value = peak; s.keyframe_insert('default_value', frame=era.frame(NIGHT[1]))
    return s

def _math(nt, op, a, b):
    n = nt.nodes.new('ShaderNodeMath'); n.operation = op
    for k, x in enumerate((a, b)):
        if isinstance(x, (int, float)):
            n.inputs[k].default_value = x
        else:
            nt.links.new(x, n.inputs[k])
    return n.outputs[0]

def window_material(base, name, peak=1.0, lit=0.32, cell=(4.2, 4.2, 3.5), warm=(1.0, 0.66, 0.36), cool=(0.80, 0.88, 1.0)):
    """Copy of the shared material `base` + windows lit at night: random cell pattern on the facade, per floor, per building
    (Random Per Island) there are bright and dark buildings. Used for walls only; roofs stay on the shared material."""
    m = M(base).copy(); m.name = name
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    bsdf = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
    g = N.new('ShaderNodeNewGeometry')
    sc = N.new('ShaderNodeVectorMath'); sc.operation = 'MULTIPLY'; sc.inputs[1].default_value = tuple(1.0 / c for c in cell)
    Lk(g.outputs['Position'], sc.inputs[0])
    fl = N.new('ShaderNodeVectorMath'); fl.operation = 'FLOOR'; Lk(sc.outputs[0], fl.inputs[0])
    wn = N.new('ShaderNodeTexWhiteNoise'); wn.noise_dimensions = '3D'; Lk(fl.outputs[0], wn.inputs['Vector'])
    # per-building threshold: some buildings almost dark, some with many lit windows
    isl = g.outputs['Random Per Island']
    frac = _math(nt, 'MULTIPLY', _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'POWER', isl, 2.0), 2.4), 0.1), lit)
    thr = _math(nt, 'SUBTRACT', 1.0, frac)
    on = _math(nt, 'GREATER_THAN', wn.outputs['Value'], thr)
    sep = N.new('ShaderNodeSeparateXYZ'); Lk(sc.outputs[0], sep.inputs[0])
    fr = _math(nt, 'FRACT', sep.outputs['Z'], 0.0)
    band = _math(nt, 'MULTIPLY', _math(nt, 'GREATER_THAN', fr, 0.3), _math(nt, 'LESS_THAN', fr, 0.85))
    col = N.new('ShaderNodeSeparateColor'); Lk(wn.outputs['Color'], col.inputs[0])
    var = _math(nt, 'ADD', _math(nt, 'MULTIPLY', col.outputs['Red'], 0.7), 0.3)
    k = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', on, band), var)
    Lk(_math(nt, 'MULTIPLY', k, _night_socket(nt, peak)), bsdf.inputs['Emission Strength'])
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    Lk(_math(nt, 'GREATER_THAN', col.outputs['Green'], 0.8), mix.inputs[0])
    mix.inputs[6].default_value = (*warm, 1); mix.inputs[7].default_value = (*cool, 1)
    Lk(mix.outputs[2], bsdf.inputs['Emission Color'])
    return m

def lamp_material(name, color, peak):
    """Street lamp dots: dark by day, emission keyed at night."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.03, 0.03, 0.03, 1); b.inputs['Roughness'].default_value = 0.9
    b.inputs['Emission Color'].default_value = (*color, 1)
    nt.links.new(_night_socket(nt, peak), b.inputs['Emission Strength'])
    m.diffuse_color = (*color, 1)
    return m

def _materials():
    bm = [M('modern'), M('modern_dark'), M('plaster'),
          window_material('modern', 'city_fasad_modern', peak=0.2, lit=0.13),
          window_material('modern_dark', 'city_fasad_gelap', peak=0.24, lit=0.16),
          window_material('plaster', 'city_fasad_plester', peak=0.16, lit=0.1)]
    rm = [M('asphalt'), M('modern'),
          lamp_material('city_lampu_natrium', (1.0, 0.48, 0.14), 3.0),
          lamp_material('city_lampu_led', (0.86, 0.92, 1.0), 2.5)]
    return bm, rm

# ---------------------------------------------------------------- OSM data

def exclusion_rings():
    """Mosque, plaza, and Abraj complex (not built by this module)."""
    from greybox import abraj
    rings = []
    for rid in MOSQUE_RELS:
        rings += osm.multipolygon_outers(rid, 'outer')
    return rings, abraj.complex_rings(), abraj.part_ids()

def _default_height(r, area, kind, rnd):
    if kind == 'roof':
        return 6.0
    if kind in ('house', 'construction'):
        return 2 * STOREY + 1
    if kind == 'parking':
        return 5 * STOREY
    near = min(max(1.0 - (r - 700.0) / 1100.0, 0.0), 1.0)          # 1 near the Haram -> 0 at 1.8 km
    lo, hi = 3 + 5 * near, 6 + 8 * near                             # 8-14 floors near, 3-6 far
    st = lo + (hi - lo) * rnd.random()
    if r < 700:
        st = 8 + 6 * rnd.random()
    if area < 90:
        st = min(st, 2 + 2 * rnd.random())
    elif area < 200:
        st = min(st, 3 + 3 * rnd.random())
    return st * STOREY + 1.0

def _material_for(h, u):
    """0 modern, 1 modern_dark, 2 plaster."""
    if h > 60:
        return 0 if u < 0.5 else 1
    if h > 22:
        return 0 if u < 0.5 else (1 if u < 0.85 else 2)
    return 2 if u < 0.3 else (0 if u < 0.65 else 1)

def osm_buildings(excl, abraj_rings, abraj_ids):
    """OSM buildings outside mosque/plaza/Abraj: dict(x, y, ring, z0, z1, t, mat, h).
    Multipolygon relations without geometry in Overpass: outer ring from osm.core(), or its bounding box; skipped if
    the members/contents already exist as building ways (so that no two prisms overlap)."""
    out = []
    skipped = 0
    els = osm.overpass('osm_buildings')
    bways = {str(e['id']): e for e in els if e.get('type') == 'way' and 'building' in e.get('tags', {})}
    bcent = np.array([np.mean(osm.element_xy(e), axis=0) for e in bways.values() if len(osm.element_xy(e)) > 2])
    cands = []
    for e in els:
        t = e.get('tags', {})
        if 'building' not in t or e['id'] in abraj_ids:
            continue
        if t.get('building') in ('bridge', 'construction') or t.get('building:part'):
            continue                          # project site: the film uses the finished state, filled procedurally
        xy = osm.element_xy(e)
        if len(xy) < 3 and e['type'] == 'relation':
            rid = str(e['id'])
            core_rels = osm.core()['rels']
            if rid in core_rels:
                if any(tp == 'way' and ref in bways for tp, ref, _ in core_rels[rid][0]):
                    continue
                rs = osm.multipolygon_outers(rid)
                xy = max(rs, key=len) if rs else []
            elif e.get('bounds'):             # relation without geometry: bounding box, shrunk
                b = e['bounds']
                from lib.coords import to_scene
                (xa, ya), (xb, yb) = to_scene(b['minlat'], b['minlon']), to_scene(b['maxlat'], b['maxlon'])
                if len(bcent) and np.any((bcent[:, 0] > xa) & (bcent[:, 0] < xb) & (bcent[:, 1] > ya) & (bcent[:, 1] < yb)):
                    continue
                cx, cy, hx, hy = (xa + xb) / 2, (ya + yb) / 2, (xb - xa) * 0.4, (yb - ya) * 0.4
                xy = [(cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)]
        ring = _clean_ring(xy)
        if ring is None:
            continue
        cands.append((e, t, ring))
    cx = np.array([sum(p[0] for p in r) / len(r) for _, _, r in cands])
    cy = np.array([sum(p[1] for p in r) / len(r) for _, _, r in cands])
    bad = np.zeros(len(cands), bool)
    for ring in excl + abraj_rings:
        bad |= _inside(cx, cy, ring)
    for k, (e, t, ring) in enumerate(cands):
        if bad[k]:
            skipped += 1; continue
        x, y = float(cx[k]), float(cy[k])
        tt = city_t(x, y, osm_building=True)
        if tt is None:
            skipped += 1; continue
        r = math.hypot(x, y)
        a = 0.5 * sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1] for i in range(len(ring)))
        rr = random.Random(e['id'])
        h = osm.num(t.get('height'))
        if h is None and t.get('building:levels'):
            lv = osm.num(t.get('building:levels'))
            h = lv * STOREY + 2.0 if lv else None
        if h is None or h < 2.5:
            h = _default_height(r, a, t.get('building'), rr)
        P = np.asarray(ring)
        zz = terrain.height(P[:, 0], P[:, 1])
        z0 = float(zz.min()) - 0.8
        z1 = max(float(zz.min()) + h, min(float(zz.max()) + 2.5, float(zz.mean()) + h))
        out.append(dict(x=x, y=y, ring=ring, z0=z0, z1=z1, t=tt, mat=_material_for(h, rr.random()), h=h))
    return out, skipped

def osm_roads(excl):
    out = []
    for e in osm.overpass('osm_roads'):
        t = e.get('tags', {}); hw = t.get('highway')
        if hw not in ROADS:
            continue
        layer = osm.num(t.get('layer'), 0) or 0
        if layer < 0 or t.get('tunnel') not in (None, 'no') or t.get('covered') == 'yes':
            continue
        xy = osm.element_xy(e)
        if len(xy) < 2:
            continue
        w = ROADS[hw][0]
        if hw in ('motorway', 'trunk', 'primary') and t.get('oneway') == 'no':
            w *= 1.7
        bridge = t.get('bridge') not in (None, 'no') or layer > 0
        out.append(dict(id=e['id'], xy=np.asarray(xy, float), hw=hw, w=w, bridge=bridge, layer=layer))
    return out

def _resample(P, step):
    d = np.hypot(*np.diff(P, axis=0).T)
    keep = np.concatenate([[True], d > 0.05])
    P = P[keep]
    if len(P) < 2:
        return P, np.zeros(len(P))
    d = np.hypot(*np.diff(P, axis=0).T)
    s = np.concatenate([[0], np.cumsum(d)])
    n = max(2, int(math.ceil(s[-1] / step)) + 1)
    ss = np.unique(np.concatenate([np.linspace(0, s[-1], n), s]))
    return np.stack([np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])], 1), ss

# ---------------------------------------------------------------- procedural infill

def _road_segments(roads):
    A, B = [], []
    for rd in roads:
        if rd['hw'] in ('service',):
            continue
        P = rd['xy']; A.append(P[:-1]); B.append(P[1:])
    A = np.concatenate(A); B = np.concatenate(B)
    keep = np.hypot(*(B - A).T) > 0.5
    return A[keep], B[keep]

def _nearest_angle(qx, qy, A, B, H=150.0):
    """Direction of the nearest road (radians, mod pi) for query points; simple spatial hash."""
    M_ = (A + B) / 2
    keys = {}
    for k, (mx, my) in enumerate(M_):
        keys.setdefault((int(mx // H), int(my // H)), []).append(k)
    ang = np.arctan2(B[:, 1] - A[:, 1], B[:, 0] - A[:, 0]) % math.pi
    out = np.zeros(len(qx)); dist = np.full(len(qx), 1e9)
    for q in range(len(qx)):
        gx, gy = int(qx[q] // H), int(qy[q] // H)
        idx = []
        for rad in (1, 2, 4):
            idx = [k for i in range(gx - rad, gx + rad + 1) for j in range(gy - rad, gy + rad + 1) for k in keys.get((i, j), ())]
            if idx:
                break
        if not idx:
            continue
        idx = np.array(idx)
        a = A[idx]; b = B[idx]; ab = b - a
        p = np.array([qx[q], qy[q]])
        u = np.clip(((p - a) * ab).sum(1) / (ab * ab).sum(1), 0, 1)
        dd = np.hypot(*(a + ab * u[:, None] - p).T)
        k = int(np.argmin(dd)); out[q] = ang[idx[k]]; dist[q] = dd[k]
    return out, dist

def _tower_field(x, y, tall):
    f = np.zeros_like(x)
    for cx, cy, sg, w in TOWER_CLUSTERS:
        f += w * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * sg * sg))
    for cx, cy in tall:
        f += 0.22 * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * 170.0 ** 2))
    return np.clip(f, 0, 1)

class _Grid:
    def __init__(self, R, cell):
        self.R, self.c = R, cell
        self.n = int(round(2 * R / cell))
        self.xs = -R + cell * (np.arange(self.n) + 0.5)
        self.ys = R - cell * (np.arange(self.n) + 0.5)

    def ij(self, x, y):
        return (np.floor((x + self.R) / self.c).astype(int), np.floor((self.R - y) / self.c).astype(int))

    def stamp(self, mask, px, py, rad):
        k = int(math.ceil(rad / self.c))
        oi, oj = np.meshgrid(np.arange(-k, k + 1), np.arange(-k, k + 1))
        keep = (oi ** 2 + oj ** 2) * self.c ** 2 <= (rad + 0.5 * self.c) ** 2
        oi, oj = oi[keep], oj[keep]
        ci, cj = self.ij(px, py)
        I = (ci[:, None] + oi[None]).ravel(); J = (cj[:, None] + oj[None]).ravel()
        ok = (I >= 0) & (I < self.n) & (J >= 0) & (J < self.n)
        mask[J[ok], I[ok]] = True

    def poly(self, mask, ring):
        r = np.asarray(ring)
        i0, j1 = self.ij(r[:, 0].min(), r[:, 1].min()); i1, j0 = self.ij(r[:, 0].max(), r[:, 1].max())
        i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, self.n - 1), min(j1, self.n - 1)
        if i1 < i0 or j1 < j0:
            return
        X, Y = np.meshgrid(self.xs[i0:i1 + 1], self.ys[j0:j1 + 1])
        mask[j0:j1 + 1, i0:i1 + 1] |= _inside(X, Y, ring)

def _dilate(m, k=1):
    for _ in range(k):
        o = m.copy()
        o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]
        m = o
    return m

def fill_buildings(roads, blds, excl, abraj_rings, rng):
    """Procedural blocks in the gaps between roads. Returns a dict of arrays (x, y, w, d, ang, z0, z1, t, mat)."""
    G = _Grid(R_FILL + 400.0, CELL)           # raster slightly wider for the far infill at the edge
    blocked = np.zeros((G.n, G.n), bool)
    # steep slopes
    z, x0, y0, dx = terrain.grid()
    gy, gx = np.gradient(z, dx)
    steep = np.degrees(np.arctan(np.hypot(gx, gy))) > MAX_SLOPE
    ti = np.clip(np.round((G.xs - x0) / dx).astype(int), 0, z.shape[1] - 1)
    tj = np.clip(np.round((y0 - G.ys) / dx).astype(int), 0, z.shape[0] - 1)
    blocked |= steep[np.ix_(tj, ti)]
    # roads (+ pavement), including footpaths as alleys
    for rd in roads:
        P, _ = _resample(rd['xy'], CELL * 0.7)
        G.stamp(blocked, P[:, 0], P[:, 1], rd['w'] / 2 + SETBACK)
    for e in osm.overpass('osm_roads'):
        t = e.get('tags', {})
        if t.get('highway') in ('footway', 'steps', 'path') and (osm.num(t.get('layer'), 0) or 0) >= 0 and t.get('tunnel') in (None, 'no'):
            P, _ = _resample(np.asarray(osm.element_xy(e), float), CELL * 0.7)
            if len(P) > 1:
                G.stamp(blocked, P[:, 0], P[:, 1], 2.5)
    # mosque, plaza, Abraj (+ 12 m), OSM buildings (+ 1 cell)
    zone = np.zeros_like(blocked)
    for ring in excl + abraj_rings:
        G.poly(zone, ring)
    blocked |= _dilate(zone, 3)
    bm = np.zeros_like(blocked)
    for b in blds:
        G.poly(bm, b['ring'])
    blocked |= _dilate(bm, 1)
    free = ~blocked

    # candidates: grid rotated to follow the nearest road direction, per coarse cell
    A, B = _road_segments(roads)
    CG = 120.0
    ccs = np.arange(-R_FILL - 200, R_FILL + 200, CG) + CG / 2
    CX, CY = np.meshgrid(ccs, ccs)
    CX, CY = CX.ravel(), CY.ravel()
    sel = np.hypot(CX, CY) < R_FILL + CG
    CX, CY = CX[sel], CY[sel]
    ang, dist = _nearest_angle(CX, CY, A, B)
    PX, PY, SU, SV, TH = [], [], [], [], []
    for q in range(len(CX)):
        r = math.hypot(CX[q], CY[q])
        s = 34.0 - 13.0 * min(max((r - 600.0) / 1600.0, 0.0), 1.0)
        su, sv = s * (0.9 + 0.2 * rng.random()), s * (1.05 + 0.2 * rng.random())
        th = ang[q] if dist[q] < 250 else rng.random() * math.pi
        k = int(CG * 0.75 / min(su, sv)) + 2
        a, b = np.meshgrid(np.arange(-k, k + 1), np.arange(-k, k + 1))
        u = (a.ravel() + rng.random()) * su; v = (b.ravel() + rng.random()) * sv
        u += rng.uniform(-0.06, 0.06, u.shape) * su; v += rng.uniform(-0.06, 0.06, v.shape) * sv
        px = CX[q] + u * math.cos(th) - v * math.sin(th); py = CY[q] + u * math.sin(th) + v * math.cos(th)
        ok = (np.abs(px - CX[q]) <= CG / 2) & (np.abs(py - CY[q]) <= CG / 2)
        n = int(ok.sum())
        PX.append(px[ok]); PY.append(py[ok]); SU.append(np.full(n, su)); SV.append(np.full(n, sv)); TH.append(np.full(n, th))
    px = np.concatenate(PX); py = np.concatenate(PY); su = np.concatenate(SU); sv = np.concatenate(SV); th = np.concatenate(TH)
    r = np.hypot(px, py)
    inr = r < R_FILL
    px, py, su, sv, th, r = px[inr], py[inr], su[inr], sv[inr], th[inr], r[inr]
    N = len(px)
    # height
    tall = [(b['x'], b['y']) for b in blds if b['h'] >= 60]
    tf = _tower_field(px, py, tall)
    near = np.clip(1.0 - (r - 450.0) / 1500.0, 0, 1)
    lo = 3 + 7 * near; hi = 6 + 19 * near                      # 10-25 floors near the Haram, 3-6 in the outer city
    st = lo + (hi - lo) * rng.random(N) ** 1.7
    tower = rng.random(N) < tf * 0.55
    st = np.where(tower, 18 + 18 * rng.random(N), st)
    w = su * rng.uniform(0.6, 0.86, N); d = sv * rng.uniform(0.55, 0.84, N)
    tw = np.minimum(su, sv) * rng.uniform(0.7, 0.9, N)
    w = np.where(tower, tw, w); d = np.where(tower, tw * rng.uniform(0.9, 1.3, N), d)
    th = th + rng.uniform(-0.03, 0.03, N)
    gap = (rng.random(N) < 0.1) | ~_hill_keep(px, py, rng.random(N))
    # free-space test: 5 x 5 points on the footprint
    def free_at(scale):
        g = np.linspace(-0.46, 0.46, 5)
        gu, gv = np.meshgrid(g, g); gu, gv = gu.ravel(), gv.ravel()
        c, s_ = np.cos(th), np.sin(th)
        X = px[:, None] + gu[None] * (w * scale)[:, None] * c[:, None] - gv[None] * (d * scale)[:, None] * s_[:, None]
        Y = py[:, None] + gu[None] * (w * scale)[:, None] * s_[:, None] + gv[None] * (d * scale)[:, None] * c[:, None]
        I, J = G.ij(X, Y)
        inb = (I >= 0) & (I < G.n) & (J >= 0) & (J < G.n)
        f = np.zeros(X.shape, bool)
        f[inb] = free[J[inb], I[inb]]
        return f.all(1)
    ok1 = free_at(1.0)
    ok2 = ~ok1 & free_at(0.62)
    scale = np.where(ok1, 1.0, 0.62)
    keep = (ok1 | ok2) & ~gap
    st = np.where(ok2, np.minimum(st, 3 + 6 * rng.random(N)), st)   # narrow leftovers: small buildings
    px, py, w, d, th, st, tower = px[keep], py[keep], (w * scale)[keep], (d * scale)[keep], th[keep], st[keep], tower[keep]
    return _finish_boxes(px, py, w, d, th, st, rng, far=False)

def _finish_boxes(px, py, w, d, th, st, rng, far):
    N = len(px)
    c, s = np.cos(th), np.sin(th)
    cz = []
    for lx, ly in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5), (0, 0)):
        cz.append(terrain.height(px + lx * w * c - ly * d * s, py + lx * w * s + ly * d * c))
    cz = np.stack(cz, 1)
    h = st * STOREY + 1.0 + rng.random(N) * 1.5
    z0 = cz.min(1) - (2.5 if far else 0.8)
    z1 = np.maximum(cz.min(1) + h, cz.max(1) + 2.5)
    u = rng.random(N)
    mat = np.array([_material_for(hh, uu) for hh, uu in zip(h, u)], int)
    t = np.full(N, -1.0)
    for k in range(N):
        tt = city_t(float(px[k]), float(py[k]))
        if tt is not None:
            t[k] = tt
    ok = t > 0
    return dict(x=px[ok], y=py[ok], w=w[ok], d=d[ok], ang=th[ok], z0=z0[ok], z1=z1[ok], t=t[ok], mat=mat[ok])

def far_fill(rng, irisan=FAR_YAW):
    """Far infill: outside R_FILL to FAR_R, only in the view wedge of the final camera. Sparser and lower."""
    from lib import camera
    cam = camera.FINAL_CAM
    z, x0, y0, dx = terrain.grid()
    gy, gx = np.gradient(z, dx)
    steep = np.degrees(np.arctan(np.hypot(gx, gy))) > MAX_SLOPE * 0.9
    s = FAR_SPACING
    xs = np.arange(-FAR_R, FAR_R, s) + s / 2
    X, Y = np.meshgrid(xs, xs); X, Y = X.ravel(), Y.ravel()
    X = X + rng.uniform(-0.25, 0.25, X.shape) * s; Y = Y + rng.uniform(-0.25, 0.25, Y.shape) * s
    r = np.hypot(X, Y)
    yaw = np.degrees(np.arctan2(X - cam[0], Y - cam[1])) % 360
    sel = (r >= R_FILL) & (r < FAR_R) & (yaw > irisan[0]) & (yaw < irisan[1])
    X, Y, r = X[sel], Y[sel], r[sel]
    ti = np.clip(np.round((X - x0) / dx).astype(int), 0, z.shape[1] - 1)
    tj = np.clip(np.round((y0 - Y) / dx).astype(int), 0, z.shape[0] - 1)
    nb = steep[tj, ti] | steep[np.clip(tj + 1, 0, z.shape[0] - 1), ti] | steep[tj, np.clip(ti + 1, 0, z.shape[1] - 1)]
    dens = 0.75 - 0.35 * np.clip((r - R_FILL) / (FAR_R - R_FILL), 0, 1)
    keep = ~nb & (rng.random(len(X)) < dens) & _hill_keep(X, Y, rng.random(len(X)))
    X, Y, r = X[keep], Y[keep], r[keep]
    N = len(X)
    reg = np.floor(X / 420.0) * 7.31 + np.floor(Y / 420.0) * 3.17      # block direction per +-420 m region
    th = (rng.integers(0, 4, N) * (math.pi / 2) + (np.sin(reg * 12.9898) * 43758.5453 % 1.0) * (math.pi / 2)
          + rng.uniform(-0.06, 0.06, N))
    w = s * rng.uniform(0.45, 0.75, N); d = s * rng.uniform(0.4, 0.7, N)
    st = 2 + 4 * rng.random(N) ** 1.4
    return _finish_boxes(X, Y, w, d, th, st, rng, far=True)

# ---------------------------------------------------------------- roads

def _road_geometry(rd, rng, excl_bb):
    """Road ribbons draped on the terrain + lamp dots. Segments whose midpoint is inside mosque/plaza/Abraj are dropped.
    Returns ([(mid_x, mid_y, R, L)], [(quad, is_led)]) or None."""
    P, s = _resample(rd['xy'], 7.0)
    if len(P) < 2:
        return None
    mid = (P[:-1] + P[1:]) / 2
    drop = np.zeros(len(mid), bool)
    bx0, by0, bx1, by1 = P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max()
    for (rx0, ry0, rx1, ry1), ring in excl_bb:
        if bx1 >= rx0 and bx0 <= rx1 and by1 >= ry0 and by0 <= ry1:
            drop |= _inside(mid[:, 0], mid[:, 1], ring)
    zt = terrain.height(P[:, 0], P[:, 1])
    gx = terrain.height(P[:, 0] + 3, P[:, 1]) - terrain.height(P[:, 0] - 3, P[:, 1])
    gy = terrain.height(P[:, 0], P[:, 1] + 3) - terrain.height(P[:, 0], P[:, 1] - 3)
    grad = np.hypot(gx, gy) / 6.0
    rr = np.hypot(P[:, 0], P[:, 1])
    off = 0.45 + 2.5 * grad + np.where(rr > 2950, 2.0, 0.0)
    Z = zt + off
    if rd['bridge'] and s[-1] > 1:
        u = s / s[-1]
        lin = Z[0] + (Z[-1] - Z[0]) * u + 6.0 * max(rd['layer'], 1) * np.sin(math.pi * u) * min(1.0, s[-1] / 120.0)
        Z = np.maximum(Z, lin)
    d = np.diff(P, axis=0); d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    tg = np.zeros_like(P); tg[:-1] += d; tg[1:] += d
    tg /= np.maximum(np.hypot(*tg.T), 1e-6)[:, None]
    nm = np.stack([-tg[:, 1], tg[:, 0]], 1)
    hw = rd['w'] / 2
    Rr = np.column_stack([P - nm * hw, Z]); Ll = np.column_stack([P + nm * hw, Z])
    # lamps
    spacing, both, led = ROADS[rd['hw']][2], ROADS[rd['hw']][3], ROADS[rd['hw']][4]
    lamps = []
    if spacing:
        ph = rng.random() * spacing
        ls = np.arange(ph, s[-1], spacing)
        if len(ls):
            lx = np.interp(ls, s, P[:, 0]); ly = np.interp(ls, s, P[:, 1]); lz = np.interp(ls, s, Z) + 0.25
            tx = np.interp(ls, s, tg[:, 0]); ty = np.interp(ls, s, tg[:, 1])
            tn = np.maximum(np.hypot(tx, ty), 1e-6); tx, ty = tx / tn, ty / tn
            nx, ny = -ty, tx
            sides = [1, -1] if both else [1 if k % 2 == 0 else -1 for k in range(len(ls))]
            for side in ([1, -1] if both else [None]):
                sg = np.full(len(ls), side) if side is not None else np.array(sides)
                ox = lx + nx * sg * (hw + 0.8); oy = ly + ny * sg * (hw + 0.8)
                q = 1.2
                corners = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    corners.append(np.stack([ox + (a * tx - b * ty) * q, oy + (a * ty + b * tx) * q, lz], 1))
                quad = np.stack(corners, 1)
                is_led = rng.random(len(ls)) < led
                lamps.append((quad, is_led))
    # series of remaining segments, cut every <= 300 m
    out = []
    step = max(2, int(300 / 7.0))
    k = 0
    while k < len(mid):
        if drop[k]:
            k += 1; continue
        e = k
        while e < len(mid) and not drop[e] and e - k < step:
            e += 1
        m = (k + e) // 2
        out.append((float(P[m, 0]), float(P[m, 1]), Rr[k:e + 1], Ll[k:e + 1]))
        k = e
    return out, lamps

# ---------------------------------------------------------------- assemble

def _tkey(t, b=TBUCKET):
    """Appearance time of one bucket: start of the bucket + a quarter of it (no later than 69.3 s)."""
    return round(math.floor(t / b) * b + b / 4, 3)

def build(scene):
    import time
    T0 = time.time()
    coll = geo.coll(NAME)
    rng = np.random.default_rng(SEED)
    terrain.grid()
    bmats, rmats = _materials()
    excl, abraj_rings, abraj_ids = exclusion_rings()
    blds, skipped = osm_buildings(excl, abraj_rings, abraj_ids)
    roads_all = osm_roads(excl)
    print(f'[city] OSM: {len(blds)} buildings ({skipped} skipped), {len(roads_all)} roads, {time.time() - T0:.1f} s', flush=True)
    fill = fill_buildings(roads_all, blds, excl, abraj_rings, rng)
    far = far_fill(rng)
    print(f'[city] infill: {len(fill["x"])} near, {len(far["x"])} far, {time.time() - T0:.1f} s', flush=True)

    # --- buildings: groups (tile, time bucket); far infill per large tile
    groups = {}
    def key(x, y, t, far_=False):
        T, b = (FAR_TILE, FAR_TBUCKET) if far_ else (TILE, TBUCKET)
        return (int(far_), int(math.floor(x / T)), int(math.floor(y / T)), _tkey(t, b))
    for b in blds:
        groups.setdefault(key(b['x'], b['y'], b['t']), ([], []))[0].append(b)
    for arr, far_ in ((fill, False), (far, True)):
        for i in range(len(arr['x'])):
            groups.setdefault(key(arr['x'][i], arr['y'][i], arr['t'][i], far_), ([], []))[1].append((arr, i))
    n_obj = 0
    for k in sorted(groups):
        ob_list, box_list = groups[k]
        acc = _Acc()
        for b in ob_list:
            acc.prism(b['ring'], b['z0'], b['z1'], 3 + b['mat'], b['mat'])
        if box_list:
            by = {}
            for arr, i in box_list:
                by.setdefault(id(arr), (arr, []))[1].append(i)
            for arr, idx in by.values():
                idx = np.array(idx)
                mats = arr['mat'][idx]
                acc.boxes(arr['x'][idx], arr['y'][idx], arr['w'][idx], arr['d'][idx], arr['ang'][idx],
                          arr['z0'][idx], arr['z1'][idx], 3 + mats, mats)
        T = FAR_TILE if k[0] else TILE
        ox, oy = (k[1] + 0.5) * T, (k[2] + 0.5) * T
        ob = acc.build(f'kota_{"jauh" if k[0] else "dekat"}_{k[1]}_{k[2]}_{k[3]:.2f}', bmats, (ox, oy, acc.zmin), coll)
        if ob is None:
            continue
        era.span(ob, t_in=k[3], mode_in='grow', dur_in=GROW)
        n_obj += 1
    print(f'[city] buildings: {n_obj} objects, {time.time() - T0:.1f} s', flush=True)

    # --- roads and lamps: groups (road tile, time bucket)
    pieces, lquads, lled = [], [], []
    excl_bb = [((min(p[0] for p in r), min(p[1] for p in r), max(p[0] for p in r), max(p[1] for p in r)), r)
               for r in excl + abraj_rings]
    for rd in roads_all:
        res = _road_geometry(rd, rng, excl_bb)
        if res is None:
            continue
        pcs, lamps = res
        mat = ROADS[rd['hw']][1]
        pieces += [(mx, my, Rr, Ll, mat) for mx, my, Rr, Ll in pcs]
        for quad, is_led in lamps:
            lquads.append(quad); lled.append(is_led)
    rgroups = {}
    def rkey(x, y):
        return (int(math.floor(x / ROAD_TILE)), int(math.floor(y / ROAD_TILE)), _tkey(road_t(x, y), ROAD_TBUCKET))
    for mx, my, Rr, Ll, mat in pieces:
        rgroups.setdefault(rkey(mx, my), _Acc()).strip(Rr, Ll, mat)
    n_lamps = 0
    if lquads:
        LQ = np.concatenate(lquads); LL = np.concatenate(lled)
        LC = LQ[:, :, :2].mean(1)
        bad = np.zeros(len(LQ), bool)
        for ring in excl + abraj_rings:
            bad |= _inside(LC[:, 0], LC[:, 1], ring)
        lg = {}
        for q in np.nonzero(~bad)[0]:
            lg.setdefault(rkey(float(LC[q, 0]), float(LC[q, 1])), []).append(q)
        for k, idx in lg.items():
            idx = np.array(idx)
            acc = rgroups.setdefault(k, _Acc())
            acc.quads(LQ[idx[~LL[idx]]], 2); acc.quads(LQ[idx[LL[idx]]], 3)
            n_lamps += len(idx)
    n_road = 0
    for k in sorted(rgroups):
        acc = rgroups[k]
        ox, oy = (k[0] + 0.5) * ROAD_TILE, (k[1] + 0.5) * ROAD_TILE
        zmin = acc.zmin if acc.zmin < 1e8 else 0.0
        ob = acc.build(f'jalan_{k[0]}_{k[1]}_{k[2]:.1f}', rmats, (ox, oy, zmin), coll)
        if ob is None:
            continue
        era.span(ob, t_in=k[2], mode_in='pop')
        n_road += 1
    print(f'[city] roads: {n_road} objects, {len(pieces)} pieces, {n_lamps} lamps; total {time.time() - T0:.1f} s', flush=True)
