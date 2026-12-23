"""Skeleton, body and SIMULATED CLOTH for the crowd figures (stage 5). Used by detail/figures.py.

Each garment is a real cloth pattern (T-cut shirt, wide robe, bell veil with a face opening, wrapped ihram cloth)
put on a plain body and simulated (XPBD, numpy) along one pose timeline:
    dressing (arms spread -> lowered) -> walking with long steps (repeating cycle) -> walking with short steps -> standing poses.
The last walk cycle is made into a closed loop (cross-fade of two cycles), then sampled into NW poses; so the folds, the creases
at the elbow and the swing of the hem are results of physics, not sculpted. The topology is fixed across all poses.

    badan(wanita)          plain body (no head) from anatomical primitives merged together (voxel remesh) + skeleton weights
    param_jalan/param_diam kinematic poses; tulang() -> bone transforms; kulit() -> body vertices in that pose
    pola_*                 cloth pattern makers: dict(init, rest, F, uv, pin, pin_w)
    simulasi()             one layer of cloth over the body + the previous layers
    bake(nama, resep)      all layers of one recipe -> npz in cache/bake/crowd (input hash)
Run on its own as a child process:  blender -b -t 1 --factory-startup --python figures_cloth.py -- <recipe> <output.npz>

Figure local axes: +X facing direction, +Y left, +Z up, origin on the ground below the pelvis; model height 1.70 m.
"""
import hashlib, json, math, os, sys, time
import numpy as np
import bpy

VERSI = 8                       # raise when the way of simulating changes (the bake hash changes with it)
FPS = 24
NW = 24                         # stored poses per walk cycle
GAITS = ('panjang', 'pendek')
DIAM = ('diam0', 'diam1', 'diam2', 'diam3')      # standing at ease, arms folded, praying, weight on one leg
NI = len(DIAM)

# step length (m), stance fraction, swing-foot lift, arm swing, elbow bend, lean, twist, sway, reference speed (m/s)
GAIT = {
    'panjang': dict(step=0.60, beta=0.62, clear=0.055, arm=math.radians(17), elbow=math.radians(17),
                    lean=math.radians(3.5), twist=math.radians(4.5), sway=0.014, v=1.15),
    'pendek':  dict(step=0.42, beta=0.65, clear=0.040, arm=math.radians(9), elbow=math.radians(13),
                    lean=math.radians(2.5), twist=math.radians(3.0), sway=0.011, v=0.66),
}
L1, L2 = 0.42, 0.41             # thigh, shin
HEEL_ANK = (0.055, 0.075)       # ankle relative to the heel (forward, up)
BALL, TOE = 0.17, 0.245         # ball of the foot / toe tip from the heel
HIP = 0.895

TORSO_M = [(0.80, 0.100, 0.150), (0.92, 0.116, 0.172), (1.04, 0.106, 0.150), (1.16, 0.112, 0.160),
           (1.27, 0.118, 0.170), (1.36, 0.110, 0.168), (1.42, 0.086, 0.146), (1.465, 0.062, 0.080)]
TORSO_W = [(0.80, 0.108, 0.162), (0.92, 0.124, 0.186), (1.04, 0.102, 0.138), (1.16, 0.112, 0.146),
           (1.26, 0.124, 0.152), (1.35, 0.106, 0.150), (1.41, 0.083, 0.134), (1.455, 0.058, 0.074)]
BODY = {False: dict(torso=TORSO_M, sh=(0.185, 1.415), hip_y=0.088, ua=0.30, fa=0.26, tebal=1.0, neck=0.054,
                    head=((0.022, 0.0, 1.593), (0.100, 0.079, 0.113))),
        True:  dict(torso=TORSO_W, sh=(0.166, 1.400), hip_y=0.094, ua=0.28, fa=0.24, tebal=0.88, neck=0.047,
                    head=((0.022, 0.0, 1.585), (0.095, 0.075, 0.108)))}
Z_PINGGANG = 1.04


# ---------------------------------------------------------------- small maths

