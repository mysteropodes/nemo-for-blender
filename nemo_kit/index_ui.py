"""Animer l'ordre des calques : le menu et les commandes de la propriété « Index ». Le calcul du rang est dans index.py"""
import bpy
from bpy.props import EnumProperty
from . import dossier, hors_saisie
from .index import KEY, PATH, Plan, able, key, keyed, sync
from .reperes import T, in_comp


def off(o):
    from . import expr_notes, liens_lus
    if expr_notes.rec(o, PATH):
        liens_lus.remove(o, PATH, keep=False)
    if o.animation_data and T().curves_for(o, PATH):
        from .courbes import _drop
        _drop(o, PATH)
    if KEY in o:
        del o[KEY]
    T().show(o, [p for p in T().shown(o) if p != PATH])


DO = (("ANIM", "Animer l'ordre", "Ajoute la propriété Index, avec une première clé : le calque peut passer devant ou derrière les autres en cours de route"),
      ("FRONT", "Passer devant à partir d'ici", "Pose une clé d'Index : le calque passe devant tous les autres. Dans un dossier, devant ceux du dossier"),
      ("BACK", "Passer derrière à partir d'ici", "Pose une clé d'Index : le calque passe derrière tous les autres. Dans un dossier, derrière ceux du dossier"),
      ("HOME", "Reprendre sa place à partir d'ici", "Pose une clé d'Index : le calque revient à son numéro dans la liste"),
      ("OFF", "Ne plus animer l'ordre", "Retire la propriété Index et ses clés : seule la liste décide"))


@hors_saisie.finit()
class AK_OT_index(bpy.types.Operator):
    "Faire passer un calque devant ou derrière les autres en cours de route"
    bl_idname = "nemo_kit.index"
    bl_label = "Animer l'ordre"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(name="Action", items=DO)

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and hors_saisie.libre(context) and bool(context.selected_objects)

    def execute(self, context):
        t, s = T(), context.scene
        L, no = [o for o in t.picked_layers(context) if dossier.LOW not in o], ""
        good = [o for o in L if not able(o)]
        if self.do == "OFF":
            for o in L:
                off(o)
            sync(s)
        elif not good:
            self.report({"WARNING"}, able(L[0]) if L else "Choisir d'abord un calque")
            return {"CANCELLED"}
        else:
            P = Plan(s, False)
            for o in good:
                x = dossier.folder(o, s) if dossier.is_ctl(o) else o
                if P.line(x) is None:
                    continue
                ns, at = P.line(x)
                f = t.here(context, o, PATH)            # au temps du calque
                v = {"FRONT": at, "BACK": at + sum(P.size[n[1]] for n in ns) - P.size[x]}.get(self.do, P.first[x])
                if self.do in {"FRONT", "BACK"} and not keyed(o) and f > s.frame_start:
                    key(o, s.frame_start)               # avant cette image, sa place habituelle
                if self.do != "ANIM" or not keyed(o):
                    key(o, f, v)
                t.show(o, {*t.shown(o), PATH})
            if len(good) < len(L):
                no = next(able(o) for o in L if able(o))
                self.report({"INFO"}, no)
        t.redraw()
        return {"FINISHED"}


class AK_MT_index(bpy.types.Menu):
    bl_label = "Ordre dans le temps"

    def draw(self, context):
        l, o = self.layout, context.object
        has = o is not None and KEY in o
        why = able(o) if o is not None else "Choisir d'abord un calque"
        if why and not has:
            l.label(text=why, icon="INFO")
            return
        for k, name, _d in DO:
            if k == "ANIM" and has or k == "OFF" and not has:
                continue
            if k == "OFF":
                l.separator()
            l.operator("nemo_kit.index", text=name).do = k


FIND = [("Animer l'ordre d'un calque", "Index, layer order, z-order, stacking, passer devant, passer derrière, ordre des calques", "nemo_kit.index", {"do": "ANIM"}, 0),
        ("Passer devant à partir d'ici", "Bring to front, ordre, index", "nemo_kit.index", {"do": "FRONT"}, 0), ("Passer derrière à partir d'ici", "Send to back, ordre, index", "nemo_kit.index", {"do": "BACK"}, 0)]
classes = (AK_OT_index, AK_MT_index)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
