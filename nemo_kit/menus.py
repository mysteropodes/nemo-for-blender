"""Menus d'After : Composition, Calque et Animation dans la barre du haut, et au clic droit."""
import json
import bpy
from bpy.props import StringProperty
from . import comp_correction, garde_ui, actions, autre_projet_ops, canvas, decor_marques, dock_menus, edit_mode, figma_ui, filtre_animes, floating, folders_ops, jeu_ui, keylabels, kitsu_ui, langue, modes_survol, nuls_points_ui, prise_ui, retourner, son_fondu_ui, son_net_ui, switches, units, vecto_ops, workshop, texte_style
from .blending import ITEMS
from .garde_ui import blended
from .fusion_modes import NAMES, ORDER
from .panes import show
from .tl_data import LABELS
from .units import T, in_comp


def cmd(lay, op, text, icon="NONE", tl=False, **args):
    o = lay.operator("nemo_kit.key", text=text, icon=icon)
    o.op, o.args, o.tl = op, json.dumps(args), tl


class _M:
    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)


class AK_MT_new(_M, bpy.types.Menu):
    bl_label = "Nouveau"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        for k, t, i in (("TEXT", "Texte", "FONT_DATA"), ("SOLID", "Solide", "MESH_PLANE"), ("NULL", "Objet nul", "EMPTY_AXIS"),
                        ("ADJUST", "Calque d'effets", "SHADERFX"), ("RECT", "Rectangle", "CHECKBOX_DEHLT"), ("ELLIPSE", "Ellipse", "MESH_CIRCLE"), ("GRADIENT", "Dégradé", "NODE_TEXTURE")):
            l.operator("nemo_kit.add_layer", text=t, icon=i).kind = k
        for k, t, i in (("JOY", "Manette", "EMPTY_ARROWS"), ("SLIDER", "Curseur", "DRIVER_DISTANCE")):
            l.operator("nemo_kit.add_layer", text=t, icon=i).kind = k
        l.operator("nemo_kit.espace", text="Dessin dans l'espace", icon="GREASEPENCIL").do = "NEW"
        l.operator("nemo_kit.camera", text="Caméra", icon="CAMERA_DATA")
        l.menu("AK_MT_lumiere", icon="LIGHT")
        l.menu("AK_MT_ambiance", icon="WORLD")
        l.operator("nemo_kit.modele3d", text="Modèle 3D (GLB, FBX, OBJ)…", icon="MESH_MONKEY")
        l.operator("nemo_kit.folder", text="Dossier", icon="FILE_FOLDER").do = "NEW"
        l.menu("AK_MT_comps", icon="SEQUENCE")
        prise_ui.in_menu(l)
        l.separator()
        l.operator("nemo_kit.import_footage", text="Importer (SVG, AI, PSD, FLA, 3D, image, vidéo, son)…", icon="IMPORT")
        figma_ui.in_menu(l)


class AK_MT_mode(_M, bpy.types.Menu):
    bl_label = "Mode de fusion"

    def draw(self, context):
        L = blended(context)
        now, l = next((x.ak_mode for x in L), ""), self.layout
        cols = modes_survol.colonnes(context)           # le mode sous la souris se voit dans la compo
        modes_survol.montre(context, L, cols)
        lay = l.split(factor=.5) if len(cols) > 1 else l
        for col in cols:
            c = lay.column(align=True) if len(cols) > 1 else l
            for q in col:
                if q is None:
                    c.separator()
                elif q in modes_survol.PAS:
                    c.operator("nemo_kit.mode_step", text=q[1]).d = q[0]
                else:
                    c.operator("nemo_kit.set_mode", text=q[1], icon="CHECKMARK" if now == q[0] else "BLANK1").mode = q[0]


class AK_OT_set_mode(bpy.types.Operator):
    "Mode de fusion des calques et des dossiers sélectionnés"
    bl_idname = "nemo_kit.set_mode"
    bl_label = "Mode de fusion"
    bl_options = {"REGISTER", "UNDO"}
    mode: bpy.props.EnumProperty(items=ITEMS)

    @classmethod
    def description(cls, context, p):
        modes_survol.dit(p.mode)                        # la bulle d'aide : Blender dit lui-même quel mode est choisi
        return cls.__doc__

    def execute(self, context):
        modes_survol.fini()
        for x in blended(context):
            x.ak_mode = self.mode
        if T():
            T().redraw()
        return {"FINISHED"}


