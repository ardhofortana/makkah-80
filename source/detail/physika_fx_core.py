"""Inti physika_fx (sisi build): kumpulkan rumah, ekspor masukan bake, bake di proses Blender terpisah (cache),
lalu pasang hasilnya ke adegan film. Dipanggil oleh detail/physika_fx.py; lihat docstring di sana.
"""
import fcntl, hashlib, json, math, os, shutil, subprocess, sys, time
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from lib import era, geo
from lib import camera as camlib

NAME = 'physika_fx'
VERSION = 'pfx-3'
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BAKE_SCRIPT = os.path.join(HERE, 'physika_fx_bake.py')
PROTECT = ('kaaba', 'kabah', 'ka_bah', 'hijr', 'maqam', 'kiswah', 'hajar')     # tidak pernah disentuh physika
F = era.frame
T0 = time.time()

# ---------------------------------------------------------------------------------------------- kualitas
# Ukuran sel Voronoi (m): size_ref pada 75 m dari kamera, sebanding jarak, dibatasi size_min..size_max (x1,5 di luar
# bingkai). Voxel debu (m) per kelas: 'near' = dalam bingkai dan < 105 m dari kamera, 'far' = lebih jauh, 'off' = di
# luar bingkai (tanpa debu).
COMMON = dict(
    roof_th=0.34,          # tebal atap/lantai yang dibiarkan pejal di atas rongga (m)
    wall_th=0.74,          # tebal dinding minimum (rongga di-inset sejauh ini dari kulit luar)
    ring_h=0.02,           # bagian di bawah tanah yang tetap diam (m di atas tanah)
    min_piece_vol=0.012,   # pulau lebih kecil digabung ke kepingan tetangganya (m3)
    time_scale=0.7,        # gerak diperlambat: runtuh jauh, lembut
    friction=0.4, lin_damp=0.15, ang_damp=0.35,
    density=1650.0,        # bata lumpur / batu kering bercampur (kg/m3)
    sigma=1.6e5,           # kuat ikat (Pa) x luas bidang = gaya patah, seperti physika (ambang = gaya/240)
    hold=40.0,             # pengali ambang sebelum melemah (praktis tak patah)
    weak=0.004,            # pengali ambang setelah melemah (patah oleh bobotnya sendiri)
    # jadwal (frame film setelah t_collapse): kepingan diam (kinematik) sampai dilepas dengan dorongan kecil
    roof_delay=1, roof_spread=14, roof_hold=8, roof_fade=6,       # atap: tengah dulu (runtuh ke rongga), lalu tepi
    wall_delay=5, wall_spread=5, wall_jit=4, wall_hold=6, wall_fade=8,     # dinding: kaki amblas, atas melorot
    side_spread=8,         # tiap sisi rumah mulai pada frame berbeda
    upper_lag=3,           # bagian atas dilepas sesaat setelah kakinya mulai amblas
    base_band=0.38,        # pita kaki dinding (fraksi tinggi rumah) yang amblas ke tanah
    sink_frames=16,        # lama kaki amblas (frame film)
    gap=0.035,             # celah tumbukan antarkepingan (m), lihat bake
    chunk=2.0,             # kepingan yang dilepas bersamaan dalam kotak ini berpadu sebentar (bongkahan)
    nudge=0.5,             # kecepatan tumpah bagian atas dinding (m/s), keluar/ke dalam per sisi
    outward=0.4,           # peluang satu sisi dinding rebah keluar (sisanya ke dalam rumah)
    turbulence=0.9,
)
QUALITY = {
    'draft': dict(COMMON, name='draft', size_ref=0.95, size_min=0.85, size_max=1.6,
                  voxel_near=0.2, voxel_far=0.3, dust_amount=2.5, dust_far=True,
                  substeps=8, iterations=10, threads=2),
    # voxel debu final: physika membatasi gabungan grid debu satu frame 512 MiB (dust::Budget, tetap, tidak ikut RAM).
    # 0,12/0,18 m melewatinya sekitar f269 ("Combined smoke allocation exceeds the available budget") sehingga bake
    # final gagal dan render 4K pertama keluar tanpa runtuhan. Dari jumlah daun VDB draft (puncak 15.929 di f299),
    # 0,15/0,22 m memakai sekitar 0,5x memori 0,12/0,18 (perkiraan puncak ~300 MiB).
    'final': dict(COMMON, name='final', size_ref=0.55, size_min=0.5, size_max=1.0,
                  voxel_near=0.15, voxel_far=0.22, dust_amount=2.5, dust_far=True,
                  substeps=20, iterations=20, threads=0),
}
NEAR_D = 105.0

# rubble: tenggelam gaya era sebelum serambi Utsman (10,2 dtk) dan sebelum dinding Umar yang tumbuh menembusnya
SINK_FROM, SINK_JIT, SINK_DUR = 9.8, 0.6, 0.7
RING_SINK = (10.3, 0.2, 0.6)
EARLY_SINK = (14, 0.8)         # keping yang akan ditembus dinding Umar: mulai 14 frame sebelumnya, 0,8 dtk
DUST_FADE = (9.9, 11.8)        # kepadatan debu memudar (dtk): puncak ~9,6-9,9, menipis jelas di 10,5
DUST_LINEAR = (0.60, 0.46, 0.31)  # albedo linear: debu halus pasir/tanah liat lebih terang dari tanahnya (palet 'sand')
DUST_DENSITY = 0.42
DUST_NOISE = dict(scale=0.22, rise=1.6, band=(0.36, 0.66), floor=0.08, peak=1.5)
DUST_STEP = 0.8                # m, langkah ray-marching volume debu
DUST_EXT = 0.025               # /m: debu yang lebih tipis dari ini dianggap ruang kosong saat render (clipping volume)
DUST_MASK = (2.0, 7.0)          # m dari zona Ka'bah/Hijr/Maqam: debu 0 di dalam, penuh di luar
F_END_SIM = 12.4               # akhir rentang bake (dtk)
VMAX, WMAX = 0.42, 22.0       # batas gerak keping per frame (m, derajat), lihat gentle()


def log(*a):
    print('[physika_fx]', *a, flush=True)


