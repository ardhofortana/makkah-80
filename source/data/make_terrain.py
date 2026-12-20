"""Olah DEM menjadi medan kotak abu-abu: cache/terrain_scene.npz (tinggi m di atas mataf, grid 10 m).

    venv/bin/python source/data/make_terrain.py      # butuh numpy, scipy, Pillow

Langkah:
  1. DEM SRTM 2000 - 277 m (lantai mataf).
  2. DSM memuat bangunan: kurangi 10 m di kota (r < 2,5 km, memudar sampai 4 km).
  3. Tapak Masjidil Haram kini dan plazanya (OSM r1472531, r9331006, r9331009) diratakan ke 0 m,
     tepinya disambung halus 60 m. Bukit di luar tapak (Abu Qubais, Hindi, Omar) tidak disentuh.
  4. Dua bukit yang diratakan di era modern disimpan terpisah sebagai `cap_<nama>` (selisih tinggi di atas
     medan modern): Bulbul/Ajyad (rata 2002, film dtk 63-65) dan Jabal Omar (dipotong 2006-2008, dtk 66-70).
     `z` adalah medan modern (bukit sudah rata); medan lama = z + cap.
Keadaan medan lain (Safa terpotong 1955, Syamiyah) dikerjakan modul terrain gelombang 1.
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
    dr.ellipse([px((-130, 130)), px((130, -130))], fill=255)          # lingkar dalam mataf pasti datar
    mask = np.asarray(img, float) / 255
    dist = ndimage.distance_transform_edt(mask < 0.5) * dx           # jarak ke tapak (m)
    w = np.clip(dist / 60.0, 0, 1); w = w * w * (3 - 2 * w)          # 0 di tapak -> 1 pada 60 m
    zs = np.where(mask > 0.5, 0.0, zs * w)
    zs = ndimage.gaussian_filter(zs, 0.7)
    zs[mask > 0.5] = 0.0
    caps = {}
    for name, poly, keep in (('bulbul', [(-290, -610), (160, -610), (160, -250), (-290, -250)], 0.0),
                             ('omar', [(-960, -470), (-300, -520), (-250, -210), (-320, 160), (-900, 260)], 0.35)):
        im = Image.new('L', (nx, ny), 0); ImageDraw.Draw(im).polygon([px(p) for p in poly], fill=255)
        m = ndimage.gaussian_filter(np.asarray(im, float) / 255, 3.0)          # tepi lunak +-30 m
        level = np.where(zs > 0, zs * keep + (8.0 if name == 'bulbul' else 0.0), zs)
        znew = zs * (1 - m) + np.minimum(zs, level) * m
        caps['cap_' + name] = np.maximum(zs - znew, 0).astype(np.float32)
        zs = znew
    out = os.path.join(ROOT, 'cache', 'terrain_scene.npz')
    np.savez_compressed(out, z=zs.astype(np.float32), x0=x0, y0=y0, dx=dx, **caps)
    print({k: f'{v.max():.0f} m' for k, v in caps.items()})
    c = ny // 2
    print(f'saved {out}; Abu Qubais (320,0) {zs[c, c + 32]:.0f} m, max dalam 1 km {zs[c-100:c+100, c-100:c+100].max():.0f} m')

if __name__ == '__main__':
    main()
