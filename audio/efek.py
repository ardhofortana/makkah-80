"""Daftar bunyi (foley) dan titik pasangnya. Aturan di docs/BRIEF.md bagian 12: tanpa musik, narasi, dialog, atau ucapan.

EFEK: id -> (petunjuk untuk ElevenLabs, durasi dtk, jumlah varian, menerus/loop)
ISYARAT: (id, mulai dtk, selesai dtk atau None = sekali bunyi, dB, pan -1..1, gema 0..1, pudar masuk, pudar keluar)
  Bunyi sekali: varian dipilih bergiliran. Bunyi menerus: diulang dengan sambungan silang sepanjang rentangnya.
"""
_ = ' Field recording style, natural, realistic, no music, no voices, no speech.'
EFEK = {
    # suasana
    'fajar_angin':   ('Very quiet desert valley at dawn, faint dry breeze over sand and stone.' + _, 12, 1, True),
    'angin_terbuka': ('Open high altitude wind, soft and steady, wide and airy.' + _, 12, 1, True),
    'halaman_dengung': ('Large open stone courtyard ambience, distant soft shuffling of many bare feet, airy natural echo.' + _, 14, 1, True),
    'kota_senja':    ('Distant modern city hum at dusk heard from a mountain, very soft low traffic drone, no horns.' + _, 14, 1, True),
    'lalulintas_jauh': ('Distant continuous traffic on a multi lane road in a valley, low rumble, no horns, no sirens.' + _, 12, 1, True),
    # orang
    'langkah_pasir': ('Close bare footsteps of several people walking slowly on hard packed sandy ground, light cloth rustle.' + _, 8, 2, True),
    'langkah_ramai': ('Hundreds of bare feet slowly shuffling on stone, a soft continuous mass of footsteps and cloth.' + _, 12, 2, True),
    'langkah_marmer': ('Thousands of people slowly walking barefoot on polished marble in a huge plaza, soft continuous shuffle, gentle reflections.' + _, 14, 1, True),
    'gesek_jubah':   ('Close soft rustle of long cotton robes as people walk past.' + _, 4, 3, False),
    # merpati
    'dekut':         ('Two pigeons cooing softly, close, low and warm.' + _, 4, 2, False),
    'kepak_dekat':   ('Small flock of pigeons taking off close by, uneven wing flaps, then gliding away into silence.' + _, 4, 3, False),
    'kepak_jauh':    ('Distant flock of pigeons passing overhead, faint light wing flutter.' + _, 4, 2, False),
    # kain
    'kain_desis':    ('Large light cotton sheet sliding down a wall, long soft hiss, gentle settling at the end.' + _, 3, 1, False),
    'kain_tarik':    ('Large cotton cloth being pulled upwards along rough stone, soft dragging friction, rope creak.' + _, 3, 1, False),
    'kain_berat':    ('Very heavy woven silk and wool cloth unrolling and dropping, deep soft folds, air caught underneath, hem landing softly.' + _, 4, 2, False),
    # batu, kayu, runtuhan
    'runtuh_jauh':   ('Distant mud brick house crumbling slowly, soft low rumble, bricks tumbling, far away, not explosive.' + _, 5, 3, False),
    'debu_desir':    ('Fine sand and dust settling, soft long hiss with tiny pebbles trickling.' + _, 6, 1, False),
    'batu_geser':    ('Heavy stone block sliding on stone and settling into place, short.' + _, 3, 3, False),
    'batu_ketuk':    ('Single dressed stone set down on stone with a dull knock, small grit.' + _, 1.5, 4, False),
    'kerikil':       ('Small stones and grit trickling down before a heavy beam lands.' + _, 3, 2, False),
    'kayu_sambung':  ('Wooden beam joining another wooden beam, dull knock and a short creak.' + _, 2, 4, False),
    'kayu_buka':     ('Old wooden lattice shutter opening with a short dry creak.' + _, 2, 3, False),
    'logam_singkat': ('Short soft metal finial being fixed, one small bright clink.' + _, 1.5, 2, False),
    'pondasi':       ('Deep heavy concrete foundation block settling, low thud with little echo.' + _, 3, 2, False),
    'kunci_ketuk':   ('Construction locking knocks, two dull metallic taps on concrete, distant.' + _, 2, 3, False),
    'pintu_logam':   ('Large heavy bronze door closing slowly, soft low boom, wide hall.' + _, 4, 1, False),
    'bangun_jauh':   ('Distant large construction site, muffled low machinery and soft knocks, far below.' + _, 12, 1, True),
}

