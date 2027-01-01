"""Panneaux de droite : Propriétés, Aligner, Texte, Liste d'effets, Nouveau calque (touche N)."""
import bpy
from . import comp_correction, ambiance, matiere3d_ui, decor_objets, lasso, lasso_vue, police_entiere_ui, polices_google_ui, polices_projet_ui, garde_ui, align, boite_ui, brosses_ui, bucket, coloriage_ui, comp_joue_ui, comp_lu, dims, expose_ui, exprs, film_marques, floating, fond_contour, fusion_ordre, lettres_fines, lettres_ui, masques_ui, multiparent, panes, pinceau_fond, pivot, pivot_place, precomp, reshape, forme_vive, shape_look, son_fondu_ui, son_net_ui, sound, source_text, text_vertical_ui, tous_ensemble, units
from .fx_vitrine import draw_browser
from .layers import color_source
from .menus import blended
from .text_anim import inputs_of, modifier_of
from .units import OPA, ROT, T, in_comp


class _P:
    """Dans la colonne de droite de l'onglet Motion (éditeur NLA), et dans le volet N des scènes 3D."""
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Propriétés"

    @classmethod
    def shown(cls, context):
        return True

    @classmethod
    def poll(cls, context):
        from . import docking
        return (context.area.type == "VIEW_3D" or docking.here(cls, context)) and cls.shown(context)


def _pinceau(lay, context, o):
    """Les réglages du pinceau ou du pot de peinture tenu en main"""
    ts = context.scene.tool_settings
    b = ts.gpencil_paint.brush if o.mode == "PAINT_GREASE_PENCIL" and ts.gpencil_paint else ts.image_paint.brush if o.mode == "TEXTURE_PAINT" else None
    if b and bucket.ready(context):
        bucket.options(lay, context)
        coloriage_ui.options(lay, context)
    elif b:
        c = lay.column(align=True)
        gp = o.mode == "PAINT_GREASE_PENCIL"
        c.prop(context.window_manager.ak_brosse if gp else b, "taille" if gp else "size", text="Taille du pinceau", slider=True)
        c.prop(b, "strength", text="Force", slider=True)
        if gp:
            c.prop(b, "color", text="")
            if in_comp(context.scene):
                brosses_ui.options(lay, context)
                pinceau_fond.button(lay, context)


