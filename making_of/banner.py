"""Cover of the GitHub page: the last shot of the film as drawing, surface directions, clay model and final image, side by side.
python making_of/banner.py OUT_DIR    -> banner.jpg (2560x1280, top of the README) and social_preview.jpg (1280x640, link previews)
Needs the dusk layers (LAYERS, see layers.py) and the graded film frames (CLIPS), like cover.py."""
import os, sys, numpy as np
from PIL import Image, ImageDraw, ImageFilter
import cover as C
W, H = C.W, C.H; TOP, BOTTOM = 105, 2025; F = 1890                       # visible band of the 3840x2160 frame (2:1); layer frame nearest the graded clip
CUTS = [(.150, .040), (.262, .152), (.396, .286)]                        # the white lines, x at the top and bottom of the frame

def layer(kind, mode='L'): return np.asarray(Image.open(f'{C.LAYERS}/senja_{F}_{kind}.jpg').convert(mode), np.float32) / 255
def to_img(a): return Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1'))
def blur(a, r): return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype('u1')).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255

def drawing(n, z, ao):
    """Pencil look: jumps in surface direction and in distance, on paper."""
    g = sum(np.abs(np.roll(n, s, a) - n).sum(-1) for a, s in ((0, 2), (1, 2))); d = sum(np.abs(np.roll(z, s, a) - z) for a, s in ((0, 2), (1, 2)))
    e = blur(np.clip(g * .55 + d * 14, 0, 1), 1.1); far = np.clip(z, 0, 1) ** .5; tone = (1 - ao) * .35 * (n.max(-1) > .05)
    k = np.clip(e * (.35 + .75 * far) + tone, 0, .92)[..., None]; rng = np.random.default_rng(7)
    paper = np.array([.945, .925, .875], np.float32) * (1 + .018 * blur(rng.random(z.shape, np.float32), 1.5)[..., None]); return to_img(paper * (1 - k) + np.array([.13, .13, .15], np.float32) * k)

def normals(n):
    solid = n.max(-1, keepdims=True) > .05; m = n * np.array([.86, .86, .98], np.float32); m = m * .8 + m.mean(-1, keepdims=True) * .2
    return to_img(np.where(solid, m, np.array([.075, .08, .12], np.float32)))

def clay(ao, n):
    light = np.clip((n - .5) @ np.array([.9, .35, .55], np.float32) + .62, .25, 1.2); solid = n.max(-1) > .05
    m = ao ** 1.3 * light * .92; return to_img(np.where(solid[..., None], m[..., None] * np.array([1, .985, .955], np.float32), np.array([.20, .20, .21], np.float32)))

def no_birds(im, box=(2380, 250, 3300, 700)):
    """Paint out the pigeons where the title goes: dark specks are replaced by the median of the sky around them."""
    c = im.crop(box); w, h = c.size; sky = c.resize((w // 4, h // 4), Image.BOX).filter(ImageFilter.MedianFilter(21)).filter(ImageFilter.GaussianBlur(4)).resize((w, h), Image.BICUBIC)
    d = np.abs(np.asarray(c, np.float32) - np.asarray(sky, np.float32)).max(-1) > 9; m = Image.fromarray((d * 255).astype('u1')).filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(3))
    c.paste(sky, (0, 0), m); o = im.copy(); o.paste(c, box[:2]); return o

def main(out):
    n, z, ao = layer('n', 'RGB'), layer('z'), layer('ao'); final = no_birds(C.clip(1, 1))
    final = C.shade(final, (1500, 0, 3840, 560), .30, (24, 12, 6)); o = drawing(n, z, ao)
    for (a, b), im in zip(CUTS, (normals(n), clay(ao, n), final)): o = C.split(o, im, a, b, 12)
    x = 3690; w = C.text(o, 'MAKKAH', x, 500, 'Black', 392, 'rs', track=.03, glow=.45)
    t, px = '14 CENTURIES IN 85 SECONDS', 108; f = C.font('Bold', px); track = (w - 12 - f.getlength(t) - .06 * px * t.count(' ')) / (len(t) - 1) / px
    C.text(o, t, x, 655, 'Bold', px, 'rs', track=track, glow=.8)
    o = o.crop((0, TOP, W, BOTTOM)); os.makedirs(out, exist_ok=True)
    for name, w, q in (('banner', 2560, 90), ('social_preview', 1280, 92)):
        p = f'{out}/{name}.jpg'; o.resize((w, w // 2), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1, 50, 2)).save(p, quality=q, optimize=True); print(name, os.path.getsize(p))
if __name__ == '__main__': main(sys.argv[1])
