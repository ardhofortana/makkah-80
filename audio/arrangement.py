"""Susunan bunyi 85 detik. Angka dB = keras terukur (LUFS sesaat) tiap bunyi di campuran, bukan penguatan berkas: -20 keras di
depan, -28 jelas, -36 latar. Bus RENDAH diukur sebagai RMS. mix.py menyamakan semua berkas ke angka ini.

hampar(bus, id, kurva, ...)  bunyi menerus: semua versi dimainkan bertumpuk dengan awal berbeda dan disebar kiri-kanan
satu(bus, id, t, dB, ...)    sekali bunyi (versi dan nada bergilir)
tabur(bus, id, a, b, n, dB)  n bunyi acak merata di a..b (posisi, nada, keras berbeda-beda)
jauh 0..1 = seberapa banyak bunyi meredup (frekuensi tinggi hilang) saat kamera menjauh; ruang = halaman | aula | lembah
"""
import json, math, os, random
DURASI = 1921 / 24
# (detik, jarak kamera ke Ka'bah m) dari source/lib/camera.py
KAMERA = [(0, 21), (2, 24), (4, 50), (6, 66), (8, 89), (10, 122), (12, 62), (14, 33), (16, 44), (18, 117), (20, 208), (22, 300), (24, 207),
          (26, 102), (28, 53), (30, 45), (32, 80), (34, 160), (36, 218), (38, 268), (40, 293), (42, 292), (44, 242), (46, 194), (48, 246),
          (50, 327), (52, 339), (54, 342), (56, 340), (58, 295), (60, 172), (62, 141), (64, 371), (66, 795), (68, 1231), (70, 1497), (80, 1620)]
# geseran per bus (dB): latar mundur, detail maju
TRIM_HAMPAR = dict(RENDAH=-2, SUASANA=-1.5, RAMAI=-1.5, LANGKAH=-1, BANGUN=-5, KOTA=-3)
TRIM_ID = dict(ramai_sedang=-4, ramai_besar=-4, ramai_jauh=-4, ramai_aula=-3)      # rekaman ini berisi desis tanpa suara manusia: tinggal alas untuk zikir
TRIM_SATU = dict(BURUNG=5, GERAK=4, KAIN=5, BANGUN=1.5, KOTA=2, SUASANA=2, RENDAH=-2)
HAMPAR, SATU, REDAM = [], [], []
rng = random.Random(1445)
def hampar(bus, id, kurva, lebar=.8, gema=.1, ruang='halaman', jauh=.5, lp=None, hp=None, lapis=1): HAMPAR.append((bus, id, kurva, lebar, gema, ruang, jauh, lp, hp, lapis))
def satu(bus, id, t, db, pan=0., gema=.2, ruang='halaman', lp=None, nada=1., potong=None): SATU.append((bus, id, t, db, pan, gema, ruang, lp, nada, potong))   # potong = lama dipakai (dtk)
def tabur(bus, id, a, b, n, db, sebar=3., pan=.85, gema=.3, ruang='halaman', lp=None):
    for k in range(n):
        satu(bus, id, a + (b - a) * (k + rng.random()) / n, db + rng.uniform(-sebar, sebar * .4), rng.uniform(-pan, pan), gema, ruang,
             lp and lp * rng.uniform(.7, 1.4), rng.uniform(.9, 1.1))
def redam(t, dalam, lebar=1.5): REDAM.append((t, dalam, lebar))          # suasana mundur sebentar memberi tempat bunyi utama

# ---- data dari gambar (audio/scene_data.py): keras jamaah dan rumah berdiri mengikuti kamera dan jumlahnya
G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scene_data.json')))
def jamaah(dasar, k_jarak, k_jumlah, k_dekat=0., bawah=-48):
    """Kurva dB: energi 1/d^2 semua jamaah di kamera (0 = kamera di tengah kerumunan) + k_jumlah dB tiap jumlah jamaah x10 (dari 387)."""
    o = [(t, dasar + k_jarak * e + k_jumlah * math.log10(n / 387) + k_dekat * (d + 23.6)) for t, n, e, d in G['jamaah']]
    return [(t, v if v > bawah else -60) for t, v in o]

