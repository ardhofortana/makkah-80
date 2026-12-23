"""Shared city timeline: when traditional houses appear and disappear, and when modern buildings appear, per point.
Used by the hijaz module (traditional houses) and city (modern city) so the two do not overlap.

    from lib import citytime
    citytime.trad_in(x, y)     # film time (s) a traditional house at this point starts to appear (999 = never)
    citytime.trad_out(x, y)    # film time (s) the traditional house is demolished
    citytime.modern_in(x, y)   # film time (s) a modern building appears (999 = never)
All deterministic; small jitter from the position.
"""
import math
from . import plan

def _j(x, y, k=1.0):
    """deterministic jitter -k..k from the position."""
    h = math.sin(x * 12.9898 + y * 78.233) * 43758.5453
    return (2 * (h - math.floor(h)) - 1) * k

def _in_poly(x, y, poly):
    inside = False; n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            inside = not inside
    return inside

# demolition zones (world polygons, estimate C; tuned at stage 3 together with the saudi module)
Z_SAUDI1 = plan.rect_local(-150, 150, -140, 150) + []      # first gallery + ring road + Mas'a
Z_MASA = [(80, -110), (160, -110), (160, 360), (80, 360)]
Z_FAHD = [(-260, -200), (-120, -200), (-120, 80), (-260, 80)]
Z_WEST_PLAZA = [(-540, -380), (-240, -380), (-240, 180), (-540, 180)]
Z_AJYAD = [(-300, -620), (170, -620), (170, -240), (-300, -240)]
Z_NORTH = [(-640, 150), (80, 150), (80, 700), (-640, 700)]
Z_OMAR = [(-960, -470), (-300, -520), (-250, -210), (-320, 160), (-900, 260)]

_saudi_ft = None

def _saudi_t(x, y):
    """Film time (s) the gallery/Mas'a/Fahd wing starts to grow at this point (greybox.saudi.t_footprint), or None."""
    global _saudi_ft
    if _saudi_ft is None:
        try:
            from greybox.saudi import t_footprint
            _saudi_ft = t_footprint
        except Exception:
            _saudi_ft = False
    return _saudi_ft(x, y) if _saudi_ft else None

def trad_out(x, y):
    """Houses disappear at least 0.3 s before the Saudi building at that point starts to grow."""
    t = _trad_out_zone(x, y)
    ts = _saudi_t(x, y)
    return min(t, ts - 0.3) if ts is not None else t

def _trad_out_zone(x, y):
    if _in_poly(x, y, Z_MASA): return 50.0 + _j(x, y, 0.6) + 0.6
    if _in_poly(x, y, Z_SAUDI1): return 52.0 + 4.0 * min(1, math.hypot(x, y) / 160) + _j(x, y, 0.5)
    if _in_poly(x, y, Z_FAHD): return 60.0 + _j(x, y, 0.8) + 0.8
    if _in_poly(x, y, Z_WEST_PLAZA): return 60.5 + _j(x, y, 0.8) + 0.8
    if _in_poly(x, y, Z_AJYAD): return 63.0 + _j(x, y, 0.6) + 0.6
    if _in_poly(x, y, Z_NORTH): return 66.0 + 2.0 * (y - 150) / 550 + _j(x, y, 0.5)
    if _in_poly(x, y, Z_OMAR): return 66.0 + _j(x, y, 1.0) + 1.0
    r = math.hypot(x, y)                        # the outer city is gradually replaced by modern buildings
    return 55.0 + min(12.0, (r - 200) / 120) + _j(x, y, 1.5)

def trad_in(x, y):
    """The city grows outward from the forecourt: the 7th-century village (r < 350 m) is there from the start,
    Abbasid out to +-700 m, Ottoman +-1,000 m, 1880 densely built out to +-1,400 m in the valley."""
    r = math.hypot(x, y)
    if r < 350: return -1.0
    if r < 700: return 18.0 + (r - 350) / 350 * 8.0 + _j(x, y, 1.0)
    if r < 1000: return 30.0 + (r - 700) / 300 * 6.0 + _j(x, y, 1.0)
    if r < 1500: return 38.0 + (r - 1000) / 500 * 8.0 + _j(x, y, 1.0)
    return 999.0

def modern_in(x, y):
    """Modern buildings appear shortly after the traditional house at that point is gone; plazas and the mosque get none."""
    for z in (Z_MASA, Z_SAUDI1, Z_FAHD, Z_WEST_PLAZA, Z_NORTH):
        if _in_poly(x, y, z):
            return 999.0
    return trad_out(x, y) + 0.8 + abs(_j(x + 7, y - 3, 0.6))
