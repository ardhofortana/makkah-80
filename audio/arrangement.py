"""Sound arrangement for the 85 s film. The dB figures are the measured loudness (momentary LUFS) of each sound in the mix, not a file gain:
-20 is loud and in front, -28 clear, -36 background. The LOW bus is measured as RMS. mix.py brings every file to these figures.

bed(bus, id, curve, ...)       continuous sound: all takes play on top of each other with different start points, spread left to right
hit(bus, id, t, dB, ...)       one-shot (takes and pitch alternate)
scatter(bus, id, a, b, n, dB)  n random hits spread evenly over a..b (position, pitch and loudness vary)
far 0..1 = how much a sound gets duller (high frequencies drop) as the camera moves away; room = courtyard | hall | valley
"""
import json, math, os, random
DURATION = 1921 / 24
# (s, camera distance to the Ka'bah in m) from source/lib/camera.py
CAMERA = [(0, 21), (2, 24), (4, 50), (6, 66), (8, 89), (10, 122), (12, 62), (14, 33), (16, 44), (18, 117), (20, 208), (22, 300), (24, 207),
          (26, 102), (28, 53), (30, 45), (32, 80), (34, 160), (36, 218), (38, 268), (40, 293), (42, 292), (44, 242), (46, 194), (48, 246),
          (50, 327), (52, 339), (54, 342), (56, 340), (58, 295), (60, 172), (62, 141), (64, 371), (66, 795), (68, 1231), (70, 1497), (80, 1620)]
# offset per bus (dB): backgrounds back, details forward
TRIM_BEDS = dict(LOW=-2, AMBIENCE=-1.5, CROWD=-1.5, STEPS=-1, BUILD=-5, CITY=-3)
TRIM_ID = dict(crowd_medium=-4, crowd_large=-4, crowd_far=-4, crowd_hall=-3)      # these recordings are hiss without human voices: they only remain as a base under the dhikr
TRIM_HITS = dict(BIRDS=5, MOTION=4, CLOTH=5, BUILD=1.5, CITY=2, AMBIENCE=2, LOW=-2)
BEDS, HITS, DUCKS = [], [], []
rng = random.Random(1445)
def bed(bus, id, curve, width=.8, reverb=.1, room='courtyard', far=.5, lp=None, hp=None, layers=1): BEDS.append((bus, id, curve, width, reverb, room, far, lp, hp, layers))
def hit(bus, id, t, db, pan=0., reverb=.2, room='courtyard', lp=None, pitch=1., cut=None): HITS.append((bus, id, t, db, pan, reverb, room, lp, pitch, cut))   # cut = length used (s)
def scatter(bus, id, a, b, n, db, spread=3., pan=.85, reverb=.3, room='courtyard', lp=None):
    for k in range(n):
        hit(bus, id, a + (b - a) * (k + rng.random()) / n, db + rng.uniform(-spread, spread * .4), rng.uniform(-pan, pan), reverb, room,
             lp and lp * rng.uniform(.7, 1.4), rng.uniform(.9, 1.1))
def duck(t, depth, width=1.5): DUCKS.append((t, depth, width))          # the ambience steps back for a moment to make room for the main sound

# ---- data from the picture (audio/scene_data.py): the loudness of pilgrims and rising houses follows the camera and their number
G = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scene_data.json')))
def crowd(base, k_distance, k_count, k_near=0., floor=-48):
    """dB curve: 1/d^2 energy of all pilgrims at the camera (0 = camera in the middle of the crowd) + k_count dB for every 10 x more pilgrims (from 387)."""
    o = [(t, base + k_distance * e + k_count * math.log10(n / 387) + k_near * (d + 23.6)) for t, n, e, d in G['crowd']]
    return [(t, v if v > floor else -60) for t, v in o]