INDUK = [(0, 0), (75.5, 0), (78.5, -3.5), (80.1, -9)]      # semua bus: mereda pelan di akhir
# ================================================================= latar sepanjang film
hampar('RENDAH', 'dengung_rendah', [(0, -38), (3, -33), (14, -34), (20, -31), (30, -34), (40, -31), (50, -30), (60, -29), (66, -26), (72, -25), (78, -25), (80, -40)], jauh=0, gema=0)
hampar('SUASANA', 'fajar_angin', [(0, -40), (.6, -29), (6, -30), (12, -34), (20, -31), (28, -38), (32, -60)], jauh=0, gema=.05)
hampar('SUASANA', 'angin_terbuka', [(16, -60), (21, -33), (25, -40), (30, -60), (34, -42), (39, -32), (44, -33), (50, -32), (57, -34), (61, -46), (64, -32), (68, -27), (74, -28), (78, -29), (80, -40)], jauh=0, gema=0)
# jumlah jamaah: 387 -> 1.900 (dtk 30) -> 7.000 (50) -> 32.000 (78,5); keramaian ikut tumbuh, lalu melebar saat kamera naik
hampar('RAMAI', 'ramai_sedang', [(0, -38), (1, -31), (3, -28.5), (6, -29), (10, -28), (14, -26.5), (20, -29), (28, -26), (34, -29), (42, -34), (50, -60)], lebar=.9, gema=.18, lapis=2)
hampar('RAMAI', 'ramai_besar', [(17, -60), (22, -33), (27, -28), (31, -24), (35, -27), (41, -29), (46, -26), (50, -28), (55, -28), (59, -23), (62, -21.5), (64, -24), (67, -28), (72, -29.5), (78, -30), (80, -38)], lebar=1, gema=.2, lapis=2)
hampar('RAMAI', 'ramai_jauh', [(16, -60), (21, -30), (25, -36), (34, -34), (40, -28), (50, -27), (57, -29), (61, -34), (65, -25), (70, -23.5), (76, -23.5), (78, -24.5), (80, -36)], lebar=1, gema=.12, ruang='lembah', jauh=.2, lapis=2)
hampar('RAMAI', 'ramai_aula', [(54, -60), (57, -31), (60, -25), (62.5, -25), (65, -34), (68, -60)], lebar=1, gema=.4, ruang='aula')
hampar('RAMAI', 'jubah_ramai', [(0, -38), (3, -36), (10, -40), (13, -36), (19, -44), (27, -38), (31, -35), (35, -46), (58, -46), (61, -37), (64, -60)], gema=.1, jauh=.8)
# zikir samar jamaah: mendekat = keras dan jelas, menjauh = kecil; makin banyak orang makin besar. Dikaburkan di mix.py
hampar('ZIKIR', 'zikir_dekat', jamaah(-26, .7, 5), lebar=.95, gema=.12, jauh=.7)
hampar('ZIKIR', 'zikir_besar', jamaah(-34, .5, 7.5), lebar=1, gema=.2, jauh=.5, lapis=2)
hampar('ZIKIR', 'gumam_lewat', jamaah(-18.5, 0, 1.5, .4, -46), lebar=.8, gema=.08, jauh=.6)
hampar('ZIKIR', 'gumam_orang', jamaah(-28, 0, 0, .6, -46), lebar=.9, gema=.05, jauh=.9, lapis=2)
# langkah: selalu di bawah keramaian; per orang hanya saat kamera di antara jamaah
hampar('LANGKAH', 'langkah_pasir', [(0, -41), (2.5, -42), (5, -49), (7, -60)], lebar=.9, gema=.05, jauh=.8)
hampar('LANGKAH', 'langkah_ramai', [(1, -60), (5, -46), (12, -42), (16, -42), (20, -48), (27, -44), (31, -39), (35, -46), (46, -48), (54, -60)], gema=.15, jauh=.9)
hampar('LANGKAH', 'langkah_marmer', [(53, -60), (58, -43), (61.5, -38), (64, -47), (67, -60)], gema=.3, ruang='aula', jauh=.9)