def h01(*k):
    return int(hashlib.sha1(repr(k).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def quality():
    q = os.environ.get('PHYSIKA_FX_QUALITY', 'draft').strip().lower() or 'draft'
    if q not in QUALITY:
        log(f'PHYSIKA_FX_QUALITY={q!r} tidak dikenal -> draft'); q = 'draft'
    return dict(QUALITY[q])


def cache_root():
    return os.environ.get('PHYSIKA_FX_CACHE') or os.path.join(ROOT, 'cache', 'bake', NAME)


def physika_version():
    for base in [os.path.join(p, 'extensions') for p in bpy.utils.script_paths_pref()] + \
                [os.path.join(bpy.utils.resource_path('USER'), 'extensions')]:
        for repo in ('user_default', 'blender_org'):
            f = os.path.join(base, repo, 'physika', 'blender_manifest.toml')
            if os.path.exists(f):
                for line in open(f):
                    if line.strip().startswith('version'):
                        return line.split('=')[1].strip().strip('"\'')
    return 'unknown'


def wind():
    try:
        d = json.load(open(os.path.join(ROOT, 'pipeline', 'look', 'look.json')))
        def find(x):
            if isinstance(x, dict):
                if 'wind' in x and isinstance(x['wind'], list) and len(x['wind']) == 3:
                    return x['wind']
                for v in x.values():
                    r = find(v)
                    if r: return r
            elif isinstance(x, list):
                for v in x:
                    r = find(v)
                    if r: return r
            return None
        w = find(d)
        if w:
            return tuple(float(c) for c in w)
    except Exception:
        pass
    return (1.2, -0.6, 0.0)


# ---------------------------------------------------------------------------------------------- utilitas
def fcurves(ob):
    ad = ob.animation_data
    return era._fcurves(ad.action) if ad and ad.action else []


def fc_value(ob, path, idx, frame, default):
    for fc in fcurves(ob):
        if fc.data_path == path and fc.array_index == idx:
            return fc.evaluate(frame)
    return default


def rest_matrix(ob):
    """Matriks dunia objek sebelum animasi era menyentuhnya (frame 1)."""
    loc = [fc_value(ob, 'location', i, 1, ob.location[i]) for i in range(3)]
    scl = [fc_value(ob, 'scale', i, 1, ob.scale[i]) for i in range(3)]
    return Matrix.LocRotScale(Vector(loc), ob.rotation_euler.to_quaternion(), Vector(scl))


def mesh_arrays(me):
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co)
    ls = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', ls)
    lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', lt)
    lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv)
    mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
    return co.reshape(-1, 3), ls, lt, lv, mi


def face_islands(me):
    """Indeks pulau per muka (terhubung lewat titik bersama)."""
    co, ls, lt, lv, mi = mesh_arrays(me)
    par = np.arange(len(co))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for s, t in zip(ls, lt):
        r0 = find(lv[s])
        for k in range(s + 1, s + t):
            r = find(lv[k])
            if r != r0: par[r] = r0
    roots = np.array([find(v) for v in range(len(co))])
    return roots[lv[ls]] if len(ls) else np.zeros(0, int)


def set_attr(me, name, domain, dtype, values):
    a = me.attributes.get(name)
    if a is not None:
        me.attributes.remove(a)
    a = me.attributes.new(name, dtype, domain)
    a.data.foreach_set('vector' if dtype == 'FLOAT_VECTOR' else 'value', np.asarray(values, np.float32).ravel())


def island_attr(me, key):
    """pfx_isl: acak per cangkang (pengganti Geometry > Random Per Island yang tidak tahan pemotongan)."""
    isl = face_islands(me)
    lut = {r: h01(key, int(i)) for i, r in enumerate(sorted(set(isl.tolist())))}
    set_attr(me, 'pfx_isl', 'FACE', 'FLOAT', [lut[r] for r in isl.tolist()])


def proj(cam, p):
    """Proyeksi kamera film (camera.at) -> (ndc x, ndc y, jarak)."""
    pos, tgt, lens = cam
    pos, tgt = Vector(pos), Vector(tgt)
    fw = (tgt - pos).normalized(); rt = fw.cross(Vector((0, 0, 1))).normalized(); up = rt.cross(fw)
    d = Vector(p) - pos; z = d.dot(fw)
    if z <= 0.1:
        return 9.0, 9.0, z
    sc = bpy.context.scene
    asp = sc.render.resolution_x / max(sc.render.resolution_y, 1)
    return d.dot(rt) / z * lens / 18.0, d.dot(up) / z * lens / (18.0 / asp), d.length


# ---------------------------------------------------------------------------------------------- bahan
_PATCHED = {}


def _patch_tree(nt):
    """Ganti masukan yang bergantung pada objek/pulau dengan atribut yang dibawa kepingan."""
    changed = False
    for nd in list(nt.nodes):
        repl = []
        if nd.type == 'TEX_COORD':
            repl = [('Object', 'GEOMETRY', 'pfx_rest', 'Vector')]
        elif nd.type == 'OBJECT_INFO':
            repl = [('Random', 'OBJECT', 'pfx_rnd', 'Fac'), ('Location', 'OBJECT', 'pfx_loc', 'Vector')]
        elif nd.type == 'NEW_GEOMETRY':
            repl = [('Random Per Island', 'GEOMETRY', 'pfx_isl', 'Fac')]
        elif nd.type == 'GROUP' and nd.node_tree:
            sub = nd.node_tree.copy(); sub.name = NAME + '_' + nd.node_tree.name
            if _patch_tree(sub):
                nd.node_tree = sub; changed = True
            else:
                bpy.data.node_groups.remove(sub)
        for out, typ, attr, sock in repl:
            o = nd.outputs.get(out)
            if o is None or not o.is_linked:
                continue
            a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_type = typ; a.attribute_name = attr
            a.location = nd.location + Vector((0, -220))
            for l in list(o.links):
                nt.links.new(a.outputs[sock], l.to_socket)
            changed = True
    return changed


def patched(m):
    """Salinan bahan 'physika_fx_<nama>' (sekali per bahan); bahan tanpa masukan objek dipakai apa adanya."""
    if m is None:
        return None
    if m.name in _PATCHED:
        return _PATCHED[m.name]
    out = m
    if m.node_tree is not None:
        c = m.copy(); c.name = NAME + '_' + m.name       # bahan khusus modul: awalan nama modul
        if _patch_tree(c.node_tree):
            out = c
        else:
            bpy.data.materials.remove(c)
    _PATCHED[m.name] = out
    return out


def interior_mats(house):
    """Bahan muka potong (bata lumpur / batu kering) dan rongga (lumpur), dari palet detail bila ada."""
    names = [m.name for m in house.data.materials if m]
    def find(key, fallback):
        for n in names:
            if n.endswith(key):
                return bpy.data.materials[n]
        try:
            from lib.mats import M
            return M(key)
        except Exception:
            pass
        try:
            from lib.mats import M
            return M(fallback)
        except Exception:
            return house.data.materials[0] if house.data.materials else None
    if any(n.endswith('mudbrick') for n in names):
        cut = find('mudbrick', 'mud')
    elif any(n.endswith('dry_stone') for n in names):
        cut = find('dry_stone', 'stone_yellow')
    else:
        cut = find('mudbrick', 'mud')
    return cut, find('mud', 'mud')


# ---------------------------------------------------------------------------------------------- pengumpulan
def collect(scene):
    houses = sorted((o for o in scene.objects if o.type == 'MESH' and o.get('physika') == 'runtuh_debu'
                     and not any(p in o.name.lower() for p in PROTECT)), key=lambda o: o.name)
    perab = sorted((o for o in scene.objects if o.name.startswith('perabot_umar_') and o.get('perabot')),
                   key=lambda o: o.name)
    only = [s for s in os.environ.get('PHYSIKA_FX_ONLY', '').split(',') if s]
    if only:
        houses = [o for o in houses if any(s in o.name for s in only)]
        perab = [o for o in perab if any(o.name.replace('perabot_', 'rumah_') in h.name for h in houses)]
    return houses, perab