MASTER = [(0, 0), (75.5, 0), (78.5, -3.5), (80.1, -9)]      # all buses: slow fade at the end
# ================================================================= backgrounds through the whole film
bed('LOW', 'low_drone', [(0, -38), (3, -33), (14, -34), (20, -31), (30, -34), (40, -31), (50, -30), (60, -29), (66, -26), (72, -25), (78, -25), (80, -40)], far=0, reverb=0)
bed('AMBIENCE', 'dawn_wind', [(0, -40), (.6, -29), (6, -30), (12, -34), (20, -31), (28, -38), (32, -60)], far=0, reverb=.05)
bed('AMBIENCE', 'open_wind', [(16, -60), (21, -33), (25, -40), (30, -60), (34, -42), (39, -32), (44, -33), (50, -32), (57, -34), (61, -46), (64, -32), (68, -27), (74, -28), (78, -29), (80, -40)], far=0, reverb=0)
# number of pilgrims: 387 -> 1,900 (30 s) -> 7,000 (50) -> 32,000 (78.5); the crowd sound grows with it, then widens as the camera rises
bed('CROWD', 'crowd_medium', [(0, -38), (1, -31), (3, -28.5), (6, -29), (10, -28), (14, -26.5), (20, -29), (28, -26), (34, -29), (42, -34), (50, -60)], width=.9, reverb=.18, layers=2)
bed('CROWD', 'crowd_large', [(17, -60), (22, -33), (27, -28), (31, -24), (35, -27), (41, -29), (46, -26), (50, -28), (55, -28), (59, -23), (62, -21.5), (64, -24), (67, -28), (72, -29.5), (78, -30), (80, -38)], width=1, reverb=.2, layers=2)
bed('CROWD', 'crowd_far', [(16, -60), (21, -30), (25, -36), (34, -34), (40, -28), (50, -27), (57, -29), (61, -34), (65, -25), (70, -23.5), (76, -23.5), (78, -24.5), (80, -36)], width=1, reverb=.12, room='valley', far=.2, layers=2)
bed('CROWD', 'crowd_hall', [(54, -60), (57, -31), (60, -25), (62.5, -25), (65, -34), (68, -60)], width=1, reverb=.4, room='hall')
bed('CROWD', 'crowd_robes', [(0, -38), (3, -36), (10, -40), (13, -36), (19, -44), (27, -38), (31, -35), (35, -46), (58, -46), (61, -37), (64, -60)], reverb=.1, far=.8)
# faint dhikr of the pilgrims: closer = loud and clear, further away = small; the more people the bigger. Blurred in mix.py
bed('DHIKR', 'dhikr_near', crowd(-26, .7, 5), width=.95, reverb=.12, far=.7)
bed('DHIKR', 'dhikr_large', crowd(-34, .5, 7.5), width=1, reverb=.2, far=.5, layers=2)
bed('DHIKR', 'murmur_passing', crowd(-18.5, 0, 1.5, .4, -46), width=.8, reverb=.08, far=.6)
bed('DHIKR', 'murmur_person', crowd(-28, 0, 0, .6, -46), width=.9, reverb=.05, far=.9, layers=2)
# footsteps: always below the crowd; single people only while the camera is among the pilgrims
bed('STEPS', 'steps_sand', [(0, -41), (2.5, -42), (5, -49), (7, -60)], width=.9, reverb=.05, far=.8)
bed('STEPS', 'steps_crowd', [(1, -60), (5, -46), (12, -42), (16, -42), (20, -48), (27, -44), (31, -39), (35, -46), (46, -48), (54, -60)], reverb=.15, far=.9)
bed('STEPS', 'steps_marble', [(53, -60), (58, -43), (61.5, -38), (64, -47), (67, -60)], reverb=.3, room='hall', far=.9)

