"""Les leçons des parcours guidés, suite : un texte tapé lettre après lettre, avec son curseur"""
import bpy
from . import curseur_frappe, fx, fx_ui, panes, parcours_lieux as at, presets_rayon as rayon, presets_vitrine
from .fx_pile import path, prop, stack
from .parcours_gestes import Course, Step, choose, every, head, pick, playing, take, yes
from .parcours_lieux import obj, words
from .reperes import T

WORD, STYLE = "Bonjour à tous", "CARET"
PRESETS, EFFECTS = presets_vitrine.AK_PT_prereglages.bl_category, fx_ui.AK_PT_controls.bl_category      # les deux volets, sous le nom qu'ils portent


def screen(s):
    words(WORD, 130, (640, 380))


def caret():
    """Le numéro de l'effet Curseur de frappe"""
    return curseur_frappe.mine(obj(WORD)) if obj(WORD) else None


def now(key):
    return obj(WORD).get(prop(caret(), key), curseur_frappe.SPEC[key][3]) if caret() is not None else None


def tracks():
    """La ligne des lettres, puis celle du curseur"""
    o = obj(WORD)
    L = [path(i, "t_debut") for i, *_ in (stack(o) if o else ()) if i != caret()]
    return L[:1] + ([path(caret(), "rythme")] if caret() is not None else [])


def last_key():
    """L'image où la dernière lettre arrive"""
    L = [k.co.x for p in tracks()[:1] for c in T().curves_for(obj(WORD), p, None) for k in c.keyframe_points]
    return round(max(L)) if L else 0


def held():
    """Les clés des deux lignes choisies ensemble"""
    return every(typed(), *(choose(WORD, p) for p in tracks()))


def search(word):
    wm = bpy.context.window_manager
    if wm.ak_pre_search != word:
        wm.ak_pre_search = word


def before():
    panes.show(bpy.context, PRESETS)
    search(rayon.title(f"{rayon.TEXT}/{STYLE}"))
    return every(pick(WORD), take("SELECT"), head(0))


def typed():
    """Le texte se tape, les réglages du curseur en vue"""
    done = every(pick(WORD), take("SELECT"))
    if obj(WORD) and caret() is None:
        head(0)
        bpy.ops.nemo_kit.animate_text(style=STYLE)
        done = True
    panes.show(bpy.context, EFFECTS)
    return done


def midway():
    """Au milieu de la frappe, là où le curseur est allumé"""
    return every(typed(), head(max(1, last_key() // 2)))


def card():
    return at.pane(EFFECTS, "AK_PT_controls")


keying = Course("frappe", "Un texte tapé au clavier", screen, [
    Step("Tape le texte", "Dans les préréglages, clique sur Machine à écrire avec curseur. Les lettres arrivent une à une à partir de la tête de lecture.",
         lambda: at.pane(PRESETS, "AK_PT_prereglages"), lambda: caret() is not None, yes, before),
    Step("Change le curseur", "Dans Forme du curseur, choisis Bloc ou Trait du dessous.",
         card, lambda: now("forme"), None, midway),
    Step("Tape plus vite", "Toutes les clés sont choisies. En tenant ‹Alt›, tire la dernière vers la gauche : elles se resserrent.",
         lambda: at.key(WORD, tracks()[0], -1), last_key, lambda was, now: 0 < now < was, held),
    Step("Regarde", "Lance la lecture. Le curseur reste allumé pendant la frappe, puis il clignote.",
         lambda: at.play(), playing, yes, lambda: every(typed(), head(0))),
], end="Change le texte : le curseur suit la dernière lettre.", tip="Les lettres arrivent une à une, suivies d'un curseur qui clignote")
