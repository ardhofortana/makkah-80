"""Bahan kualitas final (tahap 4) untuk Cycles. Dipanggil oleh lib.mats.M(nama) saat MODE 'final':

    from detail.materials import F;  F('sand')      # -> bpy.types.Material, atau None bila nama tidak dikenal

Satu bahan per nama (disimpan di _cache dan ditandai properti 'makkah_final'); dibuat ulang bila sudah dihapus.
Semua tekstur prosedural (noise, voronoi, bata, gelombang sinus) dengan node Bump, tanpa displacement sungguhan dan
tanpa berkas gambar. Warna dasar = palet lib.mats.PALETTE (sRGB^2,2 -> linear, seperti mats.py); variasi tekstur
dijaga supaya rata-rata albedo tetap dekat palet (tampilan tahap 3 dikunci dengan palet itu).

Nama palet (lib.mats.PALETTE)
    rock           batuan bukit: diorit cokelat-gelap lapuk dengan bercak abu-abu kehijauan, retakan berdebu cokelat,
                   debu pasir di permukaan datar (normal dunia), relief bump 2-3 m untuk bukit jauh
    sand           tanah pelataran 630-abad 16: pasir padat terinjak, kerikil halus campur (gelap, terang, kemerahan),
                   lekuk jejak kaki lewat bump, butir halus
    stone_dark     dinding batu setempat abu-abu gelap berspesi lumpur (batu tak beraturan, sebagian Syumaisi)
    stone_yellow   batu Syumaisi kuning kemerahan, blok pahat (ashlar)
    plaster        plester/kapur putih tulang-krem: belang, kotoran mengalir ke bawah, kaki dinding kotor, sedikit
                   plester lepas memperlihatkan batu/lumpur, permukaan atas lebih pucat
    mud            dinding lumpur: plester lumpur dengan jerami, sebagian terkikis memperlihatkan bata lumpur; atap
                   datar: lumpur pucat terpanggang matahari dengan retak susut
    wood           kayu kasar lapuk (kurma, akasia): serat memanjang, retak serat, abu-abu perak di bagian lapuk
    marble         marmer putih berurat abu-abu tipis, poles setengah (kekasaran 0,2-0,35)
    dome_white     plester kapur kubah: putih sedikit kusam, kotoran tipis
    saudi_stone    batu buatan krem-abu: panel 1,2 x 0,6 m dengan nat halus, variasi per panel
    modern         fasad beton/plester modern krem-abu, noda aliran halus
    modern_dark    kaca gelap/logam: panel dengan rangka aluminium (1,5 x 3,5 m), pantulan agak kabur
    asphalt        aspal: agregat halus, tambalan lebih gelap/terang
    kiswah_stripe  kain bergaris Yaman: garis mendatar merah-cokelat, krem samar, cokelat tua; kain dari gulungan
                   0,9 m yang dijahit (fase garis bergeser per gulungan), tenunan dan kilau kain
    kiswah_white   kain putih tak dicelup (linen/katun), sedikit hangat; tenunan, benang tebal tipis, kilau
    kiswah_red     brokat merah dengan pola belah ketupat samar (hanya beda kilau, abstrak)
    kiswah_black   sutra hitam, kilau sutra, kepar diagonal halus (tanpa pola menyerupai huruf)
    gold           emas (logam): kisi belah ketupat + lingkaran + bulatan timbul, alur sedikit kusam. Ornamen
                   murni geometris, tidak pernah berbentuk huruf
    kaaba_stone    batu Ka'bah: blok abu-abu bergranit berlapis-lapis (tinggi lapis 0,46 m), nat tipis
    crowd_white    kain ihram/katun putih: variasi putih-krem per figur, kilau kain, ujung bawah berdebu
    crowd_mixed    busana abad ke-7 campuran: wol/bulu unta krem-beige-cokelat, nila, merah oker, kuning oker,
                   abu; ±12% figur memakai kain bergaris merah-kuning (garis mendatar). Warna dipilih per figur
    crowd_dark     kain gelap (bulu kambing hitam, arang, cokelat tua, nila tua) per figur
    pigeon         merpati abu-abu kebiruan, bintik bulu, variasi per ekor; atribut opsional 'bulu' (lihat bawah)
    lamp_warm      lampu hangat, emisi 6 (semantik kekuatan emisi sama dengan palet)
    lamp_green     lampu hijau, emisi 8
    water          air gelap, riak halus, kekasaran 0,08

Nama tambahan (boleh dipanggil langsung lewat F)
    packed_earth   tanah padat lorong dan lantai rumah: lebih cokelat dan rata dari 'sand', sedikit kerikil
    gravel         kerikil rapat dan lebih besar, abu-abu kecokelatan
    mudbrick       bata lumpur jemur terbuka (±90% bata terlihat), jerami, tepi bata terkikis, spesi lumpur
    dry_stone      dinding batu kering tanpa spesi: celah gelap dan dalam
    palm_wood      batang kurma: serat kasar memanjang dan cincin bekas pelepah tiap ±12 cm
    palm_frond     pelepah/daun kurma kering (atap, pagar): helai memanjang, cokelat jerami ke abu-abu
    teak           jati (Umayyah, rawashin): serat halus, cokelat hangat; sebagian objek lapuk abu-abu atau
                   bercat hijau pudar yang mengelupas (dipilih per objek)
    rope           tali serat kurma: pilinan diagonal, cokelat jerami
    linen          linen tak dicelup: putih hangat, tenunan dan benang tebal-tipis, kilau
    wool           wol tak dicelup: krem sampai cokelat per objek, kilau berbulu

Konvensi untuk modul lain
    - Koordinat tekstur = koordinat LOKAL objek (meter), jadi pola ikut objek yang bergerak/berskala. Pola digeser
      per objek/instans dengan Object Info -> Random (dan Random Per Island untuk arsitektur yang digabung), jadi
      instans yang sama tidak tampak kembar.
    - 'col_var' (float 0-1, opsional): atribut titik/muka mesh ATAU atribut instans Geometry Nodes. Bila ada dan > 0,
      menggantikan Object Info -> Random sebagai pemilih warna per instans (crowd_*, linen, wool, teak, pigeon,
      palm_frond). Nilai 0 atau tidak ada -> Random. Pakai nilai di (0, 1], misalnya 0,001 + 0,998 * acak.
    - Kotor di kaki dinding / ujung bawah kain memakai Z lokal objek (asal objek di dasar, aturan greybox).
    - Dinding: pola batu/bata dipetakan dengan (u, v) = (jarak mendatar sepanjang dinding, Z lokal) dari normal
      objek, jadi bekerja untuk dinding dengan arah apa pun tanpa UV; muka datar (|nz| > 0,7) memakai (x, y) lokal.
    - KISWAH: garis 'kiswah_stripe' MENDATAR mengikuti koordinat V. Bila mesh punya peta UV aktif yang tidak nol,
      dipakai UV dalam METER: U = jarak keliling Ka'bah (m), V = tinggi kain (m, ke atas). Tanpa UV dipakai
      (u dinding, Z lokal objek). Untuk kain yang disimulasi (berubah bentuk) buat UV meter supaya garis tidak
      berenang. Gulungan kain 0,9 m (V), menerus sepanjang keliling; pola garis berulang per gulungan. Kain lain (kiswah_white/red/black,
      linen, wool, crowd_*) memakai aturan UV/objek yang sama untuk tenunan.
    - Serat kayu/pelepah/tali mengikuti sumbu Z lokal objek. Untuk balok mendatar beri properti objek
      ob['serat'] = (1, 0, 0) (atau atribut instans 'serat', vektor arah serat dalam koordinat lokal).
    - 'pigeon': atribut warna opsional 'bulu' (FLOAT_COLOR/BYTE_COLOR di titik atau sudut): R = kepala dan leher
      (lebih gelap + kilau hijau-ungu tipis lewat thin film), G = garis hitam sayap dan pita ujung ekor,
      B = kaki merah muda. Tanpa atribut: tubuh abu-abu kebiruan rata.
    - 'gold' memakai (u, v) dinding dengan sel ornamen 0,25 m.
"""
import math

