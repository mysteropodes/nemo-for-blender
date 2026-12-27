"""Les gestes d'une scène 3D dans une compo (decor.py) : la montrer, l'ouvrir depuis la 3D dans une compo toute neuve, régler sa profondeur, l'enlever."""
import bpy
from bpy.props import EnumProperty, StringProperty
from . import comp, decor, decor_marques, units
from .decor_marques import MARQUE, PROF
from .reperes import T, in_comp, space3d
from .ui import _both, _P

UNDO = {"REGISTER", "UNDO"}
decor_couleurs = {"SCENE": "De la scène 3D", "COMP": "De la compo"}


def neuve(s):
    """Une compo faite pour cette scène : même format, même cadence, même durée"""
    r = s.render
    fps = r.fps / r.fps_base
    c = bpy.data.scenes.new("Compo")
    comp.setup(c, r.resolution_x, r.resolution_y, fps, (s.frame_end + 1 - s.frame_start) / fps, comp.GREY, "2D", s.frame_start)
    c.ak_timeline = True
    return c


class AK_OT_decor(bpy.types.Operator):
    "Scène 3D dans une compo"
    bl_idname = "nemo_kit.decor"
    bl_label = "Scène 3D dans la compo"
    bl_options = UNDO
    do: EnumProperty(items=[
        ("PLACE", "Ajouter à la compo", "Montre cette scène 3D dans la compo, par sa caméra, avec ses lumières. Ses objets cachent les calques placés derrière eux"),
        ("NEW", "Voir dans Motion", "Crée une compo au format de cette scène et l'y montre, prête à recevoir des calques"),
        ("OPEN", "Ouvrir la scène 3D", "Pour la modifier. La compo suit"),
        ("DEPTH", "Juste derrière le sujet", "Place les calques derrière ce qui tient le plus de place à l'image en cours"),
        ("SCENE", "De la scène 3D", "La compo prend les couleurs de la scène 3D : l'image 3D est celle de Blender, mais les calques changent de couleur"),
        ("COMP", "De la compo", "Les calques gardent leurs couleurs exactes : un blanc reste blanc. L'image 3D n'a plus tout à fait les couleurs de son rendu dans Blender"),
        ("OFF", "Retirer la scène 3D", "La compo retrouve sa caméra, son fond et ses couleurs. La scène reste dans le projet")])
    scene: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def execute(self, context):
        c = context.scene
        if self.do in {"PLACE", "NEW"}:
            return self.montre(context, bpy.data.scenes.get(self.scene) if self.scene else next(iter(decor.scenes()), None) if in_comp(c) else c)
        s, k = c.get(MARQUE), decor_marques.du(c)
        if k is None:
            self.report({"WARNING"}, "Cette compo ne montre pas de scène 3D")
            return {"CANCELLED"}
        if self.do == "OFF":
            decor.enlever(c, k)
        elif self.do in {"SCENE", "COMP"}:
            decor.couleurs(c, k, self.do == "COMP")
        elif not isinstance(s, bpy.types.Scene) or s.camera is None:
            self.report({"WARNING"}, "La scène 3D n'est plus dans le projet, ou n'a plus de caméra")
            return {"CANCELLED"}
        elif self.do == "OPEN":
            return self.ouvre(context, s)
        else:
            k[PROF] = decor.profondeur(c, s)
            k.update_tag()
        if T():
            T().redraw()
        return {"FINISHED"}

    def montre(self, context, s):
        non = decor.refus(s)
        if non:
            self.report({"WARNING"}, non)
            return {"CANCELLED"}
        c = context.scene
        if self.do == "NEW" or not in_comp(c):
            c = neuve(s)
            if context.window:
                context.window.scene = c
        decor.poser(c, s)
        if units.space() is None:
            if not bpy.app.background:
                bpy.ops.nemo_kit.start("INVOKE_DEFAULT")
        elif context.window and not units.at_space(context.window.workspace):
            bpy.ops.nemo_kit.open_space(name=units.SPACE)
        if T():
            T().redraw()
        autres = "" if decor_marques.du(c).get(decor.COULEURS) else decor.change_couleurs(c, s)
        if autres:
            self.report({"WARNING"}, f"« {s.name} » apporte ses couleurs ({autres}) : celles des calques changent. Pour les garder, choisir « De la compo » sous Couleurs, dans le panneau Scène 3D")
            return {"FINISHED"}
        self.report({"INFO"}, f"« {s.name} » se montre dans la compo, vue par sa caméra. La profondeur des calques se règle dans le panneau Scène 3D")
        return {"FINISHED"}

    def ouvre(self, context, s):
        w, fen, nom = space3d(), context.window, s.name
        if w is None or w == fen.workspace:
            fen.scene = s
            return {"FINISHED"}
        fen.workspace = w

        def suite():                                    # Blender change d'onglet après coup, et y remet la scène qu'il montrait
            if fen in bpy.context.window_manager.windows[:] and fen.workspace == w and nom in bpy.data.scenes:
                fen.scene = bpy.data.scenes[nom]
        bpy.app.timers.register(suite, first_interval=.1)
        return {"FINISHED"}


class AK_MT_decor(bpy.types.Menu):
    bl_idname = "AK_MT_decor"
    bl_label = "Montrer une scène 3D"

    def draw(self, context):
        l, L = self.layout, decor.scenes()
        for s in L:
            b = l.operator("nemo_kit.decor", text=s.name, icon="CHECKMARK" if s == context.scene.get(MARQUE) else "SCENE_DATA", translate=False)
            b.do, b.scene = "PLACE", s.name
        if not L:
            l.label(text="Aucune scène 3D dans ce projet")
        if MARQUE in context.scene:
            l.separator()
            l.operator("nemo_kit.decor", text="Retirer la scène 3D").do = "OFF"


class AK_PT_decor(_P):
    bl_label = "Scène 3D"
    bl_order = 0

    @classmethod
    def shown(cls, context):
        return MARQUE in context.scene if in_comp(context.scene) else context.area.type == "VIEW_3D"

    def draw(self, context):
        c, l = context.scene, self.layout
        if not in_comp(c):
            l.operator("nemo_kit.decor", text="Voir dans Motion", icon="SEQUENCE").do = "NEW"
            return
        k, s = decor_marques.du(c), c.get(MARQUE)
        if k is None:
            return
        if isinstance(s, bpy.types.Scene):
            l.menu("AK_MT_decor", text=s.name, translate=False, icon="FILE_REFRESH")
        l.prop(k, f'["{PROF}"]', text="Profondeur des calques")
        l.operator("nemo_kit.decor", text="Juste derrière le sujet", icon="USER").do = "DEPTH"
        if isinstance(s, bpy.types.Scene) and decor.change_couleurs(c, s):
            l.label(text="Couleurs")
            q = l.row(align=True)
            for do in ("SCENE", "COMP"):
                q.operator("nemo_kit.decor", text=decor_couleurs[do], depress=(do == "COMP") == bool(k.get(decor.COULEURS))).do = do
        q = l.row(align=True)
        if isinstance(s, bpy.types.Scene):
            q.operator("nemo_kit.decor", text="Ouvrir la scène 3D", icon="SCENE_DATA").do = "OPEN"
        q.operator("nemo_kit.decor", text="", icon="X").do = "OFF"


classes = (AK_OT_decor, AK_MT_decor, *_both(AK_PT_decor))


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
