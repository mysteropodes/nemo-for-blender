"""Choisir d'autres clés à partir de celles qu'on tient : toutes celles d'avant, d'après, ou de la même valeur, sur les mêmes propriétés"""
import bpy
from bpy.props import EnumProperty
from . import tl_keys
from .reperes import T
from .tl_ops_base import UNDO, _Keyed

QUOI = (("BEFORE", "Choisir les clés d'avant"), ("AFTER", "Choisir les clés d'après"), ("SAME", "Choisir les clés de même valeur"))
PRES = 1e-4


def meme(C, a, b):
    """La propriété vaut-elle pareil à ces deux images ? C : ses courbes, une par axe"""
    return all(abs(fc.evaluate(a) - fc.evaluate(b)) <= PRES * max(1, abs(fc.evaluate(a))) for fc in C)


def voisines(context, quoi):
    """Les clés à choisir, celles qu'on tient comprises"""
    G = {}
    for o, fc, k in tl_keys.picked_keys_by_layer(context):      # position X et Y : une seule propriété
        G.setdefault((fc.id_data.as_pointer(), o.name, fc.data_path), (o, set()))[1].add(k.co.x)
    out = []
    for (_i, _n, p), (o, X) in G.items():
        C = [fc for fc in T().all_curves([o]) if fc.data_path == p]
        for fc in C:
            out += [k for k in fc.keyframe_points if quoi == "BEFORE" and k.co.x <= max(X) or quoi == "AFTER" and k.co.x >= min(X) or quoi == "SAME" and any(meme(C, x, k.co.x) for x in X)]
    return out


class AK_OT_keys_more(_Keyed, bpy.types.Operator):
    "Choisir d'autres clés des mêmes propriétés"
    bl_idname, bl_label, bl_options = "nemo_kit.keys_more", "Choisir d'autres clés", UNDO
    do: EnumProperty(items=[(k, n, "") for k, n in QUOI])

    def execute(self, context):
        K = voisines(context, self.do)
        if not K:
            self.report({"INFO"}, "Choisir d'abord une clé")
            return {"CANCELLED"}
        for k in K:
            tl_keys.pick_key(k)
        T().redraw()
        return {"FINISHED"}


FIND = [(n, "Select Previous Keyframes, Select Following Keyframes, Select Equal Keyframes, images clés", "nemo_kit.keys_more", {"do": k}, 1) for k, n in QUOI]


def _menu(self, _context):
    self.layout.separator()
    for k, n in QUOI:
        self.layout.operator("nemo_kit.keys_more", text=n).do = k


def register():
    bpy.utils.register_class(AK_OT_keys_more)
    bpy.types.AK_MT_keys_kind.append(_menu)


def unregister():
    bpy.types.AK_MT_keys_kind.remove(_menu)
    bpy.utils.unregister_class(AK_OT_keys_more)
