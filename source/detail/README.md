# Detail modules (final quality)

Final-quality versions of the grey-box modules in `source/greybox/`. Each is a file `source/detail/<name>.py` with the same
interface:

```python
NAME = '<name>'                 # collection name, same as the file name
def build(scene): ...
```

`source/build_animatic.py` takes the modules named in `--detail` from `source/detail/` (when the file exists) and all others
from `source/greybox/`. `--mats final` makes `lib.mats.M(name)` return the materials of `materials.py`, and `--render final`
selects the final render preset (`lib/render.py`). The order of `--modules` is the build order.

## Modules

| Module (helper files) | What it builds |
|---|---|
| `terrain_detail` (`terrain_hills`) | All ground outside the courtyard: near ground with gravel and stones, hills, boulders, valley floor, rubble, Saudi floor and terraces. Detail only; name it before the other modules |
| `kaaba` | Ka'bah in all its states (Quraysh, Ibn al-Zubayr, al-Hajjaj to today), doors, roof, mizab, Hijr, Maqam, 0-80 s |
| `kiswah` | All Ka'bah cloth: striped, white, red, black, gold belt, door curtain |
| `early` (`early_parts`) | Houses from the 7th century, Umar's wall, Uthman's timber portico, Ibn al-Zubayr's enclosure, al-Walid's portico, 0-26 s |
| `physika_fx` (`physika_fx_core`, `physika_fx_bake`, `physika_dust`) | Slow, dusty collapse of the houses at the edge of the Umar wave, 8.0-8.4 s. Detail only; name it after `early` |
| `arcades` (`arcades_parts`) | Abbasid mosque with the Ziyadah and Bab Ibrahim annexes, domed Ottoman rebuilding, gates, minarets, 22-67 s |
| `courtyard` (`courtyard_parts`) | Courtyard floors (gravel, marble mataf, paths, modern marble), Zamzam and maqam buildings, minbar, stairs, lamp posts |
| `hijaz` (`hijaz_parts`) | Traditional Hijazi town up to about 1880, with rawashin, 0-66 s |
| `saudi` (`saudi_parts`) | Saudi expansions: Mas'a, first gallery, King Fahd wing, porticoes, gates, 13 minarets, plazas, night lights, 50-80 s |
| `abraj` (`abraj_parts`) | Abraj Al Bait and the Clock Tower, 65-80 s |
| `city` (`city_parts`) | Modern city: buildings, roads, street lamps, traffic |
| `city_dust` | Demolition and construction dust, 19.5-71 s. Detail only; name it after `saudi` and `city` |
| `crowd` (`figures`, `figures_cloth`) | Pilgrims: posed figures with simulated clothing on top of the grey-box crowd solver |
| `pigeons` | Rock pigeons, with the schedule and flight of the grey-box |
| `materials` | Procedural materials by palette name |

The docstring of each file gives its sources, measurements and schedule.

## Shared rules

The conventions in [`../greybox/README.md`](../greybox/README.md) apply here too (coordinates, `era.span`, the shared plan,
determinism, section 13 of `docs/BRIEF.md`).

### Timing, plan and massing

- A detail module replaces its grey-box module for the whole film, so no part may go missing. Parts that need no detail may
  use the grey-box builders.
- Schedules, plans and counts are imported from `greybox.<name>` and `lib.plan`, not copied. The silhouette seen by the camera
  stays that of the approved animatic; only detail is added.
- Floor ownership: `courtyard` owns all floors inside `plan.COURT` from 22 s, including the change to marble around 55 s and
  the modern mataf floor up to the edge of the `saudi` mataf opening. `terrain_detail` owns the ground outside that,
  `saudi` its own buildings and the OSM plazas. The crowd's feet stay at z 0.

### Materials

- Palette materials come from `M(name)` (list in `lib/mats.py`, final versions in `materials.py`). Materials of one module
  are local and prefixed `<name>_`.
- Textures are procedural (noise, voronoi, wave, bump). Image files are used only when really needed (at most 2K, in
  `assets/`, with source and licence).

### Level of detail

Detail follows the closest distance of the film camera (`camera.at(t)` in `lib/camera.py`):

