"""Les préférences de l'extension : raccourcis, alignement, influence des lissages, lecteur des modes de fusion, habillage"""
import bpy


def keys():
    from . import keymap
    keymap.refresh()


def _clavier(self):
    return 2 if not self.after_keys else 1 if self.resolve_keys else 0


def _choisit(self, n):
    self.resolve_keys = n == 1                          # d'abord : c'est after_keys qui refait les touches
    self.after_keys = n != 2


class AK_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    theme_backup: bpy.props.StringProperty(options={"HIDDEN"})
    after_keys: bpy.props.BoolProperty(name="Raccourcis After Effects", default=True, update=lambda self, context: keys(),
                                       description="V, G, Q, C, P, S, R, T, U, J, K, Cmd+D… comme dans After, dans la compo et la timeline seulement. Sans l'option, le clavier reste celui de Blender")
    resolve_keys: bpy.props.BoolProperty(options={"HIDDEN"})
    clavier: bpy.props.EnumProperty(name="Raccourcis", get=_clavier, set=_choisit, items=[
        ("AFTER", "After Effects", "V, G, Q, C, P, S, R, T, U, J, K, Cmd+D… comme dans After, dans la compo et la timeline seulement"),
        ("RESOLVE", "DaVinci Resolve", "J K L, I O, B, M, N, flèches… comme dans la page Montage de Resolve. Les autres touches restent celles d'After"),
        ("BLENDER", "Blender", "Le clavier reste celui de Blender")])
    snapping: bpy.props.BoolProperty(name="Aligner pendant les gestes", description="Accroche les calques qu'on déplace aux autres calques, à la compo et aux repères. Cmd tenu pendant le geste inverse ce réglage")
    tl_follow: bpy.props.BoolProperty(name="Les clés suivent le calque", default=True, description="Quand son entrée ou sa sortie est amenée à la tête de lecture")
    tl_influence: bpy.props.FloatProperty(name="Influence des lissages (%)", default=33.33, min=.1, max=100)
    reader: bpy.props.BoolProperty(name="Modes de fusion exacts sans Nemo Kit", default=True,
                                   description="Un projet qui a des modes de fusion emporte un petit lecteur : sur un Blender sans Nemo Kit, un avertissement propose de l'autoriser, et la vue montre alors les modes exacts. Sans l'option, pas d'avertissement et des modes approchés dans la vue. Le rendu est juste dans les deux cas")

    roto_python: bpy.props.StringProperty(name="Python de SAM 2", subtype="FILE_PATH", description="Facultatif. Le programme python où SAM 2 et PyTorch sont installés : « Détourer le sujet » s'en sert alors à la place du modèle de macOS")
    roto_modele: bpy.props.StringProperty(name="Modèle SAM 2 (.pt)", subtype="FILE_PATH", description="Le fichier de modèle, sous son nom d'origine : sam2.1_hiera_small.pt par exemple")

    def draw(self, context):
        from . import depart, updates
        if not depart.ready():
            depart.draw(self.layout)
        r = self.layout.row(align=True)
        r.prop(self, "clavier", expand=True)
        self.layout.prop(self, "tl_follow")
        self.layout.prop(self, "tl_influence")
        self.layout.prop(self, "reader")
        c = self.layout.column(align=True)
        c.prop(self, "roto_python")
        c.prop(self, "roto_modele")
        r = self.layout.row()
        r.operator("nemo_kit.theme", text="Habillage Nemo Kit")
        s = r.row()
        s.enabled = bool(self.theme_backup)
        s.operator("nemo_kit.theme", text="Apparence d'avant").restore = True
        updates.draw(self.layout)


classes = (AK_Preferences,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
