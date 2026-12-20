"""Arkade masjid kotak abu-abu (dtk 22-80): masjid Abbasiyah, tambahan Dar al-Nadwa dan Bab Ibrahim, pembangunan
ulang Utsmani dengan kubah kecil, menara 1 -> 4 -> 7, cincin tiang lampu mataf, lantai kerikil dan jalur batu
(BRIEF bagian 2, 4, 5, 7, 10, 13).

Denah dari lib/plan.py (ABBASID, DAR_NADWA, BAB_IBRAHIM, OTTOMAN), semua dalam sumbu masjid (u, v) lalu
plan.to_world. Satu "cincin" = dinding luar + petak serambi (grid baris x bay) di sekeliling halaman.
  Abbasiyah : tiang marmer, lengkung bulat sejajar muka halaman, atap datar, dinding batu.
              al-Mansur dtk 22-24 (barat dan utara, menara barat laut dtk 23), al-Mahdi dtk 24-26 (timur dan
              selatan, 3 menara bermahkota bergerigi +-dtk 25). Pertumbuhan menunggu rumah modul early tenggelam
              (rumus jadwal early disalin di _clear_abb). Tambahan utara dtk 26,0, barat dtk 26,6.
  Utsmani   : dtk 30-34 sektor demi sektor dari barat, menyusur utara dan selatan, berakhir di timur: Abbasiyah
              tenggelam, Utsmani tumbuh (lantai serambi lebih tinggi dari halaman, tiang, lengkung runcing, atap),
              lalu satu kubah per petak tumbuh berurutan. Serambi Utsmani tetap sampai dtk 80; tambahan utara dan
              barat hilang dtk 51,6 (lahan galeri Saudi), menara Utsmani dtk 52-53.
Pintu timur Abbasiyah (v -8,8) dan lorong lebar di depannya dibiarkan terbuka untuk jalur kamera dtk 30,5-31,6.
Dibuat dengan susunan verteks langsung (tanpa ribuan objek sementara), dikelompokkan per (t_in, t_out).

Angka bertanda C (perkiraan beralasan): baris serambi Abbasiyah 5,0 m, bay 4,2-4,4 m, tiang 5 m, atap 8,6 m,
dinding 9,4 m; Utsmani lantai serambi 0,6 m, lengkung runcing sampai +-8,2 m, atap 9,1 m, kubah r 2,15 m,
dinding 10 m (sedikit berlekuk); menara Abbasiyah 28-32 m, Utsmani 38-44 m; tiang lampu tiap +-7 m pada elips
27 x 25 m.
"""
import math, random
import bpy, bmesh
from lib import era, plan
from lib.mats import M, PALETTE

NAME = 'arcades'
SEED = 7541
Q = 0.1                                   # langkah waktu pengelompokan objek (detik film)

A, O = plan.ABBASID, plan.OTTOMAN
DN, BI = plan.DAR_NADWA, plan.BAB_IBRAHIM

AB = dict(wall_t=1.4, wall_h=9.4, aisle=5.0, bay=4.2, col_r=0.30, col_top=5.0, imp=0.8, spring=5.4,
          band_top=8.0, band_t=0.6, roof_t=0.6, floor=0.0, arch='round', band_mat='plaster', roof_mat='plaster',
          wall_mat='stone_yellow', noise=0.0, gate_w=4.4, gate_apex=7.0, gate_top=11.4)
OT = dict(wall_t=1.6, wall_h=10.0, aisle=O['bay'], bay=O['bay'], col_r=0.36, col_top=4.9, imp=0.9, spring=5.4,
          band_top=8.6, band_t=0.7, roof_t=0.5, floor=0.6, arch='pointed', band_mat='stone_yellow',
          roof_mat='plaster', wall_mat='stone_yellow', noise=0.45, gate_w=4.4, gate_apex=7.8, gate_top=12.2,
          drum_h=0.45, dome_gap=0.45)

T_ABB_OUT = 0.45                          # Abbasiyah tenggelam
T_OTT_IN, D_OTT_IN = 0.5, 0.55            # Utsmani tumbuh T+0,5 selama 0,55
T_DOME, D_DOME, T_ROW = 1.1, 0.3, 0.06    # kubah mulai T+1,1, tiap baris ke luar +0,06
T_ANNEX_OUT = 51.6                        # tambahan Utsmani utara/barat hilang sebelum galeri Saudi (dtk 52)
T_COURT, T_FLOOR_OUT = 31.0, 55.0         # lantai kerikil, jalur, oval mataf; marmer terrain mulai dtk 55
T_LAMP_IN, T_LAMP_OUT = 32.4, 55.5        # tiang lampu: tumbuh 32,4, tenggelam 55,5-56,0