def _ss(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _n(v):
    v = np.asarray(v, float)
    return v / max(float(np.linalg.norm(v)), 1e-9)


def _rx(a):
    c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _ry(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _rz(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def _rmin(a, b):
    """Smallest rotation that takes direction a to b."""
    a, b = _n(a), _n(b); v = np.cross(a, b); c = float(a @ b)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / max(1 + c, 1e-6)


def _raxis(k, a):
    c, s = math.cos(a), math.sin(a); K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def _tegak(v, d):
    return _n(np.asarray(v, float) - d * float(np.asarray(v, float) @ d))


def _ik2(a, b, la, lb, pole):
    """Middle joint and actual end of a two-segment chain a -> b, bent towards pole."""
    d = b - a; D = min(max(float(np.linalg.norm(d)), 1e-4), la + lb - 1e-4); e = _n(d)
    x = (la * la - lb * lb + D * D) / (2 * D); h = math.sqrt(max(la * la - x * x, 0.0))
    n = pole - e * float(pole @ e)
    return a + e * x + _n(n) * h, a + e * D


# ---------------------------------------------------------------- legs

def _rot2(v, a):
    c, s = math.cos(a), math.sin(a)
    return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


def _kaki(p, g):
    """Heel (x, z), ankle, sole angle (+ = toes up), toe angle, stance? for leg phase p (0 = heel strike).
    x relative to the pelvis; the stance foot is still relative to the ground (moves back Lc per cycle relative to the body)."""
    Lc, be = 2 * g['step'], g['beta']
    x_hs = Lc * be / 2 - HEEL_ANK[0] - 0.05
    p1, p2 = 0.07, be - 0.22
    a_hs, a_to = math.radians(14), math.radians(-38)

    def stance(p):
        if p < p1:
            a = a_hs * (1 - p / p1) ** 2; heel = np.array([x_hs - Lc * p, 0.0])
        elif p < p2:
            a = 0.0; heel = np.array([x_hs - Lc * p, 0.0])
        else:
            s = (p - p2) / (be - p2); a = a_to * s ** 1.6
            ball = np.array([x_hs + BALL - Lc * p, 0.0])
            heel = ball - BALL * np.array([math.cos(a), math.sin(a)])
        return heel, heel + _rot2(HEEL_ANK, a), a
    if p < be:
        h, an, a = stance(p)
        return h, an, a, max(a, 0.0), True
    s = (p - be) / (1 - be)
    _, A0, _ = stance(be)
    A1 = np.array([x_hs, 0.0]) + _rot2(HEEL_ANK, a_hs)
    sm = _ss(s)
    an = np.array([A0[0] + (A1[0] - A0[0]) * sm, A0[1] + (A1[1] - A0[1]) * s + g['clear'] * math.sin(math.pi * s) ** 1.2])
    a = a_to + (a_hs - a_to) * _ss(s * 1.5)
    return an - _rot2(HEEL_ANK, a), an, a, a * _ss(s * 3) + max(a, 0) * (1 - _ss(s * 3)), False


_HIPZ = {}


def _hip_curve(gname):
    """Pelvis height along the cycle: limited by the stance leg (almost straight), smoothed."""
    if gname not in _HIPZ:
        g = GAIT[gname]; us = np.arange(120) / 120; z = np.zeros(120); Lk = 0.992 * (L1 + L2)
        for i, u in enumerate(us):
            zz = [HIP]
            for off in (0.0, 0.5):
                _, an, _, _, st = _kaki((u + off) % 1.0, g)
                if st:
                    zz.append(an[1] + math.sqrt(max(Lk * Lk - an[0] ** 2, 1e-6)))
            z[i] = min(zz)
        k = np.exp(-0.5 * (np.arange(-8, 9) / 3.0) ** 2); k /= k.sum()
        _HIPZ[gname] = (us, np.convolve(np.concatenate([z[-8:], z, z[:8]]), k, 'valid'))
    return _HIPZ[gname]


# ---------------------------------------------------------------- pose (parameters), joints, bones

SISI = (('R', -1, 0.0), ('L', 1, 0.5))


def _sendi(par, B):
    """Joint points from the pose parameters: pelvis, waist, shoulders, neck + pelvis/chest/head rotations."""
    hz, sway = par['hz'], par['sway']
    po = np.array([0.0, sway, hz]); Rp = _rz(par['tw_p']) @ _ry(par['lean'] * 0.4)
    wo = po + Rp @ np.array([0, 0, Z_PINGGANG - 0.90]); Rc = _ry(par['lean'] + par['bungkuk'] * 0.5) @ _rx(par['miring']) @ _rz(par['tw_c'])
    J = {'panggul': (po, Rp), 'dada': (wo, Rc)}
    nb = wo + Rc @ np.array([0.004, 0, 1.475 - Z_PINGGANG])
    J['kepala'] = (nb, _rz(par['toleh']) @ _ry(par['lean'] * 0.5 + par['bungkuk'] + par['angguk']))
    sw, sz = B['sh']
    for s, sg, _ in SISI:
        J['bahu' + s] = wo + Rc @ np.array([0, sg * sw, sz - Z_PINGGANG])
        J['pinggul' + s] = po + Rp @ np.array([0, sg * B['hip_y'], 0])
    return J


ARM_DOWN = math.radians(8)
TURUN_DUDUK = 0.36


def _dasar():
    return dict(hz=HIP, sway=0.0, lean=math.radians(1.0), bungkuk=0.0, miring=0.0, tw_p=0.0, tw_c=0.0, toleh=0.0, angguk=math.radians(4))


def _lengan(par, B, gaya, kind, g=None, u=0.0):
    """Fill the arm directions (upper, lower, hand) per side from the arm mode gaya['lengan']: {side: mode}."""
    J = _sendi(par, B); Rc = J['dada'][1]; wo = J['dada'][0]
    dz = par['hz'] - 0.90
    mode = dict(R='ayun', L='ayun'); mode.update(gaya.get('lengan', {}))
    if kind == 'diam1':                      # arms folded above the navel (right over left)
        mode = {s: ('sedekap' if m in ('ayun', 'kerudung') else m) for s, m in mode.items()}
    if kind == 'diam2':
        mode = {s: ('doa' if m in ('ayun', 'kerudung') else m) for s, m in mode.items()}
    par['arm'] = {}
    for s, sg, off in SISI:
        sh = J['bahu' + s]; m = mode[s]
        sw = 0.0
        if g is not None:
            sw = -par['ank'][s][0] / 0.33             # -1..1 opposite to the leg on the same side
        if m == 'ayun':
            if g is not None:
                th = g['arm'] * sw; ab = ARM_DOWN + math.radians(1.5)
                fl = g['elbow'] + max(th, 0) * 0.9
            else:
                th = math.radians(1.0 if kind != 'diam3' else (5 if s == 'L' else -3)); ab = ARM_DOWN; fl = math.radians(12 if kind != 'diam3' else 18)
            d1 = Rc @ np.array([math.sin(th) * math.cos(ab), sg * math.sin(ab), -math.cos(th) * math.cos(ab)])
            d2 = _ry(-fl) @ d1
            dh = _n(d2 + 0.12 * np.array([1.0, -sg * 0.6, 0]))
        else:
            T = {'kerudung': (0.175, -0.060, 1.10), 'sedekap': (0.205 if s == 'R' else 0.180, 0.050 if s == 'R' else 0.060, 1.105 if s == 'R' else 1.075),
                 'doa': (0.27, 0.085, 1.22), 'pegang': (0.190, 0.075, 1.20), 'tongkat': (0.29, 0.255, 1.06),
                 'bungkus': (0.165, 0.150, 1.075), 'tali': (0.150, 0.075, 1.29), 'pikul': (0.115, 0.175, 1.475),
                 'payung': (0.215, 0.165, 1.235), 'dorong': (0.40, 0.20, 1.02), 'depan': (0.23, 0.10, 0.99)}[m]
            tgt = wo + Rc @ (np.array([T[0], sg * T[1], T[2] - Z_PINGGANG]) + np.array([0.012, 0, 0.006]) * sw)
            if m == 'tongkat' and g is not None:
                tgt[0] += 0.07 * math.cos(2 * math.pi * (u + off))
            pole = {'pikul': np.array([0.2, sg * 0.9, -0.5]), 'tongkat': np.array([-0.8, sg * 0.5, -1.0]),
                    'dorong': np.array([-0.6, sg * 0.5, -1.0])}.get(m, np.array([-0.55, sg * 0.85, -1.0]))
            el, wr = _ik2(sh, tgt, B['ua'], B['fa'], pole)
            d1, d2 = _n(el - sh), _n(wr - el)
            dh = {'doa': _n(d2 + np.array([0.15, 0, 0.35])), 'sedekap': _n(np.array([0.12, -sg, -0.12])),
                  'pegang': _n(np.array([0.10, -sg, 0.25])), 'kerudung': _n(d2 + np.array([0.0, -sg * 0.4, -0.1])), 'pikul': _n(np.array([-0.5, -sg * 0.35, 0.35])),
                  'tongkat': _n(d2 + np.array([0.3, 0, 0.0])), 'payung': _n(d2 + np.array([0.1, 0, 0.1]))}.get(m, d2)
        par['arm'][s] = (_n(d1), _n(d2), _n(dh), {'doa': _n([-0.2, sg, 0.1]), 'kerudung': _n([0.5, 0, 1.0])}.get(m, _jempol(d2)))
    return par


def _jempol(d):
    """Natural thumb direction for forearm direction d: forwards when the arm hangs, up when it is horizontal."""
    return _n(np.array([max(-d[2], 0.0) + 0.15, 0.0, max(0.0, 1.0 - abs(d[2])) * 1.4]))


def param_jalan(gait, u, wanita, gaya=None):
    gaya = gaya or {}; g = GAIT[gait]; B = BODY[wanita]; us, zc = _hip_curve(gait); par = _dasar(); a = 2 * math.pi * u
    par.update(hz=float(np.interp(u, us, zc, period=1.0)), sway=-g['sway'] * math.sin(a), lean=g['lean'] + gaya.get('lean', 0.0),
               bungkuk=gaya.get('bungkuk', 0.0), tw_p=g['twist'] * math.cos(a), tw_c=-0.8 * g['twist'] * math.cos(a),
               toleh=gaya.get('toleh', 0.0) + math.radians(1.5) * math.sin(a), angguk=math.radians(4) + gaya.get('angguk', 0.0))
    par['ank'], par['fa'], par['ft'] = {}, {}, {}
    for s, sg, off in SISI:
        _, an, af, at, _ = _kaki((u + off) % 1.0, g)
        par['ank'][s] = np.array([an[0], sg * gaya.get('lebar', 0.080), an[1]]); par['fa'][s] = af; par['ft'][s] = at
    return _lengan(par, B, gaya, 'jalan', g, u)


def param_diam(kind, wanita, gaya=None):
    gaya = gaya or {}; B = BODY[wanita]; par = _dasar()
    par.update(lean=math.radians(1.0) + 0.5 * gaya.get('lean', 0.0), bungkuk=gaya.get('bungkuk', 0.0), toleh=gaya.get('toleh', 0.0),
               angguk=math.radians({'diam1': 13, 'diam2': 8}.get(kind, 4)) + gaya.get('angguk', 0.0))
    ank = {'R': (-0.035, -0.115), 'L': (0.0, 0.105)}
    if kind == 'diam3':                      # weight on the right leg, left leg loose out to the front and side
        par.update(sway=-0.040, miring=math.radians(-2.0), tw_p=math.radians(5), hz=HIP - 0.006, toleh=par['toleh'] + math.radians(9))
        ank = {'R': (-0.02, -0.085), 'L': (0.10, 0.165)}
    par['ank'] = {s: np.array([ank[s][0] + HEEL_ANK[0], ank[s][1], HEEL_ANK[1]]) for s in 'RL'}
    par['fa'] = {'R': 0.0, 'L': 0.0}; par['ft'] = {'R': 0.0, 'L': 0.0}
    return _lengan(par, B, gaya, kind)


def param_duduk(wanita, gaya=None):
    """Sitting in a wheelchair: legs forward, feet on the footrests. Computed with the pelvis at standing height (the cloth patterns
    use the standing height); the assembly code lowers it by TURUN_DUDUK m."""
    par = param_diam('diam0', wanita, gaya); par.update(hz=0.535 + TURUN_DUDUK, lean=math.radians(-6.0), angguk=math.radians(8) + (gaya or {}).get('angguk', 0.0))
    par['ank'] = {s: np.array([0.47, sg * 0.10, 0.175 + TURUN_DUDUK]) for s, sg, _ in SISI}; par['fa'] = {'R': 0.12, 'L': 0.12}; par['ft'] = dict(par['fa'])
    return _lengan(par, BODY[wanita], gaya or {}, 'duduk')


def param_rentang(wanita, naik=0.0):
    """Dressing: standing, arms spread horizontally (naik: angle above horizontal)."""
    par = param_diam('diam0', wanita)
    for s, sg, _ in SISI:
        d = _n(np.array([0.0, sg * math.cos(naik), math.sin(naik)])); par['arm'][s] = (d, d, d, _jempol(d))
    par['ank'] = {'R': np.array([0.02, -0.12, HEEL_ANK[1]]), 'L': np.array([0.02, 0.12, HEEL_ANK[1]])}
    return par


def param_rehat(wanita):
    """Body rest pose for the skin weights: arms at 45 degrees."""
    par = param_rentang(wanita); par['lean'] = 0.0; par['angguk'] = 0.0
    for s, sg, _ in SISI:
        d = _n(np.array([0.0, sg, -1.0])); par['arm'][s] = (d, d, d, _jempol(d))
    return par


def campur(a, b, t):
    """Blend between two sets of pose parameters (arm directions normalised)."""
    if t <= 0: return a
    if t >= 1: return b
    out = {}
    for k, va in a.items():
        vb = b[k]
        if k == 'arm':
            out[k] = {s: tuple(_n((1 - t) * p + t * q) for p, q in zip(va[s], vb[s])) for s in va}
        elif isinstance(va, dict):
            out[k] = {s: (1 - t) * va[s] + t * vb[s] for s in va}
        else:
            out[k] = (1 - t) * va + t * vb
    return out


TULANG = ['panggul', 'dada', 'kepala', 'lenganAtasR', 'lenganBawahR', 'tanganR', 'lenganAtasL', 'lenganBawahL', 'tanganL',
          'pahaR', 'betisR', 'kakiR', 'pahaL', 'betisL', 'kakiL']


def _kerangka(par, B):
    """{bone: (base point, frame R, direction)}."""
    J = _sendi(par, B); out = {k: (J[k][0], J[k][1], None) for k in ('panggul', 'dada', 'kepala')}
    for s, sg, _ in SISI:
        sh = J['bahu' + s]; d1, d2, dh, _ = par['arm'][s]; el = sh + B['ua'] * d1; wr = el + B['fa'] * d2
        out['lenganAtas' + s] = (sh, J['dada'][1], d1); out['lenganBawah' + s] = (el, None, d2); out['tangan' + s] = (wr, None, dh)
        hp = J['pinggul' + s]; kn, an = _ik2(hp, par['ank'][s], L1, L2, np.array([1.0, sg * 0.10, 0.0]))
        out['paha' + s] = (hp, J['panggul'][1], _n(kn - hp)); out['betis' + s] = (kn, None, _n(an - kn))
        out['kaki' + s] = (an, _rz(sg * math.radians(7)) @ _ry(-par['fa'][s]), None)
    return out


_REST = {}


def tulang(par, wanita):
    """{bone: (R, o_rehat, o_pose)}: p' = R (p - o_rehat) + o_pose relative to the rest body."""
    B = BODY[wanita]
    if wanita not in _REST:
        _REST[wanita] = _kerangka(param_rehat(wanita), B)
    K0, K1 = _REST[wanita], _kerangka(par, B); out = {}
    for k in ('panggul', 'dada', 'kepala'):
        out[k] = (K1[k][1] @ K0[k][1].T, K0[k][0], K1[k][0])
    for s in 'RL':
        for chain, root in ((('lenganAtas', 'lenganBawah', 'tangan'), 'dada'), (('paha', 'betis'), 'panggul')):
            Rp = out[root][0]
            for nm in chain:
                R = _rmin(Rp @ K0[nm + s][2], K1[nm + s][2]) @ Rp
                if nm == 'lenganBawah':                       # forearm rotation: thumb towards the pose's reference direction
                    d0, d = K0[nm + s][2], K1[nm + s][2]; e = R @ _tegak(_jempol(d0), d0); q = _tegak(par['arm'][s][3], d)
                    R = _raxis(d, math.atan2(float(np.cross(e, q) @ d), float(e @ q))) @ R
                out[nm + s] = (R, K0[nm + s][0], K1[nm + s][0]); Rp = R
        out['kaki' + s] = (K1['kaki' + s][1] @ K0['kaki' + s][1].T, K0['kaki' + s][0], K1['kaki' + s][0])
    return out


def kulit(V, W, T):
    """Rest vertices V with weights W (n, bones) under transforms T."""
    out = np.zeros_like(V, float)
    for i, k in enumerate(TULANG):
        w = W[:, i]
        m = w > 1e-5
        if m.any():
            R, o0, o1 = T[k]; out[m] += w[m, None] * ((V[m] - o0) @ R.T + o1)
    return out


# ---------------------------------------------------------------- body

def _loft(rings, tutup=True):
    """Skin between rings (nr, M, 3) + fan caps: vertices, faces (normals outwards for rings bottom -> top, CCW)."""
    R = np.asarray(rings, float); nr, M = R.shape[:2]; V = R.reshape(-1, 3); F = []
    for i in range(nr - 1):
        for j in range(M):
            j1 = (j + 1) % M; F.append((i * M + j, i * M + j1, (i + 1) * M + j1, (i + 1) * M + j))
    if tutup:
        V = np.vstack([V, R[0].mean(0), R[-1].mean(0)]); a, b = len(V) - 2, len(V) - 1; t = (nr - 1) * M
        F += [(a, (j + 1) % M, j) for j in range(M)] + [(b, t + j, t + (j + 1) % M) for j in range(M)]
    return V, F


def _anggota(P, r, M=16, pipih=None):
    """Tube along the straight line or polyline P with radii r (and flattening ratio of the second axis)."""
    P = np.asarray(P, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    n = _n(np.cross(T[0], (1.0, 0.02, 0.01))); a = np.linspace(0, 2 * math.pi, M, endpoint=False); rings = []
    for i in range(len(P)):
        n = _n(n - T[i] * float(n @ T[i])); b = np.cross(T[i], n); q = 1.0 if pipih is None else pipih[i]
        rings.append(P[i] + r[i] * (np.cos(a)[:, None] * n * q + np.sin(a)[:, None] * b))
    return _loft(rings)


def _mesh(name, V, F):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V, float).tolist(), [], [tuple(int(i) for i in f) for f in F]); me.update()
    return me


def _tetangga_rata(n, E, X, it=1, lam=0.5):
    """Laplacian smoothing of X (n, k) over edges E."""
    E = np.asarray(E); deg = np.bincount(E.ravel(), minlength=n).astype(float)[:, None]
    for _ in range(it):
        S = np.zeros_like(X); np.add.at(S, E[:, 0], X[E[:, 1]]); np.add.at(S, E[:, 1], X[E[:, 0]])
        X = X + lam * (S / np.maximum(deg, 1) - X)
    return X


def _rusuk(F):
    s = set()
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]):
            s.add((a, b) if a < b else (b, a))
    return np.array(sorted(s), int)


_BADAN = {}


