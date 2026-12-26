"""Les colonnes de la timeline, comme dans After : clic droit sur leurs titres pour les afficher ou les masquer, F4 pour alterner Options et Modes.
Le choix vaut pour tous les projets. Ici aussi : Entrée, Sortie, Durée et Étirement, qui se tirent ou se tapent."""
from types import SimpleNamespace
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import cage, col_places, folders, gestes_cles, precomp, precomp_opacite, remap, reperes, sound, tc, tl_appui, tl_survol, tlinks, units
from .gestes_tenue import Tenue
from .gfx import fit, icon
from .style import ACCENT_HI, DIM, FAINT, rgb
from .tl_colonnes import COLS, IN, OUT, SHY, TIMES, at, cols, hidden, lacks, lire, load, order, place, poser, save, show, widths       # noqa : le reste du kit les lit ici
from .tl_colonnes import FILE       # noqa
from .units import T

TITLE = {"IN": IN, "OUT": OUT, "DUR": "Durée", "STRETCH": "Étirement"}
PANES = (("OPTIONS",), ("MODE", "MATTE"), TIMES)        # les trois volets d'After, et leurs boutons en bas à gauche
under = ""                                              # colonne visée par le clic droit


# ---------------------------------------------------------------- Entrée, Sortie, Durée, Étirement
def stretched(o):
    """Étirement du calque en %, comme After l'affiche"""
    s = remap.source(o)
    return float(s.get("ak_stretch", 100) if s else o.get("ak_etire", 100))


def fixed(o, k):
    """Un son ne s'étire pas"""
    return k in ("DUR", "STRETCH") and sound.pure(o)


def value(sc, k, o, r):
    a, b = r
    if k == "STRETCH":
        return units.point(f"{stretched(o) if o else 100:.1f}") + " %"
    return tc.length(sc, b - a + 1) if k == "DUR" else tc.show(sc, {"IN": a, "OUT": b}[k])       # une durée ne compte pas le timecode de départ


def span(sc, o, folder):
    """Début et fin d'un calque ou d'un dossier, à l'heure de la timeline"""
    r = folders.span(folder, sc) if folder else T().span_of(o, sc)
    return r and [f + T().late(folder or o) for f in r]


def draw(c, say, sc, o, folder, y, size, off):
    """Les quatre valeurs d'une ligne. o : calque, ou contrôle du dossier s'il en a un"""
    shown = [k for k in TIMES if k in c]
    if not shown:
        return
    r = span(sc, o, folder)
    for k in shown if r else ():
        say(c[k] + T().px(4), y, fit(value(sc, k, o, r), size, c["tw"][k] - T().px(5)), size, rgb(DIM) if off or o and fixed(o, k) else rgb(ACCENT_HI, .9))


def titles(c, text, y, size):
    u = T().px
    for k in TIMES:
        if k in c:
            text(c[k] + u(4), y, fit(TITLE[k], size, c["tw"][k] - u(5)), size, rgb(DIM))


def owner(context, name, folder):
    """Le calque, ou le contrôle du dossier ; choisi s'il ne l'était pas"""
    if folder:
        c = bpy.data.collections.get(name)
        o = c and precomp.make(context.scene, c)
        if o and not o.select_get():
            folders.focus(context, c)
        return o
    o = context.scene.objects.get(name)
    if o and not o.select_get():
        T().pick(context, [o])
    return o


def chosen(context):
    return [o for o in T().layers(context) if o.select_get() and not o.hide_select]


def move(context, L, d):
    """Déplace les calques et leurs clés ; un calque dont le dossier est choisi aussi ne bouge qu'une fois"""
    t, sc = T(), context.scene
    inside = {x for o in L if precomp.is_ctl(o) for x in precomp.spread([o], sc) if x != o}
    for o in L:
        if o not in inside:
            t.give_span(o, sc)
            t.move_span(o, d, True)


