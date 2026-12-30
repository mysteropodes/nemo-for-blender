"""Les leçons des parcours guidés, suite : doser un effet et le limiter à une zone"""
import bpy
from . import fx, fx_dosage_lu as lu, fx_dosage_pose as dosage, fx_ui, panes, parcours_lieux as at
from .fx_pile import stack
from .parcours_gestes import Course, Step, bigger, every, pick, yes
from .parcours_lieux import obj, shape

KIND, CARD = "invert", "Affiche"
WIDE, LOW = 330.0, 50.0                                 # la zone élargie, la force baissée, quand on passe ces étapes
EFFECTS = fx_ui.AK_PT_controls.bl_category


def number():
    """Le numéro de l'effet sur l'affiche"""
    return next((i for i, k, *_ in stack(obj(CARD)) if k == KIND), None) if obj(CARD) else None


def screen(s):
    fx.add(bpy.context, shape(CARD, "RECT", 760, (640, 340), at.SUN), KIND)


def value(k, away=0):
    """Un réglage du dosage de cet effet"""
    i = number()
    return away if i is None or not lu.on(obj(CARD), i) else round(float(obj(CARD).get(lu.cle(i, k), away)), 1)


def ready():
    """L'affiche choisie, son effet en place, et ses réglages en vue"""
    done = every(pick(CARD), number() is None and fx.add(bpy.context, obj(CARD), KIND) is not None)
    panes.show(bpy.context, EFFECTS)
    return done


def dosed():
    done = ready()
    return every(done, not lu.on(obj(CARD), number()) and dosage.pose(obj(CARD), number(), KIND))


def zoned():
    done, o, i = dosed(), obj(CARD), number()
    if lu.genre(o, i) != lu.AUCUNE:
        return done
    dosage.zone(o, i, lu.ELLIPSE)
    return True


def _put(k, v):
    fx.set_param(obj(CARD), number(), lu.SPEC[k], v)
    return True


def widened():
    return every(zoned(), value("z_l") < WIDE and _put("z_l", WIDE))


def lowered():
    return every(widened(), value(lu.FORCE, 100) > 99 and _put(lu.FORCE, LOW))


card = lambda: at.pane(EFFECTS, "AK_PT_controls")
dosing = Course("dosage", "Un effet, juste ici", screen, [
    Step("Ouvre le dosage", "Négatif change toute l'affiche. Dans le titre de sa carte, clique sur les deux carrés superposés.",
         card, lambda: number() is not None and lu.on(obj(CARD), number()), yes, ready),
    Step("Choisis une zone", "Clique sur la ligne Zone, puis sur Ellipse. L'effet n'agit plus que dans ce rond.",
         card, lambda: value(lu.GENRE) > 0, yes, dosed),
    Step("Élargis la zone", "Augmente la Largeur. Dans la compo, les poignées du rond font pareil.",
         card, lambda: value("z_l"), bigger, zoned),
    Step("Baisse la force", "Glisse la Force vers la gauche : l'effet s'efface peu à peu.",
         card, lambda: value(lu.FORCE, 100), lambda was, now: now < was, widened),
    Step("Retourne la zone", "Clique sur les deux flèches, à droite d'Ellipse. L'effet agit maintenant tout autour.",
         card, lambda: value(lu.ENVERS) > 0, yes, lowered),
], end="La force et la zone ont leur chronomètre : un effet peut arriver peu à peu, ou suivre un visage.", tip="Un effet plus ou moins fort, et seulement là où tu veux")
