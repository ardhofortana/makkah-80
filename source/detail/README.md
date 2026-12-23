# Modul detail (tahap 4 ke atas, kualitas final)

Versi kualitas final dari modul kotak abu-abu. Satu berkas `source/detail/<nama>.py` dengan antarmuka yang sama:

```python
NAME = '<nama>'                 # nama koleksi; sama dengan nama berkas
def build(scene): ...
```

Dirakit oleh `source/build_animatic.py`:

```bash
blender -b --python source/build_animatic.py -- --modules terrain_detail,kaaba,kiswah,early,physika_fx,crowd,pigeons \
    --detail <modul yang diambil dari detail/> --mats final --render final --out cache/test_<nama>.blend
```

Modul yang disebut di `--detail` diambil dari `source/detail/` bila berkasnya ada; modul lain dari `source/greybox/`.
`--mats final` membuat `lib.mats.M(nama)` mengambil bahan dari `source/detail/materials.py` (fungsi `F(nama)`).

Still babak 1 lewat rantai tampilan penuh (pass, OIDN, haze, grade): `pipeline/act1.sh` (lihat kepala berkasnya).

## Aturan

- **Semua aturan `source/greybox/README.md` tetap berlaku**: koordinat, `era.span`, denah `lib/plan.py`, deterministik,
  BRIEF bagian 13, jangan mengubah `lib/`, `greybox/`, `build_animatic.py`, atau `pipeline/`; jangan commit atau push.
- **Masa hidup sama dengan versi kotak abu-abu untuk seluruh film.** Tahap 4 hanya mendetailkan babak 1 (dtk 0–10,5).
  Bagian yang muncul sesudahnya boleh tetap memakai pembuat kotak abu-abu (impor fungsi dari `greybox.<nama>`), tetapi
  tidak boleh hilang atau berubah waktunya.
- **Bahan:** pakai nama palet lewat `M(nama)` (daftar di `lib/mats.py`). Bahan khusus modul dibuat lokal dengan awalan
  `<nama>_`. Tekstur prosedural (noise, voronoi, wave, bump); tanpa berkas gambar kecuali benar-benar perlu (≤ 2K, di
  `assets/`, dengan sumber dan lisensi). Tidak ada tulisan yang bisa dibaca, termasuk pola yang mirip huruf.
- **Anggaran detail menurut jarak kamera** (jalur kamera babak 1 di bawah):
  - dekat (< 30 m): geometri penuh, tepi dibulatkan atau dipahat, ketidakrataan nyata;
  - menengah (30–150 m): bentuk dan bayangan yang benar, detail lewat bahan dan bump;
  - jauh (> 150 m): massa sederhana, cukup siluet dan warna.
- **Memori dan kecepatan:** benda berulang (kerikil, batu, kendi, figur, merpati, balok atap) memakai instancing
  (Geometry Nodes *Instance on Points* atau collection instance), bukan salinan mesh. Target seluruh babak 1 < 12 GB
  memori GPU di 4K; per modul build < 3 menit.
- **Bake** (kain, physika) disimpan di `cache/bake/<nama>/` dan dipakai ulang oleh build berikutnya bila masukannya sama
  (simpan hash parameter di samping hasil bake). Build tanpa cache bake harus tetap berjalan (membake ulang).
- **Mesin ini:** 4 CPU dan 15 GB RAM dipakai beberapa agen sekaligus. Setiap perintah Blender untuk render dan bake
  memakai `-t 1` (render di PC ini hanya untuk melihat; render sungguhan di GPU), resolusi 480–960 px, 8–24 sampel.
  Uji modulmu di adegan kecil (modulmu + `kaaba` + medan), bukan seluruh film.
  Skrip pipeline menerima `BLENDER="blender -t 1"`, misalnya
  `BLENDER="blender -t 1" MODULES=kaaba,kiswah DETAIL=kaaba,kiswah OUT=cache/test_kiswah BLEND=cache/test_kiswah.blend W=640 SPP=16 REBUILD=1 bash pipeline/act1.sh`.
