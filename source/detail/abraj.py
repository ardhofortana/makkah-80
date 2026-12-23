"""Abraj Al Bait, final quality (stage 5, 65-80 s): podium, six hotel towers, 601 m Clock Tower. Full replacement of
greybox/abraj.py.

Footprint, heights and part grouping are IMPORTED from greybox.abraj (parts, complex_rings, CENTER, SHAFT_TOP, ...), as are
their time ranges (plan.ABRAJ). The top of each stage follows the grey-box height curve frame by frame; what
changes is only the way it grows: floor by floor from the bottom (abraj_parts, growth engine), without stretching.

Shape follows a dusk photo used as reference and aerial video stills used as reference (not included in the repo):
  - hotel towers: cream stone edges, ribbed dark green glass middle field, yellow light trim under the crown, white tent roofs
    on the four inner towers, flat grey roofs on the two outer towers;
  - Clock Tower: shaft with continuous piers and stepped buttresses, pointed arches at the top of the shaft, bronze arcade,
    stepped corbels, ornamental bands, balconies, clock cube, four corner turrets, octagonal crown, ribbed spire, crescent.
The sacred inscriptions above the clock and on the balcony bands of the real building are replaced by geometric ornament (eight-pointed
stars, lozenges, rosettes): no letters, numbers, or shapes resembling writing. The clock hands are plain bars.

Night (72-78 s, same keys as greybox.city): rooms light up one by one, yellow trim, greenish-white clock faces,
floodlights from the clock terrace and crown. Emission is not used as a light source (emission_sampling NONE).
Data © OpenStreetMap contributors, ODbL.
"""
import math, random
import bpy, mathutils
from lib import camera, era, geo, sun, terrain
from greybox import abraj as GB
from greybox.city import NIGHT
from detail import abraj_parts as AP
from detail.abraj_parts import LT, balut, cincin, dalam, geser

NAME = 'abraj'
SEED = 6011
T0 = GB.T0
CX, CY = GB.CENTER
PI = math.pi
JAM_R = 20.2                       # clock face glass radius; outer frame GB.JAM (43 m)
JAM_Z = 445.5                      # clock face centre; OSM clock cube 426-469 m above the 416.5 m terrace
SISI = ((0, 1, 24.1), (0, -1, 23.5), (1, 0, 32.5), (-1, 0, 33.5))          # clock cube face: normal, distance from centre


# ---------------------------------------------------------------- timing (greybox.abraj.build)

def _s(t, t0, dur):
    """era.span 'grow' scale: Bezier flat at both ends = smoothstep, rounded to frames as in the original."""
    a, b = era.frame(t0), era.frame(t0 + dur); u = min(max((1 + t * era.FPS - a) / (b - a), 0.0), 1.0)
    return u * u * (3 - 2 * u)


def _puncak_jam(t):
    """Top of the Clock Tower's upper part (above the terrace): the grey-box clock, spire and crescent stages in sequence."""
    b = GB.SHAFT_TOP; out = 0.0
    for z0, z1, t0, dur in ((416.5, GB.CLOCK_TOP, 2.45, 0.35), (GB.CLOCK_TOP, GB.SPIRE_TOP, 2.7, 0.25), (GB.SPIRE_TOP, 601.0, 2.9, 0.1)):
        if t >= T0 + t0:
            out = max(out, z0 - 416.5 + (z1 - z0) * _s(t, T0 + t0, dur))
    return out


# ---------------------------------------------------------------- facade

_KAM = [camera.at(65.0 + 0.5 * k)[0] for k in range(31)]


def tampak(mx, my, nx, ny):
    """A wall face (midpoint, normal) ever faces the camera during 65-80 s."""
    return any((k[0] - mx) * nx + (k[1] - my) * ny > 0 for k in _KAM)


class Gaya:
    """Facade rules for one building body."""

    def __init__(self, **k):
        self.w, self.K, self.sudut, self.batu, self.dp = 4.2, 4, 3.2, 1, 0.8
        self.pilar, self.tonjol, self.lebar_pilar = 4, 0.45, 1.3          # large pier every n bays
        self.lengkung, self.sabuk, self.huni, self.wall = 9.0, (), 0.3, 'abraj_batu'
        self.samping = None                                              # different style for the east and west sides
        self.isi = None                                                  # special maker for ordinary bays (name, function)
        self.__dict__.update(k)


def _petak_kaca(): return AP.petak(4.2, 4, 0.31, 0.85, 0.8)
def _petak_batu(): return AP.petak(4.2, 4, 1.15, 1.45, 0.5, balok='abraj_batu', sirip=0)
def _petak_atas(): return AP.relung(4.2, 9.0, 0.45, 5.6, 2.5, 0.9, hias=('abraj_batu_tua', 0.3, 0.2))


def fasad(T, ring, z0, z1, G, rnd):
    """Building body z0..z1 on the polygon ring (CCW): core + stone corners + instanced bays + piers + belts."""
    B = T.B; n = len(ring); zl = z1 - G.lengkung; utama = G
    core = geser(ring, -G.dp - 0.05)
    B.loft([cincin(core, z0), cincin(core, z1 - 0.02)], ['abraj_gelap'], cap=False, tutup=True)
    B.add(cincin(core, z1 - 0.02), [tuple(range(n))], 'abraj_atap', tutup=True)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]; L = math.dist(a, b); dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = dy, -dx; rz = math.atan2(ny, nx) - PI / 2; mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        Pt = lambda s, o=0.0: (a[0] + dx * s + nx * o, a[1] + dy * s + ny * o)
        def dinding(s0, s1, o=0.0):
            p, q = Pt(s0, o), Pt(s1, o); B.quad((*p, z0), (*q, z0), (*q, z1), (*p, z1), G.wall)
        if not tampak(mx, my, nx, ny):
            dinding(0, L); continue
        G = utama.samping if utama.samping and abs(nx) > 0.7 else utama
        wc = min(G.sudut, L * 0.28) if L > 2.2 * G.w * 0.7 else L / 2
        F = L - 2 * wc
        if F < 0.7 * G.w:
            dinding(0, L); continue
        nb = max(1, round(F / G.w)); bw = F / nb
        for s0, s1, e in ((0, wc, wc), (L - wc, L, L - wc)):
            dinding(s0, s1)
            p, q = Pt(e), Pt(e, -G.dp); B.quad((*p, z0), (*q, z0), (*q, z1), (*p, z1), G.wall)
        batas = [z0] + [z for z in G.sabuk] + [zl]
        for j in range(nb):
            s = wc + (j + 0.5) * bw; x, y = Pt(s); tepi = min(j, nb - 1 - j)
            nama, fn = ('batu', _petak_batu) if tepi < G.batu and nb > 2 * G.batu + 1 else (G.isi or ('kaca', _petak_kaca))
            kolom = rnd.random()                                          # stair/corridor columns are lit more often
            for q0, q1 in zip(batas, batas[1:]):
                nr = max(1, round((q1 - q0) / (G.K * LT))); h = (q1 - q0) / nr
                for r in range(nr):
                    hu = G.huni * (0.55 + 0.9 * rnd.random()) * (2.2 if kolom > 0.95 else 1.0)
                    T.put(f'{nama}', fn, x, y, q0 + r * h, rz, h, (bw / G.w, 1.0, h / (G.K * LT)), rnd.random(), min(hu, 0.95))
            if G.lengkung:
                T.put('atas', _petak_atas, x, y, zl, rz, G.lengkung, (bw / 4.2, 1.0, G.lengkung / 9.0), rnd.random(), G.huni * 1.3)
        if G.pilar:
            for j in range(nb + 1):
                pj = min(j, nb - j)
                if pj % G.pilar == G.batu % G.pilar or (pj == 0):
                    s = wc + j * bw; hw = G.lebar_pilar / 2
                    P = [Pt(s - hw, -0.3), Pt(s - hw, G.tonjol), Pt(s + hw, G.tonjol), Pt(s + hw, -0.3)]
                    B.loft([cincin([P[1], P[2], P[3], P[0]], z) for z in (z0, z1 - 1.0)], G.wall)
    for z in G.sabuk:
        balut(B, ring, [(0.15, z - 1.3), (0.75, z - 0.9), (0.75, z + 0.5), (0.1, z + 1.1)], 'abraj_batu_tua')


