# 1. Research

![Historic photographs, a tile and a satellite image](../images/step_1.jpg)

**What this step decides:** how big everything was, what it looked like, and how sure we can be.

The film covers about 1,400 years, and most of that time left no photographs. So the first result was not a picture but a document: the [historical brief](../BRIEF.md). It gives sizes for each era, from the height of the Ka'bah in 630 to the width of a wooden bay window in 1880, and marks every one:

| Mark | Meaning |
|---|---|
| **A** | Measured, official, or the same in several sources |
| **B** | Has a source, but it is approximate or the sources disagree |
| **C** | A reasoned estimate, because no good source was found |

The code reads these numbers as parameters, so a better source can replace an estimate without rebuilding a model by hand.

**What helped most**

- The [1880 photographs by Muhammad Sadiq Bey](../../refs/README.md) for the dense old town: four and five storeys, wooden bay windows, houses pressed against the mosque wall.
- Written descriptions by Burckhardt and Burton for the Ottoman mosque: 19 gates with 39 arches, seven minarets, and the small buildings in the courtyard.
- OpenStreetMap for the true direction of the Ka'bah. Its door wall faces northeast, not east as many simple plans show.

## The mistake that research caught

The first version of the Ottoman mosque was turned by 90 degrees: the long side ran north to south. Comparing it with paintings and the 1880 panorama showed that something was off, and the written measurements confirmed it. The mosque was rebuilt with its long side running east to west, with the right number of gates and minarets.

![First plan and corrected plan](../images/plan_fix.jpg)

## Limits

Many figures were read from summaries of sources, not from the original pages. The brief marks those, and [Accuracy](../ACCURACY.md) lists what is known, estimated or chosen.

**In the repository:** [`docs/BRIEF.md`](../BRIEF.md), [`docs/research/`](../research/), [`refs/`](../../refs/)

---

[← All steps](README.md) · [Map data →](2-map-data.md)
