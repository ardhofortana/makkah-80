<p align="center"><a href="https://youtu.be/7GGzFRxunfE"><img src="docs/images/banner.jpg" alt="Makkah: 14 centuries in 85 seconds. The last shot of the film as a drawing, surface directions, clay model and final image." width="100%"></a></p>

<p align="center">
A 4K 3D film about how Makkah grew, from an open court among low houses around 630 CE to the modern city at dusk.<br>
One unbroken camera move, built from code in Blender.
</p>

<table>
<tr>
<td width="50%"><a href="https://youtu.be/7GGzFRxunfE"><img src="docs/images/cover_film.jpg" alt="Watch the film on YouTube"></a><br><a href="https://youtu.be/7GGzFRxunfE"><b>▶ Watch the film</b></a> · 85 seconds, 4K</td>
<td width="50%"><a href="https://youtu.be/TUoxx3CrlKI"><img src="docs/images/cover_making_of.jpg" alt="Watch the making-of on YouTube"></a><br><a href="https://youtu.be/TUoxx3CrlKI"><b>▶ Watch the making-of</b></a> · 30 seconds, 4K</td>
</tr>
</table>

<p align="center">
<a href="docs/process/README.md"><b>How it was made</b></a> &nbsp;·&nbsp;
<a href="docs/ACCURACY.md">Accuracy</a> &nbsp;·&nbsp;
<a href="CREDITS.md">Credits</a>
</p>

## Eight eras, one camera

<table>
<tr>
<td width="25%"><img src="docs/images/era_1.jpg" alt=""><br><b>Around 630 CE</b><br>An open court with no walls</td>
<td width="25%"><img src="docs/images/era_2.jpg" alt=""><br><b>Late 7th century</b><br>The first shaded portico</td>
<td width="25%"><img src="docs/images/era_3.jpg" alt=""><br><b>Umayyad and Abbasid</b><br>Stone arcades, a black kiswah</td>
<td width="25%"><img src="docs/images/era_4.jpg" alt=""><br><b>Ottoman, 16th–17th century</b><br>Rows of small domes</td>
</tr>
<tr>
<td><img src="docs/images/era_5.jpg" alt=""><br><b>1880s</b><br>Houses press up to the walls</td>
<td><img src="docs/images/era_6.jpg" alt=""><br><b>From 1955</b><br>The first Saudi expansion</td>
<td><img src="docs/images/era_7.jpg" alt=""><br><b>1988 to the 2000s</b><br>The valley opens</td>
<td><img src="docs/images/era_8.jpg" alt=""><br><b>Today, at dusk</b><br>Last light over the valley</td>
</tr>
</table>

The sun crosses the sky once during the film: it rises in the first second and has set by the last.

## In numbers

| | |
|---|---|
| Film | 85 seconds, 2,041 frames, 3840 × 2160, 24 fps, no cuts |
| Scene | about 35,000 lines of Python, no downloaded 3D models or textures |
| Crowd | 387 figures at the start, 32,000 at the end |
| Collapse | 23 houses broken into about 12,000 pieces, with simulated dust |
| Render | Blender Cycles on rented RTX 4090s, under 14 hours in total, about 24 seconds per finished frame |
| Sound | 289 generated effects, layered and placed by code. No music, no narration |

## How it was made

