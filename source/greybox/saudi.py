"""Grey-box Saudi expansions (BRIEF sections 2, 5, 7, 10): Mas'a, first gallery, King Fahd wing, third
expansion, night lights. Mass and silhouette only.

Schedule (film seconds, lib/plan.py):
  50-52  2-storey Mas'a 394 x 20 m along plan.MASA, grows segment by segment from Safa to Marwah.
  52-58  First Saudi gallery, 3 storeys (basement below ground, ground, first; roof 21 m) OUTSIDE the Ottoman portico:
         a polar ring from plan.OUTER + GAP (non-symmetrical rectangle, long axis east-west; the Ziyadah/Bab Ibrahim
         annexes are already gone at 51.6 s) to the outer ring of OSM r1472531 (cut at the face of the 20 m Mas'a
         and at the KF_CUT line; not built where its width < MIN_BAND, the narrow eastern gap in front of the Mas'a). The inner face is
         a 4 m pillared portico in front of a wall that is dark (day) / lit (night). 8 segments turning clockwise
         starting on the Mas'a side; 7 minarets of 89 m and the Abdulaziz, Umrah and Fath gates. Each segment has two objects:
         the permanent part (galeri1_<segment>) and the part demolished for the mataf expansion (galeri1_dalam_<segment>:
         the inner band in the north/south that falls within the OSM mataf opening + RIWAQ_MIN, and the eastern band in front of
         the 40 m Mas'a face), which sinks together with the Ottoman portico at plan.OTT_OUT (66.0-67.2 s).
  60-63  King Fahd wing (southwest, between KF_CUT and the OSM ring; 3 segments from south to north starting at 61.2 s,
         waiting for the Z_FAHD houses to be demolished), 2 minarets of 89 m, gate, 3 domes, tiered roof
         (OSM 967545523), west plaza r9331006 bay by bay after the houses in that bay are demolished (citytime).
  66-70  40 m / 4-storey Mas'a (segments from Marwah to Safa; the Safa segment waits for the Ottoman portico to go, 67.2 s),
         north building (2nd and 3rd OSM outer rings), roofs and pavilions (OSM building:part), King Abdullah Gate,
         4 minarets of 137.5 m, bridges, north plaza r9331009 bay by bay (citytime).
  67.2-68.7 The 2013 mataf expansion after the original Ottoman portico is demolished (plan.OTT_OUT): mataf opening = inner
         ring of OSM r1472531 (made star-shaped about the mosque centre: two narrow spurs removed). At its edge a one-row
         reassembled Ottoman portico (pointed arches on grey marble columns with dark rings,
         one low white pointed dome per bay of about 4.5 m, dome tops about 11.4 m; 67.2-68.5 s), then the
         Saudi Riwaq (tiered white ring, 26 m) from behind that portico to the inner face of what remains of the first
         gallery (or the face of the 40 m Mas'a): no gaps, no overlaps.
  72-78  Night: three local light materials with emission keyed 0 -> full (portico openings and warm white window bands
         about 3,000 K, roof edge lines and minaret balconies about 3,500 K), neutral white area lights above the mataf,
         floodlights on the plaza poles (OSM man_made=mast points + grid), sparse point lights above the roofs. The mosque becomes the
         brightest area in the city.

Data (c) OpenStreetMap contributors, ODbL.
"""
import math
import bpy, bmesh
from lib import era, geo, plan, citytime, osm, terrain
from lib.mats import M, PALETTE

NAME = 'saudi'
C = plan.MASJID_C
OT = plan.OTTOMAN
OUT = plan.OUTER          # outer face of the Ottoman wall (local u, v; not symmetrical)
MS = plan.MASA
INF = 1e9

GAP = 0.25                # gap from the outer face of the Ottoman wall (plan.OUTER): the Ottoman outer wall sinks at 52-53.7 s
                          # (arcades), the gallery attaches to the portico, whose outer side is open; it does not overlap OUTER
LOGGIA = 4.0              # depth of the pillared portico of the first gallery
MIN_BAND = 1.5            # the first gallery is not built where inner face - outer face < this (eastern gap in front of the Mas'a)
PITCH = OT['bay']         # pillar spacing, same as the Ottoman bay
T_OTT_OUT0, T_OTT_OUT1 = plan.OTT_OUT['t0'], plan.OTT_OUT['t1']
# mataf expansion (67.2 s): one-row Ottoman portico at the edge of the OSM opening, then the Saudi Riwaq up to the first gallery
PORT_D, PORT_FR = 4.6, 0.55          # portico depth; line of the front columns from the edge of the opening
RGAP, RIWAQ_MIN = 0.3, 12.0          # portico-riwaq gap; minimum riwaq depth (from its inner face)
PZ = dict(shaft=4.55, spring=5.2, apex=7.4, band=8.3, roof=8.8, drum=9.15)   # portico heights (m); domes up to about 11.4
BAY = 4.5
T_RIWAQ, T_PORT = T_OTT_OUT1, T_OTT_OUT1
# perpendicular distances from the edge of the mataf opening (true parallel lines, not radial offsets): Polar.val(th)['off'][key]
OFFS = dict(fr=PORT_FR, dome=PORT_D / 2, pb=PORT_D - 0.45, b0=PORT_D - 0.8, b1=PORT_D - 0.1, pd=PORT_D,
            ri=PORT_D + RGAP, rp=PORT_D + RGAP + 0.8, rw=PORT_D + RGAP + 3.0, rmin=PORT_D + RGAP + RIWAQ_MIN)
H1, PAR = 19.5, 1.5       # first gallery and Fahd wing: body, parapet (roof 21 m, OSM height=21)
LV1 = (9.3, 10.3)         # first floor slab
H_GATE = 27.5
H_MASA1, H_MASA3 = 17.5, 30.0
RIWAQ_REC, H_RIWAQ = 3.0, 26.0
H_N2, H_N3 = 35.5, 30.0   # north building (OSM roof parts 35.5-42 m), outer north building (C: no OSM height)
X_MASA1 = MS['x'] - MS['width_1'] / 2 - 0.4      # west face of the 20 m Mas'a, with a 0.4 m gap
X_MASA3 = MS['x'] - MS['width_3'] / 2          # exactly the west face of the 40 m Mas'a (riwaq and gallery attach, without a gap)
Y_SAFA = MS['y_safa'] - 2.0
NIGHT = (72.0, 78.0)
T3_LAST = plan.NORTH_EXP['t1'] - 1.6   # the last part of the third expansion starts to grow; everything is finished at about 69.6 s
E_GLOW, E_LIT, E_WIN = 0.45, 0.5, 0.2   # full emission strengths (build_animatic night exposure +3.2)
E_MATAF, E_MAST, H_MAST = 2.2e4, 6.0e3, 40.0   # night lights: W
E_ROOFLAMP, H_ROOFLAMP = 2.2e3, 30.0           # roof pole lamps: W, height above the roof

# Cut line of the King Fahd wing (C, from the OSM roof 967545523 and its three domes): south side of Bab al-Umrah ->
# west side of Bab al-Malik Abdulaziz. West of the line = Fahd wing (60-63 s), east = first gallery.
KF_CUT = [(-171.0, 9.0), (-120.0, -60.0), (-62.0, -155.0)]
GATES1 = {'abdulaziz': [(-16, -159), (-51, -152)], 'umrah': [(-156, 50), (-163, 16)], 'fath': [(15, 162), (49, 155)]}
MIN_SAFA = [(111, -100)]
GATE_FAHD = [(-207, -153), (-226, -125)]
GATE_ABDULLAH = [(-227, 294), (-184, 322)]
MIN137 = [(28, 372), (-184, 322), (-227, 294), (-354, 119)]
KF_DOMES = ['301818188', '301818189', '301818190']
KF_ROOF = '967545523'
ESCALATORS = ['301822142', '301820698']
N_ROOF = '967545704'
N_PAVILIONS = ['967545511', '967545512', '967545513', '967545514', '967545515', '967545516', '967545517',
               '967545518', '967545519', '967545520', '967545521', '967545522']
N_PYRAMIDS = ['948830305', '948830306', '948830307', '948830308']
N_CENTRE = [('556587834', 42.0, 51.0), ('967545671', 46.0, 54.5)]
BRIDGES = ['620454084', '620454089', '620454091', '620454092', '948830389', '948830390', '948830391', '948830392']

# 8 segments of the first gallery, clockwise from the Mas'a side; continuous angle in [-337.5, 22.5]
LO = -337.5
SEGS1 = [('timur', -22.5, 22.5), ('tenggara', -67.5, -22.5), ('selatan', -112.5, -67.5), ('barat_daya', -157.5, -112.5),
         ('barat', -202.5, -157.5), ('barat_laut', -247.5, -202.5), ('utara', -292.5, -247.5), ('timur_laut', -337.5, -292.5)]
