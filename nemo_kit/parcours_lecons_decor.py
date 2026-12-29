"""Les leçons des parcours guidés, fin : le décor en perspective et les cadres de caméra d'Animation 2D"""
import bpy
import numpy as np
from . import flybar, guides2d, guides_decor, parcours_lieux as at
from .parcours_gestes import Course, S, Step, bigger, every, pick
from .parcours_lecons_2d import NAME, line, strokes
from .parcours_lecons_outils import brush, flat
from .reperes import T

MUR = (900, 250), (1010, 262)                           # un trait sur le mur de droite de la pièce


# ---------------------------------------------------------------- la barre flottante et ses poignées
def _sortir():
    flybar.bar["show"], flybar.bar["fold"] = True, False
    T().redraw()


def flot(k, *act):
    """Un bouton de la barre flottante ; et, quand ses réglages sont ouverts, celui de ses réglages qu'on attend"""
    if not flybar.bar["show"] or flybar.bar["fold"]:
        raise at.Away("La barre flottante du dessin est rangée.", "La montrer", _sortir)
    w, _a, r = at.view()
    Z = flybar._zones.get(r.as_pointer(), ())
    q = next((z for z in Z if act and z[4] == act), None) or next((z for z in Z if z[4] == ("tile", k)), None)
    return at.place(w, r, *q[:4]) if q else at.framed()


def poignee(n):
    """Une poignée posée sur la compo"""
    w, _a, r = at.view()
    if n not in flybar._zones.get("points", ()):
        return at.framed()
    (x, y), m = flybar._zones["points"][n], 18 * T().ui_scale()
    return at.place(w, r, x - m, y - m, x + m, y + m)


def place(n):
    """Où en est cette poignée, au pixel près"""
    return next((tuple(round(float(v)) for v in q) for k, q, _c in guides2d.handles(S().ak_flot) if k == n), ())


moved = lambda was, now: bool(was and now) and max(abs(a - b) for a, b in zip(was, now)) > 5


# ---------------------------------------------------------------- le décor
def feuille(s):
    """Un calque de dessin vide, le pinceau en main"""
    flat(s)
    bpy.ops.nemo_kit.frames(do="LAYER")


def pret():
    """Le calque choisi, le pinceau en main"""
    o = line()
    fait = bool(o) and bpy.context.view_layer.objects.active != o and pick(NAME)
    return every(fait, brush())


def decor(k):
    d = S().ak_perspective
    if (d.kind != "OFF") == (k != "OFF"):
        return False
    d.kind = k
    return True


def droit():
    """Le décor à hauteur d'œil, s'il est vu d'ailleurs"""
    r = S().ak_regard
    if not r.plongee:
        return False
    r.plongee = 0
    return True


def mur():
    """Un premier trait sur le mur, si l'étape a été passée"""
    from . import bucket, strokes2d
    if strokes():
        return False
    s, o = S(), line()
    lay = o.data.layers[0]
    dr = bucket.shown(lay, s.frame_current) or lay.frames.new(s.frame_current).drawing
    dr.add_strokes([2])
    home = strokes2d.plane(o, s)[1]
    for q, p in zip(dr.strokes[-1].points, home(np.array(MUR, float))):
        q.position, q.radius, q.opacity = (*p, 0), .03, 1
    guides_decor.tient(s, o, dr, [len(dr.strokes) - 1], 1)
    o.update_tag()
    return True


gens = lambda: len(S().ak_perspective.gens)

backdrop = Course("decor", "Un décor en perspective", feuille, [
    Step("Choisis un décor", "Passe la souris sur Perspective, dans la barre flottante, puis clique sur Pièce.",
         lambda: flot("persp", "pick", "d.kind", "ROOM"), lambda: S().ak_perspective.kind != "OFF", lambda was, now: now and not was, lambda: every(pret(), decor("OFF"))),
    Step("Règle l'horizon", "Tire ce point vers le haut ou le bas : c'est la hauteur des yeux.",
         lambda: poignee("horizon"), lambda: place("horizon"), moved, lambda: every(pret(), decor("ROOM"))),
    Step("Dessine sur un mur", "Trace un trait dans la compo : il file tout droit vers son point de fuite.",
         at.framed, strokes, bigger, lambda: every(pret(), decor("ROOM"))),
    Step("Bouge le coin", "Tire le coin de la pièce : ton trait reste sur son mur.",
         lambda: poignee("d0"), lambda: place("d0"), moved, lambda: every(pret(), decor("ROOM"), mur())),
    Step("Change de point de vue", "Repasse sur Perspective, puis clique sur Contre-plongée : ton dessin se voit d'en bas.",
         lambda: flot("persp", "do", "O_CONTRE"), lambda: S().ak_regard.plongee, lambda was, now: now < 0 and now != was, lambda: every(pret(), decor("ROOM"), droit())),
    Step("Ajoute un personnage", "Repasse sur Perspective, puis clique sur Ajouter un personnage : il donne l'échelle.",
         lambda: flot("persp", "do", "D_MAN"), gens, bigger, lambda: every(pret(), decor("ROOM"))),
], end="‹Maj› garde le trait à main levée. « Caler sur une image » accorde le décor à une photo posée dessous.", tip="Une pièce, une rue ou un immeuble pour dessiner dedans")


# ---------------------------------------------------------------- les cadres de caméra
def cadres(on, quoi=None):
    """Les cadres montrés ou non, et la feuille voulue"""
    s, fait = S(), False
    if s.ak_flot.cadre != on:
        bpy.ops.nemo_kit.cadrage(do="SHOW")
        fait = True
    if quoi and (s.ak_cadrage.feuille == "image") != (quoi == "image"):
        s.ak_cadrage.feuille = quoi
        fait = True
    return fait


def cadre(k):
    """Un des deux cadres : (milieu, échelle)"""
    c = getattr(S().ak_cadrage, k)
    return round(c[0]), round(c[1]), round(c[2], 3)


framing = Course("cadres", "Cadrer un grand dessin", feuille, [
    Step("Montre les cadres", "Clique sur Cadres de caméra, dans la barre flottante.",
         lambda: flot("cadre"), lambda: S().ak_flot.cadre, lambda was, now: now and not was, lambda: every(pret(), cadres(False))),
    Step("Agrandis la feuille", "Passe la souris sur ce bouton, puis choisis Panoramique : la feuille déborde de l'image.",
         lambda: flot("cadre", "pick", "c.feuille", "pano"), lambda: S().ak_cadrage.feuille, lambda was, now: now != was and now != "image", lambda: every(pret(), cadres(True, "image"))),
    Step("Place l'arrivée", "Tire ce point : le cadre violet est l'image à la fin du plan.",
         lambda: poignee("kb"), lambda: cadre("b")[:2], moved, lambda: every(pret(), cadres(True, "pano"))),
    Step("Resserre le départ", "Tire un coin du cadre bleu vers l'intérieur : le plan commencera de plus près.",
         lambda: poignee("ka0"), lambda: cadre("a")[2], None, lambda: every(pret(), cadres(True, "pano"))),
], end="« Créer le plan filmé », dans les mêmes réglages, ouvre une compo où la caméra va d'un cadre à l'autre.", tip="Une feuille plus grande que l'image, et la caméra qui la parcourt")
