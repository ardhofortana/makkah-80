"""Papan cerita film proses: panel contoh 1920x1080 dari bahan asli, lalu satu lembar ringkasan.
  python breakdown/papan.py [riset peta sketsa ...]   (tanpa argumen: semua yang bahannya ada)
Bahan: DEM dan OSM (cache/), gambar riset (refs/img), animatic, cache/bk/lapis (breakdown/lapis.py), frame film final."""
import json, os, sys, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as ni
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + '/pipeline/look', R + '/source']
from common import read_exr, chan, OIDN
BK = os.environ.get('BK', R + '/cache/bk'); LP, FN, OUT = BK + '/lapis', os.environ['FINAL'], BK + '/papan'
os.makedirs(OUT, exist_ok=True); W, H = 1920, 1080
F = lambda n, s: ImageFont.truetype(f'/usr/share/fonts/opentype/inter/{n}.otf', s)
TAHAP = ['Riset', 'Data peta', 'Sketsa', 'Low poly', 'Model detail', 'Bahan', 'Simulasi', 'Cahaya', 'Warna', 'Hasil akhir']
no = lambda t: 1 + round(t * 24)
buka = lambda p: Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS)
final = lambda t: buka(f'{FN}/{t:g}.png')
arr = lambda im: np.asarray(im, np.float32) / 255
gbr = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1'))

def label(im, i, sub='', kertas=False, kuat=.62):
    """Nama tahap kiri bawah dan garis kemajuan tipis: contoh teks layar."""
    a = arr(im); y = np.clip((np.arange(H) - 780) / 300, 0, 1)[:, None, None] ** 1.5; x = np.clip(1.25 - np.arange(W) / 1300, 0, 1)[None, :, None]
    m = kuat * y * x; w = (34, 32, 36) if kertas else (255, 255, 255)
    im = gbr(a * (1 - 1.5 * np.minimum(m, .6)) + 1.5 * np.minimum(m, .6) * np.array([.945, .925, .885], 'f4') if kertas else a * (1 - m)); d = ImageDraw.Draw(im, 'RGBA')
    d.text((84, 912), TAHAP[i], font=F('InterDisplay-SemiBold', 58), fill=w + (255,))
    if sub: d.text((86, 984), sub, font=F('Inter-Regular', 27), fill=w + (215,))
    n = len(TAHAP); g = 8; b = (W - 168 - g * (n - 1)) / n
    for k in range(n): x0 = 84 + k * (b + g); d.rectangle((x0, 1040, x0 + b, 1043), fill=w + (235 if k <= i else 70,))
    return im

def tonemap(c, e=1.0): return np.clip(1 - np.exp(-np.maximum(c, 0) * e), 0, 1) ** (1 / 2.2)
_dn = None
def lapis(j, t):
    c = read_exr(f'{LP}/{j}_{no(t):04d}.exr'); return c
def bersih(c):
    global _dn; _dn = _dn or OIDN()
    return _dn.beauty(chan(c, 'Combined').astype('f4'), chan(c, 'Denoising Albedo').astype('f4'), chan(c, 'Denoising Normal').astype('f4'))
def clay(t):
    x = bersih(lapis('clay', t)); g = x @ np.array([.2126, .7152, .0722], 'f4'); g = g / np.percentile(g, 97) * .82
    return np.clip(g, 0, 1)[..., None] ** (1 / 2.2) * np.array([1.0, .985, .955], 'f4')
def rangka(t):
    """Garis rangka di atas bentuk gelap; bagian yang garisnya sangat rapat diredam supaya bentuknya tetap terbaca."""
    c = chan(lapis('rangka', t), 'Combined'); w = np.clip(c[..., 2] / 1.2, 0, 1); g = clay(t)[..., 0]
    p = ni.gaussian_filter(w, 5); w = np.clip(w - .55 * p, 0, 1) * (1 - .45 * p) + .10 * p
    o = np.array([.030, .050, .080], 'f4') + (g[..., None] ** 1.6) * np.array([.085, .125, .17], 'f4')
    return np.clip(o + (w * (.45 + .85 * g))[..., None] * np.array([.42, .80, 1.0], 'f4'), 0, 1)
