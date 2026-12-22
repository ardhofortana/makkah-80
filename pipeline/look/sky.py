"""Cahaya senja (afterglow) analitik untuk langit dan untuk warna haze.

Model langit Blender meredup terlalu cepat setelah matahari terbenam, sehingga langit senja menjadi hitam. Atlas
meminta sebaliknya: jingga bertahan di kanan atas, bukit biru kelabu, langit tidak pernah hitam penuh. Di sini
langit senja dibangun dari tiga lapis yang bergantung pada tinggi matahari (look.json bagian "sky"):

- pita cakrawala jingga-merah, paling terang ke arah azimut matahari, menipis cepat ke atas;
- cahaya lembayung di atasnya, lebih lebar dan lebih redup;
- biru senja dari zenit ke cakrawala, mengisi langit sisanya.

Semua nilai linear (sama dengan radiance render). arah: vektor dunia, +x timur, +y utara, +z atas.
"""
import os
import numpy as np

def _elev_az(d):
    el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
    az = np.degrees(np.arctan2(d[..., 0], d[..., 1])) % 360.0
    return el, az

def envelope(sun_alt, p):
    """Kekuatan cahaya senja menurut tinggi matahari: naik saat matahari mendekati cakrawala, puncak sedikit
    di bawahnya, lalu meredup sampai akhir senja sipil (-6°)."""
    if sun_alt > p['start_alt']: return 0.0
    x = (sun_alt - p['peak_alt']) / p['alt_width']
    rise = np.clip((p['start_alt'] - sun_alt) / max(p['start_alt'] - p['peak_alt'], 1e-3), 0, 1)
    return float(np.exp(-x * x) * (rise if sun_alt > p['peak_alt'] else 1.0))

def pengganti(sun_alt, p):
    """Bagian langit Blender yang digantikan cahaya senja: 0 saat matahari di start_alt, penuh (`replace`) sejak
    full_alt. Bertahap: penggantian mendadak di start_alt meredupkan langit 60 % dalam satu frame (dtk 72,9)."""
    a, b = p['start_alt'], p.get('full_alt', 3.0)
    x = float(np.clip((a - sun_alt) / max(a - b, 1e-3), 0, 1))
    return p.get('replace', 0.0) * x * x * (3 - 2 * x)

def twilight(d, sun_alt, sun_az, p):
    """Radiance cahaya senja [..., 3] untuk arah d."""
    A = envelope(sun_alt, p)
    if A <= 0: return np.zeros(d.shape[:-1] + (3,), np.float32)
    el, az = _elev_az(d)
    dz = np.abs((az - sun_az + 180.0) % 360.0 - 180.0)            # beda azimut ke matahari, 0-180
    e = np.maximum(el + p.get('horizon_dip', 0.0), 0.0)
    band = np.exp(-e / p['band_deg']) * np.exp(-(dz / p['az_width']) ** 2)
    upper = np.exp(-e / p['upper_deg']) * np.exp(-(dz / (1.8 * p['az_width'])) ** 2)
    blue = (1 - np.exp(-e / 25.0)) * 0.6 + 0.4 * np.exp(-e / 8.0)
    anti = np.exp(-((e - 9.0) / 6.0) ** 2) * np.exp(-((180.0 - dz) / 50.0) ** 2)     # sabuk Venus samar di arah berlawanan
    col = (band[..., None] * np.array(p['band'], np.float32) + upper[..., None] * np.array(p['upper'], np.float32)
           + blue[..., None] * np.array(p['blue'], np.float32) + anti[..., None] * np.array(p.get('anti', [0, 0, 0]), np.float32))
    return (A * p['glow'] * col).astype(np.float32)

