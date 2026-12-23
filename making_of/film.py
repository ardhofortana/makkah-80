"""30-second making-of film (720 frames, 24 fps): composites research, map, sketch, low poly, wireframe, clay, lighting layers and the graded clips.
  python making_of/film.py --w 1920 --f 0-719 --out DIR [--jobs 4]      # DIR/f_0000.jpg (or .png with --png)
Inputs: LAYERS (output of making_of/layers.py + process_layers.py + low/), CLIPS (path prefix: CLIPS1/0001.jpg .. CLIPS3/ = frames of the graded film), refs/img and
PRIVATE_REFS (research images that are not in the repo), cache/dem_srtm.npz, cache/osm_*.json.
All 3D shots use the camera of the real film, so the layers match exactly. The timing is in SCHEDULE.
Layer names on disk are the Indonesian working names: sketsa = sketch, model = detailed model, rangka = wireframe, kabah = the Ka'bah, runtuh = collapse, senja = dusk, asli = raw render;
suffixes: _g grey clay, _garis edge lines, _w wire, _z depth, _n normals, _ao ambient occlusion, _rgb colour."""
import functools, glob, json, os, sys, numpy as np, cv2
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + '/source']
LAYERS, CLIPS = os.environ.get('LAYERS', R + '/cache/bk/lapis4k'), os.environ.get('CLIPS', R + '/cache/bk/klip')
g_ = lambda k, d=None: sys.argv[sys.argv.index('--' + k) + 1] if '--' + k in sys.argv else d
W = int(g_('w', 1920)); H = W * 9 // 16; U = W / 1920; cv2.setNumThreads(1)
f32 = lambda *a: np.array(a, np.float32)
SCHEDULE = [(0, 'Research', 'Paintings, early photographs and satellite images'), (3, 'Map data', 'Real terrain, roads and building footprints'),
          (6, 'Sketch', 'Edges of the 3D model, drawn like pencil'), (9, 'Low poly', 'Testing the camera and timeline with simple shapes'),
          (12, 'Detailed model', 'From wireframe to finished geometry'), (15, 'Materials', 'Fabric, stone, wood and clothing'),
          (18, 'Simulation', 'Collapse and dust, driven by physics'), (21, 'Lighting', 'Depth, surface direction, shadows, then lights and sky'),
          (23.5, 'Color grade', 'From raw render to final grade'), (26, None, None), (30, None, None)]
# ------------------------------------------------------------------------------------------------- tools
def smooth(x): x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)
def ease(s, a, b): return float(smooth((s - a) / (b - a)))
def read_img(p, grey=False):
    im = cv2.imread(p, cv2.IMREAD_GRAYSCALE if grey else cv2.IMREAD_COLOR)
    if im is None: raise FileNotFoundError(p)
    if im.shape[1] != W: im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC)
    im = im.astype(np.float32) / 255; return im if grey else im[..., ::-1]
def layer(name, f, kind, grey=True): return read_img(f'{LAYERS}/{name}_{f:04d}_{kind}.jpg', grey)
@functools.lru_cache(8)
def p97(name):
    """Bright percentile of every frame, smoothed by a straight line so the clay does not flicker."""
    d = sorted((int(p[-9:-5]), json.load(open(p))['p97']) for p in glob.glob(f'{LAYERS}/{name}_*.json')); x, y = np.array(d).T
    return dict(d), (np.polyfit(x, y, 1 if len(x) > 3 else 0))
def clay(name, f):
    q, c = p97(name); g = layer(name, f, 'g') ** 2 / .6 * (q[f] / np.polyval(c, f)); return np.clip(g * .82, 0, 1) ** (1 / 2.2)
CLAY_COLOUR = f32(1, .985, .955)
def clay3(name, f): return clay(name, f)[..., None] * CLAY_COLOUR
def wipe(a, b, x, slant=260, thick=3):
    """a left and b right of a white line; x in 1920-wide pixels at the middle of the screen."""
    if x >= 1920 + slant: return a
    if x <= -slant: return b
    s = np.arange(W, dtype=np.float32)[None, :] - (x + slant * (.5 - (np.arange(H, dtype=np.float32) + .5) / H))[:, None] * U
    m = np.clip(s + .5, 0, 1)[..., None]; o = a + (b - a) * m; g = np.clip(thick * U / 2 + .5 - np.abs(s), 0, 1)[..., None]; return o + (1 - o) * g
