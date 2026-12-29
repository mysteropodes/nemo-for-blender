"""Le fond et le contour de la sélection : ce que montrent et changent les pastilles de la barre d'outils, le volet Caractère et la pipette.
Rien à peindre dans la sélection : ce sont les couleurs des prochaines formes et des prochains textes."""
import re
from collections import namedtuple
import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty, StringProperty
from . import au_calme, bench, couleurs_dessin, fond_contour, lettres_choisies, teintes
from .couleurs import from_hex, hexa

FILL, LINE = "FILL", "LINE"
KEYS = {FILL: ("ak_new_fill", "ak_new_color"), LINE: ("ak_new_stroke", "ak_new_line")}
PROP = {FILL: "ak_peint_fond", LINE: "ak_peint_contour"}  # les mêmes réglages sur la compo et sur la fenêtre, lus et écrits dans la sélection
ENDS = ("", "_hexa", "_on")
State = namedtuple("State", "color mixed layers")       # color None : aucune


def takes(o, what):
    return fond_contour.able(o) if what == LINE else teintes.unie(o)


def picked(context, what=None):
    """Les calques choisis qui ont un fond uni ou un contour ; celui qu'on a pris en dernier d'abord"""
    if not context.scene:
        return []
    a = context.view_layer.objects.active
    L = [o for o in bench.picked(context) if o.get("ak_calque") and (takes(o, what) if what else takes(o, FILL) or takes(o, LINE))]
    return sorted(L, key=lambda o: o != a)


def color(o, what):
    """La couleur portée, ou None s'il n'y en a pas"""
    if what == LINE:
        s = fond_contour.stroke(o)
        return tuple(fond_contour.value(o, "couleur"))[:3] if s and s[2] else None
    return (teintes.get(o, "fond") or ())[:3] or None if fond_contour.fill_get(o) else None


def base(o):
    """La couleur du calque, celle des lettres sans style"""
    return (teintes.get(o, "fond") or (1.0, 1.0, 1.0))[:3]


def read(context, what):
    """Ce que montre la pastille"""
    o = context.view_layer.objects.active if context.scene else None
    return au_calme.montre((what, context.scene and context.scene.session_uid, o and o.session_uid), lambda: _lit(context, what))


def _lit(context, what):
    o = lettres_choisies.editing(context) if what == FILL else None
    if o and (c := lettres_choisies.reading(o)[0]):     # on écrit : la couleur de la lettre sous le curseur
        return State(tuple(c), False, 1)
    if not picked(context):
        if couleurs_dessin.ici(context):
            return State(couleurs_dessin.read(context, what) if couleurs_dessin.allume(context, what) else None, False, 0)
        w = context.window_manager
        on, c = KEYS[what]
        return State(tuple(getattr(w, c)) if getattr(w, on) else None, False, 0)
    L = [color(o, what) for o in picked(context, what)]
    if not L:                                           # un solide n'a pas de contour
        return State(None, False, 0)
    return State(L[0], any((c is None) != (L[0] is None) or c and not teintes.close(c, L[0]) for c in L[1:]), len(L))


def paint(o, what, c):
    """Change la couleur de ce calque ; None : aucune. Rend faux s'il ne peut pas la porter"""
    if not takes(o, what):
        return False
    if what == LINE:
        fond_contour.lay(o, c is not None)
        if c:
            fond_contour.put(o, "couleur", (*c[:3], 1.0))
        return True
    if c is None and not fond_contour.able(o):          # un solide sans fond n'existerait plus
        return False
    if fond_contour.fill_get(o) != (c is not None):
        fond_contour.fill_set(o, c is not None)
    return c is None or teintes.put(o, "fond", c)


def write(context, what, c):
    """Peint toute la sélection. Cette couleur sert aussi aux prochains calques, comme dans After. Rend le nombre de calques peints"""
    o = lettres_choisies.editing(context) if what == FILL and c else None
    if o and o.data.has_selection and lettres_choisies.change(context, o, color=c) != "ALL":
        return 1
    n = sum(paint(o, what, c) for o in picked(context))
    if n or not picked(context):
        following(context, what, c)
    return n