def badan(wanita, voxel=0.016):
    """Rest body without head, hands and feet: dict(V, F, W, E). The neck rises into the head."""
    if (wanita, voxel) in _BADAN:
        return _BADAN[wanita, voxel]
    B = BODY[wanita]; K = _kerangka(param_rehat(wanita), B); q = B['tebal']; parts = []
    a = np.linspace(0, 2 * math.pi, 28, endpoint=False)
    parts.append(_loft([np.stack([ax * np.cos(a) + (0.006 if z > 1.2 else -0.004), by * np.sin(a), np.full(28, z)], -1) for z, ax, by in B['torso']]))
    # neck + trapezius planes
    hc = np.array(B['head'][0]); nk = B['neck']
    parts.append(_anggota([(-0.012, 0, 1.40), (-0.010, 0, 1.45), (-0.004, 0, 1.50), (0.006, 0, 1.55), (hc[0] - 0.01, 0, 1.60)], [nk * 1.5, nk * 1.25, nk, nk * 0.97, nk * 0.95]))
    for s, sg, _ in SISI:
        sh, el, wr = K['lenganAtas' + s][0], K['lenganBawah' + s][0], K['tangan' + s][0]; d = _n(el - sh); d2 = _n(wr - el)
        base = np.array([0.0, sg * 0.045, 1.440 if not wanita else 1.425])
        parts.append(_anggota([base, (base + sh) / 2 + np.array([0, 0, 0.004]), sh], [0.040, 0.046, 0.052 * q]))                   # trapezius to the shoulder
        parts.append(_anggota([sh - d * 0.03, sh + d * 0.02, sh + d * 0.07, sh + d * 0.15, sh + d * 0.24, el], np.array([0.044, 0.058, 0.057, 0.049, 0.043, 0.041]) * q))
        parts.append(_anggota([el - d2 * 0.01, el + d2 * 0.05, el + d2 * 0.12, el + d2 * 0.20, wr + d2 * 0.02], np.array([0.040, 0.043, 0.038, 0.031, 0.027]) * q, pipih=[1, 1, 1, 0.9, 0.78]))
        hp, kn, an = K['paha' + s][0], K['betis' + s][0], K['kaki' + s][0]; t = _n(kn - hp); u = _n(an - kn); bk = np.array([-0.012, 0, 0])
        parts.append(_anggota([hp + np.array([0, 0, 0.03]), hp + t * 0.08, hp + t * 0.20, hp + t * 0.33, kn], np.array([0.088, 0.088, 0.076, 0.062, 0.055]) * (0.5 + 0.5 * q) * (1.06 if wanita else 1.0)))
        parts.append(_anggota([kn - u * 0.01, kn + u * 0.06, kn + u * 0.13 + bk, kn + u * 0.22 + bk * 0.7, kn + u * 0.32, an + u * 0.02],
                              np.array([0.053, 0.053, 0.056, 0.049, 0.038, 0.036]) * (0.4 + 0.6 * q)))
    V = []; F = []; n = 0
    for v, f in parts:
        V.append(v); F += [tuple(i + n for i in x) for x in f]; n += len(v)
    sc = bpy.context.scene
    ob = bpy.data.objects.new('crowd_badan_tmp', _mesh('crowd_badan_tmp', np.concatenate(V), F)); sc.collection.objects.link(ob)
    md = ob.modifiers.new('r', 'REMESH'); md.mode = 'VOXEL'; md.voxel_size = voxel; md.adaptivity = 0.0
    dg = bpy.context.evaluated_depsgraph_get(); dg.update(); me = ob.evaluated_get(dg).to_mesh()
    v = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3).astype(float)
    f = [tuple(p.vertices) for p in me.polygons]
    ob.evaluated_get(dg).to_mesh_clear(); d = ob.data; bpy.data.objects.remove(ob); bpy.data.meshes.remove(d)
    E = _rusuk(f); v = _tetangga_rata(len(v), E, v, 4 if voxel < 0.02 else 1, 0.5)
    # weights: nearest normalised capsule, then smoothed along the surface
    seg = {'panggul': ((0, 0, 0.84), (0, 0, 0.99), 0.17), 'dada': ((0, 0, 1.10), (0, 0, 1.42), 0.17), 'kepala': ((0.0, 0, 1.515), (0.015, 0, 1.62), 0.055)}
    for s in 'RL':
        for nm, ln, r in (('lenganAtas', B['ua'], 0.052), ('lenganBawah', B['fa'], 0.036), ('paha', L1, 0.085), ('betis', L2, 0.05)):
            o, _, dd = K[nm + s]; o0 = o + dd * (0.03 if nm == 'lenganAtas' else 0.05 if nm == 'paha' else 0.0); seg[nm + s] = (o0, o + dd * ln, r)
    D = np.full((len(v), len(TULANG)), 9.0)
    for i, k in enumerate(TULANG):
        if k in seg:
            p0, p1, r = (np.asarray(x, float) for x in seg[k]); e = p1 - p0; tt = np.clip((v - p0) @ e / (e @ e), 0, 1)
            D[:, i] = np.linalg.norm(v - p0 - tt[:, None] * e, axis=1) / r
    W = np.zeros_like(D); W[np.arange(len(v)), D.argmin(1)] = 1.0
    W = _tetangga_rata(len(v), E, W, max(3, int(round(14 * (0.016 / voxel) ** 2))), 0.6); W /= W.sum(1, keepdims=True)
    _BADAN[wanita, voxel] = dict(V=v, F=f, W=W, E=E)
    return _BADAN[wanita, voxel]


def _bobot_satu(n, k):
    W = np.zeros((n, len(TULANG))); W[:, TULANG.index(k)] = 1.0
    return W


# ---------------------------------------------------------------- hands and feet (visible geometry and colliders)

def tangan(wanita, s, halus=True):
    """Simple hand with fingers at the rest position: palm, separate thumb, index finger slightly apart, the other fingers
    together and slightly bent. Returns (V, F) in rest coordinates (carried by the 'tangan' [hand] bone)."""
    B = BODY[wanita]; o, _, d = _kerangka(param_rehat(wanita), B)['tangan' + s]; sg = -1 if s == 'R' else 1
    e1 = d; e2 = _tegak(_jempol(d), d); e3 = _n(np.cross(e1, e2)) * 1.0
    if e3 @ np.array([0, -sg, -1.0]) < 0: e3 = -e3                          # palm normal: inwards/downwards
    k = 0.92 if wanita else 1.0
    P = lambda a, b, c: o + k * (a * e1 + b * e2 + c * e3)
    V, F, n = [], [], 0

    def add(v, f):
        nonlocal n
        V.append(v); F.extend(tuple(int(i) + n for i in x) for x in f); n += len(v)
    M = 10 if halus else 6; a = np.linspace(0, 2 * math.pi, M, endpoint=False)
    sec = [(-0.012, 0.0, 0.026, 0.021), (0.015, 0.001, 0.030, 0.020), (0.045, 0.004, 0.038, 0.018), (0.075, 0.003, 0.042, 0.016), (0.097, 0.0, 0.040, 0.013), (0.104, 0.0, 0.030, 0.008)]
    if not halus:
        sec = [sec[0], sec[2], sec[4], (0.150, -0.002, 0.030, 0.012), (0.178, -0.004, 0.018, 0.007)]
    rings = []
    for x, yc, w, t in sec:
        sq = lambda v: np.sign(v) * np.abs(v) ** 0.75
        z = 0.0 if x < 0.12 else 0.016 + (x - 0.15) * 0.5
        rings.append(np.array([P(x, yc + w * sq(c), z + t * sq(q)) for c, q in zip(np.cos(a), np.sin(a))]))
    v, f = _loft(rings)
    if np.linalg.det(np.stack([e2, e3, e1])) < 0: f = [tuple(reversed(x)) for x in f]
    add(v, f)

    def jari(p0, dirs, L, r, m=6):
        pts = [np.array(p0)]; d0 = 0.0
        for q, ln in zip(dirs, L):
            pts.append(pts[-1] + ln * np.array([math.cos(q[0]) * math.cos(q[1]), math.sin(q[1]), math.sin(q[0])]))
        pts.append(pts[-1] + (pts[-1] - pts[-2]) / np.linalg.norm(pts[-1] - pts[-2]) * r * 0.55)
        w = np.array([P(*p) for p in pts]); rr = [r * 1.03, r, r * 0.93, r * 0.85, r * 0.45][:len(w)]
        add(*_anggota(w, np.array(rr) * k, M=m))
    if halus:
        D = math.radians
        for y, L, r, c, sp in ((0.030, 0.071, 0.0088, 12, 5), (0.0105, 0.079, 0.0090, 19, 0.5), (-0.0085, 0.074, 0.0086, 22, -1.0), (-0.0265, 0.058, 0.0076, 25, -4)):
            jari((0.092, y, 0.001), [(D(c * .7), D(sp)), (D(c * 1.6), D(sp)), (D(c * 2.3), D(sp))], (L * .45, L * .30, L * .25), r)
        jari((0.022, 0.024, 0.006), [(D(14), D(44)), (D(22), D(30)), (D(26), D(18))], (0.034, 0.028, 0.022), 0.0105)
    else:
        jari((0.022, 0.024, 0.006), [(0.25, 0.75), (0.4, 0.5)], (0.036, 0.042), 0.011, m=4)
    return np.concatenate(V), F


def telapak(wanita, s, halus=True, sandal=False):
    """Rest foot relative to the frame of bone 'kaki' [foot] (origin = ankle). Returns a list of (V, F, material, segment):
    segment 1 = toes (follow the toe angle), 0 = sole."""
    M = 10 if halus else 6; k = 0.93 if wanita else 1.0
    sec = [(-0.012, 0.020, 0.030, 0.016), (0.000, 0.052, 0.052, 0.004), (0.030, 0.064, 0.078, 0.0), (0.070, 0.066, 0.088, 0.0), (0.110, 0.076, 0.066, 0.0),
           (0.155, 0.092, 0.046, 0.0), (0.185, 0.095, 0.036, 0.0), (0.215, 0.090, 0.027, 0.001), (0.240, 0.072, 0.021, 0.002), (0.254, 0.040, 0.013, 0.004)]
    if not halus:
        sec = [sec[i] for i in (0, 2, 4, 6, 9)]
    a = np.linspace(0, 2 * math.pi, M, endpoint=False); sg = -1 if s == 'R' else 1; rings = []
    for x, w, h, z0 in sec:
        yc = -sg * 0.010 * max(0.0, (x - 0.12) / 0.13)                       # big-toe side reaches further forward
        c, q = np.cos(a), np.sin(a); zz = np.where(q > 0, z0 + h * (0.42 + 0.58 * np.abs(q) ** 0.9), z0 + h * 0.42 * (1 - np.abs(q) ** 0.45))
        rings.append(np.stack([np.full(M, x), yc + 0.5 * w * c, zz], -1) * k)
    v, f = _loft(rings); f = [tuple(reversed(x)) for x in f] if _isi(v, f) < 0 else f
    out = [(v, f, 'kulit')]
    if sandal:
        n = 14 if halus else 8; t = np.linspace(0, 2 * math.pi, n, endpoint=False)
        cx, lx = 0.122, 0.140; wy = lambda x: 0.040 + 0.013 * _ss((x - 0.02) / 0.15) - 0.018 * _ss((x - 0.21) / 0.05)
        ol = [(cx + lx * math.cos(q) * 1.0, (1 if math.sin(q) >= 0 else -1) * wy(cx + lx * math.cos(q)) * abs(math.sin(q)) ** 0.6) for q in t]
        rr = [np.array([(x, y, z) for x, y in ol]) * k for z in (-0.013, 0.002)]
        v, f = _loft(rr); f = [tuple(reversed(x)) for x in f] if _isi(v, f) < 0 else f; out.append((v, f, 'sandal'))
        if halus:                                                          # straps: bands over the instep and behind the heel
            for xs, zc, hw in (((0.150, 0.165), 0.047, 0.052), ((0.055, 0.045), 0.088, 0.040)):
                q = np.linspace(0, math.pi, 9); r0 = np.array([(xs[0] + 0.012, hw * math.cos(b), 0.002 + (zc) * math.sin(b) ** 0.8) for b in q]); r1 = r0 + np.array([xs[1] - xs[0] - 0.018, 0, 0.003])
                v = np.concatenate([r0, r1]) * k; f = [(i, i + 9, i + 10, i + 1) for i in range(8)]; out.append((v, f, 'sandal'))
    off = np.array([HEEL_ANK[0], 0, HEEL_ANK[1]])
    return [(v - off, f, m) for v, f, m in out]


