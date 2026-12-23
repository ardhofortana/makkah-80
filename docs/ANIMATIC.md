# Animatic tahap 2: kotak abu-abu 80 detik

Tujuan animatic: mengunci gerak kamera, urutan zaman, dan waktu setiap perubahan sebelum detail dibangun. Bentuknya sengaja kasar: massa polos, bahan polos, tanpa kain simulasi, tanpa physika, tanpa haze.

## Cara menjalankan

```bash
bash pipeline/animatic.sh
```

Untuk versi terpisah: `OUT=cache/animatic_v2 BLEND=cache/animatic_v2.blend bash pipeline/animatic.sh`.

Langkahnya: unduh data bila belum ada → olah medan → rakit adegan (`cache/animatic.blend`, ±100 dtk) → render 960 × 540 setiap 2 frame (Cycles CPU, 8 sampel + denoise) → video 24 fps. Render bisa dilanjutkan bila terputus; frame yang sudah ada dilewati. Di container sesi ini (4 CPU) satu frame ±8–14 dtk, seluruh film ±2,5–3 jam. Di RTX 4090 jauh lebih cepat.

Hasil:
- `cache/animatic/makkah80_animatic.mp4`: video bersih, tanpa teks.
- `cache/animatic/makkah80_animatic_tinjauan.mp4`: salinan tinjauan dengan kode waktu di pojok kiri bawah (hanya untuk tinjauan, bukan bagian film).

Data yang diunduh (`cache/`, tidak masuk repo): DEM SRTM 2000 dari AWS Terrain Tiles, dan OpenStreetMap (© OpenStreetMap contributors, ODbL).

## Isi

| Modul | Isi | Detik |
|---|---|---|
| `kaaba` | Tiga bentuk Ka'bah (Quraisy 8,73 m; Ibnu Zubair 13,1 m memanjang 3,1 m ke NW dengan dua pintu setinggi tanah; al-Hajjaj → kini), pintu per zaman, syadzarwan, Hijr, mizab, batu Maqam dan selubung Maqam kini | 0–80 |
| `kiswah` | Cangkang kain: bergaris → putih turun 7–9 → terangkat ±13 → merah turun 14,7–16,5 → hitam turun 27,3–29,2, sabuk emas dan tirai pintu abstrak | 0–80 |
| `early` | 326 rumah abad ke-7 di sekeliling pelataran ±2.100 m², lorong, gelombang pembongkaran; dinding Umar dengan lampu, serambi kayu Utsman, Ibnu Zubair, tiang marmer al-Walid | 0–26,5 |
| `arcades` | Masjid Abbasiyah-Utsmani di denah **timur–barat** 188 × 132 m (halaman 160 × 108 m): al-Mansur lalu al-Mahdi, tambahan Ziyadah (utara) dan Bab Ibrahim (barat), menara 1 → 4; pembangunan ulang Utsmani dengan kubah per petak, pier segi delapan tiap 4 petak, lengkung runcing, **19 pintu / 39 lengkung** dengan anak tangga, **7 menara** di posisi Burckhardt. Dinding luar hilang 52–53,7, serambi 66–67,2 | 22–67,2 |
| `halaman` | Isi halaman Utsmani (Burckhardt ±1814): kerikil, mataf oval, 32 tiang lampu, 7 jalur batu, Zamzam + Maqam Syafi'i, maqam Hanafi/Maliki/Hanbali, Kubbatain, Maqam Ibrahim beratap limas, lengkung Bab al-Salam dalam, mimbar, tangga kayu | 22–57 |
| `hijaz` | Kota tradisional: ±9.000 petak, dua generasi rumah (rendah lalu 2–5 lantai), rawashin, Mas'a sebagai jalan; deret rumah menempel dinding masjid dengan gang di depan tiap pintu; dibongkar per tahap perluasan | 0–70 |
| `saudi` | Mas'a 2 lantai (50–52), galeri Saudi pertama membungkus denah Utsmani dan 7 menara 89 m (52–58), sayap Raja Fahd dan plaza barat (60–63), perluasan utara, 4 menara 137,5 m, Mas'a 40 m, Riwaq, serambi Utsmani rekonstruksi satu baris di tepi mataf (66–70), lampu senja | 50–80 |
| `abraj` | 163 bagian bangunan dari OSM, tumbuh 65–68; Menara Jam 601 m, muka jam, bulan sabit, lampu senja | 65–80 |
| `city` | 1.724 bangunan OSM + ±27.000 blok isian, jalan dari OSM, lampu kota | 55–80 |
| `crowd` | Jamaah sesuai tabel atlas (387 → 32.000) lewat Geometry Nodes: tawaf berlawanan jarum jam di luar Hijr, pelataran, sai, galeri | 0–80 |
| `pigeons` | 7 kawanan, 67 ekor sesuai jadwal atlas, kepak 8,6 Hz, pengikut tertinggal 0,33–0,38 dtk | sesuai jadwal |

