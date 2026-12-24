"""Le volet « Synchro labiale », sous la planche : une case par bouche, la voix à suivre, et la proposition"""
import bpy
from bpy.props import EnumProperty, IntProperty, PointerProperty
from . import anim2d, bouches, cases, docking, planche, planche_vue, reperes
from .reperes import T, in_comp
from .tl_durees import span_of


def layer(context):
    """Le calque de bouches : celui de la planche"""
    o = planche.source(context)
    return o if anim2d.drawn(o) else None


def voice(context):
    """Le calque son à suivre : celui qu'on a choisi, sinon le seul de la compo"""
    s, v = context.scene, context.scene.ak_voix
    L = bouches.voices(s)
    return v if v in L else L[0] if len(L) == 1 else None


def empty():
    """Le fond d'une case sans bouche"""
    p = planche_vue._pics
    if "vide" not in p:
        q, n = p.new("vide"), 8
        q.image_size = n, n
        q.image_pixels_float.foreach_set([.17, .17, .19, 1.0] * n * n)
    return p["vide"]


class AK_PT_bouches(bpy.types.Panel):
    bl_label = "Synchro labiale"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Planche"
    bl_options = {"DEFAULT_CLOSED"}

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene)

    def draw(self, context):
        l, s, o = self.layout, context.scene, layer(context)
        if o is None:
            l.label(text="Choisis le calque des bouches")
            return
        state = planche_vue._state
        if state["of"] != planche_vue.where(context, o) or state["stale"]:
            state["stale"] = True
            planche_vue.ask()
        L = state["cards"] if state["of"] == planche_vue.where(context, o) else []
        have, here = bouches.table(o, L), planche.now(o, L, s)
        if len(have) < 2:
            c = l.column(align=True)
            c.label(text="Va sur le dessin d'une bouche,")
            c.label(text="puis clique sur sa case.")
        g, unit = l.column(align=True), 20 * context.preferences.system.ui_scale
        tall = (context.region.width / unit - 2.2) / 4
        for i in (0, 4):
            row = g.row(align=True)
            for k, name, sound in bouches.ROLES[i:i + 4]:
                c, q = have.get(k), row.column(align=True)
                pic = planche_vue._pics.get(planche_vue.key(c)) if c else None
                q.template_icon((pic or empty()).icon_id, scale=tall)
                p = q.operator("nemo_kit.bouche", text=sound, depress=c is not None and c is here)
                p.do, p.role = "SLOT", k
        l.separator()
        l.prop_search(s, "ak_voix", s, "objects", text="Voix") if len(bouches.voices(s)) > 1 else None
        c = l.column(align=True)
        c.prop(s, "ak_voix_pas")
        c.prop(s, "ak_voix_avance")
        r = l.row()
        r.scale_y = 1.3
        r.operator("nemo_kit.bouche", text="Proposer d'après la voix", icon="PLAY_SOUND").do = "PROPOSE"


class AK_OT_bouche(bpy.types.Operator):
    "Une bouche de la planche de bouches"
    bl_idname = "nemo_kit.bouche"
    bl_label = "Bouche"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[(k, k, "") for k in ("SLOT", "SET", "PROPOSE")], options={"SKIP_SAVE"})
    role: EnumProperty(items=[(k, n, "") for k, n, _s in bouches.ROLES], options={"SKIP_SAVE"})
    TIPS = {"SLOT": "Case vide : le dessin affiché devient cette bouche. Case remplie : cette bouche se pose à l'image courante. Alt : changer la bouche de la case",
            "PROPOSE": "Écouter la voix et poser une suite de bouches, à corriger ensuite. Des cases choisies : seulement ces images"}

    @classmethod
    def description(cls, _c, p):
        return cls.TIPS.get(p.do, cls.__doc__)

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene) and layer(context) is not None

    def invoke(self, context, event):
        if self.do == "SLOT" and event.alt:
            self.do = "SET"
        return self.execute(context)

    def execute(self, context):
        o, s = layer(context), context.scene
        if o.hide_select:
            said, done = "Ce calque est verrouillé", False
        else:
            said, done = self.propose(context, o) if self.do == "PROPOSE" else self.slot(context, o)
        if said:
            self.report({"INFO"}, said)
        if not done:
            return {"CANCELLED"}
        planche_vue._state["stale"] = True
        planche_vue.redraw()
        s.frame_set(s.frame_current)
        for a in reperes.partout(context):
            a.tag_redraw()
        T().redraw()
        return {"FINISHED"}

    def slot(self, context, o):
        f, L = context.scene.frame_current, planche.cards(o)
        c, here = bouches.table(o, L).get(self.role), planche.now(o, L, context.scene)
        if c is not None and self.do == "SLOT":
            return (None, True) if c is not here and planche.put(o, f, o, c) else ("Ce dessin est déjà là", False)
        if here is None:
            return "Va d'abord sur le dessin de cette bouche", False
        n = next(n for k, n, _s in bouches.ROLES if k == self.role)
        bouches.choose(o, self.role, here, bpy.app.translations.pgettext_iface(n))
        return None, True

    def propose(self, context, o):
        s, v = context.scene, voice(context)
        if v is None:
            return "Choisis d'abord la voix à suivre" if bouches.voices(s) else "Importe d'abord une voix : il n'y a pas de son dans cette compo", False
        if len(bouches.table(o)) < 2:
            return "Range d'abord au moins deux bouches : une fermée, une ouverte", False
        a, b = cases.range_of(context)
        if a == b:                                      # pas de cases choisies : toute la voix
            x, y = span_of(v, s)
            a, b = max(s.frame_start, x), min(s.frame_end, y)
        if b <= a:
            return "La voix est en dehors de la compo", False
        try:
            L = bouches.suite(s, v, a, b, s.ak_voix_pas, s.ak_voix_avance)
        except (RuntimeError, OSError, ValueError):
            return "Ce son ne se lit pas", False
        n = bouches.lay(o, L, a, b)
        return f"{n} bouche{'s' * (n > 1)} posée{'s' * (n > 1)}. Écoute, puis corrige à la main", True


classes = (AK_OT_bouche, AK_PT_bouches)
FIND = [("Synchro labiale : proposer d'après la voix", "Lip sync, phonèmes, bouches, parler, dialogue, voix", "nemo_kit.bouche", {"do": "PROPOSE"}, 0)]


def register():
    Sc = bpy.types.Scene
    Sc.ak_voix = PointerProperty(type=bpy.types.Object, name="Voix", description="Le calque son que suivent les bouches", poll=lambda _s, o: bool(o.get("ak_son")))
    Sc.ak_voix_pas = IntProperty(name="Tenir au moins", description="Nombre d'images que dure chaque bouche, au minimum", min=1, max=6, default=2)
    Sc.ak_voix_avance = IntProperty(name="Avance sur le son", description="De combien d'images la bouche précède le son : une ou deux, et elle paraît juste", min=0, max=4, default=1)
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("ak_voix", "ak_voix_pas", "ak_voix_avance"):
        delattr(bpy.types.Scene, n)
