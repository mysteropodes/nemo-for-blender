"""Panneaux « Options d'effet » (à gauche, F3) et « Effets et animations prédéfinies » (à droite)."""
import textwrap
import bpy
from . import curves, expr_notes, fx_pile, panes, text_prets, text_range_ui
from . import fx, fx_clip, fx_degrade_ui, fx_forme, fx_grains_ui, fx_lut, fx_maille_ui, fx_ops, presets
from .fx import C, CATS, CHOICE, FX, I, J, L, S, STILL
from .fx_table_plus import G
from .fx_pile import carte, fits, params, path, stack, where
from .reperes import T, in_comp

SUB = {"vide": "tiret", "tdecal": "tiret", "couleur2": "grad", "gangle": "grad", "ondel": "onde", "ondep": "onde", "tremt": "trem", "treme": "trem"}      # réglage de contour → l'option qui le montre


def idle(kind, key, o, i, t):
    """Réglage sans effet pour l'instant : caché"""
    g = lambda k, d=0: o.get(f"fx{i}_{k}", d)
    if kind == "rope":
        return key == "rafales" and not (g("vent") or t and t.curves_for(o, path(i, "vent")) or expr_notes.on(o, path(i, "vent"))) or key == "lache" and int(g("fixe", 2)) in (0, 4)
    if kind == "choke":                                 # un tracé se décale net ; souder les bords demande de voir plusieurs calques à la fois
        return key != "quantite" and (o.type in {"CURVE", "FONT"} or key == "fusion" and not o.get("ak_adjust"))
    if kind in {"spectrum", "scope"}:
        return key in {"ax", "ay", "bx", "by"} and g("ligne") > .5 and o.type in {"CURVE", "FONT"} or key == "ligne" and o.type not in {"CURVE", "FONT"}
    if kind == "particles":
        return key == "carte" and g("dessin") < 3.5 or key in {"couleur", "couleur2", "fondu"} and g("dessin") > 3.5 or key == "rot" and g("dessin") in (0, 3)
    if kind == "forme":
        return fx_forme.idle(key, g)
    if kind == "tube":
        return key in {"tour", "brins", "rot"} and g("genre", 1) < .5 or key == "brins" and g("genre", 1) > 2.5 or key == "fil" and g("genre", 1) < 2.5
    return kind == "rough" and key in {"genre", "net"} and o.type == "GREASEPENCIL"      # sur un dessin, c'est le trait lui-même qui se creuse


ICONS = {"Flou et netteté": "MATFLUID", "Correction colorimétrique": "COLOR", "Canal": "IMAGE_ALPHA", "Génération": "SHADERFX", "Style": "LIGHT_SUN",
         "Perspective": "MOD_THICKNESS", "Déformation": "MOD_WAVE", "Bruit et grain": "TEXTURE", "Temps": "TIME", "Simulation": "PHYSICS", "Transition": "ARROW_LEFTRIGHT", "Masquage par transparence": "EYEDROPPER", "Contrôles": "OPTIONS", "Texte": "FONT_DATA", "Formes": "CURVE_BEZCIRCLE"}


def data_ui(c, o, i, kind, q):
    """Un texte, un tableau, un objet ou une matrice : le champ, la grille, et ce qui ne va pas"""
    s = c.split(factor=.35, align=True)
    s.label(text=q[1], translate=False)
    s.alert = (o.name, i) in fx.bad
    s.prop(o, f"ak_t{i}", text="")
    if (o.name, i) in fx.bad:                           # le message entier, sur autant de lignes qu'il en faut
        w = c.column(align=True)
        w.alert = True
        for n, t in enumerate(textwrap.wrap(fx.bad[o.name, i][1], max(18, int(bpy.context.region.width / bpy.context.preferences.system.ui_scale / 7.5)))):
            w.label(text=t, icon="ERROR" if not n else "BLANK1", translate=False)
    M = fx_ops.grid(o, i) if kind == "matrix" else None
    if M:
        for r, row in enumerate(M):
            g = c.row(align=True)
            for k in range(len(row)):
                g.prop(o, f"ak_m{i}", index=r * fx.GRID + k, text="")
        r = c.row(align=True)
        for n, key, text in ((len(M), "rows", "Lignes"), (len(M[0]), "cols", "Colonnes")):
            r.label(text=f"{text} : {n}")
            for icon, d, ok in (("REMOVE", -1, n > 1), ("ADD", 1, n < fx.GRID)):
                h = r.row(align=True)
                h.enabled = ok
                b = h.operator("nemo_kit.fx_matrix", text="", icon=icon)
                b.i = i
                setattr(b, key, d)


