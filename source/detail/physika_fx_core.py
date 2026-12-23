"""physika_fx core (build side): collect houses, export the bake inputs, bake in a separate Blender process (cache),
then install the result into the film scene. Called by detail/physika_fx.py; see the docstring there.
"""
import ast, fcntl, hashlib, json, math, os, shutil, subprocess, sys, time
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from lib import era, geo
from lib import camera as camlib
from detail import physika_dust

NAME = 'physika_fx'
VERSION = 'pfx-3'
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BAKE_SCRIPT = os.path.join(HERE, 'physika_fx_bake.py')
PROTECT = ('kaaba', 'kabah', 'ka_bah', 'hijr', 'maqam', 'kiswah', 'hajar')     # never touched by physika
F = era.frame
T0 = time.time()

# ---------------------------------------------------------------------------------------------- quality
# Voronoi cell size (m): size_ref at 75 m from the camera, proportional to distance, limited to size_min..size_max (x1.5 outside the
# frame). Dust voxel (m) per class: 'near' = in frame and < 105 m from the camera, 'far' = farther, 'off' = outside
# the frame (no dust).
COMMON = dict(
    roof_th=0.34,          # roof/floor thickness left solid above the cavity (m)
    wall_th=0.74,          # minimum wall thickness (the cavity is inset this far from the outer skin)
    ring_h=0.02,           # the part near the ground that stays still (m above ground)
    min_piece_vol=0.012,   # smaller islands are merged into a neighbouring piece (m3)
    time_scale=0.7,        # motion slowed down: a distant, soft collapse
    friction=0.4, lin_damp=0.15, ang_damp=0.35,
    density=1650.0,        # mixed mudbrick / dry stone (kg/m3)
    sigma=1.6e5,           # bond strength (Pa) x face area = breaking force, as in physika (threshold = force/240)
    hold=40.0,             # threshold multiplier before weakening (practically unbreakable)
    weak=0.004,            # threshold multiplier after weakening (breaks under its own weight)
    # schedule (film frames after t_collapse): pieces stay still (kinematic) until released with a small push
    roof_delay=1, roof_spread=14, roof_hold=8, roof_fade=6,       # roof: centre first (falls into the cavity), then edges
    wall_delay=5, wall_spread=5, wall_jit=4, wall_hold=6, wall_fade=8,     # walls: feet sink, upper part slumps
    side_spread=8,         # each side of a house starts on a different frame
    upper_lag=3,           # the upper part is released shortly after its feet start to sink
    base_band=0.38,        # wall foot band (fraction of house height) that sinks into the ground
    sink_frames=16,        # how long the feet take to sink (film frames)
    gap=0.035,             # collision gap between pieces (m), see bake
    chunk=2.0,             # pieces released together within this box hold together briefly (chunks)
    nudge=0.5,             # spill speed of the upper wall (m/s), outward/inward per side
    outward=0.4,           # chance that a wall side falls outward (otherwise into the house)
    turbulence=0.9,
)
QUALITY = {
    'draft': dict(COMMON, name='draft', size_ref=0.95, size_min=0.85, size_max=1.6,
                  voxel_near=0.2, voxel_far=0.3, dust_amount=2.5, dust_far=True,
                  substeps=8, iterations=10, threads=2),
    # final dust voxel: physika limits the combined dust grids of one frame to 512 MiB (dust::Budget, fixed, does not follow RAM).
    # 0.12/0.18 m exceed it around f269 ("Combined smoke allocation exceeds the available budget") so the final bake
    # failed and the first 4K render came out without the collapse. From the draft VDB leaf counts (peak 15,929 at f299),
    # 0.15/0.22 m use about 0.5x the memory of 0.12/0.18 (estimated peak ~300 MiB).
    'final': dict(COMMON, name='final', size_ref=0.55, size_min=0.5, size_max=1.0,
                  voxel_near=0.15, voxel_far=0.22, dust_amount=2.5, dust_far=True,
                  substeps=20, iterations=20, threads=0),
}
NEAR_D = 105.0