def classify(houses):
    """Kelas kualitas per rumah dari kamera film di sekitar saat runtuhnya."""
    out = {}
    for o in houses:
        t = float(o['t_collapse'])
        M = rest_matrix(o)
        bb = [M @ Vector(c) for c in o.bound_box]
        best = (False, 1e9)
        for dt in (0.0, 0.4, 0.8, 1.2):
            cam = camlib.at(t + dt)
            for p in bb + [sum(bb, Vector()) / 8]:
                x, y, d = proj(cam, p)
                inside = abs(x) <= 1.02 and abs(y) <= 1.02
                best = (best[0] or inside, min(best[1], d) if inside else best[1])
        cls = 'off' if not best[0] else ('near' if best[1] < NEAR_D else 'far')
        out[o.name] = dict(cls=cls, dist=round(best[1], 1) if best[0] else None)
    return out


def ground_bvh(scene, boxes):
    """BVH tanah di sekitar rumah (tanah_detail bila ada, kalau tidak lantai/medan)."""
    names = ['tanah_detail'] if scene.objects.get('tanah_detail') else ['lantai_pasir', 'medan_dekat']
    V, Fc = [], []
    for nm in names:
        ob = scene.objects.get(nm)
        if ob is None or ob.type != 'MESH':
            continue
        co, ls, lt, lv, _ = mesh_arrays(ob.data)
        M = np.array(rest_matrix(ob))
        cw = co @ M[:3, :3].T + M[:3, 3]
        keep = np.zeros(len(ls), bool)
        cx = np.add.reduceat(cw[lv, 0], ls) / lt if len(ls) else np.zeros(0)
        cy = np.add.reduceat(cw[lv, 1], ls) / lt if len(ls) else np.zeros(0)
        for lo, hi in boxes:
            keep |= (cx > lo[0] - 1) & (cx < hi[0] + 1) & (cy > lo[1] - 1) & (cy < hi[1] + 1)
        base = len(V)
        idx = np.nonzero(keep)[0]
        used = {}
        for i in idx:
            f = []
            for k in range(ls[i], ls[i] + lt[i]):
                v = int(lv[k])
                if v not in used:
                    used[v] = base + len(used); V.append(tuple(cw[v]))
                f.append(used[v])
            Fc.append(f)
    if not Fc:
        return None
    return BVHTree.FromPolygons(V, Fc)


def heightfield(bvh, lo, hi, step=0.4, z_top=80.0):
    nx = max(2, int(math.ceil((hi[0] - lo[0]) / step)) + 1); ny = max(2, int(math.ceil((hi[1] - lo[1]) / step)) + 1)
    xs = np.linspace(lo[0], hi[0], nx); ys = np.linspace(lo[1], hi[1], ny)
    Z = np.zeros((ny, nx))
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            hit = bvh.ray_cast(Vector((x, y, z_top)), Vector((0, 0, -1))) if bvh else (None,)
            Z[j, i] = hit[0].z if hit[0] is not None else 0.0
    return xs, ys, Z


def hf_mesh(name, xs, ys, Z):
    me = bpy.data.meshes.new(name)
    nx, ny = len(xs), len(ys)
    V = [(x, y, Z[j, i]) for j, y in enumerate(ys) for i, x in enumerate(xs)]
    Fc = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    me.from_pydata(V, [], Fc); me.update()
    return me


def neighbours_mesh(scene, houses, perab, lo, hi, name):
    """Bangunan lain yang berdiri saat runtuh (8,0-9,5 dtk), dipangkas ke kotak; penabrak pasif."""
    skip = {o.name for o in houses} | {o.name for o in perab}
    dg = bpy.context.evaluated_depsgraph_get()
    V, Fc = [], []
    coll = bpy.data.collections.get('early')
    cands = list(coll.all_objects) if coll else []
    for ob in cands:
        if ob.type != 'MESH' or ob.name in skip or ob.get('physika') or ob.get('perabot'):
            continue
        if any(p in ob.name.lower() for p in PROTECT):
            continue
        if not (ob.get('t_in', -1) <= 8.0 and ob.get('t_out', 999) >= 9.0):
            continue
        M = rest_matrix(ob)
        bb = [M @ Vector(c) for c in ob.bound_box]
        if (max(p.x for p in bb) < lo[0] or min(p.x for p in bb) > hi[0] or
                max(p.y for p in bb) < lo[1] or min(p.y for p in bb) > hi[1]):
            continue
        me = ob.evaluated_get(dg).to_mesh()
        co, ls, lt, lv, _ = mesh_arrays(me)
        Mn = np.array(M); cw = co @ Mn[:3, :3].T + Mn[:3, 3]
        ok = (cw[:, 0] > lo[0]) & (cw[:, 0] < hi[0]) & (cw[:, 1] > lo[1]) & (cw[:, 1] < hi[1])
        used = {}
        for s, t in zip(ls, lt):
            vs = lv[s:s + t]
            if not ok[vs].any():
                continue
            f = []
            for v in vs:
                v = int(v)
                if v not in used:
                    used[v] = len(V); V.append(tuple(cw[v]))
                f.append(used[v])
            Fc.append(f)
        ob.evaluated_get(dg).to_mesh_clear()
    if not Fc:
        return None
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], Fc); me.update()
    return me


def realize_perabot(scene, perab, t_of):
    """Perabot jalan -> benda nyata terpisah (mesh terpusat, atribut pfx_rest = koordinat lokal proto)."""
    items = []
    if not perab:
        return items
    dg = bpy.context.evaluated_depsgraph_get()
    names = {o.name for o in perab}
    for inst in dg.object_instances:
        if not (inst.is_instance and inst.parent and inst.parent.original.name in names):
            continue
        ob = inst.object
        if ob.type != 'MESH' or not len(ob.data.polygons):
            continue
        src = ob.original.data if ob.original else ob.data
        mw = inst.matrix_world.copy()
        items.append(dict(src=src, mw=mw, parent=inst.parent.original.name, proto=ob.original.name))
    for o in perab:                                # muka nyata (naungan pelepah) per pulau
        if not len(o.data.polygons):
            continue
        isl = face_islands(o.data)
        for r in sorted(set(isl.tolist())):
            items.append(dict(src=o.data, faces=np.nonzero(isl == r)[0], mw=rest_matrix(o), parent=o.name, proto=o.name))
    out = []
    for k, it in enumerate(items):
        src = it['src']
        b = bmesh.new(); b.from_mesh(src)
        if 'faces' in it:
            keep = set(int(i) for i in it['faces']); b.faces.ensure_lookup_table()
            bmesh.ops.delete(b, geom=[f for f in b.faces if f.index not in keep], context='FACES')
        bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
        if not b.faces:
            b.free(); continue
        rest = [v.co.copy() for v in b.verts]
        if 'faces' in it:                          # muka perabot: koordinat objek perabot
            pass
        b.transform(it['mw'])
        c = sum((v.co for v in b.verts), Vector()) / len(b.verts)
        bmesh.ops.translate(b, verts=b.verts, vec=-c)
        nm = f'pfx_item_{k:03d}'
        me = bpy.data.meshes.new(nm); b.to_mesh(me)
        vol = abs(b.calc_volume(signed=True)); b.free()
        for m in src.materials:
            me.materials.append(m)
        set_attr(me, 'pfx_rest', 'POINT', 'FLOAT_VECTOR', [tuple(p) for p in rest])
        island_attr(me, nm)
        proto = it['proto']
        dens = 300.0 if any(s in proto for s in ('pelepah', 'naungan', 'keranjang', 'tangga', 'tiang')) else 1400.0
        if vol < 1e-4:
            bb = np.array([v.co for v in me.vertices]); vol = float(np.prod(np.maximum(bb.max(0) - bb.min(0), 0.02))) * 0.3
        out.append(dict(name=nm, me=me, loc=tuple(c), vol=vol, density=dens, parent=it['parent'], proto=proto,
                        t_c=t_of(it['parent'])))
    return out


