# 7. Simulation

![Dust around the open court after the houses fall](../images/step_7_dust.jpg)

**What this step does:** lets houses fall the way heavy things fall.

Around second 8, the court is widened for the first time and 23 houses at its edge come down. This is the one scene with full physics, run by the [physika](https://github.com/voyager-so/physika) engine:

1. Each house is hollowed out and broken into irregular pieces, about 12,000 in total.
2. The pieces are held together by bonds that weaken at a set moment. Roofs fall inwards, walls slump into low heaps.
3. The movement drives a dust simulation for each house.
4. Everything is saved to disk, so the film scene only plays it back.

![Second 9 in boxes and in the final film](../images/compare_9.jpg)

Later demolitions involve far too many houses to simulate. They reuse the recorded dust from these 23, turned, scaled and placed wherever the scene removes or raises a building.

The Ka'bah, the Hijr and the Maqam are never part of a simulation, and dust is masked out around them.

## Problems and solutions

- **The rubble and dust were missing from the first 4K render.** No error appeared; the houses just vanished. The finest dust setting needed more than the engine's fixed limit of 512 MB, and the simulation had stopped without anyone noticing. The dust grid was made slightly coarser, and the build now stops with a clear message if a simulation is missing.
- **The dust looked like gravel.** It was too dense and had hard edges. It was softened, made to spread faster and carried away by the wind.
- **Rendering dust was slow.** Blender's default way of tracing light through a volume was more than 20 times slower here. A simpler method with half-metre steps looks the same from this distance.

**In the repository:** [`physika_fx.py`](../../source/detail/physika_fx.py) for the collapse, [`city_dust.py`](../../source/detail/city_dust.py) for the later dust

---

[← Materials](6-materials.md) · [All steps](README.md) · [Lighting →](8-lighting.md)
