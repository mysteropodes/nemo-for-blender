"""La souris est sur Projet, Propriétés, Effets ou Kease : les raccourcis agissent quand même sur la compo et la timeline.
After suit le dernier volet cliqué, Blender celui que la souris survole : sans ce relais, une touche tapée juste après un réglage ne faisait rien"""
import json
import bpy
from bpy.props import BoolProperty, StringProperty
from . import reperes, touches_after, touches_base, units, voir
from .machine import CMD
from .units import in_comp

VOLETS = ("NLA Generic", "NLA_EDITOR"), ("Node Generic", "NODE_EDITOR"), ("Image Generic", "IMAGE_EDITOR")
MUETTES = ("END", (CMD,)), ("P", ("alt",)), ("K", ("shift",)), ("G", (CMD,)), ("ACCENT_GRAVE", ())      # Blender y changeait la durée de la compo ou y ouvrait ses menus
GARDE = {"DEL", "BACK_SPACE", "RET", "ESC"}             # le volet a son propre usage : effacer un effet, valider, renommer
CLE = ("I", ()), ("I", ("alt",))                        # Blender pose ou enlève la clé du champ sous la souris
CHAMPS = ("K", ()), ("D", (CMD,)), ("C", (CMD, "shift")), *CLE      # Blender les prend avant le volet dès qu'un champ ou un bouton est, ou vient d'être, sous la souris : jeu de clés, pilote, chemin de la donnée


ailleurs = []                                           # f(contexte, événement) → vrai si cette touche a un autre rôle dans ce volet (le mode Edit)


def here(context):
    """Un volet du kit, dans son espace, une compo ouverte"""
    a = context.area
    return a is not None and a.type in {s for _n, s in VOLETS} and (a.type != "IMAGE_EDITOR" or bool(voir.nom_de(a))) and units.at_space(context.workspace) and in_comp(context.scene)


def cle_de_blender(context):
    """Le champ sous la souris prend une clé de Blender, comme le réglage d'un effet. Ceux que le kit calcule la refusent"""
    if not context.property or not hasattr(context.property[0], "animation_data"):
        return False
    bloc, chemin, _i = context.property
    if chemin.endswith("]"):                            # une propriété ajoutée : elle s'anime toujours
        return True
    base, _p, nom = chemin.rpartition(".")
    p = (bloc.path_resolve(base) if base else bloc).bl_rna.properties.get(nom)
    return p is not None and p.is_animatable


class AK_OT_from_pane(bpy.types.Operator):
    "Depuis un volet : agir dans la compo ou la timeline"
    bl_idname, bl_label = "nemo_kit.from_pane", "Agir dans la compo"
    bl_options = {"INTERNAL"}
    op: StringProperty()
    args: StringProperty(default="{}")
    tl: BoolProperty()
    champ: BoolProperty()                               # Blender aurait posé ou enlevé une clé ici

    def invoke(self, context, event):
        vue = reperes.voisine(context, "VIEW_3D")         # la compo est peut-être dans une autre fenêtre
        if vue is None or not here(context) or any(f(context, event) for f in ailleurs) or self.champ and cle_de_blender(context):
            return {"PASS_THROUGH"}
        if not self.op:                                 # touche de Blender sans objet ici
            return {"FINISHED"}
        with context.temp_override(**vue):
            bpy.ops.nemo_kit.key("INVOKE_DEFAULT", True, op=self.op, args=self.args, tl=self.tl)
        return {"FINISHED"}


def put(kc, items, time, view):
    full = lambda L: [("nemo_kit." + k[0], *k[1:]) for k in L]
    time = [*time, *full(touches_after.TIME + touches_after.ZOOM)]
    view = [("", k, m, {}) for k, m in MUETTES] + [*view, *full(touches_after.BOTH), ("nemo_kit.arrange", "HOME", (CMD,), {"action": "CENTER"}), ("nemo_kit.flow", "TAB", (), {})]
    for name, space in (*VOLETS, ("User Interface", "EMPTY")):
        km = kc.keymaps.new(name=name, space_type=space)
        for L, tl in ((time, True), (view, False)):
            for op, key, mods, props in L:
                if key not in GARDE and op != "nemo_kit.press" and (space != "EMPTY" or (key, mods) in CHAMPS):
                    touches_base.add(items, km, "nemo_kit.from_pane", key, mods, {"op": op, "args": json.dumps(props), "tl": tl, "champ": space == "EMPTY" and (key, mods) in CLE})


def register():
    bpy.utils.register_class(AK_OT_from_pane)


def unregister():
    bpy.utils.unregister_class(AK_OT_from_pane)
