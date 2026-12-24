"""La barre au-dessus des cases, et leurs menus"""
import bpy
from . import keybar, reperes


# ---------------------------------------------------------------- menus et barre
def _f(l, text, do, n=0, icon="NONE"):
    o = l.operator("nemo_kit.frames", text=text, icon=icon)
    o.do, o.n = do, n


class AK_MT_step(bpy.types.Menu):
    bl_label = "Tenir chaque dessin"

    def draw(self, context):
        for n, s in ((1, "1 image"), (2, "2 images"), (3, "3 images"), (4, "4 images"), (6, "6 images")):
            _f(self.layout, s, "STEP", n)


class AK_MT_repeat(bpy.types.Menu):
    bl_label = "Répéter la sélection"

    def draw(self, context):
        for n in (1, 2, 3, 5, 10):
            _f(self.layout, f"{n} fois", "REPEAT", n)


class AK_MT_tween(bpy.types.Menu):
    bl_label = "Intervalles"

    def draw(self, context):
        for n, s in ((1, "Un dessin par image (T)"), (2, "Un dessin toutes les 2 images"), (3, "Un dessin toutes les 3 images")):
            _f(self.layout, s, "TWEEN", n)
        self.layout.separator()
        self.layout.operator("nemo_kit.pairs")
        self.layout.operator("nemo_kit.ease_do", text="Courbes des intervalles    Maj+F3", icon="CHECKMARK" if context.scene.ak_courbes2d else "BLANK1").do = "SHOW"
        _f(self.layout, "Effacer les intervalles", "UNTWEEN")


class AK_MT_cells(bpy.types.Menu):
    bl_label = "Images"

    def draw(self, context):
        l = self.layout
        for t, d in (("Insérer une image    F5", "INSERT"), ("Insérer une image clé    F6", "KEY"), ("Insérer une image clé vide    F7", "BLANK"), ("Dupliquer le dessin    D", "DUP")):
            _f(l, t, d)
        l.separator()
        for t, d in (("Supprimer les images    Maj+F5", "REMOVE"), ("Effacer l'image clé    Maj+F6", "CLEAR")):
            _f(l, t, d)
        l.separator()
        for t, d in (("Couper", "CUT"), ("Copier", "COPY"), ("Coller", "PASTE")):
            _f(l, t, d)
        l.separator()
        l.menu("AK_MT_step")
        l.menu("AK_MT_repeat")
        l.menu("AK_MT_tween")
        _f(l, "Convertir en images clés", "CONVERT")
        _f(l, "Inverser l'ordre des dessins", "REVERSE")
        l.separator()
        _f(l, "Nouveau calque de dessin", "LAYER")
        l.menu("AK_MT_layer", text="Calque")


class AK_PT_onion(bpy.types.Panel):
    bl_label = "Pelure d'oignon"
    bl_space_type = "DOPESHEET_EDITOR"
    bl_region_type = "HEADER"
    bl_options = {"INSTANCED"}
    bl_ui_units_x = 11

    def draw(self, context):
        s, l = context.scene, self.layout
        l.active = s.ak_onion
        l.row().prop(s, "ak_onion_by", expand=True)
        r = l.row(align=True)
        r.prop(s, "ak_onion_in")
        r.prop(s, "ak_onion_out")
        l.prop(s, "ak_onion_opacity", slider=True)
        for a in reperes.partout(context):
            if a.type == "VIEW_3D":
                l.prop(a.spaces.active.overlay, "use_gpencil_onion_skin_active_object", text="Seulement le calque choisi")
                break


def head(self, context):
    """La barre au-dessus des cases"""
    from . import ease_strip
    s, l, ts = context.scene, self.layout, context.scene.tool_settings
    r = l.row(align=True)
    q = r.row()
    q.ui_units_x = 3
    q.prop(s, "ak_timecode", text="")
    r.label(text=f"/ {s.frame_end - s.frame_start}")
    keybar.play(l, context)
    l.separator(factor=.5)
    _f(l, "Nouveau dessin", "LAYER", icon="ADD")
    r = l.row(align=True)
    for t, d in (("Image", "INSERT"), ("Clé", "KEY"), ("Clé vide", "BLANK")):
        _f(r, t, d)
    r = l.row(align=True)
    _f(r, "", "REMOVE", icon="REMOVE")
    _f(r, "", "DUP", icon="DUPLICATE")
    r = l.row(align=True)
    r.menu("AK_MT_step", text="Tenir")
    r.popover("AK_PT_tween_pop", text="Intervalles")
    ease_strip.button(r, context)
    l.separator_spacer()
    r = l.row(align=True)
    r.prop(s, "ak_onion", text="Pelure d'oignon", icon="ONIONSKIN_ON" if s.ak_onion else "ONIONSKIN_OFF", toggle=True)
    r.popover("AK_PT_onion", text="")
    l.prop(ts, "use_keyframe_insert_auto", text="", icon="RECORD_ON" if ts.use_keyframe_insert_auto else "RECORD_OFF")
    r = l.row()
    r.ui_units_x = 4
    r.prop(s.render, "fps", text="i/s")
    r = l.row(align=True)
    r.operator("nemo_kit.find", text="", icon="VIEWZOOM")


classes = (AK_MT_step, AK_MT_repeat, AK_MT_tween, AK_MT_cells, AK_PT_onion)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
