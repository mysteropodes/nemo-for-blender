"""Un rendu à plusieurs machines, à l'écran : prêter son ordinateur dans le panneau « À plusieurs », et choisir de partager un rendu dans la file et dans l'export. Chargé avec le travail à plusieurs (partage_option.py)."""
import bpy
from bpy.props import BoolProperty
from . import partage_session as PS, partage_ui, remarques_ui, rendu_fond as fond, rendu_partage, rendu_partage_invite as invite, renders


class AK_OT_rendu_prete(bpy.types.Operator):
    """Prêter son ordinateur aux rendus de ce partage"""
    bl_idname = "nemo_kit.rendu_prete"
    bl_label = "Prêter mon ordinateur"
    oui: BoolProperty(options={"HIDDEN", "SKIP_SAVE"}, default=True)

    @classmethod
    def description(cls, _context, p):
        return "Quand celui qui partage lance un rendu à plusieurs, cet ordinateur en calcule une partie, en arrière-plan. Tu continues à travailler. L'accord vaut pour ce partage seulement" if p.oui else "Cet ordinateur ne calcule plus rien pour les autres. Ce qu'il n'a pas fini est confié à une autre machine"

    def execute(self, _context):
        s = PS.ouverte()
        if s is None or s.hote or s.etat is None:
            return {"CANCELLED"}
        if self.oui and invite.peut(s):
            self.report({"ERROR"}, invite.peut(s))
            return {"CANCELLED"}
        invite.prete(s, self.oui)
        return {"FINISHED"}


def volet(l, context, s):
    """Dans le panneau « À plusieurs »"""
    if s.hote:
        n = len(rendu_partage.prets(s))
        if n:
            l.label(text=f"Ordinateurs prêtés pour les rendus : {n}", icon="RENDER_ANIMATION")
        return
    if s.etat is None or s.role != "modifier":
        return
    oui = invite.PRETE[0] is s
    c = l.column(align=True)
    c.operator("nemo_kit.rendu_prete", text="Reprendre mon ordinateur" if oui else "Prêter mon ordinateur aux rendus", icon="RENDER_ANIMATION", depress=oui).oui = not oui
    if invite.peut(s):
        c.label(text=invite.peut(s), icon="INFO")
    for q in invite.ICI:
        c.label(text=f"Images rendues pour l'autre : {q.donnees}" if q.dit else "Un rendu se prépare ici")


def option(l):
    """Dans la file de rendu et les réglages de l'export"""
    s = PS.ouverte()
    if s is None or not s.hote or not fond.voulu():
        return
    n = len(rendu_partage.prets(s))
    c = l.column(align=True)
    r = c.row()
    r.enabled = bool(n)
    r.prop(bpy.context.window_manager, "ak_rendu_partage", text=f"Rendre avec les ordinateurs prêtés : {n}" if n else "Aucun ordinateur prêté")


def bilan(l):
    """Qui rend quoi, et pourquoi un rendu est resté ici"""
    for x in fond.LOTS:
        L = x.lignes() if isinstance(x, rendu_partage.Commun) else ()
        if len(L) > 1:
            c = l.box().column(align=True)
            for nom, n in L:
                r = c.row()
                r.label(text=nom, icon="USER", translate=False)
                r.label(text=f"Images : {n}")
    d = rendu_partage.DIT
    if d["seul"]:
        remarques_ui.lignes(l.box(), bpy.context, bpy.app.translations.pgettext_iface("Rendu ici seulement :") + " " + bpy.app.translations.pgettext_iface(d["seul"]))
    elif d["bilan"] and not fond.LOTS:
        l.label(text=d["bilan"], icon="CHECKMARK", translate=False)


def register():
    bpy.utils.register_class(AK_OT_rendu_prete)
    bpy.types.WindowManager.ak_rendu_partage = BoolProperty(name="Rendre à plusieurs", options={"SKIP_SAVE"}, description="Partage les images de ce rendu entre cet ordinateur et ceux qu'on te prête. Utile pour un rendu long : il faut d'abord leur envoyer le projet")
    rendu_partage.register()
    invite.register()
    partage_ui.VOLETS.append(volet)
    renders.VOLET.extend((option, bilan))


def unregister():
    for f in (option, bilan):
        if f in renders.VOLET:
            renders.VOLET.remove(f)
    partage_ui.VOLETS.remove(volet)
    invite.unregister()
    rendu_partage.unregister()
    del bpy.types.WindowManager.ak_rendu_partage
    bpy.utils.unregister_class(AK_OT_rendu_prete)
