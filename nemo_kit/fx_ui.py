"""Le panneau « Options d'effet » (à gauche, F3) : ce que montre chaque carte. La liste des effets à poser est dans fx_vitrine.py."""
import bpy
from . import fx_table_3d as table_3d, decor_objets, boite_ui, curves, expr_notes, fx_pile, panes, text_range_ui, souligne_ui, ecrire_ui
from . import cloneur_ui, fract_table, fx, fx_cartes as cartes, fx_degrade_ui, fx_dosage_ui, fx_feu_ui, fx_forme, fx_grains_ui, fx_groupes_ui, fx_lut, fx_maille_ui, fx_ops
from .decor_marques import ailleurs
from .fx import CATS, CHOICE, FX, J, L, S
from .fx_table_plus import G
from .fx_unites import name
from .lignes_texte import lignes
from .fx_pile import carte, fits, own as params, path, stack, where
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


ICONS = {"Flou et netteté": "MATFLUID", "Correction colorimétrique": "COLOR", "Canal": "IMAGE_ALPHA", "Génération": "SHADERFX", fract_table.FAMILLE: "FORCE_VORTEX", "Style": "LIGHT_SUN",
         "Perspective": "MOD_THICKNESS", "Déformation": "MOD_WAVE", "Bruit et grain": "TEXTURE", "Temps": "TIME", "Simulation": "PHYSICS", "Transition": "ARROW_LEFTRIGHT", "Masquage par transparence": "EYEDROPPER", "Contrôles": "OPTIONS", "Texte": "FONT_DATA", "Formes": "CURVE_BEZCIRCLE"}


def data_ui(c, o, i, kind, q):
    """Un texte, un tableau, un objet ou une matrice : le champ, la grille, et ce qui ne va pas"""
    s = cartes.blank(c, name(kind, q))
    s.alert = (o.name, i) in fx.bad
    s.prop(o, f"ak_t{i}", text="", placeholder="Tous, ou 1, 3-5…" if kind in {"boite", "souligne"} else "")
    if (o.name, i) in fx.bad:                           # le message entier, sur autant de lignes qu'il en faut
        w = c.column(align=True)
        w.alert = True
        for n, t in enumerate(lignes(fx.bad[o.name, i][1], max(18, int(bpy.context.region.width / bpy.context.preferences.system.ui_scale / 7.5)))):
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
    x = o.get(path(i, q[0])[2:-2])
    b = cartes.blank(c, name(kind, q)).operator("nemo_kit.fx_layer", text=x.name if x else "Aucun", icon="LAYER_ACTIVE")
    b.i, b.key = i, q[0]
    if kind in HINT and (kind != "grains" or q[0] in HINT[kind]) and (carte(o, i) is None if kind == "disp" else not x):
        h = c.row()
        h.active = False
        h.label(text=HINT[kind] if kind != "grains" else HINT[kind][q[0]], icon="INFO")


def closed(o, i, kind, key, t):
    """Réglages d'une option éteinte : cachés"""
    on = SUB.get(key) if kind == "stroke" else None
    return on and not (o.get(f"fx{i}_{on}", 0) or t and t.curves_for(o, path(i, on))) or kind == "stroke" and key == "gangle" and o.get(f"fx{i}_grad", 0) > 1.5 or kind == "follow" and key == "pos" and o.get(f"fx{i}_ou", 1) < 1.5


def free(c, o, i, kind, q, t):
    """Les réglages qui ne sont pas un nombre ou une couleur : calque, texte, tableau, maillage → est-ce l'un d'eux ?"""
    if q[2] in {S, J}:
        if kind == "lut":
            fx_lut.ui(c, o, i)
        elif q[0] != "elements":
            data_ui(c, o, i, kind, q)
        elif fx.editing == [o.name, i]:
            items_ui(c, o, i)
    elif q[2] == L:
        layer_ui(c, o, i, kind, q)
    elif q[2] == G:
        fx_maille_ui.ui(c, o, i, q, t)
    else:
        return False
    return True


def lines(c, o, i, kind, qs, t):
    """Les lignes de ces réglages, sans ceux qui ne servent à rien pour l'instant ; X et Y ensemble"""
    keys, last = [q[0] for q in FX[kind][3]], None
    qs = [q for q in qs if q[2] in {S, J, G} or not closed(o, i, kind, q[0], t) and not idle(kind, q[0], o, i, t)]
    for k, q in enumerate(qs):
        if q is last:
            continue
        if (kind, q[0]) in CHOICE:
            cartes.choice(c, o, i, kind, q)
        elif not free(c, o, i, kind, q, t):
            n = keys.index(q[0])
            last = qs[k + 1] if k + 1 < len(qs) else None
            text = cartes.twins(kind, q, last)
            if text:
                cartes.pair(c, o, i, kind, (q, last), (n, n + 1), text, t)
            else:
                last = None
                cartes.line(c, o, i, kind, q, n, t)


