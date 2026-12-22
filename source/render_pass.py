"""Pass render untuk rantai tampilan (tahap 3 ke atas): beauty EXR dan peta bayangan matahari.

    blender -b cache/animatic.blend --python source/render_pass.py -- beauty --times 7.5,46.5 [--w 1920] [--spp 64] --out DIR
    blender -b cache/animatic.blend --python source/render_pass.py -- sunmap --times 7.5,46.5 [--w 4096] [--step N] --out DIR

beauty_FFFF.exr: Combined, Denoising Albedo/Normal, Depth, Mist (jarak sinar, 0-20 km), Emit (lampu, untuk haze kota).
cam_FFFF.json: matriks kamera, lensa, ukuran gambar, arah dan tinggi matahari, detik film; cukup untuk komposit tanpa Blender.
sunmap_FFFF.exr + .json: kedalaman dari arah matahari (kamera ortografis), untuk berkas cahaya di haze. Teknik dari
cinematic-city-blender (render_pass.py, MIT). Dilewati bila matahari di bawah 0,5°.
Frame yang sudah ada dilewati, jadi bisa dilanjutkan.
"""
import json, math, os, sys, time
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lib import sun as sunlib, camera as camlib

a = sys.argv[sys.argv.index('--') + 1:]
kind = a[0]
g = lambda k, d=None: a[a.index('--' + k) + 1] if '--' + k in a else d
W = int(g('w', 4096 if kind == 'sunmap' else 1920)); spp = int(g('spp', 64))
out = os.path.abspath(g('out', os.path.join(os.path.dirname(HERE), 'cache', 'look'))); os.makedirs(out, exist_ok=True)
times = [float(x) for x in g('times', '7.5').split(',')]
MIST = 20000.0
MOVING = ('crowd', 'pigeons', 'debu_kota')

s = bpy.context.scene
c = s.cycles
from lib import render as _render
print(f'[pass] perangkat: {_render.use_gpu(s) or "CPU"}', flush=True)

def exr(depth='32'):
    f = s.render.image_settings
    if hasattr(f, 'media_type'): f.media_type = 'MULTI_LAYER_IMAGE'
    f.file_format = 'OPEN_EXR_MULTILAYER'; f.color_depth = depth; f.exr_codec = 'ZIP'

def frame_of(t):
    return 1 + round(t * 24)

def cam_info(t, f):
    cam = s.camera
    e, az = sunlib.sun_at(t)
    return dict(t=t, frame=f, matrix=[list(r) for r in cam.matrix_world], lens=cam.data.lens, sensor=cam.data.sensor_width,
                w=s.render.resolution_x, h=s.render.resolution_y, sun_dir=list(sunlib.direction(t)), sun_alt=e, sun_az=az,
                clip_end=cam.data.clip_end, mist=MIST, sun_energy=_sun_light().data.energy, sun_color=list(_sun_light().data.color))

def _sun_light():
    return next(o for o in s.objects if o.type == 'LIGHT' and o.data.type == 'SUN')

