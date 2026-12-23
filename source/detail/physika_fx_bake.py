"""physika_fx bake (run in a separate Blender process by detail/physika_fx.py; do not import from the build).

    blender -b --python-exit-code 1 --python source/detail/physika_fx_bake.py -- DIR

DIR = cache/bake/physika_fx/<hash>/ containing input.blend (houses, furnishings, colliders) and params.json from the build.
Steps:
  1. Houses: all shells are merged (boolean Manifold), hollowed (cavity inside the thick walls, open at the bottom,
     keeping clear of the gateway/window recesses), and cut into wall feet (fixed) + upper body.
  2. The upper body is Voronoi-fractured inside the material only (cell sites in walls/roof) with a boolean Manifold per cell;
     separate islands become pieces of their own. (physika's v.fracture rejects these hollow shells:
     "disconnected cell", so the cutting is done here with the same Manifold library.) Bonds = breakable Fixed
     constraints (breaking force ~ shared face area, as in physika).
  3. Blender rigid body world: pieces stay still (Animated) until t_collapse, then are released; the roof bond thresholds
     drop first (the roof sags), then the wall bonds from top to bottom (the walls crumble). Walking furnishings join
     as small bodies. Ground and neighbouring houses are passive colliders.
  4. v.smoke (dust, one record per visible house) then physika v.bake().
  5. Export: pieces.blend (piece meshes in world coordinates relative to their centre, pfx_rest/pfx_isl attributes),
     motion.npz (location + quaternion per frame), dust/<record>/dust_NNNNNNN.vdb, meta.json, then the 'done' file.
Deterministic: all randomness comes from the seed in params.json.
"""
import json, math, os, shutil, sys, time, hashlib, random
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

DIR = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
P = json.load(open(os.path.join(DIR, 'params.json')))
Q = P['quality']
T0 = time.time()


def physika_api():
    """physika API module. The 'physika' wheel can briefly disappear while another Blender process syncs extension wheels,
    so if the import fails use the registered add-on module directly (the wheel proxy only forwards to it anyway)."""
    for _ in range(30):
        try:
            import physika as v
            getattr(v, 'bake')
            return v
        except (ImportError, AttributeError, KeyError):
            pass
        pt = getattr(bpy.types, 'PHYSIKA_PT_scene', None)
        if pt is not None and pt.__module__ in sys.modules:
            return sys.modules[pt.__module__]
        time.sleep(2)
    raise RuntimeError('cannot load physika (is the extension bl_ext.user_default.physika not enabled yet?)')


def log(*a):
    print('[physika_fx bake]', f'{time.time() - T0:6.1f}s', *a, flush=True)


# ---------------------------------------------------------------------------------------------------- mesh utilities

def islands(bm):
    """List of face islands (face indices) connected through edges."""
    bm.faces.ensure_lookup_table()
    seen = np.zeros(len(bm.faces), bool); out = []
    for f in bm.faces:
        if seen[f.index]:
            continue
        st = [f]; comp = []; seen[f.index] = True
        while st:
            g = st.pop(); comp.append(g.index)
            for e in g.edges:
                for h in e.link_faces:
                    if not seen[h.index]:
                        seen[h.index] = True; st.append(h)
        out.append(comp)
    return out


def sub_bm(bm, faces):
    b2 = bm.copy(); keep = set(faces)
    b2.faces.ensure_lookup_table()
    bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in keep], context='FACES')
    return b2


def mesh_from_bm(name, b, mats):
    me = bpy.data.meshes.new(name); b.to_mesh(me)
    for m in mats:
        me.materials.append(m)
    return me


def new_obj(name, me, coll):
    o = bpy.data.objects.new(name, me); coll.objects.link(o); return o


def check(me):
    b = bmesh.new(); b.from_mesh(me)
    r = dict(vol=b.calc_volume(signed=True), comps=len(islands(b)),
             nm=sum(1 for e in b.edges if not e.is_manifold) + sum(1 for v in b.verts if not v.is_manifold))
    b.free(); return r


