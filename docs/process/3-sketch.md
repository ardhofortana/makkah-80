# 3. Sketch

![Pencil-style view of the Ottoman courtyard](../images/step_3.jpg)

**What this step shows:** the composition with nothing but lines.

This drawing was made for the making-of, and it was not drawn by hand. It comes from the finished 3D model. Presenting it as a sketch from the start of the project would be wrong, so here is how it works:

1. Blender renders two extra images of the frame: the **distance** to every point and the **direction** each surface faces.
2. A small script looks for sudden jumps in those two images. A jump in distance is the outline of an object. A jump in direction is a corner or a fold.
3. The jumps become dark lines on a paper texture, and a moving mask reveals them as if someone were drawing.

Because the lines come from the real scene, they line up exactly with the next steps. That is what lets the making-of move from drawing to boxes to the final image without anything shifting.

**In the repository:** [`making_of/layers.py`](../../making_of/layers.py) renders the layers, [`making_of/process_layers.py`](../../making_of/process_layers.py) finds the edges, [`making_of/film.py`](../../making_of/film.py) draws them.

---

[← Map data](2-map-data.md) · [All steps](README.md) · [Low poly →](4-low-poly.md)