import bpy

from lib.mats import PALETTE

VERSION = 1
_cache = {}
TAU = 2.0 * math.pi


def lin(c):
    """sRGB (seperti palet) -> linear, sama dengan lib.mats."""
    return tuple(x ** 2.2 for x in c)


def pal(name):
    return lin(PALETTE[name][0])


# ----------------------------------------------------------------------------- pembangun node

class _T:
    """Pembantu kecil untuk merangkai node bahan."""

    def __init__(self, m):
        self.mat = m
        self.nt = m.node_tree
        self.nt.nodes.clear()
        self.L = self.nt.links
        self._c = {}

    # dasar
    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
            return
        if sock.type == 'RGBA':
            v = tuple(v) + (1.0,) if len(v) == 3 else tuple(v)
        elif sock.type == 'VECTOR' and isinstance(v, (int, float)):
            v = (v, v, v)
        sock.default_value = v

    def node(self, typ, ins=None, **props):
        n = self.nt.nodes.new(typ)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (ins or {}).items():
            self.put(n.inputs[k], v)
        return n

    # matematika
    def m(self, op, a, b=0.0, c=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.put(n.inputs[0], a); self.put(n.inputs[1], b)
        if c is not None:
            self.put(n.inputs[2], c)
        return n.outputs[0]

    def add(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.m('ADD', out, x)
        return out

    def mul(self, a, b):
        return self.m('MULTIPLY', a, b)

    def mad(self, a, k, c):
        """a * k + c"""
        return self.m('MULTIPLY_ADD', a, k, c)

    def v(self, op, a, b=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs[3], scale)
        return n.outputs[1] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs[0]

    def sep(self, vec):
        n = self.node('ShaderNodeSeparateXYZ'); self.put(n.inputs[0], vec)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(self, x, y, z=0.0):
        n = self.node('ShaderNodeCombineXYZ')
        self.put(n.inputs[0], x); self.put(n.inputs[1], y); self.put(n.inputs[2], z)
        return n.outputs[0]

    def mr(self, val, a, b, c=0.0, d=1.0, smooth=False, clamp=True):
        """Map range a..b -> c..d (a > b boleh, terbalik)."""
        n = self.node('ShaderNodeMapRange', clamp=clamp, interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR')
        self.put(n.inputs[0], val)
        for i, x in zip((1, 2, 3, 4), (a, b, c, d)):
            self.put(n.inputs[i], x)
        return n.outputs[0]

    def ss(self, val, a, b):
        """smoothstep dari a (0) ke b (1)."""
        return self.mr(val, a, b, smooth=True)

    def mix(self, fac, a, b, blend='MIX'):
        n = self.node('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True)
        self.put(n.inputs[0], fac); self.put(n.inputs[6], a); self.put(n.inputs[7], b)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        self.put(n.inputs[0], fac); self.put(n.inputs[2], a); self.put(n.inputs[3], b)
        return n.outputs[0]

    def mixv(self, fac, a, b):
        n = self.node('ShaderNodeMix', data_type='VECTOR', clamp_factor=True)
        self.put(n.inputs[0], fac); self.put(n.inputs[4], a); self.put(n.inputs[5], b)
        return n.outputs[1]

    def cmul(self, col, f):
        return self.v('MULTIPLY', col, f)

    def ramp(self, fac, stops, interp='LINEAR'):
        n = self.node('ShaderNodeValToRGB'); self.put(n.inputs[0], fac)
        cr = n.color_ramp; cr.interpolation = interp
        while len(cr.elements) > 1:
            cr.elements.remove(cr.elements[-1])
        cr.elements[0].position = stops[0][0]; cr.elements[0].color = tuple(stops[0][1]) + (1.0,)
        for p, c in stops[1:]:
            e = cr.elements.new(p); e.color = tuple(c) + (1.0,)
        return n.outputs[0]

    # tekstur
    def noise(self, vec, scale, detail=2.0, rough=0.5, dist=0.0, dims='3D', lac=2.0):
        n = self.node('ShaderNodeTexNoise', noise_dimensions=dims)
        self.put(n.inputs['Vector'], vec)
        self.put(n.inputs['Scale'], scale); self.put(n.inputs['Detail'], detail)
        self.put(n.inputs['Roughness'], rough); self.put(n.inputs['Distortion'], dist)
        self.put(n.inputs['Lacunarity'], lac)
        return n

    def vor(self, vec, scale, feature='F1', dims='3D', rand=1.0):
        n = self.node('ShaderNodeTexVoronoi', voronoi_dimensions=dims, feature=feature)
        self.put(n.inputs['Vector'], vec); self.put(n.inputs['Scale'], scale)
        self.put(n.inputs['Randomness'], rand)
        return n

    def white(self, vec):
        n = self.node('ShaderNodeTexWhiteNoise', noise_dimensions='3D'); self.put(n.inputs['Vector'], vec)
        return n

    def brick(self, vec, w, h, mortar, c1, c2, cm, smooth=0.2, bias=0.0, offset=0.5):
        n = self.node('ShaderNodeTexBrick', offset=offset, offset_frequency=2, squash=1.0, squash_frequency=2)
        self.put(n.inputs['Vector'], vec)
        for k, val in (('Color1', c1), ('Color2', c2), ('Mortar', cm), ('Scale', 1.0), ('Mortar Size', mortar),
                       ('Mortar Smooth', smooth), ('Bias', bias), ('Brick Width', w), ('Row Height', h)):
            self.put(n.inputs[k], val)
        return n

    def bump(self, h, dist=1.0, strength=1.0, normal=None):
        n = self.node('ShaderNodeBump')
        self.put(n.inputs['Height'], h); self.put(n.inputs['Distance'], dist)
        self.put(n.inputs['Strength'], strength); self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    # masukan bersama (sekali per bahan)
    def _once(self, key, fn):
        if key not in self._c:
            self._c[key] = fn()
        return self._c[key]

    def tc(self):
        return self._once('tc', lambda: self.node('ShaderNodeTexCoord'))

    def P(self):
        """Koordinat lokal objek (meter)."""
        return self.tc().outputs['Object']

    def Nobj(self):
        """Normal dalam ruang objek."""
        return self.tc().outputs['Normal']

    def geo(self):
        return self._once('geo', lambda: self.node('ShaderNodeNewGeometry'))

    def Nw(self):
        return self.geo().outputs['Normal']

    def Pw(self):
        return self.geo().outputs['Position']

    def rnd(self):
        return self._once('obi', lambda: self.node('ShaderNodeObjectInfo')).outputs['Random']

    def isl(self):
        return self.geo().outputs['Random Per Island']

    def var(self):
        """Pemilih variasi per instans 0-1: atribut 'col_var' (> 0) bila ada, selain itu Object Info Random."""
        def mk():
            ag = self.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='col_var').outputs['Factor']
            ai = self.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='col_var').outputs['Factor']
            cv = self.add(ag, ai)
            has = self.m('GREATER_THAN', cv, 1e-4)
            return self.mixf(has, self.rnd(), self.m('FRACT', cv))
        return self._once('var', mk)

    def jit(self, P, amt=37.0, island=False):
        """Geser koordinat per objek/instans (dan per pulau mesh) supaya pola tidak kembar."""
        r = self.rnd()
        if island:
            r = self.add(r, self.mul(self.isl(), 0.731))
        off = self.v('MULTIPLY', self.comb(r, self.m('FRACT', self.mul(r, 7.31)), self.m('FRACT', self.mul(r, 3.17))),
                     (amt, amt * 1.37, amt * 0.71))
        return self.v('ADD', P, off)

    def wall_uv(self, P, N=None):
        """(u, v, 0): u = jarak mendatar sepanjang dinding, v = Z; muka datar -> (x, y)."""
        N = N if N is not None else self.Nobj()
        nx, ny, nz = self.sep(N)
        t = self.v('NORMALIZE', self.comb(self.mul(ny, -1.0), nx, 0.0))
        u = self.v('DOT_PRODUCT', P, t)
        px, py, pz = self.sep(P)
        flat = self.m('GREATER_THAN', self.m('ABSOLUTE', nz), 0.7)
        return self.comb(self.mixf(flat, u, px), self.mixf(flat, pz, py), 0.0)

    def has_uv(self):
        def mk():
            uv = self.node('ShaderNodeUVMap').outputs['UV']
            return uv, self.m('GREATER_THAN', self.v('LENGTH', uv), 1e-6)
        return self._once('uv', mk)

    def cloth_uv(self):
        """UV aktif (meter) bila ada, selain itu (u dinding, Z lokal)."""
        def mk():
            uv, has = self.has_uv()
            return self.mixv(has, self.wall_uv(self.P()), uv)
        return self._once('cuv', mk)

    def fiber(self, P, along, across):
        """Koordinat anisotrop: skala 'along' sepanjang arah serat, 'across' melintang.
        Arah serat = properti objek / atribut instans 'serat', bawaan Z lokal."""
        a = self.node('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='serat').outputs['Vector']
        ai = self.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='serat').outputs['Vector']
        d0 = self.v('ADD', a, ai)
        has = self.m('GREATER_THAN', self.v('LENGTH', d0), 1e-3)
        d = self.v('NORMALIZE', self.mixv(has, (0.0, 0.0, 1.0), d0))
        al = self.v('DOT_PRODUCT', P, d)
        cross = self.v('SUBTRACT', P, self.v('SCALE', d, scale=al))
        q = self.v('ADD', self.v('SCALE', cross, scale=across), self.v('SCALE', d, scale=self.mul(al, along)))
        return q, al

    def near(self, d0, d1):
        """1 dekat kamera -> 0 jauh (jarak pandang d0..d1 m): memudarkan detail di bawah ukuran piksel (moire).
        Urutan argumen bebas: jarak yang lebih kecil selalu dianggap sisi dekat."""
        d0, d1 = min(d0, d1), max(d0, d1)
        cam = self._once('cam', lambda: self.node('ShaderNodeCameraData'))
        return self.ss(cam.outputs['View Distance'], d1, d0)

    def tint(self, c, k=0.5):
        """Rona kilau kain: warna c dinormalkan ke kanal terbesar, dicampur putih (k = bagian warna)."""
        r, g, b = self.sep(c)
        mx = self.m('MAXIMUM', self.m('MAXIMUM', r, g), self.m('MAXIMUM', b, 1e-4))
        return self.mix(k, (1.0, 1.0, 1.0), self.v('DIVIDE', c, mx))

    def ground_fac(self, P, h=0.6, nz=None):
        """1 di kaki objek (Z lokal 0) -> 0 pada tinggi h (dengan tepi bergelombang)."""
        _, _, pz = self.sep(P)
        if nz is not None:
            pz = self.add(pz, self.mul(self.m('SUBTRACT', nz, 0.5), h * 0.6))
        return self.ss(pz, h, 0.0)

    def out(self, base, rough, normal=None, metal=0.0, spec=0.5, sheen=0.0, sheen_r=0.5, sheen_tint=None,
            emit=None, emit_s=0.0, coat=0.0, film=None, ior=1.5):
        b = self.node('ShaderNodeBsdfPrincipled')
        self.put(b.inputs['Base Color'], base); self.put(b.inputs['Roughness'], rough)
        self.put(b.inputs['Metallic'], metal); self.put(b.inputs['Specular IOR Level'], spec)
        self.put(b.inputs['IOR'], ior)
        if normal is not None:
            self.put(b.inputs['Normal'], normal)
        if sheen:
            self.put(b.inputs['Sheen Weight'], sheen); self.put(b.inputs['Sheen Roughness'], sheen_r)
            self.put(b.inputs['Sheen Tint'], sheen_tint or (1.0, 1.0, 1.0))
        if emit is not None:
            self.put(b.inputs['Emission Color'], emit); self.put(b.inputs['Emission Strength'], emit_s)
        if coat:
            self.put(b.inputs['Coat Weight'], coat)
        if film is not None:
            self.put(b.inputs['Thin Film Thickness'], film)
        o = self.node('ShaderNodeOutputMaterial', target='ALL')
        self.L.new(b.outputs[0], o.inputs['Surface'])
        return b


# ----------------------------------------------------------------------------- tanah

def _ground(t, base, warm, peb_den, peb_scale, peb_size, foot, rough, grain_amp=1.0, und=0.02):
    """Pasir/tanah padat/kerikil. 2D di XY lokal (lantai datar)."""
    P = t.P()
    Pj = t.jit(P, 41.0)
    a_f = t.noise(Pj, 0.13, detail=3, rough=0.55, dims='2D').outputs[0]     # bercak ±8 m (warna saja)
    n_t = t.noise(Pj, 0.55, detail=1, rough=0.5, dims='2D').outputs[0]
    trod = t.ss(n_t, 0.42, 0.66)                                             # bagian yang lebih sering diinjak
    # kerikil: sel voronoi, hanya sebagian sel berisi batu
    vg = t.vor(Pj, peb_scale, 'F1', dims='2D')
    cr, cg, cb = t.sep(vg.outputs['Color'])
    rad = t.mad(cg, peb_size * 0.8, peb_size * 0.45)                         # jari-jari dalam satuan sel
    q = t.m('DIVIDE', vg.outputs['Distance'], rad)
    dome = t.m('SQRT', t.m('MAXIMUM', t.m('SUBTRACT', 1.0, t.mul(q, q)), 0.0))
    present = t.m('LESS_THAN', cr, peb_den)
    peb = t.mul(dome, present)
    pm = t.ss(peb, 0.05, 0.3)
    # butir halus dan jejak kaki
    nF = t.noise(P, 260.0, detail=1, rough=0.6, dims='2D').outputs[0]
    Pf = t.v('MULTIPLY', P, (1.0, 2.3, 1.0))
    vf = t.vor(Pf, 2.3, 'F1', dims='2D', rand=0.85)
    dimple = t.mul(t.ss(vf.outputs['Distance'], 0.30, 0.06), t.mad(trod, 0.8, 0.2))
    h = t.add(t.mul(peb, t.mul(rad, 0.55 / peb_scale)),
              t.mul(t.m('SUBTRACT', nF, 0.5), 0.0022 * grain_amp),
              t.mul(dimple, -0.011 * foot),
              t.mul(t.m('SUBTRACT', n_t, 0.5), und))
    nrm = t.bump(h, 1.0)
    # albedo
    c = t.mix(t.ss(a_f, 0.5, 0.8), lin(base), lin(warm))
    c = t.cmul(c, t.mad(a_f, 0.26, 0.87))
    c = t.cmul(c, t.mad(trod, -0.07, 1.0))
    c = t.cmul(c, t.mad(nF, 0.22, 0.89))
    pc = t.ramp(cb, [(0.0, lin((0.29, 0.27, 0.25))), (0.40, lin((0.42, 0.39, 0.35))),
                     (0.70, lin((0.55, 0.51, 0.45))), (0.88, lin((0.47, 0.35, 0.27)))], 'CONSTANT')
    pc = t.cmul(pc, t.mad(nF, 0.3, 0.85))
    pc = t.mix(0.25, pc, c)                                                  # kerikil berdebu
    c = t.mix(pm, c, pc)
    r = t.mixf(pm, t.mad(trod, -0.06, rough), 0.72)
    t.out(c, r, nrm, spec=0.4)


def m_sand(t):
    _ground(t, PALETTE['sand'][0], (0.57, 0.44, 0.31), peb_den=0.20, peb_scale=26.0, peb_size=0.36, foot=1.0,
            rough=0.95)


def m_packed_earth(t):
    _ground(t, (0.50, 0.41, 0.30), (0.53, 0.40, 0.28), peb_den=0.08, peb_scale=30.0, peb_size=0.33, foot=0.6,
            rough=0.92, grain_amp=0.7, und=0.012)


def m_gravel(t):
    _ground(t, (0.49, 0.44, 0.38), (0.52, 0.44, 0.35), peb_den=0.70, peb_scale=17.0, peb_size=0.42, foot=0.25,
            rough=0.9, grain_amp=1.2)


# ----------------------------------------------------------------------------- batuan bukit

def m_rock(t):
    P = t.jit(t.P(), 53.0, island=True)
    a = t.noise(P, 0.022, detail=3, rough=0.55).outputs[0]                   # bercak ±45 m (warna saja)
    b = t.noise(P, 0.38, detail=4, rough=0.62).outputs[0]                    # relief ±2,5 m
    nc = t.noise(P, 1.1, detail=3, rough=0.6).outputs[0]                     # retak = garis isi noise (murah)
    nF = t.noise(P, 9.0, detail=2, rough=0.6).outputs[0]
    crack = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', nc, 0.5)), 0.008, 0.0), t.ss(b, 0.38, 0.6))
    _, _, nz = t.sep(t.Nw())
    flat = t.mul(t.ss(nz, 0.74, 0.94), t.mad(a, 0.7, 0.3))
    c = t.ramp(b, [(0.30, lin((0.17, 0.17, 0.16))), (0.46, lin((0.26, 0.27, 0.245))),
                   (0.58, lin((0.32, 0.28, 0.23))), (0.72, lin((0.37, 0.31, 0.25)))])
    c = t.mix(t.ss(a, 0.35, 0.7), t.cmul(c, 0.92), t.cmul(c, 1.08))         # lapuk cokelat vs segar
    c = t.cmul(c, t.mad(nF, 0.4, 0.8))
    c = t.mix(t.mul(crack, 0.6), c, lin((0.40, 0.32, 0.23)))                # debu cokelat di celah
    c = t.mix(t.mul(flat, 0.6), c, lin((0.46, 0.37, 0.28)))                # debu pasir di permukaan datar
    h = t.add(t.mul(b, 0.9), t.mul(nF, 0.03), t.mul(crack, -0.04))
    nrm = t.bump(h, 1.0)
    r = t.mixf(flat, t.mad(nF, 0.1, 0.84), 0.95)
    t.out(c, r, nrm, spec=0.45)

def _mud(t, cover, brick_c=(0.50, 0.41, 0.30), brick_c2=(0.39, 0.315, 0.235)):
    """Lumpur: cover = ambang plester (makin tinggi makin banyak bata terlihat)."""
    P0 = t.P()
    P = t.jit(P0, 29.0, island=True)
    _, _, nz = t.sep(t.Nobj())
    top = t.ss(t.m('ABSOLUTE', nz), 0.6, 0.85)
    e = t.noise(P, 0.9, detail=3, rough=0.6).outputs[0]                      # erosi plester, bercak besar
    nM = t.noise(P, 3.5, detail=3, rough=0.6).outputs[0]                     # olesan tangan, permukaan bata
    uv = t.wall_uv(P)
    uv = t.v('ADD', uv, t.v('MULTIPLY', t.comb(t.m('SUBTRACT', nM, 0.5), t.m('SUBTRACT', e, 0.5), 0.0),
                            (0.05, 0.05, 0.0)))                              # lapis bergelombang, tepi terkikis
    br = t.brick(uv, 0.36, 0.115, 0.024, lin(brick_c), lin(brick_c2), lin((0.40, 0.32, 0.24)), smooth=0.9, bias=0.0)
    gf = t.ground_fac(P0, 0.55, e)
    expose = t.ss(e, cover + 0.05, cover - 0.05)
    expose = t.mul(t.m('MAXIMUM', expose, t.mul(gf, 0.6)), t.m('SUBTRACT', 1.0, top))
    nS = t.noise(P, 20.0, detail=1, rough=0.5).outputs[0]
    straw = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', nS, 0.5)), 0.016, 0.005), t.ss(nM, 0.5, 0.62))
    vc = t.vor(uv, 2.6, 'DISTANCE_TO_EDGE', dims='2D')
    crack = t.mul(t.ss(vc.outputs['Distance'], 0.035, 0.0), t.mad(top, 0.7, 0.25))
    crack = t.mul(crack, t.ss(e, 0.25, 0.55))
    mortar = t.ss(br.outputs['Factor'], 0.2, 0.8)
    plaster = t.mix(t.ss(t.add(e, t.mul(nM, 0.5)), 0.55, 1.05), pal('mud'), lin((0.54, 0.45, 0.34)))
    plaster = t.mix(top, plaster, lin((0.53, 0.44, 0.33)))
    plaster = t.cmul(plaster, t.mad(nM, 0.3, 0.85))
    bc = t.cmul(br.outputs['Color'], t.mad(nM, 0.36, 0.82))
    c = t.mix(expose, plaster, bc)
    c = t.mix(t.mul(straw, 0.75), c, lin((0.66, 0.56, 0.37)))
    c = t.cmul(c, t.mad(crack, -0.45, 1.0))
    c = t.mix(t.mul(gf, 0.45), c, t.cmul(c, lin((0.62, 0.58, 0.55))))
    h = t.add(t.mul(expose, t.add(t.mul(mortar, -0.016), -0.008)),
              t.mul(e, 0.012), t.mul(nM, 0.007), t.mul(crack, -0.004))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(expose, 0.93, 0.96), nrm, spec=0.4)


def m_mud(t):
    _mud(t, 0.43)


def m_mudbrick(t):
    _mud(t, 0.68)


def _stone_wall(t, gap_c, gap_w, gap_d, base_scale=1.0):
    """Dinding batu tak beraturan: voronoi anisotrop pada (u, v) dinding."""
    P0 = t.P()
    P = t.jit(P0, 23.0, island=True)
    uv = t.v('MULTIPLY', t.wall_uv(P), (3.0 * base_scale, 4.6 * base_scale, 1.0))
    nw = t.noise(uv, 0.9, detail=1, rough=0.5, dims='2D')
    uv = t.v('ADD', uv, t.v('SCALE', t.v('SUBTRACT', nw.outputs[1], 0.5), scale=0.55))   # batu tak beraturan
    v1 = t.vor(uv, 1.0, 'F1', dims='2D')
    v2 = t.vor(uv, 1.0, 'DISTANCE_TO_EDGE', dims='2D')
    e = v2.outputs['Distance']
    nS = t.noise(P, 7.0, detail=3, rough=0.65).outputs[0]
    gw = t.mul(t.mad(nw.outputs[0], 1.2, 0.4), gap_w)                       # lebar nat berubah-ubah
    joint = t.ss(e, gw, t.mul(gw, 0.3))
    joint = t.m('MAXIMUM', joint, t.ss(v1.outputs['Distance'], 0.40, 0.52))  # sudut batu membulat
    bulge = t.ss(e, 0.0, 0.14)
    cr, cg, _ = t.sep(v1.outputs['Color'])
    sc = t.ramp(cr, [(0.0, lin((0.20, 0.19, 0.18))), (0.30, pal('stone_dark')), (0.62, lin((0.28, 0.27, 0.25))),
                     (0.86, lin((0.26, 0.26, 0.24))), (0.95, lin((0.40, 0.33, 0.25)))], 'CONSTANT')
    sc = t.cmul(sc, t.mad(cg, 0.24, 0.88))
    sc = t.cmul(sc, t.mad(nS, 0.5, 0.75))
    sc = t.mix(t.mul(t.ss(nS, 0.45, 0.3), 0.5), sc, lin((0.36, 0.30, 0.23)))   # debu di lekuk batu
    c = t.mix(joint, sc, lin(gap_c))
    gf = t.ground_fac(P0, 0.5, nS)
    c = t.mix(t.mul(gf, 0.4), c, t.cmul(c, lin((0.75, 0.68, 0.60))))
    h = t.add(t.mul(bulge, 0.02), t.mul(nS, 0.018), t.mul(joint, -gap_d))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(joint, 0.86, 0.95), nrm, spec=0.45)