class AK_PT_selected(_P):
    bl_label = "Propriétés"
    bl_order = 0

    def draw_header_preset(self, context):
        if context.area.type == "NLA_EDITOR":
            floating.button(self.layout, context, "R")

    def draw(self, context):
        o, lay = context.object, self.layout
        if reshape.active(context):
            reshape.options(lay, context)
        if lasso_vue.actif(context):
            lasso.options(lay, context)
        if o is None or not o.select_get():
            c = lay.column()
            c.enabled = False
            P = decor_objets.pris(context.scene) if T() and in_comp(context.scene) else []
            if P:                                       # un objet de la scène 3D : ses valeurs sont sous son nom, dans la timeline
                matiere3d_ui.dessine(lay, context, P)
                return
            c.label(text="Aucun calque sélectionné")
            from .outil_actif import current
            from .outils_familles import SHAPES
            if context.mode == "OBJECT" and in_comp(context.scene) and current(context) in {*SHAPES, "PEN"}:
                shape_look.draw_new(lay, context)
            return
        r, many = lay.row(align=True), tous_ensemble.several(context) and in_comp(context.scene)
        tous_ensemble.head(r, context) if many else r.prop(o, "name", text="")
        if in_comp(context.scene) and not (sound.pure(o) or ambiance.est(o)):   # réinitialise tout, tout en haut, sans prendre de ligne
            r.separator(factor=.4)
            r.operator("nemo_kit.reset_transform", text="", icon="LOOP_BACK", emboss=False)
        _pinceau(lay, context, o)
        t = T()
        c = lay.column(align=True)

        def line(label, path, fields):
            if dims.divided(o, path):                   # une ligne et un chronomètre par axe
                for f in fields:
                    i = units.FIELDS[f][1]
                    on = bool(t.curves_for(o, path, i))

                    def watch(r, i=i, on=on):
                        q = r.operator("nemo_kit.prop", text="", icon="PREVIEW_RANGE", emboss=on, depress=on)
                        q.do, q.name, q.path, q.ci = "WATCH", o.name, path, i
                    panes.line(c, f"{label} {'XYZ'[i]}", watch).prop(o, tous_ensemble.twin(o, f), text="")
                return
            on = bool(t and t.curves_for(o, path))

            def watch(r):
                r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = path
            link = (lambda r: r.prop(o, "ak_scale_free", text="", icon="UNLINKED" if o.ak_scale_free else "LINKED", emboss=False, invert_checkbox=True)) if path == "scale" else None
            v = panes.line(c, label, watch, link)
            tall = path in {"location", "scale"} and len(fields) == 3      # à trois côte à côte, un nombre de trois chiffres perd le dernier
            v = v.column(align=True) if tall else v
            for f in fields:
                v.prop(o, tous_ensemble.twin(o, f), text=f[-1].upper() if tall else "")
        if o.get("ak_son"):
            line("Niveau (dB)", sound.PATH, ("ak_niveau",))
            son_fondu_ui.line(c, o)
            son_net_ui.line(c, o)
        if in_comp(context.scene) and not (sound.pure(o) or ambiance.est(o)):
            if o.mode == "OBJECT" and pivot_place.able(o):
                pivot.draw(c, context, o)
                c.separator()
            d3 = units.is_3d(o)
            line("Position", "location", ("ak_x", "ak_y") + (("ak_z",) if d3 else ()))
            line("Échelle", "scale", ("ak_sx", "ak_sy") + (("ak_sz",) if d3 else ()))
            line("Rotation", ROT, ("ak_rx", "ak_ry", "ak_r") if d3 else ("ak_r",))
            if "ak_opacite" in o.keys():
                line("Opacité", OPA, ("ak_opacity",))
            multiparent.draw(c, context, o)
        c = lay.column(align=True)
        n = color_source(o)
        if many:
            tous_ensemble.draw_paint(c, context)
        elif fond_contour.able(o) and in_comp(context.scene):
            shape_look.draw(c, o)
            forme_vive.draw(c, o)
            if n and n.type == "VALTORGB":
                c.template_color_ramp(n, "color_ramp")
        elif n and n.type == "RGB":
            panes.line(c, "Couleur").prop(n.outputs[0], "default_value", text="")
        elif n and n.type == "VALTORGB":
            c.template_color_ramp(n, "color_ramp")
        for x in blended(context, [o]):
            v = panes.line(c, "Mode")
            v.operator("nemo_kit.mode_liste", text=x.bl_rna.properties["ak_mode"].enum_items[x.ak_mode].name, icon="DOWNARROW_HLT")
            garde_ui.ligne(c.row(), context, [x])
            if isinstance(x, bpy.types.Collection) and precomp.ctl(x):
                k = precomp.ctl(x)
                if comp_lu.comp_of(k):
                    comp_joue_ui.draw(c, k)
                    panes.line(c, "").prop(k, "ak_par_camera")
                if film_marques.FILM not in k:               # une compo filmée est déjà une image entière
                    panes.line(c, "").prop(k, "ak_entier")
            if not fusion_ordre.LIVE and fusion_ordre.KEY in x and x.ak_mode != "NORMAL":
                c.label(text="Fondu au rendu ; dans la vue, à partir de Blender 5.3", icon="INFO")


class AK_PT_masques(_P):
    bl_label = "Masques"
    bl_order = 1

    @classmethod
    def shown(cls, context):
        return masques_ui.shown(context)

    def draw(self, context):
        masques_ui.draw(self.layout, context)


class AK_PT_expose(_P):
    bl_label = "Réglages exposés"
    bl_order = 1

    @classmethod
    def shown(cls, context):
        return expose_ui.shown(context)

    def draw_header_preset(self, context):
        expose_ui.head(self.layout, context)

    def draw(self, context):
        expose_ui.draw(self.layout, context)


class AK_PT_align(_P):
    bl_label = "Aligner"
    bl_order = 1

    @classmethod
    def shown(cls, context):
        return not ambiance.est(context.object)

    def draw(self, context):
        align.draw(self.layout, context)


