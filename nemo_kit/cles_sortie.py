"""Une sortie toute prête à partir de l'entrée : les clés choisies sont recopiées à l'envers plus loin, l'entrée ne change pas.
Elle part de la tête de lecture. Si celle-ci est encore dans l'entrée, la sortie se cale sur la fin des calques."""
import bpy
from bpy.props import BoolProperty, EnumProperty
from . import drawings, tl_keys
from .cles_instant import lots, tenues
from .gestes_cles import finish, renverse
from .reperes import T
from .tl_ops_base import UNDO, _Keyed

ORDRE = (("ALL", "Créer la sortie", "Recopie les clés choisies à l'envers à partir de la tête de lecture : le calque arrivé en dernier part en premier. L'entrée ne change pas"),
         ("LAYER", "Créer la sortie, dans l'ordre des arrivées", "Recopie les clés choisies à l'envers à partir de la tête de lecture : le calque arrivé en premier part en premier"))
AJOUTE = ("location", "rotation_euler", "rotation_quaternion")


def fin(context, L):
    """La dernière image où tous ces calques se voient, comptée depuis la tête de lecture"""
    t, sc = T(), context.scene
    F = [t.span_of(o, sc)[1] + t.late(o, t.BAR) for o in dict.fromkeys(q[0] for q in L) if o in t.layers(context)]
    return min(F + [sc.frame_end]) - sc.frame_current


def sommes(L, ordre, finit, bout):
    """[(lot, somme)] : l'image x d'une clé, comptée depuis la tête de lecture, devient somme - x. Et : la sortie finit-elle avec les calques ? None : pas la place"""
    X = [q[3] for q in L]
    G = [(g, min(q[3] for q in g), max(q[3] for q in g)) for g in lots(L, "LAYER" if ordre == "LAYER" else None)]
    S = [b + a - min(X) for _g, a, b in G]              # chacun part après le premier d'autant qu'il est arrivé après lui
    longue, tard = max(X) - min(X), False
    d = -longue if finit else 0
    if d <= max(X):                                     # la tête de lecture est encore dans l'entrée
        d, tard = bout - longue, True
        if d <= max(X):
            return None, tard
    return [(g, s + d) for (g, _a, _b), s in zip(G, S)], tard


def _valeur(fc, ks, v):
    """Ce que devient une valeur recopiée : la sortie part de la valeur v du moment, et va où l'entrée commençait"""
    s, e = ks[0].co.y, ks[-1].co.y
    if abs(v - e) < 1e-6:
        return lambda y: y
    if fc.data_path.split(".")[-1] in AJOUTE or abs(e - s) < 1e-6:      # une position : le même trajet, depuis là où est le calque
        return lambda y: y + v - e
    return lambda y: s + (y - s) * (v - s) / (e - s)


def _fige(ks, fc):
    """La dernière clé de l'entrée garde son arrivée, puis tient sa valeur jusqu'à la sortie"""
    k = ks[-1]
    if tl_keys.around(fc, k)[1] is None:
        l = k.handle_left.copy()
        k.handle_left_type = k.handle_right_type = "FREE"
        k.handle_left, k.handle_right = l, (k.co.x + max(1, k.co.x - l.x), k.co.y)
        if k.interpolation != "CONSTANT":               # un rebond oscillerait même entre deux valeurs égales
            k.interpolation = "BEZIER"


def recopie(fc, ks, somme):
    """Pose la copie retournée de ces clés d'une courbe ; rend ses clés"""
    ks.sort(key=lambda k: k.co.x)
    m = _valeur(fc, ks, fc.evaluate(somme - ks[-1].co.x))
    _fige(ks, fc)
    notes = [(tuple(k.co), tuple(k.handle_left), tuple(k.handle_right), {n: getattr(k, n) for n in tl_keys.SAME}) for k in ks]
    for k in ks:
        tl_keys.pick_key(k, False)
    P, loin = fc.keyframe_points, max(k.co.x for k in fc.keyframe_points) + 10 - notes[0][0][0]
    for (x, y), *_reste in notes:                       # d'abord après toutes les autres : aucune ne se fait écraser
        P.insert(x + loin, m(y), options={"FAST"})
    N = list(P)[-len(notes):]
    for k, (_co, l, r, same) in zip(N, notes):
        for n, v in same.items():
            setattr(k, n, v)
        k.handle_left, k.handle_right = (l[0] + loin, m(l[1])), (r[0] + loin, m(r[1]))
        tl_keys.pick_key(k)
    renverse(N, somme + loin)
    N[-1].handle_left = N[-1].handle_left.x, N[-1].co.y      # rien ne bouge avant le départ
    return N


class AK_OT_keys_exit(_Keyed, bpy.types.Operator):
    "Recopier l'entrée à l'envers pour en faire la sortie"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_exit", "Créer la sortie", UNDO
    mode: EnumProperty(items=ORDRE)
    finish_here: BoolProperty(name="Finir à la tête de lecture", description="La sortie se termine à la tête de lecture au lieu d'y commencer")

    @classmethod
    def description(cls, context, p):
        return next(q[2] for q in ORDRE if q[0] == p.mode)

    def execute(self, context):
        L = [q for q in tenues(context) if not drawings.mine(q[1])]
        if len({q[3] for q in L}) < 2:
            self.report({"WARNING"}, "Choisir au moins deux clés")
            return {"CANCELLED"}
        S, tard = sommes(L, self.mode, self.finish_here, fin(context, L))
        if S is None:
            self.report({"WARNING"}, "Pas la place pour la sortie avant la fin du calque : avancer la tête de lecture ou allonger le calque")
            return {"CANCELLED"}
        done = []
        for G, s in S:
            C = {}
            for _o, fc, k, x in G:
                C.setdefault(fc.as_pointer(), (fc, k.co.x - x, []))[2].append(k)
            for fc, la, ks in C.values():
                done += [(fc, k) for k in recopie(fc, ks, s + 2 * la)]
        finish(done)
        T().redraw()
        if tard:
            self.report({"INFO"}, "Sortie posée à la fin du calque")
        return {"FINISHED"}


FIND = [(n, "Exit animation, animate out, sortie, disparition, aller-retour, dupliquer à l'envers", "nemo_kit.keys_exit", {"mode": k}, 1) for k, n, _d in ORDRE]


def in_menu(l):
    for k, n, _d in ORDRE:
        l.operator("nemo_kit.keys_exit", text=n).mode = k


def depuis_la_barre(context, kind, event):
    """Le bouton de la barre des clés ; Maj : finir à la tête de lecture. Alt : dans l'ordre des arrivées"""
    if kind == "EXIT":
        alt, maj = (event.alt, event.shift) if event is not None else (False, False)
        bpy.ops.nemo_kit.keys_exit("EXEC_DEFAULT", True, mode="LAYER" if alt else "ALL", finish_here=maj)
    return kind == "EXIT"


def register():
    bpy.utils.register_class(AK_OT_keys_exit)


def unregister():
    bpy.utils.unregister_class(AK_OT_keys_exit)
