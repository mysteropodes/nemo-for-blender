"""Les cartes d'Options d'effet : une par effet, qu'on replie, éteint ou renomme, et une ligne par réglage.
Une ligne : le chronomètre, le nom, la valeur dans son unité ; et les flèches de clés, seulement quand le réglage est animé. L'expression se demande par le clic droit."""
import re
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import decor_objets, dims, expr_notes, fx, fx_clip, fx_dosage_lu, fx_pile, fx_poignee, fx_table, tl_data, tl_gestes, valeurs_choisies
from .fx import C, CHOICE, FX, I, STILL
from .fx_pile import path, stack
from .fx_unites import FAMILY, SLIDERS, field, name
from .reperes import T, in_comp

ailleurs = []                                           # fonctions : les contrôles d'un calque qui se montrent autrement qu'en cartes (calque Rive)
titres = []                                             # fonctions(ligne, calque, numéro, sorte) : des boutons de plus dans le titre d'une carte
NAME = .44                                              # part du nom sur la ligne ; le reste est au champ


def shut(o, i):
    """La carte est-elle repliée ? À part de la timeline : replier ici n'y cache rien"""
    return f"V{i}" in tl_data.plis(o)


def montres(o):
    """Les effets qui ont une carte : le texte et son tracé ont leur propre volet, « Texte »"""
    dits = {i for f in ailleurs for i in f(o)}
    return [q for q in stack(o) if q[1] not in {"texte", "chemin"} and q[0] not in dits]


def head(l, o, st, menu):
    """En tête du volet : le calque, le nombre d'effets, et de quoi en ajouter un"""
    r, k = l.row(align=True), tl_data.label_icon(tuple(round(v, 3) for v in tl_data.tint_of(o)[:3]))
    a = r.row(align=True)
    a.alignment = "LEFT"
    a.label(text=o.name, translate=False, **({"icon_value": k} if k else {"icon": "LAYER_ACTIVE"}))
    b = r.row(align=True)
    b.alignment = "RIGHT"
    if st:
        n = b.row()
        n.active = False
        n.label(text=f"{len(st)} effets" if len(st) > 1 else "1 effet")
    if menu:
        b.menu(menu, text="", icon="ADD")


def card(l, o, i, kind, on, t, range_=False):
    """Le titre de la carte, avec une poignée si elle peut changer de place ; rend la colonne où mettre ses réglages, None si elle est repliée"""
    c, off = l.box().column(align=True), shut(o, i)
    r = c.row(align=True)
    r.operator("nemo_kit.fx_fold", text="", icon="RIGHTARROW" if off else "DOWNARROW_HLT", emboss=False).i = i
    b = r.operator("nemo_kit.fx_edit", text="", icon="HIDE_OFF" if on else "HIDE_ON", emboss=False)
    b.do, b.i = "TOGGLE", i
    n, lit = r.row(align=True), fx_clip.lit(o, i)
    n.alignment, n.active = "LEFT", on
    if fx_poignee.tenus:                                # pendant le geste, plus de bouton : sa bulle d'aide cacherait les cartes
        n.separator(factor=2)                           # le nom reste où il était
        n.label(text=fx_pile.title(o, i, kind), translate=False)
    else:
        n.operator("nemo_kit.fx_pick", text=fx_pile.title(o, i, kind), emboss=lit, depress=lit, translate=False).i = i
    r = r.row(align=True)
    r.alignment = "RIGHT"
    if off and t and any(p.startswith(f'["fx{i}_') for p in {q.data_path for q in t.curves_of(o)}):
        r.label(text="", icon="DECORATE_KEYFRAME")      # repliée, elle dit encore qu'elle est animée
    for f in titres:                                    # avant la poignée, qui se cherche tout au bord droit
        f(r, o, i, kind)
    if range_:
        fx_poignee.montre(r, i)
    r.operator("nemo_kit.fx_more", text="", icon="THREE_DOTS", emboss=False).i = i
    if off:
        return None
    c.separator(factor=.5)
    b = c.column(align=True)
    b.active = on
    return b


# ---------------------------------------------------------------- les lignes
def watch(r, o, paths, t):
    """Le chronomètre, allumé quand le réglage est animé → est-il animé ?"""
    on = bool(t and any(t.curves_for(o, p) for p in paths))
    b = r.operator("nemo_kit.fx_cle", text="", icon="PREVIEW_RANGE", emboss=on, depress=on)
    b.do, b.paths = "WATCH", "\n".join(paths)
    return on