def m_stone_dark(t):
    _stone_wall(t, (0.30, 0.25, 0.19), 0.07, 0.025)


def m_dry_stone(t):
    _stone_wall(t, (0.08, 0.07, 0.06), 0.055, 0.05, base_scale=0.9)


def _plaster(t, base, dirt=1.0, streak=1.0, spall=1.0, rough=0.88):
    P0 = t.P()
    P = t.jit(P0, 31.0, island=True)
    _, _, nz = t.sep(t.Nobj())
    up = t.ss(nz, 0.6, 0.9)
    vert = t.m('SUBTRACT', 1.0, t.ss(t.m('ABSOLUTE', nz), 0.5, 0.8))
    a = t.noise(P, 0.5, detail=3, rough=0.6).outputs[0]                      # belang besar
    Ps = t.v('MULTIPLY', P, (1.0, 1.0, 0.08))
    n2 = t.noise(Ps, 3.0, detail=3, rough=0.55).outputs[0]                   # noda mengalir (memanjang Z)
    streaks = t.mul(t.mul(t.mul(t.ss(n2, 0.52, 0.72), vert), streak), t.ss(a, 0.35, 0.6))
    gf = t.mul(t.ground_fac(P0, 0.9, a), dirt)
    sp = t.mul(t.ss(a, 0.75, 0.79), spall)                                   # plester lepas (puncak belang)
    nf = t.noise(P, 80.0, detail=1, rough=0.6).outputs[0]
    c = t.cmul(lin(base), t.mad(a, 0.14, 0.98))
    c = t.mix(t.mul(t.ss(n2, 0.35, 0.65), 0.5), c, t.cmul(c, lin((1.0, 0.96, 0.90))))
    c = t.mix(t.mul(streaks, 0.45), c, t.cmul(c, lin((0.80, 0.77, 0.73))))
    c = t.mix(t.mul(up, 0.5), c, t.cmul(c, 1.06))
    c = t.mix(t.mul(gf, 0.6), c, t.cmul(c, lin((0.72, 0.64, 0.55))))
    c = t.mix(sp, c, lin((0.42, 0.35, 0.27)))
    c = t.cmul(c, t.mad(nf, 0.06, 0.97))
    h = t.add(t.mul(a, 0.004), t.mul(nf, 0.0008), t.mul(sp, -0.01))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(sp, rough, 0.95), nrm, spec=0.45)


