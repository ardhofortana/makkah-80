"""Grey-box crowd (BRIEF section 8): tawaf, open ground (+ sa'i in the Mas'a), galleries.

The number of figures follows the atlas table `jamaah` [pilgrims] per frame (linear interpolation between rows, rounded). There is no
per-frame Python: each group is one point cloud (a mesh of vertices only) with per-point attributes,
and one shared Geometry Nodes node group (`crowd_gn`) which
    - deletes points outside their lifetime (t < tb or t >= td; t = (frame - 1) / 24),
    - rotates tawaf points about the centre of the Ka'bah: theta = a0 + om_d * T_dense + om_f * T_free
      (T_dense / T_free = keyed modifier inputs: warped time for the dense speed and the free speed),
    - pushes the tawaf rings out from the Hijr and the Ka'bah + 1 m via the boundary table B(theta) (object `crowd_batas`),
    - moves open-ground/sa'i points along one-way lanes (they appear and disappear at the lane ends),
    - bends the tawaf rings radially around the Maqam, the Zamzam building and the low camera (the angle is never
      changed, so the angular speed is always > 0),
    - places a plain capsule body (no head, no face) with three materials: white ihram, mixed, dark,
    - stores the attribute 'tembus' [see-through] per point/instance for fading in/out (below).
Birth times are chosen at build time by a greedy per-frame simulation so that the number alive = the atlas table.

Appearing and disappearing (revision of 21 Dec 2026; design rule: people must not rise out of the ground):
    - A figure is always full size. It fades in for FADE seconds after birth, fades out FADE seconds before
      death, and fades at the ends of the walker/sa'i lanes (smoothstep curve). The node group stores
      tembus = (1 - fade)^(1/LAPIS) (a ray passes through the front + back of the body); bahan_pudar() mixes the material shader
      with a Transparent BSDF using that instancer attribute (no attribute = opaque, other objects are unchanged),
      so the shadow fades too. Figures already present at frame 0 do not fade. A stacked row of fading figures can
      exceed the Cycles transparent-bounce limit (black pixels): after BATAS_TEMBUS surfaces the ray stops passing through
      and the next figure looks opaque.
    - Birth at frame k > 0 only if during the fade window [k, k + FADE] the figure is outside the camera frame (+ margin)
      or small on screen (body height 1.7 m < H_LAYAR of the frame height): the greedy exclude hook from Lensa, for all
      groups (tawaf, sa'i, walkers, standing/'menunggu' [waiting], galleries). The greedy step never kills a figure that is large and
      visible (the excess count is postponed). Structural death (end of a ring window, building footprint, lane end, end of an era)
      is brought forward to the last moment that satisfies this rule (Lensa.akhir); a candidate with no such moment is
      never placed. One lane candidate = one crossing, so there is no fade at the lane ends.

Clear zone in front of the lens (stage 5): while the camera is low (s 0-3, 13-15.5, 29-32) no body is < R_JAGA from the lens:
    Lensa.jaga splits each candidate's lifetime window around those frames, so people are not placed there (rather than
    faded out in front of the camera). Upper floors: R_JAGA_ATAS while the camera passes over the roofs (s 57-64).
    In the same way nobody is in the footprint of an act-1 house before its rubble is gone (T_PUING_HABIS).
    Tawaf walkers at frame 0 are chosen in groups, so that no single person stands out in front of the Ka'bah.

Clothing eras (stage 5, attribute 'zaman' [era]): pisah_zaman splits lifetime windows at the ZAMAN boundaries (random per person, camera far).
    Old people leave, other people in the next era's clothing arrive; one person never changes clothes. detail/figures.py
    chooses the variant from era + cloth class ('cloth').

Ottoman period (rotated plan, revision of 20 Dec 2026; lib/plan.py, greybox/courtyard.py):
    - Tawaf inside the ellipse of mataf lamp posts (plan.MATAF_OTT, mosque axis, centred on the Ka'bah; figure centre <= 0.5 m inside
      the post line) during s T_E0-T_E1. The bottleneck is the gap between the Hijr and the post line in the northwest (+-3.3 m):
      Field._choose picks the decay width W of the Hijr push (keyed in the modifier) and the Maqam/Zamzam split rings so that the most
      rings fit with radial spacing >= GAP_MIN and without entering the obstacle circles (result: 9 rings, W 26 m, all rings
      pass on the inner side of the Maqam and Zamzam). Rings that do not fit die as r_out(t) falls (s T_E0-1 .. T_E0-0.2) and
      are born again as r_out rises (T_E1 .. T_E1+2). During the ellipse each ring that fits gets in-between points (density
      along the ring x2, spacing >= 0.24 m), capacity +-1,950 people; in-between points may already be born from T_SELA0
      (camera far) and the rings that fit get birth weight W_MUAT, so that there is little turnover in the close shot
      at s 28.7-31.
    - The atlas column 'tawaf' (2,200-6,800 at s 36-57) is larger than that capacity: the difference (+ tawaf figures
      hidden by building footprints) becomes the 'menunggu' [waiting] group = extra standing figures in the courtyard (target of the
      standing group on the open ground + difference), so the total per frame still = atlas. When the outer rings return (s 57-59)
      the surplus standing group is killed at random, more often near the tawaf edge.
    - Courtyard building footprints from greybox.courtyard.footprints() (exact times): Maqam and Zamzam obstacles (radial
      detours, body clearance 0.6 m; at the Maqam the rings move aside slowly from T_GESER and return after it has fully sunk),
      standing figures keep a body clearance >= 0.6 m while a building stands, the node group deletes points (z < 3 m)
      inside footprint + HIDE_M (safety net, mainly the wheeled stair and the minbar that stand in the tawaf rings).
    - Walkers from 19 gates (plan.GATES, plan.wall_point) s 26-55: portico lanes between the column lines, courtyard lanes
      to the tawaf edge / lamp post line, bent away from building footprints and stone paths.
    - Standing figures: mosque-axis grid with a 0.125 s time mask (_court_cands): courtyard plan.COURT, portico
      (plan.OUTER - plan.COURT, off the portico column lines, z PORT_Z in the Ottoman period), annex courtyards until s
      51.6, courtyard only while the portico is demolished (s 66-67.2), then the modern mataf opening greybox.saudi.mataf_ring().
    - Galleries: roof of the first gallery (z 19.5 m) and its portico floor (10.3 m; the part demolished until s 66), roof of the
      Fahd wing, north building, roof and portico floors of the Saudi Riwaq (from about s 68.8), from greybox.saudi geometry.
"""
import json, math, os, sys
import numpy as np
import bpy, bmesh
from lib import era, geo, osm, plan, camera, terrain
from lib.coords import KAABA_CORNERS
from greybox import saudi as SA
from lib.mats import M

NAME = 'crowd'
SEED = 80630
FPS = era.FPS
NF = era.FRAME_END                     # 1920 frames, k = 0..1919, t = k / 24
NEVER = NF + 1000                      # frame index 'never dies'
EPS = 0.25 / FPS                       # birth/death slightly before the frame time
R_IN, W_FALL, DR, DS = 7.0, 40.0, 0.68, 0.56   # tawaf rings: inner radius, decay width of the push, ring spacing, spacing within a ring
NLOOK = 720
CLR_KAABA, CLR_HIJR = 1.25, 0.6        # distance of the figure centre to the Ka'bah wall / Hijr wall (body 0.225 m)
BODY_W, BODY_D, BODY_H = 0.45, 0.30, 1.70
# appearing / disappearing (revision of 21 Dec 2026): figures are always full size, no longer growing from / shrinking into the floor
FADE = 1.0                             # fade-in / fade-out time in seconds (opacity, smoothstep curve)
LAPIS = 2.0                            # surfaces one ray passes through per figure (front + back)
H_LAYAR = 0.04                         # screen height of a 1.7 m body (fraction of frame height) below which a figure may start to fade
M_BINGKAI = 0.05                       # 'outside the frame' margin (fraction of frame width)
R_BADAN = 0.5                          # body safety radius for the outside-the-frame test (m)
BATAS_TEMBUS = 7                       # < transparent_max_bounces of beauty (8, render_pass.py): see bahan_pudar
NS_PUDAR = 5                           # camera samples per fade window
R_JAGA = 9.0                           # no body closer than this to the lens (3D) while the camera is low (s 0-3, 13-15.5, 29-32)
R_JAGA_ATAS = 26.0                     # the same for the upper floors at s 57-64 (camera above the mosque roofs; body < 12% of frame)
T_GESER = (20.0, 26.5)                 # tawaf rings shift to the Ottoman arrangement (W, Maqam building) slowly while the camera is far
# turnover of people between clothing eras (film seconds, random per person within the range; camera 130-300 m, body < 4% of frame):
# 0 7th century | 1 8th to 16th century | 2 Ottoman to 1880 | 3 1950s to 1970s | 4 today
ZAMAN = [(18.5, 25.5), (33.5, 40.5), (50.5, 56.5), (57.5, 61.0)]
MINLIFE = int(round((2 * FADE + 0.5) * FPS))   # shortest lifetime (frames): fade in + out + 0.5 s intact
TB_AWAL = -1.0 - FADE                  # birth time of figures already present at frame 0 (already fully opaque)
L_FAC = 7.0                            # decay length of the outer-side detour = L_FAC x obstacle radius
BUMP_W = 2.0                           # half width of the detour bulge = BUMP_W x obstacle radius (wider = gentler)

# nominal outer radius of the tawaf rings per film second (open floor per era; BRIEF 2, 5, 8)
R_TAWAF = [(0, 17.5), (8.5, 19.5), (12.5, 22.5), (20, 24.5), (26, 26.5), (34, 28.5), (45, 30.5), (50, 32.5),
           (55, 39.0), (58, 43.0), (63, 48.0), (66, 50.0), (70, 56.0), (80, 58.0)]
# fraction of the crowd walking freely (<=0.5 person/m2: 1.15 m/s) versus at the dense speed, by radius
FREE = [(0, 1.0), (28, 1.0), (36, 0.6), (44, 0.2), (50, 0.0), (80, 0.0)]
V_DENSE = ([7, 10, 20, 30, 40, 60], [0.25, 0.33, 0.6, 0.8, 1.05, 1.15])
V_FREE = 1.15
PATHS = [15, 45, 100, 150, 200, 245, 290, 335]   # bearings of the paths from the open ground to the gates before the Ottomans (avoiding the camera at s 0-4)
# Ottoman period: tawaf inside the ellipse of mataf lamp posts (plan.MATAF_OTT; posts POLE_OFF outside the mataf edge)
POLE_OFF = 0.35                        # greybox.courtyard.POLE_OFF
ELL = (plan.MATAF_OTT['rx'] - 0.15, plan.MATAF_OTT['ry'] - 0.15)   # limit of the tawaf figure centre (0.5 m inside the post line)
T_E0, T_E1 = 30.6, 57.0                # lamp posts appear (courtyard T_POLE_IN) .. posts and Zamzam are gone
T_SELA0 = 20.0                         # in-between points of rings that fit in the ellipse may be born once the camera is far (s 19.5-26)
W_MUAT = 4.0                           # birth weight of rings that fit in the ellipse, T_SELA0 .. T_E0 - 1
T_POLE_IN, T_POLE_OUT = 30.6, 56.5     # greybox.courtyard (posts sink 56.5-57)
W_OTT = (20.0, 23.0, 26.0, 30.0, 34.0)  # candidate decay widths of the Hijr push while the ellipse applies (Field._choose; W_FALL outside)
GAP_MIN = 0.42                         # smallest radial spacing between tawaf rings inside the ellipse (body width 0.45 m)
H_DIN, H_DOUT = 0.8, 0.6               # courtyard buildings grow / sink (greybox.courtyard D_IN, D_OUT)
CLR_BLDG, HIDE_M = 0.6, 0.3            # body clearance of standing figures to building footprints; node group safety margin
PORT_Z = 0.3                           # Ottoman portico floor (greybox.arcades OT floor)
WALL_T, ANNEX_AISLE = 1.2, 4.4         # outer wall thickness, portico aisle of the annex courtyards (greybox.arcades)
T_REB0, T_REB1 = 29.9, 33.4            # portico rebuilt by the Ottomans (arcades: 30.0-32.7 + 0.55 growth): no figures
T_COL_OUT = 66.3                       # Ottoman portico sinks 66.3-67.2 (domes 66.0)
T_ANNEX_OUT = 51.6                     # annex courtyards gone
T_GATE_A, T_GATE_B = 26.0, 55.0        # walkers from the 19 gates (Abbasid work finished .. shared marble floor)
DT_MASK = 0.125                        # step of the time mask for standing figures (s)


def _tab(tab, t):
    return np.interp(t, [a for a, _ in tab], [b for _, b in tab])


def atlas():
    d = json.load(open(os.path.join(osm.ROOT, 'refs', 'atlas', 'atlas_data.json')))
    return d['crowd']


def target(col):
    """Number of figures per frame (k = 0..NF-1) for atlas column 'tawaf' | 'courtyard' | 'gallery'."""
    j = atlas(); ci = j['columns'].index(col)
    ts = [r[0] for r in j['rows']]; vs = [r[ci] for r in j['rows']]
    return np.rint(np.interp(np.arange(NF) / FPS, ts, vs)).astype(int)


# ---------------------------------------------------------------- 2D geometry (numpy)

def _inpoly(x, y, poly):
    x = np.asarray(x, float); y = np.asarray(y, float); inside = np.zeros(x.shape, bool)
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if y1 == y2:
            continue
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
        inside ^= c
    return inside


def _segdist(x, y, poly, closed=True):
    d = np.full(np.shape(x), np.inf)
    n = len(poly)
    for i in range(n if closed else n - 1):
        ax, ay = poly[i]; bx, by = poly[(i + 1) % n]
        dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy + 1e-12
        u = np.clip(((x - ax) * dx + (y - ay) * dy) / l2, 0, 1)
        d = np.minimum(d, np.hypot(x - ax - u * dx, y - ay - u * dy))
    return d


def _hull(pts):
    p = sorted(set(map(tuple, pts)))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for q in p:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], q) <= 0: lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(up) >= 2 and cr(up[-2], up[-1], q) <= 0: up.pop()
        up.append(q)
    return lo[:-1] + up[:-1]


def kaaba_poly():
    return [KAABA_CORNERS[k] for k in ('shami', 'iraqi', 'aswad', 'yamani')]


def hijr_zone():
    """Filled Hijr: convex hull of the Hijr wall (OSM 315911894) + the Shami and Iraqi corners."""
    return _hull(osm.way_xy(315911894) + [KAABA_CORNERS['shami'], KAABA_CORNERS['iraqi']])


def boundary_table():
    """B(theta): smallest radius the centre of a tawaf figure may occupy, NLOOK+1 values (index NLOOK = index 0).
    Upper envelope with limited slope, so that the rings bend smoothly in front of and behind the Hijr."""
    kb, hz = kaaba_poly(), hijr_zone()
    th = np.arange(NLOOK) * 2 * math.pi / NLOOK
    rs = np.arange(0.0, 26.0, 0.02)
    TH, RS = np.meshgrid(th, rs, indexing='ij')
    X, Y = RS * np.cos(TH), RS * np.sin(TH)
    blocked = (_inpoly(X, Y, kb) | (_segdist(X, Y, kb) < CLR_KAABA) | _inpoly(X, Y, hz) | (_segdist(X, Y, hz) < CLR_HIJR))
    last = blocked.shape[1] - 1 - np.argmax(blocked[:, ::-1], axis=1)
    B = rs[last] + 0.03
    dth = np.abs(th[:, None] - th[None, :]); dth = np.minimum(dth, 2 * math.pi - dth)
    Bs = (B[None, :] - 0.5 * dth * B[None, :]).max(1)
    return np.append(Bs, Bs[0])


