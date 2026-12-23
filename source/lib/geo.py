"""Grey-box mesh builders. All sizes in metres, scene coordinates. Object origin is always at the base (local z 0),
so that the era engine (lib/era.py) can grow objects with Z scale."""
import math
import bpy, bmesh
from mathutils import Vector

_colls = {}

def coll(name, parent=None):
    """Named collection under the scene (created once)."""
    if name in _colls and _colls[name].name in bpy.data.collections:
        return _colls[name]
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c) if c.name not in (parent or bpy.context.scene.collection).children else None
    _colls[name] = c
    return c

def _obj(name, bm, collection, mat, loc=(0, 0, 0), rot_z=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    if mat is not None:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = (0, 0, math.radians(rot_z))
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob

def prism(name, poly, height, z0=0.0, mat=None, collection=None, top_poly=None):
    """Prism from an XY polygon (world coordinates, either clockwise or counter-clockwise).
    Object origin at the polygon's centre, at height z0."""
    cx = sum(p[0] for p in poly) / len(poly); cy = sum(p[1] for p in poly) / len(poly)
    bm = bmesh.new()
    vs = [bm.verts.new((p[0] - cx, p[1] - cy, 0.0)) for p in poly]
    f = bm.faces.new(vs)
    bmesh.ops.recalc_face_normals(bm, faces=[f])
    if f.normal.z > 0:
        f.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0, 0, height))
    if top_poly is not None:   # simple sloped roof: move the top vertices
        for v, p in zip(top, top_poly):
            v.co.x, v.co.y = p[0] - cx, p[1] - cy
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, collection, mat, (cx, cy, z0))

def box(name, sx, sy, sz, loc=(0, 0, 0), rot_z=0.0, mat=None, collection=None):
    """Box sx x sy x sz, base at loc (z), rotated rot_z degrees (counter-clockwise seen from above, X axis)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, sz / 2), verts=bm.verts)
    return _obj(name, bm, collection, mat, loc, rot_z)

def cylinder(name, r, h, loc=(0, 0, 0), seg=16, mat=None, collection=None, r_top=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r_top is None else r_top, depth=h)
    bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    return _obj(name, bm, collection, mat, loc)

def dome(name, r, loc=(0, 0, 0), seg=12, mat=None, collection=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(4, seg // 2), radius=r)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
    return _obj(name, bm, collection, mat, loc)

def wall_ring(name, poly, thickness, height, z0=0.0, mat=None, collection=None):
    """Closed wall following a polygon (same thickness inwards and outwards)."""
    bm = bmesh.new()
    n = len(poly)
    cx = sum(p[0] for p in poly) / n; cy = sum(p[1] for p in poly) / n
    for i in range(n):
        a = Vector((poly[i][0] - cx, poly[i][1] - cy, 0)); b = Vector((poly[(i + 1) % n][0] - cx, poly[(i + 1) % n][1] - cy, 0))
        d = (b - a); L = d.length
        if L < 1e-6:
            continue
        nrm = Vector((-d.y, d.x, 0)).normalized() * thickness / 2
        q = [a - nrm, b - nrm, b + nrm, a + nrm]
        vs = [bm.verts.new(p) for p in q]
        f = bm.faces.new(vs)
        bmesh.ops.recalc_face_normals(bm, faces=[f])
        if f.normal.z > 0:
            f.normal_flip()
        ext = bmesh.ops.extrude_face_region(bm, geom=[f])
        top = [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=top, vec=(0, 0, height))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, collection, mat, (cx, cy, z0))

def join(objs, name):
    """Join objects into one (origin of the first). Returns the joined object."""
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    if len(objs) == 1:
        objs[0].name = name; return objs[0]
    ctx = bpy.context
    with ctx.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
        bpy.ops.object.join()
    objs[0].name = name
    return objs[0]

def base_at_ground(ob):
    """Move the object origin to the bottom of the bounding box (in place), without moving the geometry."""
    me = ob.data
    zmin = min(v.co.z for v in me.vertices)
    for v in me.vertices:
        v.co.z -= zmin
    ob.location.z += zmin

def rect(cx, cy, w, d, rot_deg=0.0):
    """Rectangle polygon w (local X axis) x d centred at (cx, cy), rotated rot_deg (CCW seen from above)."""
    r = math.radians(rot_deg); c, s = math.cos(r), math.sin(r)
    pts = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]
