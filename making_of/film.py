"""Film proses 30 detik (720 frame, 24 fps): menyusun riset, peta, sketsa, low poly, rangka, clay, lapisan cahaya, dan klip grading.
  python making_of/film.py --w 1920 --f 0-719 --out DIR [--kerja 4]      # DIR/f_0000.jpg (atau .png dengan --png)
Bahan: LAPIS (hasil making_of/layers.py + process_layers.py + low/), KLIP (klip1..3 = frame grading pemilik), refs/img, cache/dem_srtm.npz, cache/osm_*.json.
Semua bidikan 3D memakai kamera film asli, jadi lapisan menempel tepat. Peta waktu ada di JADWAL."""
import functools, glob, json, os, sys, numpy as np, cv2
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + '/source']
LAPIS, KLIP = os.environ.get('LAPIS', R + '/cache/bk/lapis4k'), os.environ.get('KLIP', R + '/cache/bk/klip')
g_ = lambda k, d=None: sys.argv[sys.argv.index('--' + k) + 1] if '--' + k in sys.argv else d
W = int(g_('w', 1920)); H = W * 9 // 16; U = W / 1920; cv2.setNumThreads(1)
f32 = lambda *a: np.array(a, np.float32)
JADWAL = [(0, 'Research', 'Paintings, early photographs and satellite images'), (3, 'Map data', 'Real terrain, roads and building footprints'),
          (6, 'Sketch', 'Edges of the 3D model, drawn like pencil'), (9, 'Low poly', 'Testing the camera and timeline with simple shapes'),
          (12, 'Detailed model', 'From wireframe to finished geometry'), (15, 'Materials', 'Fabric, stone, wood and clothing'),
          (18, 'Simulation', 'Collapse and dust, driven by physics'), (21, 'Lighting', 'Depth, surface direction, shadows, then lights and sky'),
          (23.5, 'Color grade', 'From raw render to final grade'), (26, None, None), (30, None, None)]
# ------------------------------------------------------------------------------------------------- alat
def mulus(x): x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)
def antara(s, a, b): return float(mulus((s - a) / (b - a)))
def buka(p, abu=False):
    im = cv2.imread(p, cv2.IMREAD_GRAYSCALE if abu else cv2.IMREAD_COLOR)
    if im is None: raise FileNotFoundError(p)
    if im.shape[1] != W: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC)
    im = im.astype(np.float32) / 255; return im if abu else im[..., ::-1]
def lap(nama, f, jenis, abu=True): return buka(f'{LAPIS}/{nama}_{f:04d}_{jenis}.jpg', abu)
@functools.lru_cache(8)
def p97(nama):
    """Persentil terang tiap frame, dihaluskan garis lurus supaya clay tidak berkedip."""
    d = sorted((int(p[-9:-5]), json.load(open(p))['p97']) for p in glob.glob(f'{LAPIS}/{nama}_*.json')); x, y = np.array(d).T
    return dict(d), (np.polyfit(x, y, 1 if len(x) > 3 else 0))
def clay(nama, f):
    q, c = p97(nama); g = lap(nama, f, 'g') ** 2 / .6 * (q[f] / np.polyval(c, f)); return np.clip(g * .82, 0, 1) ** (1 / 2.2)
WARNA_CLAY = f32(1, .985, .955)
def clay3(nama, f): return clay(nama, f)[..., None] * WARNA_CLAY
def sekat(a, b, x, miring=260, tebal=3):
    """a di kiri, b di kanan garis putih; x dalam piksel 1920 pada tengah layar."""
    if x >= 1920 + miring: return a
    if x <= -miring: return b
    s = np.arange(W, dtype=np.float32)[None, :] - (x + miring * (.5 - (np.arange(H, dtype=np.float32) + .5) / H))[:, None] * U
    m = np.clip(s + .5, 0, 1)[..., None]; o = a + (b - a) * m; g = np.clip(tebal * U / 2 + .5 - np.abs(s), 0, 1)[..., None]; return o + (1 - o) * g
