"""Process the DEM into the grey-box terrain: cache/terrain_scene.npz (height in m above the mataf, 10 m grid).

    venv/bin/python source/data/make_terrain.py      # needs numpy, scipy, Pillow

Steps:
  1. SRTM 2000 DEM - 277 m (mataf floor).
  2. The DSM includes buildings: subtract 10 m in the city (r < 2.5 km, fading out to 4 km).
  3. The footprint of today's Masjid al-Haram and its plazas (OSM r1472531, r9331006, r9331009) is flattened to 0 m,
     its edge blended smoothly over 60 m. Hills outside the footprint (Abu Qubais, Hindi, Omar) are not touched.
  4. Two hills levelled in the modern era are stored separately as `cap_<name>` (height difference above the
     modern terrain): Bulbul/Ajyad (levelled 2002, film 63-65 s) and Jabal Omar (cut 2006-2008, 66-70 s).
     `z` is the modern terrain (hills already levelled); old terrain = z + cap.
Other terrain states (Safa cut 1955, Syamiyah) were left to the wave-1 terrain module.
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lib import osm

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
MATAF_DPL, URBAN = 277.0, 10.0

def main():
    d = np.load(os.path.join(ROOT, 'cache', 'dem_srtm.npz'))
    z = d['z'].astype(np.float64); x0, y0, dx = float(d['x0']), float(d['y0']), float(d['dx'])
    ny, nx = z.shape
    X, Y = np.meshgrid(x0 + dx * np.arange(nx), y0 - dx * np.arange(ny))
    R = np.hypot(X, Y)
    t = np.clip((R - 2500) / 1500, 0, 1); t = t * t * (3 - 2 * t)
    zs = z - MATAF_DPL - URBAN * (1 - t)
    img = Image.new('L', (nx, ny), 0); dr = ImageDraw.Draw(img)
    px = lambda p: ((p[0] - x0) / dx, (y0 - p[1]) / dx)
    for rid in ('1472531', '9331006', '9331009'):
        for ring in osm.multipolygon_outers(rid, 'outer'):
            dr.polygon([px(p) for p in ring], fill=255)
    dr.ellipse([px((-130, 130)), px((130, -130))], fill=255)          # the inner mataf circle is certainly flat
    mask = np.asarray(img, float) / 255
    dist = ndimage.distance_transform_edt(mask < 0.5) * dx           # distance to the footprint (m)
    w = np.clip(dist / 60.0, 0, 1); w = w * w * (3 - 2 * w)          # 0 at the footprint -> 1 at 60 m
    zs = np.where(mask > 0.5, 0.0, zs * w)
    zs = ndimage.gaussian_filter(zs, 0.7)
    zs[mask > 0.5] = 0.0
    caps = {}
    for name, poly, keep in (('bulbul', [(-290, -610), (160, -610), (160, -250), (-290, -250)], 0.0),
                             ('omar', [(-960, -470), (-300, -520), (-250, -210), (-320, 160), (-900, 260)], 0.35)):
        im = Image.new('L', (nx, ny), 0); ImageDraw.Draw(im).polygon([px(p) for p in poly], fill=255)
        m = ndimage.gaussian_filter(np.asarray(im, float) / 255, 3.0)          # soft edge +-30 m
        level = np.where(zs > 0, zs * keep + (8.0 if name == 'bulbul' else 0.0), zs)
        znew = zs * (1 - m) + np.minimum(zs, level) * m
        caps['cap_' + name] = np.maximum(zs - znew, 0).astype(np.float32)
        zs = znew
    out = os.path.join(ROOT, 'cache', 'terrain_scene.npz')
    np.savez_compressed(out, z=zs.astype(np.float32), x0=x0, y0=y0, dx=dx, **caps)
    print({k: f'{v.max():.0f} m' for k, v in caps.items()})
    c = ny // 2
    print(f'saved {out}; Abu Qubais (320,0) {zs[c, c + 32]:.0f} m, max within 1 km {zs[c-100:c+100, c-100:c+100].max():.0f} m')

if __name__ == '__main__':
    main()
