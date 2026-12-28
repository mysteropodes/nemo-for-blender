"""Le petit panneau des brosses, sous la main : les favorites et les dernières prises. Le volet complet est dans brosses_vitrine.py, l'atelier dans brosses_atelier.py"""
import bpy
import bpy.utils.previews
import numpy as np
from bpy.props import EnumProperty, StringProperty
from . import anim2d, brosse_texture, brosse_trait as bt, brosses, bucket
from .reperes import T, in_comp
from .traits_pose import plane

_pics, _seen = None, {}
W, H = 160, 160


def icon(n, v):
    """Le petit dessin d'une brosse, refait seulement quand ses réglages changent"""
    k = tuple(v.values())
    if n not in _pics or _seen.get(n) != k:
        p = _pics[n] if n in _pics else _pics.new(n)
        im = bt.apercu(v, W, H, image=brosse_texture.apercu(v))[::-1]
        px = np.empty((H, W, 4), np.float32)
        px[..., :3], px[..., 3] = .92 * im[..., None], im      # couleur déjà multipliée par la transparence, comme Blender l'attend
        p.image_size = (W, H)
        p.image_pixels_float = px.ravel()
        p.icon_size = (32, 32)
        p.icon_pixels_float = px[::W // 32, ::W // 32].ravel()[:4096]
        _seen[n] = k
    return _pics[n].icon_id


def vu(n):
    """Son petit dessin est-il déjà fait ?"""
    return _pics is not None and n in _seen


def ready(context):
    return in_comp(context.scene) and anim2d.drawn(context.object) and context.mode == "PAINT_GREASE_PENCIL"


class AK_OT_brosse(bpy.types.Operator):
    bl_idname = "nemo_kit.brosse"
    bl_label = "Brosse"
    bl_options = {"REGISTER", "UNDO", "INTERNAL"}
    do: EnumProperty(items=[("PICK", "Prendre", ""), ("SAVE", "Garder", ""), ("DROP", "Supprimer", ""), ("BACK", "Revenir au modèle", ""), ("GIVE", "Donner aux traits", "")])
    name: StringProperty()

    @classmethod
    def description(cls, context, p):
        return {"PICK": "Dessiner avec cette brosse", "SAVE": "Garder ces réglages comme une nouvelle brosse", "DROP": "Supprimer cette brosse de la liste. Les traits déjà dessinés restent",
                "BACK": "Retrouver les réglages d'avant", "GIVE": "Refaire les traits choisis avec cette brosse ; sans choix, tous ceux du dessin affiché"}[p.do]

    def invoke(self, context, event):
        if self.do != "SAVE":
            return self.execute(context)
        b = brosses.held()
        self.name = b.nom if brosses.mine(b.nom) else b.nom + " perso"
        return context.window_manager.invoke_props_dialog(self, width=260, title="Garder cette brosse", confirm_text="Garder")

    def draw(self, context):
        self.layout.prop(self, "name", text="Nom")

    def execute(self, context):
        b = brosses.held()
        if self.do == "PICK":
            brosses.pick(self.name)
            brosses.choix.first("rec", self.name)
        elif self.do == "BACK":
            brosses.pick(b.nom)
        elif self.do == "DROP":
            brosses.drop(self.name or b.nom)
        elif self.do == "SAVE":
            brosses.save(self.name)
        else:
            return self.give(context)
        for a in context.screen.areas if context.screen else ():
            a.tag_redraw()
        return {"CANCELLED"}                            # rien n'a changé dans le projet : pas d'étape à annuler

    def give(self, context):
        o, s = context.object, context.scene
        dr = bucket.shown(o.data.layers.active, s.frame_current) if anim2d.drawn(o) and o.data.layers.active else None
        if dr is None or not brosses.on():
            self.report({"WARNING"}, "Choisir une brosse et un dessin")
            return {"CANCELLED"}
        rows = [i for i, st in enumerate(dr.strokes) if st.select] or list(range(len(dr.strokes)))
        go, home = plane(o, s)
        n = brosses.dress(dr, rows, go, home, abs(o.matrix_world.to_2x2().determinant()) ** .5 * brosses.traits_pose.PX)
        anim2d.touch(o)
        self.report({"INFO"}, f"{n} traits refaits avec cette brosse" if n else "Aucun trait à refaire")
        return {"FINISHED"} if n else {"CANCELLED"}


def quick():
    """Celles qu'on a sous la main : les favorites, les dernières prises, puis les siennes"""
    d = brosses.choix.all()
    L = dict.fromkeys((brosses.PLAIN, *d["fav"], *d["rec"], brosses.held().nom, *brosses.store()))
    return [n for n in L if n == brosses.PLAIN or n in brosses.every()][:12]


def panel(lay, context):
    b, L, brush = brosses.held(), brosses.every(), brosses._brush()
    if brush:
        r = lay.row(align=True)
        r.prop(b, "taille", text="Taille", slider=True)
        r.prop(b, "force", slider=True)
    g = lay.grid_flow(row_major=True, columns=3, even_columns=True, even_rows=True, align=True)
    for n in quick():
        c = g.box().column(align=True)
        c.template_icon(icon(n, L.get(n, bt.DE_BASE)), scale=2.6)
        q = c.operator("nemo_kit.brosse", text=n, depress=b.nom == n, translate=not brosses.mine(n))
        q.do, q.name = "PICK", n
    r = lay.row(align=True)
    q = r.operator("nemo_kit.brosse_range", text="Toutes les brosses", icon="LONGDISPLAY")
    q.do = "ALL"
    if brosses.on():
        r.operator("nemo_kit.brosse_range", text="Modifier…", icon="OPTIONS").do = "EDIT"
        if anim2d.drawn(context.object):
            lay.operator("nemo_kit.brosse", text="Donner aux traits choisis").do = "GIVE"


class AK_PT_brosses(bpy.types.Panel):
    "Les brosses du dessin"
    bl_idname = "AK_PT_brosses"
    bl_label = "Brosses"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_ui_units_x = 15

    def draw(self, context):
        self.layout.use_property_decorate = False
        panel(self.layout, context)


class AK_OT_brosses_open(bpy.types.Operator):
    "Choisir et régler la brosse du dessin"
    bl_idname = "nemo_kit.brosses_open"
    bl_label = "Brosses"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def execute(self, context):
        bpy.ops.wm.call_panel(name="AK_PT_brosses", keep_open=True)
        return {"FINISHED"}


def options(lay, context):
    """La ligne des Propriétés, sous la couleur du pinceau"""
    b = brosses.held()
    r = lay.row(align=True)
    r.label(text="Brosse")
    r.operator("nemo_kit.brosses_open", text=b.nom, icon_value=icon(b.nom, brosses.values()), translate=not brosses.mine(b.nom))
    if brosses.on():
        r.operator("nemo_kit.brosse_range", text="", icon="OPTIONS").do = "EDIT"


FIND = [("Brosses du dessin", "Brush, pinceau, encre, plume, crayon, éclaboussures, taper, bristle", "nemo_kit.brosses_open", {}, 0),
        ("Donner la brosse aux traits choisis", "Apply brush to strokes, restyle", "nemo_kit.brosse", {"do": "GIVE"}, 0)]
classes = (AK_OT_brosse, AK_PT_brosses, AK_OT_brosses_open)


def register():
    global _pics
    _pics = bpy.utils.previews.new()
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    global _pics
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    bpy.utils.previews.remove(_pics)
    _pics = None
    _seen.clear()