# ---------------------------------------------------------------------------------------------- masukan + hash
def prepare(scene, houses, perab, Q):
    """-> (params, datablocks untuk input.blend, sidik hash)."""
    hsh = hashlib.sha1()
    hsh.update(VERSION.encode()); hsh.update(open(BAKE_SCRIPT, 'rb').read())
    hsh.update(json.dumps(Q, sort_keys=True).encode())
    pv = physika_version(); hsh.update(pv.encode())
    cls = classify(houses)
    t_cs = [float(o['t_collapse']) for o in houses]
    F0 = F(min(t_cs)) - 2; F1 = F(F_END_SIM)
    boxes = []
    rest = {}
    for o in houses:
        M = rest_matrix(o); rest[o.name] = M
        bb = [M @ Vector(c) for c in o.bound_box]
        lo = (min(p.x for p in bb) - 7, min(p.y for p in bb) - 7); hi = (max(p.x for p in bb) + 7, max(p.y for p in bb) + 7)
        boxes.append((lo, hi))
    t_of = {o.name.replace('rumah_', 'perabot_')[:len('perabot_umar_00.00')]: float(o['t_collapse']) for o in houses}
    items = realize_perabot(scene, perab, lambda p: t_of.get(p, min(t_cs)))
    gboxes = boxes + [((it['loc'][0] - 4, it['loc'][1] - 4), (it['loc'][0] + 4, it['loc'][1] + 4)) for it in items]
    bvh = ground_bvh(scene, gboxes)
    blocks = []; P_h = []; colliders = []
    for o, (lo, hi) in zip(houses, boxes):
        M = rest[o.name]
        me = o.data.copy(); me.name = o.name + '_in'
        island_attr(me, o.name)
        ob = bpy.data.objects.new('pfx_in_' + o.name, me); ob.matrix_world = M
        blocks.append(ob); src_name = ob.name
        co, ls, lt, lv, mi = mesh_arrays(me)
        hsh.update(o.name.encode()); hsh.update(np.round(co, 4).tobytes()); hsh.update(lv.tobytes()); hsh.update(mi.tobytes())
        hsh.update(np.round(np.array(M), 4).tobytes()); hsh.update(repr([m.name if m else '' for m in me.materials]).encode())
        xs, ys, Z = heightfield(bvh, lo, hi)
        # tanah di bawah tapak: median tinggi di dalam kotak tapak rumah
        bb = [M @ Vector(c) for c in o.bound_box]
        ins = [Z[j, i] for j, y in enumerate(ys) for i, x in enumerate(xs)
               if min(p.x for p in bb) <= x <= max(p.x for p in bb) and min(p.y for p in bb) <= y <= max(p.y for p in bb)]
        zg = float(np.median(ins)) if ins else float(M.translation.z)
        gme = hf_mesh(f'pfx_col_tanah_{o.name}', xs, ys, Z)
        gob = bpy.data.objects.new(gme.name, gme); blocks.append(gob); colliders.append(gob.name)
        hsh.update(np.round(Z, 3).tobytes())
        nme = neighbours_mesh(scene, houses, perab, lo, hi, f'pfx_col_tetangga_{o.name}')
        if nme is not None:
            nob = bpy.data.objects.new(nme.name, nme); blocks.append(nob); colliders.append(nob.name)
            hsh.update(np.round(mesh_arrays(nme)[0], 3).tobytes())
        c = cls[o.name]['cls']; t = float(o['t_collapse'])
        # ukuran kepingan sebanding jarak kamera: ukuran di layar kira-kira tetap
        dist = cls[o.name]['dist'] or 200.0
        size = min(Q['size_max'], max(Q['size_min'], Q['size_ref'] * dist / 75.0)) * (1.5 if c == 'off' else 1.0)
        dust = c == 'near' or (c == 'far' and Q['dust_far'])
        P_h.append(dict(name=o.name, src=src_name, t_collapse=t, f_release=F(t), house_h=float(o.get('house_h', o.dimensions.z)),
                        zg=zg, matrix=[list(r) for r in M], cls=c, dist=cls[o.name]['dist'], size=size,
                        voxel=Q['voxel_near'] if c == 'near' else Q['voxel_far'], dust=dust,
                        nudge_dir=h01(o.name, 'nudge') * 2 * math.pi))
    # tanah di bawah perabot yang berada di luar kotak rumah
    for k, it in enumerate(items):
        p = it['loc']
        if any(lo[0] < p[0] < hi[0] and lo[1] < p[1] < hi[1] for lo, hi in boxes):
            continue
        xs, ys, Z = heightfield(bvh, (p[0] - 3, p[1] - 3), (p[0] + 3, p[1] + 3))
        gme = hf_mesh(f'pfx_col_tanah_item{k:03d}', xs, ys, Z)
        gob = bpy.data.objects.new(gme.name, gme); blocks.append(gob); colliders.append(gob.name)
        hsh.update(np.round(Z, 3).tobytes())
    P_i = []
    for it in items:
        ob = bpy.data.objects.new(it['name'], it['me']); ob.location = it['loc']; blocks.append(ob)
        P_i.append(dict(name=it['name'], src=ob.name, loc=it['loc'], vol=it['vol'], density=it['density'], f_release=F(it['t_c']),
                        parent=it['parent'], proto=it['proto']))
        hsh.update(np.round(mesh_arrays(it['me'])[0], 4).tobytes()); hsh.update(np.round(it['loc'], 4).tobytes())
    P = dict(version=VERSION, quality=Q, physika_version=pv, frame_start=F0, frame_end=F1, seed=638,
             houses=P_h, items=P_i, colliders=colliders, threads=Q['threads'], cpu_offset=0,
             keep_bake=os.environ.get('PHYSIKA_FX_KEEP') == '1')
    hsh.update(json.dumps(dict(P, quality=None), sort_keys=True, default=str).encode())
    # batas thread bake (pilihan mesin, mis. mesin bersama) bukan bagian kunci cache
    if os.environ.get('PHYSIKA_FX_THREADS', '').strip().isdigit():
        P['threads'] = int(os.environ['PHYSIKA_FX_THREADS'])
    return P, blocks, hsh.hexdigest()[:16]


