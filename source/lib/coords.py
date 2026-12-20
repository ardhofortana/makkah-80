"""Koordinat adegan. Titik nol = titik tengah denah Ka'bah (OSM way 103914569), di lantai mataf.
+X timur, +Y utara, +Z atas, meter. Proyeksi lokal ekuirektangular (galat < 0,1% dalam 10 km)."""
import math

LAT0, LON0 = 21.4225170, 39.8261822          # titik tengah denah Ka'bah dari OSM, dicek 20 Des 2026
KX = 111320.0 * math.cos(math.radians(LAT0))  # meter per derajat bujur
KY = 110574.0                                 # meter per derajat lintang
MATAF_Z = 277.0                               # m dpl; diganti angka DEM di lib/terrain bila tersedia
CUBIT = 0.485

def to_scene(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)

def to_latlon(x, y):
    return (LAT0 + y / KY, LON0 + x / KX)

def bearing_xy(deg, dist):
    """Titik pada jarak dist (m) ke arah bearing deg (0 = utara, 90 = timur)."""
    r = math.radians(deg)
    return (dist * math.sin(r), dist * math.cos(r))

# Ka'bah kini dari OSM (sudut dinding badan, koordinat adegan, meter). Ring searah jarum jam.
KAABA_CORNERS = {
    'shami':  (-7.54,  2.22),
    'iraqi':  ( 1.03,  7.64),
    'aswad':  ( 7.50, -2.05),
    'yamani': (-0.91, -7.76),
}
KAABA_DOOR = (6.10, 0.03)       # titik tengah pintu di dinding NE, ambang 2,22 m, lebar 1,9 m
DOOR_WALL_NORMAL = 56.3         # derajat, arah hadap dinding pintu
