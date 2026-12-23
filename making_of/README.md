# Film proses 30 detik

Film pendek yang menunjukkan cara film utama dibuat: riset, data peta, sketsa, low poly, model detail, material, simulasi, cahaya, dan grading. 720 frame, 24 fps, 4K 16:9, teks Inggris, efek suara tanpa musik.

Semua bidikan 3D memakai adegan dan kamera film final, jadi setiap lapisan menempel tepat di garis sapuan. Sketsanya dibuat dari garis tepi model 3D, bukan gambar tangan.

| Berkas | Tugas |
|---|---|
| `layers.py` | Render lapisan di Blender: model polos (clay), rangka, kedalaman, arah permukaan, bayangan, render mentah |
| `process_layers.py` | EXR lapisan menjadi JPG siap susun, termasuk garis tepi untuk sketsa |
| `render_layers.sh`, `uji.sh` | Render semua lapisan 4K di server GPU (RTX 4090, sekitar 2 jam) dan uji satu frame |
| `film.py` | Menyusun 720 frame: gerak kartu riset, peta, pensil, sapuan, teks. Jadwal di `JADWAL` |
| `sound.py` | Campuran efek suara (`audio/effects.py`, bagian film proses) |
| `cut.sh` | Frame + suara menjadi 4K HEVC 10 bit dan 1080p H.264 |
| `papan.py` | Papan cerita awal |

```bash
KLIP=cache/bk/klip4k/klip python making_of/film.py --w 3840 --f 0-719 --out cache/bk/film4k --kerja 3
python making_of/sound.py cache/bk/suara/proses.wav
bash making_of/cut.sh cache/bk/film4k cache/bk/suara/proses.wav cache/bk/jadi
```

Tiga klip grading (`klip1..3`) dibuat pemilik proyek di Premiere Pro dan tidak disimpan di repo.
