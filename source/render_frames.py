"""Render frame animatic dari cache/animatic.blend. Bisa dilanjutkan: frame yang sudah ada dilewati.

    blender -b cache/animatic.blend --python source/render_frames.py -- [--step 2] [--from 0] [--to 80]
        [--stills 0,13.5,40,78] [--out cache/animatic/frames] [--res 960]
"""
import os, sys, time
import bpy

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = {'step': 2, 'from': 0.0, 'to': 80.0, 'stills': None, 'out': os.path.join(ROOT, 'cache', 'animatic', 'frames'), 'res': None, 'spp': None}
for i, k in enumerate(a):
    if k.startswith('--') and k[2:] in opt and i + 1 < len(a):
        v = a[i + 1]
        opt[k[2:]] = v if k[2:] in ('out', 'stills') else float(v)
scene = bpy.context.scene
sys.path.insert(0, HERE)
from lib import render as _render
print(f'[render] perangkat: {_render.use_gpu(scene) or "CPU"}', flush=True)
if opt['res']:
    scene.render.resolution_x = int(opt['res']); scene.render.resolution_y = int(opt['res'] * 9 / 16)
if opt['spp']:
    scene.cycles.samples = int(opt['spp'])
os.makedirs(opt['out'], exist_ok=True)
if opt['stills']:
    frames = [1 + round(float(s) * 24) for s in opt['stills'].split(',')]
else:
    frames = list(range(1 + round(opt['from'] * 24), 1 + round(opt['to'] * 24) + (1 if opt['to'] >= 80 else 0), int(opt['step'])))
for f in frames:
    p = os.path.join(opt['out'], f'f_{f:04d}.png')
    if os.path.exists(p):
        continue
    t = time.time()
    scene.frame_set(f)
    scene.render.filepath = p + '.tmp.png'
    bpy.ops.render.render(write_still=True)
    os.replace(p + '.tmp.png', p)
    print(f'[render] f{f:04d} t={(f - 1) / 24:6.2f}s {time.time() - t:5.1f} dtk', flush=True)
