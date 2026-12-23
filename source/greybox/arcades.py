"""Grey-box mosque arcades (22-67 s): the Abbasid mosque, the Ziyadah and Bab Ibrahim annex courtyards, the
Ottoman rebuilding with small domes, 19 gates (39 arches), minarets 1 -> 4 -> 7 (BRIEF sections 2, 4, 5, 7, 10, 13;
docs/research/E_ottoman_mosque.md).

The plan comes only from lib/plan.py (revision of 20 Dec 2026, long axis EAST-WEST, plan not symmetrical): COURT (portico
face = courtyard edge), OUTER (outer face of the wall), ROWS (column rows: 4 on the east, 3 on the other sides), BAY_U/BAY_V
(36 bays on the north/south faces, 24 on the east/west), ZIYADAH, BAB_IBRAHIM, GATES, GATE_ARCH_W, COURT_DROP,
MINARETS_OTT, OTT_OUT. All in mosque axes (u ~ east, v ~ north), then plan.to_world. The wall is 1.2 m inside
OUTER, so an aisle = (DEPTH - 1.2) / ROWS = 3.6 m (3.7 m on the east). The courtyard contents (floor, stone paths, lamp posts,
courtyard buildings) belong to the courtyard module; this module puts nothing inside the courtyard (only the 0.4 m
portico floor/roof lip in front of the front column row).

  Abbasid   : 22.6-26 s. Marble columns, round arches parallel to the courtyard face, flat wooden roof, stone walls, 19 gates
              (positions from plan.GATES) with round arches and no steps. al-Mansur 22.6-23.6 s (west S->N, then north
              W->E, northwest minaret 23.5 s), al-Mahdi 24-25.3 s (east N->S, then south E->W, northeast/southeast/southwest
              minarets 25.2/25.4/25.6 s). The growth follows the wave of early-module houses that
              sink from the inside outwards (the early schedule formula is copied in _clear_abb), so the courtyard face grows
              before the outer wall. Ziyadah annex courtyard (north) at 26.0 s, Bab Ibrahim (west) at 26.6 s, each
              a one-aisle portico on three sides: before that the main wall has ordinary gates on that footprint,
              afterwards a wide arched opening leads from the main portico to the annex courtyard.
  Ottoman   : 30-34 s, sector by sector from the west, running along north and south and ending in the east: the
              Abbasid part sinks (30.0-32.2), the Ottoman part grows (30.5-32.7: 0.3 m portico floor, slender columns, 1.2 m
              octagonal piers every 4 bays in all rows, tall pointed arches in both directions, roof, outer
              wall), then one low dome with a pointed tip per bay, front row first (31.1-33.8).
              19 gates: the opening is divided by narrow piers into n pointed arches (width n x GATE_ARCH_W), a portal frame
              projecting from and taller than the wall with a parapet, a threshold at street level (COURT_DROP per side) that
              projects 1.5 m outwards, and steps down to the portico floor; no door leaves. The ziyadah and
              ibrahim gates are in the outer walls of the annex courtyards. 7 minarets (MINARETS_OTT) on the wall line: 4 replace
              the Abbasid corner minarets when their sector is rebuilt, ziyadah follows the north sector, qaitbay 34.6 s,
              sulaimaniyah 35.3 s (complete at 36.5 s).
              Removal: annex courtyards at 51.6 s; outer wall, gates, stairs and minarets 52.0-53.7 s (clockwise
              from the Mas'a side; the first Saudi gallery attaches to the portico, which is now open on its outer side with
              pilasters); domes 66.0-66.55 s, then the portico 66.3-67.2 (plan.OTT_OUT, mataf expansion).
Camera path 28.7-34 s (lib/camera): from the courtyard (31.0 s, 4 m high) the camera crosses the east portico face at
about 31.7 s at a height of about 9 m (local u 80, v -13; the 8.6 m flat Abbasid roof still stands, closest distance 0.5 m) and
the east wall at about 32.2 s at a height of about 18 m (v -21). The east Ottoman portico only grows at 32.7 s, its domes at 33.3 s.
Built with direct vertex arrays (without thousands of temporary objects), grouped by (t_in, t_out).

Figures graded C (reasoned estimates): wall 1.2 m; Abbasid columns 5 m, roof 8.0-8.6 m, wall 9.4 m;
Ottoman columns 5.9 m, arch springing 6.5 m, roof 9.3-9.8 m, domes r about 1.5 m, height 0.78 r + pointed tip,
wall 10.4-11.5 m (house frontage, alternating heights), gate portal 12.4 m; Abbasid minarets 28-32 m; annex courtyard
aisle 4.4 m; steps 0.16 x 0.32 m.
"""
import math, random
import bpy, bmesh
from lib import era, plan
from lib.mats import M

NAME = 'arcades'
SEED = 7541
Q = 0.1                                   # time step for grouping objects (film seconds)

CT, OU = plan.COURT, plan.OUTER
A, O = plan.ABBASID, plan.OTTOMAN
ZI, BI = plan.ZIYADAH, plan.BAB_IBRAHIM
WT = 1.2                                  # outer wall thickness, inwards from plan.OUTER (C)
ANNEX_AISLE = 4.4                         # aisle of the annex courtyard porticoes (C)

AB = dict(floor=0.0, col_r=0.30, col_top=5.0, imp=0.8, spring=5.4, band_top=8.0, band_t=0.6,
          roof=((8.0, 8.25, 'wood'), (8.25, 8.6, 'plaster')), arch='round', rise_f=1.0, parallel_only=True,
          band_mat='plaster', col_mat='marble', pier_mat='plaster', floor_mat='stone_yellow',
          wall_mat='stone_yellow', wall_h=9.4, wall_dh=(0.0, 0.0), pier_every=0, pier_r=0.6, pier_imp=1.3,
          pilaster=(0.6, 0.35), arcade_pier=1.1,
          gate=dict(pw=0.9, po=0.3, pp=0.7, spring=4.4, top=10.0, cornice=False, steps=False, rise_f=1.0,
                    kind='round'))
