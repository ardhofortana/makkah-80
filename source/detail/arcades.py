"""Mosque arcades, final quality (stage 5, 22-67 s): the Abbasid mosque, the Ziyadah and Bab Ibrahim annex courtyards,
the domed Ottoman rebuilding, 19 gates (39 arches), minarets 1 -> 4 -> 7. Full replacement for greybox/arcades.py.

Plan, schedule, heights and growth order are IMPORTED from greybox.arcades (AB, OT, T_rebuild, _ott_key, _dome_key,
_ott_wall_key, _abb_key, _abb_main_in, _annex_geom, _gates_on, _lines, ...), not copied. Only the form is new:

  - all repeated parts are instances of prototypes (detail/arcades_parts.py): 3 + 4 column variants, 2 octagonal pier
    variants, courtyard-face arches and inner arches per bay length and support, 6 dome variants, roof bays per
    size, gates per (arch, height difference, style), windows, oil lamps, medallions;
  - one point object (Geometry Nodes 'arcades_sebar') per greybox time key (t_in, t_out), with era.span on that
    object: the object's Z scale grows and sinks all its instances, hide_render hides them. No frame
    handlers and no external files;
  - outer walls, floors and minarets are ordinary meshes per the same time key.

Camera distance (computed from lib/camera): the camera flies BACKWARDS over the east portico (courtyard face at 31.97 s at
a height of 13.4 m; outer wall at 32.43 s at 22.4 m) while looking west, so what is visible at 30.5-32.6 s is
the west, north and south porticoes at 97-135 m (about 35 pixels/m at 4K). The east portico only enters the frame from below at
32.7 s (35 m, while still growing). The other closest dome: 61.5 s, 41 m (about 95 pixels/m). No part of this module
is closer than 3.4 m to the lens (31.92 s, the face of the east Abbasid portico below the camera, out of frame).

Point attributes: pid (prototype index), rz, scl, col_var (0-1, instance colour picker for detail/materials.py).
"""
import math, random
import bpy
from lib import era, plan
from greybox import arcades as GB
from detail import arcades_parts as AP
from detail.arcades_parts import Bag, Protos

NAME = 'arcades'
SEED = GB.SEED
CT, OU, ZI, BI, WT = GB.CT, GB.OU, GB.ZI, GB.BI, GB.WT
AB, OT = GB.AB, GB.OT
L = GB.L
ROT = math.radians(plan.ROT)
ARAH = {'E': 0.0, 'N': 0.5 * math.pi, 'W': math.pi, 'S': 1.5 * math.pi}      # outward direction of each side (mosque axes)


def _rz(a):
    """Instance rotation so that the prototype's +y faces direction a (radians, mosque axes)."""
    return a - 0.5 * math.pi + ROT


class Site:
    """Instance points and ordinary meshes per greybox key (label, t_in, t_out, dur_in, dur_out[, base_z])."""

    def __init__(self, protos):
        self.pr, self.pts, self.bag = protos, {}, {}
        self.rnd = random.Random(SEED + 77)

    def put(self, key, name, fn, u, v, z=0.0, a=0.0, scl=(1.0, 1.0, 1.0), props=None, var=None):
        x, y = L(u, v)
        self.pts.setdefault(key, []).append((x, y, z, _rz(a), scl, self.pr.get(name, fn, props),
                                             0.001 + 0.998 * (self.rnd.random() if var is None else var)))

    def mesh(self, key):
        return self.bag.setdefault(key, Bag())

    def emit(self, coll):
        ng = self.pr.group(); out = []
        order = lambda k: (k[0], -1 if k[1] is None else k[1], 999 if k[2] is None else k[2])
        for k in sorted(set(self.pts) | set(self.bag), key=order):
            label, t_in, t_out, di, do = k[:5]; bz = k[5] if len(k) > 5 else 0.0
            nm = f'{label}_{t_in:05.2f}' + ('' if t_out is None else f'_{t_out:05.2f}')
            P = self.pts.get(k); B = self.bag.get(k)
            if P:
                c = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P), bz)
                out.append(era.span(AP.points_object('inst_' + nm, P, ng, coll, c), t_in, t_out, 'grow', 'sink', di, do))
            if B and B.v:
                c = (sum(p[0] for p in B.v) / len(B.v), sum(p[1] for p in B.v) / len(B.v), bz)
                ob = bpy.data.objects.new(nm, B.mesh(nm, c)); ob.location = c; coll.objects.link(ob)
                out.append(era.span(ob, t_in, t_out, 'grow', 'sink', di, do))
        return out