if kind == 'beauty':
    s.render.resolution_x, s.render.resolution_y = W, round(W * 9 / 16)
    s.render.resolution_percentage = 100
    c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = float(g('noise', 0.01)); c.adaptive_min_samples = min(16, spp)
    c.use_denoising = False                        # OIDN di komposit, dengan albedo dan normal
    # LANGKAH_DEBU=3: langkah ray-marching debu 3x lebih panjang. Dtk 53,5 dan 61 di 4K: 66 -> 47 dtk/frame, selisih rata-rata
    # 0,15/255; bersama 80 sampel 34 dtk/frame, selisih 0,7/255 (tidak terlihat).
    if os.environ.get('LANGKAH_DEBU'): c.volume_step_rate = float(os.environ['LANGKAH_DEBU'])
    c.max_bounces = 5; c.diffuse_bounces = 3; c.glossy_bounces = 2; c.transmission_bounces = 2; c.transparent_max_bounces = 8
    c.sample_clamp_indirect = 8; c.use_light_tree = True
    vl = s.view_layers[0]
    vl.use_pass_z = True; vl.use_pass_mist = True; vl.use_pass_emit = True; vl.cycles.denoising_store_passes = True
    m = s.world.mist_settings; m.start = 0; m.depth = MIST; m.falloff = 'LINEAR'
    exr('32')
    # Runtuhan physika: ±12.000 kepingan dan volume debu yang muncul lewat hide_render berkunci, dengan motion blur.
    # Kombinasi Persistent Data + motion blur + objek beranimasi punya riwayat bug Cycles, juga di OptiX (#95475,
    # #99281), dan render GPU tidak bisa diuji di mesin pengembangan. Jaga-jaga: di jendela runtuhan (±100 frame)
    # setiap frame disinkron ulang penuh (Persistent Data mati). PERSIST=1 memaksa nyala, PERSIST=0 mati di semua frame.
    # Volume debu_kota (dtk 19,5-71) tidak masuk jendela ini: di CPU volumenya berganti benar tiap frame dengan Persistent
    # Data nyala (sama dengan PERSIST=0, dtk 53-54). Di GPU belum diuji.
    def _pfx_window():
        col = bpy.data.collections.get('physika_fx')
        if col is None: return None
        fr = []
        for ob in col.all_objects:
            ad = ob.animation_data
            if ad and ad.action:
                for fc in getattr(ad.action, 'fcurves', None) or [fc for ly in ad.action.layers for st in ly.strips
                                                                   for cb in st.channelbags for fc in cb.fcurves]:
                    if fc.data_path == 'hide_render':      # hanya frame tempat visibilitas berganti
                        kp = list(fc.keyframe_points)
                        fr += [b.co.x for a_, b in zip(kp, kp[1:]) if a_.co.y != b.co.y]
        for ob in s.objects:
            if 'pfx_swap_frame' in ob: fr.append(float(ob['pfx_swap_frame']))
        return (math.floor(min(fr)) - 2, math.ceil(max(fr)) + 2) if fr else None
    persist_env = os.environ.get('PERSIST', '').strip()
    win = _pfx_window()
    if win: print(f'[pass] jendela physika f{win[0]}-f{win[1]}: Persistent Data mati di sana', flush=True)
    for t in times:
        f = frame_of(t); p = f'{out}/beauty_{f:04d}.exr'
        if os.path.exists(p): continue
        want = persist_env == '1' or (persist_env != '0' and not (win and win[0] <= f <= win[1]))
        if s.render.use_persistent_data != want: s.render.use_persistent_data = want
        t0 = time.time(); s.frame_set(f)
        s.render.filepath = f'{out}/.tmp_{f:04d}.exr'; bpy.ops.render.render(write_still=True); os.replace(s.render.filepath, p)
        json.dump(cam_info(t, f), open(f'{out}/cam_{f:04d}.json', 'w'), indent=1)
        print(f'[pass] beauty f{f:04d} t={t:.2f} {time.time() - t0:.0f} dtk', flush=True)

elif kind == 'sunmap':
    def _find(lc, name):
        if lc.collection.name == name: return lc
        for ch in lc.children:
            r = _find(ch, name)
            if r: return r
    for name in MOVING:                             # hanya penghalang diam
        lc = _find(s.view_layers[0].layer_collection, name)
        if lc: lc.exclude = True
    cd = bpy.data.cameras.new('sunmap'); co = bpy.data.objects.new('sunmap', cd); s.collection.objects.link(co)
    cd.type = 'ORTHO'; cd.clip_start = 1.0; cd.clip_end = 20000.0
    s.render.resolution_x = s.render.resolution_y = W; s.render.resolution_percentage = 100
    c.samples = 1; c.use_adaptive_sampling = False; c.max_bounces = 0; c.use_denoising = False; c.pixel_filter_type = 'BOX'
    s.view_layers[0].use_pass_z = True
    exr('32')
    main_cam = s.camera
    step = max(1, int(g('step', 1)))                # --step N: hanya tiap N frame (dan frame terakhir); komposit mencampur
    if step > 1:                                    # dua peta yang mengapit (pipeline/look/atmos.py sun_for)
        times = [t for i, t in enumerate(times) if i % step == 0 or i == len(times) - 1]
        print(f'[pass] sunmap tiap {step} frame: {len(times)} peta', flush=True)
    for t in times:
        f = frame_of(t); p = f'{out}/sunmap_{f:04d}.exr'
        if os.path.exists(p) or os.path.exists(p[:-4] + '.json'): continue
        e, az = sunlib.sun_at(t)
        if e < 0.5:
            json.dump(dict(none=True, t=t), open(p[:-4] + '.json', 'w')); continue
        s.camera = main_cam; s.frame_set(f)
        pos, aim, lens = camlib.at(t)
        cp, tp = Vector(pos), Vector(aim)
        reach = (tp - cp).length
        size = min(max(2.2 * reach, 500.0), 7000.0)            # sisi kotak yang diliput, m
        ctr = cp.lerp(tp, 0.65); ctr.z = max(ctr.z * 0.3, 0.0)
        d = Vector(sunlib.direction(t)).normalized()          # menuju matahari
        cd.ortho_scale = size
        co.rotation_mode = 'QUATERNION'; co.rotation_quaternion = d.to_track_quat('Z', 'Y')
        co.location = ctr + d * 8000.0
        s.camera = co; bpy.context.view_layer.update()
        s.render.filepath = f'{out}/.tmp_s{f:04d}.exr'; bpy.ops.render.render(write_still=True); os.replace(s.render.filepath, p)
        json.dump(dict(mat=[list(r) for r in co.matrix_world], scale=size, res=W, t=t), open(p[:-4] + '.json', 'w'))
        print(f'[pass] sunmap f{f:04d} t={t:.2f} sisi {size:.0f} m', flush=True)
    s.camera = main_cam
print('[pass] selesai', flush=True)
