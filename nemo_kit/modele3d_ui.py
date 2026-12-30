"""Importer un modèle 3D, et ses réglages dans « Propriétés » : l'animation qu'il joue, sa vitesse, sa matière, son ombre"""
import os
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, StringProperty
from . import ambiance, decor_marques, fichiers_choisis, formats, lampes, matiere3d_ui, modele3d, modele3d_temps as temps, panes, profondeur
from .decor_marques import modele
from .modele3d_copie import dossier
from .reperes import T, in_comp
from .ui import _both, _P

UNDO = {"REGISTER", "UNDO"}
DEPART = ambiance.PRETES[0][0]                          # celle que reçoit une compo sans lumière


def pose(op, context, chemin):
    """Le modèle dans la compo ouverte. Rien ne l'éclaire encore ? Il arrive avec une ambiance : sans lumière, il serait noir"""
    s = context.scene
    o, neuve = modele3d.ajoute(context, chemin)
    dit = ["la compo passe en 3D"] * neuve
    if ambiance.du(s) is None and not lampes.lampes(s) and ambiance.chemin(DEPART):
        ambiance.prete(context, DEPART)
        dit.append("une image d'ambiance l'éclaire")
        T().pick(context, [o])
    if dit:
        op.report({"INFO"}, f"{o.name} : {', '.join(dit)}")
    manque(op, o)
    return o


def manque(op, o):
    L = modele3d.perdues(dossier(o))
    if L:
        op.report({"WARNING"}, f"{len(L)} image{'s' * (len(L) > 1)} introuvable{'s' * (len(L) > 1)} à côté du modèle : {', '.join(L[:3])}")


class AK_OT_modele3d(bpy.types.Operator):
    "Poser un modèle 3D dans la compo, comme un calque : .glb, .gltf, .fbx ou .obj. Une image d'ambiance l'éclaire. Glisser le fichier dans la compo marche aussi"
    bl_idname = "nemo_kit.modele3d"
    bl_label = "Importer un modèle 3D"
    bl_options = UNDO
    filepath: StringProperty(subtype="FILE_PATH", options={"SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"SKIP_SAVE"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"SKIP_SAVE"})
    filter_folder: BoolProperty(default=True, options={"HIDDEN"})
    filter_glob: StringProperty(default=";".join("*" + e for e in formats.MODELS), options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and context.mode == "OBJECT"

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        done = 0
        for p in fichiers_choisis.chemins(self):
            try:
                if not p.lower().endswith(formats.MODELS):
                    raise RuntimeError(f"Format non géré : {os.path.basename(p)}")
                pose(self, context, p)
                done += 1
            except (RuntimeError, OSError) as e:
                self.report({"WARNING"}, str(e))
        return {"FINISHED"} if done else {"CANCELLED"}


class AK_OT_modele3d_regle(bpy.types.Operator):
    "Réglages du modèle 3D"
    bl_idname = "nemo_kit.modele3d_regle"
    bl_label = "Modèle 3D"
    bl_options = UNDO
    do: EnumProperty(items=[("HERE", "Partir d'ici", "L'animation du modèle commence à l'image affichée"), ("SHADOW", "Porte une ombre", "Le modèle arrête la lumière : son ombre tombe sur les calques éclairés derrière lui")])

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return modele(context.object) and context.mode == "OBJECT"

    def execute(self, context):
        on = not context.object.visible_shadow
        for o in [o for o in context.selected_objects if modele(o)]:
            if self.do == "SHADOW":
                o.visible_shadow = on
            elif temps.DEBUT in o:
                o[temps.DEBUT] = float(context.scene.frame_current)
                temps.place(o, context.scene)
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- le volet
def _animation(l, o, L):
    c = l.column(align=True)
    if len(L) > 1:
        panes.line(c, "Animation").prop(o, "ak_m3d_anim", text="")
    panes.line(c, "Vitesse").prop(o, "ak_m3d_vitesse", text="")
    panes.line(c, "En boucle").prop(o, "ak_m3d_boucle", text="")
    l.operator("nemo_kit.modele3d_regle", text="Partir d'ici", icon="PLAY").do = "HERE"


class AK_PT_modele3d(_P):
    bl_label = "Modèle 3D"
    bl_order = 1

    @classmethod
    def shown(cls, context):
        return modele(context.object) and context.object.select_get() and in_comp(context.scene)

    def draw(self, context):
        l, o = self.layout, context.object
        L = temps.clips(dossier(o))
        if L:
            _animation(l, o, L)
            l.separator(factor=.5)
        matiere3d_ui.dessine(l, context, [o])
        l.separator(factor=.5)
        on = o.visible_shadow
        l.operator("nemo_kit.modele3d_regle", text="Porte une ombre", icon="CHECKBOX_HLT" if on else "CHECKBOX_DEHLT", emboss=False).do = "SHADOW"
        if profondeur.actif(context.scene):
            net = profondeur.camera(context.scene).data.dof.focus_object == o
            l.operator("nemo_kit.profondeur", text="Faire le point sur ce calque", icon="RADIOBUT_ON" if net else "RADIOBUT_OFF").do = "HERE"
        if ambiance.du(context.scene) is None and decor_marques.MARQUE not in context.scene:
            l.menu("AK_MT_ambiance", text="Ajouter une image d'ambiance", icon="WORLD")


def _regle(cle, forme):
    def met(o, v):
        o[cle] = forme(o, v)
        for s in o.users_scene:
            temps.place(o, s)
    return met


_noms = [()]                                            # Blender ne garde pas les noms d'une liste calculée : sans cela ils disparaissent


def _liste(o, _context):
    _noms[0] = [(n, n, "") for n in temps.clips(dossier(o))] or [("", "", "")]
    return _noms[0]


def _rang(o):
    L = list(temps.clips(dossier(o)))
    return L.index(o.get(temps.CLIP)) if o.get(temps.CLIP) in L else 0


FIND = [("Importer un modèle 3D…", "3D Model, glb, gltf, fbx, obj, objet 3D, mesh, import, volume", "nemo_kit.modele3d", {}, 0)]
classes = AK_OT_modele3d, AK_OT_modele3d_regle, *_both(AK_PT_modele3d)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    O = bpy.types.Object
    O.ak_m3d_anim = EnumProperty(name="Animation", description="L'animation du fichier que joue le modèle", items=_liste, get=_rang, set=_regle(temps.CLIP, lambda o, v: list(temps.clips(dossier(o)))[v]), options={"SKIP_SAVE"})
    O.ak_m3d_vitesse = FloatProperty(name="Vitesse", description="100 % : la vitesse du fichier", min=1, soft_max=400, max=10000, precision=0, subtype="PERCENTAGE", get=lambda o: o.get(temps.VITESSE, 100.0), set=_regle(temps.VITESSE, lambda _o, v: float(v)), options={"SKIP_SAVE"})
    O.ak_m3d_boucle = BoolProperty(name="En boucle", description="L'animation recommence dès qu'elle finit. Sinon le modèle garde sa dernière pose", get=lambda o: bool(o.get(temps.BOUCLE)), set=_regle(temps.BOUCLE, lambda _o, v: int(v)), options={"SKIP_SAVE"})


def unregister():
    del bpy.types.Object.ak_m3d_anim, bpy.types.Object.ak_m3d_vitesse, bpy.types.Object.ak_m3d_boucle
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