def sweep(s, a, b, hold=False):
    """Line position from right to left between seconds a and b. hold: slows down in the middle so both sides can be compared."""
    p = np.clip((s - a) / (b - a), 0, 1)
    if hold: q = 2 * p - 1; p = .5 + .5 * (.42 * q + .58 * q ** 5)
    else: p = smooth(p)
    return 1920 + 262 - (1920 + 524) * float(p)
# ------------------------------------------------------------------------------------------------- text
F = functools.lru_cache(64)(lambda n, s: ImageFont.truetype(f'/usr/share/fonts/opentype/inter/{n}.otf', s))
@functools.lru_cache(32)
def text_mask(content, font, px):
    f = F(font, round(px * U)); b = f.getbbox(content); im = Image.new('L', (b[2] + 8, b[3] + 8)); ImageDraw.Draw(im).text((2, 2), content, font=f, fill=255); return np.asarray(im, np.float32) / 255
def stamp(o, m, x, y, colour, a):
    """Stamp mask m at output pixel (x, y) (fractions allowed) with a colour and opacity a."""
    if a <= 0: return
    h, w = m.shape; x0, y0 = int(np.floor(x)), int(np.floor(y)); m = cv2.warpAffine(m, f32([1, 0, x - x0], [0, 1, y - y0]), (w + 1, h + 1)); h, w = m.shape
    X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, W), min(y0 + h, H)
    if X1 <= X0 or Y1 <= Y0: return
    q = m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None] * a; o[Y0:Y1, X0:X1] += (colour - o[Y0:Y1, X0:X1]) * q
@functools.lru_cache(32)
def shadow_mask(content, font, px): r = round(14 * U); return np.clip(cv2.GaussianBlur(np.pad(text_mask(content, font, px), r * 2), (0, 0), 6 * U) * 1.5, 0, 1), r * 2
def write_text(o, content, font, px, x, y, colour, a, dark):
    if a > 0 and dark > 0: b, r = shadow_mask(content, font, px); stamp(o, b, x - r, y - r, 0., a * dark)
    stamp(o, text_mask(content, font, px), x, y, colour, a)
@functools.lru_cache(2)
def shade():
    y = np.clip((np.arange(H) / U - 760) / 320, 0, 1)[:, None] ** 1.4; x = np.clip(1.25 - np.arange(W) / U / 1300, 0, 1)[None, :]; return (y * x).astype(np.float32)[..., None]
def label(o, s):
    i = max(k for k, q in enumerate(SCHEDULE) if s >= q[0]); t0, title, note = SCHEDULE[i]; t1 = SCHEDULE[i + 1][0] if i + 1 < len(SCHEDULE) else 30
    end = 1 - ease(s, 25.75, 26.15); paper = float(np.clip(ease(s, 5.95, 6.35) - ease(s, 8.75, 9.15), 0, 1))
    strength = {7: .86}.get(i, .70) * end
    strength *= 1 - ease(s, 5.66, 5.86) + ease(s, 6.30, 6.60) - ease(s, 8.76, 8.96) + ease(s, 9.40, 9.70)   # no shade during the paper wipes
    if end <= 0: return o
    base = f32(.945, .925, .885) * paper; o += (base - o) * shade() * (strength + .18 * paper * ease(s, 6.30, 6.60)); w = 1 - paper * (1 - f32(.13, .125, .14))
    if title:
        a = ease(s, t0 + .05, t0 + .40) * (1 - ease(s, t1 - .22, t1 - .02)); dy = (1 - ease(s, t0 + .05, t0 + .55)) * 14
        write_text(o, title, 'InterDisplay-SemiBold', 58, 82 * U, (910 + dy) * U, w, a, .45 * (1 - paper))
        b = ease(s, t0 + .15, t0 + .55) * (1 - ease(s, t1 - .22, t1 - .02)); write_text(o, note, 'Inter-Regular', 27, 84 * U, (982 + dy * 1.4) * U, w, b * .9, .55 * (1 - paper))
    n = 9; c = 8; L = (1752 - c * (n - 1)) / n
    for k in range(n):
        q0, q1 = SCHEDULE[k][0], SCHEDULE[k + 1][0]; content = np.clip((s - q0) / (q1 - q0), 0, 1); x0 = 84 + k * (L + c); Y0, Y1 = round(1040 * U), round(1043 * U)
        for (u, v, al) in ((x0, x0 + L, .27), (x0, x0 + L * content, .92)):
            u, v = u * U, v * U
            if v - u < .5: continue
            A, B = int(u), int(np.ceil(v)); m = np.clip(np.minimum(np.arange(A, B) + 1 - u, v - np.arange(A, B)), 0, 1)[None, :, None] * al * end; o[Y0:Y1, A:B] += (w - o[Y0:Y1, A:B]) * m
    return o
