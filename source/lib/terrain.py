"""Medan dari DEM (cache/dem_srtm.npz, dibuat source/data/fetch_dem.py).

Grid tinggi (m di atas lantai mataf) dibuat oleh source/data/make_terrain.py: DEM - 277 m, koreksi bangunan kota,
tapak Haram kini diratakan.
Untuk kotak abu-abu saja; modul `terrain` gelombang 1 menggantinya dengan empat keadaan medan.
"""
import math, os
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
_grid = None

def grid():
    """(z_scene [ny,nx], x0, y0, dx): sel [0,0] di pojok barat laut. Dibuat source/data/make_terrain.py."""
    global _grid
    if _grid is None:
        d = np.load(os.path.join(ROOT, 'cache', 'terrain_scene.npz'))
        _grid = (d['z'], float(d['x0']), float(d['y0']), float(d['dx']))
        global CAPS
        CAPS = {k[4:]: d[k] for k in d.files if k.startswith('cap_')}
    return _grid

CAPS = {}

def cap_mesh(name, cap, step=10.0, mat=None, collection=None):
    """Mesh bukit lama yang nanti diratakan: hanya sel dengan cap > 0,5 m, tinggi = medan modern + cap.
    Asal objek di 0, jadi era 'drop' menurunkannya ke bawah medan."""
    import bpy
    z, x0, y0, dx = grid(); c = CAPS[cap]
    s = max(1, int(round(step / dx)))
    cs = c[::s, ::s]; zz = z[::s, ::s]
    ny, nx = cs.shape
    on = cs > 0.5
    jj, ii = np.nonzero(on[:-1, :-1] | on[1:, 1:] | on[:-1, 1:] | on[1:, :-1])
    if len(ii) == 0:
        return None
    X = x0 + dx * s * np.arange(nx); Y = y0 - dx * s * np.arange(ny)
    idx = -np.ones((ny, nx), int); used = np.zeros((ny, nx), bool)
    for dj, di in ((0, 0), (0, 1), (1, 1), (1, 0)):
        used[jj + dj, ii + di] = True
    vj, vi = np.nonzero(used); idx[vj, vi] = np.arange(len(vj))
    verts = np.stack([X[vi], Y[vj], zz[vj, vi] + cs[vj, vi] - 0.05], 1).astype(np.float32)
    quads = np.stack([idx[jj, ii], idx[jj, ii + 1], idx[jj + 1, ii + 1], idx[jj + 1, ii]], 1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(quads.size); me.loops.foreach_set('vertex_index', quads.ravel().astype(np.int32))
    me.polygons.add(len(quads)); me.polygons.foreach_set('loop_start', (np.arange(len(quads)) * 4).astype(np.int32))
    me.update(calc_edges=True)
    for p in me.polygons:
        p.use_smooth = True
    if mat is not None:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob

def height(x, y):
    """Tinggi medan (m di atas mataf) di titik adegan; menerima skalar atau array."""
    z, x0, y0, dx = grid()
    i = (np.asarray(x, float) - x0) / dx; j = (y0 - np.asarray(y, float)) / dx
    i0 = np.clip(np.floor(i).astype(int), 0, z.shape[1] - 2); j0 = np.clip(np.floor(j).astype(int), 0, z.shape[0] - 2)
    fx = np.clip(i - i0, 0, 1); fy = np.clip(j - j0, 0, 1)
    h = z[j0, i0] * (1 - fx) * (1 - fy) + z[j0, i0 + 1] * fx * (1 - fy) + z[j0 + 1, i0] * (1 - fx) * fy + z[j0 + 1, i0 + 1] * fx * fy
    return float(h) if np.ndim(h) == 0 else h

def build_mesh(name, half, step, hole=None, mat=None, collection=None):
    """Mesh grid medan seluas +-half m dengan langkah step m. hole = setengah lebar kotak tengah yang dikosongkan."""
    import bpy
    n = int(2 * half / step) + 1
    xs = -half + step * np.arange(n)
    X, Y = np.meshgrid(xs, xs[::-1])
    Z = height(X, Y)
    verts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1).astype(np.float32)
    ii, jj = np.meshgrid(np.arange(n - 1), np.arange(n - 1))
    a = (jj * n + ii).ravel(); quads = np.stack([a, a + 1, a + n + 1, a + n], 1)
    if hole:
        cxq = (X[:-1, :-1] + step / 2).ravel(); cyq = (Y[:-1, :-1] - step / 2).ravel()
        keep = ~((np.abs(cxq) < hole) & (np.abs(cyq) < hole))
        quads = quads[keep]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(quads.size); me.loops.foreach_set('vertex_index', quads.ravel().astype(np.int32))
    me.polygons.add(len(quads))
    me.polygons.foreach_set('loop_start', (np.arange(len(quads)) * 4).astype(np.int32))
    me.update(calc_edges=True)
    for p in me.polygons:
        p.use_smooth = True
    if mat is not None:
        me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob
