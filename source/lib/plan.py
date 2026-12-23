"""Denah bersama per tahap (BRIEF bagian 2 dan 5), dipakai banyak modul supaya tidak saling tabrak.

Sumbu masjid: halaman Abbasiyah dan Utsmani kira-kira menghadap mata angin, diputar ROT derajat berlawanan
jarum jam dari +X (dari bukaan mataf di OSM, min-rect 9,4°). Ka'bah diputar +-35° terhadap halaman
(sudut-sudutnya mengarah ke mata angin). Ukuran bertanda C di BRIEF: titik awal, boleh disetel.
"""
import math

ROT = 9.4                      # derajat, sumbu lokal x' masjid terhadap +X adegan
MASJID_C = (-4.0, 4.0)         # titik tengah denah Abbasiyah/Utsmani (Ka'bah hampir di tengah, al-Mahdi)

def to_world(u, v, c=MASJID_C, rot=ROT):
    r = math.radians(rot); return (c[0] + u * math.cos(r) - v * math.sin(r), c[1] + u * math.sin(r) + v * math.cos(r))

def to_local(x, y, c=MASJID_C, rot=ROT):
    r = math.radians(rot); dx, dy = x - c[0], y - c[1]
    return (dx * math.cos(r) + dy * math.sin(r), -dx * math.sin(r) + dy * math.cos(r))

def rect_local(u0, u1, v0, v1):
    """Persegi panjang dalam sumbu masjid (u ke timur, v ke utara, kira-kira) -> poligon dunia CCW."""
    return [to_world(u0, v0), to_world(u1, v0), to_world(u1, v1), to_world(u0, v1)]

def ellipse(rx, ry, n=48, c=(0.0, 0.0), rot=ROT):
    return [to_world(rx * math.cos(2 * math.pi * i / n), ry * math.sin(2 * math.pi * i / n), c, rot) for i in range(n)]

# Pelataran dan dinding awal (lingkar tidak sempurna; modul early boleh membuatnya berlekuk)
COURT_630 = dict(rx=27, ry=25, t=0.0)          # +-2.100 m2, tanpa dinding
UMAR_638 = dict(rx=36, ry=32, t=8.5)           # +-3.600 m2, dinding 1,5-1,8 m dengan lampu
UTSMAN_646 = dict(rx=39, ry=35, t=10.2)        # serambi kayu satu baris di sisi dalam
ZUBAIR_684 = dict(rx=43, ry=39, t=12.5)
WALID_709 = dict(rx=46, ry=42, t=20.0)         # tiang marmer
# ---------------------------------------------------------------------------------------------------------------
# Masjid Abbasiyah-Utsmani, revisi 20 Des 2026 (docs/research/E_ottoman_mosque.md): sumbu panjang TIMUR-BARAT.
# Halaman (muka serambi) 160 x 108 m (Ali Bey 164 x 108; Burckhardt 219 langkah), dinding luar 188 x 132 m
# (Archnet 192 x 132; Burckhardt 250 x 200 langkah). Pengikat posisi:
#   - pojok tenggara luar di x 102,4, tepat di barat jalur Mas'a (x 104-124); Bab Ali membuka ke jalan Mas'a,
#   - Bab al-Safa di dinding selatan jatuh di (25, -63), tempat gerbang As-Safa di OSM (26, -64),
#   - Ka'bah (lokal 3,3, -4,6) di tengah utara-selatan; 3 m di timur tengah timur-barat (Burckhardt: ±10 m
#     di BARAT; tidak muat tanpa menabrak Mas'a garis lurus adegan, selisih dicatat di riset).
# Abbasiyah al-Mahdi (784) dan Utsmani (1571-77) memakai tapak yang sama; Utsmani mengganti atap datar dengan kubah.
COURT = dict(u0=-79.8, u1=80.2, v0=-58.6, v1=49.4)             # muka serambi = tepi halaman terbuka
OUTER = dict(u0=-91.8, u1=96.2, v0=-70.6, v1=61.4)             # muka luar dinding keliling
DEPTH = dict(E=16.0, W=12.0, N=12.0, S=12.0)                    # dalam serambi dari tepi halaman ke muka luar dinding
ROWS = dict(E=4, W=3, N=3, S=3)                                 # baris tiang (termasuk baris depan); lorong 4 m
BAY_U, BAY_V = 160.0 / 36, 108.0 / 24                           # petak sepanjang muka utara/selatan (36) dan timur/barat (24)
ABBASID = dict(OUTER, t_mansur=22.0, t_mahdi=24.0, t_done=26.0)  # al-Mansur dtk 22-24 (bagian barat dan utara), al-Mahdi penuh
OTTOMAN = dict(OUTER, cu0=COURT['u0'], cu1=COURT['u1'], cv0=COURT['v0'], cv1=COURT['v1'],
               bay_u=BAY_U, bay_v=BAY_V, bay=4.45, rows_east=4, rows_other=3, depth_east=16.0, depth_other=12.0,
               t0=30.0, t1=34.0)
