"""Un calque ne se voit que de son entrée à sa sortie, œil ouvert : dans la vue comme au rendu, en lecture, sans fenêtre et par script."""
import math
import threading
import bpy
from . import decor_marques, dossier, dossiers_lus, finesse, jeu, precomp, tl_data
from .fx_comp import visibility
from .reperes import backstage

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
    if jeu.VIEW in o:
        jeu.montre(o)
    if HID in o:
        _undo(o)
    _solid(o)


def _wire(o):
    if LOOK not in o:
        o[LOOK] = o.display_type
    if o.display_type != "WIRE":
        o.display_type = "WIRE"


def _guide(o):
    """Dans la vue, jamais au rendu"""
    if HID in o and (not o[HID] & MARK or o[HID] & VIEW) or LOOK in o:
        show_again(o)
    if HID not in o:
        o[HID] = MARK | (0 if o.hide_render else RENDER)
    if not o.hide_render:
        o.hide_render = True


def _hide(o, picked):
    """Hors de l'image. Choisi, il reste en fil de fer dans la vue, pour qu'on puisse encore le retoucher"""
    picked = picked and not decor_marques.est(o)        # une scène 3D n'a pas de fil de fer : elle s'éteint tout à fait
    if HID not in o:
        o[HID] = MARK | (0 if o.hide_render else RENDER) | (0 if o.hide_viewport else VIEW)
    elif o[HID] & MARK and not o[HID] & VIEW and not o.hide_viewport:       # c'était un calque guide, encore dans la vue
        o[HID] |= VIEW
    if not o.hide_render:
        o.hide_render = True
    n = o[HID]
    if not n & MARK or n & VIEW:
        if o.hide_viewport == picked:
            o.hide_viewport = not picked
    _wire(o) if picked else _solid(o)


def _drawing(o, on, guide, aside, vl):
    """Un calque d'un jeu de dessins : ses pilotes le cachent, la timeline leur dit seulement ce qu'elle en veut"""
    jeu.dit(o, on, guide, not aside and o.select_get(view_layer=vl), aside)
    if not aside:
        if HID in o:
            del o[HID]
        _fil(o)


def _fil(o):
    """Choisi, un dessin qui n'est pas celui du moment reste dans la vue, en fil de fer"""
    _wire(o) if jeu.tenu(o) else _solid(o)


def _printed(o, on):
    """Dans le fil d'un rendu : ce que le rendu regarde, et rien d'autre. La sélection et l'affichage de la vue servent à la fenêtre au même moment, y toucher fait tomber Blender ; _after les remet à la fin"""
    if on:
        if HID in o and o.hide_render and (not o[HID] & MARK or o[HID] & RENDER):
            o.hide_render = False
    else:
        if HID not in o:
            o[HID] = MARK | (0 if o.hide_render else RENDER)
        if not o.hide_render:
            o.hide_render = True


def guides(scene):
    """{calque guide: dans la vue ?}. Comme dans After, un guide ne se voit que dans sa propre compo : celui d'un dossier, quand ce dossier est ouvert seul"""
    out, every = {}, scene.collection.children_recursive
    if not any(o and o.ak_guide for o in scene.objects) and not any(c.ak_guide for c in every):
        return out
    inn = dossier.inside(scene)
    home = inn or scene.collection

    def walk(c, up):
        for o in c.objects:
            if o.ak_guide or up is not None:
                out[o] = c == home and up is not False if o.ak_guide else up
        for k in c.children:
            if inn and (k == inn or inn in k.children_recursive):
                walk(k, None)                           # vu de l'intérieur, un dossier guide est une compo comme une autre
            else:
                walk(k, c == home and up is not False if k.ak_guide else up)
    walk(scene.collection, None)
    return out


def judge(scene):
    """f(calque) → (montré si l'on ne compte que l'œil, les solos, les guides et les dossiers masqués ; ses première et dernière images). f.guides : ceux qui ne se rendent pas"""
    inn, hid = dossier.inside(scene), dossiers_lus.marked(scene, "ak_hide")
    within = set(inn.all_objects) if inn else None
    alone = {o for o in scene.objects if o and getattr(o, "ak_solo", False)} | dossiers_lus.marked(scene, "ak_solo")
    first, last, homes, G = scene.frame_start, scene.frame_end, [], guides(scene)

    def look(o):
        if dossier.LOW in o:                            # l'ombre d'un dossier suit le dossier
            if not homes:
                homes.append({dossier.ctl(c): c for c in scene.collection.children_recursive if dossier.ctl(c)})
            c = homes[0].get(o.parent)
            r = dossiers_lus.span(c, scene) if c else None
            return r is not None and not c.ak_hide and o not in hid and (not alone or c.ak_solo or o in alone or any(x in alone for x in c.all_objects)) \
                and (within is None or o in within), r or (1, 0)
        on = o.ak_visible and o not in hid
        if on and o.type not in FREE:
            on = (not alone or o in alone) and (within is None or o in within)
        return on, (o.ak_entree, o.ak_sortie) if o.ak_duree else tuple(o.get("ak_cp_bornes") or (first, last))

    def say(o):
        on, r = look(o)
        return on and G.get(o) is not False, r
    say.guides = G
    return say