def _isi(V, F):
    """Signed volume (for the normal direction)."""
    s = 0.0
    for f in F:
        for i in range(1, len(f) - 1):
            s += float(np.dot(V[f[0]], np.cross(V[f[i]], V[f[i + 1]])))
    return s / 6


def pose_telapak(v, par, s, K):
    """Foot in a pose: the toe segment bends at the ball (the stance foot rises onto its toes, which stay flat)."""
    o, R, _ = K['kaki' + s]; sg = -1 if s == 'R' else 1; bx = BALL - HEEL_ANK[0]; w = np.clip((v[:, 0] - bx + 0.012) / 0.024, 0, 1)[:, None]
    A = v @ R.T; pb = np.array([bx, 0, -HEEL_ANK[1] + 0.006]); Rt = _rz(sg * math.radians(7)) @ _ry(-par['ft'][s])
    return o + (1 - w) * A + w * (R @ pb + (v - pb) @ Rt.T)


# ---------------------------------------------------------------- pose timeline

def garis_waktu(wanita, gaya, dress):
    """[(pose parameters)] per simulation frame + list of samples: {'panjang': (f0, period)}, {'diam0': f}."""
    if gaya.get('duduk'):                    # one standing pose only
        D = param_duduk(wanita, gaya); return [D] * 70, {k: 69 for k in DIAM}
    D = {k: param_diam(k, wanita, gaya) for k in DIAM}; P = []
    mulai = param_rentang(wanita, math.radians(6)) if dress == 'T' else D['diam0']
    if dress == 'T':
        P += [mulai] * 8 + [campur(mulai, D['diam0'], _ss((i + 1) / 30)) for i in range(30)] + [D['diam0']] * 8
    else:
        P += [mulai] * 26
    mark = {}
    prev = D['diam0']
    for gn in GAITS:
        g = GAIT[gn]; T = 2 * g['step'] / g['v'] * FPS; n = int(math.ceil(3.0 * T)) + 2; f0 = len(P); nb = 10
        for i in range(n):
            q = param_jalan(gn, (i / T) % 1.0, wanita, gaya); P.append(campur(prev, q, _ss((i + 1) / nb)))
        mark[gn] = (f0 + T, T); prev = P[-1]              # phase 0 exactly at the start of the 2nd cycle
    for k in DIAM:
        P += [campur(prev, D[k], _ss((i + 1) / 14)) for i in range(14)] + [D[k]] * 22
        mark[k] = len(P) - 1; prev = D[k]
    return P, mark


# ---------------------------------------------------------------- cloth patterns

def _uvF(F, uv):
    return [[tuple(map(float, uv[i])) for i in f] for f in F]


def pola_T(B, panjang=0.12, dada=0.27, kelim=0.40, lengan=0.52, lebar_l=0.17, ujung_l=0.13, leher=0.078, buka=False, h=0.027, bahu=0.006,
           dalam=0.17, celah=0.05, z_leher=None, pin='leher'):
    """T cut: front and back panels welded at the sides, under the arms and at the shoulders. panjang: hem height above the ground;
    dada/kelim [chest/hem]: half panel width; lengan: sleeve reach from the side of the body; lebar_l/ujung_l: armhole height at root/end.
    Large lebar_l + large dada = robe/aba (sleeve = cloth width). buka: front panel split open (robe)."""
    zt = z_leher or (B['sh'][1] + 0.080); H = zt - panjang; nr = int(round(H / h)); ns = max(3, int(round(lebar_l / h)))
    nb = max(4, int(round(0.5 * (dada + kelim) / h))); nl = max(0, int(round(lengan / h)))
    jn = max(2, int(round(leher / (dada / nb))))
    VI, VR, UV, idx = [], [], [], {}

    def add(key, init, rest, uv):
        if key not in idx:
            idx[key] = len(VI); VI.append(init); VR.append(rest); UV.append(uv)
        return idx[key]
    zrow = lambda i: H * i / nr
    wrow = lambda i: dada + (kelim - dada) * max(0.0, (i - ns) / max(nr - ns, 1)) ** 0.9

    def titik(side, i, j):
        """side +1 front / -1 back; i row from the shoulder; j column (|j| <= nb body, > nb sleeve)."""
        s = zrow(i); aj = abs(j); sg = 1 if j >= 0 else -1
        if aj <= nb:
            c = aj / nb; w = wrow(i); y = c * w; ztop = -bahu * c
            on_side = aj == nb and i >= ns
            shoulder = i == 0 and aj > jn
            q = min(1.0, s / 0.11); top = math.sqrt(max(1 - (1 - q) ** 2, 0.0)); lub = c * nb / max(jn, 1)
            d = dalam * math.sqrt(max(1 - c * c, 0.0)) * top
            if 0 < i < ns: d = max(d, c * c * 0.42 * lebar_l * math.sin(math.pi * i / ns) ** 0.7)
            if i == 0 and not shoulder: d = (0.46 if side > 0 else 0.36) * dalam * math.sqrt(max(1 - (lub * 0.97) ** 2, 0.0))
            key = ('b', 0 if (on_side or shoulder) else side, i, j)
            dep = 0.0 if (on_side or shoulder) else side * d
            z_init = zt - s + ztop
            if i == 0 and not shoulder: z_init -= 0.004 if side < 0 else 0.03 * (1 - c * nb / max(jn, 1))
            if key[1] > 0 and buka and j == 0:
                return None
            yy = sg * y
            if buka and side > 0:
                yy = sg * (celah * 0.5 + (w - celah * 0.5) * c)
            return key, (dep, yy, z_init), (dep, yy, zt - s + ztop), (sg * y + (10 if side < 0 else 0), panjang + H - s)
        k = aj - nb; t = k / nl; y = dada + lengan * t; lw = lebar_l + (ujung_l - lebar_l) * t; ss = lw * i / ns
        ztop = -bahu * (1 - t * 0.3)
        seam = i == 0 or i == ns; key = ('b', 0 if seam else side, i, j)
        d = 0.0 if seam else side * 0.42 * lw * math.sin(math.pi * i / ns) ** 0.7
        return key, (d, sg * y, zt + ztop - ss), (d, sg * y, zt + ztop - ss), (sg * y + (10 if side < 0 else 0), panjang + H - ss)
    F = []
    for side in (1, -1):
        for i in range(nr):
            J = nb + (nl if i < ns else 0)
            for j in range(-J, J):
                if buka and side > 0 and (j == 0 or j == -1):
                    pass
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if buka and side > 0 and 0 in (j, j + 1):
                    # front opening: the middle column is doubled (right and left edges separate)
                    r = []
                    for a, b in q:
                        if b == 0:
                            s = zrow(a); sgn = 1 if j == 0 else -1; q0 = min(1.0, s / 0.11); top = math.sqrt(max(1 - (1 - q0) ** 2, 0.0))
                            d = dalam * max(top, 0.40); z = zt - s - (0.03 if a == 0 else 0.0)
                            r.append(add(('t', sgn, a), (d, sgn * celah * 0.5, z), (d, sgn * celah * 0.5, zt - s), (sgn * celah * 0.5, panjang + H - s)))
                        else:
                            r.append(add(*titik(side, a, b)))
                else:
                    r = [add(*titik(side, a, b)) for a, b in q]
                F.append(tuple(r) if side > 0 else tuple(reversed(r)))
    VI = np.array(VI)
    # rest shape: a tube (not flat folded panels, so that the seams do not pull front and back into one). Horizontal
    # arc length = panel width, vertical = panel length; at the shoulders the cloth rounds over from front to back.
    R = np.zeros((len(VI), 3))
    for k_, v_ in idx.items():
        if k_[0] == 't':
            side, i, c, j = 1, k_[2], 0.0, 0
        else:
            _, sd, i, j = k_; side = sd; c = abs(j) / nb
        s_ = zrow(i); sg = 1 if j >= 0 else -1
        if abs(j) <= nb:
            w_ = wrow(i); Rr = 2 * w_ / math.pi; y = Rr * math.sin(min(c, 1.0) * math.pi / 2); x = Rr * math.cos(min(c, 1.0) * math.pi / 2)
            rt = 0.11; a_ = min(s_ / rt, math.pi / 2); x = min(x, rt * math.sin(a_) if s_ < rt * math.pi / 2 else max(rt, x * _ss((s_ - 0.1) / 0.35)))
            z = zt - (rt * (1 - math.cos(a_)) + max(0.0, s_ - rt * math.pi / 2))
            if 0 < i < ns: x = max(x, c ** 3 * lebar_l / math.pi * math.sin(math.pi * i / ns))
            if i >= ns and c >= 1: x = 0.0
            if k_[0] == 't': y = k_[1] * celah * 0.5; sg = 1
            elif buka and side > 0: y = celah * 0.5 + y * (1 - celah * 0.5 / max(Rr, 0.1))
            R[v_] = (side * x if side else 0.0, sg * y, z)
        else:
            t_ = (abs(j) - nb) / nl; lw = lebar_l + (ujung_l - lebar_l) * t_; r_ = lw / math.pi; a_ = math.pi * i / ns; y0_ = 2 * dada / math.pi
            R[v_] = (side * r_ * math.sin(a_), sg * (y0_ + lengan * t_), zt - r_ * (1 - math.cos(a_)))
    pins, pw = [], []
    for (kd, sd, i, j), k in ((k if len(k) == 4 else ('t', 1, k[2], 0), v) for k, v in idx.items()):
        if i == 0 and abs(j) <= jn + (1 if pin == 'leher' else 5):
            pins.append(k); pw.append(1.0)
        elif i == 1 and abs(j) <= jn + 1:
            pins.append(k); pw.append(0.5)
    lg = np.zeros(len(VI), int)
    if lengan > 0.3:
        for k_, v_ in idx.items():
            if k_[0] == 'b' and abs(k_[3]) > nb: lg[v_] = 1 if k_[3] > 0 else -1
    return dict(init=VI, rest=R, F=F, uv=np.array(UV), pin=np.array(pins, int), pin_w=np.array(pw), lengan=lg)


