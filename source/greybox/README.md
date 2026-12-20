# Modul kotak abu-abu (tahap 2, animatic)

Setiap modul satu berkas `source/greybox/<nama>.py` dengan:

```python
NAME = '<nama>'                 # sama dengan nama berkas dan nama koleksi
def build(scene): ...           # buat semua objek di geo.coll(NAME), pasang masa hidup dengan era.span
```

Dirakit oleh `source/build_animatic.py` (`blender -b --python source/build_animatic.py -- --modules kaaba,<nama> --out cache/test_<nama>.blend`)
dan dirender dengan `source/render_frames.py` (`blender -b cache/test_<nama>.blend --python source/render_frames.py -- --stills 10,40 --res 480 --spp 6 --out cache/test_<nama>`).

## Aturan

- Koordinat adegan: meter, +X timur, +Y utara, +Z atas, titik nol = tengah Ka'bah di lantai mataf (`lib/coords.py`). Tinggi medan: `lib.terrain.height(x, y)` (sudah 0 di tapak Haram kini).
- Waktu = detik film 0–80 (`lib/era.py`). `era.span(obj, t_in, t_out, mode_in='grow'|'rise'|'pop', mode_out='sink'|'drop'|'pop', dur_in, dur_out)`. Asal objek harus di dasar (semua pembuat di `lib/geo.py` sudah begitu).
- Denah bersama ada di `lib/plan.py` (pelataran awal, Abbasiyah, Utsmani, Mas'a, tahap Saudi); jadwal kota di `lib/citytime.py`. Pakai itu, jangan membuat angka sendiri untuk hal yang sama.
- Bahan: `lib.mats.M('<nama>')` (lihat PALETTE). Jangan mengubah berkas di `lib/`; kalau perlu bahan lain, buat lokal di modulmu.
- Kotak abu-abu: bentuk massa dan siluet saja, bukan detail. Gabungkan banyak bagian kecil yang masa hidupnya sama menjadi satu objek (`geo.join`) supaya adegan ringan. Target: tiap modul < 2.000 objek, build < 60 detik.
- Deterministik: `random.Random(<seed tetap>)`.
- Aturan BRIEF bagian 13 berlaku: tanpa teks, tanpa wajah, Ka'bah/Hijr/Maqam bukan milik modulmu, jalan modern bukan cincin sempurna.
- Jangan commit atau push; pemimpin build yang menggabungkan.
