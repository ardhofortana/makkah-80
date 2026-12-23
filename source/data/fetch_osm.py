"""Download OpenStreetMap data around the Haram through Overpass and store it as is in cache/.

    python3 source/data/fetch_osm.py

Result (Overpass JSON, `out geom`):
    cache/osm_buildings.json   buildings and building:part within radius R_BLD
    cache/osm_roads.json       roads (highway) within radius R_ROAD
    cache/osm_haram.json       mosque, Mas'a, mataf, and named features inside the Haram
    cache/osm_core.xml         all OSM data in a ±450 m box (main OSM API; contains the mosque relation
                               r1472531, 13 minarets, Mas'a, Ka'bah and mataf features). Used when Overpass fails.
Data © OpenStreetMap contributors, ODbL.
"""
import json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from lib.coords import LAT0, LON0

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
URL = 'https://overpass-api.de/api/interpreter'
R_BLD, R_ROAD, R_HARAM = 3000, 4000, 700
C = f'{LAT0:.6f},{LON0:.6f}'
QUERIES = {
    'osm_buildings': f'[out:json][timeout:180];(way(around:{R_BLD},{C})[building];way(around:{R_BLD},{C})["building:part"];relation(around:{R_BLD},{C})[building];);out geom tags;',
    'osm_roads': f'[out:json][timeout:180];way(around:{R_ROAD},{C})[highway];out geom tags;',
    'osm_haram': f'[out:json][timeout:180];(nwr(around:{R_HARAM},{C})[amenity=place_of_worship];nwr(around:{R_HARAM},{C})[name];way(around:{R_HARAM},{C})[man_made];way(around:{R_HARAM},{C})[area];);out geom tags;',
}

def fetch(name, q):
    out = os.path.join(ROOT, 'cache', name + '.json')
    if os.path.exists(out):
        print('exists', out); return
    data = urllib.parse.urlencode({'data': q}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(URL, data=data, headers={'User-Agent': 'makkah-80-animatic/0.1'})
            with urllib.request.urlopen(req, timeout=240) as r:
                body = r.read()
            n = len(json.loads(body)['elements'])
            open(out, 'wb').write(body)
            print(f'{name}: {n} elements, {len(body)/1e6:.1f} MB', flush=True)
            return
        except Exception as e:
            print(f'{name}: attempt {attempt+1} failed: {e}', flush=True)
            time.sleep(15 * (attempt + 1))
    raise SystemExit(f'{name} failed to download')

CORE_BBOX = (39.8215, 21.4180, 39.8305, 21.4270)   # west, south, east, north

def fetch_core():
    out = os.path.join(ROOT, 'cache', 'osm_core.xml')
    if os.path.exists(out):
        print('exists', out); return
    url = 'https://www.openstreetmap.org/api/0.6/map?bbox=' + ','.join(map(str, CORE_BBOX))
    req = urllib.request.Request(url, headers={'User-Agent': 'makkah-80-animatic/0.1'})
    with urllib.request.urlopen(req, timeout=240) as r:
        body = r.read()
    open(out, 'wb').write(body)
    print(f'osm_core: {len(body)/1e6:.1f} MB')

if __name__ == '__main__':
    fetch_core()
    for k, q in QUERIES.items():
        fetch(k, q)
