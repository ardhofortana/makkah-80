# How the film was made

"Makkah" is an 85-second 3D film (80 seconds plus a 5-second closing orbit) about how the space around the Ka'bah changed, from about 630 CE to modern Makkah at dusk. It was built entirely from code in Blender, rendered with Cycles on a rented GPU, and finished between 20 and 23 December 2026. This document describes how the production was organised, what each stage produced, and what was measured. The facts behind the images (sizes, dates, sources, certainty) are in [BRIEF.md](BRIEF.md).

The script was the project's own historical atlas: eight acts, the timing of the cloths, crowd numbers, pigeon flocks, notes on sound and rules for depiction. The film rebuilds an earlier 80-second version from the ground up. It follows the method of [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) and uses [physika](https://github.com/voyager-so/physika) for collapsing houses, fragments and dust.

## Format

| | |
|---|---|
| Picture | 3840 × 2160 (16:9), 24 fps, 2,041 frames, 80 or 128 samples per frame, denoised. No vertical version |
| Sound | Foley only, 48 kHz stereo. No music, narration or dialogue |
| Text | None in the picture |
| Render | Blender Cycles with OptiX on two RTX 4090 servers (24 GB each), rented by the hour |
| Assets | Everything is modelled by code. Terrain comes from elevation data, the modern city from OpenStreetMap. No downloaded models |

## Eight acts

| Second | Era | Title | What is seen |
|---|---|---|---|
| 0–10 | About 630 CE to the time of Umar | An open forecourt with no fence | Starts close, between the steps of pilgrims. Lanes between low houses. White cloth comes down over the striped cloth at 7–9 s. Houses at the edge give way; Umar's low wall just before 10 s |
| 10–20 | Uthman, late 7th century | First shade, two doors | Portico on wooden columns. At about 13 s the white cloth lifts: masonry, threshold, the Hijr side. Red cloth comes down at 14.7–16.5 s. Two doors on opposite sides, never seen together |
| 20–30 | Umayyad, Abbasid | More room at the edges | Rows of stone arches connect. Black cloth comes down at 27.3–29.2 s, red still visible for a moment behind the hem |
| 30–40 | Ottoman, late 16th to 17th century | Domes in rows above the portico | Small domes repeat along the portico, minarets, deep shade under the arches. No flood scene |
| 40–50 | Hijaz, based on photographs from the 1880s | The city closes in on the portico | Dense multi-storey houses with rawashin, narrow lanes, open rock on the hills |
| 50–60 | First Saudi expansion, from 1955 | From one level to many | Low old arches meet the new structure. Floors and shade as two layers, the east side follows the Mas'a |
| 60–70 | 1988 to the early 21st century | The mosque spreads, the valley opens | West wing, plaza, hotels, roads that disappear and reappear at the foot of the hills. The northern expansion and the Clock Tower become readable |
| 70–80 | Modern Makkah at dusk | Last light above the valley | The Clock Tower left of the centre, the Ka'bah a dark mark inside the light of the mosque, orange holding at upper right, the last pigeons, the tawaf still flowing |
| 80–85 | The same | Closing orbit | The camera turns 15° to the left around the final aim point |

The crowd grows from 387 to 32,000 figures. Seven flocks of pigeons, 67 birds in total (6, 8, 6, 11, 9, 12, 15). The kiswah: striped → white (7–9 s) → lifted (~13 s) → red (14.7–16.5 s) → black (27.3–29.2 s).

## Techniques

| Source | Technique | Used for |
|---|---|---|
| cinematic-city | Order of decisions: camera → layout → sun → build → review → motion draft → render | The whole workflow |
| | One Python module per zone; every part has its own random number (`rnd`); instancing; real bevels; fixed seeds | Houses, porticoes, domes, galleries, hotels |
| | Materials from numbers, dirt running downwards, colours calibrated to references | Hijazi stone, plaster, rawashin wood, marble, granite, cloth |
| | Crowd from tables of positions; the pose follows the distance walked, so feet do not slide. Birds: 8 flapping poses + 1 glide | Tawaf, pilgrims, pigeons |
| | Haze from a sun shadow map, grade in numpy | Morning dust, haze in the valley, dusk |
| | Matchmove: fitting a virtual camera to a photograph | The final composition, from a dusk photograph (`tools/matchmove_senja.py`) |
| | Review of 1:1 crops by a separate reviewer, flicker tests, renders that can be stopped and continued | Quality and safe long renders |
| physika | Fracture, fragments, smoke (dust as OpenVDB); the structure stands still until it is released; baked on the CPU without a screen | 23 houses that collapse with dust at 8–11 s |

## How the scene is built

**One camera move, one scene.** A single continuous camera path runs through the whole film (`source/lib/camera.py`). The plan was to split the scene into eight files that overlap by one second. This was not needed: the whole film fits into one scene, assembled by `source/build_animatic.py`. The build is deterministic, so the same code always gives the same buildings.