def m_plaster(t):
    _plaster(t, PALETTE['plaster'][0])


def m_lime_plaster(t):
    _plaster(t, (0.83, 0.80, 0.73), dirt=0.8, streak=0.8, spall=0.7, rough=0.86)


def m_dome_white(t):
    _plaster(t, PALETTE['dome_white'][0], dirt=0.25, streak=0.5, spall=0.0, rough=0.72)


def m_modern(t):
    _plaster(t, PALETTE['modern'][0], dirt=0.35, streak=0.6, spall=0.0, rough=0.75)


def _ashlar(t, c1, c2, cm, w=0.8, hgt=0.46, speck=0.0, rough=0.85, mortar=0.012, dirt=0.4):
    """Blok pahat berlapis (Ka'bah, Syumaisi, batu Saudi)."""
    P0 = t.P()
    P = t.jit(P0, 19.0, island=True)
    uv = t.wall_uv(P)
    br = t.brick(uv, w, hgt, mortar, lin(c1), lin(c2), lin(cm), smooth=0.25, bias=0.0)
    n1 = t.noise(P, 1.6, detail=3, rough=0.6).outputs[0]
    c = t.cmul(br.outputs['Color'], t.mad(n1, 0.2, 0.9))
    hs = 0.0
    if speck:
        ns = t.noise(P, 140.0, detail=1, rough=0.5).outputs[0]
        dk = t.ss(ns, 0.42, 0.32); lt = t.ss(ns, 0.62, 0.72)
        c = t.mix(t.mul(dk, speck), c, t.cmul(c, 0.45))
        c = t.mix(t.mul(lt, speck * 0.6), c, t.cmul(c, 1.5))
        hs = t.mul(ns, 0.0004)
    gf = t.ground_fac(P0, 0.6, n1)
    c = t.mix(t.mul(gf, dirt), c, t.cmul(c, lin((0.78, 0.72, 0.66))))
    mor = t.ss(br.outputs['Factor'], 0.1, 0.9)
    h = t.add(t.mul(mor, -0.006), t.mul(n1, 0.003), hs)
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(mor, rough, 0.93), nrm, spec=0.45)