- near (< 30 m): full geometry, rounded or chiselled edges, real irregularity;
- middle (30-150 m): correct shapes and shadows, detail through materials and bump;
- far (> 150 m): simple masses, silhouette and colour are enough.

Anything smaller than 2 pixels at 4K is left to the material or bump. Modules with their own finer limits describe them in
their docstrings.

### Performance budget

- Everything repeated (gravel, stones, jars, figures, pigeons, columns, arches, domes, lamps, rawashin, roof beams, blocks) is
  instanced (Geometry Nodes *Instance on Points* or collection instances), not copied as meshes.
- The whole film stays under 12 GB of GPU memory at 4K. Each module builds in under 3 minutes.
- Nothing depends on frame handlers or external files at render time: animation is done with keyframes, shape keys or Geometry
  Nodes, because the film is rendered on another machine from the .blend (plus the dust VDB sequences in the bake cache).

### Content

- Figures and birds have no eyes, nose, mouth or beak.
- No single figure is singled out, especially at 0-10 s (no lone figure at the centre of attention or with special light).
- The Ka'bah, Hijr and Maqam never take part in physics or fracturing.
- Tawaf goes counter-clockwise seen from above and passes outside the Hijr.
- There is no text, and no readable sacred text anywhere: no letters, numerals or shapes that read as writing. Inscriptions
  on the real buildings are replaced by geometric ornament.

## Bake caches

Simulations are stored under `cache/bake/` and reused by later builds as long as their inputs are the same; the inputs are
hashed into the file or folder name. A build without a cache still works: it bakes again.

| Folder | Content | Approximate bake time |
|---|---|---|
| `cache/bake/kiswah/` | cloth simulations (npz + json) | 8 minutes |
| `cache/bake/crowd/` | clothing simulations per recipe and the figure library | 30 minutes |
| `cache/bake/physika_fx/` | house collapses: pieces, motion, dust (`PHYSIKA_FX_QUALITY=draft` by default, or `final`) | 55 minutes (final) |
| `cache/bake/debu_kota/` | city dust VDB sequences, built from the `physika_fx` dust records | about 2 minutes on 4 CPUs |

- `PHYSIKA_FX_BAKE=0` forbids baking when a cache is missing, `PHYSIKA_FX_STRICT=1` turns errors into failures, and
  `DEBU_KOTA=0` skips the city dust. The docstring of `physika_fx.py` lists the other switches.
- `city_dust` reads its events from the assembled scene, so changing the schedule, plan or camera changes its hash.
  `server/prepare.sh` downloads prepared bakes by name; update the names there when a hash changes.

## Rendering a test still

Build a small scene (your module plus what it needs), then run it through the whole look chain (passes, OIDN, haze, grade)
with `pipeline/look_test.sh`:

```bash
blender -b --python source/build_animatic.py -- --modules terrain_detail,kaaba,kiswah \
    --detail terrain_detail,kaaba,kiswah --mats final --render final --out cache/test_kiswah.blend
BLEND=cache/test_kiswah.blend OUT=cache/test_kiswah TIMES=7.5,13 W=960 SPP=16 bash pipeline/look_test.sh
```

Build the .blend first: if `BLEND` is missing (or `REBUILD=1` is set), `look_test.sh` builds a grey-box scene instead.
Stills of 480-960 px with 8-24 samples are enough for checking on a CPU (`blender -t 1` limits the threads); look at them at
1:1 and compare with the reference photos of the period in `refs/img/`.

## Camera and sun through the film

From `lib/camera.py` and `lib/sun.py`; useful for choosing test times and levels of detail. The camera looks at the target
from the position given; distance is measured horizontally to the Ka'bah. The closing orbit after 80 s is added by
`source/extend_ending.py`.

