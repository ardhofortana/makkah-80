"""Grey-box pigeons (BRIEF section 9): 7 flocks, 67 birds, schedule exactly from the `merpati` [pigeons] atlas.

Each bird = one small mesh (0.33 m spindle body with a flat tail, two wing plates, 0.66 m span;
no head, eyes, or beak) with 8 wingbeat pose shape keys + base pose = glide (wings level, slight
dihedral). The pose is chosen per frame from the wingbeat phase: 8.6 Hz level flight, 10 Hz take-off (wings clapping
above the back), 5.5 Hz far flight, glide while descending.

Leader path: key points on the camera screen (lib/camera.py) at given seconds (sx, sy, depth) or in the
world, joined by Hermite curves (non-uniform Catmull-Rom). Follower = leader path at (t - delay), delay
0.33-0.38 s +-0.2 s, plus a formation offset in the leader's flight-direction frame and a small wobble.
The body banks with the turn (tan bank = v^2 curvature / g, max. 45 degrees).
All keys (location, rotation, shape keys) per frame; deterministic (SEED). Birds appear/disappear outside the frame.
"""
import json, math, os
import numpy as np
from lib import camera

NAME = 'pigeons'
SEED = 80671
FPS = 24
NF = 1920
G = 9.81
LAG = (0.33, 0.38)
LAG_VAR = 0.2
SENSOR = 36.0
ASPECT = 9 / 16
RAMP = 0.3                       # seconds of growing/shrinking at the start/end of the flock window

# Wingbeat poses (wing angle degrees, + = up; fold = span scale). Mesh base = glide (6 degrees, level).
POSES = [(62, 1.0), (32, 1.0), (2, 1.0), (-28, 1.0), (-42, 0.95), (-22, 0.7), (8, 0.6), (40, 0.75)]
GLIDE = (6, 1.0)

# Leader flight per flock (world, natural speed): anchor = position at second tc, given on the camera screen
# ('s', sx, sy, d: sx -0.5..0.5 frame width, sy -0.28..0.28, d = depth along the view axis) or in the world
# ('w', x, y, z). Tables (second, value) are linearly interpolated: v = speed m/s, h = heading (bearing degrees, 0 = north,
# 90 = east), vz = climb rate m/s. The path is integrated forward and backward from the anchor.
FLIGHTS = {
    # 1.9-4.3 s: sitting on the mataf floor at the lower right of the low camera (below the frame edge), taking off with
    # close wingbeats, climbing to the lower right corner then exiting right as the camera rises
    'Pagi': dict(tc=1.92, at=('w', 16.0, 10.4, 0.12), takeoff=1.0, ground=0.0, spread=0.4,
                 v=[(0, 0.0), (1.95, 0.0), (2.25, 6.0), (2.9, 11.5), (5, 12.0)],
                 h=[(0, 335), (2.5, 340), (4.0, 370)],
                 vz=[(0, 0.0), (1.95, 0.0), (2.05, 5.5), (3.0, 3.5), (5, 2.0)]),
    # 3.1-6.3 s: from behind the right of the camera, crossing right -> left in the lower third of the lane (4.5 s)
    'Pelataran': dict(tc=4.45, at=('s', 0.0, -0.25, 17.0), spread=0.75,
                      v=[(0, 12.0), (9, 12.0)], h=[(0, 140), (4.5, 146), (9, 156)],
                      vz=[(0, 0.3), (4.5, -0.3), (9, -0.6)]),
    # 14.6-16.5 s: appearing from behind the Ka'bah, climbing above the roofline, leaving by the top edge as the camera rises
    'Serambi': dict(tc=15.4, at=('s', 0.05, 0.26, 58.0), takeoff=0.6, spread=0.6,
                    v=[(0, 10.0), (20, 10.0)], h=[(0, 300), (20, 300)],
                    vz=[(0, 5.0), (15.4, 5.5), (16.0, 6.0), (20, 6.0)]),
    # 27.9-31.7 s: a loop on the far side of the courtyard (west), seen at upper right, descending behind the Ka'bah
    'Kubah': dict(tc=31.0, at=('w', -24.0, 4.0, 12.0), spread=0.6,
                  v=[(0, 11.0), (40, 11.0)],
                  h=[(0, 160), (28.5, 190), (30.0, 215), (31.0, 245), (32.0, 265), (40, 265)],
                  vz=[(0, 0.5), (30.0, 0.0), (31.0, -1.2), (40, -1.5)]),
    # 45.5-48.3 s: rising from below the frame edge (roof height) as the camera slows, crossing in front of the camera,
    # turning northeast and descending; the camera then pulls back fast (small dots, shrinking at the end)
    'Atap': dict(tc=46.5, at=('s', 0.02, -0.12, 13.0), takeoff=0.6, spread=0.7,
                 v=[(0, 11.0), (60, 11.0)], h=[(0, 315), (46.3, 315), (46.9, 360), (47.4, 390), (60, 395)],
                 vz=[(0, 4.5), (46.2, 4.5), (46.5, 1.0), (46.8, 0.0), (47.1, -2.0), (60, -2.0)]),
    # 58.7-60.6 s: crossing above the gallery edge, the camera swoops past them (leaving by the bottom edge)
    'Galeri': dict(tc=60.4, at=('w', 84.0, 92.0, 44.0),
                   v=[(0, 12.0), (70, 12.0)], h=[(0, 290), (60.4, 300), (70, 310)], vz=[(0, -0.5), (70, -0.5)]),
    # 77.3-80 s: dusk, entering from the upper right edge (silhouette in the sky), gliding slowly down past the horizon
    # toward the city lights, on the right side, far from the Clock Tower
    'Senja': dict(tc=78.3, at=('s', 0.385, 0.21, 38.0), spread=0.85, far=True,
                  v=[(0, 13.0), (77.8, 12.0), (80, 9.5), (90, 9.5)], h=[(0, 118), (78, 122), (90, 130)],
                  vz=[(0, -2.0), (78.0, -3.0), (90, -3.0)]),
}