# ================================================================= 0-10 fajar, desa, kain putih, runtuhan
hampar('SUASANA', 'burung_pagi', [(0, -36), (1, -30), (5, -31), (9, -36), (14, -40), (18, -60)], gema=.15, jauh=.2)
hampar('SUASANA', 'desa_pagi', [(0, -40), (2, -34), (5, -31), (7.5, -33), (12, -40), (18, -60)], gema=.2, jauh=.5)
for t, db, p in ((1.2, -36, -.8), (4.6, -33, .75), (6.4, -36, -.5)): satu('SUASANA', 'ternak', t, db, p, .35, 'lembah', 3500)
tabur('LANGKAH', 'gesek_jubah', .1, 4.4, 6, -35, gema=.05); tabur('LANGKAH', 'gesek_jubah', 11.6, 17, 5, -34, gema=.15)
satu('BURUNG', 'dekut', .7, -30, .5, .1); satu('BURUNG', 'dekut', 3.4, -33, -.6, .15)
satu('BURUNG', 'kepak_dekat', 1.92, -25, .4, .1); satu('BURUNG', 'kepak_satu', 2.3, -29, .7, .1); satu('BURUNG', 'kepak_dekat', 3.12, -27, -.5, .12); satu('BURUNG', 'kepak_satu', 3.6, -31, -.2, .1)
satu('KAIN', 'tali', 6.0, -31, .2, .15); satu('KAIN', 'kain_desis', 6.7, -23, -.15, .15); satu('KAIN', 'kain_desis', 6.95, -25, .25, .15, nada=.88); satu('KAIN', 'kain_kibar', 7.0, -28, 0, .2)
satu('GERAK', 'desau', 5.6, -30, 0, .1); redam(8.3, 3, 1.8)
satu('RENDAH', 'gemuruh', 7.4, -21, 0, 0); satu('RENDAH', 'hentak', 8.0, -20, 0, .2, 'lembah')
for t, db, p in ((8.0, -22, -.7), (8.1, -23, .7), (8.22, -24, -.2), (8.35, -23, .35), (8.5, -26, -.5)): satu('RUNTUH', 'runtuh_jauh', t, db, p, .35, 'lembah')
satu('RUNTUH', 'runtuh_besar', 8.05, -22, 0, .3, 'lembah', 5000)
tabur('RUNTUH', 'bata_jatuh', 8.1, 10.4, 9, -30, ruang='lembah'); tabur('RUNTUH', 'kayu_patah', 8.0, 9.2, 5, -30, ruang='lembah')
satu('RUNTUH', 'debu_desir', 8.9, -29, -.4, .2); satu('RUNTUH', 'debu_desir', 9.3, -31, .5, .2)
# ================================================================= 10-20 serambi kayu, denah batu, kain merah
hampar('BANGUN', 'tukang_kayu', [(9.4, -60), (10.4, -30), (12.6, -29), (14.2, -38), (17.5, -36), (20, -60)], gema=.25)
tabur('BANGUN', 'kayu_sambung', 10.2, 13.2, 11, -27, gema=.25); tabur('BANGUN', 'batu_ketuk', 12.2, 14.4, 6, -29); tabur('BANGUN', 'batu_ketuk', 17.6, 20, 6, -31)
for t, db, p in ((12.7, -26, .3), (13.2, -28, -.4), (18.25, -28, .2), (18.7, -30, -.3)): satu('BANGUN', 'batu_geser', t, db, p, .25)
satu('KAIN', 'tali', 12.2, -28, -.3, .15); satu('KAIN', 'kain_tarik', 12.5, -24, -.15, .15); satu('KAIN', 'kain_tarik', 12.8, -27, .3, .15, nada=.86)
satu('GERAK', 'desau', 13.6, -29, -.2, .15); redam(15.2, 5, 1.9)
satu('KAIN', 'kain_berat', 14.7, -19, -.25, .2); satu('KAIN', 'kain_berat', 14.82, -21, .3, .2, nada=.85); satu('KAIN', 'kain_kibar', 15.1, -24, 0, .2); satu('KAIN', 'kain_desis', 15.4, -28, .4, .2)
satu('RENDAH', 'hentak', 16.35, -24, 0, .2); satu('BURUNG', 'kepak_dekat', 14.62, -28, .4, .15); satu('BURUNG', 'kepak_satu', 15.9, -33, -.6, .15)
satu('GERAK', 'desau', 17.2, -28, .2, .2); satu('RENDAH', 'gemuruh', 17.6, -27, 0, 0)
# ================================================================= 20-30 arkade Abbasiyah, kain hitam
hampar('BANGUN', 'tukang_batu', [(18.5, -60), (20.5, -29), (24, -26), (26.3, -28), (27.6, -40), (30, -36), (33, -31), (36, -36), (40, -60)], gema=.3)
for t0, db in ((22.0, -23), (22.5, -25), (24.0, -23), (24.4, -26)):
    satu('RUNTUH', 'runtuh_jauh', t0, db, rng.uniform(-.7, .7), .35, 'lembah'); satu('RUNTUH', 'runtuh_besar', t0 + .15, db - 3, rng.uniform(-.6, .6), .35, 'lembah', 4500)