# ================================================================= 0-10 dawn, village, white cloth, collapse
bed('AMBIENCE', 'morning_birds', [(0, -36), (1, -30), (5, -31), (9, -36), (14, -40), (18, -60)], reverb=.15, far=.2)
bed('AMBIENCE', 'morning_village', [(0, -40), (2, -34), (5, -31), (7.5, -33), (12, -40), (18, -60)], reverb=.2, far=.5)
for t, db, p in ((1.2, -36, -.8), (4.6, -33, .75), (6.4, -36, -.5)): hit('AMBIENCE', 'livestock', t, db, p, .35, 'valley', 3500)
scatter('STEPS', 'robe_rustle', .1, 4.4, 6, -35, reverb=.05); scatter('STEPS', 'robe_rustle', 11.6, 17, 5, -34, reverb=.15)
hit('BIRDS', 'coo', .7, -30, .5, .1); hit('BIRDS', 'coo', 3.4, -33, -.6, .15)
hit('BIRDS', 'flap_near', 1.92, -25, .4, .1); hit('BIRDS', 'flap_single', 2.3, -29, .7, .1); hit('BIRDS', 'flap_near', 3.12, -27, -.5, .12); hit('BIRDS', 'flap_single', 3.6, -31, -.2, .1)
hit('CLOTH', 'rope', 6.0, -31, .2, .15); hit('CLOTH', 'cloth_hiss', 6.7, -23, -.15, .15); hit('CLOTH', 'cloth_hiss', 6.95, -25, .25, .15, pitch=.88); hit('CLOTH', 'cloth_billow', 7.0, -28, 0, .2)
hit('MOTION', 'whoosh', 5.6, -30, 0, .1); duck(8.3, 3, 1.8)
hit('LOW', 'rumble', 7.4, -21, 0, 0); hit('LOW', 'boom', 8.0, -20, 0, .2, 'valley')
for t, db, p in ((8.0, -22, -.7), (8.1, -23, .7), (8.22, -24, -.2), (8.35, -23, .35), (8.5, -26, -.5)): hit('COLLAPSE', 'collapse_far', t, db, p, .35, 'valley')
hit('COLLAPSE', 'collapse_large', 8.05, -22, 0, .3, 'valley', 5000)
scatter('COLLAPSE', 'bricks_fall', 8.1, 10.4, 9, -30, room='valley'); scatter('COLLAPSE', 'wood_crack', 8.0, 9.2, 5, -30, room='valley')
hit('COLLAPSE', 'dust_hiss', 8.9, -29, -.4, .2); hit('COLLAPSE', 'dust_hiss', 9.3, -31, .5, .2)
# ================================================================= 10-20 wooden portico, stone plan, red cloth
bed('BUILD', 'carpenters', [(9.4, -60), (10.4, -30), (12.6, -29), (14.2, -38), (17.5, -36), (20, -60)], reverb=.25)
scatter('BUILD', 'wood_joint', 10.2, 13.2, 11, -27, reverb=.25); scatter('BUILD', 'stone_knock', 12.2, 14.4, 6, -29); scatter('BUILD', 'stone_knock', 17.6, 20, 6, -31)
for t, db, p in ((12.7, -26, .3), (13.2, -28, -.4), (18.25, -28, .2), (18.7, -30, -.3)): hit('BUILD', 'stone_slide', t, db, p, .25)
hit('CLOTH', 'rope', 12.2, -28, -.3, .15); hit('CLOTH', 'cloth_pull', 12.5, -24, -.15, .15); hit('CLOTH', 'cloth_pull', 12.8, -27, .3, .15, pitch=.86)
hit('MOTION', 'whoosh', 13.6, -29, -.2, .15); duck(15.2, 5, 1.9)
hit('CLOTH', 'cloth_heavy', 14.7, -19, -.25, .2); hit('CLOTH', 'cloth_heavy', 14.82, -21, .3, .2, pitch=.85); hit('CLOTH', 'cloth_billow', 15.1, -24, 0, .2); hit('CLOTH', 'cloth_hiss', 15.4, -28, .4, .2)
hit('LOW', 'boom', 16.35, -24, 0, .2); hit('BIRDS', 'flap_near', 14.62, -28, .4, .15); hit('BIRDS', 'flap_single', 15.9, -33, -.6, .15)
hit('MOTION', 'whoosh', 17.2, -28, .2, .2); hit('LOW', 'rumble', 17.6, -27, 0, 0)
# ================================================================= 20-30 Abbasid arcades, black cloth
bed('BUILD', 'masons', [(18.5, -60), (20.5, -29), (24, -26), (26.3, -28), (27.6, -40), (30, -36), (33, -31), (36, -36), (40, -60)], reverb=.3)
for t0, db in ((22.0, -23), (22.5, -25), (24.0, -23), (24.4, -26)):
    hit('COLLAPSE', 'collapse_far', t0, db, rng.uniform(-.7, .7), .35, 'valley'); hit('COLLAPSE', 'collapse_large', t0 + .15, db - 3, rng.uniform(-.6, .6), .35, 'valley', 4500)
