"""La barre au-dessus des cases, et leurs menus"""
import bpy
from . import coloriage_ui, correction_ui, keybar, pelure_calage, pelure_volet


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
        self.layout.separator()
        self.layout.prop(context.scene, "ak_lies", text="Dessins liés : corriger l'un corrige les autres")


class AK_MT_pingpong(bpy.types.Menu):
    bl_label = "Aller-retour en boucle"

    def draw(self, context):
        for n in (2, 3, 5, 10):
            _f(self.layout, f"{n} fois", "PINGPONG", n)
        self.layout.label(text="1-2-3-2-1-2-3-2-1…", translate=False)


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
        _f(l, "Aller-retour : 1-2-3-2-1", "PINGPONG")
        l.menu("AK_MT_pingpong")
        _f(l, "Rendre indépendant", "FREE")
        l.menu("AK_MT_tween")
        l.operator("nemo_kit.correction", text="Corriger plusieurs dessins").do = "START"
        l.operator("nemo_kit.pace", text="Poser des cases vides selon un rythme…")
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
        r = l.row(align=True)
        r.prop(s, "ak_onion_in")
        r.prop(s, "ak_onion_out")
        l.operator("nemo_kit.pelure_do", text="Régler dessin par dessin…", icon="ALIGN_BOTTOM").do = "OPEN"
        pelure_volet.settings(l, context)
        pelure_calage.settings(l, context.scene)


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
    correction_ui.barre(l, context)
    coloriage_ui.barre(l, context)
    l.separator_spacer()
    l.operator("nemo_kit.feuille", text="Feuille d'expo", icon="SPREADSHEET").do = "OUVRE"
    r = l.row(align=True)
    r.prop(s, "ak_onion", text="Pelure d'oignon", icon="ONIONSKIN_ON" if s.ak_onion else "ONIONSKIN_OFF", toggle=True)
    r.popover("AK_PT_onion", text="")
    l.prop(ts, "use_keyframe_insert_auto", text="", icon="RECORD_ON" if ts.use_keyframe_insert_auto else "RECORD_OFF")
    r = l.row()
    r.ui_units_x = 4
    r.prop(s.render, "fps", text="i/s")
    r = l.row(align=True)
    r.operator("nemo_kit.find", text="", icon="VIEWZOOM")
    r.operator("nemo_kit.dopesheet", text="", icon="ACTION")


classes = (AK_MT_step, AK_MT_repeat, AK_MT_pingpong, AK_MT_tween, AK_MT_cells, AK_PT_onion)


FIND = [("Aller-retour : 1-2-3-2-1", "Ping-pong, cycle, boucle, répéter à l'envers, 1-2-3-2-1", "nemo_kit.frames", {"do": "PINGPONG"}, 0), ("Rendre indépendant", "Dessins liés, délier, unlink, copie à part", "nemo_kit.frames", {"do": "FREE"}, 0)]


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
