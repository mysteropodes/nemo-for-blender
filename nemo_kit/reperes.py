"""Où l'on en est : la timeline du kit, son espace de travail, la compo, et comment After écrit une valeur"""
import bpy
from . import decor_marques, expr_notes, langue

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


CHINOIS = {"Layout": "布局", "Collection": "集合"}      # un projet né dans un Blender chinois garde ces noms, ouvert dans une autre langue


def usine(mot, sorte):
    """Les noms possibles d'un bloc de la scène de départ : en chinois, Blender traduit « Layout » et « Collection » eux-mêmes"""
    tr = bpy.app.translations
    return mot, tr.pgettext(mot, sorte), tr.pgettext(mot), CHINOIS.get(mot, mot)


def space3d():
    """L'espace « Layout » de Blender, celui de la 3D, ou None"""
    return next(filter(None, map(bpy.data.workspaces.get, usine("Layout", "WorkSpace"))), None)


def at_space(ws):
    return ws is not None and ws == space()


ROT, OPA = "rotation_euler", '["ak_opacite"]'


def gesture(*but):
    """Un geste est-il en cours ? Il tient des clés par la main : en ajouter, en retirer ou en trier une les déplace toutes en mémoire, et Blender plante.
    Le filtre de Kease écoute le clavier tant que sa liste est ouverte : ce n'est pas un geste, ni l'oreille d'une leçon, ni le choix des réglages à exposer, ni le titre d'effet sous la souris. but : débuts de noms à ignorer aussi"""
    wm = bpy.context.window_manager
    return wm is not None and any(not m.bl_idname.startswith(("KEASE_OT_group_filter", "AK_OT_fx_pick", "NEMO_KIT_OT_fx_pick", "AK_OT_fx_tire", "NEMO_KIT_OT_fx_tire", "NEMO_KIT_OT_parcours_ear", "NEMO_KIT_OT_expose_choisir", *but)) for w in wm.windows for m in w.modal_operators)


def backstage(scene):
    """Scène de travail des modes de fusion (fusion.py) ou d'une compo filmée : ce n'est pas une compo, et ses calques ne sont pas à cacher"""
    return "ak_effets" in scene or SHOT in scene or TRANCHE in scene or scene.name.startswith("Nemo Kit – tranche ")


def scenes(o):
    """Les compos où est ce calque, sans les scènes de travail"""
    return [s for s in o.users_scene if not backstage(s)]


def in_comp(scene=None):
    return bool((scene or bpy.context.scene).get("ak_compo"))


def is_3d(o):
    return bool(o.get("ak_3d") or o.get("ak_volume")) or o.type in {"CAMERA", "LIGHT", "ARMATURE"} or decor_marques.ailleurs(o)


RANG = 2                                                # valeur de « ak_3d » d'un calque passé en 3D sans quitter son rang ; les projets d'avant la 0.8.5 ont True, et gardent leur image


def range_3d(o):
    """Ce calque 3D garde-t-il son rang dans la pile, en plus de sa profondeur ? Une expression de position prend la place du rang"""
    return o.get("ak_3d") == RANG and not expr_notes.on(o, "location")


def en_pile(o):
    """La profondeur de ce calque suit-elle son rang dans la timeline ?"""
    return bool(o.get("ak_calque")) and (not o.get("ak_3d") or range_3d(o))


def ae(o, p):
    """Cette propriété s'affiche-t-elle en unités After ?"""
    return p in {"location", "scale", ROT} and in_comp()


def comps(o, p):
    """Indices visibles : X Y (et Z en 3D), une seule rotation en 2D."""
    if p == ROT:
        return [0, 1, 2] if is_3d(o) else [2]
    return [0, 1, 2] if is_3d(o) else [0, 1]


def bow(o, p, i):
    """Écart ajouté à la Position par une trajectoire courbe (voir traj.py). Le rang d'un calque 3D ne compte pas : son Z reste celui qu'on a réglé"""
    if i == 2 and range_3d(o) or decor_marques.ailleurs(o):
        return 0.0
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


def comp_view(context):
    """Dans la vue d'une compo, cadrée par sa caméra ?"""
    r = getattr(context.space_data, "region_3d", None)
    return in_comp(context.scene) and r is not None and r.view_perspective == "CAMERA"


def partout(context):
    """Les zones de toutes les fenêtres : la compo et la timeline peuvent être dans deux fenêtres différentes"""
    w, L = context.window, list(context.window_manager.windows)
    return [a for q in sorted(L, key=lambda q: q != w) for a in q.screen.areas]


LAISSEE = "show_driver_fallback_as_error"               # un réglage de Blender qui ne sert qu'à l'éditeur de pilotes : allumé sur une Dope Sheet, il dit qu'elle reste à Blender. Il s'enregistre avec le projet, zone par zone


def a_blender(sp):
    """L'utilisateur garde-t-il ici la Dope Sheet de Blender, même dans une compo ?"""
    return sp is not None and sp.type == "DOPESHEET_EDITOR" and getattr(sp.dopesheet, LAISSEE, False)


def voisine(context, genre, bon=None):
    """La compo (« VIEW_3D ») ou la timeline (« DOPESHEET_EDITOR »), dans cette fenêtre ou dans une autre : de quoi y agir par temp_override, ou None"""
    w, L = context.window, list(context.window_manager.windows)
    for q in sorted(L, key=lambda q: q != w):
        a = next((a for a in q.screen.areas if a.type == genre and not a_blender(a.spaces.active) and (bon is None or bon(a))), None)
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


TRANCHE = "ak_film_tranche"                             # sur la scène d'une tranche de sa pile (film_pile.py) : la scène qui filme
SHOT = "ak_film_de"                                     # sur une scène qui filme une compo posée (filmed.py) : le contrôle de celle-ci


def in_timeline(context):
    return bool(T()) and T().is_open(context)


OPACITY_NODE = "AK_Opacite"                             # nœuds : la lecture, puis « _pct » (de 0–100 à 0–1), puis « _mul »
