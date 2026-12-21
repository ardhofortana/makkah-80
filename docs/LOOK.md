# Tahap 3: cahaya dan tampilan per babak

Tujuan tahap 3: mengunci cahaya, haze, langit, dan warna setiap babak sebelum detail dibangun. Geometri masih kotak abu-abu dari tahap 2; yang dinilai adalah suasana, arah cahaya, kecerahan, dan pemisahan warna. Hasilnya 8 still, satu per babak, yang menjadi patokan tampilan untuk build dan render final.

## Rantai tampilan

```
build_animatic.py ─► render_pass.py sunmap ─┐
                  └► render_pass.py beauty ─┴─► pipeline/look/comp.py ─► PNG 16 bit
                                                  OIDN → langit senja → haze → cahaya kota → grade
```

| Langkah | Berkas | Isi |
|---|---|---|
| Matahari dan langit di adegan | `source/lib/sun.py` (`light`), `source/build_animatic.py` | Warna matahari dari suhu warna: ±5.900 K siang, ±3.000 K di 5°, ±2.000 K di cakrawala. Energi turun dengan massa udara (Kasten-Young). Langit Blender tetap 0,28; kubah senja (biru dengan cakrawala hangat ke arah matahari) menyala dari 6° ke −1°, supaya kota tetap terlihat saat senja |
| Pass beauty | `source/render_pass.py beauty` | EXR 32 bit: Combined, Denoising Albedo/Normal, Depth, Mist (jarak sinar 0–20 km), Emission. `cam_FFFF.json` menyimpan kamera dan lampu matahari, jadi komposit tidak butuh Blender |
| Peta bayangan matahari | `source/render_pass.py sunmap` | Kedalaman dari arah matahari (kamera ortografis, sisi 500–7.000 m mengikuti jarak bidik). Jamaah dan merpati tidak ikut. Dilewati bila matahari di bawah 0,5°. Untuk video: `--step 6` (satu peta tiap 6 frame), komposit mencampur dua peta yang mengapit; selisihnya ≤ 1/255. Di pratinjau film pertama, peta di setiap frame memakan 3,7 jam dari server |
| Denoise | `pipeline/look/common.py` (`OIDN`) | OIDN dari Blender dengan albedo dan normal, setelah render tanpa denoise |
| Langit senja | `pipeline/look/sky.py` | Pita jingga di cakrawala yang paling terang ke arah azimut matahari, lembayung di atasnya, biru senja, dan sabuk Venus samar di arah berlawanan. Kekuatannya mengikuti tinggi matahari: puncak di −1,5°, meredup ke −6° |
| Haze | `pipeline/look/atmos.py` | Hamburan tunggal pada grid froxel kamera, irisan eksponensial 1,5 m–15 km, dengan peta bayangan matahari untuk berkas cahaya. Kerapatan menipis menurut tinggi di atas mataf, dengan derau besar yang bergeser angin. Cahaya langit untuk haze bergantung azimut: hangat ke arah matahari saat senja, biru kelabu di sisi lain |
| Cahaya kota di haze | `pipeline/look/comp.py` | Pass Emission dikaburkan lebar dan ditambahkan sebanding kerapatan haze di depannya |
| Grade | `pipeline/look/comp.py` (`grade`) | Glow, vinyet, eksposur, keseimbangan putih, saturasi, kontras di sekitar pivot, rona bayangan dan terang, kurva filmic, butiran film |

`atmos.py`, pembaca EXR, OIDN, dan grade diadaptasi dari [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) (lisensi MIT). Perubahan untuk skala Makkah dicatat di kepala setiap berkas.

## Parameter per detik: `pipeline/look/look.json`

Tiga bagian, masing-masing berisi kunci `{"t": detik, ...}`. Nilai di antara kunci diinterpolasi linear; eksposur, kerapatan haze, dan cahaya diinterpolasi dalam log supaya perubahan berlipat terasa rata.

- **`haze`**: `dens` koefisien hambur di lantai mataf (1/m), `hs` tebal lapisan (m), `floor` sisa kerapatan di ketinggian, `sky` radiance langit untuk haze, `mie`/`g` bentuk hamburan debu, `city` cahaya lampu kota di haze.
- **`sky`**: parameter cahaya senja (`sky.py`).
- **`grade`**: `exposure` pengali linear, `wb`, `sat`, `contrast`, `shadow`/`high` rona, `vig`, `glow`, `grain`.

**Kurva eksposur.** Diturunkan dari pengukuran: 33 frame kecil setiap 2,5 detik, rata-rata log luminans tanpa langit (`cache/look_exp/curve.json`), lalu dihaluskan. Siang dengan kunci ±0,18. Sore dan senja sengaja lebih gelap dari kunci itu, supaya terasa sebagai senja: eksposur ±12 di detik 80, padahal kunci 0,18 butuh ±43.

