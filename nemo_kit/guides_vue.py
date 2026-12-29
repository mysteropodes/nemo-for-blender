"""Changer de point de vue sur le décor en perspective : à hauteur d'œil, contre-plongée, plongée, vue d'en haut, cadre penché. Le dessin suit, comme quand on tire un coin.
Le calcul est dans perspective_vue.py ; le décor, dans guides_decor.py."""
import bpy
from bpy.props import EnumProperty, IntProperty, PointerProperty
from . import guides_decor, perspective_vue as calcul

PRETS = {"O_OEIL": (0, "À hauteur d'œil"), "O_CONTRE": (-14, "Contre-plongée"), "O_PLONGEE": (30, "Plongée"), "O_DESSUS": (62, "Vue d'en haut")}
OEIL = "FFFFFF"
PAS = .12                                               # degrés par pixel tiré, dans une compo de 1920 × 1080
CRAN = 2                                                # degrés : l'œil s'arrête droit en passant par là


def regarde(s, plongee=None, tour=None, penche=None):
    """Le décor de cette compo, vu d'ailleurs. Rien : cet angle ne change pas"""
    D, d = guides_decor.lit(s), s.ak_perspective
    a = calcul.angles(D) if D is not None else None
    if a is None:
        return False
    q = calcul.pivot(D, tuple(d.pivot))
    E = calcul.regarde(D, *(float(v) if n is None else n for v, n in zip(a, (plongee, tour, penche))), q)
    if E is None:
        return False
    d.pivot = q
    guides_decor.change(s, D, E, guides_decor.geste["depart"] is None)
    return True


def poignees(s):
    """L'œil : une poignée qui reste au bord gauche, avec de la place au-dessus et au-dessous. La tirer tourne autour du décor"""
    D = guides_decor.lit(s)
    return [] if s.ak_flot.lock or s.ak_perspective.cale else [("oeil", (D.w * .05, D.h * .68), OEIL)]


def bouge(s, dx, dy):
    """La poignée de l'œil est tirée : vers le haut il monte, sur le côté il tourne"""
    D = guides_decor.lit(s)
    a = calcul.angles(D)
    if a is None:
        return
    p, t = a[0] - dy * PAS / D.u, a[1] - dx * PAS / D.u
    regarde(s, 0 if abs(p) < CRAN else p, t)


def _lu(i):
    def f(self):
        D = guides_decor.lit(self.id_data)
        a = calcul.angles(D) if D is not None else None
        return round(float(a[i])) if a is not None else 0
    return f


def _mis(nom):
    def f(self, v):
        if v != getattr(self, nom):                     # un angle affiché rond ne se corrige pas tout seul
            regarde(self.id_data, **{nom: v})
    return f


class Regard(bpy.types.PropertyGroup):
    """Les angles se lisent sur le décor : rien n'est enregistré ici"""
    plongee: IntProperty(name="Plongée", description="Vers le bas ; en dessous de zéro, contre-plongée", min=calcul.BAS, max=calcul.HAUT, get=_lu(0), set=_mis("plongee"), options={"SKIP_SAVE"})
    tour: IntProperty(name="Tourner", min=0, max=90, get=_lu(1), set=_mis("tour"), options={"SKIP_SAVE"})
    penche: IntProperty(name="Pencher", min=-calcul.PENCHE, max=calcul.PENCHE, get=_lu(2), set=_mis("penche"), options={"SKIP_SAVE"})


def rangees(s):
    """Les réglages du décor, et ceux du point de vue"""
    out = guides_decor.rangees(s)
    if s.ak_perspective.kind == "OFF":
        return out
    return out + [[("say", "", "Point de vue"), *(("do", k, n) for k, (_a, n) in PRETS.items())],
                  [("step", "o.plongee", "Plongée", calcul.BAS, calcul.HAUT, 1, "°"), *([("step", "o.tour", "Tourner", *calcul.COTES, 1, "°")] if s.ak_flot.pmode != "1" else []),
                   ("step", "o.penche", "Pencher", -calcul.PENCHE, calcul.PENCHE, 1, "°")]]


class AK_OT_point_de_vue(bpy.types.Operator):
    "Voir le décor en perspective d'un autre point de vue : le dessin suit"
    bl_idname = "nemo_kit.point_de_vue"
    bl_label = "Point de vue sur le décor"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[(k, n, "") for k, (_a, n) in PRETS.items()])

    @classmethod
    def poll(cls, context):
        return bool(context.scene.get("ak_compo"))

    def execute(self, context):
        s = context.scene
        if s.ak_perspective.kind == "OFF":
            self.report({"WARNING"}, "Choisir d'abord un décor : pièce, rue ou immeuble")
            return {"CANCELLED"}
        if not regarde(s, PRETS[self.do][0], None, 0):
            self.report({"WARNING"}, "Ce décor ne peut pas être vu ainsi")
            return {"CANCELLED"}
        for a in context.screen.areas if context.screen else ():
            if a.type == "VIEW_3D":
                a.tag_redraw()
        return {"FINISHED"}


FIND = [(n, m, "nemo_kit.point_de_vue", {"do": k}, 0) for k, n, m in (("O_OEIL", "Décor en perspective : à hauteur d'œil", "Eye level, camera angle, storyboard"),
        ("O_CONTRE", "Décor en perspective : contre-plongée", "Low angle shot, camera angle, storyboard"), ("O_PLONGEE", "Décor en perspective : plongée", "High angle shot, camera angle, storyboard"),
        ("O_DESSUS", "Décor en perspective : vue d'en haut", "Bird's eye view, top shot, camera angle, storyboard"))]


def register():
    for c in (Regard, AK_OT_point_de_vue):
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_regard = PointerProperty(type=Regard, options={"SKIP_SAVE"})


def unregister():
    del bpy.types.Scene.ak_regard
    for c in (AK_OT_point_de_vue, Regard):
        bpy.utils.unregister_class(c)
