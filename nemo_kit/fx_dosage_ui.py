"""Le dosage d'un effet dans sa carte : sa force, la zone où il agit, et de quoi l'enlever. Le calcul est dans fx_dosage.py."""
import math
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty
from . import decor_objets, fx, fx_cartes, fx_clip, fx_dosage_lu as lu, fx_dosage_pose as pose, fx_ops, fx_pile
from .fx_cartes import NAME, blank, tail, watch
from .reperes import T

ZONES = (("Tout le calque", "MESH_PLANE"), ("Ellipse", "MESH_CIRCLE"), ("Rectangle", "SELECT_SET"))
NOMS = {"z_l": "Largeur", "z_h": "Hauteur", "z_angle": "Angle", "z_doux": "Bord doux"}
UNITES = {lu.FORCE: "PERCENTAGE", "z_angle": "ANGLE"}


class AK_OT_fx_dosage(bpy.types.Operator):
    "Doser cet effet, ou le limiter à une zone du calque"
    bl_idname = "nemo_kit.fx_dosage"
    bl_label = "Doser l'effet"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("POSE", "Doser cet effet, ou le limiter à une zone du calque", ""), ("RETIRE", "Enlever le dosage : l'effet agit de nouveau en entier, partout", ""), ("ZONE", "Où l'effet agit", ""),
                            ("ENVERS", "Retourner la zone : l'effet agit au dehors", "")])
    i: IntProperty()
    genre: IntProperty(default=-1, options={"SKIP_SAVE"})
    masque: IntProperty(default=-1, options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        if p.do == "ZONE" and p.masque >= 0:
            return "L'effet n'agit que dans ce masque, qui cesse de découper le calque : son œil le rend"
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return decor_objets.vise(context) is not None

    def invoke(self, context, event):
        """ZONE sans choix : le menu des zones"""
        if self.do != "ZONE" or self.genre >= 0 or self.masque >= 0:
            return self.execute(context)
        o, i = decor_objets.vise(context), self.i
        L = pose.masques(o, next((k for n, k, _on in fx_pile.stack(o) if n == i), ""))

        def draw(m, _c):
            for g, (text, icon) in enumerate(ZONES):
                b = m.layout.operator("nemo_kit.fx_dosage", text=text, icon=icon)
                b.do, b.i, b.genre = "ZONE", i, g
            if L:
                m.layout.separator()
            for n, q in enumerate(L):
                b = m.layout.operator("nemo_kit.fx_dosage", text=q.nom, icon="MOD_MASK", translate=False)
                b.do, b.i, b.masque = "ZONE", i, n
        context.window_manager.popup_menu(draw, title="Zone de l'effet")
        return {"INTERFACE"}

    def execute(self, context):
        o = decor_objets.vise(context)
        kind = next((k for n, k, _on in fx_pile.stack(o) if n == self.i), None)
        if kind is None or self.do == "POSE" and not pose.pose(o, self.i, kind):
            return {"CANCELLED"}
        if self.do == "RETIRE":
            pose.retire(o, self.i)
        elif self.do == "ENVERS":
            pose.retourne(o, self.i)
        elif self.do == "ZONE":
            L = pose.masques(o, kind)
            pose.zone(o, self.i, *((lu.DESSINEE, L[self.masque]) if 0 <= self.masque < len(L) else (max(0, self.genre),)))
        T().redraw()
        return {"FINISHED"}


def bouton(r, o, i, kind):
    """Dans le titre de la carte, tant que l'effet n'est pas dosé"""
    if not lu.on(o, i) and pose.peut(o, kind):
        b = r.operator("nemo_kit.fx_dosage", text="", icon="MOD_OPACITY", emboss=False)
        b.do, b.i = "POSE", i


def menu(l, o, i, kind):
    """Dans le menu de l'effet"""
    if lu.on(o, i) or pose.peut(o, kind):
        b = l.operator("nemo_kit.fx_dosage", text="Enlever le dosage" if lu.on(o, i) else "Doser l'effet", icon="MOD_OPACITY")
        b.do, b.i = "RETIRE" if lu.on(o, i) else "POSE", i


def _zone(c, o, i):
    """La ligne qui choisit la zone, et la retourne"""
    g, q = lu.genre(o, i), lu.masque(o, i)
    s = blank(c, "Zone").row(align=True)
    b = s.operator("nemo_kit.fx_dosage", icon="DOWNARROW_HLT", **({"text": q.nom, "translate": False} if g == lu.DESSINEE else {"text": ZONES[g][0]}))
    b.do, b.i = "ZONE", i
    if g:
        b = s.operator("nemo_kit.fx_dosage", text="", icon="ARROW_LEFTRIGHT", depress=bool(o.get(lu.cle(i, lu.ENVERS), 0)))
        b.do, b.i = "ENVERS", i


def _ligne(c, o, i, text, qs, t):
    r, p = c.row(align=True), [fx_pile.path(i, q) for q in qs]
    on = watch(r, o, p, t)
    s = r.split(factor=NAME - .12 * (on and len(qs) > 1), align=True)
    s.label(text=text, translate=False)
    s = s.row(align=True)
    for q in qs:
        s.prop(o, f"ak_w{i}_{lu.CLES.index(q)}", text="", slider=q == lu.FORCE)
    tail(r, o, p, on, t)


def draw(c, o, i, kind, t):
    """En bas de la carte d'un effet dosé"""
    if not lu.on(o, i):
        return
    c.separator(factor=.5)
    r = c.row(align=True)
    r.label(text="Dosage", icon="MOD_OPACITY")
    b = r.operator("nemo_kit.fx_dosage", text="", icon="X", emboss=False)
    b.do, b.i = "RETIRE", i
    _ligne(c, o, i, "Force", [lu.FORCE], t)
    _zone(c, o, i)
    if lu.genre(o, i) in (lu.ELLIPSE, lu.RECTANGLE):
        _ligne(c, o, i, "Centre", ["z_x", "z_y"], t)
        for k, text in NOMS.items():
            _ligne(c, o, i, text, [k], t)


def _champ(i, q):
    angle = q[0] == "z_angle"

    def get(o):
        v = o.get(lu.cle(i, q[0]), q[3])
        return math.radians(v) if angle else v

    def put(o, v):
        if lu.on(o, i):
            fx.set_param(o, i, q, round(math.degrees(v), 4) if angle else v)
            fx_ops._key(o, fx_pile.path(i, q[0]))
    return dict(get=get, set=put, options={"SKIP_SAVE"})


classes = (AK_OT_fx_dosage,)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for i in range(1, fx.SLOTS + 1):
        for n, q in enumerate(lu.REGLAGES):
            ends = {"soft_min": 0, "soft_max": 100} if q[0] == lu.FORCE else {}
            setattr(bpy.types.Object, f"ak_w{i}_{n}", FloatProperty(name=q[1], subtype=UNITES.get(q[0], "PIXEL"), precision=1, step=100, **ends, **_champ(i, q)))


    fx_cartes.titres.append(bouton)
    fx_clip.de_plus.append(menu)


def unregister():
    fx_cartes.titres.remove(bouton)
    fx_clip.de_plus.remove(menu)
    for i in range(1, fx.SLOTS + 1):
        for n in range(len(lu.REGLAGES)):
            delattr(bpy.types.Object, f"ak_w{i}_{n}")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
