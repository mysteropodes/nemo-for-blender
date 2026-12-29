"""Les animateurs de texte : commandes, menus et volet"""
import bpy
from bpy.props import EnumProperty, IntProperty
from . import axes_ui, fx, fx_pile
from .reperes import T, in_comp
from .text_lu import AXES, KIND, PROPS, RANGE, SPEC, SUITE, WIG, get, shown, used
from .text_prets import GROUPS, PRESETS, animate, set_use
from .text_range import SHAPES, animators
from .text_suivi import BY


class AK_OT_animate_text(bpy.types.Operator):
    "Texte animé lettre par lettre, mot par mot ou ligne par ligne. Reprend les calques texte sélectionnés, ou en crée un"
    bl_idname = "nemo_kit.animate_text"
    bl_label = "Texte animé"
    bl_options = {"REGISTER", "UNDO"}
    style: EnumProperty(name="Style", items=[(k, v[0], "") for k, v in PRESETS.items()])
    by: EnumProperty(name="Selon", items=[("AUTO", "Comme dans le panneau", ""), ("0", BY[0], ""), ("1", BY[1], ""), ("2", BY[2], "")], options={"SKIP_SAVE"})
    out: EnumProperty(name="Sens", items=[("AUTO", "Comme dans le panneau", ""), ("IN", "Apparition", ""), ("OUT", "Disparition", "")], options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return f"{PRESETS[p.style][0]} : pose un animateur et ses clés à partir de la tête de lecture"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene)

    def execute(self, context):
        wm, objs = context.window_manager, [o for o in context.selected_objects if o.type == "FONT" and o.get("ak_calque") and not o.hide_select]
        if not objs:
            bpy.ops.nemo_kit.add_layer(kind="TEXT")
            objs = [context.object]
        by, out = int(wm.ak_txt_by if self.by == "AUTO" else self.by), (wm.ak_txt_out if self.out == "AUTO" else self.out) == "OUT"
        axes = [k for k in AXES if len(PRESETS[self.style]) > 2 and k in PRESETS[self.style][2]]
        for o in objs:
            if any(not axes_ui.possible(o.data.font, AXES[k]) for k in axes):       # rien ne bougerait : on le dit, et le texte reste comme il était
                self.report({"WARNING"}, f"{o.name} : cette animation demande une police variable, ou une police de Google Fonts qui a plusieurs graisses")
            elif animate(context, o, self.style, by, out) is None:
                self.report({"WARNING"}, f"{o.name} : plus assez de place pour cette animation, un calque a {fx.SLOTS} effets au plus")
            else:
                self.axe(o, *axes)
        show(context)
        return {"FINISHED"}

    def axe(self, o, *cles):
        """Une propriété qui demande une police variable : son axe se règle aussitôt, si la police l'a"""
        for k in cles:
            dit = axes_ui.demande(o, AXES[k])
            if dit:
                self.report({"WARNING"}, f"{o.name} : {dit}")


