# Stage 2: the grey-box animatic

The animatic fixes the camera move, the order of the eras, and the timing of every change before any detail is built. The shapes are rough on purpose: plain masses, plain materials, no cloth simulation, no physika, no haze.

It covers the 80 seconds of the original film. The closing orbit (80–85 s) was added later, see [PRODUCTION.md](PRODUCTION.md).

## How to run it

```bash
bash pipeline/animatic.sh
```

For a separate version: `OUT=cache/animatic_v2 BLEND=cache/animatic_v2.blend bash pipeline/animatic.sh`.

The steps: download the data if it is not there yet → process the terrain → assemble the scene (`cache/animatic.blend`, ±100 s) → render 960 × 540 every 2nd frame (Cycles on the CPU, 8 samples + denoising) → video at 24 fps. The render can be continued if it is interrupted; frames that already exist are skipped. On a 4-CPU machine one frame takes ±8–14 s and the whole film ±2.5–3 hours. On an RTX 4090 it is much faster.

Results:
- `cache/animatic/makkah80_animatic.mp4`: clean video, without text.
- `cache/animatic/makkah80_animatic_tinjauan.mp4`: review copy with a time code at lower left (for review only, not part of the film).

Downloaded data (`cache/`, not in the repo): the SRTM 2000 DEM from AWS Terrain Tiles, and OpenStreetMap (© OpenStreetMap contributors, ODbL).

## Contents

The modules are in `source/greybox/`.

| Module | Contents | Seconds |
|---|---|---|
| `kaaba` | Three forms of the Ka'bah (Quraysh 8.73 m; Ibn al-Zubayr 13.1 m, extended 3.1 m to the NW with two doors at ground level; al-Hajjaj → today), doors per era, shadharwan, Hijr, mizab, the Maqam stone and today's Maqam enclosure | 0–80 |
| `kiswah` | Cloth shells: striped → white down 7–9 → lifted ±13 → red down 14.7–16.5 → black down 27.3–29.2, gold belt and abstract door curtain | 0–80 |
| `early` | 326 houses of the 7th century around a forecourt of ±2,100 m², lanes, waves of demolition; Umar's wall with lamps, Uthman's wooden portico, Ibn al-Zubayr, al-Walid's marble columns | 0–26.5 |
| `arcades` | Abbasid–Ottoman mosque on an **east–west** plan of 188 × 132 m (courtyard 160 × 108 m): al-Mansur then al-Mahdi, additions Ziyadah (north) and Bab Ibrahim (west), minarets 1 → 4; Ottoman rebuilding with a dome per bay, octagonal piers every 4 bays, pointed arches, **19 gates / 39 arches** with steps, **7 minarets** at Burckhardt's positions. The outer wall disappears at 52–53.7, the portico at 66–67.2 | 22–67.2 |
| `courtyard` | Contents of the Ottoman courtyard (Burckhardt ±1814): gravel, oval mataf, 32 lamp posts, 7 stone paths, Zamzam + Maqam Shafi'i, Hanafi/Maliki/Hanbali maqams, Kubbatain, Maqam Ibrahim with a pyramid roof, inner Bab al-Salam arch, minbar, wooden stairs | 22–57 |
| `hijaz` | Traditional city: ±9,000 plots, two generations of houses (low, then 2–5 storeys), rawashin, the Mas'a as a street; rows of houses against the mosque wall with a lane in front of every gate; demolished step by step with each expansion | 0–70 |
| `saudi` | Two-storey Mas'a (50–52), first Saudi gallery around the Ottoman plan and 7 minarets of 89 m (52–58), King Fahd wing and west plaza (60–63), northern expansion, 4 minarets of 137.5 m, 40 m Mas'a, Riwaq, reconstructed single-row Ottoman portico at the edge of the mataf (66–70), dusk lights | 50–80 |
| `abraj` | 163 building parts from OSM, growing at 65–68; Clock Tower 601 m, clock faces, crescent, dusk lights | 65–80 |
| `city` | 1,724 OSM buildings + ±27,000 filler blocks, roads from OSM, city lights | 55–80 |
| `crowd` | Pilgrims according to the atlas table (387 → 32,000) through Geometry Nodes: anticlockwise tawaf outside the Hijr, courtyard, sa'i, galleries | 0–80 |
| `pigeons` | 7 flocks, 67 birds on the atlas schedule, wingbeat 8.6 Hz, followers delayed by 0.33–0.38 s | on schedule |

Terrain: DEM with today's Haram footprint levelled; Bulbul hill goes down at 63–65 and Jabal Omar at 66–69.5. Sun of 20 December from 08:15 to 18:00 (since stage 4 the film starts at 06:58, just after sunrise; see [BRIEF.md, section 11](BRIEF.md#11-sun-and-light)). Camera: one continuous path (`source/lib/camera.py`); its end starts from the matchmove of the dusk photograph (reference image, not included) and is then tilted up to show more sky.

## Versions

Stills of versions 1, 2 and 4 are in [`gallery/stage2_animatic/`](../gallery/stage2_animatic).

