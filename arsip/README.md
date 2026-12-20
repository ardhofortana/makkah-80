# Arsip proses: bahan film breakdown

Bahan untuk film breakdown ±30 detik (tahap 11 di [`docs/PLAN.md`](../docs/PLAN.md)) yang menunjukkan proses dari riset sampai hasil sinematik. Setiap tahap menyimpan **bidikan pahlawan** yang sama (detik dan kamera sama), supaya breakdown bisa berpindah tahap dengan wipe tanpa ada yang bergeser.

Gambar di sini JPG ringan. Video dan data mentah ada di GitHub Releases (`arsip-*`), dan setiap tahap punya tag git supaya adegannya bisa dirakit dan dirender ulang kapan pun.

## Bidikan pahlawan

Daftar ada di `tools/arsip.py` (`PAHLAWAN`):

| Detik | Isi |
|---|---|
| 9,0 | Kain putih turun, rumah tepi runtuh berdebu (babak 1) |
| 14,0 | Close-up batu Ka'bah saat kain terangkat |
| 46,5 | Halaman Utsmani dari udara |
| 54,0 | Perluasan Saudi pertama, rumah tepi dibongkar |
| 78,5 | Senja, komposisi akhir |

Setiap tahap berikutnya menjalankan:

```bash
python tools/arsip.py frames DIR_FRAMES arsip/tahapN_nama/vX
```

## Isi

| Folder | Tahap | Isi | Tag git |
|---|---|---|---|
| `tahap2_animatic/v1` | Animatic kotak abu-abu pertama | Pahlawan + lembar kontak, 960 px | `animatic-v1` |
| `tahap2_animatic/v2` | Kamera dihaluskan, dtk 42–49,5 sudut tinggi | Pahlawan + lembar kontak | `animatic-v2` |
| `tahap2_animatic/v4` | Masjid Utsmani timur–barat, 19 pintu, 7 menara; kamera akhir langit lapang | Pahlawan + lembar kontak (versi disetujui) | `animatic-v4` |
| `tahap2_rework_utsmani` | Perbaikan bentuk masjid Utsmani | Denah dari atas dengan label pintu dan menara, iterasi still arkade, perbandingan dengan lukisan akhir abad ke-19 (Khalili Collection, MSS 1169) dan panorama 1880 (Muhammad Sadiq Bey) | `animatic-v4` |
| `tahap3_tampilan/v2` | 8 still tampilan per babak, 1920 px: haze, langit senja, grade | Still disetujui (masjid Utsmani masih denah lama) | `tahap3-tampilan` |
| `tahap3_tampilan/v3_kamera_akhir` | Kamera akhir didongakkan, langit ±36% bingkai | Still dtk 72,5 / 75 / 78,5 dan perbandingan | `kamera-akhir-v3` |

Gambar acuan pihak lain (lukisan Khalili, panorama 1880) disertakan untuk film breakdown nonkomersial, atas keputusan pemilik proyek; cantumkan sumbernya bila ditampilkan.

## Releases

| Release | Isi |
|---|---|
| `arsip-tahap2-3` | Video animatic v1, v2, potongan kamera akhir v3, v4 (bersih dan tinjauan dengan kode waktu); snapshot data medan, OpenStreetMap, dan matchmove |
