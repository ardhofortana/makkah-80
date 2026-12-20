"""Denah bersama per tahap (BRIEF bagian 2 dan 5), dipakai banyak modul supaya tidak saling tabrak.

Sumbu masjid: halaman Abbasiyah dan Utsmani kira-kira menghadap mata angin, diputar ROT derajat berlawanan
jarum jam dari +X (dari bukaan mataf di OSM, min-rect 9,4°). Ka'bah diputar +-35° terhadap halaman
(sudut-sudutnya mengarah ke mata angin). Ukuran bertanda C di BRIEF: titik awal, boleh disetel.
"""
import math

ROT = 9.4                      # derajat, sumbu lokal x' masjid terhadap +X adegan
MASJID_C = (-4.0, 4.0)         # titik tengah denah Abbasiyah/Utsmani (Ka'bah hampir di tengah, al-Mahdi)

def to_world(u, v, c=MASJID_C, rot=ROT):
    r = math.radians(rot); return (c[0] + u * math.cos(r) - v * math.sin(r), c[1] + u * math.sin(r) + v * math.cos(r))

def to_local(x, y, c=MASJID_C, rot=ROT):
    r = math.radians(rot); dx, dy = x - c[0], y - c[1]
    return (dx * math.cos(r) + dy * math.sin(r), -dx * math.sin(r) + dy * math.cos(r))

def rect_local(u0, u1, v0, v1):
    """Persegi panjang dalam sumbu masjid (u ke timur, v ke utara, kira-kira) -> poligon dunia CCW."""
    return [to_world(u0, v0), to_world(u1, v0), to_world(u1, v1), to_world(u0, v1)]

def ellipse(rx, ry, n=48, c=(0.0, 0.0), rot=ROT):
    return [to_world(rx * math.cos(2 * math.pi * i / n), ry * math.sin(2 * math.pi * i / n), c, rot) for i in range(n)]

# Pelataran dan dinding awal (lingkar tidak sempurna; modul early boleh membuatnya berlekuk)
COURT_630 = dict(rx=27, ry=25, t=0.0)          # +-2.100 m2, tanpa dinding
UMAR_638 = dict(rx=36, ry=32, t=8.5)           # +-3.600 m2, dinding 1,5-1,8 m dengan lampu
UTSMAN_646 = dict(rx=39, ry=35, t=10.2)        # serambi kayu satu baris di sisi dalam
ZUBAIR_684 = dict(rx=43, ry=39, t=12.5)
WALID_709 = dict(rx=46, ry=42, t=20.0)         # tiang marmer
# Abbasiyah: 142 (u) x 196 (v) m, al-Mansur dtk 22-24 (sebagian barat dan utara), al-Mahdi dtk 24-26 (penuh)
ABBASID = dict(u0=-71, u1=71, v0=-98, v1=98, t_mansur=22.0, t_mahdi=24.0, t_done=26.0)
DAR_NADWA = dict(u0=-30, u1=30, v0=98, v1=140, t=26.0)       # tambahan utara 894
BAB_IBRAHIM = dict(u0=-100, u1=-71, v0=-20, v1=20, t=26.6)   # tambahan barat 918
# Utsmani 1571-1577: dinding luar 150 x 190, serambi 4 baris di timur, 3 di sisi lain (+-5,2 m per baris)
OTTOMAN = dict(u0=-75, u1=75, v0=-95, v1=95, bay=5.2, rows_east=4, rows_other=3, t0=30.0, t1=34.0)
# Saudi pertama 1955-1973 (dtk 52-58): galeri di LUAR serambi Utsmani, Mas'a dipadukan dtk 50-52
MASA = dict(x=114.0, y_safa=-65.0, y_marwah=328.0, width_1=20.0, width_3=40.0, t_join=50.0, t_wide=66.0)
SAUDI1 = dict(t0=52.0, t1=58.0)
FAHD = dict(t0=60.0, t1=63.0)
NORTH_EXP = dict(t0=66.0, t1=70.0)            # OSM r1472531 cincin luar ke-2 dan ke-3, plaza r9331009
ABRAJ = dict(t0=65.0, t1=68.0)                # Menara Jam (-66, -486), 601 m; OSM building:part
