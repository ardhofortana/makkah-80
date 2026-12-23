"""Analytic dusk light (afterglow) for the sky and for the haze colour.

Blender's sky model dims too quickly after sunset, so the dusk sky turns black. The atlas asks for the
opposite: orange lingers at the upper right, blue-grey hills, the sky never fully black. Here the
dusk sky is built from three layers that depend on the sun altitude (look.json section "sky"):

- an orange-red horizon band, brightest towards the sun azimuth, thinning quickly upwards;
- a mauve glow above it, wider and dimmer;
- dusk blue from the zenith to the horizon, filling the rest of the sky.

All values are linear (the same as render radiance). Direction: world vector, +x east, +y north, +z up.
"""
import os
import numpy as np

def _elev_az(d):
    el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
    az = np.degrees(np.arctan2(d[..., 0], d[..., 1])) % 360.0
    return el, az

def envelope(sun_alt, p):
    """Strength of the dusk light by sun altitude: rises as the sun nears the horizon, peaks slightly
    below it, then fades until the end of civil twilight (-6°)."""
    if sun_alt > p['start_alt']: return 0.0
    x = (sun_alt - p['peak_alt']) / p['alt_width']
    rise = np.clip((p['start_alt'] - sun_alt) / max(p['start_alt'] - p['peak_alt'], 1e-3), 0, 1)
    return float(np.exp(-x * x) * (rise if sun_alt > p['peak_alt'] else 1.0))

def pengganti(sun_alt, p):
    """Fraction of the Blender sky replaced by the dusk light: 0 with the sun at start_alt, full (`replace`) from
    full_alt. Gradual: a sudden replacement at start_alt dims the sky 60 % in one frame (72.9 s)."""
    a, b = p['start_alt'], p.get('full_alt', 3.0)
    x = float(np.clip((a - sun_alt) / max(a - b, 1e-3), 0, 1))
    return p.get('replace', 0.0) * x * x * (3 - 2 * x)

def twilight(d, sun_alt, sun_az, p):
    """Radiance of the dusk light [..., 3] for direction d."""
    A = envelope(sun_alt, p)
    if A <= 0: return np.zeros(d.shape[:-1] + (3,), np.float32)
    el, az = _elev_az(d)
    dz = np.abs((az - sun_az + 180.0) % 360.0 - 180.0)            # azimuth difference to the sun, 0-180
    e = np.maximum(el + p.get('horizon_dip', 0.0), 0.0)
    band = np.exp(-e / p['band_deg']) * np.exp(-(dz / p['az_width']) ** 2)
    upper = np.exp(-e / p['upper_deg']) * np.exp(-(dz / (1.8 * p['az_width'])) ** 2)
    blue = (1 - np.exp(-e / 25.0)) * 0.6 + 0.4 * np.exp(-e / 8.0)
    anti = np.exp(-((e - 9.0) / 6.0) ** 2) * np.exp(-((180.0 - dz) / 50.0) ** 2)     # faint belt of Venus in the opposite direction
    col = (band[..., None] * np.array(p['band'], np.float32) + upper[..., None] * np.array(p['upper'], np.float32)
           + blue[..., None] * np.array(p['blue'], np.float32) + anti[..., None] * np.array(p.get('anti', [0, 0, 0]), np.float32))
    return (A * p['glow'] * col).astype(np.float32)

def horizon_tint(d, sun_alt, sun_az, p):
    """Colour of the dusk light on the horizon for the azimuth of each ray: the sky light source for the haze, so that haze
    towards the sun is warm and haze on the other side blue-grey."""
    flat = d.copy(); flat[..., 2] = 0.02
    flat /= np.linalg.norm(flat, axis=-1, keepdims=True)
    warm = dict(p, blue=[0, 0, 0], anti=[0, 0, 0], upper=[0.4 * v for v in p['upper']])   # warm light only; the base comes from haze.sky
    return twilight(flat, sun_alt, sun_az, warm) * p.get('haze_share', 0.5)

_KAKI = None

def kaki_langit(d, t, k, sun_alt, sun_az, p):
    """Sky radiance per image column just above the horizon (elevation fill_alt) at second t, from horizon_sky.npz
    (source/sky_strip.py): Blender sky x k + dusk light, the same as the sky visible in compositing."""
    global _KAKI
    if _KAKI is None:
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'horizon_sky.npz')
        z = np.load(f) if os.path.exists(f) else None
        _KAKI = {} if z is None else {n: z[n] for n in ('t', 'az', 'rgb')}
    if not _KAKI: return None
    T, A, R = _KAKI['t'], _KAKI['az'], _KAKI['rgb']
    x = np.clip(np.interp(t, T, np.arange(len(T))), 0, len(T) - 1); i = min(int(x), len(T) - 2); g = x - i
    row = R[i] * (1 - g) + R[i + 1] * g
    m = d[0]                                                         # top row: azimuth of each column
    az = np.degrees(np.arctan2(m[:, 0], m[:, 1]))
    sky = np.stack([np.interp(az, A, row[:, c], period=360.0) for c in range(3)], -1)
    e0 = np.radians(p.get('fill_alt', 0.6)); a = np.radians(az)
    q = np.stack([np.sin(a) * np.cos(e0), np.cos(a) * np.cos(e0), np.full_like(a, np.sin(e0))], -1)
    return (sky * k + twilight(q, sun_alt, sun_az, p)).astype(np.float32)

def horizon_fill(x, d, sky_mask, p, kaki=None):
    """The sky below the horizon is replaced by the sky colour just above it, with a smooth transition.

    The scene terrain only reaches 9 km, so from a height of hundreds of metres a strip of Blender sky appears below 0°
    (the 'ground' colour of the sky model) with a hard line at 0°. In the real world that strip is distant terrain lost
    in haze and coloured like the horizon. Per image column the sky colour at elevation fill_alt is taken, then blended
    downwards over fill_width degrees; columns whose horizon is blocked by buildings are filled from neighbouring columns.
    kaki (kaki_langit() [sky foot]): used when the horizon is not in the frame (70-72.5 s: all visible sky is below 0)."""
    e0, ew = p.get('fill_alt', 0.6), p.get('fill_width', 1.2)
    if ew <= 0: return x
    el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
    h, w = el.shape
    r = np.clip(np.argmax(el < e0, axis=0), 3, h - 1)               # first row (from the top) below fill_alt
    rows, cols = np.stack([r - 1, r - 2, r - 3]), np.arange(w)[None, :]
    samp = x[rows, cols].mean(0)
    ok = (sky_mask[rows, cols].min(0) > 0.9) & (el[rows, cols].min(0) >= e0)
    if ok.mean() < 0.15 or el[3].min() < e0:                        # horizon outside or at the top edge of the frame
        if kaki is None: return x
        samp = kaki
    elif not ok.all():
        i = np.arange(w)
        for c in range(3): samp[:, c] = np.interp(i, i[ok], samp[ok, c])
    t = np.clip((e0 - el) / ew, 0, 1); t = t * t * (3 - 2 * t)
    m = (t * sky_mask)[..., None]
    return x * (1 - m) + samp[None] * m