scatter('COLLAPSE', 'bricks_fall', 22.0, 25.6, 9, -32, room='valley'); hit('COLLAPSE', 'dust_hiss', 23.0, -32, .4, .2); hit('COLLAPSE', 'dust_hiss', 25.0, -33, -.4, .2)
hit('LOW', 'rumble', 21.6, -25, 0, 0); hit('LOW', 'rumble', 23.7, -26, 0, 0)
scatter('BUILD', 'stone_knock', 21.4, 27, 16, -28); scatter('BUILD', 'stone_slide', 22.5, 26.8, 6, -29); scatter('BUILD', 'gravel', 21.8, 26.6, 5, -31); scatter('BUILD', 'wood_joint', 24, 27, 5, -31)
hit('MOTION', 'whoosh', 26.1, -28, .2, .15); duck(28.0, 6, 2)
hit('CLOTH', 'rope', 26.6, -30, .3, .15); hit('CLOTH', 'cloth_heavy', 27.25, -18, -.3, .22); hit('CLOTH', 'cloth_heavy', 27.4, -20, .35, .22, pitch=.82); hit('CLOTH', 'cloth_billow', 27.6, -23, 0, .2, pitch=.9)
hit('CLOTH', 'cloth_hiss', 28.2, -27, -.4, .2); hit('LOW', 'boom', 29.1, -22, 0, .2); hit('BIRDS', 'flap_near', 27.88, -29, -.35, .15); hit('BIRDS', 'flap_single', 28.5, -33, .5, .15)
# ================================================================= 30-40 Ottoman courtyard, domes, minarets
bed('AMBIENCE', 'portico_room', [(28, -60), (30, -34), (33, -35), (37, -60)], reverb=.3, far=.5)
scatter('STEPS', 'robe_rustle', 29.2, 33.5, 5, -33); hit('AMBIENCE', 'zamzam_water', 30.4, -29, -.55, .2); hit('AMBIENCE', 'zamzam_water', 32.2, -33, -.7, .25)
hit('BIRDS', 'coo', 30.0, -31, .6, .2); hit('BIRDS', 'coo', 32.8, -34, -.3, .25)
for t, p in ((30.8, -.5), (31.6, .5), (32.4, -.1), (33.2, .6), (34.0, -.6)): hit('BUILD', 'vault', t, -26, p, .4)
scatter('BUILD', 'stone_knock', 30.4, 36, 11, -31); scatter('BUILD', 'metal_clink', 33, 37.5, 5, -34, reverb=.4)
hit('LOW', 'rumble', 33.4, -27, 0, 0); hit('MOTION', 'whoosh', 33.0, -29, 0, .2)
# ================================================================= 17-45 houses going up (time-lapse), following the schedule of each house
# peaks at 34, 36-37, 39-40 and 42 s; quieter at 17-27 s because collapses and masons already play there
bed('RISE', 'houses_rise', [(t, max(-60, -36 + .54 * v - 3 * (t < 28)) if v > -3 else -60) for t, v in G['rising']], width=1, reverb=.18, room='valley', far=.3)
for t, v, p in G['houses']:
    d = min(-22, max(-37, -30 + .45 * v)) - 3 * (t < 28)
    hit('RISE', 'house_rise', t - .1, d, p, .22, 'valley', 9000, rng.uniform(.85, 1.2), cut=1.35)
    hit('RISE', 'house_land', t + 1., d - 1, p, .3, 'valley', 7000, rng.uniform(.85, 1.15))
    if rng.random() < .35: hit('RISE', 'wood_stack', t + rng.uniform(.3, .7), d - 5, p, .25, 'valley', 8000, rng.uniform(.9, 1.15))