class AK_OT_col_time(Tenue, bpy.types.Operator):
    "Entrée et Sortie : tirer déplace le calque avec ses clés, Alt ne tire que ce bord. Durée et Étirement : tirer étire le calque. Clic : taper une valeur"
    bl_idname = "nemo_kit.col_time"
    bl_label = "Entrée, Sortie, Durée, Étirement"
    bl_options = {"REGISTER", "UNDO"}
    col: StringProperty(options={"HIDDEN"})
    name: StringProperty(options={"HIDDEN"})
    folder: BoolProperty(options={"HIDDEN"})
    alt: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    @tl_appui.follows
    def invoke(self, context, event):
        t, sc = T(), context.scene
        self.obj = o = owner(context, self.name, self.folder)
        if o is None:
            return {"CANCELLED"}
        if not self.folder:
            context.view_layer.objects.active = o
        self.x, self.v, self.moved, self.keys, self.orig, self.edges = event.mouse_region_x, 0.0, False, [], [], {}
        self.kind, L = "COL", chosen(context)
        if self.col in ("IN", "OUT"):
            self.kind, self.layers = "B_MOVE", precomp.spread(L, sc)
            if self.alt:                                # ce bord seul, comme quand on le tire sur la barre
                self.kind, self.layers, self.edges = "EDGE", [], {q: {self.col.lower()} for q in L}
                self.was = {q: (t.span_of(q, sc), q.ak_duree, tuple(q.ak_teinte)) for q in L}
            self.alt = False                            # les clés suivent
        else:
            if fixed(o, self.col):
                return {"FINISHED"}
            self.pivot = {q: a for q, a in remap.spans(L, sc).items() if not sound.pure(q)}
            self.layers = [q for q in self.pivot if q.name in sc.objects and precomp_opacite.LOW not in q]
        self.hold(sc)
        a, b = t.span_of(o, sc)
        self.long, self.per = b - a + 1, stretched(o)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def factor(self):
        if self.col == "DUR":
            return max(1, self.long + round(self.v)) / self.long
        return max(1, self.per + round(self.v, 1)) / self.per

    def preview(self, sc, fac):
        """La barre et les clés suivent la souris ; le vrai étirement, vidéos comprises, se fait au relâchement"""
        t = T()
        for i, o in enumerate(self.layers):
            z, (a, b) = self.pivot[o], self.span[i]
            if not precomp.is_ctl(o) or self.used[i]:
                t.give_span(o, sc)
                n = round(z + (a - z) * fac)
                t.set_span(o, n, n + max(1, round((b - a + 1) * fac)) - 1)
            for (_f, k), old in zip(self.lkeys[i], self.lorig[i]):
                gestes_cles.put(k, old, round(z + (old[0] - z) * fac), fac)
            self.tags(i, lambda f: z + (f - z) * fac)
        tlinks.sync(sc, self.slide, self.held)
        t.refresh_visibility(sc)

    def modal(self, context, event):
        t, sc = T(), context.scene
        if event.type == "MOUSEMOVE":
            x = event.mouse_region_x
            if not self.moved and abs(x - self.x) < t.px(3):
                return {"RUNNING_MODAL"}
            self.moved = True
            self.v += (x - self.x) / t.ui_scale() * (10 if event.shift else .1 if event.ctrl or event.oskey else 1)
            self.x = x
            if self.kind == "COL":
                fac = self.factor()
                self.preview(sc, fac)
                say = f"Durée {tc.length(sc, round(self.long * fac))}   Étirement {self.per * fac:.1f} %   (Maj : 10 fois plus, Cmd : précis, Échap : annuler)"
            elif self.edges:
                self.carry(context, round(self.v))
                a, b = (f + t.late(self.obj, t.BAR) for f in t.span_of(self.obj, sc))
                say = f"Entrée {tc.show(sc, a)}   Sortie {tc.show(sc, b)}"
            else:
                say = self.apply_layers(context, SimpleNamespace(shift=False), round(self.v), round(self.v))
            context.area.header_text_set(say)
            cage.follow(context)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        done = event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if not done and event.type not in {"RIGHTMOUSE", "ESC"}:
            return {"RUNNING_MODAL"}
        context.area.header_text_set(None)
        context.area.tag_redraw()
        if done and not self.moved:
            bpy.ops.nemo_kit.col_type("INVOKE_DEFAULT", col=self.col, name=self.name, folder=self.folder)
            return {"FINISHED"}
        if not done or self.kind == "COL":
            if self.moved:
                self.cancel(context)
            if done:
                remap.stretch(context, chosen(context), self.factor())
        else:
            gestes_cles.finish([q for r in self.lkeys for q in r] if self.layers else [])
            self.tidy(context)
        t.refresh_visibility(sc)
        cage.follow(context)
        t.redraw()
        return {"FINISHED"} if done else {"CANCELLED"}


