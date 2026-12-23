# Grey-box modules

The simple version of the scene, used for the 80-second animatic: massing and silhouettes only, no detail. It fixes the
schedule, plan and framing that the final-quality modules in `source/detail/` follow.

Each module is one file, `source/greybox/<name>.py`:

```python
NAME = '<name>'                 # same as the file name and the collection name
def build(scene): ...           # creates every object in geo.coll(NAME) and sets lifetimes with era.span
```

`source/build_animatic.py` assembles them and `source/render_frames.py` renders them:

```bash
blender -b --python source/build_animatic.py -- --modules kaaba,<name> --out cache/test_<name>.blend
blender -b cache/test_<name>.blend --python source/render_frames.py -- --stills 10,40 --res 480 --spp 6 --out cache/test_<name>
```

## Conventions

- Scene coordinates: metres, +X east, +Y north, +Z up, origin at the centre of the Ka'bah on the mataf floor (`lib/coords.py`).
  Terrain height: `lib.terrain.height(x, y)` (already 0 within the footprint of today's Haram).
- Time is in film seconds (`lib/era.py`). Lifetimes are set with
  `era.span(obj, t_in, t_out, mode_in='grow'|'rise'|'pop', mode_out='sink'|'drop'|'pop', dur_in, dur_out)`.
  The object origin must be at its base (all builders in `lib/geo.py` do this).
- The shared plan is in `lib/plan.py` (early open ground, Abbasid, Ottoman, Mas'a, Saudi stages); the city schedule is in
  `lib/citytime.py`. Modules take these values from there and do not keep their own numbers for the same things.
- Materials: `lib.mats.M('<name>')` (see PALETTE). A material needed by one module only is defined locally in that module.
- Many small parts with the same lifetime are joined into one object (`geo.join`) to keep the scene light.
  Target per module: fewer than 2,000 objects, build under 60 seconds.
- Deterministic: `random.Random(<fixed seed>)`.
- The rules of section 13 of `docs/BRIEF.md` apply: no text, no faces, the Ka'bah, Hijr and Maqam belong to the `kaaba`
  module only, and modern roads are not perfect rings.
