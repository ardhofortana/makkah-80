# Cabang arsip-media

Video dan data mentah untuk film breakdown (lihat `arsip/README.md` di cabang `main`). Cabang ini tidak berbagi riwayat dengan `main`; ambil hanya bila perlu:

    git clone --branch arsip-media --single-branch https://github.com/ardhofortana/makkah-80 makkah-80-media

| Berkas | Isi | Commit `main` |
|---|---|---|
| `video/animatic_v1.mp4` | Animatic kotak abu-abu pertama, 80 dtk, 960 px | `38b4f55` |
| `video/animatic_v2.mp4` | Kamera dihaluskan, dtk 42–49,5 sudut tinggi | `98ad140` |
| `video/kamera_akhir_v3_64-80.mp4` | Potongan dtk 64–80, kamera akhir dengan langit lapang | `0ff6a7f` |
| `video/animatic_v4.mp4` | Masjid Utsmani timur–barat, 19 pintu, 7 menara (versi disetujui) | `84b69cb` |
| `video/babak1_4k_pertama_1080p.mp4` | Tahap 4: render GPU pertama babak 1 (dtk 0–10, RTX 4090, 4K diperkecil ke 1080p). Fajar dan kain putih jalan; runtuhan physika belum tampil (bake debu final gagal), jamaah masih tumbuh dari tanah | `f423465` |
| `video/babak1_4k_v2_1080p.mp4` | Tahap 4: render GPU kedua babak 1 (4K diperkecil ke 1080p). Matahari terbit, runtuhan physika berdebu (11.946 keping, 23 awan debu), jamaah memudar | `c0ee222` |
| `data/snapshot_data_2026-12-20.tar.gz` | Medan (SRTM, adegan), OpenStreetMap (bangunan, Haram, jalan), matchmove foto senja | `ff0a531` |

Video tanpa kode waktu. Salinan tinjauan dengan kode waktu bisa dibuat ulang dengan perintah drawtext di `pipeline/animatic.sh`.
