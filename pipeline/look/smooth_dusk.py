"""Smooth a one-frame brightness jump at f1847 (76.92 s; the sun map stops when the sun is < 0.5 degrees) in seg_038 (f1825-1872).
Jump = difference f1847-f1846 minus the average difference of its neighbours, smoothed per tile; subtracted, then decaying over 25 frames."""
import subprocess, sys, numpy as np
from scipy.ndimage import gaussian_filter, median_filter, zoom
src, dst = sys.argv[1:3]; W, H, N, J = 3840, 2160, 48, 1847-1825
d = subprocess.Popen(['ffmpeg','-v','error','-i',src,'-f','rawvideo','-pix_fmt','yuv444p16le','-'], stdout=subprocess.PIPE)
F = lambda: np.frombuffer(d.stdout.read(W*H*6), np.uint16).reshape(3, H, W)
P = 24; blok = lambda x: x.astype(np.float32).reshape(3, H//P, P, W//P, P).mean((2, 4))
sisa = []; frames = []
import tempfile, os
tmp = np.memmap(dst+'.raw', np.uint16, 'w+', shape=(N, 3, H, W))
for i in range(N): tmp[i] = F()
B = [blok(tmp[i]) for i in range(J-3, J+4)]        # J at index 3
dj = B[3]-B[2]; dn = 0.25*((B[2]-B[1])+(B[1]-B[0])+(B[4]-B[3])+(B[5]-B[4]))
L = np.stack([median_filter(c, 5) for c in dj-dn]); L = np.stack([gaussian_filter(c, 1.2) for c in L])
print('jump (8-bit scale) Y mean %.2f max %.2f, U %.2f, V %.2f' % (L[0].mean()/257, np.abs(L[0]).max()/257, np.abs(L[1]).mean()/257, np.abs(L[2]).mean()/257))
full = np.stack([zoom(c, P, order=1, grid_mode=True, mode='nearest') for c in L]).astype(np.float32)
e = subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','yuv444p16le','-s',f'{W}x{H}','-r','24','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-i','-']+sys.argv[3:]+[dst], stdin=subprocess.PIPE)
rng = np.random.default_rng(7)
for i in range(N):
    x = tmp[i]
    if i >= J:
        w = max(0.0, 1-(i-J)/25); w = w*w*(3-2*w)
        if w > 0: x = np.clip(x.astype(np.float32)-full*w+rng.uniform(-32, 32, x.shape).astype(np.float32), 0, 65535).astype(np.uint16)
    e.stdin.write(x.tobytes())
e.stdin.close(); e.wait(); os.remove(dst+'.raw'); print('exit code', e.returncode)
