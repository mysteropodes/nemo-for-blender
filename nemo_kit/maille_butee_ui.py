"""La butée d'un os, à l'écran : un bouton et deux angles dans le volet Shapper, un éventail autour de l'os choisi"""
import math
import bpy
from mathutils import Matrix
from . import maille_butee as B, maille_calque, maille_outil, pen

FIND = [("Butée de l'os", "angle limit, bone constraint, limiter la rotation, limite d'angle, coude, genou, articulation", "nemo_kit.bone_limit", {}, 0)]
PARTS = 24                                              # morceaux de l'éventail


def _os(context):
    """(l'armature, l'os choisi) de l'image dont on règle les os"""
    o = maille_outil.layer(context)
    x = maille_calque.armature(o) if o else None
    return x, maille_outil.chosen(x)


class AK_OT_bone_limit(bpy.types.Operator):
    "Empêcher cet os de plier au-delà de deux angles, ou le laisser libre"
    bl_idname = "nemo_kit.bone_limit"
    bl_label = "Butée de l'os"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return _os(context)[1] is not None

    def execute(self, context):
        x, p = _os(context)
        if not B.enleve(p):
            B.met(x, p)
        x.update_tag()
        return {"FINISHED"}


def volet(l, context):
    """Dans le volet Shapper, sous les os : la butée de celui qui est choisi"""
    _x, p = _os(context)
    if p is None:
        return
    c, k = l.column(align=True), B.lue(p)
    c.operator("nemo_kit.bone_limit", text=bpy.app.translations.pgettext_iface("Butée de {0}").format(p.name), icon="CON_ROTLIMIT", depress=k is not None, translate=False)
    if k:
        r = c.row(align=True)
        r.prop(k, "min_z", text="De")
        r.prop(k, "max_z", text="À")


def eventail(context, x, p, pinceau, couleur):
    """Ce que l'os peut balayer, autour de son début"""
    if not B.lue(p):
        return
    a, b = B.bornes(p)
    d, now = (p.tail - p.head) * .55, B.tient(p, p.rotation_euler.z)
    vu = lambda t: pen.screen(context.region, context.region_data, x, p.head + Matrix.Rotation(t - now, 3, "Z") @ d)
    mid, L = pen.screen(context.region, context.region_data, x, p.head), [vu(a + (b - a) * n / PARTS) for n in range(PARTS + 1)]
    for u, v in zip(L, L[1:]):
        pinceau.tri(mid, u, v, couleur[:3] + (.16,))
    pinceau.line([L[0], mid, L[-1]] if b - a < math.tau - .01 else L, couleur[:3] + (.8,), 1.2)


def register():
    bpy.utils.register_class(AK_OT_bone_limit)
    maille_outil.dessous.append(eventail)


def unregister():
    maille_outil.dessous.clear()
    bpy.utils.unregister_class(AK_OT_bone_limit)