def L(u, v):
    return plan.to_world(u, v)


def T_rebuild(u, v):
    """Detik sektor (u, v) diganti Utsmani: 30,0 di barat -> 32,2 di timur, utara dan selatan bersamaan."""
    th = math.atan2(v / 95.0, u / 75.0)
    return O['t0'] + 2.2 * (1 - abs(th) / math.pi)


def _q(t, step=Q):
    return None if t is None else round(round(t / step) * step, 3)


# ---------------------------------------------------------------- penampung mesh

def _area(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


class MB:
    """Kumpulan verteks/muka dunia dengan nama bahan per muka."""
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

    def dome(self, x, y, r, z0, mat, seg=10, rings=4):
        verts, faces = [], []
        for k in range(rings):
            a = 0.5 * math.pi * k / rings; rr = r * math.cos(a); z = z0 + r * math.sin(a)
            verts += [(x + rr * math.cos(2 * math.pi * i / seg), y + rr * math.sin(2 * math.pi * i / seg), z)
                      for i in range(seg)]
        verts.append((x, y, z0 + r)); top = len(verts) - 1
        for k in range(rings - 1):
            for i in range(seg):
                a0, a1 = k * seg + i, k * seg + (i + 1) % seg
                faces.append((a0, a1, a1 + seg, a0 + seg))
        b = (rings - 1) * seg
        faces += [(b + i, b + (i + 1) % seg, top) for i in range(seg)]
        faces.append(tuple(range(seg - 1, -1, -1)))
        self._add(verts, faces, mat)

    def band(self, a, b, outline, thick, mat):
        """Pelat tegak dari titik dunia a ke b; outline [(s, z)] dengan s jarak dari a."""
        dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy)
        ux, uy = dx / ln, dy / ln; nx, ny = -uy * thick / 2, ux * thick / 2
        n = len(outline)
        verts = [(a[0] + ux * s + nx, a[1] + uy * s + ny, z) for s, z in outline]
        verts += [(a[0] + ux * s - nx, a[1] + uy * s - ny, z) for s, z in outline]
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        self._add(verts, faces, mat)

    def bar(self, a, b, w, z0, z1, mat):
        """Kotak ramping dari titik dunia a ke b, lebar w."""
        dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * w / 2, dx / ln * w / 2
        self.prism([(a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny), (a[0] + nx, a[1] + ny)],
                   z0, z1, mat)


def _arch_curve(s0, s1, zs, rise, kind, n=6):
    """Titik lengkung dari kaki kanan (s1) lewat puncak ke kaki kiri (s0)."""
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


def _band_outline(ln, zs, zt, wa, wb, kind):
    s0, s1 = wa, ln - wb; h = (s1 - s0) / 2
    rise = min(h * (1.25 if kind == 'pointed' else 1.0), zt - zs - 0.35)
    pts = [(0.0, zt), (ln, zt), (ln, zs)] + _arch_curve(s0, s1, zs, rise, kind) + [(0.0, zs)]
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-4 or abs(p[1] - out[-1][1]) > 1e-4:
            out.append(p)
    if abs(out[0][0] - out[-1][0]) < 1e-4 and abs(out[0][1] - out[-1][1]) < 1e-4:
        out.pop()
    return out


class Groups:
    """MB per (label, t_in, t_out, dur_in, dur_out, base_z) -> satu objek bermasa hidup sama."""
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
            nm = f'{label}_{t_in:05.2f}' + ('' if t_out is None else f'_{t_out:05.2f}')
            ob = _make(nm, self.d[k], coll, bz)
            era.span(ob, t_in, t_out, 'grow', 'sink', di, do)
            out.append(ob)
        return out


_local_mats = {}

def _mat(name):
    if name in PALETTE:
        return M(name)
    if name not in _local_mats or _local_mats[name].name not in bpy.data.materials:
        col, rough = {'gravel': ((0.62, 0.56, 0.45), 0.95), 'lamp_glass': ((0.90, 0.86, 0.72), 0.4)}[name]
        col = tuple(c ** 2.2 for c in col)
        m = bpy.data.materials.new('gb_arcades_' + name); m.use_nodes = True
        bsdf = m.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = (*col, 1); bsdf.inputs['Roughness'].default_value = rough
        m.diffuse_color = (*col, 1)
        _local_mats[name] = m
    return _local_mats[name]