class AK_OT_animator(bpy.types.Operator):
    "Animateur de texte"
    bl_idname = "nemo_kit.animator"
    bl_label = "Animateur de texte"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("NEW", "Ajouter un animateur", ""), ("PROP", "Ajouter cette propriété", ""), ("UNPROP", "Enlever cette propriété", ""), ("BY", "Selon", ""), ("SHAPE", "Forme du sélecteur", ""),
                            ("SEL", "Plage ou tremblement", ""), ("RAND", "Ordre mélangé", "Prendre les lettres dans le désordre"), ("SEED", "Autre tirage", "Mélanger autrement")])
    i: IntProperty()
    key: bpy.props.StringProperty()
    n: IntProperty()

    @classmethod
    def description(cls, context, p):
        q = p.bl_rna.properties["do"].enum_items[p.do]
        return q.description or (f"{SPEC[p.key][1]} : {q.name.lower()}" if p.key in SPEC else q.name)

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == "FONT" and bool(context.object.get("ak_calque"))

    def execute(self, context):
        o, i, t = context.object, self.i, T()
        if self.do == "NEW":
            i = fx.add(context, o, KIND)
            if i is None:
                self.report({"WARNING"}, f"{o.name} a déjà {fx.SLOTS} effets")
                return {"CANCELLED"}
            set_use(o, i, [self.key] if self.key else [])
            show(context)
        elif not any(s[0] == i for s in animators(o)):
            return {"CANCELLED"}
        elif self.do == "PROP":
            set_use(o, i, used(o, i) + [self.key])
        elif self.do == "UNPROP":
            from .courbes import _drop
            if o.animation_data and o.animation_data.action:
                for k in (self.key, *SUITE.get(self.key, ())):
                    _drop(o, fx_pile.path(i, k))
            set_use(o, i, [k for k in used(o, i) if k != self.key])
        elif self.do == "SEED":
            o[f"fx{i}_seed"] = int(get(o, i, "seed", 1)) + 1
        else:
            k = {"BY": "by", "SHAPE": "shape", "SEL": "sel", "RAND": "rand"}[self.do]
            o[f"fx{i}_{k}"] = self.n
        fx.save(o, fx_pile.stack(o))
        if self.do in ("NEW", "PROP") and self.key in AXES:
            AK_OT_animate_text.axe(self, o, self.key)
        if t:
            if self.do in ("NEW", "PROP") and self.key:
                t.show(o, set(t.shown(o)) | {fx_pile.path(i, self.key)})
            t.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- panneau
def show(context):
    from . import panes
    panes.show(context, "Texte", "R")


def _menus():
    """Forme et propriétés à ajouter : un menu par emplacement d'effet, puisque un menu ne sait pas d'où on l'ouvre"""
    def pair(i):
        def forms(self, context):
            for n, name in enumerate(SHAPES):
                b = self.layout.operator("nemo_kit.animator", text=name)
                b.do, b.i, b.n = "SHAPE", i, n

        def props(self, context):
            for k in PROPS:
                if context.object and k not in used(context.object, i) and (k not in AXES or axes_ui.possible(context.object.data.font, AXES[k])):
                    b = self.layout.operator("nemo_kit.animator", text=SPEC[k][1])
                    b.do, b.i, b.key = "PROP", i, k
        return [type(f"AK_MT_txt_{w}{i}", (bpy.types.Menu,), {"bl_idname": f"AK_MT_txt_{w}{i}", "bl_label": label, "draw": f}) for w, label, f in (("shape", "Forme", forms), ("prop", "Propriété", props))]
    return [m for i in range(1, fx.SLOTS + 1) for m in pair(i)]


def slider(c, o, i, q, t, gone=False, kind=KIND):
    p, j = fx_pile.path(i, q[0]), [x[0] for x in fx.FX[kind][3]].index(q[0])
    r = c.row(align=True)
    on = bool(t and t.curves_for(o, p))
    r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=on, depress=on).path = p
    s = r.split(factor=.5, align=True)
    s.label(text=q[1])
    s.prop(o, f"ak_{'c' if q[2] == fx.C else 'f'}{i}_{j}", text="")
    if gone:
        b = r.operator("nemo_kit.animator", text="", icon="X", emboss=False)
        b.do, b.i, b.key = "UNPROP", i, q[0]


def choice(l, i, do, names, now):
    r = l.row(align=True)
    for n, name in enumerate(names):
        b = r.operator("nemo_kit.animator", text=name, depress=n == now)
        b.do, b.i, b.n = do, i, n


class _Text:
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Texte"

    @classmethod
    def poll(cls, context):
        from . import docking
        return (context.area.type == "VIEW_3D" or docking.here(cls, context)) and in_comp(context.scene)


