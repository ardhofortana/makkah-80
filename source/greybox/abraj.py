"""Abraj Al Bait kotak abu-abu (BRIEF bagian 2, 5, 7): podium, enam menara hotel, Menara Jam 601 m, muka jam, bulan sabit.

Semua massa dari OSM: relasi 12896421 (tapak kompleks, dari osm.core) dan setiap `building:part` di dalamnya
(+-163 bagian; Menara Jam +-49 bagian berpusat di (-66, -486), tinggi sampai 601 m). Setiap bagian diekstrusi dari
min_height sampai height di atas medan tapak (Bulbul/Ajyad sudah rata, +-8 m).
Tumbuh bertahap dtk 65-68 (plan.ABRAJ): podium -> menara hotel -> batang Menara Jam -> bagian jam -> menara puncak
-> bulan sabit. Malam dtk 72-78: jendela hangat, muka jam putih kehijauan, cincin dan puncak hijau, bulan sabit menyala.
Muka jam: empat panel 43 x 43 m sedikit menonjol (BRIEF bagian 5), pusat JAM_Z di atas tanah (antara bagian OSM
426-469 m dan perkiraan dari foto senja +-420 m). Tanpa angka atau tulisan (aturan 13).
Data © OpenStreetMap contributors, ODbL.
"""
import math
import bmesh
import bpy
from lib import era, geo, osm, plan, terrain, citytime
from lib.mats import M

NAME = 'abraj'
REL = '12896421'                 # أبراج الساعة, tapak kompleks
CENTER = (-66.0, -486.0)         # Menara Jam
T0, T1 = plan.ABRAJ['t0'], plan.ABRAJ['t1']
PODIUM_PLINTH = 30.0             # tapak kompleks diekstrusi setinggi ini (celah di antara bagian podium)
JAM_Z = 440.0                    # pusat muka jam di atas tanah
JAM = 43.0                       # sisi muka jam
CINCIN = 47.0                    # bingkai hijau di belakang muka jam
SABIT_R = (14.5, 12.6, 4.6)      # bulan sabit: jari-jari luar, dalam, geser pusat lingkaran dalam ke atas
SHAFT_TOP, CLOCK_TOP, SPIRE_TOP = 416.6, 469.1, 577.1

_cache = {}

def complex_rings():
    if 'rings' not in _cache:
        _cache['rings'] = osm.multipolygon_outers(REL, 'outer')
    return _cache['rings']

def parts():
    """[(id, ring, min_h, h)] setiap building:part OSM di dalam tapak kompleks."""
    if 'parts' in _cache:
        return _cache['parts']
    rings = complex_rings()
    out = []
    for e in osm.overpass('osm_buildings'):
        t = e.get('tags', {})
        if 'building:part' not in t or e.get('type') != 'way':
            continue
        xy = osm.element_xy(e)
        if len(xy) > 1 and xy[0] == xy[-1]:
            xy = xy[:-1]
        if len(xy) < 3:
            continue
        cx = sum(p[0] for p in xy) / len(xy); cy = sum(p[1] for p in xy) / len(xy)
        if not any(citytime._in_poly(cx, cy, r) for r in rings):
            continue
        h = osm.num(t.get('height'))
        if h is None:
            continue
        mh = osm.num(t.get('min_height'), 0.0) or 0.0
        if h - mh < 0.3:
            continue
        out.append((e['id'], xy, mh, h))
    _cache['parts'] = out
    return out

def part_ids():
    return {p[0] for p in parts()}

def _centroid(ring):
    return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))

def _split_walls(ob, wall_mat):
    """Tambah slot bahan fasad (jendela malam) untuk muka tegak; atap tetap bahan pertama."""
    me = ob.data
    me.materials.append(wall_mat)
    for p in me.polygons:
        if abs(p.normal.z) < 0.5:
            p.material_index = len(me.materials) - 1

def _stack(name, items, base_z, mat, wall_mat, coll):
    """Gabung beberapa bagian (ring, z_bawah, z_atas) jadi satu objek; asal objek di base_z (dasar tahap)."""
    obs = []
    for k, (ring, za, zb) in enumerate(items):
        obs.append(geo.prism(f'{name}_{k}', ring, zb - za, z0=za, mat=mat, collection=coll))
    ob = geo.join(obs, name)
    # pindahkan asal ke dasar tahap tanpa menggeser geometri
    dz = ob.location.z - base_z
    if abs(dz) > 1e-6:
        for v in ob.data.vertices:
            v.co.z += dz
        ob.location.z = base_z
    if wall_mat is not None:
        _split_walls(ob, wall_mat)
    return ob

def _emissive(name, base, color, peak, base_color=None):
    from greybox.city import _night_socket
    m = (M(base).copy() if base else bpy.data.materials.new(name))
    m.name = name; m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    if base_color is not None:
        b.inputs['Base Color'].default_value = (*base_color, 1); m.diffuse_color = (*base_color, 1)
    b.inputs['Emission Color'].default_value = (*color, 1)
    nt.links.new(_night_socket(nt, peak), b.inputs['Emission Strength'])
    return m