class AK_OT_mode_step(bpy.types.Operator):
    "Passe les calques sélectionnés au mode de fusion suivant ou précédent"
    bl_idname = "nemo_kit.mode_step"
    bl_label = "Mode de fusion suivant ou précédent"
    bl_options = {"REGISTER", "UNDO"}
    d: bpy.props.IntProperty(default=1)

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and bool(blended(context))

    def execute(self, context):
        modes_survol.fini()
        for x in blended(context):
            x.ak_mode = ORDER[(ORDER.index(x.ak_mode) + self.d) % len(ORDER)]
            self.report({"INFO"}, NAMES[x.ak_mode])
        if T():
            T().redraw()
        return {"FINISHED"}


class AK_MT_label(_M, bpy.types.Menu):
    bl_label = "Étiquette"

    def draw(self, context):
        for i, n in enumerate(LABELS):
            o = self.layout.operator("nemo_kit.layer_label", text=n, icon_value=T().label_icon(i))
            o.name, o.index = context.object.name if context.object else "", i
        self.layout.separator()
        self.layout.operator("nemo_kit.label_color", text="Autre couleur…").name = context.object.name if context.object else ""


class AK_MT_transform(_M, bpy.types.Menu):
    bl_label = "Géométrie"

    def draw(self, context):
        l = self.layout
        l.operator("nemo_kit.reset_transform", text="Réinitialiser")
        l.separator()
        for k, t in (("ANCHOR", "Centrer le point d'ancrage dans le calque"), ("CENTER", "Centrer dans la vue"), ("FIT", "Ajuster à la composition"), ("FITW", "Ajuster à la largeur de la composition"), ("FITH", "Ajuster à la hauteur de la composition")):
            l.operator("nemo_kit.arrange", text=t).action = k
        l.separator()
        retourner.in_menu(l)


class AK_MT_layer(_M, bpy.types.Menu):
    bl_label = "Calque"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.menu("AK_MT_new")
        l.separator()
        cmd(l, "nemo_kit.layer_rename", "Renommer…", tl=True)
        l.operator("nemo_kit.solid", text="Réglages de solide…")
        l.operator("nemo_kit.replace", text="Remplacer le média…")
        l.operator("nemo_kit.lecture_media", text="Cadence et boucle…")
        l.operator("nemo_kit.media_lu", text="Couleurs et transparence du média…")
        l.menu("AK_MT_legeres")
        l.operator("nemo_kit.reload")
        l.operator("nemo_kit.layer_source")
        if decor_marques.est(context.object) and context.object.select_get():
            l.menu("AK_MT_decor", text="Remplacer la scène 3D")
            l.operator("nemo_kit.decor", text="Ouvrir la scène 3D").do = "OPEN"
        vecto_ops.in_menu(l, "NONE")
        nuls_points_ui.in_menu(l, context)
        l.operator("nemo_kit.mode_liste", text="Mode de fusion…")      # une liste à part : en sous-menu, elle défile, et rien ne dit alors quel mode est sous la souris
        garde_ui.ligne(l, context, blended(context))
        l.menu("AK_MT_label")
        l.menu("AK_MT_transform")
        l.operator("nemo_kit.layer_3d", text="Calque 3D")
        l.operator("nemo_kit.group_3d")
        l.menu("AK_MT_index")
        l.menu("AK_MT_parents")
        l.operator("nemo_kit.masque", text="Dessiner un masque").do = "NEW"
        l.menu("AK_MT_matte_layer")
        l.operator("nemo_kit.roto_auto")
        l.operator("nemo_kit.roto_retouche")
        b = l.operator("nemo_kit.folder", text="Précomposer")
        b.do, b.name = "NEW", "Précomp"
        l.operator("nemo_kit.comp", text="Précomposer dans une compo à part…").do = "NEW"
        l.separator()
        switches.in_menu(l, context)
        l.separator()
        folders_ops.in_menu(l, context)
        jeu_ui.in_menu(l, context)
        l.separator()
        l.menu("AK_MT_remap")
        l.menu("AK_MT_time")
        l.menu("AK_MT_layers_time")
        son_fondu_ui.in_menu(l, context)
        son_net_ui.in_menu(l, context)
        l.operator("nemo_kit.layer_marker")
        for do, text in (("CUT", "Couper"), ("COPY", "Copier"), ("PASTE", "Coller")):
            l.operator("nemo_kit.press", text=text).do = do
        l.operator("nemo_kit.svg", text="Copier en SVG").to = "CLIP"
        if context.object and context.object.type == "GREASEPENCIL":
            l.menu("AK_MT_traits_calque")
        l.operator("nemo_kit.duplicate", text="Dupliquer")
        cmd(l, "nemo_kit.layer_split", "Scinder le calque", tl=True)
        l.operator("nemo_kit.coupe_plans", text="Couper à chaque changement de plan")
        cmd(l, "nemo_kit.erase", "Supprimer", tl=True)


