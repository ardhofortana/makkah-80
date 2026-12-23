# Server render di CloudRift

| Berkas | Isi |
|---|---|
| `setup.sh` | Memasang Blender, physika, cinematic-city, lalu menguji semuanya |
| `gpu_check.py` | Dipanggil oleh `setup.sh`: memilih OptiX untuk Cycles |

Sudah terbukti jalan di CloudRift, 1× RTX 4090, 20 Desember 2026: 6 uji lulus, 0 gagal, 13 menit. Hasilnya ada di [bagian 6](#6-hasil-uji-di-rtx-4090).

## Patokan: Mac atau server?

Lihat prompt di Terminal sebelum mengetik perintah.

| Prompt | Perintah jalan di |
|---|---|
| `ardhofortana@... %` | Mac |
| `riftuser@riftvm:~$` | Server |

`ssh` dan `scp` selalu dijalankan dari **Mac**. Dari dalam server, alamat publik server tidak bisa dihubungi (hasilnya `Connection timed out`). Untuk kembali ke Mac, ketik `exit` sampai prompt-nya `ardhofortana@`.

## 1. Sewa VM

1. Di CloudRift: **My Instances → New → VM Mode** (bukan container).
2. **GPU:** 1× RTX 4090. Per frame lebih murah dari 5090.
3. **SSH Key Configuration:** pilih **Add SSH Keys**, lalu tempel kunci publik Mac. Di Mac:

   ```bash
   ls ~/.ssh/id_ed25519.pub || ssh-keygen -t ed25519
   ```

   ```bash
   pbcopy < ~/.ssh/id_ed25519.pub
   ```

   Yang dibagikan hanya berkas berakhiran `.pub`. Berkas `id_ed25519` tanpa `.pub` adalah kunci rahasia.
4. **Open Port(s):** cukup **22**.
5. **Linux:** **Ubuntu 24.04 Server (R580, CUDA 13.3)**. Jangan 22.04, karena physika butuh glibc 2.38.
6. Tunggu sampai statusnya **Ready**. Kartu VM menunjukkan port SSH yang dipetakan, misalnya `22 → SERVER_IP:60024`. User-nya `riftuser`.

Port SSH dari luar **bukan 22**. Di contoh di bawah, ganti `PORT` dan `IP` dengan angka dari kartu VM.

| Perintah | Huruf port |
|---|---|
| `ssh -p PORT riftuser@IP` | `-p` kecil |
| `scp -P PORT ... riftuser@IP:...` | `-P` besar |

**Kalau diminta password:** kunci tidak ikut terpasang, biasanya karena opsi **Use Defaults** yang terpilih. Ambil password dari jendela **Connect** di CloudRift, lalu daftarkan kunci Mac sekali saja, supaya tidak ditanya lagi:

```bash
ssh-copy-id -p PORT riftuser@IP
```

**Mac kedua (misalnya Mac mini):** buat kunci di Mac itu, lalu dari Mac yang sudah bisa masuk, tambahkan kunci publiknya ke server:

```bash
echo 'ssh-ed25519 AAAA...kunci-mac-kedua...' >> ~/.ssh/authorized_keys
```

Perintah itu dijalankan **di server**. Tambahkan juga kunci itu di profil CloudRift, supaya VM berikutnya langsung mengenalnya.

## 2. Ambil skrip dari repo

Repo ini private, jadi server butuh **deploy key**: kunci khusus server yang hanya bisa membaca repo ini.

**a. Di server**, buat kunci dan tampilkan bagian publiknya:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/makkah_deploy -N '' -C makkah-render
```

```bash
cat ~/.ssh/makkah_deploy.pub
```

**b. Di GitHub**, buka repo **makkah-80 → Settings → Deploy keys → Add deploy key**. Tempel isinya, beri judul `cloudrift`, dan biarkan **Allow write access** tidak dicentang.

**c. Di server**, ambil repo dan simpan pengaturan kuncinya:

```bash
GIT_SSH_COMMAND='ssh -i ~/.ssh/makkah_deploy -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new' git clone git@github.com:ardhofortana/makkah-80.git ~/makkah-80
```

```bash
git -C ~/makkah-80 config core.sshCommand 'ssh -i ~/.ssh/makkah_deploy -o IdentitiesOnly=yes'
```

Setelah itu, kode terbaru cukup diambil dengan:

```bash
git -C ~/makkah-80 pull
```

Deploy key terikat ke VM. Kalau VM dihapus, hapus juga kuncinya dari Deploy keys, lalu buat lagi untuk VM baru.

**Tanpa deploy key:** di Mac, unduh `setup.sh` dan `gpu_check.py` dari GitHub, lalu kirim ke server:

```bash
scp -P PORT ~/Downloads/setup.sh ~/Downloads/gpu_check.py riftuser@IP:~/
```

## 3. Jalankan setup

Di server, buka tmux, supaya setup tetap jalan kalau koneksi putus atau Mac ditutup:

```bash
tmux new -s setup
```

```bash
bash ~/makkah-80/server/setup.sh
```

Durasinya sekitar 13 menit di RTX 4090. Jalankan sebagai `riftuser`, bukan root; skrip memakai `sudo` sendiri. Aman dijalankan ulang: yang sudah terpasang dilewati.

Kalau koneksi putus, masuk lagi dengan `ssh`, lalu sambung ke sesi tadi:

```bash
tmux attach -t setup
```

## 4. Yang dipasang dan diuji

| Langkah | Isi |
|---|---|
| 1. Pemeriksaan | Ubuntu, glibc ≥ 2.38, GPU dan driver (`nvidia-smi`), CPU, RAM, disk |
| 2. Paket sistem | ffmpeg, git, tmux, pustaka yang dibutuhkan Blender tanpa layar |
| 3. Blender 5.3 | Rilis 5.3 terbaru dari download.blender.org, checksum SHA-256 diperiksa, dipasang di `/opt`, tersedia sebagai `blender` |
| 4. Python | venv di `~/makkah/venv`: numpy, scipy, OpenImageIO, Pillow, uv |
| 5. physika 0.2.1 | Extension dipasang ke Blender, lalu `physika doctor` |
| 6. Repo acuan | physika dan cinematic-city-blender di `~/makkah/refs` |
| 7. GPU | Cycles disetel ke OptiX; `~/makkah/env.sh` dimuat dari `~/.bashrc` |
| 8. Uji | physika: bake kecil `agent-demo` dan `implosion` (fraktur, serpih, debu). cinematic-city: proyek starter, preview GPU, rantai penuh (render, denoise, haze, grade), benchmark 1 frame 3840 px 64 spp |

Laporan:

```bash
cat ~/makkah/setup_report.txt
```

Kalau ada baris `GAGAL` atau `STOP`, lognya ada di `~/makkah/logs/`.

## 5. Matikan VM

Tagihan berjalan per jam selama VM menyala (RTX 4090 sekitar $0,39/jam). Saat GPU tidak dipakai, matikan VM di dashboard. Pakai **Stop** kalau tersedia di menu ⋮; kalau hanya ada **Terminate**, setup bisa diulang kapan saja dalam 13 menit.

## 6. Hasil uji di RTX 4090

`riftvm`, 20 Desember 2026:

| | |
|---|---|
| Mesin | Ubuntu 24.04.1, glibc 2.39, 10 CPU, 35 GB RAM, disk kosong 558 GB |
| GPU | RTX 4090 24 GB, driver 580.159.03 |
| Perangkat lunak | Blender 5.3.1, Python 3.12.3, physika 0.2.1 (`doctor` OK) |
| Cycles | OptiX |
| physika | `agent-demo` 4 dtk, `implosion` 8 dtk |
| cinematic-city | Preview 6,1 dtk; rantai penuh 1920 px 63 dtk |
| Benchmark | 10,8 dtk/frame di 3840×1608 (2,39:1), 64 spp, adegan starter yang ringan |

physika aslinya diuji di Blender 5.2.1, dan cinematic-city di macOS. Keduanya terbukti jalan di Blender 5.3.1 di Linux.

## Pilihan lanjutan

Semua bisa diubah dengan variabel di depan perintah, misalnya:

```bash
BENCH_SPP=128 bash ~/makkah-80/server/setup.sh
```

| Variabel | Bawaan | Arti |
|---|---|---|
| `WORK` | `~/makkah` | Folder kerja |
| `BLENDER_VERSION` | terbaru di seri 5.3 | Misalnya `5.3.1` |
| `PHYSIKA_VERSION` | `0.2.1` | Versi physika dari PyPI |
| `BENCH_W`, `BENCH_SPP` | `3840`, `64` | Ukuran dan sampel benchmark |
| `LOOK_W`, `LOOK_SPP` | `1920`, `32` | Ukuran dan sampel uji rantai penuh |
| `MIN_DISK_GB` | `200` | Batas peringatan disk kosong |
| `SKIP_TESTS` | `0` | `1` untuk memasang tanpa uji |
| `ALLOW_NO_GPU` | `0` | `1` untuk menguji skrip di mesin tanpa GPU |

## Pekerja otomatis (tanpa SSH dari sesi cloud)

Sesi cloud tidak bisa SSH ke server GPU. Gantinya: `worker.py` di server mengambil tugas dari dan mengirim hasil ke bucket
R2 `makkah-80` lewat satu Cloudflare Worker (`gateway/worker.js`). Server membuat tokennya sendiri dan hanya mendaftarkan
sha256-nya; pintu terkunci sampai pemimpin build mengizinkan kodenya (`gateway/admin.py izin KODE`). Server hanya bisa menulis
ke `hasil/` dan `berkas/bake/`. Alamat Worker diberikan lewat variabel `PINTU`, tidak disimpan di repo.
VM disewa dan dimatikan dengan `cloudrift.py` (saldo, daftar, pilihan, sewa, matikan). VM baru memasang pekerjanya sendiri lewat
cloud-init. Tugas pertamanya `prepare.sh`: memasang perangkat lunak dan mengambil hasil bake dari R2.
Setelah film selesai: hapus Worker `makkah-80-pintu` dan cabut izinnya.
