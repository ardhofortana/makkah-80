"""The sun of 20 December for every second of the film (BRIEF section 11)."""
import datetime as dt, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tools'))
from sun import sunpos, local   # tools/sun.py (NOAA)

DATE = dt.date(2026, 12, 20)
# film time (s) -> local time (minutes since midnight), linear interpolation
# 0 s = sunrise 06:58; the eastern hills hold back the light until +-07:40, so the first direct light touches
# the Ka'bah around 7.3 s, as the white cloth comes down (tools/sun.py + terrain cache/terrain_scene.npz)
CLOCK = [(0, 6*60+58), (8, 7*60+44), (10, 8*60+10), (20, 9*60+50), (30, 11*60), (40, 12*60+20), (50, 13*60+50),
         (60, 15*60+20), (70, 16*60+45), (75, 17*60+30), (78.5, 17*60+52), (80, 18*60)]

SENJA_TAU = 0.7      # 80-85 s: the clock rate (5.3 minutes per s) decays with this time constant, so the dusk sky lingers

def clock(t):
    (t0, m0), (t1, m1) = CLOCK[-2:]
    if t > t1:
        return m1 + (m1 - m0) / (t1 - t0) * SENJA_TAU * (1 - math.exp(-(t - t1) / SENJA_TAU))
    for (t0, m0), (t1, m1) in zip(CLOCK, CLOCK[1:]):
        if t <= t1:
            return m0 + (m1 - m0) * max(0.0, (t - t0)) / (t1 - t0)
    return CLOCK[-1][1]

def sun_at(t):
    """(elevation, azimuth) in degrees; azimuth clockwise from north."""
    m = clock(t)
    hh, mm = int(m // 60), m % 60
    tt = local(DATE, hh, int(mm)) + dt.timedelta(seconds=(mm - int(mm)) * 60)
    return sunpos(tt)

def direction(t):
    """Unit vector towards the sun in scene coordinates."""
    e, a = map(math.radians, sun_at(t))
    return (math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e))

def _kelvin_rgb(k):
    """Blackbody colour (Tanner Helland approximation), normalised to largest channel = 1, linear."""
    t = k / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [min(max(v, 0.0), 255.0) / 255.0 for v in (r, g, b)]
    c = [v ** 2.2 for v in c]                    # sRGB -> linear
    m = max(c); return tuple(v / m for v in c)

def light(e):
    """(energy W/m², linear colour) of the sun lamp at elevation e degrees.
    Colour from a colour temperature that drops near the horizon (±5,600 K at midday, ±4,200 K at 15°, ±2,900 K at 5°, ±2,000 K at the horizon);
    energy falls with air mass (Kasten-Young) and fades out slightly below the horizon."""
    cct = 2000.0 + 3900.0 * (1 - math.exp(-max(e, 0.0) / 18.0))
    am = 1.0 / (math.sin(math.radians(max(e, 0.1))) + 0.50572 * (max(e, 0.1) + 6.07995) ** -1.6364)
    on = min(max((e + 1.0) / 4.0, 0.0), 1.0)
    return 4.0 * on * math.exp(-0.12 * (am - 1.0)), _kelvin_rgb(cct)