- **Aturan isi** (BRIEF 13): figur dan burung tanpa mata, hidung, mulut, atau paruh; tidak ada figur yang ditonjolkan
  di dtk 0–10 (tidak ada satu figur sendirian di tengah perhatian atau diberi cahaya khusus); Ka'bah, Hijr, dan Maqam
  tidak pernah masuk physika atau fraktur; tawaf berlawanan arah jarum jam dari atas dan di luar Hijr; tidak ada teks.

## Jalur kamera babak 1 (`lib/camera.py`)

| dtk | posisi kamera (x, y, z) | jarak datar ke Ka'bah | bidik | lensa |
|---|---|---|---|---|
| 0–1 | (19,7, 7,2, 1,6) → (20,0, 7,8, 1,8) | 21 m | Ka'bah, z 2,2–3,1 | 26 mm |
| 2,5 | (24,2, 13,1, 5,5) | 28 m | Ka'bah, z 4 | 29 mm |
| 4,5 | (42,4, 26,5, 25,0) | 50 m | (−5, −5, 4) | 35 mm |
| 7,5 | (53,6, 45,0, 35,0) | 70 m | Ka'bah, z 6 | 35 mm |
| 8,6 | (66,6, 68,3, 50,1) | 95 m | Ka'bah, z 2,8 | 35 mm |
| 9,6 | (74,9, 83,2, 60,0) | 112 m | Ka'bah, z 0 | 35 mm |

Matahari pagi 20 Desember: dtk 0 pukul 08:15, tinggi ±15,8°, dari tenggara (`lib/sun.py`). Kamera di timur laut,
jadi Ka'bah dan figur sebagian besar dilihat dengan cahaya dari samping kiri-belakang.

## Still pahlawan babak 1

`TIMES=0.5,2.5,4.5,7.5,8.6,9.6` (bawaan `pipeline/act1.sh`). Bidikan pahlawan breakdown dtk 9,0 juga disimpan di
`arsip/` saat tahap 4 selesai (`tools/arsip.py`).

## Tahap 5: detail untuk seluruh film (dtk 0-80)

Tahap 4 hanya mendetailkan babak 1. Tahap 5 mendetailkan semua yang tampak sampai dtk 80, dalam tiga gelombang:

| Gelombang | Berkas (satu pemilik per berkas) | Rentang |
|---|---|---|
| 1 | `kaaba.py`; `kiswah.py`; `early.py` + `early_parts.py`; `arcades.py` (baru); `crowd.py` + `figures.py` + `figures_cloth.py` | dtk 0-66 |
| 2 | `courtyard.py`, `hijaz.py`, `terrain_detail.py`, `saudi.py` (semua perluasan Saudi) | dtk 20-80 |
| 3 | `abraj.py`, `city.py` (kota modern, jalan, lalu lintas, lampu malam) | dtk 60-80 |

`city_dust.py` (tanpa padanan kotak abu-abu) menambah debu pembongkaran dan pembangunan di dtk 19,5-71. Ia membaca jadwal
dari objek yang sudah dirakit, jadi perubahan jadwal, denah, atau kamera mengubah hash bake-nya (bake ulang ±2 menit di
4 CPU; perbarui nama berkas di `server/prepare.sh`).

Batas kepemilikan lantai di gelombang 2: **halaman** memegang semua lantai di dalam `plan.COURT` untuk dtk >= 22, termasuk
pergantian ke marmer di sekitar dtk 55 dan lantai mataf modern sampai tepi bukaan mataf `saudi`. **terrain_detail**
memegang semua tanah di luar itu, termasuk pengganti `lantai_marmer` bersama (sekarang cakram datar yang menembus medan,
tepinya bergerigi dan menyilaukan di dtk 55-70). **saudi** memegang bangunannya sendiri dan plaza OSM.
Kaki jamaah tetap di z 0 dan lantai serambi mengikuti `arcades.py`.

