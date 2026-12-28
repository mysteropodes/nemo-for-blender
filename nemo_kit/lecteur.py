"""La partie « Blender sans Nemo Kit » de la vue : sans_kit.py la met bout à bout avec les formules de fusion_modes.py et la vue de fusion.py, et range
le tout en clair dans le projet. Rien n'y est écrit deux fois. Ces quelques lignes tiennent lieu du reste du kit ; dans le kit, elles ne servent pas."""
import bpy
from .blending import ITEMS
from .curves import mark
from .decor_marques import FOND, MARQUE, MONDE, du, est
from .dossiers_lus import tree
from .fusion_ecran import _turn
from .fusion_modes import glsl
from .fusion_ordre import ASIDE, SCREEN, TURN, wanted, world
from .fusion_vue import _frame, _seen, _undone, _watch

FLAG, ROOT, RUN = "ak_sans", "ak_lecteur", "nemo_kit_lecteur"      # sur la compo : la vue de Blender approche les modes ; ce qui demande l'autorisation ; déjà en route
LOW, EDGE, INDEX = "ak_dessous", "ak_cadre", "ak_index_noms"
FILM, SHEET, SHOT = "ak_filme", "ak_feuille", "ak_film_de"       # une compo montrée par sa caméra (filmed.py)


# ---------------------------------------------------------------- à la place du kit
def in_comp(scene=None):
    return bool((scene or bpy.context.scene).get("ak_compo"))


def inner(o):
    return "ak_ctl" in o or LOW in o or EDGE in o


def shots(scene):
    """Ce que contiennent les compos filmées : seule leur feuille se dessine"""
    return {o for c in scene.collection.children_recursive if c.get("ak_ctl") and FILM in c["ak_ctl"] for o in c.all_objects}


def effects(o):
    """Les effets d'un calque sont déjà montés dans sa scène à part : il suffit de savoir qu'il en a"""
    return [(0, "", True)] if any(s.get(ASIDE) == o for s in bpy.data.scenes) else []


def arranged(scene):
    """L'arbre des calques. Si leur ordre change en route, c'est leur hauteur du moment qui le dit"""
    def high(n):
        return max(map(high, n[2]), default=-1e6) if n[0] == "COLL" else world(n[1]).translation.z

    def walk(ns):
        rest = iter(sorted((n for n in ns if "ak_adjust" not in n[1]), key=high, reverse=True))
        return [n if n[0] == "OBJ" else [*n[:2], walk(n[2])] for n in (n if "ak_adjust" in n[1] else next(rest) for n in ns)]
    return walk(tree(scene)) if INDEX in scene else tree(scene)


class folders:
    tree = staticmethod(tree)


class index:
    arranged, moving, used = staticmethod(arranged), staticmethod(lambda s: INDEX in s), staticmethod(lambda s: INDEX in s)


class modes:
    glsl = staticmethod(glsl)


class decor:                                            # la scène 3D d'une compo : ses marques et son calque
    MARQUE, MONDE, FOND, est, du = MARQUE, MONDE, FOND, staticmethod(est), staticmethod(du)


decor_marques = decor


class curves:                                           # de quoi reconnaître un calque d'effets dont l'image à part est encore bonne
    mark = staticmethod(mark)


class fx_comp:
    turn, late, layer = 0, staticmethod(lambda s: False), staticmethod(lambda net, o, fx, img, *a: img)


# ---------------------------------------------------------------- mise en route, seulement si Blender y est autorisé
def comps():
    return [s for s in bpy.data.scenes if in_comp(s) and wanted(s)]


def _drop(_s):
    """La scène à part d'un calque d'effets : ici, personne ne saurait la refaire"""


def _near():
    """La vue exacte est celle de la caméra : quand aucune fenêtre ne la montre, les matières continuent d'approcher"""
    return 0.0 if any(a.type == "VIEW_3D" and a.spaces.active.region_3d.view_perspective == "CAMERA" for w in bpy.context.window_manager.windows for a in w.screen.areas) else 1.0


def _tune(v=None):
    for s in bpy.data.scenes:
        if FLAG in s:
            s[FLAG] = _near() if v is None else v


def _draw():
    if bpy.context.scene.get(FLAG, _near()) != _near() and not bpy.app.timers.is_registered(_tune):
        bpy.app.timers.register(_tune, first_interval=.01)
    _seen()


def _state(on):
    """on : la vue fond elle-même. Sinon, comme dans le fichier : les matières approchent, et le lecteur attend une autorisation"""
    _tune(None if on else 1.0)
    for s in bpy.data.scenes:
        d = s.animation_data and s.animation_data.drivers.find(f'["{ROOT}"]')
        if d:
            d.mute = on
    if not on:
        for o in bpy.data.objects:
            if SCREEN in o:
                o.hide_viewport = True


@bpy.app.handlers.persistent
def _before(*_a):
    _state(False)


@bpy.app.handlers.persistent
def _after(*_a):
    _state(True)
    _frame(bpy.context.scene)


@bpy.app.handlers.persistent
def _stop(*_a):
    """Un autre fichier s'ouvre : il n'a rien autorisé"""
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    k = bpy.app.driver_namespace.pop(RUN, None)
    if k:
        bpy.types.SpaceView3D.draw_handler_remove(k, "WINDOW")
        del bpy.types.Material.ak_mode, bpy.types.Collection.ak_mode, bpy.types.Object.ak_ordre


HOOKS = (("depsgraph_update_post", _watch), ("frame_change_post", _frame), ("undo_post", _undone), ("redo_post", _undone), ("save_pre", _before), ("save_post", _after), ("save_post_fail", _after), ("load_pre", _stop))


def _start():
    if RUN in bpy.app.driver_namespace or hasattr(bpy.types.Material, "ak_mode") or bpy.app.background or bpy.app.version < (5, 3):       # déjà là, ou Nemo Kit est installé
        return
    for k in (bpy.types.Material, bpy.types.Collection):
        k.ak_mode = bpy.props.EnumProperty(name="Mode de fusion", items=ITEMS)
    bpy.types.Object.ak_ordre = bpy.props.IntProperty()
    for s in bpy.data.scenes:
        if s.get(ASIDE):
            s[TURN] = _turn(s[ASIDE])
    _state(True)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    bpy.app.driver_namespace[RUN] = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
    _frame(bpy.context.scene)
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


def voir():
    """Appelé par le pilote de la compo : on ne change rien pendant que Blender calcule, un minuteur s'en charge"""
    if RUN not in bpy.app.driver_namespace and not bpy.app.timers.is_registered(_start):
        bpy.app.timers.register(_start, first_interval=.01)
    return 1.0


if __name__ == "__main__":
    voir()