def _make(name, mb, coll, base_z=0.0):
    xs = [p[0] for p in mb.v]; ys = [p[1] for p in mb.v]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - cx, y - cy, z - base_z) for x, y, z in mb.v], [], mb.f)
    names = list(dict.fromkeys(mb.m)); idx = {n: i for i, n in enumerate(names)}
    for n in names:
        me.materials.append(_mat(n))
    me.polygons.foreach_set('material_index', [idx[n] for n in mb.m])
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free(); me.update()
    ob = bpy.data.objects.new(name, me); ob.location = (cx, cy, base_z)
    coll.objects.link(ob)
    return ob


# ---------------------------------------------------------------- cincin serambi

def _lines(a, b, n_a, n_b, aisle, bay, n_mid=None):
    ls = [a + i * aisle for i in range(n_a + 1)]
    ca, cb = ls[-1], b - n_b * aisle
    n = n_mid or max(1, round((cb - ca) / bay)); s = (cb - ca) / n
    ls += [ca + k * s for k in range(1, n + 1)] + [cb + i * aisle for i in range(1, n_b + 1)]
    return ls, ca, cb


def ring(G, R):
    """R: style ('abb'/'ott'), u0 u1 v0 v1 (muka dalam dinding / garis tempel), rows {W,E,S,N}, walls (sisi
    berdinding), gates [(sisi, posisi, apex)], n_u/n_v (jumlah bay halaman), omit(u, v) (tiang yang ditiadakan),
    t(u, v) -> kunci Groups bangunan, td(u, v, baris) -> kunci kubah (atau None)."""
    D = AB if R['style'] == 'abb' else OT
    rows, walls = R['rows'], R['walls']
    ul, ca_u, cb_u = _lines(R['u0'], R['u1'], rows['W'], rows['E'], D['aisle'], D['bay'], R.get('n_u'))
    vl, ca_v, cb_v = _lines(R['v0'], R['v1'], rows['S'], rows['N'], D['aisle'], D['bay'], R.get('n_v'))
    nu, nv = len(ul) - 1, len(vl) - 1
    omit = R.get('omit') or (lambda u, v: False)
    eps = 1e-3

    def ring_cell(i, j):
        if i < 0 or j < 0 or i >= nu or j >= nv:
            return False
        uc, vc = (ul[i] + ul[i + 1]) / 2, (vl[j] + vl[j + 1]) / 2
        return not (ca_u < uc < cb_u and ca_v < vc < cb_v)

    ext_w = D['wall_t'] / 2 + (0.1 if D['noise'] else 0.0)
    ext = {s: (ext_w if s in walls else 0.0) for s in 'WESN'}
    z_roof0, z_roof1 = D['band_top'], D['band_top'] + D['roof_t']
    # petak: atap (+ lantai serambi Utsmani) dan kubah
    for i in range(nu):
        for j in range(nv):
            if not ring_cell(i, j):
                continue
            uc, vc = (ul[i] + ul[i + 1]) / 2, (vl[j] + vl[j + 1]) / 2
            u0 = ul[i] - (ext['W'] if i == 0 else 0); u1 = ul[i + 1] + (ext['E'] if i == nu - 1 else 0)
            v0 = vl[j] - (ext['S'] if j == 0 else 0); v1 = vl[j + 1] + (ext['N'] if j == nv - 1 else 0)
            mb = G.mb(*R['t'](uc, vc))
            mb.rect(u0, u1, v0, v1, z_roof0, z_roof1, D['roof_mat'])
            if D['floor'] > 0:
                mb.rect(u0, u1, v0, v1, 0.0, D['floor'], 'stone_yellow')
            if R.get('td'):
                rw = [int((ca_u - uc) / D['aisle'])] if uc < ca_u else []
                rw += [int((uc - cb_u) / D['aisle'])] if uc > cb_u else []
                rw += [int((ca_v - vc) / D['aisle'])] if vc < ca_v else []
                rw += [int((vc - cb_v) / D['aisle'])] if vc > cb_v else []
                md = G.mb(*R['td'](uc, vc, max(rw) if rw else 0))
                r = min(ul[i + 1] - ul[i], vl[j + 1] - vl[j]) / 2 - D['dome_gap']
                x, y = L(uc, vc)
                md.cyl(x, y, r, z_roof1, z_roof1 + D['drum_h'], 'dome_white', seg=8, phase=math.radians(plan.ROT + 22.5))
                md.dome(x, y, r, z_roof1 + D['drum_h'], 'dome_white')
                R.setdefault('_domes', [0])[0] += 1
    # tiang
    col = {}
    for i in range(1, nu):
        for j in range(1, nv):
            if not any(ring_cell(i - a, j - b) for a in (0, 1) for b in (0, 1)):
                continue
            u, v = ul[i], vl[j]
            if omit(u, v):
                continue
            col[(i, j)] = True
            mb = G.mb(*R['t'](u, v)); x, y = L(u, v)
            mb.cyl(x, y, D['col_r'], D['floor'], D['col_top'], 'marble', seg=8)
            mb.boxc(u, v, D['imp'], D['imp'], D['col_top'], D['spring'], D['band_mat'])
    # lengkung: per garis, deret ruas yang bersambung, tumpuan = tiang atau dinding
    def arches(fixed, along, n_along, is_u_line):
        for fi in range(1, len(fixed) - 1):
            c = fixed[fi]
            if R['style'] == 'abb' and not (c <= (ca_u if is_u_line else ca_v) + eps or c >= (cb_u if is_u_line else cb_v) - eps):
                continue
            run = []
            for k in range(n_along + 1):
                if k < n_along:
                    a1, a2 = ((fi - 1, k), (fi, k)) if is_u_line else ((k, fi - 1), (k, fi))
                    has = ring_cell(*a1) or ring_cell(*a2)
                else:
                    has = False
                if has:
                    run.append(k)
                elif run:
                    nodes = list(range(run[0], run[-1] + 2)); run = []
                    sup = [k2 for k2 in nodes if k2 in (0, n_along) or col.get((fi, k2) if is_u_line else (k2, fi))]
                    for p, q in zip(sup, sup[1:]):
                        sa, sb = along[p], along[q]
                        wa = 0.15 if p == 0 else D['imp'] / 2
                        wb = 0.15 if q == n_along else D['imp'] / 2
                        if p == 0:
                            sa -= 0.15
                        if q == n_along:
                            sb += 0.15
                        a = L(c, sa) if is_u_line else L(sa, c); b = L(c, sb) if is_u_line else L(sb, c)
                        mid = (c, (sa + sb) / 2) if is_u_line else ((sa + sb) / 2, c)
                        G.mb(*R['t'](*mid)).band(a, b, _band_outline(sb - sa, D['spring'], D['band_top'], wa, wb, D['arch']),
                                                  D['band_t'], D['band_mat'])
    arches(ul, vl, nv, True)
    arches(vl, ul, nu, False)
    _walls(G, R, D, ul, vl)
    R['_grid'] = (ul, vl, ca_u, cb_u, ca_v, cb_v)
    return R