class AK_PT_text_presets(_Text):
    bl_label = "Animer un texte"
    bl_order = 20

    def draw_header_preset(self, context):
        from . import floating
        if context.area.type == "NLA_EDITOR":
            floating.button(self.layout, context, "R")

    def draw(self, context):
        l, wm = self.layout, context.window_manager
        l.row(align=True).prop(wm, "ak_txt_out", expand=True)
        l.row(align=True).prop(wm, "ak_txt_by", expand=True)
        l.prop(wm, "ak_txt_rayon", text="")
        g = l.grid_flow(columns=2, even_columns=True, align=True)
        for k in GROUPS[int(wm.ak_txt_rayon)][1]:
            g.operator("nemo_kit.animate_text", text=PRESETS[k][0]).style = k


class AK_PT_animators(_Text):
    bl_label = "Animateurs"
    bl_order = 21

    def draw(self, context):
        o, l, t = context.object, self.layout, T()
        if o is None or o.type != "FONT" or not o.select_get():
            c = l.column(align=True)
            c.enabled = False
            c.label(text="Sélectionner un calque texte")
            c.label(text="pour voir ses animateurs.")
            return
        l.label(text=o.name, icon="FONT_DATA")
        for n, (i, _kind, on) in enumerate(animators(o)):
            box = l.box().column(align=True)
            r = box.row(align=True)
            b = r.operator("nemo_kit.fx_edit", text="", icon="HIDE_OFF" if on else "HIDE_ON", emboss=False)
            b.do, b.i = "TOGGLE", i
            r.label(text=f"Animateur {n + 1}")
            b = r.operator("nemo_kit.fx_edit", text="", icon="X", emboss=False)
            b.do, b.i = "REMOVE", i
            c = box.column(align=True)
            c.active = on
            choice(c, i, "BY", BY, get(o, i, "by"))
            choice(c, i, "SEL", ("Plage", "Tremblement"), get(o, i, "sel"))
            r = c.row(align=True)
            s = r.split(factor=.38, align=True)
            s.label(text="Forme")
            s.menu(f"AK_MT_txt_shape{i}", text=SHAPES[int(get(o, i, "shape"))])
            b = r.operator("nemo_kit.animator", text="", icon="SORTSIZE" if not get(o, i, "rand") else "MOD_NOISE", depress=bool(get(o, i, "rand")))
            b.do, b.i, b.n = "RAND", i, 0 if get(o, i, "rand") else 1
            if get(o, i, "rand") or get(o, i, "sel"):
                b = r.operator("nemo_kit.animator", text="", icon="FILE_REFRESH")
                b.do, b.i = "SEED", i
            for q in shown(o, i):
                if q[0] in RANGE + WIG:
                    slider(c, o, i, q, t)
            c.separator()
            for k in used(o, i):
                slider(c, o, i, SPEC[k], t, True)
                for q in SUITE.get(k, ()):
                    slider(c, o, i, SPEC[q], t)
            if len(used(o, i)) < len(PROPS):
                c.menu(f"AK_MT_txt_prop{i}", text="Ajouter une propriété", icon="ADD")
        b = l.operator("nemo_kit.animator", text="Ajouter un animateur", icon="ADD")
        b.do, b.key = "NEW", "t_y"


def _both(c):
    """Colonne de droite, et volet N des vues 3D"""
    return [type(c.__name__ + end, (c, bpy.types.Panel), {"bl_label": c.bl_label, "bl_idname": c.__name__ + end, **more}) for end, more in (("", {}), ("_3d", {"bl_space_type": "VIEW_3D", "bl_category": "Texte"}))]


classes = (AK_OT_animate_text, AK_OT_animator, *_menus(), *_both(AK_PT_text_presets), *_both(AK_PT_animators))


def register():
    bpy.types.WindowManager.ak_txt_rayon = EnumProperty(name="Famille", description="Les animations à montrer", items=[(str(n), v, "") for n, (v, _keys) in enumerate(GROUPS)])
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    del bpy.types.WindowManager.ak_txt_rayon
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
