"""Assemble the 80-second grey-box animatic scene.

    blender -b --python source/build_animatic.py -- [--modules kaaba,kiswah,...] [--out cache/animatic.blend]
        [--detail kaaba,early,...] [--mats final] [--render final]

--detail: modules taken from source/detail/<name>.py (final-quality version) when the file exists; other modules
come from source/greybox/. Modules that exist only in detail (e.g. terrain_detail, physika_fx, city_dust) are assembled too when named in
--modules. city_dust reads events from objects already in the scene, so name it after saudi and city. --mats final: detail materials (lib/mats.py MODE). --render final: final render preset (lib/render.py).

Order: empty the scene -> render -> sky and sun -> camera -> terrain -> modules source/greybox/*.py.
Every module has a build(scene) function and puts its objects in a collection of the same name.
"""
import importlib, math, os, sys, time
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lib import era, sun, camera, render, terrain, geo
from lib.mats import M

ROOT = os.path.dirname(HERE)
ALL_MODULES = ['kaaba', 'kiswah', 'early', 'arcades', 'courtyard', 'hijaz', 'saudi', 'abraj', 'city', 'crowd', 'pigeons']

def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opt = {'modules': ALL_MODULES, 'out': os.path.join(ROOT, 'cache', 'animatic.blend'), 'detail': [], 'mats': 'greybox',
           'render': 'animatic'}
    for i, k in enumerate(a):
        if k == '--modules': opt['modules'] = [m for m in a[i + 1].split(',') if m]
        if k == '--out': opt['out'] = a[i + 1]
        if k == '--detail': opt['detail'] = [m for m in a[i + 1].split(',') if m]
        if k == '--mats': opt['mats'] = a[i + 1]
        if k == '--render': opt['render'] = a[i + 1]
    return opt