T_SEG1, DT_SEG1, DUR_SEG1 = 52.0, 0.6, 1.2

# material indices on every object (order = materials()); the roof slots use the same shared materials
ST, GL, LT, MA, MO, MD, GO, DW, WN, SY, SK = range(11)     # SY brownish-yellow stone, SK dark column rings
RF, RW, RM = ST, MA, MO

# ---------------------------------------------------------------- materials

def _mat(name, base, rough, emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    lin = tuple(c ** 2.2 for c in base)
    b.inputs['Base Color'].default_value = (*lin, 1)
    b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1)
        b.inputs['Emission Strength'].default_value = 0.0
    m.diffuse_color = (*lin, 1)
    return m

def _key_ramp(sock, full, t0=NIGHT[0], t1=NIGHT[1]):
    sock.default_value = 0.0; sock.keyframe_insert('default_value', frame=era.frame(t0))
    sock.default_value = full; sock.keyframe_insert('default_value', frame=era.frame(t1))

def materials():
    """Shared materials for all surfaces + local light materials only for light sources (emission 0 in daytime)."""
    warm, warm2 = (1.0, 0.78, 0.55), (1.0, 0.84, 0.66)            # about 3,000 K and 3,500 K
    local = [  # (index, name, sRGB base colour, roughness, emission colour, full strength)
        (GL, 'saudi_cahaya_bukaan', (0.16, 0.15, 0.14), 0.9, warm, E_GLOW),      # portico openings, gate portals
        (LT, 'saudi_cahaya_tepi', PALETTE['saudi_stone'][0], 0.7, warm2, E_LIT),  # roof edge lines, minaret balconies
        (WN, 'saudi_cahaya_jendela', (0.34, 0.32, 0.29), 0.85, warm, E_WIN),     # window bands of the outer facades
    ]
    out = [M('saudi_stone'), None, None, M('marble'), M('modern'), M('modern_dark'), M('gold'), M('dome_white'), None,
           M('stone_yellow'), M('stone_dark')]
    for i, name, base, rough, emit, full in local:
        m = _mat(name, base, rough, emit=emit)
        _key_ramp(m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'], full)
        out[i] = m
    return out

# ---------------------------------------------------------------- basic geometry

def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))

def _clean(poly, tol=0.15):
    out = []
    for p in poly:
        if not out or math.dist(p, out[-1]) > tol:
            out.append((float(p[0]), float(p[1])))
    if len(out) > 2 and math.dist(out[0], out[-1]) <= tol:
        out.pop()
    return out[::-1] if _area(out) < 0 else out          # always counter-clockwise

def _inside(x, y, poly):
    return citytime._in_poly(x, y, poly)

def _ray(th, pts, closed=True, c=C):
    """Distances of all intersections of a ray from c (angle th degrees) with the polygon/polyline sides, sorted."""
    dx, dy = math.cos(math.radians(th)), math.sin(math.radians(th))
    n, out = len(pts), []
    for i in range(n if closed else n - 1):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        ex, ey = x2 - x1, y2 - y1
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        wx, wy = x1 - c[0], y1 - c[1]
        t = (wx * ey - wy * ex) / den
        s = (wx * dy - wy * dx) / den
        if t > 1e-6 and -1e-9 <= s <= 1 + 1e-9:
            out.append(t)
    return sorted(out)

def _pt(th, r, c=C):
    a = math.radians(th)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))

def _ang(x, y, c=C, lo=LO):
    a = math.degrees(math.atan2(y - c[1], x - c[0]))
    return (a - lo) % 360.0 + lo

def r_box(th, m):
    """Distance from the mosque centre to the outer face of the Ottoman wall (plan.OUTER, not symmetrical) enlarged by m metres,
    along angle th (world degrees)."""
    phi = math.radians(th - plan.ROT)
    cu, cv = math.cos(phi), math.sin(phi)
    d = INF
    if cu > 1e-9: d = min(d, (OUT['u1'] + m) / cu)
    elif cu < -1e-9: d = min(d, (OUT['u0'] - m) / cu)
    if cv > 1e-9: d = min(d, (OUT['v1'] + m) / cv)
    elif cv < -1e-9: d = min(d, (OUT['v0'] - m) / cv)
    return d

def box_corners(m):
    """Corners of plan.OUTER + m (world), counter-clockwise starting southeast."""
    u0, u1, v0, v1 = OUT['u0'] - m, OUT['u1'] + m, OUT['v0'] - m, OUT['v1'] + m
    return [plan.to_world(u1, v0), plan.to_world(u1, v1), plan.to_world(u0, v1), plan.to_world(u0, v0)]

def _star(poly, c=C):
    """Remove vertices that make the polygon (CCW) not star-shaped about c (the angle must keep increasing);
    of the two ends of a segment that goes backwards, the one farther from c is removed. Inner ring of OSM r1472531: two narrow spurs."""
    p = list(poly)
    while True:
        n = len(p); bad = None
        for i in range(n):
            a0 = math.atan2(p[i][1] - c[1], p[i][0] - c[0]); a1 = math.atan2(p[(i + 1) % n][1] - c[1], p[(i + 1) % n][0] - c[0])
            if (a1 - a0 + math.pi) % (2 * math.pi) - math.pi <= 1e-6:
                j = (i + 1) % n
                bad = i if math.dist(p[i], c) > math.dist(p[j], c) else j
                break
        if bad is None or n <= 3:
            return p
        p.pop(bad)

_MATAF = None

def mataf_ring():
    """Modern mataf opening (world, CCW): inner ring of OSM r1472531, made star-shaped about the mosque centre.
    Also used by greybox.crowd."""
    global _MATAF
    if _MATAF is None:
        _MATAF = _star(_clean(osm.multipolygon_outers('1472531', 'inner')[0]))
    return _MATAF

def _r_masa(th, xw):
    """The ray stops at the west face of the Mas'a (x = xw) if it crosses it north of the Safa end."""
    dx, dy = math.cos(math.radians(th)), math.sin(math.radians(th))
    if dx <= 1e-9:
        return 1e9
    t = (xw - C[0]) / dx
    return t if C[1] + t * dy > Y_SAFA else 1e9

