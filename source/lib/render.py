"""Pengaturan render. Animatic: Cycles CPU, 960 x 540, sampel rendah + denoise."""
import bpy

def setup(scene, preset='animatic'):
    r = scene.render
    r.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    if preset == 'animatic':
        r.resolution_x, r.resolution_y = 960, 540
        scene.cycles.samples = 12
        scene.cycles.max_bounces = 3
        scene.cycles.diffuse_bounces = 2
        scene.cycles.glossy_bounces = 1
        scene.cycles.transmission_bounces = 1
        scene.cycles.volume_bounces = 0
    else:   # final 4K (tahap 7)
        r.resolution_x, r.resolution_y = 3840, 2160
        scene.cycles.samples = 128
    r.resolution_percentage = 100
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except TypeError:
        pass
    scene.cycles.use_adaptive_sampling = True
    r.fps = 24
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    try:
        scene.view_settings.view_transform = 'AgX'
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    r.use_persistent_data = True
