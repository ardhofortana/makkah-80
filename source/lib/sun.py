"""Matahari 20 Desember untuk setiap detik film (BRIEF bagian 11)."""
import datetime as dt, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'tools'))
from sun import sunpos, local   # tools/sun.py (NOAA)

DATE = dt.date(2026, 12, 20)
# detik film -> jam lokal (menit sejak tengah malam), interpolasi linear
CLOCK = [(0, 8*60+15), (10, 8*60+50), (20, 9*60+50), (30, 11*60), (40, 12*60+20), (50, 13*60+50),
         (60, 15*60+20), (70, 16*60+45), (75, 17*60+30), (78.5, 17*60+52), (80, 18*60)]

def clock(t):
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
