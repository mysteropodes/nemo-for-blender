"""Du calque à son média : le choisir dans le panneau Projet"""
import bpy
from . import dossier, panes, projet_ligne as V, projet_lu as P, projet_range as R
from .reperes import T, in_comp


def sources(scene, L):
    """Les éléments du projet dont ces calques se servent"""
    uses, noms = P.known(True)[0], {o.name for o in L}
    keys = {k for k, U in uses.items() if any(s == scene.name and o in noms for s, o in U)}
    return [x for x in P.everything() if x.key in keys and x.kind != "FOLDER"]


def montre(context, L):
    """Ouvre les dossiers où ils sont rangés, et les choisit"""
    wm, every = context.window_manager, {x.key: x for x in P.everything()}
    for x in L:
        while x is not None and x.home:
            R.change(x.home, ouvert=True)
            x = every.get("D:" + x.home)
    V.chosen[:] = [x.key for x in L]
    if not set(V.chosen) <= {x.key for x in V.rows(wm)}:       # une recherche ou un tri les cachait
        wm.ak_search, wm.ak_projet_vue = "", "ALL"
    wm.ak_projet_ici = L[-1].home
    panes.show(context, "Projet")
    V.redraw()


class AK_OT_layer_source(bpy.types.Operator):
    "Choisir le média ou la compo de ce calque dans le panneau Projet"
    bl_idname, bl_label = "nemo_kit.layer_source", "Montrer dans le projet"

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene)

    def execute(self, context):
        L = sources(context.scene, [o for o in T().picked_layers(context) if dossier.LOW not in o])
        if not L:
            self.report({"INFO"}, "Ce calque ne vient d'aucun élément du projet")
            return {"CANCELLED"}
        montre(context, L)
        return {"FINISHED"}


FIND = [("Montrer dans le projet", "Reveal Layer Source in Project, retrouver le média, source du calque", "nemo_kit.layer_source", {}, 0)]


def register():
    bpy.utils.register_class(AK_OT_layer_source)


def unregister():
    bpy.utils.unregister_class(AK_OT_layer_source)