def bake(P, blocks, key):
    """Bake bila belum ada di cache. -> direktori hasil, atau None."""
    root = cache_root(); os.makedirs(root, exist_ok=True)
    d = os.path.join(root, f'{P["quality"]["name"]}-{key}')
    if os.path.exists(os.path.join(d, 'done')):
        return d, False
    if os.environ.get('PHYSIKA_FX_BAKE', '1') == '0':
        log(f'cache {os.path.basename(d)} tidak ada dan PHYSIKA_FX_BAKE=0 -> dilewati')
        return None, False
    lock = open(os.path.join(root, f'.{key}.lock'), 'w')
    fcntl.flock(lock, fcntl.LOCK_EX)              # build lain yang sedang mem-bake hash sama: tunggu
    try:
        if os.path.exists(os.path.join(d, 'done')):
            return d, False
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        bpy.data.libraries.write(os.path.join(d, 'input.blend'), set(blocks), compress=True)
        json.dump(P, open(os.path.join(d, 'params.json'), 'w'), indent=1)
        cmd = [bpy.app.binary_path, '-b', '--python-exit-code', '1', '--python', BAKE_SCRIPT, '--', d]
        log(f'bake {P["quality"]["name"]} -> {os.path.relpath(d, ROOT)} ({len(P["houses"])} rumah, '
            f'{len(P["items"])} perabot, threads {P["threads"] or "semua"})')
        t = time.time()
        with open(os.path.join(d, 'bake.log'), 'w') as lf:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            for line in p.stdout:
                lf.write(line)
                if line.startswith('[physika_fx bake]') or 'Error' in line or 'Traceback' in line:
                    print(line.rstrip(), flush=True)
            p.wait()
        if p.returncode != 0 or not os.path.exists(os.path.join(d, 'done')):
            log(f'bake GAGAL (kode {p.returncode}), lihat {os.path.relpath(d, ROOT)}/bake.log')
            return None, True
        log(f'bake selesai {time.time() - t:.0f} dtk')
        return d, True
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN); lock.close()


# ---------------------------------------------------------------------------------------------- pasang hasil
def key_curve(action, slot, path, idx, frames, values, interp='LINEAR'):
    bag = action.layers[0].strips[0].channelbag(slot, ensure=True)
    fc = bag.fcurves.new(path, index=idx)
    n = len(frames)
    fc.keyframe_points.add(n)
    fc.keyframe_points.foreach_set('co', np.column_stack((frames, values)).astype(np.float32).ravel())
    ip = {'LINEAR': 1, 'CONSTANT': 0, 'BEZIER': 2}[interp]
    fc.keyframe_points.foreach_set('interpolation', np.full(n, ip, np.int32))
    fc.update()
    return fc


def new_action(ob):
    a = bpy.data.actions.new(ob.name)
    layer = a.layers.new('L'); layer.strips.new(type='KEYFRAME')
    slot = a.slots.new(id_type='OBJECT', name=ob.name)
    ob.animation_data_create(); ob.animation_data.action = a; ob.animation_data.action_slot = slot
    return a, slot


def keep_frames(L, R, tol=6e-4, rtol=8e-4):
    """Indeks frame yang perlu kunci (gerak linier di antaranya cukup)."""
    n = len(L)
    if n <= 2:
        return list(range(n))
    keep = [0]
    for i in range(1, n - 1):
        a = keep[-1]
        # buang i bila interpolasi a..i+1 cukup dekat di semua frame a..i+1
        ok = True
        for j in range(a + 1, i + 1):
            u = (j - a) / (i + 1 - a)
            if (np.abs(L[a] + (L[i + 1] - L[a]) * u - L[j]).max() > tol or
                    np.abs(R[a] + (R[i + 1] - R[a]) * u - R[j]).max() > rtol):
                ok = False; break
        if not ok:
            keep.append(i)
    keep.append(n - 1)
    return keep


def growers(scene):
    """Benda yang tumbuh (skala z) melewati tempat runtuhan selama 8,4-10,4 dtk: dinding Umar, serambi."""
    out = []
    coll = bpy.data.collections.get('early')
    for ob in (coll.all_objects if coll else []):
        if ob.type != 'MESH' or not (8.0 < ob.get('t_in', -1) <= 10.4) or not len(ob.data.polygons):
            continue
        M = rest_matrix(ob)
        co = mesh_arrays(ob.data)[0]
        Mn = np.array(M); cw = co @ Mn[:3, :3].T + Mn[:3, 3]
        me = ob.data
        bvh = BVHTree.FromPolygons([tuple(p) for p in cw], [p.vertices[:] for p in me.polygons])
        zmax_local = float(co[:, 2].max()) if len(co) else 0.0
        out.append(dict(name=ob.name, ob=ob, bvh=bvh, z0=M.translation.z, zl=zmax_local, sz=M.to_scale().z,
                        lo=cw.min(0), hi=cw.max(0)))
    return out


def grower_top(g, frame):
    sz = fc_value(g['ob'], 'scale', 2, frame, g['ob'].scale[2])
    hr = fc_value(g['ob'], 'hide_render', 0, frame, 0.0)
    if hr > 0.5:
        return -1e9
    z0 = fc_value(g['ob'], 'location', 2, frame, g['z0'])
    return z0 + g['zl'] * sz


def protected_boxes(scene, t0=7.5, t1=12.5):
    """AABB dunia Ka'bah/Hijr/Maqam/kiswah yang terlihat dalam [t0, t1]."""
    obs = [ob for cn in ('kaaba', 'kiswah') if bpy.data.collections.get(cn) for ob in bpy.data.collections[cn].all_objects]
    obs += [ob for ob in scene.objects if ob not in obs and any(p in ob.name.lower() for p in PROTECT)]
    out = []
    for ob in obs:
        if ob.type not in ('MESH', 'CURVE') or ob.get('t_out', 999) < t0 or ob.get('t_in', -1) > t1:
            continue
        M = rest_matrix(ob) if ob.animation_data else ob.matrix_world
        bb = [M @ Vector(c) for c in ob.bound_box]
        out.append((ob.name, np.array([min(p[i] for p in bb) for i in range(3)]), np.array([max(p[i] for p in bb) for i in range(3)])))
    return out


def box_dist(alo, ahi, blo, bhi):
    d = np.maximum(0, np.maximum(blo - ahi, alo - bhi))
    return float(np.linalg.norm(d))


def merge_boxes(prot, gap=1.0):
    """Kotak terlindung yang bersentuhan/berdekatan (< gap) digabung -> [(lo, hi)] (Ka'bah+kiswah, Hijr, Maqam)."""
    bs = [(np.array(lo, float), np.array(hi, float)) for _, lo, hi in prot]
    merged = True
    while merged:
        merged = False
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                if box_dist(bs[i][0], bs[i][1], bs[j][0], bs[j][1]) <= gap:
                    bs[i] = (np.minimum(bs[i][0], bs[j][0]), np.maximum(bs[i][1], bs[j][1])); del bs[j]
                    merged = True; break
            if merged:
                break
    return bs


def gentle(L, R, i0):
    """Batasi kecepatan per frame (VMAX m, WMAX derajat): lontaran sesaat dari pemulihan penetrasi kontak Jolt
    (beberapa keping melompat >1 m/frame dalam tumpukan) dan benda kecil yang berputar liar diredam; gerak lain
    (jatuh bebas maks. ~0,32 m/frame dengan skala waktu 0,7) tidak tersentuh. Posisi yang tertinggal mengejar lagi
    begitu sasaran melambat, jadi letak akhir runtuhan tetap hasil simulasi. -> (L, R, jumlah frame dibatasi)."""
    L = L.copy(); R = R.copy(); n = 0
    p = L[i0].copy(); q = Quaternion(R[i0])
    for i in range(i0 + 1, len(L)):
        d = L[i] - p; dl = float(np.linalg.norm(d))
        if dl > VMAX:
            p = p + d * (VMAX / dl); n += 1
        else:
            p = L[i].copy()
        t = Quaternion(R[i])
        if q.dot(t) < 0:
            t.negate()
        ang = math.degrees(q.rotation_difference(t).angle)
        if ang > WMAX:
            q = q.slerp(t, WMAX / ang); n += 1
        else:
            q = t
        L[i] = p; R[i] = tuple(q)
    return L, R, n