# ---------------------------------------------------------------- courtyard building footprints (greybox.courtyard)

_FP = None


def footprints():
    """{name: (world xy polygon, t_in, t_out)} of the Ottoman courtyard buildings from greybox.courtyard (exact times: grow
    over H_DIN from t_in, sink over H_DOUT after t_out), including the Maqam Ibrahim building."""
    global _FP
    if _FP is None:
        try:
            from greybox import courtyard
            raw = courtyard.footprints()
        except Exception as e:             # fallback if the courtyard module is broken: footprints from plan.COURT_BLDG (rot = bearing)
            print(f'[crowd] WARNING: greybox.courtyard could not be loaded ({e}); footprints from plan.COURT_BLDG', flush=True)
            raw = {k: (geo.rect(d['xy'][0], d['xy'][1], d['w'], d['d'], 90.0 - d['rot']), d['t_in'], d['t_out'])
                   for k, d in plan.COURT_BLDG.items()}
            mq = _centroid(osm.way_xy(473301379)); a0 = math.radians(90.0 - 56.3)
            raw['maqam_ibrahim'] = ([(mq[0] + 1.85 * math.cos(a0 + k * math.pi / 3), mq[1] + 1.85 * math.sin(a0 + k * math.pi / 3))
                                     for k in range(6)], 30.5, 56.0)
        _FP = {k: ([tuple(map(float, p)) for p in poly], float(a), float(b)) for k, (poly, a, b) in raw.items()}
    return _FP


def _centroid(poly):
    return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))


def hide_rects(fp):
    """Footprints as oriented rectangles (name, cx, cy, angle, half width, half depth, t0, t1) for the node group:
    low points inside them (+ HIDE_M) are deleted while the building stands. Maqam (hexagon): a rectangle inside it."""
    out = []
    for k, (poly, t0, t1) in fp.items():
        cx, cy = _centroid(poly)
        if len(poly) == 4:
            (x0, y0), (x1, y1), (x2, y2) = poly[:3]
            ang = math.atan2(y1 - y0, x1 - x0); hw = math.dist((x0, y0), (x1, y1)) / 2; hd = math.dist((x1, y1), (x2, y2)) / 2
        else:
            R = min(math.dist((cx, cy), p) for p in poly); ang, hw, hd = 0.0, 0.7 * R, 0.7 * R
        out.append((k, cx, cy, ang, hw, hd, t0 - 0.05, t1 + H_DOUT + 0.05))
    return out


T_PUING_HABIS = 11.2      # rubble of the act-1 physika houses has fully sunk at s 11.12 (detail.physika_fx)
PUING_M = 1.2             # rubble slides out of the house footprint


def physika_rects():
    """Houses that collapse in act 1 (objects tagged physika='runtuh_debu' [collapse with dust], from the early module) as hidden
    rectangles for the crowd: from the start of the film until the rubble is gone, local footprint + PUING_M."""
    out = []
    bpy.context.view_layer.update()        # matrix_world of newly created objects is still identity: without this all footprints land at the centre of the Ka'bah
    for o in sorted((o for o in bpy.data.objects if o.get('physika') == 'runtuh_debu'), key=lambda o: o.name):
        xs = [c[0] for c in o.bound_box]; ys = [c[1] for c in o.bound_box]
        mw = o.matrix_world
        cen = mw @ __import__('mathutils').Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 0.0))
        ax = mw.to_3x3().col[0]; sx = ax.length; sy = mw.to_3x3().col[1].length
        ang = math.atan2(ax.y, ax.x)
        out.append((o.name, float(cen.x), float(cen.y), ang, (max(xs) - min(xs)) / 2 * sx + PUING_M,
                    (max(ys) - min(ys)) / 2 * sy + PUING_M, -1.0, T_PUING_HABIS))
    return out


def _hidden(x, y, t, rects, m=HIDE_M):
    """Numpy replica of the footprint hiding in the node group (points at z < 3 m)."""
    h = np.zeros(np.shape(x), bool)
    for _, cx, cy, ang, hw, hd, t0, t1 in rects:
        if t0 < t < t1:
            c, s = math.cos(ang), math.sin(ang); dx, dy = x - cx, y - cy
            h |= (np.abs(dx * c + dy * s) < hw + m) & (np.abs(dy * c - dx * s) < hd + m)
    return h


def di_rumah(rects, xyz):
    """Forbidden hook for Lensa.jaga: candidates in an act-1 house footprint (physika_rects) while its rubble is not yet gone."""
    runtuh = [q for q in rects if q[6] < 0]

    def f(idx, fa, fd):
        for k in range(0, int(T_PUING_HABIS * FPS) + 1 if runtuh else 0, 4):
            m = idx[(fa <= k) & (fd > k)]; X = xyz(m, k / FPS); m = m[_hidden(X[:, 0], X[:, 1], k / FPS, runtuh, HIDE_M + 0.1)]
            if len(m): yield k, m
    return f


def _ellm(x, y, rx, ry):
    """Metric of a mosque-axis ellipse centred on the Ka'bah (<= 1 inside)."""
    a = math.radians(plan.ROT); c, s = math.cos(a), math.sin(a)
    x = np.asarray(x, float); y = np.asarray(y, float)
    return ((x * c + y * s) / rx) ** 2 + ((y * c - x * s) / ry) ** 2


def _ell_r(theta, rx, ry):
    """Radius of a mosque-axis ellipse (centred on the Ka'bah) at world angle theta (radians)."""
    d = np.asarray(theta, float) - math.radians(plan.ROT)
    return 1.0 / np.sqrt((np.cos(d) / rx) ** 2 + (np.sin(d) / ry) ** 2)


# ---------------------------------------------------------------- obstacles and tawaf ring positions

def obstacles(fp=None):
    """Obstacles in the mataf: (name, centre, radius keys (s, m)). The Ottoman Maqam building and the Zamzam building from
    greybox.courtyard.footprints() (exact times, grow over H_DIN, sink over H_DOUT): radius = farthest corner distance
    + 0.85 m (body clearance 0.6 m). Before/after the Maqam building: the Maqam stone (OSM 473301379) / maqam_kini."""
    fp = fp or footprints()
    mpoly, ma, mb = fp['maqam_ibrahim']; mq = _centroid(mpoly); Rm = max(math.dist(mq, p) for p in mpoly) + 0.85
    zpoly, za, zb = fp['zamzam']; zz = _centroid(zpoly); Rz = max(math.dist(zz, p) for p in zpoly) + 0.85
    # the rings move aside before a building grows and return after it has fully sunk (its footprint stays full);
    # all shifts take >= 2.5 s, at the Maqam already from T_GESER (camera far): at s 29.7-30.5 a 0.8 s radial shift looked like people
    # gliding sideways, not in the direction they face
    return [('maqam', mq, [(0, 0.95), (T_GESER[0], 0.95), (T_GESER[1], Rm), (mb + H_DOUT, Rm), (mb + H_DOUT + 3.0, 1.05), (80, 1.05)]),
            ('zamzam', zz, [(0, 0.0), (za - 2.6, 0.0), (za, Rz), (zb + H_DOUT, Rz), (zb + H_DOUT + 3.0, 0.0), (80, 0.0)])]


def radial_map(r_cur, r_nom, th, c, R, split, S_in, B):
    """Radial detour (relative to the centre of the Ka'bah) around a circular obstacle c of radius R. The angle is unchanged,
    so the tawaf angular speed stays > 0. Nominal rings < split pass on the inner side, >= split on the outer side
    (each point's side is fixed, it never jumps). S_in = true radius of the split ring at this angle;
    B = Ka'bah/Hijr boundary. Exact replica of the function radial() in the node group."""
    rc = math.hypot(*c); d = th - math.atan2(c[1], c[0]); cs, sn = np.cos(d), np.sin(d)
    R = np.asarray(R, float); y = rc * sn; s_c = rc * cs; Rm = np.maximum(R, 1e-3)
    u = np.abs(y) / (BUMP_W * Rm); on = (cs > 0) & (R > 1e-3)
    h = R * np.maximum(0, 1 - u * u) * on
    v = np.clip((u - 1) / 0.5, 0, 1); w = (1 - v * v * (3 - 2 * v)) * on
    t_in = np.maximum(s_c - h, B + 0.3 * (S_in - B))
    inm = B + (r_cur - B) * (t_in - B) / np.maximum(S_in - B, 1e-3)
    t_out = s_c + h; L = np.maximum(L_FAC * R, t_out - S_in + 3 * R) + 1e-3
    lin = t_out + (r_cur - S_in) * (S_in + L - t_out) / L
    outm = np.where(r_cur > S_in + L, r_cur, lin)
    phi = np.where(r_nom > split - 1e-4, outm, inm)
    return r_cur + w * (phi - r_cur)


class Field:
    """Numpy replica of the tawaf ring positions in the node group (Hijr/Ka'bah boundary with decay W(t), obstacle
    detours) and of the nominal outer radius r_out(t): R_TAWAF, capped at r_cap (outermost ring that fits in the lamp post
    ellipse) during T_E0-T_E1 with linear transitions before and after."""
    def __init__(self, B, fp):
        self.B = B
        self.obs = obstacles(fp)
        self.split = [12.0, 30.0]
        self.r_cap = 99.0
        self.wkeys = self._wkeys(W_FALL)
        self._choose()

    @staticmethod
    def _wkeys(w):
        return [(0.0, W_FALL), (T_GESER[0], W_FALL), (T_GESER[1], w), (T_E1, w), (T_E1 + 3.5, W_FALL), (80.0, W_FALL)]

    def bound(self, theta):
        fi = np.mod(np.asarray(theta, float) / (2 * math.pi), 1.0) * NLOOK
        i0 = np.minimum(np.floor(fi).astype(int), NLOOK - 1); fr = fi - i0
        return self.B[i0] + (self.B[i0 + 1] - self.B[i0]) * fr

    def r_eff(self, r, theta, t=None):
        W = W_FALL if t is None else _tab(self.wkeys, t)
        return r + (self.bound(theta) - R_IN) * np.maximum(0.0, 1 - (np.asarray(r, float) - R_IN) / W)

    def place(self, r_nom, theta, t):
        """True radius of a tawaf point (without the camera push) at second t."""
        theta = np.asarray(theta, float); B = self.bound(theta)
        rc = self.r_eff(r_nom, theta, t)
        S = [self.r_eff(sp, theta, t) for sp in self.split]
        for i, (_, c, keys) in enumerate(self.obs):
            R = _tab(keys, t)
            for j in range(i + 1, len(S)):       # the split rings of later obstacles are mapped too
                S[j] = radial_map(S[j], self.split[j], theta, c, R, self.split[i], S[i], B)
            rc = radial_map(rc, r_nom, theta, c, R, self.split[i], S[i], B)
        return rc

    def r_out(self, t):
        """Nominal radius of the outermost tawaf ring allowed at second t."""
        t = np.asarray(t, float); R = _tab(R_TAWAF, t); c = np.minimum(R, self.r_cap)
        dn = np.clip((t - (T_E0 - 1.0)) / 0.8, 0, 1); up = np.clip((t - T_E1) / 2.0, 0, 1)
        return np.where(t < T_E1, R + (c - R) * dn, c + (R - c) * up)

    def outer(self, theta, t):
        """Outer edge of the tawaf rings (figure centre) at angle theta, second t."""
        return self.place(self.r_out(t) + 0.1, theta, t)

    def _fit(self, rings, ths, ts):
        """(number of rings from the inside that lie wholly within ELL at all ts, smallest radial spacing between those rings,
        smallest distance of a figure centre to an obstacle circle minus its radius)."""
        ok = np.ones(len(rings), bool); Ps = []
        for t in ts:
            p = self.place(rings[:, None], ths[None, :], t)
            ok &= (_ellm(p * np.cos(ths), p * np.sin(ths), *ELL) <= 1.0).all(1)
            Ps.append(p)
        n = len(ok) if ok.all() else int(np.argmin(ok))
        gap = min(float(np.diff(p[:n], axis=0).min()) for p in Ps) if n > 1 else 0.0
        intr = np.inf
        for t, p in zip(ts, Ps):
            x, y = p[:n] * np.cos(ths), p[:n] * np.sin(ths)
            for _, c, keys in self.obs:
                R = float(_tab(keys, t))
                if R > 0.5 and n:
                    intr = min(intr, float(np.min(np.hypot(x - c[0], y - c[1]))) - R)
        return n, gap, intr

    def _choose(self):
        """Decay W during the ellipse and the split rings: Zamzam just outside the outermost ring that fits (all rings
        pass on the inner side of Zamzam, which stands on the post line), Maqam and W chosen so that the number of people in the rings that
        fit is largest with radial spacing between rings >= GAP_MIN. Bottleneck: the gap between the Hijr and the post line in the northwest."""
        rings = R_IN + DR * np.arange(40)
        ths = np.linspace(0, 2 * math.pi, 360, endpoint=False)
        ts = [T_E0 + 0.1, self.obs[1][2][2][0] + 0.05, 46.0, 56.4, 56.9]   # W full; Zamzam full; Maqam shrinking
        best = None
        for w in W_OTT:
            self.wkeys = self._wkeys(w)
            for sm in R_IN + DR * (np.arange(3, 24) + 0.5):
                sz = R_IN + DR * 25.5
                for _ in range(8):
                    self.split = [float(sm), float(sz)]
                    n, gap, intr = self._fit(rings, ths, ts)
                    new = R_IN + DR * (n - 0.5)
                    if abs(new - sz) < 1e-6:
                        break
                    sz = new
                people = sum(int(2 * math.pi * r / DS) for r in rings[:n])
                score = people - (0 if gap >= GAP_MIN else 2000 * (1 + GAP_MIN - gap)) - (0 if intr >= -0.1 else 3000 * (1 - intr))
                if best is None or score > best[0]:
                    best = (score, w, float(sm), float(sz), n, gap, people, intr)
        _, w, sm, sz, n, gap, people, intr = best
        self.wkeys = self._wkeys(w); self.split = [sm, sz]; self.r_cap = float(rings[n - 1]) + 0.08
        self.n_cap = n
        print(f'[crowd] lamp post ellipse: W {w:.0f} m, {n} rings (nominal r <= {self.r_cap:.2f} m, {people} people '
              f'x2 dense), split Maqam {sm:.2f} Zamzam {sz:.2f}, smallest ring spacing {gap:.2f} m, '
              f'distance to obstacle circle {intr:+.2f} m', flush=True)


def warp_tables():
    """Warped time T_dense, T_free on a 0.5 s grid (keyed linearly in the modifier)."""
    tt = np.arange(0, 80.001, 1 / FPS)
    g = _tab(FREE, tt)
    td = np.concatenate([[0], np.cumsum((1 - g[1:] + 1 - g[:-1]) / 2 / FPS)])
    tf = np.concatenate([[0], np.cumsum((g[1:] + g[:-1]) / 2 / FPS)])
    tk = np.arange(0, 80.001, 0.5)
    return tk, np.interp(tk, tt, td), np.interp(tk, tt, tf)



# ---------------------------------------------------------------- birth simulation

