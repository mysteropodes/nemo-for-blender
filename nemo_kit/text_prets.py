"""Les animations de texte prêtes à l'emploi"""
import json
from . import fx, fx_pile
from .reperes import T
from .text_lu import KIND, PROPS, SPEC


# ---------------------------------------------------------------- animations prêtes à l'emploi
# nom, forme, propriétés, part du texte en mouvement (%), mélangé, [apparition seulement ?]
SOFT = 1
PRESETS = {
    "UP": ("Monte", SOFT, {"t_y": 90, "t_opacite": 0}, 45, 0), "FADE": ("Fondu", SOFT, {"t_opacite": 0}, 60, 0), "POP": ("Grossit", SOFT, {"t_ech": 0}, 40, 0),
    "TURN": ("Pivote", SOFT, {"t_y": 60, "t_rot": 35, "t_opacite": 0}, 45, 0), "SLIDE": ("Glisse", SOFT, {"t_x": -140, "t_opacite": 0}, 50, 0), "DROP": ("Tombe", SOFT, {"t_y": -160, "t_opacite": 0}, 40, 0),
    "TRACK": ("Se resserre", SOFT, {"t_approche": 60, "t_opacite": 0}, 100, 0), "TYPE": ("Machine à écrire", 0, {"t_opacite": 0}, 0, 0), "MIX": ("En désordre", SOFT, {"t_opacite": 0, "t_y": 40}, 35, 1),
    "WAVE": ("Vague", 3, {"t_y": -50}, 45, 0), "LIGHT": ("Couleur qui passe", 3, {"t_couleur": (1, .35, .05, 1)}, 45, 0), "SHAKE": ("Tremble", 0, {"t_x": 8, "t_y": 14, "t_rot": 6}, 0, 0)}


def set_use(o, i, keys):
    o[f"fx{i}_use"] = json.dumps([k for k in PROPS if k in keys])


def pose_keys(o, i, key, pts, soft):
    p = fx_pile.path(i, key)
    for f, v in pts:
        o[fx_pile.prop(i, key)] = float(v)
        o.keyframe_insert(p, frame=f)
    for fc in T().curves_for(o, p):
        ks = fc.keyframe_points
        for k in ks:
            k.interpolation = "BEZIER" if soft else "LINEAR"
        if soft and len(ks) == 2:                       # part franchement, se pose longuement
            (x0, y0), (x1, y1) = ks[0].co, ks[1].co
            for k in ks:
                k.handle_left_type = k.handle_right_type = "FREE"
            ks[0].handle_right, ks[0].handle_left = (x0 + (x1 - x0) * .25, y0 + (y1 - y0) * .3), (x0 - 1, y0)
            ks[1].handle_left, ks[1].handle_right = (x1 - (x1 - x0) * .55, y1), (x1 + 1, y1)
        fc.update()


def units_of(o, by):
    s = o.data.body
    return max(1, len(s) if by == 0 else len(s.split()) if by == 1 else len(s.splitlines()))


def animate(context, o, style, by=0, out=False):
    """Pose un animateur avec ses clés de Décalage (ou de Début), à partir de la tête de lecture"""
    scene, t = context.scene, T()
    name, shape, props, part, rand = PRESETS[style]
    i = fx.add(context, o, KIND)
    if i is None:
        return None
    o[f"fx{i}_by"], o[f"fx{i}_rand"] = by, rand
    set_use(o, i, props)
    for k, v in props.items():
        fx.set_param(o, i, SPEC[k], v)
    n, fps = units_of(o, by), scene.render.fps / (scene.render.fps_base or 1)
    f = scene.frame_current
    if style == "SHAKE":
        o[f"fx{i}_sel"], o[f"fx{i}_shape"], keyed = 1, 0, []
    elif style == "TYPE":
        d = max(2, round(n * fps / 14))                 # quatorze lettres par seconde
        o[f"fx{i}_shape"], keyed = 0, ["t_fin" if out else "t_debut"]
        pose_keys(o, i, keyed[0], [(f, 0), (f + d, 100)], False)
    else:
        o[f"fx{i}_shape"], keyed = 2 if out and shape == SOFT else shape, ["t_decalage"]
        fx.set_param(o, i, SPEC["t_fin"], part)
        if shape == SOFT:
            fx.set_param(o, i, SPEC["t_bas"], 100)
            fx.set_param(o, i, SPEC["t_haut"], 20)
        else:
            fx.set_param(o, i, SPEC["t_haut"], 60)
            fx.set_param(o, i, SPEC["t_bas"], 60)
        d = round((min(1.8, .7 + .035 * n) if n > 1 else .6) * fps)
        pose_keys(o, i, "t_decalage", [(f, -part), (f + d, 100)], shape == SOFT and not out)
    fx.save(o, fx_pile.stack(o))
    if t:
        t.show(o, {fx_pile.path(i, k) for k in keyed or ["t_quantite"]} | set(t.shown(o)))
        t.redraw()
    scene.frame_set(f)
    return i
