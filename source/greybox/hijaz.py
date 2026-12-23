"""Traditional Hijazi town, grey-box (BRIEF 2, 6, 7): houses beyond ±110 m from the Ka'bah, from the 7th-century village
to the dense town of ±1880 (Sadiq Bey's photos), then demolished per Saudi zone.

Per-point schedule from lib/citytime (trad_in, trad_out); a house is never inside the plan of the mosque of its time
(lib/plan revision of 20 Dec 2026: OUTER is elongated east-west, Ziyadah on the north, Bab Ibrahim on the west). Within 110 m
houses only appear after the early module has finished (26 s), and only outside the mosque footprint.

The mosque's outer wall = the walls of the houses around it (docs/research/E_ottoman_mosque.md, section "Outer walls"; 1880 photo):
a row of 3-5 storey houses abuts the footprint (gap WALL_GAP 0.5 m), broken only at the lane in front of each door in
plan.GATES (forecourt as wide as the door, then a 4.5-6 m alley, 16-24 m long; east doors reach the Mas'a street), at the
footprints of the minarets plan.MINARETS_OTT, and at the Mas'a street. greybox.early also uses this mosque-edge geometry.

Layout:
  1. the main streets follow the valley floor (control points snapped to the wadi floor), the Mas'a is straight and 20 m wide;
     a street that begins near the mosque starts at the end of a door lane (Safa, Umm Hani, Umrah, Ziyadah);
  2. a row of houses abuts the mosque wall, then rows facing the Mas'a and the main streets;
  3. the rest is divided into quarters (Voronoi cells of ±90 m), each with a skewed block grid that follows the nearest
     street, the slope contour, or the mosque axis; blocks are split into 8-20 m lots, with 3-5 m alleys between blocks;
  4. density falls off outwards, no houses on slopes steeper than ~28 degrees or far above the valley floor.
Two generations per lot: a low one of 1-2 storeys (from trad_in), a tall one of 2-6 storeys that rises through the low one at
34-41.5 s (the row abutting the mosque wall: 33.5-34.5 s); the low generation is then hidden
inside it. Rawashin (wood) only on the tall generation < 500 m, on faces that look onto open space (not onto
the mosque wall or a minaret footprint). Houses on the old hills (the Bulbul/Omar caps) go down with their hill.

All houses are merged per time bucket (quantised t_in, t_out); the meshes are built directly with numpy.
"""
import math, random, time, zlib
import numpy as np
from lib import terrain, plan, citytime, camera

NAME = 'hijaz'
SEED = 1880

R_MAX = 1400.0             # town limit
R_EARLY = 112.0            # the early module owns the houses within 110 m until 26 s
T_EARLY_END = 26.0
STOREY0, STOREY = 4.2, 3.7  # ground storey, upper storey (BRIEF 6: 3.5-4 m)
PARAPET = 1.0
SLOPE_MAX = 28.0           # degrees
RAW_R = 500.0              # rawashin only within this radius
T_SWAP0, T_SWAP1 = 34.0, 41.5
T_LOW_HIDE = 43.0          # the low generation is hidden (already covered by the tall generation)
T_WALL_SW = 33.5           # row abutting the mosque wall: tall generation (3-5 storeys) at 33.5-34.5 s, after
                           # the Ottoman porticoes stand; before that, low 1-2 storey houses (Abbasid-Mamluk)
DUR_IN, DUR_OUT = 1.0, 0.8
Q_IN, Q_OUT, Q_DIRECT = 0.5, 0.25, 1.0   # time quantisation for the merged buckets
CAP_DEFAULT = {'bulbul': (63.0, 2.0), 'omar': (66.0, 3.5)}   # same as build_animatic.terrain_objs
CAP_DROP_H = 70.0

# ----------------------------------------------------------------------------------------------- mosque edge
# Also used by greybox.early. A "local" rectangle = (u0, u1, v0, v1) in mosque axes (plan.to_local).
KAABA_UV = plan.to_local(0.0, 0.0)
WALL_GAP = 0.5             # gap between house face and the outer face of the mosque wall (houses abut)
ZONE_M = 0.3               # margin of the mosque footprint test (< WALL_GAP)
ALLEY_FC = 8.0             # small forecourt in front of a door: door width + 2 x PORTAL, this deep
PORTAL = 1.7               # portal frame of the Ottoman doors (greybox.arcades: 1.1 m + 0.3 m parapet) + 0.3 m
ALLEY_W = (4.5, 6.0)       # alley width beyond the forecourt
ALLEY_L = (16.0, 24.0)     # lane length from the wall face (east doors: up to the Mas'a street)
MIN_HALF, MIN_OUT = 4.0, 6.5   # minaret footprint: 8 m along the wall, from 0.5 m inside to 6.5 m outside the face
MIN_ABB = (1.6, 2.8)       # Abbasid corner minarets (greybox.arcades): centre 1.6 m inside the OUTER corner, base 4.6 m
                           # (protrudes 0.7 m beyond the face) + 0.5 m margin
MASA_X0 = plan.MASA['x'] - plan.MASA['width_1'] / 2
MASA_RECT = (MASA_X0, plan.MASA['x'] + plan.MASA['width_1'] / 2, plan.MASA['y_safa'], plan.MASA['y_marwah'])  # world

def abb_t(u, v):
    """Second at which the Abbasid part at local point (u, v) stands: al-Mansur = west OR north of the Ka'bah (L shape,
    plan.ABBASID['t_mansur']), al-Mahdi = the rest, in the southeast (t_mahdi)."""
    A = plan.ABBASID
    return A['t_mansur'] if (u < KAABA_UV[0] or v > KAABA_UV[1]) else A['t_mahdi']

def wall_base(side, annex=None):
    """Outer wall face (local u or v) on side `side`; annex = the outer wall of that added courtyard."""
    if annex == 'ziyadah':
        return plan.ZIYADAH['v1']
    if annex == 'ibrahim':
        return plan.BAB_IBRAHIM['u0']
    o = plan.OUTER
    return {'N': o['v1'], 'S': o['v0'], 'E': o['u1'], 'W': o['u0']}[side]

def wall_rect(side, base, s0, s1, d0, d1):
    """Local rectangle from wall coordinates: s along the wall, d outwards from the face at base."""
    if side == 'N': return (s0, s1, base + d0, base + d1)
    if side == 'S': return (s0, s1, base - d1, base - d0)
    if side == 'E': return (base + d0, base + d1, s0, s1)
    return (base - d1, base - d0, s0, s1)

def wall_xy(side, base, s, d):
    """World point at wall coordinates."""
    return plan.to_world(*{'N': (s, base + d), 'S': (s, base - d), 'E': (base + d, s), 'W': (base - d, s)}[side])

def _h01(key):
    return (zlib.crc32(key.encode()) % 10007) / 10006.0

def masa_dist(side, base, s):
    """Perpendicular distance from the wall face (east side) to the west edge of the Mas'a street."""
    x0, _ = wall_xy(side, base, s, 0.0)
    return (MASA_X0 - x0) / math.cos(math.radians(plan.ROT))

def gate_alleys():
    """[(key, local rectangle, t_from, t_to)] the lanes that must stay empty in front of each door in plan.GATES:
    a forecourt as wide as the door + portal frame (arches x GATE_ARCH_W + 2 x PORTAL), ALLEY_FC deep (it also holds
    the 1.5 m sill and the 0.9 m portal parapet in front of the wall), then an alley ALLEY_W wide out to ALLEY_L.
    East doors: up to the Mas'a street (Bab Ali leads straight to the Mas'a). Doors of added courtyards: a lane in front of
    that courtyard's outer wall from its t; before that, an opening in the main wall (inside the added courtyard's footprint)."""
    out = []
    for key, side, pos, n, annex in plan.GATES:
        fw = n * plan.GATE_ARCH_W + 2 * PORTAL
        aw = min(max(fw, ALLEY_W[0]), ALLEY_W[1])
        base = wall_base(side, annex)
        t_main = abb_t(*plan.wall_point(side, pos))
        t = plan.ZIYADAH['t'] if annex == 'ziyadah' else plan.BAB_IBRAHIM['t'] if annex == 'ibrahim' else t_main
        L = ALLEY_L[0] + (ALLEY_L[1] - ALLEY_L[0]) * _h01(key)
        if side == 'E' and not annex:
            L = max(masa_dist(side, base, pos - fw / 2), masa_dist(side, base, pos + fw / 2)) + 1.0
        out.append((key, wall_rect(side, base, pos - fw / 2, pos + fw / 2, -0.5, min(ALLEY_FC, L)), t, 999.0))
        if L > ALLEY_FC:
            out.append((key, wall_rect(side, base, pos - aw / 2, pos + aw / 2, -0.5, L), t, 999.0))
        if annex:
            out.append((key + '_dalam', wall_rect(side, wall_base(side), pos - fw / 2, pos + fw / 2, -0.5, ALLEY_FC), t_main, t))
    return out