def _snap(lines, pos):
    cs = [(a + b) / 2 for a, b in zip(lines, lines[1:])]
    return min(cs, key=lambda c: abs(c - pos))


def _walls(G, R, D, ul, vl):
    t, h = D['wall_t'], D['wall_h']; walls = R['walls']
    rnd = random.Random(R.get('seed', SEED))
    for side in walls:
        if side in 'WE':
            c = R['u0'] - t / 2 if side == 'W' else R['u1'] + t / 2
            a0 = R['v0'] - (t if 'S' in walls else 0); a1 = R['v1'] + (t if 'N' in walls else 0)
            P = (lambda s, off, c=c, sg=(-1 if side == 'W' else 1): (c + sg * off, s))
            lines = vl
        else:
            c = R['v0'] - t / 2 if side == 'S' else R['v1'] + t / 2
            a0, a1 = R['u0'], R['u1']
            P = (lambda s, off, c=c, sg=(-1 if side == 'S' else 1): (s, c + sg * off))
            lines = ul
        ph1, ph2 = rnd.uniform(0, 6.3), rnd.uniform(0, 6.3); amp = D['noise']; span = a1 - a0

        def noise(s, ph1=ph1, ph2=ph2, amp=amp, a0=a0, span=span):
            if not amp:
                return 0.0
            x = (s - a0) / span
            return amp * math.sqrt(max(0.0, math.sin(math.pi * x))) * (0.6 * math.sin(2 * math.pi * s / 53 + ph1) + 0.4 * math.sin(2 * math.pi * s / 19 + ph2))
        gates = [(_snap(lines, g[1]), g[2], g[3] if len(g) > 3 else D['gate_w']) for g in R.get('gates', []) if g[0] == side]
        pw = 1.3
        cuts = sorted((g - gw / 2 - pw, g + gw / 2 + pw) for g, _, gw in gates)
        # potongan dinding (tiap <= 6 m) di luar bukaan pintu
        segs, s = [], a0
        for c0, c1 in cuts + [(a1, a1)]:
            if c0 > s + 0.05:
                n = max(1, math.ceil((c0 - s) / 6.0))
                segs += [(s + (c0 - s) * k / n, s + (c0 - s) * (k + 1) / n) for k in range(n)]
            s = max(s, c1)
        for s0, s1 in segs:
            p = [P(s0, noise(s0) - t / 2), P(s1, noise(s1) - t / 2), P(s1, noise(s1) + t / 2), P(s0, noise(s0) + t / 2)]
            G.mb(*R['t'](*P((s0 + s1) / 2, 0))).prism([L(*q) for q in p], 0.0, h, D['wall_mat'])
        for g, apex, gw in gates:
            mb = G.mb(*R['t'](*P(g, 0))); off = noise(g); top = D['gate_top']
            for q0, q1 in ((g - gw / 2 - pw, g - gw / 2), (g + gw / 2, g + gw / 2 + pw)):
                p = [P(q0, off - t / 2 - 0.4), P(q1, off - t / 2 - 0.4), P(q1, off + t / 2 + 0.4), P(q0, off + t / 2 + 0.4)]
                mb.prism([L(*q) for q in p], 0.0, top, D['wall_mat'])
            rise = gw / 2 * (1.25 if D['arch'] == 'pointed' else 1.0)
            ol = _band_outline(gw, apex - rise, top, 0.0, 0.0, D['arch'])
            mb.band(L(*P(g - gw / 2, off)), L(*P(g + gw / 2, off)), ol, t + 0.6, D['wall_mat'])


