"""Shared plan per stage (BRIEF sections 2 and 5), used by many modules so they do not collide.

Mosque axes: the Abbasid and Ottoman courtyard roughly faces the cardinal directions, rotated ROT degrees counter-
clockwise from +X (from the mataf opening in OSM, min-rect 9.4°). The Ka'bah is rotated +-35° against the courtyard
(its corners point to the cardinal directions). Sizes marked C in BRIEF: starting points, may be tuned.
"""
import math

ROT = 9.4                      # degrees, the mosque's local x' axis against scene +X
MASJID_C = (-4.0, 4.0)         # centre of the Abbasid/Ottoman plan (Ka'bah almost in the middle, al-Mahdi)

def to_world(u, v, c=MASJID_C, rot=ROT):
    r = math.radians(rot); return (c[0] + u * math.cos(r) - v * math.sin(r), c[1] + u * math.sin(r) + v * math.cos(r))

def to_local(x, y, c=MASJID_C, rot=ROT):
    r = math.radians(rot); dx, dy = x - c[0], y - c[1]
    return (dx * math.cos(r) + dy * math.sin(r), -dx * math.sin(r) + dy * math.cos(r))

def rect_local(u0, u1, v0, v1):
    """Rectangle in the mosque axes (u to the east, v to the north, roughly) -> CCW world polygon."""
    return [to_world(u0, v0), to_world(u1, v0), to_world(u1, v1), to_world(u0, v1)]

def ellipse(rx, ry, n=48, c=(0.0, 0.0), rot=ROT):
    return [to_world(rx * math.cos(2 * math.pi * i / n), ry * math.sin(2 * math.pi * i / n), c, rot) for i in range(n)]

# Early forecourt and walls (imperfect circle; the early module may make it irregular)
COURT_630 = dict(rx=27, ry=25, t=0.0)          # +-2,100 m2, no wall
UMAR_638 = dict(rx=36, ry=32, t=8.5)           # +-3,600 m2, 1.5-1.8 m wall with lamps
UTSMAN_646 = dict(rx=39, ry=35, t=10.2)        # single-row wooden portico on the inner side
ZUBAIR_684 = dict(rx=43, ry=39, t=12.5)
WALID_709 = dict(rx=46, ry=42, t=20.0)         # marble columns
# ---------------------------------------------------------------------------------------------------------------
# Abbasid-Ottoman mosque, revision 20 Dec 2026 (docs/research/E_ottoman_mosque.md): long axis EAST-WEST.
# Courtyard (portico front) 160 x 108 m (Ali Bey 164 x 108; Burckhardt 219 paces), outer wall 188 x 132 m
# (Archnet 192 x 132; Burckhardt 250 x 200 paces). Position anchors:
#   - outer south-east corner at x 102.4, just west of the Mas'a lane (x 104-124); Bab Ali opens onto the Mas'a street,
#   - Bab al-Safa in the south wall falls at (25, -63), where the As-Safa gate is in OSM (26, -64),
#   - Ka'bah (local 3.3, -4.6) in the middle north-south; 3 m east of the middle east-west (Burckhardt: ±10 m
#     to the WEST; does not fit without hitting the scene's straight-line Mas'a, difference noted in the research).
# Al-Mahdi's Abbasid (784) and the Ottoman (1571-77) mosque use the same footprint; the Ottomans replaced the flat roof with domes.
COURT = dict(u0=-79.8, u1=80.2, v0=-58.6, v1=49.4)             # portico front = edge of the open courtyard
OUTER = dict(u0=-91.8, u1=96.2, v0=-70.6, v1=61.4)             # outer face of the enclosing wall
DEPTH = dict(E=16.0, W=12.0, N=12.0, S=12.0)                    # portico depth from the courtyard edge to the outer face of the wall
ROWS = dict(E=4, W=3, N=3, S=3)                                 # rows of columns (including the front row); 4 m aisle
BAY_U, BAY_V = 160.0 / 36, 108.0 / 24                           # bays along the north/south front (36) and east/west (24)
ABBASID = dict(OUTER, t_mansur=22.0, t_mahdi=24.0, t_done=26.0)  # al-Mansur 22-24 s (west and north parts), al-Mahdi complete
OTTOMAN = dict(OUTER, cu0=COURT['u0'], cu1=COURT['u1'], cv0=COURT['v0'], cv1=COURT['v1'],
               bay_u=BAY_U, bay_v=BAY_V, bay=4.45, rows_east=4, rows_other=3, depth_east=16.0, depth_other=12.0,
               t0=30.0, t1=34.0)