OT = dict(floor=0.3, col_r=0.27, col_top=5.9, imp=0.8, spring=6.5, band_top=9.3, band_t=0.6,
          roof=((9.3, 9.8, 'plaster'),), arch='pointed', rise_f=1.3, parallel_only=False,
          band_mat='stone_yellow', col_mat='marble', pier_mat='plaster', floor_mat='stone_yellow',
          wall_mat='stone_yellow', wall_h=10.6, wall_dh=(-0.2, 0.9), pier_every=4, pier_r=0.66, pier_imp=1.45,
          pilaster=(0.7, 0.45), arcade_pier=1.1, dome_gap=0.3, drum_h=0.3, dome_hf=0.78, dome_tip=0.12,
          gate=dict(pw=1.1, po=0.6, pp=0.7, spring=4.8, top=12.4, cornice=True, steps=True, rise_f=1.3,
                    kind='pointed'))
ROOF_TOP_OT = OT['roof'][-1][1]

T_ABB_OUT = 0.45                          # Abbasid part sinks
T_OTT_IN, D_OTT_IN = 0.5, 0.55            # Ottoman part grows at T+0.5 over 0.55
T_DOME, D_DOME, T_ROW = 1.1, 0.3, 0.06    # domes start at T+1.1, each row outwards +0.06
REB = O['t1'] - O['t0'] - 1.8             # span of the west -> east rebuilding (2.2 s)
T_ANNEX_OUT = 51.6                        # north/west Ottoman annexes are gone before the Saudi gallery (52 s)
T_WALL_OUT, D_WALL_OUT = 52.0, 1.2        # outer wall + gates: clockwise from the east, 52.0-53.2 s (+0.5)
T_MIN_OUT = 52.0                          # Ottoman minarets: 52.0 + 0.2 k
T_OTT_GONE = plan.OTT_OUT['t0']           # domes sink 66.0-66.6; portico 66.3-67.2
T_MIN_IN_LATE = dict(qaitbay=34.6, sulaimaniyah=35.3)   # added minarets after the portico is complete, finished at 36.5 s (C)

UC, VC = (CT['u0'] + CT['u1']) / 2, (CT['v0'] + CT['v1']) / 2
HU, HV = (OU['u1'] - OU['u0']) / 2, (OU['v1'] - OU['v0']) / 2


def L(u, v):
    return plan.to_world(u, v)


def _theta(u, v):
    return math.atan2((v - VC) / HV, (u - UC) / HU)


def T_rebuild(u, v):
    """Time at which sector (u, v) is replaced by Ottoman: 30.0 s in the west -> 32.2 s in the east, north and south together."""
    return O['t0'] + REB * (1 - abs(_theta(u, v)) / math.pi)


def T_ott_out(u, v):
    """The domes of sector (u, v) start to sink: 66.0 s in the west -> 66.3 s in the east; the portico follows 0.3 s later."""
    return T_OTT_GONE + 0.3 * (1 - abs(_theta(u, v)) / math.pi)


def T_wall_out(u, v):
    """The outer wall of sector (u, v) sinks: clockwise starting on the Mas'a (east) side, 52.0-53.2 s."""
    return T_WALL_OUT + D_WALL_OUT * ((-_theta(u, v)) % (2 * math.pi)) / (2 * math.pi)


def _q(t, step=Q):
    return None if t is None else round(round(t / step) * step, 3)


# ---------------------------------------------------------------- mesh container

def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


class MB:
    """A set of world vertices/faces with a material name per face."""
    def __init__(self):
        self.v, self.f, self.m = [], [], []

    def _add(self, verts, faces, mat):
        o = len(self.v); self.v.extend(verts)
        self.f.extend(tuple(o + i for i in fc) for fc in faces); self.m.extend([mat] * len(faces))

    def prism(self, poly, z0, z1, mat):
        if _area(poly) < 0:
            poly = poly[::-1]
        n = len(poly)
        verts = [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
        faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self._add(verts, faces, mat)

    def rect(self, u0, u1, v0, v1, z0, z1, mat):
        self.prism([L(u0, v0), L(u1, v0), L(u1, v1), L(u0, v1)], z0, z1, mat)

    def boxc(self, u, v, du, dv, z0, z1, mat):
        self.rect(u - du / 2, u + du / 2, v - dv / 2, v + dv / 2, z0, z1, mat)

    def sbox(self, P, s0, s1, o0, o1, z0, z1, mat):
        """Box in the wall frame P(s along the wall, o outwards)."""
        self.prism([L(*P(s0, o0)), L(*P(s1, o0)), L(*P(s1, o1)), L(*P(s0, o1))], z0, z1, mat)

    def cyl(self, x, y, r, z0, z1, mat, seg=8, r1=None, phase=0.0):
        r1 = r if r1 is None else r1
        an = [phase + 2 * math.pi * k / seg for k in range(seg)]
        bot = [(x + r * math.cos(a), y + r * math.sin(a), z0) for a in an]
        if r1 < 1e-4:
            verts = bot + [(x, y, z1)]
            faces = [tuple(range(seg - 1, -1, -1))] + [(k, (k + 1) % seg, seg) for k in range(seg)]
        else:
            verts = bot + [(x + r1 * math.cos(a), y + r1 * math.sin(a), z1) for a in an]
            faces = [tuple(range(seg - 1, -1, -1)), tuple(range(seg, 2 * seg))]
            faces += [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)]
        self._add(verts, faces, mat)

    def dome(self, x, y, r, z0, mat, seg=10, rings=4, hf=1.0, tip=0.0):
        """Dome: height hf * r, apex raised by tip * r (pointed)."""
        verts, faces = [], []
        for k in range(rings):
            a = 0.5 * math.pi * k / rings; rr = r * math.cos(a); z = z0 + hf * r * math.sin(a)
            verts += [(x + rr * math.cos(2 * math.pi * i / seg), y + rr * math.sin(2 * math.pi * i / seg), z)
                      for i in range(seg)]
        verts.append((x, y, z0 + (hf + tip) * r)); top = len(verts) - 1
        for k in range(rings - 1):
            for i in range(seg):
                a0, a1 = k * seg + i, k * seg + (i + 1) % seg
                faces.append((a0, a1, a1 + seg, a0 + seg))
        b = (rings - 1) * seg
        faces += [(b + i, b + (i + 1) % seg, top) for i in range(seg)]
        faces.append(tuple(range(seg - 1, -1, -1)))
        self._add(verts, faces, mat)
        return z0 + (hf + tip) * r

    def band(self, a, b, outline, thick, mat):
        """Upright slab from world point a to b; outline [(s, z)] with s the distance from a."""
        dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy)
        ux, uy = dx / ln, dy / ln; nx, ny = -uy * thick / 2, ux * thick / 2
        n = len(outline)
        verts = [(a[0] + ux * s + nx, a[1] + uy * s + ny, z) for s, z in outline]
        verts += [(a[0] + ux * s - nx, a[1] + uy * s - ny, z) for s, z in outline]
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        self._add(verts, faces, mat)