# ---------------------------------------------------------------- jadwal

def _clear_abb(u, v, reach=7.0):
    """Detik terakhir rumah modul early di sekitar titik ini (+-reach m, setengah ukuran rumah) mulai tenggelam
    (rumus early._schedule: sektor al-Mansur 60-250 derajat, radial 46-116 m, jitter dan pembulatan 0,2)."""
    best = 0.0
    for du in (-reach, 0.0, reach):
        for dv in (-reach, 0.0, reach):
            uu, vv = u + du, v + dv
            ang = math.degrees(math.atan2(vv, uu)) % 360
            t0 = A['t_mansur'] if 60 <= ang <= 250 else A['t_mahdi']
            f = min(1.0, max(0.0, (math.hypot(uu, vv) - 46) / 70))
            best = max(best, min(t0 + 1.4, t0 + 1.4 * f + 0.2))
    return best


def _abb_main_in(u, v, ca_u, cb_u):
    """Urutan bangun Abbasiyah: barat S->U, utara B->T (al-Mansur); timur U->S, selatan T->B (al-Mahdi),
    tidak sebelum rumah di titik itu setengah tenggelam."""
    fv = (v - A['v0']) / (A['v1'] - A['v0'])
    if u <= ca_u + 1e-3:
        t = A['t_mansur'] + 0.8 * fv
    elif u >= cb_u - 1e-3:
        t = A['t_mahdi'] + 0.9 * (1 - fv)
    else:
        fu = (u - ca_u) / (cb_u - ca_u)
        t = A['t_mansur'] + 0.75 + 0.55 * fu if v > 0 else A['t_mahdi'] + 0.85 + 0.45 * (1 - fu)
    return max(t, _clear_abb(u, v) + 0.25)


def _abb_key(t_in, u, v, dur_in=0.7):
    return ('abbasiyah', _q(t_in), _q(T_rebuild(u, v)), dur_in, T_ABB_OUT)


def _ott_key(u, v, t_out=None, label='utsmani'):
    return (label, _q(_q(T_rebuild(u, v)) + T_OTT_IN), t_out, D_OTT_IN, 0.6)


def _dome_key(u, v, row, t_out=None, label='kubah'):
    return (label, _q(_q(T_rebuild(u, v)) + T_DOME + T_ROW * row, 0.05), t_out, D_DOME, 0.25, OT['band_top'] + OT['roof_t'])


# ---------------------------------------------------------------- menara