def mahkota(T, ring, z, H, rnd, kaya=True):
    """Hotel tower crown above the body (z) up to H: yellow trim, arched attic set back 1.6 m, cornice, roof, tent."""
    B = T.B; at = geser(ring, -1.6); n = len(ring)
    zk = H - 4.6                                                          # roof edge
    balut(B, ring, [(0.0, z - 0.8), (1.0, z), (1.35, z + 0.5), (1.35, z + 1.3), (0.4, z + 1.5)], 'abraj_batu', at=dict(sorot=[0, 0.0, 0.0, 0.01, 0.03]))
    balut(B, at, [(0.35, z + 1.45), (0.35, z + 2.45)], 'abraj_lampu_ambar')
    core = geser(at, -0.9)
    B.loft([cincin(core, z), cincin(core, zk)], 'abraj_gelap', cap=False, tutup=True); B.add(cincin(core, zk), [tuple(range(n))], 'abraj_atap', tutup=True)
    ht = zk - 1.2 - (z + 2.6)
    for i in range(n):
        a, b = at[i], at[(i + 1) % n]; L = math.dist(a, b); dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; nx, ny = dy, -dx
        rz = math.atan2(ny, nx) - PI / 2; wc = min(1.4, L / 4); nb = max(1, round((L - 2 * wc) / 3.4)); bw = (L - 2 * wc) / nb
        for s0, s1 in ((0, wc), (L - wc, L)):
            p, q = (a[0] + dx * s0, a[1] + dy * s0), (a[0] + dx * s1, a[1] + dy * s1)
            B.add([(*p, z), (*q, z), (*q, zk), (*p, zk)], [(0, 1, 2, 3)], 'abraj_batu', at=dict(sorot=[0.03, 0.03, 0.0, 0.0]))
        for j in range(nb):
            s = wc + (j + 0.5) * bw
            T.put('loteng', lambda: AP.relung(3.4, 6.4, 0.5, 3.6, 2.0, 0.85, kaca='abraj_gelap', at=dict(sorot=lambda v: 0.035 * math.exp(-v[2] / 1.6))),
                  a[0] + dx * s, a[1] + dy * s, z + 2.6, rz, ht, (bw / 3.4, 1.0, ht / 6.4), rnd.random())
    balut(B, at, [(0.0, zk - 1.4), (0.9, zk - 0.9), (1.5, zk - 0.5), (1.5, zk + 0.5), (0.7, zk + 0.6), (0.7, zk + 1.5)], 'abraj_batu')
    # roof
    k = max(range(n), key=lambda i: math.dist(at[i], at[(i + 1) % n])); a, b = at[k], at[(k + 1) % n]; r0 = math.atan2(b[1] - a[1], b[0] - a[0])
    cx, cy = sum(p[0] for p in at) / n, sum(p[1] for p in at) / n; c, s = math.cos(r0), math.sin(r0)
    if kaya:
        S = 14.0; ru = geser(at, 0.0)
        for i in range(-8, 9):
            for j in range(-8, 9):
                u, v = (i + 0.5) * S, (j + 0.5) * S; x, y = cx + c * u - s * v, cy + s * u + c * v
                pj = [(x + c * p - s * q, y + s * p + c * q) for p, q in ((-S / 2, -S / 2), (S / 2, -S / 2), (S / 2, S / 2), (-S / 2, S / 2))]
                if sum(dalam(px, py, ru) for px, py in pj) >= 3 and dalam(x, y, geser(at, -3.0)):
                    T.put('tenda', AP.tenda, x, y, zk, r0, 7.0 * 0.92, (S / 12.0, S / 12.0, 0.92), rnd.random())
        for i in range(n):                                                # pavilions at convex corners
            a, b, d = at[i - 1], at[i], at[(i + 1) % n]
            cr = (b[0] - a[0]) * (d[1] - b[1]) - (b[1] - a[1]) * (d[0] - b[0])
            if cr > 0.35 * math.dist(a, b) * math.dist(b, d):
                p = geser(at, -2.6)[i]; T.put('paviliun', lambda: AP.paviliun(2.6, 8.2), p[0], p[1], zk, r0, 6.9, (1.0, 1.0, 6.9 / 8.2), rnd.random())
    else:
        R = geser(at, -6.0); m = 0
        while m < 9:
            u, v = rnd.uniform(-38, 38), rnd.uniform(-24, 24); x, y = cx + c * u - s * v, cy + s * u + c * v; m += 1
            if dalam(x, y, R):
                kk = rnd.randrange(3); T.put(f'mesin_{kk}', lambda: AP.mesin(kk), x, y, zk, r0 + rnd.choice((0, PI / 2)), 5.0, (1, 1, 0.8), rnd.random())


# ---------------------------------------------------------------- podium

def _arkade(): return AP.relung(8.4, 18.0, 1.3, 8.6, 6.0, 1.6, kaca='abraj_lobi', balok=1, hias=('abraj_batu_tua', 0.7, 0.35))
def _gerbang():
    B = AP.relung(24.0, 46.0, 3.0, 24.0, 16.0, 2.3, kaca='abraj_lobi', balok=3, hias=('abraj_batu_tua', 1.3, 0.5))
    for s in (-1, 1):
        q = [(s * 12.0, 0.0, 0.0), (s * 12.0, -2.6, 0.0), (s * 12.0, -2.6, 46.0), (s * 12.0, 0.0, 46.0)]; B.add(q, [(0, 1, 2, 3)], 'abraj_batu')
        for x in (3.2, 6.0): B.box(s * x - 0.16, s * x + 0.16, -2.3, -1.9, 0.0, 31.0, 'abraj_balok')
    B.box(-12.6, 12.6, -2.6, 0.6, 45.2, 46.8, 'abraj_batu', bawah=True)
    return B
def _petak_podium(): return AP.petak(4.2, 3, 0.75, 1.35, 0.7, balok='abraj_batu')
def _atas_podium(): return AP.relung(4.2, 12.0, 0.55, 7.8, 2.9, 1.0, hias=('abraj_batu_tua', 0.35, 0.25))