def night(t):
    """0 day -> 1 full dusk (lamps on)."""
    x = min(max((t - 72.0) / 6.0, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def world_and_sun(scene):
    w = bpy.data.worlds.new('langit'); scene.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld'); bg = nt.nodes.new('ShaderNodeBackground')
    sky = nt.nodes.new('ShaderNodeTexSky')
    for typ in ('MULTIPLE_SCATTERING', 'NISHITA', 'SINGLE_SCATTERING', 'HOSEK_WILKIE'):
        try:
            sky.sky_type = typ; break
        except TypeError:
            continue
    if hasattr(sky, 'sun_disc'): sky.sun_disc = False
    if hasattr(sky, 'altitude'): sky.altitude = 300.0
    if hasattr(sky, 'air_density'): sky.air_density = 1.4
    if hasattr(sky, 'dust_density'): sky.dust_density = 3.0
    nt.links.new(sky.outputs[0], bg.inputs[0])
    # dusk light: Blender's sky model dims too quickly after sunset. An extra blue dome with a
    # warm horizon towards the sun lights the city at 72-80 s (the visible sky is replaced in compositing,
    # pipeline/look/sky.py).
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    up = nt.nodes.new('ShaderNodeMapRange'); up.inputs['From Min'].default_value = 0.0; up.inputs['From Max'].default_value = 0.5
    up.clamp = True; nt.links.new(sep.outputs['Z'], up.inputs['Value'])
    grad = nt.nodes.new('ShaderNodeMix'); grad.data_type = 'RGBA'; nt.links.new(up.outputs[0], grad.inputs['Factor'])
    grad.inputs['A'].default_value = (0.030, 0.028, 0.034, 1); grad.inputs['B'].default_value = (0.010, 0.016, 0.036, 1)
    sund = nt.nodes.new('ShaderNodeCombineXYZ')                            # horizontal sun direction, keyed every 0.5 s
    flat = nt.nodes.new('ShaderNodeVectorMath'); flat.operation = 'MULTIPLY'; flat.inputs[1].default_value = (1, 1, 0)
    nt.links.new(tc.outputs['Generated'], flat.inputs[0])
    nrm = nt.nodes.new('ShaderNodeVectorMath'); nrm.operation = 'NORMALIZE'; nt.links.new(flat.outputs[0], nrm.inputs[0])
    dot = nt.nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'
    nt.links.new(nrm.outputs[0], dot.inputs[0]); nt.links.new(sund.outputs[0], dot.inputs[1])
    lobe = nt.nodes.new('ShaderNodeMapRange'); lobe.inputs['From Min'].default_value = 0.2; lobe.inputs['From Max'].default_value = 1.0
    lobe.clamp = True; nt.links.new(dot.outputs['Value'], lobe.inputs['Value'])
    low = nt.nodes.new('ShaderNodeMapRange'); low.inputs['From Min'].default_value = 0.25; low.inputs['From Max'].default_value = 0.0
    low.clamp = True; nt.links.new(sep.outputs['Z'], low.inputs['Value'])
    wk = nt.nodes.new('ShaderNodeMath'); wk.operation = 'MULTIPLY'; nt.links.new(lobe.outputs[0], wk.inputs[0]); nt.links.new(low.outputs[0], wk.inputs[1])
    warm = nt.nodes.new('ShaderNodeMix'); warm.data_type = 'RGBA'; warm.blend_type = 'ADD'; nt.links.new(wk.outputs[0], warm.inputs['Factor'])
    nt.links.new(grad.outputs['Result'], warm.inputs['A']); warm.inputs['B'].default_value = (0.070, 0.028, 0.008, 1)
    bg2 = nt.nodes.new('ShaderNodeBackground'); nt.links.new(warm.outputs['Result'], bg2.inputs[0])
    add = nt.nodes.new('ShaderNodeAddShader'); nt.links.new(bg.outputs[0], add.inputs[0]); nt.links.new(bg2.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs[0])
    ld = bpy.data.lights.new('matahari', 'SUN'); ld.angle = math.radians(0.6)
    lo = bpy.data.objects.new('matahari', ld); scene.collection.objects.link(lo)
    for k in range(0, int(era.DURATION * 2) + 1):
        t = k / 2.0
        e, a = sun.sun_at(t); d = Vector(sun.direction(t))
        lo.rotation_mode = 'QUATERNION'
        lo.rotation_quaternion = d.to_track_quat('Z', 'Y'); lo.keyframe_insert('rotation_quaternion', frame=era.frame(t))
        ld.energy, ld.color = sun.light(e)                       # colour temperature and air mass (lib/sun.py)
        ld.keyframe_insert('energy', frame=era.frame(t)); ld.keyframe_insert('color', frame=era.frame(t))
        if hasattr(sky, 'sun_elevation'):
            sky.sun_elevation = math.radians(max(e, -6.0)); sky.keyframe_insert('sun_elevation', frame=era.frame(t))
            sky.sun_rotation = math.radians(a); sky.keyframe_insert('sun_rotation', frame=era.frame(t))
        bg.inputs[1].default_value = 0.28; bg.inputs[1].keyframe_insert('default_value', frame=era.frame(t))
        dusk = min(max((6.0 - e) / 7.0, 0.0), 1.0)                 # 0 above 6°, 1 from -1° downwards
        bg2.inputs[1].default_value = dusk * dusk * (3 - 2 * dusk); bg2.inputs[1].keyframe_insert('default_value', frame=era.frame(t))
        sund.inputs[0].default_value = math.sin(math.radians(a)); sund.inputs[1].default_value = math.cos(math.radians(a))
        sund.inputs[0].keyframe_insert('default_value', frame=era.frame(t)); sund.inputs[1].keyframe_insert('default_value', frame=era.frame(t))
        scene.view_settings.exposure = 0.0 + 2.0 * night(t); scene.view_settings.keyframe_insert('exposure', frame=era.frame(t))
    return lo

def camera_rig(scene):
    cd = bpy.data.cameras.new('kamera'); cd.sensor_width = 36.0; cd.sensor_fit = 'HORIZONTAL'
    cd.clip_start = 0.3; cd.clip_end = 30000
    cam = bpy.data.objects.new('kamera', cd); scene.collection.objects.link(cam); scene.camera = cam
    tgt = bpy.data.objects.new('bidik', None); scene.collection.objects.link(tgt)
    c = cam.constraints.new('TRACK_TO'); c.target = tgt; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
    for f in range(1, era.FRAME_END + 1):
        t = (f - 1) / era.FPS
        pos, aim, lens = camera.at(t)
        cam.location = pos; cam.keyframe_insert('location', frame=f)
        tgt.location = aim; tgt.keyframe_insert('location', frame=f)
        cd.lens = lens; cd.keyframe_insert('lens', frame=f)
    return cam

def terrain_objs(scene):
    c = geo.coll('terrain')
    terrain.build_mesh('medan_dekat', 3000, 10, mat=M('rock'), collection=c)
    terrain.build_mesh('medan_jauh', 9000, 40, hole=2960, mat=M('rock'), collection=c)
    terrain.grid()
    for name, t_out, dur in (('bulbul', 63.0, 2.0), ('omar', 66.0, 3.5)):
        ob = terrain.cap_mesh('bukit_' + name, name, mat=M('rock'), collection=c)
        if ob:
            era.span(ob, t_out=t_out, mode_out='drop', dur_out=dur, height=70.0)
    # courtyard floor: sand until the 16th century, then marble (the arcades/saudi modules add their own floors)
    sand = geo.cylinder('lantai_pasir', 160, 0.05, (0, 0, -0.04), seg=48, mat=M('sand'), collection=c)
    era.span(sand, t_out=55.0, mode_out='pop')
    marble = geo.cylinder('lantai_marmer', 160, 0.06, (0, 0, -0.04), seg=48, mat=M('marble'), collection=c)
    era.span(marble, t_in=55.0, mode_in='pop')

def load_module(name, detail):
    """The detail module if requested and its file exists, otherwise the grey-box."""
    if name in detail and os.path.exists(os.path.join(HERE, 'detail', name + '.py')):
        return importlib.import_module('detail.' + name), 'detail'
    return importlib.import_module('greybox.' + name), 'greybox'

def main():
    o = args(); t0 = time.time()
    import lib.mats
    lib.mats.MODE = o['mats']
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, era.FRAME_END
    render.setup(scene, o['render'])
    world_and_sun(scene); camera_rig(scene); terrain_objs(scene)
    print(f'[build] base ready {time.time() - t0:.0f} s', flush=True)
    for name in o['modules']:
        t1 = time.time()
        try:
            mod, kind = load_module(name, o['detail'])
        except ModuleNotFoundError as e:
            print(f'[build] module {name} does not exist yet ({e})', flush=True); continue
        mod.build(scene)
        cname = getattr(mod, 'NAME', name)
        n = len(bpy.data.collections[cname].all_objects) if cname in bpy.data.collections else 0
        print(f'[build] {name} ({kind}): {n} objects, {time.time() - t1:.0f} s', flush=True)
    os.makedirs(os.path.dirname(o['out']), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=o['out'], compress=True)
    print(f'[build] saved {o["out"]} in {time.time() - t0:.0f} s', flush=True)

if __name__ == '__main__':
    main()
