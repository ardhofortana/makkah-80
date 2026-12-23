"""Shared tools of the look chain: read/write EXR, OIDN, and the look parameters per film second.

The EXR reader and the OIDN caller are adapted from cinematic-city-blender (source/pipeline/common.py, MIT licence,
(c) 2026 the Cinematic City Blender contributors).
"""
import ctypes, glob, json, math, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOOK_JSON = os.path.join(ROOT, 'pipeline', 'look', 'look.json')

import OpenImageIO as oiio          # pip install OpenImageIO (server venv: setup.sh installs it)

def read_exr(path, want=None):
    """-> dict channel name -> float32 [h, w]; all subimages. want: list of name fragments."""
    i = oiio.ImageInput.open(path)
    if not i: raise IOError(path + ': ' + oiio.geterror())
    out = {}; s = 0
    while i.seek_subimage(s, 0):
        sp = i.spec(); a = i.read_image(s, 0, 0, sp.nchannels, oiio.FLOAT)
        for k, n in enumerate(sp.channelnames):
            full = n if '.' in n and not sp.getattribute('name') else f"{sp.getattribute('name') or ''}.{n}"
            if want is None or any(w in full for w in want): out[full] = a[..., k].copy()
        s += 1
    i.close(); return out

def chan(ch, layer, comps=None):
    """Get the channels of one pass, e.g. chan(ch, 'Combined') -> [h, w, 3]; chan(ch, 'Mist') -> [h, w, 1].
    The components are chosen automatically: RGB, XYZ, or Z."""
    keys = {k.split('.')[-1]: k for k in ch if k.split('.')[-2:-1] == [layer]}
    if not keys: raise KeyError(layer)
    comps = comps or next(c for c in ('RGB', 'XYZ', 'Z') if all(x in keys for x in c))
    return np.stack([ch[keys[c]] for c in comps], -1)

def save_png(path, a, bits=16):
    h, w = a.shape[:2]
    b = (np.clip(a, 0, 1) * 65535 + .5).astype(np.uint16) if bits == 16 else (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)
    sp = oiio.ImageSpec(w, h, 3, oiio.UINT16 if bits == 16 else oiio.UINT8); sp.attribute('png:compressionLevel', 3)
    o = oiio.ImageOutput.create(path); t = path + '.tmp.png'; o.open(t, sp); o.write_image(b); o.close(); os.replace(t, path)

def _oidn_lib():
    c = [os.environ.get('OIDN_LIB')]
    b = os.environ.get('BLENDER') or ''
    roots = [os.path.dirname(os.path.realpath(b))] if b else []
    roots += sorted(glob.glob('/opt/blender-*'))
    for r in roots:
        c += sorted(glob.glob(os.path.join(r, 'lib', 'libOpenImageDenoise.so*')))
    for p in c:
        if p and os.path.exists(p): return ctypes.CDLL(p)
    raise SystemExit('libOpenImageDenoise not found; set OIDN_LIB or BLENDER')

class OIDN:
    """CPU denoise with albedo and normal that are cleaned too (cleanAux)."""
    def __init__(s):
        L = s.L = _oidn_lib(); vp = ctypes.c_void_p
        L.oidnNewDevice.restype = vp; L.oidnNewFilter.restype = vp; L.oidnNewFilter.argtypes = [vp, ctypes.c_char_p]; L.oidnCommitDevice.argtypes = [vp]
        L.oidnSetSharedFilterImage.argtypes = [vp, ctypes.c_char_p, vp, ctypes.c_int] + [ctypes.c_size_t] * 5
        L.oidnSetFilterBool.argtypes = [vp, ctypes.c_char_p, ctypes.c_bool]; L.oidnSetFilterInt.argtypes = [vp, ctypes.c_char_p, ctypes.c_int]
        for f in ('oidnCommitFilter', 'oidnExecuteFilter', 'oidnReleaseFilter'): getattr(L, f).argtypes = [vp]
        L.oidnGetDeviceError.argtypes = [vp, ctypes.POINTER(ctypes.c_char_p)]
        s.d = L.oidnNewDevice(1); L.oidnCommitDevice(s.d); s.err()
    def err(s):
        e = ctypes.c_char_p()
        if s.L.oidnGetDeviceError(s.d, ctypes.byref(e)): raise RuntimeError(e.value)
    def _run(s, imgs, out, hdr, clean):
        L = s.L; f = L.oidnNewFilter(s.d, b'RT'); h, w = out.shape[:2]; keep = []
        for n, a in imgs:
            a = np.ascontiguousarray(a, np.float32); keep.append(a); L.oidnSetSharedFilterImage(f, n, a.ctypes.data, 3, w, h, 0, 0, 0)
        L.oidnSetSharedFilterImage(f, b'output', out.ctypes.data, 3, w, h, 0, 0, 0)
        L.oidnSetFilterBool(f, b'hdr', hdr); L.oidnSetFilterBool(f, b'cleanAux', clean); L.oidnSetFilterInt(f, b'quality', 6)
        L.oidnCommitFilter(f); L.oidnExecuteFilter(f); s.err(); L.oidnReleaseFilter(f); return out
    def beauty(s, c, alb, nrm):
        h, w = c.shape[:2]
        a = s._run([(b'albedo', alb)], np.empty((h, w, 3), np.float32), False, False)
        n = s._run([(b'normal', nrm)], np.empty((h, w, 3), np.float32), False, False)
        return s._run([(b'color', c), (b'albedo', a), (b'normal', n)], np.empty((h, w, 3), np.float32), True, True)

LOG_KEYS = ('exposure', 'dens', 'glow', 'city')      # interpolated in log (multiplicative changes feel even)

def look(section, t, path=LOOK_JSON):
    """Parameters of one section of look.json at second t. A section holds a list of keys {"t": seconds, ...}; numbers and lists
    of numbers are interpolated linearly between keys (LOG_KEYS in log), other values are taken from the previous key.
    A key may hold only the parameters that change."""
    raw = sorted(json.load(open(path))[section], key=lambda k: k['t'])
    keys, prev = [], {}
    for k in raw:                                    # a key may hold only what changes; the rest comes from the previous key
        prev = dict(prev, **k); keys.append(prev)
    if t <= keys[0]['t']: return dict(keys[0])
    if t >= keys[-1]['t']: return dict(keys[-1])
    for a, b in zip(keys, keys[1:]):
        if a['t'] <= t <= b['t']: break
    u = (t - a['t']) / (b['t'] - a['t']); r = {}
    for k in set(a) | set(b):
        va, vb = a.get(k, b.get(k)), b.get(k, a.get(k))
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            r[k] = math.exp(math.log(va) + (math.log(vb) - math.log(va)) * u) if k in LOG_KEYS and va > 0 and vb > 0 else va + (vb - va) * u
        elif isinstance(va, list) and isinstance(vb, list) and len(va) == len(vb): r[k] = [x + (y - x) * u for x, y in zip(va, vb)]
        else: r[k] = va
    return r

def rays(cam, w, h):
    """World ray direction per pixel [h, w, 3] (36 mm horizontal sensor)."""
    M = np.array(cam['matrix'], np.float64); f = cam['lens'] / cam['sensor']
    x = ((np.arange(w) + .5) / w - .5) / f; y = (.5 - (np.arange(h) + .5) / h) / f * h / w
    d = np.stack([np.broadcast_to(x, (h, w)), np.broadcast_to(y[:, None], (h, w)), np.full((h, w), -1.0)], -1)
    d = d / np.linalg.norm(d, axis=-1, keepdims=True)
    return (d @ M[:3, :3].T).astype(np.float32)