def schedule():
    d = json.load(open(os.path.join(os.path.dirname(__file__), '..', '..', 'refs', 'atlas', 'atlas_data.json')))['pigeons']
    c = d['columns']
    return [dict(name=r[c.index('flock')], t0=float(r[c.index('start')]), t1=float(r[c.index('end')]),
                 n=int(r[c.index('birds')])) for r in d['rows']]


# ---------------------------------------------------------------- camera

def cam_basis(t):
    pos, tgt, lens = camera.at(t)
    p = np.array(pos, float); f = np.array(tgt, float) - p; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return p, f, r, u, lens


def unproject(t, sx, sy, d):
    p, f, r, u, lens = cam_basis(t); k = SENSOR / lens
    return p + d * (f + sx * k * r + sy * k * u)


def project(t, P):
    """World points (N, 3) -> (sx, sy, depth). sx in frame widths (-0.5..0.5), sy in the same widths."""
    p, f, r, u, lens = cam_basis(t); k = lens / SENSOR
    D = np.asarray(P, float) - p; z = D @ f
    zz = np.where(np.abs(z) < 1e-6, 1e-6, z)
    return (D @ r) / zz * k, (D @ u) / zz * k, z


# ---------------------------------------------------------------- path

def _tab(tab, t):
    return np.interp(t, [a for a, _ in tab], [b for _, b in tab])


