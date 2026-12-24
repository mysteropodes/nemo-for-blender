"""Panneau Projet : compositions, images, vidéos et sons du fichier. Affiché dans un éditeur NLA dont on ne garde que le volet."""
import bpy
from . import comp_ui, floating, medias, reperes, tc


GENRES = [("TOUT", "Tout", "", "ASSET_MANAGER", 0), ("COMPO", "Compos", "", "SEQUENCE", 1), ("VIDEO", "Vidéos", "", "FILE_MOVIE", 2), ("IMAGE", "Images", "", "FILE_IMAGE", 3), ("SON", "Sons", "", "FILE_SOUND", 4)]
ICONES = {k: i for k, _n, _d, i, _x in GENRES}


def ligne(r, m, n):
    """Le nom ouvre la visionneuse, le + pose le média ; un son se pose directement"""
    voir = m.genre != "SON"
    q = r.row(align=True)
    q.alignment = "LEFT"
    q.operator("nemo_kit.preview_media" if voir else "nemo_kit.place", text=m.nom, translate=False, icon=ICONES[m.genre], emboss=False).path = m.chemin
    q = r.row(align=True)
    q.alignment = "RIGHT"
    if voir and m.genre == "VIDEO" and medias.bornes(m.chemin):
        q.label(text="", icon="PREVIEW_RANGE")
    if n:
        q.label(text=f"×{n}", translate=False)
    q.operator("nemo_kit.place", text="", icon="ADD", emboss=False).path = m.chemin


def grille(l, context, M, N):
    """Des vignettes, autant par rangée que la place le permet"""
    large = context.region.width / context.preferences.system.ui_scale
    g = l.grid_flow(row_major=True, columns=max(1, int(large // 110)), even_columns=True, even_rows=False, align=False)
    for m in M:
        c = g.box().column(align=True)
        if m.genre == "SON":
            c.template_icon(icon_value=c.bl_rna.functions["prop"].parameters["icon"].enum_items["FILE_SOUND"].value, scale=4)
        else:
            c.template_icon(icon_value=m.donnee.preview_ensure().icon_id, scale=4)
        ligne(c.row(align=True), m, N[medias.cle(m.chemin)])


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
        c.label(text=s.name, icon="SEQUENCE", translate=False)
        if s.get("ak_compo"):
            r = s.render
            c.label(text=f"{r.resolution_x} × {r.resolution_y}, {r.fps / r.fps_base:g} i/s", icon="BLANK1")
            c.label(text=f"Durée {tc.length(s, s.frame_end + 1 - s.frame_start)}", icon="BLANK1")
        l.prop(wm, "ak_search", text="", icon="VIEWZOOM", placeholder="Rechercher")
        q = wm.ak_search.lower()
        r = l.row(align=True)
        r.prop(wm, "ak_genre", expand=True, icon_only=True)
        r.separator()
        r.prop(wm, "ak_vignettes", text="", icon="IMGDISPLAY")
        g, M = wm.ak_genre, medias.tous()
        if g in ("TOUT", "COMPO"):
            c = l.column(align=True)
            for sc in bpy.data.scenes:
                if q in sc.name.lower() and not reperes.backstage(sc):
                    comp_ui.row(c, wm, sc, s)
        vus = [m for m in M if q in m.nom.lower() and g in ("TOUT", m.genre)]
        if vus:
            N = medias.emplois()
            if wm.ak_vignettes:
                grille(l, context, vus, N)
            else:
                c = l.column(align=True)
                for m in vus:
                    ligne(c.row(align=True), m, N[medias.cle(m.chemin)])
        if not M:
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
    bpy.types.WindowManager.ak_genre = bpy.props.EnumProperty(name="Montrer", items=GENRES)
    bpy.types.WindowManager.ak_vignettes = bpy.props.BoolProperty(name="Vignettes", default=True, description="Montrer les médias en vignettes, ou en liste")
    bpy.utils.register_class(AK_PT_project)


def unregister():
    bpy.utils.unregister_class(AK_PT_project)
    del bpy.types.WindowManager.ak_vignettes
    del bpy.types.WindowManager.ak_genre
    del bpy.types.WindowManager.ak_search