def pola_lonceng(B, atas=0.022, s_dpn=0.70, s_blk=0.80, s_smp=0.74, penuh=0.30, muka=(0.092, 0.066), muka_dz=-0.010, terbuka=False, h=0.026,
                 longgar=0.012, dagu=0.0, bahu_y=0.30, bahu_x=0.20, celah=0.05, tudung=0.0, putar=0.0):
    """Veil / hooded robe as a bell centred on the crown: distance s along the cloth, rest circumference 2 pi rho(s), where
    rho follows the roundness of the head and then widens with slope 'penuh'. Face opening = oval (half height, half width) clamped
    to the head. terbuka: front opening from the chin down (ghutra, burnus, head abaya). s_*: cloth length from crown to hem."""
    hc, hr = np.array(B['head'][0]), np.array(B['head'][1]); top = hc + np.array([-0.012, 0, hr[2] + atas]); S = max(s_dpn, s_blk, s_smp)
    n = int(round(S / h)); r_kep = hr[1] + longgar + 0.004
    s_kep = 0.155                                               # arc length crown -> side of the head
    sh = lambda ph: s_blk + (s_dpn - s_blk) * 0.5 * (1 + np.cos(ph)) + (s_smp - 0.5 * (s_dpn + s_blk)) * np.sin(ph) ** 2
    rho = lambda s: np.where(s < s_kep, r_kep * 1.18 * np.sin(np.minimum(s / s_kep, 1) * math.pi / 2), r_kep * 1.18 + penuh * (s - s_kep))
    # initial profile (outside the body): half widths in Y and X at length s
    zz = [0.0]; ss = np.linspace(0, S, 200); wy = np.zeros(200); wx = np.zeros(200); z = np.zeros(200)
    sh_drop = (top[2] - (B['sh'][1] + 0.065))                   # drop from the crown to the shoulders
    for i, s in enumerate(ss):
        if s < s_kep:
            a = s / s_kep * math.pi / 2; wy[i] = (hr[1] + longgar) * math.sin(a); wx[i] = (hr[0] + longgar + tudung) * math.sin(a); z[i] = -(hr[2] * 0.9 + atas) * (1 - math.cos(a))
        else:
            q = s - s_kep; z0 = -(hr[2] * 0.9 + atas); d1 = max(sh_drop + z0 + 0.0, 0.0) if False else sh_drop + z0
            if q < 0.12:                                       # neck: drops almost vertically
                f = q / 0.12; wy[i] = hr[1] + longgar + 0.012 * f; wx[i] = hr[0] + longgar + tudung + 0.004 * f; z[i] = z0 - 0.118 * f
            else:
                L = 0.24; f = min(1.0, (q - 0.12) / L); e = _ss(f)
                wy[i] = hr[1] + longgar + 0.012 + (bahu_y - hr[1] - longgar - 0.012) * e + max(0, q - 0.12 - L) * 0.16
                wx[i] = hr[0] + longgar + tudung + 0.004 + (bahu_x - hr[0] - longgar - 0.004 - tudung) * e + max(0, q - 0.12 - L) * 0.16
                dz = math.sqrt(max(L * L - (bahu_y - 0.10) ** 2, 0.0025)); z[i] = z0 - 0.118 - dz * f - max(0, q - 0.12 - L) * 0.985
    VI, VR, UV = [top.copy()], [np.zeros(3)], [(0.0, 0.0)]
    # rest shape: surface of revolution with radius rho(s), height from ds^2 - drho^2
    rr = rho(ss); hh = np.concatenate([[0], np.cumsum(np.sqrt(np.maximum(np.diff(ss) ** 2 - np.diff(rr) ** 2, 1e-10)))])
    fz, fy = muka; zf = hc[2] + muka_dz
    s_of_z = lambda zq: float(np.interp(top[2] - zq, -z, ss))
    s0, s1 = s_of_z(zf + fz), s_of_z(zf - fz) + dagu
    rings, pins, pw = [], [], []
    rng = np.random.default_rng(int(S * 1e4) + int(penuh * 1e4)); ph0 = rng.uniform(0, 6.28, 4)

    def lubang(s):                                             # half angle of the face opening at s
        if s <= s0 or (s >= s1 and not terbuka): return 0.0
        if s >= s1: return math.asin(min(0.9, celah * 0.5 / max(float(np.interp(s, ss, wx)), 0.05)))
        t = (s - s0) / (s1 - s0) * 2 - 1; y = fy * math.sqrt(max(1 - t * t, 0.0))
        if terbuka and t > 0: y = max(y, celah * 0.5)
        return math.asin(min(0.95, y / max(float(np.interp(s, ss, wy)), 0.05)))
    for k in range(1, n + 1):
        s = S * k / n; r = float(np.interp(s, ss, rr)); a0 = lubang(s); tutup = a0 <= 0.0
        m = max(6, int(round(2 * math.pi * r * (1 - a0 / math.pi) / h)))
        ph = (np.arange(m) + 0.5 * (k % 2)) * 2 * math.pi / m if tutup else a0 + (2 * math.pi - 2 * a0) * np.arange(m + 1) / m
        ids = []
        for j, p in enumerate(ph):
            sp = s if s < 0.33 else 0.33 + (s - 0.33) * (float(sh(p)) - 0.33) / (S - 0.33)      # slanted hem
            a, b = float(np.interp(sp, ss, wx)), float(np.interp(sp, ss, wy)); zc = float(np.interp(sp, ss, z)); rs = float(np.interp(sp, ss, rr)); hs = float(np.interp(sp, ss, hh))
            lip = 1 + (0.045 * _ss((sp - 0.40) / 0.3)) * (math.sin(7 * p + ph0[0]) + 0.7 * math.sin(11 * p + ph0[1]) + 0.5 * math.sin(4 * p + ph0[2]))
            ids.append(len(VI)); VI.append(top + np.array([a * math.cos(p) * lip, b * math.sin(p) * lip, zc]))
            VR.append(np.array([rs * math.cos(p), rs * math.sin(p), -hs])); UV.append((p * max(rs, 0.05), -sp))
            if (not tutup and j in (0, m) and s < s1 + 0.02) or s < 0.09: pins.append(ids[-1]); pw.append(1.0)
            elif not tutup and j in (1, m - 1) and s < s1: pins.append(ids[-1]); pw.append(0.35)
        rings.append((tutup, ph, ids))
    F = [(0, rings[0][2][j], rings[0][2][(j + 1) % len(rings[0][2])]) for j in range(len(rings[0][2]))]
    for (c0, p0, i0), (c1, p1, i1) in zip(rings[:-1], rings[1:]):
        A = list(p0) + ([p0[0] + 2 * math.pi] if c0 else []); a_i = i0 + ([i0[0]] if c0 else []); Bb = list(p1) + ([p1[0] + 2 * math.pi] if c1 else []); b_i = i1 + ([i1[0]] if c1 else [])
        i = j = 0
        while i < len(A) - 1 or j < len(Bb) - 1:
            if j >= len(Bb) - 1 or (i < len(A) - 1 and A[i + 1] + A[i] < Bb[j + 1] + Bb[j]):
                F.append((a_i[i], b_i[j], a_i[i + 1])); i += 1
            else:
                F.append((a_i[i], b_i[j], b_i[j + 1])); j += 1
    pins.insert(0, 0); pw.insert(0, 1.0)
    return dict(init=np.array(VI), rest=np.array(VR), F=[f for f in F if len(set(f)) == 3], uv=np.array(UV), pin=np.array(pins, int), pin_w=np.array(pw))


def _selimut(V, zs, longgar, dua=None):
    """Polar radii of the convex envelope of points V per level zs (72 directions) about the centre (cx, cy) of each level."""
    th = np.linspace(0, 2 * math.pi, 72, endpoint=False); C = np.stack([np.cos(th), np.sin(th)], 1); out, cen = [], []
    for z in zs:
        m = np.abs(V[:, 2] - z) < 0.02
        p = V[m][:, :2]; c = 0.5 * (p.max(0) + p.min(0)); hsup = ((p - c) @ C.T).max(0) + longgar
        cd = np.cos(th[:, None] - th[None, :]); r = np.where(cd > 0.2, hsup[None, :] / np.where(cd > 0.2, cd, 1), np.inf).min(1)
        out.append(r); cen.append(c)
    return th, np.array(out), np.array(cen)


def pola_lilit(V, z_atas, z_bawah, keliling=1.12, tumpang=0.7, mulai=-0.6, longgar=0.016, kelim=1.25, h=0.026, miring=None, gulung=0.014, pin_h=0.03,
               a3=True, pin_w=1.0, pin_f=None):
    """Rectangular cloth wrapped around body V (initial-pose vertices, m): izar, rida', burd. Top edge z_atas(phi), bottom z_bawah(phi);
    mulai: angle of the starting edge; tumpang: overlap angle (rad), the last layer outside. keliling: girth slack at the top; kelim: at the bottom."""
    zs = np.arange(max(0.10, float(np.min(z_bawah(np.linspace(0, 6.28, 40)))) - 0.03), float(np.max(z_atas(np.linspace(0, 6.28, 40)))) + 0.03, 0.02)
    th, R, C = _selimut(V, zs, longgar)
    if a3:                                                      # cloth taut between levels: the envelope is not concave along z
        for s in (16, 8, 4, 2, 1, 2, 4, 8):
            if 2 * s < len(zs): R[s:-s] = np.maximum(R[s:-s], 0.5 * (R[:-2 * s] + R[2 * s:]))
    for i in range(len(zs) - 2, -1, -1): R[i] = np.maximum(R[i], R[i + 1] - 0.10 * 0.02)      # hangs straight down
    ker = np.ones(3) / 3; C = np.stack([np.convolve(np.pad(C[:, k], 1, mode='edge'), ker, 'valid') for k in (0, 1)], 1)
    tot = 2 * math.pi + tumpang; Lm = float(R.mean() * tot); nc = int(round(Lm * 0.5 * (keliling + kelim) / h)); u = np.linspace(0, 1, nc + 1); phi = mulai + u * tot
    Hm = float(np.mean(z_atas(phi) - z_bawah(phi))); nr = int(round(Hm / h)); VI, VR, UV = [], [], []
    rng = np.random.default_rng(int(1000 * (tumpang + 3 + mulai))); p0 = rng.uniform(0, 6.28, 3)
    for i in range(nr + 1):
        t = i / nr
        for j, p in enumerate(phi):
            za, zb = float(z_atas(p)), float(z_bawah(p)); z = za + (zb - za) * t; k = int(np.clip(round((z - zs[0]) / 0.02), 0, len(zs) - 1))
            r = float(np.interp(p % (2 * math.pi), np.append(th, 2 * math.pi), np.append(R[k], R[k][0]))) + gulung * u[j] * (tot / (2 * math.pi))
            w = 1 + 0.03 * t * (math.sin(6 * p + p0[0]) + 0.6 * math.sin(10 * p + p0[1])); q = keliling + (kelim - keliling) * t
            VI.append((C[k][0] + r * w * math.cos(p), C[k][1] + r * w * math.sin(p), z)); VR.append((C[k][0] + r * q * math.cos(p), C[k][1] + r * q * math.sin(p), z))
            UV.append((u[j] * Lm, z))
    N = nc + 1; F = [(i * N + j, (i + 1) * N + j, (i + 1) * N + j + 1, i * N + j + 1) for i in range(nr) for j in range(nc)]
    npr = max(1, int(round(pin_h / h))); pins = [i * N + j for i in range(npr) for j in range(N)]
    pwt = np.array([pin_w if pin_f is None else pin_f(float(phi[k % N])) for k in pins]); pins = np.array(pins, int)[pwt > 0]; pwt = pwt[pwt > 0]
    luar = np.tile(0.012 * np.clip((u * tot - 2 * math.pi) / 0.35 + 1, 0, 1), nr + 1)          # overlap: the outer layer is further from the body
    return dict(init=np.array(VI), rest=np.array(VR), F=F, uv=np.array(UV), pin=pins, pin_w=pwt.astype(float), luar=luar)


