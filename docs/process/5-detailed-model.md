# 5. Detailed model

![Wireframe turning into the finished model](../images/step_5.jpg)

**What this step does:** replaces every box with a real building, without changing its position or timing.

Each part of the city is one Python module: the Ka'bah, the cloths, the first houses, the arcades, the courtyard, the old town, the Saudi expansions, the Clock Tower, the modern city, the ground, the crowd and the birds. A detailed module reads its plan and its schedule from the simple version, so the approved timing cannot drift.

![Second 65 in boxes and in the final film](../images/compare_65.jpg)

## Only as much detail as the camera can see

At 4K, one pixel covers about 5 millimetres on a wall 20 metres away, and 40 centimetres across the valley. The code works out how close the camera ever gets to each object and picks the level of detail from that.

| Closest distance | What is built |
|---|---|
| Under 30 m | Full geometry: chipped stones, folds, nail heads, pebbles |
| 30–150 m | Correct shapes and shadows, small detail in the material |
| Over 150 m | Outline and colour only |

Repeated parts such as columns, domes, windows and lamps are stored once and placed many times. The whole scene stayed under 9 GB of GPU memory in 4K.

## The crowd

There are 387 figures at the start and 32,000 at the end. They walk around the Ka'bah counter-clockwise and always outside the low wall of the Hijr, slower where it is crowded. Their steps follow the distance they cover, so the feet do not slide.

At first, new people grew out of the ground, which looked wrong up close. Now they fade in at full size over one second, and only where they are small on screen or outside the picture.

**In the repository:** [`source/detail/`](../../source/detail/README.md)

---

[← Low poly](4-low-poly.md) · [All steps](README.md) · [Materials →](6-materials.md)