def m_kaaba_stone(t):
    _ashlar(t, (0.32, 0.31, 0.29), (0.27, 0.26, 0.245), (0.36, 0.34, 0.31), w=0.85, hgt=0.46, speck=0.7, rough=0.82)


def m_stone_yellow(t):
    _ashlar(t, (0.61, 0.50, 0.34), (0.54, 0.44, 0.31), (0.62, 0.55, 0.44), w=0.55, hgt=0.32, rough=0.85)


def m_saudi_stone(t):
    _ashlar(t, (0.76, 0.72, 0.64), (0.71, 0.67, 0.60), (0.58, 0.55, 0.50), w=1.2, hgt=0.6, mortar=0.006,
            rough=0.68, dirt=0.25)


def m_marble(t):
    P = t.jit(t.P(), 17.0, island=True)
    n = t.noise(P, 0.9, detail=4, rough=0.55, dist=1.6)
    a = n.outputs[0]
    _, g, _ = t.sep(n.outputs[1])
    vein = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', a, 0.5)), 0.018, 0.003)
    c = t.cmul(pal('marble'), t.mad(g, 0.08, 0.96))
    c = t.mix(t.mul(vein, 0.55), c, lin((0.55, 0.56, 0.57)))
    nr = t.noise(P, 3.0, detail=2, rough=0.5).outputs[0]
    r = t.mad(nr, 0.14, 0.2)
    nrm = t.bump(t.mul(nr, 0.0006), 1.0)
    t.out(c, r, nrm, spec=0.5)