def badan_podium(T, ring, z0, H, rnd, ambar=True):
    """One podium mass: 18 m arcade, windowed floors, upper row of arches, lit cornice."""
    B = T.B; n = len(ring); z1 = z0 + H; core = geser(ring, -1.65)
    B.loft([cincin(core, z0), cincin(core, z1 - 1.0)], 'abraj_gelap', cap=False, tutup=True); B.add(cincin(core, z1 - 1.0), [tuple(range(n))], 'abraj_atap', tutup=True)
    ha = 18.0 if H > 40 else 14.0; hu = 12.0 if H > 40 else 0.0; zb = z0 + ha; zc = z1 - 2.6 - hu
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]; L = math.dist(a, b); dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = dy, -dx; rz = math.atan2(ny, nx) - PI / 2
        def dinding(s0, s1):
            p, q = (a[0] + dx * s0, a[1] + dy * s0), (a[0] + dx * s1, a[1] + dy * s1); B.quad((*p, z0), (*q, z0), (*q, z1 - 0.4), (*p, z1 - 0.4), 'abraj_batu')
        if L < 7.5 or not tampak((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, nx, ny):
            dinding(0, L); continue
        wc = min(2.6, L * 0.2); F = L - 2 * wc
        dinding(0, wc); dinding(L - wc, L)
        for e in (wc, L - wc):
            p = (a[0] + dx * e, a[1] + dy * e); q = (p[0] - nx * 1.6, p[1] - ny * 1.6); B.quad((*p, z0), (*q, z0), (*q, z1 - 1), (*p, z1 - 1), 'abraj_batu')
        nb = max(1, round(F / 8.4)); bw = F / nb
        for j in range(nb):
            s = wc + (j + 0.5) * bw
            T.put('arkade', _arkade, a[0] + dx * s, a[1] + dy * s, z0, rz, ha, (bw / 8.4, 1, ha / 18.0), rnd.random(), rnd.uniform(0.35, 1.0))
        nb = max(1, round(F / 4.2)); bw = F / nb
        nr = max(1, round((zc - zb) / (3 * LT * 1.15))); h = (zc - zb) / nr
        for j in range(nb):
            s = wc + (j + 0.5) * bw; x, y = a[0] + dx * s, a[1] + dy * s
            if zc - zb > 4:
                for r in range(nr):
                    T.put('podium', _petak_podium, x, y, zb + r * h, rz, h, (bw / 4.2, 1, h / (3 * LT)), rnd.random(), 0.34 * (0.5 + rnd.random()))
            if hu:
                T.put('atas_podium', _atas_podium, x, y, zc, rz, hu, (bw / 4.2, 1, 1), rnd.random(), 0.45)
    lis = lambda z: balut(B, ring, [(0.1, z - 0.9), (0.6, z - 0.4), (0.6, z + 0.6), (0.05, z + 1.1)], 'abraj_batu_tua')
    lis(zb)
    if hu: lis(zc)
    balut(B, ring, [(0.0, z1 - 2.7), (0.7, z1 - 2.1), (1.3, z1 - 1.5), (1.3, z1 - 0.7), (0.5, z1 - 0.5), (0.5, z1)], 'abraj_batu')
    if ambar:
        balut(B, geser(ring, -0.1), [(0.25, zc - 2.0), (0.25, zc - 1.1)] if hu else [(0.25, z1 - 3.8), (0.25, z1 - 2.9)], 'abraj_lampu_ambar_podium')


def podium(T, g, rnd):
    ph = [(ring, mh, h) for _, ring, mh, h in GB.parts() if mh < 1.0 and h <= 90]
    for ring in GB.complex_rings():                                       # gap filler between parts, slightly recessed
        R = geser(AP.bersih(ring), -2.2); T.B.loft([cincin(R, g - 0.5), cincin(R, g + GB.PODIUM_PLINTH - 2.0)], 'abraj_batu_tua', tutup=True)
    for ring, mh, h in ph:
        R = AP.bersih(ring); badan_podium(T, R, g + mh - 0.5, h + 0.5, rnd, ambar=h > 52)
    # great gate in the middle of the north face (55 m OSM part): one pointed arch 42 m high
    R = AP.bersih(next(r for r, mh, h in ph if round(h) == 55)); k = max(range(len(R)), key=lambda i: (R[i][1] + R[(i + 1) % len(R)][1]))
    a, b = R[k], R[(k + 1) % len(R)]; L = math.dist(a, b); nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L; rz = math.atan2(ny, nx) - PI / 2
    x, y = (a[0] + b[0]) / 2 + 2.6 * nx, (a[1] + b[1]) / 2 + 2.6 * ny
    T.put('gerbang', _gerbang, x, y, g - 0.4, rz, 46.0, (1, 1, 1), 0.31, 0.9)
    utama = AP.bersih(max(ph, key=lambda p: p[2] * 1000 + len(p[0]))[0]); zd = g + 80.0 - 1.0; B = T.B
    # canopied stepped terraces between the towers, rising towards the Clock Tower (visible from the north)
    for k in range(6):
        y0 = 128.0 - 15.5 * k; x0, x1 = (-41, 25) if y0 > 85 else (-45, 43); z = zd + 3.4 * (k + 0.4)
        R = [(CX + x0, CY + 33), (CX + x1, CY + 33), (CX + x1, CY + y0), (CX + x0, CY + y0)]
        B.loft([cincin(R, zd), cincin(R, z)], 'abraj_batu', cap=False); B.add(cincin(R, z), [(0, 1, 2, 3)], 'abraj_atap')
        balut(B, R, [(0.35, z - 1.1), (0.35, z + 0.9)], 'abraj_balok', dalam_=0.4)
        m = int((x1 - x0) // 8.6)
        for j in range(m):
            T.put('kubah_kaca', lambda: AP.kubah_kaca(7.4, 11.0), CX + x0 + (x1 - x0) * (j + 0.5) / m, CY + y0 - 7.2, z, 0.0, 4.0, (1, 1, 1), rnd.random())
    menara = [AP.bersih(r) for _, r, mh, h in GB.parts() if 40 < mh < 90 and h < 300]
    teras = [(CX - 46, CY + 33), (CX + 44, CY + 33), (CX + 44, CY + 131), (CX - 46, CY + 131)]
    m = k = 0
    while m < 46 and k < 4000:                                             # rooftop equipment on the open podium deck
        k += 1; x, y = CX + rnd.uniform(-125, 125), CY + rnd.uniform(-35, 178)
        if dalam(x, y, geser(utama, -7.0)) and not dalam(x, y, geser(teras, 3.0)) and not any(dalam(x, y, geser(r, 7.0)) for r in menara) and not (abs(x - CX) < 48 and y - CY < 36):
            q = rnd.randrange(3); T.put(f'mesin_{q}', lambda: AP.mesin(q), x, y, zd, rnd.choice((0.0, PI / 2, 0.24, -0.35)), 5.0, (1, 1, 0.85), rnd.random()); m += 1


# ---------------------------------------------------------------- Clock Tower

def _petak_jam(): return AP.petak(5.2, 4, 0.85, 1.15, 1.7, kaca='abraj_kaca_jam', sirip=1, bd=0.5)
def _petak_samping(): return AP.petak(3.8, 4, 0.55, 1.15, 0.9, kaca='abraj_kaca_jam', sirip=0, bd=0.4)
def _atas_jam(): return AP.relung(5.2, 14.0, 0.85, 9.0, 3.6, 1.7, kaca='abraj_kaca_jam', hias=('abraj_batu_tua', 0.4, 0.3))
def _perunggu(): return AP.relung(4.6, 26.0, 0.8, 20.5, 3.6, 1.8, wall='abraj_perunggu', kaca='abraj_kaca_jam', balok=4, mb='abraj_perunggu_tua', hias=('abraj_emas', 0.3, 0.25))


def _sebar(T, ring, w, fn, rnd, tepi=0.0):
    """Call fn(x, y, rz, width) for bays of width ±w along every side of the polygon."""
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]; L = math.dist(a, b); dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; nx, ny = dy, -dx
        F = L - 2 * tepi; n = max(1, round(F / w)); rz = math.atan2(ny, nx) - PI / 2
        for j in range(n):
            s = tepi + (j + 0.5) * F / n; fn(a[0] + dx * s, a[1] + dy * s, rz, F / n)


def batang(T, g, P, rnd):
    """Shaft 80-416.5 m: pier facade with stepped buttresses, pointed arches, bronze arcade, corbels, bands, balconies."""
    B = T.B
    R = {(round(mh), round(h)): AP.bersih(r) for _, r, mh, h in P}
    pick = lambda mh: next(v for k, v in R.items() if k[0] == mh)
    bawah = next(AP.bersih(r) for _, r, mh, h in P if mh == 80 and h > 300); z0, z1 = g + 80.0, g + 358.0
    sab = [z0 + 88.0, z0 + 180.0]
    G = Gaya(w=5.2, K=4, sudut=6.0, batu=0, dp=1.7, pilar=0, lengkung=14.0, sabuk=sab, huni=0.24, isi=('jam', _petak_jam))
    G.samping = Gaya(w=3.8, K=4, sudut=1.3, batu=0, dp=0.9, pilar=0, lengkung=0.0, sabuk=sab, huni=0.22, isi=('jam_samping', _petak_samping))
    G.lengkung = 0.0; fasad(T, bawah, z0, z1 - 14.0, G, rnd)
    for i in range(len(bawah)):
        a, b = bawah[i], bawah[(i + 1) % len(bawah)]; L = math.dist(a, b); dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L; nx, ny = dy, -dx
        rz = math.atan2(ny, nx) - PI / 2; sm = abs(nx) > 0.7; wc = min(1.3 if sm else 6.0, L * 0.28); F = L - 2 * wc
        for s0, s1 in ((0, wc), (L - wc, L)):
            p, q = (a[0] + dx * s0, a[1] + dy * s0), (a[0] + dx * s1, a[1] + dy * s1)
            B.quad((*p, z1 - 14), (*q, z1 - 14), (*q, z1), (*p, z1), 'abraj_batu')
        if F >= 2.6:
            nb = max(1, round(F / (3.8 if sm else 5.2))); bw = F / nb
            for j in range(nb):
                s = wc + (j + 0.5) * bw; T.put('atas_jam', _atas_jam, a[0] + dx * s, a[1] + dy * s, z1 - 14, rz, 14.0, (bw / 5.2, 0.55 if sm else 1, 1), rnd.random(), 0.3)
        # stepped buttresses at both ends of the long sides: projections shrink at every belt
        if L > 9 and tampak((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, nx, ny):
            for s0, s1 in ((0.0, min(4.6, wc)), (L - min(4.6, wc), L)) if not sm else ((L - 1.6, L),):
                for (q0, q1), o in zip(((z0, sab[0]), (sab[0], sab[1]), (sab[1], z1 - 12)), (2.0, 1.35, 0.7)):
                    c = [(a[0] + dx * s + nx * k, a[1] + dy * s + ny * k) for s, k in ((s0, -0.2), (s0, o), (s1, o), (s1, -0.2))][::-1]
                    ci = [(a[0] + dx * s + nx * k, a[1] + dy * s + ny * k) for s, k in ((s0, -0.2), (s0, 0.1), (s1, 0.1), (s1, -0.2))][::-1]
                    B.loft([cincin(c, q0), cincin(c, q1 - 1.5), cincin(ci, q1 + 2.0)], 'abraj_batu')
                    e = 0.55 * (s1 - s0) / 2; m = (s0 + s1) / 2                                         # dark vertical slot in the buttress
                    c = [(a[0] + dx * s + nx * k, a[1] + dy * s + ny * k) for s, k in ((m - e / 2, 0.0), (m - e / 2, o + 0.05), (m + e / 2, o + 0.05), (m + e / 2, 0.0))][::-1]
                    B.loft([cincin(c, q0 + 6), cincin(c, q1 - 6)], 'abraj_gelap')
    core = geser(bawah, -1.8); B.loft([cincin(core, z1 - 14), cincin(core, z1 - 0.05)], 'abraj_gelap', tutup=True)
    balut(B, bawah, [(0.0, z1 - 1.0), (0.9, z1 - 0.2), (1.3, z1 + 0.8), (1.3, z1 + 2.0), (0.3, z1 + 2.8)], 'abraj_batu_tua')
    # bronze arcade 360-389
    A = pick(364); C = pick(403); core = geser(A, -1.9); za, zb = g + 360.5, g + 389.0
    B.loft([cincin(core, za - 3), cincin(core, g + 416.4)], 'abraj_gelap', cap=False, tutup=True); B.add(cincin(geser(C, -0.8), g + 415.9), [tuple(range(len(C)))], 'abraj_atap', tutup=True)
    balut(B, A, [(0.0, za - 1.2), (0.7, za - 0.4), (0.7, za + 0.9), (0.0, za + 1.4)], 'abraj_perunggu')
    _sebar(T, A, 4.6, lambda x, y, rz, w: T.put('perunggu', _perunggu, x, y, za, rz, zb - za, (w / 4.6, 1, (zb - za) / 26.0), rnd.random(), 0.45), rnd, 0.9)
    for i, p in enumerate(A):                                             # bronze corner piers
        B.lathe([(1.7, za), (1.7, zb), (2.0, zb + 0.5)], 8, 'abraj_perunggu', cx=p[0], cy=p[1], smooth=False)
    # stepped corbels 389-403 (face A -> face C, ±6 m out)
    balut(B, A, [(0.0, zb - 1.0), (0.8, zb - 0.4), (0.8, zb + 0.6), (0.0, zb + 0.9)], 'abraj_emas')
    zs = [(-0.3, zb), (1.6, zb + 3.6), (3.4, zb + 8.6), (5.4, g + 403.2)]
    balut(B, A, [(-0.3, zb), (0.6, zb + 3.0), (0.6, zb + 4.2), (2.4, zb + 7.6), (2.4, zb + 9.0), (4.6, g + 402.4)], 'abraj_perunggu_tua')
    kon = tuple((o, z - zb) for o, z in zs)
    _sebar(T, A, 2.3, lambda x, y, rz, w: T.put('konsol', lambda: AP.konsol(2.3, kon), x, y, zb, rz, kon[-1][1], (w / 2.3, 1, 1), rnd.random()), rnd, 0.6)
    # ornamental band and balconies 403-416.5
    balut(B, C, [(-1.0, g + 402.2), (0.3, g + 402.9), (0.3, g + 403.8), (-0.4, g + 404.0)], 'abraj_perunggu')
    core = geser(C, -0.6); B.loft([cincin(core, g + 402.5), cincin(core, g + 413.4)], 'abraj_perunggu_tua', cap=False)
    _sebar(T, C, 8.0, lambda x, y, rz, w: T.put('pita', AP.pita, x, y, g + 403.7, rz, 9.0, (w / 8.0, 1, 1), rnd.random()), rnd, 0.7)
    for p in C:
        B.lathe([(1.2, g + 402.4), (1.2, g + 413.6)], 8, 'abraj_perunggu', cx=p[0], cy=p[1], smooth=False)
    balut(B, C, [(-0.4, g + 412.5), (0.6, g + 412.8), (0.9, g + 413.3), (0.9, g + 414.0), (-0.9, g + 414.1)], 'abraj_perunggu')
    _sebar(T, C, 4.0, lambda x, y, rz, w: T.put('balustrade', AP.balustrade, x, y, g + 413.9, rz, 4.0, (w / 4.0, 1, 1), rnd.random()), rnd, 0.6)


def _roset(B, r, cz, cx=0.0, y=0.0):
    """16-pointed geometric rosette: double eight-pointed star, rings and beads. Not letters."""
    b8 = lambda R, k=0.72, ph=PI / 8: AP.bintang(8, R, R * k, ph)
    AP.bingkai(B, AP.lingkar(r, 32), AP.lingkar(r * 0.91, 32), y - 0.3, y + 0.25, 'abraj_kisi', cx, cz)
    AP.bingkai(B, b8(r * 0.86), b8(r * 0.66), y - 0.3, y + 0.3, 'abraj_ornamen', cx, cz)
    AP.bingkai(B, b8(r * 0.52, 0.62, 0.0), b8(r * 0.36, 0.62, 0.0), y - 0.3, y + 0.3, 'abraj_ornamen', cx, cz)
    B.plate([(cx + a, cz + b) for a, b in AP.bintang(8, r * 0.20, r * 0.12)], y - 0.3, y + 0.35, 'abraj_ornamen')


def muka_jam():
    """One clock face in local frame (x horizontal, +y outwards, z from the clock centre): 43 x 43 m."""
    B = AP.Bag(); h = GB.JAM / 2; r = JAM_R; N = 64
    # square slab with a round hole
    sq = []
    for x, z in AP.lingkar(1.0, N):
        k = h / max(abs(x), abs(z)); sq.append((x * k, z * k))
    AP.bingkai(B, sq, AP.lingkar(r + 0.6, N), -0.6, 0.7, 'abraj_perunggu')
    AP.bingkai(B, [(x * 1.0, z * 1.0) for x, z in sq], [(x * 0.955, z * 0.955) for x, z in sq], 0.6, 1.15, 'abraj_emas')
    AP.bingkai(B, AP.lingkar(r + 1.15, N), AP.lingkar(r, N), -0.4, 1.3, 'abraj_emas')
    # clock face glass: radial disc with attribute rjam
    V, at, F = [(0.0, 0.0, 0.0)], [0.0], []
    for k in range(1, 6):
        V += [(x, 0.0, z) for x, z in AP.lingkar(r * k / 5, N)]; at += [k / 5] * N
    for i in range(N):
        F.append((0, 1 + (i + 1) % N, 1 + i))
        F += [(1 + k * N + i, 1 + k * N + (i + 1) % N, 1 + (k + 1) * N + (i + 1) % N, 1 + (k + 1) * N + i) for k in range(4)]
    B.add(V, F, 'abraj_jam', at=dict(rjam=at))
    # minute ring and 12 marker bars (no numbers), tapering towards the centre; every quarter larger
    AP.bingkai(B, AP.lingkar(r * 0.955, N), AP.lingkar(r * 0.925, N), 0.0, 0.10, 'abraj_jam_tanda')
    for k in range(12):
        a = PI / 6 * k; q = k % 3 == 0; r0, r1, w0, w1 = (r * 0.52, r * 0.89, 0.75, 1.55) if q else (r * 0.60, r * 0.88, 0.45, 1.0)
        P = [(-w0, r0), (w0, r0), (w1, r1), (-w1, r1)]; c, s = math.cos(a), math.sin(a)
        B.plate([(x * c + z * s, -x * s + z * c) for x, z in P], 0.0, 0.22, 'abraj_jam_tanda')
    AP.bingkai(B, AP.lingkar(r * 0.235, 32), AP.lingkar(r * 0.205, 32), 0.0, 0.12, 'abraj_emas')
    for sx in (-1, 1):                                                      # stars in the four frame corners
        for sz in (-1, 1):
            c = (sx * h * 0.845, sz * h * 0.845)
            B.plate([(c[0] + a, c[1] + b) for a, b in AP.bintang(8, 2.3, 1.35, PI / 8)], 0.6, 1.0, 'abraj_emas')
            AP.bingkai(B, AP.lingkar(3.0, 20), AP.lingkar(2.65, 20), 0.6, 0.95, 'abraj_emas', *c)
    return B


def _pedimen(w, H):
    """Pointed-arch panel above the clock face: bronze-gold frame, dark green enamel, geometric rosette."""
    B = AP.Bag(); a = w / 2; zs = H * 0.42
    half = AP._lengkung(a, zs, H - zs, 9); L = [(a, 0.0)] + half + [(-x, z) for x, z in reversed(half[:-1])] + [(-a, 0.0)]
    k = lambda q, dz: [((x / a) * (a - q), dz + z * (H - q - dz) / H) for x, z in L]
    B.plate(L, -3.0, 0.0, 'abraj_perunggu_tua', 'abraj_perunggu')
    AP.bingkai(B, L, k(1.5, 1.2), -0.2, 0.9, 'abraj_perunggu'); AP.bingkai(B, k(1.5, 1.2), k(2.2, 1.9), -0.2, 1.1, 'abraj_emas')
    B.plate(k(2.2, 1.9), -0.2, 0.25, 'abraj_enamel')
    _roset(B, w * 0.27, H * 0.43, y=0.4)
    for s in (-1, 1):
        B.plate([(s * w * 0.345 + p, H * 0.17 + q) for p, q in AP.bintang(8, 1.5, 0.85)], 0.2, 0.6, 'abraj_ornamen')
    B.plate([(p, H * 0.80 + q) for p, q in AP.bintang(8, 1.5, 0.85)], 0.2, 0.6, 'abraj_ornamen')
    B.lathe([(0.7, H - 0.4), (0.9, H + 0.6), (0.4, H + 1.4), (0.05, H + 3.6)], 6, 'abraj_emas', cy=-0.8)
    return B


def bulan_sabit(z):
    """Upright crescent: outer circle as in the grey-box (SABIT_R), inner circle slightly smaller as in the photo, lens-shaped cross-section thinning to the horns, ball and neck."""
    B = AP.Bag(); R, r, d = GB.SABIT_R[0], 11.9, 4.3
    zi = (R * R - r * r + d * d) / (2 * d); xi = math.sqrt(max(R * R - zi * zi, 0.0)); ao, ai = math.atan2(zi, xi), math.atan2(zi - d, xi)
    n, m = 40, 8; secs = []
    for k in range(n + 1):
        a, b = ao - (PI + 2 * ao) * k / n, ai - (PI + 2 * ai) * k / n
        p, q = (R * math.cos(a), R * math.sin(a)), (r * math.cos(b), d + r * math.sin(b))
        mx, mz, hx, hz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[0] - q[0]) / 2, (p[1] - q[1]) / 2; t = 0.10 + 0.52 * math.hypot(hx, hz)
        secs.append([(mx + hx * math.cos(AP.TAU * i / m), t * math.sin(AP.TAU * i / m), z + R + mz + hz * math.cos(AP.TAU * i / m)) for i in range(m)])
    B.loft(secs, 'abraj_sabit', smooth=True)
    B.lathe([(1.5, z - 5.0), (0.9, z - 3.6), (0.8, z - 2.8), (1.9, z - 2.0), (2.3, z - 1.0), (1.9, z + 0.1), (0.8, z + 0.9), (0.7, z + 1.6)], 12, 'abraj_sabit')
    return B


def atas_jam(T, g, rnd):
    """Clock cube, upper balcony, corner turrets, octagonal crown, ribbed spire, crescent."""
    B = T.B; C = AP.Bag(); z = lambda h: g + h                            # C: coordinates relative to the tower centre
    kotak = lambda x, y: [(x, -y + 0.3), (x, y + 0.3), (-x - 1.0, y + 0.3), (-x - 1.0, -y + 0.3)]
    # cube base 416-426: small arches facing the terrace
    K0 = kotak(32.5, 23.8)
    C.loft([cincin(geser(K0, -0.75), z(415.8)), cincin(geser(K0, -0.75), z(424.2))], 'abraj_perunggu_tua', cap=False)
    balut(C, K0, [(0.1, z(423.4)), (1.0, z(424.0)), (1.0, z(424.6)), (0.0, z(425.0))], 'abraj_emas', dalam_=1.0)
    K0w = [(CX + x, CY + y) for x, y in K0]                                 # small arcade facing the balcony terrace
    _sebar(T, K0w, 3.4, lambda x, y, rz, w: T.put('arkade_teras', lambda: AP.relung(3.4, 8.0, 0.5, 4.6, 2.2, 0.7, wall='abraj_perunggu', kaca='abraj_lobi'),
                                                 x, y, z(415.9), rz, 8.0, (w / 3.4, 1, 1), rnd.random(), rnd.uniform(0.25, 0.6)), rnd, 0.8)
    K1 = kotak(31.6, 22.9); C.loft([cincin(K1, z(424.0)), cincin(K1, z(470.0))], 'abraj_perunggu', cap=False); C.add(cincin(K1, z(470.0)), [(0, 1, 2, 3)], 'abraj_atap', tutup=True)
    # cube corner piers: vertically ribbed, three tiers of panels
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        px, py = (26.6 if sx > 0 else -27.6), sy * 18.3 + 0.3; hx, hy = 5.9, 5.8 if sy > 0 else 5.6
        for q0, q1 in ((424.6, 438.8), (440.0, 454.2), (455.4, 467.4)):
            for k in range(4):                                             # ribs
                for s in (-1, 1):
                    u = -hx + 0.8 + (2 * hx - 1.6) * k / 3; C.box(px + u - 0.62, px + u + 0.62, py + s * hy - 0.6, py + s * hy + 0.55, z(q0), z(q1), 'abraj_perunggu')
                    u = -hy + 0.8 + (2 * hy - 1.6) * k / 3; C.box(px + s * hx - 0.6, px + s * hx + 0.55, py + u - 0.62, py + u + 0.62, z(q0), z(q1), 'abraj_perunggu')
            balut(C, [(px + hx, py - hy), (px + hx, py + hy), (px - hx, py + hy), (px - hx, py - hy)], [(0.3, z(q1 - 0.1)), (0.95, z(q1 + 0.3)), (0.95, z(q1 + 0.9)), (0.3, z(q1 + 1.2))], 'abraj_emas', dalam_=1.0)
        C.loft([cincin([(px + hx, py - hy), (px + hx, py + hy), (px - hx, py + hy), (px - hx, py - hy)], z(h)) for h in (424.0, 468.5)], 'abraj_perunggu_tua', cap=False)
    # clock faces on four sides
    M = muka_jam()
    for nx, ny, d in SISI:
        rz = math.atan2(ny, nx) - PI / 2; C.merge(M, nx * (d + 0.9) - (0.5 if ny else 0.0), ny * (d + 0.9) + (0.3 if nx else 0.0), z(JAM_Z), rz)
    # upper cornice 467.5-472.5 and railing
    K2 = kotak(33.0, 24.3)
    balut(C, K2, [(-0.4, z(466.8)), (0.4, z(467.6)), (1.5, z(468.6)), (1.5, z(469.6)), (0.6, z(469.8)), (0.6, z(470.4))], ['abraj_perunggu'] * 3 + ['abraj_emas'] * 2, dalam_=3.0)
    balut(C, geser(K2, 0.35), [(0.0, z(470.3)), (0.0, z(471.1))], 'abraj_lampu_putih', dalam_=0.4)
    # terrace 416.5: corner pavilions (OSM 416.5-433 m)
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        x, y = 34.4 * sx - 0.5, 26.6 * sy + 0.3
        T.put('paviliun_teras', lambda: AP.paviliun(2.6, 17.5, tiang='abraj_perunggu', atap='abraj_perunggu'), CX + x, CY + y, z(415.9), 0.0, 17.5, (1, 1, 1), rnd.random())
    # corner turrets 469-508
    for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        x, y = 27.3 * sx - 0.5, 19.4 * sy + 0.3; q = 4.65; ph = PI / 8
        C.lathe([(q, z(469)), (q, z(470.6)), (q * 0.93, z(471.0)), (q * 0.93, z(488.0)), (q, z(488.6)), (q * 1.18, z(490.6)), (q * 1.18, z(492.0)), (q * 0.9, z(492.0))], 16, 'abraj_perunggu', cx=x, cy=y, smooth=False)
        C.lathe([(q * 1.19, z(490.7)), (q * 1.24, z(491.2)), (q * 1.19, z(491.7))], 16, 'abraj_emas', cx=x, cy=y, cap=False)
        for k in range(8):                                                 # dark arched slots and ribs
            a = AP.TAU * k / 8; c, s = math.cos(a), math.sin(a); R_ = [(q * 0.945, -0.62), (q * 0.945, 0.62)]
            v = [(x + c * p - s * u, y + s * p + c * u) for p, u in R_]
            C.add([(*v[0], z(473.0)), (*v[1], z(473.0)), (*v[1], z(484.0)), (x + c * q * 0.945, y + s * q * 0.945, z(485.6)), (*v[0], z(484.0))], [(0, 1, 2, 3, 4)], 'abraj_gelap')
            a += PI / 8; c, s = math.cos(a), math.sin(a); C.box(x + c * q - 0.32, x + c * q + 0.32, y + s * q - 0.32, y + s * q + 0.32, z(471), z(488.4), 'abraj_perunggu')
        T.put('paviliun_menara', lambda: AP.paviliun(3.9, 16.4, tiang='abraj_perunggu', atap='abraj_emas'), CX + x, CY + y, z(492.0), 0.0, 16.4, (1, 1, 1), rnd.random())
    # arched panels above the clock faces
    for nx, ny, d in SISI:
        rz = math.atan2(ny, nx) - PI / 2; w = 35.0 if ny else 28.5
        C.merge(_pedimen(w, 27.0 if ny else 25.5), nx * (d - 1.6) - (0.5 if ny else 0.0), ny * (d - 1.6) + (0.3 if nx else 0.0), z(470.0), rz)
    # octagonal crown
    ph = PI / 8; cx, cy = -0.7, 0.2; e = dict(cx=cx, cy=cy, phase=ph, smooth=False)
    C.lathe([(21.4, z(469.5)), (21.4, z(486.0)), (22.3, z(486.8)), (22.3, z(488.2)), (20.8, z(488.8)), (17.4, z(494.0)), (14.2, z(499.4)), (13.2, z(500.2))], 8, 'abraj_perunggu', **e)
    C.lathe([(22.35, z(486.9)), (22.7, z(487.5)), (22.35, z(488.1))], 8, 'abraj_emas', cap=False, **e)
    C.lathe([(12.4, z(500.0)), (12.4, z(503.4)), (13.6, z(504.0)), (13.6, z(507.6)), (14.6, z(508.6)), (14.9, z(510.0)), (14.9, z(511.6)), (13.8, z(512.5)), (9.0, z(512.5))], 8, 'abraj_perunggu', **e)
    C.lathe([(14.95, z(510.0)), (15.2, z(510.8)), (14.95, z(511.5))], 8, 'abraj_emas', cap=False, **e)
    C.lathe([(13.65, z(505.1)), (13.8, z(505.8)), (13.65, z(506.5))], 8, 'abraj_lampu_putih', cap=False, **e)
    for k in range(8):                                                     # shoulder ribs and octagonal recesses
        a = ph + AP.TAU * k / 8; c, s = math.cos(a), math.sin(a)
        for (r0, h0), (r1, h1) in zip(((21.6, 488.4), (17.8, 494.0)), ((17.8, 494.0), (13.6, 500.0))):
            t = 0.55; V = [(cx + c * r - s * u, cy + s * r + c * u, z(h) + o) for r, h in ((r0, h0), (r1, h1)) for u, o in ((-t, 0), (-t, 1.0), (t, 1.0), (t, 0))]
            C.add(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)], 'abraj_emas')
        for u in (-0.27, 0.0, 0.27):                                        # arched windows in the lower drum
            a2 = a + PI / 8 ; c2, s2 = math.cos(a2), math.sin(a2); rr = 21.4 * math.cos(PI / 8) + 0.08; m = u * 21.4 * 0.95; w = 1.9
            V = [(cx + c2 * rr - s2 * (m + p), cy + s2 * rr + c2 * (m + p), z(h)) for p, h in ((-w, 474), (w, 474), (w, 481), (0, 484.4), (-w, 481))]
            C.add(V, [(0, 1, 2, 3, 4)], 'abraj_kaca_mahkota')
    # dark green glass bulb with gold ribs 512.5-529
    pf = [(9.6, 512.5), (10.6, 514.6), (10.9, 517.0), (10.0, 519.8), (8.3, 522.4), (7.0, 525.0), (6.5, 527.6), (6.9, 529.0)]
    C.lathe([(r, z(h)) for r, h in pf], 16, 'abraj_kaca_mahkota', cx=cx, cy=cy, phase=ph, cap=False)
    for k in range(8):
        a = ph + AP.TAU * k / 8; c, s = math.cos(a), math.sin(a); V = []
        for r, h in pf:
            V += [(cx + c * (r + o) - s * u, cy + s * (r + o) + c * u, z(h)) for u, o in ((-0.42, -0.2), (-0.34, 0.75), (0.34, 0.75), (0.42, -0.2))]
        C.add(V, [(i * 4 + j, i * 4 + j + 1, i * 4 + j + 5, i * 4 + j + 4) for i in range(len(pf) - 1) for j in range(3)], ['abraj_emas', 'abraj_lampu_rusuk', 'abraj_emas'] * (len(pf) - 1))
    C.lathe([(7.0, z(528.4)), (7.7, z(529.2)), (7.9, z(530.4)), (7.7, z(531.6)), (6.2, z(532.2)), (4.0, z(532.2))], 16, 'abraj_emas', cx=cx, cy=cy)
    # ribbed spire 532-577: eight slender columns flanking a dark core, narrowing in the middle then flaring
    ps = [(6.4, 532.0), (6.0, 537.0), (5.4, 545.0), (4.95, 554.0), (4.8, 561.0), (5.0, 566.0), (5.7, 570.5), (6.2, 572.4)]
    C.lathe([(r * 0.72, z(h)) for r, h in ps], 12, 'abraj_perunggu_tua', cx=cx, cy=cy, cap=False)
    for k in range(8):
        a = AP.TAU * k / 8; c, s = math.cos(a), math.sin(a); V = []; m = 6
        for r, h in ps:
            q = 0.20 * r; V += [(cx + c * (r - q) + q * math.cos(b) * c - q * math.sin(b) * s, cy + s * (r - q) + q * math.cos(b) * s + q * math.sin(b) * c, z(h)) for b in (AP.TAU * i / m for i in range(m))]
        C.add(V, [(i * m + j, i * m + (j + 1) % m, i * m + (j + 1) % m + m, i * m + j + m) for i in range(len(ps) - 1) for j in range(m)], 'abraj_emas', smooth=True)
    for h in (545.0, 558.5):
        r = 5.45 if h < 550 else 4.95; C.lathe([(r * 0.8, z(h - 0.8)), (r * 1.10, z(h - 0.4)), (r * 1.10, z(h + 0.4)), (r * 0.8, z(h + 0.8))], 16, 'abraj_emas', cx=cx, cy=cy, cap=False)
    C.lathe([(4.6, z(572.0)), (6.4, z(572.8)), (6.6, z(573.8)), (6.0, z(574.6)), (3.4, z(575.4)), (2.0, z(576.4)), (1.5, z(577.4))], 16, 'abraj_emas', cx=cx, cy=cy)
    S = bulan_sabit(z(GB.SPIRE_TOP)); C.merge(S, cx + 0.7, cy)
    B.merge(C, CX, CY)


