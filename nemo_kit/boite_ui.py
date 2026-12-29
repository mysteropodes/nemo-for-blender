"""L'effet Boîte : le bouton du volet Texte, la grille des modèles en images, les arrivées et les départs, et ses groupes de réglages"""
import os
import bpy
import bpy.utils.previews
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import boite_anim as anim, boite_pose, boite_table as t, fx, fx_choisis, fx_groupes_ui, fx_pile, lettres, lettres_choisies as choisies, text_range_ui
from .boite_modeles import MODELS
from .fx_cartes import blank
from .panes import show_controls
from .reperes import T, in_comp

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "boites")
_pics, _items = [None], []
SIGN = {"BOX": "MESH_PLANE", "IN": "TRIA_RIGHT", "OUT": "TRIA_LEFT"}


def here(context, i):
    o = context.object
    return o if o and any(n == i and k == t.KIND for n, k, _on in fx_pile.stack(o)) else None


# ---------------------------------------------------------------- les modèles
def model(o, i, name):
    """Pose un modèle ; les réglages qui ont des clés restent"""
    boite_pose.dress(o, i, name, {c.data_path for c in T().curves_of(o)})
    fx.rebuild(o)


def pictures(_self=None, _context=None):
    """Les modèles et leur image, pour la grille"""
    if not _items:
        L = _pics[0]
        for n, (key, (name, _v)) in enumerate(MODELS.items()):
            f = os.path.join(HERE, f"{n:02}.webp")
            icon = L.load(key, f, "IMAGE").icon_id if L is not None and os.path.exists(f) else 0
            _items.append((key, name, "", icon, n))
    return _items


def _now(i):
    def get(_wm):
        o = bpy.context.object
        name = o.get(fx_pile.prop(i, "modele"), "") if o else ""
        return list(MODELS).index(name) if name in MODELS else 0
    return get


def _pick(i):
    def put(_wm, n):
        o = here(bpy.context, i)
        if o is not None:
            model(o, i, list(MODELS)[n])
            fx_choisis.put("boite", list(MODELS)[n])
            T().redraw()
            bpy.ops.ed.undo_push(message="Modèle de boîte")
    return put


# ---------------------------------------------------------------- la poser
def picked(context, o):
    """(1 par lettre ou 2 par mot, « lesquels ») des lettres choisies pendant l'écriture, puis referme l'écriture. None sans rien de choisi"""
    if choisies.editing(context) is None or not o.data.has_selection:
        return None
    which, was = choisies.chosen(o)
    body = o.data.body
    bpy.ops.object.mode_set(mode="OBJECT")
    o.data.materials.pop(index=len(o.data.materials) - 1)
    lettres.put(o, was)
    which = {n for n in which if n < len(body) and not body[n].isspace()}
    if not which:
        return None
    words, n = {}, 0                                    # mot → ses lettres
    for k, c in enumerate(body):
        if c.isspace():
            n += k > 0 and not body[k - 1].isspace()
        else:
            words.setdefault(n, set()).add(k)
    touched = [w for w, L in words.items() if L & which]
    if all(words[w] <= which for w in touched):
        return 2, spelled(w + 1 for w in touched)
    rank = {k: r for r, k in enumerate((k for k, c in enumerate(body) if not c.isspace()), 1)}
    return 3, spelled(rank[k] for k in which)


def spelled(L):
    """« 2, 4-6 »"""
    out = []
    for n in sorted(L):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


class AK_OT_box(bpy.types.Operator):
    "Une boîte derrière ce texte. Pendant l'écriture : derrière les mots ou les lettres choisis"
    bl_idname = "nemo_kit.box"
    bl_label = "Boîte"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"SKIP_SAVE", "HIDDEN"})     # une boîte déjà posée : seulement changer les mots qu'elle encadre

    @classmethod
    def poll(cls, context):
        o = context.object
        return in_comp(context.scene) and o is not None and o.type == "FONT"

    def execute(self, context):
        L = [o for o in context.selected_objects if o.type == "FONT"] or [context.object]
        for o in L:
            aim = picked(context, o)
            i = self.i if self.i and here(context, self.i) else fx.add(context, o, t.KIND)
            if i is None:
                self.report({"WARNING"}, f"{o.name} a déjà {fx.SLOTS} effets")
                continue
            if not self.i:
                last = fx_choisis.all_().get("boite")
                model(o, i, last if last in MODELS else next(iter(MODELS)))
            if aim:
                o[fx_pile.prop(i, "par")], o[fx_pile.prop(i, "lesquels")], o[fx_pile.prop(i, "reunir")] = float(aim[0]), aim[1], 1.0
                fx.rebuild(o)
        if not self.i:
            fx_choisis.used(t.KIND)
        show_controls(context)
        T().redraw()
        return {"FINISHED"}


