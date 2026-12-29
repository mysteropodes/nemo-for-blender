"""Zoom régulier : entre deux clés d'échelle, le calque grandit de la même proportion à chaque image, au lieu de foncer au début et de traîner à la fin.
Des clés s'ajoutent entre les deux ; l'accélération choisie est gardée"""
import math
import bpy
from .cles_instant import tenues
from .comp import PX
from .gestes_cles import finish
from .reperes import T
from .tl_ops_base import UNDO, _Keyed

TAILLES = {"scale", "sx", "sy", "ech", "t_ech", "t_ex", "t_ey", "zoom"}      # ce qui se multiplie, au lieu de s'ajouter
PROCHE = .01                                            # moins d'un pour cent d'écart entre les deux clés : rien à régler
CRAN = .35                                              # une clé au moins chaque fois que la taille est multipliée par e puissance CRAN, soit 1,4

FIN = 200                                               # au-delà de 200 points par arrondi, rien ne se voit plus


def taille(fc):
    """Cette courbe règle-t-elle une taille ? « fx3_ech » comme « scale »"""
    nom = fc.data_path.split(".")[-1].strip('[]"')
    return nom in TAILLES or nom.startswith("fx") and nom.split("_", 1)[-1] in TAILLES


def paires(ks):
    """Les clés choisies qui se suivent ; ks : toutes les clés de la courbe"""
    return [(a, b) for a, b in zip(ks, ks[1:]) if a.select_control_point and b.select_control_point]


def libre(a, b):
    return min(a.co.y, b.co.y) > 1e-6 and abs(math.log(b.co.y / a.co.y)) > PROCHE and b.co.x - a.co.x > 1 and a.interpolation != "CONSTANT"


def points(fc, a, b):
    """[(image, valeur, pente)], des deux clés comprises : la part du chemin faite à chaque image reste la même, mais elle multiplie"""
    coupes = [q for q in fc.modifiers if not q.mute]     # un bruit posé sur la courbe reste par-dessus : il ne s'écrit pas dans les clés
    for q in coupes:
        q.mute = True
    try:
        return _points(fc, a, b)
    finally:
        for q in coupes:
            q.mute = False


def _points(fc, a, b):
    x0, y0, x1, y1 = a.co.x, a.co.y, b.co.x, b.co.y
    r, long_ = math.log(y1 / y0), x1 - x0
    val = lambda x: y0 * math.exp(r * (fc.evaluate(x) - y0) / (y1 - y0))
    n = max(2, math.ceil(abs(r) / CRAN), 1 if a.interpolation == "LINEAR" else 8)
    X = sorted({x0, x1, *(x0 + max(1, round(long_ * k / n)) for k in range(1, n) if max(1, round(long_ * k / n)) < long_)})
    e, out = min(.02, long_ / 100), []
    for x in X:
        g, d = max(x0, x - e), min(x1, x + e)
        out.append((x, val(x), (val(d) - val(g)) / (d - g)))
    return out


def regle(fc, P):
    """Pose ces points. Rend leurs clés"""
    X = [p[0] for p in P]
    for x, y, _s in P[1:-1]:
        fc.keyframe_points.insert(x, y, options={"FAST"})
    fc.update()
    ks = [min(fc.keyframe_points, key=lambda k: abs(k.co.x - x)) for x in X]
    for n, (k, (x, y, s)) in enumerate(zip(ks, P)):
        k.handle_left_type = k.handle_right_type = "FREE"
        if n:
            k.handle_left = (x - (x - X[n - 1]) / 3, y - s * (x - X[n - 1]) / 3)
        if n < len(P) - 1:
            k.interpolation = "BEZIER"
            k.handle_right = (x + (X[n + 1] - x) / 3, y + s * (X[n + 1] - x) / 3)
        k.select_control_point = True
    fc.update()
    return ks


def arrondis(o, fc, plus_grand):
    """Un texte ou un tracé très agrandi montre les facettes de ses courbes : assez de points pour que l'écart reste sous un quart de pixel. Jamais moins qu'avant"""
    d = o.data
    if o.type not in {"FONT", "CURVE"} or fc.data_path.split(".")[-1].strip('[]"') != "scale" or d.library:
        return
    haut = d.size if o.type == "FONT" else max((max(abs(v) for v in c[:2]) for c in o.bound_box), default=0) * 2
    n = min(FIN, math.ceil(math.sqrt(.3 * haut / 2 * PX * plus_grand / .25)))
    for q in [d, *(d.splines if o.type == "CURVE" else ())]:
        if q.resolution_u < n:
            q.resolution_u = n
    if 0 < d.render_resolution_u < n:
        d.render_resolution_u = n


class AK_OT_keys_zoom(_Keyed, bpy.types.Operator):
    "Entre deux clés d'échelle choisies, le calque grandit de la même proportion à chaque image : un grand zoom avance à vitesse régulière. L'accélération choisie est gardée"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_zoom", "Zoom régulier", UNDO

    def execute(self, context):
        O = {fc.as_pointer(): (o, fc) for o, fc, _k, _x in tenues(context) if taille(fc)}
        C = [fc for _o, fc in O.values()]
        L = [(fc, a, b) for fc in C for a, b in paires(sorted(fc.keyframe_points, key=lambda k: k.co.x))]
        if not L:
            self.report({"WARNING"}, "Choisir deux clés d'échelle qui se suivent")
            return {"CANCELLED"}
        bons = [(fc, points(fc, a, b)) for fc, a, b in L if libre(a, b)]
        if not bons:
            self.report({"WARNING"}, "Rien à régler : il faut deux tailles différentes, plus grandes que zéro")
            return {"CANCELLED"}
        done = [(fc, k) for fc, P in bons for k in regle(fc, P)]
        for o, fc in O.values():
            for g, P in bons:
                if g == fc and isinstance(o, bpy.types.Object):
                    arrondis(o, fc, max(p[1] for p in P))
        finish(done)
        T().redraw()
        return {"FINISHED"}


FIND = [("Zoom régulier", "Exponential Scale, échelle exponentielle, zoom infini, vitesse constante, grand zoom, plongée", "nemo_kit.keys_zoom", {}, 1)]


def in_menu(l):
    l.operator("nemo_kit.keys_zoom")


def register():
    bpy.utils.register_class(AK_OT_keys_zoom)


def unregister():
    bpy.utils.unregister_class(AK_OT_keys_zoom)