for t, p in ((30.9, -.7), (31.0, -.4), (31.9, .2), (32.4, .6), (32.5, .3), (34.6, .4), (35.3, -.1)): hit('RISE', 'tower_rise', t - .2, -27, p, .35, 'valley', None, rng.uniform(.9, 1.1), cut=1.6); hit('RISE', 'house_land', t + 1.1, -26, p, .4, 'valley', None, .8)
# ================================================================= 36-50 Hijaz city
bed('CITY', 'old_city', [(33, -60), (37, -30), (41, -26), (47, -27), (51, -31), (56, -60)], width=1, reverb=.15, room='valley', far=.25)
bed('CITY', 'market', [(34, -60), (38, -31), (42, -27), (45, -28), (50, -31), (54, -60)], width=1, reverb=.2, room='valley', far=.4)
bed('CITY', 'swifts', [(36, -60), (39, -36), (46, -35), (50, -40), (54, -60)], width=1, reverb=.2, room='valley', far=0)
bed('BUILD', 'carpenters', [(35, -60), (38, -33), (43, -31), (47, -38), (50, -60)], reverb=.3, room='valley', far=.6)
scatter('CITY', 'horse_cart', 37, 48, 4, -33, reverb=.35, room='valley', lp=5000); scatter('CITY', 'shutter_open', 39.5, 47, 9, -31, reverb=.35, room='valley'); scatter('CITY', 'livestock', 40, 48, 2, -39, room='valley', lp=2500)
scatter('BUILD', 'wood_joint', 36.5, 44, 8, -33, room='valley'); scatter('BUILD', 'stone_knock', 36, 43, 7, -34, room='valley')
hit('BIRDS', 'flap_near', 45.46, -27, .3, .2); hit('BIRDS', 'flap_far', 45.7, -30, -.2, .2); hit('MOTION', 'whoosh', 44.6, -31, -.3, .2); hit('MOTION', 'whoosh', 47.6, -31, .3, .2)
# ================================================================= 50-60 demolition, first Saudi gallery
hit('MOTION', 'riser', 48.4, -29, 0, .2); hit('LOW', 'rumble', 49.8, -24, 0, 0); hit('LOW', 'rumble', 54.2, -25, 0, 0)
bed('BUILD', 'site_near', [(48.5, -60), (50.5, -27), (54, -25), (58, -28), (60, -35), (62.5, -32), (65, -29), (68, -33), (71, -60)], width=1, reverb=.2, room='valley', far=.5)
bed('BUILD', 'site_far', [(49, -60), (52, -31), (60, -34), (66, -30), (71, -38), (75, -60)], width=1, reverb=.15, room='valley', far=.3)
for t0, db in ((50.4, -23), (51.4, -26), (52.5, -24), (53.6, -26), (55.0, -24), (56.2, -27)):
    hit('COLLAPSE', 'collapse_large', t0, db, rng.uniform(-.7, .7), .35, 'valley', 6000); hit('COLLAPSE', 'collapse_far', t0 + .2, db - 2, rng.uniform(-.7, .7), .35, 'valley')
