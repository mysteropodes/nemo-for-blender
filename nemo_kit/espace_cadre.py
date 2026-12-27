"""Le cadre du plan de dessin : la distance de ses bords au centre, qui ne saute jamais, et la grille gardée d'un dessin à l'autre."""
import math
import time
from bpy_extras.view3d_utils import location_3d_to_region_2d
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from . import espace_plan
from .reperes import gesture
from .style import ACCENT_HI, rgb
from .vue_prise import libre

SIZE = 5                                                # demi-largeur de la grille, en centaines de pixels
FARS = tuple(SIZE * k for k in (1, .85, .7, .55, .4, .25))      # où mettre les bords à tirer : le plus loin qui se voie en entier
EDGE = 36                                               # place gardée autour des poignées, en pixels d'écran
SOFT = .06                                              # le cadre glisse vers sa nouvelle taille : un tiers du chemin reste après ce temps, en secondes
GROW = 1.8                                              # il ne s'agrandit de lui-même que s'il est devenu bien trop petit
_now = {"far": float(SIZE), "goal": float(SIZE), "key": None, "at": 0.0}
_grid = {}


def seen(context, m, k):
    """Les poignées, à cette distance, se voient-elles toutes ?"""
    x0, y0, x1, y1 = libre(context.area)
    for x, y in (*espace_plan.SIDES.values(), (-1, 1)):
        q = location_3d_to_region_2d(context.region, context.region_data, m @ Vector((x * k, y * k, 0)))
        if not q or not (x0 + EDGE < q.x < x1 - EDGE and y0 + EDGE < q.y < y1 - EDGE):
            return False
    return True


def goal(context, m):
    """La taille voulue : la même tant que les poignées se voient. Un autre plan, ou la caméra quittée, la remet au plus grand"""
    best = next((k for k in FARS if seen(context, m, k)), FARS[-1])
    key = context.scene.ak_espace.kind, context.region_data.view_perspective == "CAMERA"
    was = _now["goal"]
    if gesture():                                       # la vue se tourne seule : ne pas enfler en route pour rétrécir à l'arrivée
        return min(was, best)
    if key != _now["key"] or best < was and not seen(context, m, was) or best >= was * GROW:
        _now["key"] = key
        return best
    return was


def far(context, m):
    """La distance du centre aux bords, à ce dessin. Elle ne bouge pas pendant un geste ; la vue qui se tourne seule, elle, la règle en route"""
    now = time.monotonic()
    step, _now["at"] = min(.05, now - _now["at"]), now
    if gesture("NEMO_KIT_OT_vue_glisse"):
        return _now["far"]
    _now["goal"] = g = goal(context, m)
    d = (g - _now["far"]) * math.exp(-step / SOFT)
    _now["far"] = g - d if abs(d) > .01 else g
    if _now["far"] != g:
        context.region.tag_redraw()
    return _now["far"]


def lines():
    """La grille à plat → (points, couleurs) : un trait par centaine de pixels, les deux axes plus francs, tout s'efface vers le bord"""
    P, C = [], []
    hot = rgb(ACCENT_HI)[:3]
    for flip in (False, True):
        for i in range(-SIZE, SIZE + 1):
            col, a = ((.95, .3, .35) if not flip else (.45, .8, .2), .9) if i == 0 else (hot, .5)
            for j in range(-SIZE, SIZE):
                for v in (j, j + 1):
                    k = max(abs(i), abs(v)) / SIZE
                    P.append((i, v, 0) if flip else (v, i, 0))
                    C.append((*col, a * (1 - .85 * k)))
    return P, C


def grid(sh):
    """La grille, prête à dessiner : elle ne change qu'avec la couleur du thème"""
    key = tuple(rgb(ACCENT_HI))
    if key not in _grid:
        _grid.clear()
        P, C = lines()
        _grid[key] = batch_for_shader(sh, "LINES", {"pos": P, "color": C})
    return _grid[key]


def forget():
    _grid.clear()
    _now.update(far=float(SIZE), goal=float(SIZE), key=None)