# rubble: sinks era-style before the Uthman portico (10.2 s) and before the growing Umar wall that passes through it
SINK_FROM, SINK_JIT, SINK_DUR = 9.8, 0.6, 0.7
RING_SINK = (10.3, 0.2, 0.6)
EARLY_SINK = (14, 0.8)         # pieces the Umar wall would pass through: start 14 frames earlier, 0.8 s
DUST_FADE = (9.9, 11.8)        # dust density fade (s): peak ~9.6-9.9, clearly thinning at 10.5
DUST_LINEAR = (0.60, 0.46, 0.31)  # linear albedo: fine sand/clay dust is lighter than its ground (palette 'sand')
DUST_NOISE = dict(scale=0.17, detail=4.5, rough=0.58, distort=0.9, rise=1.2, band=(0.34, 0.68), floor=0.12, peak=1.75)
DUST_STEP = 0.5                # m, ray-marching step of the dust volume (one combined volume, see physika_dust.py)
DUST_MASK = (2.0, 7.0)          # m from the Ka'bah/Hijr/Maqam zone: dust 0 inside, full outside
F_END_SIM = 12.4               # end of the bake range (s)
VMAX, WMAX = 0.42, 22.0       # piece motion limit per frame (m, degrees), see gentle()


def log(*a):
    print('[physika_fx]', *a, flush=True)


