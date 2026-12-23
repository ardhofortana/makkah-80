"""physika_fx: houses at the edge of the Umar wave collapse slowly and dustily (8.0-8.4 s; BRIEF year table "8-10 | 638").

Exists only in detail; runs after the early module (--modules order). Touches ONLY objects with physika='runtuh_debu' [collapse with dust]
(rumah_umar_*) and the walking furnishings perabot_umar_* near them. Ka'bah, Hijr, Maqam, kiswah never get
physika / fracture / rigid body components (filtered by name + the kaaba/kiswah collections; piece distance to them is logged).

Flow (core in physika_fx_core.py, bake in physika_fx_bake.py):
  1. Collect 23 houses + furnishings, per-house quality class from the film camera (near/far/off), the ground around each house
     (heightfield from tanah_detail) and neighbouring buildings still standing (passive colliders).
  2. Hash all inputs (mesh, matrices, parameters, bake code, physika version, quality) ->
     cache/bake/physika_fx/<quality>-<hash>/. If missing: input.blend + params.json are written and then a second Blender
     is run (physika_fx_bake.py; 2 threads for draft, all cores for final). A file lock prevents two builds
     from baking the same hash at once. Deterministic (seed 638).
  3. Bake: each house is merged (boolean Manifold), hollowed, Voronoi-fractured inside the material; rigid bodies + breakable
     Fixed bonds; pieces stay still until their release time: the roof falls from the centre into the cavity, the wall feet sink,
     the upper parts slump outward/inward into a low mound. physika v.smoke (dust) per visible house,
     v.bake(). Motion (location + quaternion per frame), piece meshes and the dust VDB sequence are stored in the cache.
  4. Install: the intact house uses 'physika_fx_*' material copies (object coords/object random/island random replaced by the
     pfx_rest/pfx_rnd/pfx_isl attributes carried by the pieces) so that the swap to pieces at frame t_collapse does not pop.
     The original furnishings are hidden, replaced by identical real objects from frame 1. Cut faces: mudbrick / dry stone
     material, cavity: mud (detail palette if present). Dust: Volume object (VDB sequence, CLIP), ground colour, broken up by soft
     3D noise, carried by the fog wind (look.json), fading over 9.9-11.8 s, and masked to zero within 2 m of Ka'bah/Hijr/
     Maqam (full from 7 m). The rubble sinks era-style over 9.8-11.1 s; pieces that the Umar wall would pass through
     (grows 8.5-9.6) sink earlier. Momentary jumps from simulation contacts are damped (max. 0.42 m and 22 degrees
     per frame) so that the collapse stays soft and motion blur clean.
The rigid body/smoke range exists only inside the bake (frames 191-299); the film scene holds only transform keys.
Dust rendering: scene.cycles.volume_biased = True (ray-marching; the dust is the only volume in the film; the default
null scattering is 20-25x slower), 0.5 m world-space step, volume clipping cut-off (dust < 0.0025/m = empty),
half precision. The look chain's haze uses Denoising Depth on volume pixels (pipeline/look/comp.py).

Environment:
  PHYSIKA_FX_QUALITY=draft|final   (default draft)
  PHYSIKA_FX_BAKE=0                do not bake if the cache is missing (houses still go down era-style as in the grey-box)
  PHYSIKA_FX_STRICT=1              errors are raised (default: logged, scene left as without this module)
  PHYSIKA_FX_CACHE=dir             other cache root;  PHYSIKA_FX_ONLY=name,...  only certain houses (testing)
  PHYSIKA_FX_THREADS=n             bake thread limit (default: draft 2, final all cores); not part of the hash
  PHYSIKA_FX_KEEP=1                keep physika's bake.blend in the cache directory (debug)
"""
import os
import traceback

NAME = 'physika_fx'


def build(scene):
    from lib import geo
    try:
        from detail import physika_fx_core as core
        core.build(scene)
    except Exception:
        if os.environ.get('PHYSIKA_FX_STRICT') == '1':
            raise
        print('[physika_fx] FAILED, scene left without the physika collapse:', flush=True)
        for line in traceback.format_exc().rstrip().splitlines():
            print('[physika_fx]   ' + line, flush=True)
        geo.coll(NAME)
