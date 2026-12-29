"""Le même projet dans un Blender sans le kit. À l'enregistrement, ce que la timeline cache image par image (tl_vue.py) est écrit en pilotes de Blender,
que toute machine sait lire, scripts interdits compris. Ils ne vivent que dans le fichier : retirés aussitôt après, et à l'ouverture, ils ne gênent ni l'œil,
ni les solos, ni la lecture."""
import bpy
from bpy.app.handlers import persistent
from . import dossier, jeu, tl_durees, tl_vue
from .reperes import T, backstage
from .temps_lecture import CASE, sources
from .film_marques import SHEET

MARK = "ak_natif"                                       # ce qui a été posé sur ce calque
FLAGS, ACTS = ("hide_render", "hide_viewport"), '["ak_vis"]'      # ce qui cache un calque ; ce qui éteint un calque d'effets
_picked = []


def cadre(scene, src):
    """{calque: {horloge: (première, dernière image)}} que lui imposent les dossiers qui le contiennent. Horloge : un contrôle remappé, ou None pour la compo"""
    out = {}
    for c in scene.collection.children_recursive:
        k = dossier.ctl(c)
        if k and k.ak_duree:
            for o in {*c.all_objects, k.get(dossier.BACK), k.get(SHEET)} - {None}:
                _narrow(out.setdefault(o, {}), src.get(k), k.ak_entree, k.ak_sortie)
    return out


def _narrow(H, clock, a, b):
    x, y = H.get(clock, (a, b))
    H[clock] = max(a, x), min(b, y)


def busy(o, path):
    """Quelqu'un d'autre commande-t-il déjà cette propriété ?"""
    ad = o.animation_data
    return ad is not None and (any(d.data_path == path for d in ad.drivers) or ad.action is not None and any(c.data_path == path for c in T().curves_of(o)))


def pilote(o, path, own, held):
    """Pilote simple, sans Python. Une demi-image de marge : le flou de mouvement regarde un peu avant et un peu après"""
    d, when, say = o.driver_add(path).driver, {None: "frame"}, []
    d.type = "SCRIPTED"

    def read(name, who, what):
        v = d.variables.new()
        v.name = name
        v.targets[0].id, v.targets[0].data_path = who, f'["{what}"]'
        return name

    def hour(clock):
        if clock not in when:                           # l'image du dossier, que Blender calcule lui-même sur son contrôle
            when[clock] = read(f"t{len(when)}", clock, CASE)
        return when[clock]
    if own:
        tl_durees.ensure_span(o)
        say.append(f"{read('a', o, 'ak_entree')}-.5<={hour(own[0])}<={read('b', o, 'ak_sortie')}+.5")
    say += [f"{a - .5}<={hour(k)}<={b + .5}" for k, (a, b) in held.items()]
    on = " and ".join(say)
    d.expression = f"1.0 if {on} else 0.0" if path == ACTS else f"0.0 if {on} else 1.0"


def bornes(o, say, src, B):
    """(montré, son horloge à lui s'il a une durée, ce que lui imposent les dossiers)"""
    on, span = say(o)
    hour, held = src.get(o), B.get(o, {})
    own = (hour,) if o.ak_duree and dossier.LOW not in o else None
    if dossier.LOW in o:                                # l'ombre d'un dossier n'a pas de durée à elle : celle du dossier, à l'heure de la compo
        _narrow(held, None, *span)
    elif (hour or "ak_cp_bornes" in o) and not own:     # l'heure du dossier peut sortir de la compo
        _narrow(held, hour, *span)
    return on, own, held


def lay():
    """Écrit les pilotes, toutes scènes ; celle qu'on a sous les yeux l'emporte pour un calque présent dans plusieurs"""
    now, done = bpy.context.scene, set()
    for scene in sorted((s for s in bpy.data.scenes if s.library is None and not backstage(s)), key=lambda s: s != now):
        say, src = tl_vue.judge(scene), sources(scene)
        B = cadre(scene, src)
        for o in scene.objects:
            if o is None or o in done or o.library or o.override_library or dossier.is_ctl(o) and dossier.LOW not in o:
                continue
            done.add(o)
            on, own, held = bornes(o, say, src, B)
            acts, only = bool(o.get("ak_adjust")), o in say.guides       # guide : dans la vue seulement ; un calque d'effets n'a pas ce choix, il s'éteint
            on = on and not (acts and only)
            if not acts:
                tl_vue.show_again(o)
            if jeu.VIEW in o:                           # un dessin d'un jeu a déjà ses pilotes : on leur dit ce que veut la timeline
                P, acts = [f'["{k}"]' for k in (jeu.VIEW, jeu.PRINT)], False
                jeu.libre(o)
            else:
                P = [p for p in ((ACTS,) if acts else FLAGS) if not busy(o, p) and (acts or not getattr(o, p))]
            for p in P:
                if only and p in ("hide_render", f'["{jeu.PRINT}"]'):
                    jeu.regle(o, p, True)
                elif on and (own or held):
                    pilote(o, p, own, held)
                elif acts:
                    o["ak_vis"] = float(on)
                elif not on:
                    jeu.regle(o, p, True)
            if P and (acts or only or not on or own or held):
                o[MARK] = " ".join(P)


def lift():
    """Retire tout ce que lay() a posé, et rien d'autre"""
    for o in bpy.data.objects:
        if MARK not in o or o.library:
            continue
        for p in o[MARK].split():
            o.driver_remove(p)
            if p != ACTS:
                jeu.regle(o, p, False)
        del o[MARK]
        ad = o.animation_data
        if ad and not ad.action and not ad.drivers and not ad.nla_tracks:
            o.animation_data_clear()


@persistent
def _before(*_a):
    vl = bpy.context.view_layer
    _picked[:] = [vl, [o for o in vl.objects if o and o.select_get()], vl.objects.active]
    lay()


@persistent
def _after(*_a):
    lift()
    if _picked:                                         # un calque caché perd sa sélection
        vl, L, act = _picked
        for o in L:
            if not o.select_get():
                o.select_set(True)
        if vl.objects.active != act:
            vl.objects.active = act
        _picked.clear()
    for s in bpy.data.scenes:
        if s.library is None and not backstage(s):
            tl_vue.refresh_visibility(s)


@persistent
def _opened(*_a):
    lift()


def _late():
    _opened()
    return None


HOOKS = (("save_pre", _before), ("save_post", _after), ("save_post_fail", _after))
FIRST = ("load_post", "blend_import_post")              # avant tl_vue, qui remet chaque calque dans son état


def register():
    for k, f in HOOKS:
        getattr(bpy.app.handlers, k).append(f)
    for k in FIRST:
        getattr(bpy.app.handlers, k).insert(0, _opened)
    bpy.app.timers.register(_late, first_interval=.04)


def unregister():
    for k, f in (*HOOKS, *((k, _opened) for k in FIRST)):
        L = getattr(bpy.app.handlers, k)
        if f in L:
            L.remove(f)
    if bpy.app.timers.is_registered(_late):
        bpy.app.timers.unregister(_late)