def tail(r, o, paths, on, t):
    """Au bout de la ligne : l'expression s'il y en a une, les flèches s'il y a des clés"""
    p = next((p for p in paths if expr_notes.on(o, p)), None)
    if p:
        r.operator("nemo_kit.expr_open", text="", icon="DRIVER", depress=True).path = p
    if on:
        F, now = marks(o, paths, t), t.here(bpy.context, o, paths[0])
        here = any(abs(f - now) < .5 for f in F)
        for do, icon, ok in (("PREV", "TRIA_LEFT", F and F[0] < now - .5), ("KEY", "KEYFRAME_HLT" if here else "KEYFRAME", True), ("NEXT", "TRIA_RIGHT", F and F[-1] > now + .5)):
            h = r.row(align=True)
            h.active = bool(ok)
            b = h.operator("nemo_kit.fx_cle", text="", icon=icon, emboss=False)
            b.do, b.paths = do, "\n".join(paths)


def blank(c, text):
    """Une ligne sans chronomètre : son nom s'aligne sur les autres → la place du champ"""
    r = c.row(align=True)
    r.label(text="", icon="BLANK1")
    s = r.split(factor=NAME, align=True)
    s.label(text=text, translate=False)
    return s


def choice(c, o, i, kind, q):
    b = blank(c, name(kind, q)).operator("nemo_kit.fx_choice", text=CHOICE[kind, q[0]][int(o.get(fx_pile.prop(i, q[0]), q[3]))], icon="DOWNARROW_HLT", translate=False)
    b.i, b.key = i, q[0]


def value(s, o, i, kind, q, n):
    if kind == "check":
        s.prop(o, f"ak_b{i}", text="")
    elif kind == "menu":
        N, v, s = fx_pile.items(o, i), int(o.get(fx_pile.prop(i, q[0]), 1)), s.row(align=True)
        b = s.operator("nemo_kit.fx_choice", text=N[v - 1] if 0 < v <= len(N) else str(v), icon="DOWNARROW_HLT", translate=False)
        b.i, b.key = i, q[0]
        b = s.operator("nemo_kit.fx_items", text="", icon="GREASEPENCIL", depress=fx.editing == [o.name, i])
        b.do, b.i = "OPEN", i
    elif q[2] == I:
        s.prop(o, f"ak_i{i}", text="")
    elif q[2] == C:
        s.prop(o, f"ak_c{i}_{n}", text="")
    else:
        s.prop(o, field(kind, i, n), text="", slider=FAMILY.get((kind, n)) in SLIDERS)


def line(c, o, i, kind, q, n, t):
    """Un réglage ; n : son rang dans l'effet"""
    if (kind, q[0]) in STILL:
        value(blank(c, name(kind, q)), o, i, kind, q, n)
        return
    r, p = c.row(align=True), [path(i, q[0])]
    on = watch(r, o, p, t)
    s = r.split(factor=NAME, align=True)
    s.label(text=name(kind, q), translate=False)
    value(s, o, i, kind, q, n)
    tail(r, o, p, on, t)


def twins(kind, a, b):
    """« Centre X » suivi de « Centre Y » : une seule ligne, « Centre ». Vide si ce n'est pas une paire"""
    if b is None or a[2] != b[2] or (kind, a[0]) in STILL:
        return ""
    x, y = name(kind, a), name(kind, b)
    return x[:-2] if x.endswith(" X") and y == x[:-1] + "Y" else ""


def pair(c, o, i, kind, qs, ns, text, t):
    r, p = c.row(align=True), [path(i, q[0]) for q in qs]
    on = watch(r, o, p, t)
    s = r.split(factor=NAME - .12 * on, align=True)
    s.label(text=text, translate=False)
    s = s.row(align=True)
    for n in ns:
        s.prop(o, field(kind, i, n), text="")
    tail(r, o, p, on, t)


# ---------------------------------------------------------------- les commandes
def marks(o, paths, t):
    return sorted({f for p in paths for f, _s in t.key_marks(o, p, None)})


class AK_OT_fx_fold(bpy.types.Operator):
    "Replier ou ouvrir cet effet. Avec Cmd ou Ctrl : tous les effets"
    bl_idname = "nemo_kit.fx_fold"
    bl_label = "Replier l'effet"
    i: IntProperty()

    def invoke(self, context, event):
        o = decor_objets.vise(context)
        if o:
            L = [q[0] for q in stack(o)] if event.oskey or event.ctrl else [self.i]
            tl_data.plie(o, [f"V{i}" for i in L], not shut(o, self.i))
        return {"FINISHED"}


