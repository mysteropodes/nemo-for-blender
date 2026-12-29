"""Les leçons des parcours guidés, suite : une palette relevée, reliée aux calques, rangée dans un dossier"""
import bpy
from . import palette, panes, parcours_lieux as at, workshop
from .couleurs import hexa
from .parcours_gestes import Course, Step, bigger, every, pick, take, yes
from .parcours_lieux import obj, shape

DISC, SKY, HILL, TAB = "Soleil", "Ciel", "Colline", workshop.AK_PT_tools.bl_category


def scene_two(s):
    """Un ciel, un soleil, une colline"""
    shape(SKY, "RECT", 1500, (640, 360), (.02, .16, .24))
    shape(DISC, "ELLIPSE", 260, (640, 380), (.95, .45, .1))
    shape(HILL, "ELLIPSE", 900, (640, 1000), (.9, .8, .62))
    bpy.context.window_manager.ak_pal_lieu = "PROJET"


def fold():
    """Le volet Outils devant, la palette seule dépliée"""
    wm = bpy.context.window_manager
    panes.show(bpy.context, TAB, "R")
    for k in workshop.TOOLS:
        setattr(wm, "ak_open_" + k, k == "palette")
    wm.ak_pal_lieu, wm.ak_pal_where, wm.ak_pal_edit = "PROJET", "FILL", False


def _top(h):
    p = at.pane(TAB, "AK_PT_tools")[0]
    x0, y0, x1, y1 = p.rect
    return [at.Place(p.window, (x0, max(y0, y1 - h * bpy.context.preferences.system.ui_scale), x1, y1))]


def top(h):
    """Le haut du volet, sur h points : la suite est à d'autres outils"""
    return lambda: _top(h)


def mine():
    """La palette que la leçon a relevée, celle que portent ses calques"""
    U = {u for n in (DISC, SKY, HILL) if obj(n) for u in palette.links(obj(n)).values()}
    return next((p for p in palette.every() if any(w.uid in U for w in p.swatches)), None)


def begin():
    fold()
    return every(take("SELECT"), pick())


def taken():
    """La palette relevée, et montrée"""
    begin()
    if mine() is None:
        bpy.ops.nemo_kit.palette("EXEC_DEFAULT", do="COMP")
        return True
    palette.store().ak_palette_i = next(i for i, p in enumerate(palette.every()) if p == mine())
    return False


def chosen():
    return every(taken(), pick(DISC))


def colors():
    return tuple(hexa(w.color) for w in mine().swatches) if mine() else ()


def worn():
    """La teinte que porte le soleil"""
    return next(iter(palette.links(obj(DISC)).values()), "") if obj(DISC) else ""


def opened():
    done = taken()
    bpy.context.window_manager.ak_pal_edit = True
    return done


swatches = Course("palette", "Une palette pour tout le film", scene_two, [
    Step("Relève les couleurs", "Clique sur « Relever les couleurs de la compo ». Le menu à gauche du nom l'a aussi.", top(130), lambda: len(palette.every()), bigger, begin),
    Step("Donne une teinte au soleil", "Il est choisi : clique sur une autre pastille, il en prend la couleur.", top(190), worn, None, chosen),
    Step("Change la teinte", "Clique sur la première couleur et prends-en une autre : les calques reliés suivent.", top(190), colors, None, opened),
    Step("Range la palette", "Ouvre le menu à gauche du nom, puis Ranger dans un dossier. Écris un nom de dossier et valide.", top(190), lambda: bool(mine() and mine().dossier), yes, taken),
], end="L'onglet Bibliothèque garde une palette pour tous tes projets. Le même menu l'enregistre dans un fichier à envoyer.", tip="Relever des couleurs, les relier aux calques, ranger la palette")