tabur('RUNTUH', 'bata_jatuh', 22.0, 25.6, 9, -32, ruang='lembah'); satu('RUNTUH', 'debu_desir', 23.0, -32, .4, .2); satu('RUNTUH', 'debu_desir', 25.0, -33, -.4, .2)
satu('RENDAH', 'gemuruh', 21.6, -25, 0, 0); satu('RENDAH', 'gemuruh', 23.7, -26, 0, 0)
tabur('BANGUN', 'batu_ketuk', 21.4, 27, 16, -28); tabur('BANGUN', 'batu_geser', 22.5, 26.8, 6, -29); tabur('BANGUN', 'kerikil', 21.8, 26.6, 5, -31); tabur('BANGUN', 'kayu_sambung', 24, 27, 5, -31)
satu('GERAK', 'desau', 26.1, -28, .2, .15); redam(28.0, 6, 2)
satu('KAIN', 'tali', 26.6, -30, .3, .15); satu('KAIN', 'kain_berat', 27.25, -18, -.3, .22); satu('KAIN', 'kain_berat', 27.4, -20, .35, .22, nada=.82); satu('KAIN', 'kain_kibar', 27.6, -23, 0, .2, nada=.9)
satu('KAIN', 'kain_desis', 28.2, -27, -.4, .2); satu('RENDAH', 'hentak', 29.1, -22, 0, .2); satu('BURUNG', 'kepak_dekat', 27.88, -29, -.35, .15); satu('BURUNG', 'kepak_satu', 28.5, -33, .5, .15)
# ================================================================= 30-40 halaman Utsmani, kubah, menara
hampar('SUASANA', 'ruang_serambi', [(28, -60), (30, -34), (33, -35), (37, -60)], gema=.3, jauh=.5)
tabur('LANGKAH', 'gesek_jubah', 29.2, 33.5, 5, -33); satu('SUASANA', 'air_zamzam', 30.4, -29, -.55, .2); satu('SUASANA', 'air_zamzam', 32.2, -33, -.7, .25)
satu('BURUNG', 'dekut', 30.0, -31, .6, .2); satu('BURUNG', 'dekut', 32.8, -34, -.3, .25)
for t, p in ((30.8, -.5), (31.6, .5), (32.4, -.1), (33.2, .6), (34.0, -.6)): satu('BANGUN', 'kubah', t, -26, p, .4)
tabur('BANGUN', 'batu_ketuk', 30.4, 36, 11, -31); tabur('BANGUN', 'logam_singkat', 33, 37.5, 5, -34, gema=.4)
satu('RENDAH', 'gemuruh', 33.4, -27, 0, 0); satu('GERAK', 'desau', 33.0, -29, 0, .2)
# ================================================================= 17-45 rumah berdiri (selang waktu), menurut jadwal tiap rumah
# puncak dtk 34, 36-37, 39-40, 42; di dtk 17-27 lebih pelan karena sudah ada runtuhan dan tukang batu
hampar('NAIK', 'rumah_naik_ramai', [(t, max(-60, -36 + .54 * v - 3 * (t < 28)) if v > -3 else -60) for t, v in G['naik']], lebar=1, gema=.18, ruang='lembah', jauh=.3)
for t, v, p in G['rumah']:
    d = min(-22, max(-37, -30 + .45 * v)) - 3 * (t < 28)
    satu('NAIK', 'rumah_naik', t - .1, d, p, .22, 'lembah', 9000, rng.uniform(.85, 1.2), potong=1.35)
    satu('NAIK', 'rumah_mendarat', t + 1., d - 1, p, .3, 'lembah', 7000, rng.uniform(.85, 1.15))
    if rng.random() < .35: satu('NAIK', 'kayu_susun', t + rng.uniform(.3, .7), d - 5, p, .25, 'lembah', 8000, rng.uniform(.9, 1.15))