def pola_selempang(V, sisi=1, y0=0.02, y1=0.17, dpn=0.36, blk=0.44, h=0.024, longgar=0.022, penuh=1.8):
    """End of the rida' thrown over the shoulder (sisi [side] +1 = left): a sheet hanging on chest and back, folded lengthwise."""
    ny = int(round((y1 - y0) * penuh / h)); VI, VR, UV = [], [], []; col = []
    for j in range(ny + 1):
        y = sisi * (y0 + (y1 - y0) * j / ny); m = np.abs(V[:, 1] - y) < 0.022; p = V[m & (V[:, 2] > 0.95)]
        # outer body profile in this plane: front (max x per z), top, back
        zs = np.arange(0.96, p[:, 2].max() + 0.001, 0.03); f = []; b = []
        for z in zs:
            q = p[np.abs(p[:, 2] - z) < 0.035]
            f.append((q[:, 0].max() + longgar, z)); b.append((q[:, 0].min() - longgar, z))
        f = np.array(f); b = np.array(b)
        for a in (f, b): pass
        fx = np.maximum.accumulate(f[::-1, 0])[::-1]; bx = np.minimum.accumulate(b[::-1, 0])[::-1]
        pt = p[:, 2].max() + longgar; path = np.concatenate([np.stack([fx, f[:, 1]], 1), [[0.5 * (fx[-1] + bx[-1]), pt + 0.004]], np.stack([bx, b[:, 1]], 1)[::-1]])
        d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]); ip = len(fx); col.append((y, path, d, d[ip]))
    n0, n1 = int(round(dpn / h)), int(round(blk / h))
    for i in range(-n0, n1 + 1):
        for j, (y, path, d, dp) in enumerate(col):
            t = dp + i * h; x = float(np.interp(t, d, path[:, 0])); z = float(np.interp(t, d, path[:, 1]))
            if t < 0: z += t
            if t > d[-1]: z -= t - d[-1]
            w = 0.010 * math.sin(j * 1.9) * min(1.0, abs(i) / 6)
            VI.append((x + (w if i < 0 else -w), y, z)); VR.append((j * h, i * h, 0.0)); UV.append((j * h + 3.0, i * h))
    N = ny + 1; F = [(a * N + j, a * N + j + 1, (a + 1) * N + j + 1, (a + 1) * N + j) for a in range(n0 + n1) for j in range(ny)]
    if sisi < 0: F = [tuple(reversed(f)) for f in F]
    pins = [(n0 + k) * N + j for k in (-1, 0, 1) for j in range(N)]
    return dict(init=np.array(VI), rest=np.array(VR), F=F, uv=np.array(UV), pin=np.array(pins, int), pin_w=np.full(len(pins), 1.0))


# ---------------------------------------------------------------- simulation (small-step XPBD, numpy)
# Why not the Cloth modifier: its collisions have no CCD, so a stepping leg passes through the gamis at any reasonable time step.
# Here the body = tapered capsules + elliptical slices + head ellipsoid (distance formulas), so cloth points are always pushed out.

SUB = 14                        # substeps per frame
KAIN = {  # lentur: compliance of opposite point pairs (dimensionless, large = limp); geser [shear]: diagonals; mu: friction with the body
    'katun': dict(lentur=160.0, geser=5.0, mu=0.55), 'wol': dict(lentur=40.0, geser=2.0, mu=0.7), 'halus': dict(lentur=500.0, geser=8.0, mu=0.35),
    'linen': dict(lentur=90.0, geser=3.0, mu=0.5)}


def _prim_rehat(wanita):
    """Capsules of the rest body: (bone0, point0, bone1, point1, r0, r1)."""
    B = BODY[wanita]; K = _kerangka(param_rehat(wanita), B); q = B['tebal']; out = []; nk = B['neck']; hc = np.array(B['head'][0])
    out.append(('dada', np.array([-0.010, 0, 1.43]), 'kepala', hc + np.array([-0.012, 0, -0.03]), nk * 1.15, nk))
    for s, sg, _ in SISI:
        sh, el, wr = K['lenganAtas' + s][0], K['lenganBawah' + s][0], K['tangan' + s][0]; d1, d2, d3 = _n(el - sh), _n(wr - el), K['tangan' + s][2]
        LA, LB, TG = 'lenganAtas' + s, 'lenganBawah' + s, 'tangan' + s
        out.append(('dada', np.array([0.0, sg * 0.045, B['sh'][1] + 0.024]), LA, sh, 0.043, 0.055 * q))
        for (k, P, d, seg) in ((LA, sh, d1, [(0.0, 0.058), (0.13, 0.051), (B['ua'], 0.043)]), (LB, el, d2, [(0.0, 0.043), (0.09, 0.043), (B['fa'], 0.030)])):
            for (a, ra), (b, rb) in zip(seg[:-1], seg[1:]): out.append((k, P + d * a, k, P + d * b, ra * q, rb * q))
        out.append((TG, wr, TG, wr + d3 * 0.085, 0.030, 0.036)); out.append((TG, wr + d3 * 0.085, TG, wr + d3 * 0.165, 0.034, 0.020))
        hp, kn, an = K['paha' + s][0], K['betis' + s][0], K['kaki' + s][0]; t, u = _n(kn - hp), _n(an - kn); f = 1.06 if wanita else 1.0; PA, BE, KA = 'paha' + s, 'betis' + s, 'kaki' + s
        out.append((PA, hp + np.array([0, 0, 0.02]), PA, hp + t * 0.20, 0.090 * f, 0.078 * f)); out.append((PA, hp + t * 0.20, BE, kn, 0.078 * f, 0.057))
        out.append((BE, kn, BE, kn + u * 0.14, 0.056, 0.058)); out.append((BE, kn + u * 0.14, BE, an, 0.058, 0.038))
        out.append((KA, an + np.array([-0.030, 0, -0.035]), KA, an + np.array([0.060, 0, -0.035]), 0.040, 0.042)); out.append((KA, an + np.array([0.060, 0, -0.035]), KA, an + np.array([0.165, 0, -0.055]), 0.042, 0.026))
    return out


class Kolider:
    """Body primitives per frame, interpolated per substep."""

    def __init__(self, wanita, Ts):
        pr = _prim_rehat(wanita); B = BODY[wanita]; mv = lambda T, k, x: T[k][0] @ (x - T[k][1]) + T[k][2]; f32 = np.float32
        self.P0 = np.array([[mv(T, a, x) for a, x, _, _, _, _ in pr] for T in Ts], f32); self.P1 = np.array([[mv(T, b, y) for _, _, b, y, _, _ in pr] for T in Ts], f32)
        self.sisi = {sg: np.array([i for i, q in enumerate(pr) if q[2] in ('lenganAtas' + s, 'lenganBawah' + s, 'tangan' + s)]) for s, sg, _ in SISI}
        self.r0 = np.array([q[4] for q in pr], f32); self.r1 = np.array([q[5] for q in pr], f32)
        tz = np.array(B['torso'], f32); self.tz = tz; self.el = []
        for k, lo, hi in (('panggul', 0.80, 1.09), ('dada', 1.02, 1.465)):
            self.el.append((np.array([T[k][0] for T in Ts], f32), np.array(Ts[0][k][1], f32), np.array([T[k][2] for T in Ts], f32), lo, hi, 0.006 if k == 'dada' else -0.004))
        c, r = B['head']; self.hr = np.array(r, f32); self.hR = np.array([T['kepala'][0] for T in Ts], f32); self.hc = np.array([mv(T, 'kepala', np.array(c)) for T in Ts], f32)

    def potong(self, m):
        """The same collider starting at frame m."""
        import copy
        k = copy.copy(self); k.P0, k.P1, k.hR, k.hc = self.P0[m:], self.P1[m:], self.hR[m:], self.hc[m:]
        k.el = [(R[m:], o0, O[m:], *q) for R, o0, O, *q in self.el]; return k

    def dekat(self, X, f, K=4, lengan=None):
        """Indices of the K nearest capsules per point at frame f."""
        p0, p1 = self.P0[f], self.P1[f]; D = p1 - p0; A = X[:, None] - p0[None]; t = np.clip((A * D).sum(-1) / (D * D).sum(-1), 0, 1); d = np.linalg.norm(A - t[..., None] * D, axis=-1) - self.r0 - t * (self.r1 - self.r0)
        if lengan is not None:
            for sg, ii in self.sisi.items():
                m = lengan == sg; q = np.full(d.shape[1], 9.0, np.float32); q[ii] = 0.0; d[m] += q
        return np.argpartition(d, K, axis=1)[:, :K]

    def dorong(self, X, Xp, f, a, b, cand, off, mu, bdn):
        """Push X out of the body at time f + a (b = time of the previous step); friction against the motion of the body surface."""
        g = min(f + 1, len(self.P0) - 1); L = lambda A, t: A[f] + (A[g] - A[f]) * t
        p0, p1 = L(self.P0, a), L(self.P1, a); q0, q1 = L(self.P0, b), L(self.P1, b); n = np.arange(len(X))
        P = p0[cand]; D = p1[cand] - P; A = X[:, None] - P; t = np.clip((A * D).sum(-1) / (D * D).sum(-1), 0, 1); V = A - t[..., None] * D; d = np.sqrt((V * V).sum(-1)) + 1e-9
        pen = self.r0[cand] + t * (self.r1 - self.r0)[cand] + off[:, None] - d; j = pen.argmax(1); pm = pen[n, j]; m = np.flatnonzero(pm > 0)
        if len(m):
            jj = j[m]; N = V[m, jj] / d[m, jj][:, None]; tt = t[m, jj][:, None]; c = cand[m, jj]; mv = (1 - tt) * (p0[c] - q0[c]) + tt * (p1[c] - q1[c])
            self._geser(X, Xp, m, N, pm[m], mv, mu)
        for R, o0, O, lo, hi, cx in self.el:                      # elliptical pelvis / chest slices
            Ra, oa = L(R, a), L(O, a); Y = (X - oa) @ Ra + o0; z = Y[:, 2]; m = np.flatnonzero((z > lo) & (z < hi + 0.02) & bdn)
            if not len(m): continue
            y = Y[m]; zz = np.clip(y[:, 2], lo, hi); ax = np.interp(zz, self.tz[:, 0], self.tz[:, 1]).astype(np.float32) + off[m]; by = np.interp(zz, self.tz[:, 0], self.tz[:, 2]).astype(np.float32) + off[m]
            u, v = (y[:, 0] - cx) / ax, y[:, 1] / by; rh = np.sqrt(u * u + v * v) + 1e-9; k = np.flatnonzero(rh < 1)
            if not len(k): continue
            da = (np.interp(zz[k] + 0.01, self.tz[:, 0], self.tz[:, 1]) - np.interp(zz[k] - 0.01, self.tz[:, 0], self.tz[:, 1])) / 0.02; db = (np.interp(zz[k] + 0.01, self.tz[:, 0], self.tz[:, 2]) - np.interp(zz[k] - 0.01, self.tz[:, 0], self.tz[:, 2])) / 0.02
            G = np.stack([u[k] / ax[k] / rh[k], v[k] / by[k] / rh[k], -(u[k] ** 2 * da / ax[k] + v[k] ** 2 * db / by[k]) / rh[k]], 1).astype(np.float32); gn = np.linalg.norm(G, axis=1); N = (G / gn[:, None]) @ Ra.T
            Rb, ob = L(R, b), L(O, b); loc = y[k] - o0; self._geser(X, Xp, m[k], N, np.minimum((1 - rh[k]) / gn, 0.03), loc @ (Ra - Rb).T + oa - ob, mu)
        hc, hR = L(self.hc, a), L(self.hR, a); Y = (X - hc) @ hR; r = self.hr + off[:, None]; e = Y / r; rh = np.sqrt((e * e).sum(1)) + 1e-9; m = np.flatnonzero(rh < 1)
        if len(m):
            G = e[m] / r[m] / rh[m, None]; gn = np.linalg.norm(G, axis=1); self._geser(X, Xp, m, (G / gn[:, None]) @ hR.T, (1 - rh[m]) / gn, np.broadcast_to(hc - L(self.hc, b), (len(m), 3)), mu)

    @staticmethod
    def _geser(X, Xp, m, N, pen, mv, mu):
        X[m] += N * pen[:, None]; d = X[m] - Xp[m] - mv; d -= N * (d * N).sum(1)[:, None]; l = np.sqrt((d * d).sum(1)) + 1e-9
        X[m] -= d * np.minimum(1.0, mu * (pen + 2e-4) / l)[:, None]


def _warna(pairs, n):
    """Constraint groups without shared points (greedy colouring)."""
    used = [0] * n; col = np.zeros(len(pairs), int)
    for i, (a, b) in enumerate(pairs):
        u = used[a] | used[b]; c = 0
        while u >> c & 1: c += 1
        used[a] |= 1 << c; used[b] |= 1 << c; col[i] = c
    return [np.flatnonzero(col == c) for c in range(col.max() + 1)]