def sapu(s, a, b, tahan=False):
    """Posisi garis dari kanan ke kiri antara detik a dan b. tahan: melambat di tengah supaya kedua sisi sempat dibandingkan."""
    p = np.clip((s - a) / (b - a), 0, 1)
    if tahan: q = 2 * p - 1; p = .5 + .5 * (.42 * q + .58 * q ** 5)
    else: p = mulus(p)
    return 1920 + 262 - (1920 + 524) * float(p)
# ------------------------------------------------------------------------------------------------- teks
F = functools.lru_cache(64)(lambda n, s: ImageFont.truetype(f'/usr/share/fonts/opentype/inter/{n}.otf', s))
@functools.lru_cache(32)
def teks(isi, font, px):
    f = F(font, round(px * U)); b = f.getbbox(isi); im = Image.new('L', (b[2] + 8, b[3] + 8)); ImageDraw.Draw(im).text((2, 2), isi, font=f, fill=255); return np.asarray(im, np.float32) / 255
def tempel(o, m, x, y, warna, a):
    """Tempel topeng m di (x, y) piksel keluaran (boleh pecahan) dengan warna dan kepekatan a."""
    if a <= 0: return
    h, w = m.shape; x0, y0 = int(np.floor(x)), int(np.floor(y)); m = cv2.warpAffine(m, f32([1, 0, x - x0], [0, 1, y - y0]), (w + 1, h + 1)); h, w = m.shape
    X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, W), min(y0 + h, H)
    if X1 <= X0 or Y1 <= Y0: return
    q = m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None] * a; o[Y0:Y1, X0:X1] += (warna - o[Y0:Y1, X0:X1]) * q
@functools.lru_cache(32)
def bayangan(isi, font, px): r = round(14 * U); return np.clip(cv2.GaussianBlur(np.pad(teks(isi, font, px), r * 2), (0, 0), 6 * U) * 1.5, 0, 1), r * 2
def tulisan(o, isi, font, px, x, y, warna, a, gelap):
    if a > 0 and gelap > 0: b, r = bayangan(isi, font, px); tempel(o, b, x - r, y - r, 0., a * gelap)
    tempel(o, teks(isi, font, px), x, y, warna, a)
@functools.lru_cache(2)
def teduh():
    y = np.clip((np.arange(H) / U - 760) / 320, 0, 1)[:, None] ** 1.4; x = np.clip(1.25 - np.arange(W) / U / 1300, 0, 1)[None, :]; return (y * x).astype(np.float32)[..., None]
def label(o, s):
    i = max(k for k, q in enumerate(JADWAL) if s >= q[0]); t0, judul, ket = JADWAL[i]; t1 = JADWAL[i + 1][0] if i + 1 < len(JADWAL) else 30
    akhir = 1 - antara(s, 25.75, 26.15); kertas = float(np.clip(antara(s, 5.95, 6.35) - antara(s, 8.75, 9.15), 0, 1))
    kuat = {7: .86}.get(i, .70) * akhir
    kuat *= 1 - antara(s, 5.66, 5.86) + antara(s, 6.30, 6.60) - antara(s, 8.76, 8.96) + antara(s, 9.40, 9.70)   # tanpa teduh selama sapuan kertas
    if akhir <= 0: return o
    dasar = f32(.945, .925, .885) * kertas; o += (dasar - o) * teduh() * (kuat + .18 * kertas * antara(s, 6.30, 6.60)); w = 1 - kertas * (1 - f32(.13, .125, .14))
    if judul:
        a = antara(s, t0 + .05, t0 + .40) * (1 - antara(s, t1 - .22, t1 - .02)); dy = (1 - antara(s, t0 + .05, t0 + .55)) * 14
        tulisan(o, judul, 'InterDisplay-SemiBold', 58, 82 * U, (910 + dy) * U, w, a, .45 * (1 - kertas))
        b = antara(s, t0 + .15, t0 + .55) * (1 - antara(s, t1 - .22, t1 - .02)); tulisan(o, ket, 'Inter-Regular', 27, 84 * U, (982 + dy * 1.4) * U, w, b * .9, .55 * (1 - kertas))
    n = 9; c = 8; L = (1752 - c * (n - 1)) / n
    for k in range(n):
        q0, q1 = JADWAL[k][0], JADWAL[k + 1][0]; isi = np.clip((s - q0) / (q1 - q0), 0, 1); x0 = 84 + k * (L + c); Y0, Y1 = round(1040 * U), round(1043 * U)
        for (u, v, al) in ((x0, x0 + L, .27), (x0, x0 + L * isi, .92)):
            u, v = u * U, v * U
            if v - u < .5: continue
            A, B = int(u), int(np.ceil(v)); m = np.clip(np.minimum(np.arange(A, B) + 1 - u, v - np.arange(A, B)), 0, 1)[None, :, None] * al * akhir; o[Y0:Y1, A:B] += (w - o[Y0:Y1, A:B]) * m
    return o