class Flight:
    """Leader path: integrates speed, heading, and climb rate from the anchor (dt 1/240 s)."""
    def __init__(self, spec, t0, t1):
        self.T = np.arange(t0 - 1.5, t1 + 0.5 + 1e-9, 1 / 240.0)
        v = _tab(spec['v'], self.T); vz = np.clip(_tab(spec['vz'], self.T), -0.9 * v, 0.9 * v)
        hh = np.radians(_tab(spec['h'], self.T)); vh = np.sqrt(np.maximum(v * v - vz * vz, 0))
        V = np.stack([vh * np.sin(hh), vh * np.cos(hh), vz], 1)
        X = np.concatenate([[np.zeros(3)], np.cumsum((V[1:] + V[:-1]) / 2 / 240.0, 0)])
        gm = np.arcsin(np.clip(vz / np.maximum(v, 1e-3), -0.9, 0.9)) * (v > 1e-3)
        self.D = np.stack([np.sin(hh) * np.cos(gm), np.cos(hh) * np.cos(gm), np.sin(gm)], 1)   # body direction
        a = spec['at']; tc = spec['tc']
        A = unproject(tc, *a[1:]) if a[0] == 's' else np.array(a[1:], float)
        self.X = X - np.array([np.interp(tc, self.T, X[:, j]) for j in range(3)]) + A
        self.V = V

    def __call__(self, t):
        t = np.atleast_1d(np.asarray(t, float))
        return np.stack([np.interp(t, self.T, self.X[:, j]) for j in range(3)], 1)

    def dir(self, t):
        t = np.atleast_1d(np.asarray(t, float))
        D = np.stack([np.interp(t, self.T, self.D[:, j]) for j in range(3)], 1)
        return D / np.linalg.norm(D, axis=1, keepdims=True)

    def vel(self, t):
        t = np.atleast_1d(np.asarray(t, float))
        return np.stack([np.interp(t, self.T, self.V[:, j]) for j in range(3)], 1)


def _frames(t0, t1):
    """Frames (k = 0-based, t = k / 24) from slightly before t0 to slightly after t1."""
    k0 = max(int(math.floor(t0 * FPS)) - 1, 0); k1 = min(int(math.ceil(t1 * FPS)) + 1, NF - 1)
    return np.arange(k0, k1 + 1)


def _formation(n, rng, spread=1.0):
    """Follower offsets (forward, left, up) in the leader frame within a box of scale `spread`, spacing >= 0.95 m."""
    offs = [np.zeros(3)]
    dmin, tries = 0.95, 0
    while len(offs) < n:
        tries += 1
        if tries % 2000 == 0:
            dmin *= 0.95
        c = np.array([rng.uniform(-1.0, 0.6), rng.uniform(-3.2, 3.2), rng.uniform(-1.4, 1.2)]) * spread
        if all(np.linalg.norm(c - o) >= dmin for o in offs):
            offs.append(c)
    return np.array(offs)


def plan():
    """All birds: dict(name, flock, t0, t1, k (frames), P (N,3), rot (N,3) euler XYZ, pose (N,) -1 = glide)."""
    birds = []
    for fi, fl in enumerate(schedule()):
        rng = np.random.default_rng(SEED + 1000 * fi)          # each flock has its own random stream
        spec = FLIGHTS[fl['name']]
        Fl = Flight(spec, fl['t0'], fl['t1'])
        ks = _frames(fl['t0'], fl['t1']); t = ks / FPS
        offs = _formation(fl['n'], rng, spec.get('spread', 1.0))
        lags = np.concatenate([[0.0], rng.uniform(*LAG, fl['n'] - 1) + rng.uniform(-LAG_VAR, LAG_VAR, fl['n'] - 1)])
        if fl['n'] > 1:          # the frontmost follower gets the smallest delay: no overtaking each other
            sl = np.sort(lags[1:]); nl = np.empty_like(sl); nl[np.argsort(-offs[1:, 0])] = sl; lags[1:] = nl
        for i in range(fl['n']):
            tl = t - lags[i]
            L = Fl(tl); fwd = Fl.dir(tl)
            left = np.cross([0, 0, 1.0], fwd); left /= np.maximum(np.linalg.norm(left, axis=1, keepdims=True), 1e-6)
            up = np.cross(fwd, left)
            o = offs[i]
            ph = rng.uniform(0, 2 * math.pi, 3); fq = rng.uniform(0.6, 1.3, 3)
            wob = np.stack([0.15 * np.sin(2 * math.pi * fq[j] * t + ph[j]) for j in range(3)], 1) * (i > 0)
            Pb = L + fwd * (o[0] + wob[:, 0:1]) + left * (o[1] + wob[:, 1:2]) + up * (o[2] + 0.7 * wob[:, 2:3])
            if spec.get('ground') is not None:        # sits on the ground before take-off
                Pb[:, 2] = np.maximum(Pb[:, 2], spec['ground'] + 0.12)
            birds.append(dict(name=f"merpati_{fl['name'].lower()}_{i:02d}", flock=fl['name'], t0=fl['t0'], t1=fl['t1'],
                              k=ks, P=Pb, D=fwd, lag=float(lags[i]), takeoff=spec.get('takeoff', 0.0), far=spec.get('far', False),
                              phase0=rng.uniform(0, 1)))
    for b in birds:
        _orient(b)
    return birds


