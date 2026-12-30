"""Les leçons des parcours guidés, suite : un dessin colorié, puis tous les autres"""
import math
import bpy
import numpy as np
from . import parcours_lieux as at, traits_pose
from .parcours_gestes import Course, S, Step, bigger, every, fewer, head, take, yes
from .parcours_lecons_2d import aside, line, mine, painted
from .parcours_lecons_outils import flat, scribble

POSES = {0: (330, 420, .12), 6: (520, 330, -.2), 12: (720, 400, .05)}             # où est le poisson, et comme il penche
PEINT = {(-60, -50): (.9, .3, .04), (-20, 30): (.95, .65, .08), (80, -25): (1, 1, 1)}    # le corps, la nageoire et l'œil ; la queue reste à faire


def ici(f, P):
    """Des points du poisson, à leur place dans la compo sur ce dessin"""
    x, y, a = POSES[f]
    c, s = math.cos(a), math.sin(a)
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in P]


def ovale(x, y, a, b, n, d=0.0):
    """Un rond pas tout à fait pareil d'un dessin à l'autre"""
    T = [d + math.tau * i / n for i in range(n + 1)]
    return [(x + a * (1 + .02 * math.sin(3 * t + 5 * d)) * math.cos(t), y + b * math.sin(t)) for t in T]


def fish(s):
    """Un poisson refait à la main trois fois ; une bulle arrive au dernier dessin"""
    flat(s)
    bpy.ops.nemo_kit.frames(do="LAYER")
    o = line()
    for i, f in enumerate(POSES):
        L = [ovale(0, 0, 150, 95, 60 + 7 * i, i), [(-132, -42), (-250, -92 + 8 * i), (-222, 0), (-250, 92 - 8 * i), (-132, 42)], ovale(80, -25, 22, 22, 24, i),
             [(0, 8), (-62, 22 + 4 * i), (-14, 62), (0, 8)]]
        L += [ovale(205, -120, 34, 34, 30)] if f == 12 else []
        for P in L[i:] + L[:i]:                         # jamais dans le même ordre : c'est la forme qui compte
            scribble(o, f, ici(f, P))
    aside(True)                                         # remet le pot sur tous les dessins
    s.ak_pot.frames = "ONE"
    peint(PEINT)


def peint(Q):
    """Le pot sur le premier dessin, sans garder ces couleurs dans la main"""
    from . import bucket
    o, b = line(), S().tool_settings.gpencil_paint.brush
    if b is None:
        return
    here, avant = S().frame_current, tuple(b.color)
    S().frame_set(0)
    for p, col in Q.items():
        b.color = col
        bucket.pour(bpy.context, o, tuple(traits_pose.plane(o, S())[1](np.array(ici(0, [p]), float))[0]))
    b.color = avant
    S().frame_set(here)


def nombre():
    """Combien de zones le premier dessin a de coloriées"""
    from . import bucket, couleur
    c = couleur.mate(line()) if line() else None
    d = bucket.shown(c.data.layers[0], 0) if c else None
    return len(bucket.groups(d)) if d else 0


def doutes():
    """{image: combien de zones à vérifier}"""
    from . import coloriage, couleur
    c = couleur.mate(line()) if line() else None
    return coloriage.tous_doutes(c) if c else {}


def devant():
    """Le dessin affiché a une zone à vérifier"""
    return S().frame_current in doutes()


def pot():
    return every(mine(), take("BUCKET"))


def whole():
    """Le premier dessin fini"""
    if nombre() > len(PEINT):
        return False
    peint({(-200, 0): (.85, .06, .05)})
    return True


def coloured():
    """Tous les dessins coloriés, la bulle à vérifier"""
    from . import coloriage
    done = whole()
    if painted() < len(POSES) or not doutes():
        coloriage.colorie_tout(bpy.context, line(), 0, list(POSES))
        done = True
    return done


following = Course("coloriage", "Colorier d'après un dessin", fish, [
    Step("Finis ce dessin", "Il manque la queue. Clique dedans avec le pot, dans la couleur de ton choix.",
         lambda: at.framed(), nombre, bigger, lambda: every(head(0), pot())),
    Step("Colorie les autres", "Dans Propriétés, clique sur « D'après ce dessin ».",
         lambda: at.pane("Propriétés", "AK_PT_selected"), painted, bigger, lambda: every(whole(), head(0), pot())),
    Step("Trouve ce qui est à vérifier", "Au même endroit, clique sur « À vérifier » : il t'y emmène.",
         lambda: at.pane("Propriétés", "AK_PT_selected"), devant, yes, lambda: every(coloured(), head(0), pot())),
    Step("Colorie la bulle", "Elle n'est pas dans le premier dessin : un repère orange la montre. Clique dedans.",
         lambda: at.framed(), lambda: sum(doutes().values()), fewer, lambda: every(coloured(), head(12), pot())),
], end="Une fiche couleur sert aussi de modèle : choisis son calque sous « Colorier la suite ».", tip="Un dessin en couleurs, et les autres suivent, même refaits à la main")