def greedy(fa, fd, tgt, weight, rng, minlife=MINLIFE, exclude=None, cap=None, kill=None):
    """Choose birth times so that the number alive per frame = tgt (when there are enough candidates).
    fa, fd: allowed frame window (fa <= k < fd). weight(k, idx) -> weight.
    exclude(k, idx) -> candidates that may be born at frame k (camera rule: Lensa.lahir).
    cap[k]: maximum net increase per frame (those that die may always be replaced).
    kill(k, idx) -> death priority: when the number alive > tgt, the live figures (age >= 1 s) with the highest priority
    are killed at that frame (None = never reduced; camera rule: Lensa.mati).
    Returns (born, kb, kd, largest shortfall)."""
    n = len(fa)
    born = np.zeros(n, bool); kb = np.full(n, -1); kd = np.full(n, NEVER)
    deaths = np.zeros(NF + 2, int); alive = 0
    short = 0
    for k in range(NF):
        alive -= deaths[k]
        need = tgt[k] - alive
        if need < 0 and kill is not None:
            al = np.flatnonzero(born & (kd > k) & (kb <= k - minlife))
            pr = kill(k, al) if len(al) else np.zeros(0)
            al = al[pr > -1e5]; pr = pr[pr > -1e5]          # those large and visible are never killed: the excess is postponed
            m = min(-need, len(al))
            if m:
                pick = al[np.argpartition(-pr, m - 1)[:m]]
                np.add.at(deaths, np.minimum(kd[pick], NF + 1), -1)
                kd[pick] = k; alive -= m
            continue
        if cap is not None:
            need = min(need, int(cap[k]) + int(deaths[k]))
        if need <= 0:
            continue
        av = np.flatnonzero(~born & (fa <= k) & (fd > min(k + minlife, NF)))
        if exclude is not None and len(av):
            av = exclude(k, av)
        if len(av) == 0:
            short = max(short, need); continue
        m = min(need, len(av)); short = max(short, need - m)
        w = np.maximum(weight(k, av), 1e-9)
        keys = np.log(rng.random(len(av))) / w
        pick = av[np.argpartition(-keys, m - 1)[:m]]
        born[pick] = True; kb[pick] = k; kd[pick] = np.minimum(fd[pick], NEVER)
        np.add.at(deaths, np.minimum(kd[pick], NF + 1), 1)
        alive += m
    return born, kb, kd, int(short)


def _times(kb, kd):
    tb = np.where(kb <= 0, TB_AWAL, kb / FPS - EPS)
    td = np.where(kd >= NF, 999.0, kd / FPS - EPS)
    return tb, td


def _alive_counts(b):
    born, kb, kd, _ = b
    c = np.zeros(NF + 2, int)
    np.add.at(c, np.maximum(kb[born], 0), 1); np.add.at(c, np.minimum(kd[born], NF + 1), -1)
    return np.cumsum(c)[:NF]


def _runs(b):
    """Ranges [start, end) of consecutive True values in a 1D bool array."""
    d = np.diff(np.concatenate([[0], np.asarray(b, np.int8), [0]]))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def cloth_for(group, zaman, rng):
    """0 = white ihram, 1 = mixed (undyed wool/cotton, dress of the home country), 2 = dark (abaya, dark outer cloth),
    by the clothing era of the point (ZAMAN index, not film time: people never change clothes on screen)."""
    tab = {
        'tawaf':     [(0.62, 0.33, 0.05), (0.64, 0.28, 0.08), (0.68, 0.20, 0.12), (0.70, 0.12, 0.18), (0.66, 0.12, 0.22)],
        'pelataran': [(0.25, 0.62, 0.13), (0.38, 0.47, 0.15), (0.52, 0.30, 0.18), (0.52, 0.22, 0.26), (0.45, 0.25, 0.30)],
        'galeri':    [(0.50, 0.15, 0.35)] * 5,
    }[group]
    P = np.array(tab)[np.asarray(zaman, int)]; u = rng.random(len(P))
    return np.where(u < P[:, 0], 0.0, np.where(u < P[:, 0] + P[:, 1], 1.0, 2.0))


def _body_attrs(n, rng):
    hs = np.clip(rng.normal(1.665, 0.045, n), 1.58, 1.76) / BODY_H
    ws = rng.uniform(0.92, 1.06, n)
    return hs, ws


def _to_k(t):
    return np.clip(np.ceil(np.asarray(t, float) * FPS), -1, NEVER).astype(int)


# ---------------------------------------------------------------- camera: appearing / disappearing rules

class Lensa:
    """Film camera per frame (lib.camera.at; 36 mm horizontal sensor, 16:9 frame, no roll because the 'kamera' camera
    uses TRACK_TO with world Z as the up axis) for the appearing/disappearing rules: a figure fades in for FADE
    seconds after birth and fades out FADE seconds before death. Birth at frame k > 0 is allowed only if during
    the whole fade window [k, k + FADE] the figure is outside the frame (+ M_BINGKAI, body radius R_BADAN) or small
    on screen (projected height of body BODY_H < H_LAYAR of the frame height), sampled NS_PUDAR times. Deaths chosen by the greedy step
    (kill) prefer figures that satisfy the same rule during [k - FADE, k]; structural deaths are brought forward to a moment
    that satisfies it (akhir). Figures at frame 0 do not fade."""

    def __init__(self):
        n = NF
        self.p = np.zeros((n, 3)); self.f = np.zeros((n, 3)); self.r = np.zeros((n, 3)); self.u = np.zeros((n, 3))
        self.lens = np.zeros(n)
        for k in range(n):
            pos, tgt, lens = camera.at(k / FPS)
            p = np.array(pos, float); f = np.array(tgt, float) - p; f /= np.linalg.norm(f)
            r = np.cross(f, [0.0, 0.0, 1.0]); r /= np.linalg.norm(r)
            self.p[k], self.f[k], self.r[k], self.u[k], self.lens[k] = p, f, r, np.cross(r, f), lens
        self.tx = (0.5 + M_BINGKAI) * 36.0 / self.lens            # tangent of the half angle of view + margin
        self.ty = (9.0 / 32.0 + M_BINGKAI) * 36.0 / self.lens

    def besar(self, X, k):
        """bool per point: the figure with feet at X (n, 3) at frame k (one value or one per point) is inside the frame
        (+ margin) and its height on screen >= H_LAYAR. Body = vertical segment X .. X + BODY_H with radius R_BADAN;
        too close to the lens = large."""
        k = np.clip(np.asarray(k, int), 0, NF - 1)
        D = X - self.p[k]; f, r, u = self.f[k], self.r[k], self.u[k]
        dot = (lambda a, b: a @ b) if k.ndim == 0 else (lambda a, b: np.einsum('ij,ij->i', a, b))
        zc, xc, yc = dot(D, f), dot(D, r), dot(D, u)
        fz, rz, uz = f[..., 2], r[..., 2], u[..., 2]
        zh, xh, yh = zc + BODY_H * fz, xc + BODY_H * rz, yc + BODY_H * uz
        out = np.zeros(len(X), bool)
        tx, ty = self.tx[k], self.ty[k]
        for a, b, tt in ((xc, xh, tx), (-xc, -xh, tx), (yc, yh, ty), (-yc, -yh, ty)):
            nn = np.sqrt(1.0 + tt * tt)
            out |= ((a - zc * tt) / nn > R_BADAN) & ((b - zh * tt) / nn > R_BADAN)
        front = (zc > 0.3) & (zh > 0.3)
        zs, zhs = np.where(front, zc, 1.0), np.where(front, zh, 1.0)
        h = np.hypot(xh / zhs - xc / zs, yh / zhs - yc / zs) * self.lens[k] / (36.0 * 9.0 / 16.0)
        return ~out & ~(front & (h < 0.95 * H_LAYAR))       # 5% safety margin: positions from the numpy replica, sampling

    def dekat(self, X, k, r=R_JAGA):
        """bool per point: some part of the body (vertical segment X .. X + BODY_H) is closer than r to the lens at frame k."""
        p = self.p[k]; dz = np.clip(p[2], X[:, 2], X[:, 2] + BODY_H) - p[2]
        return (X[:, 0] - p[0]) ** 2 + (X[:, 1] - p[1]) ** 2 + dz ** 2 < r * r

    def jaga(self, xyz, fa, fd, terlarang=None, langkah=2):
        """Clear zone in front of the lens: each candidate's lifetime window [fa, fd) is split around the frames where it would be
        < R_JAGA from the lens (low camera) or where terlarang(idx, k) [forbidden] is true. Returns (sel, fa, fd): new candidates =
        pieces of the window of candidate sel (those < MINLIFE are dropped). So people are simply not placed there; the cut window
        ends are handled by Lensa.akhir / lahir like other deaths and births (far away or out of frame)."""
        n = len(fa); fa = np.asarray(fa); fd = np.asarray(fd); idx = np.arange(n)
        KL = np.flatnonzero(self.p[:, 2] < R_JAGA + BODY_H + 0.5)[::langkah]
        bad = np.zeros((len(KL), n), bool)
        for j, k in enumerate(KL):
            m = np.flatnonzero((fa <= k + langkah) & (fd >= k - langkah))
            if len(m):
                bad[j, m] = self.dekat(xyz(m, k / FPS), k)
        extra = {}
        if terlarang is not None:
            for k, m in terlarang(idx, fa, fd):
                for i in m: extra.setdefault(int(i), []).append(int(k))
        kena = bad.any(0)
        if extra: kena[list(extra)] = True
        ok = np.flatnonzero(~kena); S, A, D = [ok], [fa[ok]], [fd[ok]]
        for i in np.flatnonzero(kena):
            ks = np.unique(np.concatenate([KL[bad[:, i]], np.array(extra.get(int(i), []), int)])); a = int(fa[i]); d = int(fd[i])
            br = np.flatnonzero(np.diff(ks) > 2 * langkah + 1); st = np.concatenate([[ks[0]], ks[br + 1]]); en = np.concatenate([ks[br], [ks[-1]]])
            for x, y in zip(st, en):
                if x - langkah - a >= MINLIFE: S.append([i]); A.append([a]); D.append([x - langkah])
                a = max(a, y + langkah + 1)
            if d - a >= MINLIFE: S.append([i]); A.append([a]); D.append([d])
        return np.concatenate(S).astype(int), np.concatenate(A).astype(int), np.concatenate(D).astype(int)

    def akhir(self, xyz, fa, fd):
        """Structural death (end of window fd < NF: tawaf rings narrowing, building footprint, end of an era or of a lane)
        is brought forward to the last frame k <= fd whose whole fade-out [k - FADE, k] is not large and visible (checked
        every frame, going back to the start of the window). None qualifies: the candidate is dropped (fd = fa, never born),
        so no large person fades out in front of the camera."""
        fd = np.array(fd); fa = np.asarray(fa); idx = np.flatnonzero((fd < NF) & (fd > 0))
        if not len(idx):
            return fd
        nf = int(round(FADE * FPS)); e = fd[idx].copy(); out = fa[idx].copy(); run = np.zeros(len(idx), int); act = np.arange(len(idx))
        for j in range(NF):
            act = act[e[act] - j >= fa[idx[act]] + MINLIFE - nf]
            if not len(act):
                break
            k = e[act] - j
            b = self.besar(xyz(idx[act], k / FPS), k)
            run[act] = np.where(b, 0, run[act] + 1)
            done = run[act] > nf
            out[act[done]] = k[done] + nf
            act = act[~done]
        fd[idx] = out
        return fd

    def buruk(self, xyz, idx, k0, k1):
        """bool per idx: large in one of the sampled frames k0..k1. xyz(idx, t) -> foot positions (n, 3) at second t."""
        bad = np.zeros(len(idx), bool)
        for k in np.unique(np.clip(np.rint(np.linspace(k0, k1, NS_PUDAR)), 0, NF - 1).astype(int)):
            rest = np.flatnonzero(~bad)
            if not len(rest):
                break
            bad[rest] = self.besar(xyz(idx[rest], k / FPS), k)
        return bad

    def lahir(self, xyz, base=None):
        """Greedy exclude hook: a candidate born at frame k > 0 is not large and visible during [k, k + FADE].
        base(k, idx) = extra rule of the group (run first)."""
        def ex(k, idx):
            if base is not None:
                idx = base(k, idx)
            if k <= 0 or not len(idx):
                return idx
            return idx[~self.buruk(xyz, idx, k, k + FADE * FPS)]
        return ex

    def mati(self, xyz, kill):
        """Greedy kill hook: figures that are large and visible during [k - FADE, k] are chosen last."""
        def kl(k, idx):
            return kill(k, idx) - 1e6 * self.buruk(xyz, idx, k - FADE * FPS, k)
        return kl


def pisah_zaman(sel, fa, fd, rng):
    """Split lifetime windows at the clothing era boundaries (ZAMAN, random second per candidate): (sel, fa, fd, zaman). People of the old
    era leave and other people in the new era's clothing arrive while the camera is far; one person never changes clothes."""
    zm = np.zeros(len(fa), int)
    for z, (a, b) in enumerate(ZAMAN):
        T = _to_k(rng.uniform(a, b, len(fa))); here = zm == z
        late = here & (T < fa + MINLIFE); cut = here & ~late & (T <= np.minimum(fd, NF) - MINLIFE)
        zm = np.where(late, z + 1, zm); c = np.flatnonzero(cut)
        sel = np.concatenate([sel, sel[c]]); fa = np.concatenate([fa, T[c]]); fd2 = np.concatenate([np.where(cut, T, fd), fd[c]])
        fd = fd2; zm = np.concatenate([zm, np.full(len(c), z + 1)])
    return sel, fa, fd, zm


def xyz_diam(P):
    return lambda idx, t: P[idx]


def xyz_lajur(grp):
    P, off, fq, ph = grp['P'], grp['off'], grp['fq'], grp['ph']
    return lambda idx, t: P[idx] + off[idx] * np.mod(t * fq[idx] + ph[idx], 1.0)[:, None]


# ---------------------------------------------------------------- tawaf