def garis(c):
    """Garis tepi dari kedalaman dan arah permukaan clay."""
    z = np.log(np.maximum(chan(c, 'Depth')[..., 0], 1)); n = chan(c, 'Normal'); z = np.minimum(z, 12)
    lap = np.abs(ni.convolve(z, np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], 'f4'))) / .02
    dn = sum(np.hypot(ni.sobel(n[..., k], 0), ni.sobel(n[..., k], 1)) for k in range(3)) / 5
    return np.clip(np.maximum(lap, dn - .15), 0, 1)
def sekat(a, b, x, miring=0, tebal=3):
    """Wipe: a di kiri, b di kanan, garis pemisah putih di x (miring px dari atas ke bawah)."""
    yy, xx = np.mgrid[0:H, 0:W]; s = xx - (x + miring * (.5 - yy / H)); m = np.clip(s + .5, 0, 1)[..., None]
    o = a * (1 - m) + b * m; g = np.clip(tebal / 2 + .5 - np.abs(s), 0, 1)[..., None]; return o * (1 - g) + g

def riset():
    im = Image.new('RGB', (W, H), (22, 19, 16)); d = ImageDraw.Draw(im); A = R + '/refs/img/'
    def kartu(p, x, y, w, h, cap, bagian=(0, 0, 1, 1), pos=.5):
        """bagian: potongan sumber (x0, y0, x1, y1) 0-1, untuk membuang bingkai foto."""
        s = Image.open(A + p).convert('RGB'); s = s.crop(tuple(round(q * z) for q, z in zip(bagian, s.size * 2))); k = max(w / s.width, h / s.height)
        s = s.resize((round(s.width * k) + 1, round(s.height * k) + 1), Image.LANCZOS)
        a, b = (s.width - w) // 2, int((s.height - h) * pos); im.paste(s.crop((a, b, a + w, b + h)), (x, y)); d.text((x, y + h + 9), cap, font=F('Inter-Regular', 20), fill=(196, 186, 172))
    kartu('arsip/lukisan_akhir_abad19_khalili_mss1169.webp', 84, 60, 864, 484, 'Lukisan Masjidil Haram, akhir abad ke-19. Khalili Collections')
    kartu('arsip/1880_panorama_sadiq_bey.jpg', 972, 60, 864, 484, 'Panorama Makkah, 1880. Muhammad Sadiq Bey', (.112, .215, .888, .80), .6)
    kartu('arsip/1880_kabah_sadiq_bey.jpg', 84, 596, 420, 250, "Ka'bah, 1880. Muhammad Sadiq Bey", (.17, .12, .83, .90), .75)
    kartu('arsip/1969_masjid_al_haram.jpg', 528, 596, 420, 250, '1969. Wikimedia Commons', pos=.95)
    kartu('modern/2023_nasa_iss069.jpg', 972, 596, 420, 250, 'Dari stasiun antariksa, 2023. NASA', pos=.42)
    kartu('modern/drone_0106.5.jpg', 1416, 596, 420, 250, 'Cuplikan video drone, 2025')
    return label(im, 0, 'Lukisan, foto lama, dan foto satelit')

