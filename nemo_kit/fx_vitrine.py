"""Le volet « Liste d'effets » : les effets en vignettes, chacune une vraie image de l'effet ; favoris, récents, familles et recherche"""
from types import SimpleNamespace
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import decor_objets, fx_choisis, fx_ops, fx_pile, presets_rayon, vitrine, vitrine_images as images
from .fx import CATS, CONTROL, FX
from .fx_ui import ICONS
from .reperes import in_comp
from .vitrine import ASPECT, redraw


# ---------------------------------------------------------------- ce qu'on montre
def fits(kind, q):
    v = FX[kind]
    return q in v[0].lower() or q in v[1].lower() or any(q in w.lower() for w in fx_pile.spoken(kind))


def named(cat=None):
    return [k for k, v in sorted(FX.items(), key=lambda x: x[1][0].lower()) if cat in (None, v[1])]


def shown(wm):
    """[(titre, [effets])] : ce que demandent la recherche et la barre"""
    q, vue, d = wm.ak_fx_search.strip().lower(), wm.ak_fx_vue, fx_choisis.all_()
    if q:
        return [("", [k for k in named() if fits(k, q)])]
    if vue in {"FAV", "REC"}:
        return [("", d[vue.lower()])]
    return [(c, named(c)) for c in CATS] if vue == "ALL" else [("", named(CATS[int(vue[1:])]))]


def draw_browser(self, context):
    """Le volet lui-même"""
    l, wm = self.layout, context.window_manager
    q, here = wm.ak_fx_search.strip().lower(), context.area.type == "NLA_EDITOR"
    r = l.row(align=True)
    r.prop(wm, "ak_fx_search", text="", icon="VIEWZOOM", placeholder="Rechercher un effet")
    if here:
        r.menu("AK_MT_fx_aspect", text="", icon=next(i for k, _n, _d, i in ASPECT if k == fx_choisis.all_()["aspect"]))
        r = l.row(align=True)
        r.active = not q
        r.prop_enum(wm, "ak_fx_vue", "FAV", text="", icon="SOLO_ON")
        r.prop_enum(wm, "ak_fx_vue", "REC", text="", icon="RECOVER_LAST")
        r.prop_enum(wm, "ak_fx_vue", "ALL", text="Tous")
        v = wm.ak_fx_vue
        r.menu("AK_MT_fx_vue", text=CATS[int(v[1:])] if v[0] == "K" else "Familles")
        shelf.reserve(l, context, shown(wm))
        n = presets_rayon.count(q) if q else 0
        if n:                                           # « fondu », « rebond » : ce n'est pas un effet, c'est un préréglage
            l.operator("nemo_kit.preset_find", text=f"{n} dans les préréglages" if n > 1 else "Un préréglage porte ce nom", icon="PRESET").word = q
    else:                                               # dans une scène 3D, le volet N n'a que les noms
        shelf.need.pop(context.region.as_pointer(), None)
        listing(l, wm, q)


def title(l, wm, key, name, opened):
    r = l.row(align=True)
    r.alignment = "LEFT"
    r.prop(wm, key, text=name, icon="DOWNARROW_HLT" if opened else "RIGHTARROW", emboss=False)


def rows(l, L):
    c = l.column(align=True)
    for name, k in L:
        r = c.row(align=True)
        r.alignment = "LEFT"
        r.label(text="", icon="BLANK1")
        yield name, k, r


def listing(l, wm, q):
    """Sans les images : les familles à déplier, un nom par ligne"""
    for n, c in enumerate(CATS):
        L = [(FX[k][0], k) for k in named(c) if not q or fits(k, q)]
        opened = bool(q) or getattr(wm, f"ak_open_{n}")
        if L:
            title(l, wm, f"ak_open_{n}", c, opened)
        if L and opened:
            for name, k, r in rows(l, L):
                r.operator("nemo_kit.fx_add", text=name, icon="SHADERFX", emboss=False).kind = k


# ---------------------------------------------------------------- les vignettes
def possible(kind, objs):
    """Se pose-t-il sur un des calques choisis ? Un effet de calque d'effets se pose toujours : il en crée un"""
    return not objs or FX[kind][2] == "A" or any(fx_pile.fits(o, kind) for o in objs)


