"""Volumetric haze: single scattering ray-marched on a camera froxel grid, with a real sun shadow map,
so that light shafts and hill shadows enter the haze.

Adapted from cinematic-city-blender (source/pipeline/atmos.py, MIT licence). Changes for Makkah:
- exponential depth slices from 1.5 m to 15 km (that city was only 105-480 m), because this film moves from the
  feet of the crowd to a 9 km valley;
- density thinning with height above the mataf floor, with a valley layer; large-scale noise shifted by the wind;
- normalised Henyey-Greenstein phase (dust: strong forward scattering), sun energy equal to the scene lamp;
- sky light for the haze depends on the ray azimuth: warm towards the sun at dusk (sky.horizon_tint).
All colours are linear.
"""
import json, os
import numpy as np
from scipy import ndimage as ni
from common import read_exr
import sky as skylib

class Sun:
    """Depth map from the sun direction. lit(P) = 1 if point P is lit by the sun."""
    def __init__(s, path_noext):
        j = json.load(open(path_noext + '.json'))
        s.none = j.get('none', False)
        if s.none: return
        s.m = np.linalg.inv(np.array(j['mat'])); s.sc, s.res = j['scale'], j['res']
        z = read_exr(path_noext + '.exr', ['Depth', '.Z', 'Z'])
        s.z = list(z.values())[0]; s.z = np.where(s.z > 1e8, 1e6, s.z).astype(np.float32)
    def lit(s, P, bias=1.0):
        if s.none: return np.zeros(P.shape[:-1], np.float32)
        q = P @ s.m[:3, :3].T + s.m[:3, 3]
        u = ((q[..., 0] / s.sc + .5) * s.res).astype(np.int32); v = ((.5 - q[..., 1] / s.sc) * s.res).astype(np.int32)
        ok = (u >= 0) & (v >= 0) & (u < s.res) & (v < s.res)
        z = np.full(u.shape, 1e6, np.float32); z[ok] = s.z[v[ok], u[ok]]
        return (-q[..., 2] < z + bias).astype(np.float32)

class SunMix:
    """Two sun maps around a frame (render_pass.py sunmap --step N): lit() is blended by distance in time,
    so light shafts in the haze move smoothly without computing a map for every frame."""
    def __init__(s, a, b, w):
        s.a, s.b, s.w = a, b, w; s.none = a.none and b.none
    def lit(s, P, bias=1.0):
        return s.a.lit(P, bias) * (1 - s.w) + s.b.lit(P, bias) * s.w

def sun_for(d, f, gap=24):
    """Sun map for frame f in folder d: the frame's own map, a blend of the two maps around it (each
    within <= gap frames), the single nearest map at the end of a range, or None if there is none."""
    if os.path.exists(f'{d}/sunmap_{f:04d}.json'): return Sun(f'{d}/sunmap_{f:04d}')
    lo = next((k for k in range(f - 1, f - gap - 1, -1) if os.path.exists(f'{d}/sunmap_{k:04d}.json')), None)
    hi = next((k for k in range(f + 1, f + gap + 1) if os.path.exists(f'{d}/sunmap_{k:04d}.json')), None)
    if lo is None and hi is None: return None
    if lo is None or hi is None: return Sun(f'{d}/sunmap_{(hi if lo is None else lo):04d}')
    return SunMix(Sun(f'{d}/sunmap_{lo:04d}'), Sun(f'{d}/sunmap_{hi:04d}'), (f - lo) / (hi - lo))

_N = None
def noise3(n=64, seed=5):
    global _N
    if _N is None:
        r = np.random.default_rng(seed); a = np.zeros((n,) * 3, np.float32)
        for o, w in ((8, 1.), (4, .55), (2, .3), (1, .12)):
            b = ni.gaussian_filter(r.normal(size=(n,) * 3).astype(np.float32), o * .8, mode='wrap'); a += w * b / b.std()
        _N = a / a.std()
    return _N

def hg(cos, g):
    return (1 - g * g) / (4 * np.pi * np.power(1 + g * g - 2 * g * cos, 1.5))

def sun_radiance(sun_alt):
    """Energy and colour of the scene sun lamp (same as build_animatic.world_and_sun)."""
    day = min(max((sun_alt + 1.0) / 6.0, 0.0), 1.0)
    warm = min(max((sun_alt - 2.0) / 18.0, 0.0), 1.0)
    return 4.0 * day * np.array([1.0, 0.62 + 0.33 * warm, 0.38 + 0.52 * warm], np.float32)