def tawaf(rng, F, cam, rects, lensa):
    rings = np.arange(R_IN, _tab(R_TAWAF, 80) + 0.3, DR)
    r, a0, ring = [], [], []
    for j, rj in enumerate(rings):
        n = int(2 * math.pi * rj / DS)
        off = rng.random() * 2 * math.pi
        k = np.arange(n)
        a = off + 2 * math.pi * (k + rng.uniform(-0.05, 0.05, n)) / n
        jr = rng.uniform(0.0, 0.05, n) if j == 0 else rng.uniform(-0.03, 0.03, n)
        r.append(rj + jr); a0.append(a); ring.append(np.full(n, j))
    r = np.concatenate(r); a0 = np.concatenate(a0); ring = np.concatenate(ring)
    nring = np.array([int(2 * math.pi * rj / DS) for rj in rings])
    om_d = np.interp(rings, *V_DENSE) / rings * rng.uniform(0.96, 1.04, len(rings))
    om_f = V_FREE / rings * rng.uniform(0.92, 1.08, len(rings))
    om_d, om_f = om_d[ring], om_f[ring]
    # birth window per ring: while the open floor (r_out) reaches that ring. Rings outside the lamp post ellipse
    # have two windows (before T_E0 and after T_E1), each a separate candidate point.
    ro = F.r_out(np.arange(NF + 1) / FPS)
    sel, fa, fd = [], [], []
    for j, rj in enumerate(rings):
        idx = np.flatnonzero(ring == j)
        for ka, kb_ in _runs(ro >= rj + 0.05):
            if kb_ - ka < 48:
                continue
            sel.append(idx); fa.append(np.full(len(idx), ka)); fd.append(np.full(len(idx), NEVER if kb_ > NF else kb_))
    # during the ellipse: in-between points halfway between two points of a ring that fits, if the ring is pushed out far enough
    # (spacing along the ring >= 0.24 m at all angles, body depth 0.30 m; before the ellipse W is larger, so they are
    # sparser); born from T_SELA0, die at T_E1 + 1. From T_SELA0 births are more frequent in the rings that fit (W_MUAT):
    # the inner rings fill while the camera is far, so fewer outer-ring figures fade at s T_E0 - 1
    # (close shot s 28.7-31) and the in-between points need not appear in front of a near camera.
    ths = np.linspace(0, 2 * math.pi, 360, endpoint=False); nr = len(r)
    for j in range(F.n_cap):
        sp = min(float(np.min(F.place(np.full(360, rings[j]), ths, t))) for t in (T_E0 + 0.1, 46.0)) * math.pi / nring[j]
        if sp < 0.24:
            continue
        idx = np.flatnonzero(ring == j)
        r = np.append(r, r[idx] + rng.uniform(-0.03, 0.03, len(idx))); a0 = np.append(a0, a0[idx] + math.pi / nring[j])
        ring = np.append(ring, ring[idx]); om_d = np.append(om_d, om_d[idx]); om_f = np.append(om_f, om_f[idx])
        k_ = np.arange(nr, nr + len(idx)); nr += len(idx)
        sel.append(k_); fa.append(np.full(len(k_), _to_k(T_SELA0))); fd.append(np.full(len(k_), _to_k(T_E1 + 1.0)))
    sel = np.concatenate(sel); fa = np.concatenate(fa); fd = np.concatenate(fd)
    r, a0, ring, om_d, om_f = r[sel], a0[sel], ring[sel], om_d[sel], om_f[sel]
    tk, wd, wf = warp_tables()

    def pos(idx, t):
        th = a0[idx] + om_d[idx] * np.interp(t, tk, wd) + om_f[idx] * np.interp(t, tk, wf)
        re = F.r_eff(r[idx], th, t)
        return re * np.cos(th), re * np.sin(th)

    def weight(k, idx):
        L = 7.0 if k < 30 * FPS else 7.0 + 11.0 * min(1.0, (k / FPS - 30) / 30)
        w = np.exp(-(r[idx] - R_IN) / L)
        if T_SELA0 * FPS <= k < (T_E0 - 1.0) * FPS:
            w = w * np.where(ring[idx] < F.n_cap, W_MUAT, 1.0)
        if k == 0:                            # opening: walking in groups, nobody alone in front of the Ka'bah (content rule 13)
            x, y = pos(idx, 1.5); w = w ** 0.5 * (0.012 + np.max([np.exp(-((x - gx) ** 2 + (y - gy) ** 2) / (2 * 0.95 ** 2)) for gx, gy in rombongan], 0))
        return w

    # group centres (positions at s 1.5): random, >= 4 m apart, between the inner tawaf edge and 21 m, outside the houses
    rg = np.random.default_rng(SEED + 31); rombongan = []
    for _ in range(4000):
        a_, b_ = rg.uniform(0, 2 * math.pi), R_IN + 1.0 + (21.0 - R_IN - 1.0) * rg.random() ** 1.3; g_ = (b_ * math.cos(a_), b_ * math.sin(a_))
        if all(math.dist(g_, q) >= 4.0 for q in rombongan) and not _hidden(*g_, 1.5, rects, 1.5): rombongan.append(g_)
        if len(rombongan) >= 46: break

    # camera basis on a 0.125 s grid for the s 0-10 rule: no near figure stays long in the centre of the frame
    tg = np.arange(0.0, 6.0 + 1e-6, 0.125); CB = []
    for t in tg:
        p, tgt, lens = camera.at(t)
        p = np.array(p, float); f = np.array(tgt, float) - p; f /= np.linalg.norm(f)
        rr = np.cross(f, [0, 0, 1.0]); rr /= np.linalg.norm(rr)
        CB.append((p, f, rr, lens / 36.0))

    def centred(idx, t0, span=2.0, box=0.12, depth=10.0):
        """Time (s) each point spends in the centre box |sx| < box and closer than depth, during [t0, t0 + span]."""
        dur = np.zeros(len(idx))
        for i in np.flatnonzero((tg >= t0 - 1e-6) & (tg <= t0 + span + 1e-6)):
            p, f, rr, kk = CB[i]; x, y = pos(idx, tg[i])
            D = np.stack([x - p[0], y - p[1], np.full(len(x), 1.0 - p[2])], 1); z = D @ f
            dur += 0.125 * ((z > 0.3) & (z < depth) & (np.abs(D @ rr) < box * z / kk))
        return dur

    def exclude(k, idx):
        if k > 3.5 * FPS:
            return idx
        return idx[centred(idx, k / FPS) <= 0.4]

    def xyz(idx, t):
        x, y = pos(idx, t)
        return np.stack([x, y, np.zeros(len(x))], 1)

    def xyz_p(idx, t):                        # exact position (including obstacle detours)
        th = a0[idx] + om_d[idx] * np.interp(t, tk, wd) + om_f[idx] * np.interp(t, tk, wf)
        re = F.place(r[idx], th, t)
        return np.stack([re * np.cos(th), re * np.sin(th), np.zeros(len(re))], 1)

    dalam_rumah = di_rumah(rects, xyz_p)

    def terlarang(idx, fa, fd):               # houses not yet collapsed; building footprints (stair, minbar) while large and visible
        yield from dalam_rumah(idx, fa, fd)
        for k in range(int((T_E0 - 0.5) * FPS), int(33.5 * FPS), 2):
            m = idx[(fa <= k) & (fd > k)]; X = xyz_p(m, k / FPS)
            m = m[_hidden(X[:, 0], X[:, 1], k / FPS, rects)]
            if len(m):
                yield k, m[lensa.besar(xyz_p(m, k / FPS), k)]
    sel, fa, fd = lensa.jaga(xyz_p, fa, fd, terlarang)
    sel, fa, fd, zm = pisah_zaman(sel, fa, fd, rng)
    r, a0, ring, om_d, om_f = r[sel], a0[sel], ring[sel], om_d[sel], om_f[sel]
    fd = lensa.akhir(xyz, fa, fd)            # rings narrowing (s T_E0 - 1, close shot): die earlier while still far
    res = greedy(fa, fd, target('tawaf'), weight, rng, exclude=lensa.lahir(xyz, exclude))
    born, kb, kd, short = res
    s = np.flatnonzero(born)
    tb, td = _times(kb[s], kd[s])
    # atlas surplus that does not fit in the ellipse + figures hidden by building footprints (stair, minbar) -> 'menunggu' [waiting]
    alive = _alive_counts(res)
    ts = np.arange(T_E0 - 1.0, T_E1 + 2.0 + 1e-6, 0.25); hv = []
    for t in ts:
        i = s[(tb < t) & (td > t)]
        th = a0[i] + om_d[i] * np.interp(t, tk, wd) + om_f[i] * np.interp(t, tk, wf)
        re = F.place(r[i], th, t)
        hv.append(int(_hidden(re * np.cos(th), re * np.sin(th), t, rects).sum()))
    hid = np.rint(np.interp(np.arange(NF) / FPS, ts, hv, left=0, right=0)).astype(int)
    early = np.arange(NF) / FPS < T_E1
    hid[early] = np.maximum.accumulate(hid[early])           # no rise and fall during the ellipse (no flickering figures)
    over = np.maximum(target('tawaf') - alive, 0) + hid
    win = (np.arange(NF) / FPS >= T_E0 - 1.0) & (np.arange(NF) / FPS < T_E1 + 2.0)
    short_out = int(np.max(np.where(win, 0, target('tawaf') - alive)))
    n = len(s); hs, ws = _body_attrs(n, rng)
    print(f'[crowd] tawaf: shortfall outside the ellipse window {short_out}, waiting (surplus + hidden) max {int(over.max())} '
          f'(hidden max {int(hid.max())})', flush=True)
    return dict(n=n, short=short_out, mode=np.zeros(n), r=r[s], a0=a0[s], om_d=om_d[s], om_f=om_f[s], tb=tb, td=td,
                hs=hs, ws=ws, zaman=zm[s], cloth=cloth_for('tawaf', zm[s], rng),
                P=np.stack([r[s] * np.cos(a0[s]), r[s] * np.sin(a0[s]), np.zeros(n)], 1),
                off=np.zeros((n, 3)), fq=np.zeros(n), ph=np.full(n, 0.5), fw=np.full(n, 1e-3),
                yaw=rng.uniform(-0.12, 0.12, n), bob=np.full(n, 0.02), over=over, hid=hid, alive=alive)



# ---------------------------------------------------------------- open ground

_MP = {}


def _mp(rid):
    """(outer, [inner]) rings of an OSM multipolygon relation."""
    if rid not in _MP:
        _MP[rid] = (osm.multipolygon_outers(rid, 'outer'), osm.multipolygon_outers(rid, 'inner'))
    return _MP[rid]


def _in_mp(x, y, mp):
    outs, ins = mp
    a = np.zeros(np.shape(x), bool)
    for o in outs: a |= _inpoly(x, y, o)
    for i in ins: a &= ~_inpoly(x, y, i)
    return a


def _rect(x, y, d, inset=1.5):
    u, v = plan.to_local(x, y)
    return (u > d['u0'] + inset) & (u < d['u1'] - inset) & (v > d['v0'] + inset) & (v < d['v1'] - inset)


def early_epochs():
    """Courtyard before the Abbasid mosque is finished (functions x, y -> bool), for the radial PATHS lanes (s 0-26)."""
    P = plan
    court = lambda d, ins=1.0: (lambda x, y: _ellm(x, y, d['rx'] - ins, d['ry'] - ins) <= 1.0)
    # pilgrims enter the Umar/Uthman courtyard only after the physika house rubble is gone (s 11.2); before that, rubble and dust
    t_umar = max(P.UTSMAN_646['t'], T_PUING_HABIS)
    return [(0.0, t_umar, court(P.COURT_630)),
            (t_umar, P.ZUBAIR_684['t'], court(P.UTSMAN_646, 1.3)),
            (P.ZUBAIR_684['t'], P.WALID_709['t'], court(P.ZUBAIR_684, 1.3)),
            (P.WALID_709['t'], P.ABBASID['t_mansur'] + 1.0, court(P.WALID_709, 1.3)),
            (P.ABBASID['t_mansur'] + 1.0, T_GATE_A, lambda x, y: _rect(x, y, P.OUTER, 1.8))]


def _window(inside, E):
    """Window [a, d) in seconds from the first run of eras that contains the point."""
    n = inside.shape[1]; a = np.full(n, np.inf); d = np.full(n, np.inf)
    started = np.zeros(n, bool); done = np.zeros(n, bool)
    for e, (t0, t1, _) in enumerate(E):
        ins = inside[e]
        st = ins & ~started & ~done
        a[st] = t0; started |= st
        stop = started & ~done & ~ins
        d[stop] = t0; done |= stop
    d[started & ~done] = 999.0
    return a, d


def _lane_slots(lanes, rng, spacing):
    """Walker slots on lanes (start, end, t0, t1, speed[, z start, z end]): all slots of one lane move together
    with a fixed spacing >= spacing, so they do not collide. Height is linear from start to end of the lane (default: terrain)."""
    P, off, fq, ph, fw, fa, fd = [], [], [], [], [], [], []
    for ln in lanes:
        a, b, t0, t1, v = ln[:5]
        L = math.dist(a, b)
        n = int(L / spacing)
        if n < 1:
            continue
        k = np.arange(n)
        za, zb = (ln[5], ln[6]) if len(ln) > 5 else (float(terrain.height(*a)), float(terrain.height(*b)))
        P.append(np.tile([a[0], a[1], za], (n, 1))); off.append(np.tile([b[0] - a[0], b[1] - a[1], zb - za], (n, 1)))
        fq.append(np.full(n, v / L)); ph.append((k + rng.uniform(0, 0.3, n)) / n); fw.append(np.full(n, min(0.3, 1.2 / L)))
        fa.append(np.full(n, _to_k(t0))); fd.append(np.full(n, _to_k(t1)))
    P, off, fq, ph, fa, fd = (np.concatenate(q) for q in (P, off, fq, ph, fa, fd))
    # one candidate = one crossing (start -> lane end); nobody wraps back to the start of the lane, so there is no
    # fade at the lane ends: arriving and leaving obey the same camera rule as the other groups
    m0 = np.floor(np.maximum(fa, 0) / FPS * fq + ph).astype(int); m1 = np.floor(np.minimum(fd, NF) / FPS * fq + ph).astype(int)
    rep = np.maximum(m1 - m0 + 1, 1); i = np.repeat(np.arange(len(fq)), rep); m = m0[i] + np.arange(len(i)) - np.repeat(np.cumsum(rep) - rep, rep)
    ka = np.ceil((m - ph[i]) / fq[i] * FPS).astype(int) + 1; kb = np.floor((m + 1 - ph[i]) / fq[i] * FPS).astype(int) - 1
    fa2 = np.maximum(fa[i], np.where(ka <= 0, -1, ka)); fd2 = np.where(kb >= NF, fd[i], np.minimum(fd[i], kb)); ok = fd2 - fa2 >= MINLIFE
    i, fa2, fd2 = i[ok], fa2[ok], fd2[ok]
    return dict(n=len(i), P=P[i], off=off[i], fq=fq[i], ph=ph[i], fw=np.full(len(i), 1e-4), fa=fa2, fd=fd2)


# --- Ottoman/Abbasid portico: column lines (copy of greybox.arcades.ring/_lines from lib/plan; arcades is not imported)

def _lines(lo, ca, cb, hi, na, nb, n_mid):
    ls = [lo + (ca - lo) * i / na for i in range(na)] + [ca + (cb - ca) * k / n_mid for k in range(n_mid)]
    return np.array(ls + ([cb + (hi - cb) * i / nb for i in range(nb + 1)] if nb else [cb]))


def _grid_lines():
    CT, OU = plan.COURT, plan.OUTER
    ul = _lines(OU['u0'] + WALL_T, CT['u0'], CT['u1'], OU['u1'] - WALL_T, plan.ROWS['W'], plan.ROWS['E'],
                round((CT['u1'] - CT['u0']) / plan.BAY_U))
    vl = _lines(OU['v0'] + WALL_T, CT['v0'], CT['v1'], OU['v1'] - WALL_T, plan.ROWS['S'], plan.ROWS['N'],
                round((CT['v1'] - CT['v0']) / plan.BAY_V))
    return ul, vl


def _annex_lines(which):
    """Column lines along the gate wall of an annex courtyard (u for Ziyadah, v for Bab Ibrahim)."""
    Z, B, A = plan.ZIYADAH, plan.BAB_IBRAHIM, ANNEX_AISLE
    if which == 'ziyadah':
        U = (Z['u0'] + WALL_T, Z['u0'] + WALL_T + A, Z['u1'] - WALL_T - A, Z['u1'] - WALL_T)
        return _lines(*U, 1, 1, max(1, round((U[2] - U[1]) / plan.BAY_U)))
    V = (B['v0'] + WALL_T, B['v0'] + WALL_T + A, B['v1'] - WALL_T - A, B['v1'] - WALL_T)
    return _lines(*V, 1, 1, max(1, round((V[2] - V[1]) / plan.BAY_V)))


