"""Komposit satu frame: beauty EXR -> OIDN -> langit senja -> isi cakrawala -> haze (berkas cahaya) -> cahaya kota di haze -> grade.

    python pipeline/look/comp.py DIR --frames 181,1117 [--out DIR/comp] [--nohaze] [--nograde] [--report]

DIR berisi beauty_FFFF.exr, cam_FFFF.json, dan sunmap_FFFF.{exr,json} dari source/render_pass.py.
Parameter per detik film dari pipeline/look/look.json (bagian haze, sky, grade). Grade diadaptasi dari
cinematic-city-blender (source/pipeline/comp.py, lisensi MIT): glow, vinyet, kontras di sekitar pivot, rona
bayangan/terang, kurva filmic, butiran film.
"""
import argparse, json, os, sys, time
import numpy as np
from scipy import ndimage as ni
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import read_exr, chan, save_png, OIDN, look, rays
import atmos, sky as skylib

LUM = np.array([.2126, .7152, .0722], np.float32)

def blur(a, s):
    """Gaussian lebar lewat perkecilan rata-rata."""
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
    y = filmic(np.maximum(x - g['black'], 0))
    y = np.where(y <= .0031308, 12.92 * y, 1.055 * np.power(np.maximum(y, 1e-7), 1 / 2.4) - .055)
    n = np.random.default_rng(f).standard_normal((h, w)).astype(np.float32); n = ni.gaussian_filter(n, .45 * max(s, 1) ** .55, mode='wrap'); n /= n.std()
    l = y.mean(-1)
    return np.clip(y + (n * g['grain'] * (.35 + 1.2 * np.sqrt(np.clip(l * (1 - l), 0, 1))))[..., None], 0, 1)

def comp(d, f, out, nohaze=False, nograde=False, report=False, dn=None):
    cam = json.load(open(f'{d}/cam_{f:04d}.json')); t = cam['t']
    ch = read_exr(f'{d}/beauty_{f:04d}.exr')
    c = chan(ch, 'Combined'); al = chan(ch, 'Denoising Albedo'); nr = chan(ch, 'Denoising Normal')
    mist = chan(ch, 'Mist')[..., 0]
    # Sinar kamera yang terhambur atau diredam volume (debu physika) tidak menulis mist: debu terbaca 20 km atau
    # langit. 'Denoising Depth' menyimpan jarak interaksi pertama dan sama dengan mist di permukaan. Langit tidak
    # tersentuh: dd = 0 atau jauh lebih besar dari mist.
    try:
        dd = chan(ch, 'Denoising Depth')[..., 0]
        vol = (dd > 0) & (mist * cam['mist'] > dd * 1.02 + 1.0)
        mist = np.where(vol, dd / cam['mist'], mist).astype(np.float32)
    except KeyError:
        pass
    try: em = chan(ch, 'Emission')
    except KeyError: em = np.zeros_like(c)
    del ch
    t0 = time.time()
    x = np.minimum(c, 80); del c
    h, w = mist.shape
    # Piksel tepi siluet (anti-aliasing) berisi campuran langit dan benda. Bila langit diredupkan dengan mengalikan
    # piksel campuran, warna benda ikut teredam salah dan sisa langit terang tertinggal: garis terang di punggung bukit
    # dan tepi atap. Piksel dalam 2 px dari langit murni mendapat cakupan langit (mist - min5)/(1 - min5). Bagian
    # langit piksel (cakupan x radiance langit murni terdekat) diolah dengan mengurangkan selisihnya, tanpa membagi,
    # supaya galat cakupan kecil tidak menjadi bintik. Langkah ini dikerjakan SEBELUM OIDN: pada render mentah, warna
    # dan mist tepi tercampur dengan filter piksel yang sama, sedangkan OIDN mengubah profil warna tepi.
    # Jarak haze piksel tepi = benda terdekat di sekitarnya (min 5x5).
    pure = mist >= 0.999
    ramp = np.clip((mist - 0.6) / 0.399, 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)
    mn5 = ni.minimum_filter(mist, size=5)
    edge = (ni.maximum_filter(mist, size=5) >= 0.999) & ~pure
    cov = np.clip((mist - mn5) / np.maximum(1 - mn5, 1e-3), 0, 1)
    sky_mask = np.where(pure, 1.0, np.where(edge, np.maximum(cov, ramp), ramp)).astype(np.float32)
    dist = np.where(pure, mist, np.where(edge, mn5, mist)) * cam['mist']
    P_sky, P_haze, P_grade = look('sky', t), look('haze', t), look('grade', t)
    dirs = rays(cam, w, h)
    if pure.any() and not pure.all():
        iy, ix = ni.distance_transform_edt(~pure, return_indices=True)[1]
        xs = x[iy, ix]                                                 # radiance langit murni terdekat
        del iy, ix
    else:
        xs = x
    tw = skylib.twilight(dirs, cam['sun_alt'], cam['sun_az'], P_sky)
    k = P_sky.get('sky_gain', 1.0)                                     # langit Blender terlalu terang di siang hari
    if tw.max() > 0:
        k *= 1 - P_sky.get('replace', 0.0)
    m = sky_mask[..., None]
    x = np.maximum(x - m * xs * (1 - k), 0) + m * tw
    del xs
    x = (dn or OIDN()).beauty(x, np.clip(al, 0, 1), nr)
    x = skylib.horizon_fill(x, dirs, sky_mask, P_sky)                 # pita langit di bawah 0° (medan berakhir 9 km)
    Tp = np.ones_like(dist)
    if not nohaze:
        sp = f'{d}/sunmap_{f:04d}'
        sun = atmos.Sun(sp) if os.path.exists(sp + '.json') else None
        x, Tp = atmos.apply(x, dist, cam, sun, P_haze, P_sky, sky_mask)
    if P_haze.get('city', 0) > 0 and em.max() > 0:                  # lampu kota menerangi haze di sekitarnya
        s = w / 1920
        glow = blur(np.minimum(em, 50), 10 * s) * .6 + blur(np.minimum(em, 50), 45 * s) * .4
        x = x + glow * P_haze['city'] * (1 - Tp * (1 - P_haze.get('city_min', 0.15)))[..., None]
    if report:
        l = x @ LUM; nonsky = sky_mask < .5
        lv = np.exp(np.log(np.maximum(l[nonsky] if nonsky.any() else l.ravel(), 1e-5)).mean())
        print(f'[comp] t={t:.2f} f{f}: log-rata luminans (tanpa langit) {lv:.4f}; exposure untuk kunci 0,18: {0.18 / lv:.2f}; '
              f'langit p50 {np.median(l[sky_mask > .9]) if (sky_mask > .9).any() else float("nan"):.4f}', flush=True)
    y = np.clip(x, 0, 1) ** (1 / 2.2) if nograde else grade(x, f, P_grade)
    os.makedirs(out, exist_ok=True)
    save_png(f'{out}/comp_{f:04d}.png', y, 16)
    print(f'[comp] f{f:04d} t={t:.2f} {time.time() - t0:.0f} dtk', flush=True)
    return y

if __name__ == '__main__':
    q = argparse.ArgumentParser(); q.add_argument('dir'); q.add_argument('--frames', required=True); q.add_argument('--out')
    q.add_argument('--nohaze', action='store_true'); q.add_argument('--nograde', action='store_true'); q.add_argument('--report', action='store_true')
    A = q.parse_args(); dn = OIDN()
    for f in [int(v) for v in A.frames.split(',')]:
        comp(A.dir, f, A.out or f'{A.dir}/comp', A.nohaze, A.nograde, A.report, dn)
