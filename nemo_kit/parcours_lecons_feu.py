"""Les leçons des parcours guidés, suite : une torche qui s'enflamme, avec l'effet Feu, calculé une fois puis réglé en direct"""
import bpy
from . import fx, fx_ui, panes, parcours_lieux as at
from .fx_feu_pose import a_refaire, ajoute, feux
from .fx_feu_table import KIND
from .fx_pile import prop
from .parcours_gestes import Course, S, Step, every, head, pick, playing, take, yes
from .parcours_lecons_outils import find_effect
from .parcours_lieux import obj, shape

TORCH, WOOD, CUP, WIND = "Torche", (.17, .07, .03), (.3, .14, .06), 150      # la coupe porte le feu ; son manche est à part
EFFECTS = fx_ui.AK_PT_controls.bl_category


def screen(s):
    s.frame_end = s.frame_start + 49                    # deux secondes : le calcul reste court
    shape("Manche", "RECT", 48, (640, 604), WOOD, 5)
    shape(TORCH, "ELLIPSE", 130, (640, 535), CUP, .45)


def number():
    """Le numéro de l'effet sur la torche"""
    o = obj(TORCH)
    return next(iter(feux(o)), None) if o else None


def setting(k):
    i = number()
    return None if i is None else round(obj(TORCH).get(prop(i, k), 0), 1)


def burning():
    """Les flammes sont calculées, et sont celles des réglages d'aujourd'hui"""
    i = number()
    return i is not None and not a_refaire(obj(TORCH), i)


def ready():
    """La torche choisie, et l'effet en vue dans la liste"""
    find_effect("Feu")
    return every(take("SELECT"), pick(TORCH))


def lit():
    """L'effet posé, son calcul lancé, et ses réglages montrés"""
    done = every(take("SELECT"), pick(TORCH))
    if number() is None:
        ajoute(obj(TORCH), fx.add(bpy.context, obj(TORCH), KIND))
        done = True
    panes.show(bpy.context, EFFECTS)
    return done


def windy():
    """Le vent souffle : les flammes calculées avant ne sont plus les bonnes"""
    done = lit()
    if burning():
        obj(TORCH)[prop(number(), "vent")] = float(WIND)
        done = True
    return done


controls = lambda: at.pane(EFFECTS, "AK_PT_controls")
now = lambda _was, v: bool(v)                           # un petit calcul peut finir avant que l'étape ait commencé à mesurer

burn = Course("feu", "Allumer une torche", screen, [
    Step("Mets le feu", "La torche est déjà choisie. Dans la liste des effets, clique sur Feu.",
         lambda: at.pane("Propriétés", "AK_PT_presets"), lambda: number() is not None, yes, ready),
    Step("Laisse les flammes se calculer", "Le calcul part tout seul. Le volet montre où il en est, et tu peux travailler pendant ce temps.",
         controls, burning, now, lit),
    Step("Règle la lumière", "Tire Halo. Les couleurs, la fumée et les braises se règlent aussi en direct, sans nouveau calcul.",
         controls, lambda: setting("halo"), None, lambda: every(lit(), head(25))),
    Step("Fais souffler le vent", "Tire Vent. Il change le mouvement des flammes : le volet propose de les recalculer.",
         controls, lambda: setting("vent"), None, lit),
    Step("Recalcule", "Clique sur Recalculer le feu, puis attends la fin du calcul.",
         controls, burning, now, windy),
    Step("Regarde", "Lance la lecture : les flammes penchent avec le vent.",
         lambda: at.play(), playing, yes, lambda: every(lit(), head(0))),
], end="Le feu prend aussi sur un texte ou une image, et ses flammes suivent un calque qui bouge.", tip="De vraies flammes, avec leur fumée et leurs braises")
