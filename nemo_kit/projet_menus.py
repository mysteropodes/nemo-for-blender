"""Les menus du panneau Projet"""
import bpy
from . import projet_ligne as V, projet_lu as P
from .tl_data import LABELS, label_icon


class AK_MT_project_label(bpy.types.Menu):
    bl_label = "Étiquette"

    def draw(self, context):
        l = self.layout
        for i, n in enumerate(LABELS):
            l.operator("nemo_kit.project_label", text=n, icon_value=label_icon(i)).index = i
        l.separator()
        l.operator("nemo_kit.project_label", text="Celle de son genre").index = -1
        l.operator("nemo_kit.project_same")


class AK_MT_project_uses(bpy.types.Menu):
    bl_label = "Où il sert"

    def draw(self, context):
        l, L = self.layout, V.picked()
        uses = P.known()[0].get(L[-1].key, ()) if L else ()
        for s, o in uses[:40]:
            q = l.operator("nemo_kit.project_go", text=f"{s} › {o}" if o else s, icon="SEQUENCE", translate=False)
            q.scene, q.layer = s, o
        if not uses:
            l.label(text="Nulle part pour l'instant")


class AK_MT_project_into(bpy.types.Menu):
    bl_label = "Ranger dans"

    def draw(self, context):
        l = self.layout
        l.operator("nemo_kit.project", text="Nouveau dossier", icon="NEWFOLDER").do = "FOLDER"
        l.operator("nemo_kit.project", text="Hors des dossiers").do = "OUT"
        l.separator()
        for x in P.folder_rows():
            l.operator("nemo_kit.project_into", text="    " * x.depth + x.name, icon="FILE_FOLDER", translate=False).key = x.key


def actions(l, L):
    """Ce qu'on peut faire des éléments choisis"""
    l.operator_context = "INVOKE_DEFAULT"
    kinds = {x.kind for x in L}
    if "DATA" in kinds:
        l.operator("nemo_kit.project", text="Copier pour une expression", icon="COPYDOWN").do = "QUOTE"
    if kinds & {"COMP", "SCENE", *P.MEDIA} - {"DATA"}:
        l.operator("nemo_kit.project_add", icon="ADD").key = ""
    if len(L) == 1 and P.montrable(L[0]):
        l.operator("nemo_kit.preview_media", icon="PLAY").key = L[0].key
    if kinds & {"FOLDER", "COMP", "SCENE"}:
        l.operator("nemo_kit.project_rename", text="Renommer…")
    l.menu("AK_MT_project_label")
    l.menu("AK_MT_project_into")
    if kinds - {"FOLDER"}:
        l.menu("AK_MT_project_uses")
        l.operator("nemo_kit.project", text="Choisir les calques qui s'en servent").do = "USERS"
    if kinds & set(P.MEDIA):
        l.separator()
        l.operator("nemo_kit.project_replace", text="Remplacer le fichier…")
        l.operator("nemo_kit.project", text="Recharger le fichier").do = "RELOAD"
        l.operator("nemo_kit.project", text="Montrer le fichier").do = "REVEAL"
        if "MOVIE" in kinds:
            l.operator("nemo_kit.legeres", text="Créer une version légère").do = "MEDIA"
    l.separator()
    l.operator("nemo_kit.project_delete", icon="TRASH")


class AK_MT_project(bpy.types.Menu):
    bl_label = "Projet"

    def draw(self, context):
        l, L = self.layout, V.picked()
        l.operator_context = "INVOKE_DEFAULT"
        if L:
            actions(l, L)
            l.separator()
        l.operator("nemo_kit.project_tidy", text="Ranger le projet…", icon="SORTALPHA")
        l.operator("nemo_kit.project", text="Tout déplier").do = "OPEN"
        l.operator("nemo_kit.project", text="Tout replier").do = "CLOSE"
        l.separator()
        l.operator("nemo_kit.project_find", text="Retrouver les fichiers…")
        l.operator("nemo_kit.project_fonts", text="Polices du projet…")
        l.operator("nemo_kit.project_collect", text="Rassembler les fichiers…")
        l.operator("nemo_kit.project_unused", text="Retirer les médias inutilisés…")
        l.menu("AK_MT_legeres")
        l.operator("nemo_kit.ralenti_menage", text="Supprimer les ralentis inutilisés…")


class AK_MT_project_item(bpy.types.Menu):
    bl_label = "Élément du projet"

    def draw(self, context):
        L = V.picked()
        if L:
            actions(self.layout, L)


classes = (AK_MT_project_label, AK_MT_project_uses, AK_MT_project_into, AK_MT_project, AK_MT_project_item)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