**Arah warna:** pagi hangat; siang netral dengan bayangan sedikit biru; sore keemasan; senja dengan bayangan biru dan lampu hangat. Arahan atlas untuk detik 73–80: serambi hangat, halaman putih, jam hijau, dan garis lampu jalan harus terpisah; langit tidak boleh hitam penuh; putih tidak boleh menyala tanpa tekstur.

## Cara menjalankan

```bash
bash pipeline/look_test.sh
```

Setelah mengubah `look.json`, cukup komposit ulang (sekitar 10 dtk per still):

```bash
KEEP=1 bash pipeline/look_test.sh
```

Di server, `~/makkah/env.sh` (dari `server/setup.sh`) sudah mengatur `BLENDER` dan `PYTHON`, jadi perintah yang sama langsung jalan.

## Hasil: 8 still (20 Desember 2026)

1920 × 1080, 32 sampel + OIDN, Cycles CPU, ±3 menit per still di container sesi ini. Lembar kontak: `cache/look_v2/lembar_kontak.jpg`; perbandingan senja dengan foto acuan: `cache/look_v2/banding_senja.jpg`.

| Babak | Detik | Jam | Matahari | Yang dikunci |
|---|---|---|---|---|
| 1 | 7,5 | 08:41 | 21°, hangat ±4.700 K | Pagi hangat, bayangan panjang, kain putih turun di atas kain bergaris |
| 2 | 16 | 09:26 | 29° | Kain merah, Ka'bah Ibnu Zubair; langit siang diredam supaya tidak putih menyala |
| 3 | 28,7 | 10:51 | 40° | Kain hitam turun, merah terlihat di bawah kelim |
| 4 | 35 | 11:40 | 44° | Kubah Utsmani terang tanpa putih menyala (eksposur ±0,7) |
| 5 | 46,5 | 13:18 | 43° | Sudut tinggi, Ka'bah jelas di tengah halaman |
| 6 | 55 | 14:35 | 34° | Marmer dan galeri putih tetap bertekstur (eksposur ±0,5) |
| 7 | 67 | 16:20 | 16°, ±4.200 K | Sore keemasan, haze ringan di lembah |
| 8 | 78,5 | 17:52 | −2,7° | Senja sipil: jingga di kanan atas, masjid hangat, jam hijau, lampu kota, langit tidak hitam |

**Perbaikan dari putaran pertama:**
- Atap Ka'bah tampak hitam pekat karena tutup kain berimpit dengan atap. Kain sekarang hanya menutup dinding.
- Langit siang terlalu putih.
- Sore kurang keemasan.
- Senja terlalu ungu dan dingin; lampu masjid terlalu putih; bukit hampir hitam.

**Masih berbeda dari foto senja.** Semuanya urusan geometri dan bahan, bukan cahaya, jadi dikerjakan di gelombang build:
- Kota masih balok putih dengan jendela seragam; di foto kota berwarna krem dan cokelat dengan lampu jalan oranye.
- Bukit belum bertekstur batu.
- Galeri masjid belum punya lengkung dan lampu yang menyorot ke dalam.
- ~~Langit hanya tampak sebagai pita tipis~~ **Diubah atas permintaan pengguna:** kamera akhir diturunkan ke 600 m dan didongakkan ke 10,5°; langit kini ±36% tinggi bingkai (`cache/look_v3/banding_kamera_akhir.jpg`).

## Kamera akhir baru (tinjauan tahap 3)

Still 1280 × 720, 24 sampel: detik 72,5, 75, dan 78,5 (`cache/look_v3/turun_ke_akhir.jpg`). Tujuh still lain tidak berubah (selisih 0 piksel).

- **Isi cakrawala** (`sky.horizon_fill`, bawaan `fill_alt` 0,6° dan `fill_width` 1,2°, bisa diubah di bagian `sky` look.json): medan adegan berakhir di 9 km, jadi dari ratusan meter tampak pita langit Blender di bawah 0° dengan garis keras. Pita itu kini diisi warna langit tepat di atas cakrawala. Muncul setelah langit lebih lapang, terutama di detik 75.
- Di detik 74–76 langit di sekitar matahari menjenuh ke kuning murni. Desaturasi sorotan disetel saat render final, setelah bahan dan kota detail masuk.
- Catatan alat: pratinjau PNG 16-bit di sesi ini bisa menampilkan cincin palsu di langit karena konversi ke 8-bit; berkas aslinya halus. Periksa langit dari JPG atau dari konversi float.
