"""L'aperçu sur le disque : ses réglages, et de quoi le vider"""
import bpy
from bpy.props import BoolProperty, IntProperty, StringProperty
from . import apercu_place, apercu_range


def _change(self, context):
    apercu_range.regle()
    apercu_range.disque()


REGLAGES = {"apercu_disque": BoolProperty(name="Garder aussi sur le disque", default=True, update=_change, description="Les images déjà calculées reviennent à la réouverture du projet. Le ménage se fait tout seul : les plus anciennes partent d'abord, et 10 Go restent toujours libres"),
            "apercu_disque_go": IntProperty(name="Place sur le disque (Go)", default=0, min=0, max=2000, soft_max=200, update=_change, description="0 : un dixième du disque, 50 Go au plus"),
            "apercu_dossier": StringProperty(name="Dossier", subtype="DIR_PATH", update=_change, description="Vide : le dossier du système pour ce qui peut se refaire")}


def go(n):
    return ("%.1f" % (n / apercu_place.GO)).replace(".", ",")


class AK_OT_apercu_disque_vide(bpy.types.Operator):
    "Effacer du disque les images de l'aperçu, de tous les projets"
    bl_idname = "nemo_kit.apercu_disque_vide"
    bl_label = "Vider le disque"

    @classmethod
    def poll(cls, context):
        return apercu_range.disque() is not None

    def execute(self, context):
        self.report({"INFO"}, "Aperçu effacé du disque : %s Go" % go(apercu_range.disque().vide()))
        return {"FINISHED"}


def reglages(l, r):
    if not r.apercu_memoire:
        l.label(text="Mémoire choisie : %s Go" % go(apercu_range.memoire()))
    l.prop(r, "apercu_disque")
    q = l.column()
    q.active = r.apercu_disque
    q.prop(r, "apercu_disque_go")
    q.prop(r, "apercu_dossier")
    d = apercu_range.disque()
    if d is not None:
        q.label(text="Sur le disque : %s Go sur %s" % (go(d.total), go(d.limite)))
        q.operator("nemo_kit.apercu_disque_vide", icon="TRASH")


classes = (AK_OT_apercu_disque_vide,)
