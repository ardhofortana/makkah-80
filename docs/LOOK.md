# Stage 3: light and look per act

Stage 3 fixes the light, haze, sky and colour of every act before the detail is built. The geometry is still the grey-box of stage 2; what counts here is mood, direction of light, brightness and separation of colours. The result is 8 stills, one per act, which were the reference for the build and the final render.

The same chain was used for the final 4K film. Some values were tuned again after stage 3; these places are marked.

## The look chain

```
build_animatic.py ─► render_pass.py sunmap ─┐
                  └► render_pass.py beauty ─┴─► pipeline/look/comp.py ─► 16-bit PNG
                                                  OIDN → dusk sky → haze → city light → grade
```

| Step | File | Contents |
|---|---|---|
| Sun and sky in the scene | `source/lib/sun.py` (`light`), `source/build_animatic.py` | Sun colour from colour temperature: ±5,600 K at noon, ±3,000 K at 5°, ±2,000 K at the horizon. Energy falls with air mass (Kasten-Young). The Blender sky stays at 0.28; a dusk dome (blue with a warm horizon towards the sun) comes on from 6° to −1°, so that the city stays visible at dusk |
| Beauty pass | `source/render_pass.py beauty` | 32-bit EXR: Combined, Denoising Albedo/Normal, Depth, Mist (ray distance 0–20 km), Emission. `cam_FFFF.json` (one per frame, FFFF = frame number) stores the camera and the sun lamp, so compositing does not need Blender |
| Sun shadow map | `source/render_pass.py sunmap` | Depth seen from the sun (orthographic camera, side 500–7,000 m depending on the aim distance). Crowd and pigeons are left out. Skipped when the sun is below 0.5°. For video: `--step 6` (one map every 6 frames), and compositing blends the two nearest maps; the difference is ≤ 1/255. In the first film preview, one map per frame took 3.7 hours of server time |
| Denoising | `pipeline/look/common.py` (`OIDN`) | OIDN from Blender with albedo and normal, after a render without denoising |
| Dusk sky | `pipeline/look/sky.py` | An orange band at the horizon, brightest towards the sun's azimuth, purple above it, dusk blue, and a faint Belt of Venus on the opposite side. Its strength follows the elevation of the sun: peak at −1.5°, fading towards −6° |
| Haze | `pipeline/look/atmos.py` | Single scattering on a froxel grid of the camera, exponential slices from 1.5 m to 15 km, with the sun shadow map for light beams. The density gets thinner with height above the mataf, with large-scale noise moved by the wind. The sky light in the haze depends on azimuth: warm towards the sun at dusk, blue-grey on the other side |
| City light in the haze | `pipeline/look/comp.py` | The Emission pass is blurred widely and added in proportion to the density of the haze in front of it |
| Grade | `pipeline/look/comp.py` (`grade`) | Glow, vignette, exposure, white balance, saturation, contrast around a pivot, tint of shadows and highlights, filmic curve, film grain |

