"""Les leçons des parcours guidés, fin : les cycles et la couleur d'Animation 2D"""
import math
import bpy
from . import parcours_lieux as at
from .parcours_gestes import Course, S, Step, bigger, every, head, hold, pick, playing, take, yes
from .parcours_lecons_outils import brush, flat, scribble, sheets, wave
from .reperes import T

NAME = "Dessin"


def line():
    """Le calque de trait"""
    return next((o for o in sheets() if o.name == NAME), None)


def boxes(a, b):
    """Les cases de a à b"""
    w, area, _c, y0, y1 = at.row(NAME)
    r, u = at.region(area, "WINDOW"), T().px
    return at.place(w, r, at.frame_x(w, r, a) - u(3), y0, at.frame_x(w, r, b + 1) + u(3), y1)


def poses():
    from . import anim2d
    o = line()
    return tuple(f for f, k in anim2d.keys(o).items() if k == "FULL") if o else ()


def strokes():
    from . import anim2d
    o = line()
    return sum(len(f.drawing.strokes) for lay in o.data.layers for f in lay.frames) if anim2d.drawn(o) else 0


def chosen():
    from . import cases
    return cases.span[1:] if cases.span and NAME in cases.span[0] else ()


def swing(s):
    """Une tige qui penche, en trois dessins"""
    flat(s)
    bpy.ops.nemo_kit.frames(do="LAYER")
    o = line()
    for f, up in ((0, -160), (4, 0), (8, 160)):
        scribble(o, f, wave(640, up))


def select():
    from . import cases
    if chosen() and max(chosen()) >= 8:
        return False
    cases.span = ((NAME,), 0, 11)
    return True


def there_and_back():
    if len(poses()) >= 5:
        return False
    select()
    bpy.ops.nemo_kit.frames(do="PINGPONG")
    return True


cycle = Course("cycle", "Un cycle qui se corrige", swing, [
    Step("Choisis les dessins", "Glisse sur les cases, du premier dessin au dernier.",
         lambda: boxes(0, 11), chosen, lambda was, now: now != was and bool(now) and now[0] <= 0 and now[1] >= 8, lambda: head(0)),
    Step("Fais-les revenir", "Clic droit sur ces cases, puis Aller-retour : 1-2-3-2-1.",
         lambda: boxes(0, 11), lambda: len(poses()), bigger, select),
    Step("Corrige un dessin", "Les cases cerclées de blanc sont ce même dessin. Ajoute un trait : il va dans les deux.",
         lambda: at.framed() + boxes(4, 15), strokes, lambda was, now: now >= was + 2, lambda: every(there_and_back(), head(4), brush())),
    Step("Regarde", "‹Entrée› lance la lecture.",
         lambda: at.framed(), playing, yes, there_and_back),
], end="« Rendre indépendant », dans le même menu, détache une case.", tip="Répéter des dessins sans les refaire")


# ---------------------------------------------------------------- la couleur
def ball(x, y, rx, ry):
    return [(x + rx * math.cos(i / 40 * math.tau), y + ry * math.sin(i / 40 * math.tau)) for i in range(41)]


def bounce(s):
    """Une balle en trois dessins, avec ses intervalles"""
    from . import tween
    flat(s)
    bpy.ops.nemo_kit.frames(do="LAYER")
    o = line()
    for f, p in ((0, (300, 500, 90, 70)), (8, (640, 220, 72, 92)), (16, (980, 500, 90, 70))):
        scribble(o, f, ball(*p))
    tween.apply([(o, 0, 8), (o, 8, 16)], {})


def painted():
    """Combien d'images le calque de couleur remplit"""
    from . import bucket, couleur
    c = couleur.mate(line()) if line() else None
    return sum(bool(bucket.groups(f.drawing)) for f in c.data.layers[0].frames) if c else 0


def mine():
    """Le calque de trait choisi : sans lui, le pot en ouvrirait un autre"""
    if bpy.context.view_layer.objects.active == line():
        return False
    pick(NAME)
    return True


def aside(on):
    if S().ak_pot.apart == on:
        return False
    S().ak_pot.apart = on
    return True


def poured():
    if painted():
        return False
    from . import bucket
    x, y = scribble_spot()
    aside(True)
    bucket.pour(bpy.context, line(), (x, y))
    return True


def scribble_spot():
    """Le milieu de la balle à la première image, dans le dessin du calque"""
    P = [p.position for p in line().data.layers[0].frames[0].drawing.strokes[0].points]
    return tuple(sum(p[i] for p in P) / len(P) for i in (0, 1))


color = Course("couleur", "Colorier toute la suite", bounce, [
    Step("Prends le pot", "Clique sur le pot de peinture.",
         lambda: at.tool("BUCKET"), lambda: hold() == "BUCKET", yes, lambda: every(head(0), mine(), take("SELECT"))),
    Step("Mets la couleur à part", "Dans Propriétés, coche « Sur un calque de couleur ».",
         lambda: at.pane("Propriétés", "AK_PT_selected"), lambda: S().ak_pot.apart, yes, lambda: every(mine(), take("BUCKET"), aside(False))),
    Step("Clique dans la balle", "Toute la suite se remplit, intervalles compris.",
         lambda: at.framed(), painted, bigger, lambda: every(mine(), take("BUCKET"), aside(True), head(0))),
    Step("Regarde", "‹Entrée› lance la lecture.",
         lambda: at.framed(), playing, yes, poured),
], end="Corrige un dessin : sa couleur se refait. Un nouveau clic change la couleur partout.", tip="Le pot sur son propre calque, pour toutes les images")