I = []
def lagu(id, a, b, db, pan=0.0, gema=0.1, masuk=1.0, keluar=1.0): I.append((id, a, b, db, pan, gema, masuk, keluar))
def satu(id, t, db, pan=0.0, gema=0.15): I.append((id, t, None, db, pan, gema, 0.01, 0.15))

# 0-10 pelataran, fajar
lagu('fajar_angin', 0, 14, -20, 0, .05, .6, 4)
lagu('langkah_pasir', 0, 5.5, -13, -.15, .05, .3, 2.5); lagu('langkah_ramai', 3, 22, -22, .1, .08, 2.5, 3)
for t, p in ((.4, -.5), (1.5, .45), (2.7, -.2)): satu('gesek_jubah', t, -15, p, .05)
satu('dekut', 1.0, -18, .5, .05); satu('kepak_dekat', 1.92, -14, .4, .08); satu('kepak_dekat', 3.12, -16, -.5, .08)
satu('kain_desis', 6.95, -12, 0, .08)                       # kain putih 7-9, sebelum runtuhan pertama (8,0)
for t, db, p in ((8.0, -17, -.6), (8.15, -19, .55), (8.4, -18, -.1)): satu('runtuh_jauh', t, db, p, .25)
satu('debu_desir', 9.0, -20, .1, .15)
# 10-20 serambi, kain merah
for t, p in ((10.35, -.4), (10.9, .3), (11.4, -.1), (12.0, .5)): satu('kayu_sambung', t, -17, p, .2)
satu('kain_tarik', 12.6, -14, -.1, .1); satu('batu_geser', 12.85, -16, .3, .15); satu('batu_ketuk', 13.4, -17, .35, .15)
satu('kepak_dekat', 14.62, -17, .3, .1); satu('kain_berat', 14.75, -11, 0, .12)
satu('batu_geser', 18.25, -19, .2, .2); satu('batu_ketuk', 18.8, -20, .1, .2)
# 20-30 arkade, kain hitam
lagu('halaman_dengung', 18, 58, -21, 0, .2, 3, 4)
for t, p in ((21.9, .6), (23.6, -.5)): satu('kerikil', t, -19, p, .25)
for t, p in ((22.4, .55), (23.1, .3), (24.1, -.5), (24.9, -.2), (25.7, .4)): satu('batu_ketuk', t, -18, p, .3)
satu('batu_geser', 24.4, -18, -.35, .3); lagu('langkah_ramai', 20, 34, -19, -.05, .15, 2, 3)
satu('kain_berat', 27.3, -9, 0, .12); satu('kepak_dekat', 27.88, -18, -.35, .15)
# 30-40 kubah dan menara
for t, p in ((31.1, -.4), (32.0, .5), (33.0, .1), (34.2, -.6)): satu('batu_ketuk', t, -20, p, .35)
satu('logam_singkat', 33.6, -23, .5, .3); satu('logam_singkat', 35.0, -25, -.4, .3)
lagu('langkah_ramai', 32, 56, -22, .05, .2, 3, 4)
# 40-50 kota Hijaz
lagu('angin_terbuka', 36, 60, -24, 0, 0, 4, 4)
for t, p in ((38.2, -.6), (40.1, .6), (42.0, -.3)): satu('kayu_sambung', t, -21, p, .2)
for t, p in ((41.2, .7), (43.0, -.7), (44.4, .4)): satu('kayu_buka', t, -20, p, .15)
satu('kepak_dekat', 45.46, -19, .3, .15)
# 50-60 perluasan
lagu('bangun_jauh', 50, 69, -22, .1, .15, 2, 6)
for t, db, p in ((50.6, -16, -.4), (52.4, -17, .4), (54.4, -17, 0), (56.2, -18, -.3)): satu('pondasi', t, db, p, .3)
for t, p in ((51.5, .5), (53.4, -.5), (55.3, .3), (57.4, .1)): satu('kunci_ketuk', t, -21, p, .35)
satu('pintu_logam', 58.0, -18, .2, .5); lagu('langkah_marmer', 55, 66, -16, 0, .25, 2.5, 4)
satu('kepak_dekat', 58.71, -17, -.4, .25)
# 60-80 naik ke udara, senja
lagu('angin_terbuka', 61, 80, -19, 0, 0, 4, 2.5); lagu('lalulintas_jauh', 63, 75, -25, .25, 0, 4, 5)
lagu('kota_senja', 69, 80, -23, 0, .05, 5, 2.8); satu('kepak_jauh', 77.4, -24, .6, .05); satu('kepak_jauh', 78.6, -27, .4, .05)
ISYARAT = I
DURASI = 1921 / 24