def _near_line(c, lines):
    c = np.asarray(c, float); i = np.clip(np.searchsorted(lines, c), 1, len(lines) - 1)
    return np.minimum(np.abs(c - lines[i - 1]), np.abs(c - lines[i]))


def _annex_court(u, v, which, ins=1.0):
    Z, B, A = plan.ZIYADAH, plan.BAB_IBRAHIM, ANNEX_AISLE
    if which == 'ziyadah':
        return (u > Z['u0'] + WALL_T + A + ins) & (u < Z['u1'] - WALL_T - A - ins) & (v > Z['v0'] + ins) & (v < Z['v1'] - WALL_T - A - ins)
    return (u > B['u0'] + WALL_T + A + ins) & (u < B['u1'] - ins) & (v > B['v0'] + WALL_T + A + ins) & (v < B['v1'] - WALL_T - A - ins)


SIDE_N = {'E': (1.0, 0.0), 'W': (-1.0, 0.0), 'N': (0.0, 1.0), 'S': (0.0, -1.0)}


def _steps(side):
    """Depth of the steps from an Ottoman gate down to the portico floor (greybox.arcades._gate: 0.16 x 0.32 m)."""
    ns = max(1, round((plan.COURT_DROP[side] - PORT_Z) / 0.16))
    return (ns - 1) * 0.32


def _gate_zone(u, v):
    """Gate thresholds and steps inside the main wall (the portico floor is lower than the threshold)."""
    bad = np.zeros(np.shape(u), bool)
    for key, side, pos, n, anx in plan.GATES:
        if anx:
            continue
        nu, nv = SIDE_N[side]; fu, fv = plan.wall_point(side, pos)
        depth = -((u - fu) * nu + (v - fv) * nv); along = np.abs((u - fu) * -nv + (v - fv) * nu)
        bad |= (along < n * plan.GATE_ARCH_W / 2 + 0.6) & (depth < WALL_T + _steps(side) + 0.8)
    return bad


def _t_reb(u, v):
    """(angle, second) at which sector (u, v) is rebuilt by the Ottomans (formula of greybox.arcades.T_rebuild)."""
    CT, OU, O = plan.COURT, plan.OUTER, plan.OTTOMAN
    th = math.atan2((v - (CT['v0'] + CT['v1']) / 2) / ((OU['v1'] - OU['v0']) / 2),
                    (u - (CT['u0'] + CT['u1']) / 2) / ((OU['u1'] - OU['u0']) / 2))
    return th, O['t0'] + (O['t1'] - O['t0'] - 1.8) * (1 - abs(th) / math.pi)


def _t_wall(u, v):
    """Second at which the outer wall of sector (u, v) starts to sink (greybox.arcades.T_wall_out: 52.0-53.2 clockwise)."""
    th, _ = _t_reb(u, v)
    return 52.0 + 1.2 * ((-th) % (2 * math.pi)) / (2 * math.pi)


def _seg_block(a, b, obst, clr):
    """First fraction of segment a-b (world) that enters an obst polygon or comes closer than clr (1.0 = clear)."""
    n = max(2, int(math.dist(a, b) / 0.4) + 1)
    f = np.linspace(0, 1, n); x = a[0] + (b[0] - a[0]) * f; y = a[1] + (b[1] - a[1]) * f
    bad = np.zeros(n, bool)
    for poly in obst:
        bad |= _inpoly(x, y, poly) | (_segdist(x, y, poly) < clr)
    return 1.0 if not bad.any() else float(f[np.argmax(bad)])


def _lane_end(F, q, ca, cb, obst):
    """End of a courtyard lane from q (courtyard face) towards the Ka'bah: at the tawaf edge + 1.6 m or, while the lamp posts stand,
    0.8 m outside the post line. The direction is bent by up to +-24 degrees so the segment stays >= 1 m from building footprints and
    stone paths; if no direction is clear, the lane is shortened before the first obstacle. None if < 6 m."""
    phi0 = math.atan2(q[1], q[0]); poles = ca < T_POLE_OUT + 0.6 and cb > T_POLE_IN - 0.1
    tt = np.linspace(ca, cb, 9)

    def end(phi):
        re = float(np.max(F.outer(np.full(9, phi), tt))) + 1.6
        if poles:
            re = max(re, float(_ell_r(phi, plan.MATAF_OTT['rx'] + POLE_OFF + 0.8, plan.MATAF_OTT['ry'] + POLE_OFF + 0.8)))
        return (re * math.cos(phi), re * math.sin(phi))
    for d in (0, 4, -4, 8, -8, 12, -12, 16, -16, 20, -20, 24, -24):
        e = end(phi0 + math.radians(d))
        if math.dist(q, e) >= 6.0 and _seg_block(q, e, obst, 1.0) >= 1.0:
            return e
    e = end(phi0); f = _seg_block(q, e, obst, 1.0); L = math.dist(q, e) * f - 1.5
    if L < 6.0:
        return None
    return (q[0] + (e[0] - q[0]) * L / math.dist(q, e), q[1] + (e[1] - q[1]) * L / math.dist(q, e))


def _pair(a, b, t0, t1, rng, za=0.0, zb=0.0, sep=0.45):
    """Two opposing lanes parallel to segment a -> b (inbound on the +sep side, outbound on the -sep side)."""
    L = math.dist(a, b); nx, ny = -(b[1] - a[1]) / L * sep, (b[0] - a[0]) / L * sep
    return [((a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), t0, t1, rng.uniform(0.5, 0.85), za, zb),
            ((b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny), t0, t1, rng.uniform(0.5, 0.85), zb, za)]


def gate_lanes(rng, F, fp):
    """Walkers from 19 gates (plan.GATES, plan.wall_point), s 26-55. Portico lanes run from inside the gate (after the
    steps) perpendicular to the courtyard face, between the column lines (both streams >= 0.75 m from the column lines, within the gate
    opening); annex courtyard gates: from their gate across the annex courtyard to the main portico. Courtyard lanes run from the courtyard
    face to the tawaf edge / lamp post line, cut whenever a courtyard building appears/disappears and bent away from
    its footprint. Eras: Abbasid (floor 0, until its sector is rebuilt), Ottoman (portico floor PORT_Z, until the outer
    wall sinks), then from the face of the first Saudi gallery (former wall) until s 55."""
    try:
        from greybox import courtyard
        cways = [poly for _, poly, _ in courtyard.causeway_polys()]
        t_cw = (courtyard.T_OTT + 0.4, courtyard.T_FLOOR_OUT)
    except Exception:
        cways, t_cw = [], (0.0, 0.0)
    ul, vl = _grid_lines()
    ev = sorted({round(t, 3) for _, a, b in fp.values() for t in (a - 0.1, b + H_DOUT + 0.05)} | {T_E0 - 1.0, T_E0})
    W = plan.to_world
    lanes, port = [], []
    for key, side, pos, n, anx in plan.GATES:
        nu, nv = SIDE_N[side]
        lines = [vl if side in 'EW' else ul] + ([_annex_lines(anx)] if anx else [])
        half = max(n * plan.GATE_ARCH_W / 2 - 0.9, 0.3)
        s = next((pos + d for d in sorted(np.arange(-2.4, 2.41, 0.1), key=abs) if abs(d) <= half + 1e-9
                  and all(_near_line([pos + d - 0.45, pos + d + 0.45], ln).min() >= 0.75 for ln in lines)), pos)
        fu, fv = plan.wall_point(side, s)
        at = lambda o: W(fu + nu * o, fv + nv * o)          # o = distance outwards from the outer face of the main wall
        dep = plan.DEPTH[side]
        q = at(-dep - 0.6)
        t_reb = _t_reb(fu, fv)[1]; t_wall = _t_wall(fu, fv)
        t_ott1 = (T_ANNEX_OUT if anx else t_wall) - 0.1
        t_abb0 = T_GATE_A if not anx else max(T_GATE_A, (plan.ZIYADAH if anx == 'ziyadah' else plan.BAB_IBRAHIM)['t'] + 0.5)
        eras = [(t_abb0, t_reb - 0.1, 0.0, WALL_T + 0.6, anx),
                (t_reb + 1.1, t_ott1, PORT_Z, WALL_T + _steps(side) + 0.5, anx),
                (t_ott1 + 0.9, T_GATE_B, PORT_Z, 0.8, None)]
        for t0, t1, zp, o_in, ax in eras:
            if t1 - t0 < 1.5:
                continue
            tend = t1 - rng.uniform(0, 0.6)
            if ax:          # gate in the outer wall of an annex courtyard: cross the annex courtyard, then the main portico
                ext = (plan.ZIYADAH['v1'] - plan.OUTER['v1']) if ax == 'ziyadah' else (plan.OUTER['u0'] - plan.BAB_IBRAHIM['u0'])
                port += _pair(at(ext - WALL_T - _steps(side) - 0.5), at(0.8), t0, tend, rng)
                port += _pair(at(-WALL_T - 0.5), at(-dep), t0, tend, rng, zp, zp)
            else:
                port += _pair(at(-o_in), at(-dep), t0, tend, rng, zp, zp)
            cuts = sorted({t0, t1} | {e for e in ev if t0 + 1.0 < e < t1 - 1.0})
            for ca, cb in zip(cuts[:-1], cuts[1:]):
                obst = [p for p, a, b in fp.values() if a - 0.1 < cb and b + H_DOUT + 0.05 > ca]
                if ca < t_cw[1] and cb > t_cw[0]:
                    obst = obst + cways
                e = _lane_end(F, q, ca, cb, obst)
                if e is None:
                    continue
                lanes += _pair(q, e, ca, cb - rng.uniform(0, 0.6), rng)
    return port + lanes


def _court_cands(rng, F, fp, walk_lanes):
    """Candidate standing figures in the courtyard/portico/annex courtyards/modern mataf opening (0.9 m mosque-axis grid):
    each point can have several lifetime windows (one candidate per window) from a free mask per 0.125 s:
    inside its era's area, beyond the tawaf edge + 1.35 m, outside the lamp post line + 1.2 m (posts standing), >= 0.8 m
    from courtyard building footprints (standing), >= 1.3 m from an active walker lane, >= 1.1 m from the portico column lines.
    Ottoman portico (s T_REB1 - 66): z = PORT_Z."""
    P = plan; CT, OU, A = P.COURT, P.OUTER, P.ABBASID
    uu, vv = np.meshgrid(np.arange(-122.4, 97.6, 0.9), np.arange(-84.0, 102.6, 0.9))
    u = uu.ravel() + rng.uniform(-0.17, 0.17, uu.size); v = vv.ravel() + rng.uniform(-0.17, 0.17, vv.size)
    x, y = P.to_world(u, v); N = len(x)
    r = np.hypot(x, y); th = np.arctan2(y, x)
    rect = lambda d, i: (u > d['u0'] + i) & (u < d['u1'] - i) & (v > d['v0'] + i) & (v < d['v1'] - i)
    ul, vl = _grid_lines()
    court = rect(CT, 1.0)
    band = rect(OU, WALL_T + 0.6) & ~rect(CT, 0.0) & (np.hypot(_near_line(u, ul), _near_line(v, vl)) > 1.1) & ~_gate_zone(u, v)
    zi, bi = _annex_court(u, v, 'ziyadah'), _annex_court(u, v, 'ibrahim')
    ell = lambda d, i: _ellm(x, y, d['rx'] - i, d['ry'] - i) <= 1.0
    mr = SA.mataf_ring(); mataf = _inpoly(x, y, mr) & (_segdist(x, y, mr) > 1.0)
    eras = [(0.0, P.UMAR_638['t'], ell(P.COURT_630, 1.0)),
            (P.UMAR_638['t'], P.UTSMAN_646['t'], ell(P.UMAR_638, 1.3)),
            (P.UTSMAN_646['t'], P.ZUBAIR_684['t'], ell(P.UTSMAN_646, 1.3)),
            (P.ZUBAIR_684['t'], P.WALID_709['t'], ell(P.ZUBAIR_684, 1.3)),
            (P.WALID_709['t'], A['t_mansur'] + 1.0, ell(P.WALID_709, 1.3)),
            (A['t_mansur'] + 1.0, P.ZIYADAH['t'], court | band),
            (P.ZIYADAH['t'], P.BAB_IBRAHIM['t'], court | band | zi),
            (P.BAB_IBRAHIM['t'], T_REB0, court | band | zi | bi),
            (T_REB0, T_REB1, court | zi | bi),
            (T_REB1, T_ANNEX_OUT, court | band | zi | bi),
            (T_ANNEX_OUT, T_COL_OUT - 0.3, court | band),
            (T_COL_OUT - 0.3, P.OTT_OUT['t1'], court),
            (P.OTT_OUT['t1'], 80.5, mataf)]
    T = np.arange(0.0, 80.0 + 1e-9, DT_MASK); nT = len(T)
    free = np.zeros((nT, N), bool)
    for t0, t1, m in eras:
        rows = np.flatnonzero((T >= t0) & (T < t1))
        if len(rows):
            free[rows] = m
    # tawaf edge (+ 1.35 m) and Ottoman lamp post line (+ 1.2 m) while standing
    thi = np.rint(np.mod(th, 2 * math.pi) / (2 * math.pi) * NLOOK).astype(int) % NLOOK
    TH = np.arange(NLOOK) * 2 * math.pi / NLOOK
    OUT = np.array([F.outer(TH, t) for t in T])
    near = np.flatnonzero(r < 95)
    for c0 in range(0, len(near), 8000):
        i = near[c0:c0 + 8000]
        free[:, i] &= ~(OUT[:, thi[i]] + 1.35 >= r[i])
    rows = (T >= T_POLE_IN - 0.1) & (T < T_POLE_OUT + 0.6)
    free[np.ix_(rows, _ellm(x, y, P.MATAF_OTT['rx'] + POLE_OFF + 1.2, P.MATAF_OTT['ry'] + POLE_OFF + 1.2) <= 1.0)] = False
    EDGE = OUT.copy()
    EDGE[rows] = np.maximum(EDGE[rows], _ell_r(TH, P.MATAF_OTT['rx'] + POLE_OFF + 1.2, P.MATAF_OTT['ry'] + POLE_OFF + 1.2)[None, :])
    for poly, a, b in fp.values():
        m = _inpoly(x, y, poly) | (_segdist(x, y, poly) < CLR_BLDG + 0.2)
        free[np.ix_((T >= a - 0.1) & (T < b + H_DOUT + 0.05), m)] = False
    for ln in walk_lanes:
        (ax, ay), (bx, by), t0, t1 = ln[:4]
        i = np.flatnonzero((x > min(ax, bx) - 1.4) & (x < max(ax, bx) + 1.4) & (y > min(ay, by) - 1.4) & (y < max(ay, by) + 1.4))
        if not len(i):
            continue
        i = i[_segdist(x[i], y[i], [(ax, ay), (bx, by)], closed=False) < 1.3]
        free[np.ix_((T >= t0 - 0.2) & (T < t1 + 0.2), i)] = False
    # lifetime window = consecutive free range
    z0 = np.zeros((1, N), np.int8)
    d = np.diff(free.astype(np.int8), axis=0, prepend=z0, append=z0)
    st, si = np.nonzero(d == 1); en, ei = np.nonzero(d == -1)
    o = np.lexsort((st, si)); st, si = st[o], si[o]
    o = np.lexsort((en, ei)); en = en[o]
    a = T[st]; dd = np.where(en >= nT, 999.0, T[np.minimum(en, nT) - 1] + 0.25 * DT_MASK)
    k = (dd - a) >= 1.6
    si, a, dd = si[k], a[k], dd[k]
    z = np.where(band[si] & (a >= T_REB1 - 1e-6) & (a < T_COL_OUT), PORT_Z, 0.0)
    return dict(x=x[si], y=y[si], z=z, a=a, d=dd, r=r[si], thi=thi[si], EDGE=EDGE, T=T)