def items_ui(c, o, i):
    """Les éléments d'une liste, un par ligne"""
    L = fx_pile.items(o, i)
    for j in range(len(L)):
        r = c.split(factor=.09, align=True)
        r.label(text=str(j + 1))
        r = r.row(align=True)
        r.prop(o, f"ak_e{j}", text="")
        for do, icon, ok in (("UP", "TRIA_UP", j > 0), ("REMOVE", "X", len(L) > 1)):
            h = r.row(align=True)
            h.enabled = ok
            b = h.operator("nemo_kit.fx_items", text="", icon=icon)
            b.do, b.i, b.j = do, i, j
    if len(L) < fx.ITEMS:
        b = c.operator("nemo_kit.fx_items", text="Ajouter un élément", icon="ADD")
        b.do, b.i = "ADD", i


HINT = {"effector": "Choisir un nul : il porte la zone", "spectrum": "Choisir un calque de son de la compo", "scope": "Choisir un calque de son de la compo",
        "particles": "Choisir le calque à semer", "grains": {"carte": "Choisir le calque à semer"}, "disp": "Choisir une image ou une vidéo de la compo"}


def layer_ui(c, o, i, kind, q):
    """Un réglage qui désigne un calque, et ce qu'il attend tant qu'il n'en a pas"""
    r, x = c.row(align=True), o.get(path(i, q[0])[2:-2])
    r.label(text=q[1], translate=False)
    b = r.operator("nemo_kit.fx_layer", text=x.name if x else "Aucun", icon="LAYER_ACTIVE")
    b.i, b.key = i, q[0]
    if kind in HINT and (kind != "grains" or q[0] in HINT[kind]) and (carte(o, i) is None if kind == "disp" else not x):
        h = c.row()
        h.active = False
        h.label(text=HINT[kind] if kind != "grains" else HINT[kind][q[0]], icon="INFO")


def closed(o, i, kind, key, t):
    """Réglages d'une option éteinte : cachés"""
    on = SUB.get(key) if kind == "stroke" else None
    return on and not (o.get(f"fx{i}_{on}", 0) or t and t.curves_for(o, path(i, on))) or kind == "stroke" and key == "gangle" and o.get(f"fx{i}_grad", 0) > 1.5 or kind == "follow" and key == "pos" and o.get(f"fx{i}_ou", 1) < 1.5


def param_ui(c, o, i, kind, q, n, t):
    """Une ligne de réglage ; n : son rang dans l'effet"""
    p = path(i, q[0])
    if q[2] in {S, J}:
        if kind == "lut":
            fx_lut.ui(c, o, i)
        elif q[0] != "elements":
            data_ui(c, o, i, kind, q)
        elif fx.editing == [o.name, i]:
            items_ui(c, o, i)
        return
    if q[2] == L:
        if not idle(kind, q[0], o, i, t):
            layer_ui(c, o, i, kind, q)
        return
    if q[2] == G:
        fx_maille_ui.ui(c, o, i, q, t)
        return
    r = c.row(align=True)
    if (kind, q[0]) in CHOICE:
        s = r.split(factor=.5, align=True)
        s.label(text=q[1], translate=False)
        b = s.operator("nemo_kit.fx_choice", text=CHOICE[kind, q[0]][int(o.get(p[2:-2], q[3]))], icon="DOWNARROW_HLT", translate=False)
        b.i, b.key = i, q[0]
        return
    if closed(o, i, kind, q[0], t) or idle(kind, q[0], o, i, t):
        return
    if (kind, q[0]) in STILL:
        s = r.split(factor=.55, align=True)
        s.label(text=q[1], translate=False)
        s.prop(o, f"ak_f{i}_{n}", text="")
        return
    keyed = bool(t and t.curves_for(o, p))
    r.operator("nemo_kit.stopwatch", text="", icon="PREVIEW_RANGE", emboss=keyed, depress=keyed).path = p
    r.operator("nemo_kit.expr_open", text="", icon="DRIVER", emboss=False, depress=expr_notes.on(o, p)).path = p
    s = r.split(factor=.55, align=True)
    s.label(text=q[1], translate=False)
    if kind == "check":
        s.prop(o, f"ak_b{i}", text="")
    elif kind == "menu":
        N, v, s = fx_pile.items(o, i), int(o.get(p[2:-2], 1)), s.row(align=True)
        b = s.operator("nemo_kit.fx_choice", text=N[v - 1] if 0 < v <= len(N) else str(v), icon="DOWNARROW_HLT", translate=False)
        b.i, b.key = i, q[0]
        b = s.operator("nemo_kit.fx_items", text="", icon="GREASEPENCIL", depress=fx.editing == [o.name, i])
        b.do, b.i = "OPEN", i
    else:
        s.prop(o, f"ak_i{i}" if q[2] == I else f"ak_{'c' if q[2] == C else 'f'}{i}_{n}", text="")