class AK_MT_comp(_M, bpy.types.Menu):
    bl_label = "Composition"

    def draw(self, context):
        l, r = self.layout, context.scene.render
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.comp_new", text="Nouvelle composition…")
        l.operator("nemo_kit.comp_settings", text="Réglages de composition…")
        comp_correction.ligne(l, context.scene)
        l.menu("AK_MT_comps")
        l.menu("AK_MT_decor")
        l.operator("nemo_kit.comp", text="Revenir à la compo parente").do = "BACK"
        l.separator()
        cmd(l, "nemo_kit.work_area", "Début de la zone de travail", tl=True, side="START")
        cmd(l, "nemo_kit.work_area", "Fin de la zone de travail", tl=True, side="END")
        l.operator("nemo_kit.work", text="Raccourcir la composition à la zone de travail").do = "TRIM"
        l.prop(r, "use_motion_blur", text="Flou de mouvement")
        l.operator("nemo_kit.tempo_show", text="Tempo de la musique…")
        l.separator()
        l.menu("AK_MT_export")
        l.operator("nemo_kit.queue", text="Ajouter à la file de rendu").do = "ADD"
        l.operator("nemo_kit.queue", text="File d'attente de rendu").do = "SHOW"
        l.operator("nemo_kit.still", text="Enregistrer l'image…")
        l.operator("nemo_kit.copy_frame")


class AK_MT_anim(_M, bpy.types.Menu):
    bl_label = "Animation"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator_menu_enum("nemo_kit.animate_text", "style", text="Texte animé")
        l.operator("nemo_kit.show_text", text="Volet Texte")
        l.separator()
        for t, m in (("Lissage de vitesse", "BOTH"), ("Lissage à l'approche", "IN"), ("Lissage à l'éloignement", "OUT")):
            cmd(l, "nemo_kit.ease", t, tl=True, mode=m)
        cmd(l, "nemo_kit.keys_speed", "Vitesse d'image clé…", tl=True)
        cmd(l, "nemo_kit.keys_menu", "Interpolation d'image clé…", tl=True)
        cmd(l, "nemo_kit.keys_kind", "Activer/désactiver le maintien", tl=True, kind="TOGGLE_HOLD")
        l.separator()
        for t, k in (("Position", "P"), ("Échelle", "S"), ("Rotation", "R"), ("Opacité", "T")):
            cmd(l, "nemo_kit.reveal", f"Afficher : {t}", tl=True, prop=k, extend=False)      # les mêmes réglages que la touche : Blender l'écrit alors dans le menu
        cmd(l, "nemo_kit.reveal_more", "Afficher : Propriétés animées", tl=True, k="U")
        cmd(l, "nemo_kit.reveal_more", "Afficher : Point d'ancrage", tl=True, k="A")
        l.separator()
        l.operator("nemo_kit.preset_save", text="Enregistrer le préréglage…")
        l.menu("AK_MT_sound_fade")
        cmd(l, "nemo_kit.sound_keys", "Convertir l'audio en images clés")
        l.operator_menu_enum("nemo_kit.sound_react", "band", text="Réagir au son")
        l.operator("nemo_kit.show_track", text="Suivi du mouvement")
        l.operator("nemo_kit.track_camera")
        l.operator("nemo_kit.rig_do", text="Shapper").do = "OPEN"
        cmd(l, "nemo_kit.track_do", "Stabilisation automatique", do="AUTO")
        l.menu("AK_MT_traj")
        l.menu("AK_MT_keys_time")
        l.menu("AK_MT_key_label")
        l.menu("AK_MT_expr")
        cmd(l, "nemo_kit.cascade", "Décaler les calques en cascade…", tl=True)
        cmd(l, "nemo_kit.graph_switch", "Éditeur de graphes", tl=True)
        cmd(l, "nemo_kit.graph_native", "Éditeur de graphes de Blender", tl=True)