def minaret_abb(mb, u, v, H):
    mb.boxc(u, v, 5.4, 5.4, 0.0, 10.2, 'stone_yellow')
    mb.boxc(u, v, 3.8, 3.8, 10.2, H - 4.2, 'stone_yellow')
    mb.boxc(u, v, 4.9, 4.9, H - 4.2, H - 3.8, 'plaster')
    for k in range(4):                                     # mahkota bergerigi: 4 gigi per sisi
        s = -1.95 + 1.3 * k
        for du, dv in ((s, -2.2), (s, 2.2), (-2.2, s), (2.2, s)):
            mb.boxc(u + du, v + dv, 0.55, 0.55, H - 3.8, H - 2.9, 'plaster')
    mb.boxc(u, v, 2.4, 2.4, H - 3.8, H - 1.1, 'stone_yellow')
    x, y = L(u, v)
    mb.cyl(x, y, 1.5, H - 1.1, H, 'plaster', seg=4, r1=0.0, phase=math.radians(plan.ROT + 45))


def minaret_ott(mb, u, v, H):
    x, y = L(u, v); ph = math.radians(plan.ROT + 22.5)
    mb.boxc(u, v, 4.8, 4.8, 0.0, 11.0, 'stone_yellow')
    mb.cyl(x, y, 2.5, 11.0, 12.6, 'stone_yellow', seg=8, phase=ph)
    z1, z2, z3 = 0.58 * H, 0.80 * H, 0.885 * H
    mb.cyl(x, y, 1.6, 12.6, z1, 'plaster', seg=12)
    mb.cyl(x, y, 2.45, z1, z1 + 0.55, 'stone_yellow', seg=12)
    mb.cyl(x, y, 1.35, z1 + 0.55, z2, 'plaster', seg=12)
    mb.cyl(x, y, 2.1, z2, z2 + 0.45, 'stone_yellow', seg=12)
    mb.cyl(x, y, 1.1, z2 + 0.45, z3, 'plaster', seg=12)
    mb.cyl(x, y, 1.3, z3, H, 'stone_dark', seg=12, r1=0.0)


def _one(name, coll, fn, *a):
    mb = MB(); fn(mb, *a); return _make(name, mb, coll)


# ---------------------------------------------------------------- pelataran Utsmani

def _ellipse_r(rx, ry, ang):
    return 1.0 / math.sqrt((math.cos(ang) / rx) ** 2 + (math.sin(ang) / ry) ** 2)


def _in_poly(p, poly):
    x, y = p; ins = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            ins = not ins
    return ins


def _dist_poly(p, poly):
    if _in_poly(p, poly):
        return 0.0
    best = 1e9
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy))
    return best


def _zamzam_poly():
    """Tapak bangunan Zamzam modul kaaba (8 x 8 m, 21 m arah 100 derajat, diputar 56,3 derajat)."""
    zx, zy = 21 * math.sin(math.radians(100)), 21 * math.cos(math.radians(100))
    r = math.radians(56.3); c, s = math.cos(r), math.sin(r)
    return [(zx + px * c - py * s, zy + px * s + py * c) for px, py in ((-4, -4), (4, -4), (4, 4), (-4, 4))]