def gate_end(key, extra=0.0):
    """World point at the end of a door lane (for the start of a main street)."""
    _, side, pos, n, annex = plan.gate(key)
    return wall_xy(side, wall_base(side, annex), pos, ALLEY_L[0] + (ALLEY_L[1] - ALLEY_L[0]) * _h01(key) + extra)

def minaret_rects():
    """[(key, local rectangle, t_from)] footprints of the minarets in plan.MINARETS_OTT (±6 m at the outer wall face, with margin)
    and of the 4 Abbasid corner minarets (23.5 s to ±31 s; at the OUTER corners, protruding slightly). t_from = the second of
    their wall section (earlier than the minaret itself)."""
    out = [(key, wall_rect(side, wall_base(side), pos - MIN_HALF, pos + MIN_HALF, -0.5, MIN_OUT),
            abb_t(*plan.wall_point(side, pos))) for key, side, pos, H in plan.MINARETS_OTT]
    o = plan.OUTER; i, h = MIN_ABB
    for nm, cu, cv in (('abb_barat_daya', o['u0'] + i, o['v0'] + i), ('abb_tenggara', o['u1'] - i, o['v0'] + i),
                       ('abb_timur_laut', o['u1'] - i, o['v1'] - i), ('abb_barat_laut', o['u0'] + i, o['v1'] - i)):
        out.append((nm, (cu - h, cu + h, cv - h, cv + h), abb_t(cu, cv)))
    return out

def mosque_rects():
    """[(part, local rectangle, second it stands)] mosque footprint: OUTER = al-Mansur (L: west and north of the Ka'bah) +
    al-Mahdi (southeast), then Ziyadah (Dar al-Nadwa) and Bab Ibrahim."""
    o, Z, B, A = plan.OUTER, plan.ZIYADAH, plan.BAB_IBRAHIM, plan.ABBASID
    ku, kv = KAABA_UV
    return [('mansur', (o['u0'], ku, o['v0'], o['v1']), A['t_mansur']),
            ('mansur', (ku, o['u1'], kv, o['v1']), A['t_mansur']),
            ('mahdi', (ku, o['u1'], o['v0'], kv), A['t_mahdi']),
            ('ziyadah', (Z['u0'], Z['u1'], Z['v0'], Z['v1']), Z['t']),
            ('ibrahim', (B['u0'], B['u1'], B['v0'], B['v1']), B['t'])]

def sat_hits(P, z, m=0.0):
    """Does the convex polygon P [(a, b)] cut into (not merely touch) the axis-aligned rectangle
    z = (a0, a1, b0, b1) enlarged by m?"""
    a0, a1, b0, b1 = z[0] - m, z[1] + m, z[2] - m, z[3] + m
    xs = [p[0] for p in P]; ys = [p[1] for p in P]
    if max(xs) <= a0 or min(xs) >= a1 or max(ys) <= b0 or min(ys) >= b1:
        return False
    Q = ((a0, b0), (a1, b0), (a1, b1), (a0, b1))
    n = len(P)
    for i in range(n):
        nx, ny = P[i][1] - P[(i + 1) % n][1], P[(i + 1) % n][0] - P[i][0]
        pa = [p[0] * nx + p[1] * ny for p in P]; pb = [q[0] * nx + q[1] * ny for q in Q]
        if max(pa) <= min(pb) + 1e-9 or max(pb) <= min(pa) + 1e-9:
            return False
    return True

MOSQUE = mosque_rects()
ALLEYS = gate_alleys()
MINARETS = minaret_rects()
# lots whose nearest corner is farther than this cannot touch the footprint, a lane or a minaret
# (farthest point of those rectangles + 20 m, > half the diagonal of the largest lot)
NEAR_R = max(math.hypot(*p) for z in [m[1] for m in MOSQUE + ALLEYS + MINARETS] for p in plan.rect_local(*z)) + 20.0

def mosque_hit(corners, m=ZONE_M):
    """Earliest second of a mosque part whose footprint this world polygon cuts, or None."""
    Lc = [plan.to_local(x, y) for x, y in corners]
    ts = [t for _, z, t in MOSQUE if sat_hits(Lc, z, m)]
    return min(ts) if ts else None

def open_hit(corners, m=0.0):
    """Does this world polygon cut space that must always stay empty: the Mas'a street, door lanes, minaret footprints?"""
    if sat_hits(corners, MASA_RECT, m):
        return True
    Lc = [plan.to_local(x, y) for x, y in corners]
    return (any(sat_hits(Lc, z, m) for _, z, t0, t1 in ALLEYS if t1 > 900)
            or any(sat_hits(Lc, z, m) for _, z, _t in MINARETS))

def _in_rects(x, y, rects, m):
    """World points (array) inside any of the local rectangles (enlarged by m)?"""
    r = math.radians(plan.ROT); c = plan.MASJID_C
    dx, dy = np.asarray(x, float) - c[0], np.asarray(y, float) - c[1]
    u, v = dx * math.cos(r) + dy * math.sin(r), -dx * math.sin(r) + dy * math.cos(r)
    out = np.zeros(np.shape(u), bool)
    for z in rects:
        out |= (u > z[0] - m) & (u < z[1] + m) & (v > z[2] - m) & (v < z[3] + m)
    return out

# Old main streets (estimate C): rough control points, snapped to the valley floor and then smoothed.
# The names are only labels: al-Ghazza to al-Ma'la (NNE), Ajyad (SSE), al-Misfalah (SSW), al-Syubaikah to the west,
# al-Syamiyah to the northwest, Syi'b Ali/Suq al-Lail to the northeast. Those that begin near the mosque start at the end
# of a door lane: Ajyad from Bab al-Safa, Misfalah from Bab Umm Hani, Syubaikah from Bab al-Umrah, Syamiyah from Bab al-Ziyadah.
STREETS = [
    ('ghazza', 12.0, [(114, 328), (160, 430), (230, 560), (300, 700), (280, 850), (270, 980), (300, 1120),
                      (340, 1280), (400, 1440)]),
    ('ajyad', 11.0, [gate_end('safa'), (60, -260), (120, -430), (170, -600), (190, -800), (220, -1000), (260, -1200),
                     (300, -1440)]),
    ('misfalah', 12.0, [gate_end('umm_hani'), (-150, -240), (-240, -420), (-310, -640), (-400, -880), (-470, -1090),
                        (-560, -1290), (-620, -1450)]),
    ('syubaikah', 10.0, [gate_end('umrah'), (-240, 90), (-420, 120), (-650, 170), (-900, 200), (-1150, 260),
                         (-1440, 320)]),
    ('syamiyah', 9.0, [gate_end('ziyadah'), (-120, 260), (-230, 420), (-380, 560), (-560, 700), (-760, 850)]),
    ('syib_ali', 8.0, [(124, 230), (220, 250), (330, 260), (450, 240), (580, 260)]),
    ('jiyad', 8.0, [(124, -40), (200, -150), (260, -300), (330, -450)]),
]
MASA_W = plan.MASA['width_1']


# ----------------------------------------------------------------------------------------------- terrain