class AK_MT_display(bpy.types.Menu):
    bl_label = "Affichage"

    def draw(self, context):
        l = self.layout
        cmd(l, "nemo_kit.comp_nav", "Zoom avant", action="IN")
        cmd(l, "nemo_kit.comp_nav", "Zoom arrière", action="OUT")
        cmd(l, "nemo_kit.comp_nav", "Adapter à la fenêtre", action="FIT")
        canvas.menu(l)
        l.separator()
        flat = context.scene.ak_2d
        l.operator("nemo_kit.mode2d", text="Timeline Motion", icon="BLANK1" if flat else "CHECKMARK").on = False
        l.operator("nemo_kit.mode2d", text="Timeline Animation 2D", icon="CHECKMARK" if flat else "BLANK1").on = True
        if flat:
            l.operator("nemo_kit.ease_do", text="Courbes des intervalles", icon="CHECKMARK" if context.scene.ak_courbes2d else "BLANK1").do = "SHOW"
        l.separator()
        from . import snap
        l.operator("nemo_kit.snap", icon="CHECKMARK" if snap.prefs() and snap.prefs().snapping else "BLANK1")
        l.prop(context.scene, "ak_paths")
        filtre_animes.dans_menu(l, context.scene)
        keylabels.button(l)
        from .rulers import menu
        menu(l, context.scene)
        l.separator()
        l.prop(context.scene, "ak_frames")
        l.menu("AK_MT_langue", icon="WORLD")
        l.prop(context.window_manager, "ak_native", text="Commandes Blender d'origine")


class AK_OT_langue(bpy.types.Operator):
    "Langue de Blender et de Nemo Kit. Le changement se termine au prochain démarrage"
    bl_idname, bl_label = "nemo_kit.langue", "Langue"
    to: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def execute(self, context):
        v = context.preferences.view
        v.language, v.use_translate_interface, v.use_translate_tooltips, v.use_translate_reports = self.to, True, True, True
        context.preferences.is_dirty = True
        if langue.stale():
            self.report({"INFO"}, "Fermer puis rouvrir Blender pour finir de changer la langue")
        return {"FINISHED"}


class AK_MT_langue(bpy.types.Menu):
    bl_label = "Langue"

    def draw(self, context):
        l, now = self.layout, context.preferences.view.language
        for k, t in langue.offertes():
            l.operator("nemo_kit.langue", text=t, translate=False, icon="CHECKMARK" if (now if now != "DEFAULT" else bpy.app.translations.locale) == k else "BLANK1").to = k
        if langue.stale():
            l.separator()
            l.label(text="Fermer puis rouvrir Blender pour finir", icon="INFO")


class AK_MT_file(bpy.types.Menu):
    bl_label = "Fichier"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_AREA"
        l.operator("wm.read_homefile", text="Nouveau projet", icon="FILE_NEW")
        l.operator("wm.open_mainfile", text="Ouvrir un projet…", icon="FILE_FOLDER")
        l.menu("TOPBAR_MT_file_open_recent", text="Ouvrir les projets récents")
        l.operator("wm.recover_last_session", text="Récupérer la dernière session")
        l.separator()
        l.operator("wm.save_mainfile", text="Enregistrer", icon="FILE_TICK")
        l.operator("wm.save_as_mainfile", text="Enregistrer sous…")
        if context.blend_data.is_saved:
            l.operator("wm.save_mainfile", text="Incrémenter et enregistrer").incremental = True
        l.separator()
        l.operator("nemo_kit.import_footage", text="Importer (SVG, AI, PSD, FLA, 3D, image, vidéo, son)…", icon="IMPORT")
        figma_ui.in_menu(l)
        vecto_ops.in_menu(l)
        autre_projet_ops.in_menu(l)
        l.menu("AK_MT_export", icon="EXPORT")
        kitsu_ui.in_menu(l)
        l.separator()
        l.menu("AK_MT_scripts", text="Scripts", icon="FILE_SCRIPT")
        l.operator("nemo_kit.pane_show", text="Mes boutons", icon="PROPERTIES").name = "Boutons"
        l.separator()
        l.operator("wm.quit_blender", text="Quitter", icon="QUIT")


