"""Premier lancement : pose l'espace de travail « Motion » et l'habillage, à partir de l'extension seule."""
import os
import bpy
from . import panes, reperes, shortcuts, theme, vue_prise
from .reperes import in_comp

BLEND = os.path.join(os.path.dirname(__file__), "after.blend")


def ready():
    return reperes.space() is not None


class AK_OT_start(bpy.types.Operator):
    "Ajouter l'espace de travail « Motion » à ce projet. La fenêtre suivante dit ce qui change dans Blender, et comment revenir"
    bl_idname, bl_label = "nemo_kit.start", "Créer l'espace Motion"
    keep: bpy.props.BoolProperty(name="Démarrer toujours ainsi", description="Enregistre ce projet vide à la place de ton fichier de démarrage de Blender", default=False)
    look: bpy.props.BoolProperty(name="Habillage Nemo Kit", default=True)
    keys: bpy.props.BoolProperty(name="Raccourcis motion design", description="Les touches habituelles du motion design, dans la compo et la timeline. Se change ensuite dans les préférences du kit", default=True)

    @classmethod
    def poll(cls, context):
        return not bpy.app.background and os.path.isfile(BLEND)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=510, confirm_text="Créer")

    def draw(self, context):
        def dit(*L):
            q = self.layout.column(align=True)
            q.scale_y, q.active = .8, False
            for t in L:
                q.label(text=t, icon="BLANK1")
        self.layout.prop(self, "look")
        dit("Change les couleurs, la police et les bordures de tout Blender, pas seulement de Motion.", "Pour revenir : Préférences › Add-ons › Nemo Kit › Apparence d'avant.", "L'apparence d'avant revient aussi si tu désactives ou désinstalles Nemo Kit.")
        self.layout.prop(self, "keys")
        dit("Dans la compo et la timeline. Tes propres raccourcis restent comme ils sont.")
        r = self.layout.row()
        r.enabled = not context.blend_data.filepath
        r.prop(self, "keep")
        dit("Remplace ton fichier de démarrage de Blender. Si tu en as fait un, copie-le avant.")

    def execute(self, context):
        if self.look:
            theme.apply()
            context.preferences.is_dirty = True
        p = shortcuts.prefs()
        if p and p.after_keys != self.keys:
            p.after_keys = self.keys
            context.preferences.is_dirty = True
        win = next(w for w in context.window_manager.windows if w.parent is None)      # pas celle des Préférences, d'où part le bouton
        if not ready():
            home = context.scene
            with bpy.data.libraries.load(BLEND) as (_there, here):      # workspace.append_activate remettrait les colonnes à leur taille d'usine
                here.workspaces = [reperes.SPACE]
            new = here.workspaces[0]                                    # « Motion.001 » si l'utilisateur a déjà un espace de ce nom
            new["ak_espace"] = True
            bpy.app.timers.register(lambda: _finish(win, home, self_keep), first_interval=.1)
            self_keep = self.keep and not context.blend_data.filepath
        else:
            win.workspace = reperes.space()
        return {"FINISHED"}


def _finish(win, home, keep):
    """La fenêtre a changé d'espace : la composition peut s'ouvrir dedans"""
    ws = reperes.space()
    if ws is None:
        return None
    if win.workspace != ws:
        win.workspace = ws
        return .1
    old = reperes.space3d()
    if not any(k.endswith(".kease") for k in bpy.context.preferences.addons.keys()):
        for a in [a for a in win.screen.areas if a.type == "NODE_EDITOR" and a.spaces.active.tree_type != "ak_bac"]:
            with bpy.context.temp_override(window=win, area=a):
                bpy.ops.screen.area_close()
    if not in_comp(win.scene):
        comp = next((s for s in bpy.data.scenes if in_comp(s)), None)
        if comp:
            win.scene = comp
        else:
            with bpy.context.temp_override(window=win):
                bpy.ops.nemo_kit.comp_new(preset="16_9", fps=25, seconds=10, comp_name="Compo 1")
            win.scene.frame_set(0)
    ws.use_pin_scene = True
    if old:
        old.use_pin_scene = False
    with bpy.context.temp_override(window=win):
        try:
            bpy.ops.workspace.reorder_to_front()
        except RuntimeError:
            pass
    bpy.app.timers.register(lambda: _view(win, keep), first_interval=.2)
    return None


def _view(win, keep):
    panes.show(bpy.context, "Propriétés", "R")
    panes.show(bpy.context, "Projet", "L")
    a = next((a for a in win.screen.areas if a.type == "VIEW_3D"), None)
    if a:
        a.spaces.active.region_3d.view_perspective = "CAMERA"
        with bpy.context.temp_override(window=win, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
            vue_prise.cadre(bpy.context)
    if keep:
        with bpy.context.temp_override(window=win):
            bpy.ops.wm.save_homefile()
    return None


def draw(l):
    c = l.column()
    r = c.row()
    r.scale_y = 1.4
    r.operator_context = "INVOKE_DEFAULT"
    r.operator("nemo_kit.start", icon="WORKSPACE")


@bpy.app.handlers.persistent
def _fresh(*_a):
    """Un projet neuf tiré d'un fichier de démarrage d'avant la 0.7.0 : sa compo vide et noire prend le gris des nouvelles compos"""
    from . import comp
    if not bpy.data.filepath:
        for s in bpy.data.scenes:
            if s.get("ak_compo") and comp.get_background(s) == (0, 0, 0) and all(o.type == "CAMERA" for o in s.objects):
                comp.set_background(s, comp.GREY)


classes = (AK_OT_start,)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.load_post.append(_fresh)


def unregister():
    bpy.app.handlers.load_post.remove(_fresh)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