def jarum(coll, g, t_in):
    """Two hands on every visible clock face. The time shown follows the film clock (lib/sun.clock) within ±25 minutes and slows towards
    the end: 16:47 (67.5 s) -> 17:51 (80 s); the long hand turns at most 1 revolution per 8 s of film."""
    K = [(67.5, 16 * 60 + 47), (70.0, 17 * 60 + 4), (72.5, 17 * 60 + 18), (75.0, 17 * 60 + 31), (77.5, 17 * 60 + 42), (80.0, 17 * 60 + 51)]
    assert all(abs(m - sun.clock(t)) < 26 for t, m in K)
    def bentuk(L, w, ekor, y):
        B = AP.Bag(); B.plate([(-w * 0.55, -ekor), (w * 0.55, -ekor), (w, L * 0.62), (0.0, L), (-w, L * 0.62)], y, y + 0.25, 'abraj_jam_tanda'); return B
    out = []
    for nm, L, w, ek, y, per in (('jam', 12.2, 1.25, 3.0, 0.3, 720.0), ('menit', 17.6, 0.85, 4.0, 0.65, 60.0)):
        B = bentuk(L, w, ek, y)
        if nm == 'menit':
            B.plate(AP.lingkar(1.5, 16), y, y + 0.45, 'abraj_emas')
        me = B.mesh('abraj_jarum_' + nm)
        for nx, ny, d in SISI:
            if not tampak(CX + nx * d, CY + ny * d, nx, ny):
                continue
            ob = bpy.data.objects.new(f'abraj_jarum_{nm}_{"UTSB"[[(0, 1), (1, 0), (0, -1), (-1, 0)].index((nx, ny))]}', me); coll.objects.link(ob)
            ob.location = (CX + nx * (d + 0.9) - (0.5 if ny else 0.0), CY + ny * (d + 0.9) + (0.3 if nx else 0.0), g + JAM_Z)
            # local +x is on the LEFT of an observer standing in front of the clock face: clockwise = negative rotation about +y... (computed)
            rz = math.atan2(ny, nx) - PI / 2; ob.rotation_mode = 'XYZ'; ob.rotation_euler = (0.0, 0.0, rz)
            for t, m in K:
                ob.rotation_euler[1] = -AP.TAU * m / per; ob.keyframe_insert('rotation_euler', index=1, frame=era.frame(t))
            era.span(ob, t_in=t_in, mode_in='grow', dur_in=0.17); out.append(ob)
    return out