def _arch_curve(s0, s1, zs, rise, kind, n=6):
    """Arch points from the right foot (s1) over the apex to the left foot (s0)."""
    h = (s1 - s0) / 2; c = (s0 + s1) / 2
    if kind == 'round' or rise <= h * 1.001:
        return [(c + h * math.cos(math.pi * k / (2 * n)), zs + rise * math.sin(math.pi * k / (2 * n)))
                for k in range(2 * n + 1)]
    rho = (h * h + rise * rise) / (2 * h)
    pa = math.acos((rho - h) / rho)
    right = [(c + h - rho + rho * math.cos(pa * k / n), zs + rho * math.sin(pa * k / n)) for k in range(n + 1)]
    left = [(c - h + rho + rho * math.cos(math.pi - pa + (pa * k / n)), zs + rho * math.sin(math.pi - pa + pa * k / n))
            for k in range(1, n + 1)]
    return right + left


def _openings_outline(ln, zs, zt, spans, kind, rise_f):
    """Outline of an arched slab of length ln, from the base zs to the top zt, with arched openings in
    the spans [(sa, sb)] (in increasing order, 0 <= sa < sb <= ln)."""
    pts = [(0.0, zt), (ln, zt), (ln, zs)]
    for sa, sb in reversed(spans):
        h = (sb - sa) / 2
        rise = min(h * rise_f, zt - zs - 0.35)
        pts += [(sb, zs)] + _arch_curve(sa, sb, zs, rise, kind) + [(sa, zs)]
    pts.append((0.0, zs))
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-4 or abs(p[1] - out[-1][1]) > 1e-4:
            out.append(p)
    if abs(out[0][0] - out[-1][0]) < 1e-4 and abs(out[0][1] - out[-1][1]) < 1e-4:
        out.pop()
    return out


class Groups:
    """MB per (label, t_in, t_out, dur_in, dur_out, base_z) -> one object with a common lifetime."""
    def __init__(self):
        self.d = {}

    def mb(self, label, t_in, t_out, dur_in, dur_out, base_z=0.0):
        k = (label, t_in, t_out, dur_in, dur_out, base_z)
        if k not in self.d:
            self.d[k] = MB()
        return self.d[k]

    def emit(self, coll):
        out = []
        for k in sorted(self.d, key=lambda k: (k[0], -1 if k[1] is None else k[1], 999 if k[2] is None else k[2])):
            label, t_in, t_out, di, do, bz = k
            if not self.d[k].v:
                continue
            nm = f'{label}_{t_in:05.2f}' + ('' if t_out is None else f'_{t_out:05.2f}')
            ob = _make(nm, self.d[k], coll, bz)
            era.span(ob, t_in, t_out, 'grow', 'sink', di, do)
            out.append(ob)
        return out


def _make(name, mb, coll, base_z=0.0):
    xs = [p[0] for p in mb.v]; ys = [p[1] for p in mb.v]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - cx, y - cy, z - base_z) for x, y, z in mb.v], [], mb.f)
    names = list(dict.fromkeys(mb.m)); idx = {n: i for i, n in enumerate(names)}
    for n in names:
        me.materials.append(M(n))
    me.polygons.foreach_set('material_index', [idx[n] for n in mb.m])
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free(); me.update()
    ob = bpy.data.objects.new(name, me); ob.location = (cx, cy, base_z)
    coll.objects.link(ob)
    return ob


# ---------------------------------------------------------------- portico ring

def _lines(lo, ca, cb, hi, na, nb, n_mid):
    """Grid lines: lo (inner face of the wall) -> ca (courtyard edge) in na aisles, ca -> cb in n_mid bays,
    cb -> hi in nb aisles. Returns (lines, index of ca, index of cb)."""
    ls = [lo + (ca - lo) * i / na for i in range(na)]
    ls += [ca + (cb - ca) * k / n_mid for k in range(n_mid)]
    ls += [cb + (hi - cb) * i / nb for i in range(nb + 1)] if nb else [cb]
    return ls, na, na + n_mid


def _in_gaps(s, gaps, pad):
    return any(g0 - pad < s < g1 + pad for g0, g1 in gaps)