# Serambi Utsmani (dan kubahnya, menara Utsmani sudah hilang dtk 52-53) dibongkar untuk perluasan mataf 2013:
# hilang dtk 66,0-67,2, sebelum cincin mataf/riwaq modern (OSM) tumbuh. Tapaknya lebih lebar dari cincin OSM dalam.
OTT_OUT = dict(t0=66.0, t1=67.2)
# Halaman tambahan (ziyadah), keduanya bagian masjid dan hilang pada perluasan Saudi (dtk 51,6)
ZIYADAH = dict(u0=-20.0, u1=24.0, v0=OUTER['v1'], v1=OUTER['v1'] + 40.0, t=26.0)     # Dar al-Nadwa, utara, 894; 61 tiang, 16 kubah
DAR_NADWA = ZIYADAH                                                                   # nama lama
BAB_IBRAHIM = dict(u0=OUTER['u0'] - 30.0, u1=OUTER['u0'], v0=-22.0, v1=14.0, t=26.6)  # barat, 918; 15 kubah; lebih kecil
# 19 pintu, 39 lengkung (Burckhardt: jumlah lengkung; Burton: letak). (kunci, dinding, posisi, lengkung, halaman tambahan)
#   posisi = v untuk dinding E/W, u untuk dinding N/S, di muka luar dinding. Pintu tanpa daun pintu.
#   Pintu halaman tambahan: bukaan lebar di dinding utama ke halaman tambahan, lengkungnya di dinding luar halaman itu.
GATES = [
    ('salam',      'E',  44.0, 3, None),   # dekat sudut timur laut; pintu masuk jamaah
    ('abbas',      'E',  17.0, 3, None),
    ('nabi',       'E', -13.0, 2, None),
    ('ali',        'E', -47.0, 3, None),   # dekat sudut tenggara, membuka ke jalan Mas'a
    ('zayt',       'S',  80.0, 2, None),   # dekat sudut tenggara
    ('baghlah',    'S',  52.0, 2, None),
    ('safa',       'S',  18.0, 5, None),   # hampir berhadapan dengan Ka'bah; = gerbang As-Safa OSM
    ('mujahid',    'S', -14.0, 2, None),
    ('jiyad',      'S', -38.0, 2, None),
    ('ujlan',      'S', -60.0, 2, None),
    ('umm_hani',   'S', -80.0, 2, None),   # ujung barat
    ('wada',       'W', -54.0, 2, None),   # dekat sudut barat daya
    ('ibrahim',    'W',  -4.0, 1, 'ibrahim'),
    ('umrah',      'W',  46.0, 1, None),   # dekat sudut barat laut
    ('atiq',       'N', -80.0, 1, None),   # dekat sudut barat laut
    ('basitiyah',  'N', -58.0, 1, None),
    ('qutbi',      'N', -34.0, 1, None),
    ('ziyadah',    'N',   2.0, 3, 'ziyadah'),   # hampir berhadapan dengan Ka'bah
    ('duraybah',   'N',  86.0, 1, None),   # ujung timur dinding utara
]
GATE_ARCH_W = 4.2                       # lebar satu lengkung pintu termasuk pilar pemisah (m)
COURT_DROP = dict(N=1.6, S=0.6, E=1.0, W=1.0)   # halaman lebih rendah dari jalan: 8-10 anak tangga di utara, 3-4 di selatan
# 7 menara (Burckhardt, Burton; cocok dengan lukisan acuan): (kunci, dinding, posisi, tinggi m); di muka luar dinding
MINARETS_OTT = [
    ('salam',       'E',  55.0, 42.0),
    ('ali',         'E', -60.0, 42.0),
    ('qaitbay',     'E',   0.0, 30.0),   # madrasah Qaitbay, sisi Mas'a; kecil
    ('wada',        'W', -64.0, 38.0),
    ('umrah',       'W',  56.0, 38.0),
    ('ziyadah',     'N',  30.0, 44.0),
    ('sulaimaniyah', 'N', -44.0, 36.0),  # madrasah Sultan Sulaiman, dekat Bab al-Ziyadah
]
# Halaman Utsmani (Burckhardt ±1814). Elips di sumbu masjid, berpusat di Ka'bah (koordinat adegan 0, 0):
#   mataf marmer (32 tiang lampu bersepuh di tepinya), lalu lantai kedua ±8 langkah, lalu lantai ±18 langkah tempat
#   bangunan kecil berdiri, lalu kerikil sampai serambi; 7 jalur batu dari serambi ke mataf, ditinggikan 0,23 m.
MATAF_OTT = dict(rx=22.0, ry=20.0, poles=32, pave2=6.0, band=13.5)
CAUSEWAYS = ['salam', 'ali', 'safa', 'wada', 'ibrahim', 'umrah', 'ziyadah']   # kunci GATES yang dituju jalur batu
# Bangunan halaman: (x, y) adegan, lebar, dalam (m), arah sumbu lebar sebagai azimut (derajat dari utara searah jarum jam;
# courtyard.py memakai 90 - rot), muncul, hilang. Footprint akhir (termasuk geseran kecil): greybox.courtyard.footprints()
COURT_BLDG = dict(
    hanafi=dict(xy=(-16.8, 24.9), w=11.2, d=6.0, rot=56.3, t_in=35.5, t_out=53.5),   # terbesar, 2 lantai, 12 tiang
    maliki=dict(xy=(-19.9, -13.4), w=4.0, d=4.0, rot=56.3, t_in=35.7, t_out=53.5),   # paviliun 4 tiang, atap runcing
    hanbali=dict(xy=(19.3, -23.0), w=4.0, d=4.0, rot=56.3, t_in=35.9, t_out=53.5),   # berhadapan dengan Hajar Aswad
    zamzam=dict(xy=(20.7, -3.6), w=8.0, d=8.0, rot=56.3, t_in=35.3, t_out=57.0),     # masif; Maqam Syafi'i di atasnya
    kubbah_1=dict(xy=(29.5, -11.0), w=6.0, d=6.0, rot=56.3, t_in=30.5, t_out=52.5),  # Kubbatain (dua bangunan berkubah)
    kubbah_2=dict(xy=(36.5, -16.5), w=6.0, d=6.0, rot=56.3, t_in=30.7, t_out=52.5),
    bab_salam_dalam=dict(xy=(22.4, 16.9), w=4.6, d=1.6, rot=-37.0, t_in=30.9, t_out=56.0),  # lengkung bulat berdiri sendiri
    mimbar=dict(xy=(7.5, 20.7), w=1.6, d=5.0, rot=56.3, t_in=31.1, t_out=57.0),     # marmer putih, puncak runcing bersepuh
    tangga=dict(xy=(13.2, 11.9), w=2.4, d=6.0, rot=56.3, t_in=31.3, t_out=57.0),     # tangga kayu beroda ke pintu Ka'bah
)
# Maqam Ibrahim tetap di posisi OSM way 473301379 (greybox.kaaba); bangunan Utsmaninya (6 tiang, pagar besi, atap limas)
# dibuat modul halaman, dtk 30,5-56,0.

def wall_point(side, pos, off=0.0):
    """Titik di muka luar dinding (lokal u, v) untuk posisi sepanjang dinding; off > 0 ke luar masjid."""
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

# Saudi pertama 1955-1973 (dtk 52-58): galeri di LUAR serambi Utsmani, Mas'a dipadukan dtk 50-52
MASA = dict(x=114.0, y_safa=-65.0, y_marwah=328.0, width_1=20.0, width_3=40.0, t_join=50.0, t_wide=66.0)
SAUDI1 = dict(t0=52.0, t1=58.0)
FAHD = dict(t0=60.0, t1=63.0)
NORTH_EXP = dict(t0=66.0, t1=70.0)            # OSM r1472531 cincin luar ke-2 dan ke-3, plaza r9331009
ABRAJ = dict(t0=65.0, t1=68.0)                # Menara Jam (-66, -486), 601 m; OSM building:part
