# 2. Map data

![Roads, footprints and contour lines around the Ka'bah](../images/step_2_mosque.jpg)

**What this step decides:** the ground, the scale and the directions of the whole scene.

The scene is built in metres. Its origin is the centre of the Ka'bah, with x pointing east and y pointing north, so real coordinates can be used directly.

| Data | Source | Used for |
|---|---|---|
| Elevation | Terrain Tiles on AWS (SRTM, recorded in 2000) | The valley, the hills and the skyline |
| Roads, building footprints, heights | OpenStreetMap | The modern city, the mosque today, the Clock Tower complex |
| Position of the sun | Calculated from the coordinates and the date | Direction and colour of the light |

The elevation data was recorded in 2000, before two of the hills near the mosque were levelled. That is useful here: the hills stand where they stood, and then the film lowers them at the right moment.

## Problems and solutions

- **The ground under the mosque was too high.** The elevation grid has cells of about 30 metres, so it had recorded the roofs of the mosque as ground. The area was flattened to the level of the courtyard.
- **The map has gaps.** Only about 1,700 mapped buildings were usable, far too few for the final view. Around 27,000 more were placed by code on the empty plots, along the real roads and slopes. The city therefore has the right shape, but most single buildings are invented.
- **The first sunlight arrives late.** The hills in the east are high enough to keep the courtyard in shadow for about 45 minutes after sunrise. The film uses that: the first sunbeam reaches the Ka'bah just after second 7, as the white cloth comes down.

**In the repository:** [`source/data/`](../../source/data/) downloads the data, [`source/lib/`](../../source/lib/) holds the coordinates, the map reader and the sun. The data itself is not stored here.

Map data © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL.

---

[← Research](1-research.md) · [All steps](README.md) · [Sketch →](3-sketch.md)