Aturan tambahan tahap 5:

- **Satu pemilik per berkas.** Hanya ubah berkas milikmu. Berkas bersama (`materials.py`, `lib/`, `greybox/`, `pipeline/`,
  `docs/`) tidak diubah. Butuh perubahan di sana: tulis di laporan, pemimpin build yang mengerjakan. Bahan khusus dibuat
  lokal di modulmu dengan awalan `<nama>_`; sebelum membuat, lihat dulu `F(nama)` di `materials.py` (marble, teak,
  dome_white, lime_plaster, stone_yellow, saudi_stone, gold, dll.).
- **Waktu, denah, dan massa tidak berubah.** Impor jadwal, denah, dan jumlah dari `greybox.<nama>` dan `lib.plan`, bukan
  menyalin angkanya. Animatic sudah disetujui pengguna: siluet dari kamera harus tetap sama, yang bertambah adalah detail.
- **Pengganti penuh.** Modul detail menggantikan modul kotak abu-abunya untuk seluruh film, jadi tidak boleh ada bagian
  yang hilang. Yang belum didetailkan boleh memakai pembuat kotak abu-abu.
- **Yang tidak pernah tampak tidak dibangun detail.** Hitung jarak terdekat dan ukuran piksel di 4K dari `lib/camera.py`
  (`camera.at(t)`); bagian yang < 2 piksel cukup lewat bahan atau bump.
- **Instancing untuk semua yang berulang** (tiang, lengkung, kubah, lampu, rawashin, blok). Anggaran seluruh film < 12 GB
  memori GPU di 4K. Laporkan jumlah segitiga unik, jumlah instans, dan ukuran .blend modulmu.
- **Jangan bergantung pada frame handler atau berkas luar.** Animasi lewat keyframe, shape key, atau Geometry Nodes, karena
  render berjalan di server lain dari .blend saja.
- **Bukti:** render still di waktu yang disebut di tugasmu lewat `pipeline/act1.sh` (960 px atau lebih, 16-32 sampel), lihat
  gambarnya sendiri di piksel 1:1, perbaiki, ulangi. Bandingkan dengan foto acuan di `refs/img/` untuk zaman itu.
- **Mesin ini dipakai bersama** (4 CPU, 15 GB RAM): `blender -t 1`, adegan uji kecil (modulmu + yang perlu), tulis ke
  `cache/<nama>_*`, hapus .blend uji lama. Jangan menjalankan film penuh. Jangan mematikan proses milik agen lain.
- **Laporan akhir** (maks. 300 kata): berkas yang diubah, apa yang dibuat, waktu still yang sudah dilihat dan lokasinya,
  angka memori dan waktu build, cacat yang masih ada, dan perubahan yang diminta di berkas bersama.

Jalur kamera dan matahari seluruh film (dari `lib/camera.py` dan `lib/sun.py`; tabel babak 1 di atas memakai jadwal
matahari lama, yang berlaku tabel ini):