class MB:
    """Geometry collector in world coordinates; build() makes one object with its origin at the base."""
    def __init__(self):
        self.V, self.F, self.MI = [], [], []

    def v(self, p):
        self.V.append(p); return len(self.V) - 1

    def f(self, idx, mi):
        self.F.append(list(idx)); self.MI.append(mi)

    def quad(self, a, b, z0, z1, mi):
        """Upright strip from a to b, normal to the right of direction a->b."""
        self.f([self.v((a[0], a[1], z0)), self.v((b[0], b[1], z0)), self.v((b[0], b[1], z1)), self.v((a[0], a[1], z1))], mi)

    def prism(self, poly, z0, z1, mi_side, mi_top, top_scale=None):
        poly = _clean(poly); n = len(poly)
        if n < 3:
            return
        b = [self.v((x, y, z0)) for x, y in poly]
        if top_scale is not None and top_scale < 1e-3:
            cx = sum(p[0] for p in poly) / n; cy = sum(p[1] for p in poly) / n
            apex = self.v((cx, cy, z1))
            self.f(b[::-1], mi_side)
            for i in range(n):
                self.f([b[i], b[(i + 1) % n], apex], mi_top)
            return
        if top_scale is not None:
            cx = sum(p[0] for p in poly) / n; cy = sum(p[1] for p in poly) / n
            t = [self.v((cx + (x - cx) * top_scale, cy + (y - cy) * top_scale, z1)) for x, y in poly]
        else:
            t = [self.v((x, y, z1)) for x, y in poly]
        self.f(t, mi_top); self.f(b[::-1], mi_side)
        for i in range(n):
            j = (i + 1) % n
            self.f([b[i], b[j], t[j], t[i]], mi_side)

    def box(self, cx, cy, z0, sx, sy, sz, rot, mi, mi_top=None):
        self.prism(geo.rect(cx, cy, sx, sy, rot), z0, z0 + sz, mi, mi if mi_top is None else mi_top)

    def cyl(self, cx, cy, z0, z1, r0, r1, seg, mi, mi_top=None):
        poly = [(cx + r0 * math.cos(2 * math.pi * (i + 0.5) / seg), cy + r0 * math.sin(2 * math.pi * (i + 0.5) / seg)) for i in range(seg)]
        self.prism(poly, z0, z1, mi, mi if mi_top is None else mi_top, top_scale=r1 / r0)

    def dome(self, cx, cy, z0, r, seg, mi, rings=4):
        rows = []
        for k in range(rings):
            ph = 0.5 * math.pi * k / rings
            rr, zz = r * math.cos(ph), z0 + r * math.sin(ph)
            rows.append([self.v((cx + rr * math.cos(2 * math.pi * i / seg), cy + rr * math.sin(2 * math.pi * i / seg), zz)) for i in range(seg)])
        apex = self.v((cx, cy, z0 + r))
        self.f(rows[0][::-1], mi)
        for a, b in zip(rows, rows[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                self.f([a[i], a[j], b[j], b[i]], mi)
        for i in range(seg):
            self.f([rows[-1][i], rows[-1][(i + 1) % seg], apex], mi)

    def bands(self, poly, zb, off, mi, clip=None, min_len=1.5):
        """Thin strips in front of the outer face of a polygon (CCW) for each (z0, z1) in zb; clip = plane (point, normal)."""
        poly = _clean(poly); n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            L = math.dist(a, b)
            if L < min_len:
                continue
            nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
            a2, b2 = (a[0] + nx * off, a[1] + ny * off), (b[0] + nx * off, b[1] + ny * off)
            seg = _clip_seg(a2, b2, clip or ())
            if seg:
                for z0, z1 in zb:
                    self.quad(seg[0], seg[1], z0, z1, mi)

    def polar(self, ths, rin, rout, z0, z1, mi_top, mi_in, mi_out, caps=True, minw=0.2):
        """Polar band around the mosque centre: angles ths increasing (CCW), inner/outer radius per angle."""
        if len(ths) < 2:
            return
        ib, it, ob, ot = [], [], [], []
        for th, a, b in zip(ths, rin, rout):
            b = max(b, a + minw)
            pa, pb = _pt(th, a), _pt(th, b)
            ib.append(self.v((*pa, z0))); it.append(self.v((*pa, z1)))
            ob.append(self.v((*pb, z0))); ot.append(self.v((*pb, z1)))
        for k in range(len(ths) - 1):
            self.f([it[k], ot[k], ot[k + 1], it[k + 1]], mi_top)
            self.f([ib[k], ib[k + 1], ob[k + 1], ob[k]], mi_top)
            self.f([ob[k], ob[k + 1], ot[k + 1], ot[k]], mi_out)
            self.f([ib[k + 1], ib[k], it[k], it[k + 1]], mi_in)
        if caps:
            self.f([ob[0], ot[0], it[0], ib[0]], mi_top)
            self.f([ib[-1], it[-1], ot[-1], ob[-1]], mi_top)

    def add_bm(self, bm, mi_side, mi_top, mi_bot=None):
        bm.normal_update()
        idx = {v: self.v(tuple(v.co)) for v in bm.verts}
        for fc in bm.faces:
            nz = fc.normal.z
            mi = mi_top if nz > 0.7 else ((mi_side if mi_bot is None else mi_bot) if nz < -0.7 else mi_side)
            self.f([idx[v] for v in fc.verts], mi)

    def build(self, name, mats, coll):
        if not self.F:
            return None
        xs = [p[0] for p in self.V]; ys = [p[1] for p in self.V]
        o = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(p[2] for p in self.V))
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x - o[0], y - o[1], z - o[2]) for x, y, z in self.V], [], self.F)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.MI)
        me.update()
        ob = bpy.data.objects.new(name, me)
        ob.location = o
        coll.objects.link(ob)
        return ob

def _clip_seg(a, b, planes):
    """Cut segment a-b with a vertical plane (point, normal); the positive side of the normal is removed."""
    t0, t1 = 0.0, 1.0
    for (px, py), (nx, ny) in planes:
        fa = (a[0] - px) * nx + (a[1] - py) * ny
        fb = (b[0] - px) * nx + (b[1] - py) * ny
        if fa > 0 and fb > 0:
            return None
        if fa > 0 or fb > 0:
            t = fa / (fa - fb)
            if fa > 0: t0 = max(t0, t)
            else: t1 = min(t1, t)
    if t1 - t0 < 1e-6:
        return None
    return ((a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0), (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1))

def _wedge(c, a0, a1):
    """Two vertical planes bounding the angular slice a0..a1 (CCW, < 180 degrees) about c."""
    r0, r1 = math.radians(a0), math.radians(a1)
    return [(c, (math.sin(r0), -math.cos(r0))), (c, (-math.sin(r1), math.cos(r1)))]

def _piece(poly, z0, h, planes=()):
    """Prism from a polygon cut by planes (bisect on the triangulated base, then extrude). None if empty."""
    poly = _clean(poly)
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z0)) for x, y in poly]
    fc = bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=[fc])
    for (px, py), (nx, ny) in planes:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(px, py, z0),
                               plane_no=(nx, ny, 0.0), clear_outer=True)
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context='VERTS')
    if not bm.faces:
        bm.free(); return None
    bm.normal_update()
    for fc in bm.faces:            # base faces downwards before extruding; a flat floor faces upwards
        if (fc.normal.z > 0) == (h > 0):
            fc.normal_flip()
    if h > 0:
        ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        top = [g for g in ext['geom'] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, verts=top, vec=(0, 0, h))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def _t_clear(points, lo, hi, pad=0.3):
    """Earliest time a part may appear: after the traditional houses at all its points are demolished."""
    t = max([citytime.trad_out(x, y) for x, y in points] or [lo]) + pad
    return min(max(t, lo), hi)

def _samples(poly, planes=(), step=15.0, bbox=None):
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    x0, x1, y0, y1 = bbox or (min(xs), max(xs), min(ys), max(ys))
    out = []
    x = x0
    while x <= x1:
        y = y0
        while y <= y1:
            if _inside(x, y, poly) and all((x - px) * nx + (y - py) * ny <= 0 for (px, py), (nx, ny) in planes):
                out.append((x, y))
            y += step
        x += step
    return out

def _grow(ob, t, dur=1.0, t_out=None, mode_out='pop', dur_out=0.5):
    if ob is not None:
        era.span(ob, t_in=t, t_out=t_out, mode_in='grow', mode_out=mode_out, dur_in=dur, dur_out=dur_out)
    return ob

def _pop(ob, t, t_out=None):
    if ob is not None:
        era.span(ob, t_in=t, t_out=t_out, mode_in='pop', mode_out='pop')
    return ob

# ---------------------------------------------------------------- repeated parts

def _minaret(mb, x, y, H, s=1.0, mi=ST):
    """Saudi minaret: square base, octagonal shaft with three balconies, cone, gold finial."""
    f = lambda k: H * k
    b = 7.0 * s
    mb.box(x, y, 0.0, b, b, f(0.33), plan.ROT, mi)
    mb.cyl(x, y, f(0.33), f(0.345), 4.3 * s, 4.3 * s, 8, LT)
    mb.cyl(x, y, f(0.345), f(0.585), 3.0 * s, 3.0 * s, 8, mi)
    mb.cyl(x, y, f(0.585), f(0.603), 4.2 * s, 4.2 * s, 8, LT)
    mb.cyl(x, y, f(0.603), f(0.74), 2.7 * s, 2.7 * s, 8, mi)
    mb.cyl(x, y, f(0.74), f(0.756), 3.8 * s, 3.8 * s, 8, LT)
    mb.cyl(x, y, f(0.756), f(0.855), 2.4 * s, 2.4 * s, 12, mi)
    mb.cyl(x, y, f(0.855), f(0.868), 2.9 * s, 2.9 * s, 12, LT)
    mb.cyl(x, y, f(0.868), f(0.962), 2.4 * s, 0.0, 12, mi)
    mb.cyl(x, y, f(0.962), H, 0.35 * s, 0.08 * s, 6, GO)

def _gate_frame(p1, p2):
    mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
    L = math.dist(p1, p2); tx, ty = (p2[0] - p1[0]) / L, (p2[1] - p1[1]) / L
    nx, ny = ty, -tx
    if nx * (mx - C[0]) + ny * (my - C[1]) < 0:
        nx, ny, tx, ty = -nx, -ny, -tx, -ty          # n outwards, t such that n = right of t
    return mx, my, L, tx, ty, nx, ny

GATE_ARGS = [(GATES1['abdulaziz'], {}), (GATES1['umrah'], {}), (GATES1['fath'], {}),
             (GATE_FAHD, dict(depth=18.0, out=2.0)), (GATE_ABDULLAH, dict(depth=34.0, out=6.0, inset=11.0))]

def gate_polys():
    """Footprints of the gate blocks (world) for other modules (crowd: roof pilgrims do not stand inside a gate block)."""
    out = []
    for pair, kw in GATE_ARGS:
        depth, o, inset = kw.get('depth', 16.0), kw.get('out', 3.0), kw.get('inset', 7.5)
        mx, my, L, tx, ty, nx, ny = _gate_frame(*pair)
        out.append(geo.rect(mx + nx * (o - depth / 2), my + ny * (o - depth / 2), L - inset, depth, math.degrees(math.atan2(ty, tx))))
    return out

def minaret_points():
    """Positions of the Saudi minarets (89 m and 137.5 m)."""
    return [p for pair in GATES1.values() for p in pair] + MIN_SAFA + GATE_FAHD + MIN137

