# The 30-second making-of

A short film that shows how the main film was made: research, map data, sketch, low poly, detailed model, materials, simulation, lighting and grade. 720 frames, 24 fps, 4K, English titles, sound effects without music. [Watch it on YouTube](https://youtu.be/TUoxx3CrlKI).

All 3D shots use the scene and camera of the finished film, so every layer lines up exactly at the moving white line. The sketch is drawn by code from the edges of the 3D model, not by hand.

| File | Task |
|---|---|
| `layers.py` | Renders the layers in Blender: plain model (clay), wireframe, depth, surface direction, shadows, raw render |
| `process_layers.py` | Turns those EXR files into small JPGs, including the edge lines for the sketch |
| `render_layers.sh` | Runs both for all shots in 4K on a GPU server (about 2 hours on an RTX 4090) |
| `film.py` | Composites the 720 frames: research cards, map, pencil, wipes, titles. The timing is in `SCHEDULE` |
| `sound.py` | Mixes the sound from the effects in [`audio/`](../audio/) and pieces of the main film's sound |
| `cut.sh` | Joins frames and sound into a 4K HEVC and a 1080p H.264 video |
| `cover.py`, `banner.py` | Make the YouTube covers and the picture at the top of the main README |

## What is not included

| Missing | Why | What you can do |
|---|---|---|
| Two of the six research images: a photo of a late 19th-century painting and a still from a drone video | We have no permission to redistribute them | Put your own copies in a folder and set `PRIVATE_REFS` to it, change the list `CARDS`, or render from frame 82 on. `film.py` names the missing files |
| The graded clips | They are parts of the finished film, graded by hand in Adobe Premiere Pro | Use frames of your own render, see below |
| Rendered layers | Too large | Render them with `render_layers.sh` |
| Sound files | Generated with ElevenLabs, not in the repository | `python audio/generate_effects.py` shows what it would cost |

## Run it

You need Python with numpy, scipy, Pillow and OpenCV, ffmpeg, and the Inter font in `/usr/share/fonts/opentype/inter` (package `fonts-inter`). The map needs `cache/dem_srtm.npz` and `cache/osm_*.json`, which `pipeline/animatic.sh` downloads.

```bash
# 1. layers, on the GPU server (see server/README.md)
FILM=cache/film85.blend ANIMATIC=cache/animatic.blend OUT=cache/making_of/layers bash making_of/render_layers.sh

# 2. frames, on any computer
export LAYERS=cache/making_of/layers CLIPS=cache/making_of/clip PRIVATE_REFS=~/my_images
python making_of/film.py --w 3840 --f 0-719 --out cache/making_of/frames --jobs 4

# 3. sound and video
python audio/mix.py cache/foley85.wav
python making_of/sound.py cache/making_of/sound.wav --film cache/foley85.wav
bash making_of/cut.sh cache/making_of/frames cache/making_of/sound.wav cache/making_of/video
```

A test with `--w 960 --f 100,250,400` takes seconds. Stopped runs can be resumed: finished frames are skipped.

`CLIPS` is the start of three folder names. Each holds numbered JPGs, starting with these frames of the film:

| Folder | `0001.jpg` is film frame | Files used |
|---|---|---|
| `clip1/` | 1916 (dusk) | 2–125 |
| `clip2/` | 169 (collapse) | 44–94 |
| `clip3/` | 625 (black cloth) | 31–84 |

The layer files keep their Indonesian working names: `sketsa` sketch, `model` detailed model, `rangka` wireframe, `kabah` the Ka'bah, `runtuh` collapse, `senja` dusk, `asli` raw render.
