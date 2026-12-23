"""Les colonnes de la timeline, comme dans After : clic droit sur leurs titres pour les afficher ou les masquer, F4 pour alterner Options et Modes.
Le choix vaut pour tous les projets. Ici aussi : Entrée, Sortie, Durée et Étirement, qui se tirent ou se tapent."""
from types import SimpleNamespace
import bpy
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import cage, folders, gestes_cles, langue, precomp, precomp_opacite, remap, scripts, skin, sound, tc, tl_appui, tlinks, units
from .gestes_tenue import Tenue
from .gfx import icon
from .style import ACCENT_HI, DIM, FAINT, rgb
from .units import T

FILE = "colonnes.json"
IN, OUT = ("In", "Out") if langue.EN else ("Entrée", "Sortie")      # ailleurs, « Entrée » est la touche et « Sortie » celle du rendu
COLS = [("NUM", "Numéro"), ("LABEL", "Étiquette"), ("SHY", "Timide"), ("OPTIONS", "Options fx, flou, 3D"), ("MODE", "Mode"), ("MATTE", "Cache"), ("PARENT", "Parent et lien"),
        ("IN", IN), ("OUT", OUT), ("DUR", "Durée"), ("STRETCH", "Étirement")]
TITLE = {"IN": IN, "OUT": OUT, "DUR": "Durée", "STRETCH": "Étirement"}
TIMES = tuple(TITLE)
PANES = (("OPTIONS",), ("MODE", "MATTE"), TIMES)        # les trois volets d'After, et leurs boutons en bas à gauche
SHY = 18                                                # largeur de la colonne du fantôme
WIDE = 60                                               # largeur d'une colonne de temps
AWAY = -1000                                            # place d'une colonne masquée : hors de la liste, rien ne s'y dessine ni ne s'y clique
hidden = set(TIMES)
under = ""                                              # colonne visée par le clic droit


# ---------------------------------------------------------------- places
def place():
    """Colonnes de gauche : ce qui est masqué laisse sa place au nom"""
    a = 16 if "LABEL" in hidden else 0
    b = a + (17 if "NUM" in hidden else 0)
    skin.LABEL, skin.NUM = AWAY if "LABEL" in hidden else 65, AWAY if "NUM" in hidden else 92 - a
    skin.TWIRL, skin.TYPE, skin.NAME = 81 - a, 116 - b, 129 - b
    skin.WATCH, skin.PROP, skin.LINK, skin.VALUE = 104 - b, 116 - b, 208 - b, 222 - b


def cols(region):
    """Bord gauche des colonnes de droite. Quand la liste est étroite, les caches partent d'abord, puis les modes et les options, puis le parent, puis les temps"""
    u, w = T().px, region.width
    on = lambda k: k not in hidden
    times, least = [k for k in TIMES if on(k)], u(skin.NAME + 60)
    while times and w - u(WIDE) * len(times) < least:
        times.pop()
    end = w - u(WIDE) * len(times)
    parent = on("PARENT") and (not times or end - u(104) >= least)
    name = lambda matte, mode, par: end - u((matte if on("MATTE") else 0) + (mode if on("MODE") else 0) + (62 if on("OPTIONS") else 0) + (par if parent else 0) - skin.NAME + 129)      # place laissée au nom
    matte = on("MATTE") and name(110, 64, 84) >= u(190)
    tight = matte and name(132, 82, 104) < u(260)       # tout y est, en plus serré
    modes = matte or name(0, 82, 104) >= u(152)
    out = {"end": end, **{k: end + u(WIDE) * n for n, k in enumerate(times)}}
    left = end - u(84 if tight else 104) if parent else end
    out["parent"] = left if parent else 10 ** 6
    if matte:                                           # les caches, à la place où After les met
        out["mw"] = u(110 if tight else 132)
        left = out["matte"] = left - out["mw"]
    out["cache"] = out.get("matte", out["parent"] if parent else end - u(104))       # ligne d'un cache : son calque se lit ici
    if modes and on("MODE"):
        out["modew"] = u(58 if tight else 76)
        left = out["mode"] = left - u(64 if tight else 82)
    if modes and on("OPTIONS"):
        out.update(fx=left - u(51), blur=left - u(32), cube=left - u(13))
        left -= u(62)
    if modes and on("SHY") and left - u(SHY) >= least:  # il ne prend de place qu'au nom
        out["shy"] = left - u(SHY / 2)
        left -= u(SHY)
    out["name"] = left
    return out


def lacks(c, k):
    """Colonne cochée, mais la liste est trop étroite pour elle"""
    return k not in hidden and {"SHY": "shy", "OPTIONS": "fx", "MODE": "mode", "MATTE": "matte"}.get(k, k) not in c and k not in ("NUM", "LABEL", "PARENT") or k == "PARENT" and k not in hidden and c["parent"] > c["end"]


