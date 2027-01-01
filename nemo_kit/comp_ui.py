"""Les gestes d'une compo posée dans une autre : l'ouvrir, revenir, la convertir en dossier et l'inverse. Le reste est dans comp_layer.py ; la tirer du panneau Projet, dans projet_ligne.py."""
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import comp_layer as cl, comp_lien, comp_lu, decor_marques, dossier, dossiers_lus, filmed, folders, hors_saisie, precomp_choix, reperes
from .reperes import T, in_comp

UNDO = {"REGISTER", "UNDO"}


def comps():
    return [s for s in bpy.data.scenes if s.get("ak_compo") and not reperes.backstage(s)]


def back(scene):
    """La compo où revenir : celle d'où l'on vient, sinon la première qui contient celle-ci"""
    s = bpy.data.scenes.get(cl.came.get(scene.name, ""))
    if s is not None and s != scene and comp_lien.HERE in s:
        return s
    return next((q for q in comps() if q != scene and comp_lien.HERE in q and any(comp_lu.comp_of(k) == scene for k in comp_lu.uses(q))), None)


def use(context):
    """Le contrôle de la compo posée qui est choisie"""
    c = dossiers_lus.chosen(context)
    k = dossier.ctl(c) if c else None
    return k if comp_lu.comp_of(k) else None


@hors_saisie.finit()
class AK_OT_comp(bpy.types.Operator):
    "Compo dans une compo"
    bl_idname = "nemo_kit.comp"
    bl_label = "Compo dans une compo"
    bl_options = UNDO
    do: EnumProperty(items=[
        ("PLACE", "Ajouter à la compo", "Pose cette compo comme un calque. La même peut servir plusieurs fois, chacune à son moment et à sa vitesse"),
        ("OPEN", "Ouvrir la compo", "Dans son onglet, à l'image qu'elle montre ici"),
        ("BACK", "Revenir à la compo parente", "Rouvre la compo où celle-ci est posée"),
        ("NEW", "Précomposer dans une compo à part", "Range les calques choisis dans une vraie compo, posée à leur place"),
        ("MAKE", "Convertir en compo", "Le dossier devient une compo à part, qui peut resservir ailleurs"),
        ("PLAIN", "Convertir en dossier", "Ce calque devient un dossier ordinaire, sans lien. La compo d'origine reste dans le projet")])
    name: StringProperty(name="Nom", options={"SKIP_SAVE"})
    attributes: EnumProperty(name="Attributs", items=precomp_choix.CHOICES, options={"SKIP_SAVE"})
    fit: BoolProperty(name="Régler la durée sur celle des calques choisis", description="La compo commence au premier calque et dure ce qu'ils durent. L'image ne change pas", options={"SKIP_SAVE"})
    enter: BoolProperty(name="Ouvrir la nouvelle compo", description="Dans son onglet, tout de suite", options={"SKIP_SAVE"})
    bad: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and hors_saisie.libre(context)

    def invoke(self, context, event):
        if self.do == "NEW" and not self.name:
            n = 1
            while f"Compo {n}" in bpy.data.scenes:
                n += 1
            self.name = f"Compo {n}"
            self.bad = precomp_choix.why(dossier.items([o for o in T().layers(context) if o.select_get()], context.scene))
            return context.window_manager.invoke_props_dialog(self, width=360, title="Précomposer")
        return self.execute(context)

    def draw(self, context):
        if self.do == "NEW":
            precomp_choix.draw(self, self.layout)

    def execute(self, context):
        t, scene, k = T(), context.scene, use(context)
        if self.do == "PLACE":
            s = bpy.data.scenes.get(self.name)
            if s is None or not s.get("ak_compo"):
                self.report({"WARNING"}, "Seule une compo se pose dans une autre")
                return {"CANCELLED"}
            k = cl.place(context, s)
            if k is None:
                self.report({"WARNING"}, comp_lu.said_loop(s))
                return {"CANCELLED"}
            say(self, k)
        elif self.do == "BACK":
            s = back(scene)
            if s is None:
                self.report({"INFO"}, "Cette compo n'est posée dans aucune autre")
                return {"CANCELLED"}
            go(context, s)
        elif self.do in {"NEW", "MAKE"}:
            c = dossiers_lus.chosen(context)
            if self.do == "NEW":
                L = dossier.items(decor_marques.sans(self, [o for o in t.layers(context) if o.select_get()]), scene)
                if not L:
                    self.report({"INFO"}, "Choisir d'abord des calques")
                    return {"CANCELLED"}
                c = precomp_choix.run(self, context, L)
                if c is None:
                    return {"CANCELLED"}
            elif c is None or k is not None:
                self.report({"INFO"}, "Choisir d'abord un dossier")
                return {"CANCELLED"}
            else:
                precomp_choix.convert(self, context, c)
            c.ak_ouvert = False
            folders.focus(context, c)
            if self.enter:
                cl.open_up(context, dossier.ctl(c))
        elif k is None:
            self.report({"INFO"}, "Choisir d'abord une compo posée")
            return {"CANCELLED"}
        elif self.do == "OPEN":
            cl.open_up(context, k)
        else:
            c = cl.free(scene, k)
            folders.focus(context, c)
        t.refresh_visibility(context.scene)
        t.redraw()
        cl.paid()
        return {"FINISHED"}


def say(op, k):
    """Dit comment la compo se montre, quand ce n'est pas comme d'habitude"""
    if filmed.on(k):
        op.report({"INFO"}, f"« {cl.comp_of(k).name} » se montre par sa caméra, avec ses lumières")


def go(context, s):
    cl.settle(context.scene)
    cl.settle(s)
    context.window.scene = s
    T().redraw()


class AK_MT_comps(bpy.types.Menu):
    bl_idname = "AK_MT_comps"
    bl_label = "Ajouter une compo"

    def draw(self, context):
        l = self.layout
        L = [s for s in comps() if not comp_lu.loops(context.scene, s)]
        for s in L:
            b = l.operator("nemo_kit.comp", text=s.name, icon="SEQUENCE", translate=False)
            b.do, b.name = "PLACE", s.name
        if not L:
            l.label(text="Aucune autre compo à ajouter")


def in_menu(l, context, c):
    """Dans le menu d'un dossier"""
    if comp_lu.shown(c):
        l.operator("nemo_kit.comp", text="Ouvrir la compo").do = "OPEN"
        l.operator("nemo_kit.unprecompose", text="Défaire la précomposition")
        l.operator("nemo_kit.comp", text="Convertir en dossier").do = "PLAIN"
    else:
        l.operator("nemo_kit.comp", text="Convertir en compo").do = "MAKE"


classes = (AK_OT_comp, AK_MT_comps)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