class AK_OT_box_anim(bpy.types.Operator):
    "Poser les clés à partir de la tête de lecture"
    bl_idname = "nemo_kit.box_anim"
    bl_label = "Animer la boîte"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(options={"HIDDEN"})
    out: bpy.props.BoolProperty(options={"HIDDEN"})
    way: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, _event):
        i, out = self.i, self.out
        if self.way:
            return self.execute(context)

        def draw(menu, _context):
            for n, (k, name) in enumerate(anim.names(out)):
                if n == len(t.FACONS):
                    menu.layout.separator()
                b = menu.layout.operator("nemo_kit.box_anim", text=name)
                b.i, b.out, b.way = i, out, k
        context.window_manager.popup_menu(draw, title="Faire partir la boîte" if out else "Faire arriver la boîte")
        return {"INTERFACE"}

    def execute(self, context):
        o = here(context, self.i)
        if o is None or self.way not in dict(anim.names(self.out)):
            return {"CANCELLED"}
        (anim.leave if self.out else anim.arrive)(context, o, self.i, self.way)
        return {"FINISHED"}


# ---------------------------------------------------------------- les volets
def button(l, context):
    """Dans les volets Boîte et Caractère"""
    o = context.object
    l.operator("nemo_kit.box", text="Boîte sur les lettres choisies" if choisies.editing(context) and o.data.has_selection else "Ajouter une boîte", icon=SIGN["BOX"])
    l.operator("nemo_kit.underline", text="Souligner les lettres choisies" if choisies.editing(context) and o.data.has_selection else "Souligner", icon="UNDERLINE")
    l.operator("nemo_kit.write_text", icon="GREASEPENCIL")


def head(c, context, o, i, on=None):
    """L'image du modèle, qui ouvre la grille, et les deux boutons d'animation. on : la boîte est allumée ou non, dans le volet Boîte seulement"""
    s = c.split(factor=.34)
    s.template_icon_view(context.window_manager, f"ak_boite_{i}", show_labels=True, scale=3.4, scale_popup=5)
    r = s.column(align=True)
    q = r.row(align=True)
    q.label(text=MODELS.get(o.get(fx_pile.prop(i, "modele")), ("Modèle",))[0])
    if on is not None:
        for do, icon in (("TOGGLE", "HIDE_OFF" if on else "HIDE_ON"), ("REMOVE", "X")):
            b = q.operator("nemo_kit.fx_edit", text="", icon=icon, emboss=False)
            b.do, b.i = do, i
    for out, text in ((False, "Faire arriver…"), (True, "Faire partir…")):
        b = r.operator("nemo_kit.box_anim", text=text, icon=SIGN["OUT" if out else "IN"])
        b.i, b.out, b.way = i, out, ""


def draw(c, o, i, shown, lines):
    """La carte de l'effet. shown : les réglages utiles en ce moment ; lines([réglages]) dessine leurs lignes"""
    context = bpy.context
    head(c, context, o, i)

    def before(g):
        if g == "bpar" and choisies.editing(context) and o.data.has_selection:
            blank(c, "").operator("nemo_kit.box", text="Sur les lettres choisies").i = i
    fx_groupes_ui.draw(c, o, i, t.KIND, shown, lines, before=before)


class AK_PT_boite(text_range_ui._Text):
    bl_label = "Boîte"
    bl_order = 20

    def draw(self, context):
        o, l = context.object, self.layout
        if o is None or o.type != "FONT" or not (o.select_get() or choisies.editing(context)):
            c = l.column()
            c.enabled = False
            c.label(text="Sélectionner un calque texte")
            return
        for i, kind, on in fx_pile.stack(o):
            if kind == t.KIND:
                head(l, context, o, i, on)
        button(l, context)


classes = (AK_OT_box, AK_OT_box_anim, *text_range_ui._both(AK_PT_boite))


def register():
    _pics[0] = bpy.utils.previews.new()
    for c in classes:
        bpy.utils.register_class(c)
    for i in range(1, fx.SLOTS + 1):
        setattr(bpy.types.WindowManager, f"ak_boite_{i}", EnumProperty(name="Modèle de boîte", description="Changer de modèle", items=pictures, get=_now(i), set=_pick(i), options={"SKIP_SAVE"}))


def unregister():
    for i in range(1, fx.SLOTS + 1):
        delattr(bpy.types.WindowManager, f"ak_boite_{i}")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    _items.clear()
    bpy.utils.previews.remove(_pics[0])
    _pics[0] = None
