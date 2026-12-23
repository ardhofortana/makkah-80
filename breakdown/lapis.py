"""Lapisan film proses (breakdown) dari adegan final: model polos (clay), rangka (wire), kedalaman, normal.
  blender -b ADEGAN.blend --python breakdown/lapis.py -- --t 46.5 --jenis clay,rangka --w 1920 --spp 32 --out DIR
Kamera, waktu, dan geometri sama persis dengan render final; yang diganti hanya bahan (material_override).
clay_FFFF.exr: Combined, Depth, Normal, AO. rangka_FFFF.exr: garis rangka di atas clay gelap."""
import os, sys, time, bpy
a = sys.argv[sys.argv.index('--') + 1:]; g = lambda k, d=None: a[a.index('--' + k) + 1] if '--' + k in a else d
s = bpy.context.scene; c = s.cycles; out = os.path.abspath(g('out')); os.makedirs(out, exist_ok=True)
W = int(g('w', 1920)); s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = W, W * 9 // 16, 100
c.samples = int(g('spp', 32)); c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.use_denoising = False
s.render.use_persistent_data = False; c.max_bounces = 2; c.diffuse_bounces = 2; c.transparent_max_bounces = 4; s.render.use_motion_blur = False
vl = s.view_layers[0]; vl.use_pass_z = vl.use_pass_normal = vl.use_pass_ambient_occlusion = True; vl.cycles.denoising_store_passes = True
f = s.render.image_settings
if hasattr(f, 'media_type'): f.media_type = 'MULTI_LAYER_IMAGE'
f.file_format = 'OPEN_EXR_MULTILAYER'; f.color_depth = '16'; f.exr_codec = 'ZIP'
if g('sembunyi'):
    for n in g('sembunyi').split(','):
        k = bpy.data.collections.get(n)
        if k: k.hide_render = True; print('[lapis] sembunyi', n)

def bahan(jenis):
    m = bpy.data.materials.new('lapis_' + jenis); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    o = N.new('ShaderNodeOutputMaterial'); d = N.new('ShaderNodeBsdfDiffuse')
    if jenis == 'clay': d.inputs['Color'].default_value = (.62, .60, .57, 1); L.new(d.outputs[0], o.inputs[0]); return m
    d.inputs['Color'].default_value = (.035, .045, .06, 1); e = N.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (.35, .75, 1, 1)
    e.inputs['Strength'].default_value = float(g('terang', 1.2)); w = N.new('ShaderNodeWireframe'); w.use_pixel_size = True; w.inputs[0].default_value = float(g('garis', .8))
    x = N.new('ShaderNodeMixShader'); L.new(w.outputs[0], x.inputs[0]); L.new(d.outputs[0], x.inputs[1]); L.new(e.outputs[0], x.inputs[2]); L.new(x.outputs[0], o.inputs[0]); return m

for t in [float(x) for x in g('t').split(',')]:
    F = 1 + round(t * 24)
    for j in g('jenis', 'clay').split(','):
        p = f'{out}/{j}_{F:04d}.exr'
        if os.path.exists(p): continue
        vl.material_override = bahan(j) if j != 'asli' else None
        t0 = time.time(); s.frame_set(F); s.render.filepath = p[:-4] + '_tmp.exr'; bpy.ops.render.render(write_still=True); os.replace(s.render.filepath, p)
        print(f'[lapis] {j} f{F} {time.time() - t0:.0f} dtk', flush=True)
