"""Render settings.

animatic: Cycles CPU, 960 x 540, low samples + denoise.
final:    4K 16:9 (3840 x 2160), GPU if available (OptiX > CUDA > HIP > ONEAPI > METAL, like server/gpu_check.py),
          adaptive sampling, light tree, half-shutter motion blur. Denoising is done in compositing (pipeline/look) with albedo and
          normal, so Cycles denoising is turned off for the beauty pass (source/render_pass.py sets that itself).
"""
import bpy

GPU_ORDER = ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL')


def use_gpu(scene):
    """Pick the best GPU backend; return its name, or None (stay on CPU)."""
    try:
        p = bpy.context.preferences.addons['cycles'].preferences
    except KeyError:
        return None
    refresh = getattr(p, 'refresh_devices', None) or p.get_devices
    for kind in GPU_ORDER:
        try:
            p.compute_device_type = kind
        except TypeError:
            continue
        refresh()
        gpus = [d for d in p.devices if d.type == kind]
        if gpus:
            for d in p.devices:
                d.use = d.type == kind
            scene.cycles.device = 'GPU'
            return kind
    p.compute_device_type = 'NONE'
    scene.cycles.device = 'CPU'
    return None


def setup(scene, preset='animatic'):
    r = scene.render
    r.engine = 'CYCLES'
    c = scene.cycles
    c.device = 'CPU'
    if preset == 'animatic':
        r.resolution_x, r.resolution_y = 960, 540
        c.samples = 12
        c.max_bounces = 3
        c.diffuse_bounces = 2
        c.glossy_bounces = 1
        c.transmission_bounces = 1
        c.volume_bounces = 0
        c.use_denoising = True
    else:   # final 4K
        r.resolution_x, r.resolution_y = 3840, 2160
        c.samples = 256
        c.adaptive_threshold = 0.01
        c.adaptive_min_samples = 32
        c.max_bounces = 6
        c.diffuse_bounces = 3
        c.glossy_bounces = 3
        c.transmission_bounces = 4
        c.transparent_max_bounces = 16
        c.volume_bounces = 1
        c.sample_clamp_indirect = 8.0
        c.use_light_tree = True
        r.use_motion_blur = True
        r.motion_blur_shutter = 0.5
        c.use_denoising = True
        use_gpu(scene)
    r.resolution_percentage = 100
    try:
        c.denoiser = 'OPENIMAGEDENOISE'
    except TypeError:
        pass
    c.use_adaptive_sampling = True
    r.fps = 24
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    r.use_persistent_data = True
