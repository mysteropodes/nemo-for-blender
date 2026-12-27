"""Les pastilles des commentaires passent devant les poignées du calque choisi : un clic dessus les ouvre, et s'arrête là"""
import bpy
from . import remarques_vue as vue
from .reperes import comp_view, in_comp


class AK_GT_remarque(bpy.types.Gizmo):
    """Zone sensible, sans dessin"""
    bl_idname = "AK_GT_remarque"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        try:
            return 0 if vue.touche(context, *location) else -1
        except (ReferenceError, AttributeError):
            return -1


class AK_GGT_remarque(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_remarque"
    bl_label = "Pastilles des commentaires"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and in_comp(context.scene) and comp_view(context) and vue.montre() and bool(vue.ici(context.scene))

    @classmethod
    def setup_keymap(cls, keyconfig):
        km = keyconfig.keymaps.new(name="Nemo Kit : pastilles", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS")
        return km

    def setup(self, context):
        g = self.gizmos.new("AK_GT_remarque")
        g.use_tooltip = False
        g.target_set_operator("nemo_kit.remarque_clic")


classes = (AK_GT_remarque, AK_GGT_remarque)             # inscrites avant les autres poignées de la vue : la première sous la souris l'emporte


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