def peta():
    from lib.coords import to_scene
    k = 2; w, h = W * k, H * k; m = 1.55 / k; cx, cy = 60, -160                      # meter per piksel; pusat pandang
    P = lambda x, y: ((x - cx) / m + w / 2, h / 2 - (y - cy) / m)
    D = np.load(R + '/cache/dem_srtm.npz'); X = cx + (np.arange(w) - w / 2) * m; Y = cy - (np.arange(h) - h / 2) * m
    z = ni.gaussian_filter(D['z'], 1.2); co = np.stack(np.meshgrid((D['y0'] - Y) / D['dx'], (X - D['x0']) / D['dx'], indexing='ij')); z = ni.map_coordinates(z, co, order=3)
    gz = np.hypot(*np.gradient(z)) + 1e-6
    def iso(s, t): v = z / s; return np.clip(t - np.abs(v - np.round(v)) * s / gz + .5, 0, 1)
    dx, dy = np.gradient(z)[1] / m, np.gradient(z)[0] / m; sh = np.clip(.5 - .55 * dx - .55 * dy, 0, 1)
    a = np.array([.055, .085, .115], 'f4') * (.55 + .9 * sh[..., None])
    a = a + (iso(10, 1.0) * .20)[..., None] * np.array([.55, .8, .95], 'f4') + (iso(50, 1.8) * .38)[..., None] * np.array([.6, .85, 1], 'f4')
    im = gbr(a); d = ImageDraw.Draw(im, 'RGBA'); xy = lambda g: [P(*to_scene(q['lat'], q['lon'])) for q in g]
    for e in json.load(open(R + '/cache/osm_roads.json'))['elements']:
        if 'geometry' in e and len(e['geometry']) > 1:
            t = e['tags'].get('highway', ''); g = t.startswith(('motorway', 'trunk', 'primary', 'secondary')); d.line(xy(e['geometry']), fill=(235, 180, 95, 150 if g else 55), width=5 if g else 2)
    for e in json.load(open(R + '/cache/osm_buildings.json'))['elements']:
        if 'geometry' in e and len(e['geometry']) > 2: p = xy(e['geometry']); d.polygon(p, fill=(140, 200, 230, 40)); d.line(p + [p[0]], fill=(170, 220, 245, 190), width=2)
    for e in json.load(open(R + '/cache/osm_haram.json'))['elements']:
        for g in ([e['geometry']] if 'geometry' in e else [q['geometry'] for q in e.get('members', []) if 'geometry' in q]):
            if len(g) > 1: d.line(xy(g), fill=(255, 236, 200, 225), width=4)
    x, y = P(0, 0); d.ellipse((x - 26, y - 26, x + 26, y + 26), outline=(255, 210, 120, 255), width=5)
    return label(im.resize((W, H), Image.LANCZOS), 1, 'Ketinggian tanah, jalan, dan tapak bangunan yang sebenarnya')

def sketsa_a(t, sampai=1.0):
    c = lapis('clay', t); g = garis(c); r = np.random.default_rng(4); hl = lambda s, q: ni.gaussian_filter(r.standard_normal((H, W)).astype('f4'), s) * s * q
    yy, xx = np.mgrid[0:H, 0:W].astype('f4'); g = np.maximum(ni.map_coordinates(g, [yy + hl(14, 2.2), xx + hl(14, 2.2)], order=1), .6 * ni.map_coordinates(g, [yy + hl(22, 4), xx + hl(22, 4)], order=1))
    s = bersih(c) @ np.array([.2126, .7152, .0722], 'f4'); s = np.clip(1 - s / np.percentile(s, 80), 0, 1); ar = .5 + .5 * np.sin((xx + yy) * .62 + hl(30, 1.5)); ars = np.clip(s * 1.5 - .45, 0, 1) * ar * .5
    bt = np.clip(.78 + hl(.8, .55), .25, 1); m = np.clip((sampai * 1.25 - (xx / W * .8 + yy / H * .2) + hl(40, .18)) / .12, 0, 1)
    tinta = np.clip(g * .95 + ars, 0, 1) * bt * m; k = np.array([.945, .925, .885], 'f4') + (hl(1.2, .012) + hl(60, .02))[..., None]
    return k * (1 - tinta[..., None]) + np.array([.16, .15, .16], 'f4') * tinta[..., None]
def sketsa():
    im = gbr(sketsa_a(46.5, .72)); return label(im, 2, 'Garis tepi model 3D, digambar seperti pensil', kertas=True, kuat=.8)