class AK_OT_col_type(bpy.types.Operator):
    "Taper le point d'entrée, le point de sortie, la durée ou l'étirement. 210 = 2 s 10 images ; +15 ajoute 15 images"
    bl_idname = "nemo_kit.col_type"
    bl_label = "Temps du calque"
    bl_options = {"REGISTER", "UNDO"}
    col: EnumProperty(items=[(k, TITLE[k], "") for k in TIMES], options={"HIDDEN"})
    name: StringProperty(options={"HIDDEN"})
    folder: BoolProperty(options={"HIDDEN"})
    value: StringProperty(name="Valeur")

    def now(self, context):
        o = owner(context, self.name, self.folder)
        T().here(context, o) if o else None
        return o, [f + T().late(o, T().BAR) for f in T().span_of(o, context.scene)] if o else None

    def invoke(self, context, event):
        o, r = self.now(context)
        if o is None or fixed(o, self.col):
            return {"CANCELLED"}
        self.value = value(context.scene, self.col, o, r)
        return context.window_manager.invoke_props_dialog(self, width=240, title=TITLE[self.col], confirm_text="OK")

    def draw(self, context):
        self.layout.activate_init = True
        self.layout.prop(self, "value", text="")

    def execute(self, context):
        t, sc = T(), context.scene
        o, r = self.now(context)
        if o is None or fixed(o, self.col):
            return {"CANCELLED"}
        a, b = r
        L = chosen(context)
        if self.col == "STRETCH":
            try:
                v = float(self.value.replace("%", "").replace(",", ".").strip())
            except ValueError:
                v = 0
            if v < 1:
                self.report({"WARNING"}, "Taper un pourcentage, par exemple 200")
                return {"CANCELLED"}
            remap.stretch(context, L, v / stretched(o))
            return {"FINISHED"}
        old = {"IN": a - sc.frame_start, "OUT": b - sc.frame_start, "DUR": b - a + 1}[self.col]
        f = tc.read_time(sc, self.value, old, self.col == "DUR") if self.value.strip() else None
        if f is None or self.col == "DUR" and f < 1:
            self.report({"WARNING"}, "Taper un temps, par exemple 210 pour 2 s 10 images")
            return {"CANCELLED"}
        if self.col == "DUR":
            remap.stretch(context, L, f / old)
        elif f != old:
            move(context, L, f - old)
            tlinks.sync(sc)
            t.refresh_visibility(sc)
        t.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- menu, F4 et boutons du bas
class AK_OT_columns(bpy.types.Operator):
    "Colonnes de la timeline"
    bl_idname = "nemo_kit.columns"
    bl_label = "Colonnes de la timeline"
    do: EnumProperty(items=[("TOGGLE", "Afficher ou masquer", "Afficher ou masquer cette colonne, dans tous les projets"), ("SWAP", "Options ou Modes", "Alterner Options, Modes et caches, puis les deux (F4)"),
                            ("PANE", "Volet", "Afficher ou masquer ces colonnes"), ("ALL", "Tout afficher", "Afficher toutes les colonnes"), ("RESET", "Colonnes d'origine", "Reprendre les colonnes, les largeurs et l'ordre d'origine")])
    col: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T())

    def execute(self, context):
        new = set(hidden)
        if self.do == "TOGGLE":
            new ^= {self.col} & {k for k, _n in COLS}
        elif self.do == "PANE":
            p = set(PANES[int(self.col)])
            new = new - p if p <= new else new | p
        elif self.do == "SWAP":
            a, b = set(PANES[0]), set(PANES[1])
            new -= a | b
            if not (a | b) & hidden:                    # les deux → Options → Modes et caches → les deux
                new |= b
            elif not a & hidden:
                new |= a
        elif self.do == "ALL":
            new = set()
        else:                                           # colonnes, largeurs et ordre
            poser({"masquees": list(TIMES)})
            return {"FINISHED"}
        show(new)
        return {"FINISHED"}


