"""Les colonnes de gauche et de droite de l'onglet Motion : des éditeurs NLA dont on ne garde que le volet."""
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import kease
from .style import BG, rgb

_handle = None


def side_of(a):
    """« L » ou « R » : la colonne est à gauche ou à droite du viewer. Dans une fenêtre détachée, c'est la fenêtre qui le sait."""
    screen = a.id_data
    if a.type != "NLA_EDITOR":
        return ""
    q = screen.get("ak_volet")
    if q in ("L", "R") or isinstance(q, str) and q.startswith("F:"):       # « F:onglet » : une fenêtre qui ne montre que cet onglet
        return q
    if a.spaces.active.show_region_header:
        return ""                                      # un vrai éditeur NLA
    v = max((q for q in screen.areas if q.type == "VIEW_3D"), key=lambda q: q.width * q.height, default=None)
    return "L" if v is None or a.x < v.x else "R"


def side(context):
    """« L » ou « R » dans une colonne de l'onglet Motion ; « » dans un éditeur NLA ordinaire."""
    return side_of(context.area) if context.area else ""


def show(context, category, where="L"):
    """Met un onglet devant, où que l'utilisateur l'ait rangé"""
    from . import docking
    docking.reveal(category)
    category, at = docking.home(category)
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


def beside(screen, a, kind="VIEW_3D", left=None):
    """La zone juste à côté, si elle a exactement la même hauteur (à droite de `a` pour left=True)"""
    for v in screen.areas:
        if v.type == kind and v != a and abs(v.y - a.y) < 3 and abs(v.height - a.height) < 3:
            if left is not False and abs(v.x - a.x - a.width) < 24 or left is not True and abs(a.x - v.x - v.width) < 24:
                return v
    return None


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


def _widen(w, screen, a):
    """Prend au viewer la bande qui manque à la colonne ; la bande est jointe au passage suivant. Faux si le viewer deviendrait trop étroit"""
    k, left = bpy.context.preferences.system.ui_scale, side_of(a) == "L"
    v = beside(screen, a, left=left)
    more = max(310 * k - a.width, 24 * k)
    if v is None or v.width - more < 320 * k:
        return False
    old = {q.as_pointer() for q in screen.areas}
    with bpy.context.temp_override(window=w, screen=screen, area=v, region=next(r for r in v.regions if r.type == "WINDOW")):
        bpy.ops.screen.area_split("EXEC_DEFAULT", direction="VERTICAL", factor=more / v.width if left else 1 - more / v.width)
    new = next((q for q in screen.areas if q.as_pointer() not in old), None)
    if new is None:
        return False
    _gain[:] = [new.as_pointer(), v.as_pointer(), a.as_pointer()]        # laquelle des deux est la bande : on le saura une fois placées
    return True


