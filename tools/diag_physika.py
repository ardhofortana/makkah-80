"""Diagnosis runtuhan physika di adegan yang sudah dirakit (jalankan: blender -b X.blend --python tools/diag_physika.py).

Mencetak baris '[diag] ...': jumlah kepingan / debu / rumah yang terlihat di render pada beberapa frame, posisi kepingan
relatif ke tanah, dan apakah berkas VDB debu ada. Tidak mengubah apa pun.
"""
import os
import bpy

s = bpy.context.scene
print(f'[diag] blend {bpy.data.filepath}, persistent_data {s.render.use_persistent_data}, '
      f'motion_blur {s.render.use_motion_blur}, volume_biased {getattr(s.cycles, "volume_biased", None)}', flush=True)
cp = bpy.data.collections.get('physika_fx_keping'); cd = bpy.data.collections.get('physika_fx')
pieces = list(cp.objects) if cp else []
dust = [o for o in (cd.objects if cd else []) if o.name.startswith('pfx_debu_')]
houses = [o for o in s.objects if o.get('physika') == 'runtuh_debu']


def linked(c):
    return any(c.name == x.name for x in s.collection.children_recursive)


def lc(c, layer=s.view_layers[0].layer_collection):
    if layer.collection == c:
        return layer
    for ch in layer.children:
        r = lc(c, ch)
        if r:
            return r


for c in (cd, cp):
    if c:
        l = lc(c)
        print(f'[diag] koleksi {c.name}: di adegan {linked(c)}, exclude {l.exclude if l else None}, '
              f'hide_render {c.hide_render}, objek {len(c.objects)}', flush=True)
print(f'[diag] kepingan {len(pieces)}, debu {len(dust)}, rumah physika {len(houses)}', flush=True)
missing = [o.name for o in dust if not os.path.exists(bpy.path.abspath(o.data.filepath))]
print(f'[diag] berkas VDB hilang: {len(missing)} {missing[:3]}', flush=True)
for f in (185, 197, 207, 216, 230, 241):
    s.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    vis = [o for o in pieces if not o.hide_render]
    inst = {i.object.original.name for i in dg.object_instances}
    zs = sorted(o.matrix_world.translation.z for o in vis)
    xy = [o.matrix_world.translation.xy.length for o in vis]
    print(f'[diag] f{f} t={(f - 1) / 24:.3f}: kepingan terlihat {len(vis)} (di depsgraph {sum(o.name in inst for o in pieces)}), '
          f'z min/median/max {zs[0] if zs else 0:.1f}/{zs[len(zs) // 2] if zs else 0:.1f}/{zs[-1] if zs else 0:.1f}, '
          f'jarak ke Ka\'bah min/max {min(xy) if xy else 0:.0f}/{max(xy) if xy else 0:.0f} m, '
          f'skala median {sorted(o.matrix_world.to_scale().length for o in vis)[len(vis) // 2] if vis else 0:.2f}, '
          f'debu terlihat {sum(not o.hide_render for o in dust)}, rumah terlihat {sum(not o.hide_render for o in houses)}',
          flush=True)
