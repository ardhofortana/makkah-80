"""Perpustakaan bunyi untuk ElevenLabs: id -> (petunjuk, durasi dtk, jumlah versi, menerus). Pemasangannya di arrangement.py.
Aturan (docs/BRIEF.md 12): tanpa musik, narasi, dialog, atau ucapan yang bisa dikenali. Keramaian hanya gumam yang melebur;
mix.py menumpuk 6-12 lapis dan mengaburkannya (kabur), jadi tidak ada kata yang bisa terbaca.
Hindari kata 'quiet', 'faint', 'very soft' di petunjuk: hasilnya nyaris hening. Keras lembutnya diatur di arrangement.py.
"""
_ = ' Clear detailed recording, good level, natural and realistic. No music, no voices, no speech.'
_r = ' Clear detailed recording, good level, natural. No music, no singing, no chanting, no recognisable words.'
_z = ' Natural recording at good level. No music, no melody, words blurred and unintelligible.'
_c = ' Close up foley, clean, no background, no music, no voices.'
EFEK = {}
def L(id, teks, dur, n, akhir=_): EFEK[id] = (teks + akhir, dur, n, True)       # menerus
def S(id, teks, dur, n, akhir=_c): EFEK[id] = (teks + akhir, dur, n, False)     # sekali

# ---- suasana alam dan kota lama
L('fajar_angin', 'Steady dry breeze blowing over sand and stone in an open desert valley at dawn.', 22, 2)
L('angin_terbuka', 'Strong steady wind on a mountain top, constant wide airy whoosh without pauses.', 22, 3)
L('burung_pagi', 'Many sparrows and small desert birds chirping together at sunrise in the open air, lively, constant.', 20, 2)
L('burung_walet', 'Flock of swifts circling and calling high above old city rooftops.', 14, 2)
L('desa_pagi', 'Busy ancient desert village at work in the morning: pottery and baskets being moved, grinding stone, wooden doors, sweeping, goats, continuous activity.', 18, 2)
S('ternak', 'A few goats bleating and a camel grunting in an old desert village, some distance away.', 6, 3, _)
L('pasar', 'Old market street: wooden cart wheels on dirt, donkey hooves, baskets and copper pots clattering, blurred indistinct crowd bustle.', 22, 3, _r)
L('kota_lama', 'Rooftop ambience of a dense nineteenth century stone city: distant hooves, carts, hammering, wooden shutters, birds, blurred human bustle.', 22, 3, _r)
S('kuda', 'Horse and wooden cart passing on a packed dirt street.', 6, 3, _)
L('ruang_serambi', 'Inside a large stone colonnade full of people walking, airy reverberant shuffle and hush, constant.', 16, 2, _r)
S('air_zamzam', 'Water poured from a leather bucket into a stone basin, rope and pulley creak.', 5, 3)
# ---- jamaah berzikir: gumam bersama yang samar; mix.py mengaburkannya lagi supaya tidak ada kata yang terbaca
# (petunjuk 'under their breath' hasilnya berbisik pelan; 'thousands' hasilnya desis tanpa suara manusia: ukur dengan check_effects.py)
L('zikir_dekat', 'Large congregation of men and women murmuring prayers together in low voices in a big stone courtyard, many overlapping human voices, soft rhythmic mumbling.', 22, 4, _z)
L('zikir_besar', 'Pilgrims in a huge crowd reciting softly, wave of many low male voices rising and falling together every few seconds, wide outdoor plaza.', 26, 2, _z)
L('gumam_orang', 'Small group of people close by, each whispering and murmuring a prayer to himself at a different pace, breathy, overlapping, constant.', 20, 1, _z)
L('gumam_lewat', 'Hundreds of pilgrims walking slowly past, all murmuring prayers under their breath, low overlapping voices of men and women, gentle rhythmic collective murmur, constant.', 22, 3, _z)
# ---- jamaah
L('ramai_besar', 'Enormous crowd of thousands murmuring together in an open plaza, dense blurred indistinct hum of people, constant, no single voice stands out.', 28, 4, _r)
L('ramai_sedang', 'Crowd of a few hundred people in an open stone courtyard, blurred indistinct murmur and movement, constant.', 22, 3, _r)
L('ramai_jauh', 'Huge crowd heard from far above, wide airy roar of people like distant surf, constant.', 22, 3, _r)
L('ramai_aula', 'Thousands of people inside a vast marble hall, blurred reverberant murmur with long natural echo, constant.', 22, 3, _r)
L('jubah_ramai', 'Continuous rustle of cotton robes from a dense moving crowd, constant cloth movement.', 16, 2)
L('langkah_pasir', 'Group of people walking barefoot on hard packed sandy ground, many overlapping footsteps, constant, no pauses.', 14, 3)
L('langkah_ramai', 'Hundreds of bare feet shuffling on stone, constant uninterrupted mass of footsteps.', 20, 3)
L('langkah_marmer', 'Dense crowd walking barefoot on polished marble in a huge hall, constant uninterrupted shuffle, no pauses.', 20, 3)
S('gesek_jubah', 'Long cotton robe rustling as one person walks past.', 4, 6)
# ---- merpati
S('dekut', 'Two pigeons cooing, low and warm.', 5, 4)
S('kepak_dekat', 'Small flock of pigeons taking off close by, uneven wing flaps, then flying away.', 4, 6)
S('kepak_jauh', 'Flock of pigeons passing overhead, light wing flutter.', 5, 4)
S('kepak_satu', 'A single pigeon taking off, quick wing flaps.', 2, 5)
# ---- kain
S('kain_desis', 'Large cotton sheet sliding down a wall, long smooth hiss, settling at the end.', 4, 3)
S('kain_tarik', 'Large cotton cloth being pulled upwards along rough stone, dragging friction, rope creak.', 4, 3)
S('kain_berat', 'Very heavy woven cloth unrolling and dropping, deep folds, air caught underneath, hem landing.', 5, 5)
S('kain_kibar', 'Huge heavy fabric billowing and flapping slowly in the wind.', 5, 4)
S('tali', 'Thick rope creaking under load, running over a wooden pulley.', 4, 3)
# ---- tukang dan bahan
L('tukang_batu', 'Many masons working at once, chisels and hammers tapping stone at different distances, busy continuous building site, no machines.', 20, 3)
L('tukang_kayu', 'Carpenters hammering pegs and sawing wood by hand, several workers at different distances, busy and continuous, no machines.', 18, 3)
S('batu_geser', 'Heavy stone block sliding on stone and settling into place.', 3, 5)
S('batu_ketuk', 'A heavy stone block set down on stone, single dull knock with small grit.', 1.5, 10)
S('kerikil', 'Small stones and grit trickling down, then a heavy beam lands.', 4, 4)
S('kayu_sambung', 'Wooden beam joining another wooden beam, dull knock and a short creak.', 2, 8)
S('kayu_buka', 'Old wooden lattice shutter opening with a dry creak.', 2, 5)
S('logam_singkat', 'Small metal finial being fixed on a pole, one short bright clink.', 1.5, 5)
S('kubah', 'Massive stone vault settling into place, deep stone rumble and a hollow thump.', 4, 4)
S('marmer', 'Large marble slab laid down on mortar, heavy smooth stone contact.', 2, 6)
# ---- bangunan berdiri (selang waktu): batu bergesek naik, balok tersusun cepat, lalu mendarat
S('rumah_naik', 'A stone house rapidly assembling itself out of the ground: heavy stone grinding upwards, blocks stacking quickly one on another, ending with a solid thump.', 3.5, 8, _)
L('rumah_naik_ramai', 'Dozens of stone buildings rising from the ground at once: continuous heavy grinding of stone, masonry blocks stacking and knocking, wooden beams, deep rumble, dense and constant.', 20, 3, _)
S('rumah_mendarat', 'A heavy stone building settles onto the ground, one deep solid thud with grit and dust.', 2, 6)
S('kayu_susun', 'Wooden beams and lattice shutters snapping into place one after another quickly, dry wooden clatter.', 2.5, 5)
S('menara_naik', 'A tall stone tower pushing upwards out of the ground, long rising heavy stone grind, ending with a deep firm thump.', 4, 3, _)
# ---- runtuhan
S('runtuh_jauh', 'Mud brick house crumbling slowly, low rumble, bricks tumbling, not explosive.', 6, 5)
S('runtuh_besar', 'Large old stone and brick buildings demolished, long heavy rumble, masonry and rubble falling, dust settling.', 8, 5)
S('bata_jatuh', 'A handful of bricks tumbling and breaking on the ground.', 3, 5)
S('kayu_patah', 'Old wooden roof beam cracking and snapping.', 3, 4)
S('debu_desir', 'Dry sand pouring steadily onto the ground with small pebbles, long constant hiss.', 8, 3)
S('batu_bukit', 'Rocky hillside being broken up, big boulders cracking and rolling down, heavy.', 8, 3, _)
# ---- pembangunan modern
L('proyek_dekat', 'Busy modern construction site: excavator engine, truck reversing, steel beams clanking, crane motor, continuous.', 22, 3)
L('bangun_jauh', 'Large construction site heard from a hill, low machinery and knocks, continuous.', 20, 2)
S('derek', 'Tower crane motor turning, steel cable tension, load swinging.', 7, 3, _)
S('truk', 'Heavy dump truck driving past and unloading gravel.', 8, 3, _)
S('besi', 'Steel beam dropped on a stack of steel, heavy metallic clang with echo.', 3, 5)
S('pondasi', 'Heavy concrete foundation block settling into the ground, low thud.', 3, 5)
S('kunci_ketuk', 'Two dull metallic hammer hits on concrete at a construction site.', 2, 4)
S('pintu_logam', 'Large heavy bronze door closing slowly, low boom in a wide hall.', 5, 2)
# ---- kota modern
L('lalin_dekat', 'Busy city avenue at rush hour, many cars and buses passing continuously left and right, engines and tyres, dense.', 26, 3)
L('lalulintas_jauh', 'Continuous traffic on a multi lane road in a valley, steady rumble and tyre wash, no sirens.', 22, 3)
L('jalan_layang', 'Elevated highway with fast cars, constant tyre roar passing left and right.', 20, 2)
L('kota_senja', 'Huge modern city at dusk heard from a hilltop, wide layered hum of traffic, distant engines and activity.', 26, 3)
L('kota_dengung', 'Deep low rumble of a huge modern city, heavy continuous bass hum of traffic, ventilation and generators.', 26, 3)
L('mesin_gedung', 'Rooftop air conditioning units of large hotels, steady mechanical hum.', 16, 1)
S('mobil_lewat', 'Single car driving past at medium speed on a city road, engine and tyre noise approaching and fading.', 5, 8, _)
S('bus_lewat', 'City bus driving past, deep diesel engine, air brakes.', 6, 3, _)
S('motor', 'Small motorcycle passing by on a city street.', 5, 3, _)
S('klakson_jauh', 'A few short car horns far away across a large city, echoing between tall buildings.', 8, 4, _)
# ---- rendah dan gerak kamera
L('dengung_rendah', 'Dark deep sub bass rumble, massive empty space, slow breathing low drone without melody.', 26, 3)
S('gemuruh', 'Deep low rumble swelling up slowly then fading, the ground trembling, heavy sub bass.', 8, 5, _)
S('hentak', 'Single deep soft cinematic boom, heavy sub bass impact with long tail.', 4, 4, _)
S('desau', 'Large airy whoosh sweeping past slowly, wide and deep, wind-like.', 5, 6, _)
S('naik', 'Airy low wind swell rising slowly in intensity, no melody.', 6, 3, _)

# ---- film proses 30 detik (making_of/sound.py)
L('pensil_gores', 'Graphite pencil sketching fast on textured drawing paper, many short confident strokes, scratchy paper grain, continuous.', 6, 2, _c)
L('pensil_arsir', 'Rapid back and forth pencil hatching and shading on rough paper, continuous rhythm.', 5, 2, _c)
S('kertas_taruh', 'One printed photograph sliding and landing on a wooden desk, light paper slap.', 1, 6)
L('peta_garis', 'Fine pen plotter drawing thin lines quickly, delicate mechanical ticking and light servo movement, continuous.', 6, 2, _c)
S('wus_halus', 'Smooth airy cinematic whoosh passing by, clean soft wind sweep, one single pass.', 2, 5)
S('jala_kaca', 'Delicate glassy crackle spreading outward, tiny crystal ticks like thin wires snapping into place, no melody.', 3, 3)
S('balok_taruh', 'Several smooth wooden building blocks set down one after another on a table, clean solid knocks.', 3, 3)
S('dentum_lembut', 'One deep soft low boom with a short warm tail.', 3, 2)