def pelataran(rng, F, fp, over, lensa, rects=()):
    tgt = target('courtyard')

    # --- sa'i: straight one-way lanes in the Mas'a, from s 52 (40 m wide from s 66)
    ms = plan.MASA
    lanes = []
    for dx, t0 in [(2.0, 52), (4.5, 52), (7.0, 52), (-2.0, 52), (-4.5, 52), (-7.0, 52),
                   (10.0, 66), (13.0, 66), (16.0, 66), (-10.0, 66), (-13.0, 66), (-16.0, 66)]:
        ya, yb = (ms['y_safa'] + 3, ms['y_marwah'] - 3) if dx > 0 else (ms['y_marwah'] - 3, ms['y_safa'] + 3)
        lanes.append(((ms['x'] + dx, ya), (ms['x'] + dx, yb), t0 + rng.uniform(0, 1.0), 999.0, rng.uniform(1.0, 1.3)))
    sai = _lane_slots(lanes, rng, spacing=1.6)
    tt = np.arange(NF) / FPS
    t_sai = np.where(tt < 52, 0, np.rint(tgt * 0.08 * np.clip((tt - 52) / 2.0, 0, 1))).astype(int)

    # --- walkers: before s 26 the radial PATHS routes (two opposing lanes), s 26-55 from the 19 gates, plaza: grid
    lanes = []
    for t0, t1, reg in early_epochs():
        t1c = min(t1, T_GATE_A); cuts = [t0]
        while cuts[-1] < t1c - 1e-6:          # lanes are renewed each time the tawaf edge advances by 3 m
            ta = tn = cuts[-1]
            while tn < t1c and _tab(R_TAWAF, tn) - _tab(R_TAWAF, ta) < 3.0:
                tn += 0.25
            cuts.append(min(tn, t1c))
        for ca, cb in zip(cuts[:-1], cuts[1:]):
            for bdeg in PATHS:
                th = math.radians(90 - bdeg); c, s = math.cos(th), math.sin(th)
                ra = float(np.max(F.outer(np.full(9, th), np.linspace(ca, cb, 9)))) + 1.6
                rr = np.arange(ra, 260, 0.25)
                ok = reg(rr * c, rr * s)
                if not ok[0]:
                    continue
                rb = rr[np.argmin(ok)] - 1.0 if not ok.all() else rr[-1]
                if rb - ra < 4.0:
                    continue
                nx, ny = -s, c
                tend = cb - rng.uniform(0, 0.6)
                for o, (r0, r1) in ((0.45, (rb, ra)), (-0.45, (ra, rb))):
                    lanes.append(((r0 * c + o * nx, r0 * s + o * ny), (r1 * c + o * nx, r1 * s + o * ny),
                                  ca - 0.7 if ca > t0 else ca, tend, rng.uniform(0.5, 0.85)))
    lanes += gate_lanes(rng, F, fp)
    court_lanes = list(lanes)
    for rid, t0, axis in ((9331006, plan.FAHD['t0'] + 2.0, 'u'), (9331009, plan.NORTH_EXP['t0'] + 3.0, 'v')):
        mp = _mp(rid)
        s_ = np.arange(-700, 700, 0.5)
        for k in range(-80, 80):
            c0 = 9.0 * k + 4.5
            uu, vv = (s_, np.full_like(s_, c0)) if axis == 'u' else (np.full_like(s_, c0), s_)
            xs, ys = plan.to_world(uu, vv)
            ins = _in_mp(xs, ys, mp)
            if not ins.any():
                continue
            edges = np.flatnonzero(np.diff(np.concatenate([[0], ins.astype(int), [0]])))
            for i0, i1 in zip(edges[::2], edges[1::2]):
                if (i1 - i0) * 0.5 < 12:
                    continue
                for o, rev in ((0.45, False), (-0.45, True)):
                    a_ = (uu[i0] + 0.5, vv[i0] + o) if axis == 'u' else (uu[i0] + o, vv[i0] + 0.5)
                    b_ = (uu[i1 - 1] - 0.5, vv[i1 - 1] + o) if axis == 'u' else (uu[i1 - 1] + o, vv[i1 - 1] - 0.5)
                    pa, pb = plan.to_world(*a_), plan.to_world(*b_)
                    if rev: pa, pb = pb, pa
                    lanes.append((pa, pb, t0 + rng.uniform(0, 1.5), 999.0, rng.uniform(0.7, 1.1)))
    walk = _lane_slots(lanes, rng, spacing=1.5)
    # --- standing: courtyard/portico (time mask, see _court_cands) + plaza (world grid, avoiding plaza lanes)
    cc = _court_cands(rng, F, fp, court_lanes)
    pts = []
    for rid, (x0, x1, y0, y1) in ((9331006, (-540, 64, -390, 178)), (9331009, (-476, 26, 130, 550))):
        gx, gy = np.meshgrid(np.arange(x0, x1, 1.6), np.arange(y0, y1, 1.6))
        gx = gx.ravel() + rng.uniform(-0.3, 0.3, gx.size); gy = gy.ravel() + rng.uniform(-0.3, 0.3, gy.size)
        m = _in_mp(gx, gy, _mp(rid))
        pts.append(np.stack([gx[m], gy[m]], 1))
    pts = np.concatenate(pts); x, y = pts[:, 0], pts[:, 1]
    ul, vl = plan.to_local(x, y)
    keep = ~((ul > -122.4) & (ul < 97.6) & (vl > -84.0) & (vl < 102.6))      # the courtyard grid already covers this area
    lane_d = lambda c: np.abs((c - 4.5) - 9.0 * np.round((c - 4.5) / 9.0))
    keep &= ~(_in_mp(x, y, _mp(9331006)) & (lane_d(vl) < 1.3)) & ~(_in_mp(x, y, _mp(9331009)) & (lane_d(ul) < 1.3))
    x, y = x[keep], y[keep]
    E = [(0.0, plan.FAHD['t0'] + 2.0, lambda x, y: np.zeros(np.shape(x), bool)),
         (plan.FAHD['t0'] + 2.0, plan.NORTH_EXP['t0'] + 3.0, lambda x, y: _in_mp(x, y, _mp(9331006))),
         (plan.NORTH_EXP['t0'] + 3.0, 80.5, lambda x, y: _in_mp(x, y, _mp(9331006)) | _in_mp(x, y, _mp(9331009)))]
    pa_, pd_ = _window(np.array([reg(x, y) for _, _, reg in E]), E)
    m = np.isfinite(pa_)
    x, y, pa_, pd_ = x[m], y[m], pa_[m], pd_[m]
    npl = len(x)
    sx = np.concatenate([cc['x'], x]); sy = np.concatenate([cc['y'], y])
    sz = np.concatenate([cc['z'], terrain.height(x, y) if npl else np.zeros(0)])
    sa = np.concatenate([cc['a'], pa_]); sd = np.concatenate([cc['d'], pd_])
    sr = np.concatenate([cc['r'], np.hypot(x, y)])
    sthi = np.concatenate([cc['thi'], np.zeros(npl, int)])
    plaza = np.concatenate([np.zeros(len(cc['x']), bool), np.ones(npl, bool)])
    stat = dict(n=len(sx), P=np.stack([sx, sy, sz], 1), fa=_to_k(sa), fd=_to_k(sd))
    EDGE, nT = cc['EDGE'], len(cc['T'])

    # --- simulation: sa'i -> walkers (22%) -> standing (the rest + 'menunggu' [waiting] from the tawaf). Sa'i and walkers only take
    # increases in the count, so the standing group never needs to be reduced.
    grow = np.maximum(np.diff(np.concatenate([[0], tgt])), 0); grow[0] = tgt[0]
    def siap(grp, mk):                         # lens clear zone -> clothing era -> die while far
        sel, fa, fd = lensa.jaga(mk(grp), grp['fa'], grp['fd'], di_rumah(rects, mk(grp)))
        sel, fa, fd, zm = pisah_zaman(sel, fa, fd, rng)
        g2 = {k: (v[sel] if isinstance(v, np.ndarray) else v) for k, v in grp.items()}
        g2.update(n=len(sel), fa=fa, fd=fd, zaman=zm, sel=sel); g2['fd'] = lensa.akhir(mk(g2), fa, fd)
        grp.clear(); grp.update(g2)
    siap(sai, xyz_lajur); siap(walk, xyz_lajur); siap(stat, lambda g: xyz_diam(g['P']))
    sr, sthi, plaza = sr[stat['sel']], sthi[stat['sel']], plaza[stat['sel']]
    xs = xyz_diam(stat['P'])
    b_sai = greedy(sai['fa'], sai['fd'], t_sai, lambda k, i: np.ones(len(i)), rng, cap=grow, exclude=lensa.lahir(xyz_lajur(sai)))
    al_sai = _alive_counts(b_sai)
    t_walk = np.rint((tgt - al_sai) * 0.22).astype(int)
    cap_w = np.maximum(grow - np.maximum(np.diff(np.concatenate([[0], al_sai])), 0), 0); cap_w[0] = t_walk[0]
    b_walk = greedy(walk['fa'], walk['fd'], t_walk, lambda k, i: np.ones(len(i)), rng, cap=cap_w,
                    exclude=lensa.lahir(xyz_lajur(walk)))
    al_walk = _alive_counts(b_walk)

    def w_stat(k, idx):
        ti = min(int(round(k / FPS / DT_MASK)), nT - 1)
        edge = EDGE[ti, sthi[idx]]
        w = 1.0 + 3.0 * np.exp(-np.maximum(sr[idx] - edge, 0) / 5.0)
        return np.where(plaza[idx], 0.35, w)

    def k_stat(k, idx):           # the 'menunggu' [waiting] group shrinks (tawaf rings return): random, more often near the tawaf edge
        ti = min(int(round(k / FPS / DT_MASK)), nT - 1)
        w = np.where(plaza[idx], 1e-6, np.exp(-np.maximum(sr[idx] - EDGE[ti, sthi[idx]], 0) / 20.0))
        return np.log(rng.random(len(idx))) / w

    b_stat = greedy(stat['fa'], stat['fd'], tgt - al_sai - al_walk + over, w_stat, rng,
                    exclude=lensa.lahir(xs), kill=lensa.mati(xs, k_stat))
    out = []
    for grp, b in ((sai, b_sai), (walk, b_walk), (stat, b_stat)):
        born, kb, kd, short = b
        s = np.flatnonzero(born); tb, td = _times(kb[s], kd[s]); n = len(s)
        P = grp['P'][s].copy()
        if 'off' in grp:
            off = grp['off'][s]; fq = grp['fq'][s]; ph = grp['ph'][s]; fw = grp['fw'][s]
            yaw = np.arctan2(off[:, 1], off[:, 0]); bob = np.full(n, 0.02)
        else:
            off = np.zeros((n, 3)); fq = np.zeros(n); ph = np.full(n, 0.5); fw = np.full(n, 1e-3)
            yaw = np.arctan2(-P[:, 1], -P[:, 0]) + rng.normal(0, 0.45, n); bob = np.zeros(n)
        hs, ws = _body_attrs(n, rng)
        out.append(dict(n=n, short=short, mode=np.ones(n), r=np.zeros(n), a0=np.zeros(n), om_d=np.zeros(n), om_f=np.zeros(n),
                        tb=tb, td=td, hs=hs, ws=ws, zaman=grp['zaman'][s], cloth=cloth_for('pelataran', grp['zaman'][s], rng), P=P, off=off, fq=fq, ph=ph, fw=fw,
                        yaw=yaw, bob=bob))
    res = {k: np.concatenate([o[k] for o in out]) for k in out[0] if k not in ('n', 'short')}
    res['n'] = sum(o['n'] for o in out); res['short'] = [o['short'] for o in out]
    res['parts'] = [o['n'] for o in out]
    return res



# ---------------------------------------------------------------- galleries