**Era engine.** Every object stores when it enters and when it leaves. The transition is played by keyframes: growing or rising from the ground, sinking, or appearing at once (`source/lib/era.py`). The houses that collapse at 8–11 s are handed over to physika.

**Detail follows distance** (4K, 35 mm lens):

| Distance | 1 pixel ≈ | When |
|---|---|---|
| 3 m (pilgrims' feet) | 1 mm | 0–1 s: hem, weave, gravel |
| 20 m (wall of the Ka'bah) | 5 mm | 13 s and 28 s: masonry, door threshold, folds of cloth |
| 150 m (from the air) | 4 cm | Acts 3–6: domes, lattices, parapets |
| 1.5 km (dusk) | 40 cm | Act 8: terrain, city blocks, lights |

**Real sun.** The sun's position is calculated from the coordinates of Makkah for 20 December, moving from sunrise in act 1 to dusk in act 8. The start was moved from 08:15 to 06:58 during stage 4, so that the first direct sunlight reaches the Ka'bah as the white cloth comes down. The shadow map for the haze is made every 6 frames and blended in between; at dusk the light of the city also enters the haze. See [LOOK.md](LOOK.md).

**Terrain and modern city from data.** Elevation from Terrain Tiles; roads, tunnels and building footprints from OpenStreetMap (ODbL attribution). The Masjid al-Haram, the Mas'a and Abraj Al Bait are modelled separately with the most detail.

**A measured final composition.** The camera of a dusk photograph (reference image, not included) was calculated against the 3D model, with the 601 m Clock Tower as the ruler. The date was chosen so that the sunset agrees with the photograph.

**Cloth.** physika does not support cloth. The falling white cloth is a Blender cloth simulation; the red and black cloths and the lifting of the white cloth use small cloth solvers written in numpy (`source/detail/kiswah.py`).

**Collapse and dust.** The 23 houses that make way for Umar's expansion collapse slowly with dust, in the middle distance (`source/detail/physika_fx.py`). Houses demolished later sink into the ground, with dust from the same physika recordings placed at the actual demolition sites, 19.5–71 s (`source/detail/city_dust.py`). The Ka'bah and other sacred elements are never broken or shown as damaged. The changes of plan in 683 and 692 are shown as courses of stone that slide.

**Crowd.** Tawaf is anticlockwise, starts level with the Black Stone, and always stays outside the Hijr. Speed and density vary; new pilgrims arrive through lanes, gates and gallery entrances. Clothing follows the era; heads are always plain.

**Pigeons.** Blue-grey with a thin green-purple sheen on the neck, without beak detail. Their paths are planned so that no flock covers the Ka'bah, the clock face or a minaret top for long.

**Sound.** Foley per act from the atlas's notes: soles on compacted ground, cloth hissing and falling, wood, shifting stone, metal, foundations, distant traffic, wind, wingbeats. Sync points come from the scene data: cloth times, collapses, pigeon paths, the distance to the crowd. The effects were made with ElevenLabs and mixed with numpy, scipy and ffmpeg (`audio/mix.py`).

**Closing orbit, 80–85 s.** Added after the final render had started. The camera orbits 15° to the left around the final aim point with a soft start and stop, the dusk slows down so that the sky stays warm, and the flock flies away to the southwest. The 80-second scene was not rebuilt: `source/extend_ending.py` extends its keyframes and fills in the side of the city that comes into view, so the frames that were already rendered join exactly.

## Stages and results

| # | Stage | Result |
|---|---|---|
| 0 | Test of the render server | Server ready, benchmark measured, 6 of 6 tests passed |
| 1 | Research: sizes per era, certainty grades, materials, division into modules | [BRIEF.md](BRIEF.md) and the notes in [research/](research/README.md) |
| 2 | Grey-box animatic of 80 s: terrain, masses per era, camera, sun | 960 px video, four versions. Version 4 fixed the camera, the final composition and the east–west plan of the Ottoman mosque with 19 gates ([ANIMATIC.md](ANIMATIC.md)) |
| 3 | Light and look per act, still in grey-box | 8 stills ([LOOK.md](LOOK.md)) |
| 4 | Full test: act 1 in final quality, a dusk still at 78.5 s in 4K, preview of the whole film | First 4K frames from the GPU; memory, time and cost measured (below) |
| 5 | Detail for all modules, in three waves | 14 detail modules in `source/detail/` |
| 6 | Transitions: era engine, cloth simulation, physika with dust | Cloths, collapse at 8–11 s, demolition dust at 19–71 s |
| 7 | Assembly and review of 4K crops against a checklist from the atlas | List of defects, fixed |
| 8 | Motion draft of 80 s at 1280 px | Draft video |
| 9 | Final 4K render, graded while rendering | 2,041 frames of 3840 × 2160 on two rented RTX 4090s; all joins between segments checked |
| 10 | Foley and mix, joined with the picture | Master video (`pipeline/final_cut.sh`) |
| 11 | 30-second making-of: research → sketch → grey-box → detail → light → simulation → grade → final | 4K, English titles, sound effects only ([making_of/](../making_of/README.md)) |

Stills from the stages are in [gallery/](../gallery/README.md).

**Module waves**, as planned (the crowd was moved forward to wave 1):
1. Materials; terrain and rock; the Ka'bah per era (Quraysh plan, Ibn al-Zubayr with two doors, al-Hajjaj; mizab, Hijr, Maqam); kiswah.
2. 7th-century settlement; Umar's wall; Uthman's wooden portico; Umayyad and Abbasid arcades; Ottoman domed portico and minarets; Hijazi houses of 1880 with rawashin.
3. Saudi expansion of 1955–1970s; west wing of 1988 and plaza; northern expansion and mataf; Abraj Al Bait; modern city with roads, tunnels and lights.
4. Life and effects: crowd per era, pigeons, light traffic in acts 7–8, physika collapse and dust.

The modules were written by AI agents working in parallel. Each module had one builder, and was then checked at 1:1 pixels by a separate reviewer. Every builder followed the same rules: one owner per file, shared plan and timetable from `source/lib/`, a fixed seed, and the content rules of the brief.

## Content rules

- Human figures and birds have no eyes, nose, mouth or beak. Heads are built by one plain function.
- The Prophet Muhammad is not depicted, and no figure is singled out in the 630 act.
- No readable writing. The kiswah belt, the doors and the clock carry abstract ornament.
- Tawaf is anticlockwise and outside the Hijr. Sa'i is straight, back and forth.
- The Ka'bah never enters the physika simulation.
- No narration, dialogue, music, or text in the picture.

How each rule is checked is in [BRIEF.md, section 13](BRIEF.md#13-content-rules).

## Measured times and costs

All on one rented RTX 4090 at $0.39 per hour (December 2026).

| What | Measured |
|---|---|
| Server setup and tests | 13 minutes |
| Benchmark, light starter scene | 10.8 s/frame at 3840 × 1608, 64 samples |
| Act 1 in 4K, first render | Beauty pass 21 s/frame, peak GPU memory 3.4 GB of 24 GB, compositing on the CPU at the same time, ±$0.9 for the act |
| Act 1 in 4K, second render with dust | 241 frames, 39 s/frame, peak GPU memory 5.1 GB, ±$1.6 |
| Preview of the whole film at 1280 px | 1,921 frames, 5.5 s/frame, peak GPU memory 4.6 GB |
| Sun shadow maps for that preview, one per frame | 3.7 hours, which is why they are now made every 6 frames |
| **Final film in 4K** | 2,041 frames in 13.6 GPU hours, about 24 s per finished frame, peak GPU memory 8.7 GB, ±$5.3 |

Before the build, a 4K frame of the Makkah scene was expected to take 45–120 s. Act 1 stayed below that. In the final render, path tracing took 33–53 s per frame, but two render processes shared each card and compositing ran on the CPU at the same time, so a finished frame came out about every 24 s.

## What went wrong, and what was learned

- **Bright line on hill ridges in 4K.** Visible only at full size; fixed in compositing.
- **Missing collapse.** The dust bake for the final quality went over physika's limit of 512 MiB of dust per frame, and the collapse silently did not appear. The bake now fits, and a failed bake stops the build (`PHYSIKA_FX_STRICT=1`).
- **People growing out of the ground.** In the first act 1 render, new figures rose from the floor. Figures now keep their full size, fade in and out, and only appear outside the near view.
- **Memory was not the problem.** The dusk act, with the whole city, 32,000 figures and all lights, might have needed more than 24 GB. In the end the whole film stayed under 9 GB.
- **Dust in 4K takes time.** The act 1 render with dust took 39 s per frame, the earlier one 21 s. Dust is limited to the middle distance and to demolition sites.
- **The modern mosque is very complex.** Detail was given according to how long and from how far something is seen; acts 7–8 are mostly from the air.
- **The early eras are reconstructions.** The certainty grades of the brief say how much is known.

## Structure of the repo

```
source/      Blender code: lib/ (shared), data/ (downloads), greybox/ (animatic), detail/ (final quality)
pipeline/    animatic, look test, haze and grade (look/), final cut
audio/       list of effects, arrangement, mix
tools/       sun position, matchmove, contact sheet
server/      setup and scripts for the GPU server
making_of/   the 30-second making-of film
docs/        this document, the brief, animatic, look, research
refs/        reference images that may be shared, timeline numbers as JSON
gallery/     stills from each stage
```

Rendered frames, simulation caches and generated sounds are not in the repo.