| s | camera (x, y, z) | distance | target | lens | sun (altitude, azimuth) |
|---|---|---|---|---|---|
| 0 | (20, 7, 2) | 21 m | (0, 0, 2) | 26 mm | 1°, 115° |
| 0.5 | (20, 7, 2) | 21 m | (0, 0, 2) | 26 mm | 1°, 116° |
| 2 | (22, 11, 3) | 24 m | (0, 0, 4) | 28 mm | 3°, 116° |
| 3 | (28, 16, 10) | 33 m | (-2, -2, 4) | 30 mm | 4°, 117° |
| 4.5 | (42, 26, 25) | 50 m | (-5, -5, 4) | 35 mm | 6°, 118° |
| 7.5 | (54, 45, 35) | 70 m | (0, 0, 6) | 35 mm | 9°, 120° |
| 9.6 | (75, 83, 60) | 112 m | (0, 0, 0) | 35 mm | 14°, 122° |
| 10.5 | (65, 69, 49) | 95 m | (0, 0, 1) | 35 mm | 16°, 124° |
| 12 | (36, 45, 23) | 58 m | (-0, 0, 3) | 35 mm | 19°, 126° |
| 13.5 | (13, 30, 7) | 33 m | (-1, 1, 6) | 35 mm | 21°, 128° |
| 15.4 | (20, 28, 9) | 34 m | (0, 0, 6) | 40 mm | 25°, 131° |
| 17.5 | (62, 58, 41) | 85 m | (0, 0, 3) | 37 mm | 28°, 134° |
| 19.5 | (123, 103, 90) | 160 m | (0, 0, 0) | 35 mm | 32°, 138° |
| 22 | (225, 130, 150) | 260 m | (0, 0, 0) | 35 mm | 35°, 142° |
| 24 | (165, 80, 96) | 183 m | (-6, -6, 2) | 35 mm | 36°, 145° |
| 25.5 | (103, 38, 45) | 110 m | (-10, -10, 4) | 35 mm | 38°, 148° |
| 27.5 | (51, 27, 22) | 58 m | (-3, -3, 6) | 45 mm | 39°, 151° |
| 28.7 | (38, 24, 15) | 45 m | (0, 0, 7) | 50 mm | 40°, 153° |
| 30 | (41, 16, 7) | 44 m | (0, 0, 8) | 36 mm | 41°, 156° |
| 31 | (51, 9, 4) | 52 m | (0, 0, 9) | 27 mm | 42°, 158° |
| 32.5 | (98, -5, 24) | 98 m | (0, 0, 4) | 31 mm | 43°, 162° |
| 34 | (149, -13, 55) | 150 m | (0, 0, 0) | 35 mm | 44°, 165° |
| 36.6 | (216, 1, 92) | 216 m | (0, 0, 0) | 35 mm | 45°, 172° |
| 39.5 | (256, 45, 130) | 260 m | (0, 0, 0) | 35 mm | 45°, 179° |
| 42 | (205, 143, 150) | 250 m | (0, 0, 6) | 35 mm | 45°, 186° |
| 44 | (157, 128, 131) | 203 m | (0, 0, 6) | 35 mm | 44°, 192° |
| 46.5 | (119, 107, 105) | 160 m | (0, 0, 6) | 35 mm | 43°, 199° |
| 49.5 | (180, 214, 150) | 280 m | (0, 0, 0) | 35 mm | 40°, 207° |
| 52.5 | (172, 246, 160) | 300 m | (0, 0, 0) | 35 mm | 37°, 213° |
| 55 | (169, 251, 158) | 303 m | (0, 0, 0) | 35 mm | 34°, 219° |
| 57 | (163, 252, 150) | 300 m | (0, 0, 0) | 35 mm | 31°, 222° |
| 59.5 | (108, 138, 88) | 175 m | (0, 0, 0) | 35 mm | 28°, 226° |
| 61.5 | (88, 88, 32) | 125 m | (0, 0, 0) | 35 mm | 25°, 229° |
| 63 | (146, 151, 89) | 211 m | (0, -20, 0) | 35 mm | 23°, 231° |
| 64.5 | (257, 306, 210) | 400 m | (0, -60, 0) | 35 mm | 20°, 233° |
| 67 | (477, 763, 500) | 900 m | (-20, -150, 40) | 35 mm | 16°, 236° |
| 69.8 | (650, 1126, 720) | 1300 m | (-30, -200, 80) | 33 mm | 12°, 239° |
| 72.5 | (735, 1232, 682) | 1434 m | (-73, -111, 184) | 31 mm | 7°, 242° |
| 75 | (792, 1276, 623) | 1502 m | (-115, 28, 284) | 27 mm | 2°, 244° |
| 78.5 | (804, 1279, 599) | 1511 m | (-129, 80, 318) | 26 mm | -3°, 246° |
