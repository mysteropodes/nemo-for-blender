"""Un calque ne se voit que de son entrée à sa sortie, œil ouvert : dans la vue comme au rendu, en lecture, sans fenêtre et par script."""
import math
import bpy
from . import folders, precomp, tl_data
from .fx_comp import visibility
from .units import T, backstage

HID, LOOK = "ak_eclipse", "ak_aspect"                   # caché par la timeline ; affichage d'avant le fil de fer
RENDER, VIEW, MARK = 1, 2, 4                            # ce qu'elle a caché elle-même. Un ancien projet n'a que la marque 1 : elle vaut pour les deux
FREE = {"CAMERA", "LIGHT"}                              # jamais éteints par le solo d'un autre


def _undo(o):
    n = o[HID]
    n = n if isinstance(n, int) and n & MARK else RENDER | VIEW
    if n & RENDER and o.hide_render:
        o.hide_render = False
    if n & VIEW and o.hide_viewport:
        o.hide_viewport = False
    del o[HID]


def _solid(o):
    if LOOK in o:
        if o.display_type != o[LOOK]:
            o.display_type = o[LOOK]
        del o[LOOK]


def show_again(o):
    """Rend au calque l'affichage que la timeline lui avait pris ; un calque masqué par quelqu'un d'autre reste masqué"""
    if HID in o:
        _undo(o)
    _solid(o)


def _hide(o, picked):
    """Hors de l'image. Choisi, il reste en fil de fer dans la vue, pour qu'on puisse encore le retoucher"""
    if HID not in o:
        o[HID] = MARK | (0 if o.hide_render else RENDER) | (0 if o.hide_viewport else VIEW)
    if not o.hide_render:
        o.hide_render = True
    n = o[HID]
    if not n & MARK or n & VIEW:
        if o.hide_viewport == picked:
            o.hide_viewport = not picked
    if picked:
        if LOOK not in o:
            o[LOOK] = o.display_type
        if o.display_type != "WIRE":
            o.display_type = "WIRE"
    else:
        _solid(o)


def judge(scene):
    """f(calque) → (montré si l'on ne compte que l'œil, les solos et les dossiers masqués ; ses première et dernière images)"""
    inn, hid = precomp.inside(scene), folders.marked(scene, "ak_hide")
    within = set(inn.all_objects) if inn else None
    alone = {o for o in scene.objects if o and getattr(o, "ak_solo", False)} | folders.marked(scene, "ak_solo")
    first, last, homes = scene.frame_start, scene.frame_end, []

    def say(o):
        if precomp.LOW in o:                            # l'ombre d'un dossier suit le dossier
            if not homes:
                homes.append({precomp.ctl(c): c for c in scene.collection.children_recursive if precomp.ctl(c)})
            c = homes[0].get(o.parent)
            r = folders.span(c, scene) if c else None
            return r is not None and not c.ak_hide and o not in hid and (not alone or c.ak_solo or o in alone or any(x in alone for x in c.all_objects)) \
                and (within is None or o in within), r or (1, 0)
        on = o.ak_visible and o not in hid
        if on and o.type not in FREE:
            on = (not alone or o in alone) and (within is None or o in within)
        return on, (o.ak_entree, o.ak_sortie) if o.ak_duree else (first, last)
    return say


def refresh_visibility(scene, only=None):
    """Met chaque calque dans l'état que demande l'image courante. Rien ne s'écrit sans changement : la lecture doit rester légère"""
    from .folder_time import case, clock
    f, objs = math.floor(scene.frame_current_final + .5), list(scene.objects)      # la plus proche : pour dessiner l'image 10, le flou de mouvement passe par 9,75 et 10,25
    out, say, at = precomp.outside(scene, f), judge(scene), clock(scene, f)        # un dossier remappé a sa propre heure
    vl = bpy.context.view_layer if scene == bpy.context.scene else scene.view_layers[0]
    for o in objs if only is None else [o for o in only if o is not None and scene.objects.get(o.name) == o]:
        if o is None or precomp.is_ctl(o) or o.library:
            continue
        on, (a, b) = say(o)
        on = on and a <= (f if precomp.LOW in o else case(at(o))) <= b and o not in out
        if o.get("ak_adjust"):
            visibility(o, on)
        elif on:
            if HID in o or LOOK in o:
                show_again(o)
        else:
            _hide(o, o.select_get(view_layer=vl))


def show_all():
    """Kit éteint : tout ce que la timeline cachait revient"""
    for o in bpy.data.objects:
        if o.library is None and (HID in o or LOOK in o):
            show_again(o)


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    if backstage(scene):
        return
    refresh_visibility(scene)
    tl_data.complete_opacity(scene)


@bpy.app.handlers.persistent
def _opened(*_a):
    for s in bpy.data.scenes:
        if not backstage(s):
            refresh_visibility(s)


def _late():
    _opened()
    return None


def register():
    bpy.app.handlers.frame_change_pre.insert(0, _frame)     # avant switches, qui regarde ce qui est visible
    bpy.app.handlers.load_post.append(_opened)
    bpy.app.timers.register(_late, first_interval=.1)       # pendant l'activation, Blender interdit de toucher aux données


def unregister():
    for L, f in ((bpy.app.handlers.frame_change_pre, _frame), (bpy.app.handlers.load_post, _opened)):
        if f in L:
            L.remove(f)
    if bpy.app.timers.is_registered(_late):
        bpy.app.timers.unregister(_late)
    show_all()