def ring(G, D, U, V, rows, n_u, n_v, key, dkey=None, pil='WESN', ends='WESN', gaps=None, stats=None):
    """Porticoes around a courtyard. U = (inner face of the west wall, west courtyard edge, east courtyard edge, inner
    face of the east wall), V likewise for south/north. rows {W,E,S,N} = number of aisles; n_u/n_v = bays along the courtyard
    face. key(u, v) / dkey(u, v, row) -> Groups key for the structure / the domes. pil = sides with pilasters on the wall
    face; ends = sides that have supports on the boundary line (pilasters, or the wide-opening piers made by the wall);
    gaps {side: [(s0, s1)]} = spans without supports (gate openings, minarets)."""
    ul, iua, iub = _lines(*U, rows['W'], rows['E'], n_u)
    vl, jva, jvb = _lines(*V, rows['S'], rows['N'], n_v)
    nu, nv = len(ul) - 1, len(vl) - 1
    gaps = gaps or {}
    F = D['floor']; lip = 0.4

    def cell(i, j):
        return 0 <= i < nu and 0 <= j < nv and (i < iua or i >= iub or j < jva or j >= jvb)

    def court(i, j):
        return 0 <= i < nu and 0 <= j < nv and not cell(i, j)

    def row_of(i, j):
        r = [iua - 1 - i] if i < iua else []
        r += [i - iub] if i >= iub else []
        r += [jva - 1 - j] if j < jva else []
        r += [j - jvb] if j >= jvb else []
        return max(r)

    def is_pier(i, j):
        pe = D['pier_every']
        if not pe:
            return False
        if iua <= i <= iub and (j <= jva or j >= jvb):
            k = i - iua; return k % pe == 0 or i == iub
        if jva <= j <= jvb and (i <= iua or i >= iub):
            k = j - jva; return k % pe == 0 or j == jvb
        return False

    # bays: portico floor, roof, dome
    for i in range(nu):
        for j in range(nv):
            if not cell(i, j):
                continue
            uc, vc = (ul[i] + ul[i + 1]) / 2, (vl[j] + vl[j + 1]) / 2
            u0 = ul[i] - (lip if court(i - 1, j) else 0); u1 = ul[i + 1] + (lip if court(i + 1, j) else 0)
            v0 = vl[j] - (lip if court(i, j - 1) else 0); v1 = vl[j + 1] + (lip if court(i, j + 1) else 0)
            mb = G.mb(*key(uc, vc))
            for z0, z1, m in D['roof']:
                mb.rect(u0, u1, v0, v1, z0, z1, m)
            if F > 0:
                mb.rect(u0, u1, v0, v1, 0.0, F, D['floor_mat'])
            if dkey:
                r = min(ul[i + 1] - ul[i], vl[j + 1] - vl[j]) / 2 - D['dome_gap']
                x, y = L(uc, vc); zr = D['roof'][-1][1]
                md = G.mb(*dkey(uc, vc, row_of(i, j)))
                md.cyl(x, y, r + 0.08, zr, zr + D['drum_h'], 'dome_white', seg=8, phase=math.radians(plan.ROT + 22.5))
                apex = md.dome(x, y, r, zr + D['drum_h'], 'dome_white', rings=5, hf=D['dome_hf'], tip=D['dome_tip'])
                md.cyl(x, y, 0.05, apex - 0.05, apex + 0.3, 'plaster', seg=4, r1=0.0)
                if stats is not None:
                    stats['domes'] = stats.get('domes', 0) + 1
    # columns and piers
    sup = {}
    for i in range(1, nu):
        for j in range(1, nv):
            if not any(cell(i - a, j - b) for a in (0, 1) for b in (0, 1)):
                continue
            u, v = ul[i], vl[j]; mb = G.mb(*key(u, v)); x, y = L(u, v)
            if is_pier(i, j):
                mb.cyl(x, y, D['pier_r'], F, D['spring'] - 0.4, D['pier_mat'], seg=8,
                       phase=math.radians(plan.ROT + 22.5))
                mb.boxc(u, v, D['pier_imp'], D['pier_imp'], D['spring'] - 0.4, D['spring'], D['band_mat'])
                sup[(i, j)] = D['pier_imp'] / 2
            else:
                mb.cyl(x, y, D['col_r'], F, D['col_top'], D['col_mat'], seg=8)
                mb.boxc(u, v, D['imp'], D['imp'], D['col_top'], D['spring'], D['band_mat'])
                sup[(i, j)] = D['imp'] / 2
            if stats is not None:
                stats['piers' if is_pier(i, j) else 'cols'] = stats.get('piers' if is_pier(i, j) else 'cols', 0) + 1
    # supports on the boundary line: pilasters on the inner wall face (or wide-opening piers, made by the wall)
    pw, pd = D['pilaster']
    for side in ends:
        if side in 'SN':
            j = 0 if side == 'S' else nv; sg = 1 if side == 'S' else -1
            pts = [(i, j, ul[i]) for i in range(1, nu)]
        else:
            i = 0 if side == 'W' else nu; sg = 1 if side == 'W' else -1
            pts = [(i, j, vl[j]) for j in range(1, nv)]
        for i, j, s in pts:
            if _in_gaps(s, gaps.get(side, ()), pw / 2 + 0.15):
                continue
            sup[(i, j)] = pw / 2 if side in pil else D['arcade_pier'] / 2
            if side in pil:
                u, v = ul[i], vl[j]
                if side in 'SN':
                    G.mb(*key(u, v)).rect(u - pw / 2, u + pw / 2, min(v, v + sg * pd), max(v, v + sg * pd),
                                          F, D['spring'], D['wall_mat'])
                else:
                    G.mb(*key(u, v)).rect(min(u, u + sg * pd), max(u, u + sg * pd), v - pw / 2, v + pw / 2,
                                          F, D['spring'], D['wall_mat'])
    # arches: every grid segment between two supports that borders a portico bay
    for is_u in (True, False):
        fixed, along = (ul, vl) if is_u else (vl, ul)
        n_al = nv if is_u else nu
        for fi in range(1, len(fixed) - 1):
            if D['parallel_only']:
                if is_u and iua < fi < iub:
                    continue
                if not is_u and jva < fi < jvb:
                    continue
            c = fixed[fi]
            for k in range(n_al):
                p, q = ((fi, k), (fi, k + 1)) if is_u else ((k, fi), (k + 1, fi))
                if p not in sup or q not in sup:
                    continue
                if not ((cell(fi - 1, k) or cell(fi, k)) if is_u else (cell(k, fi - 1) or cell(k, fi))):
                    continue
                sa, sb = along[k], along[k + 1]
                a = L(c, sa) if is_u else L(sa, c); b = L(c, sb) if is_u else L(sb, c)
                mid = (c, (sa + sb) / 2) if is_u else ((sa + sb) / 2, c)
                ol = _openings_outline(sb - sa, D['spring'], D['band_top'], [(sup[p], sb - sa - sup[q])],
                                       D['arch'], D['rise_f'])
                G.mb(*key(*mid)).band(a, b, ol, D['band_t'], D['band_mat'])
    return ul, vl


