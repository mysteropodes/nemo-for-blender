"""Le clic droit dans la compo, quand plusieurs calques se superposent sous la souris : en choisir un par son nom"""
import bpy
from bpy.props import StringProperty
from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d
from . import dossier, tools
from .reperes import T

_la = []                                                # leurs noms, du dessus au dessous
_pris = []                                              # celui qu'on vient de choisir dans cette liste


def touche(o, a, d):
    """Le rayon (a, d) passe-t-il dans le cadre de ce calque ?"""
    m = o.matrix_world.inverted_safe()
    a, d, B = m @ a, m.to_3x3() @ d, tools.box(o)
    if abs(d.z) < 1e-9:
        return False
    z = (min(v.z for v in B) + max(v.z for v in B)) / 2
    p = a + d * ((z - a.z) / d.z)
    return min(v.x for v in B) <= p.x <= max(v.x for v in B) and min(v.y for v in B) <= p.y <= max(v.y for v in B)


def sous(context, x, y):
    """Les calques sous ce pixel, celui de dessus d'abord. Un dossier fermé compte pour un seul"""
    r, r3, s = context.region, context.region_data, context.scene
    a, d, ici, chez, out = region_2d_to_origin_3d(r, r3, (x, y)), region_2d_to_vector_3d(r, r3, (x, y)), dossier.inside(s), dossier.homes(s), []
    for o in T().layers(context):
        if not (o.get("ak_calque") and o.visible_get()) or dossier.inner(o) or not touche(o, a, d):
            continue
        chaine = [c for c in chez.get(o) or () if dossier.ctl(c)]
        if ici in chaine:
            chaine = chaine[:chaine.index(ici)]
        ferme = [c for c in chaine if not c.ak_ouvert]
        o = dossier.ctl(ferme[-1]) if ferme else o
        if not o.hide_select and o not in out:
            out.append(o)
    return out


def note(context, x, y):
    """Vrai s'il y a de quoi choisir"""
    _la[:] = [o.name for o in sous(context, x, y)]
    return len(_la) > 1


def tenu(context, x, y):
    """Vrai si le calque pris dans la liste est encore le seul choisi, sous ce pixel : un nouveau clic droit agit sur lui, pas sur celui qui le couvre"""
    L = context.selected_objects
    return len(L) == 1 and L[0].name in _pris and L[0] in sous(context, x, y)


class AK_OT_layer_under(bpy.types.Operator):
    "Choisir ce calque. Maj : l'ajouter à ceux qui sont choisis"
    bl_idname, bl_label, bl_options = "nemo_kit.layer_under", "Choisir ce calque", {"UNDO", "INTERNAL"}
    name: StringProperty()

    def invoke(self, context, event):
        return self.prend(context, event.shift)

    def execute(self, context):
        return self.prend(context, False)

    def prend(self, context, plus):
        o = context.scene.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        T().pick(context, [o], extend=plus)
        _pris[:] = [o.name]
        context.view_layer.objects.active = o
        T().redraw()
        return {"FINISHED"}


class AK_MT_dessous(bpy.types.Menu):
    bl_label = "Choisir un calque ici"

    def draw(self, context):
        self.layout.operator_context = "INVOKE_DEFAULT"
        for n in _la:
            o = context.scene.objects.get(n)
            if o:
                c = dossier.folder(o, context.scene) if dossier.is_ctl(o) else None
                self.layout.operator("nemo_kit.layer_under", text=(c or o).name, icon="CHECKMARK" if o.select_get() else "BLANK1", translate=False).name = n


class AK_MT_layer_ici(bpy.types.Menu):
    bl_label = "Calque"

    def draw(self, _context):
        self.layout.menu("AK_MT_dessous")
        self.layout.separator()
        self.layout.menu_contents("AK_MT_layer")


classes = AK_OT_layer_under, AK_MT_dessous, AK_MT_layer_ici


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
