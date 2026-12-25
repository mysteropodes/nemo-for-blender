"""La cadence d'une vidéo ou d'une suite d'images, et le nombre de fois qu'elle se lit de suite. Le calque garde sa place, ses clés et ses effets"""
import bpy
from bpy.props import FloatProperty, IntProperty
from . import sound, tc
from .remap import length
from .reperes import T
from .rive_calque import CLE as RIVE
from .temps_video import DU_FICHIER, TOURS, adopt, source
from .video_branche import bind


def film(o):
    """Le calque qui porte la vidéo ou la suite d'images. Un calque Rive se calcule : sa cadence est celle de la compo"""
    x = source(o)
    return x if x and RIVE not in x else None


def rythme(o, scene, cadence, tours, shown=()):
    """Change la cadence du média et le nombre de lectures ; la barre suit quand elle allait jusqu'au bout. shown : les formes dont ce média est le contenu"""
    adopt(o, scene)
    was, (a, b) = round(o["ak_start"]) + length(o, scene) - 1, T().span_of(o, scene)
    if DU_FICHIER not in o:
        o[DU_FICHIER] = o["ak_fps"]
    o["ak_fps"], o[TOURS] = tc.exact(cadence), int(tours)
    end = round(o["ak_start"]) + length(o, scene) - 1
    bind(o, scene)
    ends = [(o, a)] if b >= was or b > end else []
    ends += [(x, T().span_of(x, scene)[0]) for x in shown if x != o and x.ak_duree and T().span_of(x, scene)[1] == was]
    for x, a in ends:
        T().give_span(x, scene)
        T().set_span(x, a, max(a, end))


class AK_OT_lecture_media(bpy.types.Operator):
    "Changer la cadence d'une vidéo ou d'une suite d'images, ou la lire plusieurs fois de suite"
    bl_idname = "nemo_kit.lecture_media"
    bl_label = "Cadence et boucle"
    bl_options = {"REGISTER", "UNDO"}
    cadence: FloatProperty(name="Images/s", description="La cadence du média. Une suite d'images dessinée à 12 images par seconde se lit à 12, quelle que soit celle de la compo", default=25, min=1, max=240, precision=3, step=100)
    tours: IntProperty(name="Lectures", description="Combien de fois le média se lit de suite", default=1, min=1, max=1000)

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.mode == "OBJECT" and any(film(o) for o in context.selected_objects)

    def films(self, context):
        return list(dict.fromkeys(m for m in map(film, context.selected_objects) if m))

    def invoke(self, context, event):
        L, x = self.films(context), context.object and film(context.object)
        o = x if x in L else L[0]
        adopt(o, context.scene)
        self.cadence, self.tours = o["ak_fps"], int(o.get(TOURS, 1))
        return context.window_manager.invoke_props_dialog(self, width=280)

    def draw(self, context):
        l, L = self.layout, self.films(context)
        l.use_property_split, l.use_property_decorate = True, False
        c = l.column(align=True)
        c.enabled = any("ak_remap" not in o for o in L)
        c.prop(self, "cadence")
        c.prop(self, "tours")
        if any("ak_remap" in o for o in L):
            l.label(text="Remappé : sa vitesse vient de ses clés", icon="INFO")

    def execute(self, context):
        sc, L = context.scene, self.films(context)
        todo = [o for o in L if "ak_remap" not in o]
        if not todo:
            self.report({"INFO"}, "Remappé : sa vitesse vient de ses clés")
            return {"CANCELLED"}
        for o in todo:
            adopt(o, sc)
            if abs(o["ak_fps"] - self.cadence) > .002 or int(o.get(TOURS, 1)) != self.tours:
                rythme(o, sc, self.cadence, self.tours, [x for x in context.selected_objects if film(x) == o])
        sound.settle(sc)
        if sound.hushed(sc, todo):
            self.report({"INFO"}, "Le son est coupé là où la vitesse n'est plus normale")
        elif self.tours > 1 and any(o.get("ak_son") for o in todo):
            self.report({"INFO"}, "Le son ne se lit qu'une fois")
        T().refresh_visibility(sc)
        sc.frame_set(sc.frame_current)
        T().redraw()
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_lecture_media)


def unregister():
    bpy.utils.unregister_class(AK_OT_lecture_media)
