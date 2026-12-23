"""Scene coordinates. Origin = centre of the Ka'bah plan (OSM way 103914569), on the mataf floor.
+X east, +Y north, +Z up, metres. Local equirectangular projection (error < 0.1% within 10 km)."""
import math

LAT0, LON0 = 21.4225170, 39.8261822          # centre of the Ka'bah plan from OSM, checked 20 Dec 2026
KX = 111320.0 * math.cos(math.radians(LAT0))  # metres per degree of longitude
KY = 110574.0                                 # metres per degree of latitude
MATAF_Z = 277.0                               # m above sea level; replaced by the DEM figure in lib/terrain when available
CUBIT = 0.485

def to_scene(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)

def to_latlon(x, y):
    return (LAT0 + y / KY, LON0 + x / KX)

def bearing_xy(deg, dist):
    """Point at distance dist (m) along bearing deg (0 = north, 90 = east)."""
    r = math.radians(deg)
    return (dist * math.sin(r), dist * math.cos(r))

# Present-day Ka'bah from OSM (corners of the body walls, scene coordinates, metres). Ring is clockwise.
KAABA_CORNERS = {
    'shami':  (-7.54,  2.22),
    'iraqi':  ( 1.03,  7.64),
    'aswad':  ( 7.50, -2.05),
    'yamani': (-0.91, -7.76),
}
KAABA_DOOR = (6.10, 0.03)       # middle of the door in the NE wall, threshold 2.22 m, width 1.9 m
DOOR_WALL_NORMAL = 56.3         # degrees, facing direction of the door wall
