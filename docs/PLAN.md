# Rencana produksi: Makkah, 85 detik

Film 3D 85 detik (80 detik + orbit penutup 5 detik) tentang perubahan ruang di sekitar Ka'bah, dari sekitar 630 M sampai Makkah modern saat senja. Dirender dengan Blender Cycles di GPU sewaan CloudRift.

Naskahnya adalah atlas acuan "Makkah: Atlas Sejarah dan Acuan 80 Detik" (8 babak, timing kain, jumlah jamaah, jadwal merpati, catatan suara, aturan penggambaran). Film ini membangun ulang V6.1 dari atlas dengan metode **cinematic-city-blender**, dan memakai **physika** untuk batu, runtuhan, serpih, dan debu.

## Keputusan

Dicatat 20 Desember 2026.

| Hal | Keputusan |
|---|---|
| Format | 4K UHD 16:9, 3840×2160, 24 fps, 1.920 frame. Tanpa versi vertikal |
| physika | Dipakai, **dengan debu**: rumah di tepi runtuh pelan berdebu di jarak menengah, batu dan balok menetap dengan debu halus |
| Suara | **Foley ikut dibuat**, sesuai catatan suara atlas. Tanpa musik, narasi, atau dialog |
| Tahap build | **Banyak agen paralel**: satu agen per modul, reviewer terpisah per potongan |
| Render | CloudRift, RTX 4090 (24 GB). GPU lebih besar hanya untuk frame yang tidak muat |
| Kode | Repo ini. Server mengambil kode lewat deploy key ([server/README.md](../server/README.md)) |

## Delapan babak

| Detik | Zaman | Judul | Inti visual |
|---|---|---|---|
| 0–10 | Sekitar 630 M sampai masa Umar | Pelataran tanpa pagar | Mulai dekat di antara langkah. Lorong di antara rumah rendah. Kain putih turun di atas kain bergaris pada 7–9 dtk. Rumah tepi menyingkir; dinding rendah Umar menjelang dtk 10 |
| 10–20 | Utsman, akhir abad ke-7 | Naungan pertama, dua pintu | Serambi bertiang kayu. Sekitar dtk 13 kain putih terangkat: pasangan batu, ambang, sisi Hijr. Kain merah turun 14,7–16,5 dtk. Dua pintu di sisi berlawanan, tidak pernah tampak berdampingan |
| 20–30 | Umayyah, Abbasiyah | Ruang bertambah di tepi | Deret lengkung batu menyambung. Kain hitam turun 27,3–29,2 dtk, merah sebentar terlihat di balik kelim |
| 30–40 | Utsmani, akhir abad ke-16 sampai ke-17 | Kubah berderet di atas serambi | Kubah kecil berulang di serambi, menara, bayangan dalam di bawah lengkung. Tidak ada adegan banjir |
| 40–50 | Hijaz, acuan foto 1880-an | Kota mendekat ke serambi | Rumah bertingkat rapat dengan rawashin, gang sempit, batu bukit terbuka. Dtk 46–47 seolah berdiri di atap rumah |
| 50–60 | Perluasan Saudi pertama, sejak 1955 | Dari satu tingkat ke banyak tingkat | Lengkung lama rendah bertemu struktur baru. Lantai dan naungan sebagai dua lapisan, sisi timur mengikuti Mas'a. Mengganti bidang bundar polos V6.1 di dtk 54 |
| 60–70 | 1988 sampai awal abad ke-21 | Masjid meluas, lembah terbuka | Sayap barat, plaza, hotel, jalan yang hilang dan muncul di kaki bukit. Perluasan utara dan Menara Jam mulai terbaca |
| 70–80 | Makkah modern saat senja | Cahaya terakhir di atas lembah | Puncak Menara Jam di kiri titik pusat, Ka'bah tanda gelap di dalam cahaya masjid, jingga bertahan di kanan atas, merpati terakhir, tawaf tetap mengalir |

Jamaah bertambah dari 387 figur sampai 32.000. Tujuh kawanan merpati, total 67 ekor (6, 8, 6, 11, 9, 12, 15), mengikuti jadwal atlas. Kiswah: bergaris → putih (7–9 dtk) → terangkat (~13 dtk) → merah (14,7–16,5 dtk) → hitam (27,3–29,2 dtk).

## Teknik yang dipakai