def hull2d(Pts):
    Pts = sorted(set(map(tuple, np.round(np.asarray(Pts, float), 4))))
    if len(Pts) < 3:
        return None
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in Pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 1e-9: lo.pop()
        lo.append(p)
    for p in reversed(Pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 1e-9: hi.pop()
        hi.append(p)
    H = np.array(lo[:-1] + hi[:-1])
    return H if len(H) >= 3 else None


def simplify(H, min_len=0.3):
    out = [H[0]]
    for p in H[1:]:
        if np.linalg.norm(p - out[-1]) >= min_len:
            out.append(p)
    if len(out) > 3 and np.linalg.norm(out[0] - out[-1]) < min_len:
        out.pop()
    return hull2d(np.array(out))


def inset(H, d):
    """Convex polygon moved inward by d: intersection of the shifted edge half-planes (None if nothing is left)."""
    H = np.asarray(H, float)
    area = 0.5 * sum(H[i][0] * H[(i + 1) % len(H)][1] - H[(i + 1) % len(H)][0] * H[i][1] for i in range(len(H)))
    if area < 0:
        H = H[::-1]
    poly = [tuple(p) for p in H]
    n = len(H)
    for i in range(n):
        a, b = H[i], H[(i + 1) % n]
        t = b - a; L = np.linalg.norm(t)
        if L < 1e-9:
            continue
        nn = np.array([-t[1], t[0]]) / L            # inward normal (CCW)
        c = nn.dot(a) + d
        out = []
        m = len(poly)
        for k in range(m):
            p, q = np.array(poly[k]), np.array(poly[(k + 1) % m])
            dp, dq = nn.dot(p) - c, nn.dot(q) - c
            if dp >= 0:
                out.append(tuple(p))
            if (dp >= 0) != (dq >= 0):
                u = dp / (dp - dq); out.append(tuple(p + (q - p) * u))
        poly = out
        if len(poly) < 3:
            return None
    h = hull2d(np.array(poly))
    if h is None:
        return None
    area = 0.5 * sum(h[i][0] * h[(i + 1) % len(h)][1] - h[(i + 1) % len(h)][0] * h[i][1] for i in range(len(h)))
    return h if area > 0.5 else None


def prism_bm(poly, z0, z1):
    b = bmesh.new()
    lo = [b.verts.new((x, y, z0)) for x, y in poly]; hi = [b.verts.new((x, y, z1)) for x, y in poly]
    b.faces.new(lo[::-1]); b.faces.new(hi)
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n; b.faces.new((lo[i], lo[j], hi[j], hi[i]))
    if b.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(b, faces=b.faces)
    return b


_OPS = []

def boolean(base, others, op, coll):
    """Manifold boolean (modifier, collection operand), result applied to base; operands are removed."""
    c = bpy.data.collections.new('pfx_ops'); coll.children.link(c)
    for o in others:
        for uc in list(o.users_collection):
            uc.objects.unlink(o)
        c.objects.link(o)
    md = base.modifiers.new('b', 'BOOLEAN'); md.operation = op; md.operand_type = 'COLLECTION'; md.collection = c
    md.solver = 'MANIFOLD'; md.material_mode = 'TRANSFER'
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(base.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    base.modifiers.clear(); old = base.data; base.data = me; bpy.data.meshes.remove(old)
    for o in list(c.objects):
        d = o.data; bpy.data.objects.remove(o)
        if d and not d.users: bpy.data.meshes.remove(d)
    bpy.data.collections.remove(c)


def _fcurves(action):
    if getattr(action, 'fcurves', None) is not None:
        try:
            return list(action.fcurves)
        except Exception:
            pass
    out = []
    for layer in getattr(action, 'layers', []):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', []):
                out += list(bag.fcurves)
    return out


def h01(*k):
    """Deterministic random 0..1 from any key."""
    return int(hashlib.sha1(repr(k).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


# ---------------------------------------------------------------------------------------------------- Voronoi

def clip(faces, n, d, eps=1e-7):
    """Convex polyhedron (list of faces, each a list of Vectors CCW outward) clipped, keeping n.x <= d."""
    out = []; cut = []
    for f in faces:
        res = []; m = len(f)
        ds = [n.dot(p) - d for p in f]
        for k in range(m):
            a, b = f[k], f[(k + 1) % m]; da, db = ds[k], ds[(k + 1) % m]
            if da <= eps:
                res.append(a)
                if da >= -eps: cut.append(a)
            if (da < -eps and db > eps) or (da > eps and db < -eps):
                p = a + (b - a) * (da / (da - db)); res.append(p); cut.append(p)
        if len(res) >= 3:
            out.append(res)
    if len(cut) >= 3:
        uniq = []
        for p in cut:
            if all((p - q).length > 1e-6 for q in uniq):
                uniq.append(p)
        if len(uniq) >= 3:
            c = sum(uniq, Vector()) / len(uniq)
            u = (uniq[0] - c).normalized(); w = n.cross(u)
            uniq.sort(key=lambda p: math.atan2((p - c).dot(w), (p - c).dot(u)))
            out.append(uniq)
    return out


def box_faces(lo, hi):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    V = [Vector(v) for v in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return [[V[i] for i in f] for f in F]


def voronoi_cells(sites, lo, hi):
    """-> list of (cell faces, {j: (n, d)} neighbour planes that actually form a face)."""
    S = [Vector(s) for s in sites]; A = np.asarray(sites)
    cells = []
    for i, si in enumerate(S):
        d2 = ((A - A[i]) ** 2).sum(1); order = np.argsort(d2)[1:]
        faces = box_faces(lo, hi); planes = {}
        R = max((p - si).length for f in faces for p in f)
        for j in order:
            dist = math.sqrt(d2[j])
            if dist / 2 > R:
                break
            sj = S[j]; n = (sj - si) / dist; d = n.dot((si + sj) / 2)
            nf = clip(faces, n, d)
            if len(nf) != len(faces) or any(len(a) != len(b) for a, b in zip(nf, faces)):
                planes[int(j)] = (n, d)
            faces = nf
            if len(faces) < 4:
                break
            R = max((p - si).length for f in faces for p in f)
        # only planes that still have a face in the final cell
        keep = {}
        for j, (n, d) in planes.items():
            for f in faces:
                if all(abs(n.dot(p) - d) < 1e-5 for p in f):
                    keep[j] = (n, d); break
        cells.append((faces, keep))
    return cells


def cell_mesh(name, faces, mat):
    """Convex Voronoi cell -> manifold mesh (convex hull of the cell points)."""
    b = bmesh.new(); seen = set()
    for f in faces:
        for p in f:
            k = (round(p.x, 5), round(p.y, 5), round(p.z, 5))
            if k not in seen:
                seen.add(k); b.verts.new(p)
    bmesh.ops.convex_hull(b, input=b.verts)
    bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
    bmesh.ops.dissolve_limit(b, angle_limit=1e-4, verts=b.verts, edges=b.edges)
    me = mesh_from_bm(name, b, [mat]); b.free()
    me.attributes.new('pfx_isl', 'FLOAT', 'FACE')
    me.uv_layers.new(name='UVMap')
    return me


# ---------------------------------------------------------------------------------------------------- house

def prepare_house(h, src, coll, mats_extra, ground_z):
    """Merge, hollow, separate the feet. -> (upper body obj, foot obj or None, info)."""
    m_cut, m_inti = mats_extra
    bm = bmesh.new(); bm.from_mesh(src.data); bm.transform(src.matrix_world)
    bm.faces.ensure_lookup_table()
    mats = list(src.data.materials)
    parts = sorted(islands(bm), key=len, reverse=True)
    vols = []
    for p in parts:
        b = sub_bm(bm, p); vols.append(abs(b.calc_volume(signed=True))); b.free()
    objs = [new_obj(f'{h["name"]}_s{i}', mesh_from_bm(f'{h["name"]}_s{i}', sub_bm(bm, p), mats), coll)
            for i, p in enumerate(parts)]
    U = objs[0]; U.name = h['name'] + '_U'
    if len(objs) > 1:
        boolean(U, objs[1:], 'UNION', coll)
    info = dict(union=check(U.data), parts=len(parts))
    zmin = min(v.co.z for v in bm.verts)
    zg = ground_z
    # cavity per large body (shell > 8 m3), from bottom to top
    bodies = [p for p, v in zip(parts, vols) if v > 8.0]
    bodies.sort(key=lambda p: min(bm.faces[i].calc_center_median().z for i in p))
    cavs = []; roofs = []
    for k, p in enumerate(bodies):
        b = sub_bm(bm, p)
        up = {}
        for f in b.faces:
            if f.normal.z > 0.95:
                kz = round(f.calc_center_median().z / 0.05); up[kz] = up.get(kz, 0) + f.calc_area()
        if not up:
            b.free(); continue
        zr = max(up.items(), key=lambda kv: kv[1])[0] * 0.05
        zb = min(v.co.z for v in b.verts)
        zc = zr - Q['roof_th']
        res = bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=(0, 0, zc), plane_no=(0, 0, 1))
        pts = [v.co[:2] for v in res['geom_cut'] if isinstance(v, bmesh.types.BMVert)]
        b.free()
        H = hull2d(pts) if len(pts) >= 3 else None
        if H is None:
            continue
        H = simplify(H)
        if H is not None:
            roofs.append((zr, [list(map(float, q)) for q in H]))
        I = inset(H, Q['wall_th'] + 0.04 * k) if H is not None else None
        z_bot = zmin - 0.6 if k == 0 else zb - 0.6
        if I is None or zc - max(zb, zg + 0.3) < 1.0:
            continue
        cb = prism_bm(I, z_bot, zc)
        cavs.append(new_obj(f'{h["name"]}_cav{k}', mesh_from_bm('cav', cb, [m_inti]), coll)); cb.free()
    # the cavity keeps clear of dark recesses (open doors, windows, roof holes): hull of each 'early_gelap' [dark] face island + 0.14 m
    gel = [i for i, m in enumerate(mats) if m and m.name.startswith('early_gelap')]
    ko = []
    if cavs and gel:
        sub = sub_bm(bm, [f.index for f in bm.faces if f.material_index in gel])
        for isl in islands(sub):
            sub.faces.ensure_lookup_table()
            vs = {v for i in isl for v in sub.faces[i].verts}
            b = bmesh.new()
            for v in vs:
                for dx in (-1, 1):
                    for dy in (-1, 1):
                        for dz in (-1, 1):
                            b.verts.new(v.co + Vector((dx, dy, dz)) * 0.14)
            bmesh.ops.convex_hull(b, input=b.verts)
            bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
            ko.append(new_obj('ko', mesh_from_bm('ko', b, [m_inti]), coll)); b.free()
        sub.free()
    info['cavities'] = len(cavs); info['keepouts'] = len(ko); info['roofs'] = roofs
    if cavs:
        C = cavs[0]
        if len(cavs) > 1:
            boolean(C, cavs[1:], 'UNION', coll)
        if ko:
            boolean(C, ko, 'DIFFERENCE', coll)
        keep = U.data.copy()
        boolean(U, [C], 'DIFFERENCE', coll)
        r = check(U.data)
        # several components are allowed (an upper floor separate from the roof below; fracturing handles separate islands)
        if r['nm'] or r['vol'] <= 0.2 * info['union']['vol']:
            log(h['name'], 'cavity failed', r, '-> solid')
            old = U.data; U.data = keep; bpy.data.meshes.remove(old); info['cavities'] = 0
        else:
            bpy.data.meshes.remove(keep)
    else:
        for o in ko:
            bpy.data.objects.remove(o)
    info['hollow'] = check(U.data)
    # wall feet (fixed): the part below zg + ring_h
    zring = zg + Q['ring_h']
    Pv = np.array([v.co for v in U.data.vertices]); lo = Pv.min(0) - 1; hi = Pv.max(0) + 1
    rect = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    R = new_obj(h['name'] + '_ring', U.data.copy(), coll)
    rb1 = prism_bm(rect, lo[2] - 1, zring); rb2 = prism_bm(rect, lo[2] - 1, zring)
    boolean(R, [new_obj('rb', mesh_from_bm('rb', rb1, [m_cut]), coll)], 'INTERSECT', coll)
    boolean(U, [new_obj('rb', mesh_from_bm('rb', rb2, [m_cut]), coll)], 'DIFFERENCE', coll)
    rb1.free(); rb2.free()
    rr = check(R.data)
    if rr['vol'] <= 1e-4:
        bpy.data.objects.remove(R); R = None
    info['ring'] = rr; info['upper'] = check(U.data)
    bm.free()
    return U, R, info


def in_poly(H, x, y):
    inside = False; n = len(H)
    for i in range(n):
        (x1, y1), (x2, y2) = H[i], H[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def set_rest(me, rest):
    a = me.attributes.get('pfx_rest')
    if a is not None: me.attributes.remove(a)
    a = me.attributes.new('pfx_rest', 'FLOAT_VECTOR', 'POINT')
    a.data.foreach_set('vector', np.asarray(rest, np.float32).ravel())


def mark_cut_islands(me, key):
    """pfx_isl for cut/cavity faces: one random value per piece (original faces carry their shell's value)."""
    a = me.attributes.get('pfx_isl') or me.attributes.new('pfx_isl', 'FLOAT', 'FACE')
    if a.domain != 'FACE':
        me.attributes.remove(a); a = me.attributes.new('pfx_isl', 'FLOAT', 'FACE')
    vals = np.zeros(len(me.polygons), np.float32); a.data.foreach_get('value', vals)
    slots = {i for i, m in enumerate(me.materials) if m and m.name in ('pfx_cut', 'pfx_inti')}
    mi = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
    v = h01(key, 'isl')
    for i, m in enumerate(mi):
        if m in slots: vals[i] = v
    a.data.foreach_set('value', vals)


def sim_hull(me, name):
    b = bmesh.new(); b.from_mesh(me)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.02)
    res = bmesh.ops.convex_hull(b, input=b.verts)
    bmesh.ops.delete(b, geom=[v for v in b.verts if not v.link_faces], context='VERTS')
    bmesh.ops.dissolve_limit(b, angle_limit=math.radians(3), verts=b.verts, edges=b.edges)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=0.02)
    co = np.array([v.co for v in b.verts]) if b.verts else np.zeros((0, 3))
    r_mean = float(np.linalg.norm(co, axis=1).mean()) if len(co) else 1.0
    sk = max(0.8, 1.0 - Q['gap'] / max(r_mean, 0.05))
    for v in b.verts:
        v.co *= sk
    ms = bpy.data.meshes.new(name); b.to_mesh(ms); b.free()
    return ms


def inside_test(bvh):
    def f(p):
        hit = bvh.find_nearest(p)
        if hit[0] is None:
            return False
        loc, nrm, _, dist = hit
        return (p - loc).dot(nrm) < 0 and dist > 0.03
    return f


def sample_sites(U, size, rng):
    """Cell sites spread evenly INSIDE the material (jittered grid, rejected if outside)."""
    me = U.data
    bvh = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])
    inside = inside_test(bvh)
    Pv = np.array([v.co for v in me.vertices]); lo = Pv.min(0); hi = Pv.max(0)
    n = np.maximum(1, np.ceil((hi - lo) / size).astype(int))
    pts = []
    for i in range(n[0]):
        for j in range(n[1]):
            for k in range(n[2]):
                for _ in range(2):           # two tries per grid cell
                    p = lo + (np.array([i, j, k]) + np.array([rng.random(), rng.random(), rng.random()])) * (hi - lo) / n
                    if inside(Vector(p)):
                        pts.append(p); break
    return np.array(pts), lo, hi


def fracture_house(h, U, coll, m_cut, size, rng):
    """Voronoi inside the material + boolean Manifold per cell. -> (pieces [(obj, info)], bonds [(a, b, area)])."""
    sites, lo, hi = sample_sites(U, size, rng)
    if len(sites) < 2:
        return [], []
    pad = 0.05
    cells = voronoi_cells(sites, lo - pad, hi + pad)
    tmp = []
    for i, (faces, planes) in enumerate(cells):
        if len(faces) < 4:
            tmp.append(None); continue
        me = cell_mesh(f'{h["name"]}_c{i}', faces, m_cut)
        o = new_obj(me.name, me, coll)
        md = o.modifiers.new('b', 'BOOLEAN'); md.operation = 'INTERSECT'; md.object = U; md.solver = 'MANIFOLD'
        md.material_mode = 'TRANSFER'
        tmp.append(o)
    dg = bpy.context.evaluated_depsgraph_get()
    uv_ = np.array([v.co for v in U.data.vertices]); ulo, uhi = uv_.min(0), uv_.max(0); n_bad = 0
    pieces = []          # (bm, cell index)
    for i, o in enumerate(tmp):
        if o is None:
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
        if not len(me.polygons):
            bpy.data.meshes.remove(me); continue
        cv = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', cv); cv = cv.reshape(-1, 3)
        if (cv.min(0) < ulo - 1e-3).any() or (cv.max(0) > uhi + 1e-3).any():
            log(h['name'], f'sel {i} failed to cut -> discarded'); n_bad += 1
            bpy.data.meshes.remove(me); continue
        b = bmesh.new(); b.from_mesh(me)
        mats = list(me.materials)
        for isl in islands(b):
            bi = sub_bm(b, isl)
            vol = abs(bi.calc_volume(signed=True))
            pieces.append(dict(bm=bi, cell=i, vol=vol, mats=mats))
        b.free(); bpy.data.meshes.remove(me)
    # small islands are merged into the nearest piece (render only)
    vmin = Q['min_piece_vol']
    big = [p for p in pieces if p['vol'] >= vmin]
    small = [p for p in pieces if p['vol'] < vmin]
    if not big:
        big, small = pieces, []
    for p in big:
        p['c'] = sum((v.co for v in p['bm'].verts), Vector()) / len(p['bm'].verts)
    for p in small:
        c = sum((v.co for v in p['bm'].verts), Vector()) / len(p['bm'].verts)
        tgt = min(big, key=lambda q: (q['c'] - c).length_squared + (0 if q['cell'] == p['cell'] else 0.25))
        tmpme = bpy.data.meshes.new('t'); p['bm'].to_mesh(tmpme)
        # match the material slots
        remap = []
        for m in p['mats']:
            if m not in tgt['mats']: tgt['mats'].append(m)
            remap.append(tgt['mats'].index(m))
        for poly in tmpme.polygons:
            poly.material_index = remap[poly.material_index] if poly.material_index < len(remap) else 0
        tgt['bm'].from_mesh(tmpme); bpy.data.meshes.remove(tmpme); p['bm'].free()
    # bonds: cut faces on the bisector plane (i, j)
    m_cut_name = m_cut.name
    for p in big:
        b = p['bm']; ci = p['cell']; planes = cells[ci][1]; acc = {}
        cut_slots = {k for k, m in enumerate(p['mats']) if m and m.name == m_cut_name}
        for f in b.faces:
            if f.material_index not in cut_slots:
                continue
            c = f.calc_center_median(); nrm = f.normal
            for j, (n, d) in planes.items():
                if nrm.dot(n) > 0.999 and abs(n.dot(c) - d) < 2e-3:
                    a = f.calc_area(); e = acc.setdefault(j, [0.0, Vector(), 0])
                    e[0] += a; e[1] += c * a; e[2] += 1
                    break
        p['bonds'] = {j: (e[0], e[1] / max(e[0], 1e-9)) for j, e in acc.items()}
    by_cell = {}
    for k, p in enumerate(big):
        by_cell.setdefault(p['cell'], []).append(k)
    bonds = []
    for k, p in enumerate(big):
        for j, (area, c) in p['bonds'].items():
            if j <= p['cell'] or j not in by_cell:
                continue
            cand = [(l, big[l]['bonds'][p['cell']]) for l in by_cell[j] if p['cell'] in big[l]['bonds']]
            if not cand:
                continue
            l, (area2, c2) = min(cand, key=lambda t: (t[1][1] - c).length)
            if (c2 - c).length > 1.5 * size:
                continue
            ar = min(area, area2)
            if ar > 1e-3:
                bonds.append((k, l, ar, (c + c2) / 2))
    return big, bonds


# ---------------------------------------------------------------------------------------------------- main

def main():
    nthreads = int(P.get('threads', 0))
    if nthreads and hasattr(os, 'sched_setaffinity'):
        cpus = sorted(os.sched_getaffinity(0))
        if nthreads < len(cpus):
            off = int(P.get('cpu_offset', 0)) % len(cpus)
            os.sched_setaffinity(0, set((cpus * 2)[off:off + nthreads]))
    log('start', P['quality']['name'], 'houses', len(P['houses']), 'cpu', sorted(os.sched_getaffinity(0)),
        'physika', getattr(physika_api(), '__name__', '?'))
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 24; sc.render.fps_base = 1
    F0, F1 = P['frame_start'], P['frame_end']
    sc.frame_start, sc.frame_end = F0, F1
    with bpy.data.libraries.load(os.path.join(DIR, 'input.blend'), link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = {o.name: o for o in dst.objects if o}
    coll_in = bpy.data.collections.new('pfx_input'); sc.collection.children.link(coll_in)
    for o in objs.values():
        coll_in.objects.link(o)
        if o.animation_data:
            o.animation_data_clear()
    bpy.context.view_layer.update()
    work = bpy.data.collections.new('pfx_work'); sc.collection.children.link(work)
    m_cut = bpy.data.materials.new('pfx_cut'); m_inti = bpy.data.materials.new('pfx_inti')
    # the body collection stays unlinked from the scene while thousands of objects are created (each link to a scene collection
    # resyncs the view layer -> quadratic), and is linked once afterwards
    sim = bpy.data.collections.new('pfx_sim')

    # ---- stage 1: prepare and fracture all houses WITHOUT rigid body objects in the scene (depsgraph evaluation for the
    # booleans stays cheap; with thousands of rigid bodies in the scene every evaluation gets slow)
    visual = {}              # piece name -> display mesh (full size)
    out_pieces = []
    smoke_groups = {}
    bond_objs = []
    stats = {}
    plans = []
    F0_ = F0
    for hi_, h in enumerate(P['houses']):
        t1 = time.time()
        src = objs[h.get('src', h['name'])]
        rng = random.Random(P['seed'] * 1000 + hi_)
        U, R, info = prepare_house(h, src, work, (m_cut, m_inti), h['zg'])
        pieces, bonds = fracture_house(h, U, work, m_cut, h['size'], rng)
        f_r = h['f_release']
        Minv = Matrix(h['matrix']).inverted()
        plan = dict(h=h, pieces=[], bonds=[], ring=None, smoke=[])
        roofs = info.get('roofs', [])
        inner = []
        for zr, H in roofs:
            I = inset(np.array(H), Q['wall_th'] * 0.8)
            Hc = np.mean(np.array(H), 0)
            inner.append((zr, I if I is not None else np.array(H), Hc, max(np.linalg.norm(np.array(H) - Hc, axis=1))))
        foot = max(roofs, key=lambda r: abs(sum(r[1][i][0] * r[1][(i + 1) % len(r[1])][1] - r[1][(i + 1) % len(r[1])][0] * r[1][i][1]
                                                for i in range(len(r[1])))))[1] if roofs else None
        foot = np.array(foot) if foot is not None else None
        if foot is not None and sum(foot[i][0] * foot[(i + 1) % len(foot)][1] - foot[(i + 1) % len(foot)][0] * foot[i][1]
                                    for i in range(len(foot))) < 0:
            foot = foot[::-1]
        sched = []
        for k, p in enumerate(pieces):
            b = p['bm']
            c = sum((v.co for v in b.verts), Vector()) / len(b.verts)
            zrel = min(1.0, max(0.0, (c.z - h['zg']) / max(h['house_h'], 1.0)))
            jit = h01(h['name'], k)
            roof = None
            for zr, I, Hc, Rr in inner:
                if zr - Q['roof_th'] - 0.35 < c.z < zr + 0.9 and in_poly(I, c.x, c.y):
                    roof = (np.linalg.norm(np.array(c[:2]) - Hc) / max(Rr, 1.0)); break
            vel = Vector((0, 0, 0)); ang = Vector((0, 0, 0)); sink = False
            if roof is not None:
                # roof: centre first (sags), the edges stay hanging on the walls
                f_p = f_r + Q['roof_delay'] + roof * Q['roof_spread'] + jit * 3
                vel = Vector((0, 0, -0.25 * (1 - roof)))
            else:
                # Thick mudbrick walls do not topple by themselves. Their feet 'crumble' (the pieces of the bottom band stay
                # kinematic and sink into the ground, tilting slightly), the upper part loses support, slumps and
                # spills outward/inward into a low mound. Each side of a house starts at a different time.
                e, n_out = 0, np.array([1.0, 0.0])
                if foot is not None:
                    best = None
                    for ei in range(len(foot)):
                        A, B = foot[ei], foot[(ei + 1) % len(foot)]
                        t = B - A; L = np.linalg.norm(t)
                        if L < 1e-6: continue
                        u = max(0, min(1, np.dot(np.array(c[:2]) - A, t) / L ** 2))
                        dd = np.linalg.norm(np.array(c[:2]) - (A + u * t))
                        if best is None or dd < best[0]: best = (dd, ei, np.array([t[1], -t[0]]) / L)
                    _, e, n_out = best
                sgn = 1.0 if h01(h['name'], 'side', e) < Q['outward'] else -1.0
                side_d = h01(h['name'], 'sd', e) * Q['side_spread']
                tang = Vector((-n_out[1], n_out[0], 0))
                if c.z - h['zg'] < Q['base_band'] * h['house_h']:
                    sink = True
                    f_p = f_r + Q['wall_delay'] + side_d + jit * Q['wall_jit']
                    vel = Vector((n_out[0], n_out[1], 0)) * sgn * 0.25            # slight tilt while sinking
                    ang = tang * sgn * 0.12
                else:
                    zu = (c.z - h['zg'] - Q['base_band'] * h['house_h']) / max(h['house_h'] * (1 - Q['base_band']), 0.5)
                    f_p = f_r + Q['wall_delay'] + side_d + Q['upper_lag'] + zu * Q['wall_spread'] + jit * 3
                    v0 = Q['nudge'] * sgn * (0.4 + 0.8 * h01(h['name'], k, 'v'))
                    vel = Vector((n_out[0] * v0, n_out[1] * v0, -0.15))
                    ang = tang * (sgn * Q['nudge'] * (0.4 + zu))
                    vel += Vector((h01(h['name'], k, 'x') - 0.5, h01(h['name'], k, 'y') - 0.5, 0)) * 0.3
            sched.append((int(round(f_p)), vel, ang, roof is not None, c, sink))
        info['roof_pieces'] = sum(1 for x in sched if x[3])
        for k, p in enumerate(pieces):
            b = p['bm']; f_p, vel, ang, is_roof, c, sink = sched[k]
            rest = [tuple(Minv @ v.co) for v in b.verts]
            bmesh.ops.translate(b, verts=b.verts, vec=-c)
            me = mesh_from_bm(f'pfx_{h["name"]}_{k:04d}', b, p['mats']); b.free()
            set_rest(me, rest); mark_cut_islands(me, me.name)
            # the simulation uses a cleaned, slightly shrunk convex hull (gap between pieces):
            # slanted Voronoi pieces lock each other like keystones when in tight contact, and the Jolt hull builder
            # is stable. The full-size display mesh is what gets exported.
            ms = sim_hull(me, me.name + '_sim')
            drop = 0.0
            if sink:
                bz = np.array([v.co.z for v in me.vertices])
                drop = (c.z - h['zg']) + float(bz.max()) + 0.25
            plan['pieces'].append((me.name, me, ms, c.copy(), max(f_p, f_r), vel, ang, sink, drop,
                                   max(p['vol'], 1e-4) * Q['density']))
        # bonds: strong while both pieces are still; weaken once either is released
        n_roof = 0
        off = np.array([h01(h['name'], 'cx'), h01(h['name'], 'cy'), h01(h['name'], 'cz')]) * Q['chunk']

        def chunk_of(sc_):
            c = sc_[4]
            return (sc_[3], int(math.floor((c.x + off[0]) / Q['chunk'])), int(math.floor((c.y + off[1]) / Q['chunk'])),
                    int(math.floor((c.z + off[2]) / (Q['chunk'] * 0.6))))
        for a, bb, area, pos in bonds:
            fa, fb = sched[a][0], sched[bb][0]
            jit = h01(h['name'], a, bb)
            # A body held by bonds and then at rest goes to sleep in Jolt and does not wake when the bond breaks, so
            # motion is driven by release time: bonds to pieces released later are already broken at release;
            # pieces released together still hold briefly (chunks) and then crumble.
            n_roof += sched[a][3] and sched[bb][3]
            lo_, hi_ = min(fa, fb), max(fa, fb)
            same = chunk_of(sched[a]) == chunk_of(sched[bb])
            if hi_ - lo_ >= 2 or not same:
                t_b = lo_; t_a = t_b - 3
            else:
                hold = Q['roof_hold'] if (sched[a][3] and sched[bb][3]) else Q['wall_hold']
                fade = Q['roof_fade'] if (sched[a][3] and sched[bb][3]) else Q['wall_fade']
                t_a = hi_ + 2 + jit * hold; t_b = t_a + fade
            ab = int(round(math.log(max(area, 1e-3)) / math.log(1.4)))          # area class (+-18%)
            ta, tb_ = max(F0 + 1, int(round(t_a))), int(round(t_b)) + 1
            plan['bonds'].append((a, bb, ab, ta, tb_, pos.copy()))
        # the part below ground: still forever (passive collider)
        if R is not None:
            c = sum((v.co for v in R.data.vertices), Vector()) / max(len(R.data.vertices), 1)
            set_rest(R.data, [tuple(Minv @ v.co) for v in R.data.vertices]); mark_cut_islands(R.data, R.name)
            R.data.transform(Matrix.Translation(-c))
            plan['ring'] = (R.data, c.copy())
            bpy.data.objects.remove(R)
        for o in (U, src):
            bpy.data.objects.remove(o)
        if h.get('dust'):
            bonded = sorted({a for a, _, _, _ in bonds} | {b_ for _, b_, _, _ in bonds})
            plan['smoke'] = [i for i in bonded if not sched[i][5]]
        plans.append(plan)
        stats[h['name']] = dict(info=info, pieces=len(pieces), bonds=len(bonds), roof_bonds=n_roof,
                                sec=round(time.time() - t1, 1))
        log(f'{h["name"]}: {len(pieces)} pieces, {len(bonds)} bonds ({n_roof} roof), {info.get("roof_pieces")} roof pieces, cavities {info["cavities"]}, '
            f'{time.time() - t1:.1f} s')


    # ---- stage 2: rigid world, colliders, pieces, bonds
    sc.frame_set(F0)
    bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.collection = bpy.data.collections.new('pfx_rb'); w.time_scale = Q['time_scale']
    w.substeps_per_frame = Q['substeps']; w.solver_iterations = Q['iterations']
    w.point_cache.frame_start = F0; w.point_cache.frame_end = F1
    sc.gravity = (0, 0, -9.81)

    def add_rb(o, typ='ACTIVE', shape='CONVEX_HULL'):
        """Rigid body via the operator (only for templates and colliders)."""
        if not o.rigid_body:
            tmp = o.name not in work.objects
            if tmp: work.objects.link(o)           # the operator needs the object in the view layer
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                bpy.ops.rigidbody.object_add(type=typ)
            if tmp: work.objects.unlink(o)
        rb = o.rigid_body; rb.type = typ; rb.collision_shape = shape; rb.mesh_source = 'BASE'
        rb.use_margin = True; rb.collision_margin = 0.0
        return rb

    def lin_keys(o):
        ad = o.animation_data
        if ad and ad.action:
            for fc in _fcurves(ad.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT' if fc.data_path.endswith('kinematic') else 'LINEAR'

    piece_tpl = []           # one rigid body template (settings); each piece has its own action
    dt_frame = Q['time_scale'] / 24.0               # physics seconds per film frame

    def piece_obj(name, me, coll, loc, f_p, vel=(0, 0, 0), ang=(0, 0, 0)):
        """Kinematic (still) piece until frame f_p, released at f_p+1 with velocity vel (m/s) and ang (rad/s):
        the kinematic motion f_p-1 -> f_p becomes the release velocity (physika/Jolt keeps it)."""
        if not piece_tpl:
            o = new_obj(name, me, coll)
            rb = add_rb(o)
            rb.friction = Q['friction']; rb.restitution = 0.05
            rb.linear_damping = Q['lin_damp']; rb.angular_damping = Q['ang_damp']
            piece_tpl.append(o)
        else:
            o = piece_tpl[0].copy(); o.data = me; o.name = name
            for k in list(o.keys()):
                del o[k]
            coll.objects.link(o)
        o.animation_data_clear()
        o.rotation_mode = 'XYZ'
        rb = o.rigid_body
        rb.kinematic = True
        o.keyframe_insert('rigid_body.kinematic', frame=F0); o.keyframe_insert('rigid_body.kinematic', frame=f_p)
        rb.kinematic = False; o.keyframe_insert('rigid_body.kinematic', frame=f_p + 1)
        o.location = loc; o.rotation_euler = (0, 0, 0)
        if any(vel) or any(ang):
            o.keyframe_insert('location', frame=f_p - 1); o.keyframe_insert('rotation_euler', frame=f_p - 1)
            o.location = Vector(loc) + Vector(vel) * dt_frame
            o.rotation_euler = tuple(w * dt_frame for w in ang)
            o.keyframe_insert('location', frame=f_p); o.keyframe_insert('rotation_euler', frame=f_p)
        lin_keys(o)
        return o

    def sink_obj(name, me, coll, loc, f_p, vel, ang, drop):
        """Wall foot piece: stays kinematic, sinks below ground from f_p (accelerating), tilting slightly."""
        o = piece_obj(name, me, coll, loc, f_p)
        o.animation_data_clear()
        o.rigid_body.kinematic = True
        o.keyframe_insert('rigid_body.kinematic', frame=F0)
        n = Q['sink_frames']
        o.location = loc; o.rotation_euler = (0, 0, 0)
        o.keyframe_insert('location', frame=f_p); o.keyframe_insert('rotation_euler', frame=f_p)
        o.location = Vector(loc) + Vector(vel) * (n * dt_frame) + Vector((0, 0, -drop))
        o.rotation_euler = tuple(w * n * dt_frame * 3 for w in ang)
        o.keyframe_insert('location', frame=f_p + n); o.keyframe_insert('rotation_euler', frame=f_p + n)
        for fc in _fcurves(o.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT' if fc.data_path.endswith('kinematic') else 'BEZIER'
                kp.easing = 'EASE_IN'
        o['pfx_sink'] = int(f_p + n)
        return o

    bond_tpl = {}            # (house, area class, schedule class) -> bonded empty template
    bond_base = []           # one constrained empty from the operator; other templates are copied from it (operators are expensive)

    def bond_obj(key, T, t_a, t_b, coll):
        tpl = bond_tpl.get(key)
        if tpl is None:
            if not bond_base:
                e = bpy.data.objects.new('pfx_bond', None); work.objects.link(e); e.empty_display_size = 0.01
                with bpy.context.temp_override(object=e, active_object=e, selected_objects=[e]):
                    bpy.ops.rigidbody.constraint_add()
                j = e.rigid_body_constraint
                j.type = 'FIXED'; j.disable_collisions = True; j.use_breaking = True
                bond_base.append(e)
                e.rigid_body_constraint.enabled = False      # the base itself is not used
            e = bond_base[0].copy(); coll.objects.link(e)
            e.rigid_body_constraint.enabled = True
            e.rigid_body_constraint.breaking_threshold = T * Q['hold']
            a = bpy.data.actions.new('pfx_bond'); layer = a.layers.new('L'); strip = layer.strips.new(type='KEYFRAME')
            slot = a.slots.new(id_type='OBJECT', name=e.name)
            e.animation_data_create(); e.animation_data.action = a; e.animation_data.action_slot = slot
            fc = strip.channelbag(slot, ensure=True).fcurves.new('rigid_body_constraint.breaking_threshold')
            fr = sorted({F0: T * Q['hold'], t_a: T * Q['hold'], t_b: T * Q['weak']}.items())
            fc.keyframe_points.add(len(fr))
            fc.keyframe_points.foreach_set('co', np.array(fr, np.float32).ravel())
            fc.keyframe_points.foreach_set('interpolation', np.full(len(fr), 1, np.int32))   # LINEAR
            fc.update()
            bond_tpl[key] = e
            return e
        e = tpl.copy(); coll.objects.link(e)
        return e

    # ---- passive colliders: ground + neighbours
    for name in P['colliders']:
        o = objs[name]
        for uc in list(o.users_collection): uc.objects.unlink(o)
        sim.objects.link(o)
        rb = add_rb(o, 'PASSIVE', 'MESH'); rb.friction = 0.9; rb.restitution = 0.0

    bonds_c = bpy.data.collections.new('pfx_bonds')
    for plan in plans:
        h = plan['h']; house_pieces = []
        for name, me, ms, c, f_p, vel, ang, sink, drop, mass in plan['pieces']:
            if sink:
                o = sink_obj(name, ms, sim, c, f_p, vel, ang, drop)
            else:
                o = piece_obj(name, ms, sim, c, f_p, vel, ang)
            visual[o.name] = me
            o.rigid_body.mass = mass
            o['pfx_house'] = h['name']; o['pfx_kind'] = 'piece'; o['pfx_release'] = f_p
            house_pieces.append(o)
        for a, bb, ab, ta, tb_, pos in plan['bonds']:
            T = Q['sigma'] * (1.4 ** ab) / 240.0
            e = bond_obj((h['name'], ab, ta, tb_), T, ta, tb_, bonds_c)
            e.location = pos
            j = e.rigid_body_constraint; j.object1, j.object2 = house_pieces[a], house_pieces[bb]
            bond_objs.append(e)
        R = None
        if plan['ring'] is not None:
            rme, c = plan['ring']
            R = new_obj(f'pfx_{h["name"]}_ring', rme, sim); R.location = c
            rb = add_rb(R, 'PASSIVE', 'MESH'); rb.friction = 0.9
            R['pfx_house'] = h['name']; R['pfx_kind'] = 'ring'
        out_pieces += house_pieces + ([R] if R is not None else [])
        if plan['smoke']:
            smoke_groups[h['name']] = ([house_pieces[i] for i in plan['smoke']], h)
    sc.collection.children.link(sim); sc.collection.children.link(bonds_c)
    bpy.context.view_layer.update()
    log('rigid bodies ready', len(out_pieces), 'bodies', len(bond_objs), 'bonds')

    # ---- furnishings
    for it in P['items']:
        o = objs[it.get('src', it['name'])]
        for uc in list(o.users_collection): uc.objects.unlink(o)
        me = o.data; bpy.data.objects.remove(o)
        o = piece_obj(it['name'], me, sim, Vector(it['loc']), it['f_release'])
        o.rigid_body.mass = max(it['vol'], 1e-3) * it['density']; o['pfx_release'] = it['f_release']
        o['pfx_kind'] = 'item'
        out_pieces.append(o)
    for name in list(objs):
        o = bpy.data.objects.get(name)
        if o is not None and o.users_collection and o.users_collection[0] == coll_in:
            bpy.data.objects.remove(o)

    # ---- dust
    v = physika_api()
    for name, (pcs, h) in smoke_groups.items():
        if pcs:
            v.smoke(pcs, name=name, material='concrete_dust', voxel=h['voxel'], amount=Q['dust_amount'],
                    turbulence=Q['turbulence'])
    sc.frame_set(F0)
    bake_blend = os.path.join(DIR, 'bake.blend')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=bake_blend)
    log('start physika bake', len(out_pieces), 'bodies', len(bond_objs), 'bonds', len(smoke_groups), 'dust records')
    tb = time.time()
    report = v.bake()
    t_bake = time.time() - tb
    log('bake done', f'{t_bake:.1f} s', 'breaks', report.get('breaks'), 'timings', report.get('timings'))
    bpy.ops.wm.save_as_mainfile(filepath=bake_blend)
    # dust volume objects are recorded then removed from the scene before motion sampling: every frame_set loads the VDB grids
    # of 23 records (process memory jumps by several GB) although only their files are needed
    vols = []
    for o in list(sc.objects):
        if o.type == 'VOLUME' and o.get('physika_dust_cache'):
            vols.append(dict(rec=o.get('physika_record'),
                             first=bpy.path.abspath(o.data.filepath, start=os.path.dirname(bake_blend)),
                             frame_start=o.data.frame_start, frame_duration=o.data.frame_duration,
                             matrix=[list(r) for r in o.matrix_world]))
            vd = o.data; bpy.data.objects.remove(o)
            if vd is not None and not vd.users:
                bpy.data.volumes.remove(vd)

    # ---- export motion
    frames = list(range(F0, F1 + 1))
    n = len(out_pieces)
    loc = np.zeros((n, len(frames), 3), np.float32); rot = np.zeros((n, len(frames), 4), np.float32)
    for fi, f in enumerate(frames):
        sc.frame_set(f)
        for k, o in enumerate(out_pieces):
            mw = o.matrix_world
            loc[k, fi] = mw.translation; q = mw.to_quaternion()
            rot[k, fi] = (q.w, q.x, q.y, q.z)
    for k in range(n):                       # continuous quaternion sign
        for fi in range(1, len(frames)):
            if np.dot(rot[k, fi], rot[k, fi - 1]) < 0:
                rot[k, fi] *= -1
    names = [o.name for o in out_pieces]
    np.savez_compressed(os.path.join(DIR, 'motion.npz'), loc=loc, rot=rot, frames=np.array(frames),
                        names=np.array(names))
    # ---- piece meshes (without rigid body / material; material names are stored)
    sc.frame_set(F0)
    keep = set()
    for o in out_pieces:
        if o.name in visual:
            sim_me = o.data; o.data = visual[o.name]
        me = o.data
        me.name = o.name
        me['pfx_mats'] = [m.name if m else '' for m in me.materials]
        # per-face material index copied to an attribute: materials.clear() clamps material_index to 0
        mi = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mi)
        a = me.attributes.get('pfx_mi') or me.attributes.new('pfx_mi', 'INT', 'FACE')
        a.data.foreach_set('value', mi)
        me.materials.clear()
        keep.add(me)
    bpy.data.libraries.write(os.path.join(DIR, 'pieces.blend'), keep, compress=True)
    # ---- dust: copy the VDB sequences
    dust = {}
    for vo in vols:
        if True:
            rec = vo['rec']
            first = vo['first']
            srcdir = os.path.dirname(first)
            dstdir = os.path.join(DIR, 'dust', rec)
            if os.path.exists(dstdir): shutil.rmtree(dstdir)
            shutil.move(srcdir, dstdir)
            files = sorted(f for f in os.listdir(dstdir) if f.endswith('.vdb'))
            size = sum(os.path.getsize(os.path.join(dstdir, f)) for f in files)
            # dust bounds (world) every 4 frames and max density, for the distance check to Ka'bah/Hijr/Maqam
            boxes = []; peak = 0
            try:
                import openvdb as vdb
                for i in range(0, len(files), 4):
                    g = vdb.read(os.path.join(dstdir, files[i]), 'density')
                    if g.activeVoxelCount() == 0:
                        continue
                    lo, hi = g.evalActiveVoxelBoundingBox()
                    vs = g.transform.voxelSize()[0]
                    boxes.append([vo['frame_start'] + i, [c * vs for c in lo], [(c + 1) * vs for c in hi]])
                    peak = max(peak, g.activeVoxelCount())
            except Exception as ex:
                log('could not read dust bounds:', ex)
            dust[rec] = dict(dir=os.path.relpath(dstdir, DIR), first=files[0] if files else None, count=len(files),
                             frame_start=vo['frame_start'], frame_duration=vo['frame_duration'],
                             bytes=size, matrix=vo['matrix'], boxes=boxes, peak_voxels=peak)
    meta = dict(version=P['version'], quality=Q['name'], frames=[F0, F1], pieces=len(out_pieces),
                bonds=len(bond_objs), houses=stats, dust=dust, bake_seconds=round(t_bake, 1),
                total_seconds=round(time.time() - T0, 1), breaks=report.get('breaks'), report_timings=report.get('timings'),
                physika=P['physika_version'], peak_bytes=report.get('peak_bytes'),
                kinds={o.name: o.get('pfx_kind') for o in out_pieces},
                house_of={o.name: o.get('pfx_house', '') for o in out_pieces},
                release={o.name: o.get('pfx_release', 0) for o in out_pieces},
                sink={o.name: o['pfx_sink'] for o in out_pieces if o.get('pfx_sink')})
    json.dump(meta, open(os.path.join(DIR, 'meta.json'), 'w'), indent=1)
    if not P.get('keep_bake'):
        for f in os.listdir(DIR):
            pth = os.path.join(DIR, f)
            if f.startswith(('bake.blend', 'blendcache_', 'physika-')) :
                shutil.rmtree(pth) if os.path.isdir(pth) else os.remove(pth)
    open(os.path.join(DIR, 'done'), 'w').write(json.dumps(dict(t=time.time())))
    log('done', f'{time.time() - T0:.0f} s total')


if __name__ == '__main__':
    main()