for t, p in ((30.9, -.7), (31.0, -.4), (31.9, .2), (32.4, .6), (32.5, .3), (34.6, .4), (35.3, -.1)): satu('NAIK', 'menara_naik', t - .2, -27, p, .35, 'lembah', None, rng.uniform(.9, 1.1), potong=1.6); satu('NAIK', 'rumah_mendarat', t + 1.1, -26, p, .4, 'lembah', None, .8)
# ================================================================= 36-50 kota Hijaz
hampar('KOTA', 'kota_lama', [(33, -60), (37, -30), (41, -26), (47, -27), (51, -31), (56, -60)], lebar=1, gema=.15, ruang='lembah', jauh=.25)
hampar('KOTA', 'pasar', [(34, -60), (38, -31), (42, -27), (45, -28), (50, -31), (54, -60)], lebar=1, gema=.2, ruang='lembah', jauh=.4)
hampar('KOTA', 'burung_walet', [(36, -60), (39, -36), (46, -35), (50, -40), (54, -60)], lebar=1, gema=.2, ruang='lembah', jauh=0)
hampar('BANGUN', 'tukang_kayu', [(35, -60), (38, -33), (43, -31), (47, -38), (50, -60)], gema=.3, ruang='lembah', jauh=.6)
tabur('KOTA', 'kuda', 37, 48, 4, -33, gema=.35, ruang='lembah', lp=5000); tabur('KOTA', 'kayu_buka', 39.5, 47, 9, -31, gema=.35, ruang='lembah'); tabur('KOTA', 'ternak', 40, 48, 2, -39, ruang='lembah', lp=2500)
tabur('BANGUN', 'kayu_sambung', 36.5, 44, 8, -33, ruang='lembah'); tabur('BANGUN', 'batu_ketuk', 36, 43, 7, -34, ruang='lembah')
satu('BURUNG', 'kepak_dekat', 45.46, -27, .3, .2); satu('BURUNG', 'kepak_jauh', 45.7, -30, -.2, .2); satu('GERAK', 'desau', 44.6, -31, -.3, .2); satu('GERAK', 'desau', 47.6, -31, .3, .2)
# ================================================================= 50-60 pembongkaran, galeri Saudi pertama
satu('GERAK', 'naik', 48.4, -29, 0, .2); satu('RENDAH', 'gemuruh', 49.8, -24, 0, 0); satu('RENDAH', 'gemuruh', 54.2, -25, 0, 0)
hampar('BANGUN', 'proyek_dekat', [(48.5, -60), (50.5, -27), (54, -25), (58, -28), (60, -35), (62.5, -32), (65, -29), (68, -33), (71, -60)], lebar=1, gema=.2, ruang='lembah', jauh=.5)
hampar('BANGUN', 'bangun_jauh', [(49, -60), (52, -31), (60, -34), (66, -30), (71, -38), (75, -60)], lebar=1, gema=.15, ruang='lembah', jauh=.3)
for t0, db in ((50.4, -23), (51.4, -26), (52.5, -24), (53.6, -26), (55.0, -24), (56.2, -27)):
    satu('RUNTUH', 'runtuh_besar', t0, db, rng.uniform(-.7, .7), .35, 'lembah', 6000); satu('RUNTUH', 'runtuh_jauh', t0 + .2, db - 2, rng.uniform(-.7, .7), .35, 'lembah')