def refresh_visibility(scene, only=None):
    """Met chaque calque dans l'état que demande l'image courante. Rien ne s'écrit sans changement : la lecture doit rester légère"""
    from .temps_lecture import case, clock
    f, objs = math.floor(scene.frame_current_final + .5), list(scene.objects)      # la plus proche : pour dessiner l'image 10, le flou de mouvement passe par 9,75 et 10,25
    out, say, at = precomp.outside(scene, f), judge(scene), clock(scene, f)        # un dossier remappé a sa propre heure
    aside = threading.current_thread() is not threading.main_thread()
    vl = None if aside else bpy.context.view_layer if scene == bpy.context.scene else scene.view_layers[0]
    for o in objs if only is None else [o for o in only if o is not None and scene.objects.get(o.name) == o]:
        if o is None or dossier.is_ctl(o) or o.library:
            continue
        on, (a, b) = say(o)
        on = on and a <= (f if dossier.LOW in o else case(at(o))) <= b and o not in out
        if jeu.VIEW in o:
            _drawing(o, on, o in say.guides and (_render[0] or not o.get("ak_adjust")), aside, vl)
        elif o.get("ak_adjust"):
            if finesse.MARQUE in scene and o.ak_duree and at(o) == f and o not in out:
                on = say(o)[0]                          # ses nœuds suivent déjà son entrée et sa sortie (fx_comp.present) ; écrites ici pendant un export, elles arrivent une image trop tard
            visibility(o, on and not (_render[0] and o in say.guides))
        elif aside:
            _printed(o, on and o not in say.guides)
        elif on and o in say.guides:
            _guide(o)
        elif on:
            if HID in o or LOOK in o:
                show_again(o)
        else:
            _hide(o, o.select_get(view_layer=vl))


def show_all():
    """Kit éteint : tout ce que la timeline cachait revient"""
    for o in bpy.data.objects:
        if o.library is None and (HID in o or LOOK in o or jeu.VIEW in o):
            show_again(o)
            jeu.libre(o)


_render = [False]                                       # un calque d'effets n'a qu'un interrupteur : guide, il s'éteint le temps du rendu


@bpy.app.handlers.persistent
def _before(scene, *_a):
    _render[0] = True
    if not backstage(scene) and guides(scene):
        refresh_visibility(scene)


@bpy.app.handlers.persistent
def _after(scene, *_a):
    def back(s=scene.name):
        _render[0] = False
        if s in bpy.data.scenes and not backstage(bpy.data.scenes[s]):
            refresh_visibility(bpy.data.scenes[s])
    back() if bpy.app.background else bpy.app.timers.register(back, first_interval=.05)      # hors du fil du rendu


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    if backstage(scene):
        return
    refresh_visibility(scene)
    tl_data.complete_opacity(scene)


@bpy.app.handlers.persistent
def _numbers(scene, *_a):
    """Le numéro d'un jeu n'est connu qu'une fois l'image calculée"""
    if threading.current_thread() is threading.main_thread() and scene == bpy.context.scene and bpy.context.view_layer:
        for o in bpy.context.view_layer.objects.selected:
            if o is not None and jeu.VIEW in o and o.library is None:
                _fil(o)


@bpy.app.handlers.persistent
def _opened(*_a):
    for s in bpy.data.scenes:
        if not backstage(s):
            refresh_visibility(s)


def _late():
    _opened()
    return None


HOOKS = (("render_init", _before), ("render_complete", _after), ("render_cancel", _after))


def register():
    bpy.app.handlers.frame_change_pre.insert(0, _frame)     # avant switches, qui regarde ce qui est visible
    bpy.app.handlers.load_post.append(_opened)
    bpy.app.handlers.frame_change_post.append(_numbers)
    bpy.app.handlers.depsgraph_update_post.append(_numbers)
    for k, f in HOOKS:
        getattr(bpy.app.handlers, k).insert(0, f)
    bpy.app.timers.register(_late, first_interval=.1)       # pendant l'activation, Blender interdit de toucher aux données


def unregister():
    for L, f in ((bpy.app.handlers.frame_change_pre, _frame), (bpy.app.handlers.load_post, _opened), (bpy.app.handlers.frame_change_post, _numbers), (bpy.app.handlers.depsgraph_update_post, _numbers),
                 *((getattr(bpy.app.handlers, k), f) for k, f in HOOKS)):
        if f in L:
            L.remove(f)
    if bpy.app.timers.is_registered(_late):
        bpy.app.timers.unregister(_late)
    show_all()