Medan: DEM dengan tapak Haram kini rata; bukit Bulbul turun 63–65 dan Jabal Omar 66–69,5. Matahari 20 Desember 08:15 → 18:00 (sejak tahap 4 film dimulai 06:58, saat matahari terbit; lihat BRIEF 11). Kamera: satu jalur kontinu (`source/lib/camera.py`), akhir berangkat dari matchmove foto senja HD lalu didongakkan supaya langit lebih lapang.

## Versi

| Versi | Isi | Berkas |
|---|---|---|
| v1 | Render pertama. Jalur kamera Catmull-Rom seragam: kecepatan meloncat di tiap ketukan (sampai 3,6× di dtk 10,5), kamera menukik ke 1,2 m di dtk 14–15 sehingga dinding Ka'bah memenuhi bingkai, dan berbalik arah mendadak di dtk 73 | `cache/animatic/` |
| v2 | Kamera Hermite dengan kecepatan Catmull-Rom tak seragam: kecepatan bersambung di setiap ketukan, kamera berhenti sejenak di titik balik alih-alih melewatinya, tinggi tidak turun di bawah ketukan (min. 7 m di dtk 13,5–15,4). Ketukan 9,6 dan 11,0 diperhalus, ketukan 59,5 digeser supaya turunan ke galeri merata, ketukan 73 dihapus; kamera melambat mulus sampai hampir diam di dtk 77–80. Dari tinjauan v1: kamera dtk 42–49,5 dinaikkan ke sudut tinggi (menunduk ±27–32°, tinggi 105–150 m) karena Ka'bah tertutup bangunan; uji ray cast: Ka'bah terlihat penuh di dtk 36–54. Jalur baru diuji tidak menembus bangunan | `cache/animatic_v2/` |
| v3 (potongan 64–80) | Dari tinjauan tahap 3: kamera akhir diturunkan dari 777 ke 600 m, menunduk 10,5° (dulu 20,9°), digeser 5° ke kanan. Langit ±36% tinggi bingkai (dulu ±15%), Menara Jam menembus langit, arah matahari terbenam masuk bingkai. Dari dtk 70 kamera turun ±120 m sambil mendongak ±2°/dtk dan berbelok ±2°/dtk, lalu melambat sampai hampir diam di 77. Hanya dtk 67–80 yang berubah; potongan 64–80 dirender dari adegan tahap 3 | `cache/animatic_v3_akhir/` |
| v4 | Dari tinjauan bentuk masjid dtk 36,6 dan lukisan acuan: denah Abbasiyah-Utsmani diputar ke sumbu timur–barat, 19 pintu / 39 lengkung, 7 menara, isi halaman Utsmani, rumah menempel dinding, galeri Saudi pertama dan serambi rekonstruksi menyesuaikan. Perbaikan bug tinggi rumah Hijaz (rumah tinggi sebelumnya terkubur sampai ±22 m di dtk ±30–60); rumah kini 2–5 lantai. Kamera: dtk 31 lebih dekat ke Ka'bah supaya melintas atap serambi timur pada ±13,6 m; dtk 61,5 di atas galeri Saudi pertama. Uji ray cast: Ka'bah terlihat di dtk 22–63; kamera tidak menembus bangunan | `cache/animatic_v4/` |

## Yang diperiksa kode