def galeri(rng, lensa):
    """Pilgrims on the upper floors, from the geometry of greybox.saudi (0.25-degree polar table Polar.val):
        - first Saudi gallery: roof (z H1) between the inner and outer parapets, portico floor (z LV1) between the
          piers; the parts demolished at s 66 (north/south inner bands, 40 m front band of the Mas'a) live until 66.0;
          the west wing of the Mas'a at the Marwah end (roof z H1),
        - King Fahd wing: roof z H1, raised roof z 25 (OSM 967545523) outside the domes, not the escalator buildings,
        - Saudi Riwaq (once grown, from about s 68.8): roof z 26 and two portico floors (z 10.4 / 19.6) between the piers,
        - north building (OSM r1472531 rings 2/3): roofs z 35.5 / 42 (outside pavilions and pyramids), outer building z 30.
    Not inside gate blocks (saudi.gate_polys) or near minarets. Sitting/standing facing the Ka'bah."""
    P = SA.polar()
    TH = SA.LO + 0.25 * np.arange(4 * 360 + 1)
    V = [P.val(float(t)) for t in TH]
    tab = {k: np.array([v[k] for v in V], float) for k in ('g', 'o1', 'o3', 'e', 'ld', 'osm', 'cut')}
    tab['ok'] = np.array([v['ok'] for v in V])
    for k in ('ri', 'rw'):
        tab[k] = np.array([v['off'][k] for v in V], float)
    tab['ro'] = np.minimum(tab['e'], tab['o3'])
    tab['kf'] = np.array([P.in_kf(float(t)) for t in TH])
    uu, vv = np.meshgrid(np.arange(-300, 200, 1.1), np.arange(-260, 420, 1.1))
    uu = uu.ravel() + rng.uniform(-0.1, 0.1, uu.size); vv = vv.ravel() + rng.uniform(-0.1, 0.1, vv.size)
    x, y = plan.to_world(uu, vv)
    C = SA.C; rC = np.hypot(x - C[0], y - C[1])
    ang = np.mod(np.degrees(np.arctan2(y - C[1], x - C[0])) - SA.LO, 360.0) + SA.LO
    ki = np.clip(np.rint((ang - SA.LO) / 0.25).astype(int), 0, len(TH) - 1)
    T = {k: a[ki] for k, a in tab.items()}
    seg = np.zeros(len(x), int)
    for j, (_, a, b) in enumerate(SA.SEGS1):
        seg[(ang >= a) & (ang < b)] = j
    t_seg = SA.T_SEG1 + SA.DT_SEG1 * seg + SA.DUR_SEG1 + 0.2
    t_gone = SA.T_OTT_OUT0 - 0.05
    s2 = np.where(T['o3'] < T['o1'] - 0.05, T['o3'], np.inf)
    keep1 = (rC >= T['e']) & (rC <= s2)
    bad = np.zeros(len(x), bool)
    for poly in SA.gate_polys():
        bad |= _inpoly(x, y, poly) | (_segdist(x, y, poly) < 0.5)
    for mx, my in SA.minaret_points():
        bad |= np.hypot(x - mx, y - my) < 6.0
    pier = np.full(len(x), np.inf)
    for px, py, *_ in SA._piers(1.4, SA.H1 - 1.0):
        pier = np.minimum(pier, np.hypot(x - px, y - py))
    groups = []                                    # (mask, z, t0, t1)
    roof1 = T['ok'] & (rC >= T['g'] + 1.3) & (rC <= T['o1'] - 1.5)
    groups.append((roof1, SA.H1, t_seg, np.where(keep1, 999.0, t_gone)))
    log1 = T['ok'] & (T['ld'] >= 2.0) & (rC >= T['g'] + 0.6) & (rC <= T['g'] + T['ld'] - 0.5) & (pier > 1.3)
    groups.append((log1, SA.LV1[1], t_seg, np.where(keep1, 999.0, t_gone)))
    anx = _inpoly(x, y, SA._annex()) & (_segdist(x, y, SA._annex()) > 1.2) & ~roof1
    groups.append((anx, SA.H1, SA.T_SEG1 + SA.DT_SEG1 * (len(SA.SEGS1) - 1) + SA.DUR_SEG1 + 0.2,
                   np.where(x < SA.X_MASA3, 999.0, t_gone)))
    # Fahd wing
    kroof = osm.way_xy(SA.KF_ROOF)
    fahd = T['kf'] & (rC >= T['cut'] + 1.0) & (rC <= T['osm'] - 1.5)
    for wid in SA.ESCALATORS:
        fahd &= ~(_inpoly(x, y, osm.way_xy(wid)) | (_segdist(x, y, osm.way_xy(wid)) < 0.6))
    in_kr = _inpoly(x, y, kroof) & (_segdist(x, y, kroof) > 1.0)
    for wid in SA.KF_DOMES:
        xy = osm.way_xy(wid); cx, cy = _centroid(xy)
        rd = 0.5 * max(max(p[0] for p in xy) - min(p[0] for p in xy), max(p[1] for p in xy) - min(p[1] for p in xy))
        fahd &= np.hypot(x - cx, y - cy) > rd + 0.8
    t_f = plan.FAHD['t1'] - 0.3
    groups.append((fahd & in_kr, 25.0, t_f, 999.0))                                           # raised roof
    groups.append((fahd & ~_inpoly(x, y, kroof) & (_segdist(x, y, kroof) > 0.6), SA.H1, t_f, 999.0))
    # Saudi Riwaq
    t_rw = SA.T_RIWAQ + 0.04 * seg + 1.2 + 0.4
    rw_ok = (T['ro'] - T['ri']) > 4.0
    pier_r = np.full(len(x), np.inf)
    for _, a, b in SA.SEGS1:
        for px, py, _, _ in SA._along(P, a, b, lambda v: v['off']['rp'], SA.PITCH):
            pier_r = np.minimum(pier_r, np.hypot(x - px, y - py))
    groups.append((rw_ok & (rC >= T['ri'] + 1.2) & (rC <= T['ro'] - 1.2), SA.H_RIWAQ, t_rw, 999.0))
    lg = rw_ok & (rC >= T['ri'] + 0.5) & (rC <= T['rw'] - 0.4) & (pier_r > 1.4)
    groups.append((lg, 10.4, t_rw, 999.0))
    groups.append((lg, 19.6, t_rw, 999.0))
    # north building
    rings = osm.multipolygon_outers('1472531')
    nroof = osm.way_xy(SA.N_ROOF)
    r2 = _inpoly(x, y, rings[1]) & (_segdist(x, y, rings[1]) > 1.5)
    r3 = _inpoly(x, y, rings[2]) & (_segdist(x, y, rings[2]) > 1.5)
    top = _inpoly(x, y, nroof) & (_segdist(x, y, nroof) > 1.2)
    for wid in SA.N_PAVILIONS + SA.N_PYRAMIDS + [w for w, _, _ in SA.N_CENTRE]:
        xy = osm.way_xy(wid); top &= ~(_inpoly(x, y, xy) | (_segdist(x, y, xy) < 0.8))
    t_n = SA.T3_LAST + 1.2
    groups.append((r2 & top, 42.0, t_n, 999.0))
    groups.append((r2 & ~_inpoly(x, y, nroof) & (_segdist(x, y, nroof) > 1.0), SA.H_N2, t_n, 999.0))
    groups.append((r3, SA.H_N3, t_n, 999.0))
    X, Y, Z, A, D = [], [], [], [], []
    for m, z, a, d in groups:
        m = m & ~bad
        X.append(x[m]); Y.append(y[m]); Z.append(np.full(m.sum(), float(z)))
        A.append(np.broadcast_to(a, x.shape)[m]); D.append(np.broadcast_to(d, x.shape)[m])
    x, y, z, a, d = (np.concatenate(q) for q in (X, Y, Z, A, D))
    # the camera passes low over the upper floors (s 57-64): nobody < R_JAGA_ATAS from the lens while they are already standing
    jauh = np.ones(len(x), bool)
    for k in range(int(56 * FPS), int(66 * FPS), 6):
        jauh &= (lensa.p[k][0] - x) ** 2 + (lensa.p[k][1] - y) ** 2 + (lensa.p[k][2] - z - 0.9) ** 2 > np.where(a * FPS <= k + FPS, R_JAGA_ATAS, 0.0) ** 2
    # objects on the roofs (skylights, AC units, water tanks) from detail.saudi if the scene uses that module
    for hx, hy, hr, hz, h0, h1 in getattr(sys.modules.get('detail.saudi'), 'HALANGAN', ()):
        jauh &= ~((np.abs(z - hz) < 1.5) & ((x - hx) ** 2 + (y - hy) ** 2 < (hr + 0.45) ** 2) & (a < h1) & (d > h0))
    x, y, z, a, d = (q[jauh] for q in (x, y, z, a, d))
    rr = np.hypot(x, y)
    fa = _to_k(a); xg = xyz_diam(np.stack([x, y, z], 1)); fd = lensa.akhir(xg, fa, _to_k(d))       # all are born after the last era boundary
    born, kb, kd, short = greedy(fa, fd, target('gallery'), lambda k, i: 1.0 + 2.0 * np.exp(-np.maximum(rr[i] - 70.0, 0) / 30.0), rng,
                                 exclude=lensa.lahir(xg))
    s = np.flatnonzero(born); n = len(s); tb, td = _times(kb[s], kd[s]); hs, ws = _body_attrs(n, rng)
    Pp = np.stack([x[s], y[s], z[s]], 1)
    return dict(n=n, short=short, mode=np.ones(n), r=np.zeros(n), a0=np.zeros(n), om_d=np.zeros(n), om_f=np.zeros(n),
                tb=tb, td=td, hs=hs, ws=ws, zaman=np.full(n, 4), cloth=cloth_for('galeri', np.full(n, 4), rng), P=Pp, off=np.zeros((n, 3)), fq=np.zeros(n),
                ph=np.full(n, 0.5), fw=np.full(n, 1e-3), yaw=np.arctan2(-Pp[:, 1], -Pp[:, 0]) + rng.normal(0, 0.2, n), bob=np.zeros(n))



# ---------------------------------------------------------------- Blender: bodies, tables, node group

ATTR_TEMBUS = 'tembus'


def _punya_alfa(nt):
    """A material that already uses transparency (Transparent BSDF, Principled alpha < 1 or linked)."""
    for n in nt.nodes:
        if n.bl_idname == 'ShaderNodeBsdfTransparent':
            return True
        a = n.inputs.get('Alpha') if n.bl_idname == 'ShaderNodeBsdfPrincipled' else None
        if a is not None and (a.is_linked or a.default_value < 1.0):
            return True
    return False


def bahan_pudar(m):
    """Insert fading into a figure material (once; marked m['crowd_pudar']): Mix Shader (original shader, Transparent BSDF)
    with the instancer attribute ATTR_TEMBUS as factor. No attribute = 0 = opaque, so other objects using this material
    are unchanged. Shadow rays take a cheap branch (plain Diffuse versus Transparent with the same factor), so
    shadows fade too without evaluating the material textures at every shadow point (skipped if the material already has alpha)."""
    if m is None or m.get('crowd_pudar') or m.node_tree is None:
        return m
    nt = m.node_tree; N, L = nt.nodes, nt.links
    outs = [n for n in N if n.bl_idname == 'ShaderNodeOutputMaterial' and n.target in ('ALL', 'CYCLES')]
    out = next((n for n in outs if n.is_active_output), outs[0] if outs else None)
    if out is None or not out.inputs['Surface'].is_linked:
        return m
    src = out.inputs['Surface'].links[0].from_socket
    alfa = _punya_alfa(nt)
    att = N.new('ShaderNodeAttribute'); att.attribute_type = 'INSTANCER'; att.attribute_name = ATTR_TEMBUS
    att.label = 'pudar jamaah'

    def mix(fac, a, b):
        mx = N.new('ShaderNodeMixShader'); L.new(fac, mx.inputs[0]); L.new(a, mx.inputs[1]); L.new(b, mx.inputs[2])
        return mx.outputs[0]
    def mth(op, a, b):
        mt = N.new('ShaderNodeMath'); mt.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                mt.inputs[i].default_value = v
            else:
                L.new(v, mt.inputs[i])
        return mt.outputs[0]
    # pass-through limit: a row of stacked fading figures exceeds the Cycles transparent-bounce limit -> black pixels.
    # Pass through only while Transparent Depth < BATAS_TEMBUS - 1, or exactly BATAS_TEMBUS - 1 on a back face (ray
    # leaving the body); after that the next front face is rendered opaque (a fading figure behind the row looks solid).
    lp = N.new('ShaderNodeLightPath'); geo = N.new('ShaderNodeNewGeometry')
    td_ = lp.outputs['Transparent Depth']
    lolos = mth('MAXIMUM', mth('LESS_THAN', td_, BATAS_TEMBUS - 1.5),
                mth('MULTIPLY', geo.outputs['Backfacing'], mth('LESS_THAN', td_, BATAS_TEMBUS - 0.5)))
    fac = mth('MULTIPLY', att.outputs['Fac'], lolos)
    res = mix(fac, src, N.new('ShaderNodeBsdfTransparent').outputs[0])
    if not alfa:
        dif = N.new('ShaderNodeBsdfDiffuse'); dif.inputs['Color'].default_value = (0.5, 0.5, 0.5, 1.0)
        bay = mix(fac, dif.outputs[0], N.new('ShaderNodeBsdfTransparent').outputs[0])
        res = mix(lp.outputs['Is Shadow Ray'], res, bay)
    L.new(res, out.inputs['Surface'])
    m['crowd_pudar'] = 1
    return m


def _body(name, mat, coll):
    """Plain elliptical capsule: 0.45 m wide (local Y axis), 0.30 m deep (X = facing direction), 1.70 m tall. No head."""
    prof = [(0.0, 0.90), (0.12, 1.0), (1.30, 1.0), (1.44, 0.94), (1.56, 0.80), (1.64, 0.56), (1.69, 0.25)]
    seg = 8
    bm = bmesh.new(); rings = []
    for z, s in prof:
        rings.append([bm.verts.new((BODY_D / 2 * s * math.cos(2 * math.pi * i / seg), BODY_W / 2 * s * math.sin(2 * math.pi * i / seg), z))
                      for i in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bm.faces.new(list(reversed(rings[0])))
    top = bm.verts.new((0, 0, BODY_H))
    for i in range(seg):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % seg], top))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    ob.hide_render = True; ob.hide_viewport = True
    return ob


def _lookup(B, coll):
    me = bpy.data.meshes.new('crowd_batas')
    co = np.stack([B, np.arange(len(B)) * 0.01, np.zeros(len(B))], 1).astype(np.float32)
    me.vertices.add(len(B)); me.vertices.foreach_set('co', co.ravel())
    ob = bpy.data.objects.new('crowd_batas', me); coll.objects.link(ob)
    ob.hide_render = True; ob.hide_viewport = True
    return ob


class _G:
    def __init__(s, ng):
        s.N, s.L = ng.nodes, ng.links

    def node(s, typ, **kw):
        n = s.N.new(typ)
        for k, v in kw.items(): setattr(n, k, v)
        return n

    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.L.new(v, sock)
        else: sock.default_value = v

    def m(s, op, a, b=None, c=None):
        n = s.node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None: s.put(n.inputs[i], v)
        return n.outputs[0]

    def v(s, op, a, b=None, sc=None):
        n = s.node('ShaderNodeVectorMath', operation=op)
        s.put(n.inputs[0], a)
        if b is not None: s.put(n.inputs[1], b)
        if sc is not None: s.put(n.inputs[3], sc)
        return n.outputs[1] if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT') else n.outputs[0]

    def attr(s, name, typ='FLOAT'):
        n = s.node('GeometryNodeInputNamedAttribute', data_type=typ); n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def xyz(s, x, y, z):
        n = s.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)): s.put(n.inputs[i], v)
        return n.outputs[0]

    def sep(s, vec):
        n = s.node('ShaderNodeSeparateXYZ'); s.put(n.inputs[0], vec); return n.outputs

    def c01(s, a):
        return s.m('MINIMUM', s.m('MAXIMUM', a, 0.0), 1.0)


INPUTS = [('Lookup', 'NodeSocketObject', None), ('Camera', 'NodeSocketObject', None),
          ('Body White', 'NodeSocketObject', None), ('Body Mixed', 'NodeSocketObject', None), ('Body Dark', 'NodeSocketObject', None),
          ('r_in', 'NodeSocketFloat', R_IN), ('W', 'NodeSocketFloat', W_FALL), ('N', 'NodeSocketFloat', float(NLOOK)),
          ('T dense', 'NodeSocketFloat', 0.0), ('T free', 'NodeSocketFloat', 0.0),
          ('Obstacle 1', 'NodeSocketVector', None), ('Radius 1', 'NodeSocketFloat', 0.0), ('Split 1', 'NodeSocketFloat', 0.0),
          ('Obstacle 2', 'NodeSocketVector', None), ('Radius 2', 'NodeSocketFloat', 0.0), ('Split 2', 'NodeSocketFloat', 0.0),
          ('Camera radius', 'NodeSocketFloat', 0.0)]


