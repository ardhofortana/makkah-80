"""YouTube covers, 1920x1080. python making_of/cover.py OUT_DIR
Uses frames of the graded film (CLIPS, 4K, as in film.py) and the clay layer of the same shot (LAYERS; kabah = the Ka'bah shot)."""
import glob, json, os, sys, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
CLIPS = os.environ.get('CLIPS', R + '/cache/bk/klip4k/klip'); LAYERS = os.environ.get('LAYERS', R + '/cache/bk/lapis4k'); W, H = 3840, 2160
font = lambda name, px: ImageFont.truetype(f'/usr/share/fonts/opentype/inter/InterDisplay-{name}.otf', px)
def clip(i, n): return Image.open(f'{CLIPS}{i}/{n:04d}.jpg').convert('RGB')
def frame(im, zoom, cx, cy, tx, ty):
    """Scale by zoom and put source point (cx, cy) at (tx, ty), all as fractions of the frame."""
    w, h = round(W * zoom), round(H * zoom); o = Image.new('RGB', (W, H)); im = im.resize((w, h), Image.LANCZOS)
    x, y = round(tx * W - cx * w), round(ty * H - cy * h); x, y = max(min(x, 0), min(W - w, 0)) if zoom >= 1 and tx < 0 else x, max(min(y, 0), H - h); o.paste(im, (x, y)); return o
def split(a, b, top, bottom, line=14):
    """Image a on the left and b on the right of a white line from (top, 0) to (bottom, 1)."""
    s = 2; m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).polygon([(top * W, 0), (W, 0), (W, H), (bottom * W, H)], fill=255); o = a.copy(); o.paste(b, (0, 0), m)
    l = Image.new('L', (W, H), 0); ImageDraw.Draw(l).line([(top * W, -20), (bottom * W, H + 20)], fill=255, width=line); o.paste((255, 255, 255), (0, 0, W, H), l); return o
def shade(im, box, power, colour=(8, 10, 12), blur=260):
    m = Image.new('L', (W // 8, H // 8), 0); ImageDraw.Draw(m).rectangle([v // 8 for v in box], fill=round(255 * power)); m = m.filter(ImageFilter.GaussianBlur(blur / 8)).resize((W, H), Image.BICUBIC)
    o = im.copy(); o.paste(colour, (0, 0, W, H), m); return o
def text(im, s, x, y, name, px, anchor='ls', track=0, fill=(255, 255, 255), glow=.55):
    """Draw text with letter spacing (track, share of the size) and a soft dark halo so it reads at phone size."""
    f = font(name, px); adv = [f.getlength(s[:i + 1]) - f.getlength(s[:i]) + track * px + (.06 * px if s[i] == ' ' else 0) for i in range(len(s))]; w = sum(adv) - track * px
    x0 = x - (w if anchor[0] == 'r' else w / 2 if anchor[0] == 'm' else 0); m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m); q = x0
    for c, a in zip(s, adv): d.text((q, y), c, font=f, fill=255, anchor='l' + anchor[1]); q += a
    h = m.resize((W // 4, H // 4)).filter(ImageFilter.GaussianBlur(px / 4 * .11)).resize((W, H), Image.BICUBIC).point(lambda v: min(255, round(v * 1.5 * glow)))
    im.paste((6, 8, 10), (0, 0, W, H), h); im.paste(fill, (0, 0, W, H), m); return w
def save(im, name):
    o = im.resize((1920, 1080), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.2, 60, 2)); q = 93
    while True:
        o.save(f'{OUT}/{name}.jpg', quality=q, subsampling=0)
        if os.path.getsize(f'{OUT}/{name}.jpg') < 1.9e6: break
        q -= 3
    print(name, q, os.path.getsize(f'{OUT}/{name}.jpg'))
def then_now():
    a = frame(clip(2, 1), 1.12, .495, .56, .255, .43); b = frame(clip(1, 126), 1.08, .305, .5, .635, .56); o = split(a, b, .60, .43)
    o = shade(o, (0, 1500, 1400, 2160), .82); o = shade(o, (2500, 0, 3840, 420), .2)
    text(o, 'MAKKAH', 168, 1625, 'Bold', 128, track=.22, glow=.9); text(o, '630 CE', 150, 1985, 'Black', 400, track=-.015)
    text(o, 'TODAY', 3690, 440, 'Black', 400, 'rs', track=-.01); return o
def dusk():
    s = clip(1, 126); d = 130; o = Image.new('RGB', (W, H)); o.paste(s.crop((0, 0, W, 420)).resize((W, 420 + d), Image.BICUBIC), (0, 0)); o.paste(s.crop((0, 420, W, H - d)), (0, 420 + d))
    o = shade(o, (1450, 0, 3740, 560), .22); x1 = 3690; w = text(o, 'MAKKAH', x1, 520, 'Black', 470, 'rs', track=.03)
    t, px = '1,400 YEARS IN 85 SECONDS', 128; f = font('Bold', px); track = (w - 14 - f.getlength(t) - .06 * px * t.count(' ')) / (len(t) - 1) / px   # same width as the title
    text(o, t, x1, 700, 'Bold', px, 'rs', track=track, glow=.8); return o
def clay(f):
    d = sorted((int(p[-9:-5]), json.load(open(p))['p97']) for p in glob.glob(f'{LAYERS}/kabah_*.json')); g = np.asarray(Image.open(f'{LAYERS}/kabah_{f:04d}_g.jpg').convert('L'), np.float32) / 255
    x, y = np.array(d).T; g = g ** 2 / .6 * dict(d)[f] / np.polyval(np.polyfit(x, y, 1), f); g = np.clip(g * .82, 0, 1) ** (1 / 2.2); return Image.fromarray((g[..., None] * np.array([1, .985, .955], np.float32) * 255).round().astype(np.uint8))
def making():
    n = int(os.environ.get('N', 50)); a, b = clay(624 + n), clip(3, n); z = (1.0, .5, .5, .5, .5); o = split(frame(a, *z), frame(b, *z), .62, .47)
    o = shade(o, (0, 1500, 1500, 2160), .82); text(o, 'HOW IT', 150, 1680, 'Black', 300, track=-.01); text(o, 'WAS MADE', 150, 1985, 'Black', 300, track=-.01); return o
if __name__ == '__main__':
    for n, f in (('cover_A_then_now', then_now), ('cover_B_dusk', dusk), ('cover_making_of', making)): save(f(), n)
