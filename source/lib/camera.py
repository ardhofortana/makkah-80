"""Continuous 80 s camera path (BRIEF section 10; source/extend_ending.py adds the 5 s closing orbit), Hermite-interpolated with non-uniform
Catmull-Rom velocities: velocity is continuous at every beat, and height does not dip between beats.

Each beat: time (s), bearing of the position from the Ka'bah (degrees), horizontal distance (m), height above the mataf (m),
lens (mm, 36 mm sensor), aim point (x, y, z). The end of the film starts from the matchmove of an HD dusk photo used as reference
(not included in the repo) (tools/matchmove_senja.py, 20 Dec 2026: camera (807, 1283, 777), heading 212.9°, pitched down 20.9°, 26 mm),
then the camera is lowered to 600 m, tilted up to 10.5° and turned 5° to the right for a more open composition: the sky grows from
±15% to ±36% of the frame height, the Clock Tower breaks into the sky, and the sunset direction enters the frame at ±87% of the width.
"""
import math
from .coords import bearing_xy

K = (0.0, 0.0, 6.0)            # Ka'bah, middle of the body
MATCH_CAM = (807.0, 1283.0, 777.0)               # matchmove result of the reference photo (cache/matchmove_senja.json)
MATCH_YAW, MATCH_PITCH, MATCH_LENS = 212.9, 20.9, 26.0
FINAL_CAM = (807.0, 1283.0, 600.0)               # final composition of the film: more open sky (see docstring)
FINAL_YAW, FINAL_PITCH, FINAL_LENS = 217.9, 10.5, 26.0

def _fwd(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch)
    return (math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p))

_f = _fwd(FINAL_YAW, FINAL_PITCH)
_s = 1550.0                                  # aim point on the view axis, as far away as the aim of the 69.8 beat
FINAL_TGT = tuple(c + _s * d for c, d in zip(FINAL_CAM, _f))

def P(b, d, h):
    x, y = bearing_xy(b, d); return (x, y, h)

# (time in s, position, aim, lens)
BEATS = [
    (0.0,  P(70, 21, 1.6),     (0.0, 0.0, 2.2),    26),   # among the footsteps, pilgrims left -> right
    (2.0,  P(64, 24, 3.0),     (0.0, 0.0, 4.0),    28),
    (4.5,  P(58, 50, 25),      (-5, -5, 4.0),      35),   # lane between the houses, flocks 1-2
    (7.5,  P(50, 70, 35),      K,                  35),   # white cloth comes down, three-quarter view
    (9.6,  P(42, 112, 60),     (0, 0, 0),          35),   # courtyard edge takes shape, houses collapse
    (11.0, P(44, 82, 40),      (0, 0, 2),          35),   # shadow of the Uthman portico
    (13.5, P(24, 33, 7),       (-1, 1, 5.5),       35),   # stone and threshold: door wall + Hijr side
    (15.4, P(36, 34, 9),       (0, 0, 6.5),        40),   # red hem
    (19.5, P(50, 160, 90),     (0, 0, 0),          35),   # open courtyard
    (22.0, P(60, 260, 150),    (0, 0, 0),          35),   # new space (Abbasid)
    (25.5, P(70, 110, 45),     (-10, -10, 4),      35),   # row of arches
    (28.7, P(58, 45, 15),      (0, 0, 7.0),        50),   # black cloth, in front of the door wall
    (31.0, P(80, 52, 4),       (0, 0, 9),          27),   # low in the courtyard, rising while turning (crosses the eastern portico at ±13.6 m)
    (34.0, P(95, 150, 55),     (0, 0, 0),          35),   # domes readable
    (39.5, P(80, 260, 130),    (0, 0, 0),          35),   # portico boundary complete
    (42.0, P(55, 250, 150),    (0, 0, 6),          35),   # high angle over the settlement (Ka'bah not hidden)
    (46.5, P(48, 160, 105),    (0, 0, 6),          35),   # looking down ±32° into the Ottoman courtyard
    (49.5, P(40, 280, 150),    (0, 0, 0),          35),   # mosque within the city
    (52.5, P(35, 300, 160),    (0, 0, 0),          35),   # old roofs -> transition
    (57.0, P(33, 300, 150),    (0, 0, 0),          35),
    (59.5, P(38, 175, 88),     (0, 0, 0),          35),   # new gallery filled
    (61.5, P(45, 125, 32),     (0, 0, 0),          35),   # mataf from the upper gallery (above the first Saudi gallery, east-west plan)
    (64.5, P(40, 400, 210),    (0, -60, 0),        35),   # plaza
    (67.0, P(32, 900, 500),    (-20, -150, 40),    35),   # hills and city
    (69.8, P(30, 1300, 720),   (-30, -200, 80),    33),   # the tower dominates
    (77.0, FINAL_CAM,          FINAL_TGT,          FINAL_LENS),
    (80.0, (FINAL_CAM[0] - 4, FINAL_CAM[1] - 6, FINAL_CAM[2] - 1), FINAL_TGT, FINAL_LENS),
]

def _ease(t):
    return t * t * (3 - 2 * t)

def _beats():
    out = []
    for i, (t, pos, tgt, lens) in enumerate(BEATS):
        if tgt is None:   # aim point halfway between the previous and the next beat
            tgt = tuple((a + b) / 2 for a, b in zip(BEATS[i - 1][2] or K, BEATS[i + 1][2]))
        out.append((t, pos, tgt, lens))
    return out