def node_group(rects=()):
    """rects: hide_rects() - low points (z < 3 m) inside a courtyard building footprint (+ HIDE_M) are deleted while
    the building stands (safety net: wheeled stair and minbar in the Ottoman tawaf rings)."""
    ng = bpy.data.node_groups.get('crowd_gn')
    if ng:
        return ng
    ng = bpy.data.node_groups.new('crowd_gn', 'GeometryNodeTree')
    it = ng.interface
    it.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for nm, typ, dv in INPUTS:
        sk = it.new_socket(nm, in_out='INPUT', socket_type=typ)
        if dv is not None: sk.default_value = dv
    it.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    g = _G(ng); gi = g.node('NodeGroupInput'); go = g.node('NodeGroupOutput'); IN = gi.outputs
    TAU = 2 * math.pi
    t = g.m('DIVIDE', g.m('SUBTRACT', g.node('GeometryNodeInputSceneTime').outputs['Frame'], 1.0), float(FPS))
    tb, td = g.attr('tb'), g.attr('td')
    alive = g.m('MULTIPLY', g.m('LESS_THAN', tb, t), g.m('LESS_THAN', t, td))
    dele = g.node('GeometryNodeDeleteGeometry', domain='POINT')
    g.put(dele.inputs['Geometry'], IN['Geometry'])
    mode = g.attr('mode')
    # --- tawaf: rotation + Hijr/Ka'bah boundary (table B) + radial detours around obstacles and camera
    theta = g.m('MULTIPLY_ADD', g.attr('om_d'), IN['T dense'], g.m('MULTIPLY_ADD', g.attr('om_f'), IN['T free'], g.attr('a0')))
    fi = g.m('MULTIPLY', g.m('FRACT', g.m('DIVIDE', theta, TAU)), IN['N'])
    i0 = g.m('FLOOR', fi); i1 = g.m('ADD', i0, 1.0); fr = g.m('SUBTRACT', fi, i0)
    oi = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.put(oi.inputs['Object'], IN['Lookup'])
    px = g.sep(g.node('GeometryNodeInputPosition').outputs[0])[0]
    Bv = []
    for idx in (i0, i1):
        si = g.node('GeometryNodeSampleIndex', data_type='FLOAT', domain='POINT', clamp=True)
        g.put(si.inputs['Geometry'], oi.outputs['Geometry']); g.put(si.inputs['Value'], px); g.put(si.inputs['Index'], idx)
        Bv.append(si.outputs[0])
    B = g.m('MULTIPLY_ADD', g.m('SUBTRACT', Bv[1], Bv[0]), fr, Bv[0])
    r = g.attr('r')

    def reff(x):          # true radius of nominal ring x after the Hijr/Ka'bah push (= Field.r_eff)
        kk = g.m('MAXIMUM', g.m('SUBTRACT', 1.0, g.m('DIVIDE', g.m('SUBTRACT', x, IN['r_in']), IN['W'])), 0.0)
        return g.m('MULTIPLY_ADD', g.m('SUBTRACT', B, IN['r_in']), kk, x)

    def radial(c, R, split, r_cur, r_nom, S_in):      # = radial_map()
        cx, cy, _ = g.sep(c)
        rc = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', cx, cx), g.m('MULTIPLY', cy, cy)))
        d = g.m('SUBTRACT', theta, g.m('ARCTAN2', cy, cx))
        cs, sn = g.m('COSINE', d), g.m('SINE', d)
        u = g.m('DIVIDE', g.m('ABSOLUTE', g.m('MULTIPLY', rc, sn)), g.m('MULTIPLY', g.m('MAXIMUM', R, 1e-3), BUMP_W))
        on = g.m('MULTIPLY', g.m('GREATER_THAN', cs, 0.0), g.m('GREATER_THAN', R, 1e-3))
        h = g.m('MULTIPLY', g.m('MULTIPLY', R, g.m('MAXIMUM', g.m('SUBTRACT', 1.0, g.m('MULTIPLY', u, u)), 0.0)), on)
        v = g.c01(g.m('DIVIDE', g.m('SUBTRACT', u, 1.0), 0.5))
        w = g.m('MULTIPLY', g.m('SUBTRACT', 1.0, g.m('MULTIPLY', g.m('MULTIPLY', v, v), g.m('SUBTRACT', 3.0, g.m('MULTIPLY', v, 2.0)))), on)
        s_c = g.m('MULTIPLY', rc, cs)
        sb = g.m('SUBTRACT', S_in, B)
        t_in = g.m('MAXIMUM', g.m('SUBTRACT', s_c, h), g.m('MULTIPLY_ADD', sb, 0.3, B))
        inm = g.m('MULTIPLY_ADD', g.m('SUBTRACT', r_cur, B), g.m('DIVIDE', g.m('SUBTRACT', t_in, B), g.m('MAXIMUM', sb, 1e-3)), B)
        t_out = g.m('ADD', s_c, h)
        L = g.m('ADD', g.m('MAXIMUM', g.m('MULTIPLY', R, L_FAC), g.m('MULTIPLY_ADD', R, 3.0, g.m('SUBTRACT', t_out, S_in))), 1e-3)
        lin = g.m('MULTIPLY_ADD', g.m('SUBTRACT', r_cur, S_in), g.m('DIVIDE', g.m('SUBTRACT', g.m('ADD', S_in, L), t_out), L), t_out)
        beyond = g.m('GREATER_THAN', r_cur, g.m('ADD', S_in, L))
        outm = g.m('MULTIPLY_ADD', g.m('SUBTRACT', r_cur, lin), beyond, lin)
        side = g.m('GREATER_THAN', r_nom, g.m('SUBTRACT', split, 1e-4))
        phi = g.m('MULTIPLY_ADD', g.m('SUBTRACT', outm, inm), side, inm)
        return g.m('MULTIPLY_ADD', g.m('SUBTRACT', phi, r_cur), w, r_cur)

    re = reff(r)
    S1 = reff(IN['Split 1']); S2 = reff(IN['Split 2'])
    S2 = radial(IN['Obstacle 1'], IN['Radius 1'], IN['Split 1'], S2, IN['Split 2'], S1)
    re = radial(IN['Obstacle 1'], IN['Radius 1'], IN['Split 1'], re, r, S1)
    re = radial(IN['Obstacle 2'], IN['Radius 2'], IN['Split 2'], re, r, S2)
    # low camera: figures near the lens move aside inwards (off, 'Camera radius' 0: Lensa.jaga does not place people there)
    co = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.put(co.inputs['Object'], IN['Camera'])
    ccx, ccy, ccz = g.sep(co.outputs['Location'])
    rcam = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', ccx, ccx), g.m('MULTIPLY', ccy, ccy)))
    Rc = g.m('MULTIPLY', IN['Camera radius'], g.c01(g.m('SUBTRACT', 3.0, ccz)))
    Sc = reff(rcam)
    Sc = radial(IN['Obstacle 1'], IN['Radius 1'], IN['Split 1'], Sc, rcam, S1)
    Sc = radial(IN['Obstacle 2'], IN['Radius 2'], IN['Split 2'], Sc, rcam, S2)
    re = radial(co.outputs['Location'], Rc, rcam, re, r, Sc)
    p_orb = g.xyz(g.m('MULTIPLY', re, g.m('COSINE', theta)), g.m('MULTIPLY', re, g.m('SINE', theta)), 0.0)
    # --- walkers / standing: one-way lanes
    p0 = g.node('GeometryNodeInputPosition').outputs[0]
    frc = g.m('FRACT', g.m('MULTIPLY_ADD', t, g.attr('fq'), g.attr('ph')))
    p_walk = g.v('ADD', p0, g.v('SCALE', g.attr('off', 'FLOAT_VECTOR'), sc=frc))
    fwid = g.attr('fw')
    s_walk = g.m('MULTIPLY', g.c01(g.m('DIVIDE', frc, fwid)), g.c01(g.m('DIVIDE', g.m('SUBTRACT', 1.0, frc), fwid)))
    # --- fade (no scaling): in over FADE s after birth, out over FADE s before death, and at the lane ends
    grow = g.c01(g.m('DIVIDE', g.m('SUBTRACT', t, tb), FADE)); shrink = g.c01(g.m('DIVIDE', g.m('SUBTRACT', td, t), FADE))
    fl = g.m('MULTIPLY', g.m('MINIMUM', grow, shrink), s_walk)
    fade = g.m('MULTIPLY', g.m('MULTIPLY', fl, fl), g.m('MULTIPLY_ADD', fl, -2.0, 3.0))          # smoothstep
    tembus = g.m('POWER', g.m('MAXIMUM', g.m('SUBTRACT', 1.0, fade), 0.0), 1.0 / LAPIS)
    P = g.v('ADD', g.v('SCALE', p_orb, sc=g.m('SUBTRACT', 1.0, mode)), g.v('SCALE', p_walk, sc=mode))
    # --- steps: small bobbing and body sway
    hs, bob = g.attr('hs'), g.attr('bob')
    phase = g.m('MULTIPLY', hs, 137.0)
    P = g.v('ADD', P, g.xyz(0.0, 0.0, g.m('MULTIPLY', bob, g.m('ABSOLUTE', g.m('SINE', g.m('MULTIPLY_ADD', t, 11.94, phase))))))
    # --- delete: outside lifetime, fully see-through, or low points in the footprint of a standing courtyard building
    gone = g.m('MAXIMUM', g.m('LESS_THAN', alive, 0.5), g.m('LESS_THAN', fade, 1e-3))
    if rects:
        Px, Py, Pz = g.sep(P); hide = None
        for _, cx, cy, ang, hw, hd, t0, t1 in rects:
            c, s_ = math.cos(ang), math.sin(ang)
            dx, dy = g.m('SUBTRACT', Px, cx), g.m('SUBTRACT', Py, cy)
            a_ = g.m('ABSOLUTE', g.m('MULTIPLY_ADD', dx, c, g.m('MULTIPLY', dy, s_)))
            b_ = g.m('ABSOLUTE', g.m('MULTIPLY_ADD', dy, c, g.m('MULTIPLY', dx, -s_)))
            h = g.m('MULTIPLY', g.m('MULTIPLY', g.m('LESS_THAN', a_, hw + HIDE_M), g.m('LESS_THAN', b_, hd + HIDE_M)),
                    g.m('MULTIPLY', g.m('GREATER_THAN', t, t0), g.m('LESS_THAN', t, t1)))
            hide = h if hide is None else g.m('MAXIMUM', hide, h)
        gone = g.m('MAXIMUM', gone, g.m('MULTIPLY', hide, g.m('LESS_THAN', Pz, 3.0)))
    g.put(dele.inputs['Selection'], gone)
    sp = g.node('GeometryNodeSetPosition'); g.put(sp.inputs['Geometry'], dele.outputs['Geometry']); g.put(sp.inputs['Position'], P)
    yaw = g.m('ADD', g.attr('yaw'), g.m('MULTIPLY', g.m('SUBTRACT', 1.0, mode), g.m('ADD', theta, math.pi / 2)))
    roll = g.m('MULTIPLY', g.m('MULTIPLY', bob, 2.0), g.m('SINE', g.m('MULTIPLY_ADD', t, 5.97, phase)))
    rot = g.node('FunctionNodeEulerToRotation'); g.put(rot.inputs[0], g.xyz(roll, 0.0, yaw))
    wsc = g.attr('ws')
    scale = g.xyz(wsc, wsc, hs)
    # 'tembus' attribute (point -> instance): per-surface Transparent BSDF factor in the materials (bahan_pudar); absent = opaque
    st = g.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
    st.inputs['Name'].default_value = ATTR_TEMBUS
    g.put(st.inputs['Geometry'], sp.outputs['Geometry']); g.put(st.inputs['Value'], tembus)
    cloth = g.attr('cloth')
    join = g.node('GeometryNodeJoinGeometry')
    for kk, nm in enumerate(('Body White', 'Body Mixed', 'Body Dark')):
        bo = g.node('GeometryNodeObjectInfo', transform_space='ORIGINAL'); g.put(bo.inputs['Object'], IN[nm])
        iop = g.node('GeometryNodeInstanceOnPoints')
        g.put(iop.inputs['Points'], st.outputs['Geometry']); g.put(iop.inputs['Instance'], bo.outputs['Geometry'])
        g.put(iop.inputs['Selection'], g.m('COMPARE', cloth, float(kk), 0.25))
        g.put(iop.inputs['Rotation'], rot.outputs[0]); g.put(iop.inputs['Scale'], scale)
        g.L.new(iop.outputs[0], join.inputs[0])
    g.L.new(join.outputs[0], go.inputs['Geometry'])
    return ng


ATTRS = ['mode', 'r', 'a0', 'om_d', 'om_f', 'tb', 'td', 'hs', 'ws', 'cloth', 'zaman', 'fq', 'ph', 'fw', 'yaw', 'bob', 'pid']


def _cloud(name, d, coll, pid0):
    n = d['n']
    me = bpy.data.meshes.new(name)
    me.vertices.add(n); me.vertices.foreach_set('co', d['P'].astype(np.float32).ravel())
    d = dict(d); d['pid'] = pid0 + np.arange(n)
    for a in ATTRS:
        at = me.attributes.new(a, 'FLOAT', 'POINT'); at.data.foreach_set('value', np.asarray(d[a], np.float32))
    at = me.attributes.new('off', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', d['off'].astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    return ob


def _inp(mod, name):
    ident = next(i.identifier for i in mod.node_group.interface.items_tree
                 if getattr(i, 'in_out', '') == 'INPUT' and i.name == name)
    return getattr(mod.properties.inputs, ident)


def _key(sock, f, v):
    sock.value = v; sock.keyframe_insert('value', frame=f)


def _set_interp(ob, interp='LINEAR'):
    ad = ob.animation_data
    if ad and ad.action:
        for fc in era._fcurves(ad.action):
            if 'properties.inputs' in fc.data_path:
                for kp in fc.keyframe_points: kp.interpolation = interp


def build(scene):
    import time
    t0 = time.time()
    coll = geo.coll(NAME)
    rng = np.random.default_rng(SEED)
    fp = footprints(); rects = hide_rects(fp) + physika_rects()
    rm = [math.hypot(q[1], q[2]) for q in rects if q[6] < 0]
    print(f'[crowd] collapsed houses hidden from the crowd: {len(rm)}' + (f', centres {min(rm):.0f}-{max(rm):.0f} m from the Ka\'bah' if rm else ''), flush=True)
    B = boundary_table(); F = Field(B, fp)
    cam = lambda t: camera.at(t)[0]
    lensa = Lensa()
    tw = tawaf(rng, F, cam, rects, lensa)
    print(f'[crowd] tawaf ready {time.time() - t0:.1f} s', flush=True)
    pel = pelataran(rng, F, fp, tw['over'], lensa, rects)
    print(f'[crowd] open ground ready {time.time() - t0:.1f} s', flush=True)
    groups = [('crowd_tawaf', tw), ('crowd_pelataran', pel), ('crowd_galeri', galeri(rng, lensa))]
    print(f'[crowd] points chosen {time.time() - t0:.1f} s: ' + ', '.join(f"{n} {d['n']} (shortfall {d['short']})" for n, d in groups), flush=True)
    bodies = [_body('crowd_tubuh_putih', bahan_pudar(M('crowd_white')), coll),
              _body('crowd_tubuh_campuran', bahan_pudar(M('crowd_mixed')), coll),
              _body('crowd_tubuh_gelap', bahan_pudar(M('crowd_dark')), coll)]
    look = _lookup(B, coll)
    ng = node_group(rects)
    tk, wd, wf = warp_tables()
    for gi, (name, d) in enumerate(groups):
        ob = _cloud(name, d, coll, gi * 1_000_000)
        mod = ob.modifiers.new('crowd_gn', 'NODES'); mod.node_group = ng
        _inp(mod, 'Lookup').value = look; _inp(mod, 'Camera').value = scene.camera
        for nm, bo in zip(('Body White', 'Body Mixed', 'Body Dark'), bodies):
            _inp(mod, nm).value = bo
        if name == 'crowd_tawaf':
            sd, sf = _inp(mod, 'T dense'), _inp(mod, 'T free')
            for tt, a, b in zip(tk, wd, wf):
                _key(sd, era.frame(tt), float(a)); _key(sf, era.frame(tt), float(b))
            sw = _inp(mod, 'W')
            for tt, v in F.wkeys:
                _key(sw, era.frame(tt), float(v))
            for i, (_, c, keys) in enumerate(F.obs):
                _inp(mod, f'Obstacle {i + 1}').value = (c[0], c[1], 0.0)
                _inp(mod, f'Split {i + 1}').value = F.split[i]
                rk = _inp(mod, f'Radius {i + 1}')
                for tt, v in keys:
                    _key(rk, era.frame(tt), v)
            _set_interp(ob)
        t_first = float(np.min(d['tb'])) if d['n'] else 0.0
        era.span(ob, t_in=t_first if t_first > 0 else None, mode_in='pop')
        ob['jumlah_titik'] = int(d['n'])
    coll['atlas'] = 'jamaah'
    print(f'[crowd] done {time.time() - t0:.1f} s', flush=True)
