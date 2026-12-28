"""Les leçons des parcours guidés, suite : souligner des mots"""
import bpy
from . import fx, fx_ui, panes, parcours_lieux as at, souligne_anim, souligne_pose as pose, souligne_table as t, text_range_ui
from .fx_pile import path, prop
from .parcours_gestes import Course, S, Step, every, head, more, pick, playing, take, yes
from .parcours_lieux import obj, words
from .reperes import T

WORD = "Bon voyage"
TEXT, EFFECTS = text_range_ui._Text.bl_category, fx_ui.AK_PT_controls.bl_category      # les deux volets, sous le nom qu'ils portent


def wish(s):
    words(WORD, 150, (640, 380))


def lines():
    o = obj(WORD)
    return pose.lines(o) if o else []


def now(key):
    """Un réglage du premier trait"""
    L = lines()
    return obj(WORD).get(prop(L[0], key)) if L else None


def keyed():
    L = lines()
    return bool(L) and bool(T().curves_for(obj(WORD), path(L[0], "fin")))


def before_line():
    panes.show(bpy.context, TEXT)
    return every(pick(WORD), take("SELECT"))


def with_line(second=False):
    """Le texte souligné, ses réglages montrés ; second : le deuxième mot seulement"""
    o, done = obj(WORD), every(pick(WORD), take("SELECT"))
    if o and not lines():
        fx.add(bpy.context, o, t.KIND)
        done = True
    if o and second and not now("lesquels"):
        o[prop(lines()[0], "lesquels")] = "2"
        fx.rebuild(o)
        done = True
    panes.show(bpy.context, EFFECTS)
    return done


def drawing_itself():
    done = with_line(True)
    if not keyed():
        head(0)
        souligne_anim.trace(bpy.context, obj(WORD), lines()[0])
        done = True
    return done


def card():
    return at.pane(EFFECTS, "AK_PT_controls")


underlining = Course("souligner", "Souligner des mots", wish, [
    Step("Souligne le texte", "Dans le volet Texte, clique sur Souligner. Le trait s'écarte du y et du g.",
         lambda: at.pane(TEXT, "AK_PT_boite"), lines, more, before_line),
    Step("Choisis le mot", "Dans Mots soulignés, écris 2 à Lesquels : seul le deuxième mot garde son trait.",
         card, lambda: now("lesquels"), None, with_line),
    Step("Change l'allure", "Le menu Allure donne un trait épais, des points, des tirets, une vague ou un surligneur.",
         card, lambda: tuple(now(k) for k in t.LOOK), None, lambda: with_line(True)),
    Step("Fais-le se dessiner", "Clique sur Le dessiner : deux clés se posent à partir de la tête de lecture.",
         card, keyed, yes, lambda: every(with_line(True), head(0))),
    Step("Regarde", "Lance la lecture.",
         lambda: at.play(), playing, yes, drawing_itself),
], end="Change le texte, sa police ou sa taille : le trait suit.", tip="Le trait qui s'écarte des lettres et se dessine")