def apply(scene, d, houses, perab, P):
    meta = json.load(open(os.path.join(d, 'meta.json')))
    mot = np.load(os.path.join(d, 'motion.npz'))
    names = [str(n) for n in mot['names']]; loc = mot['loc']; rot = mot['rot']; frames = mot['frames'].astype(float)
    F0 = int(frames[0])
    with bpy.data.libraries.load(os.path.join(d, 'pieces.blend'), link=False) as (src, dst):
        dst.meshes = [n for n in src.meshes]
    meshes = {m.name: m for m in dst.meshes if m}
    coll = geo.coll(NAME)
    coll_p = bpy.data.collections.new(NAME + '_keping'); coll.children.link(coll_p)
    by_house = {h['name']: h for h in P['houses']}
    cutm = {o.name: tuple(patched(m) for m in interior_mats(o)) for o in houses}
    W = Vector(wind())
    grow = growers(scene)

    try:
        r = _create(scene, d, houses, P, meta, names, loc, rot, frames, F0, meshes, coll, coll_p, by_house, cutm, W, grow)
    except Exception:
        for ob in list(coll_p.objects) + [o for o in coll.objects if o.name.startswith('pfx_debu_')]:
            data, typ = ob.data, ob.type; bpy.data.objects.remove(ob)
            if data is not None and data.users == 0:
                (bpy.data.volumes if typ == 'VOLUME' else bpy.data.meshes).remove(data)
        bpy.data.collections.remove(coll_p)
        raise
    swap_houses(houses, perab, by_house, meta, names)
    return r


def _create(scene, d, houses, P, meta, names, loc, rot, frames, F0, meshes, coll, coll_p, by_house, cutm, W, grow):
    stats = dict(piece=0, ring=0, item=0, keys=0, band=0, clip=0)
    t_end_all = 0.0
    prot = protected_boxes(scene)
    kab_bb = [(Vector(lo), Vector(hi)) for _, lo, hi in prot]
    min_kab = 1e9
    for k, nm in enumerate(names):
        kind = meta['kinds'].get(nm, 'piece'); house = meta['house_of'].get(nm, '')
        me = meshes.get(nm)
        if me is None:
            continue
        h = by_house.get(house)
        mats = list(me.get('pfx_mats', []))
        me.materials.clear()
        for mn in mats:
            if mn == 'pfx_cut':
                me.materials.append(cutm[house][0] if house in cutm else None)
            elif mn == 'pfx_inti':
                me.materials.append(cutm[house][1] if house in cutm else None)
            else:
                me.materials.append(patched(bpy.data.materials.get(mn)))
        a = me.attributes.get('pfx_mi')
        if a is not None and a.domain == 'FACE' and len(me.polygons):
            mi = np.zeros(len(me.polygons), np.int32); a.data.foreach_get('value', mi)
            me.polygons.foreach_set('material_index', np.clip(mi, 0, max(len(mats) - 1, 0)))
            me.attributes.remove(me.attributes['pfx_mi'])
        ob = bpy.data.objects.new(nm, me); coll_p.objects.link(ob)
        ob.rotation_mode = 'QUATERNION'
        ob['pfx_kind'] = kind; ob['pfx_house'] = house
        ob['pfx_rnd'] = h01(house, 'rnd') if house else h01(nm, 'rnd')
        if h:
            ob['pfx_loc'] = list(Matrix(h['matrix']).translation)
        L = loc[k].astype(float); R = rot[k].astype(float)
        f_vis = h['f_release'] if (h and kind != 'item') else 1
        f_rel = h['f_release'] if h else next((it['f_release'] for it in P['items'] if it['name'] == nm), F0)
        # mulai bergerak
        i0 = max(0, f_rel - F0)
        L, R, nclip = gentle(L, R, i0)
        stats['clip'] += nclip > 0
        # tenggelam: umum + dinding/serambi yang tumbuh
        rad = float(np.linalg.norm(np.array([v.co for v in me.vertices]), axis=1).max()) if len(me.vertices) else 0.3
        if kind == 'ring':
            ts = RING_SINK[0] + RING_SINK[1] * h01(nm, 's'); dur = RING_SINK[2]
        else:
            t_c = h['t_collapse'] if h else (f_rel - 1) / era.FPS
            ts = max(SINK_FROM, t_c + 1.4) + SINK_JIT * h01(nm, 's'); dur = SINK_DUR
        f_s = F(ts)
        for g in grow:
            hit = None
            for fi in range(i0, len(frames)):
                f = frames[fi]
                if f >= f_s:
                    break
                p = Vector(L[fi])
                if not (g['lo'][0] - rad - 1 < p.x < g['hi'][0] + rad + 1 and g['lo'][1] - rad - 1 < p.y < g['hi'][1] + rad + 1):
                    continue
                top = grower_top(g, f)
                if p.z - rad > top + 0.05:
                    continue
                q = g['bvh'].find_nearest(Vector((p.x, p.y, min(p.z, max(top, 0.2)))))
                if q[0] is not None and q[3] < rad + 0.2:
                    hit = f; break
            if hit is not None and hit - EARLY_SINK[0] < f_s:
                f_s = max(f_rel + 2, int(hit) - EARLY_SINK[0]); dur = EARLY_SINK[1]; stats['band'] += 1
        f_e = f_s + max(2, int(round(dur * era.FPS)))
        if nm in meta.get('sink', {}):              # kaki dinding yang sudah amblas ke bawah tanah
            f_e = min(f_e, int(meta['sink'][nm]) + 1); f_s = min(f_s, f_e - 2)
        depth = 2 * rad + 0.5
        # kunci gerak dari frame lepas sampai selesai tenggelam
        i1 = min(len(frames) - 1, f_e - F0)
        sl = slice(i0, i1 + 1)
        Ls, Rs = L[sl], R[sl]
        kidx = keep_frames(Ls, Rs)
        fr = frames[sl][kidx]
        a, slot = new_action(ob)
        for c in range(3):
            key_curve(a, slot, 'location', c, fr, Ls[kidx, c])
        for c in range(4):
            key_curve(a, slot, 'rotation_quaternion', c, fr, Rs[kidx, c])
        key_curve(a, slot, 'delta_location', 2, [f_s, f_e], [0.0, -depth], 'BEZIER')
        vis_f = [1, f_vis, f_e + 1] if f_vis > 1 else [1, f_e + 1]
        vis_v = [1, 0, 1] if f_vis > 1 else [0, 1]
        for path in ('hide_render', 'hide_viewport'):
            key_curve(a, slot, path, 0, vis_f, vis_v, 'CONSTANT')
        ob.location = Ls[0]; ob.rotation_quaternion = Quaternion(Rs[0])
        stats[kind] = stats.get(kind, 0) + 1; stats['keys'] += len(kidx) * 7
        t_end_all = max(t_end_all, (f_e - 1) / era.FPS)
        if kab_bb:
            for lo, hi in kab_bb:
                for fi in range(i0, i1 + 1):
                    p = Vector(L[fi]); dx = max(lo.x - p.x, 0, p.x - hi.x); dy = max(lo.y - p.y, 0, p.y - hi.y)
                    min_kab = min(min_kab, math.hypot(dx, dy) - rad)

    # ---- debu
    vols = []
    prot_zone = merge_boxes(prot)
    for rec, info in sorted(meta.get('dust', {}).items()):
        if not info.get('first'):
            continue
        path = os.path.join(d, info['dir'], info['first'])
        vd = bpy.data.volumes.new(f'pfx_debu_{rec}')
        vd.filepath = path; vd.is_sequence = True
        vd.frame_start = int(info['frame_start']); vd.frame_duration = int(info['count'])
        vd.frame_offset = int(info.get('frame_offset', 0)); vd.sequence_mode = 'CLIP'
        # debu tipis di bawah ambang (tepi sebaran turbulen physika, sampai puluhan meter) dibuang saat dimuat: volume
        # yang dirender jauh lebih kecil; setengah presisi cukup untuk kepadatan (memori GPU separuh)
        vd.render.precision = 'HALF'
        # langkah ray-marching tetap di ruang dunia: biaya sama untuk voksel draft (0,2-0,3 m) dan final (0,12-0,18 m)
        vd.render.space = 'WORLD'; vd.render.step_size = DUST_STEP
        vo = bpy.data.objects.new(f'pfx_debu_{rec}', vd); coll.objects.link(vo)
        vo.matrix_world = Matrix(info['matrix'])
        m = dust_material(prot_zone)
        vd.materials.append(m)
        # angin: geser seragam searah kabut + naik pelan sejak debu mulai
        f_a = int(info['frame_start']); f_b = f_a + int(info['count'])
        a, slot = new_action(vo)
        base = Matrix(info['matrix']).translation
        dur_s = (f_b - f_a) / era.FPS
        D = np.array([W[0] * 0.55 * dur_s, W[1] * 0.55 * dur_s, 0.35 * dur_s])
        # Ka'bah/Hijr/Maqam dijaga oleh masker ruang dunia di bahan debu, jadi angin tetap seragam untuk semua rekaman
        s_w = 1.0
        for c in range(3):
            key_curve(a, slot, 'location', c, [f_a, f_b], [base[c], base[c] + D[c] * s_w], 'LINEAR')
        vo['pfx_wind_scale'] = s_w
        f_off = min(f_b, F(DUST_FADE[1]) + 1)        # sudah pudar habis: tidak perlu dimuat/dirender lagi
        # ambang ruang kosong dalam satuan pemadaman tetap (DUST_EXT /m): ikut naik saat debu memudar, jadi tepi tipis
        # yang tak terlihat lagi tidak ikut di-ray-march (biaya render frame akhir debu turun)
        clip_f = list(range(f_a, f_off + 1, 6)) + [f_off]
        clip_v = [min(1.0, DUST_EXT / (DUST_DENSITY * max(dust_fade(f), 0.05))) for f in clip_f]
        bag = vd.animation_data_create()
        va = bpy.data.actions.new(vd.name); va.layers.new('L').strips.new(type='KEYFRAME')
        vs = va.slots.new(id_type='VOLUME', name=vd.name); bag.action = va; bag.action_slot = vs
        key_curve(va, vs, 'render.clipping', 0, clip_f, clip_v, 'LINEAR')
        for path in ('hide_render', 'hide_viewport'):
            key_curve(a, slot, path, 0, [1, f_a, f_off], [1, 0, 1], 'CONSTANT')
        vols.append((vo, info))
    if vols:
        # Volume tak-bias (null scattering, bawaan Cycles 5) pada 23 rekaman debu bertumpuk 20-25x lebih lambat dari
        # frame tanpa debu; ray-marching bias dengan langkah DUST_STEP ~3x dan tampak sama untuk debu lembut sejauh
        # 60-120 m. Pengaturan adegan, tetapi debu ini satu-satunya volume di film.
        scene.cycles.volume_biased = True
    return dict(stats=stats, t_end=t_end_all, min_kab=min_kab, zone=prot_zone, vols=len(vols),
                vdb_mb=sum(i.get('bytes', 0) for _, i in vols) / 2 ** 20, meta=meta)