class AK_OT_fx_more(bpy.types.Operator):
    "Monter, descendre, réinitialiser, renommer, copier ou supprimer cet effet"
    bl_idname = "nemo_kit.fx_more"
    bl_label = "Menu de l'effet"
    i: IntProperty()

    def execute(self, context):
        o = decor_objets.vise(context)
        if o is None:
            return {"CANCELLED"}
        fx_clip.pick_fx(o, self.i)                      # copier et supprimer portent sur l'effet choisi
        context.area.tag_redraw()
        bpy.ops.wm.call_menu(name="AK_MT_fx_row")
        return {"FINISHED"}


class AK_OT_fx_cle(bpy.types.Operator):
    "Clés d'un réglage d'effet"
    bl_idname = "nemo_kit.fx_cle"
    bl_label = "Clé du réglage"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("WATCH", "Animer ce réglage à partir d'ici, ou retirer toutes ses clés", ""), ("PREV", "Aller à la clé précédente", ""), ("NEXT", "Aller à la clé suivante", ""),
                            ("KEY", "Poser une clé ici, ou retirer celle qui y est", ""), ("RESET", "Remettre la valeur de départ", "")])
    paths: StringProperty(options={"HIDDEN"})           # un réglage par ligne : X et Y vont ensemble

    @classmethod
    def description(cls, context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].name

    @classmethod
    def poll(cls, context):
        return decor_objets.vise(context) is not None and bool(T())

    def execute(self, context):
        o, t, P = decor_objets.vise(context), T(), self.paths.split("\n")
        if self.do == "WATCH":
            on = any(t.curves_for(o, p) for p in P)
            for p in P:
                if bool(t.curves_for(o, p)) == on:
                    valeurs_choisies.chrono(context, o, p)
        elif self.do == "RESET":
            for p in P:
                i, kind, q = fx_pile.spec(o, p)
                fx.set_param(o, i, q, fx_table.neuf(kind, q))
                t.key_if_animated(context, o, p, None)
        elif self.do == "KEY":
            now = t.here(context, o, P[0])
            on = any(abs(f - now) < .5 for f in marks(o, P, t))
            for p in P:
                if any(abs(f - now) < .5 for f in marks(o, [p], t)) == on:
                    tl_gestes.flip_key(context, o, p)
        else:
            F, now = marks(o, P, t), t.here(context, o, P[0])
            F = [f for f in reversed(F) if f < now - .5] if self.do == "PREV" else [f for f in F if f > now + .5]
            if not F:
                return {"CANCELLED"}
            context.scene.frame_set(round(F[0]) + t.late(o, P[0]))
        t.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- le clic droit
def aimed(o, ident):
    """Le réglage derrière un champ du volet : son chemin, ou None"""
    m = re.fullmatch(r"ak_([a-z])(\d+)(?:_(\d+))?", ident)
    q = m and next((q for q in stack(o) if q[0] == int(m[2])), None)
    if not q or m[1] in "ntme":
        return None
    L, n = fx_dosage_lu.REGLAGES if m[1] == "w" and fx_dosage_lu.on(o, q[0]) else FX[q[1]][3], int(m[3] or 0)
    return path(q[0], L[n][0]) if n < len(L) else None


def _right(self, context):
    o, l = decor_objets.vise(context), self.layout
    if o is None or not in_comp(context.scene):
        return
    b, q = getattr(context, "button_operator", None), getattr(context, "button_prop", None)
    if b is not None and b.bl_rna.identifier == "NEMO_KIT_OT_fx_pick":
        l.separator()
        l.operator("nemo_kit.fx_more", text="Menu de l'effet…", icon="THREE_DOTS").i = b.i
    p = aimed(o, q.identifier) if q is not None and getattr(context, "button_pointer", None) == o else None
    s = p and fx_pile.spec(o, p)
    if s and (s[1], s[2][0]) not in STILL and T():
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        b = l.operator("nemo_kit.fx_cle", text="Remettre la valeur de départ", icon="LOOP_BACK")
        b.do, b.paths = "RESET", p
        dims.items(l, o, p)


classes = (AK_OT_fx_fold, AK_OT_fx_more, AK_OT_fx_cle)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    dims._host().append(_right)


def unregister():
    m = getattr(bpy.types, "UI_MT_button_context_menu", None)
    if m:
        m.remove(_right)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