| Sumber | Teknik | Dipakai untuk |
|---|---|---|
| cinematic-city | Urutan gerbang: kamera → layout → matahari → build → review → draft gerak → render | Seluruh alur kerja |
| | Satu modul Python per zona; setiap bagian punya angka acak sendiri (`rnd`); instancing; bevel nyata; seed tetap | Rumah, serambi, kubah, galeri, hotel. Semua dari kode, tanpa aset unduhan |
| | Material dari angka, kotoran mengalir ke bawah, warna dikalibrasi ke referensi | Batu karang Hijaz, plester, kayu rawashin, marmer, granit, kain |
| | Kerumunan dari tabel posisi; pose dipilih menurut jarak tempuh sehingga kaki tidak meluncur; pemeriksaan bebas tabrakan. Burung: 8 pose kepak + 1 luncur | Tawaf, jamaah, merpati |
| | Haze dari peta bayangan matahari, grade di numpy | Debu pagi, kabut lembah, senja |
| | Matchmove (`lens.py`, `pick.py`, `rectify.py`, `sun.py`) | Mencocokkan foto 1880, 1969, drone, dan foto senja ke model 3D |
| | Review per potongan 1:1 oleh agen reviewer, uji kedip, urutan render selang-seling yang bisa dilanjutkan | Mutu dan render panjang yang aman |
| physika | `fracture` (batu, beton, kayu), `debris` (serpih), `smoke` (debu OpenVDB); struktur diam sampai disentuh; bake headless di CPU | Batu dan balok yang menetap, rumah tepi yang runtuh berdebu, serpih |

## Arsitektur teknis

**Satu gerak kamera, delapan file.** Satu jalur kamera kontinu untuk 1.920 frame. Adegan dipecah per babak menjadi 8 file .blend yang dibangun dari kode yang sama, masing-masing tumpang-tindih 1 detik. Build-nya deterministik, jadi bangunan di kedua sisi potongan identik.

**Mesin era.** Setiap objek menyimpan waktu masuk dan keluar. Satu modifier Geometry Nodes memainkan peralihannya: naik dari tanah, tenggelam, membuka seperti kain, atau diserahkan ke physika.

**Detail mengikuti jarak** (4K, lensa 35 mm):