def froxels(cam, sun, p, skyp, W, H, D=80):
    """-> (I [D+1, H, W, 3] cumulative in-scattered light, T [D+1, H, W] cumulative transmittance, slice boundaries e[D+1])."""
    from common import rays
    near, far = p['near'], p['far']
    e = near * (far / near) ** (np.arange(D + 1) / D)
    d = rays(cam, W, H); c = np.array(cam['matrix'], np.float64)[:3, 3].astype(np.float32)
    sdir = np.array(cam['sun_dir'], np.float32); sdir /= np.linalg.norm(sdir)
    cos = d @ sdir
    ph = p['mie'] * hg(cos, p['g']) + (1 - p['mie']) / (4 * np.pi)
    Esun = (np.array(cam['sun_color'], np.float32) * cam['sun_energy'] if 'sun_energy' in cam else sun_radiance(cam['sun_alt'])) * p.get('sun_gain', 1.0)
    Lsky = np.array(p['sky'], np.float32) + skylib.horizon_tint(d, cam['sun_alt'], cam['sun_az'], skyp)     # [H, W, 3]
    N = noise3(); jit = np.random.default_rng(1).random((3, H, W)).astype(np.float32)
    wind = np.array(p.get('wind', [1.2, -0.6, 0.0]), np.float32) * cam['t']
    cell = np.array(p.get('cell', [90.0, 90.0, 40.0]), np.float32)
    I = np.zeros((D + 1, H, W, 3), np.float32); T = np.ones((D + 1, H, W), np.float32)
    acc_I = np.zeros((H, W, 3), np.float32); acc_T = np.ones((H, W), np.float32)
    S = np.zeros((D, H, W), np.float32); rho = np.zeros((D, H, W), np.float32)
    for k in range(D):
        dz = e[k + 1] - e[k]
        if sun is not None and not sun.none and Esun.max() > 0:
            for j in range(3):
                S[k] += sun.lit(c + d * (e[k] + dz * (j + jit[j]) / 3)[..., None]) / 3
        Q = c + d * ((e[k] + e[k + 1]) / 2)
        z = Q[..., 2]
        r = p['floor'] + (1 - p['floor']) * np.exp(-np.maximum(z - p['h0'], 0) / p['hs'])
        q = (Q + wind) / cell
        n = ni.map_coordinates(N, [q[..., i].ravel() % 64 for i in range(3)], order=1, mode='grid-wrap').reshape(H, W)
        rho[k] = p['dens'] * r * np.clip(1 + p['noise'] * n, .2, 3)
    if sun is not None and not sun.none:
        S = ni.gaussian_filter(S, (0.8, 1.2, 1.2))
    for k in range(D):
        dz = e[k + 1] - e[k]
        a = 1 - np.exp(-rho[k] * dz)                                  # fraction of light scattered by this slice
        src = (S[k] * ph)[..., None] * Esun + Lsky
        acc_I = acc_I + src * (a * acc_T)[..., None]
        acc_T = acc_T * (1 - a)
        I[k + 1] = acc_I; T[k + 1] = acc_T
    I = ni.gaussian_filter(I, (0, 1.0, 1.0, 0), mode='nearest'); T = ni.gaussian_filter(T, (0, 1.0, 1.0), mode='nearest')
    return I, T, e

def apply(img, dist, cam, sun, p, skyp, sky_mask=None):
    """img [h, w, 3] linear, dist ray distance [h, w] (m). Returns the image with haze."""
    h, w = dist.shape
    Wf, Hf = min(480, w // 4), min(270, h // 4)
    D = int(p.get('slices', 80))
    I, T, e = froxels(cam, sun, p, skyp, Wf, Hf, D)
    near, far = e[0], e[-1]
    k = np.log(np.clip(dist, near, far) / near) / np.log(far / near) * D          # fractional slice position, 0..D
    fade = np.clip(dist / near, 0, 1)
    yy = (np.arange(h) + .5) / h * Hf - .5; xx = (np.arange(w) + .5) / w * Wf - .5
    co = np.stack([k, np.broadcast_to(yy[:, None], (h, w)), np.broadcast_to(xx, (h, w))])
    Tp = 1 + (ni.map_coordinates(T, co, order=1, mode='nearest') - 1) * fade
    out = np.empty_like(img)
    for ch in range(3):
        Ip = ni.map_coordinates(I[..., ch], co, order=1, mode='nearest') * fade
        out[..., ch] = img[..., ch] * Tp + Ip
    if sky_mask is not None and p.get('sky_haze', 1.0) < 1.0:
        m = (sky_mask * (1 - p.get('sky_haze', 1.0)))[..., None]
        out = out * (1 - m) + img * m
    return out, Tp
