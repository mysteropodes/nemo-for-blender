"""Travailler à plusieurs est une option, éteinte à l'installation. Tant qu'elle l'est, rien de ce qui touche au réseau n'est chargé : ce fichier n'a que le volet, et la question posée avant de l'allumer, qui dit les risques."""
import textwrap
import bpy
from bpy.props import BoolProperty
from . import docking, preferences, remarques_ui

RISQUES = ("Invitez seulement des personnes de confiance : elles reçoivent une copie de tout le projet, et la gardent.",
           "Rejoignez seulement des personnes de confiance : leur projet s'ouvre dans votre Blender.",
           "Nemo Kit retire les scripts et les liens dangereux de ce qui arrive. Mais un fichier piégé pourrait profiter d'un défaut de Blender lui-même.",
           "Pendant un partage, votre ordinateur accepte des connexions, et votre box peut ouvrir un passage. Tout se referme à la fin, ou au partage suivant si Blender s'est fermé brutalement.",
           "Une invitation contient l'adresse de votre réseau : envoyez-la par un message privé.")
_charges = []                                           # les fichiers du partage, une fois l'option allumée


def _fichiers():
    from . import partage_ui, partage_vue, partage_vue_bac, rendu_partage_ui
    return partage_ui, partage_vue, partage_vue_bac, rendu_partage_ui


def _change(_self, _context):
    _accorde()
    docking.redessine()


def _accorde():
    p = remarques_ui.prefs()
    if p is not None and p.partage and not _charges:
        for m in _fichiers():
            m.register()
            _charges.append(m)
    elif _charges and not (p is not None and p.partage):
        _eteint()


def _eteint():
    while _charges:
        _charges.pop().unregister()


class AK_OT_partage_option(bpy.types.Operator):
    """Allumer ou éteindre le travail à plusieurs"""
    bl_idname = "nemo_kit.partage_option"
    bl_label = "Activer le travail à plusieurs"
    allume: BoolProperty(options={"HIDDEN", "SKIP_SAVE"}, default=True)

    @classmethod
    def description(cls, _context, p):
        return "Dit d'abord ce que cela risque, puis demande votre accord. Rien ne s'ouvre avant" if p.allume else "Arrête le partage en cours, et n'en permet plus"

    def invoke(self, context, _event):
        return context.window_manager.invoke_props_dialog(self, width=460, title="Activer le travail à plusieurs", confirm_text="Activer") if self.allume else self.execute(context)

    def draw(self, _context):
        l = self.layout
        l.label(text="Avant d'activer, voici les risques", icon="ERROR")
        for r in RISQUES:
            c = l.box().column(align=True)
            c.scale_y = .8
            for t in textwrap.wrap(bpy.app.translations.pgettext_iface(r), 68, break_on_hyphens=False):
                c.label(text=t, translate=False)
        l.label(text="Personne n'entre dans votre projet sans que vous l'acceptiez.", icon="CHECKMARK")

    def execute(self, _context):
        p = remarques_ui.prefs()
        if p is None:
            return {"CANCELLED"}
        p.partage = self.allume
        return {"FINISHED"}


class AK_OT_partage_ouvre(bpy.types.Operator):
    """Montrer le panneau « À plusieurs »"""
    bl_idname = "nemo_kit.partage_ouvre"
    bl_label = "À plusieurs"

    def execute(self, _context):
        docking.montre("AK_PT_partage")
        return {"FINISHED"}


class AK_PT_partage(bpy.types.Panel):
    bl_label = "À plusieurs"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "À plusieurs"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context)

    def draw(self, context):
        if _charges:
            return _charges[0].dessine(self.layout, context)
        remarques_ui.lignes(self.layout, context, bpy.app.translations.pgettext_iface("Travailler sur le même projet, en direct, avec des personnes que vous invitez. C'est une option : elle est éteinte."))
        self.layout.operator("nemo_kit.partage_option", text="Activer…", icon="COMMUNITY").allume = True


def reglage(l):
    """Dans les préférences du kit"""
    oui = bool(_charges)
    l.operator("nemo_kit.partage_option", text="Désactiver le travail à plusieurs" if oui else "Activer le travail à plusieurs…", icon="COMMUNITY").allume = not oui


preferences.AK_Preferences.__annotations__["partage"] = BoolProperty(name="Travail à plusieurs", default=False, update=_change, options={"HIDDEN"})
classes = (AK_OT_partage_option, AK_OT_partage_ouvre, AK_PT_partage)
FIND = [("Travailler à plusieurs", "Figma, multijoueur, collaboration, partager le projet, live share, multi-user, inviter", "nemo_kit.partage_ouvre", {}, 0)]


def register():
    for c in classes:
        bpy.utils.register_class(c)
    preferences.LIGNES.append(reglage)
    _accorde()


def unregister():
    _eteint()
    preferences.LIGNES.remove(reglage)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
