"""Download the elevation around the Haram and store it as a metre grid in cache/.

    python3 source/data/fetch_dem.py            # SRTM 2000 (AWS Terrain Tiles, terrarium z14)

Result: cache/dem_srtm.npz containing
    z  : float32 [ny, nx], metres above sea level
    x0, y0, dx : scene coordinates (metres, +X east, +Y north) of cell [0,0] (northwest corner) and the cell size
The grid is resampled to 10 m cells in scene coordinates (not Mercator), radius RADIUS metres from the Ka'bah.
"""
import io, math, os, sys, urllib.request
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lib.coords import LAT0, LON0, to_scene

Z, RADIUS, CELL = 14, 9000.0, 10.0
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CACHE = os.path.join(ROOT, 'cache', 'tiles_terrarium')
URL = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'

def tile_xy(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y

def tile(z, x, y):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f'{z}_{x}_{y}.png')
    if not os.path.exists(p):
        req = urllib.request.Request(URL.format(z=z, x=x, y=y), headers={'User-Agent': 'makkah-80-animatic/0.1'})
        with urllib.request.urlopen(req, timeout=60) as r, open(p + '.part', 'wb') as f:
            f.write(r.read())
        os.replace(p + '.part', p)
    a = np.asarray(Image.open(p).convert('RGB'), dtype=np.float64)
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768

def main():
    dlat = RADIUS / 110574 * 1.05
    dlon = RADIUS / (111320 * math.cos(math.radians(LAT0))) * 1.05
    x_a, y_a = tile_xy(LAT0 + dlat, LON0 - dlon, Z)
    x_b, y_b = tile_xy(LAT0 - dlat, LON0 + dlon, Z)
    tx = range(int(x_a), int(x_b) + 1); ty = range(int(y_a), int(y_b) + 1)
    print(f'tiles z{Z}: {len(tx)}x{len(ty)}', flush=True)
    mosaic = np.vstack([np.hstack([tile(Z, x, y) for x in tx]) for y in ty])
    # sampling: scene metres -> lat/lon -> global pixel -> bilinear
    n = int(2 * RADIUS / CELL) + 1
    xs = -RADIUS + CELL * np.arange(n); ys = RADIUS - CELL * np.arange(n)
    X, Y = np.meshgrid(xs, ys)
    lat = LAT0 + Y / 110574.0
    lon = LON0 + X / (111320.0 * math.cos(math.radians(LAT0)))
    px = ((lon + 180) / 360 * 2 ** Z - tx[0]) * 256 - 0.5
    py = ((1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * 2 ** Z - ty[0]) * 256 - 0.5
    i0 = np.floor(px).astype(int); j0 = np.floor(py).astype(int); fx = px - i0; fy = py - j0
    m = mosaic
    z = (m[j0, i0] * (1 - fx) * (1 - fy) + m[j0, i0 + 1] * fx * (1 - fy) + m[j0 + 1, i0] * (1 - fx) * fy + m[j0 + 1, i0 + 1] * fx * fy)
    out = os.path.join(ROOT, 'cache', 'dem_srtm.npz')
    np.savez_compressed(out, z=z.astype(np.float32), x0=xs[0], y0=ys[0], dx=CELL)
    c = n // 2
    print(f'saved {out} {z.shape}, z at Ka\'bah {z[c, c]:.1f} m, min {z.min():.0f} max {z.max():.0f}')

if __name__ == '__main__':
    main()
