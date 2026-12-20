# Makkah 80

Film 3D 80 detik tentang perkembangan Makkah, dari sekitar 630 M sampai Makkah modern saat senja. 4K 16:9, 24 fps, dirender dengan Blender Cycles di GPU CloudRift.

| Folder | Isi |
|---|---|
| [`docs/PLAN.md`](docs/PLAN.md) | Rencana produksi: keputusan, delapan babak, arsitektur, tahapan, biaya |
| [`docs/BRIEF.md`](docs/BRIEF.md) | Spesifikasi: ukuran per zaman, orientasi, kamera, matahari, jamaah, merpati, suara, modul build |
| [`refs/`](refs/README.md) | Atlas acuan, foto, dan angka atlas untuk kode |
| [`server/`](server/README.md) | Setup server render di CloudRift, sudah teruji di RTX 4090 |

Metode dari [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) dan [physika](https://github.com/voyager-so/physika).

Status: tahap 0 (server), tahap 1 (riset, BRIEF), tahap 2 (animatic kotak abu-abu, `docs/ANIMATIC.md`), dan tahap 3 (cahaya dan tampilan per babak, `docs/LOOK.md`) selesai. Tahap 3 menunggu tinjauan sebelum tahap 4 (uji potongan 4K di GPU).
