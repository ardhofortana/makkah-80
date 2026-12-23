"""Composite one frame: beauty EXR -> OIDN -> dusk sky -> horizon fill -> haze (light shafts) -> city light in haze -> grade.

    python pipeline/look/comp.py DIR --frames 181,1117 [--out DIR/comp] [--nohaze] [--nograde] [--report]

DIR holds beauty_FFFF.exr, cam_FFFF.json, and sunmap_FFFF.{exr,json} from source/render_pass.py.
Parameters per film second come from pipeline/look/look.json (sections haze, sky, grade). The grade is adapted from
cinematic-city-blender (source/pipeline/comp.py, MIT licence): glow, vignette, contrast around a pivot,
shadow/highlight tint, filmic curve, film grain.
"""
import argparse, json, os, sys, time
import numpy as np
from scipy import ndimage as ni
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_exr, chan, save_png, OIDN, look, rays
import atmos, sky as skylib

LUM = np.array([.2126, .7152, .0722], np.float32)

def blur(a, s):
    """Wide Gaussian through average downscaling."""
    k = max(1, int(s / 3)); h, w = a.shape[:2]
    if k > 1:
        H, W = h // k * k, w // k * k
        b = a[:H, :W].reshape(H // k, k, W // k, k, -1).mean((1, 3)); b = ni.gaussian_filter(b, (s / k, s / k, 0), mode='nearest')
        return ni.zoom(b, (h / b.shape[0], w / b.shape[1], 1), order=1)[:h, :w]
    return ni.gaussian_filter(a, (s, s, 0), mode='nearest')

def filmic(x):
    a, b, c, d, e, f = .22, .30, .10, .20, .01, .30
    g = lambda v: (v * (a * v + c * b) + d * e) / (v * (a * v + b) + d * f) - e / f
    return g(np.maximum(x, 0) * 2.0) / g(11.2)

def tone(x, hue=0.0, w0=1.5, w1=8.0, pudar=0.4):
    """filmic per channel, and for bright saturated colours (dusk sky near the sun) blended by hue with
    a curve that keeps the hue: the curve on the largest channel, channel ratios fixed, then fading to white far above
    the white point. Without this, orange (2.2 / 0.65 / 0.05) becomes plain yellow because red clips first."""
    a = filmic(x)
    if hue <= 0: return a
    mx = np.maximum(x.max(-1, keepdims=True), 1e-6); n = filmic(mx); r = x / mx
    s = np.clip((mx - w0) / w1, 0, 1); s = s * s * (3 - 2 * s) * pudar
    b = np.minimum(n, 1) * (r + (1 - r) * s)
    m = np.clip((n - .45) / .35, 0, 1) * np.clip((.75 - r.min(-1, keepdims=True)) / .35, 0, 1)
    m = m * m * (3 - 2 * m) * hue
    return a * (1 - m) + b * m

def grade(x, f, g):
    h, w = x.shape[:2]; s = w / 1920
    br = np.maximum(x - g['glow_thr'], 0); br = br / (1 + br * .25)
    x = x + g['glow'] * (blur(br, 4 * s) * .9 + blur(br, 16 * s) * .7 + blur(br, 55 * s) * .5)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); u = (xx / w - .5) * 2; v = (yy / h - .5) * 2
    V = 1 / (1 + g['vig'] * (u * u * .92 + v * v * .42)) ** 2.6
    x = x * V[..., None] * g['exposure'] + g['lift'] * np.array([1.0, .96, .97], np.float32)
    wb = np.array(g.get('wb', [1, 1, 1]), np.float32); x = x * wb
    lum = x @ LUM; x = np.maximum(lum[..., None] + (x - lum[..., None]) * g['sat'], 0)
    x = g['pivot'] * np.power(np.maximum(x, 1e-6) / g['pivot'], g['contrast'])
    t = np.clip(lum / (lum + .25), 0, 1)[..., None]
    x = x * (np.array(g['shadow'], np.float32) * (1 - t) + np.array(g['high'], np.float32) * t)
    y = tone(np.maximum(x - g['black'], 0), g.get('hue', 0.0))
    y = np.where(y <= .0031308, 12.92 * y, 1.055 * np.power(np.maximum(y, 1e-7), 1 / 2.4) - .055)
    n = np.random.default_rng(f).standard_normal((h, w)).astype(np.float32); n = ni.gaussian_filter(n, .45 * max(s, 1) ** .55, mode='wrap'); n /= n.std()
    l = y.mean(-1)
    return np.clip(y + (n * g['grain'] * (.35 + 1.2 * np.sqrt(np.clip(l * (1 - l), 0, 1))))[..., None], 0, 1)

