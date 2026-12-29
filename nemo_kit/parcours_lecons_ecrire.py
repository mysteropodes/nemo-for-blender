"""Les leçons des parcours guidés, suite : un texte qui s'écrit comme à la main"""
import bpy
from . import ecrire_anim, ecrire_pose as pose, ecrire_table as t, fx, fx_ui, panes, parcours_lieux as at, text_range_ui
from .fx_pile import path, prop
from .parcours_gestes import Course, Step, every, head, pick, playing, take, yes
from .parcours_lieux import obj, words
from .reperes import T

WORD = "Merci !"
TEXT, EFFECTS = text_range_ui._Text.bl_category, fx_ui.AK_PT_controls.bl_category      # les deux volets, sous le nom qu'ils portent


def wish(s):
    words(WORD, 210, (640, 380))


def effect():
    return pose.mine(obj(WORD)) if obj(WORD) else None


def now(key):
    return pose.value(obj(WORD), effect(), key) if effect() is not None else None


def keyed():
    i = effect()
    return i is not None and bool(T().curves_for(obj(WORD), path(i, "fin")))


def before():
    panes.show(bpy.context, TEXT)
    return every(pick(WORD), take("SELECT"), head(0))


def written():
    """Le texte porte l'effet et ses deux clés, ses réglages en vue"""
    o, done = obj(WORD), every(pick(WORD), take("SELECT"))
    if o and not keyed():
        i = effect()
        head(0)
        ecrire_anim.write_keys(bpy.context, o, fx.add(bpy.context, o, t.KIND) if i is None else i)
        done = True
    panes.show(bpy.context, EFFECTS)
    return done


def halfway():
    """Au milieu de l'écriture, là où les traits se voient"""
    return every(written(), head(20))


def plain():
    """Les repères rangés, avant de regarder"""
    done = written()
    if now("reperes"):
        obj(WORD)[prop(effect(), "reperes")] = float(t.SANS)
        obj(WORD).update_tag()
        done = True
    return every(done, head(0))


def card():
    return at.pane(EFFECTS, "AK_PT_controls")


writing = Course("ecrire", "Un texte qui s'écrit à la main", wish, [
    Step("Écris le texte", "Dans le volet Texte, clique sur Écrire le texte. Deux clés se posent à partir de la tête de lecture.",
         lambda: at.pane(TEXT, "AK_PT_boite"), keyed, yes, before),
    Step("Vois l'ordre des traits", "Dans Numéros et flèches, choisis Dans la vue seulement : chaque trait montre son rang et son sens.",
         card, lambda: now("reperes"), None, halfway),
    Step("Rapproche les lettres", "Tire Chevauchement des lettres vers la droite : une lettre commence avant la fin de la précédente.",
         card, lambda: now("suite"), None, written),
    Step("Regarde", "Lance la lecture.",
         lambda: at.play(), playing, yes, plain),
], end="Écarte ou rapproche les deux clés pour changer la vitesse. Change le texte ou sa police : l'écriture suit.", tip="Chaque lettre se trace dans l'ordre où la main la fait")