def kendala(pola, k):
    """Distance constraints: edges (stiff), quad diagonals (shear), opposite pairs (bending)."""
    F, R = pola['F'], pola['rest']; n = len(R); E = _rusuk([tuple(f) for f in F]); C = [np.zeros(len(E))]; P = [E]; opp = {}
    dg = []
    for f in F:
        if len(f) == 4: dg += [(f[0], f[2]), (f[1], f[3])]
        m = len(f)
        for i in range(m):
            a, b = f[i], f[(i + 1) % m]; opp.setdefault((min(a, b), max(a, b)), []).append((f[(i + 2) % m], f[(i + 3) % m]) if m == 4 else (f[(i + 2) % m],) * 2)
    if dg: P.append(np.array(dg)); C.append(np.full(len(dg), k['geser']))
    bd = set()
    for (a, b), o in opp.items():
        if len(o) != 2: continue
        q0, q1 = o                                         # points across edge (a, b)
        for u in {(q0[0], q1[1]), (q0[1], q1[0])} if q0[0] != q0[1] else {(q0[0], q1[0])}:
            if u[0] != u[1]: bd.add((min(u), max(u)))
    bd = np.array(sorted(bd)); P.append(bd); C.append(np.full(len(bd), k['lentur'])); P = np.concatenate(P); C = np.concatenate(C)
    L = np.linalg.norm(R[P[:, 0]] - R[P[:, 1]], axis=1); return P, L, C


def simulasi(pola, Xin, kol, kain='katun', tebal=0.010, lapis=(), angin=None, log=None):
    """One layer of cloth over body kol + the previous layers lapis = [(F, X (nf, m, 3))]. Xin (nf, n, 3): targets of pinned points.
    tebal: distance to the body (m), per point or single. angin (nf,): relative air speed towards -X (a person walking forward). -> (nf, n, 3)."""
    from mathutils.bvhtree import BVHTree
    k = KAIN[kain]; f32 = np.float32; nf, n = Xin.shape[:2]; P, L, C = kendala(pola, k); grp = []
    pinw = np.zeros(n); pinw[pola['pin']] = pola['pin_w']; kaku = pinw > 0.99; soft = np.flatnonzero((pinw > 0) & ~kaku); w = np.where(kaku, 0.0, 1.0).astype(f32)
    for sel in (C == 0, C > 0):
        idx = np.flatnonzero(sel)
        for g in _warna(P[idx].tolist(), n):
            q = idx[g]; a, b = P[q, 0], P[q, 1]; ww = w[a] + w[b]; ok = ww > 0; a, b, q = a[ok], b[ok], q[ok]
            grp.append((a, b, L[q].astype(f32), (1.0 / (w[a] + w[b] + C[q])).astype(f32), w[a][:, None], w[b][:, None]))
    off = np.broadcast_to(np.asarray(tebal + pola.get('luar', 0.0), f32), (n,)).copy(); mu = k['mu']; dt = 1.0 / FPS / SUB; g = np.array([0, 0, -9.81 * dt * dt], f32)
    X = Xin[0].astype(f32).copy(); V = np.zeros_like(X); out = np.zeros((nf, n, 3), f32); damp = math.exp(-1.6 * dt); drag = 1.0 - math.exp(-1.3 * dt); t0 = time.time(); pk = np.flatnonzero(kaku); lengan = pola.get('lengan'); bdn = np.ones(n, bool) if lengan is None else lengan == 0
    for f in range(nf):
        h = min(f + 1, nf - 1); cand = kol.dekat(X, f, 4, lengan); plane = []
        for F, Xl in lapis:                                # nearest inner cloth plane (once per frame)
            tr = BVHTree.FromPolygons(Xl[f].tolist(), F); hit = [tr.find_nearest(p, 0.06) for p in X.tolist()]; m = np.array([i for i, q in enumerate(hit) if q[0] is not None], int)
            if len(m):
                Q = np.array([hit[i][0] for i in m], f32); fi = [hit[i][2] for i in m]; N = np.array([hit[i][1] for i in m], f32)
                cen = Xl[h][[F[i][0] for i in fi]] - Xl[f][[F[i][0] for i in fi]]; plane.append((m, Q, N, cen))
        for s in range(SUB):
            a, b = (s + 1) / SUB, s / SUB; Xp = X.copy(); D = V * dt
            if angin is not None: D[:, 0] -= drag * (D[:, 0] + angin[f] * 0.55 * dt)
            X = X + (D + g) * w[:, None]; X[pk] = Xin[f, pk] + (Xin[h, pk] - Xin[f, pk]) * a
            for ia, ib, l0, s_, wa, wb in grp:
                d = X[ia] - X[ib]; l = np.sqrt((d * d).sum(1)) + 1e-9; d *= ((l - l0) / l * s_)[:, None]; X[ia] -= wa * d; X[ib] += wb * d
            if len(soft):
                T = Xin[f, soft] + (Xin[h, soft] - Xin[f, soft]) * a; X[soft] += (T - X[soft]) * (0.12 * pinw[soft])[:, None].astype(f32)
            Xq = X[pk].copy(); kol.dorong(X, Xp, f, a, b, cand, off, mu, bdn); X[pk] = Xq
            for m, Q, N, cen in plane:
                e = ((X[m] - Q - cen * a) * N).sum(1); c = np.flatnonzero((e < 0.007) & (e > -0.05)); mc = m[c]; X[mc] += N[c] * ((0.007 - e[c]) * w[mc])[:, None]
            low = X[:, 2] < 0.008; X[low, 2] = 0.008; X[low, :2] = Xp[low, :2] + 0.4 * (X[low, :2] - Xp[low, :2])
            V = (X - Xp) / dt * damp; sp = np.sqrt((V * V).sum(1)); fast = sp > 6.0; V[fast] *= (6.0 / sp[fast])[:, None]
        out[f] = X
        if log and (f + 1) % 100 == 0: log(f'[crowd]   frame {f + 1}/{nf} {time.time() - t0:.0f} s')
    return out


def ikat(V, dari, dW):
    """Bone weights for cloth points V from the nearest body vertices (used by the pinned points)."""
    from mathutils.kdtree import KDTree
    kd = KDTree(len(dari))
    for i, p in enumerate(dari): kd.insert(p, i)
    kd.balance()
    return dW[np.array([kd.find(p)[1] for p in V])]


def putaran(X, f0, T, n=NW):
    """n poses of one closed cycle from the recording X: cross-fade cycle [f0, f0 + T] with [f0 + T, f0 + 2T]."""
    def at(f):
        i = int(math.floor(f)); i = min(i, len(X) - 2); r = min(f - i, 1.0); return X[i] * (1 - r) + X[i + 1] * r
    out = []
    for k in range(n):
        u = k / n; w = _ss(u); out.append((1 - w) * at(f0 + T + u * T) + w * at(f0 + u * T))
    return np.array(out, np.float32)


def bake(resep, log=print):
    """All layers of a recipe -> [dict(nama, P (pose, n, 3), F, uv)]. resep [recipe]: dict(wanita, gaya, dress, lapis=[(nama, buat, opsi)])."""
    w = resep['wanita']; B = BODY[w]; gaya = resep.get('gaya', {}); bd = badan(w, 0.028); par, mark = garis_waktu(w, gaya, resep.get('dress', 'T'))
    from detail import figures as FG                                   # plain head from one function only
    hv, _ = FG.kepala_kolider(w); V = np.concatenate([bd['V'], hv]); W = np.concatenate([bd['W'], _bobot_satu(len(hv), 'kepala')])
    Ts = [tulang(p, w) for p in par]; kol = Kolider(w, Ts); awal = kulit(V, W, Ts[0]); res = []; lapis = []
    wl = {s: W[:, [TULANG.index(k + s) for k in ('lenganAtas', 'lenganBawah', 'tangan')]].sum(1) for s in 'RL'}
    bagian = {'semua': awal, 'badan': awal[(wl['R'] < 0.3) & (wl['L'] < 0.3)], 'tanpaR': awal[wl['R'] < 0.3], 'tanpaL': awal[wl['L'] < 0.3]}      # body points of the initial pose
    angin = np.zeros(len(par))
    for g in GAITS if GAITS[0] in mark else (): a = int(mark[g][0] - mark[g][1]); angin[a:int(mark[g][0] + 2 * mark[g][1]) + 2] = GAIT[g]['v']
    for nm, buat, opt in resep['lapis']:
        t0 = time.time(); m0 = opt.get('mulai', 0) if resep.get('dress', 'T') == 'T' else 0; pola = buat(B, bagian, res)      # m0: frame at which the cloth is put on
        Wk = ikat(pola['init'], kulit(V, W, Ts[m0]) if m0 else awal, W); Vr = _balik(pola['init'], Wk, Ts[m0]); pin = pola['pin']; Xin = np.repeat(pola['init'][None].astype(np.float32), len(par), 0)
        for f in range(len(par)): Xin[f, pin] = kulit(Vr[pin], Wk[pin], Ts[f])
        lp = lapis if opt.get('atas', True) else (); kl = kol
        if m0: kl = kol.potong(m0); lp = [(F, Xl[m0:]) for F, Xl in lp]
        X = simulasi(pola, Xin[m0:], kl, opt.get('kain', 'katun'), opt.get('tebal', 0.010 + 0.008 * len(res)), lp, angin[m0:], log)
        if m0: X = np.concatenate([np.repeat(X[:1], m0, 0), X])
        res.append(dict(nama=nm, X=X, pola=pola)); lapis = lapis + [([tuple(f) for f in pola['F']], X)]
        log(f'[crowd]  layer {nm}: {len(Vr)} vertices, {len(par)} frames, {time.time() - t0:.0f} s')
    out = []
    for r in res:
        P = np.concatenate([putaran(r['X'], *mark[g]) for g in GAITS if g in mark] + [r['X'][mark[k] - 2:mark[k] + 1].mean(0)[None] for k in DIAM])
        out.append(dict(nama=r['nama'], P=P.astype(np.float32), F=r['pola']['F'], uv=r['pola']['uv']))
    return out


def _balik(P, W, T):
    """Rest position of points P (pose T) with weights W: inverse of the affine blend."""
    A = np.zeros((len(P), 3, 3)); t = np.zeros((len(P), 3))
    for i, k in enumerate(TULANG):
        R, o0, o1 = T[k]; A += W[:, i, None, None] * R; t += W[:, i, None] * (o1 - R @ o0)
    return np.linalg.solve(A, (P - t)[..., None])[..., 0]


def pose_list():
    """(kind, u) for pose indices 0..NP-1 (2 x NW walking, NI standing)."""
    return [(g, k / NW) for g in GAITS for k in range(NW)] + [(k, 0.0) for k in DIAM]


def param_pose(i, wanita, gaya):
    if gaya.get('duduk'): return param_duduk(wanita, gaya)
    kd, u = pose_list()[i]
    return param_jalan(kd, u, wanita, gaya) if kd in GAIT else param_diam(kd, wanita, gaya)


# ---------------------------------------------------------------- resep busana (outfit recipes: simulation); materials and headgear in detail/figures.py
# Keep 'resep busana' at the start of the header above: sidik() splits this file on it.

_za = lambda a, b=0.0, c=0.0, d=0.0: (lambda p: a + b * np.cos(p) + c * np.abs(np.sin(p)) + d * np.sin(p))      # edge height by angle (0 = front)
_LGN = lambda R='ayun', L='ayun', **k: dict(lengan=dict(R=R, L=L), **k)


def _izar(z0=0.17, **k):
    return ('izar', lambda B, V, L: pola_lilit(V['badan'], _za(1.045, -0.015), _za(z0, 0.03), **{**dict(keliling=1.03, kelim=1.22, tumpang=1.9, mulai=-1.0, longgar=0.012), **k}), dict(kain='katun'))


