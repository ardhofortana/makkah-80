"""physika_fx: rumah tepi gelombang Umar runtuh pelan berdebu (dtk 8,0-8,4; BRIEF tabel tahun "8-10 | 638").

Hanya ada di detail; berjalan setelah modul early (urutan --modules). Menyentuh HANYA objek physika='runtuh_debu'
(rumah_umar_*) dan perabot jalan perabot_umar_* di dekatnya. Ka'bah, Hijr, Maqam, kiswah tidak pernah mendapat
komponen physika / fraktur / badan rigid (disaring nama + koleksi kaaba/kiswah; jarak kepingan ke sana dicatat).

Alur (inti di physika_fx_core.py, bake di physika_fx_bake.py):
  1. Kumpulkan 23 rumah + perabot, kelas kualitas per rumah dari kamera film (near/far/off), tanah di sekitar rumah
     (heightfield dari tanah_detail) dan bangunan tetangga yang masih berdiri (penabrak pasif).
  2. Hash semua masukan (mesh, matriks, parameter, kode bake, versi physika, kualitas) ->
     cache/bake/physika_fx/<kualitas>-<hash>/. Bila belum ada: input.blend + params.json ditulis lalu Blender kedua
     dijalankan (physika_fx_bake.py; 2 thread untuk draft, semua inti untuk final). Kunci berkas mencegah dua build
     mem-bake hash yang sama bersamaan. Deterministik (seed 638).
  3. Bake: tiap rumah digabung (boolean Manifold), dilubangi, dipecah Voronoi di dalam bahan; badan rigid + ikatan
     Fixed yang bisa patah; kepingan diam sampai saat lepasnya: atap runtuh dari tengah ke rongga, kaki dinding amblas,
     bagian atas melorot keluar/ke dalam menjadi gundukan rendah. v.smoke physika (debu) per rumah yang terlihat,
     v.bake(). Gerak (lokasi + kuaternion per frame), mesh kepingan, urutan VDB debu disimpan di cache.
  4. Pasang: rumah utuh memakai salinan bahan 'physika_fx_*' (koordinat objek/acak objek/acak pulau diganti atribut
     pfx_rest/pfx_rnd/pfx_isl yang dibawa kepingan) sehingga tukar ke kepingan di frame t_collapse tidak meletup.
     Perabot asli disembunyikan, diganti benda nyata yang sama sejak frame 1. Muka potong: bahan bata lumpur / batu
     kering, rongga: lumpur (palet detail bila ada). Debu: objek Volume (urutan VDB, CLIP), warna tanah, dipecah noise
     3D lembut, terbawa angin kabut (look.json), memudar 9,9-11,8 dtk, dan dimasker nol dalam 2 m dari Ka'bah/Hijr/
     Maqam (penuh sejak 7 m). Runtuhan tenggelam gaya era 9,8-11,1 dtk; kepingan yang akan ditembus dinding Umar
     (tumbuh 8,5-9,6) tenggelam lebih dulu. Lompatan sesaat dari kontak simulasi diredam (maks. 0,42 m dan 22 derajat
     per frame) supaya runtuhan tetap lembut dan blur gerak bersih.
Rentang badan rigid/asap hanya di dalam bake (frame 191-299); adegan film hanya berisi kunci transformasi.
Render debu: scene.cycles.volume_biased = True (ray-marching; debu satu-satunya volume di film; null scattering
bawaan 20-25x lebih lambat), langkah 0,8 m ruang dunia, clipping volume ikut pudar (debu < 0,025/m = kosong),
presisi setengah. Haze rantai tampilan memakai Denoising Depth di piksel volume (pipeline/look/comp.py).

Lingkungan:
  PHYSIKA_FX_QUALITY=draft|final   (bawaan draft)
  PHYSIKA_FX_BAKE=0                jangan bake bila cache tidak ada (rumah tetap turun era seperti kotak abu-abu)
  PHYSIKA_FX_STRICT=1              galat dilempar (bawaan: dicatat, adegan dibiarkan seperti tanpa modul ini)
  PHYSIKA_FX_CACHE=dir             akar cache lain;  PHYSIKA_FX_ONLY=nama,...  hanya rumah tertentu (uji)
  PHYSIKA_FX_THREADS=n             batas thread bake (bawaan: draft 2, final semua inti); bukan bagian hash
  PHYSIKA_FX_KEEP=1                simpan bake.blend physika di direktori cache (debug)
"""
import os
import traceback

NAME = 'physika_fx'


def build(scene):
    from lib import geo
    try:
        from detail import physika_fx_core as core
        core.build(scene)
    except Exception:
        if os.environ.get('PHYSIKA_FX_STRICT') == '1':
            raise
        print('[physika_fx] GAGAL, adegan dibiarkan tanpa runtuhan physika:', flush=True)
        for line in traceback.format_exc().rstrip().splitlines():
            print('[physika_fx]   ' + line, flush=True)
        geo.coll(NAME)