class AK_MT_columns(bpy.types.Menu):
    bl_label = "Colonnes"

    def draw(self, context):
        l, c = self.layout, None
        for a in reperes.partout(context):
            if a.type == "DOPESHEET_EDITOR" and not reperes.a_blender(a.spaces.active):
                c = c or next((cols(r) for r in a.regions if r.type == "CHANNELS" and r.width > 8), None)
        names = dict(COLS)
        if under:
            b = l.operator("nemo_kit.columns", text="Masquer cette colonne")
            b.do, b.col = "TOGGLE", under
            if under in col_places.LEAST:
                l.operator("nemo_kit.col_fit", text="Ajuster cette colonne").col = under
            l.separator()
        for k, n in COLS:
            if k == "IN":
                l.separator()
            b = l.operator("nemo_kit.columns", text=f"{n} (élargir la liste)" if c and lacks(c, k) else names[k], icon="BLANK1" if k in hidden else "CHECKMARK")
            b.do, b.col = "TOGGLE", k
        l.separator()
        l.operator("nemo_kit.columns", text="Alterner Options et Modes").do = "SWAP"
        l.operator("nemo_kit.columns", text="Tout afficher").do = "ALL"
        l.operator("nemo_kit.col_fit", text="Ajuster toutes les largeurs").col = ""
        l.operator("nemo_kit.columns", text="Colonnes d'origine").do = "RESET"


def menu(context, event):
    """Clic droit sur les titres des colonnes, ou sur les petits boutons du bas"""
    global under
    for f in tl_survol.menus:
        f()
    r, t, my = context.region, T(), event.mouse_region_y
    low = my <= t.foot(r)[1]
    if r.type != "CHANNELS" or not (low or t.marker_band(r)[0] <= my < r.height - t.px(23)):
        return False
    under = "" if low else at(r, event.mouse_region_x)
    bpy.ops.wm.call_menu(name="AK_MT_columns")
    return True


def buttons(p, region):
    """Trois petits boutons, comme en bas à gauche d'After : Options, Modes, Temps"""
    u = T().px
    for n, (k, ks) in enumerate(zip(("CUBE", "INVERT", "WATCH"), PANES)):
        icon(p, k, u(EDGE + STEP * n), u(7), u(4), rgb(FAINT) if set(ks) <= hidden else rgb(DIM), u(1))


EDGE, STEP = 13, 17


def press(region, mx):
    """Clic sur un de ces boutons"""
    u = T().px
    for n in range(len(PANES)):
        if abs(mx - u(EDGE + STEP * n)) <= u(STEP / 2):
            bpy.ops.nemo_kit.columns(do="PANE", col=str(n))
            return True
    return False


def pull(name, folder, c, mx, alt):
    """Clic dans une colonne de temps : tirer sa valeur, ou la taper"""
    k = next((k for k in TIMES if k in c and c[k] <= mx < c[k] + c["tw"][k]), None)
    if k:
        bpy.ops.nemo_kit.col_time("INVOKE_DEFAULT", col=k, name=name, folder=folder, alt=alt)
    return True


FIND = [("Colonnes : toutes les afficher", "Columns, Entrée, Sortie, Durée, Étirement, In, Out, Duration, Stretch", "nemo_kit.columns", {"do": "ALL"}, 0),
        ("Colonnes d'origine", "Columns, colonnes de la timeline, réinitialiser", "nemo_kit.columns", {"do": "RESET"}, 0),
        ("Colonnes : ajuster les largeurs", "Columns, largeur, width, colonnes de la timeline, ajuster au contenu", "nemo_kit.col_fit", {}, 0),
        ("Alterner Options et Modes", "Toggle Switches / Modes, colonnes, F4", "nemo_kit.columns", {"do": "SWAP"}, 0)]
classes = (AK_OT_col_time, AK_OT_col_type, AK_OT_columns, AK_MT_columns)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    load()


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