def lampu(coll, g):
    """Crown floodlights: warm from the clock terrace, faint greenish white on the bulb and spire, gold on the crescent."""
    HG, SJ, EM = (1.0, 0.76, 0.50), (0.72, 1.0, 0.74), (1.0, 0.74, 0.36)
    L = []
    for x in (-27.6, 26.6): L.append(((x, 31.0, 417.5), (x, 25.0, 456.0), HG, 9000.0, 62))
    for y in (-18.0, 18.6): L.append(((39.3, y, 417.5), (33.5, y, 456.0), HG, 7000.0, 62))
    for x in (-19.0, 18.0): L.append(((x, 25.6, 471.2), (x * 0.6, 14.0, 494.0), HG, 2600.0, 80))
    for y in (-15.0, 15.0): L.append(((35.0, y, 471.2), (18.0, y * 0.5, 494.0), HG, 2600.0, 80))
    for x, y in ((26.8, 27.2), (34.6, 19.7), (-27.8, 27.2), (34.6, -19.1)):                 # corner turrets
        L.append(((x, y, 470.6), (x + (-1.5 if x > 30 else 0.0), y - (1.5 if y > 25 else 0.0), 497.0), HG, 1500.0, 60))
    for a in (20, 65, 110):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        L.append(((14.4 * c - 0.7, 14.4 * s, 513.4), (7.5 * c - 0.7, 7.5 * s, 525.0), SJ, 520.0, 80))
        L.append(((9.6 * c - 0.7, 9.6 * s, 531.5), (4.0 * c - 0.7, 4.0 * s, 552.0), SJ, 2200.0, 50))
    for x in (-7.0, 6.0): L.append(((x, 13.0, 573.0), (x * 0.4, 0.0, 588.0), EM, 2600.0, 75))
    for k, (p, q, col, W, sud) in enumerate(L):
        ld = bpy.data.lights.new(f'abraj_sorot_{k:02d}', 'SPOT'); ld.color = col; ld.spot_size = math.radians(sud); ld.spot_blend = 0.7; ld.shadow_soft_size = 0.8
        ob = bpy.data.objects.new(ld.name, ld); coll.objects.link(ob); ob.location = (CX + p[0], CY + p[1], g + p[2])
        d = [q[i] - p[i] for i in range(3)]
        ob.rotation_mode = 'QUATERNION'; ob.rotation_quaternion = mathutils.Vector(d).to_track_quat('-Z', 'Y')
        ld.energy = 0.0; ld.keyframe_insert('energy', frame=era.frame(NIGHT[0])); ld.energy = W; ld.keyframe_insert('energy', frame=era.frame(NIGHT[1]))
        for f, v in ((NIGHT[0] - 1 / era.FPS, True), (NIGHT[0], False)):
            ob.hide_render = v; ob.keyframe_insert('hide_render', frame=era.frame(f))
        for fc in era._fcurves(ob.animation_data.action):
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    return len(L)