`pipeline/look/atmos.py`, the EXR reader, OIDN and the grade are adapted from [cinematic-city-blender](https://github.com/Prithvi-Web/cinematic-city-blender) (MIT licence). The changes for the scale of Makkah are noted at the top of each file.

## Parameters per second: `pipeline/look/look.json`

There are three parts, each with keys `{"t": second, ...}`. Values between keys are interpolated linearly; exposure, haze density and light are interpolated in log space, so that a change by a factor feels even.

- **`haze`**: `dens` scattering coefficient at the mataf floor (1/m), `hs` thickness of the layer (m), `floor` remaining density at height, `sky` sky radiance for the haze, `mie`/`g` shape of the dust scattering, `city` light of the city lamps in the haze.
- **`sky`**: parameters of the dusk light (`pipeline/look/sky.py`).
- **`grade`**: `exposure` linear multiplier, `wb`, `sat`, `contrast`, `shadow`/`high` tint, `vig`, `glow`, `grain`.

**Exposure curve.** Derived from a measurement: 33 small frames, one every 2.5 seconds, average log luminance without the sky (`cache/look_exp/curve.json`), then smoothed. Daytime has a key of ±0.18. Afternoon and dusk are deliberately darker than that key, so that they feel like dusk: at second 80 the exposure was ±12, although a key of 0.18 would need ±43. The final `pipeline/look/look.json` uses 10 at second 80.

**Colour direction:** warm morning; neutral midday with slightly blue shadows; golden afternoon; dusk with blue shadows and warm lamps. For seconds 73–80 the atlas asks that the warm portico, white courtyard, green clock and lines of street lamps stay separate; the sky must not be fully black; white must not burn out without texture.

## How to run it

```bash
bash pipeline/look_test.sh
```

After a change to `pipeline/look/look.json` it is enough to composite again (about 10 s per still):

```bash
KEEP=1 bash pipeline/look_test.sh
```

On a render server prepared with `server/setup.sh`, the environment file it writes already sets `BLENDER` and `PYTHON`, so the same commands work directly.

## Result: 8 stills (20 December 2026)

1920 × 1080, 32 samples + OIDN, Cycles on the CPU, ±3 minutes per still on 4 CPU cores. The stills are in [`gallery/stage3_look/v2/`](../gallery/stage3_look/v2).

The clock times and sun elevations of acts 1 and 2 are those of stage 3, when the film still started at 08:15. The finished film starts at 06:58 and joins the times below from second 20 (at 7.5 s the sun is now at about 9°, at 16 s at 26°; see [BRIEF.md, section 11](BRIEF.md#11-sun-and-light)).

| Act | Second | Time | Sun | What was fixed |
|---|---|---|---|---|
| 1 | 7.5 | 08:41 | 21°, warm ±4,700 K | Warm morning, long shadows, white cloth coming down over striped cloth |
| 2 | 16 | 09:26 | 29° | Red cloth, Ibn al-Zubayr's Ka'bah; the day sky is held back so that it does not burn out |
| 3 | 28.7 | 10:51 | 40° | Black cloth coming down, red visible below the hem |
| 4 | 35 | 11:40 | 44° | Ottoman domes bright without burning out (exposure ±0.7) |
| 5 | 46.5 | 13:18 | 43° | High angle, the Ka'bah clear in the middle of the courtyard |
| 6 | 55 | 14:35 | 34° | White marble and galleries keep their texture (exposure ±0.5) |
| 7 | 67 | 16:20 | 16°, ±4,200 K | Golden afternoon, light haze in the valley |
| 8 | 78.5 | 17:52 | −2.7° | Civil twilight: orange at upper right, warm mosque, green clock, city lights, the sky not black |

The exposure at 35–70 s was tuned again when the detailed buildings were in; the values in `pipeline/look/look.json` are the final ones.

**Corrections from the first round:**
- The roof of the Ka'bah looked pitch black because the cloth cover lay in the same plane as the roof. The cloth now covers only the walls.
- The day sky was too white.
- The afternoon was not golden enough.
- Dusk was too purple and cold; the mosque lights were too white; the hills were almost black.

**Differences from the dusk photograph at this stage** (reference image, not included). All were matters of geometry and material, not light, and were left to the build:
- The city was still white blocks with uniform windows; in the photograph it is cream and brown with orange street lamps.
- The hills had no rock texture yet.
- The mosque galleries had no arches yet, and no lamps shining inwards.
- The sky was only a thin strip. This was changed in the composition: the final camera was lowered to 600 m and tilted up to 10.5°, so that the sky now fills ±36% of the frame height ([before and after](../gallery/stage3_look/v3_final_camera/camera_before_after.jpg)).

## The new final camera

Stills of 1280 × 720, 24 samples, at seconds 72.5, 75 and 78.5 ([`gallery/stage3_look/v3_final_camera/`](../gallery/stage3_look/v3_final_camera)). The other seven stills did not change (difference 0 pixels).

- **Filling the horizon** (`sky.horizon_fill`, defaults `fill_alt` 0.6° and `fill_width` 1.2°, adjustable in the `sky` part of `pipeline/look/look.json`): the terrain of the scene ends at 9 km, so from a height of hundreds of metres a strip of Blender sky with a hard edge appears below 0°. This strip is now filled with the colour of the sky just above the horizon. It only showed once there was more sky in the frame, most of all at second 75.
- At seconds 74–76 the sky around the sun saturated to pure yellow. This was solved later with a tone curve that keeps the hue of bright, saturated colours (`tone` in `pipeline/look/comp.py`, `hue` in `pipeline/look/look.json`).
- **A note on viewing:** some previews of 16-bit PNG files show false rings in the sky because of the conversion to 8 bit; the file itself is smooth. Check the sky in a JPG or in a conversion from float.