def _atas_bahu(p):
    """Top edge of a rida' covering both shoulders: high beside the neck and at the nape, lower on the chest."""
    return 1.475 - 0.070 * np.maximum(np.cos(p), 0) ** 2 - 0.004 * np.maximum(-np.cos(p), 0)


def _rida(z=0.86, bagian='semua', **k):
    f = lambda p: 1.0 if math.cos(p) < 0.55 else 0.25
    return ('rida', lambda B, V, L: pola_lilit(V[bagian], _atas_bahu, _za(z, 0.02, 0.0, 0.05), **{**dict(keliling=1.10, kelim=1.10, tumpang=1.1, mulai=-0.35, longgar=0.016, pin_f=f), **k}), dict(kain='katun', tebal=0.012))


def _rida_idt(z=0.90, **k):
    """Idtiba': passes under the right armpit and covers the left shoulder; its end rests on the left chest."""
    at = lambda p: 1.335 + 0.135 * np.sin(p) - 0.030 * np.maximum(np.cos(p), 0)
    f = lambda p: 1.0 if math.sin(p) > 0.35 else 0.30
    return ('rida', lambda B, V, L: pola_lilit(V['tanpaR'], at, _za(z, 0.02, 0.0, -0.03), **{**dict(keliling=1.06, kelim=1.12, tumpang=1.5, mulai=0.25, longgar=0.016, pin_f=f), **k}), dict(kain='katun', tebal=0.012))


def _gamis(kain='katun', **k): return ('gamis', lambda B, V, L: pola_T(B, **k), dict(kain=kain))
def _aba(kain='wol', **k): return ('aba', lambda B, V, L: pola_T(B, **{**dict(panjang=0.17, dada=0.50, kelim=0.52, lengan=0.16, lebar_l=0.25, ujung_l=0.23, buka=True, celah=0.10, dalam=0.2), **k}), dict(kain=kain, tebal=0.018))
def _lonceng(nama='khimar', kain='katun', tebal=0.021, **k): return (nama, lambda B, V, L: pola_lonceng(B, **k), dict(kain=kain, tebal=tebal, mulai=40))      # put on after the arms are lowered


_KH = dict(s_dpn=0.74, s_blk=0.86, s_smp=0.80, penuh=0.30)
_GW = dict(panjang=0.09, dada=0.255, kelim=0.42, lengan=0.47)
_AB = dict(panjang=0.07, dada=0.36, kelim=0.47, lengan=0.38, lebar_l=0.23, ujung_l=0.21, dalam=0.19)
RESEP = {
    'ihram':         dict(wanita=False, dress='diam', gaya=_LGN(), lapis=[_izar(), _rida()]),
    'ihram_pegang':  dict(wanita=False, dress='diam', gaya=_LGN('pegang', 'ayun', bungkuk=0.03), lapis=[_izar(0.22, mulai=0.4), _rida(0.90, tumpang=1.5, mulai=-0.9)]),
    'ihram_idt':     dict(wanita=False, dress='diam', gaya=_LGN(), lapis=[_izar(0.20), _rida_idt()]),
    'ihram_idt2':    dict(wanita=False, dress='diam', gaya=_LGN('ayun', 'pegang'), lapis=[_izar(0.14, mulai=0.2), _rida_idt(0.80, tumpang=1.0, mulai=0.6)]),
    'ihram_tongkat': dict(wanita=False, dress='diam', gaya=_LGN('tongkat', 'ayun', bungkuk=0.14, lean=0.05), lapis=[_izar(0.20, mulai=-1.4), _rida_idt(0.88)]),
    'ihram_payung':  dict(wanita=False, dress='diam', gaya=_LGN('payung', 'ayun'), lapis=[_izar(0.18), _rida_idt()]),
    'gamis':         dict(wanita=False, dress='T', gaya=_LGN(), lapis=[_gamis()]),
    'gamis_bungkus': dict(wanita=False, dress='T', gaya=_LGN('ayun', 'bungkus'), lapis=[_gamis('linen', panjang=0.20)]),
    'gamis_air':     dict(wanita=False, dress='T', gaya=_LGN('tali', 'ayun', lean=0.06, bungkuk=0.05), lapis=[_gamis('linen', panjang=0.26, lebar_l=0.20, ujung_l=0.18)]),
    'gamis_payung':  dict(wanita=False, dress='T', gaya=_LGN('payung', 'ayun'), lapis=[_gamis()]),
    'aba':           dict(wanita=False, dress='T', gaya=_LGN(), lapis=[_gamis('linen', panjang=0.15), _aba()]),
    'aba_tongkat':   dict(wanita=False, dress='T', gaya=_LGN('tongkat', 'ayun', bungkuk=0.12, lean=0.05), lapis=[_gamis('linen', panjang=0.17), _aba(panjang=0.24, dada=0.46)]),
    'burnus':        dict(wanita=False, dress='T', gaya=_LGN('ayun', 'pegang'), lapis=[_gamis('linen', panjang=0.18), _lonceng('burnus', 'wol', 0.022, s_dpn=1.42, s_blk=1.50, s_smp=1.46, penuh=0.27, muka=(0.105, 0.074), terbuka=True, celah=0.09, tudung=0.02, atas=0.05)]),
    'sarung':        dict(wanita=False, dress='T', gaya=_LGN(), lapis=[_izar(0.10, keliling=1.05, kelim=1.10), _gamis(panjang=0.74, dada=0.27, kelim=0.30, lengan=0.50)]),
    'ghutra':        dict(wanita=False, dress='T', gaya=_LGN(), lapis=[_gamis(panjang=0.07, dada=0.28), _lonceng('ghutra', 'halus', 0.014, s_dpn=0.50, s_blk=0.62, s_smp=0.56, penuh=0.36, muka=(0.105, 0.070), terbuka=True, celah=0.08)]),
    'kurta':         dict(wanita=False, dress='T', gaya=_LGN(), lapis=[_gamis(panjang=0.45, dada=0.27, kelim=0.34, lengan=0.50)]),
    'dorong':        dict(wanita=False, dress='T', gaya=_LGN('dorong', 'dorong', lean=0.07), lapis=[_gamis(panjang=0.45, dada=0.27, kelim=0.34, lengan=0.50)]),
    'duduk':         dict(wanita=False, dress='diam', gaya=_LGN('depan', 'depan', duduk=True), lapis=[_izar(0.62, kelim=1.0, tumpang=1.0, mulai=1.2), _rida(0.88, tumpang=1.0, mulai=-0.8)]),
    'w_khimar':      dict(wanita=True, dress='T', gaya=_LGN('sedekap', 'sedekap'), lapis=[_gamis('linen', **_GW), _lonceng(**_KH)]),
    'w_ayun':        dict(wanita=True, dress='T', gaya=_LGN(), lapis=[_gamis('katun', **_GW), _lonceng(**{**_KH, 's_dpn': 0.62, 's_smp': 0.66, 's_blk': 0.76})]),
    'w_bungkus':     dict(wanita=True, dress='T', gaya=_LGN('ayun', 'bungkus'), lapis=[_gamis('linen', **_GW), _lonceng(**{**_KH, 's_dpn': 0.60, 's_smp': 0.70})]),
    'w_jilbab':      dict(wanita=True, dress='diam', gaya=_LGN('kerudung', 'kerudung', bungkuk=0.04), lapis=[_lonceng('jilbab', 'katun', 0.012, s_dpn=1.52, s_blk=1.60, s_smp=1.56, penuh=0.27)]),
    'w_abaya':       dict(wanita=True, dress='T', gaya=_LGN(), lapis=[_gamis('halus', **_AB), _lonceng('kerudung', 'halus', 0.014, s_dpn=0.47, s_blk=0.52, s_smp=0.50, penuh=0.30)]),
    'w_mukena':      dict(wanita=True, dress='T', gaya=_LGN('kerudung', 'ayun'), lapis=[_gamis('katun', **_GW), _lonceng('mukena', 'katun', 0.016, s_dpn=0.98, s_blk=1.04, s_smp=1.00, penuh=0.27)]),
    'w_payung':      dict(wanita=True, dress='T', gaya=_LGN('payung', 'ayun'), lapis=[_gamis('halus', **_AB), _lonceng('kerudung', 'halus', 0.014, s_dpn=0.45, s_blk=0.52, s_smp=0.50, penuh=0.30)]),
}


_SRC = open(os.path.abspath(__file__), encoding='utf8').read()      # read at import time: the hash always belongs to the running code


def sidik(nama):
    """Input hash of one recipe's bake: the code of this module (without other recipes' comments), the collider head and the recipe."""
    inti, ekor = _SRC.split('# ---------------------------------------------------------------- resep busana', 1)
    baris = [l for l in ekor.split('RESEP = {')[1].splitlines() if l.strip().startswith(f"'{nama}':")]
    return hashlib.sha1((inti + ekor.split('RESEP = {')[0] + ''.join(baris)).encode()).hexdigest()[:14]


def muat(nama, folder):
    """Bake result of one recipe from folder (None if not there yet): [dict(nama, P, F, uv)]."""
    f = os.path.join(folder, f'kain_{nama}_{sidik(nama)}.npz')
    if not os.path.exists(f): return None
    with np.load(f, allow_pickle=False) as Z:
        return [dict(nama=str(Z[f'nama{i}']), P=Z[f'P{i}'].astype(np.float32) / 8192.0, uv=Z[f'uv{i}'], F=[tuple(int(x) for x in q if x >= 0) for q in Z[f'F{i}']]) for i in range(int(Z['n']))]


def simpan(nama, folder, lapis):
    os.makedirs(folder, exist_ok=True); f = os.path.join(folder, f'kain_{nama}_{sidik(nama)}.npz')
    for x in os.listdir(folder):                         # old results of the same recipe
        if x.startswith(f'kain_{nama}_') and len(x) == len(os.path.basename(f)): os.remove(os.path.join(folder, x))
    d = dict(n=len(lapis))
    for i, r in enumerate(lapis):
        d.update({f'nama{i}': r['nama'], f'P{i}': np.round(r['P'] * 8192).astype(np.int16), f'uv{i}': r['uv'].astype(np.float32), f'F{i}': np.array([list(q) + [-1] * (4 - len(q)) for q in r['F']], np.int32)})
    np.savez_compressed(f + '.tmp.npz', **d); os.replace(f + '.tmp.npz', f)


def siapkan(folder, daftar=None, paralel=None, log=print):
    """Bake all missing recipes, one Blender child process per recipe (parallel: CROWD_BAKE_PAR, default core count - 1, max 8)."""
    import subprocess
    perlu = [n for n in (daftar or RESEP) if muat(n, folder) is None]
    if not perlu: return
    npar = paralel or int(os.environ.get('CROWD_BAKE_PAR', 0)) or min(8, max(1, (os.cpu_count() or 2) - 1)); jalan = []; t0 = time.time(); log(f'[crowd] cloth simulation: {len(perlu)} outfits, {npar} processes')
    while perlu or jalan:
        while perlu and len(jalan) < npar:
            n = perlu.pop(0)
            if muat(n, folder) is not None: continue            # already made by another process
            jalan.append((n, subprocess.Popen([bpy.app.binary_path, '-b', '-t', '1', '--factory-startup', '--python-exit-code', '1', '--python', os.path.abspath(__file__), '--', n, folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
        for q in list(jalan):
            if q[1].poll() is not None:
                jalan.remove(q); log(f'[crowd]   {q[0]} {"done" if q[1].returncode == 0 else "FAILED"} {time.time() - t0:.0f} s')
                if q[1].returncode: raise RuntimeError(f'cloth simulation {q[0]} failed')
        time.sleep(0.5)


if __name__ == '__main__':
    _a = sys.argv[sys.argv.index('--') + 1:]
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from detail import figures_cloth as _FK
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _FK.simpan(_a[0], _a[1], _FK.bake(_FK.RESEP[_a[0]]))
