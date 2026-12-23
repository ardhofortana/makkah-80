# 9. Color grade

![Raw render on the left, final grade on the right](../images/step_9.jpg)

**What this step does:** turns a clean render into an image with air, depth and mood.

It happens in two stages.

## 1. The look pipeline

A chain of Python scripts runs on every rendered frame:

> remove noise → add the dusk sky → add haze → let city lights glow in the haze → exposure, contrast and colour

The haze is not a flat layer. It is thicker near the ground, thins out with height, and uses a map of the sun's shadows, so beams of light can form between buildings. The settings change over time and are stored in one file, [`look.json`](../../pipeline/look/look.json).

## 2. The final grade

ardhofortana then graded the film in Adobe Premiere Pro: warm gold in the sky, green in the shadows, stronger contrast. This is the version on YouTube.

![Look pipeline and final grade at dusk](../images/grade_84.jpg)

![Look pipeline and final grade at second 28.6](../images/grade_28.jpg)

## Problems and solutions

- **A bright line along the hills in 4K.** Distant hills are slightly out of focus, and at 4K that soft edge was wider than the script expected. A strip of untreated sky was left behind. The script now measures the width of the blur.

  ![The hill edge before and after the fix](../images/ridge_halo.jpg)

- **The sky near the sun turned flat yellow** around second 75. Very bright colours now lose saturation as they get brighter, as they do on film.
- **Shadow maps took 3.7 hours in a test render.** They were being made for every frame. One map every six frames, blended in between, looks the same and takes a fraction of the time.

**In the repository:** [`pipeline/look/`](../../pipeline/look/), [`docs/LOOK.md`](../LOOK.md)

---

[← Lighting](8-lighting.md) · [All steps](README.md) · [Sound →](sound.md)