def kotak(): return label(buka(f'{BK}/gb/f_{no(46.5):04d}.png'), 3, 'Menguji kamera dan urutan zaman dengan bentuk polos')
def model(): return label(gbr(sekat(rangka(46.5), clay(46.5), 960, 260)), 4, 'Dari rangka ke model yang detail')
def bahan(): return label(gbr(sekat(clay(28.4), arr(final(28.4)), 960, 260)), 5, 'Kain, batu, kayu, dan busana')
def cahaya():
    t = 78.5; c = lapis('clay', t); z = chan(c, 'Depth')[..., 0]; ada = z < 1e5; g = np.log(np.clip(z, 1, 1e5)); lo, hi = np.percentile(g[ada], (1, 97))
    k = np.clip((hi - g) / (hi - lo), 0, 1) ** .9 * ada; zz = np.array([.05, .06, .09], 'f4') * (1 - k[..., None]) + np.array([.93, .90, .84], 'f4') * k[..., None]
    n = chan(c, 'Normal'); nn = (n * .5 + .5) * np.array([.86, .86, .98], 'f4'); nn = nn * .78 + nn.mean(-1, keepdims=True) * .22; nn[~ada] = (.09, .09, .13)
    ao = np.clip(ni.gaussian_filter(chan(c, 'Ambient Occlusion')[..., 0], .7), 0, 1) ** 1.2 * ada; ao = np.array([.06, .06, .07], 'f4') + ao[..., None] * np.array([.80, .78, .74], 'f4')
    out = zz
    for i, l in enumerate((nn, ao, mentah(t))): out = sekat(out, l, W * (i + 1) / 4, 240)
    return label(gbr(out), 7, 'Kedalaman, arah permukaan, bayangan, lalu lampu dan langit', kuat=.86)
def mentah(t): return tonemap(bersih(lapis('asli', t)), 1.6)
def simulasi(): return label(gbr(sekat(clay(9), arr(final(9)), 960, 260)), 6, 'Runtuhan dan debu dihitung dengan fisika')
def warna(): return label(gbr(sekat(mentah(78.5), arr(final(78.5)), 960, 260)), 8, 'Kabut, langit, dan warna senja')
def hasil(): return final(85)
SEMUA = [riset, peta, sketsa, kotak, model, bahan, simulasi, cahaya, warna, hasil]
GERAK = [('0-3', 'Gambar riset muncul satu per satu, kamera mendekat pelan ke panorama 1880.'),
         ('3-6', "Garis ketinggian, jalan, dan bangunan tergambar dari pusat, lalu mendekat ke Ka'bah."),
         ('6-9', 'Pensil menggambar halaman masjid dari kiri ke kanan.'),
         ('9-12', 'Sketsa berubah jadi bentuk polos. Mulai di sini kamera bergerak seperti di film.'),
         ('12-15', 'Bentuk polos jadi rangka garis, lalu garis putih menyapu ke model detail.'),
         ('15-18', 'Sapuan yang sama mengubah model polos jadi kain, batu, dan kayu.'),
         ('18-21', 'Rumah runtuh sebagai model polos, lalu bahan dan debunya masuk.'),
         ('21-23,5', 'Lapisan cahaya bergeser bergantian di bidikan senja.'),
         ('23,5-26', 'Dari render mentah ke warna senja.'),
         ('26-30', 'Film akhir layar penuh tanpa teks, kamera mengorbit pelan.')]
def lembar():
    w, h, g, k = 1160, 652, 40, 118; s = Image.new('RGB', (2 * w + 3 * g, 5 * (h + k) + g + 10), (246, 244, 240)); d = ImageDraw.Draw(s)
    for i, f in enumerate(SEMUA):
        p = f'{OUT}/{i + 1:02d}_{f.__name__}.jpg'
        if not os.path.exists(p): continue
        x, y = g + (i % 2) * (w + g), g + (i // 2) * (h + k); s.paste(Image.open(p).resize((w, h), Image.LANCZOS), (x, y))
        a, b = GERAK[i]; a = f'Detik {a}'.replace('-', '–'); d.text((x, y + h + 12), a, font=F('Inter-SemiBold', 26), fill=(150, 88, 30)); d.text((x, y + h + 46), b, font=F('Inter-Regular', 25), fill=(40, 37, 34))
        assert d.textlength(b, font=F('Inter-Regular', 25)) <= w, b
    s.save(f'{BK}/papan_cerita.jpg', quality=90); print('lembar', s.size)

if __name__ == '__main__':
    for i, f in enumerate(SEMUA):
        if len(sys.argv) > 1 and f.__name__ not in sys.argv[1:]: continue
        f().save(f'{OUT}/{i + 1:02d}_{f.__name__}.jpg', quality=93); print(f.__name__, 'ok', flush=True)
    lembar()
