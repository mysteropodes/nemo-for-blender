"""Le rendu en arrière-plan, à l'écran : l'avancement dans la file de rendu et au-dessus de la compo, le bouton qui l'arrête, et le choix de rendre à part"""
import os
import bpy
from bpy.props import EnumProperty, StringProperty
from . import rendu_fond as fond
from . import renders


def _temps(s):
    return f"{int(s) // 3600} h {int(s) // 60 % 60:02d}" if s >= 3600 else f"{int(s) // 60} min {int(s) % 60:02d}" if s >= 60 else f"{int(s)} s"


class AK_OT_fond(bpy.types.Operator):
    "Rendu en arrière-plan"
    bl_idname = "nemo_kit.rendu_fond"
    bl_label = "Rendu en arrière-plan"
    do: EnumProperty(items=[("STOP", "Arrêter", "Arrête ce rendu tout de suite. Un film commencé est effacé, les images déjà écrites restent"), ("OPEN", "Montrer le fichier", "Ouvrir le dossier du rendu"), ("OK", "Fermer", "")])
    lot: StringProperty()

    @classmethod
    def description(cls, context, p):
        q = p.bl_rna.properties["do"].enum_items[p.do]
        return q.description or q.name

    def execute(self, context):
        if self.do == "STOP":
            l = next((l for l in fond.LOTS if l.d == self.lot), None)
            if l is None:
                return {"CANCELLED"}
            fond.arrete(l)
        else:
            if self.do == "OPEN" and fond.FIN:
                bpy.ops.wm.path_open(filepath=os.path.dirname(fond.FIN["fichier"]))
            fond.FIN.clear()
        fond.redessine()
        return {"FINISHED"}


def bouton(l):
    """Au-dessus de la compo : où en est le rendu. Un clic montre la file, ou le fichier une fois fini"""
    r = l.row(align=True)
    if fond.LOTS:
        x = fond.LOTS[0]
        t = f"Rendu : {round(100 * x.part_faite())} %" if x.e["faites"] else "Rendu : préparation"
        r.operator("nemo_kit.queue", text=t, icon="RENDER_ANIMATION").do = "SHOW"
    elif fond.FIN.get("etat") == "DONE":
        r.operator("nemo_kit.rendu_fond", text="Rendu terminé", icon="CHECKMARK").do = "OPEN"
        r.operator("nemo_kit.rendu_fond", text="", icon="X").do = "OK"
    elif fond.FIN:
        r.operator("nemo_kit.queue", text="Rendu raté", icon="ERROR").do = "SHOW"
        r.operator("nemo_kit.rendu_fond", text="", icon="X").do = "OK"


def volet(l):
    """En tête de la file : ce qui se rend, et ce qui suit"""
    if fond.FIN.get("pourquoi"):
        c = l.box().column(align=True)
        c.label(text=f"Rendu raté : {os.path.basename(fond.FIN['fichier'])}", icon="ERROR")
        c.label(text=fond.FIN["pourquoi"], translate=False)
    for x in fond.LOTS:
        i, q = x.ici()
        c, n = l.box().column(align=True), len(x.t["liste"])
        r = c.row(align=True)
        r.label(text=os.path.basename(x.e["fichiers"][i]), icon="RENDER_ANIMATION" if x.parti() else "TIME", translate=False)
        o = r.operator("nemo_kit.rendu_fond", text="", icon="CANCEL", emboss=False)
        o.do, o.lot = "STOP", x.d
        if not x.parti():
            c.label(text="Attend la fin du rendu en cours")
            continue
        e, s = x.e, x.reste()
        c.progress(text=f"{e['faites']} / {e['images']}" if e["images"] else "Préparation", factor=x.part_faite())
        if s is not None:
            c.label(text=f"Encore {_temps(s)}")
        if n > 1:
            c.label(text=f"Fichier {i + 1} sur {n}")


def option(l):
    a = bpy.context.preferences.addons.get(__package__)
    if a:
        l.prop(a.preferences, "rendu_fond")


@bpy.app.handlers.persistent
def _remis(*_a):
    if fond.LOTS:
        fond.accorde()


HOOKS = ("load_post", "undo_post", "redo_post")         # après ceux de la file, qui remet en attente ce qui se rendait


def _debut():
    fond.retrouve()


def register():
    bpy.utils.register_class(AK_OT_fond)
    renders.FOND.append(fond)
    renders.VOLET.extend((volet, option))
    for h in HOOKS:
        getattr(bpy.app.handlers, h).append(_remis)
    if not bpy.app.background:
        bpy.app.timers.register(_debut, first_interval=2, persistent=True)


def unregister():
    for f in (_debut, fond._tic):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    for h in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if _remis in q:
            q.remove(_remis)
    renders.FOND.clear()
    renders.VOLET.clear()
    bpy.utils.unregister_class(AK_OT_fond)