# The Ottoman portico (and its domes; the Ottoman minarets are already gone at 52-53 s) is demolished for the 2013 mataf expansion:
# gone at 66.0-67.2 s, before the modern mataf/riwaq ring (OSM) grows. Its footprint is wider than the inner OSM ring.
OTT_OUT = dict(t0=66.0, t1=67.2)
# Additional courtyards (ziyadah), both part of the mosque and removed in the Saudi expansion (51.6 s)
ZIYADAH = dict(u0=-20.0, u1=24.0, v0=OUTER['v1'], v1=OUTER['v1'] + 40.0, t=26.0)     # Dar al-Nadwa, north, 894; 61 columns, 16 domes
DAR_NADWA = ZIYADAH                                                                   # old name
BAB_IBRAHIM = dict(u0=OUTER['u0'] - 30.0, u1=OUTER['u0'], v0=-22.0, v1=14.0, t=26.6)  # west, 918; 15 domes; smaller
# 19 gates, 39 arches (Burckhardt: number of arches; Burton: locations). (key, wall, position, arches, additional courtyard)
#   position = v for the E/W walls, u for the N/S walls, on the outer face of the wall. Gates without door leaves.
#   Additional-courtyard gate: a wide opening in the main wall into that courtyard, its arches in that courtyard's outer wall.
GATES = [
    ('salam',      'E',  44.0, 3, None),   # near the north-east corner; pilgrims' entrance
    ('abbas',      'E',  17.0, 3, None),
    ('nabi',       'E', -13.0, 2, None),
    ('ali',        'E', -47.0, 3, None),   # near the south-east corner, opens onto the Mas'a street
    ('zayt',       'S',  80.0, 2, None),   # near the south-east corner
    ('baghlah',    'S',  52.0, 2, None),
    ('safa',       'S',  18.0, 5, None),   # almost facing the Ka'bah; = OSM As-Safa gate
    ('mujahid',    'S', -14.0, 2, None),
    ('jiyad',      'S', -38.0, 2, None),
    ('ujlan',      'S', -60.0, 2, None),
    ('umm_hani',   'S', -80.0, 2, None),   # western end
    ('wada',       'W', -54.0, 2, None),   # near the south-west corner
    ('ibrahim',    'W',  -4.0, 1, 'ibrahim'),
    ('umrah',      'W',  46.0, 1, None),   # near the north-west corner
    ('atiq',       'N', -80.0, 1, None),   # near the north-west corner
    ('basitiyah',  'N', -58.0, 1, None),
    ('qutbi',      'N', -34.0, 1, None),
    ('ziyadah',    'N',   2.0, 3, 'ziyadah'),   # almost facing the Ka'bah
    ('duraybah',   'N',  86.0, 1, None),   # eastern end of the north wall
]
GATE_ARCH_W = 4.2                       # width of one gate arch including the dividing pier (m)
COURT_DROP = dict(N=1.6, S=0.6, E=1.0, W=1.0)   # courtyard lower than the street: 8-10 steps on the north, 3-4 on the south
# 7 minarets (Burckhardt, Burton; matches the reference painting): (key, wall, position, height m); on the outer face of the wall
MINARETS_OTT = [
    ('salam',       'E',  55.0, 42.0),
    ('ali',         'E', -60.0, 42.0),
    ('qaitbay',     'E',   0.0, 30.0),   # Qaitbay madrasa, Mas'a side; small
    ('wada',        'W', -64.0, 38.0),
    ('umrah',       'W',  56.0, 38.0),
    ('ziyadah',     'N',  30.0, 44.0),
    ('sulaimaniyah', 'N', -44.0, 36.0),  # madrasa of Sultan Suleiman, near Bab al-Ziyadah
]
# Ottoman courtyard (Burckhardt ±1814). Ellipses on the mosque axes, centred on the Ka'bah (scene coordinates 0, 0):
#   marble mataf (32 gilded lamp posts at its edge), then a second pavement ±8 paces, then a pavement ±18 paces where
#   the small buildings stand, then gravel up to the portico; 7 stone causeways from the portico to the mataf, raised 0.23 m.
MATAF_OTT = dict(rx=22.0, ry=20.0, poles=32, pave2=6.0, band=13.5)
CAUSEWAYS = ['salam', 'ali', 'safa', 'wada', 'ibrahim', 'umrah', 'ziyadah']   # GATES keys that the causeways lead to
# Courtyard buildings: scene (x, y), width, depth (m), direction of the width axis as an azimuth (degrees clockwise from north;
# courtyard.py uses 90 - rot), appear, disappear. Final footprint (including small shifts): greybox.courtyard.footprints()
COURT_BLDG = dict(
    hanafi=dict(xy=(-16.8, 24.9), w=11.2, d=6.0, rot=56.3, t_in=35.5, t_out=53.5),   # largest, 2 storeys, 12 columns
    maliki=dict(xy=(-19.9, -13.4), w=4.0, d=4.0, rot=56.3, t_in=35.7, t_out=53.5),   # 4-column pavilion, pointed roof
    hanbali=dict(xy=(19.3, -23.0), w=4.0, d=4.0, rot=56.3, t_in=35.9, t_out=53.5),   # facing the Black Stone
    zamzam=dict(xy=(20.7, -3.6), w=8.0, d=8.0, rot=56.3, t_in=35.3, t_out=57.0),     # massive; the Shafi'i Maqam on top
    kubbah_1=dict(xy=(29.5, -11.0), w=6.0, d=6.0, rot=56.3, t_in=30.5, t_out=52.5),  # Kubbatain (two domed buildings)
    kubbah_2=dict(xy=(36.5, -16.5), w=6.0, d=6.0, rot=56.3, t_in=30.7, t_out=52.5),
    bab_salam_dalam=dict(xy=(22.4, 16.9), w=4.6, d=1.6, rot=-37.0, t_in=30.9, t_out=56.0),  # free-standing round arch
    mimbar=dict(xy=(7.5, 20.7), w=1.6, d=5.0, rot=56.3, t_in=31.1, t_out=57.0),     # white marble, gilded pointed finial
    tangga=dict(xy=(13.2, 11.9), w=2.4, d=6.0, rot=56.3, t_in=31.3, t_out=57.0),     # wheeled wooden stairs to the Ka'bah door
)
# Maqam Ibrahim stays at the position of OSM way 473301379 (greybox.kaaba); its Ottoman building (6 columns, iron grille, pyramidal roof)
# is made by the courtyard module, 30.5-56.0 s.

def wall_point(side, pos, off=0.0):
    """Point on the outer face of the wall (local u, v) for a position along the wall; off > 0 is outside the mosque."""
    o = OUTER
    if side == 'E': return (o['u1'] + off, pos)
    if side == 'W': return (o['u0'] - off, pos)
    if side == 'N': return (pos, o['v1'] + off)
    if side == 'S': return (pos, o['v0'] - off)
    raise ValueError(side)

def gate(key):
    for g in GATES:
        if g[0] == key: return g
    raise KeyError(key)

# First Saudi expansion 1955-1973 (52-58 s): gallery OUTSIDE the Ottoman portico, Mas'a integrated at 50-52 s
MASA = dict(x=114.0, y_safa=-65.0, y_marwah=328.0, width_1=20.0, width_3=40.0, t_join=50.0, t_wide=66.0)
SAUDI1 = dict(t0=52.0, t1=58.0)
FAHD = dict(t0=60.0, t1=63.0)
NORTH_EXP = dict(t0=66.0, t1=70.0)            # OSM r1472531 2nd and 3rd outer rings, plaza r9331009
ABRAJ = dict(t0=65.0, t1=68.0)                # Clock Tower (-66, -486), 601 m; OSM building:part
