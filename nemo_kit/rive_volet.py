"""Ce que joue un calque Rive : fichier, artboard, animation ou state machine, définition. En tête des options d'effet, au-dessus de ses contrôles"""
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from . import rive_atelier, rive_calque, rive_moteur
from .fx_ui import AK_PT_controls

DEFS = ((.5, "Moitié"), (1.0, "Pleine"), (2.0, "Double"), (4.0, "Quadruple"))      # un .riv est vectoriel : il se calcule à la taille qu'on veut
_listes = {}                                            # Blender ne garde pas les textes d'une liste : on les tient pour lui


def nom(L, i, sorte):
    """Un fichier publié perd les noms que personne ne lit"""
    return L[i]["name"] or f"{sorte} {i + 1}"


def joue(d, b):
    """Nom de ce que joue le calque"""
    if d["sorte"] == 1 and d["n"] < len(b["animations"]):
        return nom(b["animations"], d["n"], "Animation")
    if d["sorte"] == 2 and d["n"] < len(b["machines"]):
        return nom(b["machines"], d["n"], "State machine")
    return b["default"] or "Automatique"


def _choix(self, context):
    d = context.object and rive_calque.fiche(context.object)
    try:
        B = rive_moteur.contenu(d["src"]) if d else []
    except RuntimeError:
        B = []
    if not B:
        L = [("0", "Rien", "")]
    elif self.quoi == "PLANCHE":
        L = [(str(i), nom(B, i, "Artboard"), f"{b['w']:g} × {b['h']:g}") for i, b in enumerate(B)]
    elif self.quoi == "DEF":
        L = [(str(v), t, "") for v, t in DEFS]
    else:
        b = B[d["board"]]
        L = [("0:0", "Automatique", "Ce que le fichier joue de lui-même")] + [(f"2:{i}", nom(b["machines"], i, "State machine"), "State machine") for i in range(len(b["machines"]))]
        L += [(f"1:{i}", nom(b["animations"], i, "Animation"), f"Animation, {a['seconds']:.2f} s") for i, a in enumerate(b["animations"])]
    _listes[self.quoi] = L
    return L


class AK_OT_rive_joue(bpy.types.Operator):
    "Choisir ce que joue ce calque Rive. Il garde sa place, ses clés et ses effets"
    bl_idname = "nemo_kit.rive_joue"
    bl_label = "Calque Rive"
    bl_options = {"REGISTER", "UNDO"}
    bl_property = "choix"
    quoi: StringProperty(default="JOUE", options={"SKIP_SAVE"})
    choix: EnumProperty(items=_choix)

    @classmethod
    def poll(cls, context):
        return context.object is not None and rive_calque.CLE in context.object and rive_moteur.lib() is not None

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        c = self.choix
        neuf = {"board": int(c), "sorte": 0, "n": 0} if self.quoi == "PLANCHE" else {"def": float(c)} if self.quoi == "DEF" else dict(zip(("sorte", "n"), map(int, c.split(":"))))
        try:
            dit(self, rive_calque.change(context, context.object, **neuf))
        except (RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        return {"FINISHED"}


def dit(op, reste):
    if reste:
        op.report({"INFO"}, f"{reste} réglages du fichier n'ont pas de contrôle : un calque en porte 12 au plus")


def _tete(self, context):
    o = context.object
    d = rive_calque.fiche(o) if o is not None and o.select_get() else None
    if d is None:
        return
    c = self.layout.column(align=True)
    c.label(text=os.path.basename(d["src"]), icon="FILE_MOVIE", translate=False)
    if rive_moteur.lib() is None:
        c.label(text="Le lecteur Rive n'existe pas encore pour cette machine", icon="INFO")
        return
    try:
        B = rive_moteur.contenu(d["src"])
        b = B[d["board"]]
    except (RuntimeError, IndexError):
        c.label(text="Fichier introuvable : les images restent, sans changer", icon="ERROR")
        return
    for quoi, titre, texte in (("PLANCHE", "Artboard", nom(B, d["board"], "Artboard")), ("JOUE", "Joue", joue(d, b)), ("DEF", "Définition", next((t for v, t in DEFS if v == d["def"]), f"{d['def']:g}"))):
        s = c.split(factor=.4, align=True)
        s.label(text=titre)
        s.operator("nemo_kit.rive_joue", text=texte, icon="DOWNARROW_HLT", translate=quoi == "DEF").quoi = quoi
    if rive_atelier.faute(d["id"]):
        c.label(text=rive_atelier.faute(d["id"]), icon="ERROR", translate=False)
    self.layout.separator()


def register():
    bpy.utils.register_class(AK_OT_rive_joue)
    AK_PT_controls.prepend(_tete)


def unregister():
    AK_PT_controls.remove(_tete)
    bpy.utils.unregister_class(AK_OT_rive_joue)