class AK_MT_edit(bpy.types.Menu):
    bl_label = "Édition"

    def draw(self, context):
        l = self.layout
        l.operator("ed.undo", text="Annuler", icon="LOOP_BACK")
        l.operator("ed.redo", text="Rétablir", icon="LOOP_FORWARDS")
        l.operator("ed.undo_history", text="Historique…")
        l.separator()
        for do, text in (("CUT", "Couper"), ("COPY", "Copier"), ("LINK", "Copier avec les liens de propriété"), ("PASTE", "Coller"), ("PASTE_HEAD", "Coller à la tête de lecture")):
            l.operator("nemo_kit.press", text=text).do = do
        texte_style.in_menu(l)
        l.operator("nemo_kit.duplicate", text="Dupliquer")
        cmd(l, "nemo_kit.layer_split", "Scinder le calque", tl=True)
        cmd(l, "nemo_kit.erase", "Effacer", tl=True)
        l.operator("nemo_kit.work", text="Prélever la zone de travail").do = "LIFT"
        l.operator("nemo_kit.work", text="Extraire la zone de travail").do = "EXTRACT"
        cmd(l, "nemo_kit.layers_all", "Tout sélectionner", tl=True)
        l.separator()
        l.operator("screen.userpref_show", text="Préférences…", icon="PREFERENCES")


class AK_MT_window(bpy.types.Menu):
    bl_label = "Fenêtre"

    def draw(self, context):
        l = self.layout
        l.menu("AK_MT_spaces")
        l.separator()
        dock_menus.menu(l)
        l.separator()
        workshop.menu(l)
        l.separator()
        l.operator("wm.window_fullscreen_toggle", text="Plein écran", icon="BLANK1")


class AK_MT_spaces(bpy.types.Menu):
    bl_label = "Espace de travail"

    def draw(self, context):
        for w in bpy.data.workspaces:
            self.layout.operator("nemo_kit.open_space", text=w.name, icon="CHECKMARK" if w == context.workspace else "BLANK1").name = w.name


class AK_MT_help(bpy.types.Menu):
    bl_label = "Aide"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.docs", text="Aide en ligne", icon="HELP")
        l.operator("nemo_kit.find", text="Rechercher une commande…", icon="VIEWZOOM")
        cmd(l, "nemo_kit.help_keys", "Raccourcis de la timeline", tl=True)
        l.menu("AK_MT_parcours", icon="BOOKMARKS")
        l.separator()
        l.operator("nemo_kit.feedback", text="Donner un avis…", icon="COMMUNITY")
        l.operator("nemo_kit.record", text="Enregistrer mes actions", icon="RADIOBUT_ON", depress=actions.S["on"])
        l.operator("nemo_kit.feedback_list", text="Voir les avis déjà donnés", icon="URL")
        l.separator()
        l.menu("TOPBAR_MT_help", text="Aide de Blender")


class AK_OT_open_space(bpy.types.Operator):
    "Ouvrir cet espace de travail"
    bl_idname = "nemo_kit.open_space"
    bl_label = "Espace de travail"
    name: bpy.props.StringProperty()

    def execute(self, context):
        w = units.space() if self.name in (units.SPACE, units.OLD_SPACE) else bpy.data.workspaces.get(self.name)      # un bouton d'avant la 0.6 dit encore « After »
        if not w:
            return {"CANCELLED"}
        if units.at_space(w) and context.scene.ak_2d:
            bpy.ops.nemo_kit.mode2d(on=False)
        edit_mode.quitte(context)
        floating.keep_scene()
        if w == context.workspace and not units.at_space(w) and units.in_comp(context.scene):      # déjà là, mais devant une compo : on revient à la scène 3D
            s = next((s for s in bpy.data.scenes if not units.in_comp(s) and not units.backstage(s)), None)
            if s:
                context.window.scene = s
        context.window.workspace = w
        return {"FINISHED"}


class AK_OT_show_project(bpy.types.Operator):
    "Afficher le panneau Projet"
    bl_idname = "nemo_kit.show_project"
    bl_label = "Projet"

    def execute(self, context):
        show(context, "Projet")
        return {"FINISHED"}


BAR = ("AK_MT_file", "AK_MT_edit", "AK_MT_comp", "AK_MT_layer", "AK_MT_effects", "AK_MT_anim", "AK_MT_display", "AK_MT_window", "AK_MT_help")


classes = (AK_OT_set_mode, AK_OT_mode_step, AK_MT_new, AK_MT_mode, AK_MT_label, AK_MT_transform, AK_MT_layer, AK_MT_comp, AK_MT_anim, AK_MT_display,
           AK_OT_langue, AK_MT_langue, AK_MT_file, AK_MT_edit, AK_MT_window, AK_MT_spaces, AK_MT_help, AK_OT_open_space, AK_OT_show_project)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
