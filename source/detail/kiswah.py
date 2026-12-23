"""Kiswah detail (stages 4 and 5): all the Ka'bah cloth throughout the film. No grey-box panels remain.

Replaces source/greybox/kiswah.py when 'kiswah' is named in --detail. The schedule stays (atlas_data.json):
striped from the start until 9.2 -> white falls 7.0-9.0 and is pulled up 12.6-13.4 -> red falls 14.7-16.5 on Ibn
al-Zubayr's body, adjusts 18.3-19.8 as the building returns to today's plan, visible until 29.8 -> black falls 27.3-29.2 and
stays to the end -> gold belt 29.6 -> door curtain 29.8.

Striped cloth (0-9.2 s, camera 21-95 m): one sheet around the Quraysh plan from the hem (+-0.3 m) up to below
the roof cornice (8.55 m), sewn from panels +-1 m wide (vertical seams, different folds on each panel), vertical folds
that grow downward, tension folds fanning out from every tie point, slightly billowing,
flaring and crumpled at the foot; gentle wind (Displace with a cloud texture, lower part only, <= 1.2 cm). The hem is tied
with rope to wooden pegs in the ground at every seam (peg = Geometry Nodes instance); ropes and pegs stay visible until 12.6
(tying the white cloth). Openings for the door, Hajar Aswad, and mizab.
Coordinates for material M('kiswah_stripe') (detail/materials.py convention: HORIZONTAL stripes follow V): active UV
'UVMap' in METERS, U = clockwise perimeter distance from the Shami corner (at 3 cm from the wall), V = height
above the nominal hem at 0.30 m. The other cloths are the same (U perimeter of the rest shape, V from the hem), so stripes and
weave do not swim when the cloth moves.

White cloth (7.0-13.4 s): its fall is a one-off Blender cloth simulation (blender -t 1), stored in cache/bake/kiswah/
putih_<hash>.npz (+ .json parameters). Hash = sha1 of all geometry and simulation parameters + Blender version.
Start: the cloth is tightly folded (accordion) under the roof cornice; released at 7.0, it unfurls down over the striped cloth,
colliding with the striped cloth envelope (proxy, not rendered) and the ground. Its lift (angkat_bake) uses the numpy
solver below: ropes at the hem every +-1.9 m pull the cloth to the roof, the cloth bunches and folds between the ropes.

Red and black cloth: own cloth solver (class Kain: XPBD small steps in numpy, ring grid +-10 cm, stretch,
shear, bending, weighted hem, air drag, friction with the walls, with the cloth below, with the shadharwan, and the
ground). The cloth is paid out from the roof over the parapet (class Jatuh), falls, then rests; the rest shape is held. Not random:
all seeds fixed, single thread. The first bake of all cloths takes +-4.5 CPU minutes (7.7 minutes on a full machine), then from cache.
Contents of the .blend: one shape key per frame during the fall, every 2 frames while slowing down, then Basis (no external files, no
handlers). Point attribute 'kis' = (distance to seam, distance to free edge, random panel number) for the materials.
Black cloth: windows open at the door and the Hajar Aswad corner; hem raised +-0.4 m, tied with cotton rope to the brass
rings of the shadharwan (detail/kaaba.py cincin_syadzarwan). Wind (30-33 and 60-62.5 s, <= 3.4 cm): Displace.

Belt (hizam) and door curtain: raised gold embroidery with PURELY geometric ornament (eight-pointed stars, rings,
lozenges, lattices). RULE: there must be no letters or shapes that read as writing (docs/BRIEF.md section 13).
"""
import hashlib, json, math, os, random, time
import numpy as np
import bpy
from lib import era, geo
from lib.mats import M
from greybox import kaaba as gk
from greybox import kiswah as gkw
from detail import kaaba as dk

NAME = 'kiswah'
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
BAKE_DIR = os.path.join(ROOT, 'cache', 'bake', 'kiswah')
VERSI = 5                         # bump when the white cloth simulation or geometry code changes

# --- striped cloth ---
Z_TOP = dk.Z_COPE                 # top edge, tucked under the teak cornice
Z_HEM0 = 0.30                     # nominal hem (grey-box: BOTTOM 0.3)
D0 = 0.03                         # cloth distance from the wall face at the top edge
PANEL = 1.0                       # width of a woven panel (vertical seams)
T_STRIPE_OUT = 9.2
# --- white cloth ---
T_W_IN, T_W_SETTLE, T_W_OUT = 7.0, 9.8, 13.4
T_LIFT = (12.6, 13.4)
W_TOP, W_BOT = Z_TOP - 0.02, 0.33
W_DS, W_DZ = 0.12, 0.12           # white cloth grid spacing (m)
W_GAP = 0.04                      # white cloth distance outside the striped cloth envelope
# bmodel LINEAR: the ANGULAR bending model takes its rest angles from the start shape (accordion), not from the rest shape key,
# so the cloth folds back again; LINEAR uses the rest lengths from the shape key 'lurus' [straight] (tested in stage 4).
SIM = dict(quality=6, mass=0.25, air=0.6, tension=40.0, compression=20.0, shear=10.0, bending=0.3, bmodel='LINEAR',
           tdamp=5.0, sdamp=5.0, bdamp=0.5, pin=3.0, dist=0.012, cq=3, thick=0.015, friction=0.5,
           fold_dz=0.010, flat_rows=4)


# --- red and black cloth (stage 5) ---
VERSI5 = 2                        # bump when the stage 5 simulation code changes
PANEL_KINI = 1.0                  # width of a woven kiswah panel (vertical seams)