# ------------------------------------------------------------------------------------------------- 1. riset
KARTU = [('archive/lukisan_akhir_abad19_khalili_mss1169.webp', 84, 60, 864, 484, 'Masjid al-Haram, late 19th-century painting. Khalili Collections', (0, 0, 1, 1), .5),
         ('archive/1880_panorama_sadiq_bey.jpg', 972, 60, 864, 484, 'Panorama of Makkah, 1880. Muhammad Sadiq Bey', (.112, .215, .888, .80), .6),
         ('archive/1880_kabah_sadiq_bey.jpg', 84, 596, 420, 250, "The Ka'bah, 1880. Muhammad Sadiq Bey", (.17, .12, .83, .90), .75),
         ('archive/1969_masjid_al_haram.jpg', 528, 596, 420, 250, '1969. Wikimedia Commons', (0, 0, 1, 1), .95),
         ('modern/2023_nasa_iss069.jpg', 972, 596, 420, 250, 'From the Space Station, 2023. NASA', (0, 0, 1, 1), .42),
         ('modern/drone_0106.5.jpg', 1416, 596, 420, 250, 'Drone footage, 2025', (0, 0, 1, 1), .5)]
@functools.lru_cache(8)
def kartu(i):
    p, x, y, w, h, cap, b, pos = KARTU[i]; s = Image.open(R + '/refs/img/' + p).convert('RGB'); s = s.crop(tuple(round(q * z) for q, z in zip(b, s.size * 2)))
    k = max(w / s.width, h / s.height); cw, ch = w / k, h / k; a, t = (s.width - cw) / 2, (s.height - ch) * pos; s = s.crop((round(a), round(t), round(a + cw), round(t + ch)))
    n = 2 if W > 1920 else 1; s = s.resize((round(w * U * (1.6 if i == 1 else 1)) , round(h * U * (1.6 if i == 1 else 1))), Image.LANCZOS)
    c = Image.new('L', (w * 4, 40)); ImageDraw.Draw(c).text((0, 2), cap, font=F('Inter-Regular', 40 * 2 // 2), fill=255); c = c.crop((0, 0, c.width, 40)); f = F('Inter-Regular', 60)
    b = f.getbbox(cap); c = Image.new('L', (b[2] + 6, b[3] + 6)); ImageDraw.Draw(c).text((0, 0), cap, font=f, fill=255)
    return np.asarray(s, np.float32) / 255, np.asarray(c, np.float32) / 255
def riset(s):
    o = np.empty((H, W, 3), np.float32); o[:] = f32(.086, .074, .063); z = antara(s, 1.35, 3.35); zoom = (1 + .035 * s / 3) * np.exp(np.log(2.05) * z); fx, fy = 960 + (1404 - 960) * z / 1, 540 + (302 - 540) * z
    for i, (_, x, y, w, h, _, _, _) in enumerate(KARTU):
        a = antara(s, .02 + .15 * i, .42 + .15 * i)
        if a <= 0: continue
        im, cap = kartu(i); red = 1 - .75 * antara(s, 1.9, 2.8) * (i != 1); dy = (1 - a) * 26
        k = zoom * w * U / im.shape[1]; X, Y = (960 + (x - fx) * zoom) * U, (540 + (y + dy - fy) * zoom) * U
        M = f32([k, 0, X], [0, k, Y]); v = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC if k > 1 else cv2.INTER_LINEAR); m = cv2.warpAffine(np.ones(im.shape[:2], np.float32), M, (W, H))[..., None]
        o += (np.clip(v, 0, 1) * red - o * m) * a * 1.0 if False else a * (np.clip(v, 0, 1) * red + (f32(.086, .074, .063) * (1 - red) - o) * m)
        kc = zoom * 20 / 60 * U; Mc = f32([kc, 0, X], [0, kc, Y + (h * zoom + 9 * zoom) * U]); c = cv2.warpAffine(cap, Mc, (W, H), flags=cv2.INTER_AREA if kc < 1 else cv2.INTER_LINEAR)[..., None]
        o += (f32(.77, .73, .675) - o) * c * a * (1 - antara(s, 1.7, 2.4))
    return o
# ------------------------------------------------------------------------------------------------- 2. peta
MASJID = {103914569, 315911894, 473301379, 136524020, 136524024, 925367096, 967545523, 967545704}   # Ka'bah, Hijr, Maqam, Safa, Marwa, atap masjid
@functools.lru_cache(1)
def data_peta():
    from lib.coords import to_scene
    P = lambda g: np.array([to_scene(q['lat'], q['lon']) for q in g], np.float64); J = lambda n: json.load(open(f'{R}/cache/osm_{n}.json'))['elements']
    jalan, rumah, haram = [], [], []
    for e in J('roads'):
        if len(e.get('geometry', [])) > 1: t = e['tags'].get('highway', ''); jalan.append((P(e['geometry']), t.startswith(('motorway', 'trunk', 'primary', 'secondary'))))
    for e in J('buildings'):
        if len(e.get('geometry', [])) > 2: (haram.append((P(e['geometry']), False)) if e['id'] in MASJID else rumah.append(P(e['geometry'])))
    for e in J('haram'):
        if 'geometry' in e and (e['id'] in MASJID or 'highway' in e.get('tags', {})): haram.append((P(e['geometry']), 'highway' in e['tags']))
    D = np.load(R + '/cache/dem_srtm.npz'); z = cv2.GaussianBlur(D['z'], (0, 0), 1.2); return jalan, rumah, haram, z, float(D['x0']), float(D['y0']), float(D['dx'])
def peta(s):
    jalan, rumah, haram, Z, x0, y0, dx = data_peta(); q = (s - 2.7) / 3.5; e = .25 * q + .75 * antara(s, 3.6, 6.1); mpp = np.exp(np.log(2.05) + (np.log(.42) - np.log(2.05)) * e) / U
    w = min(1, max(0, (2.05 - mpp * U) / 1.63)); cx, cy = 60 * (1 - w) + 14 * w, -160 * (1 - w) - 20 * w
    X = (cx + (np.arange(W, dtype=np.float32) - W / 2 + .5) * mpp); Y = (cy - (np.arange(H, dtype=np.float32) - H / 2 + .5) * mpp); r = np.hypot(X[None, :] - 0, Y[:, None] - 0)
    z = cv2.remap(Z, np.broadcast_to((X - x0) / dx, (H, W)).astype(np.float32), np.broadcast_to(((y0 - Y) / dx)[:, None], (H, W)).astype(np.float32), cv2.INTER_CUBIC)
    z = cv2.GaussianBlur(z, (0, 0), max(1.0, 5 / mpp)); gy, gx = np.gradient(z); gz = np.hypot(gx, gy) + 1e-5; sh = np.clip(.5 - .55 * gx / mpp - .55 * gy / mpp, 0, 1)
    iso = lambda st, t: np.clip(t * U * .5 + .5 - np.abs(z / st - np.round(z / st)) * st / gz, 0, 1)
    dep = lambda a, b, v=2600: v * mulus((s - a) / (b - a)) * 1.15; lunak = lambda R0, t=160: np.clip((R0 - r) / t, 0, 1); muka = lambda R0, t=130: np.exp(-((r - R0 + t) / t) ** 2) * (R0 > 10)
    k, j, b = dep(2.75, 4.0), dep(3.25, 4.5), dep(3.55, 4.8)
    o = f32(.050, .078, .105) * (.55 + .9 * sh[..., None]) * (.25 + .75 * lunak(k, 500))[..., None]
    o += ((iso(10, 1.1) * .20 + iso(50, 1.9) * .34) * lunak(k) * (1 + 1.6 * muka(k)))[..., None] * f32(.58, .83, 1)
    T = 16; pix = lambda p: np.round(np.stack([(p[:, 0] - cx) / mpp + W / 2 - .5, H / 2 - .5 - (p[:, 1] - cy) / mpp], 1) * T).astype(np.int32); sh4 = 4; tampak = lambda p: (np.abs(p[:, 0] - cx).min() < W * mpp * .75 or np.ptp(p[:, 0]) > 200) and (np.abs(p[:, 1] - cy).min() < H * mpp * .9 or np.ptp(p[:, 1]) > 200)
    lb = lambda v: max(1, int(round(v * U * (1.9 / (mpp * U)) ** .35)))
    def garis(L, t, tutup=False):
        m = np.zeros((H, W), np.uint8)
        for p in L:
            if tampak(p): cv2.polylines(m, [pix(p)], tutup, 255, lb(t), cv2.LINE_AA, sh4)
        return m.astype(np.float32) / 255
    kecil, besar = garis([p for p, x in jalan if not x], 1), garis([p for p, x in jalan if x] + [p for p, x in haram if x], 2.4)
    o += (kecil * .22 * lunak(j) * (1 + muka(j)) + besar * .55 * lunak(j) * (1 + .7 * muka(j)))[..., None] * f32(.95, .72, .38)
    isi = np.zeros((H, W), np.uint8); [cv2.fillPoly(isi, [pix(p)], 255, cv2.LINE_AA, sh4) for p in rumah if tampak(p)]; isi = isi.astype(np.float32) / 255
    o += ((isi * .15 + garis(rumah, 1.1, True) * .60) * lunak(b) * (1 + 1.2 * muka(b)))[..., None] * f32(.62, .85, 1)
    h = garis([p for p, x in haram if not x], 1.7) * antara(s, 4.3, 5.1); o += (f32(1, .90, .70) - o) * (h * .85)[..., None]
    for t0 in (4.55, 5.05):                                     # cincin penanda di Ka'bah
        v = (s - t0) / 1.1
        if 0 < v < 1: R0 = 14 + 150 * mulus(v) ** .7; o += (np.clip(1.6 * U * .8 + .5 - np.abs(r - R0) / mpp, 0, 1) * (1 - v) ** 1.3)[..., None] * f32(1, .80, .45)
    return np.clip(o, 0, 1)
# ------------------------------------------------------------------------------------------------- 3. sketsa
@functools.lru_cache(6)
def derau(v):
    r = np.random.default_rng(40 + v)
    def h(s, q, d=1): a = r.standard_normal((H // d + 1, W // d + 1)).astype(np.float32); a = cv2.GaussianBlur(a, (0, 0), s * U / d); a *= q / a.std(); return cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC) if d > 1 else a[:H, :W]
    d = 4 if U >= 1 else 2; return dict(x1=h(14, .8 * U, d), y1=h(14, .8 * U, d), x2=h(22, 1.6 * U, d), y2=h(22, 1.6 * U, d), butir=h(.8, .22), arsir=h(30, .7, d))
@functools.lru_cache(1)
def kertas():
    r = np.random.default_rng(9); a = cv2.GaussianBlur(r.standard_normal((H, W)).astype(np.float32), (0, 0), 1.2 * U); b = cv2.resize(cv2.GaussianBlur(r.standard_normal((H // 8, W // 8)).astype(np.float32), (0, 0), 7 * U), (W, H), interpolation=cv2.INTER_CUBIC)
    t = cv2.resize(cv2.GaussianBlur(r.standard_normal((H // 8, W // 8)).astype(np.float32), (0, 0), 5 * U), (W, H), interpolation=cv2.INTER_CUBIC); return f32(.945, .925, .885) + (a / a.std() * .006 + b / b.std() * .005)[..., None], t / t.std() * .045
def sketsa(s):
    n = round((s - 6) * 24); f = 985 + n; f = max(f, 985); D = derau((n // 3) % 4); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); G = lap('sketsa', f, 'garis')
    g = np.maximum(cv2.remap(G, xx + D['x1'], yy + D['y1'], cv2.INTER_LINEAR), .6 * cv2.remap(G, xx + D['x2'], yy + D['y2'], cv2.INTER_LINEAR))
    b = np.clip(1 - clay('sketsa', f) ** 2.2 / .60, 0, 1); ar = .5 + .5 * np.sin((xx + yy) / U * .62 + D['arsir']); ar = np.clip(b * 1.5 - .45, 0, 1) * ar * .5
    K, tepi = kertas(); u = xx / W * .8 + yy / H * .2 + tepi; m = lambda q, t: np.clip((q - u) / t, 0, 1); p = -.12 + 1.55 * float(np.clip((s - 5.98) / 2.25, 0, 1)) ** 1.1
    tinta = np.clip(g * .95 * m(p, .12) + ar * m(p - .13, .16), 0, 1) * np.clip(.78 + D['butir'], .25, 1); return K * (1 - tinta[..., None]) + f32(.16, .15, .16) * tinta[..., None]
# ------------------------------------------------------------------------------------------------- 4-9. bidikan 3D
def low(n): return buka(f'{LAPIS}/low/f_{985 + n - 144:04d}.jpg')
def rangka(f):
    w = lap('rangka', f, 'w'); g = clay('model', f); p = cv2.GaussianBlur(w, (0, 0), 5 * U); w = np.clip(w - .55 * p, 0, 1) * (1 - .45 * p) + .10 * p
    o = f32(.030, .050, .080) + (g[..., None] ** 1.6) * f32(.085, .125, .17); return np.clip(o + (w * (.45 + .85 * g))[..., None] * f32(.42, .80, 1), 0, 1)
def kedalaman(f): k = lap('senja', f, 'z'); d = 150 * np.exp((1 - k / .98) * np.log(400)); t = np.clip(np.log(9000 / d) / np.log(9000 / 700), 0, 1) ** .9 * (k > .004); return f32(.05, .06, .09) + t[..., None] * f32(.88, .84, .75)
def arah(f): n = lap('senja', f, 'n', False); ada = n.max(-1, keepdims=True) > .05; m = n * f32(.86, .86, .98); m = m * .78 + m.mean(-1, keepdims=True) * .22; return np.where(ada, m, f32(.09, .09, .13))
def bayang(f): return f32(.06, .06, .07) + (lap('senja', f, 'ao') ** 1.2)[..., None] * f32(.80, .78, .74)
def mentah(f): return lap('asli', f, 'rgb', False)
def klip(i, f): return buka(f'{KLIP}{i}/{f + 1:04d}.jpg')
def cahaya(s, n):
    f = 1825 + n - 504; x = []
    for i in range(3):                                          # tiga garis masuk dari kanan, berhenti sejenak di 1/4, 2/4, 3/4, lalu keluar ke kiri
        t = 480 * (i + 1); a = antara(s, 21.30 + .16 * i, 22.05 + .16 * i); b = antara(s, 22.62 + .12 * i, 23.36 + .12 * i); x.append(2160 + (t - 2160) * a + (-300 - t) * b - 26 * (s - 22.3) * (a > 0) * (1 - b))
    o = None
    for i, L in enumerate((kedalaman, arah, bayang, mentah)):
        ki, ka = (x[i - 1] if i else -300), (x[i] if i < 3 else 2200)
        if ka <= -240 or ki >= 2160: continue                   # tidak terlihat
        im = L(f); o = im if o is None else sekat(o, im, ki, 240)
    return o
def frame(n):
    s = n / 24
    if s < 3.40: o = riset(s); a = antara(s, 2.85, 3.35); o = o * (1 - a) + peta(s) * a if a > 0 else o
    elif s < 6.0 - .30: o = peta(s)
    elif s < 6.35: o = sekat(peta(s), sketsa(s), sapu(s, 5.70, 6.35))
    elif s < 8.80: o = sketsa(s)
    elif s < 9.45: o = sekat(sketsa(s), low(n), sapu(s, 8.80, 9.45))
    elif s < 11.85: o = low(n)
    elif s < 12.50: o = sekat(low(n), rangka(985 + n - 144), sapu(s, 11.85, 12.50))
    elif s < 12.95: o = rangka(985 + n - 144)
    elif s < 14.55: o = sekat(rangka(985 + n - 144), clay3('model', 985 + n - 144), sapu(s, 12.95, 14.55, True))
    elif s < 15: o = clay3('model', 985 + n - 144)
    elif s < 18: f = 637 + n - 360; o = clay3('kabah', f) if s < 15.75 else klip(3, f - 625) if s >= 17.35 else sekat(clay3('kabah', f), klip(3, f - 625), sapu(s, 15.75, 17.35, True))
    elif s < 21: f = 191 + n - 432; o = clay3('runtuh', f) if s < 18.85 else klip(2, f - 169) if s >= 20.35 else sekat(clay3('runtuh', f), klip(2, f - 169), sapu(s, 18.85, 20.35, True))
    elif s < 23.62: o = cahaya(s, n)
    elif s < 24.80: o = mentah(1825 + n - 504)
    elif s < 26.15: f = 1825 + n - 504; o = sekat(mentah(f), klip(1, f - 1916), sapu(s, 24.80, 26.15, True))
    else: o = klip(1, 1825 + n - 504 - 1916)
    return np.clip(label(o.astype(np.float32).copy(), s), 0, 1)
def tulis(n):
    p = f'{g_("out")}/f_{n:04d}.' + ('png' if '--png' in sys.argv else 'jpg')
    if os.path.exists(p): return n
    a = frame(n); b = (a * 255 + np.random.default_rng(n).random(a.shape[:2] + (1,), np.float32)).clip(0, 255).astype(np.uint8)[..., ::-1]; t = p[:-4] + '.tmp' + p[-4:]
    cv2.imwrite(t, b, [cv2.IMWRITE_JPEG_QUALITY, 97, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444] if p.endswith('jpg') else [cv2.IMWRITE_PNG_COMPRESSION, 2]); os.replace(t, p); return n
if __name__ == '__main__':
    os.makedirs(g_('out'), exist_ok=True); N = []
    for r in g_('f', '0-719').split(','): p = [int(x) for x in r.split('-')]; N += range(p[0], p[-1] + 1)
    with ProcessPoolExecutor(int(g_('kerja', 4))) as ex:
        for i, n in enumerate(ex.map(tulis, N, chunksize=2)):
            if i % 48 == 47: print('[film]', i + 1, 'dari', len(N), flush=True)
    print('[film] selesai', len(N))
