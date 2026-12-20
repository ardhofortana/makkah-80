"""Waktu film dan mesin era untuk kotak abu-abu.

Setiap objek menyimpan properti `t_in` / `t_out` (detik film) dan dianimasikan dengan kunci:
    grow : skala Z 0 -> 1 mulai t_in selama `dur_in` (asal objek harus di dasar)
    rise : naik dari bawah tanah (lokasi Z -tinggi -> 0)
    pop  : hanya muncul/hilang
dan saat keluar:
    sink : skala Z 1 -> 0 mulai t_out selama `dur_out`
    drop : turun ke bawah tanah
    pop  : hilang
"""
import bpy

FPS = 24
DURATION = 80.0
FRAME_END = int(DURATION * FPS)          # 1920; frame 1 = detik 0

def frame(t):
    return 1 + round(t * FPS)

def _key(obj, path, idx, t, val, interp='BEZIER'):
    if idx is None:
        setattr(obj, path, val); obj.keyframe_insert(path, frame=frame(t))
    else:
        getattr(obj, path)[idx] = val; obj.keyframe_insert(path, index=idx, frame=frame(t))
    fc = None
    ad = obj.animation_data
    if ad and ad.action:
        for c in _fcurves(ad.action):
            if c.data_path == path and (idx is None or c.array_index == idx):
                fc = c
    if fc:
        for kp in fc.keyframe_points:
            if abs(kp.co[0] - frame(t)) < 0.5:
                kp.interpolation = interp

def _fcurves(action):
    if hasattr(action, 'fcurves') and action.fcurves is not None:
        try:
            return list(action.fcurves)
        except Exception:
            pass
    out = []   # Blender 5 layered actions
    for layer in getattr(action, 'layers', []):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', []):
                out += list(bag.fcurves)
    return out

def span(obj, t_in=None, t_out=None, mode_in='grow', mode_out='sink', dur_in=1.0, dur_out=1.0, height=None):
    """Pasang masa hidup objek. t_in None = sudah ada sejak awal; t_out None = ada sampai akhir."""
    obj['t_in'] = -1.0 if t_in is None else float(t_in)
    obj['t_out'] = 999.0 if t_out is None else float(t_out)
    h = height if height is not None else max(obj.dimensions.z, 1.0)
    z0 = obj.location.z
    if t_in is not None and t_in > 0:
        _key(obj, 'hide_render', None, t_in - 1 / FPS, True, 'CONSTANT')
        _key(obj, 'hide_render', None, t_in, False, 'CONSTANT')
        if mode_in == 'grow':
            _key(obj, 'scale', 2, t_in, 0.001); _key(obj, 'scale', 2, t_in + dur_in, 1.0)
        elif mode_in == 'rise':
            _key(obj, 'location', 2, t_in, z0 - h); _key(obj, 'location', 2, t_in + dur_in, z0)
    if t_out is not None:
        if mode_out == 'sink':
            _key(obj, 'scale', 2, t_out, 1.0); _key(obj, 'scale', 2, t_out + dur_out, 0.001)
        elif mode_out == 'drop':
            _key(obj, 'location', 2, t_out, z0); _key(obj, 'location', 2, t_out + dur_out, z0 - h * 1.05)
        end = t_out + (dur_out if mode_out != 'pop' else 0)
        _key(obj, 'hide_render', None, end - 1 / FPS, False, 'CONSTANT')
        _key(obj, 'hide_render', None, end, True, 'CONSTANT')
    return obj

def visible(obj, t):
    return obj.get('t_in', -1) <= t < obj.get('t_out', 999)