def court(coll, grid, gates):
    ul, vl, ca_u, cb_u, ca_v, cb_v = grid
    objs = []
    # lantai kerikil halaman (lebih rendah dari lantai serambi 0,6 m)
    mb = MB(); mb.rect(ca_u, cb_u, ca_v, cb_v, 0.0, 0.035, 'gravel')
    objs.append((_make('halaman_kerikil', mb, coll), T_COURT, T_FLOOR_OUT, 0.4))
    # oval mataf batu
    RX, RY = 26.0, 24.0
    mb = MB(); mb.prism(plan.ellipse(RX, RY, n=48, c=(0.0, 0.0)), 0.0, 0.06, 'marble')
    objs.append((_make('mataf_oval_utsmani', mb, coll), T_COURT, T_FLOOR_OUT, 0.4))
    # jalur batu dari tepi mataf ke pintu-pintu (berakhir di tepi lantai serambi)
    k0 = plan.to_local(0.0, 0.0); mb = MB()
    for side, pos, _ in gates:
        if side == 'E':
            end = (cb_u, _snap(vl, pos))
        elif side == 'W':
            end = (ca_u, _snap(vl, pos))
        elif side == 'N':
            end = (_snap(ul, pos), cb_v)
        else:
            end = (_snap(ul, pos), ca_v)
        du, dv = end[0] - k0[0], end[1] - k0[1]; ln = math.hypot(du, dv)
        r0 = _ellipse_r(RX, RY, math.atan2(dv, du)) - 0.5
        st = (k0[0] + du / ln * r0, k0[1] + dv / ln * r0)
        mb.bar(L(*st), L(*end), 3.0, 0.0, 0.05, 'plaster')
    objs.append((_make('jalur_batu', mb, coll), T_COURT, T_FLOOR_OUT, 0.4))
    # cincin tiang lampu: tiang ramping, batang penghubung, lampu kaca kecil
    zz = _zamzam_poly(); RXL, RYL = 27.3, 25.3
    n = 24; mb = MB(); posts = []
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n
        p = plan.to_world(RXL * math.cos(a), RYL * math.sin(a), c=(0.0, 0.0))
        posts.append(None if _dist_poly(p, zz) < 1.2 else p)
    for k, p in enumerate(posts):
        if p is None:
            continue
        mb.cyl(p[0], p[1], 0.08, 0.0, 4.3, 'stone_dark', seg=6)
        q = posts[(k + 1) % n]
        if q is not None:
            mb.bar(p, q, 0.07, 3.95, 4.03, 'stone_dark')
            for f in (0.33, 0.67):
                lx, ly = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                mb.cyl(lx, ly, 0.13, 3.45, 3.95, 'lamp_glass', seg=6)
    lamp = _make('tiang_lampu_mataf', mb, coll)
    era.span(lamp, T_LAMP_IN, T_LAMP_OUT, 'grow', 'sink', 0.8, 0.5)
    for ob, ti, to, d in objs:
        era.span(ob, ti, to, 'grow', 'pop', d, 0.0)
    return [lamp] + [o[0] for o in objs]


# ---------------------------------------------------------------- build