# ---------------------------------------------------------------- walls, gates, wide openings

def _frame(side, f):
    """Wall frame: (s along the wall, o outwards from the outer face f) -> local (u, v)."""
    return {'E': lambda s, o: (f + o, s), 'W': lambda s, o: (f - o, s),
            'N': lambda s, o: (s, f + o), 'S': lambda s, o: (s, f - o)}[side]


def _gate(mb, D, P, c, n, drop):
    """A gate of n arches centred at s = c: portal frame, narrow piers, arched slab up to the top of the portal,
    threshold at street level (drop) and steps down to the portico floor. No door leaves."""
    g = D['gate']; W = n * plan.GATE_ARCH_W; pw, po, pp = g['pw'], g['po'], g['pp']
    ow = (W - (n - 1) * pp) / n
    zs = drop + g['spring']; top = g['top']; wm = D['wall_mat']
    s0 = c - W / 2
    for q0, q1 in ((s0 - pw, s0), (s0 + W, s0 + W + pw)):          # portal frame (projects outwards)
        mb.sbox(P, q0, q1, -WT - 0.15, po, 0.0, top, wm)
    spans = []
    for k in range(n):
        a = s0 + k * (ow + pp)
        spans.append((a - s0, a + ow - s0))
        if k:
            mb.sbox(P, a - pp, a, -WT, 0.1, 0.0, zs, wm)               # narrow pier dividing the opening
    oc = (-WT + 0.25) / 2
    mb.band(L(*P(s0, oc)), L(*P(s0 + W, oc)), _openings_outline(W, zs, top, spans, g['kind'], g['rise_f']),
            WT + 0.25, wm)
    if g['cornice']:                                                  # portal parapet, readable from the air
        mb.sbox(P, s0 - pw - 0.3, s0 + W + pw + 0.3, -WT - 0.3, po + 0.3, top, top + 0.35, 'plaster')
        for q in (s0 - pw / 2, s0 + W + pw / 2):
            mb.sbox(P, q - 0.4, q + 0.4, -WT / 2 - 0.4 + po / 2, -WT / 2 + 0.4 + po / 2, top + 0.35, top + 1.3,
                    'plaster')
    if g['steps'] and drop > D['floor']:
        mb.sbox(P, s0, s0 + W, -WT, 1.5, 0.0, drop, 'stone_yellow')        # threshold platform
        ns = max(1, round((drop - D['floor']) / 0.16)); rise = (drop - D['floor']) / ns
        for k in range(1, ns):                                              # steps down to the inside
            mb.sbox(P, s0, s0 + W, -WT - k * 0.32, -WT - (k - 1) * 0.32 + 0.01, 0.0, drop - k * rise, 'stone_yellow')


def _arcade(mb, D, P, s0, s1, piers):
    """Wide opening from the main portico to an annex courtyard: piers on the wall line, arches between them."""
    hw = D['arcade_pier'] / 2; zs = D['spring']; wm = D['wall_mat']
    spans, prev = [], s0
    for p in piers:
        mb.sbox(P, p - hw, p + hw, -WT, 0.0, 0.0, zs, wm)
        spans.append((prev - s0, p - hw - s0)); prev = p + hw
    spans.append((prev - s0, s1 - s0))
    mb.band(L(*P(s0, -WT / 2)), L(*P(s1, -WT / 2)),
            _openings_outline(s1 - s0, zs, D['wall_h'], spans, D['arch'], D['rise_f']), WT, wm)


def wall_side(G, D, key, side, f, a0, a1, openings, rnd, drop=0.0):
    """One wall side from a0 to a1 (along the wall) with its outer face at f. openings: dicts of kind 'gate'
    (s, n), 'arcade' (s0, s1, piers), or 'skip' (s0, s1: span left empty, built separately).
    Returns the opening spans [(s0, s1)]."""
    P = _frame(side, f); g = D['gate']
    cuts = []
    for op in openings:
        if op['kind'] == 'gate':
            hw = op['n'] * plan.GATE_ARCH_W / 2 + g['pw']
            if a0 < op['s'] < a1:
                cuts.append((op['s'] - hw, op['s'] + hw, op))
        elif op['s0'] >= a0 - 1e-6 and op['s1'] <= a1 + 1e-6:
            cuts.append((op['s0'], op['s1'], op))
    cuts.sort(key=lambda c: c[0])
    s = a0
    for c0, c1, _ in cuts + [(a1, a1, None)]:
        if c0 > s + 0.05:
            n = max(1, math.ceil((c0 - s) / 6.0))
            for k in range(n):
                q0, q1 = s + (c0 - s) * k / n, s + (c0 - s) * (k + 1) / n
                h = D['wall_h'] + rnd.uniform(*D['wall_dh'])
                G.mb(*key(*P((q0 + q1) / 2, -WT / 2))).sbox(P, q0, q1, -WT, 0.0, 0.0, h, D['wall_mat'])
        s = max(s, c1)
    for c0, c1, op in cuts:
        mb = G.mb(*key(*P((c0 + c1) / 2, -WT / 2)))
        if op['kind'] == 'gate':
            _gate(mb, D, P, op['s'], op['n'], drop)
        elif op['kind'] == 'arcade':
            _arcade(mb, D, P, op['s0'], op['s1'], op['piers'])
    return [(c0, c1) for c0, c1, _ in cuts]


