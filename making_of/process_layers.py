"""Turn the EXR layers into light 4:4:4 JPGs (on the server), then delete the EXRs.
  python making_of/process_layers.py DIR [--until DONE] [--jobs 4]    # keeps running until the file DIR/DONE exists and all EXRs are gone
The layer NAME decides what is written (working names as in film.py): clay layers -> NAME_g (linear grey divided by the 97th percentile, its value in NAME_FFFF.json) and, when the
passes exist, _garis (pencil edges, only for sketsa) or _z (depth 150 m-60 km, log), _n (surface direction) and _ao. rangka or wire -> _w (0-1). asli or raw -> _rgb (simple tone map)."""
import glob, json, os, sys, time, numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy import ndimage as ni
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pipeline', 'look'))
from common import read_exr, chan, oiio
L = np.array([.2126, .7152, .0722], 'f4')
def save(p, a):
    """8-bit JPG with fine noise so the sky does not band."""
    a = a[..., None] if a.ndim == 2 else a; r = np.random.default_rng(int(p.split('_')[-2]) if p.split('_')[-2].isdigit() else 0)
    b = (np.clip(a * 255 + r.random(a.shape[:2] + (1,), 'f4'), 0, 255)).astype('u1'); sp = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)
    sp.attribute('Compression', 'jpeg:95'); sp.attribute('jpeg:subsampling', '4:4:4'); o = oiio.ImageOutput.create(p); o.open(p, sp); o.write_image(np.ascontiguousarray(b)); o.close()
def edges(z, n, k):
    """Edges from jumps in depth and surface direction; k = scale relative to 1920."""
    z = np.log(np.clip(z, 1, 1e5)); lap = np.abs(ni.convolve(z, np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], 'f4'))) / .02
    d = sum(np.hypot(ni.sobel(n[..., i], 0), ni.sobel(n[..., i], 1)) for i in range(3)) / 5; e = np.clip(np.maximum(lap, d - .15), 0, 1)
    return np.clip(ni.gaussian_filter(e, .45 * k) * (1 + .55 * (k - 1)), 0, 1) if k > 1 else e
def process(p):
    b = p[:-4]; name = os.path.basename(b).rsplit('_', 1)[0]; c = read_exr(p); x = chan(c, 'Combined').astype('f4'); passes = {q.split('.')[-2] for q in c}
    if name.startswith(('rangka', 'wire')): save(b + '_w.jpg', np.clip(x[..., 2] / 1.2, 0, 1))
    elif name.startswith(('asli', 'raw')): save(b + '_rgb.jpg', np.clip(1 - np.exp(-np.maximum(x, 0) * 1.6), 0, 1) ** (1 / 2.2))
    else:
        g = x @ L; q = float(np.percentile(g, 97)); json.dump(dict(p97=q), open(b + '.json', 'w')); save(b + '_g.jpg', np.clip(g / q * .6, 0, 1) ** .5)
        if 'Depth' in passes:
            z = chan(c, 'Depth')[..., 0]; n = chan(c, 'Normal'); sky = z > 9e4
            if name.startswith('sketsa'): save(b + '_garis.jpg', edges(z, n, x.shape[1] / 1920))
            else:
                save(b + '_z.jpg', np.where(sky, 0, 1 - np.clip(np.log(np.clip(z, 150, 6e4) / 150) / np.log(400), 0, 1) * .98))
                m = n * .5 + .5; m[sky] = 0; save(b + '_n.jpg', m); ao = chan(c, 'Ambient Occlusion')[..., 0]; ao = np.where(sky, 0, np.clip(ao, .02, 1)); save(b + '_ao.jpg', ao)
    open(b + '.ok', 'w').close(); os.remove(p); return os.path.basename(b)
if __name__ == '__main__':
    d = sys.argv[1]; g = lambda k, v=None: sys.argv[sys.argv.index('--' + k) + 1] if '--' + k in sys.argv else v; mark = g('until'); running = {}; n = 0
    with ProcessPoolExecutor(int(g('jobs', 4))) as ex:
        while True:
            last = not mark or os.path.exists(f'{d}/{mark}')
            for p in sorted(glob.glob(f'{d}/[a-z]*.exr')):
                if p not in running: running[p] = ex.submit(process, p)
            for p in [p for p, v in running.items() if v.done()]: running.pop(p).result(); n += 1
            if last and not running and not glob.glob(f'{d}/[a-z]*.exr'): break
            time.sleep(1)
    print('[process] done', n)