def _gate(mb, p1, p2, H=H_GATE, depth=16.0, out=3.0, mi=ST, inset=7.5):
    """Gate between a pair of minarets: block taller than the gallery, large lit opening, small gold line."""
    mx, my, L, tx, ty, nx, ny = _gate_frame(p1, p2)
    w = L - inset
    ang = math.degrees(math.atan2(ty, tx))
    mb.box(mx + nx * (out - depth / 2), my + ny * (out - depth / 2), 0.0, w, depth, H, ang, mi)
    fx, fy, hw = mx + nx * (out + 0.15), my + ny * (out + 0.15), 0.3 * w
    mb.quad((fx - tx * hw, fy - ty * hw), (fx + tx * hw, fy + ty * hw), 0.0, 0.62 * H, GL)
    mb.box(mx + nx * (out + 0.2), my + ny * (out + 0.2), H - 2.6, 0.5 * w, 0.5, 0.9, ang, GO)
    return (mx, my)

def _piers(size, h, z0=0.0):
    """Square pillars of the first gallery's portico along plan.OUTER + GAP, in line with the column rows of the Ottoman portico
    (plan.BAY_U along the north/south faces, plan.BAY_V along the east/west faces, from the plan.COURT corners), plus
    four corner pillars."""
    u0, u1, v0, v1 = OUT['u0'] - GAP, OUT['u1'] + GAP, OUT['v0'] - GAP, OUT['v1'] + GAP
    def grid(lo, hi, c, step):
        return [c + k * step for k in range(math.ceil((lo - c) / step), math.floor((hi - c) / step) + 1)]
    hs = size / 2
    uv = [(u, v + sg * hs) for u in grid(u0 + size, u1 - size, plan.COURT['u0'], plan.BAY_U) for v, sg in ((v1, 1), (v0, -1))]
    uv += [(u + sg * hs, v) for v in grid(v0 + size, v1 - size, plan.COURT['v0'], plan.BAY_V) for u, sg in ((u1, 1), (u0, -1))]
    uv += [(u + su * hs, v + sv * hs) for u, su in ((u0, -1), (u1, 1)) for v, sv in ((v0, -1), (v1, 1))]
    return [(*plan.to_world(u, v), size, h, z0) for u, v in uv]

def _clip_polar(mb, ths, a, b, lo, hi, z0, z1, mi_top, mi_in, mi_out, min_w=0.02):
    """Polar band [a, b] per angle clipped to [lo, hi] per angle; split into non-empty runs of angles."""
    run = []
    def flush():
        if len(run) >= 2:
            mb.polar([r[0] for r in run], [r[1] for r in run], [r[2] for r in run], z0, z1, mi_top, mi_in, mi_out, minw=0.0)
        run.clear()
    for th, ai, bi, l, h in zip(ths, a, b, lo, hi):
        aa, bb = max(ai, l), min(bi, h)
        if bb - aa > min_w:
            run.append((th, aa, bb))
        else:
            flush()
    flush()

def _along(P, a, b, rfun, pitch, ends=False):
    """Equally spaced points along the curve r = rfun(P.val(th)) from angle a to b: [(x, y, direction in degrees, th)].
    ends=True: n + 1 points including both ends; otherwise n points at bay centres."""
    ths = P.sub(a, b); pts = [_pt(t, rfun(P.val(t))) for t in ths]
    s = [0.0]
    for p, q in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(p, q))
    L = s[-1]; n = max(1, round(L / pitch))
    out, i = [], 0
    for j in range(n + 1 if ends else n):
        st = L * (j + (0.0 if ends else 0.5)) / n
        while i < len(s) - 2 and s[i + 1] < st:
            i += 1
        f = 0.0 if s[i + 1] - s[i] < 1e-9 else min(1.0, max(0.0, (st - s[i]) / (s[i + 1] - s[i])))
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, math.degrees(math.atan2(y1 - y0, x1 - x0)),
                    ths[i] + (ths[i + 1] - ths[i]) * f))
    return out

# ---------------------------------------------------------------- polar samples of the first gallery

