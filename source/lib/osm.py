"""Reader for the already downloaded OSM data (source/data/fetch_osm.py). Pure Python, usable inside Blender.

    from lib import osm
    osm.core()                      # dict: nodes{id:(x,y,tags)}, ways{id:(node_ids,tags)}, rels{id:(members,tags)}
    osm.way_xy(wid)                 # [(x, y)] scene coordinates
    osm.multipolygon_outers(rid)    # [[(x, y), ...], ...] outer rings of the relation, already stitched
    osm.overpass('osm_buildings')   # Overpass JSON elements as they are
Data © OpenStreetMap contributors, ODbL.
"""
import json, os
import xml.etree.ElementTree as ET
from .coords import to_scene

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
_core = None

def core():
    global _core
    if _core is None:
        r = ET.parse(os.path.join(ROOT, 'cache', 'osm_core.xml')).getroot()
        tags = lambda e: {t.get('k'): t.get('v') for t in e.findall('tag')}
        nodes = {n.get('id'): (*to_scene(float(n.get('lat')), float(n.get('lon'))), tags(n)) for n in r.findall('node')}
        ways = {w.get('id'): ([nd.get('ref') for nd in w.findall('nd')], tags(w)) for w in r.findall('way')}
        rels = {e.get('id'): ([(m.get('type'), m.get('ref'), m.get('role')) for m in e.findall('member')], tags(e)) for e in r.findall('relation')}
        _core = dict(nodes=nodes, ways=ways, rels=rels)
    return _core

def way_xy(wid):
    c = core(); nds, _ = c['ways'][str(wid)]
    return [c['nodes'][n][:2] for n in nds if n in c['nodes']]

def _stitch(segs):
    rings, segs = [], [list(s) for s in segs if len(s) > 1]
    while segs:
        ring = segs.pop(0)
        changed = True
        while changed and ring[0] != ring[-1]:
            changed = False
            for i, s in enumerate(segs):
                if s[0] == ring[-1]: ring += s[1:]
                elif s[-1] == ring[-1]: ring += s[::-1][1:]
                elif s[-1] == ring[0]: ring = s[:-1] + ring
                elif s[0] == ring[0]: ring = s[::-1][:-1] + ring
                else: continue
                segs.pop(i); changed = True; break
        rings.append(ring)
    return rings

def multipolygon_outers(rid, role='outer'):
    c = core(); members, _ = c['rels'][str(rid)]
    segs = [c['ways'][ref][0] for t, ref, rl in members if t == 'way' and rl == role and ref in c['ways']]
    out = []
    for ring in _stitch(segs):
        pts = [c['nodes'][n][:2] for n in ring if n in c['nodes']]
        if len(pts) >= 4:
            out.append(pts[:-1] if pts[0] == pts[-1] else pts)
    return out

def overpass(name):
    return json.load(open(os.path.join(ROOT, 'cache', name + '.json')))['elements']

def element_xy(e):
    """XY ring of an Overpass `out geom` element (way, or the first outer of a relation)."""
    g = e.get('geometry') or []
    if not g and e.get('type') == 'relation':
        for m in e.get('members', []):
            if m.get('role') == 'outer' and m.get('geometry'):
                g = m['geometry']; break
    return [to_scene(p['lat'], p['lon']) for p in g]

def num(v, default=None):
    try:
        return float(str(v).split()[0].replace(',', '.'))
    except Exception:
        return default