class AK_PT_controls(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Effets"
    bl_label = "Options d'effet"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        from . import docking
        return in_comp(context.scene) and docking.here(cls, context)

    def draw(self, context):
        o, l, t = context.object, self.layout, T()
        if o is None or not o.select_get():
            c = l.column(align=True)
            c.enabled = False
            c.label(text="Sélectionner un calque")
            c.label(text="pour voir ses effets.")
            return
        l.label(text=o.name, icon="LAYER_ACTIVE")
        st = stack(o)
        for i, kind, on in st:
            if kind in {"texte", "chemin"}:             # il a son propre volet, « Texte »
                continue
            box = l.column(align=True)
            r = box.row(align=True)
            b = r.operator("nemo_kit.fx_edit", text="", icon="SHADERFX" if on else "BLANK1", depress=on)
            b.do, b.i = "TOGGLE", i
            n = r.row(align=True)
            n.alignment = "LEFT"
            n.operator("nemo_kit.fx_pick", text=fx_pile.title(o, i, kind), emboss=fx_clip.lit(o, i), depress=fx_clip.lit(o, i), translate=False).i = i
            r = r.row(align=True)
            r.alignment = "RIGHT"
            for do, icon in (("UP", "TRIA_UP"), ("DOWN", "TRIA_DOWN"), ("RESET", "LOOP_BACK"), ("REMOVE", "X")):
                if do in {"UP", "DOWN"} and len(st) < 2:
                    continue
                b = r.operator("nemo_kit.fx_edit", text="", icon=icon, emboss=False)
                b.do, b.i = do, i
            c = box.column(align=True)
            c.active = on
            if kind == "curves":
                curves.ui(c, o, i)
            keys = [q[0] for q in FX[kind][3]]
            line = lambda q: param_ui(c, o, i, kind, q, keys.index(q[0]), t)
            if kind == "grains":
                fx_grains_ui.draw(c, o, i, params(kind, o, i), line)
            elif kind == "degrade":
                fx_degrade_ui.draw(c, o, i, line)
            else:
                for q in params(kind, o, i):
                    line(q)
            if fx_pile.aimed(o, i, kind):
                s = c.split(factor=.5, align=True)
                s.label(text="Agit sur")
                s.operator("nemo_kit.fx_aim", text=fx_pile.AIM[fx_pile.aim(o, i, kind)], icon="DOWNARROW_HLT").i = i
            if kind in {"trim", "stroke"} and o.type == "CURVE":
                r = box.row(align=True)
                r.menu("AK_MT_attach", text="Attacher un calque au tracé", icon="LINKED")
            l.separator(factor=.6)
        if where(o):
            l.menu("AK_MT_effects", text="Ajouter un effet", icon="ADD")
        elif fits(o, "slider"):
            l.menu(MENUS["Contrôles"], text="Ajouter un contrôle", icon="ADD")
        else:
            c = l.column()
            c.enabled = False
            c.label(text="Pas d'effet possible sur ce calque.")


class AK_MT_attach(bpy.types.Menu):
    "Un calque, une flèche ou un point qui reste au bout du trait"
    bl_label = "Attacher un calque au tracé"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        for where_, name in (("1", "À la fin"), ("0", "Au début")):
            l.label(text=name)
            for new, text, icon in (("ARROW", "Nouvelle flèche", "FORWARD"), ("DOT", "Nouveau point", "DOT"), ("", "Calque de la compo…", "LAYER_ACTIVE")):
                b = l.operator("nemo_kit.attach", text=text, icon=icon)
                b.where = where_
                if new:
                    b.new = new
            if where_ == "1":
                l.separator()


class AK_MT_effects(bpy.types.Menu):
    bl_label = "Effet"

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def draw(self, context):
        l = self.layout
        l.operator("nemo_kit.show_effects", text="Options d'effet")
        b = l.operator("nemo_kit.fx_edit", text="Tout supprimer")
        b.do = "CLEAR"
        l.separator()
        for c in CATS:
            l.menu(MENUS[c], icon=ICONS.get(c, "SHADERFX"))


def _menu(n, cat):
    def draw(self, context):
        for k, v in sorted(FX.items(), key=lambda x: x[1][0]):
            if v[1] == cat:
                self.layout.operator("nemo_kit.fx_add", text=v[0]).kind = k
    return type(f"AK_MT_fx{n}", (bpy.types.Menu,), {"bl_label": cat, "bl_idname": f"AK_MT_fx{n}", "draw": draw})


_menus = [_menu(n, c) for n, c in enumerate(CATS)]
MENUS = {c: f"AK_MT_fx{n}" for n, c in enumerate(CATS)}
PRESETS = [(v[0], k) for k, v in text_prets.PRESETS.items()]


def draw_browser(self, context):
    """Liste filtrable, comme le panneau d'After : un clic applique au calque sélectionné."""
    l, wm = self.layout, context.window_manager
    l.prop(wm, "ak_fx_search", text="", icon="VIEWZOOM", placeholder="Rechercher un effet")
    q = wm.ak_fx_search.strip().lower()
    for c in CATS:
        found = [(v[0], k) for k, v in sorted(FX.items(), key=lambda x: x[1][0]) if v[1] == c and (q in v[0].lower() or q in c.lower() or q and any(q in w.lower() for w in fx_pile.spoken(k)))]
        if not found:
            continue
        key = f"ak_open_{CATS.index(c)}"
        shown = bool(q) or getattr(wm, key)
        r = l.row(align=True)
        r.alignment = "LEFT"
        r.prop(wm, key, text=c, icon="DOWNARROW_HLT" if shown else "RIGHTARROW", emboss=False)
        if shown:
            col = l.column(align=True)
            for name, k in found:
                r = col.row(align=True)
                r.alignment = "LEFT"
                r.label(text="", icon="BLANK1")
                r.operator("nemo_kit.fx_add", text=name, icon="SHADERFX", emboss=False).kind = k
    texts = [p for p in PRESETS if q in ("texte animé " + p[0]).lower()]
    if texts:
        r = l.row(align=True)
        r.alignment = "LEFT"
        shown = bool(q) or wm.ak_open_text
        r.prop(wm, "ak_open_text", text="Animations de texte", icon="DOWNARROW_HLT" if shown else "RIGHTARROW", emboss=False)
        if shown:
            col = l.column(align=True)
            for n, k in texts:
                r = col.row(align=True)
                r.alignment = "LEFT"
                r.label(text="", icon="BLANK1")
                r.operator("nemo_kit.animate_text", text=n, icon="FONT_DATA", emboss=False).style = k
    presets.browser(l, wm, q)


class AK_OT_show_effects(bpy.types.Operator):
    "Afficher les options d'effet du calque"
    bl_idname = "nemo_kit.show_effects"
    bl_label = "Options d'effet"

    def execute(self, context):
        panes.show(context, "Effets")
        return {"FINISHED"}


class AK_OT_show_text(bpy.types.Operator):
    "Afficher le volet Texte : animations prêtes et animateurs"
    bl_idname = "nemo_kit.show_text"
    bl_label = "Animer le texte"

    def execute(self, context):
        text_range_ui.show(context)
        return {"FINISHED"}


classes = (AK_PT_controls, AK_MT_attach, AK_MT_effects, *_menus, AK_OT_show_effects, AK_OT_show_text)


def register():
    W = bpy.types.WindowManager
    W.ak_fx_search = bpy.props.StringProperty(name="Rechercher un effet", options={"TEXTEDIT_UPDATE"})
    for n in range(len(CATS)):
        setattr(W, f"ak_open_{n}", bpy.props.BoolProperty(name=CATS[n], default=False))
    W.ak_open_text = bpy.props.BoolProperty(name="Animations de texte", default=False)
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ["ak_fx_search", "ak_open_text"] + [f"ak_open_{n}" for n in range(len(CATS))]:
        delattr(bpy.types.WindowManager, n)