def at(region, mx):
    """Colonne sous la souris, ou rien"""
    u, c = T().px, cols(region)
    for k in TIMES:
        if k in c and c[k] <= mx < c[k] + u(WIDE):
            return k
    if c["parent"] <= mx < c["end"]:
        return "PARENT"
    if "matte" in c and c["matte"] <= mx < c["matte"] + c["mw"]:
        return "MATTE"
    if "mode" in c and c["mode"] <= mx < c["mode"] + c["modew"] + u(6):
        return "MODE"
    if "fx" in c and c["fx"] - u(11) <= mx < c["cube"] + u(13):
        return "OPTIONS"
    if "shy" in c and abs(mx - c["shy"]) <= u(SHY / 2):
        return "SHY"
    if abs(mx - u(skin.LABEL)) <= u(8):
        return "LABEL"
    return "NUM" if "NUM" not in hidden and u(skin.NUM - 5) <= mx < u(skin.TYPE - 8) else ""


def show(new):
    """Affiche tout sauf ces colonnes, et le retient"""
    hidden.clear()
    hidden.update(new)
    place()
    try:
        scripts.keep(FILE, {"masquees": sorted(hidden)})
    except OSError:                                     # dossier en lecture seule : le choix vaut jusqu'à la fermeture
        pass
    if T():
        T().redraw()


def load():
    d = scripts.store(FILE, None)[1]
    if isinstance(d, dict) and isinstance(d.get("masquees"), list):
        hidden.clear()
        hidden.update({k for k, _n in COLS} & {str(q) for q in d["masquees"]})
    place()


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
    return tc.length(sc, b - a + 1) if k == "DUR" else skin.timecode(sc, {"IN": a, "OUT": b}[k])       # une durée ne compte pas le timecode de départ


def draw(c, say, sc, o, folder, y, size, off):
    """Les quatre valeurs d'une ligne. o : calque, ou contrôle du dossier s'il en a un"""
    shown = [k for k in TIMES if k in c]
    if not shown:
        return
    r = folders.span(folder, sc) if folder else T().span_of(o, sc)
    r = r and [f + T().late(folder or o) for f in r]
    for k in shown if r else ():
        say(c[k] + T().px(4), y, value(sc, k, o, r), size, rgb(DIM) if off or o and fixed(o, k) else rgb(ACCENT_HI, .9))


def titles(c, text, y, size):
    u = T().px
    for k in TIMES:
        if k in c:
            text(c[k] + u(4), y, TITLE[k], size, rgb(DIM))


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
                            ("PANE", "Volet", "Afficher ou masquer ces colonnes"), ("ALL", "Tout afficher", "Afficher toutes les colonnes"), ("RESET", "Colonnes d'origine", "Reprendre les colonnes d'origine")])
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
        else:
            new = set() if self.do == "ALL" else set(TIMES)
        show(new)
        return {"FINISHED"}


class AK_MT_columns(bpy.types.Menu):
    bl_label = "Colonnes"

    def draw(self, context):
        l, c = self.layout, None
        for a in context.screen.areas:
            if a.type == "DOPESHEET_EDITOR":
                c = c or next((cols(r) for r in a.regions if r.type == "CHANNELS" and r.width > 8), None)
        names = dict(COLS)
        if under:
            b = l.operator("nemo_kit.columns", text="Masquer cette colonne")
            b.do, b.col = "TOGGLE", under
            l.separator()
        for k, n in COLS:
            if k == "IN":
                l.separator()
            b = l.operator("nemo_kit.columns", text=f"{n} (élargir la liste)" if c and lacks(c, k) else names[k], icon="BLANK1" if k in hidden else "CHECKMARK")
            b.do, b.col = "TOGGLE", k
        l.separator()
        l.operator("nemo_kit.columns", text="Alterner Options et Modes").do = "SWAP"
        l.operator("nemo_kit.columns", text="Tout afficher").do = "ALL"
        l.operator("nemo_kit.columns", text="Colonnes d'origine").do = "RESET"


def menu(context, event):
    """Clic droit sur les titres des colonnes, ou sur les petits boutons du bas"""
    global under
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
    k = next((k for k in TIMES if k in c and c[k] <= mx < c[k] + T().px(WIDE)), None)
    if k:
        bpy.ops.nemo_kit.col_time("INVOKE_DEFAULT", col=k, name=name, folder=folder, alt=alt)
    return True


FIND = [("Colonnes : toutes les afficher", "Columns, Entrée, Sortie, Durée, Étirement, In, Out, Duration, Stretch", "nemo_kit.columns", {"do": "ALL"}, 0),
        ("Colonnes d'origine", "Columns, colonnes de la timeline, réinitialiser", "nemo_kit.columns", {"do": "RESET"}, 0),
        ("Alterner Options et Modes", "Toggle Switches / Modes, colonnes, F4", "nemo_kit.columns", {"do": "SWAP"}, 0)]
classes = (AK_OT_col_time, AK_OT_col_type, AK_OT_columns, AK_MT_columns)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    load()


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
