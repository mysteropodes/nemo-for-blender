"""Valeurs affichées comme dans After : position en pixels depuis le coin haut gauche, échelle en %, rotation en tours + degrés."""
import math
import bpy
from bpy.props import BoolProperty, FloatProperty
from mathutils import Vector
from . import langue
from .comp import PX

_T = []                                                 # la timeline du kit : elle s'inscrit ici d'elle-même, voir timeline.py


def T():
    """La timeline du kit"""
    return _T[0]


SPACE, OLD_SPACE = "Motion", "After"                   # l'espace de travail du kit ; « After » jusqu'à la 0.5


def ours(ws):
    """Cet espace de travail vient-il du kit ? Marqué par lui, ou bâti comme le sien : des colonnes sans en-tête, ou la barre du viewer en bas"""
    if ws.get("ak_espace"):
        return True
    A = [a for s in ws.screens for a in s.areas]
    if any(a.type == "NLA_EDITOR" and a.spaces.active.show_region_ui and not a.spaces.active.show_region_header for a in A):
        return True
    return any(a.type == "DOPESHEET_EDITOR" for a in A) and any(r.type == "TOOL_HEADER" and r.alignment == "BOTTOM" for a in A if a.type == "VIEW_3D" for r in a.regions)


def space():
    """L'espace de travail du kit, ou None. Un espace que l'utilisateur a nommé pareil n'est pas le sien"""
    L = bpy.data.workspaces
    named = [w for w in (L.get(SPACE), L.get(OLD_SPACE)) if w]
    return next((w for w in named if ours(w)), None) or next((w for w in L if w.get("ak_espace")), None)


def at_space(ws):
    return ws is not None and ws == space()


def partout(context):
    """Les zones de toutes les fenêtres : la compo et la timeline peuvent être dans deux fenêtres différentes"""
    w, L = context.window, list(context.window_manager.windows)
    return [a for q in sorted(L, key=lambda q: q != w) for a in q.screen.areas]


def voisine(context, genre, bon=None):
    """La compo (« VIEW_3D ») ou la timeline (« DOPESHEET_EDITOR »), dans cette fenêtre ou dans une autre : de quoi y agir par temp_override, ou None"""
    w, L = context.window, list(context.window_manager.windows)
    for q in sorted(L, key=lambda q: q != w):
        a = next((a for a in q.screen.areas if a.type == genre and (bon is None or bon(a))), None)
        if a and (q == w or q.workspace == (w or L[0]).workspace):
            return {"window": q, "screen": q.screen, "area": a, "region": next(r for r in a.regions if r.type == "WINDOW")}
    return None


def dans_la_compo(context, op):
    """Rejoue une commande du kit dans la fenêtre où est la compo : c'est elle qui suivra la souris"""
    vue = voisine(context, "VIEW_3D")
    if vue is None:
        return {"CANCELLED"}
    with context.temp_override(**vue):
        return getattr(bpy.ops.nemo_kit, op)("INVOKE_DEFAULT")


ROT, OPA = "rotation_euler", '["ak_opacite"]'


def gesture(*but):
    """Un geste est-il en cours ? Il tient des clés par la main : en ajouter, en retirer ou en trier une les déplace toutes en mémoire, et Blender plante.
    Le filtre de Kease écoute le clavier tant que sa liste est ouverte : ce n'est pas un geste, ni l'oreille d'une leçon. but : débuts de noms à ignorer aussi"""
    wm = bpy.context.window_manager
    return wm is not None and any(not m.bl_idname.startswith(("KEASE_OT_group_filter", "AK_OT_fx_pick", "NEMO_KIT_OT_fx_pick", "NEMO_KIT_OT_parcours_ear", *but)) for w in wm.windows for m in w.modal_operators)


def backstage(scene):
    """Scène de travail des modes de fusion (fusion.py) : ce n'est pas une compo, et ses calques ne sont pas à cacher"""
    return "ak_effets" in scene or scene.name.startswith("Nemo Kit – tranche ")


def in_comp(scene=None):
    return bool((scene or bpy.context.scene).get("ak_compo"))


def is_3d(o):
    return bool(o.get("ak_3d") or o.get("ak_volume")) or o.type in {"CAMERA", "LIGHT", "ARMATURE"}


def box(o):
    """Le cadre d'un calque. Pour un dossier : celui de son contenu. Pour un dessin : celui de l'image affichée, que Blender ne remet pas à jour une fois les traits convertis"""
    if "ak_ctl" in o:
        from .precomp import box as whole
        return whole(o)
    if o.type == "FONT" and "AK Tracé" in o.modifiers:
        from .text_path import frame
        return frame(o) or [Vector(c) for c in o.bound_box]
    if o.type != "GREASEPENCIL":
        return [Vector(c) for c in o.bound_box]
    import numpy as np
    f, lo, hi = bpy.context.scene.frame_current, [], []
    for lay in o.data.layers:
        q = max((k for k in lay.frames if k.frame_number <= f), key=lambda k: k.frame_number, default=None)
        a = q.drawing.attributes.get("position") if q and not lay.hide else None
        if a is None or not len(a.data):
            continue
        v = np.empty(len(a.data) * 3, np.float32)
        a.data.foreach_get("vector", v)
        v, r = v.reshape(-1, 3), q.drawing.attributes.get("radius")
        w = np.full(len(v), .01, np.float32)
        if r is not None and len(r.data) == len(v):
            r.data.foreach_get("value", w)
        lo.append((v - w[:, None]).min(0))
        hi.append((v + w[:, None]).max(0))
    if not lo:
        return [Vector(c) for c in o.bound_box]
    a, b = np.min(lo, 0), np.max(hi, 0)
    return [Vector((float(x), float(y), float(z))) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])]