def _gates_on(side):
    return [dict(kind='gate', key=g[0], s=g[2], n=g[3]) for g in plan.GATES if g[1] == side and g[4] is None]


def _main_walls(G, D, key, rnd, annex_ops, drop=True):
    """Main outer walls (E/W full length, N/S between them). annex_ops {side: [openings]} for the annex courtyard spans.
    Returns gaps {side: [(s0, s1)]} in along-wall coordinates."""
    gaps = {}
    spans = dict(E=(OU['v0'], OU['v1']), W=(OU['v0'], OU['v1']), N=(OU['u0'] + WT, OU['u1'] - WT),
                 S=(OU['u0'] + WT, OU['u1'] - WT))
    face = dict(E=OU['u1'], W=OU['u0'], N=OU['v1'], S=OU['v0'])
    for side in 'ESWN':
        ops = _gates_on(side) + annex_ops.get(side, [])
        gaps[side] = wall_side(G, D, key, side, face[side], *spans[side], ops, rnd,
                               plan.COURT_DROP[side] if drop else 0.0)
    return gaps


# ---------------------------------------------------------------- annex courtyards

def _annex_geom(which):
    """U/V lines, rows, bay counts and wall sides of an annex courtyard (all from plan.ZIYADAH/BAB_IBRAHIM)."""
    a = ANNEX_AISLE
    if which == 'ziyadah':
        U = (ZI['u0'] + WT, ZI['u0'] + WT + a, ZI['u1'] - WT - a, ZI['u1'] - WT)
        V = (ZI['v0'], ZI['v0'], ZI['v1'] - WT - a, ZI['v1'] - WT)
        rows = dict(W=1, E=1, S=0, N=1); main_side = 'N'
    else:
        U = (BI['u0'] + WT, BI['u0'] + WT + a, BI['u1'], BI['u1'])
        V = (BI['v0'] + WT, BI['v0'] + WT + a, BI['v1'] - WT - a, BI['v1'] - WT)
        rows = dict(W=1, E=0, S=1, N=1); main_side = 'W'
    n_u = max(1, round((U[2] - U[1]) / plan.BAY_U)); n_v = max(1, round((V[2] - V[1]) / plan.BAY_V))
    ul, _, _ = _lines(*U, rows['W'], rows['E'], n_u)
    vl, _, _ = _lines(*V, rows['S'], rows['N'], n_v)
    if which == 'ziyadah':      # wide opening in the main north wall, piers on the annex courtyard's u lines
        arc = dict(kind='arcade', s0=U[0], s1=U[3], piers=ul[1:-1])
    else:
        arc = dict(kind='arcade', s0=V[0], s1=V[3], piers=vl[1:-1])
    return dict(U=U, V=V, rows=rows, n_u=n_u, n_v=n_v, main_side=main_side, arcade=arc,
                pil={'ziyadah': 'WEN', 'ibrahim': 'WSN'}[which])


def _annex_walls(G, D, key, which, rnd, drop=True):
    g = plan.gate(which); side_drop = plan.COURT_DROP[g[1]] if drop else 0.0
    gate = [dict(kind='gate', key=g[0], s=g[2], n=g[3])]
    gaps = {}
    if which == 'ziyadah':
        wall_side(G, D, key, 'W', ZI['u0'], ZI['v0'], ZI['v1'], [], rnd)
        wall_side(G, D, key, 'E', ZI['u1'], ZI['v0'], ZI['v1'], [], rnd)
        gaps['N'] = wall_side(G, D, key, 'N', ZI['v1'], ZI['u0'] + WT, ZI['u1'] - WT, gate, rnd, side_drop)
    else:
        wall_side(G, D, key, 'S', BI['v0'], BI['u0'] + WT, BI['u1'], [], rnd)
        wall_side(G, D, key, 'N', BI['v1'], BI['u0'] + WT, BI['u1'], [], rnd)
        gaps['W'] = wall_side(G, D, key, 'W', BI['u0'], BI['v0'], BI['v1'], gate, rnd, side_drop)
    return gaps


# ---------------------------------------------------------------- schedule

def _clear_abb(u, v, reach=4.0):
    """The last time an early-module house around this point (+-reach m) starts to sink
    (formula of early._schedule: al-Mansur sector 60-250 degrees, radial 46-116 m, jitter and rounding to 0.2)."""
    best = 0.0
    for du in (-reach, 0.0, reach):
        for dv in (-reach, 0.0, reach):
            uu, vv = u + du, v + dv
            ang = math.degrees(math.atan2(vv, uu)) % 360
            t0 = A['t_mansur'] if 60 <= ang <= 250 else A['t_mahdi']
            f = min(1.0, max(0.0, (math.hypot(uu, vv) - 46) / 70))
            best = max(best, min(t0 + 1.4, t0 + 1.4 * f + 0.2))
    return best