class Effects(vitrine.Vitrine):
    panel, head = "AK_PT_presets", 53

    def choice(self):
        return fx_choisis.all_()

    def layers(self):
        return [o for o in decor_objets.vises(bpy.context) if fx_pile.where(o)]

    def name(self, key):
        return FX[key][0]

    def able(self, key, objs):
        return possible(key, objs)

    def image(self, key, move):
        """(planche, où lire dedans), None sans image"""
        still = images.sheet()
        film = images.moving(key) if move else None
        if film:
            return film, images.place(key, images.frame(key))
        return (still, images.place(key)) if still is not None and key in images.still["at"] else None

    def blank(self, p, words, key, x, y, u, c):
        """À la place d'une image : trois curseurs pour un contrôle, « fx » pour le reste"""
        if key not in CONTROL:
            words.append((x, y - 4 * u, "fx", 12 * u, c, False, True))
            return
        for d, at in ((7, .3), (0, -.45), (-7, .1)):
            p.line([(x - 12 * u, y + d * u), (x + 12 * u, y + d * u)], c, 1.2 * u)
            p.dot(x + at * 24 * u, y + d * u, 2.8 * u, c)

    def empty(self):
        wm = bpy.context.window_manager
        return "Aucun effet de ce nom" if wm.ak_fx_search.strip() else "Les derniers effets posés viendront ici" if wm.ak_fx_vue == "REC" else "L'étoile d'une vignette la range ici"

    def click(self, op, context, what, key, menu):
        if menu or what == "TITLE":
            return {"PASS_THROUGH"}
        if what == "STAR":
            fx_choisis.star(key)
            redraw()
            return {"CANCELLED"}                        # rien à annuler
        return self.hold(key, False)

    def essai(self, key):
        return key

    def posable(self, _key, _is_dir):
        return True

    def tap(self, op, context, key, is_dir):
        add = fx_ops.AK_OT_fx_add
        if not add.poll(context):
            op.report({"INFO"}, "Ouvrir une compo, en mode Objet")
        elif add.execute(SimpleNamespace(kind=key, report=op.report), context) == {"FINISHED"}:       # ses messages passent par nous
            bpy.ops.ed.undo_push(message="Appliquer un effet")


shelf = Effects()


class AK_MT_fx_aspect(bpy.types.Menu):
    bl_label = "Afficher les effets"

    def draw(self, context):
        self.layout.props_enum(context.window_manager, "ak_fx_aspect")


class AK_MT_fx_vue(bpy.types.Menu):
    bl_label = "Familles"

    def draw(self, context):
        for n, c in enumerate(CATS):
            self.layout.prop_enum(context.window_manager, "ak_fx_vue", f"K{n}", text=c, icon=ICONS.get(c, "SHADERFX"))


classes = (AK_MT_fx_aspect, AK_MT_fx_vue)


def register():
    W = bpy.types.WindowManager
    W.ak_fx_search = StringProperty(name="Rechercher un effet", options={"TEXTEDIT_UPDATE"}, update=lambda _w, _c: redraw())
    W.ak_fx_vue = EnumProperty(name="Montrer", items=[("FAV", "Favoris", "Les effets marqués d'une étoile"), ("REC", "Récents", "Les derniers effets posés"), ("ALL", "Tous", "Tous les effets, par famille")] + [(f"K{n}", c, "") for n, c in enumerate(CATS)],
                               default=fx_choisis.START["vue"], options={"SKIP_SAVE"}, update=lambda w, _c: fx_choisis.put("vue", w.ak_fx_vue))
    W.ak_fx_aspect = EnumProperty(name="Afficher les effets", items=[(k, n, d, i, e) for e, (k, n, d, i) in enumerate(ASPECT)], get=lambda w: [q[0] for q in ASPECT].index(fx_choisis.all_()["aspect"]),
                                  set=lambda w, v: (fx_choisis.put("aspect", ASPECT[v][0]), redraw()) and None)
    for n, c in enumerate(CATS):
        setattr(W, f"ak_open_{n}", BoolProperty(name=c, default=False))
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    fx_choisis.forget()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ["ak_fx_search", "ak_fx_vue", "ak_fx_aspect"] + [f"ak_open_{n}" for n in range(len(CATS))]:
        delattr(bpy.types.WindowManager, n)
