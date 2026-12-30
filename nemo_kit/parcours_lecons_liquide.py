"""Les leçons des parcours guidés, suite : deux ronds qui fusionnent comme des gouttes, avec l'effet Fusion liquide"""
import bpy
from . import fx, fx_calques, fx_ui, panes, parcours_lieux as at
from .fx_pile import prop, stack
from .parcours_gestes import LOC, Course, S, Step, bigger, every, head, key, pick, playing, pose, show, take, yes
from .parcours_lecons_outils import find_effect
from .parcours_lieux import obj, shape

KIND, BIG, DROP = "liquide", "Grand rond", "Goutte"
FAR, NEAR, LATER = (1010, 380), (700, 380), 25          # la goutte part de loin, puis touche le grand rond
EFFECTS = fx_ui.AK_PT_controls.bl_category


def screen(s):
    shape(BIG, "ELLIPSE", 330, (440, 380), at.SUN)
    shape(DROP, "ELLIPSE", 190, FAR, at.SUN)


def sheet():
    return next(iter(fx_calques.adjusts(S())), None)


def number():
    """Le numéro de l'effet sur le calque d'effets"""
    return next((i for i, k, *_ in stack(sheet()) if k == KIND), None) if sheet() else None


def glue():
    """Le rayon : jusqu'où deux ronds s'attirent"""
    i = number()
    return 0 if i is None else round(sheet().get(prop(i, "rayon"), 0), 1)


def ready():
    """Un calque d'effets choisi, et l'effet en vue dans la liste"""
    find_effect("Fusion liquide")
    done = take("SELECT")
    if sheet() is None:
        pick()
        bpy.ops.nemo_kit.add_layer(kind="ADJUST")
        done = True
    return every(done, pick(sheet().name), key(DROP, LOC, 0))


def merged():
    """L'effet posé, la tête de lecture une seconde plus loin"""
    done = ready()
    if number() is None:
        fx.add(bpy.context, sheet(), KIND)
        done = True
    return every(done, head(LATER))


def moved():
    """La goutte a sa clé d'arrivée, et le volet montre les réglages de l'effet"""
    done = every(merged(), key(DROP, LOC, LATER, NEAR), pick(sheet().name))
    panes.show(bpy.context, EFFECTS)
    return done


merging = Course("gouttes", "Des ronds qui fusionnent", screen, [
    Step("Pose l'effet", "Un calque d'effets est déjà au-dessus des ronds. Dans la liste des effets, clique sur Fusion liquide.",
         lambda: at.pane("Propriétés", "AK_PT_presets"), lambda: number() is not None, yes, ready),
    Step("Approche la goutte", "Tire la Position de Goutte vers la gauche : avant de se toucher, les deux ronds s'étirent l'un vers l'autre.",
         lambda: at.value(DROP, LOC) + at.layer(DROP), lambda: pose(DROP), None, lambda: every(merged(), show(DROP, LOC))),
    Step("Colle plus fort", "Augmente le Rayon : les ronds se rejoignent de plus loin.",
         lambda: at.pane(EFFECTS, "AK_PT_controls"), glue, bigger, moved),
    Step("Regarde", "Lance la lecture : la goutte arrive et se fond dans le grand rond.",
         lambda: at.play(), playing, yes, lambda: every(moved(), head(0))),
], end="Tout ce qui est sous le calque d'effets fusionne : des formes, un texte, des copies du duplicateur.", tip="Des formes qui se collent comme des gouttes d'eau")