| Version | What changed | Files |
|---|---|---|
| v1 | First render. Uniform Catmull-Rom camera path: the speed jumps at every beat (up to 3.6× at 10.5 s), the camera dives to 1.2 m at 14–15 s so that the wall of the Ka'bah fills the frame, and it turns back abruptly at 73 s | `cache/animatic/` |
| v2 | Hermite camera path with non-uniform Catmull-Rom velocities: the speed is continuous at every beat, the camera pauses briefly at turning points instead of overshooting them, and the height never drops below the beats (at least 7 m at 13.5–15.4 s). Beats 9.6 and 11.0 smoothed, beat 59.5 moved so that the descent to the gallery is even, beat 73 removed; the camera slows down smoothly until it is almost still at 77–80 s. At 42–49.5 s the camera was raised to a high angle (tilted down ±27–32°, height 105–150 m) because buildings hid the Ka'bah; a ray cast test shows the Ka'bah fully visible at 36–54 s. The new path was tested and does not pass through buildings | `cache/animatic_v2/` |
| v3 (section 64–80 s) | From the look review of stage 3: final camera lowered from 777 to 600 m, tilted down 10.5° (was 20.9°), turned 5° to the right. Sky ±36% of the frame height (was ±15%), the Clock Tower rises into the sky, the direction of the sunset enters the frame. From 70 s the camera descends ±120 m while tilting up ±2°/s and turning ±2°/s, then slows until almost still at 77 s. Only 67–80 s changed; the section 64–80 s was rendered from the stage 3 scene | `cache/animatic_v3_akhir/` |
| v4 | From a check of the shape of the mosque at 36.6 s against a late 19th-century painting (reference image, not included): Abbasid–Ottoman plan turned to an east–west axis, 19 gates / 39 arches, 7 minarets, contents of the Ottoman courtyard, houses against the walls; the first Saudi gallery and the reconstructed portico adapted to it. Fixed a bug in the height of the Hijazi houses (tall houses had been buried up to ±22 m at ±30–60 s); houses now have 2–5 storeys. Camera: at 31 s closer to the Ka'bah, so that it crosses the roof of the eastern portico at ±13.6 m; at 61.5 s above the first Saudi gallery. Ray cast test: the Ka'bah is visible at 22–63 s; the camera does not pass through buildings | `cache/animatic_v4/` |

## What was measured

- The number of pilgrims follows the atlas exactly in every frame; no tawaf figure moves clockwise; nobody enters the Hijr (smallest distance to the Hijr wall 0.62 m, to the Ka'bah 1.26 m).
- In seconds 0–10 no figure stays close to the camera for more than 1.42 s, and there is no figure in the middle of the frame at second 0.
- Pigeons: the number per flock and the time windows match the atlas; no flock covers the Ka'bah for more than 0.17 s.
- Traditional houses always disappear before the Saudi gallery grows in the same place; no house stands inside the footprint of the mosque of its era.
- The modern roads do not form a perfect ring.

## Known simplifications, and what happened to them

These points were open at the end of the animatic. The last column says what the finished film does, as far as the code and these documents show it.

| # | Point at the end of stage 2 | In the finished film |
|---|---|---|
| 1 | Number of domes and Ottoman plan: solved in v4 with an east–west plan, bays of 4.44 × 4.5 m (36 × 24 along the faces). All aisles have domes (426 + 43 in the additions; the Meccan count of 152 = front row). The number of dome rows stays grade C | As in v4, see [`docs/research/E_ottoman_mosque.md`](research/E_ottoman_mosque.md) |
| 2 | On the Ottoman mataf (31–57 s) the tawaf now stays inside the ellipse of lamp posts (22 × 20 m): room for ±1,950 figures, the rest of the atlas number stands in the courtyard; 272–339 pairs of figures closer than 0.30 m | No later measurement is recorded |
| 3 | The Mas'a is modelled straight north–south (x = 114 m); in OSM it is tilted ±6° | Kept straight (`MASA` in `source/lib/plan.py`) |
| 4 | Gallery floors for the crowd were assumed at 10 and 20 m, not yet matched to the floors of the Saudi gallery | The crowd takes the floor heights from the `saudi` module |
| 5 | A gap of 2–5 m between the houses of `early` (r < 110 m) and `hijaz` (r ≥ 112 m) before 26 s. The shared mosque boundary (gate lanes, minaret footprints) is in `source/greybox/hijaz.py` and used by `early`; `arcades` and `courtyard` still copy the old demolition schedule (buildings wait ±1–2 s after the houses are gone) | No later change is recorded |
| 6 | The dusk sky has no orange light after sunset (a limit of the sky model) | Solved in stage 3 with an analytic dusk sky ([LOOK.md](LOOK.md)) |
| 7 | The camera is very fast at 60–70 s (peak ±260 m/s at a height of ±370 m; the largest acceleration, ±125 m/s², where it turns back at the gallery at 61.5 s) | Kept |
| 8 | Only two terrain states per era (Bulbul, Jabal Omar). The cut of Safa in 1955 and of the Shamiyyah slope are missing | Still two states |
| 9 | Demolished houses only sink. Houses marked `physika='runtuh_debu'` [collapse with dust] are ready to be handed over to physika | The houses at 8–11 s collapse with physika; later ones sink, with dust added |
| 10 | The cloth is a rigid shell, not yet a simulation | Simulated |
| 11 | Ibn al-Zubayr's Ka'bah cuts slightly into the Hijr wall | The ends of the Hijr wall go down while the NW wall is extended, and rise again afterwards |
| 12 | Two flocks of pigeons appear or disappear inside the frame (Atap [roof], Galeri [gallery]) | Birds appear and disappear outside the frame |
| 13 | Some modules copy numbers from others (demolition schedule of `early` in `arcades`, hill times in `city`, position of Zamzam). If one changes, the copy has to change too | Most detail modules import plan and schedule from `source/greybox/` and `source/lib/` |
| 14 | The Ottoman courtyard is 6 cm above the mataf (not ±0.2 m) because all modules stand at z ≈ 0; the city streets are not higher than the courtyard, so the gate thresholds (+0.6–1.6 m) look like plinths | Kept: courtyard 6 cm, mataf 2 cm |
| 15 | In the model the Ka'bah is 3 m east of the middle of the Ottoman courtyard; in Burckhardt ±10 m to the west (a difference caused by the straight Mas'a) | Kept |
