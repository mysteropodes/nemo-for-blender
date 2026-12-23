"""Panneau Projet : compositions, images, vidéos et sons du fichier. Affiché dans un éditeur NLA dont on ne garde que le volet."""
import os
import bpy
from . import floating, panes, tc, units


def items():
    ims = [i for i in bpy.data.images if i.source in {"FILE", "MOVIE", "SEQUENCE"} and i.filepath]
    return ims, [s for s in bpy.data.sounds if s.filepath]


class AK_PT_project(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Projet"
    bl_label = "Projet"
    bl_order = 0

    def draw_header_preset(self, context):
        if context.area.type == "NLA_EDITOR":
            floating.button(self.layout, context, "L")

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context)

    def draw(self, context):
        l, wm = self.layout, context.window_manager
        s = context.scene
        c = l.column(align=True)
        c.label(text=s.name, icon="SEQUENCE")
        if s.get("ak_compo"):
            r = s.render
            c.label(text=f"{r.resolution_x} × {r.resolution_y}, {r.fps / r.fps_base:g} i/s", icon="BLANK1")
            c.label(text=f"Durée {tc.length(s, s.frame_end + 1 - s.frame_start)}", icon="BLANK1")
        l.prop(wm, "ak_search", text="", icon="VIEWZOOM", placeholder="Rechercher")
        q = wm.ak_search.lower()
        ims, sounds = items()
        c = l.column(align=True)
        for sc in bpy.data.scenes:
            if q in sc.name.lower() and not units.backstage(sc):
                r = c.row(align=True)
                r.alignment = "LEFT"
                r.operator("nemo_kit.open_comp", text=sc.name, icon="SEQUENCE" if sc.get("ak_compo") else "VIEW3D", emboss=sc == s, depress=sc == s).name = sc.name
        for x, ic in [(i, "FILE_MOVIE" if i.source == "MOVIE" else "FILE_IMAGE") for i in ims] + [(i, "FILE_SOUND") for i in sounds]:
            if q in x.name.lower():
                r = c.row(align=True)
                r.alignment = "LEFT"
                r.operator("nemo_kit.place", text=x.name, icon=ic, emboss=False).path = x.filepath
        if not ims and not sounds:
            c = l.column(align=True)
            c.enabled = False
            c.label(text="Cmd+I : SVG, AI, PSD, images,")
            c.label(text="vidéos, sons. Ou glisser ici")
        r = l.row(align=True)
        r.operator_context = "INVOKE_DEFAULT"
        r.operator("nemo_kit.import_footage", text="Importer SVG, AI, PSD…", icon="IMPORT")
        r = l.row(align=True)
        r.operator_context = "INVOKE_DEFAULT"
        r.operator("nemo_kit.comp_new", text="Compo", icon="ADD")


def register():
    bpy.types.WindowManager.ak_search = bpy.props.StringProperty(name="Rechercher", options={"TEXTEDIT_UPDATE"})
    bpy.utils.register_class(AK_PT_project)


def unregister():
    bpy.utils.unregister_class(AK_PT_project)
    del bpy.types.WindowManager.ak_search