def swap_houses(houses, perab, by_house, meta, names):
    """Ubah adegan asli (dipanggil paling akhir, setelah semua kepingan berhasil dibuat)."""
    # rumah utuh: bahan pfx_ (sama persis dengan kepingan), atribut, lalu hilang tepat di frame lepas
    for o in houses:
        h = by_house[o.name]
        island_attr(o.data, o.name)
        co = mesh_arrays(o.data)[0]
        set_attr(o.data, 'pfx_rest', 'POINT', 'FLOAT_VECTOR', co)
        o['pfx_rnd'] = h01(o.name, 'rnd'); o['pfx_loc'] = list(Matrix(h['matrix']).translation)
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = patched(m)
        o.animation_data_clear()
        o.matrix_world = Matrix(h['matrix'])
        for path in ('hide_render', 'hide_viewport'):
            setattr(o, path, False); o.keyframe_insert(path, frame=1)
            setattr(o, path, True); o.keyframe_insert(path, frame=h['f_release'])
        for fc in fcurves(o):
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
        o['pfx_swap_frame'] = h['f_release']
    # perabot asli disembunyikan seluruh film; benda nyata pfx_item_* menggantikannya sejak frame 1
    if any(meta['kinds'].get(n) == 'item' for n in names):
        for o in perab:
            o.animation_data_clear(); o.hide_render = True; o.hide_viewport = True; o['pfx_replaced'] = 1



_DUST_MAT = None


def dust_fade(f):
    """Pengali pudar debu (1 -> 0 dalam DUST_FADE) pada frame f; sama dengan kunci nilai 'pudar' di bahan."""
    a, b = F(DUST_FADE[0]), F(DUST_FADE[1])
    return 1.0 if f <= a else (0.0 if f >= b else 1.0 - (f - a) / (b - a))