def m_modern_dark(t):
    P = t.P()
    uv = t.wall_uv(P)
    u, v, _ = t.sep(uv)
    fu = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, 1.5)), 0.5))
    fv = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, 3.5)), 0.5))
    mull = t.m('MAXIMUM', t.ss(fu, 0.47, 0.485), t.ss(fv, 0.485, 0.493))
    cell = t.comb(t.m('FLOOR', t.m('DIVIDE', u, 1.5)), t.m('FLOOR', t.m('DIVIDE', v, 3.5)), t.rnd())
    w = t.white(cell).outputs['Value']
    c = t.cmul(pal('modern_dark'), t.mad(w, 0.25, 0.85))
    c = t.mix(mull, c, lin((0.50, 0.50, 0.52)))
    t.out(c, t.mixf(mull, t.mad(w, 0.12, 0.3), 0.45), None, metal=t.mul(mull, 0.7), spec=0.5)


def m_asphalt(t):
    P = t.P()
    na = t.noise(P, 0.25, detail=3, rough=0.55).outputs[0]
    nf = t.noise(P, 150.0, detail=1, rough=0.5).outputs[0]
    c = t.cmul(pal('asphalt'), t.mad(na, 0.35, 0.83))
    c = t.mix(t.ss(nf, 0.66, 0.74), c, lin((0.30, 0.29, 0.27)))
    nrm = t.bump(t.mul(nf, 0.002), 1.0)
    t.out(c, t.mad(na, 0.08, 0.86), nrm, spec=0.45)


def m_water(t):
    P = t.P()
    n = t.noise(P, 2.5, detail=3, rough=0.5).outputs[0]
    nrm = t.bump(t.mul(n, 0.004), 1.0)
    t.out(pal('water'), 0.08, nrm, spec=0.5, ior=1.33)


# ----------------------------------------------------------------------------- kayu dan serat

def _wood(t, base, grey, rough, ring=0.0, along=1.5, across=40.0, crack=1.0):
    P = t.jit(t.P(), 13.0, island=True)
    q, al = t.fiber(P, along, across)
    f = t.noise(q, 1.0, detail=4, rough=0.62).outputs[0]
    cracks = t.mul(t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', f, 0.5)), 0.010, 0.003), crack)   # retak serat (garis isi)
    nw = t.noise(P, 1.2, detail=2, rough=0.5).outputs[0]
    wv = t.mul(t.ss(t.add(nw, t.mul(t.rnd(), 0.3)), 0.55, 0.95), 0.8)      # lapuk abu-abu perak
    c = t.mix(wv, lin(base), lin(grey))
    c = t.cmul(c, t.mad(f, 0.45, 0.78))
    c = t.cmul(c, t.mad(cracks, -0.6, 1.0))
    h = t.add(t.mul(f, 0.004), t.mul(cracks, -0.003))
    if ring:
        rg = t.m('ABSOLUTE', t.m('SINE', t.add(t.mul(al, TAU / ring), t.mul(nw, 2.0))))
        rgm = t.ss(rg, 0.2, 0.0)
        c = t.cmul(c, t.mad(rgm, -0.18, 1.0))
        h = t.add(h, t.mul(rgm, -0.006))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mad(f, 0.08, rough), nrm, spec=0.4)


def m_wood(t):
    _wood(t, (0.30, 0.23, 0.17), (0.34, 0.32, 0.29), 0.82)


def m_palm_wood(t):
    _wood(t, (0.34, 0.26, 0.18), (0.37, 0.34, 0.30), 0.9, ring=0.12, along=2.0, across=55.0, crack=0.6)


def m_teak(t):
    P = t.jit(t.P(), 11.0, island=True)
    q, al = t.fiber(P, 0.8, 26.0)
    f = t.noise(q, 1.0, detail=3, rough=0.6).outputs[0]
    grain = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', f, 0.5)), 0.04, 0.0)        # garis serat
    var = t.var()
    weath = t.m('GREATER_THAN', var, 0.62)                                   # ±38% objek lapuk abu-abu
    paint = t.m('LESS_THAN', var, 0.2)                                       # ±20% cat hijau pudar
    np_ = t.noise(P, 4.0, detail=2, rough=0.6).outputs[0]
    pm = t.mul(paint, t.ss(np_, 0.38, 0.46))                                 # cat mengelupas
    c = t.cmul(lin((0.45, 0.30, 0.18)), t.mad(f, 0.3, 0.85))
    c = t.cmul(c, t.mad(grain, -0.25, 1.0))
    c = t.mix(t.mul(weath, t.mad(np_, 0.4, 0.4)), c, t.cmul(lin((0.47, 0.43, 0.37)), t.mad(f, 0.3, 0.85)))
    c = t.mix(pm, c, t.cmul(lin((0.37, 0.45, 0.39)), t.mad(np_, 0.2, 0.9)))
    h = t.add(t.mul(grain, -0.0015), t.mul(f, 0.0015), t.mul(pm, 0.0006))
    nrm = t.bump(h, 1.0)
    t.out(c, t.mixf(pm, t.mixf(weath, 0.6, 0.78), 0.55), nrm, spec=0.45)


def m_palm_frond(t):
    P = t.jit(t.P(), 7.0, island=True)
    q, _ = t.fiber(P, 0.6, 90.0)
    nl = t.noise(q, 1.0, detail=2, rough=0.5)
    f = nl.outputs[0]
    _, g, _ = t.sep(nl.outputs[1])
    gap = t.ss(f, 0.36, 0.28)                                                # celah antarhelai
    var = t.var()
    c = t.mix(t.add(t.mul(var, 0.7), t.mul(g, 0.3)), lin((0.60, 0.50, 0.33)), lin((0.42, 0.37, 0.30)))
    c = t.cmul(c, t.mad(f, 0.3, 0.85))
    c = t.mix(gap, c, t.cmul(c, 0.35))
    nrm = t.bump(t.mul(f, 0.002), 1.0)
    t.out(c, 0.78, nrm, spec=0.45, sheen=0.2, sheen_r=0.5)


def m_rope(t):
    P = t.jit(t.P(), 5.0)
    q, al = t.fiber(P, 1.0, 1.0)
    px, py, pz = t.sep(q)
    tw = t.m('SINE', t.mul(t.add(al, t.mul(t.add(px, py), 0.8)), TAU / 0.018))
    n = t.noise(t.v('MULTIPLY', q, (120.0, 120.0, 12.0)), 1.0, detail=2, rough=0.5).outputs[0]
    c = t.cmul(lin((0.52, 0.42, 0.28)), t.mad(n, 0.3, 0.85))
    c = t.cmul(c, t.mad(tw, 0.12, 0.92))
    nrm = t.bump(t.add(t.mul(tw, 0.0006), t.mul(n, 0.0004)), 1.0)
    t.out(c, 0.85, nrm, spec=0.35, sheen=0.4, sheen_r=0.4)


# ----------------------------------------------------------------------------- kain

def _weave(t, period, amp, slub_amp=0.06, slub_scale=1.0):
    """Tenunan polos (sinus) + benang tebal-tipis (noise memanjang) pada koordinat kain. -> (tinggi, slub 0-1)."""
    cuv = t.cloth_uv()
    u, v, _ = t.sep(cuv)
    wu = t.m('SINE', t.mul(u, TAU / period))
    wv = t.m('SINE', t.mul(v, TAU / period))
    weave = t.mul(t.mul(wu, wv), t.near(1.5, 4.0))                          # hanya dari dekat (moire)
    sl = t.noise(t.comb(t.mul(u, 1.5 * slub_scale), t.mul(v, 70.0 * slub_scale), t.rnd()), 1.0, detail=2,
                 rough=0.5).outputs[0]
    h = t.add(t.mul(weave, amp), t.mul(sl, amp * 1.5))
    return h, sl, cuv


def _hem(t, h=0.3):
    """Debu di ujung bawah kain (Z lokal; asal figur di kaki)."""
    _, _, pz = t.sep(t.P())
    return t.ss(pz, h, 0.0)