class AK_PT_text(_P):
    bl_label = "Texte"
    bl_order = 2

    @classmethod
    def shown(cls, context):
        return context.object is not None and (context.object.type == "FONT" or modifier_of(context.object) is not None)

    def draw(self, context):
        o, l = context.object, self.layout
        if o.type == "FONT" and len(tous_ensemble.texts(context)) > 1 and tous_ensemble.several(context):
            tous_ensemble.draw_text(l, context)
        elif o.type == "FONT":
            d = o.data
            r = l.row(align=True)
            keyed = bool(T() and T().curves_for(o, source_text.PATH))
            r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=keyed, depress=keyed).path = source_text.PATH
            r.prop(d, "body", text="")
            r.operator("nemo_kit.expr_open", text="", icon="DRIVER", depress=exprs.on(o, source_text.PATH)).path = source_text.PATH
            if in_comp(context.scene) and o.select_get():
                lettres_ui.draw(l, context)
            l.template_ID(d, "font", open="nemo_kit.text_font", unlink="font.unlink")
            polices_projet_ui.alerte(l, d.font)
            police_entiere_ui.alerte(l, d)
            polices_google_ui.bouton(l.row())
            c = l.column(align=True)
            for q, n in (("size", "Taille"), ("space_line", "Interligne"), ("space_character", "Approche")):
                panes.line(c, n).prop(d, q, text="")
            if in_comp(context.scene) and o.select_get():
                shape_look.draw_text(c, context)
                lettres_fines.draw(l, context)
            r = l.row()
            r.row(align=True).prop(d, "align_x", expand=True, icon_only=True)
            text_vertical_ui.button(r, context)
            boite_ui.button(l, context)
            l.operator("nemo_kit.show_text", text="Animer ce texte", icon="FONT_DATA")
        m = modifier_of(o)
        if m:
            c = l.column(align=True)
            for n, p in inputs_of(m):
                if n != "Matériau":
                    c.prop(p, "value", text=n)


class AK_PT_presets(_P):
    bl_label = "Liste d'effets"
    bl_order = 3

    @classmethod
    def shown(cls, context):
        return in_comp(context.scene)
    draw = draw_browser


class AK_PT_layers(_P):
    bl_label = "Nouveau calque"
    bl_order = 4

    def draw(self, context):
        g = self.layout.grid_flow(columns=2, even_columns=True, align=True)
        g.scale_y = 1.15
        for k, t, i in (("TEXT", "Texte", "FONT_DATA"), ("SOLID", "Solide", "MESH_PLANE"), ("RECT", "Rectangle", "CHECKBOX_DEHLT"),
                        ("ELLIPSE", "Ellipse", "MESH_CIRCLE"), ("GRADIENT", "Dégradé", "NODE_TEXTURE"), ("NULL", "Objet nul", "EMPTY_AXIS"), ("ADJUST", "Calque d'effets", "SHADERFX"),
                        ("JOY", "Manette", "EMPTY_ARROWS"), ("SLIDER", "Curseur", "DRIVER_DISTANCE")):
            g.operator("nemo_kit.add_layer", text=t, icon=i).kind = k
        g.operator("nemo_kit.espace", text="Dessin dans l'espace", icon="GREASEPENCIL").do = "NEW"


class AK_PT_comp(_P):
    bl_label = "Composition"
    bl_order = 5
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, context):
        s, r, lay = context.scene, context.scene.render, self.layout
        row = lay.row(align=True)
        row.operator("nemo_kit.comp_settings", text="Réglages…")
        row.operator("nemo_kit.comp_new", text="Nouvelle…")
        comp_correction.ligne(lay, s)
        lay.prop(r, "use_motion_blur", text="Flou de mouvement")
        if r.use_motion_blur:
            c = lay.column(align=True)
            c.prop(s, "ak_angle")
            c.prop(s.eevee, "motion_blur_steps", text="Échantillons par image")
        lay.menu("AK_MT_export", icon="RENDER_ANIMATION")


_base = (AK_PT_selected, AK_PT_masques, AK_PT_expose, AK_PT_align, AK_PT_text, AK_PT_presets, AK_PT_layers, AK_PT_comp)


def _both(c):
    """Le même panneau deux fois : colonne de droite, et volet N des vues 3D"""
    return [type(c.__name__ + end, (c, bpy.types.Panel), {"bl_label": c.bl_label, "bl_idname": c.__name__ + end, **more})
            for end, more in (("", {}), ("_3d", {"bl_space_type": "VIEW_3D", "bl_category": units.SPACE}))]


classes = tuple(p for c in _base for p in _both(c))


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
