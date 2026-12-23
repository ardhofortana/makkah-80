"""Lapisan film proses (breakdown) dari adegan final: model polos (clay), rangka (wire), render mentah (asli).
  blender -b ADEGAN.blend --python making_of/layers.py -- --f 985-1070 --jenis clay --w 3840 --spp 24 --out DIR [--mb 1] [--persist 0] [--pass z,n,ao] [--nama sketsa]
Kamera, waktu, dan geometri sama persis dengan render final; yang diganti hanya bahan (material_override).
Satu jenis per proses: berganti jenis dalam satu proses menghabiskan memori. DIR/NAMA_FFFF.exr ditulis utuh lalu diganti nama;
berkas .ok menandai frame yang sudah diolah making_of/process_layers.py (EXR-nya dihapus), jadi bisa dilanjutkan."""
import os, sys, time, bpy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'source'))
from lib import render as _render
a = sys.argv[sys.argv.index('--') + 1:]; g = lambda k, d=None: a[a.index('--' + k) + 1] if '--' + k in a else d
s = bpy.context.scene; c = s.cycles; out = os.path.abspath(g('out')); os.makedirs(out, exist_ok=True); j = g('jenis', 'clay'); nama = g('nama', j); asli = j == 'asli'
gpu = _render.use_gpu(s); print('[lapis] perangkat', gpu or 'CPU', flush=True)
W = int(g('w', 1920)); s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = W, W * 9 // 16, 100
c.samples = int(g('spp', 32)); c.use_adaptive_sampling = True; c.adaptive_threshold = .01 if asli else .03; c.adaptive_min_samples = min(16, c.samples)
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
if gpu and hasattr(c, 'denoising_use_gpu'): c.denoising_use_gpu = True
if asli: c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 5, 3, 2, 2, 8; c.sample_clamp_indirect = 8; c.use_light_tree = True
else: c.max_bounces = c.diffuse_bounces = 2; c.transparent_max_bounces = 4
s.render.use_motion_blur = g('mb', '0') == '1'; s.render.use_persistent_data = g('persist', '0') == '1'
P = (g('pass') or '').split(','); vl = s.view_layers[0]
for q in ('mist', 'emit', 'cryptomatte_object'):
    if hasattr(vl, 'use_pass_' + q): setattr(vl, 'use_pass_' + q, False)
vl.cycles.denoising_store_passes = False; vl.use_pass_z = 'z' in P; vl.use_pass_normal = 'n' in P; vl.use_pass_ambient_occlusion = 'ao' in P
f = s.render.image_settings
if hasattr(f, 'media_type'): f.media_type = 'MULTI_LAYER_IMAGE'
f.file_format = 'OPEN_EXR_MULTILAYER'; f.color_depth = '32' if 'z' in P else '16'; f.exr_codec = 'ZIP'

def bahan(jenis):
    m = bpy.data.materials.new('lapis_' + jenis); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    o = N.new('ShaderNodeOutputMaterial'); d = N.new('ShaderNodeBsdfDiffuse')
    if jenis == 'clay': d.inputs['Color'].default_value = (.62, .60, .57, 1); L.new(d.outputs[0], o.inputs[0]); return m
    d.inputs['Color'].default_value = (.035, .045, .06, 1); e = N.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (.35, .75, 1, 1)
    e.inputs['Strength'].default_value = 1.2; w = N.new('ShaderNodeWireframe'); w.use_pixel_size = True; w.inputs[0].default_value = float(g('garis', .8 * W / 1920))
    x = N.new('ShaderNodeMixShader'); L.new(w.outputs[0], x.inputs[0]); L.new(d.outputs[0], x.inputs[1]); L.new(e.outputs[0], x.inputs[2]); L.new(x.outputs[0], o.inputs[0]); return m

if j == 'rangka': c.use_denoising = False
if not asli: vl.material_override = bahan(j)
F = []
for r in g('f').split(','): p = [int(x) for x in r.split('-')]; F += range(p[0], p[-1] + 1)
for n in F:
    p = f'{out}/{nama}_{n:04d}.exr'
    if os.path.exists(p) or os.path.exists(p[:-4] + '.ok'): continue
    t0 = time.time(); s.frame_set(n); s.render.filepath = f'{out}/.tmp_{nama}_{n:04d}.exr'; bpy.ops.render.render(write_still=True); os.replace(s.render.filepath, p)
    print(f'[lapis] {nama} f{n} {time.time() - t0:.1f} dtk', flush=True)
print('[lapis] selesai', nama, flush=True)
