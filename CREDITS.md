# Credits

**Created and directed by [ardhofortana](https://github.com/ardhofortana)**: concept, script, references, decisions at every review, final colour grade.

## How AI was used

- **Code and research notes:** written with Claude Code, an AI coding agent. Many agents worked in parallel, usually one per part of the city, and other agents checked their stills. ardhofortana reviewed the stills and drafts at each stage and decided what had to change.
- **Sound effects:** generated with ElevenLabs from written prompts, then arranged and mixed by code.
- **Images:** no image or video generator was used. Every frame is a Blender render of a 3D scene.

## Software

| Project | Used for | Licence |
|---|---|---|
| [Blender](https://www.blender.org/) with Cycles and Open Image Denoise | Modelling by script, rendering, denoising | GPL |
| [physika](https://github.com/voyager-so/physika) | Collapse of the houses and the dust | MIT or Apache 2.0 (engine), GPL 3.0 (Blender add-on) |
| [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) | Workflow and techniques; haze and grade code adapted from it | MIT |
| NumPy, SciPy, Pillow, OpenImageIO, FFmpeg | Processing after the render, sound mix, encoding | various open-source licences |
| Adobe Premiere Pro | Final colour grade | commercial |

The notices these licences ask for are in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## Data

- Roads and building footprints: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL
- Terrain: [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) on AWS, from SRTM data courtesy of the U.S. Geological Survey

## Historic images

- Panorama of Makkah and the Ka'bah, 1880: Muhammad Sadiq Bey, Khalili Collections, CC BY-SA 3.0
- Ka'bah tile, about 1720–1730: The Metropolitan Museum of Art, 2012.337, public domain
- Masjid al-Haram, 1969: Wikimedia Commons, marked as public domain
- Makkah from the International Space Station, 2023: NASA, ISS069-E-39069

Sources and links are in [`refs/README.md`](refs/README.md). Images that were studied but may not be passed on are not in this repository.
