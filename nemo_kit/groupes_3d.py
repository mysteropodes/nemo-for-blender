"""Les groupes 3D : un dossier qui tourne et s'éloigne d'un bloc, avec tout ce qu'il contient, et qu'un masque découpe d'un bloc"""
import bpy
from mathutils import Matrix
from . import dossier, folders, masques, mattes, precomp
from .comp import place_camera
from .layers import set_3d
from .reperes import T, in_comp


def attache(o, k):
    """Le masque se dessine dans le plan du calque ou du groupe k, et suivra tous ses mouvements"""
    o.parent, o.matrix_parent_inverse = k, Matrix()
    o.location = 0, 0, 0
    o["ak_lien"] = 1
    bpy.context.view_layer.update()                     # le premier point se pose dans ce plan, tout de suite


def decoupe(op, context, k, forme):
    """La forme devient un masque de ce calque, ou du groupe entier. Le calque reste choisi, et le masque avec lui : on le retouche aussitôt"""
    pb = mattes.give(context, k, forme, op="ADD", dessin=True)
    if pb:
        op.report({"WARNING"}, pb)
        return False
    T().pick(context, [k])
    op.report({"INFO"}, f"Masque posé sur {masques.title(k)}. Mode, contour progressif et opacité dans Propriétés, liste Masques")
    return True


class AK_OT_group_3d(bpy.types.Operator):
    "Réunit les calques choisis en un groupe 3D : il tourne en X, Y et Z et s'éloigne d'un bloc. Il reçoit aussi masques, effets, parents et opacité"
    bl_idname = "nemo_kit.group_3d"
    bl_label = "Groupe 3D"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT" and in_comp(context.scene) and any(o.select_get() for o in T().layers(context))

    def execute(self, context):
        s = context.scene
        L = dossier.items([o for o in T().layers(context) if o.select_get()], s)
        c = L[0] if len(L) == 1 and isinstance(L[0], bpy.types.Collection) else None      # un seul dossier choisi : c'est lui qui passe en 3D
        if c is None:
            dirs = [x for x in L if isinstance(x, bpy.types.Collection)]
            c = folders.new(context, [o for o in L if not any(o != d and (o in set(d.all_objects) or o in d.children_recursive) for d in dirs)], "Groupe 3D")
        k = precomp.make(s, c)
        context.view_layer.update()
        precomp.center(k)                               # il tourne autour de son milieu
        set_3d(s, [k], True)
        place_camera(s, "3D")                           # sans perspective, une rotation en X ou en Y ne ferait qu'écraser
        T().refresh_visibility(s)
        folders.focus(context, c)
        T().redraw()
        return {"FINISHED"}


FIND = [("Grouper en 3D", "Groupe 3D, 3D group, Cavalry group, precomp 3D, rotation X, rotation Y, perspective, carte 3D", "nemo_kit.group_3d", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_group_3d)


def unregister():
    bpy.utils.unregister_class(AK_OT_group_3d)