# ------------------------------------------------------------------------------------------------- 1. research
CARDS = [('archive/lukisan_akhir_abad19_khalili_mss1169.webp', 84, 60, 864, 484, 'Masjid al-Haram, late 19th-century painting. Khalili Collections', (0, 0, 1, 1), .5),
         ('archive/1880_panorama_sadiq_bey.jpg', 972, 60, 864, 484, 'Panorama of Makkah, 1880. Muhammad Sadiq Bey', (.112, .215, .888, .80), .6),
         ('archive/1880_kabah_sadiq_bey.jpg', 84, 596, 420, 250, "The Ka'bah, 1880. Muhammad Sadiq Bey", (.17, .12, .83, .90), .75),
         ('archive/1969_masjid_al_haram.jpg', 528, 596, 420, 250, '1969. Wikimedia Commons', (0, 0, 1, 1), .95),
         ('modern/2023_nasa_iss069.jpg', 972, 596, 420, 250, 'From the Space Station, 2023. NASA', (0, 0, 1, 1), .42),
         ('modern/drone_0106.5.jpg', 1416, 596, 420, 250, 'Drone footage, 2025', (0, 0, 1, 1), .5)]
def ref_image(p):
    """Research image p: first in refs/img, then by file name anywhere below the folder PRIVATE_REFS. None when it is in neither."""
    d = os.environ.get('PRIVATE_REFS'); q = [R + '/refs/img/' + p] + (sorted(glob.glob(f'{glob.escape(d)}/**/{os.path.basename(p)}', recursive=True)) if d else [])
    return next((v for v in q if os.path.exists(v)), None)
def check_refs():
    m = [c[0] for c in CARDS if not ref_image(c[0])]
    if m: sys.exit('[film] The research scene (frames 0-81) needs images that are not in this repo: ' + ', '.join(m) + '.\nWe have no permission to redistribute them (photo of a painting, still from a drone video), '
                   'so only images that may be shared are in refs/img.\nPut your own copies with the same file names in a folder and set PRIVATE_REFS=that folder, change the CARDS list, or render from frame 82 on (--f 82-719).')