def _cloth_out(t, c, rough, sheen, sheen_r, nrm, hem=0.0, spec=0.3, tint=0.5):
    if hem:
        hm = t.mul(_hem(t), hem)
        c = t.mix(hm, c, t.mix(0.5, c, lin((0.52, 0.44, 0.33)), 'MULTIPLY'))
    t.out(c, rough, nrm, spec=spec, sheen=sheen, sheen_r=sheen_r, sheen_tint=t.tint(c, tint) if tint else None)


def m_crowd_white(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.003, 0.00015)
    base = t.mix(t.ss(t.m('FRACT', t.mul(var, 5.7)), 0.3, 0.9), pal('crowd_white'), lin((0.84, 0.78, 0.67)))
    base = t.cmul(base, t.mad(var, 0.14, 0.89))
    base = t.cmul(base, t.mad(t.isl(), 0.06, 0.97))
    c = t.cmul(base, t.mad(sl, 0.06, 0.97))
    _cloth_out(t, c, 0.88, 0.5, 0.45, t.bump(h, 1.0), hem=0.7)


_MIXED = [(0.00, (0.72, 0.65, 0.53)), (0.10, (0.60, 0.51, 0.39)), (0.21, (0.50, 0.40, 0.28)),
          (0.32, (0.40, 0.30, 0.21)), (0.43, (0.30, 0.23, 0.16)), (0.52, (0.46, 0.43, 0.39)),
          (0.60, (0.21, 0.25, 0.37)), (0.67, (0.33, 0.38, 0.47)), (0.74, (0.54, 0.30, 0.20)),
          (0.81, (0.63, 0.50, 0.29)), (0.88, (0.35, 0.27, 0.20)), (0.94, (0.56, 0.47, 0.36))]


def m_crowd_mixed(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.004, 0.0002)
    base = t.ramp(var, [(p, lin(tuple(x * 0.82 for x in c))) for p, c in _MIXED], 'CONSTANT')
    base = t.cmul(base, t.mad(t.isl(), 0.12, 0.94))
    # ±12% figur: kain bergaris Yaman merah-kuning (garis mendatar pada Z lokal)
    v2 = t.m('FRACT', t.mul(var, 13.37))
    stripe_on = t.m('LESS_THAN', v2, 0.12)
    _, _, pz = t.sep(t.P())
    s = t.m('SINE', t.mul(pz, TAU / 0.09))
    sm = t.mul(t.ss(s, 0.35, 0.6), stripe_on)
    base = t.mix(sm, base, t.mix(t.m('FRACT', t.mul(var, 31.0)), lin((0.58, 0.22, 0.14)), lin((0.70, 0.55, 0.25))))
    c = t.cmul(base, t.mad(sl, 0.08, 0.96))
    _cloth_out(t, c, 0.9, 0.7, 0.4, t.bump(h, 1.0), hem=0.6)


def m_crowd_dark(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.004, 0.0002)
    base = t.ramp(var, [(0.0, lin((0.060, 0.060, 0.060))), (0.35, lin((0.095, 0.080, 0.068))),
                        (0.6, lin((0.060, 0.068, 0.095))), (0.8, lin((0.11, 0.11, 0.11)))], 'CONSTANT')
    c = t.cmul(base, t.mad(sl, 0.12, 0.94))
    _cloth_out(t, c, 0.8, 0.8, 0.35, t.bump(h, 1.0), hem=0.5)


def m_linen(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.0025, 0.00015, slub_amp=0.1)
    c = t.cmul(lin((0.80, 0.77, 0.70)), t.mad(var, 0.08, 0.96))
    c = t.cmul(c, t.mad(sl, 0.1, 0.95))
    _cloth_out(t, c, 0.86, 0.45, 0.45, t.bump(h, 1.0), hem=0.4)


def m_wool(t):
    var = t.var()
    h, sl, _ = _weave(t, 0.006, 0.0003)
    base = t.ramp(var, [(0.0, lin((0.72, 0.65, 0.53))), (0.3, lin((0.62, 0.54, 0.42))),
                        (0.6, lin((0.50, 0.40, 0.29))), (0.85, lin((0.36, 0.28, 0.20)))])
    c = t.cmul(base, t.mad(sl, 0.12, 0.94))
    _cloth_out(t, c, 0.92, 0.9, 0.3, t.bump(h, 1.0), hem=0.5)


# Garis kain Yaman dalam satu gulungan (0,9 m): dasar merah-cokelat, pita cokelat tua, garis krem samar (hanya
# di sebagian gulungan), pita merah tua; letaknya bergeser per gulungan. (posisi 0-1, warna sRGB)
_STRIPES = [(0.00, (0.43, 0.24, 0.19)), (0.40, (0.36, 0.22, 0.17)), (0.47, (0.43, 0.24, 0.19)),
            (0.50, (0.49, 0.40, 0.33)), (0.525, (0.46, 0.21, 0.165)), (0.74, (0.43, 0.24, 0.19))]
BOLT_V, BOLT_U = 0.9, 4.1


def m_kiswah_stripe(t):
    h, sl, cuv = _weave(t, 0.003, 0.00015)
    u, v, _ = t.sep(cuv)
    row = t.m('FLOOR', t.m('DIVIDE', v, BOLT_V))
    # Gulungan menerus sepanjang keliling (tanpa ujung gulungan bertangga): ujung bertangga terbaca seperti
    # susunan bata dan, bersama lipatan tegak kain, seperti kisi. Fase garis tetap acak per gulungan (baris).
    wn = t.white(t.comb(row, 0.0, 0.0)).outputs['Color']
    w1, w2, w3 = t.sep(wn)
    w = t.m('SUBTRACT', t.m('DIVIDE', v, BOLT_V), row)                       # 0-1 di dalam gulungan
    ne = t.noise(t.comb(t.mul(u, 2.0), t.mul(v, 40.0), 0.0), 1.0, detail=2, rough=0.5).outputs[0]
    s = t.m('FRACT', t.add(w, t.mul(w1, 0.6), t.mul(t.m('SUBTRACT', ne, 0.5), 0.012)))
    c = t.ramp(s, [(p, lin(col_)) for p, col_ in _STRIPES], 'CONSTANT')
    pale = t.mul(t.ss(s, 0.495, 0.5), t.ss(s, 0.53, 0.525))                  # garis krem
    c = t.mix(t.mul(pale, t.m('LESS_THAN', w3, 0.45)), c, lin((0.45, 0.25, 0.195)))   # tidak di semua gulungan
    c = t.cmul(c, t.mad(w2, 0.10, 0.95))                                     # pudar per gulungan
    c = t.mix(t.mul(w3, 0.5), c, t.cmul(c, lin((0.92, 1.0, 1.04))))          # gulungan lebih cokelat/merah
    c = t.cmul(c, t.mad(sl, 0.08, 0.96))
    seam = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', w, 0.5)), 0.493, 0.4995)     # jahitan antargulungan
    h = t.add(h, t.mul(seam, 0.0015))
    c = t.cmul(c, t.mad(seam, -0.12, 1.0))
    t.out(c, 0.86, t.bump(h, 1.0), spec=0.3, sheen=0.5, sheen_r=0.45, sheen_tint=t.tint(c, 0.6))


def m_kiswah_white(t):
    h, sl, cuv = _weave(t, 0.0028, 0.00015)
    _, v, _ = t.sep(cuv)
    c = t.cmul(lin((0.86, 0.835, 0.79)), t.mad(sl, 0.07, 0.965))
    seam = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, 0.9)), 0.5)), 0.494, 0.4995)
    h = t.add(h, t.mul(seam, 0.0012))
    c = t.cmul(c, t.mad(seam, -0.12, 1.0))
    t.out(c, 0.88, t.bump(h, 1.0), spec=0.3, sheen=0.5, sheen_r=0.45)