def ss(e0, e1, x):
    """smoothstep (e0 may be > e1)."""
    t = np.clip((np.asarray(x, dtype=float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- perimeter columns

class Ring:
    """Stations (grid columns) around the plan: straight sides + an arc at every corner. Position at distance d outward from
    the wall face = B + N * d (N outward normal, rotating on arcs), so columns stay upright even when d changes per row."""

    def __init__(self, poly, ds, breaks=None, K=4, d_ref=D0):
        self.W = dk.walls(poly); self.poly = poly
        breaks = breaks or {}
        st = []
        for i in range(4):
            a, b, L, t, n = self.W[i]
            fb = sorted(x for x in breaks.get(i, []) if 0.0 < x < L)
            di = ds if np.isscalar(ds) else ds[i]             # column spacing may differ per wall
            xs = list(np.linspace(0.0, L, max(2, int(round(L / di))) + 1))
            ds_ = di
            xs = [x for x in xs if all(abs(x - f) > 0.35 * ds_ for f in fb) or x in (0.0, L)] + fb
            for x in sorted(set(round(x, 6) for x in xs)):
                st.append((0, i, x))
            for k in range(1, K):
                st.append((1, (i + 1) % 4, k / K))
        self.st = st; self.N = len(st)
        B = np.zeros((self.N, 2)); Nn = np.zeros((self.N, 2)); self.wall = np.zeros(self.N, int); self.x = np.zeros(self.N)
        for j, (kind, idx, p) in enumerate(st):
            if kind == 0:
                a, b, L, t, n = self.W[idx]
                B[j] = (a[0] + t[0] * p, a[1] + t[1] * p); Nn[j] = n; self.wall[j] = idx; self.x[j] = p
            else:
                c = poly[idx]; n0 = self.W[idx - 1][4]; n1 = self.W[idx][4]
                a0 = math.atan2(n0[1], n0[0]); a1 = math.atan2(n1[1], n1[0])
                da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
                th = a0 + da * p
                B[j] = c; Nn[j] = (math.cos(th), math.sin(th)); self.wall[j] = -1 - idx; self.x[j] = p
        self.B, self.Nn = B, Nn
        q = self.pos(np.full(self.N, d_ref))
        seg = np.linalg.norm(np.roll(q, -1, axis=0) - q, axis=1)
        self.s = np.concatenate([[0.0], np.cumsum(seg)[:-1]]); self.P = float(seg.sum())
        # s of the centre of every corner (middle arc station); s_c[i] = corner poly[i]
        self.s_c = {idx: self.s[j] for j, (k, idx, p) in enumerate(st) if k == 1 and abs(p - 0.5) < 1e-6}
        self.s_corner = np.array([self.s_c[i] for i in range(4)])

    def pos(self, d):
        d = np.asarray(d, dtype=float)
        return self.B + self.Nn * d[..., None]

    def s_of(self, wall, x):
        j = next(j for j, (k, i, p) in enumerate(self.st) if k == 0 and i == wall)
        return self.s[j] + x

    def cdist(self, s, s0):
        """Perimeter distance (cyclic)."""
        d = np.abs(np.asarray(s) - s0) % self.P
        return np.minimum(d, self.P - d)


def _walls_q():
    return dk.walls(gk.plan('quraisy'))


def holes(pad=0.0):
    """Openings in the cloth in (s at distance D0, z): door, Hajar Aswad, mizab. Used by the striped (pad 0) and white cloth."""
    W = _walls_q(); r = Ring(gk.plan('quraisy'), 1.0)
    d = dk.DOOR_Q
    xd = d['u'] * W[1][2]; hw = d['w'] / 2 + d['fr'] + 0.08
    sd = r.s_of(1, xd)
    s_aw = r.s_c[2]                                   # Hajar Aswad corner = poly[2]
    xm = dk.MIZAB['u'] * W[0][2]; sm = r.s_of(0, xm)
    z_door = (d['z0'] - 0.10, d['z0'] + d['h'] + d['fr'] + 0.03)
    return [dict(name='pintu', s=(sd - hw - pad, sd + hw + pad), z=(z_door[0] - pad, z_door[1] + pad)),
            dict(name='aswad', s=(s_aw - 0.31 - pad, s_aw + 0.31 + pad), z=(dk.ASWAD_Z - 0.31 - pad, dk.ASWAD_Z + 0.31 + pad)),
            dict(name='mizab', s=(sm - 0.17 - pad, sm + 0.17 + pad), z=(dk.MIZAB['z0'] - 0.08 - pad, 99.0))]


def hole_breaks(hl, ring_tmp=None):
    """Mandatory column positions (per wall, meters) at the opening edges."""
    W = _walls_q(); r = ring_tmp or Ring(gk.plan('quraisy'), 1.0)
    out = {0: [], 1: [], 2: [], 3: []}
    for h in hl:
        for s in h['s']:
            # find the wall that contains s
            for i in range(4):
                s0 = r.s_of(i, 0.0)
                if s0 - 1e-6 <= s <= s0 + W[i][2] + 1e-6:
                    out[i].append(s - s0)
    return out


def _panels(ring):
    """For every station: panel id, distance to the nearest seam, distance to the nearest tie. Seams every +-1 m per
    wall and at every corner; ties on the seams within a wall (not near a corner)."""
    seams, ties = list(ring.s_corner), []
    pid = np.zeros(ring.N, int)
    base = 0
    for i, (a, b, L, t, n) in enumerate(ring.W):
        npn = max(1, int(round(L / PANEL)))
        s0 = ring.s_of(i, 0.0)
        for k in range(1, npn):
            seams.append(s0 + k * L / npn); ties.append(s0 + k * L / npn)
        m = ring.wall == i
        pid[m] = base + np.minimum((ring.x[m] / (L / npn)).astype(int), npn - 1)
        base += npn
    pid[ring.wall < 0] = -1
    seams = np.array(seams); ties = np.array(ties)
    dseam = np.min(ring.cdist(ring.s[:, None], seams[None, :]), axis=1)
    dtie = np.min(ring.cdist(ring.s[:, None], ties[None, :]), axis=1)
    return pid, dseam, dtie, seams, ties


def seam_breaks(ring_tmp=None):
    r = ring_tmp or Ring(gk.plan('quraisy'), 1.0)
    out = {0: [], 1: [], 2: [], 3: []}
    for i, (a, b, L, t, n) in enumerate(r.W):
        npn = max(1, int(round(L / PANEL)))
        for k in range(1, npn):
            x = k * L / npn
            out[i] += [x - 0.022, x, x + 0.022]
    return out


# ---------------------------------------------------------------- striped cloth

class Stripe:
    """Striped cloth shape: outward distance e(s, z) from the wall face, hem height, and grid."""

    def __init__(self):
        P = gk.plan('quraisy')
        self.hl = holes()
        r0 = Ring(P, 1.0)
        br = {i: hole_breaks(self.hl, r0)[i] + seam_breaks(r0)[i] for i in range(4)}
        self.ring = Ring(P, 0.05, br)
        self.pid, self.dseam, self.dtie, self.seams, self.ties = _panels(self.ring)
        rng = np.random.default_rng(630)
        npid = self.pid.max() + 2
        self.ph1 = rng.uniform(0, 2 * np.pi, npid)[self.pid]
        self.ph2 = rng.uniform(0, 2 * np.pi, npid)[self.pid]
        self.prand = rng.uniform(0, 1, npid)[self.pid]
        self.lam = rng.uniform(0.85, 1.15, npid)[self.pid]
        s = self.ring.s
        self.w_seam = 1 - 0.55 * np.exp(-(self.dseam / 0.15) ** 2)       # seams slightly stiffer (without a conspicuous flat band)
        dc = np.min(self.ring.cdist(s[:, None], self.ring.s_corner[None, :]), axis=1)
        self.w_corner = 0.2 + 0.8 * ss(0.05, 0.5, dc)
        self.tie = np.exp(-(self.dtie / 0.22) ** 2)
        # signed distance to the nearest tie (for the fan folds from the tie points)
        Pr = self.ring.P
        dd = (s[:, None] - self.ties[None, :] + Pr / 2) % Pr - Pr / 2
        self.stie = dd[np.arange(len(s)), np.argmin(np.abs(dd), axis=1)]
        self.z_hem = Z_HEM0 - 0.03 * self.tie + 0.015 * (1 - self.tie)
        # rows (nominal z): dense at the foot for the hem and wrinkles
        zb = list(np.arange(Z_HEM0, 1.2, 0.05)) + list(np.arange(1.2, Z_TOP, 0.1)) + [Z_TOP]
        forced = sorted({h['z'][0] for h in self.hl} | {h['z'][1] for h in self.hl if h['z'][1] < Z_TOP})
        zb = [z for z in zb if all(abs(z - f) > 0.03 for f in forced)] + forced
        self.zn = np.array(sorted(set(round(z, 5) for z in zb)))

    def zreal(self, zn):
        """Real height: below 0.9 m the rows follow the wavy hem (down at the ties)."""
        zn = np.asarray(zn)[..., None] if np.ndim(zn) else zn
        k = np.clip((0.9 - zn) / (0.9 - Z_HEM0), 0, 1)
        return zn + (self.z_hem - Z_HEM0) * k

    def hole_dist(self, s, z):
        """Distance (m) to the nearest opening in the (s, z) plane; 0 inside."""
        out = np.full(np.broadcast(s, z).shape, 9.0)
        for h in self.hl:
            ds_ = np.maximum(0, np.maximum(h['s'][0] - s, s - h['s'][1]))
            dz_ = np.maximum(0, np.maximum(h['z'][0] - z, z - h['z'][1]))
            out = np.minimum(out, np.hypot(ds_, dz_))
        return out

    def e(self, z):
        """Outward distance (R, N) for nominal z rows (R,)."""
        z = np.asarray(z)[:, None]; s = self.ring.s[None, :]
        t = np.clip((Z_TOP - z) / (Z_TOP - Z_HEM0), 0, 1)
        A = 0.005 + 0.020 * ss(0, 0.6, t) + 0.010 * ss(0.7, 1.0, t)
        phi = 1.3 * np.sin(0.45 * z + self.prand * 6.28) + 0.6 * np.sin(1.1 * z + 2 * self.prand)
        am = 0.55 + 0.45 * np.sin(2 * np.pi * s / 3.1 + self.ph2)          # flatter / more folded parts
        f = am * (0.55 * np.sin(2 * np.pi * s / (0.95 * self.lam) + self.ph1 + phi) +
                  0.45 * np.sin(2 * np.pi * s / (0.34 * self.lam) + self.ph2 - 0.7 * phi))
        w_open = ss(0.0, 0.35, self.hole_dist(s, z))
        fold = A * self.w_seam * self.w_corner * w_open * (1 + f)
        # tension folds: fold ridges spread upward from every tie point (fan, +-60 degrees, up to 1.2 m)
        dx = self.stie[None, :]; dy = np.maximum(z - (Z_HEM0 - 0.04), 0.02)
        rr = np.hypot(dx, dy); th = np.arctan2(dx, dy)
        fan = (0.017 * ss(0.04, 0.22, rr) * ss(1.25, 0.35, rr) * ss(1.1, 0.3, np.abs(th)) * self.w_corner * w_open *
               (0.5 + 0.5 * np.cos(13.0 * th + 0.9 * self.prand)))
        swag = 0.012 * (0.5 - 0.5 * np.cos(2 * np.pi * s / 0.5)) * ss(0.35, 0.0, Z_TOP - z)
        flare = 0.12 * ss(0.95, 0.30, z) ** 1.6 * (0.65 + 0.35 * self.tie)
        bunch = 0.011 * ss(0.9, 0.35, z) * (1 + np.sin(2 * np.pi * s / 0.23 + 3 * self.prand * 6.28 + 2 * z)) * (1 - self.tie) * self.w_corner
        crease = 0.004 * np.exp(-(self.dseam / 0.03) ** 2) * (1 - 0.5 * t) * w_open
        return np.maximum(D0 + 0.015 * t + fold + fan + swag + flare + bunch - crease, 0.014)

    def envelope(self):
        """Outermost envelope per row: (nominal z, max e) for the white cloth and the collision proxy."""
        e = self.e(self.zn)
        return self.zn, e.max(axis=1)

    def build(self, coll):
        r = self.ring; N = r.N; zn = self.zn; R = len(zn)
        E = self.e(zn)                                         # (R, N)
        Z = np.broadcast_to(self.zreal(zn), (R, N))
        XY = r.pos(E)                                          # (R, N, 2)
        # row of hem folded inward below the lowest row
        hem_xy = r.pos(E[0] - 0.02); hem_z = Z[0] - 0.006
        hem = np.concatenate([hem_xy, hem_z[:, None]], 1)[None]
        V = np.concatenate([hem, np.concatenate([XY, Z[..., None]], 2)], 0)         # (R+1, N, 3)
        RR = R + 1
        # quad faces; drop those whose centre is inside an opening
        rows = np.arange(RR - 1)[:, None]; cols = np.arange(N)[None, :]
        i0 = rows * N + cols; i1 = rows * N + (cols + 1) % N; i2 = (rows + 1) * N + (cols + 1) % N; i3 = (rows + 1) * N + cols
        sc = (r.s + np.where(np.arange(N) == N - 1, r.P, np.roll(r.s, -1))) / 2
        zc = (np.concatenate([[Z_HEM0 - 0.01], zn])[:-1] + np.concatenate([[Z_HEM0 - 0.01], zn])[1:]) / 2
        inside = self.hole_dist(sc[None, :], zc[:, None]) <= 0.0
        keep = ~inside
        F = np.stack([i0, i3, i2, i1], -1)[keep]               # order: outward normals
        # UV per face corner (U of the last column wraps to 1)
        cf = np.stack([cols + 0 * rows, cols + 0 * rows, (cols + 1) + 0 * rows, (cols + 1) + 0 * rows], -1)[keep]
        rf = np.stack([rows + 0 * cols, rows + 1 + 0 * cols, rows + 1 + 0 * cols, rows + 0 * cols], -1)[keep]
        s_ext = np.concatenate([r.s, [r.P]])
        U = s_ext[cf]
        Zm = np.concatenate([hem_z[None], Z], 0)
        zm_loop = Zm[rf, cf % N]
        me = _mesh('kiswah_bergaris', V.reshape(-1, 3), F)
        _uv(me, 'UVMap', U, zm_loop - Z_HEM0)                    # meters (detail/materials.py convention)
        me.materials.append(M('kiswah_stripe'))
        ob = bpy.data.objects.new('kiswah_bergaris', me); coll.objects.link(ob)
        self.breeze(ob, np.concatenate([hem_z[None], Z], 0).ravel(), coll)
        sol = ob.modifiers.new('tebal', 'SOLIDIFY'); sol.thickness = 0.005; sol.offset = -1.0; sol.use_even_offset = False
        return ob

    def breeze(self, ob, zv, coll):
        """Gentle wind: outward-only Displace (0-1.2 cm) with a slowly drifting cloud texture, lower part only
        (weight 0 above 2.6 m -> 1 at the hem, smaller at the ties). Stays within the gap to the white cloth (>= 3 cm)."""
        N = self.ring.N
        w = ss(2.6, 0.5, zv) * np.tile(1 - 0.6 * self.tie, len(zv) // N)
        vg = ob.vertex_groups.new(name='angin')
        for val in np.unique(np.round(w, 2)):
            if val > 0:
                vg.add([int(i) for i in np.where(np.round(w, 2) == val)[0]], float(val), 'REPLACE')
        tx = bpy.data.textures.new('kiswah_angin', 'CLOUDS'); tx.noise_scale = 1.4; tx.noise_depth = 1
        emp = bpy.data.objects.new('kiswah_angin', None); coll.objects.link(emp)
        emp.hide_render = True; emp.hide_viewport = True
        for t, x in ((0.0, 0.0), (T_STRIPE_OUT, 5.5)):      # +-0.6 m/s along the wall, slightly upward
            emp.location = (x, 0.45 * x, 0.08 * x); emp.keyframe_insert('location', frame=era.frame(t))
        ad = emp.animation_data
        for fc in era._fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
        md = ob.modifiers.new('angin', 'DISPLACE'); md.texture = tx; md.texture_coords = 'OBJECT'
        md.texture_coords_object = emp; md.vertex_group = 'angin'; md.strength = 0.012; md.mid_level = 0.0
        md.direction = 'NORMAL'

    def tie_points(self):
        """Ties: (hem point xyz, peg base xy, outward normal) at every seam within a wall."""
        r = self.ring; out = []
        for st in self.ties:
            j = int(np.argmin(r.cdist(r.s, st)))
            if r.wall[j] < 0:
                continue
            zh = float(self.z_hem[j])
            e = float(self.e(np.array([Z_HEM0]))[0, j])
            n = r.Nn[j]; b = r.B[j]
            out.append(((b[0] + n[0] * (e + 0.004), b[1] + n[1] * (e + 0.004), zh + 0.012),
                        (b[0] + n[0] * 0.52, b[1] + n[1] * 0.52), (float(n[0]), float(n[1]))))
        return out


def _mesh(name, V, F):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', np.ascontiguousarray(V, np.float32).ravel())
    nl = F.shape[1]
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', np.ascontiguousarray(F, np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, F.size, nl, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    me.validate(clean_customdata=False)
    return me


def _uv(me, name, U, V):
    uv = me.uv_layers.new(name=name)
    uv.data.foreach_set('uv', np.stack([U, V], -1).astype(np.float32).ravel())


def _has_final(name):
    import lib.mats
    if lib.mats.MODE != 'final':
        return False
    try:
        from detail.materials import F
        return F(name) is not None
    except ImportError:
        return False


def rope_material():
    m = bpy.data.materials.get('kiswah_tali')
    if m:
        return m
    m = bpy.data.materials.new('kiswah_tali'); m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (0.26, 0.19, 0.11, 1); b.inputs['Roughness'].default_value = 0.92
    m.diffuse_color = (0.26, 0.19, 0.11, 1)
    return m


def build_ties(stripe, coll):
    """Ropes from the hem to wooden pegs. Ropes (different at each tie) are one mesh; pegs = GN instances of one template."""
    tp = stripe.tie_points()
    b = dk.Buf()
    for hem, peg, n in tp:
        top = (peg[0] - n[0] * 0.03, peg[1] - n[1] * 0.03, 0.115)
        pts = []
        for k in range(7):
            u = k / 6
            p = [hem[j] + (top[j] - hem[j]) * u for j in range(3)]
            p[2] -= 0.02 * math.sin(math.pi * u)                  # the rope sags a little
            pts.append(p)
        _tube(b, pts, 0.008, 6)
        _blob(b, hem, 0.02)                                       # knot at the hem
        _ring(b, top, 0.03, 0.009)                                # wrap around the peg head
    rope = dk.X('rope', 'wood') if _has_final('rope') else rope_material()
    tali = b.obj('kiswah_tali', [rope], coll, smooth=True)
    # peg template: tapered, leaning 12 degrees towards the wall (local -y)
    pb = dk.Buf(); seg = 8; h, sink = 0.20, 0.06
    vs = []
    tilt = math.radians(12)
    for zz, rr in ((-sink, 0.012), (h - sink, 0.026)):
        for k in range(seg):
            a = 2 * math.pi * k / seg
            x, y = rr * math.cos(a), rr * math.sin(a)
            vs.append((x, y * math.cos(tilt) - zz * math.sin(tilt), zz * math.cos(tilt) + y * math.sin(tilt)))
    f = [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)] + [tuple(seg + k for k in range(seg))]
    pb.add(vs, f, 0)
    peg_ob = pb.obj('kiswah_pasak_contoh', [M('wood')], coll, smooth=True)
    peg_ob.hide_render = True; peg_ob.hide_viewport = True
    # peg points + rotation (yaw so that local +y = outward normal)
    me = bpy.data.meshes.new('kiswah_pasak')
    co = [(p[0], p[1], 0.0) for _, p, _ in tp]
    me.from_pydata(co, [], [])
    rot = me.attributes.new('rot', 'FLOAT_VECTOR', 'POINT')
    rot.data.foreach_set('vector', [v for _, _, n in tp for v in (0.0, 0.0, math.atan2(-n[0], n[1]))])
    ob = bpy.data.objects.new('kiswah_pasak', me); coll.objects.link(ob)
    ng = bpy.data.node_groups.new('kiswah_pasak', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = ng.nodes.new('NodeGroupInput'); go = ng.nodes.new('NodeGroupOutput')
    oi = ng.nodes.new('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = peg_ob
    ip = ng.nodes.new('GeometryNodeInstanceOnPoints')
    na = ng.nodes.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT_VECTOR'; na.inputs['Name'].default_value = 'rot'
    try:
        er = ng.nodes.new('FunctionNodeEulerToRotation'); ng.links.new(na.outputs['Attribute'], er.inputs[0]); rsock = er.outputs[0]
    except RuntimeError:
        rsock = na.outputs['Attribute']
    ng.links.new(gi.outputs[0], ip.inputs['Points']); ng.links.new(oi.outputs['Geometry'], ip.inputs['Instance'])
    ng.links.new(rsock, ip.inputs['Rotation']); ng.links.new(ip.outputs['Instances'], go.inputs[0])
    md = ob.modifiers.new('pasak', 'NODES'); md.node_group = ng
    return [tali, ob]


def _tube(buf, pts, r, seg):
    vs, f = [], []
    for k, p in enumerate(pts):
        q = pts[min(k + 1, len(pts) - 1)]; o = pts[max(k - 1, 0)]
        d = np.array(q) - np.array(o); d /= np.linalg.norm(d)
        a = np.cross(d, (0, 0, 1)); a = a / (np.linalg.norm(a) + 1e-9) if np.linalg.norm(a) > 1e-6 else np.array((1.0, 0, 0))
        c = np.cross(d, a)
        for j in range(seg):
            th = 2 * math.pi * j / seg
            vs.append(tuple(np.array(p) + r * (math.cos(th) * a + math.sin(th) * c)))
    for k in range(len(pts) - 1):
        for j in range(seg):
            f.append((k * seg + j, k * seg + (j + 1) % seg, (k + 1) * seg + (j + 1) % seg, (k + 1) * seg + j))
    buf.add(vs, f, 0)


def _blob(buf, c, r):
    vs = [(c[0] + r * x, c[1] + r * y, c[2] + r * z) for x, y, z in
          ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    f = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    buf.add(vs, f, 0)


def _ring(buf, c, R, r, seg=10, sides=5):
    vs, f = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j in range(sides):
            b = 2 * math.pi * j / sides
            rr = R + r * math.cos(b)
            vs.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), c[2] + r * math.sin(b)))
    for i in range(seg):
        for j in range(sides):
            f.append((i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % seg) * sides + (j + 1) % sides, ((i + 1) % seg) * sides + j))
    buf.add(vs, f, 0)


# ---------------------------------------------------------------- white cloth (simulation)

class White:
    """White cloth grid: rest shape (straight, flaring slightly at the foot following the envelope) and folded start shape."""

    def __init__(self, stripe):
        P = gk.plan('quraisy')
        self.hl = holes(pad=0.05)
        r0 = Ring(P, 1.0)
        self.ring = Ring(P, W_DS, hole_breaks(self.hl, r0))
        zs, emax = stripe.envelope()
        # smoothed envelope (no dents to snag on)
        self.env_z, self.env_e = zs, _smooth_env(zs, emax)
        n_rows = int(round((W_TOP - W_BOT) / W_DZ))
        self.z = np.linspace(W_TOP, W_BOT, n_rows + 1)       # row 0 = top (pinned)
        self.d_rest = self.env(self.z) + W_GAP

    def env(self, z):
        return np.interp(z, self.env_z, self.env_e)

    def arrays(self):
        r = self.ring; N = r.N; R = len(self.z)
        rest = np.concatenate([r.pos(self.d_rest[:, None] * np.ones((1, N))), np.broadcast_to(self.z[:, None, None], (R, N, 1))], 2)
        init = rest.copy()
        kf = SIM['flat_rows']; dzf = SIM['fold_dz']
        for j in range(kf + 1, R):
            k = j - kf
            dz_rest = float(np.linalg.norm(rest[j, 0] - rest[j - 1, 0]))
            dr = math.sqrt(max(dz_rest ** 2 - dzf ** 2, 1e-6))
            d = self.d_rest[kf] + (dr if k % 2 else 0.0) + 0.002 * k      # accordion, widening slightly downward
            init[j, :, :2] = r.pos(np.full(N, d))
            init[j, :, 2] = self.z[kf] - k * dzf
        # faces (drop openings), order with outward normals
        sc = (r.s + np.where(np.arange(N) == N - 1, r.P, np.roll(r.s, -1))) / 2
        zc = (self.z[:-1] + self.z[1:]) / 2
        inside = np.zeros((R - 1, N), bool)
        for h in self.hl:
            inside |= ((sc[None, :] > h['s'][0]) & (sc[None, :] < h['s'][1]) & (zc[:, None] > h['z'][0]) & (zc[:, None] < h['z'][1]))
        rows = np.arange(R - 1)[:, None]; cols = np.arange(N)[None, :]
        i0 = rows * N + cols; i1 = rows * N + (cols + 1) % N; i2 = (rows + 1) * N + (cols + 1) % N; i3 = (rows + 1) * N + cols
        keep = ~inside
        F = np.stack([i0, i1, i2, i3], -1)[keep]               # rows run downward -> this order gives outward normals
        cf = np.stack([cols + 0 * rows, cols + 1 + 0 * rows, cols + 1 + 0 * rows, cols + 0 * rows], -1)[keep]
        rf = np.stack([rows + 0 * cols, rows + 0 * cols, rows + 1 + 0 * cols, rows + 1 + 0 * cols], -1)[keep]
        # vertices not used by any face (inside openings) are discarded
        used = np.zeros(R * N, bool); used[F.ravel()] = True
        remap = -np.ones(R * N, int); remap[used] = np.arange(used.sum())
        pin = np.zeros(R * N, bool); pin[:N] = True
        return dict(rest=rest.reshape(-1, 3)[used], init=init.reshape(-1, 3)[used], F=remap[F], pin=np.where(pin[used])[0], used=used, rest_grid=rest.reshape(-1, 3),
                    Um=np.concatenate([r.s, [r.P]])[cf], Vm=self.z[rf] - W_BOT)

    def params(self, A):
        """All simulation inputs, for the hash."""
        h = hashlib.sha1()
        for k in ('rest', 'init', 'F', 'pin'):
            h.update(np.ascontiguousarray(A[k]).tobytes())
        h.update(np.ascontiguousarray(self.env_e, np.float64).round(5).tobytes())
        meta = dict(versi=VERSI, sim=SIM, t=(T_W_IN, T_W_SETTLE), fps=era.FPS, blender=bpy.app.version[:2],
                    plan=gk.plan('quraisy'), ds=W_DS, dz=W_DZ, gap=W_GAP, geom=h.hexdigest())
        return meta, hashlib.sha1(json.dumps(meta, sort_keys=True).encode()).hexdigest()[:12]


def _smooth_env(z, e, win=0.6):
    """Striped cloth envelope widened: maximum within a +-0.6 m window (gentler slope on the foot flare, the white cloth
    does not snag) and never smaller than the original."""
    out = e.copy()
    for i in range(len(z)):
        out[i] = e[np.abs(z - z[i]) <= win].max()
    return out


def _proxy(white, sc):
    """Collision proxy: a smooth tube at the striped cloth envelope (no openings), plus the ground."""
    P = gk.plan('quraisy'); r = Ring(P, 0.15)
    zs = np.concatenate([[0.0], np.arange(0.2, W_TOP + 0.2, 0.2)])
    d = white.env(np.maximum(zs, Z_HEM0)) + 0.004
    R, N = len(zs), r.N
    V = np.concatenate([r.pos(d[:, None] * np.ones((1, N))), np.broadcast_to(zs[:, None, None], (R, N, 1))], 2).reshape(-1, 3)
    rows = np.arange(R - 1)[:, None]; cols = np.arange(N)[None, :]
    F = np.stack([rows * N + cols, (rows + 1) * N + cols, (rows + 1) * N + (cols + 1) % N, rows * N + (cols + 1) % N], -1).reshape(-1, 4)
    me = _mesh('kiswah_proksi', V, F)
    ob = bpy.data.objects.new('kiswah_proksi', me); sc.collection.objects.link(ob)
    ob.modifiers.new('tabrak', 'COLLISION')
    ob.collision.thickness_outer = SIM['thick']; ob.collision.cloth_friction = SIM['friction']; ob.collision.damping = 0.4
    gm = _mesh('kiswah_tanah', np.array([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], float), np.array([[0, 1, 2, 3]]))
    g = bpy.data.objects.new('kiswah_tanah', gm); sc.collection.objects.link(g)
    g.modifiers.new('tabrak', 'COLLISION'); g.collision.thickness_outer = 0.01; g.collision.cloth_friction = 5.0
    return [ob, g]


def bake_white(white, A):
    """White cloth simulation in a temporary scene; returns (F, V, 3) world positions per frame."""
    f0, f1 = era.frame(T_W_IN), era.frame(T_W_SETTLE)
    sc = bpy.data.scenes.new('kiswah_bake')
    sc.render.fps = era.FPS; sc.frame_start = f0; sc.frame_end = f1
    me = _mesh('kiswah_putih_sim', A['init'], A['F'])
    ob = bpy.data.objects.new('kiswah_putih_sim', me); sc.collection.objects.link(ob)
    ob.shape_key_add(name='Basis')
    kr = ob.shape_key_add(name='lurus', from_mix=False)
    kr.data.foreach_set('co', np.ascontiguousarray(A['rest'], np.float32).ravel())
    kr.value = 0.0                                    # Blender 5: a new key has value 1; start shape = Basis (folded)
    vg = ob.vertex_groups.new(name='pin'); vg.add([int(i) for i in A['pin']], 1.0, 'REPLACE')
    cols = _proxy(white, sc)
    md = ob.modifiers.new('kain', 'CLOTH'); s = md.settings; c = md.collision_settings
    s.quality = SIM['quality']; s.mass = SIM['mass']; s.air_damping = SIM['air']
    s.tension_stiffness = SIM['tension']; s.compression_stiffness = SIM['compression']
    s.shear_stiffness = SIM['shear']; s.bending_stiffness = SIM['bending']
    s.bending_model = SIM['bmodel']
    s.tension_damping = SIM['tdamp']; s.compression_damping = SIM['tdamp']; s.shear_damping = SIM['sdamp']; s.bending_damping = SIM['bdamp']
    s.vertex_group_mass = 'pin'; s.pin_stiffness = SIM['pin']; s.rest_shape_key = kr
    c.use_collision = True; c.distance_min = SIM['dist']; c.collision_quality = SIM['cq']; c.use_self_collision = False
    md.point_cache.frame_start = f0; md.point_cache.frame_end = f1
    out = np.zeros((f1 - f0 + 1, len(A['init']), 3), np.float32)
    t0 = time.time()
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        ev = ob.evaluated_get(sc.view_layers[0].depsgraph)
        co = np.empty(len(ev.data.vertices) * 3, np.float32); ev.data.vertices.foreach_get('co', co)
        out[f - f0] = co.reshape(-1, 3)
        if (f - f0) % 12 == 0:
            print(f'[kiswah] bake frame {f} ({time.time() - t0:.0f} s)', flush=True)
    for o in [ob] + cols:
        d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    bpy.data.scenes.remove(sc)
    return out, time.time() - t0


def white_frames(white, A):
    """Load the bake from cache if the hash matches, otherwise bake and save."""
    meta, hsh = white.params(A)
    os.makedirs(BAKE_DIR, exist_ok=True)
    fn = os.path.join(BAKE_DIR, f'putih_{hsh}.npz')
    if os.path.exists(fn):
        co = np.load(fn)['co']
        if co.shape[1] == len(A['init']):
            print(f'[kiswah] white cloth bake from cache {os.path.relpath(fn, ROOT)}', flush=True)
            return co, hsh, None
    co, dt = bake_white(white, A)
    np.savez_compressed(fn, co=co)
    meta.update(detik_bake=round(dt, 1), frame=[era.frame(T_W_IN), era.frame(T_W_SETTLE)], verteks=len(A['init']))
    with open(fn[:-4] + '.json', 'w') as fh:
        json.dump(meta, fh, indent=1, sort_keys=True)
    print(f'[kiswah] white cloth bake {dt:.0f} s -> {os.path.relpath(fn, ROOT)}', flush=True)
    return co, hsh, dt


T_W_MUNCUL = 6.5                                      # the folds of the white cloth start paying out from under the roof lip


def _mat_putih_muncul():
    """White cloth material with a keyframed reveal: at 6.5-7.0 s only the part above a descending limit is visible, so the
    simulation's starting folds pay out from under the roof lip instead of popping in. After 7.0 the whole cloth is visible."""
    m = M('kiswah_white').copy(); m.name = 'kiswah_white_muncul'; nt = m.node_tree; N = nt.nodes
    out = next(n for n in N if n.type == 'OUTPUT_MATERIAL' and n.is_active_output); src = out.inputs['Surface'].links[0].from_socket
    tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sp.inputs[0])
    v = N.new('ShaderNodeValue'); v.name = 'batas_muncul'; s = v.outputs[0]
    for t, z in ((T_W_MUNCUL, 0.0), (T_W_IN, -1.0), (T_W_IN + 1 / era.FPS, -100.0)):      # local z: 0 = top edge of the cloth
        s.default_value = z; s.keyframe_insert('default_value', frame=era.frame(t))
    for fc in era._fcurves(nt.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    gt = N.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; nt.links.new(sp.outputs[2], gt.inputs[0]); nt.links.new(s, gt.inputs[1])
    mx = N.new('ShaderNodeMixShader'); tr = N.new('ShaderNodeBsdfTransparent')
    nt.links.new(gt.outputs[0], mx.inputs[0]); nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(src, mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
    return m


def _buang_lipatan(ob):
    """6.5-7.0 s: faces entirely below the _mat_putih_muncul limit are deleted (Geometry Nodes), because dozens of transparent
    fold layers seen edge-on exceed the transparent bounce limit and turn into black lines at the corners."""
    ng = bpy.data.node_groups.new('kiswah_putih_muncul', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes; K = ng.links; gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    v = N.new('ShaderNodeValue'); s = v.outputs[0]
    for t, z in ((T_W_MUNCUL, 0.0), (T_W_IN, -1.0), (T_W_IN + 1 / era.FPS, -100.0)):
        s.default_value = z - 0.065; s.keyframe_insert('default_value', frame=era.frame(t))      # 0.065: half a grid row
    for fc in era._fcurves(ng.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    ps = N.new('GeometryNodeInputPosition'); sp = N.new('ShaderNodeSeparateXYZ'); K.new(ps.outputs[0], sp.inputs[0])
    lt = N.new('ShaderNodeMath'); lt.operation = 'LESS_THAN'; K.new(sp.outputs[2], lt.inputs[0]); K.new(s, lt.inputs[1])
    dl = N.new('GeometryNodeDeleteGeometry'); dl.domain = 'FACE'; dl.mode = 'ALL'
    K.new(gi.outputs[0], dl.inputs['Geometry']); K.new(lt.outputs[0], dl.inputs['Selection']); K.new(dl.outputs[0], go.inputs[0])
    ob.modifiers.new('muncul', 'NODES').node_group = ng


def build_white(stripe, coll):
    white = White(stripe); A = white.arrays()
    co, hsh, dt = white_frames(white, A)
    poly = gk.plan('quraisy'); cx = sum(p[0] for p in poly) / 4; cy = sum(p[1] for p in poly) / 4
    org = np.round(np.array([cx, cy, W_TOP]) * 256).astype(np.float32) / 256          # multiples of 1/256 m: the shapes stay easy to compress
    r = white.ring; kol = np.broadcast_to(_tak_tampak(r, (2, 3))[None, :], (len(white.z), r.N)).ravel()[A['used']]     # SE and SW not visible from 7-13.4 s

    def hemat(x):
        y = _bulat(x); y[kol] = np.round(y[kol] * 64) / 64
        return y - org
    me = _mesh('kiswah_putih', co[0] - org, A['F'])
    _uv(me, 'UVMap', A['Um'], A['Vm'])                         # meters, from the rest shape
    me.materials.append(_mat_putih_muncul())
    ob = bpy.data.objects.new('kiswah_putih', me); ob.location = tuple(org); coll.objects.link(ob)
    ob['bake_hash'] = hsh
    _buang_lipatan(ob)
    # shape key per frame; value 0-1-0 linear between neighbouring frames, the last key is held
    ob.shape_key_add(name='Basis')
    f0 = era.frame(T_W_IN); keys = []
    for k in range(1, len(co)):
        kb = ob.shape_key_add(name=f'f{f0 + k:04d}', from_mix=False)
        kb.data.foreach_set('co', np.ascontiguousarray(hemat(co[k]) if k < len(co) - 1 else co[k] - org).ravel())
        kb.value = 0.0
        keys.append(kb)
    for k, kb in enumerate(keys, start=1):
        f = f0 + k
        for ff, val in ((f - 1, 0.0), (f, 1.0)) + (((f + 1, 0.0),) if k < len(keys) else ()):
            kb.value = val; kb.keyframe_insert('value', frame=ff)
    ad = me.shape_keys.animation_data
    if ad and ad.action:
        for fc in era._fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    # lift 12.6-13.4: shape keys from the rope-pull simulation (angkat_bake)
    ca, fa, _ = angkat_bake(white, A, co[-1], hsh); n0 = len(keys); keys[-1].value = 1.0; keys[-1].keyframe_insert('value', frame=fa)
    keys[-1].value = 0.0; keys[-1].keyframe_insert('value', frame=fa + 1)
    for k in range(1, len(ca)):
        kb = ob.shape_key_add(name=f'f{fa + k:04d}', from_mix=False); kb.data.foreach_set('co', np.ascontiguousarray(hemat(ca[k])).ravel())
        for ff, val in ((fa + k - 1, 0.0), (fa + k, 1.0)) + (((fa + k + 1, 0.0),) if k < len(ca) - 1 else ()):
            kb.value = val; kb.keyframe_insert('value', frame=ff)
        keys.append(kb)
    for fc in era._fcurves(me.shape_keys.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    return ob, len(keys), dt

# ================================================================ cloth solver (stage 5)

class Kain:
    """Small-step XPBD cloth solver on an R x N grid, numpy float32, single thread, deterministic.

    Row 0 = top edge, columns wrap around (N free). Warp (vertical) and weft (horizontal) distance constraints, soft diagonal
    shear, bending (second Laplacian, linear), long-range attachment to the roof edge (the cloth does not stretch), air
    drag along the normal, collision with a convex body (+ the cloth envelope below) and a sloping base, friction,
    and prevention of folds passing through each other (column order along the wall is preserved)."""

    def __init__(self, Lh, Lv, alive, mass, bend_h, bend_v, P):
        f32 = lambda a: np.ascontiguousarray(a, np.float32)
        self.R, self.N = alive.shape
        self.P = P
        self.alive = alive.copy()
        self.w0 = f32(np.where(alive, 1.0 / mass, 0.0))
        self.set_rest(Lh, Lv)
        a = alive
        self.mh = f32(a & np.roll(a, -1, 1)); self.mv = f32(a[:-1] & a[1:])
        self.md1 = f32(a[:-1] & np.roll(a, -1, 1)[1:]); self.md2 = f32(a[1:] & np.roll(a, -1, 1)[:-1])
        ah = a & np.roll(a, 1, 1) & np.roll(a, -1, 1)
        self.bh = f32(np.where(ah, bend_h, 0.0))
        av = np.zeros_like(a); av[1:-1] = a[1:-1] & a[:-2] & a[2:]
        self.bv = f32(np.where(av, bend_v, 0.0))
        self.imass = f32(1.0 / mass)

    def set_rest(self, Lh, Lv):
        f32 = lambda a: np.ascontiguousarray(a, np.float32)
        self.Lh, self.Lv = f32(Lh), f32(Lv)
        self.Ld1 = f32(np.sqrt(((Lh[:-1] + Lh[1:]) / 2) ** 2 + ((Lv + np.roll(Lv, -1, 1)) / 2) ** 2)); self.Ld2 = self.Ld1

    @staticmethod
    def _corr(pa, pb, wa, wb, L, m, al, kc):
        """Correct one group of distance constraints: return the vector c*(pb-pa); kc = relative stiffness under compression."""
        d = pb - pa
        l = np.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]) + 1e-9
        e = l - L
        if kc < 1.0:
            e = np.where(e < 0, e * np.float32(kc), e)
        c = e * m / (l * (wa + wb + al) + 1e-12)
        d *= c
        return d

    def vertical(self, p, w):
        kc = self.P['kc_v']
        for o in (0, 1):
            a = slice(o, self.R - 1, 2); b = slice(o + 1, self.R, 2)
            wa, wb = w[a], w[b]
            d = self._corr(p[:, a], p[:, b], wa, wb, self.Lv[a], self.mv[a], 0.0, kc)
            p[:, a] += wa * d; p[:, b] -= wb * d

    def horizontal(self, p, w):
        kc = self.P['kc_h']; N = self.N
        kel = [(slice(0, N - 1, 2), slice(1, N, 2)), (slice(1, N - 1, 2), slice(2, N, 2)), (slice(N - 1, N), slice(0, 1))]
        for a, b in kel:                                       # even, odd, joint from the last column to 0
            d = self._corr(p[:, :, a], p[:, :, b], w[:, a], w[:, b], self.Lh[:, a], self.mh[:, a], 0.0, kc)
            p[:, :, a] += w[:, a] * d; p[:, :, b] -= w[:, b] * d

    def shear(self, p, w, al):
        for o in (0, 1):
            a = slice(o, self.R - 1, 2); b = slice(o + 1, self.R, 2)
            pb = np.roll(p[:, b], -1, 2); wb = np.roll(w[b], -1, 1)
            d = self._corr(p[:, a], pb, w[a], wb, self.Ld1[a], self.md1[a], al, 1.0)
            p[:, a] += w[a] * d; p[:, b] -= np.roll(wb * d, 1, 2)
            pa = np.roll(p[:, a], -1, 2); wa = np.roll(w[a], -1, 1)
            d = self._corr(p[:, b], pa, w[b], wa, self.Ld2[a], self.md2[a], al, 1.0)
            p[:, b] += w[b] * d; p[:, a] -= np.roll(wa * d, 1, 2)

    def bend_acc(self, x):
        C = (np.roll(x, 1, 2) + np.roll(x, -1, 2) - 2 * x) * self.bh
        acc = 2 * C - np.roll(C, 1, 2) - np.roll(C, -1, 2)
        D = np.zeros_like(x); D[:, 1:-1] = (x[:, :-2] + x[:, 2:] - 2 * x[:, 1:-1]) * self.bv[1:-1]
        acc += 2 * D; acc[:, 1:] -= D[:, :-1]; acc[:, :-1] -= D[:, 1:]
        return acc * self.imass

    def normals(self, x):
        du = np.roll(x, -1, 2) - np.roll(x, 1, 2)
        dv = np.empty_like(x); dv[:, 1:-1] = x[:, 2:] - x[:, :-2]; dv[:, 0] = x[:, 1] - x[:, 0]; dv[:, -1] = x[:, -1] - x[:, -2]
        n = np.stack([dv[1] * du[2] - dv[2] * du[1], dv[2] * du[0] - dv[0] * du[2], dv[0] * du[1] - dv[1] * du[0]])
        n /= np.sqrt((n * n).sum(0)) + 1e-9
        return n


class Badan:
    """Convex body (4-sided plan, may change every step) + envelope e(wall, x, z) + sloping shadharwan base."""

    def __init__(self, poly, z_top, gap, env=None, base=None, z_floor=0.03):
        self.gap, self.z_top, self.env, self.base, self.z_floor = gap, z_top, env, base, z_floor
        self.set_poly(poly)

    def set_poly(self, poly):
        W = dk.walls(poly)
        self.A = np.array([w[0] for w in W], np.float32); self.n = np.array([w[4] for w in W], np.float32)
        self.t = np.array([w[3] for w in W], np.float32); self.c0 = (self.A * self.n).sum(1)
        self.cx = (self.A * self.t).sum(1)

    def solve(self, p, x, w, mu, cache):
        """Push out points that went in; friction on points that touch. The cache is recomputed every few steps."""
        s = np.stack([p[0] * self.n[i, 0] + p[1] * self.n[i, 1] - self.c0[i] for i in range(4)])
        k = s.argmax(0); sd = np.take_along_axis(s, k[None], 0)[0]
        nx, ny = self.n[:, 0][k], self.n[:, 1][k]
        if self.env is not None:
            if cache.get('g') is None or cache['age'] >= 4:
                tx, ty = self.t[:, 0][k], self.t[:, 1][k]
                along = p[0] * tx + p[1] * ty - self.cx[k]
                cache['g'] = self.env(k, along, p[2]); cache['age'] = 0
            cache['age'] += 1
            g = cache['g']
        else:
            g = self.gap
        dyn = w > 0
        hit = (sd < g) & (p[2] < self.z_top) & dyn
        push = np.where(hit, g - sd, 0.0).astype(np.float32)
        p[0] += push * nx; p[1] += push * ny
        if self.base is not None:                          # sloping base: z >= base height at distance sd
            sdn = np.maximum(sd, g)
            zb = self.base(k, sdn)
            low = (p[2] < zb) & dyn
            p[2] = np.where(low, p[2] + (zb - p[2]) * 0.5, p[2])
            hit |= low
        lowf = (p[2] < self.z_floor) & dyn
        p[2] = np.where(lowf, self.z_floor, p[2]); hit |= lowf
        fr = np.where(hit, np.float32(mu), np.float32(0.0))
        p -= fr * (p - x) * 1.0
        # friction must not push points back into the body
        if mu > 0:
            sd2 = p[0] * nx + p[1] * ny - self.c0[k]
            back = np.where(hit & (sd2 < g) & (p[2] < self.z_top), g - sd2, 0.0).astype(np.float32)
            p[0] += back * nx; p[1] += back * ny
        return hit


class Riak:
    """Deterministic smooth random field: sum of sine waves in (s, z, t), value +-1."""

    def __init__(self, seed, P, waves=14, k=(1, 9), kz=(0.2, 1.6), om=(1.0, 6.0)):
        r = np.random.default_rng(seed)
        self.ks = 2 * np.pi * r.integers(k[0], k[1] + 1, waves) / P                # periodic around the perimeter
        self.kz = r.uniform(*kz, waves) * r.choice([-1, 1], waves); self.om = r.uniform(*om, waves) * r.choice([-1, 1], waves)
        self.ph = r.uniform(0, 2 * np.pi, waves); self.a = 1.0 / np.sqrt(waves / 2.0)

    def __call__(self, s, z, t):
        out = 0.0
        for a, b, c, d in zip(self.ks, self.kz, self.om, self.ph):
            out = out + np.sin(a * s + b * z + c * t + d)
        return (out * self.a).astype(np.float32)


def smooth_noise(s, P, seed, n0, n1):
    """Smooth noise periodic around the perimeter, +-1 (waves n0..n1 per perimeter)."""
    r = np.random.default_rng(seed); out = np.zeros_like(s, dtype=float); tot = 0
    for n in range(n0, n1 + 1):
        a = r.uniform(0.4, 1.0) / math.sqrt(n); tot += a * a / 2
        out += a * np.sin(2 * np.pi * n * s / P + r.uniform(0, 2 * np.pi))
    return out / math.sqrt(tot) / 1.6


# ================================================================ red and black cloth: lowered from the roof edge

class Jatuh:
    """Cloth lowered from the roof: folded behind the parapet, paid out over the roof edge (rows that have not yet passed
    are kinematic on the 'lintasan' [path]), then hanging free: gravity, weighted hem, air trapped behind the cloth blows
    the hem out, the brake at the end of paying out tightens the folds, then it rests. Rows are stored by s = final path
    distance from the outer roof edge (s < 0: the part folded on top of the parapet, which stays there)."""

    SD = 0.09                                     # kinematic rows down to 9 cm below the roof edge

    def __init__(self, nama, poly, z_top, z_hem, ds, dz, holes, C, seed, breaks_extra=None):
        self.nama, self.poly, self.z_top, self.z_hem, self.C, self.seed = nama, poly, z_top, z_hem, C, seed
        self.D, self.r, self.win = C['D'], 0.07, C.get('win', 0.36)
        self.q = math.pi * self.r / 2; self.ZE = z_top + C.get('atas', 0.03)
        self.holes = holes
        br = {i: list((breaks_extra or {}).get(i, [])) for i in range(4)}
        for i, (a, b, L, t, n) in enumerate(dk.walls(poly)):          # a column exactly on every seam
            npn = max(1, int(round(L / PANEL_KINI))); br[i] += [k * L / npn for k in range(1, npn)]
            br[i] = [x for k, x in enumerate(br[i]) if all(abs(x - y) > 0.02 for y in br[i][:k])]
        self.ring = r = Ring(poly, ds, br, d_ref=self.D)
        N = r.N
        s_hem = self.ZE - self.r - z_hem; self.s_hem = s_hem
        rows = [-(self.q + self.win + 0.16), -(self.q + self.win), -(self.q + self.win * 0.5), -self.q, -self.q / 2, 0.0, 0.05, 0.12]
        n = int(round((s_hem - 0.24 - 0.12) / dz)); body = list(np.linspace(0.12, s_hem - 0.24, n + 1)[1:])
        foot = [s_hem - 0.18, s_hem - 0.12, s_hem - 0.06, s_hem - 0.025, s_hem]
        forced = sorted({self.s_of_z(z) for h in holes for z in h['z'] if 0.2 < self.s_of_z(z) < s_hem - 0.3})
        mid = [x for x in rows[6:] + body if all(abs(x - f) > 0.45 * dz for f in forced)] + forced
        self.s = np.array(sorted(rows[:6] + mid + foot)); self.R = len(self.s)
        self.zf = np.where(self.s >= 0, self.ZE - self.r - self.s, self.ZE)      # final height of each row (outer face)
        self.seams, self.dseam = self._seams()
        dc = np.min(r.cdist(r.s[:, None], r.s_corner[None, :]), axis=1)
        wc = ss(0.03, 0.45, dc)
        nz = lambda sd, a, b: smooth_noise(r.s, r.P, seed + sd, a, b)
        # pleats at the roof edge: the cloth's slack becomes vertical folds of irregular spacing and depth
        self.fase = ph = 2 * np.pi * r.s / C['lipit_lambda'] + 2.6 * nz(1, 6, 30); self.wc = wc
        amp = C['lipit'] * np.clip(0.62 + 0.55 * nz(2, 5, 22), 0.12, 1.4)
        self.a = np.maximum(amp * wc * (0.5 + 0.5 * np.sin(ph)) ** 1.3 * (1 - 0.35 * np.exp(-(self.dseam / 0.05) ** 2)), 0.0)
        # corners follow the front faces: the paying-out time differs around the perimeter
        self.delay = C['susul'] * (ss(0.0, 1.0, 1 - np.clip(dc / 4.2, 0, 1)) * 0.72 + 0.28 * (0.5 + 0.5 * nz(3, 2, 9)))
        self.delay -= self.delay.min()
        self.U = s_hem + self.q + self.win * 0.95
        self.alive = self._alive()

    def s_of_z(self, z):
        return self.ZE - self.r - z

    def _seams(self):
        r = self.ring; out = list(r.s_corner)
        for i, (a, b, L, t, n) in enumerate(r.W):
            npn = max(1, int(round(L / PANEL_KINI)))
            out += [r.s_of(i, 0.0) + k * L / npn for k in range(1, npn)]
        out = np.array(out)
        return out, np.min(r.cdist(r.s[:, None], out[None, :]), axis=1)

    def hole_dist(self, s, z):
        """Rough signed distance to the opening edge (positive outside)."""
        out = np.full(np.broadcast(s, z).shape, 9.0)
        for h in self.holes:
            c = 0.5 * (h['s'][0] + h['s'][1]); hw = 0.5 * (h['s'][1] - h['s'][0])
            dx = self.ring.cdist(s, c) - hw; dz_ = np.maximum(h['z'][0] - z, z - h['z'][1])
            out = np.minimum(out, np.where((dx < 0) & (dz_ < 0), np.maximum(dx, dz_), np.hypot(np.maximum(dx, 0), np.maximum(dz_, 0))))
        return out

    def face_mask(self):
        r = self.ring; N = r.N
        sc = (r.s + np.where(np.arange(N) == N - 1, r.P, np.roll(r.s, -1))) / 2
        zc = np.where(self.s[:-1] < 0, self.z_top + 0.03, (self.zf[:-1] + self.zf[1:]) / 2)
        return ~(self.hole_dist(sc[None, :], zc[:, None]) < -1e-4)

    def _alive(self):
        F = self.face_mask(); a = np.zeros((self.R, self.ring.N), bool); G = np.roll(F, 1, 1)
        a[:-1] |= F | G; a[1:] |= F | G
        return a

    # paying-out path ---------------------------------------------------------------------------------
    def lintas(self, sig, B=None, Bi=None):
        """Positions (3, J, N) for path distance sig (J, N): behind the wall -> horizontal over the wall -> bend at the roof
        edge -> down outside the wall. Pleats a(s) along the path normal. B = column base on the outer edge, Bi = base for
        the inner end (differs from B only while the plan is changing)."""
        r = self.ring; B = r.B if B is None else B; Bi = B if Bi is None else Bi
        th = np.clip(-sig / self.r, 0.0, np.pi / 2); c, s_ = np.cos(th), np.sin(th)
        inn = np.clip(-sig - self.q, 0.0, self.win); over = np.clip(-sig - self.q - self.win, 0.0, 1.2)
        luar = over <= 0
        d = self.D - self.r + self.r * c - inn + self.a * c * luar
        z = self.ZE - self.r + self.r * s_ - np.maximum(sig, 0.0) - over + self.a * s_ * luar * np.exp(-inn / 0.25)
        g = inn / self.win; cen = Bi.mean(0); dp = np.maximum(d, 0.0); dn = np.maximum(-d, 0.0) / 6.2
        out = np.empty((3,) + sig.shape, np.float32)
        for k in (0, 1):
            b = B[:, k] * (1 - g) + Bi[:, k] * g
            out[k] = b + r.Nn[:, k] * dp + (cen[k] - b) * dn
        out[2] = z
        return out

    def ulur(self, t):
        """(paid-out length, speed) at t seconds after release: accelerate v0 -> v1, then brake."""
        C = self.C; T, tr, v0 = C['T'], C['rem'], C['v0']; tb = T - tr
        v1 = (self.U - 0.5 * v0 * tb) / (0.5 * tb + 0.5 * tr)
        t = np.clip(t, 0.0, T); a = (v1 - v0) / tb
        y1 = v0 * t + 0.5 * a * t * t; yb = v0 * tb + 0.5 * a * tb * tb
        u = np.clip(t - tb, 0, None)
        return np.where(t < tb, y1, yb + v1 * u - 0.5 * v1 / tr * u * u), np.where(t < tb, v0 + a * t, v1 * (1 - u / tr))

    # simulation --------------------------------------------------------------------------------------
    def grid(self):
        C, r = self.C, self.ring; N, R = r.N, self.R
        p0 = r.pos(self.D + self.a); seg = np.linalg.norm(np.roll(p0, -1, 0) - p0, axis=1)
        dh = self.s_hem - self.s                                              # distance to the hem
        full = 1.0 + C['longgar'] * ss(self.s_hem * 0.75, 0.0, dh)
        Lh = seg[None, :] * full[:, None]
        seam = np.exp(-(self.dseam / 0.02) ** 2)
        Lv = np.diff(self.s)[:, None] * (1.0 - C['kerut'] * seam[None, :])
        mass = (1.0 + C['m_kelim'] * np.exp(-(dh / 0.07) ** 2))[:, None] * (1.0 + 0.5 * seam[None, :])
        nc = (r.wall >= 0).astype(float)
        bh = C['lentur_h'] * nc[None, :] * (1 + 1.5 * np.exp(-(dh / 0.08) ** 2))[:, None] * (1 + seam[None, :])
        h = 0.5 * (seg + np.roll(seg, 1))                                     # B/h^4, limited so the explicit step stays stable
        bh = np.minimum(bh * (0.05 / np.maximum(h, 0.02)) ** 4, 12000.0)
        bv = np.full((R, N), C['lentur_v']) * (1 + 2 * seam[None, :])
        return Kain(Lh, Lv, self.alive, np.broadcast_to(mass, (R, N)).copy(), bh, bv, C)

    def run(self, f0, f1, adegan, x0=None):
        """Simulate frames f0..f1; t = seconds since f0. adegan(t) -> dict: badan (body, a Badan), then optionally B, Bi (column
        base), skala (weft length scale per column), lipit (roof edge pleat per column), pusat (horizontal target (2, R, N),
        stiffness), tarik (flat indices, target (3, k), stiffness). x0 = start shape (cloth already hanging; no paying out).
        Result (F, 3, R, N) float32."""
        C, r = self.C, self.ring; N, R = r.N, self.R
        K = self.grid(); nsub = C['sub']; dt = np.float32(1.0 / era.FPS / nsub); Lh0 = K.Lh.copy()
        s = self.s[:, None]; sd = self.SD
        wl = np.where((r.wall >= 0) & (np.roll(r.wall, -1) == r.wall), r.wall, -1)
        tw = np.array([w[3] for w in r.W])
        tx = np.where(wl >= 0, tw[wl, 0], 0).astype(np.float32); ty = np.where(wl >= 0, tw[wl, 1], 0).astype(np.float32)
        mmin = (0.18 * Lh0[0] * (wl >= 0)).astype(np.float32); ordm = K.mh * (wl >= 0)
        ks = r.s[None, :].astype(np.float32)
        n1 = Riak(self.seed + 11, r.P, 12, (6, 40), (0.1, 0.9), (2.0, 9.0))
        n2 = Riak(self.seed + 12, r.P, 14, (2, 26), (0.3, 2.2), (1.0, 7.0))
        Nx, Ny = r.Nn[:, 0].astype(np.float32), r.Nn[:, 1].astype(np.float32)
        dh = (self.s_hem - self.s)[:, None].astype(np.float32)
        jatuh = x0 is None
        x = self.lintas(np.broadcast_to(s - self.U, (R, N))) if jatuh else x0.astype(np.float32).copy()
        v = np.zeros_like(x); sig = np.broadcast_to(s, (R, N)); kin = sig <= sd
        out = np.empty((f1 - f0 + 1, 3, R, N), np.float32); out[0] = x
        cache = {}; nrm = un = None; t0 = time.time(); ka = np.float32(C['udara']); step = 0
        T = C['T'] + (float(self.delay.max()) if jatuh else 0.0); diam = C['diam']
        for f in range(1, f1 - f0 + 1):
            for k in range(nsub):
                step += 1; t = ((f - 1) + (k + 1) / nsub) / era.FPS
                if jatuh:
                    y, vy = self.ulur(t - self.delay)
                    sig = s - (self.U - y)[None, :]; kin = sig <= sd
                else:
                    vy = np.zeros(N)
                w = np.where(kin, np.float32(0), K.w0)
                A = adegan(t); B, Bi = A.get('B'), A.get('Bi')
                if A.get('lipit') is not None:
                    self.a = A['lipit']
                if A.get('skala') is not None:
                    K.Lh = Lh0 * A['skala']
                if nrm is None or step % 4 == 0:                    # wind: air trapped near the hem + turbulence
                    nrm = K.normals(x); zz = x[2]
                    fall = np.maximum(vy, 0)[None, :].astype(np.float32)
                    late = float(ss(T + 1.0, T - 0.1, t))
                    un = C['tiup'] * fall * np.exp(-dh / C['tiup_h']) * (0.6 + 0.55 * n1(ks, zz, t))
                    un = un + C['golak'] * (0.25 + 0.75 * late) * n2(ks, zz, t) * ss(0.0, 2.5, self.ZE - zz)
                    un = un * float(1 - ss(diam - 0.9, diam - 0.2, t))
                    un = (un * (Nx * nrm[0] + Ny * nrm[1])).astype(np.float32)
                vn = (v * nrm).sum(0) - un
                an = -ka * np.abs(vn) * vn / (1 + ka * np.abs(vn) * dt * 2) * K.imass
                acc = K.bend_acc(x); acc += an * nrm; acc[2] -= np.float32(9.81)
                if A.get('pusat') is not None:                      # horizontal pull to the new walls (plan changes)
                    tg, kp = A['pusat']; kp = np.float32(kp)
                    for a in (0, 1):
                        acc[a] += kp * (tg[a] - x[a]) - np.float32(1.7) * np.sqrt(kp) * v[a]
                v += dt * acc
                late2 = float(ss(T + 0.15, diam, t))                # damping: internal (viscosity), air, final braking
                v += np.float32(C['visk']) * (np.roll(v, 1, 2) + np.roll(v, -1, 2) - 2 * v) * K.alive
                v[:, 1:-1] += np.float32(C['visk']) * (v[:, 2:] + v[:, :-2] - 2 * v[:, 1:-1])
                v *= np.float32(math.exp(-float(dt) * (C['redam'] + 9.0 * late2)))
                p = x + v * dt
                J = int(np.where(kin.any(1))[0].max()) + 1
                p[:, :J] = np.where(kin[:J], self.lintas(sig[:J], B, Bi), p[:, :J])
                pe = self.lintas(np.full((1, N), sd), B, Bi)
                if A.get('tarik') is not None:
                    idx, tgt, kk = A['tarik']; q = p.reshape(3, -1)
                    q[:, idx] += (tgt - q[:, idx]) * np.float32(kk)
                K.vertical(p, w); K.horizontal(p, w)
                K.shear(p, w, np.float32(1.0 / (C['geser'] * float(dt) ** 2)))
                # column order along the wall is preserved: folds do not pass through each other
                g = np.roll(p[:2], -1, 2) - p[:2]; g = g[0] * tx + g[1] * ty
                e = np.where(g < mmin, (mmin - g) * 0.5, 0) * ordm
                wb = np.roll(w, -1, 1) > 0; ea = e * (w > 0)
                p[0] += np.roll(e * tx * wb, 1, 1) - ea * tx; p[1] += np.roll(e * ty * wb, 1, 1) - ea * ty
                # long-range attachment to the roof edge: the cloth does not stretch
                dd = p - pe; l = np.sqrt((dd * dd).sum(0)); mx = np.maximum(sig - sd, 0) * 1.004 + 0.002
                c = np.where((l > mx) & (w > 0), mx / (l + 1e-6), 1.0).astype(np.float32)
                p = np.where(w > 0, pe + dd * c, p)
                A['badan'].solve(p, x, w, C['gesek'] * (1 + 6 * late2), cache)
                v = (p - x) / dt; x = p
            out[f] = x
            if f % 12 == 0:
                print(f'[kiswah] {self.nama} frame {f0 + f} ({time.time() - t0:.0f} s) v max {np.abs(v).max():.1f}', flush=True)
        m = 10                                                       # blend into the final shape: comes to rest without a jump
        for i in range(m):
            u = float(ss(0, 1, (i + 1) / m)); j = len(out) - m + i
            out[j] = out[j] * (1 - u) + out[-1] * u
        return out, time.time() - t0


def selubung(J, x, poly, tambah=0.022, dasar=0.04, sel=0.1):
    """Minimum distance function e(wall, x, z) for the next cloth: outer surface of cloth J (rest shape x) + tambah (extra)."""
    W = dk.walls(poly); a = J.alive; nz = int(math.ceil((J.z_top + 1.0) / sel)); tabs = []
    X, Y, Z = (x[k][a] for k in range(3)); L_maks = max(w[2] for w in W); nx = int(math.ceil((L_maks + 1.0) / sel)) + 1
    sd = np.stack([(X - w[0][0]) * w[4][0] + (Y - w[0][1]) * w[4][1] for w in W]); k = sd.argmax(0)
    T = np.full((4, nx, nz), dasar, np.float32)
    for i, w in enumerate(W):
        m = (k == i) & (sd[i] > 0) & (Z < J.z_top - 0.02); al = (X - w[0][0]) * w[3][0] + (Y - w[0][1]) * w[3][1]
        ix = np.clip(((al[m] + 0.5) / sel).round().astype(int), 0, nx - 1); iz = np.clip((Z[m] / sel).round().astype(int), 0, nz - 1)
        np.maximum.at(T[i], (ix, iz), (sd[i][m] + tambah).astype(np.float32))
        for _ in range(2):                                           # widen by 1-2 cells, then smooth
            Q = T[i].copy()
            for dx, dz_ in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                Q = np.maximum(Q, np.roll(T[i], (dx, dz_), (0, 1)) - 0.004)
            T[i] = Q
        T[i] = np.maximum(T[i], (T[i] * 2 + np.roll(T[i], 1, 0) + np.roll(T[i], -1, 0) + np.roll(T[i], 1, 1) + np.roll(T[i], -1, 1)) / 6)

    def env(kk, along, z):
        u = np.clip((along + 0.5) / sel, 0, nx - 1.001); q = np.clip(z / sel, 0, nz - 1.001)
        i0 = u.astype(np.int32); j0 = q.astype(np.int32); fu = u - i0; fq = q - j0
        return ((T[kk, i0, j0] * (1 - fu) + T[kk, i0 + 1, j0] * fu) * (1 - fq) +
                (T[kk, i0, j0 + 1] * (1 - fu) + T[kk, i0 + 1, j0 + 1] * fu) * fq).astype(np.float32)
    return env


def alas_syadzarwan(gap=0.02):
    """Height of the shadharwan surface (wall, outward distance) + gap; the Hijr side (wall 0) has none."""
    pr = sorted((max(y, 0.0), z) for y, z in dk.syadzarwan_profil() if z > 0.0) if hasattr(dk, 'syadzarwan_profil') else [(0.0, 0.35), (0.6, 0.35)]
    ys = np.array([p[0] for p in pr] + [pr[-1][0] + 0.01], np.float32); zs = np.array([p[1] for p in pr] + [0.0], np.float32)

    def base(k, sd):
        return np.where(k == 0, 0.0, np.interp(sd, ys, zs) + gap).astype(np.float32)
    return base


# --- schedule and parameters (same times as the grey-box) ---
T_MERAH, T_MERAH_OUT = (14.7, 16.5), 29.8
T_HITAM = (27.3, 29.2)
T_SABUK, T_TIRAI = 29.6, 29.8
Z_KELIM_M, Z_KELIM_H = 0.42, 0.40             # hem above the shadharwan (0.35 m at the wall)
Z_SABUK = (8.95, 9.90)                         # same as the grey-box
_SIM5 = dict(D=0.055, lipit=0.050, lipit_lambda=0.36, susul=0.13, T=1.70, rem=0.32, v0=3.6, longgar=0.02, kerut=0.008,
             m_kelim=4.0, lentur_h=1900.0, lentur_v=180.0, udara=0.7, tiup=0.35, tiup_h=1.3, golak=1.2, visk=0.02,
             redam=0.15, diam=2.9, geser=800.0, gesek=0.01, kc_v=0.35, sub=40, kc_h=0.5)
SIM_MERAH = dict(_SIM5, tiup=0.26, golak=1.0)
SIM_PINDAH = dict(_SIM5, T=0.9, diam=1.5, tiup=0.0, golak=0.5, redam=0.6)
SIM_HITAM = dict(_SIM5, D=0.10, atas=0.05, lipit=0.072, lipit_lambda=0.46, susul=0.12, T=1.76, rem=0.34, v0=3.4, m_kelim=7.0, longgar=0.075,
                 lentur_h=2600.0, lentur_v=240.0, udara=0.28, tiup=0.17, golak=0.7, diam=3.0)


def lubang5(ring_poly, keadaan):
    """Openings of the red and black cloth: door (red: notch from the hem, because Ibn al-Zubayr's door is at ground level), Hajar
    Aswad (corner notch from the hem), mizab. s on the Ring of plan ring_poly. Returns (openings, mandatory columns per wall)."""
    W = dk.walls(ring_poly); r = Ring(ring_poly, 1.0, d_ref=_SIM5['D']); L1 = W[1][2]
    dn = getattr(dk, 'DOOR_N', dict(u=0.82, w=1.9, z0=1.94, h=3.10, fr=0.20, tinggi=3.60, proud=0.12))
    xd = L1 - 2.085; hw = dn['w'] / 2 + dn['fr'] + 0.07 + 0.055
    zt = max(dn['z0'] + dn['tinggi'], dk.DOOR_Z['z0'] + dk.DOOR_Z['h'] + dk.DOOR_Z['fr']) + 0.06
    zb = -1.0 if keadaan == 'merah' else dn['z0'] - 0.16
    s1 = r.s_of(1, xd); sa = r.s_c[2]; xm = 0.5 * W[0][2]; sm = r.s_of(0, xm); wa = 0.37
    out = [dict(name='pintu', s=(s1 - hw, s1 + hw), z=(zb, zt)), dict(name='aswad', s=(sa - wa, sa + wa), z=(-1.0, dk.ASWAD_Z + 0.36)),
           dict(name='mizab', s=(sm - 0.22, sm + 0.22), z=(12.22, 99.0))]
    dc = r.s_c[2] - r.s_of(1, L1)                          # half of the corner arc
    br = {0: [xm - 0.22, xm + 0.22], 1: [xd - hw, xd + hw, L1 - (wa - dc)], 2: [wa - dc], 3: []}
    if keadaan == 'merah':                                 # Ibn al-Zubayr's west door (never visible from the camera)
        xw = 0.14 * W[3][2]; sw = r.s_of(3, xw)
        out.append(dict(name='pintu_barat', s=(sw - hw, sw + hw), z=(-1.0, zt))); br[3] = [xw - hw, xw + hw]
    return out, br


def jatuh_merah():
    P = gk.plan('zubair'); hl, br = lubang5(P, 'merah')
    return Jatuh('merah', P, gk.H_NOW, Z_KELIM_M, (0.085, 0.055, 0.20, 0.27), 0.095, hl, SIM_MERAH, 685, br)


def jatuh_hitam():
    P = gk.plan('now'); hl, br = lubang5(P, 'hitam')
    return Jatuh('hitam', P, gk.H_NOW, Z_KELIM_H, (0.11, 0.055, 0.075, 0.27), 0.095, hl, SIM_HITAM, 1200, br)


def alas_kini(J):
    """Column base of the red cloth on today's plan. The NE and SW walls shorten by 3.1 m at the north-west end: columns near the
    door stay, far ones close up; most of the excess cloth is folded inward (weft length scale), the rest becomes folds."""
    P0, P1 = gk.plan('zubair'), gk.plan('now'); W0, W1 = dk.walls(P0), dk.walls(P1); r = J.ring
    B = r.B.copy(); skala = np.ones(r.N)
    for i in range(4):
        m = r.wall == i; L0, L1 = W0[i][2], W1[i][2]; x = r.x[m]
        if i in (1, 3):
            u = L0 - x if i == 1 else x                      # distance from the south-east end that does not shift
            q = np.linspace(0, L0, 2001); w = ss(2.9, 6.5, q); I = np.concatenate([[0], np.cumsum((w[1:] + w[:-1]) / 2 * np.diff(q))])
            kap = (L0 - L1) / I[-1]; un = np.interp(u, q, q - kap * I); x1 = L1 - un if i == 1 else un
            skala[m] = 1 - 0.78 * kap * ss(2.9, 6.5, u)
        else:
            x1 = x * L1 / L0
        B[m] = np.array(W1[i][0])[None] + np.array(W1[i][3])[None] * x1[:, None]
    for j in range(r.N):
        if r.wall[j] < 0:
            B[j] = P1[-1 - r.wall[j]]
    return B, skala


def _simpan(nama, meta, hitung):
    """Bake cache: npz + json in BAKE_DIR, key = sha1 of meta (parameters + input geometry)."""
    hsh = hashlib.sha1(json.dumps(meta, sort_keys=True).encode()).hexdigest()[:12]
    os.makedirs(BAKE_DIR, exist_ok=True); fn = os.path.join(BAKE_DIR, f'{nama}_{hsh}.npz')
    if os.path.exists(fn):
        print(f'[kiswah] bake {nama} from cache {os.path.relpath(fn, ROOT)}', flush=True)
        return dict(np.load(fn)), hsh, None
    out, dt = hitung()
    np.savez_compressed(fn, **out)
    with open(fn[:-4] + '.json', 'w') as fh:
        json.dump(dict(meta, detik_bake=round(dt, 1)), fh, indent=1, sort_keys=True)
    print(f'[kiswah] bake {nama} {dt:.0f} s -> {os.path.relpath(fn, ROOT)}', flush=True)
    return out, hsh, dt


def _meta(J, **kw):
    h = hashlib.sha1()
    for a in (J.s, J.ring.s, J.ring.B, J.ring.Nn, J.a, J.delay, J.alive):
        h.update(np.ascontiguousarray(np.round(np.asarray(a, float), 6)).tobytes())
    return dict(versi=VERSI5, sim=J.C, geom=h.hexdigest(), fps=era.FPS, seed=J.seed, **kw)


def _bulat(a, q=2048.0):
    """Round to 0.5 mm so the npz and .blend compress easily (the final shape is stored in full)."""
    return (np.round(np.asarray(a, np.float64) * q) / q).astype(np.float32)


def _tak_tampak(r, sisi):
    """Columns of ring r on walls that never face the camera while that cloth is moving (>= 0.5 m from a corner)."""
    return np.isin(r.wall, sisi) & (np.min(r.cdist(r.s[:, None], r.s_corner[None, :]), axis=1) > 0.5)


def _hemat(x, kol, q=64.0):
    """Motion shape (3, R, N) with unseen columns rounded to 1.6 cm: a much smaller .blend, same picture."""
    y = np.array(x, np.float32); y[:, :, kol] = np.round(y[:, :, kol] * q) / q
    return y


def merah_bake():
    """Red cloth: falls on Ibn al-Zubayr's body (14.7 -> at rest 17.6) and shrinks to today's plan (18.3 -> 19.5)."""
    J = jatuh_merah(); f0 = era.frame(T_MERAH[0]); f1 = f0 + int(round(SIM_MERAH['diam'] * era.FPS)); g0 = era.frame(dk.TH) - 1
    g1 = g0 + int(round(SIM_PINDAH['diam'] * era.FPS))
    meta = _meta(J, pindah=SIM_PINDAH, frame=[f0, f1, g0, g1], alas=[list(map(float, p)) for p in alas_syadzarwan()(np.array([1, 1, 1]), np.array([0.05, 0.1, 0.3], np.float32)).reshape(1, -1)])

    def hitung():
        b0 = Badan(gk.plan('zubair'), gk.H_NOW, 0.036)
        co, d1 = J.run(f0, f1, lambda t: dict(badan=b0))
        J2 = J; C0 = J.C; J2.C = SIM_PINDAH
        B1, sk = alas_kini(J); b1 = Badan(gk.plan('now'), gk.H_NOW, 0.036, base=alas_syadzarwan())
        B0 = J.ring.B; a0 = J.a.copy(); r = J.ring
        # folds on today's plan: depth computed so that the cloth length (after scaling) is fully taken up, pleat spacing fixed
        seg0 = np.linalg.norm(np.roll(r.pos(J.D + a0), -1, 0) - r.pos(J.D + a0), axis=1) * sk * 1.015; seg1 = np.linalg.norm(np.roll(B1, -1, 0) - B1, axis=1)
        q = np.arange(-6, 7); rs = lambda e: sum(np.roll(e, int(k)) for k in q)       # length ratio smoothed over +-6 columns
        fas = 2 * np.pi * r.s / 0.66 + 3.4 * smooth_noise(r.s, r.P, 1401, 4, 24); jar = np.clip(0.85 + 0.45 * smooth_noise(r.s, r.P, 1402, 5, 30), 0.35, 1.4)
        lam = 0.66 * rs(seg1) / rs(np.linalg.norm(np.roll(r.B, -1, 0) - r.B, axis=1)).clip(1e-3)
        am = lam / np.pi * np.sqrt(np.clip(rs(seg0) / rs(seg1).clip(1e-3) - 1, 0.0, 0.5)) * J.wc * jar
        lip = am * (1 + np.sin(fas)); a1 = np.clip(0.4 * lip, 0.0, 0.035)     # stays shallow at the roof edge: covered by the black cloth

        # folds already present on the old body (outward and sideways offset) are carried along, then turn into the new folds
        x0 = co[-1].astype(np.float64); Tt = np.stack([-r.Nn[:, 1], r.Nn[:, 0]], 1)
        d0 = np.clip((x0[0] - B0[None, :, 0]) * r.Nn[None, :, 0] + (x0[1] - B0[None, :, 1]) * r.Nn[None, :, 1], 0.03, 0.45)
        g0_ = np.clip((x0[0] - B0[None, :, 0]) * Tt[None, :, 0] + (x0[1] - B0[None, :, 1]) * Tt[None, :, 1], -0.25, 0.25)

        def adegan(t):                                      # the roof edge is pulled to the new walls within 0.6 s, the hem follows
            u = float(ss(0.0, 0.60, t)); ur = ss(0.0, 0.60, t - 0.22 * J.s[:, None] / J.s_hem); um = ss(0.25, 0.95, t)
            goy = am[None, :] * (1 + np.sin(fas[None, :] + 0.7 * np.sin(0.45 * J.s[:, None] + 0.35 * r.s[None, :])))
            tg = [((B0[None, :, a] + (B1 - B0)[None, :, a] * ur) + r.Nn[None, :, a] * (d0 * (1 - um) + (0.05 + goy) * um)
                   + Tt[None, :, a] * g0_ * (1 - um)).astype(np.float32) for a in (0, 1)]
            return dict(badan=b1, B=B0 + (B1 - B0) * u, Bi=B1, skala=(1 + (sk - 1) * float(ss(0.22, 1.0, t))).astype(np.float32)[None, :], lipit=a0 + (a1 - a0) * u,
                        pusat=(tg, 90.0 * float(1 - ss(0.85, 1.15, t))))
        co2, d2 = J2.run(g0, g1, adegan, x0=co[-1]); J2.C = C0; J.a = a0
        return dict(jatuh=_bulat(co), diam=co[-1], pindah=_bulat(co2), kini=co2[-1]), d1 + d2
    A, hsh, dt = _simpan('merah', meta, hitung)
    return J, A, hsh, (f0, g0), dt


def hitam_bake(Jm, merah_kini, hsh_merah):
    J = jatuh_hitam(); f0 = era.frame(T_HITAM[0]); f1 = f0 + int(round(SIM_HITAM['diam'] * era.FPS)); P = gk.plan('now'); r = J.ring
    ik = _ikatan(J)
    meta = _meta(J, merah=hsh_merah, frame=[f0, f1], ikat=[round(float(q), 4) for a in ik[1] for q in a])

    def hitung():
        env = selubung(Jm, merah_kini, P); b = Badan(P, gk.H_NOW, 0.05, env=env, base=alas_syadzarwan())
        idx, tgt = ik; T0 = SIM_HITAM['T'] + float(J.delay.max())

        def adegan(t):                                      # the hem is pulled to the shadharwan rings after it lands
            u = float(ss(T0 + 0.05, T0 + 0.7, t))
            return dict(badan=b, tarik=(idx, tgt, 0.03 * u) if u > 0 else None)
        co, d = J.run(f0, f1, adegan)
        return dict(jatuh=_bulat(co), diam=co[-1]), d
    A, hsh, dt = _simpan('hitam', meta, hitung)
    return J, A, hsh, f0, dt


def _ikatan(J):
    """Hem points tied to the brass rings of the shadharwan: (flat indices, target (3, k))."""
    r = J.ring; idx, tgt = [], []
    if hasattr(dk, 'cincin_syadzarwan'):
        for (c, n) in dk.cincin_syadzarwan():
            d = np.hypot(r.B[:, 0] + r.Nn[:, 0] * 0.2 - c[0], r.B[:, 1] + r.Nn[:, 1] * 0.2 - c[1]); d[r.wall < 0] = 9
            j = int(d.argmin())
            if J.alive[-1, j]:
                idx.append((J.R - 1) * r.N + j); tgt.append((r.B[j, 0] + r.Nn[j, 0] * 0.125, r.B[j, 1] + r.Nn[j, 1] * 0.125, J.z_hem - 0.015))
    return np.array(idx, int), np.array(tgt, np.float32).reshape(-1, 3).T


# ---------------------------------------------------------------- white cloth lifted (12.6-13.4)

SIM_ANGKAT = dict(udara=2.4, geser=500.0, visk=0.02, redam=0.8, kc_v=0.95, kc_h=0.6, sub=60, lentur=300.0,
                  tiup=(2.0, 1.0), lipit=0.060, lipit_lambda=0.50)


def angkat_bake(white, A, x_diam, hsh_putih):
    """The white cloth is pulled to the roof by ropes at the hem every +-1.9 m: the hem arches between the ropes, the cloth
    above gathers in many folds, then the bundle is pulled over the roof edge. The top edge rises with the wall (12.6 -> 13.6)."""
    r = white.ring; N, R = r.N, len(white.z); C = SIM_ANGKAT; f0, f1 = era.frame(T_LIFT[0]), era.frame(T_LIFT[1])
    ut = np.sort(np.concatenate([r.s_of(i, 0.0) + (np.arange(int(round(L / 1.9))) + 0.5) * L / int(round(L / 1.9)) for i, (_, _, L, _, _) in enumerate(r.W)]))
    kol = np.array([int(np.argmin(r.cdist(r.s, q))) for q in ut])
    meta = dict(versi=VERSI5, sim=C, putih=hsh_putih, frame=[f0, f1], kol=kol.tolist())

    def hitung():
        t0 = time.time(); used = A['used']; rest = A['rest_grid'].reshape(R, N, 3).transpose(2, 0, 1)
        x = rest.astype(np.float32).copy(); q = x.reshape(3, -1); q[:, used] = x_diam.T
        # points inside openings take no part
        Lh = np.linalg.norm(np.roll(rest, -1, 2) - rest, axis=0); Lv = np.linalg.norm(np.diff(rest, axis=1), axis=0)
        al = used.reshape(R, N); m = np.ones((R, N)); m[-1] = 4.0; m[-2] = 2.0
        K = Kain(Lh, Lv, al, m, np.where((r.wall >= 0)[None], C['lentur'], 0.0) * np.ones((R, 1)), np.full((R, N), 25.0), C)
        bd = Badan(gk.plan('zubair'), 99.0, 0.045); kol_dyn = np.isin(r.wall, (1, 2, 3))       # the NW side is inside the new building
        dt = np.float32(1.0 / era.FPS / C['sub']); v = np.zeros_like(x); out = [x.copy()]; step = 0; nrm = None; cache = {}
        rng = np.random.default_rng(684); tunda = rng.uniform(0.0, 0.07, len(kol)); dtali = rng.uniform(0.10, 0.17, len(kol))
        rn = Riak(684, r.P, 12, (4, 30), (0.3, 2.0), (3.0, 12.0)); s = r.s[None, :].astype(np.float32)
        zk0 = x[2, -1, kol].copy(); xy0 = x[:2, 0].copy(); dur = T_LIFT[1] - T_LIFT[0]
        Nx, Ny = r.Nn[:, 0].astype(np.float32), r.Nn[:, 1].astype(np.float32)
        # vertical folds finer than the simulation grid: grow as the hem is pulled, deepest at the hem and near the ropes
        fas = 2 * np.pi * r.s / C['lipit_lambda'] + 2.4 * smooth_noise(r.s, r.P, 685, 5, 26); br = np.linspace(0, 1, R)[:, None]
        dekat = np.exp(-(np.min(r.cdist(r.s[:, None], ut[None, :]), axis=1) / 0.45) ** 2)
        lipl = np.clip(0.55 + 0.5 * smooth_noise(r.s, r.P, 686, 5, 20), 0.1, 1.3)[None, :] * (0.30 + 0.45 * br + 0.45 * br * dekat[None, :])
        lipl = lipl * (1 + np.sin(fas[None, :] + 0.9 * np.sin(4.0 * br + 0.6 * r.s[None, :]))) * C['lipit'] * ss(0.0, 0.06, br)
        for f in range(1, f1 - f0 + 1):
            for k in range(C['sub']):
                step += 1; t = ((f - 1) + (k + 1) / C['sub']) / era.FPS
                zt = W_TOP + (gk.H_NOW - gk.H_QURAISY) * float(ss(0.0, 1.0, t))
                w = K.w0.copy(); w[0] = 0; w[-1, kol] = 0
                if nrm is None or step % 4 == 0:
                    nrm = K.normals(x); un = (C['tiup'][0] * rn(s, x[2], t) + C['tiup'][1]) * (Nx * nrm[0] + Ny * nrm[1])
                vn = (v * nrm).sum(0) - un; ka = np.float32(C['udara'])
                acc = K.bend_acc(x) - (ka * np.abs(vn) * vn / (1 + 2 * ka * np.abs(vn) * dt)) * nrm; acc[2] -= np.float32(9.81)
                v += dt * acc; v += np.float32(C['visk']) * (np.roll(v, 1, 2) + np.roll(v, -1, 2) - 2 * v)
                v *= np.float32(math.exp(-float(dt) * C['redam'])); p = x + v * dt
                p[:2, 0] = xy0; p[2, 0] = zt
                u = np.clip((t - tunda) / (dur - 0.16 - tunda), 0, 1); g = 0.35 * u + 0.65 * u * u        # rope: a jerk, then faster and faster
                zk = zk0 + (zt - 0.10 - zk0) * g; dk_ = 0.06 + (dtali - 0.06) * np.minimum(1, u * 3)
                p[0, -1, kol] = r.B[kol, 0] + r.Nn[kol, 0] * dk_; p[1, -1, kol] = r.B[kol, 1] + r.Nn[kol, 1] * dk_; p[2, -1, kol] = zk
                K.vertical(p, w); K.horizontal(p, w); K.shear(p, w, np.float32(1.0 / (C['geser'] * float(dt) ** 2)))
                wc = np.where(kol_dyn[None, :], w, 0)
                bd.solve(p, x, wc, 0.0, cache)
                p[2] = np.where((w > 0) & (p[2] > zt + 0.05), zt + 0.05, p[2])
                v = (p - x) / dt; x = p
            # the bundle is pulled over the roof edge behind the parapet (last 0.25 s)
            y = x.copy(); tf = f / era.FPS; q1 = float(ss(dur - 0.27, dur - 0.03, tf)); q2 = float(ss(dur - 0.22, dur - 0.01, tf))
            for a in (0, 1):
                y[a] = y[a] + r.Nn[:, a] * lipl * float(ss(0.02, 0.36, tf))
            if q1 > 0:
                top = zt + 0.05; y[2] = x[2] + (top - x[2]) * q1 * 0.96
                dek = ss(0.32, 0.05, top - y[2])                  # only cloth already above the edge goes in
                for a in (0, 1):
                    y[a] = y[a] - r.Nn[:, a] * (0.55 * q2 * dek)
                y[2] -= 0.35 * dek * float(ss(0.75, 1.0, q2))
            out.append(y)
        o = np.stack(out).reshape(len(out), 3, -1)[:, :, used].transpose(0, 2, 1)
        return dict(co=_bulat(o)), time.time() - t0
    B, hsh, dt = _simpan('angkat', meta, hitung)
    return B['co'], f0, dt


# ================================================================ materials, belt, curtain, objects (stage 5)

def _lingk(t):
    """Small functions on top of the node helpers of detail/materials.py: smooth line, smooth field."""
    garis = lambda d, w: t.ss(t.m('ABSOLUTE', d), w, w * 0.55)
    isi = lambda d, w=0.004: t.ss(d, w, -w)                        # 1 inside (d < 0)
    pecah = lambda a, p, o=0.0: t.mul(t.m('SUBTRACT', t.m('FRACT', t.add(t.m('DIVIDE', a, p), 0.5 + o)), 0.5), p)   # cell centred on 0
    maks = lambda a, b: t.m('MAXIMUM', a, b)
    mins = lambda a, b: t.m('MINIMUM', a, b)
    ab = lambda a: t.m('ABSOLUTE', a)
    return garis, isi, pecah, maks, mins, ab


def _bintang8(t, x, y):
    """Eight-pointed star distance (two crossed squares): 0 at the centre, r at the edge."""
    _, _, _, maks, mins, ab = _lingk(t)
    ax, ay = ab(x), ab(y)
    return mins(maks(ax, ay), t.mul(t.add(ax, ay), 0.70711))


def _bahan5(nama, dasar, build):
    """Local kiswah_* materials using the node helpers of the final materials; grey-box mode uses the plain palette."""
    import lib.mats
    if lib.mats.MODE != 'final':
        return M(dasar)
    m = bpy.data.materials.get('kiswah_' + nama)
    if m:
        return m
    from detail import materials as dm
    m = bpy.data.materials.new('kiswah_' + nama); m.use_nodes = True
    build(dm._T(m), dm)
    m.diffuse_color = (*dm.pal(dasar), 1)
    return m


def _kerut_halus(t, u, v, dse, dte, kuat=1.0):
    """Relief finer than the simulation grid (meters): vertical wrinkles, panel seams with puckering stitches, hem band."""
    c1 = t.noise(t.comb(t.mul(u, 6.5), t.mul(v, 0.50), 1.7), 1.0, detail=2.0, rough=0.5).outputs[0]
    c2 = t.noise(t.comb(t.add(t.mul(u, 15.0), t.mul(v, 0.9)), t.mul(v, 1.3), 6.1), 1.0, detail=2.0, rough=0.5).outputs[0]
    md = t.ss(t.noise(t.comb(t.mul(u, 0.55), t.mul(v, 0.35), 9.0), 1.0, detail=1.0).outputs[0], 0.35, 0.68)
    h = t.add(t.mul(t.mul(c1, t.mad(md, 0.6, 0.4)), 0.020 * kuat), t.mul(c2, 0.006 * kuat))
    pk = t.noise(t.comb(t.mul(u, 3.0), t.mul(v, 8.0), 3.0), 1.0, detail=1.0).outputs[0]
    h = t.add(h, t.mul(t.mul(t.ss(dse, 0.10, 0.012), t.m('SUBTRACT', pk, 0.5)), 0.010), t.mul(t.ss(dse, 0.013, 0.004), -0.0035),
              t.mul(t.ss(dse, 0.030, 0.022), 0.0012))
    kel = t.ss(dte, 0.105, 0.096)                                   # hem band: doubled cloth, stitching along its edges
    return t.add(h, t.mul(kel, 0.0022), t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', dte, 0.100)), 0.007, 0.002), -0.0022)), kel


def _atr(t):
    a = t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='kis').outputs['Vector']
    return t.sep(a)


def mat_merah():
    """Red silk brocade: lozenge lattice with four-petal flowers, differing only in sheen; panel seams, wrinkles, hem."""
    def build(t, dm):
        garis, isi, pecah, maks, mins, ab = _lingk(t)
        h0, sl, cuv = dm._weave(t, 0.0025, 0.00012); u, v, _ = t.sep(cuv); dse, dte, ac = _atr(t)
        h, kel = _kerut_halus(t, u, v, dse, dte)
        x, y = pecah(u, 0.30), pecah(v, 0.44)
        dl = t.add(t.m('DIVIDE', ab(x), 0.30), t.m('DIVIDE', ab(y), 0.44))
        lat = garis(t.m('SUBTRACT', dl, 0.5), 0.035)
        bunga = isi(t.m('SUBTRACT', t.mul(t.add(t.m('SQRT', ab(x)), t.m('SQRT', ab(y))), 1.0), 0.30), 0.012)
        pat = t.mul(maks(lat, bunga), t.mad(kel, -1.0, 1.0))
        c = t.cmul(dm.pal('kiswah_red'), t.mul(t.mad(sl, 0.12, 0.94), t.mad(ac, 0.16, 0.92)))
        c = t.cmul(c, t.add(1.0, t.mul(pat, 0.10), t.mul(kel, -0.18)))
        t.out(c, t.mixf(pat, 0.66, 0.46), t.bump(t.add(h0, h, t.mul(pat, 0.0006)), 1.0), spec=0.36, sheen=0.28,
              sheen_r=t.mixf(pat, 0.42, 0.30), sheen_tint=t.tint(c, 0.9))
    return _bahan5('brokat_merah', 'kiswah_red', build)


def mat_hitam():
    """Heavy black silk: continuous zigzag bands woven tone-on-tone (geometric jacquard, differing only in sheen), panel seams
    every +-1 m, fine wrinkles, hem band. The base is not absolute black, so the folds read from the sky reflection."""
    def build(t, dm):
        garis, isi, pecah, maks, mins, ab = _lingk(t)
        h0, sl, cuv = dm._weave(t, 0.002, 0.0001); u, v, _ = t.sep(cuv); dse, dte, ac = _atr(t)
        h, kel = _kerut_halus(t, u, v, dse, dte)
        zz = t.mul(ab(pecah(u, 0.32)), 0.9)                          # zigzag: 14 cm up and down per 32 cm
        w = pecah(t.add(v, zz), 0.40)
        pita = isi(t.m('SUBTRACT', ab(w), 0.085), 0.006); tepi = garis(t.m('SUBTRACT', ab(w), 0.125), 0.010)
        pat = t.mul(t.mul(maks(pita, tepi), t.mad(kel, -1.0, 1.0)), t.near(50.0, 120.0))     # continuous lines, no detached motifs
        c = t.cmul((0.0066, 0.0060, 0.0060), t.mul(t.mad(sl, 0.25, 0.88), t.mad(ac, 0.22, 0.89)))
        b = t.out(c, t.mixf(pat, t.mad(sl, 0.06, 0.44), 0.385), t.bump(t.add(h0, h, t.mul(pat, 0.0004)), 1.0), spec=0.40, sheen=0.045,
                  sheen_r=0.35, sheen_tint=(1.0, 0.88, 0.78))
        b.inputs['Specular Tint'].default_value = (1.0, 0.84, 0.70, 1.0)         # the reflected dusk sky does not turn the black blue
    return _bahan5('sutra_hitam', 'kiswah_black', build)


def _benang_emas(t, dm, g, h, u, v, dasar, kilat=1.0):
    """Blend of gold (metal) thread over the silk base; g = gold coverage 0-1, h = embroidery height (m)."""
    n = t.noise(t.comb(t.mul(u, 9.0), t.mul(v, 9.0), 2.0), 1.0, detail=3, rough=0.6).outputs[0]
    ulir = t.mul(t.m('SINE', t.mul(t.add(u, v), dm.TAU / 0.007)), t.near(4.0, 12.0))      # stitch direction, only up close
    emas = t.cmul((0.74, 0.47, 0.155), t.mad(n, 0.30, 0.84))
    c = t.mix(g, dasar, emas)
    hh = t.add(t.mul(h, 1.0), t.mul(t.mul(n, g), 0.0016), t.mul(t.mul(ulir, g), 0.0002))
    b = t.out(c, t.mixf(g, 0.5, t.mad(n, 0.14, 0.33)), t.bump(hh, 1.0), metal=g, spec=0.5)
    return b


def mat_sabuk():
    """Hizam: black silk embroidered with raised gold, PURELY geometric and symmetrical ornament (eight-pointed stars, rings,
    lozenges, slanted lattice, lozenge chain along the edges). UV: U = ornament cell number (whole per wall), V =
    meters from the bottom edge."""
    H = Z_SABUK[1] - Z_SABUK[0]; S = 0.92

    def build(t, dm):
        garis, isi, pecah, maks, mins, ab = _lingk(t)
        uv = t.node('ShaderNodeUVMap').outputs['UV']; U, V, _ = t.sep(uv)
        u = t.mul(U, S); x = pecah(u, S); y = t.m('SUBTRACT', V, H / 2); ay = ab(y)
        rel = t.add(garis(t.m('SUBTRACT', ay, 0.452), 0.020), garis(t.m('SUBTRACT', ay, 0.338), 0.013), garis(t.m('SUBTRACT', ay, 0.312), 0.005))
        rantai = t.add(t.m('DIVIDE', ab(pecah(u, S / 8)), 0.046), t.m('DIVIDE', ab(t.m('SUBTRACT', ay, 0.394)), 0.040))   # lozenge chain
        tp = t.add(garis(t.m('SUBTRACT', rantai, 0.92), 0.16), isi(t.m('SUBTRACT', rantai, 0.42), 0.08))
        tengah = isi(t.m('SUBTRACT', ay, 0.305), 0.003)
        st = _bintang8(t, x, y); r = t.v('LENGTH', t.comb(x, y, 0.0)); luar = isi(t.m('SUBTRACT', 0.262, st), 0.004)     # 1 outside the star
        s2 = _bintang8(t, t.mul(t.add(x, y), 0.70711), t.mul(t.m('SUBTRACT', x, y), 0.70711))
        g1 = t.add(garis(t.m('SUBTRACT', st, 0.248), 0.016), garis(t.m('SUBTRACT', st, 0.212), 0.007), garis(t.m('SUBTRACT', r, 0.172), 0.010),
                   isi(t.m('SUBTRACT', s2, 0.118), 0.004))
        g1 = t.mul(g1, isi(t.m('SUBTRACT', 0.050, r), 0.004)); g1 = t.add(g1, isi(t.m('SUBTRACT', r, 0.030), 0.004))
        xe = t.m('SUBTRACT', S / 2, ab(x)); lz = t.add(t.m('DIVIDE', xe, 0.135), t.m('DIVIDE', ay, 0.285))        # lozenge between the stars
        g2 = t.add(garis(t.m('SUBTRACT', lz, 1.0), 0.085), garis(t.m('SUBTRACT', lz, 0.74), 0.035), isi(t.m('SUBTRACT', lz, 0.46), 0.04))
        di = isi(t.m('SUBTRACT', lz, 1.08), 0.03)
        ks = t.add(garis(pecah(t.add(x, y), 0.066), 0.0075), garis(pecah(t.m('SUBTRACT', x, y), 0.066), 0.0075))  # slanted filler lattice
        ks = t.mul(t.mul(t.m('MINIMUM', ks, 1.0), luar), t.mad(di, -1.0, 1.0))
        bid = t.mul(t.add(g1, g2, t.mul(ks, 0.85)), tengah)
        g = t.m('MINIMUM', t.add(rel, tp, bid), 1.0)
        h = t.add(t.mul(rel, 0.0085), t.mul(tp, 0.0060), t.mul(t.mul(t.add(g1, g2), tengah), 0.0080), t.mul(t.mul(ks, tengah), 0.0030))
        _benang_emas(t, dm, g, h, u, V, (0.0075, 0.0070, 0.0072))
    return _bahan5('sabuk', 'gold', build)


TIRAI = dict(w=2.6, z=(1.6, 6.0))              # door curtain size and position = grey-box


def mat_tirai():
    """Door curtain: black and dark red silk embroidered with gold: star chain border, upper panel with three stars, large medallion,
    lower panel with a lozenge lattice, middle slit at the bottom. UV in meters: U from the centre, V from the bottom edge."""
    H = TIRAI['z'][1] - TIRAI['z'][0]; W2 = TIRAI['w'] / 2

    def build(t, dm):
        garis, isi, pecah, maks, mins, ab = _lingk(t)
        uv = t.node('ShaderNodeUVMap').outputs['UV']; u, v, _ = t.sep(uv); u = t.m('SUBTRACT', u, 10.0)
        tepi = mins(t.m('SUBTRACT', W2, ab(u)), mins(v, t.m('SUBTRACT', H, v)))                  # distance to the curtain edge
        rel = t.add(garis(t.m('SUBTRACT', tepi, 0.030), 0.024), garis(t.m('SUBTRACT', tepi, 0.300), 0.014), garis(t.m('SUBTRACT', tepi, 0.330), 0.005))
        # border: chain of stars, cell 0.2444 m vertical and 0.26 m horizontal
        bing = isi(t.m('SUBTRACT', ab(t.m('SUBTRACT', tepi, 0.165)), 0.118), 0.003)
        sisi = t.m('GREATER_THAN', t.m('SUBTRACT', ab(u), W2 - 0.29), 0.0)
        by = t.mixf(sisi, t.m('SUBTRACT', ab(t.m('SUBTRACT', v, H / 2)), H / 2 - 0.165), pecah(v, H / 18, 0.0)); bx = t.mixf(sisi, pecah(u, 0.26), t.m('SUBTRACT', ab(u), W2 - 0.165))
        sb = _bintang8(t, bx, by); rb = t.v('LENGTH', t.comb(bx, by, 0.0))
        gb = t.mul(t.add(garis(t.m('SUBTRACT', sb, 0.084), 0.011), isi(t.m('SUBTRACT', sb, 0.050), 0.004)), t.add(isi(t.m('SUBTRACT', 0.022, rb), 0.003), 0.0))
        gb = t.mul(gb, bing)
        dal = isi(t.m('SUBTRACT', 0.345, tepi), 0.003)                                            # inner field
        yt = t.m('SUBTRACT', v, H - 0.72); yb = t.m('SUBTRACT', v, 1.02)
        pg = t.add(garis(yt, 0.016), garis(t.add(yt, 0.030), 0.005), garis(yb, 0.016), garis(t.add(yb, -0.030), 0.005))
        atas = isi(t.mul(yt, -1.0), 0.003); bawah = isi(yb, 0.003); tgh = t.mul(isi(yt, 0.003), isi(t.mul(yb, -1.0), 0.003))
        # upper panel: three stars
        xa = pecah(u, 0.62); ya = t.m('SUBTRACT', v, H - 0.53); sa = _bintang8(t, xa, ya)
        ga = t.mul(t.add(garis(t.m('SUBTRACT', sa, 0.135), 0.012), garis(t.m('SUBTRACT', sa, 0.104), 0.005), isi(t.m('SUBTRACT', sa, 0.070), 0.004)), atas)
        # medallion
        cy = (1.02 + H - 0.72) / 2; ym = t.m('SUBTRACT', v, cy); sm = _bintang8(t, u, ym); rm = t.v('LENGTH', t.comb(u, ym, 0.0))
        s2 = _bintang8(t, t.mul(t.add(u, ym), 0.70711), t.mul(t.m('SUBTRACT', u, ym), 0.70711))
        gm = t.add(garis(t.m('SUBTRACT', sm, 0.700), 0.026), garis(t.m('SUBTRACT', sm, 0.640), 0.008), garis(t.m('SUBTRACT', rm, 0.560), 0.018),
                   garis(t.m('SUBTRACT', s2, 0.400), 0.018), garis(t.m('SUBTRACT', s2, 0.355), 0.007), garis(t.m('SUBTRACT', rm, 0.270), 0.013), isi(t.m('SUBTRACT', sm, 0.170), 0.005))
        gm = t.mul(gm, isi(t.m('SUBTRACT', 0.060, rm), 0.004))
        dm_ = isi(t.m('SUBTRACT', sm, 0.71), 0.004)
        ks = t.m('MINIMUM', t.add(garis(pecah(t.add(u, v), 0.094), 0.0085), garis(pecah(t.m('SUBTRACT', u, v), 0.094), 0.0085)), 1.0)
        ttk = isi(t.m('SUBTRACT', t.add(ab(pecah(t.add(u, v), 0.094, 0.5)), ab(pecah(t.m('SUBTRACT', u, v), 0.094, 0.5))), 0.018), 0.004)
        kt = t.mul(t.mul(t.add(ks, ttk), tgh), t.mad(dm_, -1.0, 1.0))
        # lower panel: stacked lozenges, with a slit in the middle
        lz = t.add(t.m('DIVIDE', ab(pecah(u, 0.32, 0.5)), 0.16), t.m('DIVIDE', ab(pecah(v, 0.34, 0.0)), 0.17))
        gw = t.mul(t.add(garis(t.m('SUBTRACT', lz, 0.92), 0.085), isi(t.m('SUBTRACT', lz, 0.50), 0.03)), bawah)
        g = t.m('MINIMUM', t.add(rel, gb, t.mul(t.add(pg, ga, t.mul(t.add(gm, 0.0), tgh), t.mul(kt, 0.9), gw), dal)), 1.0)
        belah = t.mul(garis(u, 0.010), isi(t.m('SUBTRACT', v, 1.02), 0.01))
        g = t.mul(g, t.mad(belah, -1.0, 1.0))
        h = t.add(t.mul(rel, 0.010), t.mul(gb, 0.007), t.mul(t.mul(t.add(pg, ga, t.mul(gm, tgh), gw), dal), 0.009), t.mul(t.mul(kt, dal), 0.004), t.mul(belah, -0.012))
        merah = t.mul(t.mul(dm_, tgh), dal)
        dasar = t.mix(maks(merah, t.mul(bing, 0.0)), (0.0075, 0.0070, 0.0072), (0.105, 0.0040, 0.0035))
        _benang_emas(t, dm, g, h, u, v, dasar)
    return _bahan5('tirai', 'gold', build)


def _bentuk(ob, urut, akhir):
    """Shape keys from a list of (frame, shape (V, 3)); consecutive equal shapes = held. 'akhir' (final) = Basis (rest).
    Every key is linear 0-1-0 relative to the neighbouring events; after the last event all keys are 0 (Basis)."""
    me = ob.data; ob.shape_key_add(name='Basis')
    ids = [id(x) for _, x in urut]; kb = {}
    for k, (f, x) in enumerate(urut):
        if x is akhir:
            continue
        if ids[k] not in kb:
            b = ob.shape_key_add(name=f'f{f:04d}', from_mix=False); b.data.foreach_set('co', np.ascontiguousarray(x, np.float32).ravel()); kb[ids[k]] = b
        b = kb[ids[k]]
        ev = ([(urut[k - 1][0], 0.0)] if k > 0 and ids[k - 1] != ids[k] else []) + [(f, 1.0)] + ([(urut[k + 1][0], 0.0)] if k + 1 < len(urut) and ids[k + 1] != ids[k] else [])
        for ff, val in ev:
            b.value = val; b.keyframe_insert('value', frame=ff)
    ad = me.shape_keys.animation_data
    if ad and ad.action:
        for fc in era._fcurves(ad.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    return len(kb)


def kain_objek(J, nama, mat, urut, akhir, coll, halus=1, tebal=0.010):
    """Cloth object from a Jatuh grid: urut = [(frame, (3, R, N))], akhir = rest shape."""
    r = J.ring; N, R = r.N, J.R; F = J.face_mask(); al = J.alive.ravel(); idx = -np.ones(R * N, int); idx[al] = np.arange(al.sum())
    rr, cc = np.nonzero(F); i = lambda a, b: idx[a * N + b % N]
    Q = np.stack([i(rr, cc), i(rr, cc + 1), i(rr + 1, cc + 1), i(rr + 1, cc)], -1)
    amb = lambda x: x.reshape(3, -1)[:, al].T
    me = _mesh(nama, amb(akhir), Q)
    s_ext = np.concatenate([r.s, [r.P]]); cf = np.stack([cc, cc + 1, cc + 1, cc], -1); rf = np.stack([rr, rr, rr + 1, rr + 1], -1)
    _uv(me, 'UVMap', s_ext[cf], (J.s_hem - J.s)[rf])                     # meters: U around the perimeter, V from the hem (moves with the cloth)
    s2 = np.broadcast_to(r.s[None, :], (R, N)); z2 = np.broadcast_to(J.zf[:, None], (R, N)); dh = (J.s_hem - J.s)[:, None]
    tepi = np.minimum(np.broadcast_to(dh, (R, N)), np.maximum(J.hole_dist(s2, z2), 0.0))
    pid = np.searchsorted(np.sort(J.seams), r.s - 1e-6); ac = np.random.default_rng(J.seed).uniform(0, 1, len(J.seams) + 1)[pid]
    kis = np.stack([np.broadcast_to(J.dseam[None, :], (R, N)), tepi, np.broadcast_to(ac[None, :], (R, N))], -1).reshape(-1, 3)[al]
    at = me.attributes.new('kis', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', kis.astype(np.float32).ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(nama, me); coll.objects.link(ob)
    memo = {}
    ur = []
    for f, x in urut:
        if x is akhir:
            ur.append((f, akhir)); continue
        if id(x) not in memo:
            memo[id(x)] = amb(x)
        ur.append((f, memo[id(x)]))
    n = _bentuk(ob, ur, akhir)
    return ob, n


def _haluskan(ob, halus=1, tebal=0.010):
    """Final modifiers: fine subdivision, then a thick lip on the free edges (hem, openings) only."""
    if halus:
        sb = ob.modifiers.new('halus', 'SUBSURF'); sb.levels = 0; sb.render_levels = halus; sb.boundary_smooth = 'PRESERVE_CORNERS'
    so = ob.modifiers.new('tebal', 'SOLIDIFY'); so.thickness = tebal; so.offset = -1.0; so.use_rim = True; so.use_rim_only = True; so.use_even_offset = False


# --- wind on the cloth once it is at rest ---

ANGIN = ((29.3, 0.0), (30.4, 0.034), (33.0, 0.034), (37.0, 0.006), (58.5, 0.006), (60.3, 0.034), (62.5, 0.034), (66.0, 0.0))


def angin5(ob, bobot, coll):
    """Outward Displace (0-3.4 cm) with clouds flowing +-0.7 m/s along the wall; weight per vertex. Used identically
    by the black cloth, belt, and curtain, so all three move together."""
    vg = ob.vertex_groups.new(name='angin'); q = np.round(bobot * 40) / 40
    for val in np.unique(q):
        if val > 0:
            vg.add([int(i) for i in np.where(q == val)[0]], float(val), 'REPLACE')
    tx = bpy.data.textures.get('kiswah_angin5')
    if tx is None:
        tx = bpy.data.textures.new('kiswah_angin5', 'CLOUDS'); tx.noise_scale = 1.5; tx.noise_depth = 1
        emp = bpy.data.objects.new('kiswah_angin5', None); coll.objects.link(emp); emp.hide_render = True; emp.hide_viewport = True
        for t in (29.0, 80.0):
            x = 0.7 * (t - 29.0); emp.location = (0.62 * x, -0.78 * x, 0.10 * x); emp.keyframe_insert('location', frame=era.frame(t))
        for fc in era._fcurves(emp.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    md = ob.modifiers.new('angin', 'DISPLACE'); md.texture = tx; md.texture_coords = 'OBJECT'; md.texture_coords_object = bpy.data.objects['kiswah_angin5']
    md.vertex_group = 'angin'; md.mid_level = 0.0; md.direction = 'NORMAL'
    for t, a in ANGIN:
        md.strength = a; md.keyframe_insert('strength', frame=era.frame(t))


def bobot_angin(J, s, z, xt):
    """Wind weight of the black cloth at (perimeter s, z): 0 at the roof edge, full lower down, small at the belt, the tied hem, and 0
    under the door curtain (xt = s of the middle of the door)."""
    r = J.ring; dc = np.min(r.cdist(np.asarray(s)[..., None], r.s_corner), axis=-1)
    w = ss(J.ZE - 0.3, 6.0, z) * (0.35 + 0.65 * ss(0.05, 1.2, dc))
    w = w * (1 - 0.6 * np.exp(-((z - 9.42) / 0.75) ** 2))
    w = w * (1 - 0.92 * ss(J.z_hem + 0.9, J.z_hem, z))
    d = np.maximum(r.cdist(s, xt) - 1.36, np.maximum(1.5 - z, z - 6.1)); return w * ss(0.0, 0.7, d)


# --- belt and curtain: unrolled downward ---

def gulung(muka, H, h, R0, Nn):
    """Cloth partly still rolled up. muka = (3, K, N) unrolled shape (rows = even distances 0..H from the top edge),
    h (N,) = length already unrolled, R0 (N,) = roll radius, Nn (N, 2) = outward direction."""
    _, K, N = muka.shape; sg = np.linspace(0, H, K)[:, None]; j = np.clip(h / H * (K - 1), 0, K - 1 - 1e-6); j0 = j.astype(int); fr = j - j0
    c = np.arange(N); depan = muka[:, j0, c] * (1 - fr) + muka[:, j0 + 1, c] * fr
    sisa = np.maximum(sg - h[None, :], 0.0); R = R0[None, :] * np.sqrt(np.clip((H - h) / H, 0.02, 1))[...]
    ph = sisa / np.maximum(R, 1e-4); Rp = R * np.clip(1 - 0.035 * ph, 0.25, 1)
    dk_ = R - Rp * np.cos(ph); up = -Rp * np.sin(ph)
    rol = np.stack([depan[0] + Nn[:, 0] * dk_, depan[1] + Nn[:, 1] * dk_, depan[2] + up])
    return np.where(sg <= h[None, :], muka, rol).astype(np.float32)


def _normal_luar(x):
    """Outward normals of a wrapping (3, K, N) grid."""
    du = np.roll(x, -1, 2) - np.roll(x, 1, 2); dv = np.gradient(x, axis=1)
    n = np.stack([du[1] * dv[2] - du[2] * dv[1], du[2] * dv[0] - du[0] * dv[2], du[0] * dv[1] - du[1] * dv[0]])
    return n / (np.sqrt((n * n).sum(0)) + 1e-9)


def _baris(J, x, z):
    """Surface of cloth J (3, R, N) sampled at cloth heights z (K,) -> (3, K, N)."""
    sq = J.s_of_z(np.asarray(z)); j = np.interp(sq, J.s, np.arange(J.R)); j0 = np.minimum(j.astype(int), J.R - 2); f = (j - j0)[None, :, None]
    return x[:, j0] * (1 - f) + x[:, j0 + 1] * f


def sabuk(J, co, f0, akhir, coll):
    """Hizam at 8.95-9.90 m: an embroidered band following the black cloth surface, unrolled downward from 29.6 s, starting at
    the Hajar Aswad corner in both directions."""
    r = J.ring; K = 26; H = Z_SABUK[1] - Z_SABUK[0]; z = np.linspace(Z_SABUK[1], Z_SABUK[0], K)
    ds_ = r.cdist(r.s, r.s_c[2]); mulai = 0.42 * ds_ / (r.P / 2); fa = era.frame(T_SABUK)

    def muka(x, ang=0.018):
        b = _baris(J, x, z); n = _normal_luar(b); n[2] *= 0.3; b = b + n * ang
        return b
    final = muka(akhir); urut = []; fb = fa + int(math.ceil((0.42 + 0.50) * era.FPS))
    for f in range(fa - 1, fb):
        t = (f - fa) / era.FPS - mulai; m = muka(co[min(f - f0, len(co) - 1)]); u = np.clip(t / 0.46, 0, 1); h = H * u * u * (1.9 - 0.9 * u)
        R0 = 0.058 * ss(-0.02, 0.09, t); m = m - np.stack([r.Nn[:, 0], r.Nn[:, 1], 0 * r.s])[:, None, :] * 0.05 * (1 - ss(0.0, 0.05, t))   # before it starts: behind the cloth
        urut.append((f, _bulat(gulung(m, H, h, R0, r.Nn))))
    urut.append((fb, final))
    N = r.N; rr, cc = np.divmod(np.arange((K - 1) * N), N); i = lambda a, b: a * N + b % N
    Q = np.stack([i(rr, cc), i(rr, cc + 1), i(rr + 1, cc + 1), i(rr + 1, cc)], -1); me = _mesh('sabuk_emas', final.reshape(3, -1).T, Q)
    # U = ornament cell number: a whole number per wall, cells cut exactly at the corners
    un = np.zeros(N); acc = 0
    ujung = [r.s_corner[i] for i in range(4)]
    for i in range(4):
        a = ujung[i]; b = ujung[(i + 1) % 4]; L = (b - a) % r.P; n = round(L / 0.92); q = (r.s - a) % r.P; m = q < L - 1e-9
        un[m] = acc + q[m] / L * n; acc += n
    un = (un - un[0]) % acc; ext = np.concatenate([un, [un[0] + acc]]); un0 = r.s_corner[0]
    fas = (0.0 - np.interp(un0, r.s, un)) % 1.0                              # phase: corner = cell boundary
    cf = np.stack([cc, cc + 1, cc + 1, cc], -1); rf = np.stack([rr, rr, rr + 1, rr + 1], -1)
    _uv(me, 'UVMap', ext[cf] + 0.5 + fas, (z - Z_SABUK[0])[rf])
    me.materials.append(mat_sabuk())
    ob = bpy.data.objects.new('sabuk_emas', me); coll.objects.link(ob); n = _bentuk(ob, [(f, x.reshape(3, -1).T if x is not final else final) for f, x in urut], final)
    return ob, n, np.repeat(z, N), np.tile(r.s, K)


def tirai(J, akhir, coll):
    """Sitara in front of the door: heavy embroidered cloth, hung above the frame (projecting 17 cm), soft vertical folds, unrolled
    downward from 29.8 s."""
    P = gk.plan('now'); a, b, L, t, n = dk.walls(P)[1]; dn = getattr(dk, 'DOOR_N', dict(u=0.82, w=1.9, z0=1.94, h=3.1, fr=0.2, tinggi=3.6, proud=0.12))
    xd = dn['u'] * L; W2 = TIRAI['w'] / 2; z1, z0 = TIRAI['z'][1], TIRAI['z'][0]; H = z1 - z0; M_, K = 53, 89
    x = np.linspace(-W2, W2, M_); z = np.linspace(z1, z0, K); X, Z = np.meshgrid(x, z)
    # black cloth surface around the door (outside the opening)
    r = J.ring; sd = ((akhir[0] - a[0]) * n[0] + (akhir[1] - a[1]) * n[1]); al = (akhir[0] - a[0]) * t[0] + (akhir[1] - a[1]) * t[1] - xd
    m = J.alive & (r.wall == 1)[None, :] & (np.abs(al) < W2 + 0.25) & (akhir[2] > z0 - 0.3) & (akhir[2] < z1 + 0.3)
    G = np.full((K, M_), 0.10)
    ax, az, ad_ = al[m], akhir[2][m], sd[m]
    for i in range(K):
        for j in range(M_):
            q = (np.abs(ax - x[j]) < 0.10) & (np.abs(az - z[i]) < 0.12)
            if q.any():
                G[i, j] = max(0.06, ad_[q].max())
    hw = dn['w'] / 2 + dn['fr'] + 0.07; zt = dn['z0'] + dn['tinggi']; zb = dn['z0'] - 0.10
    kus = (dn['proud'] + 0.075) * ss(hw + 0.075, hw + 0.0, np.abs(X)) * ss(zt + 0.32, zt - 0.02, Z) * (0.72 + 0.28 * ss(zb - 0.35, zb - 0.02, Z))
    d = np.maximum(G + 0.024, kus)
    for _ in range(3):                                          # smooth without ever going inside
        q = d.copy(); q[1:-1] = (d[:-2] + 2 * d[1:-1] + d[2:]) / 4; q[:, 1:-1] = (q[:, :-2] + 2 * q[:, 1:-1] + q[:, 2:]) / 4; d = np.maximum(q, np.maximum(G + 0.022, kus))
    rng = np.random.default_rng(1979); ph = rng.uniform(0, 6.28, 4); kb = ss(z1, z1 - 2.2, Z)
    lip = 0.010 * (1 + np.sin(2 * np.pi * X / 0.52 + ph[0] + 0.5 * np.sin(1.1 * Z))) + 0.006 * (1 + np.sin(2 * np.pi * X / 0.27 + ph[1] + 0.4 * Z)) + 0.02 * ss(z0 + 0.9, z0, Z) * (1 + np.sin(2 * np.pi * X / 0.65 + ph[2]))
    d = d + lip * kb
    final = np.stack([a[0] + t[0] * (xd + X) + n[0] * d, a[1] + t[1] * (xd + X) + n[1] * d, Z]).astype(np.float32); Nn = np.tile(np.array(n), (M_, 1))
    fa = era.frame(T_TIRAI); dur = 0.75; urut = []; fb = fa + int(math.ceil((dur + 0.10) * era.FPS))
    for f in range(fa - 1, fb):
        tt = (f - fa) / era.FPS - 0.05 * np.abs(x) / W2; u = np.clip(tt / dur, 0, 1); h = H * (0.35 * u + 0.65 * u * u) * (1 - 0.0 * u)
        g = final - np.array([n[0], n[1], 0.0], np.float32)[:, None, None] * 0.10 * float(1 - ss(0.0, 0.05, (f - fa) / era.FPS))
        urut.append((f, _bulat(gulung(g, H, h, np.full(M_, 0.085) * ss(-0.02, 0.09, tt), Nn))))
    urut.append((fb, final))
    rr, cc = np.divmod(np.arange((K - 1) * (M_ - 1)), M_ - 1); i = lambda p, q: p * M_ + q
    Q = np.stack([i(rr, cc), i(rr, cc + 1), i(rr + 1, cc + 1), i(rr + 1, cc)], -1); me = _mesh('sitara', final.reshape(3, -1).T, Q)
    cf = np.stack([cc, cc + 1, cc + 1, cc], -1); rf = np.stack([rr, rr, rr + 1, rr + 1], -1); _uv(me, 'UVMap', x[cf] + 10.0, (z - z0)[rf])
    me.materials.append(mat_tirai()); ob = bpy.data.objects.new('sitara', me); coll.objects.link(ob)
    n_ = _bentuk(ob, [(f, q.reshape(3, -1).T if q is not final else final) for f, q in urut], final)
    return ob, n_, Z.ravel(), r.s_of(1, xd) + X.ravel()


def tali_kini(J, akhir, coll):
    """Cotton ropes from the black cloth hem to the brass rings of the shadharwan."""
    if not hasattr(dk, 'cincin_syadzarwan'):
        return None
    idx, tgt = _ikatan(J); b = dk.Buf(); q = akhir.reshape(3, -1)[:, idx]; W = dk.walls(gk.plan('now')); cc = dk.cincin_syadzarwan(); k = 0
    r = J.ring
    for (c, n) in cc:
        d = np.hypot(q[0] - c[0], q[1] - c[1])
        if len(d) == 0 or d.min() > 0.45:
            continue
        p0 = q[:, int(d.argmin())] + np.array([n[0] * 0.006, n[1] * 0.006, 0.03]); p1 = np.array([c[0] + n[0] * 0.05, c[1] + n[1] * 0.05, c[2] - 0.035])
        pts = [tuple(p0 + (p1 - p0) * u + np.array([0, 0, -0.012 * math.sin(math.pi * u)])) for u in np.linspace(0, 1, 6)]
        _tube(b, pts, 0.007, 6); _blob(b, tuple(p0), 0.017); _ring(b, tuple(p1 + np.array([0, 0, 0.006])), 0.012, 0.007, 8, 5); k += 1
    if not b.v:
        return None
    return b.obj('kiswah_tali_kini', [dk.X('rope', 'wood') if _has_final('rope') else rope_material()], coll, smooth=True)


def build5(coll):
    """Red (14.7-29.8), black (27.3 ->), belt (29.6 ->), curtain (29.8 ->)."""
    t0 = time.time(); F = era.frame; vis = gkw._vis
    Jm, A, hm, (f0, g0), _ = merah_bake(); co, ak = A['jatuh'], A['kini']; diam = A['diam']; n = len(co)
    kol = _tak_tampak(Jm.ring, (2, 3)); co = [_hemat(x, kol) for x in co]            # SE and SW not visible from 14.7-20 s
    cepat = F(16.9) - f0; fr = list(range(0, cepat + 1)) + list(range(cepat + 2, n - 1, 2))
    urut = [(f0 + k, co[k]) for k in fr] + [(f0 + n - 1, diam), (g0, diam)]
    p = [_hemat(x, kol) for x in A['pindah']]; urut += [(g0 + k, p[k]) for k in range(1, 9)] + [(g0 + k, p[k]) for k in range(10, len(p) - 1, 2)] + [(g0 + len(p) - 1, ak)]
    m, nk = kain_objek(Jm, 'kiswah_merah', mat_merah(), urut, ak, coll); _haluskan(m); vis(m, T_MERAH[0], T_MERAH_OUT)
    print(f'[kiswah] red {len(m.data.vertices)} vertices, {nk} shape keys ({time.time() - t0:.0f} s)', flush=True)
    Jh, B, hh, h0, _ = hitam_bake(Jm, ak, hm); co, ak = B['jatuh'], B['diam']; n = len(co)
    kol = _tak_tampak(Jh.ring, (0, 3)); co = [_hemat(x, kol) for x in co]            # NW and SW not visible from 27.3-31 s
    cepat = F(29.5) - h0; fr = list(range(0, cepat + 1)) + list(range(cepat + 2, n - 1, 2))
    h, nk = kain_objek(Jh, 'kiswah_hitam', mat_hitam(), [(h0 + k, co[k]) for k in fr] + [(h0 + n - 1, ak)], ak, coll)
    al = Jh.alive.ravel(); r = Jh.ring; xt = r.s_of(1, 0.82 * r.W[1][2]); S2 = np.broadcast_to(r.s[None], Jh.alive.shape).ravel()[al]; Z2 = np.broadcast_to(Jh.zf[:, None], Jh.alive.shape).ravel()[al]
    angin5(h, bobot_angin(Jh, S2, Z2, xt), coll); _haluskan(h); vis(h, T_HITAM[0], None)
    print(f'[kiswah] black {len(h.data.vertices)} vertices, {nk} shape keys ({time.time() - t0:.0f} s)', flush=True)
    b, nk, zb, sb = sabuk(Jh, co, h0, ak, coll); angin5(b, bobot_angin(Jh, sb, zb, xt), coll); _haluskan(b, 0, 0.014); vis(b, T_SABUK, None)
    q, nk2, zq, sq = tirai(Jh, ak, coll); angin5(q, 0.30 * ss(6.0, 2.0, zq), coll); _haluskan(q, 1, 0.016); vis(q, T_TIRAI, None)
    tl = tali_kini(Jh, ak, coll)
    if tl:
        vis(tl, T_TIRAI, None)
    print(f'[kiswah] belt {len(b.data.vertices)} vertices/{nk} keys, curtain {len(q.data.vertices)}/{nk2} ({time.time() - t0:.0f} s)', flush=True)


# ---------------------------------------------------------------- build

def build(scene):
    coll = geo.coll(NAME)
    t0 = time.time()
    st = Stripe()
    s = st.build(coll); gkw._vis(s, None, T_STRIPE_OUT)
    for o in build_ties(st, coll):
        gkw._vis(o, None, dk.TQ)          # ropes stay until the Quraysh building is replaced: they are seen tying the white cloth
    print(f'[kiswah] striped cloth {len(s.data.vertices)} vertices ({time.time() - t0:.0f} s)', flush=True)
    w, nk, dt = build_white(st, coll)
    gkw._vis(w, T_W_MUNCUL, T_W_OUT)
    print(f'[kiswah] white cloth {len(w.data.vertices)} vertices, {nk} shape keys', flush=True)
    build5(coll)
