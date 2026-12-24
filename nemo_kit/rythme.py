"""Poser des cases vides selon un rythme, avant de dessiner : tant de dessins entre deux poses, serrés ou écartés comme on le veut.
Chaque dessin fait le même bout de chemin ; c'est le temps qu'il reste affiché qui change. La pelure saute les cases vides : on voit toujours les deux poses."""
import bpy
import numpy as np
from bpy.props import EnumProperty, IntProperty
from . import anim2d, cases, ease_curve, jumeaux, reperes, tween, tween_lu
from .reperes import T, in_comp

PACE = [q for q in tween.EASES if q[0] in {"SOFT", "LINEAR", "OUT", "IN", "HARD"}]


def places(n, length, curve):
    """Où poser n dessins dans un intervalle de length images : leurs rangs, de 1 à length - 1, tous différents"""
    ease = ease_curve.bezier_ease(curve)
    X = np.linspace(0, 1, 2001)
    Y = np.maximum.accumulate([ease(x) for x in X]) + X * 1e-9
    n = min(n, length - 1)
    F = [int(round(float(np.interp(i / (n + 1), Y, X)) * length)) for i in range(1, n + 1)]
    for i in range(n):                                  # deux dessins ne tiennent pas sur la même image
        F[i] = max(F[i], F[i - 1] + 1 if i else 1)
    for i in reversed(range(n)):
        F[i] = min(F[i], F[i + 1] - 1 if i < n - 1 else length - 1)
    return F


def around(o, f):
    """(pose de départ, pose d'arrivée ou rien) autour de l'image f ; les intermédiaires calculés et les cases vides ne comptent pas"""
    L = [k for k, v in anim2d.keys(o).items() if v == "FULL"]
    k = anim2d.holder(L, f)
    return k, None if k is None else anim2d.after(L, f)


def lay(o, k, e, n, length, curve):
    """Pose les cases vides après la pose k ; la pose d'arrivée e recule ou avance si la durée change → leurs images"""
    ks = anim2d.keys(o)
    if e is None:
        old = [q for q in ks if q > k]
    else:
        old = [q for q in ks if k < q < e]
    anim2d.drop(o, old)                                 # rien n'est perdu : ce sont des intermédiaires calculés ou des cases vides
    if tween_lu.read(o, k)["step"]:
        tween_lu.write(o, k, {**tween_lu.read(o, k), "step": 0, "sig": 0}, "")
    if e is not None and length != e - k:
        anim2d.shift(o, e, k + length - e)
    F = [k + q for q in places(n, length, curve)]
    for f in F:
        anim2d.blank(o, f)
    if e is None:                                       # pas encore de pose d'arrivée : sa case l'attend, vide elle aussi
        anim2d.blank(o, k + length)
    jumeaux.align(o)
    anim2d.touch(o)
    return F


class AK_OT_pace(bpy.types.Operator):
    "Poser des cases vides entre deux poses, déjà espacées au bon rythme. Il ne reste qu'à les dessiner"
    bl_idname = "nemo_kit.pace"
    bl_label = "Poser des cases vides"
    bl_options = {"REGISTER", "UNDO"}
    n: IntProperty(name="Dessins", description="Combien de dessins entre les deux poses", min=1, max=48, default=3)
    length: IntProperty(name="Durée", description="Nombre d'images d'une pose à l'autre. La suite recule ou avance", min=2, max=600, default=12)
    pace: EnumProperty(name="Rythme", items=[(k, n, "") for k, n, _c in PACE], default="SOFT")

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.scene.ak_2d and bool(anim2d.targets(context))

    def ends(self, context):
        o = context.object if anim2d.drawn(context.object) else anim2d.targets(context)[0]
        return o, *around(o, cases.range_of(context)[0])

    def invoke(self, context, event):
        _o, k, e = self.ends(context)
        a, b = cases.range_of(context)
        if k is None:
            self.report({"INFO"}, "Dessine d'abord la pose de départ")
            return {"CANCELLED"}
        self.length = e - k if e is not None and e - k > 1 else max(2, b + 1 - k) if b > a else self.length
        return context.window_manager.invoke_props_dialog(self, width=300, confirm_text="Poser")

    def draw(self, context):
        l = self.layout
        c = l.column(align=True)
        c.prop(self, "n")
        c.prop(self, "length")
        l.grid_flow(columns=2, even_columns=True, align=True).prop(self, "pace", expand=True)
        k = self.ends(context)[1]
        if k is not None:
            z = context.scene.frame_start if context.scene.ak_frames else 0
            L = places(self.n, self.length, self.curve())
            l.label(text="Images : {}".format("  ".join(str(k + q - z) for q in L[:14]) + ("…" if len(L) > 14 else "")))
            if len(L) < self.n:
                l.label(text="La durée est trop courte pour tous les dessins", icon="INFO")

    def curve(self):
        return next(c for k, _n, c in PACE if k == self.pace)

    def execute(self, context):
        o, k, e = self.ends(context)
        if k is None:
            self.report({"INFO"}, "Dessine d'abord la pose de départ")
            return {"CANCELLED"}
        if o.hide_select:
            self.report({"INFO"}, "Ce calque est verrouillé")
            return {"CANCELLED"}
        F = lay(o, k, e, self.n, self.length, self.curve())
        cases.span = None
        context.scene.frame_set(F[0])
        tween.soon(o)
        for a in reperes.partout(context):
            a.tag_redraw()
        T().redraw()
        return {"FINISHED"}


classes = (AK_OT_pace,)
FIND = [("Poser des cases vides selon un rythme…", "Timing chart, charte d'intervalles, espacement, inbetween, cases vides, assistant d'intervalles", "nemo_kit.pace", {}, 0)]


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