def _lozenge(t, cuv, size):
    u, v, _ = t.sep(cuv)
    a = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, size)), 0.5))
    b = t.m('ABSOLUTE', t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, size * 1.4)), 0.5))
    return t.add(a, b), a, b


def m_kiswah_red(t):
    h, sl, cuv = _weave(t, 0.0025, 0.00012)
    d, _, _ = _lozenge(t, cuv, 0.22)
    pat = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', d, 0.32)), 0.06, 0.03)        # pita belah ketupat samar
    c = t.cmul(pal('kiswah_red'), t.mad(sl, 0.1, 0.95))
    c = t.cmul(c, t.mad(pat, 0.08, 0.97))
    t.out(c, t.mixf(pat, 0.78, 0.6), t.bump(h, 1.0), spec=0.35, sheen=0.7, sheen_r=t.mixf(pat, 0.45, 0.3),
          sheen_tint=t.tint(c, 0.6))


def m_kiswah_black(t):
    h, sl, cuv = _weave(t, 0.002, 0.0001)
    u, v, _ = t.sep(cuv)
    tw = t.mul(t.m('SINE', t.mul(t.add(u, v), TAU / 0.004)), t.near(1.5, 4.0))  # kepar diagonal halus
    c = t.cmul(pal('kiswah_black'), t.mad(sl, 0.25, 0.88))
    h = t.add(h, t.mul(tw, 0.00008))
    t.out(c, t.mad(sl, 0.08, 0.5), t.bump(h, 1.0), spec=0.5, sheen=0.6, sheen_r=0.3,
          sheen_tint=(0.9, 0.9, 0.9))


def m_gold(t):
    """Emas dengan ornamen geometris abstrak (kisi belah ketupat, cincin, bulatan) - bukan huruf."""
    P = t.P()
    uv = t.wall_uv(P)
    u, v, _ = t.sep(uv)
    s = 0.25
    a = t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', u, s)), 0.5)
    b = t.m('SUBTRACT', t.m('FRACT', t.m('DIVIDE', v, s)), 0.5)
    dia = t.add(t.m('ABSOLUTE', a), t.m('ABSOLUTE', b))
    g1 = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', dia, 0.5)), 0.05, 0.02)
    r = t.v('LENGTH', t.comb(a, b, 0.0))
    g2 = t.ss(t.m('ABSOLUTE', t.m('SUBTRACT', r, 0.24)), 0.03, 0.012)
    boss = t.ss(r, 0.09, 0.05)
    groove = t.m('MAXIMUM', g1, g2)
    n = t.noise(t.jit(P, 3.0), 6.0, detail=3, rough=0.6).outputs[0]
    c = t.cmul(pal('gold'), t.mad(n, 0.16, 0.92))
    c = t.mix(t.mul(groove, 0.7), c, t.cmul(c, lin((0.55, 0.45, 0.35))))
    h = t.add(t.mul(boss, 0.003), t.mul(groove, -0.0018), t.mul(n, 0.0003))
    r_ = t.mixf(groove, t.mad(n, 0.12, 0.3), 0.55)
    t.out(c, r_, t.bump(h, 1.0), metal=1.0)


# ----------------------------------------------------------------------------- merpati dan lampu

def m_pigeon(t):
    var = t.var()
    P = t.P()
    n = t.noise(t.jit(P, 3.0), 60.0, detail=2, rough=0.55).outputs[0]
    base = t.ramp(var, [(0.0, lin((0.52, 0.53, 0.55))), (0.08, pal('pigeon')), (0.55, lin((0.34, 0.37, 0.40))),
                        (0.92, lin((0.25, 0.26, 0.29)))], 'CONSTANT')
    base = t.cmul(base, t.mad(n, 0.12, 0.94))
    at = t.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='bulu').outputs['Color']
    br, bg, bb = t.sep(at)
    c = t.mix(br, base, t.cmul(base, lin((0.78, 0.80, 0.84))))
    c = t.mix(bg, c, lin((0.06, 0.06, 0.065)))
    c = t.mix(bb, c, lin((0.72, 0.40, 0.40)))
    nrm = t.bump(t.mul(n, 0.0003), 1.0)
    t.out(c, 0.7, nrm, spec=0.4, sheen=0.35, sheen_r=0.4, film=t.mul(br, 420.0))


def _lamp(name):
    def build(t):
        col, rough, emit = PALETTE[name]
        c = lin(col)
        t.out(c, rough, None, emit=c, emit_s=emit)
    return build


# ----------------------------------------------------------------------------- daftar dan F()

_BUILDERS = {
    'rock': m_rock, 'sand': m_sand, 'stone_dark': m_stone_dark, 'stone_yellow': m_stone_yellow,
    'plaster': m_plaster, 'mud': m_mud, 'wood': m_wood, 'marble': m_marble, 'dome_white': m_dome_white,
    'saudi_stone': m_saudi_stone, 'modern': m_modern, 'modern_dark': m_modern_dark, 'asphalt': m_asphalt,
    'kiswah_stripe': m_kiswah_stripe, 'kiswah_white': m_kiswah_white, 'kiswah_red': m_kiswah_red,
    'kiswah_black': m_kiswah_black, 'gold': m_gold, 'kaaba_stone': m_kaaba_stone,
    'crowd_white': m_crowd_white, 'crowd_mixed': m_crowd_mixed, 'crowd_dark': m_crowd_dark, 'pigeon': m_pigeon,
    'lamp_warm': _lamp('lamp_warm'), 'lamp_green': _lamp('lamp_green'), 'water': m_water,
    # tambahan
    'packed_earth': m_packed_earth, 'gravel': m_gravel, 'mudbrick': m_mudbrick, 'dry_stone': m_dry_stone,
    'palm_wood': m_palm_wood, 'palm_frond': m_palm_frond, 'teak': m_teak, 'rope': m_rope, 'linen': m_linen,
    'wool': m_wool, 'lime_plaster': m_lime_plaster,
}
NAMES = tuple(_BUILDERS)


def _alive(m):
    try:
        return m is not None and bpy.data.materials.get(m.name) == m
    except ReferenceError:
        return False


def F(name):
    """Bahan final untuk nama palet/tambahan; None bila nama tidak dikenal (M() lalu memakai bahan polos)."""
    build = _BUILDERS.get(name)
    if build is None:
        return None
    m = _cache.get(name)
    if _alive(m):
        return m
    m = bpy.data.materials.get('fin_' + name)
    if m is not None and m.get('makkah_final') == VERSION:
        _cache[name] = m
        return m
    m = bpy.data.materials.new('fin_' + name)
    if hasattr(m, 'use_nodes') and not m.use_nodes:
        m.use_nodes = True
    build(_T(m))
    m['makkah_final'] = VERSION
    col, rough, _ = PALETTE.get(name, ((0.5, 0.5, 0.5), 0.8, 0))
    if name not in PALETTE:
        col = {'packed_earth': (0.50, 0.41, 0.30), 'gravel': (0.49, 0.44, 0.38), 'mudbrick': (0.50, 0.40, 0.29),
               'dry_stone': (0.24, 0.23, 0.21), 'palm_wood': (0.36, 0.27, 0.18), 'palm_frond': (0.55, 0.46, 0.32),
               'teak': (0.45, 0.30, 0.18), 'rope': (0.52, 0.42, 0.28), 'linen': (0.80, 0.77, 0.70),
               'wool': (0.60, 0.52, 0.40), 'lime_plaster': (0.83, 0.80, 0.73)}[name]
    m.diffuse_color = (*lin(col), 1.0)
    m.roughness = rough
    _cache[name] = m
    return m
