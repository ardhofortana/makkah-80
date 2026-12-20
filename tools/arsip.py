"""Arsip bahan film breakdown (making-of): bidikan pahlawan dan lembar kontak per tahap.

Setiap tahap produksi menyimpan frame yang sama (kamera dan detik yang sama), supaya
breakdown nanti bisa berpindah tahap dengan wipe tanpa ada yang bergeser.

    python tools/arsip.py frames  DIR_FRAMES  arsip/tahap2_animatic/v4      # pahlawan + lembar kontak
    python tools/arsip.py gambar  BERKAS...   arsip/tahap3_tampilan          # salin gambar sebagai JPG

DIR_FRAMES berisi f_NNNN.png (frame = 1 + round(t * 24)). Frame genap yang tidak ada
(render setiap 2 frame) diganti frame ganjil terdekat.
"""
import os
import sys

from PIL import Image, ImageDraw

# Bidikan pahlawan breakdown: detik film dan alasannya
PAHLAWAN = [
    (9.0, 'kain putih turun, rumah tepi runtuh berdebu (babak 1)'),
    (14.0, 'close-up batu Ka\'bah saat kain terangkat'),
    (46.5, 'halaman Utsmani dari udara'),
    (54.0, 'perluasan Saudi pertama, rumah tepi dibongkar'),
    (78.5, 'senja, komposisi akhir'),
]
# Lembar kontak: satu sampai dua titik per babak
KONTAK = [1, 5, 9, 14, 18, 22.5, 25.5, 29, 31.5, 36.6, 42, 46.5, 51, 54, 57, 61.5, 66, 70, 74.5, 78.5]
LEBAR_JPG = 1920
MUTU = 88


def frame_path(d, t):
    f = 1 + round(t * 24)
    for c in (f, f + 1, f - 1, f + 2, f - 2):
        p = os.path.join(d, f'f_{c:04d}.png')
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f'frame untuk t={t} tidak ada di {d}')


def to_jpg(src, dst, width=LEBAR_JPG):
    im = Image.open(src)
    if im.mode not in ('RGB', 'L'):
        im = im.convert('RGB')
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(dst, quality=MUTU)
    return dst


def sheet(d, times, dst, cols=5, w=384):
    h = round(w * 9 / 16)
    rows = (len(times) + cols - 1) // cols
    out = Image.new('RGB', (w * cols, h * rows), 'black')
    draw = ImageDraw.Draw(out)
    for i, t in enumerate(times):
        im = Image.open(frame_path(d, t)).convert('RGB').resize((w, h), Image.LANCZOS)
        x, y = (i % cols) * w, (i // cols) * h
        out.paste(im, (x, y))
        draw.rectangle([x, y, x + 64, y + 16], fill='black')
        draw.text((x + 4, y + 2), f'{t:g} dtk', fill='white')
    out.save(dst, quality=MUTU)
    return dst


def cmd_frames(d, out):
    os.makedirs(out, exist_ok=True)
    for t, _ in PAHLAWAN:
        to_jpg(frame_path(d, t), os.path.join(out, f'pahlawan_{t:05.1f}.jpg'.replace('.', '-', 1)))
    sheet(d, KONTAK, os.path.join(out, 'lembar_kontak.jpg'))


def cmd_gambar(files, out):
    os.makedirs(out, exist_ok=True)
    for f in files:
        base = os.path.splitext(os.path.basename(f))[0]
        to_jpg(f, os.path.join(out, base + '.jpg'))


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == 'frames':
        cmd_frames(a[1], a[2])
    elif len(a) >= 3 and a[0] == 'gambar':
        cmd_gambar(a[1:-1], a[-1])
    else:
        sys.exit(__doc__)
