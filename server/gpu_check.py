"""Choose the fastest GPU backend Cycles has on this machine, enable its devices, optionally save the preference.
Run:  blender -b --python gpu_check.py -- [--save]
Prints one line:  GPUCHECK {"blender": ..., "backend": "OPTIX" | ... | null, "devices": {...}}"""
import bpy, json, sys

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
p = bpy.context.preferences.addons['cycles'].preferences
refresh = getattr(p, 'refresh_devices', None) or p.get_devices

found, chosen = {}, None
for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
    try:
        p.compute_device_type = kind          # TypeError if this build has no such backend
    except TypeError:
        continue
    refresh()
    names = [d.name for d in p.devices if d.type == kind]
    if names:
        found[kind] = names
        chosen = chosen or kind

if chosen:
    p.compute_device_type = chosen
    refresh()
    for d in p.devices:
        d.use = d.type == chosen               # GPUs only: a CPU in the mix slows OptiX down
else:
    p.compute_device_type = 'NONE'

if '--save' in argv:
    bpy.ops.wm.save_userpref()

print('GPUCHECK ' + json.dumps(dict(blender=bpy.app.version_string, backend=chosen, devices=found)), flush=True)
