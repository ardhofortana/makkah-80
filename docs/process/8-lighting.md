# 8. Lighting

![Depth, surface direction, shadows and lit city side by side](../images/step_8.jpg)

**What this step does:** decides the time of day in every second of the film.

The picture shows four layers of the same frame: distance, the direction of surfaces, contact shadows, and the lit scene.

## One day for 14 centuries

The sun follows its real path over Makkah on 20 December. In winter it stays low, only 45 degrees at noon, so shadows are long throughout the film. The date also puts the sunset in the right part of the last shot.

| Second | Local time | Sun |
|---|---|---|
| 0 | 06:58 | Just risen, the court still in the shadow of the hills |
| 7 | 07:40 | First direct light on the Ka'bah |
| 40 | 12:20 | Noon, from the south |
| 70 | 16:45 | Low and warm |
| 78 | 17:52 | Below the horizon, city lights on |

The colour of the light follows the height of the sun, from white at noon to deep orange at the horizon.

## Night

As the light goes, the city takes over: warm galleries, a cooler white courtyard, orange street lamps, windows that switch on one by one, and cars moving along the real roads. The lamps are never smaller than a pixel and a half in the last shot, because smaller ones would flicker.

## Problem and solution

- **The dusk sky had no glow.** Blender's sky model goes dark soon after sunset. The orange band, the violet above it and the blue on the opposite side are now computed in the next step, from the same position of the sun.

**In the repository:** [`source/lib/sun.py`](../../source/lib/sun.py), [`docs/LOOK.md`](../LOOK.md)

---

[← Simulation](7-simulation.md) · [All steps](README.md) · [Color grade →](9-color-grade.md)