def _orient(b):
    P = b['P']; dt = 1.0 / FPS
    V = np.gradient(P, dt, axis=0)
    sp = np.linalg.norm(V, axis=1); vh = np.linalg.norm(V[:, :2], axis=1)
    Dv = np.where((sp > 1.0)[:, None], V, b['D'])
    yaw = np.unwrap(np.arctan2(Dv[:, 1], Dv[:, 0]))
    pitch = np.clip(np.arctan2(Dv[:, 2], np.maximum(np.linalg.norm(Dv[:, :2], axis=1), 1e-6)), -0.6, 0.6)
    om = np.gradient(yaw, dt)
    om = np.convolve(np.pad(om, 3, mode='edge'), np.ones(7) / 7, mode='valid')
    bank = np.clip(np.arctan(vh * om / G), -math.radians(45), math.radians(45))
    b['rot'] = np.stack([-bank, -pitch, yaw], 1)
    b['speed'] = sp
    # wingbeat phase
    t = b['k'] / FPS; t_rel = t - b['t0']
    vz = V[:, 2]
    freq = np.where((sp > 14.0) | b['far'], 5.5, 8.6)
    freq = np.where(t_rel < b['takeoff'], 10.0, freq)
    # short glide while descending (wings level), broken by wingbeats; sitting = base pose
    burst = np.sin(2 * math.pi * 0.9 * t + 6.283 * b['phase0']) > -0.35
    glide = ((vz < -1.0) & burst & (t_rel >= b['takeoff'])) | (sp < 1.0)
    ph = b['phase0'] + np.cumsum(freq) / FPS
    pose = np.floor(ph * len(POSES)).astype(int) % len(POSES)
    b['pose'] = np.where(glide, -1, pose)
    b['freq'] = np.where(glide, 0.0, freq)


# ---------------------------------------------------------------- Blender

def _wing_pose(co, wing, ang, fold):
    """Rotate the wing vertices (wing index: +1 left, -1 right, 0 body) around a hinge parallel to X."""
    out = co.copy()
    for side in (1, -1):
        m = wing == side
        y0, z0 = 0.03 * side, 0.02
        dy = (co[m, 1] - y0) * side * fold; dz = co[m, 2] - z0
        a = math.radians(ang)
        out[m, 1] = y0 + side * (dy * math.cos(a) - dz * math.sin(a))
        out[m, 2] = z0 + dy * math.sin(a) + dz * math.cos(a)
        out[m, 0] = co[m, 0] - (1 - fold) * 0.5 * (co[m, 1] - y0) * side
    return out