scatter('COLLAPSE', 'bricks_fall', 50.4, 57, 10, -33, room='valley'); hit('COLLAPSE', 'dust_hiss', 51.6, -33, -.4, .2); hit('COLLAPSE', 'dust_hiss', 55.6, -33, .4, .2)
for t, db, p in ((50.7, -24, -.4), (52.2, -25, .5), (53.7, -25, 0), (55.2, -26, -.5), (56.6, -27, .3)): hit('BUILD', 'foundation', t, db, p, .35)
scatter('BUILD', 'hammer_hits', 51, 59, 7, -31, reverb=.35); scatter('BUILD', 'steel', 51, 58.5, 6, -31, reverb=.4, room='valley'); scatter('BUILD', 'crane', 51, 58, 3, -31, room='valley'); scatter('BUILD', 'truck', 50.6, 57, 3, -30, room='valley')
scatter('BUILD', 'marble_slab', 55.5, 61, 8, -29, reverb=.4, room='hall')
hit('BUILD', 'bronze_door', 57.9, -26, .25, .5, 'hall'); hit('BIRDS', 'flap_near', 58.71, -26, -.4, .3); hit('BIRDS', 'flap_single', 59.2, -31, .3, .3); hit('MOTION', 'whoosh', 59.4, -28, 0, .25)
bed('CITY', 'traffic_far', [(49, -60), (54, -36), (59, -36), (62, -36), (65, -30), (69, -27), (74, -27), (78, -28), (80, -36)], width=1, reverb=.1, room='valley', far=.1)
# ================================================================= 60-70 rising into the air, hills, towers, roads
hit('MOTION', 'riser', 61.4, -26, 0, .2); hit('MOTION', 'whoosh', 62.6, -23, -.3, .2); hit('MOTION', 'whoosh', 64.3, -24, .3, .2); hit('MOTION', 'whoosh', 66.2, -26, 0, .2)
for t, db in ((62.4, -22), (65.0, -25), (67.6, -27)): hit('LOW', 'rumble', t, db, 0, 0)
scatter('COLLAPSE', 'hill_rocks', 62.8, 68, 5, -28, reverb=.35, room='valley', lp=5000)
for t0, db in ((61.8, -27), (64.4, -26), (66.0, -28)): hit('COLLAPSE', 'collapse_large', t0, db, rng.uniform(-.7, .7), .4, 'valley', 4500)
scatter('BUILD', 'steel', 62.5, 69.5, 7, -33, reverb=.45, room='valley', lp=5000); scatter('BUILD', 'crane', 63, 70, 3, -33, room='valley', lp=5000); scatter('BUILD', 'truck', 63, 69, 3, -32, room='valley', lp=4500); scatter('BUILD', 'foundation', 62, 69, 6, -30, room='valley')
bed('CITY', 'traffic_near', [(61, -60), (64, -31), (67, -27), (70, -27.5), (74, -29.5), (78, -31), (80, -40)], width=1, reverb=.12, room='valley', far=.25)
bed('CITY', 'flyover', [(63, -60), (67, -30), (71, -28), (76, -30), (80, -40)], width=1, reverb=.1, room='valley', far=.4)
scatter('CITY', 'car_pass', 62.5, 79, 22, -29, spread=4, pan=1, reverb=.2, room='valley', lp=9000); scatter('CITY', 'bus_pass', 64, 77, 5, -32, pan=.9, room='valley', lp=5000); scatter('CITY', 'motorcycle', 63.5, 78, 5, -34, pan=1, room='valley', lp=6000)
scatter('CITY', 'horns_far', 64, 78, 7, -32, pan=.9, reverb=.6, room='valley', lp=4500)
# ================================================================= 70-80 city at dusk
bed('CITY', 'city_hum', [(56, -60), (62, -33), (66, -28), (71, -26), (77, -26), (78.6, -27.5), (80, -38)], width=1, reverb=0, far=0)
bed('CITY', 'city_dusk', [(62, -60), (67, -29), (71, -25), (76, -25), (78.6, -26.5), (80, -36)], width=1, reverb=.1, room='valley', far=0)
bed('CITY', 'rooftop_units', [(65, -60), (70, -37), (78, -37), (80, -60)], reverb=.1, room='valley', far=.2)
bed('CITY', 'swifts', [(69, -60), (72, -38), (77, -38), (80, -50)], width=1, reverb=.3, room='valley', far=0)
hit('MOTION', 'whoosh', 69.4, -29, 0, .2); hit('LOW', 'rumble', 70.4, -26, 0, 0); hit('LOW', 'boom', 70.0, -24, 0, .3, 'valley')
hit('BIRDS', 'flap_far', 77.0, -31, .6, .2); hit('BIRDS', 'flap_far', 78.2, -34, .3, .2)

