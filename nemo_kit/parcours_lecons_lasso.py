"""Les leçons des parcours guidés, suite : couper et déplacer un bout de dessin au lasso"""
import math
import bpy
import numpy as np
from . import lasso_main, lasso_traits, parcours_lieux as at, traits_pose
from .parcours_gestes import Course, S, Step, bigger, every, head, hold, pick, take, yes
from .parcours_lecons_2d import NAME, line
from .parcours_lecons_outils import flat, scribble

HAUT = [(660, 60), (1000, 60), (1000, 420), (660, 420)]        # autour de la fleur, en pixels de la compo


def flower(s):
    """Une fleur sur sa tige, dans un pot"""
    flat(s)
    bpy.ops.nemo_kit.frames(do="LAYER")
    o, T = line(), [math.tau * i / 90 for i in range(91)]
    scribble(o, 0, [(830 - 190 * (1 - i / 30) ** 2, 220 + 300 * (1 - i / 30)) for i in range(31)])
    scribble(o, 0, [(830 + (74 + 24 * math.cos(6 * t)) * math.cos(t), 210 + (74 + 24 * math.cos(6 * t)) * math.sin(t)) for t in T])
    scribble(o, 0, [(560, 520), (720, 520), (700, 640), (580, 640), (560, 520)])


def held():
    return lasso_main.tenue(bpy.context) if line() else None


def drawing():
    from . import bucket
    return bucket.shown(line().data.layers[0], S().frame_current) if line() else None


def mark():
    """Ce qui change quand le dessin change"""
    return lasso_traits.empreinte(drawing()) if drawing() else 0


def mine():
    return bpy.context.view_layer.objects.active != line() and pick(NAME)


def ready():
    return every(head(0), mine(), take("LASSO"))


def free():
    """Rien de pris"""
    done = every(ready(), held() is not None)
    lasso_main.garde(None)
    return done


def taken():
    done = ready()
    if held() is None:
        lasso_main.entoure(bpy.context, [traits_pose.plane(line(), S())[1](np.array(HAUT, float))])
        done = True
    return done


cutting = Course("lasso", "Couper et déplacer au lasso", flower, [
    Step("Prends le lasso", "Appuie sur ‹L›.",
         lambda: at.framed(), lambda: hold() == "LASSO", yes, lambda: every(head(0), mine(), take("SELECT"))),
    Step("Entoure la fleur", "Tiens le bouton et fais le tour de la fleur, tige coupée. Il se ferme quand tu lâches.",
         lambda: at.framed(), lambda: held() is not None, yes, free),
    Step("Déplace-la", "Tire à l'intérieur du cadre. La tige se coupe juste au bord du lasso.",
         lambda: at.framed(), mark, None, taken),
    Step("Tourne-la", "Tire le rond au-dessus du cadre. Les carrés agrandissent.",
         lambda: at.framed(), mark, None, taken),
    Step("Fais-en une autre", "Tire encore en tenant ‹Alt› : une copie part, la première reste.",
         lambda: at.framed(), lambda: len(drawing().strokes) if drawing() else 0, bigger, taken),
], end="Des clics au lieu d'un tour à main levée font un lasso à bords droits. ‹Maj› ajoute, ‹Suppr› efface.", tip="Prendre un bout de dessin, trait et couleur")