def build(scene):
    coll = bpy.data.collections.get(NAME) or bpy.data.collections.new(NAME)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    rnd = random.Random(SEED)
    G = Groups()
    ab, ot = AB, OT

    # --- Abbasiyah utama
    def abb_t_main(u, v):
        return _abb_key(_abb_main_in(u, v, -54.6, 54.6), u, v)
    vgap = -81.6 + 18 * (163.2 / 37)                       # tiang yang ditiadakan: lorong pintu timur
    R_abb = ring(G, dict(style='abb', u0=A['u0'] + ab['wall_t'], u1=A['u1'] - ab['wall_t'],
                         v0=A['v0'] + ab['wall_t'], v1=A['v1'] - ab['wall_t'],
                         rows=dict(W=3, E=3, S=3, N=3), n_u=26, n_v=37, walls='WESN',
                         gates=[('E', -8.8, 9.3, 6.0), ('E', 45.0, AB['gate_apex']), ('W', 0.0, AB['gate_apex']),
                                ('N', 2.0, AB['gate_apex']), ('S', 2.0, AB['gate_apex'])],
                         omit=lambda u, v: u > 50 and abs(v - vgap) < 0.05, t=abb_t_main, seed=SEED + 1))
    # --- tambahan Abbasiyah: Dar al-Nadwa (utara, dtk 26,0) dan Bab Ibrahim (barat, dtk 26,6)
    ring(G, dict(style='abb', u0=DN['u0'] + ab['wall_t'], u1=DN['u1'] - ab['wall_t'], v0=DN['v0'], v1=DN['v1'] - ab['wall_t'],
                 rows=dict(W=2, E=2, S=2, N=2), walls='WEN', gates=[('N', 0.0, AB['gate_apex'])],
                 t=lambda u, v: _abb_key(DN['t'] + 0.5 * (u - DN['u0']) / (DN['u1'] - DN['u0']), u, v, 0.5), seed=SEED + 2))
    ring(G, dict(style='abb', u0=BI['u0'] + ab['wall_t'], u1=BI['u1'], v0=BI['v0'] + ab['wall_t'], v1=BI['v1'] - ab['wall_t'],
                 rows=dict(W=1, E=1, S=1, N=1), walls='WSN', gates=[('W', 0.0, AB['gate_apex'])],
                 t=lambda u, v: _abb_key(BI['t'] + 0.5 * (v - BI['v0']) / (BI['v1'] - BI['v0']), u, v, 0.5), seed=SEED + 3))

    # --- Utsmani utama: 150 x 190, 4 baris di timur, 3 di sisi lain
    ot_gates = [('E', -8.0, OT['gate_apex']), ('E', 45.0, OT['gate_apex']), ('N', 0.0, OT['gate_apex']),
                ('N', 45.0, OT['gate_apex']), ('W', 0.0, OT['gate_apex']), ('W', -55.0, OT['gate_apex']),
                ('S', 30.0, OT['gate_apex']), ('S', -30.0, OT['gate_apex'])]
    R_ott = dict(style='ott', u0=O['u0'] + ot['wall_t'], u1=O['u1'] - ot['wall_t'], v0=O['v0'] + ot['wall_t'],
                 v1=O['v1'] - ot['wall_t'], rows=dict(W=O['rows_other'], E=O['rows_east'], S=O['rows_other'], N=O['rows_other']),
                 walls='WESN', gates=ot_gates, t=lambda u, v: _ott_key(u, v), td=lambda u, v, r: _dome_key(u, v, r), seed=SEED + 4)
    ring(G, R_ott)
    # --- tambahan versi Utsmani (menempel dinding Utsmani), hilang sebelum galeri Saudi
    to_s, to_d = T_ANNEX_OUT + 0.25, T_ANNEX_OUT
    R_dn = ring(G, dict(style='ott', u0=DN['u0'] + ot['wall_t'], u1=DN['u1'] - ot['wall_t'], v0=O['v1'], v1=DN['v1'] - ot['wall_t'],
                        rows=dict(W=2, E=2, S=2, N=2), walls='WEN', gates=[('N', 0.0, OT['gate_apex'])],
                        t=lambda u, v: _ott_key(u, v, to_s, 'utsmani_tambahan'),
                        td=lambda u, v, r: _dome_key(u, v, r, to_d, 'kubah_tambahan'), seed=SEED + 5))
    R_bi = ring(G, dict(style='ott', u0=BI['u0'] + ot['wall_t'], u1=O['u0'], v0=BI['v0'] + ot['wall_t'], v1=BI['v1'] - ot['wall_t'],
                        rows=dict(W=1, E=1, S=1, N=1), walls='WSN', gates=[('W', 0.0, OT['gate_apex'])],
                        t=lambda u, v: _ott_key(u, v, to_s, 'utsmani_tambahan'),
                        td=lambda u, v, r: _dome_key(u, v, r, to_d, 'kubah_tambahan'), seed=SEED + 6))
    G.emit(coll)

    # --- menara: 1 (dtk 23) -> 4 (dtk 25) -> 5 (dtk 27) -> diganti Utsmani saat sektornya dibangun ulang -> 7 (dtk 38)
    MIN = [  # nama, posisi Abbasiyah, t_in Abbasiyah, posisi Utsmani, t_in Utsmani (None = ikut pembangunan ulang)
        ('barat_laut', (A['u0'], A['v1']), 23.0, (O['u0'], O['v1']), None),
        ('timur_laut', (A['u1'], A['v1']), 24.5, (O['u1'], O['v1']), None),
        ('tenggara', (A['u1'], A['v0']), 25.0, (O['u1'], O['v0']), None),
        ('barat_daya', (A['u0'], A['v0']), 25.5, (O['u0'], O['v0']), None),
        ('ziyada', (DN['u1'], DN['v1']), 27.0, (DN['u1'], DN['v1']), None),
        ('timur', None, None, (O['u1'], -48.0), 35.5),
        ('utara', None, None, (-52.0, O['v1']), 38.0),
    ]
    for k, (nm, pa, ta, po, to) in enumerate(MIN):
        tr = _q(T_rebuild(*po))
        if pa:
            ob = _one('menara_abbasiyah_' + nm, coll, minaret_abb, pa[0], pa[1], rnd.uniform(28.0, 32.0))
            era.span(ob, ta, tr, 'grow', 'sink', 0.8, T_ABB_OUT)
        ob = _one('menara_utsmani_' + nm, coll, minaret_ott, po[0], po[1], rnd.uniform(38.0, 44.0))
        t_out = T_ANNEX_OUT if nm == 'ziyada' else 52.0 + 0.2 * k
        era.span(ob, to if to else tr + 0.6, t_out, 'grow', 'sink', 1.0 if not to else 1.2, 0.6)

    # --- halaman Utsmani: kerikil, oval mataf, jalur, tiang lampu
    court(coll, R_ott['_grid'], [g for g in ot_gates if (g[0], g[1]) in
                                 (('E', -8.0), ('E', 45.0), ('N', 0.0), ('W', 0.0), ('S', 30.0), ('S', -30.0))])
    n_dome = R_ott['_domes'][0]
    print(f'[arcades] kubah Utsmani utama {n_dome}, tambahan {R_dn["_domes"][0] + R_bi["_domes"][0]}', flush=True)
