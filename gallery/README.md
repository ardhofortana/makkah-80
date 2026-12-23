# Arsip proses: bahan film breakdown

Bahan untuk film breakdown ±30 detik (tahap 11 di [`docs/PLAN.md`](../docs/PLAN.md)) yang menunjukkan proses dari riset sampai hasil sinematik. Setiap tahap menyimpan **bidikan pahlawan** yang sama (detik dan kamera sama), supaya breakdown bisa berpindah tahap dengan wipe tanpa ada yang bergeser.

Gambar di sini JPG ringan. Video dan data mentah ada di cabang `arsip-media` (tanpa riwayat bersama `main`). Commit setiap tahap dicatat di tabel bawah, supaya adegannya bisa dirakit dan dirender ulang kapan pun dengan `git checkout <commit>`.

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

| Folder | Tahap | Isi | Commit |
|---|---|---|---|
| `tahap2_animatic/v1` | Animatic kotak abu-abu pertama | Pahlawan + lembar kontak, 960 px | `38b4f55` |
| `tahap2_animatic/v2` | Kamera dihaluskan, dtk 42–49,5 sudut tinggi | Pahlawan + lembar kontak | `98ad140` |
| `tahap2_animatic/v4` | Masjid Utsmani timur–barat, 19 pintu, 7 menara; kamera akhir langit lapang | Pahlawan + lembar kontak (versi disetujui) | `84b69cb` |
| `tahap2_rework_utsmani` | Perbaikan bentuk masjid Utsmani | Denah dari atas dengan label pintu dan menara, iterasi still arkade, perbandingan dengan lukisan akhir abad ke-19 (Khalili Collection, MSS 1169) dan panorama 1880 (Muhammad Sadiq Bey) | `84b69cb` |
| `tahap3_tampilan/v2` | 8 still tampilan per babak, 1920 px: haze, langit senja, grade | Still disetujui (masjid Utsmani masih denah lama) | `4983997` |
| `tahap3_tampilan/v3_kamera_akhir` | Kamera akhir didongakkan, langit ±36% bingkai | Still dtk 72,5 / 75 / 78,5 dan perbandingan | `0ff6a7f` |

Gambar acuan pihak lain (lukisan Khalili, panorama 1880) disertakan untuk film breakdown nonkomersial, atas keputusan pemilik proyek; cantumkan sumbernya bila ditampilkan.

## Cabang `arsip-media`

Video animatic v1, v2, potongan kamera akhir v3, dan v4 (tanpa kode waktu), ditambah snapshot data medan, OpenStreetMap, dan matchmove. Ambil hanya bila perlu:

```bash
git clone --branch arsip-media --single-branch https://github.com/ardhofortana/makkah-80 makkah-80-media
```

Commit tahap lain: setup server `2d316ce`, BRIEF dan foto senja HD `44f3480`.

- `tahap4_pratinjau_film/pratinjau_film_v1_kontak.jpg`: 16 frame dari pratinjau pertama seluruh film di GPU (1280 px, 22 Desember 2026). Detik 10-80 masih kotak abu-abu.
- `tahap9_final/`: 12 frame dari film final 85 detik dan frame terakhirnya dalam 4K (23 Desember 2026).
- `tahap11_breakdown/`: papan cerita film proses 30 detik (10 panel contoh, 23 Desember 2026). Dibuat dengan `making_of/layers.py` (lapisan clay dan rangka dari adegan final) dan `making_of/papan.py`.
- `tahap11_breakdown/film_proses_kontak.jpg`: 12 frame dari film proses 30 detik yang sudah jadi (23 Desember 2026). Videonya (1080p) di cabang `arsip-media`, `video/film_proses_1080p.mp4`.