def _bird_mesh(name, mat):
    import bpy
    V, F, W = [], [], []
    # body: 6-sided spindle along X (nose 0.16, tail base -0.09)
    prof = [(0.12, 0.028), (0.05, 0.05), (-0.03, 0.045), (-0.09, 0.024)]
    nose = len(V); V.append((0.16, 0.0, 0.0)); W.append(0)
    rings = []
    for x, r in prof:
        ring = []
        for j in range(6):
            a = 2 * math.pi * j / 6
            ring.append(len(V)); V.append((x, r * math.cos(a), 0.9 * r * math.sin(a))); W.append(0)
        rings.append(ring)
    for j in range(6):
        F.append((nose, rings[0][j], rings[0][(j + 1) % 6]))
    for a_, b_ in zip(rings[:-1], rings[1:]):
        for j in range(6):
            F.append((a_[j], b_[j], b_[(j + 1) % 6], a_[(j + 1) % 6]))
    F.append(tuple(reversed(rings[-1])))
    # tail: flat fan -0.08 .. -0.17
    e = len(V); V += [(-0.08, 0.025, 0.005), (-0.08, -0.025, 0.005), (-0.17, -0.055, 0.0), (-0.17, 0.055, 0.0)]; W += [0] * 4
    F.append((e, e + 1, e + 2, e + 3))
    # wings: two plates, three span stations (y 0.03 / 0.17 / 0.33)
    for side in (1, -1):
        st = [(0.03, 0.06, -0.07), (0.17, 0.05, -0.06), (0.33, 0.0, -0.03)]
        idx = []
        for y, xl, xt in st:
            idx.append((len(V), len(V) + 1)); V += [(xl, side * y, 0.02), (xt, side * y, 0.02)]; W += [side, side]
        for (l0, t0), (l1, t1) in zip(idx[:-1], idx[1:]):
            F.append((l0, l1, t1, t0) if side > 0 else (l0, t0, t1, l1))
    co = np.array(V, float); W = np.array(W)
    base = _wing_pose(co, W, *GLIDE)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in base], [], F); me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.shape_key_add(name='Basis', from_mix=False)
    for i, (ang, fold) in enumerate(POSES):
        sk = ob.shape_key_add(name=f'kepak_{i}', from_mix=False)
        sk.data.foreach_set('co', _wing_pose(co, W, ang, fold).astype(np.float32).ravel())
    return ob


def _set_curve(fc, frames, values, interp=None):
    kps = fc.keyframe_points
    n = len(frames)
    if len(kps) < n:
        kps.add(n - len(kps))
    kps.foreach_set('co', np.stack([frames, values], 1).astype(np.float32).ravel())
    if interp:
        for kp in kps: kp.interpolation = interp
    fc.update()


def build(scene):
    import time
    import bpy
    from lib import era, geo
    from lib.mats import M
    t_start = time.time()
    coll = geo.coll(NAME)
    mat = M('pigeon')
    birds = plan()
    for b in birds:
        ob = _bird_mesh(b['name'], mat); coll.objects.link(ob)
        ob.rotation_mode = 'XYZ'
        fr = (b['k'] + 1).astype(float)        # Blender frame = k + 1
        ob.location = b['P'][0]; ob.keyframe_insert('location', frame=fr[0])
        ob.rotation_euler = b['rot'][0]; ob.keyframe_insert('rotation_euler', frame=fr[0])
        for fc in era._fcurves(ob.animation_data.action):
            if fc.data_path == 'location': _set_curve(fc, fr, b['P'][:, fc.array_index])
            elif fc.data_path == 'rotation_euler': _set_curve(fc, fr, b['rot'][:, fc.array_index])
        keys = ob.data.shape_keys
        for i in range(len(POSES)):
            kb = keys.key_blocks[f'kepak_{i}']; kb.value = 0.0; kb.keyframe_insert('value', frame=fr[0])
        for fc in era._fcurves(keys.animation_data.action):
            if 'kepak_' not in fc.data_path:
                continue
            i = int(fc.data_path.split('kepak_')[1].split('"')[0])
            _set_curve(fc, fr, (b['pose'] == i).astype(float), 'CONSTANT')
        # grow/shrink 0.3 s at the window edges (so a bird still visible, small in the distance, does not pop)
        sk = [(b['t0'], 0.02), (b['t0'] + RAMP, 1.0)] + ([(b['t1'] - RAMP, 1.0), (b['t1'], 0.02)] if b['t1'] < 80.0 else [])
        for tt, v in sk:
            ob.scale = (v, v, v); ob.keyframe_insert('scale', frame=era.frame(tt))
        era.span(ob, t_in=b['t0'], t_out=b['t1'] if b['t1'] < 80.0 else None, mode_in='pop', mode_out='pop')
        ob['kawanan'] = b['flock']; ob['jeda'] = b['lag']
    coll['atlas'] = 'merpati'
    print(f'[pigeons] {len(birds)} birds, {len({b["flock"] for b in birds})} flocks, {time.time() - t_start:.1f} s', flush=True)
