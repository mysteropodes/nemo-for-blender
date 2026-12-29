"""Les préférences de l'extension : raccourcis, alignement, influence des lissages, lecteur des modes de fusion, habillage"""
import bpy
from . import legeres


def keys():
    from . import keymap
    keymap.refresh()


LIGNES = []                                             # des réglages ajoutés par d'autres fichiers du kit : f(layout)


class AK_Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    theme_backup: bpy.props.StringProperty(options={"HIDDEN"})
    after_keys: bpy.props.BoolProperty(name="Raccourcis motion design", default=True, update=lambda self, context: keys(),
                                       description="V, G, Q, C, P, S, R, T, U, J, K, Cmd+D… : les touches habituelles du motion design, dans la compo et la timeline seulement. Sans l'option, le clavier reste celui de Blender")
    snapping: bpy.props.BoolProperty(name="Aligner pendant les gestes", description="Accroche les calques qu'on déplace aux autres calques, à la compo et aux repères. Cmd tenu pendant le geste inverse ce réglage")
    tl_follow: bpy.props.BoolProperty(name="Les clés suivent le calque", default=True, description="Quand son entrée ou sa sortie est amenée à la tête de lecture")
    tl_influence: bpy.props.FloatProperty(name="Influence des lissages (%)", default=33.33, min=.1, max=100)
    projet_grille: bpy.props.BoolProperty(name="Panneau Projet en grille")
    projet_taille: bpy.props.FloatProperty(name="Taille des vignettes du projet", default=.15, min=0, max=1)
    reader: bpy.props.BoolProperty(name="Modes de fusion exacts sans Nemo Kit", default=True,
                                   description="Un projet qui a des modes de fusion emporte un petit lecteur : sur un Blender sans Nemo Kit, un avertissement propose de l'autoriser, et la vue montre alors les modes exacts. Sans l'option, pas d'avertissement et des modes approchés dans la vue. Le rendu est juste dans les deux cas")

    legeres: bpy.props.BoolProperty(name="Versions légères des vidéos", default=True, update=lambda _s, _c: legeres.accorde(), description="Pendant le travail, les vidéos qui ont une version légère montrent celle-ci : la lecture est plus fluide. L'export se sert toujours des vraies")
    rendu_fond: bpy.props.BoolProperty(name="Rendre en arrière-plan", default=True, description="Le rendu se fait dans un second Blender, sans fenêtre, sur une copie du projet : tu continues à travailler, et ce que tu changes ensuite n'y va pas. Il lui faut sa part de mémoire et de carte graphique. Sans l'option, le rendu se fait dans ce Blender")
    roto_python: bpy.props.StringProperty(name="Python de SAM 2", subtype="FILE_PATH", description="Facultatif. Le programme python où SAM 2 et PyTorch sont installés : « Détourer le sujet » s'en sert alors à la place du modèle de macOS")
    roto_modele: bpy.props.StringProperty(name="Modèle SAM 2 (.pt)", subtype="FILE_PATH", description="Le fichier de modèle, sous son nom d'origine : sam2.1_hiera_small.pt par exemple")

    kitsu: bpy.props.BoolProperty(name="Kitsu, le suivi de production", description="Un volet pour ouvrir les plans de ton studio, envoyer des versions et lire les retours", update=lambda self, context: [a.tag_redraw() for w in context.window_manager.windows for a in w.screen.areas] and None)
    kitsu_serveur: bpy.props.StringProperty(name="Serveur Kitsu", description="L'adresse de Kitsu dans ton studio, comme dans le navigateur. Le mot de passe et la connexion ne sont jamais enregistrés")
    kitsu_miennes: bpy.props.BoolProperty(name="Seulement mes tâches", default=True, description="Ne proposer que les plans où une tâche t'est confiée")

    def draw(self, context):
        from . import depart, updates
        if not depart.ready():
            depart.draw(self.layout)
        self.layout.prop(self, "after_keys")
        self.layout.prop(self, "tl_follow")
        self.layout.prop(self, "tl_influence")
        self.layout.prop(self, "reader")
        self.layout.prop(self, "rendu_fond")
        self.layout.prop(self, "legeres")
        c = self.layout.column(align=True)
        c.prop(self, "roto_python")
        c.prop(self, "roto_modele")
        self.layout.prop(self, "kitsu")
        for f in LIGNES:
            f(self.layout)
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
