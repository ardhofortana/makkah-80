"""Sound library for ElevenLabs: id -> (prompt, duration in s, number of takes, continuous). arrangement.py places the sounds.
Rules (docs/BRIEF.md 12): no music, narration, dialogue or recognisable speech. Crowds are only a blended murmur;
mix.py stacks 6-12 layers and blurs them (blur), so no word can be made out.
Avoid the words 'quiet', 'faint', 'very soft' in a prompt: the result is almost silent. Loudness is set in arrangement.py.
"""
_ = ' Clear detailed recording, good level, natural and realistic. No music, no voices, no speech.'
_r = ' Clear detailed recording, good level, natural. No music, no singing, no chanting, no recognisable words.'
_z = ' Natural recording at good level. No music, no melody, words blurred and unintelligible.'
_c = ' Close up foley, clean, no background, no music, no voices.'
EFFECTS = {}
def L(id, text, dur, n, tail=_): EFFECTS[id] = (text + tail, dur, n, True)       # continuous
def S(id, text, dur, n, tail=_c): EFFECTS[id] = (text + tail, dur, n, False)     # one-shot

# ---- nature and old city ambience
L('dawn_wind', 'Steady dry breeze blowing over sand and stone in an open desert valley at dawn.', 22, 2)
L('open_wind', 'Strong steady wind on a mountain top, constant wide airy whoosh without pauses.', 22, 3)
L('morning_birds', 'Many sparrows and small desert birds chirping together at sunrise in the open air, lively, constant.', 20, 2)
L('swifts', 'Flock of swifts circling and calling high above old city rooftops.', 14, 2)
L('morning_village', 'Busy ancient desert village at work in the morning: pottery and baskets being moved, grinding stone, wooden doors, sweeping, goats, continuous activity.', 18, 2)
S('livestock', 'A few goats bleating and a camel grunting in an old desert village, some distance away.', 6, 3, _)
L('market', 'Old market street: wooden cart wheels on dirt, donkey hooves, baskets and copper pots clattering, blurred indistinct crowd bustle.', 22, 3, _r)
L('old_city', 'Rooftop ambience of a dense nineteenth century stone city: distant hooves, carts, hammering, wooden shutters, birds, blurred human bustle.', 22, 3, _r)
S('horse_cart', 'Horse and wooden cart passing on a packed dirt street.', 6, 3, _)
L('portico_room', 'Inside a large stone colonnade full of people walking, airy reverberant shuffle and hush, constant.', 16, 2, _r)
S('zamzam_water', 'Water poured from a leather bucket into a stone basin, rope and pulley creak.', 5, 3)
# ---- pilgrims in dhikr: a faint shared murmur; mix.py blurs it again so that no word can be made out
# (the prompt 'under their breath' gives soft whispering; 'thousands' gives a hiss without human voices: measure with check_effects.py)
L('dhikr_near', 'Large congregation of men and women murmuring prayers together in low voices in a big stone courtyard, many overlapping human voices, soft rhythmic mumbling.', 22, 4, _z)
L('dhikr_large', 'Pilgrims in a huge crowd reciting softly, wave of many low male voices rising and falling together every few seconds, wide outdoor plaza.', 26, 2, _z)
L('murmur_person', 'Small group of people close by, each whispering and murmuring a prayer to himself at a different pace, breathy, overlapping, constant.', 20, 1, _z)
L('murmur_passing', 'Hundreds of pilgrims walking slowly past, all murmuring prayers under their breath, low overlapping voices of men and women, gentle rhythmic collective murmur, constant.', 22, 3, _z)
# ---- pilgrims
L('crowd_large', 'Enormous crowd of thousands murmuring together in an open plaza, dense blurred indistinct hum of people, constant, no single voice stands out.', 28, 4, _r)
L('crowd_medium', 'Crowd of a few hundred people in an open stone courtyard, blurred indistinct murmur and movement, constant.', 22, 3, _r)
L('crowd_far', 'Huge crowd heard from far above, wide airy roar of people like distant surf, constant.', 22, 3, _r)
L('crowd_hall', 'Thousands of people inside a vast marble hall, blurred reverberant murmur with long natural echo, constant.', 22, 3, _r)
L('crowd_robes', 'Continuous rustle of cotton robes from a dense moving crowd, constant cloth movement.', 16, 2)
L('steps_sand', 'Group of people walking barefoot on hard packed sandy ground, many overlapping footsteps, constant, no pauses.', 14, 3)
L('steps_crowd', 'Hundreds of bare feet shuffling on stone, constant uninterrupted mass of footsteps.', 20, 3)
L('steps_marble', 'Dense crowd walking barefoot on polished marble in a huge hall, constant uninterrupted shuffle, no pauses.', 20, 3)
S('robe_rustle', 'Long cotton robe rustling as one person walks past.', 4, 6)
# ---- pigeons
S('coo', 'Two pigeons cooing, low and warm.', 5, 4)
S('flap_near', 'Small flock of pigeons taking off close by, uneven wing flaps, then flying away.', 4, 6)
S('flap_far', 'Flock of pigeons passing overhead, light wing flutter.', 5, 4)
S('flap_single', 'A single pigeon taking off, quick wing flaps.', 2, 5)
# ---- cloth
S('cloth_hiss', 'Large cotton sheet sliding down a wall, long smooth hiss, settling at the end.', 4, 3)
S('cloth_pull', 'Large cotton cloth being pulled upwards along rough stone, dragging friction, rope creak.', 4, 3)
S('cloth_heavy', 'Very heavy woven cloth unrolling and dropping, deep folds, air caught underneath, hem landing.', 5, 5)
S('cloth_billow', 'Huge heavy fabric billowing and flapping slowly in the wind.', 5, 4)
S('rope', 'Thick rope creaking under load, running over a wooden pulley.', 4, 3)
# ---- craftsmen and materials
L('masons', 'Many masons working at once, chisels and hammers tapping stone at different distances, busy continuous building site, no machines.', 20, 3)
L('carpenters', 'Carpenters hammering pegs and sawing wood by hand, several workers at different distances, busy and continuous, no machines.', 18, 3)
S('stone_slide', 'Heavy stone block sliding on stone and settling into place.', 3, 5)
S('stone_knock', 'A heavy stone block set down on stone, single dull knock with small grit.', 1.5, 10)
S('gravel', 'Small stones and grit trickling down, then a heavy beam lands.', 4, 4)
S('wood_joint', 'Wooden beam joining another wooden beam, dull knock and a short creak.', 2, 8)
S('shutter_open', 'Old wooden lattice shutter opening with a dry creak.', 2, 5)
S('metal_clink', 'Small metal finial being fixed on a pole, one short bright clink.', 1.5, 5)
S('vault', 'Massive stone vault settling into place, deep stone rumble and a hollow thump.', 4, 4)
S('marble_slab', 'Large marble slab laid down on mortar, heavy smooth stone contact.', 2, 6)
# ---- buildings going up (time-lapse): stone grinding upwards, blocks stacking quickly, then landing
S('house_rise', 'A stone house rapidly assembling itself out of the ground: heavy stone grinding upwards, blocks stacking quickly one on another, ending with a solid thump.', 3.5, 8, _)
L('houses_rise', 'Dozens of stone buildings rising from the ground at once: continuous heavy grinding of stone, masonry blocks stacking and knocking, wooden beams, deep rumble, dense and constant.', 20, 3, _)
S('house_land', 'A heavy stone building settles onto the ground, one deep solid thud with grit and dust.', 2, 6)
S('wood_stack', 'Wooden beams and lattice shutters snapping into place one after another quickly, dry wooden clatter.', 2.5, 5)
S('tower_rise', 'A tall stone tower pushing upwards out of the ground, long rising heavy stone grind, ending with a deep firm thump.', 4, 3, _)
# ---- collapse
S('collapse_far', 'Mud brick house crumbling slowly, low rumble, bricks tumbling, not explosive.', 6, 5)
S('collapse_large', 'Large old stone and brick buildings demolished, long heavy rumble, masonry and rubble falling, dust settling.', 8, 5)
S('bricks_fall', 'A handful of bricks tumbling and breaking on the ground.', 3, 5)
S('wood_crack', 'Old wooden roof beam cracking and snapping.', 3, 4)
S('dust_hiss', 'Dry sand pouring steadily onto the ground with small pebbles, long constant hiss.', 8, 3)
S('hill_rocks', 'Rocky hillside being broken up, big boulders cracking and rolling down, heavy.', 8, 3, _)
# ---- modern construction
L('site_near', 'Busy modern construction site: excavator engine, truck reversing, steel beams clanking, crane motor, continuous.', 22, 3)
L('site_far', 'Large construction site heard from a hill, low machinery and knocks, continuous.', 20, 2)
S('crane', 'Tower crane motor turning, steel cable tension, load swinging.', 7, 3, _)
S('truck', 'Heavy dump truck driving past and unloading gravel.', 8, 3, _)
S('steel', 'Steel beam dropped on a stack of steel, heavy metallic clang with echo.', 3, 5)
S('foundation', 'Heavy concrete foundation block settling into the ground, low thud.', 3, 5)
S('hammer_hits', 'Two dull metallic hammer hits on concrete at a construction site.', 2, 4)
S('bronze_door', 'Large heavy bronze door closing slowly, low boom in a wide hall.', 5, 2)
# ---- modern city
L('traffic_near', 'Busy city avenue at rush hour, many cars and buses passing continuously left and right, engines and tyres, dense.', 26, 3)
L('traffic_far', 'Continuous traffic on a multi lane road in a valley, steady rumble and tyre wash, no sirens.', 22, 3)
L('flyover', 'Elevated highway with fast cars, constant tyre roar passing left and right.', 20, 2)
L('city_dusk', 'Huge modern city at dusk heard from a hilltop, wide layered hum of traffic, distant engines and activity.', 26, 3)
L('city_hum', 'Deep low rumble of a huge modern city, heavy continuous bass hum of traffic, ventilation and generators.', 26, 3)
L('rooftop_units', 'Rooftop air conditioning units of large hotels, steady mechanical hum.', 16, 1)
S('car_pass', 'Single car driving past at medium speed on a city road, engine and tyre noise approaching and fading.', 5, 8, _)
S('bus_pass', 'City bus driving past, deep diesel engine, air brakes.', 6, 3, _)
S('motorcycle', 'Small motorcycle passing by on a city street.', 5, 3, _)
S('horns_far', 'A few short car horns far away across a large city, echoing between tall buildings.', 8, 4, _)
# ---- low end and camera moves
L('low_drone', 'Dark deep sub bass rumble, massive empty space, slow breathing low drone without melody.', 26, 3)
S('rumble', 'Deep low rumble swelling up slowly then fading, the ground trembling, heavy sub bass.', 8, 5, _)
S('boom', 'Single deep soft cinematic boom, heavy sub bass impact with long tail.', 4, 4, _)
S('whoosh', 'Large airy whoosh sweeping past slowly, wide and deep, wind-like.', 5, 6, _)
S('riser', 'Airy low wind swell rising slowly in intensity, no melody.', 6, 3, _)

# ---- 30-second making-of film (making_of/sound.py)
L('pencil_strokes', 'Graphite pencil sketching fast on textured drawing paper, many short confident strokes, scratchy paper grain, continuous.', 6, 2, _c)
L('pencil_hatching', 'Rapid back and forth pencil hatching and shading on rough paper, continuous rhythm.', 5, 2, _c)
S('paper_drop', 'One printed photograph sliding and landing on a wooden desk, light paper slap.', 1, 6)
L('map_lines', 'Fine pen plotter drawing thin lines quickly, delicate mechanical ticking and light servo movement, continuous.', 6, 2, _c)
S('soft_whoosh', 'Smooth airy cinematic whoosh passing by, clean soft wind sweep, one single pass.', 2, 5)
S('glass_mesh', 'Delicate glassy crackle spreading outward, tiny crystal ticks like thin wires snapping into place, no melody.', 3, 3)
S('blocks_set', 'Several smooth wooden building blocks set down one after another on a table, clean solid knocks.', 3, 3)
S('soft_boom', 'One deep soft low boom with a short warm tail.', 3, 2)
