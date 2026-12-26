"""Dans les Propriétés, un rayon par angle : l'effet « Coins un par un » (fx_parts.py), qui prend la suite de l'arrondi unique, et l'inverse"""
import bpy
from . import fx, fx_pile, panes
from .coins import corner, round_get
from .fx_table import FX
from .reperes import T

PAIRS = (("Coins du haut", ("hg", "hd")), ("Coins du bas", ("bg", "bd")))


def of(o):
    """[numéro, sorte, actif] de l'effet, ou None"""
    return next((s for s in fx_pile.stack(o) if s[1] == "angles"), None)


def draw(l, o):
    """Les quatre rayons, placés comme les angles. Faux si la forme n'a qu'un seul arrondi"""
    s = of(o)
    if s is None:
        return False
    for n, (name, keys) in enumerate(PAIRS):
        v = panes.line(l, name, None, None if n else button)
        for k in keys:
            v.prop(o, f'["{fx_pile.prop(s[0], k)}"]', text="")
    return True


def button(r):
    r.operator("nemo_kit.coins_angles", text="", icon="MOD_BEVEL", emboss=False)


class AK_OT_coins_angles(bpy.types.Operator):
    "Un rayon par angle, ou le même pour tous"
    bl_idname, bl_label, bl_options = "nemo_kit.coins_angles", "Régler chaque coin", {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.object is not None and context.object.type == "CURVE"

    def execute(self, context):
        o = context.object
        s, one = of(o), corner(o)
        if s:                                           # retour à un seul rayon : le plus grand des quatre
            v = max(o.get(fx_pile.prop(s[0], k), 0.0) for _n, L in PAIRS for k in L)
            fx.save(o, [q for q in fx_pile.stack(o) if q[0] != s[0]])
            o.ak_round = v
        else:
            v = round_get(o)
            if one:
                fx.save(o, [q for q in fx_pile.stack(o) if q[0] != one[0]])
            i = fx.add(context, o, "angles")
            if i is None:
                self.report({"WARNING"}, "Ce calque a déjà le plus d'effets possible")
                return {"CANCELLED"}
            for q in FX["angles"][3]:
                fx.set_param(o, i, q, v)
        T().redraw()
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_coins_angles)


def unregister():
    bpy.utils.unregister_class(AK_OT_coins_angles)