def comp(d, f, out, nohaze=False, nograde=False, report=False, dn=None):
    cam = json.load(open(f'{d}/cam_{f:04d}.json')); t = cam['t']
    ch = read_exr(f'{d}/beauty_{f:04d}.exr')
    c = chan(ch, 'Combined'); al = chan(ch, 'Denoising Albedo'); nr = chan(ch, 'Denoising Normal')
    mist = chan(ch, 'Mist')[..., 0]
    # Camera rays scattered or attenuated by a volume (physika dust) write no mist: the dust reads as 20 km or as
    # sky. 'Denoising Depth' stores the distance of the first interaction and equals mist on surfaces. The sky is not
    # touched: dd = 0 or far larger than mist.
    try:
        dd = chan(ch, 'Denoising Depth')[..., 0]
        vol = (dd > 0) & (mist * cam['mist'] > dd * 1.02 + 1.0)
        # The opposite: on fading figures (Mix Shader with Transparent) and behind volume edges, some
        # pixels write mist ~0 although the object there is 70-230 m away. Without haze those pixels become black specks among
        # their neighbours (61 s, 4K). 'Denoising Depth' at those pixels matches the Depth pass, so it is used there too.
        dekat = (mist < 0.999) & (dd < 0.9 * cam['mist']) & (mist * cam['mist'] < dd * 0.8 - 1.0)
        mist = np.where(vol | dekat, dd / cam['mist'], mist).astype(np.float32)
    except KeyError:
        pass
    try: em = chan(ch, 'Emission')
    except KeyError: em = np.zeros_like(c)
    try: zp = chan(ch, 'Depth')[..., 0]
    except KeyError: zp = None
    del ch
    t0 = time.time()
    x = np.minimum(c, 80); del c
    h, w = mist.shape
    # Silhouette edge pixels (anti-aliasing) hold a mix of sky and object. If the sky is dimmed by multiplying
    # the mixed pixel, the object colour is wrongly dimmed as well and a bright sky remainder is left: bright lines on hill ridges
    # and roof edges. Pixels within 2 px of pure sky get a sky coverage of (mist - min5)/(1 - min5). The sky
    # part of a pixel (coverage x radiance of the nearest pure sky) is processed by subtracting the difference, without dividing,
    # so that small coverage errors do not become specks. This step is done BEFORE OIDN: in the raw render, edge colour
    # and mist are mixed by the same pixel filter, whereas OIDN changes the edge colour profile.
    # The mixed band can be far wider than anti-aliasing: a background hill blurred by depth of field (focus on the
    # Ka'bah) or by motion blur gives a band of +-12 px at 4K (3 px at 960 px). The distance of the occluder is taken from the Depth pass
    # (one sample per pixel: object or sky; converted to distance along the ray), from the nearest pixel with an object sample
    # when the pixel's own sample is sky; sky coverage = (mist - occluder) / (1 - occluder) over the whole band near the sky.
    # Without a Depth pass: a 5x5 window as before. Haze distance of band pixels: log blend of the occluder and the sky.
    pure = mist >= 0.999
    ramp = np.clip((mist - 0.6) / 0.399, 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)
    if zp is not None and pure.any() and not pure.all():
        fl = cam['lens'] / cam['sensor']
        xx = ((np.arange(w) + .5) / w - .5) / fl; yy = (.5 - (np.arange(h) + .5) / h) / fl * h / w
        sec = np.sqrt(1 + xx[None, :] ** 2 + yy[:, None] ** 2).astype(np.float32)
        zsky = zp >= 1e9
        fin = ~zsky & ~pure
        occ = np.where(fin, zp * sec / cam['mist'], 1.0).astype(np.float32); del sec
        # only pixels that have a sky sample nearby: a mix of two objects (Ka'bah roof edge in front of a hill) also
        # gives a mist between the two, but without a single sky sample
        near_sky = ni.maximum_filter(zsky | pure, size=2 * max(1, round(w / 640)) + 1) & ~pure
        q = near_sky & ~fin
        if fin.any() and q.any():
            # this pixel's sample is sky: the FARTHEST possible object (distance <= this pixel's mist) in the surrounding window;
            # if there is none, the nearest pixel with an object sample
            dpx, (iy, ix) = ni.distance_transform_edt(~fin, return_indices=True)
            qy, qx = np.nonzero(q)
            fb = np.where(dpx[qy, qx] <= max(2.0, w / 160), occ[iy[qy, qx], ix[qy, qx]], 1.0); del dpx, iy, ix
            r = max(1, round(w / 1280))
            oy, ox = np.mgrid[-r:r + 1, -r:r + 1]
            ny = np.clip(qy[:, None] + oy.ravel(), 0, h - 1); nx = np.clip(qx[:, None] + ox.ravel(), 0, w - 1)
            cand = np.where(fin[ny, nx] & (occ[ny, nx] <= mist[qy, qx][:, None] + 1e-4), occ[ny, nx], -1.0)
            best = cand.max(1); del ny, nx, cand
            occ[qy, qx] = np.where(best >= 0, best, fb); del fb, best
        occ = np.minimum(occ, mist)
        cov = np.clip((mist - occ) / np.maximum(1 - occ, 1e-3), 0, 1)
        cov = np.where(near_sky, np.clip((cov - 0.02) / 0.98, 0, 1), 0.0)
        # no more than the share of sky samples around it (smooth blur band: the two are almost equal; a mix of roof edge +
        # hill with one or two sky samples nearby does not become a dark speck)
        rs = 2 * max(1, round(w / 640)) + 1
        cov = np.minimum(cov, ni.uniform_filter((zsky | pure).astype(np.float32), size=rs) * 1.5 + 0.05)
        sky_mask = np.where(pure, 1.0, np.maximum(cov, ramp)).astype(np.float32)
        # haze distance of band pixels: log blend between the occluder and the sky by coverage (haze ~ 1 - e^(-sd),
        # so log interpolation approximates the linear mix of the two parts); without it the sky part in the band gets too little haze
        dh = np.maximum(occ, 1e-5) * cam['mist']
        dist = np.where(pure, mist * cam['mist'],
                        np.where(cov > 0, np.exp((1 - cov) * np.log(dh) + cov * np.log(cam['mist'])), mist * cam['mist']))
        del occ, fin, near_sky, zsky, q, dh
    else:
        mn5 = ni.minimum_filter(mist, size=5)
        edge = (ni.maximum_filter(mist, size=5) >= 0.999) & ~pure
        cov = np.clip((mist - mn5) / np.maximum(1 - mn5, 1e-3), 0, 1)
        sky_mask = np.where(pure, 1.0, np.where(edge, np.maximum(cov, ramp), ramp)).astype(np.float32)
        dist = np.where(pure, mist, np.where(edge, mn5, mist)) * cam['mist']
    del zp
    P_sky, P_haze, P_grade = look('sky', t), look('haze', t), look('grade', t)
    dirs = rays(cam, w, h)
    if pure.any() and not pure.all():
        iy, ix = ni.distance_transform_edt(~pure, return_indices=True)[1]
        xs = x[iy, ix]                                                 # radiance of the nearest pure sky
        als = al[iy, ix]
        del iy, ix
    else:
        xs = x; als = al
    tw = skylib.twilight(dirs, cam['sun_alt'], cam['sun_az'], P_sky)
    k = P_sky.get('sky_gain', 1.0)                                     # the Blender sky is too bright in daytime
    k *= 1 - skylib.pengganti(cam['sun_alt'], P_sky)                   # gradual, full from a sun altitude of 3 degrees (74.5 s)
    m = sky_mask[..., None]
    x = np.maximum(x - m * xs * (1 - k), 0) + m * tw
    # the Cycles albedo pass for the background = radiance of the rendered sky: replaced too, so the OIDN guide matches the new
    # sky (without this the wide silhouette edge band turns yellowish)
    al = np.maximum(al - m * als * (1 - k), 0) + m * tw
    del xs, als
    x = (dn or OIDN()).beauty(x, np.clip(al, 0, 1), nr)
    kaki = skylib.kaki_langit(dirs, t, k, cam['sun_alt'], cam['sun_az'], P_sky)
    x = skylib.horizon_fill(x, dirs, sky_mask, P_sky, kaki)                 # sky strip below 0° (terrain ends at 9 km)
    Tp = np.ones_like(dist)
    if not nohaze:
        sun = atmos.sun_for(d, f)
        x, Tp = atmos.apply(x, dist, cam, sun, P_haze, P_sky, sky_mask)
    if P_haze.get('city', 0) > 0 and em.max() > 0:                  # city lamps light the haze around them
        s = w / 1920
        glow = blur(np.minimum(em, 50), 10 * s) * .6 + blur(np.minimum(em, 50), 45 * s) * .4
        x = x + glow * P_haze['city'] * (1 - Tp * (1 - P_haze.get('city_min', 0.15)))[..., None]
    if report:
        l = x @ LUM; nonsky = sky_mask < .5
        lv = np.exp(np.log(np.maximum(l[nonsky] if nonsky.any() else l.ravel(), 1e-5)).mean())
        print(f'[comp] t={t:.2f} f{f}: log-average luminance (without sky) {lv:.4f}; exposure for key 0.18: {0.18 / lv:.2f}; '
              f'sky p50 {np.median(l[sky_mask > .9]) if (sky_mask > .9).any() else float("nan"):.4f}', flush=True)
    y = np.clip(x, 0, 1) ** (1 / 2.2) if nograde else grade(x, f, P_grade)
    os.makedirs(out, exist_ok=True)
    save_png(f'{out}/comp_{f:04d}.png', y, 16)
    print(f'[comp] f{f:04d} t={t:.2f} {time.time() - t0:.0f} s', flush=True)
    return y

if __name__ == '__main__':
    q = argparse.ArgumentParser(); q.add_argument('dir'); q.add_argument('--frames', required=True); q.add_argument('--out')
    q.add_argument('--nohaze', action='store_true'); q.add_argument('--nograde', action='store_true'); q.add_argument('--report', action='store_true')
    A = q.parse_args(); dn = OIDN()
    for f in [int(v) for v in A.frames.split(',')]:
        comp(A.dir, f, A.out or f'{A.dir}/comp', A.nohaze, A.nograde, A.report, dn)