class Polar:
    def __init__(self):
        self.ring = _clean(osm.multipolygon_outers('1472531')[0])
        self.inner = mataf_ring()
        n = len(self.inner)
        self._edges = [(a[0], a[1], b[0] - a[0], b[1] - a[1], (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + 1e-12)
                       for a, b in ((self.inner[i], self.inner[(i + 1) % n]) for i in range(n))]
        self.kfa, self.kfc = _ang(*KF_CUT[0]), _ang(*KF_CUT[-1])
        ths = {LO + 0.25 * k for k in range(4 * 360 + 1)}
        ths |= {_ang(x, y) for x, y in self.ring + KF_CUT + self.inner}
        for m in (GAP, GAP + LOGGIA, 0.0):
            ths |= {_ang(x, y) for x, y in box_corners(m)}
        for xw in (X_MASA1, X_MASA3):
            a = _ang(xw, Y_SAFA)
            ths |= {a - 0.02, a + 0.02}
        for _, a, b in SEGS1:
            ths |= {a, b}
        ths |= {self.kfa, self.kfc}
        self.ths = sorted(t for t in ths if LO <= t <= LO + 360.0)
        self._c = {}

    def in_kf(self, th):
        return self.kfa - 1e-9 <= th <= self.kfc + 1e-9

    def val(self, th):
        """Radii from the mosque centre at angle th: osm (OSM outer ring), cut (Fahd line), o1/o3 (outer face of the first
        gallery before/after the 40 m Mas'a), g (inner face of the gallery = OUTER + GAP), ld (depth of the gallery portico),
        ok (gallery exists), m (edge of the modern mataf opening), e (inner face of the gallery that remains after the mataf expansion
        = outer face of the riwaq)."""
        if th in self._c:
            return self._c[th]
        hits = _ray(th, self.ring)
        osm_r = hits[0] if hits else 200.0
        cut = _ray(th, KF_CUT, closed=False)
        cut = cut[0] if (cut and self.in_kf(th)) else INF
        o1 = min(osm_r, _r_masa(th, X_MASA1), cut); o3 = min(osm_r, _r_masa(th, X_MASA3), cut)
        g = r_box(th, GAP)
        mh = _ray(th, self.inner); m = mh[0] if mh else 70.0
        off = self._offsets(th, m)
        band = o1 - g
        d = dict(osm=osm_r, cut=cut, o1=o1, o3=o3, g=g, m=m, off=off, ok=band >= MIN_BAND,
                 ld=min(LOGGIA, max(0.0, band - 2.0)), e=max(g, off['rmin']))
        self._c[th] = d
        return d

    def _dist(self, x, y):
        best = INF
        for ax, ay, dx, dy, l2 in self._edges:
            u = ((x - ax) * dx + (y - ay) * dy) / l2
            u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
            ex, ey = x - ax - u * dx, y - ay - u * dy
            d2 = ex * ex + ey * ey
            if d2 < best:
                best = d2
        return math.sqrt(best)

    def _offsets(self, th, m, step=0.5):
        """Radii along ray th where the distance to the edge of the mataf opening reaches each distance in OFFS (perpendicular
        parallel lines, round joins at convex corners)."""
        ca, sa = math.cos(math.radians(th)), math.sin(math.radians(th))
        need = sorted(OFFS.items(), key=lambda kv: kv[1]); out = {}; i = 0
        pr, pd, r = m, 0.0, m
        while i < len(need):
            r += step
            d = self._dist(C[0] + r * ca, C[1] + r * sa)
            while i < len(need) and d >= need[i][1]:
                f = (need[i][1] - pd) / max(d - pd, 1e-9)
                out[need[i][0]] = pr + (r - pr) * f
                i += 1
            pr, pd = r, d
            if r > m + 120.0:
                for k, _ in need[i:]:
                    out[k] = r
                break
        return out

    def pieces(self, th):
        """Radius ranges of the first gallery parts: R1 (inner band, demolished at 66 s), K (permanent), R2 (eastern band in
        front of the 40 m Mas'a, demolished at 66 s). All empty if there is no gallery at this angle."""
        v = self.val(th)
        if not v['ok']:
            return dict(R1=(0.0, 0.0), K=(0.0, 0.0), R2=(0.0, 0.0))
        e = v['e']; s2 = v['o3'] if v['o3'] < v['o1'] - 0.05 else INF
        return dict(R1=(-INF, e), K=(e, max(e, s2)), R2=(max(e, s2), INF))

    def sub(self, a, b):
        return [a] + [t for t in self.ths if a < t < b] + [b]

    def split_kf(self, a, b):
        """Split a..b into [(a', b', in_kf)] at the boundaries of the Fahd wing."""
        cuts = sorted({a, b} | {t for t in (self.kfa, self.kfc) if a < t < b})
        return [(p, q, self.in_kf((p + q) / 2)) for p, q in zip(cuts, cuts[1:])]

def _gal_ring(keep, rem, edge, P, ths, kf=False):
    """Body of the first gallery + portico + parapet + window bands for one angular range, divided into the permanent part (keep),
    the part demolished at 66 s (rem) and the outer edge on the Fahd cut line (edge, only in the Fahd range)."""
    V = [P.val(t) for t in ths]; PC = [P.pieces(t) for t in ths]
    g = [v['g'] for v in V]; o = [v['o1'] for v in V]
    w = [v['g'] + v['ld'] for v in V]
    ws = [v['g'] + v['ld'] if v['ld'] > 0.3 else v['g'] for v in V]     # portico slabs only where there is a portico

    def band(a, b, z0, z1, mt, mi, mo, outer=False):
        for key in ('R1', 'K', 'R2'):
            mb = rem if key != 'K' else (edge if (outer and kf) else keep)
            _clip_polar(mb, ths, a, b, [pc[key][0] for pc in PC], [pc[key][1] for pc in PC], z0, z1, mt, mi, mo)

    band(w, o, 0.0, H1, RF, GL, ST)                                           # body, inner wall = openings
    for z0, z1 in (LV1, (H1 - 1.0, H1)):                                      # portico slabs
        band(g, ws, z0, z1, ST, ST, ST)
    band(g, [x + 0.8 for x in g], H1, H1 + 1.2, ST, ST, ST)                   # inner parapet
    band([x + 0.1 for x in g], [x + 0.7 for x in g], H1 + 1.2, H1 + 1.35, LT, LT, LT)
    band([x - 1.0 for x in o], o, H1, H1 + PAR, ST, ST, ST, outer=True)       # outer parapet
    band([x - 0.7 for x in o], [x - 0.2 for x in o], H1 + PAR, H1 + PAR + 0.15, LT, LT, LT, outer=True)
    for z0, z1 in ((3.5, 7.5), (12.5, 16.5)):
        band([x + 0.05 for x in o], [x + 0.25 for x in o], z0, z1, WN, WN, WN, outer=True)


# ---------------------------------------------------------------- shared schedule (used by build and t_footprint)

def _t_masa(phase, k):
    """20 m Mas'a: segment k from Safa to Marwah every 0.25 s. 40 m Mas'a (4 segments): from Marwah to Safa; the Safa segment (k 0)
    touches the southeast corner of the Ottoman wall, so it only grows after the Ottoman portico is gone (plan.OTT_OUT t1)."""
    if phase == 1:
        return MS['t_join'] + 0.25 * k
    return MS['t_wide'] + (max(T_OTT_OUT1, MS['t_wide']) - MS['t_wide']) * (3 - k) / 3

DUR_MASA3 = 0.9
_ANNEX = None

def _annex():
    """West wing of the Mas'a at the Marwah end: original OSM ring (clockwise) points 208-231, cut at the Mas'a face."""
    global _ANNEX
    if _ANNEX is None:
        raw = osm.multipolygon_outers('1472531')[0]
        _ANNEX = _clean(raw[208:232] + [(X_MASA1, 326.4), (X_MASA1, 152.0), (89.0, 151.0), (88.0, 160.0)])
    return _ANNEX

def _fahd_parts(P):
    """Three angular slices of the Fahd wing from south (Bab Abdulaziz) to north (Bab al-Umrah): (a, b, t_in)."""
    a, c = P.kfa, P.kfc
    return [(c - (c - a) * (k + 1) / 3, c - (c - a) * k / 3, plan.FAHD['t0'] + 1.2 + 0.4 * k) for k in range(3)]

_P = None

def polar():
    """Shared Polar (computed once per process; used by build, t_footprint and greybox.crowd)."""
    global _P
    if _P is None:
        _P = Polar()
    return _P

def t_footprint(x, y):
    """Film time at which this module's building starts to grow at point (x, y), for stages whose schedule does not follow
    citytime (20 m Mas'a, first gallery, Fahd wing, 40 m Mas'a), or None. The plazas and the north building already wait for
    citytime.trad_out. Its use is for tuning lib/citytime: the house at this point should preferably be gone before this time.
    Only geometry and OSM data (does not use bpy)."""
    _P = polar()
    out = []
    span = MS['y_marwah'] - MS['y_safa']
    for ph, wd in ((1, MS['width_1']), (3, MS['width_3'])):
        if abs(x - MS['x']) <= wd / 2 and MS['y_safa'] <= y <= MS['y_marwah']:
            n = 6 if ph == 1 else 4
            out.append(_t_masa(ph, min(n - 1, int((y - MS['y_safa']) / span * n))))
    th, r = _ang(x, y), math.dist((x, y), C)
    v = _P.val(th)
    in_annex = _inside(x, y, _annex())
    if (v['ok'] and v['g'] <= r <= v['o1']) or in_annex:
        k = next((i for i, (_, a, b) in enumerate(SEGS1) if a <= th < b), len(SEGS1) - 1)
        if in_annex:
            k = len(SEGS1) - 1
        out.append(T_SEG1 + DT_SEG1 * k)
    if _P.in_kf(th) and v['cut'] <= r <= v['osm']:
        out.append(next(t for a, b, t in _fahd_parts(_P) if a - 1e-9 <= th <= b + 1e-9))
    return min(out) if out else None

def _report_citytime(step=10.0, lag=0.5):
    """Print a summary of footprint points whose traditional houses (citytime.trad_out) are still standing > lag s after
    this module's building starts to grow there."""
    bad, n, worst = {}, 0, (0.0, None)
    x = -260.0
    while x <= 170.0:
        y = -200.0
        while y <= 335.0:
            t = t_footprint(x, y)
            if t is not None:
                n += 1
                d = citytime.trad_out(x, y) - t
                if d > lag:
                    key = 'utara (y>150)' if y > 150 else ('Fahd/Umrah' if citytime._in_poly(x, y, citytime.Z_FAHD) else 'Z_SAUDI1')
                    bad[key] = bad.get(key, 0) + 1
                    if d > worst[0]:
                        worst = (d, (round(x), round(y)))
            y += step
        x += step
    if bad:
        print(f'[saudi] citytime: {sum(bad.values())}/{n} footprint points ({step:.0f} m) still have houses > {lag} s after '
              f'the Saudi building starts to grow: {bad}; longest {worst[0]:.1f} s at {worst[1]}. Suggestion: trad_out = '
              f'saudi.t_footprint(x, y) - 0.3 on this footprint.', flush=True)

# ---------------------------------------------------------------- stages

def _masa1(coll, mats):
    """2-storey Mas'a, 394 x 20 m, 50-52 s, 6 segments from Safa to Marwah. Each segment disappears after the 40 m Mas'a segment
    that covers it has finished growing (66.9-68.1 s)."""
    x0, x1 = MS['x'] - MS['width_1'] / 2, MS['x'] + MS['width_1'] / 2
    ys = [MS['y_safa'] + (MS['y_marwah'] - MS['y_safa']) * k / 6 for k in range(7)]
    y3 = [MS['y_safa'] + (MS['y_marwah'] - MS['y_safa']) * k / 4 for k in range(5)]
    for k in range(6):
        t_end = max(_t_masa(3, i) + DUR_MASA3 for i in range(4) if y3[i] < ys[k + 1] - 1e-6 and y3[i + 1] > ys[k] + 1e-6)
        mb = MB()
        _arcade_block(mb, x0, x1, ys[k], ys[k + 1], H_MASA1, (10.5,), 6.0, 2.5, ST, ends=(k == 0, k == 5))
        _grow(mb.build(f'masa_2lantai_{k}', mats, coll), _t_masa(1, k), 0.8, t_out=t_end)

def _arcade_block(mb, x0, x1, y0, y1, H, levels, pitch, depth, mi, ends=(True, True), mi_top=None):
    """North-south elongated block with pillared porticoes on the east and west sides (Mas'a)."""
    # core with dark-lit east/west faces
    cx0, cx1 = x0 + depth, x1 - depth
    a, b, c, d = (cx0, y0), (cx1, y0), (cx1, y1), (cx0, y1)
    vb = [mb.v((p[0], p[1], 0.0)) for p in (a, b, c, d)]; vt = [mb.v((p[0], p[1], H)) for p in (a, b, c, d)]
    mb.f(vt, mi if mi_top is None else mi_top); mb.f(vb[::-1], mi)
    for i, m in enumerate((mi, GL, mi, GL)):       # south, east, north, west
        j = (i + 1) % 4
        mb.f([vb[i], vb[j], vt[j], vt[i]], m)
    L = y1 - y0; n = max(1, round(L / pitch))
    for side, xa in ((-1, x0), (1, x1 - 1.2)):
        for k in range(n + (1 if ends[1] else 0)):          # the joint pillar between segments only once
            mb.box(xa + 0.6, y0 + L * k / n, 0.0, 1.2, 1.2, H, 0.0, mi)
        xc = x0 + depth / 2 if side < 0 else x1 - depth / 2
        for z in list(levels) + [H - 1.0]:
            mb.box(xc, (y0 + y1) / 2, z - 0.5 if z < H - 1.0 else z, depth, L, 1.0, 0.0, mi)
        xp = x0 + 0.4 if side < 0 else x1 - 0.4
        mb.box(xp, (y0 + y1) / 2, H, 0.8, L, 1.3, 0.0, mi)
        mb.box(xp, (y0 + y1) / 2, H + 1.3, 0.5, L, 0.15, 0.0, LT)
    for e, y in zip(ends, (y0 + 0.4, y1 - 0.4)):
        if e:
            mb.box((x0 + x1) / 2, y, H, x1 - x0, 0.8, 1.3, 0.0, mi)

def _saudi1(coll, mats, P):
    """First gallery 52-58 s: 8 polar segments, gates and 89 m minarets. The part that falls within the mataf expansion (inner
    band north/south) and the band in front of the 40 m Mas'a face become separate objects that sink at 66.0-67.2 s."""
    seg_t = {}
    annex = _annex()
    cut3 = [((X_MASA3, 0.0), (1.0, 0.0))]; cut3r = [((X_MASA3, 0.0), (-1.0, 0.0))]
    piers = _piers(1.4, H1 - 1.0)
    for k, (name, a, b) in enumerate(SEGS1):
        t = T_SEG1 + DT_SEG1 * k
        mb, rem, edge = MB(), MB(), MB()
        for p, q, kf in P.split_kf(a, b):
            _gal_ring(mb, rem, edge, P, P.sub(p, q), kf=kf)
        for x, y, s, h, z0 in piers:
            th = _ang(x, y)
            if a <= th < b:
                v = P.val(th)
                if not v['ok'] or v['ld'] < 2.0:
                    continue
                (rem if v['e'] > v['g'] + 0.7 else mb).box(x, y, z0, s, s, h, plan.ROT, ST)
        for gname, pair in GATES1.items():
            if a <= _ang(*_mid(pair)) < b:
                _gate(mb, pair[0], pair[1])
        if name == 'timur_laut':        # west wing of the Mas'a at the Marwah end (OSM ring, cut at the Mas'a face)
            for tgt, planes in ((mb, cut3), (rem, cut3r)):  # the part east of the 40 m Mas'a face is also demolished at 66 s
                bm = _piece(annex, 0.0, H1, planes)
                if bm is None:
                    continue
                tgt.add_bm(bm, ST, RF); bm.free()
                tgt.bands(annex, [(H1, H1 + PAR)], -0.5, ST, clip=planes)
                tgt.bands(annex, [(3.5, 7.5), (12.5, 16.5)], 0.1, WN, clip=planes)
                tgt.bands(annex, [(H1 + PAR - 0.15, H1 + PAR + 0.1)], 0.05, LT, clip=planes)
        _grow(mb.build(f'galeri1_{name}', mats, coll), t, DUR_SEG1)
        if rem.F:    # demolished together with the Ottoman portico for the mataf expansion / 40 m Mas'a
            _grow(rem.build(f'galeri1_dalam_{name}', mats, coll), t, DUR_SEG1, t_out=T_OTT_OUT0, mode_out='sink',
                  dur_out=T_OTT_OUT1 - T_OTT_OUT0)
        if edge.F:   # parapet and bands on the Fahd cut line: sink when the Fahd wing attaches
            _grow(edge.build(f'galeri1_tepi_fahd_{name}', mats, coll), t, DUR_SEG1, t_out=plan.FAHD['t0'] + 1.6, mode_out='sink', dur_out=0.6)
        seg_t[name] = (a, b, t)
    # 89 m minarets: grow after their segment
    for pos in [p for pair in GATES1.values() for p in pair] + MIN_SAFA:
        a = _ang(*pos)
        t = next(t for (aa, bb, t) in seg_t.values() if aa <= a < bb)
        mb = MB(); _minaret(mb, pos[0], pos[1], 89.0)
        _grow(mb.build('menara89_saudi1', mats, coll), min(t + DUR_SEG1 + 0.1, plan.SAUDI1['t1'] - 1.0), 1.0)
    return seg_t

def _mid(pair):
    return ((pair[0][0] + pair[1][0]) / 2, (pair[0][1] + pair[1][1]) / 2)

def _fahd(coll, mats, P):
    """King Fahd wing 60-63 s: 3 polar segments between KF_CUT and the OSM ring, tiered roof, domes, minarets, plaza."""
    t0 = plan.FAHD['t0']
    for k, (p, q, t) in enumerate(_fahd_parts(P)):
        ths = P.sub(p, q)
        i = [P.val(t)['cut'] for t in ths]; o = [P.val(t)['osm'] for t in ths]
        mb = MB()
        mb.polar(ths, i, o, 0.0, H1, RF, ST, ST)
        mb.polar(ths, [x - 1.0 for x in o], o, H1, H1 + PAR, ST, ST, ST)
        mb.polar(ths, [x - 0.7 for x in o], [x - 0.2 for x in o], H1 + PAR, H1 + PAR + 0.15, LT, LT, LT)
        for z0, z1 in ((4.3, 9.0), (13.0, 17.0)):         # basement 4.3 m (below), ground 9.8 m, first
            mb.polar(ths, [x + 0.05 for x in o], [x + 0.25 for x in o], z0, z1, WN, WN, WN)
        if p <= _ang(*_mid(GATE_FAHD)) < q:
            _gate(mb, GATE_FAHD[0], GATE_FAHD[1], H=30.0, depth=18.0, out=2.0)
        _grow(mb.build(f'fahd_sayap_{k}', mats, coll), t, 1.0)
    # tiered roof (OSM 967545523, 21-25 m) and three domes (OSM, 21-33 m)
    mb = MB()
    roof = osm.way_xy(KF_ROOF)
    mb.prism(roof, H1 + PAR, 25.0, ST, RF)
    mb.bands(roof, [(24.85, 25.1)], 0.05, LT)
    for wid in KF_DOMES:
        xy = osm.way_xy(wid); cx = sum(p[0] for p in xy) / len(xy); cy = sum(p[1] for p in xy) / len(xy)
        r = 0.5 * max(max(p[0] for p in xy) - min(p[0] for p in xy), max(p[1] for p in xy) - min(p[1] for p in xy))
        mb.cyl(cx, cy, H1 + PAR, 27.0, r, r, 16, ST)
        mb.cyl(cx, cy, 26.3, 27.0, r + 0.3, r + 0.3, 16, LT)
        mb.dome(cx, cy, 27.0, r, 16, DW)
        mb.cyl(cx, cy, 27.0 + r, 27.0 + r + 2.0, 0.3, 0.05, 6, GO)
    _grow(mb.build('fahd_atap_kubah', mats, coll), t0 + 2.4, 0.6)
    # escalator buildings (OSM, 25 m, 3 storeys) at the edge of the wing
    mb = MB()
    for wid in ESCALATORS:
        xy = osm.way_xy(wid)
        mb.prism(xy, 0.0, 25.0, ST, RF)
        mb.bands(xy, [(24.85, 25.1)], 0.05, LT)
        mb.bands(xy, [(5.0, 9.0), (14.0, 18.0)], 0.1, WN)
    _grow(mb.build('fahd_eskalator', mats, coll), t0 + 2.2, 0.7)
    for pos in GATE_FAHD:
        mb = MB(); _minaret(mb, pos[0], pos[1], 89.0)
        _grow(mb.build('menara89_fahd', mats, coll), t0 + 2.2, 0.8)
    _plaza(coll, mats, '9331006', 'plaza_barat', t0 + 1.0, t0 + 4.8)

def _plaza(coll, mats, rid, name, t_lo, t_hi, cell=130.0, z=0.25):
    """Flat marble floor bay by bay (outer ring of the relation); a bay appears after its houses are demolished (citytime)."""
    ring = _clean(osm.multipolygon_outers(rid)[0])
    xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
    nx, ny = int(math.ceil((max(xs) - min(xs)) / cell)), int(math.ceil((max(ys) - min(ys)) / cell))
    n = 0
    for i in range(nx):
        for j in range(ny):
            xa, ya = min(xs) + i * cell, min(ys) + j * cell
            planes = [((xa, 0), (-1, 0)), ((xa + cell, 0), (1, 0)), ((0, ya), (0, -1)), ((0, ya + cell), (0, 1))]
            bm = _piece(ring, 0.0, 0.0, planes)
            if bm is None:
                continue
            for v in bm.verts:
                v.co.z = max(0.0, terrain.height(v.co.x, v.co.y)) + z
            mb = MB(); mb.add_bm(bm, MA, MA); bm.free()
            pts = _samples(ring, planes, 20.0, (xa, xa + cell, ya, ya + cell)) or [(xa + cell / 2, ya + cell / 2)]
            _pop(mb.build(f'{name}_{n}', mats, coll), _t_clear(pts, t_lo, t_hi))
            n += 1

def _masa3(coll, mats):
    """40 m Mas'a, 4 storeys (roof 30 m), 66-68.1 s, 4 segments from Marwah to Safa; the Safa and Marwah domes after their segment."""
    x0, x1 = MS['x'] - MS['width_3'] / 2, MS['x'] + MS['width_3'] / 2
    ys = [MS['y_safa'] + (MS['y_marwah'] - MS['y_safa']) * k / 4 for k in range(5)]
    for k in range(4):
        mb = MB()
        _arcade_block(mb, x0, x1, ys[k], ys[k + 1], H_MASA3, (9.5, 17.0, 23.5), 8.0, 3.0, ST, ends=(k == 0, k == 3), mi_top=RF)
        _grow(mb.build(f'masa_4lantai_{k}', mats, coll), _t_masa(3, k), DUR_MASA3)
    for nm, y, k in (('safa', MS['y_safa'] + 16.0, 0), ('marwah', MS['y_marwah'] - 16.0, 3)):
        mb = MB(); r = 13.0
        mb.cyl(MS['x'], y, H_MASA3, H_MASA3 + 4.0, r, r, 16, ST)
        mb.cyl(MS['x'], y, H_MASA3 + 3.3, H_MASA3 + 4.0, r + 0.3, r + 0.3, 16, LT)
        mb.dome(MS['x'], y, H_MASA3 + 4.0, r, 16, DW)
        mb.cyl(MS['x'], y, H_MASA3 + 4.0 + r, H_MASA3 + 6.5 + r, 0.3, 0.05, 6, GO)
        _grow(mb.build(f'masa_kubah_{nm}', mats, coll), _t_masa(3, k) + DUR_MASA3, 0.6)

def riwaq_radii(v):
    """(inner face, body face, outer face) of the Saudi Riwaq at one angle (v = Polar.val): from behind the one-row Ottoman
    portico (edge of the opening + PORT_D + RGAP) to the inner face of the remaining first gallery (e) or the 40 m Mas'a face."""
    return v['off']['ri'], v['off']['rw'], min(v['e'], v['o3'])

def _riwaq(coll, mats, P):
    """Saudi Riwaq 67.2-68.7 s: 3-storey white ring (26 m) from behind the reassembled Ottoman portico
    to the first gallery, pillared inner face, 8 segments (same as the first gallery)."""
    for k, (name, a, b) in enumerate(SEGS1):
        ths = P.sub(a, b)
        R = [riwaq_radii(P.val(t)) for t in ths]
        g = [r[0] for r in R]; w = [r[1] for r in R]; o = [r[2] for r in R]
        mb = MB()
        mb.polar(ths, w, o, 0.0, H_RIWAQ, RW, GL, MA, minw=0.0)
        for z0, z1 in ((9.2, 10.4), (18.4, 19.6), (H_RIWAQ - 1.0, H_RIWAQ)):
            mb.polar(ths, g, w, z0, z1, MA, MA, MA)
        mb.polar(ths, g, [x + 0.8 for x in g], H_RIWAQ, H_RIWAQ + 1.2, MA, MA, MA)
        mb.polar(ths, [x + 0.1 for x in g], [x + 0.7 for x in g], H_RIWAQ + 1.2, H_RIWAQ + 1.35, LT, LT, LT)
        mb.polar(ths, [x - 0.8 for x in o], o, H_RIWAQ, H_RIWAQ + 1.2, MA, MA, MA)
        for x, y, ang, th in _along(P, a, b, lambda v: v['off']['rp'], PITCH):
            mb.box(x, y, 0.0, 1.6, 1.6, H_RIWAQ - 1.0, ang, MA)
        _grow(mb.build(f'riwaq_{name}', mats, coll), T_RIWAQ + 0.04 * k, 1.2)

def _arch_plate(mb, p0, p1, z_s, z_a, z_t, thick, cw, mi, n=5):
    """Pointed arch slab (two centres) between two column points p0 -> p1: curved underside from z_s (at cw from
    each column) to the apex z_a, flat top z_t. Thickness thick, centred on the line p0-p1."""
    L = math.dist(p0, p1)
    if L < 2 * cw + 0.5:
        return
    tx, ty = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L; nx, ny = ty, -tx
    h = L / 2 - cw; rise = z_a - z_s
    R = (h * h + rise * rise) / (2 * h); cx = cw + R
    pa = math.atan2(rise, L / 2 - cx)
    left = [(cx + R * math.cos(math.pi + (pa - math.pi) * i / n), z_s + R * math.sin(math.pi + (pa - math.pi) * i / n)) for i in range(n + 1)]
    right = [(L - sx, sz) for sx, sz in reversed(left[:-1])]
    outline = [(0.0, z_s)] + left + right + [(L, z_s), (L, z_t), (0.0, z_t)]
    m = len(outline)
    fr = [mb.v((p0[0] + tx * sx - nx * thick / 2, p0[1] + ty * sx - ny * thick / 2, sz)) for sx, sz in outline]
    bk = [mb.v((p0[0] + tx * sx + nx * thick / 2, p0[1] + ty * sx + ny * thick / 2, sz)) for sx, sz in outline]
    mb.f(fr[::-1], mi); mb.f(bk, mi)
    for i in range(m):
        j = (i + 1) % m
        mb.f([fr[i], fr[j], bk[j], bk[i]], mi)

def _pdome(mb, cx, cy, z0, r, seg=10, rings=3, tip=1.3):
    """Low white dome with a pointed apex (apex at z0 + tip * r) and a small gold finial."""
    rows = []
    for k in range(rings):
        ph = 0.5 * math.pi * k / rings
        rr, zz = r * math.cos(ph), z0 + r * math.sin(ph)
        rows.append([mb.v((cx + rr * math.cos(2 * math.pi * i / seg), cy + rr * math.sin(2 * math.pi * i / seg), zz)) for i in range(seg)])
    apex = mb.v((cx, cy, z0 + tip * r))
    mb.f(rows[0][::-1], DW)
    for a, b in zip(rows, rows[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            mb.f([a[i], a[j], b[j], b[i]], DW)
    for i in range(seg):
        mb.f([rows[-1][i], rows[-1][(i + 1) % seg], apex], DW)
    mb.cyl(cx, cy, z0 + tip * r - 0.05, z0 + tip * r + 0.45, 0.09, 0.02, 6, GO)

def _portico(coll, mats, P):
    """One-row Ottoman portico reassembled at the edge of the mataf opening (67.2-68.5 s, until 80 s): grey marble
    columns with dark rings on the front line, pointed arches of brownish-yellow stone, rear beam, flat white roof,
    one low white pointed dome per bay. Bays are computed per OSM ring segment (a column at every corner),
    objects merged per gallery segment (8)."""
    zs, za, zt, zr, zd = PZ['spring'], PZ['apex'], PZ['band'], PZ['roof'], PZ['drum']
    rf = lambda v: v['off']['fr']
    brk = sorted({_ang(x, y) for x, y in P.inner})
    brk = brk + [brk[0] + 360.0]
    mbs = [MB() for _ in SEGS1]

    def seg_of(th):
        th = (th - LO) % 360.0 + LO
        return next((i for i, (_, a, b) in enumerate(SEGS1) if a <= th < b), len(SEGS1) - 1)

    for a, b in zip(brk, brk[1:]):
        aa = a if b <= LO + 360.0 else a - 360.0          # the last range crosses LO + 360
        bb = b if b <= LO + 360.0 else b - 360.0
        if aa < LO:                                        # split at LO
            parts = [(LO + 360.0 + (aa - LO), LO + 360.0), (LO, bb)]
            pts = _along(P, *parts[0], rf, BAY, ends=True)[:-1] + _along(P, *parts[1], rf, BAY, ends=True)
        else:
            pts = _along(P, aa, bb, rf, BAY, ends=True)
        for i, (x, y, ang, th) in enumerate(pts[:-1]):
            q = pts[i + 1]
            mb = mbs[seg_of(th)]
            # front column: dark foot and neck, grey marble shaft, stone capital
            mb.cyl(x, y, 0.0, 0.3, 0.36, 0.36, 8, SK)
            mb.cyl(x, y, 0.3, PZ['shaft'] - 0.3, 0.29, 0.27, 8, MA)
            mb.cyl(x, y, PZ['shaft'] - 0.3, PZ['shaft'], 0.31, 0.31, 8, SK)
            mb.box(x, y, PZ['shaft'], 0.8, 0.8, zs - PZ['shaft'], ang, SY)
            # rear pillar at the same corner, supporting the rear beam
            bx, by = _pt(th, P.val(th)['off']['pb'])
            mb.box(bx, by, 0.0, 0.7, 0.7, zs, ang, SY)
            # pointed arch on the front line
            _arch_plate(mb, (x, y), (q[0], q[1]), zs, za, zt, 0.6, 0.4, SY)
            # dome at the bay centre
            t1 = q[3] + (360.0 if q[3] < th - 180.0 else 0.0)
            tm = ((th + t1) / 2 - LO) % 360.0 + LO
            dx, dy = _pt(tm, P.val(tm)['off']['dome'])
            mb.cyl(dx, dy, zr, zd, 1.75, 1.75, 10, SY)
            _pdome(mb, dx, dy, zd, 1.7)
    for k, (name, a, b) in enumerate(SEGS1):
        ths = P.sub(a, b); V = [P.val(t) for t in ths]
        mb = mbs[k]
        mb.polar(ths, [v['m'] for v in V], [v['off']['pd'] for v in V], zt, zr, DW, SY, SY)          # roof
        mb.polar(ths, [v['off']['b0'] for v in V], [v['off']['b1'] for v in V], zs, zt, SY, SY, SY)    # rear beam
        _grow(mb.build(f'serambi_utsmani_baru_{name}', mats, coll), T_PORT + 0.1 * k, 0.6)

def _north(coll, mats):
    """North building 66-70 s: 2nd OSM ring (35.5 m + 42 m roof) and 3rd (30 m), slice by slice from east to west."""
    rings = osm.multipolygon_outers('1472531')
    r2, r3 = _clean(rings[1]), _clean(rings[2])
    t0 = plan.NORTH_EXP['t0']
    for ring, H, cuts, ts, tag, zb in (
            (r2, H_N2, [75, 95, 110, 125, 140, 155, 178], t0 + 0.6, 'utara', [(3.5, 7.5), (11.0, 15.0), (18.5, 22.5), (26.0, 30.0)]),
            (r3, H_N3, [72, 95, 110, 125, 140, 172], t0 + 1.0, 'utara_luar', [(4.0, 8.0), (12.0, 16.0), (20.0, 24.0)])):
        for k, (a0, a1) in enumerate(zip(cuts, cuts[1:])):
            planes = _wedge((0.0, 0.0), a0, a1)
            bm = _piece(ring, 0.0, H, planes)
            if bm is None:
                continue
            mb = MB(); mb.add_bm(bm, MO, RM if ring is r2 else MO); bm.free()
            mb.bands(ring, zb, 0.12, WN, clip=planes)
            mb.bands(ring, [(H - 0.5, H + 0.15)], 0.08, LT, clip=planes)
            pts = _samples(ring, planes, 20.0)
            t = max(ts + 0.3 * k, _t_clear(pts, ts, T3_LAST))
            _grow(mb.build(f'gedung_{tag}_{k}', mats, coll), min(t, T3_LAST), 1.0)
    # north building roofs (OSM 967545704, 35.5-42 m), glass pavilion (42-46 m), pyramid roofs, central pyramid
    mb = MB()
    roof = osm.way_xy(N_ROOF)
    mb.prism(roof, H_N2, 42.0, MO, RM)
    mb.bands(roof, [(41.5, 42.15)], 0.08, LT)
    mb.bands(roof, [(37.0, 40.5)], 0.1, WN)
    for wid in N_PAVILIONS:
        mb.prism(osm.way_xy(wid), 42.0, 46.0, GL, MD)
    for wid in N_PYRAMIDS:
        xy = osm.way_xy(wid)
        mb.prism(xy, 42.0, 45.0, MO, MO); mb.prism(xy, 45.0, 48.0, DW, DW, top_scale=0.0)
    for wid, z0, z1 in N_CENTRE:
        xy = osm.way_xy(wid)
        mb.prism(xy, z0, z1 - 4.0, MO, MO); mb.prism(xy, z1 - 4.0, z1, DW, DW, top_scale=0.0)
    _grow(mb.build('gedung_utara_atap', mats, coll), T3_LAST, 0.8)
    # King Abdullah Gate between two 137.5 m minarets, facing the north plaza
    mb = MB()
    _gate(mb, GATE_ABDULLAH[0], GATE_ABDULLAH[1], H=52.0, depth=34.0, out=6.0, mi=MO, inset=11.0)
    _grow(mb.build('gerbang_raja_abdullah', mats, coll), T3_LAST - 0.2, 1.0)
    for k, pos in enumerate(MIN137):
        mb = MB(); _minaret(mb, pos[0], pos[1], 137.5, s=1.35)
        _grow(mb.build('menara137_utara', mats, coll), T3_LAST - 0.1 + 0.12 * k, 1.0)
    # bridges (OSM building=bridge, 9.5-21/25 m): first gallery - north building - outer building
    mb = MB()
    for wid in BRIDGES:
        t = osm.core()['ways'][wid][1]
        z0, z1 = osm.num(t.get('min_height'), 9.5), osm.num(t.get('height'), 21.0)
        xy = osm.way_xy(wid)
        mb.prism(xy, z0, z1, MO, MO)
        mb.bands(xy, [(z0 + 3.0, z1 - 3.0)], 0.1, WN)
    _grow(mb.build('jembatan_utara', mats, coll), T3_LAST + 0.4, 0.6)
    _plaza(coll, mats, '9331009', 'plaza_utara', t0 + 1.0, T3_LAST + 1.0)

def _light(coll, name, kind, loc, energy, col, **kw):
    ld = bpy.data.lights.new(name, kind)
    ld.color = col
    for k, v in kw.items():
        setattr(ld, k, v)
    ld.energy = 0.0; ld.keyframe_insert('energy', frame=era.frame(NIGHT[0]))
    ld.energy = energy; ld.keyframe_insert('energy', frame=era.frame(NIGHT[1]))
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    coll.objects.link(ob)
    _pop(ob, NIGHT[0])
    return ob

def _mast_points(rid, step=75.0, near=50.0):
    """Plaza lamp posts: OSM points man_made=mast tower:type=lighting inside the plaza, plus a grid in the empty parts."""
    ring = _clean(osm.multipolygon_outers(rid)[0])
    pts = [(x, y) for x, y, t in osm.core()['nodes'].values()
           if t.get('man_made') == 'mast' and t.get('tower:type') == 'lighting' and _inside(x, y, ring)]
    for x, y in _samples(ring, (), step):
        if all(math.dist((x, y), p) > near for p in pts):
            pts.append((x, y))
    return pts

def _lights(coll):
    """Night lights (energy keyed 0 -> full, 72-78 s): neutral white area lights above the mataf, warm white
    floodlights of about 3,300 K on the plaza poles, point lights of about 2,700 K 30 m above the roofs (stage 3: golden dusk photo).
    The galleries glow through local light materials (materials())."""
    _light(coll, 'lampu_mataf', 'AREA', (C[0], C[1], 70.0), E_MATAF, (1.0, 0.95, 0.88),
           shape='RECTANGLE', size=140.0, size_y=175.0, spread=math.radians(50.0))
    n = 0
    for rid in ('9331006', '9331009'):
        for x, y in _mast_points(rid):
            _light(coll, f'lampu_plaza_{n}', 'SPOT', (x, y, H_MAST), E_MAST, (1.0, 0.82, 0.62),
                   spot_size=math.radians(150.0), spot_blend=0.8, shadow_soft_size=3.0)
            n += 1
    # pole lamps on the roofs (dusk photo: bright white mosque roofs), sparse grid above the gallery and north building roofs
    r1, r2, r3 = [_clean(r) for r in osm.multipolygon_outers('1472531')]
    def _over_court(x, y):
        u, v = plan.to_local(x, y)
        return (OUT['u0'] - 10 < u < OUT['u1'] + 10 and OUT['v0'] - 10 < v < OUT['v1'] + 10) or _inside(x, y, mataf_ring())
    lamps = [(x, y, H1 + PAR, 1.0) for x, y in _samples(r1, (), 55.0) if not _over_court(x, y)]
    lamps += [(x, y, 42.0, 1.0) for x, y in _samples(r2, (), 55.0)]
    lamps += [(x, y, H_N3, 0.6) for x, y in _samples(r3, (), 70.0)]
    for k, (x, y, z, f) in enumerate(lamps):
        _light(coll, f'lampu_atap_{k}', 'POINT', (x, y, z + H_ROOFLAMP), E_ROOFLAMP * f, (1.0, 0.70, 0.42),
               shadow_soft_size=2.0)

def build(scene):
    coll = geo.coll(NAME)
    mats = materials()
    P = polar()
    _masa1(coll, mats)
    _saudi1(coll, mats, P)
    _fahd(coll, mats, P)
    _masa3(coll, mats)
    _portico(coll, mats, P)
    _riwaq(coll, mats, P)
    _north(coll, mats)
    _lights(coll)
    _report_citytime()