def _abb_main_in(u, v):
    """Abbasid build order: west S->N, north W->E (al-Mansur); east N->S, south E->W (al-Mahdi; 0.9 s so they do not appear all at once),
    following the wave of early houses (grows when the house at that point starts to sink, inner part first);
    finished before ABBASID['t_done']."""
    fv = (v - OU['v0']) / (OU['v1'] - OU['v0'])
    if u <= CT['u0'] + 1e-3:
        t = A['t_mansur'] + 0.6 * fv
    elif u >= CT['u1'] - 1e-3:
        t = A['t_mahdi'] + 0.9 * (1 - fv)
    else:
        fu = (u - CT['u0']) / (CT['u1'] - CT['u0'])
        t = A['t_mansur'] + 0.4 + 0.6 * fu if v > VC else A['t_mahdi'] + 0.40 + 0.90 * fu
    return min(max(t, _clear_abb(u, v) - 0.1), A['t_done'] - 0.7)


def _abb_key(t_in, u, v, dur_in=0.7, t_out=None):
    return ('abbasiyah', _q(t_in), _q(T_rebuild(u, v)) if t_out is None else _q(t_out), dur_in, T_ABB_OUT)


def _ott_key(u, v, t_out=None, label='utsmani', d_out=0.6):
    t_out = _q(T_ott_out(u, v) + 0.3) if t_out is None else t_out
    return (label, _q(_q(T_rebuild(u, v)) + T_OTT_IN), t_out, D_OTT_IN, d_out)


def _dome_key(u, v, row, t_out=None, label='kubah'):
    t_out = _q(T_ott_out(u, v)) if t_out is None else t_out
    return (label, _q(_q(T_rebuild(u, v)) + T_DOME + T_ROW * row, 0.05), t_out, D_DOME, 0.25, ROOF_TOP_OT)


def _ott_wall_key(u, v):
    return ('dinding_utsmani', _q(_q(T_rebuild(u, v)) + T_OTT_IN), _q(T_wall_out(u, v)), D_OTT_IN, 0.5)


# ---------------------------------------------------------------- minarets

def minaret_abb(mb, u, v, H, b=4.6):
    k = b / 5.4
    mb.boxc(u, v, b, b, 0.0, 10.2, 'stone_yellow')
    mb.boxc(u, v, 3.8 * k, 3.8 * k, 10.2, H - 4.2, 'stone_yellow')
    mb.boxc(u, v, 4.9 * k, 4.9 * k, H - 4.2, H - 3.8, 'plaster')
    for i in range(4):                                     # toothed crown: 4 merlons per side
        s = (-1.95 + 1.3 * i) * k
        for du, dv in ((s, -2.2 * k), (s, 2.2 * k), (-2.2 * k, s), (2.2 * k, s)):
            mb.boxc(u + du, v + dv, 0.55 * k, 0.55 * k, H - 3.8, H - 2.9, 'plaster')
    mb.boxc(u, v, 2.4 * k, 2.4 * k, H - 3.8, H - 1.1, 'stone_yellow')
    x, y = L(u, v)
    mb.cyl(x, y, 1.5 * k, H - 1.1, H, 'plaster', seg=4, r1=0.0, phase=math.radians(plan.ROT + 45))


def minaret_ott(mb, u, v, H, small=False):
    """Ottoman minaret: square base, octagonal transition, tapering round shaft, 2-3 balconies, conical cap
    with a pointed finial (Khalili reference painting, 1880 photograph)."""
    s = 0.78 if small else 1.0
    x, y = L(u, v); ph = math.radians(plan.ROT + 22.5)
    zb = 0.26 * H
    mb.boxc(u, v, 4.8 * s, 4.8 * s, 0.0, zb, 'stone_yellow')
    mb.cyl(x, y, 2.5 * s, zb, zb + 1.6 * s, 'stone_yellow', seg=8, phase=ph)
    balc = [0.50, 0.68, 0.82] if H >= 38 else [0.58, 0.78]
    r = 1.6 * s; z = zb + 1.6 * s
    for f in balc:
        zf = f * H
        mb.cyl(x, y, r, z, zf, 'plaster', seg=12, r1=r * 0.96)
        mb.cyl(x, y, r + 0.45 * s, zf - 0.35, zf, 'stone_yellow', seg=12, r1=r + 0.85 * s)   # corbel
        mb.cyl(x, y, r + 0.85 * s, zf, zf + 0.9, 'stone_yellow', seg=12)                      # balcony + railing
        r *= 0.84; z = zf + 0.9
    z_cap = 0.88 * H
    mb.cyl(x, y, r, z, z_cap, 'plaster', seg=12, r1=r * 0.96)
    mb.cyl(x, y, r + 0.18, z_cap, 0.975 * H, 'stone_dark', seg=12, r1=0.0)                    # conical cap
    mb.cyl(x, y, 0.09, 0.95 * H, H, 'gold', seg=4, r1=0.0)                                   # pointed finial
    mb.cyl(x, y, 0.22, 0.965 * H, 0.975 * H + 0.35, 'gold', seg=6, r1=0.05)


def _one(name, coll, fn, *a, **kw):
    mb = MB(); fn(mb, *a, **kw); return _make(name, mb, coll)


# ---------------------------------------------------------------- build

