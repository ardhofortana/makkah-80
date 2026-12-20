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