- Jumlah jamaah persis mengikuti atlas di setiap frame; tidak ada figur tawaf yang bergerak searah jarum jam; tidak ada yang masuk Hijr (jarak minimum ke dinding Hijr 0,62 m, ke Ka'bah 1,26 m).
- Di detik 0–10 tidak ada figur yang dekat kamera lebih dari 1,42 dtk, dan tidak ada figur di tengah bingkai pada detik 0.
- Merpati: jumlah per kawanan dan jendela waktu sesuai atlas; tidak ada kawanan yang menutup Ka'bah lebih dari 0,17 dtk.
- Rumah tradisional selalu hilang sebelum galeri Saudi tumbuh di tempat yang sama; tidak ada rumah di dalam tapak masjid zamannya.
- Jalan modern tidak membentuk cincin sempurna.

## Belum beres (untuk tahap 3 dan gelombang build)

| # | Hal | Rencana |
|---|---|---|
| 1 | ~~Jumlah kubah dan denah Utsmani~~ **Selesai v4:** denah timur–barat, petak 4,44 × 4,5 m (36 × 24 per muka). Semua lorong berkubah (426 + 43 di tambahan; 152 Mekah = baris depan). Jumlah baris kubah tetap C | `docs/research/E_ottoman_mosque.md` |
| 2 | Di mataf Utsmani (dtk 31–57) tawaf kini di dalam elips tiang lampu (22 × 20 m): kapasitas ±1.950 figur, kelebihan menurut atlas berdiri di halaman; 272–339 pasang figur berdempet < 0,30 m | Penghindaran menyamping di solver jamaah, gelombang 4 |
| 3 | Mas'a dimodelkan lurus utara–selatan (x = 114 m); di OSM miring ±6° | Ikuti garis OSM, gelombang 3 |
| 4 | Lantai galeri jamaah diasumsikan 10 dan 20 m, belum dicocokkan dengan lantai galeri Saudi | Gelombang 4 |
| 5 | Celah 2–5 m antara rumah `early` (r < 110 m) dan `hijaz` (r ≥ 112 m) sebelum dtk 26. Batas masjid bersama (`abb_t`, gang pintu, tapak menara) ada di `hijaz.py`, dipakai `early`; `arcades` dan `halaman` masih menyalin jadwal bongkar lama (bangunan menunggu ±1–2 dtk setelah rumah hilang) | Pindahkan ke `lib/plan.py`, gelombang 2 |
| 6 | Langit senja tidak punya cahaya jingga setelah matahari terbenam (model langit) | Haze froxel dan grade dari cinematic-city, tahap 3 |
| 7 | Kamera sangat cepat di 60–70 dtk (puncak ±260 m/dtk di ketinggian ±370 m, percepatan terbesar ±125 m/dtk² saat berbalik di galeri dtk 61,5) | Diputuskan saat meninjau animatic |
| 8 | Keadaan medan per zaman baru dua (Bulbul, Jabal Omar). Safa terpotong 1955 dan lereng Syamiyah belum | Modul terrain, gelombang 1 |
| 9 | Rumah runtuh masih tenggelam/turun biasa. Rumah yang ditandai `physika='runtuh_debu'` siap diserahkan ke physika | Modul physika_fx, gelombang 4 |
| 10 | Kain masih cangkang kaku, belum simulasi | Modul kiswah, gelombang 1 |
| 11 | Ka'bah Ibnu Zubair menembus dinding Hijr sedikit (kotak abu-abu) | Modul kaaba, gelombang 1 |
| 12 | Dua kawanan merpati muncul atau hilang di dalam bingkai (Atap, Galeri) | Modul pigeons, gelombang 4 |
| 13 | Beberapa modul menyalin angka dari modul lain (jadwal bongkar `early` di `arcades`, waktu bukit di `city`, posisi Zamzam). Bila salah satu berubah, salinannya ikut diubah | Pindahkan ke `lib/` sebelum gelombang 1 |
| 14 | Halaman Utsmani 6 cm di atas mataf (bukan ±0,2 m) karena semua modul berdiri di z ≈ 0; jalan kota tidak lebih tinggi dari halaman, jadi landasan pintu (+0,6–1,6 m) tampak sebagai alas | Modul terrain dan arcades, gelombang 2 |
| 15 | Ka'bah di model 3 m di timur tengah halaman Utsmani; Burckhardt ±10 m di barat (selisih karena Mas'a adegan lurus) | Ikut butir 3 |
