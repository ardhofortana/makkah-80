"""Matahari 20 Desember untuk setiap detik film (BRIEF bagian 11)."""
import datetime as dt, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tools'))
from sun import sunpos, local   # tools/sun.py (NOAA)

DATE = dt.date(2026, 12, 20)
# detik film -> jam lokal (menit sejak tengah malam), interpolasi linear
# dtk 0 = matahari terbit 06:58; bukit timur menahan sinar sampai +-07:40, jadi cahaya langsung pertama menyentuh
# Ka'bah sekitar dtk 7,3, saat kain putih turun (tools/sun.py + medan cache/terrain_scene.npz)
CLOCK = [(0, 6*60+58), (8, 7*60+44), (10, 8*60+10), (20, 9*60+50), (30, 11*60), (40, 12*60+20), (50, 13*60+50),
         (60, 15*60+20), (70, 16*60+45), (75, 17*60+30), (78.5, 17*60+52), (80, 18*60)]

SENJA_TAU = 0.7      # dtk 80-85: laju jam (5,3 menit per dtk) meluruh dengan tetapan waktu ini, jadi langit senja bertahan

def clock(t):
    (t0, m0), (t1, m1) = CLOCK[-2:]
    if t > t1:
        return m1 + (m1 - m0) / (t1 - t0) * SENJA_TAU * (1 - math.exp(-(t - t1) / SENJA_TAU))
    for (t0, m0), (t1, m1) in zip(CLOCK, CLOCK[1:]):
        if t <= t1:
            return m0 + (m1 - m0) * max(0.0, (t - t0)) / (t1 - t0)
    return CLOCK[-1][1]

def sun_at(t):
    """(elevasi, azimut) derajat; azimut dari utara searah jarum jam."""
    m = clock(t)
    hh, mm = int(m // 60), m % 60
    tt = local(DATE, hh, int(mm)) + dt.timedelta(seconds=(mm - int(mm)) * 60)
    return sunpos(tt)

def direction(t):
    """Vektor satuan ke arah matahari dalam koordinat adegan."""
    e, a = map(math.radians, sun_at(t))
    return (math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e))

def _kelvin_rgb(k):
    """Warna benda hitam (pendekatan Tanner Helland), dinormalkan ke kanal terbesar = 1, linear."""
    t = k / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [min(max(v, 0.0), 255.0) / 255.0 for v in (r, g, b)]
    c = [v ** 2.2 for v in c]                    # sRGB -> linear
    m = max(c); return tuple(v / m for v in c)

def light(e):
    """(energi W/m², warna linear) lampu matahari pada elevasi e derajat.
    Warna dari suhu warna yang turun di dekat cakrawala (±5.600 K tengah hari, ±4.200 K di 15°, ±2.900 K di 5°, ±2.000 K di cakrawala);
    energi turun dengan massa udara (Kasten-Young) dan padam sedikit di bawah cakrawala."""
    cct = 2000.0 + 3900.0 * (1 - math.exp(-max(e, 0.0) / 18.0))
    am = 1.0 / (math.sin(math.radians(max(e, 0.1))) + 0.50572 * (max(e, 0.1) + 6.07995) ** -1.6364)
    on = min(max((e + 1.0) / 4.0, 0.0), 1.0)
    return 4.0 * on * math.exp(-0.12 * (am - 1.0)), _kelvin_rgb(cct)