# ---------------------------------------------------------------- portico ring (greybox.ring logic, filled with instances)

def ring(S, D, U, V, rows, n_u, n_v, key, dkey=None, pil='WESN', ends='WESN', gaps=None, stats=None, abb=False):
    ul, iua, iub = GB._lines(*U, rows['W'], rows['E'], n_u)
    vl, jva, jvb = GB._lines(*V, rows['S'], rows['N'], n_v)
    nu, nv = len(ul) - 1, len(vl) - 1
    gaps = gaps or {}; F = D['floor']; tag = 'a' if abb else 'o'
    st = stats if stats is not None else {}
    zr0, zr1 = D['roof'][0][0], D['roof'][-1][1]
    rnd = random.Random(SEED + 31 * nu + nv + (5 if abb else 0))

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
            return (i - iua) % pe == 0 or i == iub
        if jva <= j <= jvb and (i <= iua or i >= iub):
            return (j - jva) % pe == 0 or j == jvb
        return False

    # bays: floor, roof, dome
    for i in range(nu):
        for j in range(nv):
            if not cell(i, j):
                continue
            u0, u1, v0, v1 = ul[i], ul[i + 1], vl[j], vl[j + 1]
            uc, vc, du, dv = (u0 + u1) / 2, (v0 + v1) / 2, u1 - u0, v1 - v0
            k = key(uc, vc)
            r = min(du, dv) / 2 - D.get('dome_gap', 0.3) if dkey else 0.0
            if abb:
                S.put(k, f'atap_a_{du:.2f}_{dv:.2f}', lambda: AP.roof_tile(du, dv, zr0, zr1, 0.0, 'arcades_atap_lama',
                      [(zr0, D['roof'][0][1], 'teak'), (D['roof'][0][1], zr1, 'arcades_kapur_tua')]), uc, vc, 0.0, 0.5 * math.pi)
            else:
                S.put(k, f'atap_o_{du:.2f}_{dv:.2f}', lambda: AP.roof_tile(du, dv, zr0, zr1, r + 0.10), uc, vc, 0.0, 0.5 * math.pi,
                      props={'jari_kubah': r + 0.10})
            lip = 0.4
            a0 = u0 - (lip if court(i - 1, j) else 0); a1 = u1 + (lip if court(i + 1, j) else 0)
            b0 = v0 - (lip if court(i, j - 1) else 0); b1 = v1 + (lip if court(i, j + 1) else 0)
            B = S.mesh(k); h = F if F > 0 else 0.035
            P = [(*L(a0, b0),), (*L(a1, b0),), (*L(a1, b1),), (*L(a0, b1),)]
            B.add([(x, y, 0.0) for x, y in P] + [(x, y, h) for x, y in P], [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
                  'arcades_ubin')
            if dkey:
                q = r / 1.5
                S.put(dkey(uc, vc, row_of(i, j)), f'kubah_{(w := rnd.randrange(6))}', lambda: AP.dome(w, D), uc, vc, zr1,
                      rnd.uniform(0, 2 * math.pi), (q, q, rnd.uniform(0.96, 1.04) * (0.5 + 0.5 * q)))
                st['domes'] = st.get('domes', 0) + 1
    # columns and piers
    sup = {}
    for i in range(1, nu):
        for j in range(1, nv):
            if not any(cell(i - a, j - b) for a in (0, 1) for b in (0, 1)):
                continue
            u, v = ul[i], vl[j]; k = key(u, v); a = 0.5 * math.pi * rnd.randrange(4)
            if is_pier(i, j):
                w = 0 if rnd.random() < 0.55 else 1
                S.put(k, f'pilar_{w}', lambda: AP.pier_ott(D, w), u, v, 0.0, a); sup[(i, j)] = D['pier_imp'] / 2
                st['piers'] = st.get('piers', 0) + 1
            else:
                w = rnd.randrange(4) if abb else rnd.choice((0, 0, 1, 2))
                S.put(k, f'tiang_{tag}{w}', lambda: (AP.column_abb if abb else AP.column_ott)(D, w), u, v, 0.0, a); sup[(i, j)] = D['imp'] / 2
                st['cols'] = st.get('cols', 0) + 1
    # supports on the boundary line
    pw, pd = D['pilaster']
    for side in ends:
        if side in 'SN':
            j = 0 if side == 'S' else nv; pts = [(i, j, ul[i]) for i in range(1, nu)]
        else:
            i = 0 if side == 'W' else nu; pts = [(i, j, vl[j]) for j in range(1, nv)]
        for i, j, s in pts:
            if GB._in_gaps(s, gaps.get(side, ()), pw / 2 + 0.15):
                continue
            sup[(i, j)] = pw / 2 if side in pil else D['arcade_pier'] / 2
            if side in pil:
                S.put(key(ul[i], vl[j]), f'pilaster_{tag}', lambda: AP.pilaster(D, 'arcades_dinding_abb' if abb else 'arcades_batu', pw, pd), ul[i], vl[j], 0.0,
                      ARAH[side] + math.pi)
    # arches
    front = AP.facade_abb if abb else AP.facade_ott
    inner = AP.inner_abb if abb else AP.inner_ott
    for is_u in (True, False):                                  # is_u: arch plane at a fixed u, running along v
        fixed, along = (ul, vl) if is_u else (vl, ul); n_al = nv if is_u else nu
        for fi in range(1, len(fixed) - 1):
            if D['parallel_only'] and ((is_u and iua < fi < iub) or (not is_u and jva < fi < jvb)):
                continue
            c = fixed[fi]
            for k in range(n_al):
                p, q = ((fi, k), (fi, k + 1)) if is_u else ((k, fi), (k + 1, fi))
                if p not in sup or q not in sup:
                    continue
                lo, hi = ((fi - 1, k), (fi, k)) if is_u else ((k, fi - 1), (k, fi))
                if not (cell(*lo) or cell(*hi)):
                    continue
                ln = along[k + 1] - along[k]; m = (along[k] + along[k + 1]) / 2
                u, v = (c, m) if is_u else (m, c); kk = key(u, v)
                # courtyard face: +y towards the courtyard; inner arches: towards the courtyard centre
                cl, ch = court(*lo), court(*hi)
                if cl or ch:
                    a = {(True, True): math.pi, (True, False): 0.0, (False, True): 1.5 * math.pi, (False, False): 0.5 * math.pi}[(is_u, cl)]
                else:
                    a = 0.0 if is_u else 0.5 * math.pi
                # prototype x axis = direction a - 90 degrees; along 'along' if its component is positive
                ax = (math.cos(a - math.pi / 2), math.sin(a - math.pi / 2))
                fwd = (ax[1] if is_u else ax[0]) > 0
                sa, sb = (sup[p], sup[q]) if fwd else (sup[q], sup[p])
                if cl or ch:
                    S.put(kk, f'muka_{tag}_{ln:.3f}_{sa:.3f}_{sb:.3f}', lambda: front(D, ln, sa, sb), u, v, 0.0, a)
                    for x in ((-0.95, 0.0, 0.95) if not abb else (0.0,)):
                        w = rnd.uniform(0.92, 1.08); du = x + rnd.uniform(-0.05, 0.05)
                        zz = D['spring'] + (0.03 if not abb else min((ln - sa - sb) / 2 * D['rise_f'], D['band_top'] - D['spring'] - 0.35) - 0.02)
                        S.put(kk, f'lampu_{int(abb)}', lambda: AP.lampu(int(abb)), u + du * ax[0], v + du * ax[1], zz, a + rnd.uniform(-1, 1), (w, w, w))
                    st['muka'] = st.get('muka', 0) + 1
                else:
                    S.put(kk, f'dalam_{tag}_{ln:.3f}_{sa:.3f}_{sb:.3f}', lambda: inner(D, ln, sa, sb), u, v, 0.0, a)
                    if rnd.random() < 0.6:
                        w = rnd.uniform(0.92, 1.08)
                        S.put(kk, f'lampu_{int(abb)}', lambda: AP.lampu(int(abb)), u, v, D['spring'] + (0.03 if not abb else 1.2), rnd.uniform(0, 6.28), (w, w, w))
    # face decoration above the columns: medallions / blind niches, upright mouldings above the piers
    zt = D['spring'] + (1.95 if not abb else 1.28)
    T = D['band_t'] / 2
    for (i, j) in sup:
        faces = []
        if iua <= i <= iub and j in (jva, jvb) and 0 < j < nv:
            faces.append((0.5 * math.pi if j == jva else 1.5 * math.pi, i in (iua, iub)))
        if jva <= j <= jvb and i in (iua, iub) and 0 < i < nu:
            faces.append((0.0 if i == iua else math.pi, j in (jva, jvb)))
        for a, corner in faces:
            u, v = ul[i], vl[j]; k = key(u, v)
            if not abb and is_pier(i, j):
                if not corner:
                    S.put(k, 'lis_pilar', lambda: AP.strip_ott(D), u, v, 0.0, a)
            elif not corner:
                S.put(k, 'relung' if abb else 'medali', AP.relung_abb if abb else AP.medali, u + T * math.cos(a), v + T * math.sin(a), zt, a)
        if len(faces) == 2 and not abb:                         # inner corner: parapet peg
            S.put(key(ul[i], vl[j]), 'pasak', _pasak, ul[i], vl[j], zr1, 0.0)
    return ul, vl


def _pasak():
    B = Bag()
    B.stack([(-0.50, 0.50, -0.50, 0.50, 0.0), (-0.50, 0.50, -0.50, 0.50, 0.66), (-0.57, 0.57, -0.57, 0.57, 0.72), (-0.57, 0.57, -0.57, 0.57, 0.80),
             (-0.10, 0.10, -0.10, 0.10, 1.10)], 'arcades_kapur')
    return B


# ---------------------------------------------------------------- walls, gates, wide openings

CORAK_DINDING = [None, 'arcades_kuning', 'arcades_merah', None, 'arcades_putih', 'arcades_biru']   # faded paint bands per span


def _seg(S, D, k, side, q0, q1, h, abb, run, r, exterior):
    """One 1.2 m wall segment: coursed stone body with faded paint bands that CONTINUE along the span (run = number of the
    span between two gates), base, moulding, coping; windows on the outer face when visible. r = random value per segment."""
    B = S.mesh(k); a = ARAH[side]
    A = Bag()                                                   # local frame: x along the wall, +y outwards
    ln = q1 - q0; x0, x1 = -ln / 2, ln / 2
    ba = 'arcades_dinding_abb' if abb else 'arcades_dinding'
    A.box(x0, x1, -WT - 0.03, 0.08, 0.0, 0.9, ba, bev=0.05)
    if abb:
        A.box(x0, x1, -WT, 0.0, 0.8, h, ba)
        A.stack([(x0, x1, -WT - 0.08, 0.08, h - 0.04), (x0, x1, -WT - 0.08, 0.08, h + 0.05), (x0, x1, -WT + 0.02, -0.02, h + 0.12)], 'arcades_kapur')
        AP.crown(A, x0, x1, 0.80, h + 0.11, -0.24, -0.04, AP.TANGGA, 'arcades_kapur_tua')
    else:
        cat = CORAK_DINDING[run % len(CORAK_DINDING)]
        if r < 0.16:                                            # plastered house frontage
            A.box(x0, x1, -WT, 0.0, 0.8, h, 'arcades_kapur_tua' if r < 0.10 else 'arcades_kapur')
        elif cat is None:
            A.box(x0, x1, -WT, 0.0, 0.8, h, ba)
        else:                                                   # yellow / red / blue / lime paint layer (Burckhardt), rare
            z, i = 0.8, 0
            while z < h - 0.01:
                z1 = min(z + (0.31 if i % 2 else 1.24), h); A.box(x0, x1, -WT, 0.0, z, z1, ba if i % 2 == 0 else cat); z = z1; i += 1
        zl = 5.76
        A.stack([(x0, x1, -0.05, 0.05, zl), (x0, x1, -0.05, 0.08, zl + 0.05), (x0, x1, -0.05, 0.08, zl + 0.15)], 'arcades_vous_t')
        A.stack([(x0, x1, -WT - 0.06, 0.06, h - 0.05), (x0, x1, -WT - 0.11, 0.11, h + 0.03), (x0, x1, -WT - 0.11, 0.11, h + 0.09), (x0, x1, -WT + 0.05, -0.05, h + 0.18)],
                'arcades_kapur_tua')
        if exterior and ln > 2.4:
            n = 2 if ln > 4.6 else 1
            for i in range(n):
                x = (i + 0.5 - n / 2) * ln / n
                w = 0 if (int(r * 1000) + i) % 5 else 1
                at = _pt(side, (q0 + q1) / 2, x, 0.0)
                S.put(k, f'jendela_{w}', lambda: AP.jendela(w), *at, zl + 0.75 if w == 0 else zl + 1.4, a)
                if (int(r * 1000) + i) % 3 == 0:
                    S.put(k, 'jendela_1', lambda: AP.jendela(1), *at, 2.6, a)
    u, v = _pt(side, (q0 + q1) / 2, 0.0, 0.0); x, y = L(u, v)
    B.merge(A, x, y, 0.0, _rz(a))


_FACE = {}


def _pt(side, s, dx, o):
    """Point (u, v) on the outer face of this side's wall: s along the wall + dx along the prototype x axis, o outwards."""
    f = _FACE[side]; sg = {'E': -1, 'W': 1, 'N': 1, 'S': -1}[side]           # prototype x direction relative to s
    return GB._frame(side, f)(s + sg * dx, o)


def wall_side(S, D, key, side, f, a0, a1, openings, rnd, drop=0.0, abb=False, exterior=False):
    """Like greybox.wall_side (same random order of wall heights), filled with detail-version segments, gates and wide openings."""
    _FACE[side] = f
    P = GB._frame(side, f); g = D['gate']; cuts = []; deco = random.Random(SEED + int(a0 * 7) + ord(side))
    for op in openings:
        if op['kind'] == 'gate':
            hw = op['n'] * plan.GATE_ARCH_W / 2 + g['pw']
            if a0 < op['s'] < a1:
                cuts.append((op['s'] - hw, op['s'] + hw, op))
        elif op['s0'] >= a0 - 1e-6 and op['s1'] <= a1 + 1e-6:
            cuts.append((op['s0'], op['s1'], op))
    cuts.sort(key=lambda c: c[0])
    s = a0; run = 'ENWS'.index(side) * 2
    for c0, c1, _ in cuts + [(a1, a1, None)]:
        if c0 > s + 0.05:
            n = max(1, math.ceil((c0 - s) / 6.0))
            for k in range(n):
                q0, q1 = s + (c0 - s) * k / n, s + (c0 - s) * (k + 1) / n
                h = D['wall_h'] + rnd.uniform(*D['wall_dh'])
                _seg(S, D, key(*P((q0 + q1) / 2, -WT / 2)), side, q0, q1, h, abb, run, deco.random(), exterior)
        s = max(s, c1); run += 1
    a = ARAH[side]; sg = {'E': -1, 'W': 1, 'N': 1, 'S': -1}[side]
    for c0, c1, op in cuts:
        k = key(*P((c0 + c1) / 2, -WT / 2))
        if op['kind'] == 'gate':
            cor = sum(map(ord, str(op.get('key', side)))) % 4
            nm = f'pintu_{"a" if abb else "o"}{op["n"]}_{drop:.1f}' + ('' if abb else f'_{cor}')
            S.put(k, nm, lambda: AP.gate(D, op['n'], drop, cor, WT, abb), *P(op['s'], 0.0), 0.0, a)
        elif op['kind'] == 'arcade':
            nm = f'bukaan_{"a" if abb else "o"}_{side}'
            S.put(k, nm, lambda: AP.wide_arcade(D, WT, op['s0'], op['s1'], op['piers'], sg < 0, abb), *P(0.0, 0.0), 0.0, a)
    return [(c0, c1) for c0, c1, _ in cuts]


def _main_walls(S, D, key, rnd, annex_ops, drop=True, abb=False):
    gaps = {}
    spans = dict(E=(OU['v0'], OU['v1']), W=(OU['v0'], OU['v1']), N=(OU['u0'] + WT, OU['u1'] - WT), S=(OU['u0'] + WT, OU['u1'] - WT))
    face = dict(E=OU['u1'], W=OU['u0'], N=OU['v1'], S=OU['v0'])
    for side in 'ESWN':
        gaps[side] = wall_side(S, D, key, side, face[side], *spans[side], GB._gates_on(side) + annex_ops.get(side, []), rnd,
                               plan.COURT_DROP[side] if drop else 0.0, abb, exterior=not abb)
    return gaps


def _annex_walls(S, D, key, which, rnd, drop=True, abb=False):
    g = plan.gate(which); sd = plan.COURT_DROP[g[1]] if drop else 0.0
    op = [dict(kind='gate', key=g[0], s=g[2], n=g[3])]; gaps = {}; kw = dict(abb=abb, exterior=not abb)
    if which == 'ziyadah':
        wall_side(S, D, key, 'W', ZI['u0'], ZI['v0'], ZI['v1'], [], rnd, **kw)
        wall_side(S, D, key, 'E', ZI['u1'], ZI['v0'], ZI['v1'], [], rnd, **kw)
        gaps['N'] = wall_side(S, D, key, 'N', ZI['v1'], ZI['u0'] + WT, ZI['u1'] - WT, op, rnd, sd, **kw)
    else:
        wall_side(S, D, key, 'S', BI['v0'], BI['u0'] + WT, BI['u1'], [], rnd, **kw)
        wall_side(S, D, key, 'N', BI['v1'], BI['u0'] + WT, BI['u1'], [], rnd, **kw)
        gaps['W'] = wall_side(S, D, key, 'W', BI['u0'], BI['v0'], BI['v1'], op, rnd, sd, **kw)
    return gaps


# ---------------------------------------------------------------- build

def _tower(coll, name, B, u, v):
    ob = bpy.data.objects.new(name, B.mesh(name)); x, y = L(u, v); ob.location = (x, y, 0.0); ob.rotation_euler = (0, 0, ROT)
    coll.objects.link(ob); return ob


def build(scene):
    coll = bpy.data.collections.get(NAME) or bpy.data.collections.new(NAME)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    rnd = random.Random(SEED); S = Site(Protos()); st_main, st_anx, st_abb = {}, {}, {}
    U_main = (OU['u0'] + WT, CT['u0'], CT['u1'], OU['u1'] - WT); V_main = (OU['v0'] + WT, CT['v0'], CT['v1'], OU['v1'] - WT)
    rows_main = {k: plan.ROWS[k] for k in 'WESN'}
    n_u, n_v = round((CT['u1'] - CT['u0']) / plan.BAY_U), round((CT['v1'] - CT['v0']) / plan.BAY_V)
    anx = {w: GB._annex_geom(w) for w in ('ziyadah', 'ibrahim')}; anx_t = dict(ziyadah=ZI['t'], ibrahim=BI['t'])
    main_face = dict(N=OU['v1'], W=OU['u0'])

    # --- main Abbasid (22-26 s). The order of `rnd` use is the same as greybox.build so that the minaret heights match.
    abb_main = lambda u, v: GB._abb_key(GB._abb_main_in(u, v), u, v)
    skip = {X['main_side']: [dict(kind='skip', s0=X['arcade']['s0'], s1=X['arcade']['s1'])] for X in anx.values()}
    gaps_abb = _main_walls(S, AB, abb_main, random.Random(SEED + 1), skip, drop=False, abb=True)
    for w, X in anx.items():
        side, arc, t_an, g = X['main_side'], X['arcade'], anx_t[w], plan.gate(w)
        pre = lambda u, v, t_an=t_an: GB._abb_key(GB._abb_main_in(u, v), u, v, t_out=t_an)
        post = lambda u, v, t_an=t_an: GB._abb_key(t_an, u, v, 0.5)
        wall_side(S, AB, pre, side, main_face[side], arc['s0'], arc['s1'], [dict(kind='gate', s=g[2], n=g[3])], rnd, abb=True)
        wall_side(S, AB, post, side, main_face[side], arc['s0'], arc['s1'], [arc], rnd, abb=True)
    ring(S, AB, U_main, V_main, rows_main, n_u, n_v, abb_main, gaps=gaps_abb, stats=st_abb, abb=True)
    for w, X in anx.items():
        if w == 'ziyadah':
            frac = lambda u, v: (u - ZI['u0']) / (ZI['u1'] - ZI['u0'])
        else:
            frac = lambda u, v: (v - BI['v0']) / (BI['v1'] - BI['v0'])
        key = lambda u, v, t_an=anx_t[w], frac=frac: GB._abb_key(t_an + 0.5 * frac(u, v), u, v, 0.5)
        gaps = _annex_walls(S, AB, key, w, rnd, drop=False, abb=True)
        ring(S, AB, X['U'], X['V'], X['rows'], X['n_u'], X['n_v'], key, pil=X['pil'], gaps=gaps, stats=st_abb, abb=True)

    # --- main Ottoman (30-34 s) and its annexes
    ott_ops = {X['main_side']: [X['arcade']] for X in anx.values()}
    gaps_ott = _main_walls(S, OT, GB._ott_wall_key, random.Random(SEED + 4), ott_ops, drop=True)
    for nm, side, pos, H in plan.MINARETS_OTT:
        gaps_ott[side].append((pos - 2.5, pos + 2.5))
    ring(S, OT, U_main, V_main, rows_main, n_u, n_v, GB._ott_key, GB._dome_key, gaps=gaps_ott, stats=st_main)
    for w, X in anx.items():
        key = lambda u, v: GB._ott_key(u, v, GB.T_ANNEX_OUT + 0.25, 'utsmani_tambahan')
        dkey = lambda u, v, r: GB._dome_key(u, v, r, GB.T_ANNEX_OUT, 'kubah_tambahan')
        gaps = _annex_walls(S, OT, key, w, rnd, drop=True)
        ring(S, OT, X['U'], X['V'], X['rows'], X['n_u'], X['n_v'], key, dkey, pil=X['pil'], gaps=gaps, stats=st_anx)
    S.emit(coll)

    # --- Abbasid minarets 1 -> 4 (greybox.build: positions, heights, times)
    corners = [('barat_laut', OU['u0'], OU['v1'], None), ('timur_laut', OU['u1'], OU['v1'], 25.2),
               ('tenggara', OU['u1'], OU['v0'], 25.4), ('barat_daya', OU['u0'], OU['v0'], 25.6)]
    tri = 0
    for nm, cu, cv, t in corners:
        u = cu + (1.6 if cu == OU['u0'] else -1.6); v = cv + (1.6 if cv == OU['v0'] else -1.6)
        B = AP.minaret_abb(rnd.uniform(28.0, 32.0), 4.6); tri += B.tris()
        t = GB._q(GB._abb_main_in(u, v) + 0.2) if t is None else t
        era.span(_tower(coll, 'menara_abbasiyah_' + nm, B, u, v), t, GB._q(GB.T_rebuild(u, v)), 'grow', 'sink', 0.8, GB.T_ABB_OUT)
    # --- 7 Ottoman minarets
    for k, (nm, side, pos, H) in enumerate(plan.MINARETS_OTT):
        u, v = plan.wall_point(side, pos, -WT / 2)
        B = AP.minaret_ott(nm, H, small=(nm == 'qaitbay')); tri += B.tris()
        t_in = GB.T_MIN_IN_LATE.get(nm, GB._q(GB.T_rebuild(u, v)) + 0.6)
        era.span(_tower(coll, 'menara_utsmani_' + nm, B, u, v), t_in, GB.T_MIN_OUT + 0.2 * k, 'grow', 'sink', 1.2 if nm in GB.T_MIN_IN_LATE else 1.0, 0.6)

    # --- report
    ninst = sum(len(p) for p in S.pts.values()); tp = sum(S.pr.tri.values()); tb = sum(b.tris() for b in S.bag.values())
    names = {i: n for n, i in S.pr.id.items()}
    tv = sum(S.pr.tri[names[p[5]]] for pts in S.pts.values() for p in pts)
    print(f'[arcades] main Ottoman: {st_main.get("domes", 0)} domes, {st_main.get("cols", 0)} columns, {st_main.get("piers", 0)} piers; '
          f'annexes {st_anx.get("domes", 0)} domes; Abbasid {st_abb.get("cols", 0)} columns', flush=True)
    print(f'[arcades] unique triangles {tp + tb + tri} (prototypes {tp} in {len(S.pr.id)}, walls/floors {tb}, minarets {tri}); '
          f'instances {ninst} (= {tv / 1e6:.1f} million triangles shown)', flush=True)
    for n in sorted(S.pr.tri, key=S.pr.tri.get, reverse=True)[:6]:
        print(f'[arcades]   {n}: {S.pr.tri[n]} triangles', flush=True)