def horizon_tint(d, sun_alt, sun_az, p):
    """Warna cahaya senja di cakrawala untuk azimut tiap sinar: sumber cahaya langit untuk haze, sehingga haze
    ke arah matahari hangat dan haze di sisi lain biru kelabu."""
    flat = d.copy(); flat[..., 2] = 0.02
    flat /= np.linalg.norm(flat, axis=-1, keepdims=True)
    warm = dict(p, blue=[0, 0, 0], anti=[0, 0, 0], upper=[0.4 * v for v in p['upper']])   # hanya cahaya hangat; dasar dari haze.sky
    return twilight(flat, sun_alt, sun_az, warm) * p.get('haze_share', 0.5)

_KAKI = None

def kaki_langit(d, t, k, sun_alt, sun_az, p):
    """Radiance langit per kolom gambar tepat di atas cakrawala (elevasi fill_alt) pada detik t, dari langit_kaki.npz
    (source/sky_strip.py): langit Blender x k + cahaya senja, sama dengan langit yang tampak di komposit."""
    global _KAKI
    if _KAKI is None:
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'langit_kaki.npz')
        z = np.load(f) if os.path.exists(f) else None
        _KAKI = {} if z is None else {n: z[n] for n in ('t', 'az', 'rgb')}
    if not _KAKI: return None
    T, A, R = _KAKI['t'], _KAKI['az'], _KAKI['rgb']
    x = np.clip(np.interp(t, T, np.arange(len(T))), 0, len(T) - 1); i = min(int(x), len(T) - 2); g = x - i
    row = R[i] * (1 - g) + R[i + 1] * g
    m = d[0]                                                         # baris teratas: azimut tiap kolom
    az = np.degrees(np.arctan2(m[:, 0], m[:, 1]))
    sky = np.stack([np.interp(az, A, row[:, c], period=360.0) for c in range(3)], -1)
    e0 = np.radians(p.get('fill_alt', 0.6)); a = np.radians(az)
    q = np.stack([np.sin(a) * np.cos(e0), np.cos(a) * np.cos(e0), np.full_like(a, np.sin(e0))], -1)
    return (sky * k + twilight(q, sun_alt, sun_az, p)).astype(np.float32)

def horizon_fill(x, d, sky_mask, p, kaki=None):
    """Langit di bawah cakrawala diganti warna langit tepat di atasnya, dengan transisi halus.

    Medan adegan hanya sampai 9 km, jadi dari ketinggian ratusan meter tampak pita langit Blender di bawah 0°
    (warna 'tanah' model langit) dengan garis keras di 0°. Di dunia nyata pita itu adalah medan jauh yang hilang
    dalam haze dan berwarna cakrawala. Per kolom gambar diambil warna langit di elevasi fill_alt, lalu dicampur ke
    bawah selebar fill_width derajat; kolom yang cakrawalanya terhalang bangunan diisi dari kolom tetangga.
    kaki (kaki_langit()): dipakai bila cakrawala tidak ada di bingkai (dtk 70-72,5: seluruh langit yang tampak di bawah 0)."""
    e0, ew = p.get('fill_alt', 0.6), p.get('fill_width', 1.2)
    if ew <= 0: return x
    el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
    h, w = el.shape
    r = np.clip(np.argmax(el < e0, axis=0), 3, h - 1)               # baris pertama (dari atas) di bawah fill_alt
    rows, cols = np.stack([r - 1, r - 2, r - 3]), np.arange(w)[None, :]
    samp = x[rows, cols].mean(0)
    ok = (sky_mask[rows, cols].min(0) > 0.9) & (el[rows, cols].min(0) >= e0)
    if ok.mean() < 0.15 or el[3].min() < e0:                        # cakrawala di luar atau di tepi atas bingkai
        if kaki is None: return x
        samp = kaki
    elif not ok.all():
        i = np.arange(w)
        for c in range(3): samp[:, c] = np.interp(i, i[ok], samp[ok, c])
    t = np.clip((e0 - el) / ew, 0, 1); t = t * t * (3 - 2 * t)
    m = (t * sky_mask)[..., None]
    return x * (1 - m) + samp[None] * m
