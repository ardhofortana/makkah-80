# 6. Materials

![Plain model on the left, final materials on the right, as the black cloth falls](../images/step_6.jpg)

**What this step does:** gives every surface its colour, wear and weave.

All materials are made from formulas inside Blender. No photographs or downloaded textures are used. They change with the era: mud plaster and dry stone in the 7th century, lime plaster only from the 10th, white domes under the Ottomans, marble and pale stone in the Saudi galleries.

![Second 28.6 in boxes and in the final film](../images/compare_28.jpg)

## Cloth

The covers of the Ka'bah, called the kiswah, appear in four states: striped, white, red and black. Each fall is a cloth simulation with weight at the hem, friction against the wall and against the cloth underneath, and air resistance. The red cloth stays visible for a moment below the edge of the black one.

The belt of the kiswah, the doors and the clock carry abstract patterns. There is no readable writing, real or invented.

## Clothing

The figures wear 32 kinds of outfit, chosen by period. Each one is a cloth pattern, simulated on a walking body, so the folds come from movement and are not painted on. Outfits change only while the camera is far away. Faces are always plain, without eyes, nose or mouth.

## Problems and solutions

- **The striped cloth looked like brickwork.** The stripes ended at each seam. They now continue from one panel to the next.
- **The top of the Ka'bah turned black.** The cloth and the roof lay at exactly the same height. The cloth now covers only the walls.
- **The first houses were white.** Lime plaster is too early for 638, so those walls became mud plaster.

**In the repository:** [`source/detail/materials.py`](../../source/detail/materials.py), [`kiswah.py`](../../source/detail/kiswah.py), [`figures_cloth.py`](../../source/detail/figures_cloth.py)

---

[← Detailed model](5-detailed-model.md) · [All steps](README.md) · [Simulation →](7-simulation.md)