def body(c, o, i, kind, t):
    """L'intérieur d'une carte"""
    if kind == "curves":
        curves.ui(c, o, i)
    rows = lambda qs: lines(c, o, i, kind, qs, t)
    if kind == "grains":
        fx_grains_ui.draw(c, o, i, params(kind, o, i), rows)
    elif kind == "feu":
        fx_feu_ui.draw(c, o, i, params(kind, o, i), rows)
    elif kind in fract_table.KINDS:
        fx_groupes_ui.draw(c, o, i, kind, params(kind, o, i), rows)
    elif kind == "cloneur":
        cloneur_ui.draw(c, o, i, params(kind, o, i), rows)
    elif kind == "boite":
        boite_ui.draw(c, o, i, params(kind, o, i), rows)
    elif kind == "souligne":
        souligne_ui.draw(c, o, i, params(kind, o, i), rows)
    elif kind == "ecrire":
        ecrire_ui.draw(c, o, i, params(kind, o, i), rows)
    elif kind == "degrade":
        fx_degrade_ui.draw(c, o, i, rows)
    else:
        rows(params(kind, o, i))
    if fx_pile.aimed(o, i, kind):
        cartes.blank(c, "Agit sur").operator("nemo_kit.fx_aim", text=fx_pile.AIM[fx_pile.aim(o, i, kind)], icon="DOWNARROW_HLT").i = i
    if kind == "mask":
        c.operator("nemo_kit.tool", text="Plume de contour progressif", icon="SHARPCURVE").tool = "FEATHER"
    if kind in {"trim", "stroke"} and o.type == "CURVE":
        c.separator(factor=.5)
        c.menu("AK_MT_attach", text="Attacher un calque au tracé", icon="LINKED")
    fx_dosage_ui.draw(c, o, i, kind, t)


class AK_PT_controls(bpy.types.Panel):
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Effets"
    bl_label = "Options d'effet"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        from . import docking
        return in_comp(context.scene) and docking.here(cls, context)

    def draw(self, context):
        o, l, t = decor_objets.vise(context), self.layout, T()
        loin = o is not None and ailleurs(o)            # un objet de la scène 3D
        if o is None or not loin and not o.select_get():
            c = l.column(align=True)
            c.enabled = False
            c.label(text="Sélectionner un calque")
            c.label(text="pour voir ses effets.")
            return
        menu = "AK_MT_fx_3d" if where(o) == "3" else "AK_MT_effects" if where(o) else MENUS["Contrôles"] if fits(o, "slider") else ""
        st = cartes.montres(o)
        cartes.head(l, o, st, menu)
        for i, kind, on in st:
            c = cartes.card(l, o, i, kind, on, t, len(st) > 1)
            if c:
                body(c, o, i, kind, t)
        if not menu:
            c = l.column()
            c.enabled = False
            c.label(text="Pas d'effet possible sur ce calque.")
        elif not st:
            l.menu(menu, text="Ajouter un effet" if where(o) else "Ajouter un contrôle", icon="ADD")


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


class AK_MT_fx_3d(bpy.types.Menu):
    "Les effets qui vont à un objet de la scène 3D : ceux qui sont faits pour lui, puis ceux de couleur"
    bl_label = "Effet d'un objet 3D"

    def draw(self, context):
        for siens in (True, False):
            for k, v in sorted(FX.items(), key=lambda x: x[1][0]):
                if table_3d.SUR in v[2] and (k in table_3d.FX) == siens:
                    self.layout.operator("nemo_kit.fx_add", text=v[0]).kind = k
            if siens:
                self.layout.separator()


def _menu(n, cat):
    def draw(self, context):
        for k, v in sorted(FX.items(), key=lambda x: x[1][0]):
            if v[1] == cat:
                self.layout.operator("nemo_kit.fx_add", text=v[0]).kind = k
    return type(f"AK_MT_fx{n}", (bpy.types.Menu,), {"bl_label": cat, "bl_idname": f"AK_MT_fx{n}", "draw": draw})


_menus = [_menu(n, c) for n, c in enumerate(CATS)]
MENUS = {c: f"AK_MT_fx{n}" for n, c in enumerate(CATS)}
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


classes = (AK_PT_controls, AK_MT_attach, AK_MT_effects, AK_MT_fx_3d, *_menus, AK_OT_show_effects, AK_OT_show_text)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