The [making-of](https://youtu.be/TUoxx3CrlKI) shows nine steps. Each one has a page here with pictures, the problems that came up, and where to find the code.

<table>
<tr>
<td width="33%"><a href="docs/process/1-research.md"><img src="docs/images/step_1.jpg" alt=""></a><br><b><a href="docs/process/1-research.md">1. Research</a></b><br>Early photographs, a tile, satellite images. Every size is marked with how certain it is.</td>
<td width="33%"><a href="docs/process/2-map-data.md"><img src="docs/images/step_2.jpg" alt=""></a><br><b><a href="docs/process/2-map-data.md">2. Map data</a></b><br>Real terrain, roads and footprints set the scale and direction.</td>
<td width="33%"><a href="docs/process/3-sketch.md"><img src="docs/images/step_3.jpg" alt=""></a><br><b><a href="docs/process/3-sketch.md">3. Sketch</a></b><br>A pencil look, drawn from the edges of the 3D model.</td>
</tr>
<tr>
<td><a href="docs/process/4-low-poly.md"><img src="docs/images/step_4.jpg" alt=""></a><br><b><a href="docs/process/4-low-poly.md">4. Low poly</a></b><br>The whole film in simple boxes, to lock the camera and the timing first.</td>
<td><a href="docs/process/5-detailed-model.md"><img src="docs/images/step_5.jpg" alt=""></a><br><b><a href="docs/process/5-detailed-model.md">5. Detailed model</a></b><br>Each part of the city rebuilt in detail, only as fine as the camera can see.</td>
<td><a href="docs/process/6-materials.md"><img src="docs/images/step_6.jpg" alt=""></a><br><b><a href="docs/process/6-materials.md">6. Materials</a></b><br>Simulated cloth, stone, wood, and clothing for each period.</td>
</tr>
<tr>
<td><a href="docs/process/7-simulation.md"><img src="docs/images/step_7_dust.jpg" alt=""></a><br><b><a href="docs/process/7-simulation.md">7. Simulation</a></b><br>Houses collapse and raise dust, driven by physics.</td>
<td><a href="docs/process/8-lighting.md"><img src="docs/images/step_8.jpg" alt=""></a><br><b><a href="docs/process/8-lighting.md">8. Lighting</a></b><br>The real path of the sun over Makkah, then thousands of city lights.</td>
<td><a href="docs/process/9-color-grade.md"><img src="docs/images/step_9.jpg" alt=""></a><br><b><a href="docs/process/9-color-grade.md">9. Color grade</a></b><br>From the raw render to the final colour.</td>
</tr>
</table>

There is also a page about the [sound](docs/process/sound.md).

## What is in this repository

| Folder | Contents |
|---|---|
| [`docs/`](docs/) | The process pages, the [historical brief](docs/BRIEF.md) with sizes and sources, [how the production ran](docs/PRODUCTION.md) |
| [`source/`](source/) | The Blender scene. `lib/` is the shared core (coordinates, eras, camera, sun), `greybox/` the simple version of every part, `detail/` the final version |
| [`pipeline/`](pipeline/) | Everything after rendering: denoising, dusk sky, haze, grade, final cut |
| [`audio/`](audio/) | Sound prompts, arrangement and mixer |
| [`making_of/`](making_of/) | The code of the 30-second making-of |
| [`server/`](server/) | Rendering on a rented GPU server |
| [`gallery/`](gallery/) | Stills from every stage, including the versions that were thrown away |
| [`refs/`](refs/) | Reference images that may be shared, and the film's script as data |

The project was built in Indonesian. Comments and documents have been translated, but many variable and object names are still Indonesian. A few that come up often: `rumah` house, `jamaah` pilgrims, `kain` cloth, `debu` dust, `halaman` courtyard, `dinding` wall, `serambi` portico, `bukit` hill.

## Run it yourself

You need Linux, Blender 5.3, Python 3.12 with numpy, scipy, Pillow and OpenImageIO, and ffmpeg. [`server/setup.sh`](server/setup.sh) installs all of it on Ubuntu 24.04, together with physika.

```bash
git clone --single-branch https://github.com/ardhofortana/makkah-80
```

Build the simple version of the whole film and render it as a small video. This also downloads the terrain and the map, and works without a GPU in a few hours:

```bash
bash pipeline/animatic.sh
```

Building the detailed scene and rendering it in 4K needs a GPU and first runs the cloth and collapse simulations. The steps are in [`server/README.md`](server/README.md).

## Accuracy

This film is a reconstruction, not a survey. Some things are measured (the direction of the Ka'bah, the terrain, the path of the sun, today's street plan). Others are estimates from written descriptions, and some are choices made for the film. [`docs/ACCURACY.md`](docs/ACCURACY.md) lists which is which.

People and birds have no facial features, the Prophet Muhammad is not depicted, and no real or invented sacred text appears.

## Credits and licence

Created and directed by **[ardhofortana](https://github.com/ardhofortana)**. The code was written with Claude Code, an AI coding agent, and the sound effects were generated with ElevenLabs. Built on techniques and code from [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) and on the [physika](https://github.com/voyager-so/physika) physics engine. Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors. The full list is in [`CREDITS.md`](CREDITS.md).

- **Code:** [MIT](LICENSE)
- **Film, stills and documents:** [CC BY-NC 4.0](LICENSE-MEDIA.md). Share and adapt them with credit to ardhofortana, not for commercial use.
- **Historic images:** each keeps its own licence, listed in [`refs/README.md`](refs/README.md)
