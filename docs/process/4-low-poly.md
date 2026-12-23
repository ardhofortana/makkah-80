# 4. Low poly

![The Ottoman courtyard as simple boxes](../images/step_4.jpg)

**What this step decides:** the camera path, the order of the eras and the timing of every change.

Before anything was detailed, the whole film was built from plain boxes and rendered as a small video. In this form a change to the camera takes minutes, not days. Four versions were made before the timing was locked.

![Second 46.5 in boxes and in the final film](../images/compare_46.jpg)

## How the eras work

Every object stores the second it appears and the second it leaves. One shared piece of code plays the change: rising from the ground, sinking, or unrolling like cloth. The camera never cuts, so each era has to be built around the previous one while both are visible.

## Problems and solutions

- **The camera jumped.** In the first version the speed changed suddenly at every key position. The path was rebuilt so that speed carries over from one position to the next, and the camera slows down where it turns.
- **The Ka'bah was hidden behind houses at seconds 42 to 49.** The camera was raised to 105–150 metres. A script then shot rays from the camera to the Ka'bah in every frame to check that it stays visible.
- **The last shot had too little sky.** The camera was lowered from 777 to 600 metres and tilted up. The sky grew from about 15% to 36% of the picture height, and the Clock Tower now stands against it.

![The ending before and after the camera change](../images/ending_camera.jpg)

Later, five seconds were added at the end: a slow turn to the left around the city.

**In the repository:** [`source/greybox/`](../../source/greybox/) has the simple version of every part, [`source/lib/camera.py`](../../source/lib/camera.py) the camera path, [`docs/ANIMATIC.md`](../ANIMATIC.md) the notes. All versions are in the [gallery](../../gallery/README.md).

---

[← Sketch](3-sketch.md) · [All steps](README.md) · [Detailed model →](5-detailed-model.md)
