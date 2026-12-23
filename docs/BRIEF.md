# BRIEF: Makkah 80 detik

Spesifikasi untuk tahap 2 (animatic) dan tahap 5 (build oleh banyak agen). Rencana besarnya ada di [PLAN.md](PLAN.md). Angka atlas yang siap dipakai kode ada di [`refs/atlas/atlas_data.json`](../refs/atlas/atlas_data.json). Catatan riset lengkap beserta tautan sumbernya ada di [`docs/research/`](research/).

Versi 1.1, 20 Desember 2026. Versi 1.1 menambahkan hasil pemeriksaan tahap 2: orientasi Ka'bah dari OpenStreetMap, medan dan cakrawala dari DEM, dan posisi kamera akhir dari matchmove foto senja HD.

## Cara membaca

Setiap angka diberi tingkat kepastian:

| Tanda | Arti | Cara memakai |
|---|---|---|
| **A** | Resmi, terukur, atau konsisten antarsumber | Pakai apa adanya |
| **B** | Ada sumbernya, tapi perkiraan atau antarsumber berbeda | Pakai nilai yang disebut di sini, simpan sebagai parameter yang mudah diubah |
| **C** | Tidak ada sumber yang baik; perkiraan beralasan | Pakai sebagai titik awal, periksa dengan foto acuan |
| **✱** | Belum dicek ke halaman aslinya | Lihat [bagian 16](#16-belum-pasti-dan-cara-memeriksanya) |

**Batas riset versi ini.** Banyak situs sumber tidak bisa dibuka dari sesi riset (Saudipedia, Wikipedia, Arab News, Archnet, Gutenberg, archive.org), dan jatah pencarian web habis di tengah jalan. Hampir semua angka berasal dari cuplikan hasil pencarian. Karena itu, praktis semua angka bertanda ✱ kecuali yang dihitung sendiri. Angka-angka itu cukup untuk animatic dan kotak abu-abu, tapi harus dicek sebelum modul detail yang memakainya dibangun.

## 1. Satuan, koordinat, orientasi

**Sistem koordinat adegan**

| | |
|---|---|
| Titik nol | Titik tengah denah Ka'bah, di permukaan lantai mataf |
| Sumbu | +X timur, +Y utara, +Z atas. Satuan meter |
| Lokasi nyata | `21.422517 N, 39.826182 E` (A, titik tengah tapak Ka'bah di OSM, way 103914569) |
| Ketinggian lantai mataf | ±277 m dpl (B, angka kota). DEM SRTM tidak bisa mengukurnya karena sel 30 m ikut memuat galeri (terbaca ±295 m); 277 m tetap dipakai sebagai titik nol tinggi |
| Hasta (cubit) | **0,485 m** (C). Dipilih karena tiga hitungan cocok: 27 hasta = 13,09 m (tinggi Ka'bah kini 13,1 m), 6 hasta 10 jari = 3,11 m (pintu kini 3,10 m), 404 hasta = 196 m (panjang denah Abbasiyah) |

**Orientasi Ka'bah.** Atlas memakai mata angin sederhana. Model mengikuti kenyataan:

| Unsur | Atlas | Kenyataan | Kepastian |
|---|---|---|---|
| Sudut Hajar Aswad | Tenggara | Sudut **timur**, mengarah **105°** dari titik tengah | A (OSM) |
| Sudut lain | – | Iraqi di utara (8°), Syami di barat (286°), Yamani di selatan (187°) | A (OSM) |
| Pintu | Sisi timur | Dinding **timur laut** (NE), menghadap **56,3°**, dekat ujung Hajar Aswad. Ambang 2,22 m, lebar 1,9 m (tag OSM) | A (OSM) |
| Hijr dan mizab | Utara | Dinding **barat laut** (NW), menghadap **326°** | A (OSM) |
| Sumbu panjang | – | **146,3°/326,3°** (arah dinding NE dan SW) | A (OSM) |

Kalau dibandingkan, atlas sama dengan bangunan nyata yang diputar ±30° searah jarum jam. **Sudah dicek ke OpenStreetMap (tahap 2):** keempat sudut Ka'bah, pintu, Hijr, dan Maqam di OSM cocok dengan BRIEF. Halaman Utsmani dan bukaan mataf kini justru menghadap kira-kira ke mata angin (diputar 9,4°), jadi Ka'bah tampak miring ±35° terhadap halaman. Angka ini dipakai di `source/lib/plan.py`.

Akibatnya untuk tawaf: dilihat dari atas, jamaah bergerak berlawanan arah jarum jam. Kalau kamera di timur laut memandang ke barat daya, jamaah di depan Ka'bah bergerak dari kiri ke kanan layar.

## 2. Garis waktu: tahun sejarah per detik film

Mesin era membaca tabel ini. Setiap objek menyimpan `t_in` dan `t_out` dalam detik film.

| Detik film | Tahun | Peristiwa yang terlihat |
|---|---|---|
| 0 | ±630 | Ka'bah bangunan Quraisy, pelataran terbuka di antara rumah |
| 7–9 | ±634–638 | Kain putih turun di atas kain bergaris |
| 8–10 | 638 | Rumah tepi runtuh berdebu (physika). Dinding rendah Umar mulai terbentuk |
| 10–11 | 646/647 | Serambi kayu Utsman |
| 12–14 | 683–685 | Ka'bah Ibnu Zubair: memanjang ke arah Hijr, lebih tinggi, dua pintu setinggi tanah. Kain putih terangkat sekitar dtk 13 |
| 14,7–16,5 | ±685 | Kain merah turun |
| 17–19 | 692–693 | Perubahan al-Hajjaj: dinding NW kembali ke fondasi Quraisy, pintu barat ditutup, ambang timur naik |
| 20–22 | 709 | Tiang marmer al-Walid |
| 22–26 | 754–785 | Perluasan Abbasiyah (al-Mansur, al-Mahdi), arkade, menara pertama |
| 26–27 | 894–918 | Tambahan Dar al-Nadwa (utara) dan Bab Ibrahim (barat) |
| 27,3–29,2 | lompatan ke ±1200 | Kain hitam turun. Tidak boleh diberi tanggal al-Mahdi |
| 30–34 | 1571–1577 | Atap datar berganti kubah Utsmani (152 menurut hitungan Mekah, satu per petak muka serambi) |
| 30,5–36 | 1540–1663 | Isi halaman: Kubbatain, mimbar, lengkung Bab al-Salam dalam, lalu Zamzam dengan Maqam Syafi'i dan maqam Hanafi, Maliki, Hanbali |
| 34–39 | 1600-an–1700-an | Menara bertambah menjadi 7. Ka'bah dibangun ulang 1630–31 tanpa adegan banjir (bentuknya tidak berubah) |
| 40–50 | ±1880 | Kota Hijaz rapat dengan rawashin, mengacu pada foto Sadiq Bey |
| 50–52 | 1955–56 | Bukit Safa dipisah dari Abu Qubais, Mas'a mulai dipadukan |
| 52–58 | 1956–1973 | Galeri Saudi pertama di luar serambi Utsmani |
| ±56 | 1967 | Bangunan Maqam Ibrahim diganti selubung kecil |
| ±57 | 1960-an | Bangunan Zamzam di mataf hilang ✱ |
| 60–63 | 1988–1993 | Sayap barat Raja Fahd dan plaza |
| 63–65 | 2002 | Benteng Ajyad dan bukit Bulbul diratakan |
| 65–68 | 2004–2012 | Abraj Al Bait naik bertahap |
| 66–70 | 2006–2020-an | Jabal Omar diratakan, perluasan utara, perluasan mataf |
| 70–80 | ±2025 | Makkah modern saat senja |

**Tidak ditampilkan:** jembatan mataf sementara 2013–2016, banjir 1630, dan peristiwa atau tokoh mana pun.

## 3. Ka'bah per zaman

**Denah badan dinding saat ini** (B ✱, satu set ukuran yang banyak dikutip):

| Dinding | Panjang | Isi |
|---|---|---|
| NE (Hajar Aswad → Iraqi) | 11,68 m | Pintu, Multazam |
| SW (Yamani → Syami) | 12,04 m | Bekas pintu barat |
| SE (Hajar Aswad → Yamani) | 10,18 m | |
| NW (Iraqi → Syami) | 9,90 m | Hijr, mizab |

Denahnya bukan persegi panjang sempurna. Sudut-sudut dari titik tengah menurut OSM (A), dengan x timur dan y utara: Hajar Aswad (+7,50, −2,05), Iraqi (+1,03, +7,64), Syami (−7,54, +2,22), Yamani (−0,91, −7,76). Panjang dinding di OSM: NE 11,65 m, SW 11,99 m, SE 10,16 m, NW 10,14 m. Tiga yang pertama cocok dengan tabel di atas dalam 5 cm; dinding NW lebih panjang 24 cm. Model memakai sudut OSM (`source/lib/coords.py`).

Kaki marmer miring (*syadzarwan*) adalah benda terpisah di tiga sisi; sisi Hijr tidak memilikinya. Tinggi 25–50 cm, lebar 40–90 cm, dengan cincin kuningan untuk mengikat kiswah (B ✱).

| Zaman | Tinggi | Denah | Pintu | Bahan | Kepastian |
|---|---|---|---|---|---|
| Quraisy (±608 → 683) | 18 hasta = **8,73 m** | Sama dengan kini | Satu, di dinding NE, ditinggikan. Ambang ±1,94 m (C, disamakan dengan pemulihan al-Hajjaj) | Selang-seling lapisan batu dan kayu jati, diplester | B untuk tinggi dan bahan |
| Ibnu Zubair (684 → 692) | 27 hasta = **13,1 m** | Dinding NE dan SW diperpanjang **±3,1 m ke arah NW**, masuk ke area Hijr | **Dua pintu setinggi tanah**: timur (NE) dan barat (SW). Daun pintu 11 hasta = 5,3 m | Batu (C) | B |
| Al-Hajjaj → kini (693 →) | **13,1 m** (kini) | Kembali seperti kini | Pintu barat ditutup. Ambang timur 4 hasta = 1,94 m (kini 2,13–2,25 m). Daun pintu ±3,1 m | Batu granit abu-abu (C ✱) | B |
| Pintu emas 1979 | | | 3,10 × 1,90 m, tebal 0,50 m, dua daun | Emas | B |

- Dua pintu Ibnu Zubair ada di sisi yang berlawanan. Dari satu sudut pandang **hanya satu yang boleh terlihat** (aturan atlas).
- Sumber lain menyebut tinggi Ka'bah kini 14 m. Angka ini dicek sebelum close-up dtk 13 dan 28.
- Hajar Aswad: di sudut timur, dalam bingkai perak. Tinggi pusatnya dari lantai antara 1,1 dan 1,5 m (✱, belum dicek).

## 4. Di sekitar Ka'bah

| Unsur | Ukuran dan letak | Zaman terlihat | Kepastian |
|---|---|---|---|
| Hijr Ismail | Dinding marmer putih setinggi ±1,3 m. Tebal 0,90 m kini, ±1,5 m sebelum abad ke-20. Kedalaman dari dinding NW ke sisi dalam lengkung 8,44 m. Denah huruf U memanjang, bukan setengah lingkaran. Bukaan di kedua ujung 2,23 dan 2,30 m | Semua zaman. Pada masa Ibnu Zubair sebagian Hijr masuk ke dalam bangunan | A− untuk tinggi, B untuk lainnya |
| Mizab | Di puncak dinding NW, di tengah. Panjang 2,58 m, yang menjorok ±2,0 m. Talang 26 × 23 cm | Semua zaman. Emas sejak 1996, kotak jati berlapis emas 1859–1996 | B |
| Maqam Ibrahim | ±10–11 m dari dinding pintu ke arah timur | Bangunan berkubah sampai 1967; selubung kaca 1967–1997; selubung kuningan dan kaca setinggi ±3,5 m sejak 1997 | B. Ukuran bangunan lama belum ada |
| Zamzam | ±20 m di timur Ka'bah, lebih ke selatan dari Maqam | Bangunan di atas sumur pada masa Utsmani dan foto 1880; hilang dari permukaan mataf sejak 1960-an | ✱ belum diriset |
| Lantai mataf | Pasir dan kerikil di masa awal → oval batu atau marmer dengan pelataran kerikil dan jalur ke pintu-pintu (Utsmani) → marmer putih (sejak 1970-an–80-an) | | ✱ |
| Tiang lampu Utsmani | Cincin tiang logam ramping di sekeliling mataf, dihubungkan batang dengan lampu minyak kaca | Utsmani sampai awal era Saudi | ✱ (ingatan atas Burton, jumlah tiang belum dicek) |
| Dinding Umar | Rendah, "kurang dari tinggi orang": **1,5–1,8 m** (C), dengan lampu minyak di atasnya | Dari dtk 9 | B |

## 5. Masjid per tahap

| Tahap | Tahun | Ukuran | Bentuk | Menara | Kepastian |
|---|---|---|---|---|---|
| Pelataran terbuka | 630–634 | ±2.100 m² | Tanpa dinding; rumah langsung menghadap mataf; lorong di semua sisi | 0 | C |
| Umar | 638 | ±3.600 m² | Dinding rendah dengan lampu | 0 | B |
| Utsman | 646/647 | Sedikit lebih luas | Serambi beratap satu baris, tiang kayu. Usulan: dalam 3–4 m, tinggi bersih 3–4 m, atap datar dari balok, pelepah, dan lumpur | 0 | B / C |
| Al-Walid | ±709 | +1.725 m² | Tiang marmer menggantikan kayu, mosaik di lengkung (dibuat abstrak), atap jati | 0 | B |
| Abbasiyah | 754–785 | ±**196 × 142 m**, ±28.000 m², sumbu panjang **timur–barat** (revisi 20 Des 2026; model: tapak sama dengan Utsmani, 188 × 132 m) | Arkade 3 baris di atas tiang marmer, atap datar, Ka'bah di tengah | 1 (al-Mansur, barat), lalu +3 bermahkota bergerigi (al-Mahdi) | B |
| Tambahan abad ke-9–10 | 894–918 | ±30.000 m² | Halaman tambahan di utara (Dar al-Nadwa) dan barat (Bab Ibrahim) | 4 → 7 bertahap | B |
| Utsmani | 1571–1577 | Dinding luar ±192 × 132 m (Archnet), halaman ±164 × 108 m (Ali Bey), sumbu panjang **timur–barat**; model 188 × 132 m dan halaman 160 × 108 m. **19 pintu, 39 lengkung** (Burckhardt, Burton; lihat `docs/research/E_ottoman_mosque.md`) | Arkade **4 baris di timur, 3 di sisi lain**. Lengkung runcing. **152 kubah** kecil putih berkapur, satu di atas setiap petak. 450–555 tiang (marmer dan batu setempat). Sebagian dinding dan menara bergaris kuning, merah, dan biru. Halaman lebih rendah dari jalan kota | **7** pada abad ke-19, tinggi ±35–45 m (C) | A untuk kubah dan menara, B lainnya |
| Saudi pertama | 1955–1973 | 160.168 m² | Galeri 3 lantai (basemen, dasar, satu) di **luar** serambi Utsmani yang dipertahankan, lengkung 5 m bergaya sama. Mas'a 394 × 20 m, 2 lantai | 7 × **89 m** (B; sumber lain 4 atau 2) | B |
| Raja Fahd | 1988–1993 | +76.000 m², plaza ±86.000 m² | Sayap barat daya antara Bab al-Malik Abdulaziz dan Bab al-Umrah. Basemen setinggi 4,30 m, lantai dasar 9,80 m, lantai satu, atap. 3 kubah | +2 (89 atau 96 m) | B |
| Perluasan ketiga | 2011–2020-an | Bangunan utara 320.000 m² + halaman 175.000 m² | Gedung utara 5–6 lantai ibadah, Gerbang Raja Abdullah. Mas'a 394 × **40 m**, 4 lantai. Mataf diperluas 20 m ke zona serambi lama ("Riwaq Saudi") | 13 menara kini, 98–**137 m** | B |
| Abraj Al Bait | 2004–2012 | Podium 15 lantai ±115 m | 7 menara di **selatan**, di seberang plaza Bab al-Malik Abdulaziz. Menara Jam **601 m**, muka jam ±43 × 43 m, bulan sabit emas ±23 m. Menara lain 220–279 m | – | A untuk 601 m, B lainnya |

**Serambi Utsmani kini (B):** cuplikan drone 01:06,5 memperlihatkan deret lengkung runcing dari batu kuning kecokelatan dengan kubah kecil putih di atasnya. Deret itu membingkai mataf, di depan Riwaq Saudi yang putih dan bertingkat. Tiang-tiangnya marmer abu-abu dengan cincin gelap. Yang belum pasti adalah apakah seluruh cincin dipasang kembali utuh, dan di posisi aslinya.

## 6. Kota dan medan

**Bukit** (B ✱). Dalam mesh, ikuti angka DEM; angka ensiklopedia hanya untuk label.

| Bukit | Puncak | Letak dari Ka'bah | Perubahan |
|---|---|---|---|
| Abu Qubais | 372 atau 420 m | Timur, 280–370 m | Safa dipisah 1955–56; istana di puncak |
| Qu'ayqi'an (Jabal Hindi) | 427 m | Busur barat–barat laut–utara | Lereng Syamiyah dibersihkan untuk perluasan ketiga |
| Khandama | 420 m | Timur–tenggara, di belakang Abu Qubais | Dilalui terowongan jalan |
| Bulbul / Ajyad | ±150 m di atas sudut SW masjid | Selatan–barat daya | Benteng Ajyad dan bukit diratakan Januari 2002 → Abraj |
| Jabal Omar | Tidak ditemukan | Barat–barat daya, menempel masjid (C) | Diratakan sejak 2006–2008 |
| Jabal al-Nour, Thawr | 513–642 m, 750–759 m | Latar jauh, timur laut dan selatan | – |

- **Batuan:** diorit dan granodiorit Prakambrium, abu-abu kehijauan sampai abu-abu gelap, banyak retakan (A). Permukaan yang lapuk lebih cokelat-gelap (C). Lereng potongan modern berlapis *shotcrete* abu-abu dan jaring kawat. Hampir tanpa tumbuhan (C).
- **Lembah:** Wadi Ibrahim turun dari al-Ma'la di utara–timur laut, melewati Haram, ke al-Misfalah di selatan–barat daya (C, dari nama tempat). Haram ada di titik terendah.
- **Rumah abad ke-7** (C): 1–2 lantai, batu kering atau batu berlumpur dan bata lumpur, atap datar dari batang kurma dan kayu berlapis lumpur. Rumah berdiri sampai ke tepi pelataran, dengan lorong di antaranya.
- **Rumah Hijaz ±1880** (B):
  - 3–4 lantai, 5–6 untuk rumah tinggi dekat Haram.
  - Tinggi antarlantai ±3,5–4 m (C).
  - Dinding batu setempat berspesi lumpur, tebal 60–75 cm di bawah dan ±35 cm di atas, diplester dan dikapur. Banyak juga yang tidak dikapur dan tampak abu-abu gelap. Makkah memakai batu setempat, **bukan batu karang** seperti Jeddah.
  - Ada balok kayu mendatar (*takliilah*) di antara lantai.
  - Teras atap dikelilingi parapet setinggi ±2 m dengan kisi bata merah-putih.
  - Rawashin dari jati atau kayu jawi: lebar 2,4–2,8 m, menjorok 0,4–0,7 m, tinggi ±3–3,5 m per lantai, sering bertumpuk beberapa lantai, di atas penyangga batu. Warna kayu alami, cokelat, hijau pudar. Rawashin Makkah disebut paling tinggi dan besar.
  - Lebar gang diukur dari foto 1880 dengan lebar rawashin sebagai penggaris.
- **Kota modern:**
  - Tapak bangunan dan jalan dari OpenStreetMap, tinggi dari `height` atau `building:levels`.
  - Jalan mengikuti lembah dan terowongan, **tidak boleh berbentuk cincin sempurna** (aturan atlas).
  - Tinggi hotel Jabal Omar, Hilton, dan Swissôtel dicari di tahap 2.

## 7. Bahan dan palet

| Bahan | Zaman | Catatan |
|---|---|---|
| Batuan bukit | Semua | Diorit abu-abu kehijauan sampai gelap, retak, debu cokelat di celah |
| Tanah pelataran | 630–abad ke-16 | Pasir padat dan kerikil, jejak kaki |
| Batu rumah dan dinding awal | 630–1950-an | Batu setempat abu-abu gelap, sebagian batu Syumaisi merah kekuningan, spesi lumpur |
| Plester dan kapur | Abad ke-10–1950-an | Putih tulang sampai krem, belang dan lapuk; kotoran mengalir ke bawah |
| Kayu | Semua | Kurma dan kayu kasar (awal); jati (Umayyah, rawashin); warna alami, cokelat, hijau pudar |
| Marmer | 709 → kini | Tiang Umayyah dan Abbasiyah; lantai mataf putih (sejak 1970-an–80-an); dinding Hijr putih |
| Kubah Utsmani | 1571 → | Plester kapur putih, sedikit kusam |
| Galeri Saudi | 1955 → | Batu abu-abu dan batu buatan (C ✱), lengkung krem |
| Kain kiswah | Semua | Bergaris merah-putih samar → putih → merah → hitam, dengan sabuk ornamen abstrak emas |
| Lampu modern | 1970-an → | Galeri putih hangat ±3.000–3.500 K; mataf putih netral ±4.000–5.000 K; jam hijau dan putih; lampu jalan oranye natrium bercampur LED putih (C) |

## 8. Jamaah

**Jumlah per detik:** ikuti tabel atlas di `atlas_data.json`, dari 387 menjadi 32.000 figur, dibagi tawaf, pelataran, dan galeri.

**Muncul dan hilang** (revisi 21 Des 2026): figur tidak pernah tumbuh dari lantai atau tenggelam ke lantai; ukurannya selalu penuh. Figur baru muncul satu per satu dengan opasitas naik halus selama 1 dtk (bayangannya ikut), dan yang pergi memudar 1 dtk. Figur baru hanya boleh mulai muncul bila selama 1 dtk itu ia di luar bingkai atau kecil di layar (tinggi tubuh < 4% tinggi bingkai, artinya kamera jauh). Bila jumlah harus dikurangi, yang dipilih untuk pergi juga yang tidak tampak besar. Kepergian struktural (lingkar tawaf menyempit ke elips tiang lampu, tapak bangunan) dimajukan sampai 6 dtk ke saat kamera jauh bila ada; bila tidak ada, figur memudar pada waktunya. Ujung lajur pejalan hanya memudar. Figur yang sudah ada di detik 0 tidak memudar. Lihat `source/greybox/crowd.py` (Lensa, bahan_pudar).

**Busana dan jarak kamera** (revisi 22 Des 2026): kain figur disimulasikan (`source/detail/figures_cloth.py`, bake di `cache/bake/crowd/`, sekitar 30 menit CPU bila diulang). 32 varian berbobot zaman; pergantian busana terjadi selagi kamera jauh (dtk 18,5-25,5; 33,5-40,5; 50,5-56,5; 57,5-61). Selama kamera rendah tidak ada tubuh lebih dekat dari 9 m ke lensa. Payung 13-17 % pada siang hari, nol sejak dtk 74.

**Parameter gerak** (B ✱ dari studi tawaf; C untuk tabel turunan):

| Parameter | Nilai |
|---|---|
| Arah | Berlawanan arah jarum jam dari atas, Ka'bah di kiri jamaah, mulai dan selesai sejajar sudut Hajar Aswad, selalu di luar Hijr (A) |
| Kepadatan puncak | 7–8 orang/m² dekat dinding, >9 di sudut Hajar Aswad, ±1 orang/m² pada jarak ±40 m |
| Kecepatan menurut kepadatan | ≤0,5/m²: 1,2–1,3 m/s · 1: 1,0–1,1 · 2: 0,75–0,9 · 4: 0,5–0,65 · 6: 0,35–0,45 · 7–8: 0,25–0,35 · >9: berhenti-jalan dengan jeda 0,5–2 dtk |
| Kecepatan menurut jarak dari pusat Ka'bah | 10 m: 0,33 · 20 m: 0,6 · 30 m: 0,8 · ≥40 m: 1,05–1,2 m/s |
| Putaran | Saat padat, kerumunan berputar hampir seperti piringan, ±1,5–1,9°/dtk di semua jari-jari |
| Masuk dan keluar | Masuk dari tepi mataf, bergeser ke dalam 0,05–0,1 m/s sambil berputar. Keluar pada putaran ke-7 dekat garis Hajar Aswad atau sisi Maqam |
| Garis mulai | Melambat 1–2 dtk, tangan kanan diangkat ke arah sudut Hajar Aswad |
| Ramal | Pria pada 3 putaran pertama tawaf umrah: langkah +15–25%, hanya bila kepadatan <3/m² |
| Sai | 394 m sekali jalan, 7 lintasan, lurus bolak-balik. Jalan 1,0–1,3 m/s; pria berlari kecil 1,8–2,5 m/s di bagian ±50 m bertanda hijau. Di Mas'a sejak 1956 |
| Tubuh | Tinggi pria N(169, 7,5) cm, wanita N(157, 7) cm. Elips tubuh 0,60 × 0,45 m, jari-jari agen 0,22–0,28 m. 47,7% wanita (A, Haji 2024) |
| Langkah | Frekuensi = 1,95 Hz × (1 − 0,33·s), dengan s = 0 saat bebas dan 1 saat macet. Panjang langkah = kecepatan / frekuensi. Pada 0,33 m/s langkahnya ±0,25 m |

**Busana per zaman.** Semua kepala polos, tanpa mata, hidung, atau mulut.

| Zaman | Pria | Wanita | Kepastian |
|---|---|---|---|
| Abad ke-7 | Ihram putih (izar dan rida') saat ibadah. Sehari-hari: qamis, jubah wol, kain bergaris Yaman, sorban | Khimar dan jilbab, kain lebar | B |
| Palet abad ke-7 | Wol dan bulu unta tak dicelup (krem, beige, cokelat), bulu kambing hitam, katun putih tulang; sedikit biru nila dan kain bergaris merah-kuning | | C |
| Utsmani dan 1880 | Mayoritas ihram putih. Jamaah dari banyak negeri: Utsmani (sorban atau fez, jubah panjang), Mesir, Maghribi (burnus), India, Melayu-Jawa (sarung, kopiah), Persia, Afrika | Kain luar gelap | C, cocokkan dengan pelat foto 'Abd al-Ghaffar |
| 1950-an–1970-an | Ihram putih; warga dengan thobe putih dan ghutra; payung hitam | Abaya hitam atau busana negeri asal | C |
| Kini | Ihram putih saat haji dan umrah; busana nasional di luar ihram | Abaya hitam, putih, dan busana banyak negeri | A / B |
| Kini, tambahan | Payung 5–20% saat matahari siang (hampir 0% malam), kursi roda 1–3% di cincin luar dan lantai atas, petugas berseragam khaki | | C |

Kain ihram: dua lembar ±1,8 × 1,0–1,1 m. Untuk tawaf umrah, bahu kanan pria terbuka (*idtiba'*).

## 9. Merpati

**Jadwal:** 7 kawanan, 67 ekor, persis seperti atlas (`atlas_data.json`).

| Parameter | Nilai | Kepastian |
|---|---|---|
| Tubuh | Panjang 30–35 cm, rentang sayap 62–68 cm | A |
| Kepakan | 8,6 Hz terbang datar; ±10 Hz saat lepas landas; <6 Hz terbang jauh | A ✱ |
| Kecepatan | 6–12 m/s untuk putaran pendek di atas Haram, 15–20 m/s terbang jauh | B / C |
| Kawanan | Pengikut menyusul belokan pemimpin 0,33–0,38 dtk kemudian, dengan variasi ±0,2 dtk | A ✱ |
| Belok | Seluruh tubuh berguling 20–45°, ekor membuka | C |
| Luncur | Hanya saat sayap rata; luncuran singkat sebelum mendarat | Aturan cinematic-city |
| Lepas landas | Sayap bertepuk di atas punggung | A |
| Warna | Abu-abu kebiruan, kepala dan leher lebih gelap, kilau leher hijau-ungu tipis, dua garis hitam di sayap, pita hitam di ujung ekor, kaki merah muda. Merpati Haram digambarkan "abu-abu kehijauan". Tanpa detail mata dan paruh | A / B |

## 10. Kamera

Satu jalur kontinu, tanpa potongan. Usulan ini diturunkan dari atlas dan cuplikan V6.1, lalu diuji dan dikunci di animatic tahap 2. Jarak diukur mendatar dari pusat Ka'bah; tinggi dari lantai mataf.

**Prinsip arah.** Kamera sebagian besar berada di sisi **timur laut**: sisi pintu, Maqam, Zamzam, dan Mas'a, yaitu unsur yang paling banyak bercerita. Film berakhir di posisi kamera foto senja.

**Membaca foto senja HD** (`refs/img/senja_acuan_pengguna_hd.jpg`, 2000×1498, tanpa data GPS, waktu, atau lensa):
- Mas'a tampak sebagai deret lengkung lurus yang memanjang dari kiri atas (ujung Safa, dekat istana di Abu Qubais) ke kanan bawah (ujung Marwah). Bukit batu Abu Qubais dan Khandama ada di kiri bawah, gedung perluasan utara di kanan, dan menara kembar Jabal Omar di kanan atas.
- Dari Menara Jam terlihat dua muka: muka kanan hampir lurus menghadap kamera, muka kiri sangat miring. Kalau muka jam menghadap mata angin, muka kanan adalah muka utara.
- **Hasil matchmove tahap 2** (`tools/matchmove_senja.py`, 10 titik: Ka'bah, bulan sabit dan muka jam Menara Jam, 7 puncak menara masjid dari OSM; galat rata-rata 10 px pada gambar 2000 px): kamera di **(807, 1283, 777)**, yaitu bearing **32°** dari Ka'bah, jarak datar **1.516 m**, tinggi **777 m** di atas mataf. Arah pandang **213°**, menunduk **20,9°**, roll 0,5°, lensa setara **26 mm** (sensor 36 mm). Dalam 16:9 lebar bidang pandang dipertahankan; atas dan bawah foto terpotong.
- **Komposisi akhir film (tinjauan tahap 3, atas permintaan pengguna: langit lebih banyak supaya senja lebih megah):** kamera di **(807, 1283, 600)**, menunduk **10,5°**, arah pandang **217,9°**, lensa tetap **26 mm**. Langit mengisi ±36% tinggi bingkai (foto ±15%); Menara Jam menembus langit; arah matahari terbenam masuk bingkai di ±87% lebar; Ka'bah di ±43% lebar dan ±75% tinggi; seluruh kompleks masjid tetap di dalam bingkai (±67–93% tinggi). Hasil matchmove tetap dipakai sebagai acuan lokasi dan cahaya (`MATCH_*` di `source/lib/camera.py`).
- Matahari 20 Desember terbenam di azimut ±245°, yaitu 20–45° di kanan pusat bingkai. Ini cocok dengan sisa jingga di kanan atas.
- Foto ini juga memperlihatkan derek dan bagian yang masih dibangun di sisi utara. Bagian itu tidak disalin; film memakai keadaan selesai.

Angka pastinya (posisi, tinggi, lensa, tanggal) dicari dengan matchmove di tahap 2–3.

| Detik | Momen | Tinggi | Jarak | Lensa | Catatan |
|---|---|---|---|---|---|
| 0–1 | Di antara langkah | 1,6 m | 15–20 m | 24–28 mm | Kaki, kelim, kerikil. Jamaah bergerak kiri → kanan |
| 4,5 | Lorong di antara rumah | 25 m | 50 m | 35 mm | Kawanan 1 dan 2 lewat |
| 7,5 | Kain putih turun | 35 m | 70 m | 35 mm | Ka'bah dari tiga perempat |
| 9,6 | Tepi halaman terbentuk | 80 m | 140 m | 35 mm | Rumah tepi runtuh berdebu, dinding Umar |
| 10,5 | Bayangan serambi | 45 m | 90 m | 35 mm | Serambi kayu Utsman |
| 13–14 | Batu dan ambang | 6 m | 22 m | 50 mm | Dari utara–timur laut: dinding pintu dan sisi Hijr terbaca. Cahaya pagi menyapu dinding pintu |
| 15,4 | Kelim merah | 8 m | 25 m | 50 mm | |
| 19,5 | Halaman terbuka | 90 m | 160 m | 35 mm | |
| 22 | Ruang baru | 150 m | 260 m | 35 mm | |
| 25,5 | Deret lengkung | 45 m | 110 m | 35 mm | Jarak tawaf ke serambi terasa |
| 28–29,5 | Kain hitam | 15 m | 45 m | 50 mm | Di depan dinding pintu |
| 31 | Rendah di halaman | 4 m | 60 m | 24–28 mm | Naik sambil berbelok; satu sudut atap lewat di depan |
| 34 | Kubah terbaca | 55 m | 150 m | 35 mm | |
| 39,5 | Batas serambi utuh | 130 m | 260 m | 35 mm | |
| 42 | Permukiman | 70 m | 300 m | 35 mm | Menyusuri tepi atap |
| 46–47 | Seolah di atap rumah | 18–20 m | 150 m | 35 mm | Rawashin dan menara di latar depan |
| 49,5 | Masjid dalam kota | 90 m | 320 m | 35 mm | |
| 51–54 | Atap lama → transisi | 120–200 m | 250–350 m | 35 mm | Lengkung lama yang rendah bertemu struktur baru. **Bukan bidang bundar polos** |
| 59,5 | Galeri baru terisi | 160 m | 330 m | 35 mm | |
| 61 | Mataf dari galeri | 35 m | 70 m | 35 mm | Dari dalam lantai atas |
| 64 | Plaza | 250 m | 450 m | 35 mm | |
| 67 | Bukit dan kota | 500 m | 900 m | 35 mm | |
| 69,8 | Menara mendominasi | 750 m | 1.300 m | 35 mm | |
| 71 → 80 | Senja | 720 → 600 m | 1.516 m | 33 → 26 mm | Turun sambil mendongak dan berbelok ±10° ke kanan, membuka langit senja; melambat sampai hampir diam pada 77–80 dtk |

**Ukuran satu piksel di 4K** (sensor 36 mm, lebar 3840 px). Detail yang lebih kecil dari ±2 piksel tidak perlu dimodelkan.

| Jarak | 24 mm | 35 mm | 50 mm |
|---|---|---|---|
| 3 m | 1,2 mm | 0,8 mm | 0,6 mm |
| 20 m | 7,8 mm | 5,4 mm | 3,8 mm |
| 150 m | 5,9 cm | 4,0 cm | 2,8 cm |
| 600 m | 23 cm | 16 cm | 11 cm |
| 1.500 m | 59 cm | 40 cm | 28 cm |

## 11. Matahari dan cahaya

**Tanggal: 20 Desember.** Alasannya:
- Matahari terbenam di azimut 245°, cocok dengan jingga di kanan atas foto senja.
- Matahari siang hanya setinggi 45°, jadi bayangan tetap panjang sepanjang film.

Angka di bawah dihitung dengan algoritme NOAA ([`tools/sun.py`](../tools/sun.py)), zona waktu UTC+3.

| Detik | Jam | Tinggi | Azimut |
|---|---|---|---|
| 0 | 06:58 | 0,6° | 115° |
| 7,3 | 07:40 | 8,9° | 120° |
| 10 | 08:10 | 14,9° | 123° |
| 20 | 09:50 | 32,5° | 139° |
| 30 | 11:00 | 41,3° | 156° |
| 40 | 12:20 | 45,2° | 181° |
| 50 | 13:50 | 39,9° | 208° |
| 60 | 15:20 | 27,0° | 227° |
| 70 | 16:45 | 11,2° | 239° |
| 75 | 17:30 | 2,2° | 244° |
| 78,5 | 17:52 | −2,7° | 246° |
| 80 | 18:00 | −4,4° | 247° |

Matahari terbit 06:54 dan terbenam 17:44. **Film dimulai saat matahari baru terbit** (keputusan pengguna, 21 Desember): detik 0 pukul 06:58, lalu jam dipercepat sampai 08:10 di detik 10 dan kembali ke jadwal lama dari detik 20. Akhir film jatuh di senja sipil, dengan matahari 3–4° di bawah cakrawala: langit belum hitam, jingga tertahan, lampu kota menyala.

**Pemeriksaan di tahap 2:**
- **Sinar pertama di Ka'bah sekitar detik 7,3 (dicek dari DEM).** Dari mataf, cakrawala ke arah matahari terbit (azimut 115–120°) setinggi 10,1° turun ke 8,8°, sedangkan matahari baru melewatinya pukul ±07:40. Jadi detik 0–7 pelataran ada dalam bayangan bukit timur dan diterangi langit saja, sementara puncak bukit barat dan atap tinggi kena cahaya lebih dulu. Sinar langsung pertama menyentuh Ka'bah saat kain putih turun (detik 7–9), dan runtuhan berdebu di detik 8,0–8,4 kena cahaya rendah dari timur-tenggara. Puncak Abu Qubais (370 m dpl, 320 m di timur) setinggi ±16°, tapi ada di azimut 89°, bukan di arah matahari. Puncak lain dari DEM: Khandama 544 m (1,5 km, azimut 99°), Hindi/Qu'ayqi'an 371 m (930 m, 325°), Bulbul 349 m (400 m, 228°), Jabal al-Nour 776 m (5 km, 70°).
- Saat babak 5–6, matahari ada di depan-kiri kamera timur laut. Periksa silau dan cahaya dari belakang objek; bila perlu, kamera bergeser ke timur atau tenggara.

**Haze:** belum diriset. Usulan: pagi dan siang bening dengan sedikit debu; sore makin keruh; senja dengan lapisan bukit biru kelabu yang memudar ke cakrawala, sesuai arahan atlas.

## 12. Suara (foley)

Tanpa musik, narasi, dialog, atau ucapan yang bisa dikenali. Titik sinkron diambil dari data adegan.

| Detik | Bunyi utama | Sinkron dengan |
|---|---|---|
| 0–10 | Telapak di tanah padat, kiri-kanan berbeda bobot; gesekan ujung kain; dekut rendah, kepakan dekat; desis kain putih **sebelum** bunyi batu pertama; runtuhan rumah tepi yang jauh dan lembut, lalu desir debu | Langkah figur dekat, kawanan 1 dan 2, kain 7–9 dtk, bake physika |
| 10–20 | Kayu bertemu kayu, atap menetap, batu bergeser; kain ditarik ke atas (dtk 13), lalu lipatan berat merah jatuh (14,7–16,5); kepakan singkat di antaranya | Serambi, perubahan denah, kawanan 3 |
| 20–30 | Butir batu kecil mendahului balok berat; saat kain hitam turun, bunyi bangunan dikurangi: tenunan, tangkapan udara, jatuhnya tepi kain | Arkade, kain 27,3–29,2, kawanan 4 |
| 30–40 | Batu bertumpu, logam singkat; jeda melonggar saat kamera naik; dengung halaman menyambung | Kubah, kawanan 4 |
| 40–50 | Sambungan kayu, bukaan peneduh dari samping; pelataran sebentar terasa dekat | Rawashin, kawanan 5 |
| 50–60 | Fondasi berat, ketukan pengunci, pintu logam, pantulan langkah di permukaan keras; runtuhan rumah tepi berdebu | Galeri, kawanan 6, physika |
| 60–70 | Bunyi bangunan menjauh; lalu lintas rendah dari koridor jalan; angin terbuka; kepakan kawanan galeri di awal | |
| 70–80 | Sisa bunyi bangunan hilang; angin lembut, dengung kota, kepakan jauh ikut turun; akhir tanpa hentakan | Kawanan 7 |

Aturan bunyi:
- Kepakan tiap burung tidak identik. Derap sayap berhenti saat meluncur.
- Pantulan menguat di bawah serambi dan melunak di bawah langit terbuka.
- Dari dekat terdengar langkah per orang; saat menjauh, hanya desiran kolektif.

Efek dibuat dengan ElevenLabs (`audio/effects.py`, 289 berkas), disusun di `audio/arrangement.py`, dicampur `audio/mix.py` menjadi stereo
48 kHz. Sejak 22 Des 2026, atas permintaan pengguna: keramaian, dengung rendah, dan suara kota dibuat berlapis; keramaian hanya gumam
yang melebur (bus ZIKIR: gumam zikir samar, 2-8 lapis dan sedikit dikaburkan, tanpa kata yang terbaca; kerasnya dihitung dari jarak kamera ke tiap jamaah dan jumlahnya lewat `audio/scene_data.py`; bunyi rumah berdiri dtk 17-45 memakai jadwal tiap rumah), langkah kaki selalu di bawah keramaian. `audio/check_effects.py` memeriksa keras, bagian
hening, dan bunyi mirip ucapan.

## 13. Aturan yang diperiksa kode

Setiap pelanggaran otomatis membuat build gagal.

| Aturan | Cara memeriksa |
|---|---|
| Figur manusia dan burung tanpa mata, hidung, mulut, atau paruh | Kepala hanya boleh dibuat oleh satu fungsi kepala polos. Pemeriksa mencari mesh kepala dari sumber lain |
| Nabi Muhammad tidak digambarkan; tidak ada figur yang ditonjolkan pada babak 630 | Di dtk 0–10 tidak ada figur yang dekat kamera lebih lama dari 1,5 dtk, tidak ada figur yang dipusatkan atau diberi cahaya khusus, tidak ada busana unik |
| Tidak ada tulisan yang bisa dibaca | Tekstur ornamen kiswah, pintu, dan jam hanya dari generator pola abstrak. Tidak ada objek teks atau font di adegan |
| Tawaf berlawanan arah jarum jam dan di luar Hijr | Untuk setiap figur tawaf di setiap frame: kecepatan sudut terhadap pusat Ka'bah > 0 (berlawanan arah jarum jam dari atas), posisinya di luar poligon Hijr |
| Sai lurus bolak-balik | Lintasan figur sai di dalam koridor Mas'a, arah sejajar sumbu Mas'a |
| Tidak menembus | Jarak antarfigur ≥ 2 × jari-jari; figur tidak menembus tiang, dinding, atau dinding Hijr |
| Ka'bah tidak masuk physika | Ka'bah, Hijr, dan Maqam tidak boleh punya komponen physika atau fraktur |
| Merpati tidak lama menutupi | Proyeksi kawanan tidak menutup Ka'bah, muka jam, atau puncak menara lebih dari 0,5 dtk berturut-turut |
| Jalan modern bukan cincin sempurna | Tidak ada ruas jalan yang kelengkungannya tetap di sepanjang busur lebih dari 120° di sekeliling masjid |
| Tidak ada teks, narasi, atau musik | Daftar aset audio hanya foley; render tanpa overlay teks |

## 14. Modul untuk build

**Inti** (ditulis pemimpin build sebelum gelombang 1): `lib/`, berisi:
- koordinat dan satuan
- tabel era (bagian 2) dan mesin era (Geometry Nodes untuk naik, tenggelam, terbuka, dan serah ke physika)
- jalur kamera dan matahari
- anggaran detail menurut jarak
- pengaturan render
- pemeriksa aturan (bagian 13)

**Aturan untuk setiap modul:**
- satu berkas Python, deterministik dengan seed sendiri
- setiap bagian punya `rnd`
- memakai pustaka bahan bersama
- menulis `t_in`/`t_out` per objek
- menyertakan preview kotak abu-abu dan still detail
- lulus pemeriksa aturan

Agen builder dan agen reviewer selalu terpisah.

| Gelombang | Modul | Isi |
|---|---|---|
| 1 | `materials` | Semua bahan di bagian 7, dikalibrasi ke foto acuan |
| 1 | `terrain` | Empat keadaan medan: alami sebelum 1955; Safa terpotong (1955); Bulbul rata (2002); Jabal Omar dan Syamiyah terpotong (2008→). Dasar SRTM 2000 dan Copernicus 2011–15, dengan koreksi pahatan untuk zaman awal |
| 1 | `kaaba` | Tiga keadaan bangunan (bagian 3), syadzarwan, Hijr, mizab, Hajar Aswad, pintu per zaman |
| 1 | `kiswah` | Simulasi kain empat keadaan, cincin dan tali, sabuk ornamen abstrak, tirai pintu abstrak |
| 2 | `settlement_early` | Rumah dan lorong abad ke-7, rumah yang dibongkar di masa Umar dan Utsman |
| 2 | `enclosure_early` | Dinding Umar dengan lampu, serambi kayu Utsman, tiang marmer al-Walid |
| 2 | `arcade_abbasid` | Denah timur–barat 188 × 132 m, arkade 3 baris (4 di timur), menara bergerigi, tambahan utara (Ziyadah) dan barat (Bab Ibrahim) |
| 2 | `arcade_ottoman` | Kubah per petak, pier segi delapan tiap 3–4 tiang, 19 pintu / 39 lengkung, 7 menara di posisi Burckhardt |
| 2 | `halaman` | Mataf oval, 32 tiang lampu, 7 jalur batu, Zamzam + Maqam Syafi'i, maqam Hanafi/Maliki/Hanbali, Kubbatain, Maqam Ibrahim beratap limas, lengkung Bab al-Salam dalam, mimbar, tangga kayu |
| 2 | `hijaz_houses` | Rumah 1880 di lereng, rawashin, parapet berkisi, gang, jalan Mas'a |
| 3 | `saudi1` | Galeri 1955–73, Mas'a 2 lantai, 7 menara 89 m |
| 3 | `saudi2` | Sayap Raja Fahd, 2 menara, 3 kubah, plaza, atap |
| 3 | `saudi3` | Gedung utara, Gerbang Raja Abdullah, Riwaq Saudi, Mas'a 40 m, menara sampai 137 m |
| 3 | `abraj` | 7 menara, Menara Jam 601 m, muka jam, bulan sabit, podium, lampu |
| 3 | `city_modern` | Kota dari OSM: fasad prosedural, jalan, terowongan, lampu jalan, hotel |
| 4 | `crowd` | Pustaka figur per zaman, solver tawaf dan sai, kedatangan lewat lorong, pintu, dan galeri, jumlah sesuai atlas |
| 4 | `pigeons` | 7 kawanan sesuai jadwal, 8 pose kepak + 1 luncur, jeda pemimpin–pengikut |
| 4 | `traffic` | Lalu lintas tipis babak 7–8 |
| 4 | `physika_fx` | Rumah tepi runtuh berdebu (dtk 8–10, 51–58, dan perluasan lain di tepi bingkai), batu menetap saat dinding dan arkade terbentuk, serpih |
| Tahap 10 | `audio` | Daftar foley dari data adegan, pembuatan efek, mix |

**Batas memori:** adegan per babak muat di 24 GB (RTX 4090). Babak 8 diukur di tahap 4 sebelum gelombang 3 dimulai.

## 15. Data

| Data | Sumber | Status | Lisensi |
|---|---|---|---|
| Elevasi ±30 m, permukaan tahun 2000 | AWS Terrain Tiles (SRTM, Februari 2000; Bulbul masih ada, Jabal Omar belum rata) | Bisa diunduh dari sesi ini | Domain publik / atribusi |
| Elevasi ±30 m, permukaan 2011–15 dengan bangunan | Copernicus GLO-30 (AWS) | Bisa diunduh | Lisensi Copernicus, bebas |
| Tapak bangunan, jalan, tinggi | OpenStreetMap (Overpass dan API utama) | Sudah diunduh (`source/data/fetch_osm.py`). Cakupan bangunan tipis: ±2.600 bangunan dalam 3 km, ±900 bertinggi | ODbL, atribusi "© OpenStreetMap contributors" |
| Tapak tambahan | Microsoft Building Footprints, Overture | Cadangan | ODbL |
| Foto acuan | `refs/` | Ada | Lihat `refs/README.md` |

## 16. Belum pasti dan cara memeriksanya

| # | Hal | Dibutuhkan di | Cara memeriksa |
|---|---|---|---|
| 1 | ~~Orientasi Ka'bah~~ **Selesai:** dinding pintu menghadap 56,3° (OSM) | Tahap 2 | – |
| 2 | Ketinggian lantai mataf (DEM tidak bisa, tetap 277 m); ~~profil punggung bukit timur~~ **selesai** | Tahap 2 | Ketinggian mataf: sumber resmi |
| 3 | ~~Posisi kamera akhir dan lensa~~ **Selesai (galat 10 px):** dicek lagi terhadap render kotak abu-abu Menara Jam dan mataf di tahap 3; komposisi akhir lalu diubah atas permintaan pengguna (bagian 10) | Tahap 2–3 | – |
| 4 | Tinggi Ka'bah 13,1 atau 14 m; tinggi Hajar Aswad | Gelombang 1 | Saudipedia, situs resmi Dua Masjid Suci |
| 5 | Ukuran kiswah dan sabuk; cara kiswah diikat | Gelombang 1 | Saudipedia "Al-Kaaba's Kiswa", Arab News |
| 6 | Bangunan Zamzam dan Maqam masa Utsmani; tiang lampu | Gelombang 2 | Saudipedia, Burton, Snouck Hurgronje, foto 1880 |
| 7 | Ukuran halaman Utsmani, tinggi menara, jumlah pintu (**pintu dan denah selesai 20 Des 2026**, `docs/research/E_ottoman_mosque.md`; tinggi menara dan jumlah baris kubah masih C) | Gelombang 2 | Fotogrametri foto Sadiq Bey, Burton Appendix II, Burckhardt |
| 8 | Lebar gang, kepadatan rumah 1880 | Gelombang 2 | Foto 1880, survei militer Utsmani 1880 (Albarqawi) |
| 9 | Tinggi hotel modern, cakupan tinggi bangunan di OSM | Gelombang 3 | OSM, CTBUH Skyscraper Center |
| 10 | Haze dan jarak pandang | Tahap 3 | Data meteorologi Saudi, foto acuan |
| 11 | Busana Utsmani, 1880, dan 1950–70-an | Gelombang 4 | Pelat foto 'Abd al-Ghaffar (QDL, domain publik) |
| 12 | Angka kerumunan bertanda ✱ (Dridi 2015, Koshak & Fouda 2008, Nagy 2010, Dial & Biewener 1993) | Gelombang 4 | Membaca makalah aslinya |

Untuk memeriksa sebagian besar butir di atas, sesi perlu akses ke Saudipedia, Wikipedia, Arab News, Archnet, Gutenberg, archive.org, dan OpenStreetMap. Izin itu diminta saat butir tersebut mulai dibutuhkan.