def _bilin(arr, x, y):
    z, x0, y0, dx = terrain.grid()
    i = (np.asarray(x, float) - x0) / dx; j = (y0 - np.asarray(y, float)) / dx
    i0 = np.clip(np.floor(i).astype(int), 0, arr.shape[1] - 2); j0 = np.clip(np.floor(j).astype(int), 0, arr.shape[0] - 2)
    fx = np.clip(i - i0, 0, 1); fy = np.clip(j - j0, 0, 1)
    return (arr[j0, i0] * (1 - fx) * (1 - fy) + arr[j0, i0 + 1] * fx * (1 - fy)
            + arr[j0 + 1, i0] * (1 - fx) * fy + arr[j0 + 1, i0 + 1] * fx * fy)

def ground(x, y):
    """Surface the houses stand on: terrain + the old hills that are levelled later."""
    h = terrain.height(x, y)
    for c in terrain.CAPS.values():
        h = h + _bilin(c, x, y)
    return h

def caps_at(x, y):
    return [k for k, c in terrain.CAPS.items() if np.any(_bilin(c, x, y) > 0.5)]


class Field:
    """20 m grid: height, slope, height above the valley floor, orientation noise and density-cluster noise."""
    def __init__(self, rng, half=1600.0, step=20.0):
        self.half, self.step = half, step
        n = int(2 * half / step) + 1
        self.xs = -half + step * np.arange(n)
        X, Y = np.meshgrid(self.xs, self.xs[::-1])
        self.X, self.Y = X, Y
        G = ground(X, Y)
        self.G = G
        gy, gx = np.gradient(G, step); gy = -gy
        self.gx, self.gy = gx, gy
        self.slope = np.degrees(np.arctan(np.hypot(gx, gy)))
        k = int(350 / step)                     # valley floor: min within +-350 m, then smoothed
        mn = G.copy()
        for ax in (0, 1):
            pad = np.pad(mn, [(k, k) if a == ax else (0, 0) for a in (0, 1)], mode='edge')
            mn = np.min(np.stack([np.take(pad, range(s, s + n), axis=ax) for s in range(2 * k + 1)]), axis=0)
        fl = mn
        for _ in range(3):
            fl = _blur(fl, 4)
        self.relief = G - fl
        self.Gs = _blur(_blur(G, 2), 2)           # smoothed for snapping the streets
        # two-octave value noise
        nz = np.zeros_like(G)
        for sp, amp in ((240.0, 0.65), (90.0, 0.35)):
            m = int(2 * half / sp) + 3
            r = np.array([[rng.random() for _ in range(m)] for _ in range(m)])
            nz += amp * _bilin_grid(r, (X + half) / sp, (half - Y) / sp)
        self.noise = nz
        cl = np.zeros_like(G)                     # block-cluster noise, rank-normalised -> uniform 0..1
        for sp, amp in ((260.0, 0.55), (75.0, 0.45)):
            m = int(2 * half / sp) + 3
            r = np.array([[rng.random() for _ in range(m)] for _ in range(m)])
            cl += amp * _bilin_grid(r, (X + half) / sp, (half - Y) / sp)
        rk = np.empty(cl.size); rk[np.argsort(cl.ravel())] = np.arange(cl.size)
        self.cluster = (rk / cl.size).reshape(cl.shape)

    def at(self, arr, x, y):
        i = np.clip(np.round((np.asarray(x) + self.half) / self.step).astype(int), 0, len(self.xs) - 1)
        j = np.clip(np.round((self.half - np.asarray(y)) / self.step).astype(int), 0, len(self.xs) - 1)
        return arr[j, i]

def _blur(a, k):
    out = a.copy()
    for ax in (0, 1):
        pad = np.pad(out, [(k, k) if b == ax else (0, 0) for b in (0, 1)], mode='edge')
        n = out.shape[ax]
        out = sum(np.take(pad, range(s, s + n), axis=ax) for s in range(2 * k + 1)) / (2 * k + 1)
    return out

def _bilin_grid(r, u, v):
    i0 = np.clip(np.floor(u).astype(int), 0, r.shape[1] - 2); j0 = np.clip(np.floor(v).astype(int), 0, r.shape[0] - 2)
    fx = np.clip(u - i0, 0, 1); fy = np.clip(v - j0, 0, 1)
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    return (r[j0, i0] * (1 - fx) * (1 - fy) + r[j0, i0 + 1] * fx * (1 - fy) + r[j0 + 1, i0] * (1 - fx) * fy
            + r[j0 + 1, i0 + 1] * fx * fy)


# ----------------------------------------------------------------------------------------------- streets

def _snap_streets(F):
    """Snap control points (r > 220 m) to the valley floor, perpendicular to the street, then smooth (Chaikin)."""
    out = [('masa', MASA_W, [(plan.MASA['x'], plan.MASA['y_safa'] - 5.0), (plan.MASA['x'], plan.MASA['y_marwah'] + 5.0)])]
    for name, w, pts in STREETS:
        P = [tuple(map(float, p)) for p in pts]
        for it in range(2):
            Q = list(P)
            for i in range(1, len(P)):
                x, y = P[i]
                if math.hypot(x, y) < 220:
                    continue
                a = P[i - 1]; b = P[min(i + 1, len(P) - 1)]
                dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / L, dx / L
                ss = np.arange(-60, 61, 5.0)
                g = F.at(F.Gs, x + ss * nx, y + ss * ny) + 0.06 * np.abs(ss)
                s = ss[int(np.argmin(g))]
                Q[i] = (x + s * nx * 0.7, y + s * ny * 0.7)
            P = Q
        for _ in range(2):                       # Chaikin, endpoints fixed
            R = [P[0]]
            for i in range(len(P) - 1):
                a, b = P[i], P[i + 1]
                R += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
            R.append(P[-1]); P = R
        out.append((name, w, P))
    return out

def _segments(streets):
    S = []
    for name, w, P in streets:
        for i in range(len(P) - 1):
            S.append((P[i][0], P[i][1], P[i + 1][0], P[i + 1][1], w))
    return np.array(S)

def _seg_dist(px, py, S):
    """Point distance to each segment -> (minimum distance, segment index)."""
    px = np.asarray(px, float)[..., None]; py = np.asarray(py, float)[..., None]
    ax, ay, bx, by = S[:, 0], S[:, 1], S[:, 2], S[:, 3]
    dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy + 1e-9
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / L2, 0, 1)
    d = np.hypot(px - ax - t * dx, py - ay - t * dy)
    return d.min(-1), d.argmin(-1)


# ----------------------------------------------------------------------------------------------- orientation

def orientation(F, S):
    """House angle (rad) on the terrain grid, averaged in 4*theta space (a rectangle has 90 degree symmetry)."""
    X, Y = F.X, F.Y
    flat = np.stack([X.ravel(), Y.ravel()], 1)
    d = np.empty(len(flat)); idx = np.empty(len(flat), int)
    for k in range(0, len(flat), 4000):
        d[k:k + 4000], idx[k:k + 4000] = _seg_dist(flat[k:k + 4000, 0], flat[k:k + 4000, 1], S)
    d = d.reshape(X.shape); idx = idx.reshape(X.shape)
    phi_s = np.arctan2(S[idx, 3] - S[idx, 1], S[idx, 2] - S[idx, 0])
    w_s = 3.0 * np.exp(-(d / 60.0) ** 2)
    phi_c = np.arctan2(F.gy, F.gx) + math.pi / 2
    w_c = np.clip((F.slope - 5.0) / 10.0, 0, 1) * 2.0
    r = np.hypot(X, Y)
    w_m = 4.0 * np.exp(-(r / 260.0) ** 2)
    phi_m = math.radians(plan.ROT)
    phi_n = F.noise * math.pi * 1.3
    c = w_s * np.cos(4 * phi_s) + w_c * np.cos(4 * phi_c) + w_m * math.cos(4 * phi_m) + 0.4 * np.cos(4 * phi_n)
    s = w_s * np.sin(4 * phi_s) + w_c * np.sin(4 * phi_c) + w_m * math.sin(4 * phi_m) + 0.4 * np.sin(4 * phi_n)
    return np.arctan2(s, c) / 4


# ----------------------------------------------------------------------------------------------- lots