def dust_material(zone):
    """Principled Volume pada grid 'density' physika. Kepadatan = grid x DUST_DENSITY x pudar x pecahan x masker:
    pecahan = noise 3D lembut (ruang objek, bergeser naik pelan) supaya debu yang baru keluar dari badan rumah tidak
    terbaca sebagai kotak kabur; masker = smoothstep jarak (ruang dunia) ke zona Ka'bah/Hijr/Maqam, sehingga debu
    tipis yang menyebar jauh tidak pernah menyentuhnya (0 dalam DUST_MASK[0] m, penuh sejak DUST_MASK[1] m)."""
    global _DUST_MAT
    if _DUST_MAT is not None:
        return _DUST_MAT
    m = bpy.data.materials.new(NAME + '_debu')
    nt = m.node_tree; nt.nodes.clear(); N = nt.nodes.new; Lk = nt.links.new
    out = N('ShaderNodeOutputMaterial'); out.location = (400, 0)
    pv = N('ShaderNodeVolumePrincipled'); pv.location = (100, 0)
    pv.inputs['Color'].default_value = (*DUST_LINEAR, 1)
    pv.inputs['Anisotropy'].default_value = 0.35
    pv.inputs['Density Attribute'].default_value = 'density'
    Lk(pv.outputs[0], out.inputs['Volume'])
    # pecahan
    tc = N('ShaderNodeTexCoord'); tc.location = (-1300, 200)
    mp = N('ShaderNodeMapping'); mp.location = (-1100, 200)
    Lk(tc.outputs['Object'], mp.inputs['Vector'])
    loc = mp.inputs['Location']
    loc.default_value = (0, 0, 0); loc.keyframe_insert('default_value', frame=F(8.0))
    loc.default_value = (0, 0, -DUST_NOISE['rise']); loc.keyframe_insert('default_value', frame=F(F_END_SIM))
    nz = N('ShaderNodeTexNoise'); nz.location = (-900, 200)
    nz.noise_dimensions = '3D'
    nz.inputs['Scale'].default_value = DUST_NOISE['scale']
    nz.inputs['Detail'].default_value = 2.0
    nz.inputs['Roughness'].default_value = 0.55
    nz.inputs['Distortion'].default_value = 0.0
    Lk(mp.outputs['Vector'], nz.inputs['Vector'])
    mr = N('ShaderNodeMapRange'); mr.location = (-700, 200); mr.clamp = True
    lo_, hi_ = DUST_NOISE['band']
    mr.inputs['From Min'].default_value = lo_; mr.inputs['From Max'].default_value = hi_
    mr.inputs['To Min'].default_value = DUST_NOISE['floor']; mr.inputs['To Max'].default_value = DUST_NOISE['peak']
    Lk(nz.outputs['Fac'], mr.inputs['Value'])
    # pudar
    fade = N('ShaderNodeValue'); fade.location = (-700, -50); fade.label = 'pudar'
    fv = fade.outputs[0]
    fv.default_value = DUST_DENSITY; fv.keyframe_insert('default_value', frame=F(DUST_FADE[0]))
    fv.default_value = 0.0; fv.keyframe_insert('default_value', frame=F(DUST_FADE[1]))
    fv.default_value = DUST_DENSITY
    mul = N('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.location = (-450, 100)
    Lk(mr.outputs['Result'], mul.inputs[0]); Lk(fade.outputs[0], mul.inputs[1])
    dens = mul.outputs[0]
    # masker zona terlindung: jarak ke kotak = |max(|p - c| - h, 0)|, minimum atas zona
    if zone:
        geo_ = N('ShaderNodeNewGeometry'); geo_.location = (-1300, -400)
        dmin = None
        for k, (lo, hi) in enumerate(zone):
            c = (np.asarray(lo) + np.asarray(hi)) / 2; hh = (np.asarray(hi) - np.asarray(lo)) / 2
            y = -400 - 160 * k
            v1 = N('ShaderNodeVectorMath'); v1.operation = 'SUBTRACT'; v1.location = (-1100, y)
            Lk(geo_.outputs['Position'], v1.inputs[0]); v1.inputs[1].default_value = tuple(c)
            v2 = N('ShaderNodeVectorMath'); v2.operation = 'ABSOLUTE'; v2.location = (-950, y)
            Lk(v1.outputs[0], v2.inputs[0])
            v3 = N('ShaderNodeVectorMath'); v3.operation = 'SUBTRACT'; v3.location = (-800, y)
            Lk(v2.outputs[0], v3.inputs[0]); v3.inputs[1].default_value = tuple(hh)
            v4 = N('ShaderNodeVectorMath'); v4.operation = 'MAXIMUM'; v4.location = (-650, y)
            Lk(v3.outputs[0], v4.inputs[0]); v4.inputs[1].default_value = (0, 0, 0)
            v5 = N('ShaderNodeVectorMath'); v5.operation = 'LENGTH'; v5.location = (-500, y)
            Lk(v4.outputs[0], v5.inputs[0])
            if dmin is None:
                dmin = v5.outputs['Value']
            else:
                mn = N('ShaderNodeMath'); mn.operation = 'MINIMUM'; mn.location = (-350, y)
                Lk(dmin, mn.inputs[0]); Lk(v5.outputs['Value'], mn.inputs[1]); dmin = mn.outputs[0]
        mk = N('ShaderNodeMapRange'); mk.location = (-200, -400); mk.clamp = True
        mk.interpolation_type = 'SMOOTHSTEP'
        mk.inputs['From Min'].default_value = DUST_MASK[0]; mk.inputs['From Max'].default_value = DUST_MASK[1]
        mk.inputs['To Min'].default_value = 0.0; mk.inputs['To Max'].default_value = 1.0
        Lk(dmin, mk.inputs['Value'])
        mul2 = N('ShaderNodeMath'); mul2.operation = 'MULTIPLY'; mul2.location = (-100, 0)
        Lk(dens, mul2.inputs[0]); Lk(mk.outputs['Result'], mul2.inputs[1]); dens = mul2.outputs[0]
    Lk(dens, pv.inputs['Density'])
    ad = nt.animation_data
    for fc in (era._fcurves(ad.action) if ad and ad.action else []):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    _DUST_MAT = m
    return m


# ---------------------------------------------------------------------------------------------- build
def build(scene):
    t0 = time.time()
    global _PATCHED, _DUST_MAT
    _PATCHED = {}; _DUST_MAT = None
    houses, perab = collect(scene)
    if not houses:
        log('tidak ada rumah physika=runtuh_debu (early greybox?) -> tidak ada yang dikerjakan')
        geo.coll(NAME)
        return
    Q = quality()
    P, blocks, key = prepare(scene, houses, perab, Q)
    log(f'{len(houses)} rumah, {len(P["items"])} perabot, kualitas {Q["name"]}, hash {key}, '
        f'kelas {dict((c, sum(1 for h in P["houses"] if h["cls"] == c)) for c in ("near", "far", "off"))}')
    try:
        d, baked = bake(P, blocks, key)
    finally:
        for ob in blocks:
            me = ob.data; bpy.data.objects.remove(ob)
            if me is not None and not me.users: bpy.data.meshes.remove(me)
    if d is None:
        if os.environ.get('PHYSIKA_FX_STRICT') == '1':
            raise RuntimeError('bake physika gagal (PHYSIKA_FX_STRICT=1): lihat bake.log di cache/bake/physika_fx')
        log('tanpa hasil bake: rumah tetap memakai turun era (greybox)')
        geo.coll(NAME)
        return
    r = apply(scene, d, houses, perab, P)
    m = r['meta']
    log(f'kepingan {r["stats"]["piece"]}, kaki {r["stats"]["ring"]}, perabot {r["stats"]["item"]}, '
        f'kunci {r["stats"]["keys"]}, tenggelam-dini (dinding) {r["stats"]["band"]}, diredam {r["stats"]["clip"]}, '
        f'rubble habis {r["t_end"]:.2f} dtk, '
        f'debu {r["vols"]} rekaman {r["vdb_mb"]:.0f} MB, jarak min ke Ka\'bah/Hijr/Maqam: kepingan {r["min_kab"]:.1f} m, '
        f'debu dimasker (0 di < {DUST_MASK[0]:g} m, penuh > {DUST_MASK[1]:g} m dari {len(r["zone"])} zona), '
        f'bake {m.get("total_seconds")} dtk ({"baru" if baked else "cache"}), {time.time() - t0:.0f} dtk')