def _tangents(T, V, monotone_axes=()):
    """Velocity (units per second) at every beat: non-uniform Catmull-Rom, so velocity is
    continuous at every beat even though the time intervals differ. Axes in monotone_axes are kept
    from overshooting (Fritsch-Carlson): at a beat lower or higher than both of its neighbours
    the velocity is zero, so the camera pauses briefly at the turning point instead of
    passing beyond it, and does not dip below the beat heights."""
    n = len(T)
    M = []
    for i in range(n):
        if i == 0 or i == n - 1:
            M.append([0.0] * len(V[i]))          # start and stop gently
            continue
        m = [(V[i + 1][k] - V[i - 1][k]) / (T[i + 1] - T[i - 1]) for k in range(len(V[i]))]
        for k in monotone_axes:
            d0 = (V[i][k] - V[i - 1][k]) / (T[i] - T[i - 1])
            d1 = (V[i + 1][k] - V[i][k]) / (T[i + 1] - T[i])
            if d0 * d1 <= 0:
                m[k] = 0.0
            else:
                lim = 3 * min(abs(d0), abs(d1))
                m[k] = max(-lim, min(lim, m[k]))
        M.append(m)
    return M

_CACHE = {}

def _spline():
    if not _CACHE:
        B = _beats()
        T = [b[0] for b in B]
        P_ = [b[1] for b in B]
        G = [b[2] for b in B]
        MP = _tangents(T, P_, monotone_axes=(0, 1, 2))
        MG = _tangents(T, G, monotone_axes=(0, 1, 2))
        # beats 77 -> 80: the camera only drifts slowly; the velocity at 77 = that drift
        i77 = len(T) - 2
        MP[i77] = [(P_[-1][k] - P_[i77][k]) / (T[-1] - T[i77]) for k in range(3)]
        MG[i77] = [0.0, 0.0, 0.0]
        _CACHE.update(B=B, T=T, P=P_, G=G, MP=MP, MG=MG)
    return _CACHE

def _hermite(p0, p1, m0, m1, h, u):
    u2, u3 = u * u, u * u * u
    h00, h10, h01, h11 = 2 * u3 - 3 * u2 + 1, u3 - 2 * u2 + u, -2 * u3 + 3 * u2, u3 - u2
    return tuple(h00 * a + h10 * h * c + h01 * b + h11 * h * d for a, b, c, d in zip(p0, p1, m0, m1))

# Closing orbit (80-85 s): from the final composition the camera circles to the LEFT around
# its aim point, height and lens fixed. Angular speed rises from zero over ORBIT_NAIK s, holds, then falls to zero over
# ORBIT_TURUN s (sine-squared ramp: acceleration is continuous too). The path before 80 s is unchanged.
AKHIR = 85.0
ORBIT_SUDUT, ORBIT_NAIK, ORBIT_TURUN = 15.0, 1.9, 2.3

def _ramp(x):
    """Integral of sin^2(pi x / 2) from 0 to x (0..1): distance covered while the speed rises 0 -> 1."""
    return x / 2 - math.sin(math.pi * x) / (2 * math.pi)

def orbit_sudut(t):
    """Orbit angle (degrees) at time t (s): 0 at 80, ORBIT_SUDUT at 85."""
    u, D = min(max(t - BEATS[-1][0], 0.0), AKHIR - BEATS[-1][0]), AKHIR - BEATS[-1][0]
    a, b = ORBIT_NAIK, ORBIT_TURUN; total = a / 2 + (D - a - b) + b / 2
    if u <= a: s = a * _ramp(u / a)
    elif u <= D - b: s = a / 2 + (u - a)
    else: s = total - b * _ramp((D - u) / b)
    return ORBIT_SUDUT * s / total

def _orbit(t):
    pos, tgt, lens = BEATS[-1][1:]
    w = math.radians(orbit_sudut(t)); c, s = math.cos(w), math.sin(w)      # clockwise seen from above = to the camera's left
    dx, dy = pos[0] - tgt[0], pos[1] - tgt[1]
    return (tgt[0] + dx * c + dy * s, tgt[1] - dx * s + dy * c, pos[2]), tgt, lens

def at(t):
    """(position, aim point, lens) at time t (s)."""
    if t > BEATS[-1][0]: return _orbit(t)
    S = _spline()
    B, T = S['B'], S['T']
    if t <= T[0]:
        return B[0][1:]
    if t >= T[-1]:
        return B[-1][1:]
    for i in range(len(T) - 1):
        if T[i] <= t <= T[i + 1]:
            break
    h = T[i + 1] - T[i]
    u = (t - T[i]) / h
    pos = _hermite(S['P'][i], S['P'][i + 1], S['MP'][i], S['MP'][i + 1], h, u)
    tgt = _hermite(S['G'][i], S['G'][i + 1], S['MG'][i], S['MG'][i + 1], h, u)
    lens = B[i][3] + (B[i + 1][3] - B[i][3]) * _ease(u)
    pos = (pos[0], pos[1], max(pos[2], 1.2))      # do not go into the ground (mataf floor 0 m)
    return pos, tgt, lens