class Raster:
    """1 m occupancy grid: -1 empty, -2 street, >= 0 lot index."""
    def __init__(self, half=1450.0, res=1.0):
        self.half, self.res = half, res
        self.n = int(2 * half / res)
        self.own = np.full((self.n, self.n), -1, np.int32)

    def window(self, cx, cy, rad):
        i0 = max(int((cx - rad + self.half) / self.res), 0); i1 = min(int((cx + rad + self.half) / self.res) + 1, self.n)
        j0 = max(int((self.half - cy - rad) / self.res), 0); j1 = min(int((self.half - cy + rad) / self.res) + 1, self.n)
        if i1 <= i0 or j1 <= j0:
            return None
        xs = -self.half + (np.arange(i0, i1) + 0.5) * self.res
        ys = self.half - (np.arange(j0, j1) + 0.5) * self.res
        return (j0, j1, i0, i1), xs, ys

    def local(self, cx, cy, rot, rad):
        w = self.window(cx, cy, rad)
        if w is None:
            return None
        sl, xs, ys = w
        X, Y = np.meshgrid(xs - cx, ys - cy)
        c, s = math.cos(rot), math.sin(rot)
        return sl, X * c + Y * s, -X * s + Y * c

    def free(self, x, y):
        i = ((np.asarray(x) + self.half) / self.res).astype(int); j = ((self.half - np.asarray(y)) / self.res).astype(int)
        ok = (i >= 0) & (i < self.n) & (j >= 0) & (j < self.n)
        out = np.ones(np.shape(x), bool)
        out[ok] = self.own[j[ok], i[ok]] < 0
        return out

    def mark_local(self, z, code=-2):
        """Mark empty cells inside the mosque-local rectangle z as street (door lanes, minaret footprints)."""
        P = plan.rect_local(*z)
        cx, cy = sum(p[0] for p in P) / 4, sum(p[1] for p in P) / 4
        w = self.window(cx, cy, 0.5 * math.hypot(z[1] - z[0], z[3] - z[2]) + 2.0)
        if w is None:
            return
        (j0, j1, i0, i1), xs, ys = w
        X, Y = np.meshgrid(xs, ys)
        m = _in_rects(X, Y, [z], 0.6)
        sub = self.own[j0:j1, i0:i1]
        sub[m & (sub == -1)] = code

    def mark_streets(self, S):
        for ax, ay, bx, by, w in S:
            L = math.hypot(bx - ax, by - ay)
            cx, cy = (ax + bx) / 2, (ay + by) / 2
            loc = self.local(cx, cy, math.atan2(by - ay, bx - ax), L / 2 + w)
            if loc is None:
                continue
            (j0, j1, i0, i1), U, V = loc
            # capsule: distance to the segment < w/2
            du = np.maximum(np.abs(U) - L / 2, 0)
            m = np.hypot(du, V) < w / 2
            sub = self.own[j0:j1, i0:i1]
            sub[m & (sub == -1)] = -2


def _rect_corners(cx, cy, sx, sy, rot):
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + a * c - b * s, cy + a * s + b * c) for a, b in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2))]

