"""Olah EXR lapisan menjadi JPG 4:4:4 yang ringan (di server), lalu hapus EXR-nya.
  python making_of/process_layers.py DIR [--sampai SELESAI] [--kerja 4]    # terus berjalan sampai berkas DIR/SELESAI ada dan semua EXR habis
Keluar: clay -> NAMA_g (abu-abu linear dibagi persentil 97, nilainya di NAMA_FFFF.json), dan bila ada pass: _garis (tepi pensil),
_z (kedalaman 150 m-60 km, log), _n (arah permukaan), _ao. rangka -> _w (0-1). asli -> _rgb (tonemap sederhana)."""
import glob, json, os, sys, time, numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy import ndimage as ni
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pipeline', 'look'))
from common import read_exr, chan, oiio
L = np.array([.2126, .7152, .0722], 'f4')
def simpan(p, a):
    """JPG 8-bit dengan derau halus supaya langit tidak bergaris."""
    a = a[..., None] if a.ndim == 2 else a; r = np.random.default_rng(int(p.split('_')[-2]) if p.split('_')[-2].isdigit() else 0)
    b = (np.clip(a * 255 + r.random(a.shape[:2] + (1,), 'f4'), 0, 255)).astype('u1'); sp = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT8)
    sp.attribute('Compression', 'jpeg:95'); sp.attribute('jpeg:subsampling', '4:4:4'); o = oiio.ImageOutput.create(p); o.open(p, sp); o.write_image(np.ascontiguousarray(b)); o.close()
def garis(z, n, k):
    """Tepi dari lompatan kedalaman dan arah permukaan; k = skala terhadap 1920."""
    z = np.log(np.clip(z, 1, 1e5)); lap = np.abs(ni.convolve(z, np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], 'f4'))) / .02
    d = sum(np.hypot(ni.sobel(n[..., i], 0), ni.sobel(n[..., i], 1)) for i in range(3)) / 5; e = np.clip(np.maximum(lap, d - .15), 0, 1)
    return np.clip(ni.gaussian_filter(e, .45 * k) * (1 + .55 * (k - 1)), 0, 1) if k > 1 else e
def olah(p):
    b = p[:-4]; nama = os.path.basename(b).rsplit('_', 1)[0]; c = read_exr(p); x = chan(c, 'Combined').astype('f4'); ada = {q.split('.')[-2] for q in c}
    if nama.startswith('rangka'): simpan(b + '_w.jpg', np.clip(x[..., 2] / 1.2, 0, 1))
    elif nama.startswith('asli'): simpan(b + '_rgb.jpg', np.clip(1 - np.exp(-np.maximum(x, 0) * 1.6), 0, 1) ** (1 / 2.2))
    else:
        g = x @ L; q = float(np.percentile(g, 97)); json.dump(dict(p97=q), open(b + '.json', 'w')); simpan(b + '_g.jpg', np.clip(g / q * .6, 0, 1) ** .5)
        if 'Depth' in ada:
            z = chan(c, 'Depth')[..., 0]; n = chan(c, 'Normal'); langit = z > 9e4
            if nama.startswith('sketsa'): simpan(b + '_garis.jpg', garis(z, n, x.shape[1] / 1920))
            else:
                simpan(b + '_z.jpg', np.where(langit, 0, 1 - np.clip(np.log(np.clip(z, 150, 6e4) / 150) / np.log(400), 0, 1) * .98))
                m = n * .5 + .5; m[langit] = 0; simpan(b + '_n.jpg', m); ao = chan(c, 'Ambient Occlusion')[..., 0]; ao = np.where(langit, 0, np.clip(ao, .02, 1)); simpan(b + '_ao.jpg', ao)
    open(b + '.ok', 'w').close(); os.remove(p); return os.path.basename(b)
if __name__ == '__main__':
    d = sys.argv[1]; g = lambda k, v=None: sys.argv[sys.argv.index('--' + k) + 1] if '--' + k in sys.argv else v; tanda = g('sampai'); jalan = {}; n = 0
    with ProcessPoolExecutor(int(g('kerja', 4))) as ex:
        while True:
            habis = not tanda or os.path.exists(f'{d}/{tanda}')
            for p in sorted(glob.glob(f'{d}/[a-z]*.exr')):
                if p not in jalan: jalan[p] = ex.submit(olah, p)
            for p in [p for p, v in jalan.items() if v.done()]: jalan.pop(p).result(); n += 1
            if habis and not jalan and not glob.glob(f'{d}/[a-z]*.exr'): break
            time.sleep(1)
    print('[olah] selesai', n)
