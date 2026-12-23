"""Shared materials. Colours follow BRIEF section 7.
Usage: from lib.mats import M;  M('plaster')

MODE 'greybox' (default): plain materials for the animatic.
MODE 'final' (build_animatic.py --mats final): M(name) takes the detailed material from source/detail/materials.py
(function F(name)); names without a detailed version yet fall back to the plain material."""
import bpy

PALETTE = {   # name: (linear-ish sRGB base colour, roughness, emission)
    'rock':          ((0.33, 0.29, 0.24), 0.95, 0),     # diorite, raised at stage 3: at dusk the hills were almost black
    'sand':          ((0.55, 0.46, 0.34), 0.95, 0),
    'stone_dark':    ((0.24, 0.23, 0.21), 0.9, 0),
    'stone_yellow':  ((0.58, 0.48, 0.33), 0.85, 0),
    'plaster':       ((0.78, 0.74, 0.66), 0.85, 0),
    'mud':           ((0.45, 0.36, 0.26), 0.95, 0),
    'wood':          ((0.32, 0.22, 0.13), 0.8, 0),
    'marble':        ((0.86, 0.86, 0.84), 0.35, 0),
    'dome_white':    ((0.82, 0.81, 0.77), 0.7, 0),
    'saudi_stone':   ((0.74, 0.70, 0.62), 0.7, 0),
    'modern':        ((0.62, 0.60, 0.56), 0.75, 0),
    'modern_dark':   ((0.30, 0.31, 0.33), 0.5, 0),
    'asphalt':       ((0.12, 0.12, 0.12), 0.9, 0),
    'kiswah_stripe': ((0.42, 0.20, 0.16), 0.9, 0),
    'kiswah_white':  ((0.85, 0.84, 0.80), 0.9, 0),
    'kiswah_red':    ((0.45, 0.06, 0.05), 0.85, 0),
    'kiswah_black':  ((0.025, 0.025, 0.025), 0.7, 0),
    'gold':          ((0.75, 0.55, 0.20), 0.35, 0),
    'kaaba_stone':   ((0.30, 0.29, 0.27), 0.9, 0),
    'crowd_white':   ((0.80, 0.78, 0.74), 0.9, 0),
    'crowd_mixed':   ((0.40, 0.34, 0.28), 0.9, 0),
    'crowd_dark':    ((0.06, 0.06, 0.06), 0.9, 0),
    'pigeon':        ((0.36, 0.38, 0.42), 0.8, 0),
    'lamp_warm':     ((1.0, 0.78, 0.50), 0.5, 6.0),
    'lamp_green':    ((0.35, 1.0, 0.40), 0.5, 8.0),
    'water':         ((0.10, 0.14, 0.16), 0.1, 0),
}
_cache = {}
MODE = 'greybox'

def M(name):
    if MODE == 'final':
        try:
            from detail import materials as _final
        except ImportError:
            _final = None
        m = _final.F(name) if _final and hasattr(_final, 'F') else None
        if m is not None:
            return m
    if name in _cache and _cache[name].name in bpy.data.materials:
        return _cache[name]
    col, rough, emit = PALETTE[name]
    col = tuple(c ** 2.2 for c in col)     # the palette is written in sRGB, Blender uses linear
    m = bpy.data.materials.new('gb_' + name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = (*col, 1)
        b.inputs['Emission Strength'].default_value = emit
    m.diffuse_color = (*col, 1)
    _cache[name] = m
    return m