class Layout:
    def __init__(self, rng):
        self.rng = rng
        self.lots = []          # one dict per lot
        t = time.time()
        self.F = Field(rng)
        self.streets = _snap_streets(self.F)
        self.S = _segments(self.streets)
        self.theta = orientation(self.F, self.S)
        self.R = Raster()
        self.R.mark_streets(self.S)
        self.t_field = time.time() - t
        self.rejects = {}
        self.phase = 'main'

    def _rej(self, k):
        self.rejects[k] = self.rejects.get(k, 0) + 1
        return k

    def density(self, x, y):
        """Chance that a lot is filled: dense near the Haram, thinning outwards, zero far above the valley floor."""
        F = self.F
        r = math.hypot(x, y)
        p_r = 1.0 if r < 420 else max(0.32, 1.0 - 0.68 * (r - 420) / 980)
        rel = float(F.at(F.relief, x, y))
        p_rel = min(max((64.0 - rel) / 30.0, 0.0), 1.0)
        return p_r * p_rel

    def accept(self, x, y):
        """Clusters: spatial noise (not per-lot randomness) so the town edge is groups of blocks, not a scatter."""
        u = 0.85 * float(self.F.at(self.F.cluster, x, y)) + 0.15 * self.rng.random()
        return u < self.density(x, y)

    def try_lot(self, cx, cy, sx, sy, rot, group, front=False, dens=True, wall=False):
        """Test and place one lot. rot in radians. group = id of the quarter/row (distance between groups >= 1.5 m).
        Phase 'main': must not cut the mosque footprint (OUTER, Ziyadah, Bab Ibrahim; margin ZONE_M). Phase 'temp':
        only lots inside the mosque footprint farther out than 112 m, which exist before the expansion and are demolished
        by it. Both phases: never on the Mas'a street, a door lane or a minaret footprint.
        Returns True or the reason for rejection."""
        r = math.hypot(cx, cy)
        if r > R_MAX + 40 or sx < 5.5 or sy < 5.5:
            return self._rej('size')
        if self.phase == 'temp' and r > 260:
            return self._rej('temp_far')
        corners = _rect_corners(cx, cy, sx, sy, rot)
        rc = min(math.hypot(*p) for p in corners)
        if rc > R_MAX:
            return self._rej('rmax')
        if dens and not self.accept(cx, cy):
            return self._rej('density')
        early = rc < R_EARLY                     # inside the early module's area until 26 s
        near = rc < NEAR_R
        zone = near and mosque_hit(corners) is not None
        if self.phase == 'main' and zone:
            return self._rej('mosque')
        if self.phase == 'temp' and (not zone or early):
            return self._rej('temp_out')
        if (near or MASA_RECT[0] - 25 < cx < MASA_RECT[1] + 25) and open_hit(corners):
            return self._rej('open')
        # slope: 3x3 ground samples
        a = np.array([-0.5, 0.0, 0.5])
        A, B = np.meshgrid(a * sx, a * sy)
        c, s = math.cos(rot), math.sin(rot)
        gx = cx + A * c - B * s; gy = cy + A * s + B * c
        g = ground(gx, gy)
        drop = float(g.max() - g.min())
        if drop > math.tan(math.radians(SLOPE_MAX)) * max(sx, sy) * 0.75 + 0.5 or float(self.F.at(self.F.slope, cx, cy)) > SLOPE_MAX + 2:
            return self._rej('slope')
        # occupancy
        loc = self.R.local(cx, cy, rot, 0.5 * math.hypot(sx, sy) + 2.0)
        if loc is None:
            return self._rej('edge')
        (j0, j1, i0, i1), U, V = loc
        sub = self.R.own[j0:j1, i0:i1]
        inner = (np.abs(U) <= sx / 2 - 0.15) & (np.abs(V) <= sy / 2 - 0.15)
        if np.any(sub[inner] != -1):
            return self._rej('overlap')
        outer = (np.abs(U) <= sx / 2 + 1.5) & (np.abs(V) <= sy / 2 + 1.5)
        ids = np.unique(sub[outer]); ids = ids[ids >= 0]
        if len(ids) and any(self.lots[i]['group'] != group for i in ids):
            return self._rej('lane')
        k = len(self.lots)
        sub[(np.abs(U) <= sx / 2) & (np.abs(V) <= sy / 2) & (sub == -1)] = k
        self.lots.append(dict(i=k, x=cx, y=cy, sx=sx, sy=sy, rot=rot, group=group, front=front, wall=wall, early=early,
                              temp=self.phase == 'temp', r=r, gmin=float(g.min()), gmean=float(g.mean()), gmax=float(g.max()), corners=corners))
        return True

    # --- row abutting the mosque wall
    def wall_rows(self, group=900, group_east=10, bands=3):
        """Rows of houses around the mosque (OUTER + Ziyadah + Bab Ibrahim), parallel to its walls. The first row
        abuts the outer wall face (gap WALL_GAP), broken only at door lanes and minaret footprints; width 7-13 m,
        depth 10-16 m; on the east wall the depth reaches the Mas'a street (one group with the Mas'a row; split in two
        if > 19 m). The 2nd and 3rd rows lie behind it (alleys 2-3.5 m, depth 9-14 m), broken at door lanes and
        streets. Convex corners are filled by extending a row; at concave corners a row shifts until there is room."""
        rng = self.rng
        o, Z, B = plan.OUTER, plan.ZIYADAH, plan.BAB_IBRAHIM
        edges = [   # (side, face, s0, s1, convex corner at s0, at s1); counter-clockwise perimeter from the southwest
            ('S', o['v0'], o['u0'], o['u1'], 1, 1),
            ('E', o['u1'], o['v0'], o['v1'], 1, 1),
            ('N', o['v1'], Z['u1'], o['u1'], 0, 1),
            ('E', Z['u1'], Z['v0'], Z['v1'], 0, 1),
            ('N', Z['v1'], Z['u0'], Z['u1'], 1, 1),
            ('W', Z['u0'], Z['v0'], Z['v1'], 0, 1),
            ('N', o['v1'], o['u0'], Z['u0'], 1, 0),
            ('W', o['u0'], B['v1'], o['v1'], 0, 1),
            ('N', B['v1'], B['u0'], B['u1'], 1, 0),
            ('W', B['u0'], B['v0'], B['v1'], 1, 1),
            ('S', B['v0'], B['u0'], B['u1'], 1, 0),
            ('W', o['u0'], o['v0'], B['v0'], 1, 0),
        ]
        d0 = WALL_GAP
        for k in range(bands):
            dep = (10.0, 16.0) if k == 0 else (9.0, 14.0)
            for side, base, s0, s1, c0, c1 in edges:
                east = side == 'E' and base == o['u1']
                if east and k > 0:
                    continue
                rot = math.radians(plan.ROT + (0.0 if side in 'NS' else 90.0))
                a0 = s0 - (d0 + dep[1] if c0 else -WALL_GAP)
                b0 = s1 + (d0 + dep[1] if c1 else -WALL_GAP)
                blocked = []
                for _, z, t0, t1 in ALLEYS + [(m[0], m[1], 0.0, 999.0) for m in MINARETS]:
                    if t1 < 900:
                        continue
                    # local rectangle -> (s, d) on this wall
                    if side in 'NS':
                        sr, dr = (z[0], z[1]), ((z[2] - base, z[3] - base) if side == 'N' else (base - z[3], base - z[2]))
                    else:
                        sr, dr = (z[2], z[3]), ((z[0] - base, z[1] - base) if side == 'E' else (base - z[1], base - z[0]))
                    if dr[1] > d0 and dr[0] < d0 + dep[1] and sr[1] > a0 and sr[0] < b0:
                        blocked.append((sr[0] - 0.3, sr[1] + 0.3))
                free, a = [], a0
                for p, q in sorted(blocked):
                    if p > a:
                        free.append((a, min(p, b0)))
                    a = max(a, q)
                if a < b0:
                    free.append((a, b0))
                for a, b in free:
                    s = a
                    while b - s >= 5.8:
                        w = rng.uniform(7.0, 13.0)
                        if b - s - w < 6.0:
                            w = b - s if b - s <= 16.0 else (b - s) / 2
                        dp = rng.uniform(*dep)
                        for ww in (w, 0.72 * w, 6.0):
                            if ww < 5.8 or ww > b - s + 1e-6:
                                continue
                            if self._wall_lot(side, base, s, s + ww - 0.3, d0, dp, rot,
                                              group_east if east else group + k, east, k == 0) is True:
                                s += ww
                                break
                        else:
                            s += 1.0
            d0 += dep[1] + rng.uniform(2.0, 3.5)

    def _wall_lot(self, side, base, sa, sb, d0, dp, rot, group, east, first):
        deps = [dp]
        if east:                                  # east wall: up to the edge of the Mas'a (the wall is skewed 9.4 degrees)
            dmax = min(masa_dist(side, base, sa), masa_dist(side, base, sb)) - 0.3 - WALL_GAP
            if dmax < 6.0:
                return self._rej('wall_masa')
            if dmax <= 19.0:
                deps = [dmax]
            else:
                d1 = dmax * self.rng.uniform(0.45, 0.55)
                deps = [d1, dmax - d1 - 0.3]
        d, res = d0, None
        for k, dd in enumerate(deps):
            cx, cy = wall_xy(side, base, (sa + sb) / 2, d + dd / 2)
            r = self.try_lot(cx, cy, sb - sa, dd, rot, group, front=True, dens=False, wall=first)
            if k == 0:
                res = r
                if r is not True:
                    return r
            d += dd + 0.3
        return res

    # --- row facing a street
    def frontage(self, P, w, group0, depth=(11.0, 17.0), width=(8.0, 14.0), sides=(1, -1)):
        rng = self.rng
        for side in sides:
            g = group0 + (0 if side > 0 else 1)
            for i in range(len(P) - 1):
                ax, ay = P[i]; bx, by = P[i + 1]
                L = math.hypot(bx - ax, by - ay)
                if L < 4:
                    continue
                ux, uy = (bx - ax) / L, (by - ay) / L
                nx, ny = -uy * side, ux * side
                rot = math.atan2(uy, ux)
                s = rng.uniform(0, 4)
                while s < L:
                    wl = rng.uniform(*width); dp = rng.uniform(*depth)
                    if rng.random() < 0.12:              # alley mouth
                        s += rng.uniform(3.0, 4.5); continue
                    m = s + wl / 2
                    while True:
                        off = w / 2 + 0.3 + dp / 2
                        cx = ax + ux * m + nx * off; cy = ay + uy * m + ny * off
                        res = self.try_lot(cx, cy, wl - 0.3, dp, rot, g, front=True)
                        if res != 'mosque' or dp < 11.0:
                            break
                        dp -= 3.5
                    s += wl

    # --- quarter: skewed block grid per Voronoi cell
    def quarters(self, spacing=90.0, group0=1000):
        rng = self.rng; F = self.F
        n = int(2 * R_MAX / spacing) + 3
        seeds = {}
        for a in range(n):
            for b in range(n):
                x = -R_MAX - spacing + (a + rng.uniform(0.15, 0.85)) * spacing
                y = -R_MAX - spacing + (b + rng.uniform(0.15, 0.85)) * spacing
                seeds[(a, b)] = (x, y)
        def owner(x, y):
            a = int((x + R_MAX + spacing) // spacing); b = int((y + R_MAX + spacing) // spacing)
            best, bk = 1e18, None
            for da in (-1, 0, 1):
                for db in (-1, 0, 1):
                    k = (a + da, b + db)
                    if k in seeds:
                        sx_, sy_ = seeds[k]; d = (sx_ - x) ** 2 + (sy_ - y) ** 2
                        if d < best:
                            best, bk = d, k
            return bk
        order = sorted(seeds, key=lambda k: math.hypot(*seeds[k]))
        for qi, key in enumerate(order):
            qx, qy = seeds[key]
            if math.hypot(qx, qy) > (R_MAX + 60 if self.phase == 'main' else 330):
                continue
            th = float(F.at(self.theta, qx, qy)) + math.radians(rng.uniform(-6, 6))
            c, s = math.cos(th), math.sin(th)
            ext = spacing * 1.1
            def cuts(lo, hi, blk, lane):
                out, p = [], lo + rng.uniform(-blk[1], 0)
                while p < hi:
                    b = rng.uniform(*blk); out.append((p, p + b)); p += b + rng.uniform(*lane)
                return out
            us = cuts(-ext, ext, (26.0, 46.0), (3.0, 5.5))
            vs = cuts(-ext, ext, (20.0, 34.0), (3.0, 5.0))
            gid = group0 + qi
            for u0, u1 in us:
                for v0, v1 in vs:
                    for (a0, a1, b0, b1) in self._split(u0, u1, v0, v1):
                        mu, mv = (a0 + a1) / 2, (b0 + b1) / 2
                        cx = qx + mu * c - mv * s; cy = qy + mu * s + mv * c
                        if owner(cx, cy) != key:
                            continue
                        if rng.random() < 0.06:          # empty yard
                            continue
                        self.try_lot(cx, cy, a1 - a0 - 0.3, b1 - b0 - 0.3, th, gid)

    def _split(self, u0, u1, v0, v1):
        rng = self.rng
        W, D = u1 - u0, v1 - v0
        big = max(W, D)
        if big <= 12.0 or (big <= 20.0 and rng.random() < 0.45):
            return [(u0, u1, v0, v1)]
        f = rng.uniform(0.36, 0.64)
        if W >= D:
            m = u0 + W * f
            if min(m - u0, u1 - m) < 7.0:
                return [(u0, u1, v0, v1)] if big <= 22 else self._split(u0, u0 + W / 2, v0, v1) + self._split(u0 + W / 2, u1, v0, v1)
            return self._split(u0, m, v0, v1) + self._split(m, u1, v0, v1)
        m = v0 + D * f
        if min(m - v0, v1 - m) < 7.0:
            return [(u0, u1, v0, v1)] if big <= 22 else self._split(u0, u1, v0, v0 + D / 2) + self._split(u0, u1, v0 + D / 2, v1)
        return self._split(u0, u1, v0, m) + self._split(u0, u1, m, v1)

    def run(self):
        # space that is always empty; then rows on the mosque wall, the Mas'a (straight, facing the street), main streets, quarters
        for _, z, t0, t1 in ALLEYS:
            if t1 > 900:
                self.R.mark_local(z)
        for _, z, t in MINARETS:
            self.R.mark_local(z)
        self.wall_rows()
        for gi, (name, w, P) in enumerate(self.streets):
            if name == 'masa':
                self.frontage(P, w, 10 + 2 * gi, depth=(12.0, 18.0), width=(8.0, 13.0))
        for gi, (name, w, P) in enumerate(self.streets):
            if name != 'masa':
                self.frontage(P, w, 10 + 2 * gi)
        self.quarters()
        self.phase = 'temp'
        self.zone_fill()
        self.quarters(group0=5000)
        return self.lots

    def zone_fill(self, group0=6000):
        """Temp phase: blocks of lots aligned with the mosque axes in the mosque footprint farther out than 112 m (in practice the
        western part of the Bab Ibrahim footprint), so that it has houses until its expansion. Two lots per block, 2.5 m alley."""
        rng = self.rng
        rot = math.radians(plan.ROT)
        for gi, (_, z, t) in enumerate(MOSQUE):
            u = z[0] + 1.7                      # 1.7 m: alley to the row of houses abutting from outside
            while u < z[1] - 5.0:
                du = rng.uniform(8.0, 12.0)
                v, k = z[2] + 1.7, 0
                while v < z[3] - 5.0:
                    dv = min(rng.uniform(9.0, 13.0), z[3] - 1.7 - v)
                    cx, cy = plan.to_world(u + du / 2, v + dv / 2)
                    self.try_lot(cx, cy, du - 0.3, dv - 0.3, rot, group0 + gi * 100 + int(u), dens=False)
                    k += 1
                    v += dv + (2.5 if k % 2 == 0 else 0.0)
                u += du + 2.5


# ----------------------------------------------------------------------------------------------- time and height

def _q(t, q, down=True):
    return (math.floor(t / q + 1e-6) if down else round(t / q)) * q

def _storeys_tall(rng, r, front, wall=False):
    # Burckhardt: Meccan houses are generally 3 storeys, some 4-5; Burton: tall, 3-4 storeys; 1880 photo: 3-5 at the edge of the Haram
    if wall:                                     # abutting the mosque wall (1880 photo): 3-5 storeys
        return rng.choice((3, 4, 4, 5, 5))
    if r < 200: n = rng.choice((3, 4, 4, 5))
    elif r < 450: n = rng.choice((3, 3, 4, 4, 5))
    elif r < 800: n = rng.choice((2, 3, 3, 4, 4))
    else: n = rng.choice((2, 2, 3, 3, 4))
    if front and rng.random() < 0.3:
        n += 1
    return min(n, 5)

def _h_tall(n):
    return STOREY0 + STOREY * (n - 1) + PARAPET

def _h_low(n):
    return 3.6 + 3.2 * (n - 1) + 0.5

R_SAUDI = 400.0            # Saudi buildings (greybox.saudi.t_footprint, via citytime) only within ±355 m

def _trad_out_fn():
    """citytime.trad_out per point. citytime calls greybox.saudi.t_footprint (±0.35 ms per point, 25 points per
    lot); Saudi buildings are only within ±355 m, so beyond R_SAUDI trad_out = the citytime zone only (exactly the same
    result). Tested first on 4 circles; if any Saudi footprint lies beyond R_SAUDI, the full trad_out is always used."""
    rings = [(r * math.cos(k * math.pi / 180), r * math.sin(k * math.pi / 180))
             for r in (R_SAUDI, 500.0, 700.0, 1000.0) for k in range(0, 360, 1)]
    if any(citytime._saudi_t(x, y) is not None for x, y in rings):
        return citytime.trad_out
    def f(x, y):
        return citytime._trad_out_zone(x, y) if x * x + y * y > R_SAUDI * R_SAUDI else citytime.trad_out(x, y)
    return f

def schedule(lots, rng, cap_t):
    """Fill in times and storey counts: low = (t_in, t_out) or None, tall = (t_in, t_out) or None."""
    trad_out = _trad_out_fn()
    for L in lots:
        x, y, r = L['x'], L['y'], L['r']
        corners = L['corners']
        if L['early']:
            t_in = T_EARLY_END + rng.uniform(0.0, 1.0)
        else:
            t_in = citytime.trad_in(x, y)
        if t_in >= 900:
            L['low'] = L['tall'] = None; continue
        # demolished when any part of the lot is needed (the citytime jitter changes every metre)
        c_, s_ = math.cos(L['rot']), math.sin(L['rot'])
        t_out = min(trad_out(x + a * c_ - b * s_, y + a * s_ + b * c_)
                    for a in np.linspace(-0.5, 0.5, 5) * L['sx'] for b in np.linspace(-0.5, 0.5, 5) * L['sy'])
        out = ('drop', DUR_OUT, None)
        # houses swallowed by a mosque expansion (only those that exist before the expansion): gone before its part
        # stands (al-Mansur / al-Mahdi / Ziyadah / Bab Ibrahim, see mosque_rects)
        t_m = None if L['early'] else mosque_hit(corners)
        if t_m is not None:
            t_out = min(t_out, t_m - DUR_OUT - 0.1)
        # old hills: go down with the hill
        for cname in caps_at([p[0] for p in corners] + [x], [p[1] for p in corners] + [y]):
            ct, cd = cap_t[cname]
            if t_out >= ct:
                t_out, out = ct, ('drop', cd, CAP_DROP_H)
        if t_out != t_out or t_out <= t_in + 0.5:
            L['low'] = L['tall'] = None; continue
        if out[2] is None:
            t_out = _q(t_out, Q_OUT)
        t_in_q = -1.0 if t_in < 0 else _q(t_in, Q_IN, down=False)
        # generation change at 34-41.5 s: derived from the t_out bucket (the citytime jitter is already random per place),
        # so one tall-generation bucket = one (t_sw, t_out) -> a small number of objects
        kb = int(round(t_out / Q_OUT)) * 7 + (3 if out[2] else 0)
        t_sw = T_SWAP0 + 1.5 * (kb % 6)
        if L['wall']:                             # the row abutting the mosque wall is already tall when the mosque is finished
            t_sw = T_WALL_SW + 0.5 * (L['i'] % 3)    # (33.5-34.5 s; before that there are always low houses)
        # is there a low generation? (the 7th-century village is sparser, more so towards the edge)
        p_low = 0.85 - 0.4 * min(max((r - 110) / 240, 0), 1) if t_in < 0 else 0.85
        if L['temp']:
            p_low = 0.9
        roll = rng.random() < p_low or L['wall']   # mosque-wall row without gaps
        L['out'] = out
        L['t_sw'] = t_sw
        L['n_low'] = 2 if rng.random() < (0.3 if t_in < 0 else 0.6) else 1
        L['n_tall'] = _storeys_tall(rng, r, L['front'], L['wall'])
        ul, vl = plan.to_local(x, y)
        if plan.OUTER['u1'] - 3.0 < ul < plan.OUTER['u1'] + 40.0 and plan.OUTER['v0'] - 10.0 < vl < plan.OUTER['v1'] + 10.0:
            L['n_tall'] = min(L['n_tall'], 3)     # Mas'a side: low shops and houses, so the east face and its 4 doors read clearly
        # houses already standing before 15 s have no lime plaster (BRIEF 7: lime only from the 10th century); one random() per choice, layout unchanged
        L['mat_low'] = rng.choices(('stone_dark', 'mud', 'plaster'), (0.6, 0.4, 0.0) if t_in < 15 else (0.45, 0.2, 0.35))[0]
        L['mat_tall'] = 'plaster' if rng.random() < 0.6 else 'stone_dark'
        L['roof'] = rng.random() < 0.3
        L['low'] = L['tall'] = None
        direct = t_in_q >= t_sw - 2.5             # outer town that only grows after ±32 s: tall straight away
        if t_out <= t_sw + 1.5:                   # demolished before/around the generation change
            if roll and t_out > t_in_q + 1.5:
                L['low'] = (t_in_q, t_out, out)
        elif direct:
            L['tall'] = (_q(t_in, Q_DIRECT, down=False), t_out, out)
        else:
            if roll:
                L['low'] = (t_in_q, T_LOW_HIDE, ('pop', 0.0, None))
            L['tall'] = (t_sw, t_out, out)
        L['base'] = L['gmin'] - 0.6

def roof_z(L, gen):
    """Wall top (with parapet): from the mean ground, but always >= 3 m above the highest side of the slope."""
    h = _h_low(L['n_low']) if gen == 'low' else _h_tall(L['n_tall'])
    return max(L['gmean'] + h, L['gmax'] + 3.0)

def tops(L):
    """(top of the low generation, top of the tall generation) in world space, including the roof room."""
    lo = roof_z(L, 'low') if L.get('low') else None
    hi = roof_z(L, 'tall') + (2.0 if L['roof'] else 0.0) if L.get('tall') else None
    return lo, hi


# ----------------------------------------------------------------------------------------------- camera

def _cam_samples(step=0.1):
    ts = np.arange(0.0, 80.0 + 1e-6, step)
    P = np.array([camera.at(float(t))[0] for t in ts])
    return ts, P

def _end(span):
    t_in, t_out, out = span
    return t_out + (out[1] if out[0] != 'pop' else 0.0)

def clear_camera(lots, R, stats, clearance=5.0, k_target=(0.0, 0.0, 8.0), t_occ=(0.0, 62.0)):
    """Houses must not touch the camera (distance < clearance) or block the Ka'bah: lower storeys, and if that is
    not enough drop that generation."""
    ts, P = _cam_samples(0.1)
    for L in lots:
        for gen in ('low', 'tall'):
            sp = L.get(gen)
            if not sp:
                continue
            m = (ts >= sp[0] - 0.2) & (ts <= _end(sp) + 0.2)
            if not np.any(m):
                continue
            C = P[m]
            c, s = math.cos(L['rot']), math.sin(L['rot'])
            dx, dy = C[:, 0] - L['x'], C[:, 1] - L['y']
            lu, lv = np.abs(dx * c + dy * s) - L['sx'] / 2, np.abs(-dx * s + dy * c) - L['sy'] / 2
            dh = np.hypot(np.maximum(lu, 0), np.maximum(lv, 0))
            near = dh < clearance + 3.0
            if not np.any(near):
                continue
            zcap = float(C[near, 2].min()) - clearance
            _limit(L, gen, zcap, stats, 'cam')
    # Ka'bah occlusion: camera line -> target, a point every 2 m, looked up in the occupancy grid
    K = np.array(k_target)
    sel = (ts >= t_occ[0]) & (ts <= t_occ[1])
    tsel = ts[sel][::2]; Psel = P[sel][::2]
    pts, tt = [], []
    for t, p in zip(tsel, Psel):
        d = K - p; L_ = np.linalg.norm(d)
        n = int(L_ / 2.0)
        f = (np.arange(1, n) / n)[:, None]
        q = p + f * d
        pts.append(q); tt.append(np.full(len(q), t))
    Q = np.concatenate(pts); T = np.concatenate(tt)
    i = ((Q[:, 0] + R.half) / R.res).astype(int); j = ((R.half - Q[:, 1]) / R.res).astype(int)
    ok = (i >= 0) & (i < R.n) & (j >= 0) & (j < R.n)
    own = np.full(len(Q), -1); own[ok] = R.own[j[ok], i[ok]]
    hit = own >= 0
    own, Z, T = own[hit], Q[hit, 2], T[hit]
    n = len(lots)
    for gen in ('low', 'tall'):
        t0 = np.full(n, 1e9); t1 = np.full(n, -1e9)
        for L in lots:
            sp = L.get(gen)
            if sp:
                t0[L['i']] = sp[0] - 0.2; t1[L['i']] = _end(sp) + 0.2
        v = (T >= t0[own]) & (T <= t1[own])
        zl = np.full(n, 1e9)
        np.minimum.at(zl, own[v], Z[v] - 1.0)
        for k in np.nonzero(zl < 1e8)[0]:
            _limit(lots[k], gen, float(zl[k]), stats, 'occ')

def _limit(L, gen, zcap, stats, why):
    lo, hi = tops(L)
    top = lo if gen == 'low' else hi
    if top is None or top <= zcap:
        return
    if gen == 'tall' and L['roof']:
        L['roof'] = False
        lo, hi = tops(L)
        if hi <= zcap:
            stats[why + '_roof'] = stats.get(why + '_roof', 0) + 1; return
    key = 'n_' + gen
    while L[key] > 1 and roof_z(L, gen) > zcap:
        L[key] -= 1
    if roof_z(L, gen) > zcap:
        L[gen] = None
        if gen == 'tall' and L.get('low') and L['low'][1] == T_LOW_HIDE:
            # without the tall generation: the low house is demolished at the change and the lot is left open
            L['low'] = (L['low'][0], L['t_sw'], ('drop', DUR_OUT, None))
        stats[why + '_drop'] = stats.get(why + '_drop', 0) + 1
    else:
        stats[why + '_lower'] = stats.get(why + '_lower', 0) + 1


# ----------------------------------------------------------------------------------------------- boxes

MATS = ('stone_dark', 'plaster', 'mud', 'wood')
CLOSED = [z for _, z, _t in MOSQUE] + [z for _, z, _t in MINARETS]   # rawashin do not face these
_FACES5 = np.array([[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
_FACES6 = np.vstack([_FACES5, [[0, 3, 2, 1]]])
_UNIT = np.array([[-.5, -.5, 0], [.5, -.5, 0], [.5, .5, 0], [-.5, .5, 0], [-.5, -.5, 1], [.5, -.5, 1], [.5, .5, 1], [-.5, .5, 1]])

def house_boxes(L, gen, R, rng):
    """List of boxes (cx, cy, z0, sx, sy, sz, rot, mat, bottom?) for one generation of one lot."""
    out = []
    base = L['base']
    if gen == 'low':
        top = roof_z(L, 'low')
        out.append((L['x'], L['y'], base, L['sx'], L['sy'], top - base, L['rot'], MATS.index(L['mat_low']), 0))
        return out
    top = roof_z(L, 'tall')
    m = MATS.index(L['mat_tall'])
    sx, sy = L['sx'] + 0.2, L['sy'] + 0.2          # 0.1 m wider on each side: swallows the low generation
    out.append((L['x'], L['y'], base, sx, sy, top - base, L['rot'], m, 0))
    c, s = math.cos(L['rot']), math.sin(L['rot'])
    if L['roof']:
        fx, fy = rng.uniform(0.25, 0.42) * sx, rng.uniform(0.25, 0.42) * sy
        ox, oy = rng.choice((-1, 1)) * (sx - fx) / 2 * 0.8, rng.choice((-1, 1)) * (sy - fy) / 2 * 0.8
        out.append((L['x'] + ox * c - oy * s, L['y'] + ox * s + oy * c, top - PARAPET - 0.1, fx, fy, 3.1, L['rot'], m, 0))
    # rawashin on faces that look onto open space
    if L['r'] < RAW_R and L['n_tall'] >= 3:
        sides = []
        for ax, half_a, half_b, sgn in ((0, sx / 2, sy / 2, 1), (0, sx / 2, sy / 2, -1), (1, sy / 2, sx / 2, 1), (1, sy / 2, sx / 2, -1)):
            f = np.array([-0.35, -0.12, 0.12, 0.35]) * 2 * half_b
            if ax == 0:
                lx, ly = np.full(4, sgn * (half_a + 2.5)), f
            else:
                lx, ly = f, np.full(4, sgn * (half_a + 2.5))
            wx, wy = L['x'] + lx * c - ly * s, L['y'] + lx * s + ly * c
            if np.all(R.free(wx, wy)) and not np.any(_in_rects(wx, wy, CLOSED, 1.0)):
                sides.append((ax, half_a, half_b, sgn))
        rng.shuffle(sides)
        for ax, half_a, half_b, sgn in sides[:2]:
            Lside = 2 * half_b
            ncol = rng.randint(1, max(1, min(3, int(Lside / 5.5))))
            pos = np.linspace(-1, 1, ncol + 2)[1:-1] * (half_b - 2.0) if ncol > 1 else [rng.uniform(-0.3, 0.3) * (half_b - 2.0)]
            # ground at that face
            mx, my = (sgn * half_a, 0.0) if ax == 0 else (0.0, sgn * half_a)
            zf = float(ground(L['x'] + mx * c - my * s, L['y'] + mx * s + my * c))
            z0 = max(zf, base) + STOREY0 + 0.3
            nst = int((top - PARAPET - z0 - 3.1) / STOREY) + 1
            if nst < 1:
                continue
            bw = rng.uniform(2.4, 2.8)
            for p in pos:
                for k in range(nst):
                    if ax == 0:
                        lx, ly, bsx, bsy = sgn * (half_a + 0.25), p, 0.5, bw
                    else:
                        lx, ly, bsx, bsy = p, sgn * (half_a + 0.25), bw, 0.5
                    out.append((L['x'] + lx * c - ly * s, L['y'] + lx * s + ly * c, z0 + k * STOREY, bsx, bsy, 3.1,
                                L['rot'], MATS.index('wood'), 1))
    return out

def boxes_mesh(name, B, collection):
    """One object made of many boxes. Object origin at the XY centre, z = the lowest base."""
    import bpy
    from lib.mats import M
    B = np.array(B, float)
    cx0, cy0, z00 = float(B[:, 0].mean()), float(B[:, 1].mean()), float(B[:, 2].min())
    n = len(B)
    V = _UNIT[None, :, :] * B[:, None, 3:6]
    c, s = np.cos(B[:, 6])[:, None], np.sin(B[:, 6])[:, None]
    X = V[:, :, 0] * c - V[:, :, 1] * s + (B[:, 0:1] - cx0)
    Y = V[:, :, 0] * s + V[:, :, 1] * c + (B[:, 1:2] - cy0)
    Z = V[:, :, 2] + (B[:, 2:3] - z00)
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float32)
    six = B[:, 8] > 0.5
    f5 = (_FACES5[None] + 8 * np.arange(n)[~six][:, None, None]).reshape(-1, 4)
    f6 = (_FACES6[None] + 8 * np.arange(n)[six][:, None, None]).reshape(-1, 4)
    faces = np.vstack([f5, f6]).astype(np.int32)
    mi = np.concatenate([np.repeat(B[~six, 7], 5), np.repeat(B[six, 7], 6)]).astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(faces.size); me.loops.foreach_set('vertex_index', faces.ravel())
    me.polygons.add(len(faces)); me.polygons.foreach_set('loop_start', (np.arange(len(faces)) * 4).astype(np.int32))
    me.polygons.foreach_set('material_index', mi)
    me.polygons.foreach_set('use_smooth', np.zeros(len(faces), bool))     # boxes: flat shading
    me.update(calc_edges=True)
    for m in MATS:
        me.materials.append(M(m))
    ob = bpy.data.objects.new(name, me)
    ob.location = (cx0, cy0, z00)
    collection.objects.link(ob)
    return ob


# ----------------------------------------------------------------------------------------------- build

def plan_city(cap_t=None, verbose=True):
    """Layout + schedule without bpy (can be tested outside Blender). Returns (lots, layout, stats)."""
    t0 = time.time()
    rng = random.Random(SEED)
    terrain.grid()
    cap_t = cap_t or dict(CAP_DEFAULT)
    lay = Layout(rng)
    lots = lay.run()
    t1 = time.time()
    schedule(lots, random.Random(SEED + 1), cap_t)
    stats = {}
    clear_camera(lots, lay.R, stats)
    for L in lots:                          # the low generation must not stick out of the tall one
        if L.get('low') and L.get('tall') and L['low'][1] == T_LOW_HIDE:
            while L['n_low'] > 1 and roof_z(L, 'low') > roof_z(L, 'tall') - 0.3:
                L['n_low'] -= 1
            if roof_z(L, 'low') > roof_z(L, 'tall') - 0.3:
                L['low'] = (L['low'][0], L['tall'][0] + 0.5, ('pop', 0.0, None))
    if verbose:
        print(f'[hijaz] terrain {lay.t_field:.1f} s, lots {len(lots)} ({t1 - t0:.1f} s), rejected {lay.rejects}, camera {stats}', flush=True)
    return lots, lay, stats

def build(scene):
    import bpy
    from lib import era, geo
    t0 = time.time()
    coll = geo.coll(NAME)
    cap_t = dict(CAP_DEFAULT)
    for k in cap_t:                         # old-hill times from the terrain objects, if present
        ob = bpy.data.objects.get('bukit_' + k)
        if ob is not None and 0 < ob.get('t_out', 999) < 900:
            cap_t[k] = (float(ob['t_out']), cap_t[k][1])
    lots, lay, stats = plan_city(cap_t)
    rng = random.Random(SEED + 2)
    buckets = {}
    n_house = {'low': 0, 'tall': 0}; n_raw = 0
    for L in lots:
        for gen in ('low', 'tall'):
            sp = L.get(gen)
            if not sp:
                continue
            t_in, t_out, out = sp
            key = (gen, t_in, t_out, out)
            bx = house_boxes(L, gen, lay.R, rng)
            n_raw += sum(1 for b in bx if b[8])
            buckets.setdefault(key, []).extend(bx)
            n_house[gen] += 1
    for (gen, t_in, t_out, out), B in sorted(buckets.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        name = f'hijaz_{gen}_{t_in:05.2f}_{t_out:05.2f}'
        ob = boxes_mesh(name, B, coll)
        Bn = np.array(B)
        mode_out, dur_out, h_out = out
        if h_out is None:
            h_out = float(max(Bn[:, 5])) + 1.0
        else:                               # goes down with the old hill, but certain to be buried under the present terrain
            need = float(np.max(Bn[:, 2] + Bn[:, 5] - terrain.height(Bn[:, 0], Bn[:, 1]))) / 1.05 + 1.0
            h_out = max(h_out, need)
        z0 = ob.location.z                  # before era.span: the 'drop' key leaves location.z below ground
        era.span(ob, t_in=t_in if t_in > 0 else None, t_out=t_out, mode_in='pop', mode_out=mode_out,
                 dur_out=max(dur_out, 0.01), height=h_out)
        if t_in > 0:                        # rises from underground (merged across terrain: translate, not scale)
            hr = float(max(Bn[:, 5])) + 0.5
            era._key(ob, 'location', 2, t_in, z0 - hr)
            era._key(ob, 'location', 2, t_in + DUR_IN, z0)
        ob['gen'] = gen
    print(f'[hijaz] low houses {n_house["low"]}, tall {n_house["tall"]}, rawashin {n_raw}, '
          f'objects {len(buckets)}, {time.time() - t0:.1f} s', flush=True)