@functools.lru_cache(8)
def card(i):
    p, x, y, w, h, cap, b, pos = CARDS[i]; s = Image.open(ref_image(p)).convert('RGB'); s = s.crop(tuple(round(q * z) for q, z in zip(b, s.size * 2)))
    k = max(w / s.width, h / s.height); cw, ch = w / k, h / k; a, t = (s.width - cw) / 2, (s.height - ch) * pos; s = s.crop((round(a), round(t), round(a + cw), round(t + ch)))
    n = 2 if W > 1920 else 1; s = s.resize((round(w * U * (1.6 if i == 1 else 1)) , round(h * U * (1.6 if i == 1 else 1))), Image.LANCZOS)
    c = Image.new('L', (w * 4, 40)); ImageDraw.Draw(c).text((0, 2), cap, font=F('Inter-Regular', 40 * 2 // 2), fill=255); c = c.crop((0, 0, c.width, 40)); f = F('Inter-Regular', 60)
    b = f.getbbox(cap); c = Image.new('L', (b[2] + 6, b[3] + 6)); ImageDraw.Draw(c).text((0, 0), cap, font=f, fill=255)
    return np.asarray(s, np.float32) / 255, np.asarray(c, np.float32) / 255
def research(s):
    o = np.empty((H, W, 3), np.float32); o[:] = f32(.086, .074, .063); z = ease(s, 1.35, 3.35); zoom = (1 + .035 * s / 3) * np.exp(np.log(2.05) * z); fx, fy = 960 + (1404 - 960) * z / 1, 540 + (302 - 540) * z
    for i, (_, x, y, w, h, _, _, _) in enumerate(CARDS):
        a = ease(s, .02 + .15 * i, .42 + .15 * i)
        if a <= 0: continue
        im, cap = card(i); dim = 1 - .75 * ease(s, 1.9, 2.8) * (i != 1); dy = (1 - a) * 26
        k = zoom * w * U / im.shape[1]; X, Y = (960 + (x - fx) * zoom) * U, (540 + (y + dy - fy) * zoom) * U
        M = f32([k, 0, X], [0, k, Y]); v = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC if k > 1 else cv2.INTER_LINEAR); m = cv2.warpAffine(np.ones(im.shape[:2], np.float32), M, (W, H))[..., None]
        o += (np.clip(v, 0, 1) * dim - o * m) * a * 1.0 if False else a * (np.clip(v, 0, 1) * dim + (f32(.086, .074, .063) * (1 - dim) - o) * m)
        kc = zoom * 20 / 60 * U; Mc = f32([kc, 0, X], [0, kc, Y + (h * zoom + 9 * zoom) * U]); c = cv2.warpAffine(cap, Mc, (W, H), flags=cv2.INTER_AREA if kc < 1 else cv2.INTER_LINEAR)[..., None]
        o += (f32(.77, .73, .675) - o) * c * a * (1 - ease(s, 1.7, 2.4))
    return o
# ------------------------------------------------------------------------------------------------- 2. map
MOSQUE = {103914569, 315911894, 473301379, 136524020, 136524024, 925367096, 967545523, 967545704}   # Ka'bah, Hijr, Maqam, Safa, Marwa, mosque roof (OpenStreetMap ids)
@functools.lru_cache(1)
def map_data():
    from lib.coords import to_scene
    P = lambda g: np.array([to_scene(q['lat'], q['lon']) for q in g], np.float64); J = lambda n: json.load(open(f'{R}/cache/osm_{n}.json'))['elements']
    roads, houses, haram = [], [], []
    for e in J('roads'):
        if len(e.get('geometry', [])) > 1: t = e['tags'].get('highway', ''); roads.append((P(e['geometry']), t.startswith(('motorway', 'trunk', 'primary', 'secondary'))))
    for e in J('buildings'):
        if len(e.get('geometry', [])) > 2: (haram.append((P(e['geometry']), False)) if e['id'] in MOSQUE else houses.append(P(e['geometry'])))
    for e in J('haram'):
        if 'geometry' in e and (e['id'] in MOSQUE or 'highway' in e.get('tags', {})): haram.append((P(e['geometry']), 'highway' in e['tags']))
    D = np.load(R + '/cache/dem_srtm.npz'); z = cv2.GaussianBlur(D['z'], (0, 0), 1.2); return roads, houses, haram, z, float(D['x0']), float(D['y0']), float(D['dx'])
def map_view(s):
    roads, houses, haram, Z, x0, y0, dx = map_data(); q = (s - 2.7) / 3.5; e = .25 * q + .75 * ease(s, 3.6, 6.1); mpp = np.exp(np.log(2.05) + (np.log(.42) - np.log(2.05)) * e) / U
    w = min(1, max(0, (2.05 - mpp * U) / 1.63)); cx, cy = 60 * (1 - w) + 14 * w, -160 * (1 - w) - 20 * w
    X = (cx + (np.arange(W, dtype=np.float32) - W / 2 + .5) * mpp); Y = (cy - (np.arange(H, dtype=np.float32) - H / 2 + .5) * mpp); r = np.hypot(X[None, :] - 0, Y[:, None] - 0)
    z = cv2.remap(Z, np.broadcast_to((X - x0) / dx, (H, W)).astype(np.float32), np.broadcast_to(((y0 - Y) / dx)[:, None], (H, W)).astype(np.float32), cv2.INTER_CUBIC)
    z = cv2.GaussianBlur(z, (0, 0), max(1.0, 5 / mpp)); gy, gx = np.gradient(z); gz = np.hypot(gx, gy) + 1e-5; sh = np.clip(.5 - .55 * gx / mpp - .55 * gy / mpp, 0, 1)
    iso = lambda st, t: np.clip(t * U * .5 + .5 - np.abs(z / st - np.round(z / st)) * st / gz, 0, 1)
    reach = lambda a, b, v=2600: v * smooth((s - a) / (b - a)) * 1.15; soft = lambda R0, t=160: np.clip((R0 - r) / t, 0, 1); front = lambda R0, t=130: np.exp(-((r - R0 + t) / t) ** 2) * (R0 > 10)
    k, j, b = reach(2.75, 4.0), reach(3.25, 4.5), reach(3.55, 4.8)
    o = f32(.050, .078, .105) * (.55 + .9 * sh[..., None]) * (.25 + .75 * soft(k, 500))[..., None]
    o += ((iso(10, 1.1) * .20 + iso(50, 1.9) * .34) * soft(k) * (1 + 1.6 * front(k)))[..., None] * f32(.58, .83, 1)
    T = 16; pix = lambda p: np.round(np.stack([(p[:, 0] - cx) / mpp + W / 2 - .5, H / 2 - .5 - (p[:, 1] - cy) / mpp], 1) * T).astype(np.int32); sh4 = 4; visible = lambda p: (np.abs(p[:, 0] - cx).min() < W * mpp * .75 or np.ptp(p[:, 0]) > 200) and (np.abs(p[:, 1] - cy).min() < H * mpp * .9 or np.ptp(p[:, 1]) > 200)
    lb = lambda v: max(1, int(round(v * U * (1.9 / (mpp * U)) ** .35)))
    def lines(L, t, closed=False):
        m = np.zeros((H, W), np.uint8)
        for p in L:
            if visible(p): cv2.polylines(m, [pix(p)], closed, 255, lb(t), cv2.LINE_AA, sh4)
        return m.astype(np.float32) / 255
    small, large = lines([p for p, x in roads if not x], 1), lines([p for p, x in roads if x] + [p for p, x in haram if x], 2.4)
    o += (small * .22 * soft(j) * (1 + front(j)) + large * .55 * soft(j) * (1 + .7 * front(j)))[..., None] * f32(.95, .72, .38)
    content = np.zeros((H, W), np.uint8); [cv2.fillPoly(content, [pix(p)], 255, cv2.LINE_AA, sh4) for p in houses if visible(p)]; content = content.astype(np.float32) / 255
    o += ((content * .15 + lines(houses, 1.1, True) * .60) * soft(b) * (1 + 1.2 * front(b)))[..., None] * f32(.62, .85, 1)
    h = lines([p for p, x in haram if not x], 1.7) * ease(s, 4.3, 5.1); o += (f32(1, .90, .70) - o) * (h * .85)[..., None]
    for t0 in (4.55, 5.05):                                     # marker rings at the Ka'bah
        v = (s - t0) / 1.1
        if 0 < v < 1: R0 = 14 + 150 * smooth(v) ** .7; o += (np.clip(1.6 * U * .8 + .5 - np.abs(r - R0) / mpp, 0, 1) * (1 - v) ** 1.3)[..., None] * f32(1, .80, .45)
    return np.clip(o, 0, 1)
# ------------------------------------------------------------------------------------------------- 3. sketch
@functools.lru_cache(6)
def noise(v):
    r = np.random.default_rng(40 + v)
    def h(s, q, d=1): a = r.standard_normal((H // d + 1, W // d + 1)).astype(np.float32); a = cv2.GaussianBlur(a, (0, 0), s * U / d); a *= q / a.std(); return cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC) if d > 1 else a[:H, :W]
    d = 4 if U >= 1 else 2; return dict(x1=h(14, .8 * U, d), y1=h(14, .8 * U, d), x2=h(22, 1.6 * U, d), y2=h(22, 1.6 * U, d), grain=h(.8, .22), hatch=h(30, .7, d))
@functools.lru_cache(1)
def paper():
    r = np.random.default_rng(9); a = cv2.GaussianBlur(r.standard_normal((H, W)).astype(np.float32), (0, 0), 1.2 * U); b = cv2.resize(cv2.GaussianBlur(r.standard_normal((H // 8, W // 8)).astype(np.float32), (0, 0), 7 * U), (W, H), interpolation=cv2.INTER_CUBIC)
    t = cv2.resize(cv2.GaussianBlur(r.standard_normal((H // 8, W // 8)).astype(np.float32), (0, 0), 5 * U), (W, H), interpolation=cv2.INTER_CUBIC); return f32(.945, .925, .885) + (a / a.std() * .006 + b / b.std() * .005)[..., None], t / t.std() * .045
def sketch(s):
    n = round((s - 6) * 24); f = 985 + n; f = max(f, 985); D = noise((n // 3) % 4); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); G = layer('sketsa', f, 'garis')
    g = np.maximum(cv2.remap(G, xx + D['x1'], yy + D['y1'], cv2.INTER_LINEAR), .6 * cv2.remap(G, xx + D['x2'], yy + D['y2'], cv2.INTER_LINEAR))
    b = np.clip(1 - clay('sketsa', f) ** 2.2 / .60, 0, 1); ar = .5 + .5 * np.sin((xx + yy) / U * .62 + D['hatch']); ar = np.clip(b * 1.5 - .45, 0, 1) * ar * .5
    K, edge = paper(); u = xx / W * .8 + yy / H * .2 + edge; m = lambda q, t: np.clip((q - u) / t, 0, 1); p = -.12 + 1.55 * float(np.clip((s - 5.98) / 2.25, 0, 1)) ** 1.1
    ink = np.clip(g * .95 * m(p, .12) + ar * m(p - .13, .16), 0, 1) * np.clip(.78 + D['grain'], .25, 1); return K * (1 - ink[..., None]) + f32(.16, .15, .16) * ink[..., None]
# ------------------------------------------------------------------------------------------------- 4-9. 3D shots
def low(n): return read_img(f'{LAYERS}/low/f_{985 + n - 144:04d}.jpg')
def wireframe(f):
    w = layer('rangka', f, 'w'); g = clay('model', f); p = cv2.GaussianBlur(w, (0, 0), 5 * U); w = np.clip(w - .55 * p, 0, 1) * (1 - .45 * p) + .10 * p
    o = f32(.030, .050, .080) + (g[..., None] ** 1.6) * f32(.085, .125, .17); return np.clip(o + (w * (.45 + .85 * g))[..., None] * f32(.42, .80, 1), 0, 1)
def depth(f): k = layer('senja', f, 'z'); d = 150 * np.exp((1 - k / .98) * np.log(400)); t = np.clip(np.log(9000 / d) / np.log(9000 / 700), 0, 1) ** .9 * (k > .004); return f32(.05, .06, .09) + t[..., None] * f32(.88, .84, .75)
def normals(f): n = layer('senja', f, 'n', False); solid = n.max(-1, keepdims=True) > .05; m = n * f32(.86, .86, .98); m = m * .78 + m.mean(-1, keepdims=True) * .22; return np.where(solid, m, f32(.09, .09, .13))
def shadow(f): return f32(.06, .06, .07) + (layer('senja', f, 'ao') ** 1.2)[..., None] * f32(.80, .78, .74)
def raw(f): return layer('asli', f, 'rgb', False)
def clip(i, f): return read_img(f'{CLIPS}{i}/{f + 1:04d}.jpg')
def lighting(s, n):
    f = 1825 + n - 504; x = []
    for i in range(3):                                          # three lines come in from the right, pause at 1/4, 2/4 and 3/4, then leave to the left
        t = 480 * (i + 1); a = ease(s, 21.30 + .16 * i, 22.05 + .16 * i); b = ease(s, 22.62 + .12 * i, 23.36 + .12 * i); x.append(2160 + (t - 2160) * a + (-300 - t) * b - 26 * (s - 22.3) * (a > 0) * (1 - b))
    o = None
    for i, L in enumerate((depth, normals, shadow, raw)):
        xl, xr = (x[i - 1] if i else -300), (x[i] if i < 3 else 2200)
        if xr <= -240 or xl >= 2160: continue                   # not visible
        im = L(f); o = im if o is None else wipe(o, im, xl, 240)
    return o
def frame(n):
    s = n / 24
    if s < 3.40: o = research(s); a = ease(s, 2.85, 3.35); o = o * (1 - a) + map_view(s) * a if a > 0 else o
    elif s < 6.0 - .30: o = map_view(s)
    elif s < 6.35: o = wipe(map_view(s), sketch(s), sweep(s, 5.70, 6.35))
    elif s < 8.80: o = sketch(s)
    elif s < 9.45: o = wipe(sketch(s), low(n), sweep(s, 8.80, 9.45))
    elif s < 11.85: o = low(n)
    elif s < 12.50: o = wipe(low(n), wireframe(985 + n - 144), sweep(s, 11.85, 12.50))
    elif s < 12.95: o = wireframe(985 + n - 144)
    elif s < 14.55: o = wipe(wireframe(985 + n - 144), clay3('model', 985 + n - 144), sweep(s, 12.95, 14.55, True))
    elif s < 15: o = clay3('model', 985 + n - 144)
    elif s < 18: f = 637 + n - 360; o = clay3('kabah', f) if s < 15.75 else clip(3, f - 625) if s >= 17.35 else wipe(clay3('kabah', f), clip(3, f - 625), sweep(s, 15.75, 17.35, True))
    elif s < 21: f = 191 + n - 432; o = clay3('runtuh', f) if s < 18.85 else clip(2, f - 169) if s >= 20.35 else wipe(clay3('runtuh', f), clip(2, f - 169), sweep(s, 18.85, 20.35, True))
    elif s < 23.62: o = lighting(s, n)
    elif s < 24.80: o = raw(1825 + n - 504)
    elif s < 26.15: f = 1825 + n - 504; o = wipe(raw(f), clip(1, f - 1916), sweep(s, 24.80, 26.15, True))
    else: o = clip(1, 1825 + n - 504 - 1916)
    return np.clip(label(o.astype(np.float32).copy(), s), 0, 1)
def write_frame(n):
    p = f'{g_("out")}/f_{n:04d}.' + ('png' if '--png' in sys.argv else 'jpg')
    if os.path.exists(p): return n
    a = frame(n); b = (a * 255 + np.random.default_rng(n).random(a.shape[:2] + (1,), np.float32)).clip(0, 255).astype(np.uint8)[..., ::-1]; t = p[:-4] + '.tmp' + p[-4:]
    cv2.imwrite(t, b, [cv2.IMWRITE_JPEG_QUALITY, 97, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444] if p.endswith('jpg') else [cv2.IMWRITE_PNG_COMPRESSION, 2]); os.replace(t, p); return n
if __name__ == '__main__':
    os.makedirs(g_('out'), exist_ok=True); N = []
    for r in g_('f', '0-719').split(','): p = [int(x) for x in r.split('-')]; N += range(p[0], p[-1] + 1)
    if min(N) < 82: check_refs()
    with ProcessPoolExecutor(int(g_('jobs', 4))) as ex:
        for i, n in enumerate(ex.map(write_frame, N, chunksize=2)):
            if i % 48 == 47: print('[film]', i + 1, 'of', len(N), flush=True)
    print('[film] done', len(N))