tabur('RUNTUH', 'bata_jatuh', 50.4, 57, 10, -33, ruang='lembah'); satu('RUNTUH', 'debu_desir', 51.6, -33, -.4, .2); satu('RUNTUH', 'debu_desir', 55.6, -33, .4, .2)
for t, db, p in ((50.7, -24, -.4), (52.2, -25, .5), (53.7, -25, 0), (55.2, -26, -.5), (56.6, -27, .3)): satu('BANGUN', 'pondasi', t, db, p, .35)
tabur('BANGUN', 'kunci_ketuk', 51, 59, 7, -31, gema=.35); tabur('BANGUN', 'besi', 51, 58.5, 6, -31, gema=.4, ruang='lembah'); tabur('BANGUN', 'derek', 51, 58, 3, -31, ruang='lembah'); tabur('BANGUN', 'truk', 50.6, 57, 3, -30, ruang='lembah')
tabur('BANGUN', 'marmer', 55.5, 61, 8, -29, gema=.4, ruang='aula')
satu('BANGUN', 'pintu_logam', 57.9, -26, .25, .5, 'aula'); satu('BURUNG', 'kepak_dekat', 58.71, -26, -.4, .3); satu('BURUNG', 'kepak_satu', 59.2, -31, .3, .3); satu('GERAK', 'desau', 59.4, -28, 0, .25)
hampar('KOTA', 'lalulintas_jauh', [(49, -60), (54, -36), (59, -36), (62, -36), (65, -30), (69, -27), (74, -27), (78, -28), (80, -36)], lebar=1, gema=.1, ruang='lembah', jauh=.1)
# ================================================================= 60-70 naik ke udara, bukit, menara, jalan
satu('GERAK', 'naik', 61.4, -26, 0, .2); satu('GERAK', 'desau', 62.6, -23, -.3, .2); satu('GERAK', 'desau', 64.3, -24, .3, .2); satu('GERAK', 'desau', 66.2, -26, 0, .2)
for t, db in ((62.4, -22), (65.0, -25), (67.6, -27)): satu('RENDAH', 'gemuruh', t, db, 0, 0)
tabur('RUNTUH', 'batu_bukit', 62.8, 68, 5, -28, gema=.35, ruang='lembah', lp=5000)
for t0, db in ((61.8, -27), (64.4, -26), (66.0, -28)): satu('RUNTUH', 'runtuh_besar', t0, db, rng.uniform(-.7, .7), .4, 'lembah', 4500)
tabur('BANGUN', 'besi', 62.5, 69.5, 7, -33, gema=.45, ruang='lembah', lp=5000); tabur('BANGUN', 'derek', 63, 70, 3, -33, ruang='lembah', lp=5000); tabur('BANGUN', 'truk', 63, 69, 3, -32, ruang='lembah', lp=4500); tabur('BANGUN', 'pondasi', 62, 69, 6, -30, ruang='lembah')
hampar('KOTA', 'lalin_dekat', [(61, -60), (64, -31), (67, -27), (70, -27.5), (74, -29.5), (78, -31), (80, -40)], lebar=1, gema=.12, ruang='lembah', jauh=.25)
hampar('KOTA', 'jalan_layang', [(63, -60), (67, -30), (71, -28), (76, -30), (80, -40)], lebar=1, gema=.1, ruang='lembah', jauh=.4)
tabur('KOTA', 'mobil_lewat', 62.5, 79, 22, -29, sebar=4, pan=1, gema=.2, ruang='lembah', lp=9000); tabur('KOTA', 'bus_lewat', 64, 77, 5, -32, pan=.9, ruang='lembah', lp=5000); tabur('KOTA', 'motor', 63.5, 78, 5, -34, pan=1, ruang='lembah', lp=6000)
tabur('KOTA', 'klakson_jauh', 64, 78, 7, -32, pan=.9, gema=.6, ruang='lembah', lp=4500)
# ================================================================= 70-80 kota senja
hampar('KOTA', 'kota_dengung', [(56, -60), (62, -33), (66, -28), (71, -26), (77, -26), (78.6, -27.5), (80, -38)], lebar=1, gema=0, jauh=0)
hampar('KOTA', 'kota_senja', [(62, -60), (67, -29), (71, -25), (76, -25), (78.6, -26.5), (80, -36)], lebar=1, gema=.1, ruang='lembah', jauh=0)
hampar('KOTA', 'mesin_gedung', [(65, -60), (70, -37), (78, -37), (80, -60)], gema=.1, ruang='lembah', jauh=.2)
hampar('KOTA', 'burung_walet', [(69, -60), (72, -38), (77, -38), (80, -50)], lebar=1, gema=.3, ruang='lembah', jauh=0)
satu('GERAK', 'desau', 69.4, -29, 0, .2); satu('RENDAH', 'gemuruh', 70.4, -26, 0, 0); satu('RENDAH', 'hentak', 70.0, -24, 0, .3, 'lembah')
satu('BURUNG', 'kepak_jauh', 77.0, -31, .6, .2); satu('BURUNG', 'kepak_jauh', 78.2, -34, .3, .2)