def ae(o, p):
    """Cette propriété s'affiche-t-elle en unités After ?"""
    return p in {"location", "scale", ROT} and in_comp()


def comps(o, p):
    """Indices visibles : X Y (et Z en 3D), une seule rotation en 2D."""
    if p == ROT:
        return [0, 1, 2] if is_3d(o) else [2]
    return [0, 1, 2] if is_3d(o) else [0, 1]


def _up(o):
    from .precomp import up
    return up(o)


def to_ae(o, p, i, v):
    r = bpy.context.scene.render
    if p == "location":
        if i == 0:
            return v * PX + (0 if _up(o) else r.resolution_x / 2)
        return -v * PX + (0 if _up(o) or i == 2 else r.resolution_y / 2)
    if p == "scale":
        return v * 100
    return math.degrees(v) * (1 if i == 0 else -1)


def from_ae(o, p, i, d):
    r = bpy.context.scene.render
    if p == "location":
        if i == 0:
            return (d - (0 if _up(o) else r.resolution_x / 2)) / PX
        return -(d - (0 if _up(o) or i == 2 else r.resolution_y / 2)) / PX
    if p == "scale":
        return d / 100
    return math.radians(d) * (1 if i == 0 else -1)


def bow(o, p, i):
    """Écart ajouté à la Position par une trajectoire courbe (voir traj.py)"""
    return o.delta_location[i] if p == "location" and (i < 2 or is_3d(o)) else 0.0


def point(t):
    """Un nombre écrit à la française : une virgule ; en anglais, un point"""
    return t if langue.EN else t.replace(".", ",")


def fr(v, n=1):
    s = f"{v:.{n}f}"
    return point(s[1:] if s.startswith("-") and not float(s) else s)


def show(p, v):
    if p == ROT:
        turns = int(v / 360)
        rest = v - turns * 360
        return f"{turns}x{'+' if rest >= -0.05 else ''}{fr(rest)}°"
    return fr(v) + (" %" if p == "scale" else "")


def set_value(o, p, i, d):
    vec = getattr(o, p)
    new = from_ae(o, p, i, d) - bow(o, p, i)
    from . import exprs
    if exprs.on(o, p):
        new = exprs.nudge(o, p, i, new)
        if p == "scale" and not o.ak_scale_free:
            b = exprs.base(o, p)
            for j in comps(o, p):
                if j != i:
                    exprs.nudge(o, p, j, b[j] * new / b[i] if abs(b[i]) > 1e-6 else new)
    if p == "scale" and not o.ak_scale_free:            # échelle liée : garde les proportions
        old = vec[i]
        k = new / old if abs(old) > 1e-6 else None
        for j in comps(o, p):
            vec[j] = vec[j] * k if k is not None else new
    else:
        vec[i] = new


def _key(o, p, i):
    t = T()
    if t:
        t.key_if_animated(bpy.context, o, p, i)


def _slider(p, i):
    def get(o):
        return to_ae(o, p, i, getattr(o, p)[i] + bow(o, p, i))

    def put(o, v):
        set_value(o, p, i, v)
        _key(o, p, i)
    return get, put


def _opa_get(o):
    return o.get("ak_opacite", 100.0)


def _opa_set(o, v):
    if T():
        T().prepare_opacity(o)
    from . import exprs
    o["ak_opacite"] = float(exprs.nudge(o, OPA, None, v) if exprs.on(o, OPA) else v)
    o.update_tag()
    _key(o, OPA, None)


FIELDS = {"ak_x": ("location", 0, "X"), "ak_y": ("location", 1, "Y"), "ak_z": ("location", 2, "Z"),
          "ak_sx": ("scale", 0, "Échelle X"), "ak_sy": ("scale", 1, "Échelle Y"), "ak_sz": ("scale", 2, "Échelle Z"),
          "ak_rx": (ROT, 0, "Rotation X"), "ak_ry": (ROT, 1, "Rotation Y"), "ak_r": (ROT, 2, "Rotation")}


def comp_view(context):
    """Dans la vue d'une compo, cadrée par sa caméra ?"""
    r = getattr(context.space_data, "region_3d", None)
    return in_comp(context.scene) and r is not None and r.view_perspective == "CAMERA"


def in_timeline(context):
    return bool(T()) and T().is_open(context)


def register():
    O = bpy.types.Object
    O.ak_opacity = FloatProperty(name="Opacité", get=_opa_get, set=_opa_set, min=0, max=100, precision=0, subtype="PERCENTAGE", options={"SKIP_SAVE"})
    O.ak_scale_free = BoolProperty(name="Dissocier X et Y", default=False)
    for name, (p, i, label) in FIELDS.items():
        g, s = _slider(p, i)
        setattr(O, name, FloatProperty(name=label, get=g, set=s, precision=1, step=100 if p != "scale" else 50, options={"SKIP_SAVE"}))


def unregister():
    for name in (*FIELDS, "ak_scale_free", "ak_opacity"):
        delattr(bpy.types.Object, name)