def _give(w, screen):
    """Donne à la colonne la bande détachée du viewer"""
    A = {q.as_pointer(): q for q in screen.areas}
    if not all(p in A for p in _gain):
        return False
    one, two, a = (A[p] for p in _gain)
    _gain.clear()
    strip = min(one, two, key=lambda q: abs(q.x + q.width / 2 - a.x - a.width / 2))
    y = a.y + a.height // 2
    with bpy.context.temp_override(window=w, screen=screen, area=a):
        bpy.ops.screen.area_join("EXEC_DEFAULT", source_xy=(a.x + a.width // 2, y), target_xy=(strip.x + strip.width // 2, y))
    return True


_gain = []                                             # bande prise au viewer, l'autre moitié du viewer, la colonne à élargir
_strip = []                                            # bandes détachées, à donner au viewer au passage suivant


def fit():
    """Le volet garde sa largeur quand la colonne s'élargit (fenêtre agrandie, projet venu d'un autre écran) et laisse voir l'éditeur NLA à côté.
    On détache cette bande, puis on la donne au viewer ; rend True tant qu'il reste une étape, Blender ne plaçant les zones qu'au dessin suivant.
    (Déplacer simplement le bord est refusé tant que la souris est au-dessus d'une zone.)"""
    for w in bpy.context.window_manager.windows:
        screen = w.screen
        if screen.show_fullscreen:
            continue
        if _gain and _give(w, screen):
            return True
        for strip in [a for a in screen.areas if a.as_pointer() in _strip]:
            for left in (True, False):
                v = beside(screen, strip, left=left)
                if v:
                    _strip.clear()
                    y = strip.y + strip.height // 2
                    with bpy.context.temp_override(window=w, screen=screen, area=v):
                        bpy.ops.screen.area_join("EXEC_DEFAULT", source_xy=(v.x + v.width // 2, y), target_xy=(strip.x + strip.width // 2, y))
                    return True
        cols = sorted((a for a in screen.areas if a.type == "NLA_EDITOR"), key=lambda a: a.x)
        if w.parent or len(cols) > 2:
            continue
        for a in cols:
            if hidden(a) and _widen(w, screen, a):
                return True
        for a in cols:
            left = side_of(a) == "L"
            ui = next((r for r in a.regions if r.type == "UI"), None)
            gap = a.width - ui.width if ui and ui.width > 1 and not a.spaces.active.show_region_header else 0
            if gap < 60 or ui.width < 200 * bpy.context.preferences.system.ui_scale or not beside(screen, a, left=left):   # trop mince pour être détachée, ou colonnes redécoupées par l'utilisateur
                continue
            keep, old = (ui.width + 3) / a.width, {q.as_pointer() for q in screen.areas}
            with bpy.context.temp_override(window=w, screen=screen, area=a, region=ui):
                bpy.ops.screen.area_split("EXEC_DEFAULT", direction="VERTICAL", factor=keep if left else 1 - keep)
            new = [q for q in screen.areas if q.as_pointer() not in old]
            if new:
                _strip[:] = [new[0].as_pointer(), a.as_pointer()]      # laquelle est la bande : on le saura une fois placées
                return True
    _strip.clear()
    _gain.clear()
    return False


_seen = {}                                             # fenêtre : (écran, largeur, échelle d'interface) pour lesquels les colonnes sont déjà calées


def reset():
    _seen.clear()


def _watch():
    """Cale les colonnes à l'ouverture et quand la fenêtre change de taille ; une colonne élargie à la main, elle, reste comme on l'a mise."""
    try:
        kease.hook()
        from . import floating
        floating.hold()
        floating.keep_scene()
        from . import docking
        docking.watch()
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:                    # rien à lister dans ces éditeurs : sans ça, un calque animé y ajoute un onglet « Edited Action »
                if a.type == "NLA_EDITOR" and a.spaces.active.dopesheet.show_scenes:
                    d = a.spaces.active.dopesheet
                    d.show_scenes, d.filter_text = False, "§"
        k = bpy.context.preferences.system.ui_scale
        now = {w.as_pointer(): (w.screen.name, w.width, k) for w in bpy.context.window_manager.windows}
        if now != _seen:
            _seen.clear()
            _seen.update(now)
            bpy.app.timers.register(_fit_once, first_interval=.3)      # les largeurs ne sont connues qu'après le dessin
    except Exception:
        pass                                           # pendant un chargement
    return .5


def _fit_once():
    try:
        if fit():
            return .12
        from . import floating
        floating.widen()
    except RuntimeError:
        _strip.clear()
        _gain.clear()                                  # fenêtre pas prête : au prochain changement de taille


@bpy.app.handlers.persistent
def _loaded(*_a):
    from . import floating
    floating.forget()
    _seen.clear()


def _cover():
    """Une colonne élargie à la main : fond uni à côté du volet, à la place des graduations de l'éditeur NLA"""
    c = bpy.context
    if side(c) and not c.space_data.show_region_header and c.region.width > 0:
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
    for f in (_watch, _fit_once):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    if _handle:
        bpy.types.SpaceNLA.draw_handler_remove(_handle, "WINDOW")
        _handle = None