def following(context, what, c):
    if couleurs_dessin.ici(context):
        couleurs_dessin.write(context, what, c)
        context.window_manager.ak_pastille = what       # le carré touché passe devant : la pipette lui parlera
        return
    w = context.window_manager
    on, k = KEYS[what]
    setattr(w, on, c is not None)
    if c is not None:
        setattr(w, k, c[:3])
    elif not w.ak_new_fill and not w.ak_new_stroke:     # ni l'un ni l'autre : on ne verrait rien
        setattr(w, KEYS[LINE if what == FILL else FILL][0], True)


def swap(context):
    """Le fond prend la couleur du contour, et l'inverse. Sans l'un, l'autre devient « aucune »"""
    if couleurs_dessin.ici(context):
        couleurs_dessin.swap(context)
        return 0
    L = [o for o in picked(context) if takes(o, FILL) and takes(o, LINE)]
    for o in L:
        f, l = color(o, FILL), color(o, LINE)
        paint(o, LINE, f if f else l)                   # le contour d'abord : une forme garde toujours l'un des deux
        paint(o, FILL, l)
        if f is None:
            paint(o, LINE, None)
    if L or not picked(context):
        w = context.window_manager
        f, l = ((getattr(w, k) if getattr(w, on) else None) for on, k in KEYS.values())
        f, l = f and tuple(f), l and tuple(l)
        following(context, FILL, l)
        following(context, LINE, f)
    return len(L)


def width(context):
    L = picked(context, LINE)
    return fond_contour.value(L[0], "largeur") if L else context.window_manager.ak_new_width


def widen(context, v):
    """L'épaisseur du contour, en pixels ; l'allume s'il était éteint"""
    for o in picked(context, LINE):
        fond_contour.lay(o, True)
        fond_contour.put(o, "largeur", v)
    context.window_manager.ak_new_width = v


def seen(context, what):
    """La couleur montrée dans le sélecteur ; « aucune » : la dernière choisie, pour repartir d'elle"""
    if couleurs_dessin.ici(context) and not picked(context):
        return couleurs_dessin.read(context, what)
    return read(context, what).color or tuple(getattr(context.window_manager, KEYS[what][1]))


def _typed(what, text):
    """Six chiffres tapés, avec ou sans dièse ; autre chose ne change rien"""
    if re.fullmatch(r"\s*#?([0-9a-fA-F]{3}){1,2}\s*", text):
        write(bpy.context, what, from_hex(text.strip()))


def _switch(what, on):
    """Allume ou éteint, en gardant à chaque calque la couleur qu'il avait"""
    for o in picked(bpy.context, what):
        if on:
            paint(o, what, fond_contour.value(o, "couleur") if what == LINE else teintes.get(o, "fond"))
        else:
            paint(o, what, None)


def _props(what, name):
    """La couleur, ses six chiffres, et l'interrupteur"""
    skip = {"options": {"SKIP_SAVE"}}
    return (FloatVectorProperty(name=name, subtype="COLOR", size=3, min=0, max=1, get=lambda _s: seen(bpy.context, what), set=lambda _s, v: (write(bpy.context, what, tuple(v)), None)[1], **skip),
            StringProperty(name="Hexadécimal", description="La couleur en six chiffres : 3F95F3", get=lambda _s: "#" + hexa(seen(bpy.context, what)), set=lambda _s, v: _typed(what, v), **skip),
            BoolProperty(name=name, description="Allumer ou éteindre, sur tous les calques choisis", get=lambda _s: read(bpy.context, what).color is not None, set=lambda _s, v: _switch(what, v), **skip))


def register():
    for t in (bpy.types.Scene, bpy.types.WindowManager):
        for k, n in ((FILL, "Fond"), (LINE, "Contour")):
            for q, end in zip(_props(k, n), ENDS):
                setattr(t, PROP[k] + end, q)
        t.ak_peint_largeur = FloatProperty(name="Épaisseur du contour", description="En pixels", min=0, max=500, precision=1, step=100, get=lambda _s: width(bpy.context), set=lambda _s, v: widen(bpy.context, v), options={"SKIP_SAVE"})


def unregister():
    for t in (bpy.types.Scene, bpy.types.WindowManager):
        del t.ak_peint_largeur
        for k in PROP.values():
            for end in ENDS:
                delattr(t, k + end)