def build(scene):
    coll = geo.coll(NAME); g = float(terrain.height(*GB.CENTER)); rnd = random.Random(SEED)
    purwa = AP.Purwa(); P = GB.parts(); obs = []
    shaft, hotels, crowns = [], [], []
    for p in P:                                                             # grouping of greybox.abraj.build
        _, ring, mh, h = p; c = GB._centroid(ring); dc = math.dist(c, GB.CENTER)
        if mh < 1.0 and h <= 90: continue
        if dc < 60 and h > 300:
            if h <= GB.SHAFT_TOP: shaft.append(p)
        elif mh >= 200: crowns.append((c, ring, mh, h))
        else: hotels.append((c, ring, mh, h))
    tahap = []
    # 1. podium 65.0-66.0
    T = AP.Tahap(purwa, 'abraj_podium', CX, CY, g - 0.5); podium(T, g, rnd); # canopy terraces on the deck follow afterwards
    tahap.append((T, T0, T0 + 1.5, lambda t: 80.5 * _s(t, T0, 1.0) + 18.5 * _s(t, T0 + 0.75, 0.75), 10.0))
    # 2. six hotel towers 65.6-67.6 (grey-box order: tallest first)
    hotels.sort(key=lambda it: (-(it[3] - it[2]), it[0][0]))
    for k, (c, ring, mh, h) in enumerate(hotels):
        R = AP.bersih(ring); luar = [q for q in crowns if math.dist(q[0], c) < 40]; H = max([h] + [q[3] for q in luar])
        T = AP.Tahap(purwa, f'abraj_menara_{k}', c[0], c[1], g + mh); zt = g + H - (13.6 if not luar else 12.6)
        n = round((zt - g - mh) / 60.0); sab = [g + mh + (zt - 9.0 - g - mh) * i / n for i in range(1, n)]
        fasad(T, R, g + mh, zt, Gaya(sabuk=sab, huni=rnd.uniform(0.20, 0.34)), rnd)
        if luar:                                                          # outer towers: crown widens with curved sides (OSM 222-232 m)
            Rm = AP.bersih(max(luar, key=lambda q: len(q[1]))[1], 0.3)
            mahkota(T, geser(Rm, 0.2), zt, g + H + 3.0, rnd, kaya=False)
        else:
            mahkota(T, R, zt, g + H, rnd)
        ti = T0 + 0.6 + 0.12 * k; tahap.append((T, ti, ti + 1.4, lambda t, a=ti, b=H - mh: b * _s(t, a, 1.4), 16.0))
    # 3. Clock Tower: shaft 66.2-67.5, then clock, spire, and crescent 67.45-68.0
    T = AP.Tahap(purwa, 'abraj_jam_batang', CX, CY, g + 80.0); batang(T, g, shaft, rnd)
    tahap.append((T, T0 + 1.2, T0 + 2.5, lambda t: (GB.SHAFT_TOP - 80.0) * _s(t, T0 + 1.2, 1.3), 18.0))
    T = AP.Tahap(purwa, 'abraj_jam_atas', CX, CY, g + 416.5 - 0.7); atas_jam(T, g, rnd); tahap.append((T, T0 + 2.45, T0 + 3.0, _puncak_jam, 14.0))
    grup = (AP.grup_mesh(), AP.grup_instans(purwa.coll)); ninst = tri = 0
    for T, a, b, f, w in tahap:
        obs += T.emit(coll, grup, a, b, f, w); ninst += len(T.pts); tri += T.B.tris()
    ob = jarum(coll, g, T0 + 2.8); nl = lampu(coll, g)
    ut = sum(purwa.tri.values()); it = sum(purwa.tri[n] * sum(1 for T, *_ in tahap for p in T.pts if p[5] == i) for n, i in purwa.id.items())
    print(f'[abraj] {len(P)} OSM parts; {len(tahap)} stages, {len(obs)} objects + {len(ob)} hands + {nl} floodlights; prototypes {len(purwa.id)}; '
          f'unique triangles {tri + ut} (mesh {tri}, prototypes {ut}); {ninst} instances = {it} instanced triangles', flush=True)