| dtk | kamera (x, y, z) | jarak datar | bidik | lensa | matahari (tinggi, azimut) |
|---|---|---|---|---|---|
| 0 | (20, 7, 2) | 21 m | (0, 0, 2) | 26 mm | 1°, 115° |
| 0,5 | (20, 7, 2) | 21 m | (0, 0, 2) | 26 mm | 1°, 116° |
| 2 | (22, 11, 3) | 24 m | (0, 0, 4) | 28 mm | 3°, 116° |
| 3 | (28, 16, 10) | 33 m | (-2, -2, 4) | 30 mm | 4°, 117° |
| 4,5 | (42, 26, 25) | 50 m | (-5, -5, 4) | 35 mm | 6°, 118° |
| 7,5 | (54, 45, 35) | 70 m | (0, 0, 6) | 35 mm | 9°, 120° |
| 9,6 | (75, 83, 60) | 112 m | (0, 0, 0) | 35 mm | 14°, 122° |
| 10,5 | (65, 69, 49) | 95 m | (0, 0, 1) | 35 mm | 16°, 124° |
| 12 | (36, 45, 23) | 58 m | (-0, 0, 3) | 35 mm | 19°, 126° |
| 13,5 | (13, 30, 7) | 33 m | (-1, 1, 6) | 35 mm | 21°, 128° |
| 15,4 | (20, 28, 9) | 34 m | (0, 0, 6) | 40 mm | 25°, 131° |
| 17,5 | (62, 58, 41) | 85 m | (0, 0, 3) | 37 mm | 28°, 134° |
| 19,5 | (123, 103, 90) | 160 m | (0, 0, 0) | 35 mm | 32°, 138° |
| 22 | (225, 130, 150) | 260 m | (0, 0, 0) | 35 mm | 35°, 142° |
| 24 | (165, 80, 96) | 183 m | (-6, -6, 2) | 35 mm | 36°, 145° |
| 25,5 | (103, 38, 45) | 110 m | (-10, -10, 4) | 35 mm | 38°, 148° |
| 27,5 | (51, 27, 22) | 58 m | (-3, -3, 6) | 45 mm | 39°, 151° |
| 28,7 | (38, 24, 15) | 45 m | (0, 0, 7) | 50 mm | 40°, 153° |
| 30 | (41, 16, 7) | 44 m | (0, 0, 8) | 36 mm | 41°, 156° |
| 31 | (51, 9, 4) | 52 m | (0, 0, 9) | 27 mm | 42°, 158° |
| 32,5 | (98, -5, 24) | 98 m | (0, 0, 4) | 31 mm | 43°, 162° |
| 34 | (149, -13, 55) | 150 m | (0, 0, 0) | 35 mm | 44°, 165° |
| 36,6 | (216, 1, 92) | 216 m | (0, 0, 0) | 35 mm | 45°, 172° |
| 39,5 | (256, 45, 130) | 260 m | (0, 0, 0) | 35 mm | 45°, 179° |
| 42 | (205, 143, 150) | 250 m | (0, 0, 6) | 35 mm | 45°, 186° |
| 44 | (157, 128, 131) | 203 m | (0, 0, 6) | 35 mm | 44°, 192° |
| 46,5 | (119, 107, 105) | 160 m | (0, 0, 6) | 35 mm | 43°, 199° |
| 49,5 | (180, 214, 150) | 280 m | (0, 0, 0) | 35 mm | 40°, 207° |
| 52,5 | (172, 246, 160) | 300 m | (0, 0, 0) | 35 mm | 37°, 213° |
| 55 | (169, 251, 158) | 303 m | (0, 0, 0) | 35 mm | 34°, 219° |
| 57 | (163, 252, 150) | 300 m | (0, 0, 0) | 35 mm | 31°, 222° |
| 59,5 | (108, 138, 88) | 175 m | (0, 0, 0) | 35 mm | 28°, 226° |
| 61,5 | (88, 88, 32) | 125 m | (0, 0, 0) | 35 mm | 25°, 229° |
| 63 | (146, 151, 89) | 211 m | (0, -20, 0) | 35 mm | 23°, 231° |
| 64,5 | (257, 306, 210) | 400 m | (0, -60, 0) | 35 mm | 20°, 233° |
| 67 | (477, 763, 500) | 900 m | (-20, -150, 40) | 35 mm | 16°, 236° |
| 69,8 | (650, 1126, 720) | 1300 m | (-30, -200, 80) | 33 mm | 12°, 239° |
| 72,5 | (735, 1232, 682) | 1434 m | (-73, -111, 184) | 31 mm | 7°, 242° |
| 75 | (792, 1276, 623) | 1502 m | (-115, 28, 284) | 27 mm | 2°, 244° |
| 78,5 | (804, 1279, 599) | 1511 m | (-129, 80, 318) | 26 mm | -3°, 246° |
