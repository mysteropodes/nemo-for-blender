"""Les cadres de caméra sur la compo : une feuille plus grande que l'image, un cadre de début, un cadre de fin, et la compo qui les filme. Ils se règlent dans la barre flottante du dessin."""
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty, IntVectorProperty, PointerProperty
from . import cadrage, comps
from .gfx import text
from .style import rgb as net

BLEU, VIOLET = "3F6BF5", "8B5CF6"
CADRES = (("a", "Début", BLEU), ("b", "Fin", VIOLET))
FEUILLES = (("image", "Image seule"), ("marge", "Marge de 25 %"), ("pano", "Panoramique"), ("haut", "Travelling vertical"))
_muet = [False]


def _feuille(d, _c):
    if _muet[0]:
        return
    s = d.id_data
    if not d.image[0]:
        d.image = s.render.resolution_x, s.render.resolution_y
    w, h = d.image
    comps.resize(s, *cadrage.feuille(d.feuille, w, h))
    d.a, d.b = cadrage.depart(d.feuille, w, h)
    suit(s)


class Cadrage(bpy.types.PropertyGroup):
    image: IntVectorProperty(size=2)                    # la taille du film ; 0 tant qu'aucun cadre n'est posé
    feuille: EnumProperty(name="Feuille", items=[(k, n, "") for k, n in FEUILLES], update=_feuille)
    a: FloatVectorProperty(size=3)
    b: FloatVectorProperty(size=3)
    sure: BoolProperty(name="Zones sûres", default=True)
    tiers: BoolProperty(name="Tiers")


def allume(s):
    return s.ak_flot.cadre


def prepare(s):
    """La première fois : l'image du film est celle de la compo"""
    d = s.ak_cadrage
    if not d.image[0]:
        d.image = s.render.resolution_x, s.render.resolution_y
        d.a, d.b = cadrage.depart("image", *d.image)


def suit(s):
    """Le plan filmé, s'il existe, prend les nouveaux cadres"""
    d = s.ak_cadrage
    for q, o in cadrage.plans(s):
        cadrage.regle(q, o, d.a, d.b, d.image[0])
        o.update_tag()


# ---------------------------------------------------------------- les poignées
def _milieu(s):
    return np.array((s.render.resolution_x, s.render.resolution_y)) / 2


def poignees(s):
    """[(nom, place, couleur)] : un cadre se déplace par le milieu de son bord, se serre par ses coins"""
    d, m, out = s.ak_cadrage, _milieu(s), []
    if not d.image[0]:
        return out
    for k, _n, col in reversed(CADRES):
        P = [m + q for q in cadrage.coins(getattr(d, k), *d.image)]
        out += [(f"k{k}{i}", tuple(q), col) for i, q in enumerate(P)]
        out.append((f"k{k}", tuple((P[0] + P[1]) / 2 if k == "a" else (P[2] + P[3]) / 2), col))
    return out


def prise(s):
    d = s.ak_cadrage
    return tuple(d.a), tuple(d.b)


def rend(s, avant):
    s.ak_cadrage.a, s.ak_cadrage.b = avant


def bouge(s, nom, dx, dy):
    d, k = s.ak_cadrage, nom[1]
    W, H, c = s.render.resolution_x, s.render.resolution_y, tuple(getattr(d, k))
    if len(nom) > 2:
        c = cadrage.tire(c, int(nom[2]), dx, dy, *d.image, W, H)
    setattr(d, k, cadrage.borne((c[0] + dx, c[1] + dy, c[2]) if len(nom) == 2 else c, *d.image, W, H))
    suit(s)


def dessine(p, s, at, u, rgb, pointille):
    """Les deux cadres, leurs zones sûres, et le chemin de l'un à l'autre"""
    d, m = s.ak_cadrage, _milieu(s)
    if not d.image[0]:
        return
    mots = []
    for k, n, col in CADRES:
        P, c = [m + q for q in cadrage.coins(getattr(d, k), *d.image)], rgb(col)[:3]
        p.line([at(q) for q in P], c + (1,), u(1.8), True)
        o, z = m + np.array(getattr(d, k))[:2], np.array(P) - (m + np.array(getattr(d, k))[:2])
        for t in (.9, .8) if d.sure else ():
            p.line([at(o + q * t) for q in z], c + (.55,), u(1), True)
        for t in (1 / 3, 2 / 3) if d.tiers else ():
            for a, b, e, f in ((0, 1, 3, 2), (0, 3, 1, 2)):
                p.line([at(P[a] + (P[b] - P[a]) * t), at(P[e] + (P[f] - P[e]) * t)], c + (.45,), u(1))
        mots.append((at(P[0] if k == "a" else P[3]), n, col, -1 if k == "a" else 1))
    a, b = (at(m + np.array(getattr(d, k))[:2]) for k in "ab")
    pointille(p, a, b, rgb(VIOLET)[:3] + (.8,), u(1.4), u(6), u(5))
    p.dot(*b, u(3), rgb(VIOLET))
    p.flush()
    for (x, y), n, col, sens in mots:
        text(x + u(6), y + u(-13 if sens < 0 else 6), n, u(10), net("8FB0FF" if sens < 0 else "B79CFF"))


# ---------------------------------------------------------------- la barre flottante
def rangees(s):
    d = s.ak_cadrage
    return [[("pick", "c.feuille", FEUILLES)], [("bool", "c.sure", "Zones sûres"), ("bool", "c.tiers", "Tiers"), ("do", "C_PAREIL", "Fin = Début"), ("do", "C_FILM", "Ouvrir le plan filmé" if d.image[0] and cadrage.plans(s) else "Créer le plan filmé")]]


class AK_OT_cadrage(bpy.types.Operator):
    "Cadrer un dessin plus grand que l'image, du cadre de début au cadre de fin"
    bl_idname = "nemo_kit.cadrage"
    bl_label = "Cadres de caméra"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("SHOW", "Cadres de caméra", ""), ("C_PAREIL", "Fin = Début", ""), ("C_FILM", "Créer ou ouvrir le plan filmé", "")])

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get("ak_compo"))

    def execute(self, context):
        s = context.scene
        d = s.ak_cadrage
        prepare(s)
        if self.do == "SHOW":
            s.ak_flot.cadre = not s.ak_flot.cadre
        elif self.do == "C_PAREIL":
            d.b = d.a
            suit(s)
        else:
            L = cadrage.plans(s)
            if L:
                suit(s)
                context.window.scene = L[0][0]
            elif cadrage.filme(context, s, tuple(d.a), tuple(d.b), *d.image)[1] is None:
                self.report({"WARNING"}, "Cette compo ne peut pas être posée dans une autre")
                return {"CANCELLED"}
            else:
                self.report({"INFO"}, "Le plan filmé suit les cadres : les déplacer change ses clés")
        for a in context.screen.areas if context.screen else ():
            a.tag_redraw()
        return {"FINISHED"}


FIND = [("Cadres de caméra", "Camera frame, layout, storyboard, pan, travelling, cadrage, feuille, début, fin", "nemo_kit.cadrage", {"do": "SHOW"}, 0),
        ("Créer ou ouvrir le plan filmé", "Camera move, layout, pan, ken burns", "nemo_kit.cadrage", {"do": "C_FILM"}, 0)]
classes = (Cadrage, AK_OT_cadrage)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_cadrage = PointerProperty(type=Cadrage)


def unregister():
    del bpy.types.Scene.ak_cadrage
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