# ================================================================= 80-85 closing orbit
# The sound up to 78 s stays the same; the final fade (curve points >= 78 and MASTER) moves back 5 s, and the evening city stays alive.
DURATION = 2041 / 24; ORBIT = 5.0
BEDS[:] = [(b, i, [(t + ORBIT if t >= 78 else t, v) for t, v in k], *rest) for b, i, k, *rest in BEDS]
MASTER = [(0, 0), (75.5 + ORBIT, 0), (78.5 + ORBIT, -3.5), (80.1 + ORBIT, -9)]; CAMERA.append((85, 1620))
hit('MOTION', 'whoosh', 80.5, -28, .35, .2); hit('MOTION', 'whoosh', 82.1, -30, -.35, .2); hit('LOW', 'rumble', 81.2, -28, 0, 0)
scatter('CITY', 'car_pass', 79, 84.2, 8, -30, spread=4, pan=1, reverb=.2, room='valley', lp=8000); scatter('CITY', 'motorcycle', 79.5, 83.5, 2, -35, pan=1, room='valley', lp=5500)
scatter('CITY', 'horns_far', 79, 83.5, 2, -33, pan=.9, reverb=.6, room='valley', lp=4200); hit('CITY', 'bus_pass', 81.3, -33, -.4, .25, 'valley', 4500)

# ================================================================= random seeds of the published mix
# Fixed numbers, so that renaming a bus or a sound does not change the film. A new sound gets its seed from its name (mix.py).
BED_SEED = {('LOW', 'low_drone', 0): 79077991, ('AMBIENCE', 'dawn_wind', 0): 3430063918, ('AMBIENCE', 'open_wind', 16): 46893663,
            ('CROWD', 'crowd_medium', 0): 60526488, ('CROWD', 'crowd_large', 17): 2001430037, ('CROWD', 'crowd_far', 16): 895826571,
            ('CROWD', 'crowd_hall', 54): 1650490552, ('CROWD', 'crowd_robes', 0): 4060609459, ('DHIKR', 'dhikr_near', 0.0): 3164157104,
            ('DHIKR', 'dhikr_large', 0.0): 2954420765, ('DHIKR', 'murmur_passing', 0.0): 1741037619, ('DHIKR', 'murmur_person', 0.0): 1581452214,
            ('STEPS', 'steps_sand', 0): 4000239961, ('STEPS', 'steps_crowd', 1): 3275946570, ('STEPS', 'steps_marble', 53): 2703703161,
            ('AMBIENCE', 'morning_birds', 0): 629318919, ('AMBIENCE', 'morning_village', 0): 2106564945, ('BUILD', 'carpenters', 9.4): 627987150,
            ('BUILD', 'masons', 18.5): 917221192, ('AMBIENCE', 'portico_room', 28): 3699758061, ('RISE', 'houses_rise', 16.0): 2767615729,
            ('CITY', 'old_city', 33): 2433271051, ('CITY', 'market', 34): 2874444405, ('CITY', 'swifts', 36): 4041178395,
            ('BUILD', 'carpenters', 35): 2120236998, ('BUILD', 'site_near', 48.5): 2856935768, ('BUILD', 'site_far', 49): 4220259602,
            ('CITY', 'traffic_far', 49): 3416205789, ('CITY', 'traffic_near', 61): 3494061176, ('CITY', 'flyover', 63): 99772367,
            ('CITY', 'city_hum', 56): 1571174437, ('CITY', 'city_dusk', 62): 92222011, ('CITY', 'rooftop_units', 65): 245860646,
            ('CITY', 'swifts', 69): 488084687}
FIRST_TAKE = dict(livestock=0, robe_rustle=2, coo=5, flap_near=4, flap_single=5, rope=4, cloth_hiss=2, cloth_billow=4, whoosh=1, rumble=0, boom=1,
                  collapse_far=3, collapse_large=2, bricks_fall=2, wood_crack=1, dust_hiss=3, wood_joint=5, stone_knock=0, stone_slide=2, cloth_pull=3,
                  cloth_heavy=2, gravel=3, zamzam_water=1, vault=5, metal_clink=6, house_rise=3, house_land=3, wood_stack=6, tower_rise=1, horse_cart=4,
                  shutter_open=2, flap_far=6, riser=4, foundation=5, hammer_hits=5, steel=6, crane=6, truck=2, marble_slab=3, bronze_door=3, hill_rocks=3,
                  car_pass=6, bus_pass=3, motorcycle=1, horns_far=1)      # take of the first hit; the following hits go on from there