| Jarak | 1 piksel ≈ | Kapan |
|---|---|---|
| 3 m (kaki jamaah) | 1 mm | Dtk 0–1: kelim, tenunan, kerikil |
| 20 m (dinding Ka'bah) | 5 mm | Dtk 13 dan 28: pasangan batu, ambang pintu, lipatan kain |
| 150 m (dari udara) | 4 cm | Babak 3–6: kubah, kisi, parapet |
| 1,5 km (senja) | 40 cm | Babak 8: medan, blok kota, lampu |

**Matahari nyata.** Posisi matahari dihitung dari koordinat Makkah, bergerak dari pagi di babak 1 sampai senja di babak 8. Peta bayangan untuk haze dibuat ulang setiap frame, dan saat senja cahaya kota ikut masuk ke haze.

**Medan dan kota modern dari data.** Elevasi dari Terrain Tiles. Jalan, terowongan, dan tapak bangunan dari OpenStreetMap (atribusi ODbL). Masjidil Haram, Mas'a, dan Abraj Al Bait dimodelkan khusus dengan detail tertinggi.

**Komposisi akhir diukur.** Kamera foto senja acuan dihitung terhadap model 3D, dengan tinggi Menara Jam 601 m sebagai penggaris: menara di kiri pusat, jingga di kanan atas. Tanggal dipilih agar matahari terbenam cocok dengan foto.

**Kain** disimulasikan dengan cloth Blender, karena physika belum mendukung kain.

**physika:**
- Batu dan balok serambi menetap ke posisinya: digerakkan dengan animasi, lalu dilepas ke fisika untuk goyangan terakhir dan debu halus.
- Rumah di tepi pada masa Umar, Utsman, dan perluasan Saudi runtuh pelan berdebu, di jarak menengah dan di tepi bingkai.
- Ka'bah dan unsur suci tidak pernah dipecah atau tampak rusak. Perubahan denah 683 dan 692 ditampilkan sebagai susunan batu yang bergeser, dengan satu sudut tetap sebagai patokan.

**Kerumunan.** Tawaf berlawanan arah jarum jam, dimulai sejajar Hajar Aswad, selalu di luar Hijr. Kecepatan dan kepadatan bervariasi; jamaah baru datang lewat lorong, pintu, dan akses galeri. Busana per zaman, kepala selalu polos.

**Merpati.** Abu-abu dengan kilau leher hijau kebiruan tipis, tanpa detail paruh. Kode memeriksa agar kawanan tidak lama menutupi Ka'bah, wajah jam, atau puncak menara.

**Suara.** Foley per babak dari catatan suara atlas: telapak di tanah padat, desis dan jatuhnya kain, kayu, batu bergeser, logam, fondasi, lalu lintas jauh, angin, kepakan. Titik sinkron diambil dari data adegan: waktu kain, tumbukan dan runtuhan physika, lintasan merpati. Efek dibuat dengan ElevenLabs (sudah terhubung) dan dicampur di ffmpeg menjadi stereo 48 kHz. Tanpa musik dan tanpa hentakan di akhir.

## Orbit penutup, dtk 80–85

Tambahan setelah render final berjalan. Kamera mengorbit 15° ke kiri mengelilingi titik bidik akhir dengan awal dan henti halus (`source/lib/camera.py`), senja melambat supaya langit tetap hangat, dan kawanan burung menjauh ke arah barat daya. Adegan 80 detik tidak dirakit ulang: `source/extend_ending.py` memperpanjang kuncinya dan mengisi sisi kota yang baru terlihat. Hasil ada di segmen 040–042.

## Tahapan dan gerbang

| # | Tahap | Hasil | Status |
|---|---|---|---|
| 0 | Uji mesin di CloudRift | Server siap, benchmark nyata | **Selesai** |
| 1 | Riset → [`docs/BRIEF.md`](BRIEF.md): ukuran per zaman, tingkat kepastian, material, pembagian modul | Dokumen spesifikasi | **Selesai** (versi 1; daftar pemeriksaan di BRIEF bagian 16) |
| 2 | Animatic kotak abu-abu 80 detik: medan, massa tiap zaman, kamera, matahari | Video 960 px. **Persetujuan pertama** | **Disetujui** (v4: kamera dtk 42–49,5 dinaikkan, kamera akhir dengan langit lebih lapang, masjid Utsmani timur–barat dengan 19 pintu; catatan di [`docs/ANIMATIC.md`](ANIMATIC.md)) |
| 3 | Cahaya dan tampilan per babak, masih kotak abu-abu | 8 still | **Disetujui** ([`docs/LOOK.md`](LOOK.md)) |
| 4 | Uji potongan penuh: babak 1 kualitas final + still senja dtk 78,5 dalam 4K | Bukti di dua ujung, ukuran memori GPU dan biaya agen | **Selesai.** Render 4K pertama di RTX 4090: beauty 21 dtk/frame, memori GPU puncak 3,4 GB dari 24 GB, komposit di CPU berjalan bersamaan, babak 1 ±$0,9. Ditemukan dan diperbaiki: garis terang di punggung bukit pada 4K, bake debu physika final melewati batas 512 MiB sehingga runtuhan tidak tampil, jamaah tumbuh dari tanah (kini memudar dan lahir di luar pandangan dekat). Film mulai saat matahari terbit. Render ulang babak 1: 241 frame, 39 dtk/frame dengan debu, memori GPU puncak 5,1 GB, ±$1,6. Pratinjau seluruh film 1280 px: 1.921 frame, 5,5 dtk/frame, memori puncak 4,6 GB; peta matahari 3,7 jam (kini dihitung tiap 6 frame) |
| 5 | Build semua modul dalam 3 gelombang, banyak agen paralel | Still tiap gelombang | **Selesai.** 14 modul detail, 3 gelombang |
| 6 | Transisi: mesin era, simulasi kain, bake physika dengan debu | Klip transisi | **Selesai.** Kain, runtuhan physika dtk 8–11, debu pembongkaran dtk 19–71 |
| 7 | Rakit per babak, review 4K per potongan dengan daftar penilaian A/B dari atlas | Daftar kesalahan dan perbaikannya | **Selesai** |
| 8 | Draft gerak 80 detik di 1280 px | Video draft. **Persetujuan kedua** | **Disetujui** |
| 9 | Render final 4K, grade sambil berjalan, verifikasi semua frame | 1.920 frame | **Selesai.** 2.041 frame 3840×2160 di RTX 4090; semua sambungan diperiksa |
| 10 | Foley dan mix, gabung dengan video | Master video | **Selesai.** Foley 254 bunyi berlapis, dipasang lewat `pipeline/final_cut.sh`; disetujui |
| 11 | Film breakdown ±30 detik: riset → sketsa → kotak abu-abu → detail → cahaya → simulasi → grade → final, pada bidikan pahlawan yang sama | Video breakdown | **Selesai.** 30 detik, 4K, teks Inggris, efek suara saja; memakai tiga klip grading pemilik proyek. Kode di [`making_of/`](../making_of/README.md), bahan di [`arsip/`](../arsip/README.md) |

**Gelombang modul (tahap 5):**
1. Material; medan dan batuan; Ka'bah per zaman (denah Quraisy, Ibnu Zubair dengan dua pintu, al-Hajjaj; mizab, Hijr, Maqam, Zamzam); kiswah.
2. Permukiman abad ke-7; dinding Umar; serambi kayu Utsman; arkade Umayyah dan Abbasiyah; serambi berkubah dan menara Utsmani; rumah Hijaz 1880 dengan rawashin.
3. Perluasan Saudi 1955–1970-an; sayap barat 1988 dan plaza; perluasan utara dan mataf; Abraj Al Bait; kota modern dengan jalan, terowongan, dan lampu.
4. Kehidupan dan efek: kerumunan per zaman, merpati, lalu lintas tipis di babak 7–8, runtuhan dan debu physika.

Setiap modul dikerjakan satu agen builder, lalu diperiksa agen reviewer yang terpisah pada piksel 1:1. Pemeriksa aturan di bawah dijalankan otomatis setelah setiap build.

## Aturan yang diperiksa kode

Setiap pelanggaran otomatis gagal:
- Semua figur manusia dan burung tanpa mata, hidung, mulut, atau paruh. Kepala dibangun dari satu fungsi polos.
- Nabi Muhammad tidak digambarkan, dan tidak ada figur yang ditonjolkan di babak tahun 630.
- Tidak ada tulisan yang bisa dibaca. Sabuk kiswah, pintu, dan jam memakai ornamen abstrak.
- Tawaf berlawanan arah jarum jam (dari arah gerak putar tiap figur) dan di luar Hijr. Sai bolak-balik lurus.
- Ka'bah tidak pernah masuk ke simulasi physika.
- Tidak ada narasi, dialog, musik, atau teks di dalam gambar.

## Hasil tahap 0 dan biaya

Server CloudRift, RTX 4090, 20 Desember 2026: 6 uji lulus. Detail di [server/README.md](../server/README.md#6-hasil-uji-di-rtx-4090).

| | |
|---|---|
| Benchmark | 10,8 dtk/frame di 3840×1608, 64 spp, adegan starter ringan |
| Setara 16:9 | ±14,5 dtk/frame di 3840×2160 (piksel 1,34×) |
| Adegan Makkah | Diperkirakan 3–8× lebih berat: ±45–120 dtk/frame |
| Satu render final | 1.920 frame → ±24–64 jam GPU → ±$9–25 di $0,39/jam |
| Anggaran GPU render | ±$30–75 termasuk draft dan render ulang |
| Disk | EXR 4K ±75 MB × 1.920 ≈ 145 GB. Disk VM 558 GB cukup |

Biaya agen terpisah dari GPU. Proyek kota 10 detik di repo cinematic-city memakai 21 agen dan sekitar 6,7 juta token; film ini 8 kali lebih panjang dengan 8 zaman. Tahap 4 mengukur biaya ini sebelum build penuh.

## Risiko

- **Masjidil Haram modern sangat rumit.** Detail diprioritaskan menurut lama tampil dan jarak; babak 7–8 kebanyakan dari udara.
- **Zaman awal adalah rekonstruksi.** Tingkat kepastian dari atlas dibawa ke BRIEF.
- **Memori babak senja:** seluruh kota, 32.000 figur, dan lampu mungkin melebihi 24 GB. Diukur di tahap 4; kalau tidak muat, hanya frame itu yang pindah ke GPU lebih besar.
- **Debu physika di 4K:** volume OpenVDB menambah waktu render. Dibatasi ke runtuhan di jarak menengah dan diukur di tahap 6.

## Struktur repo

Yang sudah ada:

```
server/         setup server GPU (teruji)
docs/           rencana ini dan BRIEF.md
docs/research/  catatan riset tahap 1, dengan sumber
refs/           atlas, foto acuan, angka atlas dalam JSON
tools/          alat kecil (posisi matahari)
```

Rencana, dibuat saat tahap terkait dimulai:

```
source/    kode Blender: lib/, modul per zona, shot per babak
pipeline/  haze, grade, verifikasi, perakitan (pipeline/look/ sudah ada sejak tahap 3)
audio/     daftar foley dan mix
```

Hasil render tidak masuk repo; tempatnya di server (`~/makkah/`).