def _crescent(name, z, mat, coll):
    """Bulan sabit tegak (tanduk ke atas) menghadap utara, tebal 2,5 m. Asal di ujung bawah."""
    R, r, d = SABIT_R
    zi = (R * R - r * r + d * d) / (2 * d); xi = math.sqrt(max(R * R - zi * zi, 0.0))
    a_out = math.atan2(zi, xi)                       # sudut tanduk pada lingkaran luar
    a_in = math.atan2(zi - d, xi)
    n = 24
    pts = []
    for k in range(n + 1):                           # busur luar dari tanduk kanan turun ke tanduk kiri
        a = a_out - (math.pi + 2 * a_out) * k / n
        pts.append((R * math.cos(a), R * math.sin(a)))
    for k in range(1, n):                            # busur dalam kembali
        a = math.pi - a_in + (math.pi + 2 * a_in) * k / n
        pts.append((r * math.cos(a), d + r * math.sin(a)))
    bm = bmesh.new()
    vs = [bm.verts.new((x, -1.25, zz + R)) for x, zz in pts]
    f = bm.faces.new(vs)
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, verts=[g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)], vec=(0, 2.5, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = (CENTER[0], CENTER[1], z)
    coll.objects.link(ob)
    return ob

def build(scene):
    from greybox.city import window_material
    coll = geo.coll(NAME)
    g = float(terrain.height(*CENTER))
    stone, dark = M('saudi_stone'), M('modern_dark')
    fasad = window_material('saudi_stone', 'abraj_fasad', peak=0.35, lit=0.3)
    jam_mat = _emissive('abraj_muka_jam', 'marble', (0.86, 1.0, 0.90), 1.6)
    hijau = _emissive('abraj_hijau', None, (0.12, 1.0, 0.25), 0.35, base_color=(0.10, 0.22, 0.14))
    puncak = _emissive('abraj_puncak', 'modern_dark', (0.12, 1.0, 0.3), 0.07)
    sabit = _emissive('abraj_sabit', 'gold', (0.35, 1.0, 0.3), 0.3)

    P = parts()
    podium, hotels, crowns, shaft, clock, spire = [], [], [], [], [], []
    for pid, ring, mh, h in P:
        c = _centroid(ring); dc = math.dist(c, CENTER)
        if mh < 1.0 and h <= 90:
            podium.append((ring, g + mh, g + h))
        elif dc < 60 and h > 300:
            if h <= SHAFT_TOP:
                shaft.append((ring, g + mh, g + h))
            elif h <= CLOCK_TOP:
                clock.append((ring, g + mh, g + h))
            elif h <= SPIRE_TOP:
                spire.append((ring, g + mh, g + h))
            # bagian 577-601 m diganti bulan sabit
        elif mh >= 200:
            crowns.append((c, ring, g + mh, g + h))
        else:
            hotels.append((c, ring, g + mh, g + h))
    for ring in complex_rings():
        podium.append((ring, g - 0.5, g + PODIUM_PLINTH))

    # 1. podium 15 lantai (65,0-66,0)
    ob = _stack('abraj_podium', podium, g - 0.5, stone, fasad, coll)
    era.span(ob, t_in=T0, mode_in='grow', dur_in=1.0)
    # 2. enam menara hotel + mahkota (65,6-67,6), bertahap, tertinggi dulu
    hotels.sort(key=lambda it: (-(it[3] - it[2]), it[0][0]))
    for k, (c, ring, za, zb) in enumerate(hotels):
        items = [(ring, za, zb)]
        for cc, rr, ca, cb in crowns:
            if math.dist(cc, c) < 40:
                items.append((rr, ca, cb))
        ob = _stack(f'abraj_menara_{k}', items, za, stone, fasad, coll)
        era.span(ob, t_in=T0 + 0.6 + 0.12 * k, mode_in='grow', dur_in=1.4)
    # 3. Menara Jam: batang (66,2-67,5), bagian jam (67,45-67,8), puncak (67,7-67,95), bulan sabit (67,9-68,0)
    ob = _stack('abraj_jam_batang', shaft, min(it[1] for it in shaft), stone, fasad, coll)
    era.span(ob, t_in=T0 + 1.2, mode_in='grow', dur_in=1.3)
    z_clock = min(it[1] for it in clock)
    ob_c = _stack('abraj_jam_bagian', clock, z_clock, dark, None, coll)
    era.span(ob_c, t_in=T0 + 2.45, mode_in='grow', dur_in=0.35)
    # muka jam: bingkai hijau + panel putih di empat sisi bagian jam
    xs = [p[0] for it in clock for p in it[0]]; ys = [p[1] for it in clock for p in it[0]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    zc = g + JAM_Z
    faces = []
    for nx, ny, edge in ((0, 1, y1), (0, -1, y0), (1, 0, x1), (-1, 0, x0)):
        rot = 0.0 if ny else 90.0
        for size, depth, out, mat in ((CINCIN, 1.0, 0.5, hijau), (JAM, 1.0, 1.1, jam_mat)):
            px = cx if ny else edge + nx * out
            py = cy if nx else edge + ny * out
            faces.append(geo.box('abraj_muka', size, depth, size, (px, py, zc - size / 2), rot, mat, coll))
    ob_f = geo.join(faces, 'abraj_muka_jam')
    era.span(ob_f, t_in=T0 + 2.8, mode_in='pop')
    if spire:
        z_sp = min(it[1] for it in spire)
        ob_s = _stack('abraj_jam_puncak', spire, z_sp, puncak, None, coll)
        era.span(ob_s, t_in=T0 + 2.7, mode_in='grow', dur_in=0.25)
    z_top = max(it[2] for it in spire) if spire else g + 577.0
    ob_m = _crescent('abraj_bulan_sabit', z_top, sabit, coll)
    era.span(ob_m, t_in=T0 + 2.9, mode_in='grow', dur_in=0.1)
    print(f'[abraj] {len(P)} bagian OSM: podium {len(podium)}, hotel {len(hotels)}+{len(crowns)}, '
          f'jam {len(shaft)}/{len(clock)}/{len(spire)}; puncak bulan sabit {ob_m.location.z + ob_m.dimensions.z - g:.0f} m di atas tanah', flush=True)
