"""Les colonnes de gauche et de droite de l'onglet Motion : des éditeurs NLA dont on ne garde que le volet."""
import traceback
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import kease
from .style import BG, rgb

_handle = None
lieu = []                                              # rempli par docking : où est un onglet, faire revenir un volet caché
veille = []                                            # ce qui se vérifie deux fois par seconde : floating et docking s'inscrivent ici
elargit = []                                           # à faire quand un volet ne remplit plus sa zone
ouvert = []                                            # à faire quand un projet s'ouvre
edit = []                                              # à faire quand on entre dans Edit (vrai) ou qu'on en sort (faux)


def side_of(a):
    """Le nom du groupe de volets que montre cette zone : « L », « R », « G1 »… Dans un projet d'avant la 0.9, « L » est à gauche de la compo, « R » à droite, et une fenêtre détachée sait elle-même ce qu'elle montre"""
    screen = a.id_data
    if a.type != "NLA_EDITOR":
        return ""
    t = a.spaces.active.dopesheet.filter_text
    if len(t) > 1 and t[0] == "§":                     # le nom du groupe, écrit par zones.habille
        return t[1:]
    q = screen.get("ak_volet")
    if q in ("L", "R"):
        return q
    if a.spaces.active.show_region_header:
        return ""                                      # un vrai éditeur NLA
    v = max((q for q in screen.areas if q.type == "VIEW_3D"), key=lambda q: q.width * q.height, default=None)
    return "L" if v is None or a.x < v.x else "R"


def mode_edit(on):
    for f in edit:
        f(on)


def side(context):
    """« L » ou « R » dans une colonne de l'onglet Motion ; « » dans un éditeur NLA ordinaire."""
    return side_of(context.area) if context.area else ""


def show(context, category, where="L"):
    """Met un onglet devant, où que l'utilisateur l'ait rangé"""
    at = None
    if lieu:
        lieu[1](category)
        category, at = lieu[0](category)
    front(category, at or where)


def front(category, where):
    context = bpy.context
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            for r in a.regions if side_of(a) == where else ():
                if r.type == "UI":
                    try:
                        r.active_panel_category = category
                    except (TypeError, AttributeError):
                        pass                            # pas encore dessiné
                    r.tag_redraw()


def line(l, label="", lead=None, tail=None):
    """Une ligne des Propriétés, toujours sur la même grille : [bouton][nom] [valeurs] [bouton]. Rend la case des valeurs.
    lead et tail dessinent leur bouton ; sans eux la place reste vide, pour que tout tombe d'aplomb"""
    s = l.row(align=True).split(factor=.4, align=True)
    a, b = s.row(align=True), s.row(align=True)
    lead(a) if lead else a.label(text="", icon="BLANK1")
    a.separator(factor=.6)
    a.label(text=label, translate=False)
    v = b.row(align=True)
    b.separator(factor=.4)
    tail(b) if tail else b.label(text="", icon="BLANK1")
    return v


@bpy.app.handlers.persistent
def _redraw(*_a):
    """Ces éditeurs ne se redessinent pas seuls quand la sélection ou une valeur change."""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas if w.screen else ():
            if a.type == "NLA_EDITOR":
                a.tag_redraw()


def hidden(a):
    """Le volet ne tient plus dans la colonne (interface agrandie) : Blender le cache, et l'éditeur vide prend toute la place"""
    r = {q.type: q.width for q in a.regions}
    return a.spaces.active.show_region_ui and not a.spaces.active.show_region_header and r.get("WINDOW", 0) > max(4, a.width - 4)


_dits = set()                                          # erreurs déjà écrites dans la console


def _watch():
    """Deux fois par seconde : ce que floating et docking ont à vérifier"""
    try:
        kease.hook()
        for f in veille:
            f()
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:                    # rien à lister dans ces éditeurs : sans ça, un calque animé y ajoute un onglet « Edited Action »
                if a.type == "NLA_EDITOR" and a.spaces.active.dopesheet.show_scenes:
                    d = a.spaces.active.dopesheet
                    d.show_scenes, d.filter_text = False, d.filter_text if d.filter_text[:1] == "§" else "§"
    except Exception as e:                             # pendant un chargement, l'écran peut disparaître sous nos pieds : on repasse dans une demi-seconde
        if repr(e) not in _dits:
            _dits.add(repr(e))
            traceback.print_exc()
    return .5


@bpy.app.handlers.persistent
def _loaded(*_a):
    for f in ouvert:
        f()


def _cover():
    """Une colonne élargie à la main : fond uni à côté du volet, à la place des graduations de l'éditeur NLA"""
    c = bpy.context
    if side(c) and not c.space_data.show_region_header and c.region.width > 0:
        if c.region.width > 4:                          # on tire le bord de la zone : le volet doit suivre tout de suite, pas au prochain passage de la veille
            for f in elargit:
                if not bpy.app.timers.is_registered(f):
                    bpy.app.timers.register(f, first_interval=0)
        gpu.state.scissor_test_set(False)
        shader = gpu.shader.from_builtin("UNIFORM_COLOR")
        w, h = c.region.width, c.region.height
        shader.uniform_float("color", rgb(BG))
        batch_for_shader(shader, "TRI_FAN", {"pos": ((0, 0), (w, 0), (w, h), (0, h))}).draw(shader)


def show_controls(context):
    """Met « Effets » devant dans la colonne de gauche, comme le fait After à la pose d'un effet."""
    from .panes import show
    show(context, "Effets")


HOOKS = ("depsgraph_update_post", "frame_change_post", "undo_post", "redo_post", "load_post")


def register():
    global _handle
    if not bpy.app.background:
        for h in HOOKS:
            getattr(bpy.app.handlers, h).append(_redraw)
        bpy.app.handlers.load_post.append(_loaded)
        bpy.app.timers.register(_watch, first_interval=.5, persistent=True)
        _handle = bpy.types.SpaceNLA.draw_handler_add(_cover, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    for h in HOOKS:
        l = getattr(bpy.app.handlers, h)
        if _redraw in l:
            l.remove(_redraw)
    if _loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_loaded)
    if bpy.app.timers.is_registered(_watch):
        bpy.app.timers.unregister(_watch)
    if _handle:
        bpy.types.SpaceNLA.draw_handler_remove(_handle, "WINDOW")
        _handle = None
