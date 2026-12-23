"""Contact sheet of animatic frames, for review.

    python3 tools/contact_sheet.py cache/animatic/frames out.jpg [--every 2.5] [--cols 4] [--width 480]
Time labels are written on the review sheet only, not on the film frames.
"""
import glob, os, sys
from PIL import Image, ImageDraw

def main():
    a = sys.argv[1:]
    src, out = a[0], a[1]
    opt = {'--every': 2.5, '--cols': 4, '--width': 480}
    for i, k in enumerate(a):
        if k in opt: opt[k] = float(a[i + 1])
    frames = {int(os.path.basename(f)[2:6]): f for f in glob.glob(os.path.join(src, 'f_*.png'))}
    want, t = [], 0.0
    while t <= 80.0 + 1e-6:
        f = 1 + round(t * 24)
        near = min(frames, key=lambda k: abs(k - f)) if frames else None
        if near is not None and abs(near - f) <= 24:
            want.append((t, frames[near]))
        t += opt['--every']
    if not want:
        sys.exit('no frames')
    w = int(opt['--width']); first = Image.open(want[0][1]); h = int(first.height * w / first.width)
    cols = int(opt['--cols']); rows = (len(want) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * w, rows * h), (20, 20, 20)); d = ImageDraw.Draw(sheet)
    for i, (t, f) in enumerate(want):
        x, y = (i % cols) * w, (i // cols) * h
        sheet.paste(Image.open(f).convert('RGB').resize((w, h)), (x, y))
        d.rectangle([x, y, x + 64, y + 16], fill=(0, 0, 0)); d.text((x + 4, y + 3), f'{t:5.1f} s', fill=(255, 220, 0))
    sheet.save(out, quality=88)
    print(out, len(want), 'frame')

if __name__ == '__main__':
    main()