def h01(*k):
    return int(hashlib.sha1(repr(k).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def quality():
    q = os.environ.get('PHYSIKA_FX_QUALITY', 'draft').strip().lower() or 'draft'
    if q not in QUALITY:
        log(f'PHYSIKA_FX_QUALITY={q!r} is unknown -> draft'); q = 'draft'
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


# ---------------------------------------------------------------------------------------------- utilities
def fcurves(ob):
    ad = ob.animation_data
    return era._fcurves(ad.action) if ad and ad.action else []


def fc_value(ob, path, idx, frame, default):
    for fc in fcurves(ob):
        if fc.data_path == path and fc.array_index == idx:
            return fc.evaluate(frame)
    return default


def rest_matrix(ob):
    """World matrix of the object before the era animation touches it (frame 1)."""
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
    """Island index per face (connected through shared vertices)."""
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
    """pfx_isl: random per shell (replaces Geometry > Random Per Island, which does not survive cutting)."""
    isl = face_islands(me)
    lut = {r: h01(key, int(i)) for i, r in enumerate(sorted(set(isl.tolist())))}
    set_attr(me, 'pfx_isl', 'FACE', 'FLOAT', [lut[r] for r in isl.tolist()])


def proj(cam, p):
    """Film camera projection (camera.at) -> (ndc x, ndc y, distance)."""
    pos, tgt, lens = cam
    pos, tgt = Vector(pos), Vector(tgt)
    fw = (tgt - pos).normalized(); rt = fw.cross(Vector((0, 0, 1))).normalized(); up = rt.cross(fw)
    d = Vector(p) - pos; z = d.dot(fw)
    if z <= 0.1:
        return 9.0, 9.0, z
    sc = bpy.context.scene
    asp = sc.render.resolution_x / max(sc.render.resolution_y, 1)
    return d.dot(rt) / z * lens / 18.0, d.dot(up) / z * lens / (18.0 / asp), d.length


# ---------------------------------------------------------------------------------------------- materials
_PATCHED = {}


def _patch_tree(nt):
    """Replace object/island-dependent inputs with attributes carried by the pieces."""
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
    """'physika_fx_<name>' material copy (once per material); materials without object inputs are used as they are."""
    if m is None:
        return None
    if m.name in _PATCHED:
        return _PATCHED[m.name]
    out = m
    if m.node_tree is not None:
        c = m.copy(); c.name = NAME + '_' + m.name       # module-specific material: module name prefix
        if _patch_tree(c.node_tree):
            out = c
        else:
            bpy.data.materials.remove(c)
    _PATCHED[m.name] = out
    return out


def interior_mats(house):
    """Cut face (mudbrick / dry stone) and cavity (mud) materials, from the detail palette if present."""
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


# ---------------------------------------------------------------------------------------------- collection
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
    """Quality class per house from the film camera around the time it collapses."""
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
    """BVH of the ground around the houses (tanah_detail if present, otherwise floor/terrain)."""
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
    """Other buildings standing during the collapse (8.0-9.5 s), cropped to the box; passive colliders."""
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
    """Walking furnishings -> separate real objects (centred mesh, pfx_rest attribute = proto local coordinates)."""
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
    for o in perab:                                # real faces (palm frond shade) per island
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
        if 'faces' in it:                          # furnishing faces: furnishing object coordinates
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


# ---------------------------------------------------------------------------------------------- inputs + hash
def prepare(scene, houses, perab, Q):
    """-> (params, datablocks for input.blend, hash fingerprint)."""
    hsh = hashlib.sha1()
    hsh.update(VERSION.encode())
    hsh.update(ast.dump(ast.parse(open(BAKE_SCRIPT, encoding='utf-8').read())).encode())   # the code, not its comments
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
        # ground under the footprint: median height within the house's footprint box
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
        # piece size proportional to camera distance: on-screen size stays roughly constant
        dist = cls[o.name]['dist'] or 200.0
        size = min(Q['size_max'], max(Q['size_min'], Q['size_ref'] * dist / 75.0)) * (1.5 if c == 'off' else 1.0)
        dust = c == 'near' or (c == 'far' and Q['dust_far'])
        P_h.append(dict(name=o.name, src=src_name, t_collapse=t, f_release=F(t), house_h=float(o.get('house_h', o.dimensions.z)),
                        zg=zg, matrix=[list(r) for r in M], cls=c, dist=cls[o.name]['dist'], size=size,
                        voxel=Q['voxel_near'] if c == 'near' else Q['voxel_far'], dust=dust,
                        nudge_dir=h01(o.name, 'nudge') * 2 * math.pi))
    # ground under furnishings that lie outside the house boxes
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
    # the bake thread limit (a machine choice, e.g. a shared machine) is not part of the cache key
    if os.environ.get('PHYSIKA_FX_THREADS', '').strip().isdigit():
        P['threads'] = int(os.environ['PHYSIKA_FX_THREADS'])
    return P, blocks, hsh.hexdigest()[:16]


def bake(P, blocks, key):
    """Bake if not yet in the cache. -> result directory, or None."""
    root = cache_root(); os.makedirs(root, exist_ok=True)
    d = os.path.join(root, f'{P["quality"]["name"]}-{key}')
    if os.path.exists(os.path.join(d, 'done')):
        return d, False
    if os.environ.get('PHYSIKA_FX_BAKE', '1') == '0':
        log(f'cache {os.path.basename(d)} is missing and PHYSIKA_FX_BAKE=0 -> skipped')
        return None, False
    lock = open(os.path.join(root, f'.{key}.lock'), 'w')
    fcntl.flock(lock, fcntl.LOCK_EX)              # another build is baking the same hash: wait
    try:
        if os.path.exists(os.path.join(d, 'done')):
            return d, False
        if os.path.exists(d):
            shutil.rmtree(d)
        os.makedirs(d)
        bpy.data.libraries.write(os.path.join(d, 'input.blend'), set(blocks), compress=True)
        json.dump(P, open(os.path.join(d, 'params.json'), 'w'), indent=1)
        cmd = [bpy.app.binary_path, '-b', '--python-exit-code', '1', '--python', BAKE_SCRIPT, '--', d]
        log(f'bake {P["quality"]["name"]} -> {os.path.relpath(d, ROOT)} ({len(P["houses"])} houses, '
            f'{len(P["items"])} furnishings, threads {P["threads"] or "all"})')
        t = time.time()
        with open(os.path.join(d, 'bake.log'), 'w') as lf:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            for line in p.stdout:
                lf.write(line)
                if line.startswith('[physika_fx bake]') or 'Error' in line or 'Traceback' in line:
                    print(line.rstrip(), flush=True)
            p.wait()
        if p.returncode != 0 or not os.path.exists(os.path.join(d, 'done')):
            log(f'bake FAILED (code {p.returncode}), see {os.path.relpath(d, ROOT)}/bake.log')
            return None, True
        log(f'bake done {time.time() - t:.0f} s')
        return d, True
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN); lock.close()


# ---------------------------------------------------------------------------------------------- install results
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
    """Indices of the frames that need a key (linear motion in between is enough)."""
    n = len(L)
    if n <= 2:
        return list(range(n))
    keep = [0]
    for i in range(1, n - 1):
        a = keep[-1]
        # drop i if interpolating a..i+1 is close enough on all frames a..i+1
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
    """Objects that grow (z scale) through the collapse site during 8.4-10.4 s: the Umar wall, porticoes."""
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
    """World AABBs of Ka'bah/Hijr/Maqam/kiswah visible within [t0, t1]."""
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
    """Protected boxes that touch/are close (< gap) are merged -> [(lo, hi)] (Ka'bah+kiswah, Hijr, Maqam)."""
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
    """Limit the speed per frame (VMAX m, WMAX degrees): momentary launches from Jolt contact penetration recovery
    (some pieces jump >1 m/frame in the pile) and small objects spinning wildly are damped; other motion
    (free fall max. ~0.32 m/frame at time scale 0.7) is untouched. A position that lags behind catches up
    as soon as the target slows, so the final rubble layout is still the simulation result. -> (L, R, number of limited frames)."""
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
        # starts moving
        i0 = max(0, f_rel - F0)
        L, R, nclip = gentle(L, R, i0)
        stats['clip'] += nclip > 0
        # sinking: general + the growing wall/portico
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
        if nm in meta.get('sink', {}):              # wall feet that have already sunk below ground
            f_e = min(f_e, int(meta['sink'][nm]) + 1); f_s = min(f_s, f_e - 2)
        depth = 2 * rad + 0.5
        # motion keys from the release frame until sinking is done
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

    # ---- dust: 23 physika records combined into one soft world volume (physika_dust.py). Wind, fade and
    # the Ka'bah/Hijr/Maqam mask are already inside the grid.
    vols = []
    prot_zone = merge_boxes(prot)
    if any(i.get('first') for i in meta.get('dust', {}).values()):
        f_off = F(DUST_FADE[1]) + 1
        dg, f_a, f_b = physika_dust.gabung(d, meta, prot_zone, DUST_MASK, dust_fade, (W[0] * 0.55, W[1] * 0.55), f_off,
                                           os.path.dirname(os.path.abspath(d)))
        vd = bpy.data.volumes.new('pfx_debu_gabung')
        vd.filepath = os.path.join(dg, 'debu_%04d.vdb' % f_a); vd.is_sequence = True
        vd.frame_start = f_a; vd.frame_duration = f_b - f_a + 1; vd.frame_offset = f_a - 1; vd.sequence_mode = 'CLIP'
        vd.render.precision = 'HALF'
        vd.render.space = 'WORLD'; vd.render.step_size = DUST_STEP; vd.render.clipping = physika_dust.P['potong']
        vo = bpy.data.objects.new('pfx_debu_gabung', vd); coll.objects.link(vo)
        vd.materials.append(dust_material())
        a, slot = new_action(vo)
        for path in ('hide_render', 'hide_viewport'):
            key_curve(a, slot, path, 0, [1, f_a, f_b], [1, 0, 1], 'CONSTANT')
        vols.append((vo, dict(bytes=sum(e.stat().st_size for e in os.scandir(dg) if e.name.endswith('.vdb')))))
        # the only volume in the film: biased ray-marching, looks the same for soft dust and is far faster
        scene.cycles.volume_biased = True
    return dict(stats=stats, t_end=t_end_all, min_kab=min_kab, zone=prot_zone, vols=len(vols),
                vdb_mb=sum(i.get('bytes', 0) for _, i in vols) / 2 ** 20, meta=meta)


def swap_houses(houses, perab, by_house, meta, names):
    """Modify the original scene (called last, after all pieces have been created successfully)."""
    # intact house: pfx_ materials (exactly the same as the pieces), attributes, then disappears exactly at the release frame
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
    # original furnishings hidden for the whole film; real pfx_item_* objects replace them from frame 1
    if any(meta['kinds'].get(n) == 'item' for n in names):
        for o in perab:
            o.animation_data_clear(); o.hide_render = True; o.hide_viewport = True; o['pfx_replaced'] = 1



_DUST_MAT = None


def dust_fade(f):
    """Dust fade multiplier (1 -> 0 within DUST_FADE) at frame f; same as the 'pudar' [fade] value keys in the material."""
    a, b = F(DUST_FADE[0]), F(DUST_FADE[1])
    return 1.0 if f <= a else (0.0 if f >= b else 1.0 - (f - a) / (b - a))


def dust_material():
    """Principled Volume on the combined grid (already extinction /m). The material only adds fine clumps: slowly rising
    world-space 3D noise, averaging close to 1."""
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
    q = DUST_NOISE
    tc = N('ShaderNodeNewGeometry'); tc.location = (-1300, 200)
    mp = N('ShaderNodeMapping'); mp.location = (-1100, 200)
    Lk(tc.outputs['Position'], mp.inputs['Vector'])
    mp.inputs['Scale'].default_value = (1, 1, 1.35)
    loc = mp.inputs['Location']
    loc.default_value = (0, 0, 0); loc.keyframe_insert('default_value', frame=F(8.0))
    loc.default_value = (0.4, 0.2, -q['rise']); loc.keyframe_insert('default_value', frame=F(F_END_SIM))
    nz = N('ShaderNodeTexNoise'); nz.location = (-900, 200); nz.noise_dimensions = '3D'
    nz.inputs['Scale'].default_value = q['scale']; nz.inputs['Detail'].default_value = q['detail']
    nz.inputs['Roughness'].default_value = q['rough']; nz.inputs['Distortion'].default_value = q['distort']
    Lk(mp.outputs['Vector'], nz.inputs['Vector'])
    mr = N('ShaderNodeMapRange'); mr.location = (-700, 200); mr.clamp = True; mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = q['band']
    mr.inputs['To Min'].default_value = q['floor']; mr.inputs['To Max'].default_value = q['peak']
    Lk(nz.outputs['Fac'], mr.inputs['Value'])
    Lk(mr.outputs['Result'], pv.inputs['Density'])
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
        log('no house with physika=runtuh_debu (early greybox?) -> nothing to do')
        geo.coll(NAME)
        return
    Q = quality()
    P, blocks, key = prepare(scene, houses, perab, Q)
    log(f'{len(houses)} houses, {len(P["items"])} furnishings, quality {Q["name"]}, hash {key}, '
        f'classes {dict((c, sum(1 for h in P["houses"] if h["cls"] == c)) for c in ("near", "far", "off"))}')
    try:
        d, baked = bake(P, blocks, key)
    finally:
        for ob in blocks:
            me = ob.data; bpy.data.objects.remove(ob)
            if me is not None and not me.users: bpy.data.meshes.remove(me)
    if d is None:
        if os.environ.get('PHYSIKA_FX_STRICT') == '1':
            raise RuntimeError('physika bake failed (PHYSIKA_FX_STRICT=1): see bake.log in cache/bake/physika_fx')
        log('no bake result: houses still go down era-style (greybox)')
        geo.coll(NAME)
        return
    r = apply(scene, d, houses, perab, P)
    m = r['meta']
    log(f'pieces {r["stats"]["piece"]}, feet {r["stats"]["ring"]}, furnishings {r["stats"]["item"]}, '
        f'keys {r["stats"]["keys"]}, early-sink (wall) {r["stats"]["band"]}, damped {r["stats"]["clip"]}, '
        f'rubble gone {r["t_end"]:.2f} s, '
        f'dust {r["vols"]} records {r["vdb_mb"]:.0f} MB, min distance to Ka\'bah/Hijr/Maqam: pieces {r["min_kab"]:.1f} m, '
        f'dust masked (0 at < {DUST_MASK[0]:g} m, full > {DUST_MASK[1]:g} m from {len(r["zone"])} zones), '
        f'bake {m.get("total_seconds")} s ({"new" if baked else "cache"}), {time.time() - t0:.0f} s')
