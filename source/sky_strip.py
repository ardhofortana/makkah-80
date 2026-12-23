"""Colour of the Blender sky just above the horizon (elevation 0.6 degrees) for all azimuths and throughout the film.

Used by pipeline/look/sky.py horizon_fill: the strip of sky below the horizon is filled with this colour also when the horizon is not yet
in the frame (at 70-72.5 s the camera still looks down; the colour just above the horizon is not in the image).
    blender -b --factory-startup --python source/sky_strip.py       -> pipeline/look/horizon_sky.npz  (about 1 minute)
Run again when world_and_sun() in build_animatic.py or the sun schedule in lib/sun.py changes.
"""
import os, sys, math, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bpy, numpy as np
from lib import era
import build_animatic as BA

EL, W, STEP = 0.6, 360, 0.5
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'
BA.world_and_sun(s)
cd = bpy.data.cameras.new('pano'); co = bpy.data.objects.new('pano', cd); s.collection.objects.link(co); s.camera = co
co.rotation_euler = (math.radians(90), 0, 0); cd.type = 'PANO'
q = cd if hasattr(cd, 'panorama_type') else cd.cycles
q.panorama_type = 'EQUIRECTANGULAR'
q.latitude_min, q.latitude_max = math.radians(EL - 0.15), math.radians(EL + 0.15)
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = W, 2, 100
s.cycles.samples = 16; s.cycles.use_adaptive_sampling = False; s.cycles.use_denoising = False
im = s.render.image_settings; im.file_format = 'OPEN_EXR'; im.color_depth = '32'
ts, rows = np.arange(0, era.DURATION + 1e-6, STEP), []
p = os.path.join(tempfile.mkdtemp(), 'x.exr'); s.render.filepath = p
for t in ts:
    s.frame_set(era.frame(float(t))); bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(p, check_existing=False); i.colorspace_settings.name = 'Non-Color'
    a = np.array(i.pixels[:], np.float32).reshape(i.size[1], i.size[0], 4)[..., :3].mean(0); bpy.data.images.remove(i); rows.append(a)
out = os.path.join(HERE, '..', 'pipeline', 'look', 'horizon_sky.npz')
np.savez_compressed(out, t=ts.astype(np.float32), az=(-180 + (np.arange(W) + 0.5) * 360 / W).astype(np.float32), rgb=np.array(rows, np.float32), el=np.float32(EL))
print('[langit] saved', out, np.array(rows).shape, flush=True)