def build(scene):
    coll = bpy.data.collections.get(NAME) or bpy.data.collections.new(NAME)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    rnd = random.Random(SEED)
    G = Groups()
    st_main, st_anx = {}, {}
    U_main = (OU['u0'] + WT, CT['u0'], CT['u1'], OU['u1'] - WT)
    V_main = (OU['v0'] + WT, CT['v0'], CT['v1'], OU['v1'] - WT)
    rows_main = dict(W=plan.ROWS['W'], E=plan.ROWS['E'], S=plan.ROWS['S'], N=plan.ROWS['N'])
    n_u, n_v = round((CT['u1'] - CT['u0']) / plan.BAY_U), round((CT['v1'] - CT['v0']) / plan.BAY_V)
    anx = {w: _annex_geom(w) for w in ('ziyadah', 'ibrahim')}
    anx_t = dict(ziyadah=ZI['t'], ibrahim=BI['t'])
    main_face = dict(N=OU['v1'], W=OU['u0'])

    # --- main Abbasid mosque (22-26 s): walls with 19 round-arched gates, flat-roofed porticoes
    def abb_main(u, v):
        return _abb_key(_abb_main_in(u, v), u, v)
    skip = {X['main_side']: [dict(kind='skip', s0=X['arcade']['s0'], s1=X['arcade']['s1'])] for X in anx.values()}
    gaps_abb = _main_walls(G, AB, abb_main, random.Random(SEED + 1), skip, drop=False)
    for w, X in anx.items():     # annex courtyard footprint: ordinary gates until the annex is built, then openings
        side, arc, t_an, g = X['main_side'], X['arcade'], anx_t[w], plan.gate(w)
        pre = lambda u, v, t_an=t_an: _abb_key(_abb_main_in(u, v), u, v, t_out=t_an)
        post = lambda u, v, t_an=t_an: _abb_key(t_an, u, v, 0.5)
        wall_side(G, AB, pre, side, main_face[side], arc['s0'], arc['s1'], [dict(kind='gate', s=g[2], n=g[3])], rnd)
        wall_side(G, AB, post, side, main_face[side], arc['s0'], arc['s1'], [arc], rnd)
    ring(G, AB, U_main, V_main, rows_main, n_u, n_v, abb_main, gaps=gaps_abb)
    # --- Abbasid annexes: Ziyadah (north, 26.0 s) and Bab Ibrahim (west, 26.6 s)
    for w, X in anx.items():
        if w == 'ziyadah':
            frac = lambda u, v: (u - ZI['u0']) / (ZI['u1'] - ZI['u0'])
        else:
            frac = lambda u, v: (v - BI['v0']) / (BI['v1'] - BI['v0'])
        key = lambda u, v, t_an=anx_t[w], frac=frac: _abb_key(t_an + 0.5 * frac(u, v), u, v, 0.5)
        gaps = _annex_walls(G, AB, key, w, rnd, drop=False)
        ring(G, AB, X['U'], X['V'], X['rows'], X['n_u'], X['n_v'], key, pil=X['pil'], gaps=gaps)

    # --- main Ottoman mosque (30-34 s): outer walls and 19 gates, domed porticoes
    ott_ops = {X['main_side']: [X['arcade']] for X in anx.values()}
    gaps_ott = _main_walls(G, OT, _ott_wall_key, random.Random(SEED + 4), ott_ops, drop=True)
    for nm, side, pos, H in plan.MINARETS_OTT:          # minarets stand in the wall: no pilasters/arches there
        gaps_ott[side].append((pos - 2.5, pos + 2.5))
    ring(G, OT, U_main, V_main, rows_main, n_u, n_v, _ott_key, _dome_key, gaps=gaps_ott, stats=st_main)
    # --- Ottoman-era annexes, removed before the Saudi gallery
    for w, X in anx.items():
        key = lambda u, v: _ott_key(u, v, T_ANNEX_OUT + 0.25, 'utsmani_tambahan')
        dkey = lambda u, v, r: _dome_key(u, v, r, T_ANNEX_OUT, 'kubah_tambahan')
        gaps = _annex_walls(G, OT, key, w, rnd, drop=True)
        ring(G, OT, X['U'], X['V'], X['rows'], X['n_u'], X['n_v'], key, dkey, pil=X['pil'], gaps=gaps, stats=st_anx)
    G.emit(coll)

    # --- Abbasid minarets at the four corners: 1 (al-Mansur, northwest) -> 4 (al-Mahdi); replaced when their sector is
    #     rebuilt. The 4.6 m base is partly inside the wall corner (the southeast corner stays west of the Mas'a lane).
    #     The northwest one waits for the al-Mansur wall at that corner (about 23.5 s); the other three follow clockwise
    #     after the corner houses (early al-Mahdi wave, 25.4 s) start to sink.
    corners = [('barat_laut', OU['u0'], OU['v1'], None), ('timur_laut', OU['u1'], OU['v1'], 25.2),
               ('tenggara', OU['u1'], OU['v0'], 25.4), ('barat_daya', OU['u0'], OU['v0'], 25.6)]
    for nm, cu, cv, t in corners:
        u = cu + (1.6 if cu == OU['u0'] else -1.6); v = cv + (1.6 if cv == OU['v0'] else -1.6)
        ob = _one('menara_abbasiyah_' + nm, coll, minaret_abb, u, v, rnd.uniform(28.0, 32.0), b=4.6)
        t = _q(_abb_main_in(u, v) + 0.2) if t is None else t
        era.span(ob, t, _q(T_rebuild(u, v)), 'grow', 'sink', 0.8, T_ABB_OUT)
    # --- 7 Ottoman minarets (plan.MINARETS_OTT) on the outer wall line; removed 52.0-53.2 s
    for k, (nm, side, pos, H) in enumerate(plan.MINARETS_OTT):
        u, v = plan.wall_point(side, pos, -WT / 2)
        ob = _one('menara_utsmani_' + nm, coll, minaret_ott, u, v, H, small=(nm == 'qaitbay'))
        t_in = T_MIN_IN_LATE.get(nm, _q(T_rebuild(u, v)) + 0.6)
        era.span(ob, t_in, T_MIN_OUT + 0.2 * k, 'grow', 'sink', 1.2 if nm in T_MIN_IN_LATE else 1.0, 0.6)
    print(f'[arcades] main Ottoman: {st_main.get("domes", 0)} domes, {st_main.get("cols", 0)} columns, '
          f'{st_main.get("piers", 0)} piers; annexes {st_anx.get("domes", 0)} domes', flush=True)