# ================================================================= 80-85 orbit penutup
# Bunyi sampai dtk 78 tidak berubah; peredaan akhir (titik kurva >= 78 dan INDUK) mundur 5 dtk, dan kota malam terus hidup.
DURASI = 2041 / 24; ORBIT = 5.0
HAMPAR[:] = [(b, i, [(t + ORBIT if t >= 78 else t, v) for t, v in k], *sisa) for b, i, k, *sisa in HAMPAR]
INDUK = [(0, 0), (75.5 + ORBIT, 0), (78.5 + ORBIT, -3.5), (80.1 + ORBIT, -9)]; KAMERA.append((85, 1620))
satu('GERAK', 'desau', 80.5, -28, .35, .2); satu('GERAK', 'desau', 82.1, -30, -.35, .2); satu('RENDAH', 'gemuruh', 81.2, -28, 0, 0)
tabur('KOTA', 'mobil_lewat', 79, 84.2, 8, -30, sebar=4, pan=1, gema=.2, ruang='lembah', lp=8000); tabur('KOTA', 'motor', 79.5, 83.5, 2, -35, pan=1, ruang='lembah', lp=5500)
tabur('KOTA', 'klakson_jauh', 79, 83.5, 2, -33, pan=.9, gema=.6, ruang='lembah', lp=4200); satu('KOTA', 'bus_lewat', 81.3, -33, -.4, .25, 'lembah', 4500)
