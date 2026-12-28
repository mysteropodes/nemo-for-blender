"""Le volet « Pelure d'oignon » : une barre par dessin voisin, les précédents à gauche, les suivants à droite. Sa hauteur est l'opacité de ce dessin.
Tirer une barre la règle, passer sur les autres sans lâcher les règle à la suite. Alt : les deux côtés pareils. Maj : toutes ensemble. Un clic sur un numéro éteint son dessin ou le rallume.
Tant qu'aucune barre n'est touchée, elles montrent le dégradé régulier de Blender. Le calcul est dans pelure.py, le dessin des fantômes dans pelure_pleine.py."""
import bpy
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty, StringProperty
from . import anim2d, cells, docking, peek, pelure, reperes, vitrine
from .gfx import Pen, text
from .pelure import BARS
from .project import room
from .reperes import T, in_comp
from .style import DIM, FAINT, PANEL3, TEXT, rgb

TALL, FOOT, HEAD = 74, 15, 15                           # en points : les barres, leurs numéros dessous, le pourcentage dessus
SIDES = ("IN", "OUT")
hold = {"key": "", "say": ""}                           # la barre qu'on tire, et ce qu'elle vaut
_keys = []
_was = {}                                               # la hauteur d'une barre avant qu'on l'éteigne


# ---------------------------------------------------------------- lire et régler
def names(side):
    return ("ak_onion_bars_in", "ak_onion_in") if side == "IN" else ("ak_onion_bars_out", "ak_onion_out")


def bars(s, side):
    """Les hauteurs montrées : celles qu'on a réglées, ou le dégradé régulier"""
    return list(getattr(s, names(side)[0])) if s.ak_onion_hand else pelure.fade(s.ak_onion_opacity)


def count(s, side):
    return getattr(s, names(side)[1])


def write(s, side, b, n):
    """Pose les hauteurs d'un côté et combien de dessins montrer. Le premier réglage à la main garde l'autre côté tel qu'on le voit"""
    if not s.ak_onion_hand:
        both = {q: bars(s, q) for q in SIDES}
        for q in SIDES:
            setattr(s, names(q)[0], both[q])
        s.ak_onion_hand = True
    setattr(s, names(side)[0], b)
    if count(s, side) != n:
        setattr(s, names(side)[1], n)


def etat(s):
    return {q: (getattr(s, names(q)[0])[:], count(s, q)) for q in SIDES}, s.ak_onion_hand, s.ak_onion


def rend(s, was):
    """Remet la pelure comme etat() l'a trouvée"""
    old, hand, on = was
    for q in SIDES:
        setattr(s, names(q)[0], old[q][0])
        setattr(s, names(q)[1], old[q][1])
    s.ak_onion_hand, s.ak_onion = hand, on


def put(s, side, i, v):
    write(s, side, *pelure.raised(bars(s, side), count(s, side), i, v))


def value(s, side, i):
    """L'opacité d'un voisin : 0 s'il est éteint ou plus loin que ce qu'on montre"""
    return bars(s, side)[i] if i < count(s, side) else 0.0


def flip(s, side, i):
    """Éteint un voisin, ou le rallume à sa hauteur d'avant"""
    v = value(s, side, i)
    if v > 0:
        _was[side, i] = v
    put(s, side, i, 0 if v > 0 else _was.get((side, i)) or pelure.fade(.5)[i])


def there(context):
    """Les barres qui ont un dessin à montrer, à l'image affichée"""
    s, o = context.scene, context.view_layer.objects.active
    if not anim2d.drawn(o):
        return set()
    L = pelure.around(anim2d.keys(o), s.frame_current, BARS, BARS, s.ak_onion_by, s.ak_onion_keys, s.ak_onion_loop)
    return {(side, abs(s.frame_current - k) - 1 if s.ak_onion_by == "FRAME" else i) for k, side, i in L}


def split(key):
    side = "IN" if key[:2] == "IN" else "OUT"
    return side, int(key[len(side):])


# ---------------------------------------------------------------- le dessin
class Barres(vitrine.Vitrine):
    panel, head = "AK_PT_pelure", 4

    def reserve(self, l, context):
        self.need[context.region.as_pointer()] = True
        room(l, (HEAD + TALL + FOOT) * context.preferences.system.ui_scale)

    def frame(self, r):
        """(gauche, bas, droite, haut) des barres, en pixels du volet"""
        q = peek.panel(r, self.panel) if r is not None and r.as_pointer() in self.need else None
        if q is None or q[6]:
            return None
        u = bpy.context.preferences.system.ui_scale
        top = q[5] - (self.head + HEAD) * u
        return q[1] + 9 * u, top - TALL * u, q[3] - 9 * u, top

    def columns(self, F):
        """[(nom, gauche, droite)] : le plus lointain à gauche, le dessin du moment au milieu"""
        w = (F[2] - F[0]) / (2 * BARS + 1)
        L = [f"IN{i}" for i in reversed(range(BARS))] + ["NOW"] + [f"OUT{i}" for i in range(BARS)]
        return [(k, F[0] + j * w, F[0] + (j + 1) * w) for j, k in enumerate(L)]

    def paint(self, r):
        k = r.as_pointer()
        self.zones[k] = Z = []
        F = self.frame(r)
        if F is None:
            return
        c = bpy.context
        s, u, over = c.scene, c.preferences.system.ui_scale, vitrine.over
        p, words, here, on, tall = Pen(), [], there(c), s.ak_onion, F[3] - F[1]
        lit = hold["key"] or (over["key"] if over["region"] == k and over["what"] in {"BAR", "NUM"} else "")
        for name, x0, x1 in self.columns(F):
            a, b, mid = x0 + 1.5 * u, x1 - 1.5 * u, (x0 + x1) / 2
            if name == "NOW":                           # le dessin du moment : un clic éteint ou rallume toute la pelure
                p.rect(a, F[1], b, F[3], rgb(TEXT, .55 if on else .2), 3 * u)
                Z.append((x0, F[1] - FOOT * u, x1, F[3], "NOW", ""))
                continue
            side, i = split(name)
            v, tint = value(s, side, i), cells.tint(s, side)
            p.rect(a, F[1], b, F[3], rgb(PANEL3), 3 * u, rgb(TEXT, .35) if name == lit else None, u if name == lit else 0)
            if v > 0:
                p.rect(a, F[1], b, F[1] + max(3 * u, tall * v), (*tint, (1 if (side, i) in here else .4) * (1 if on else .35)), 3 * u)
            words.append((mid, F[1] - 11 * u, str(i + 1), 9 * u, rgb(TEXT if name == lit else DIM if v > 0 else FAINT, 1 if v > 0 or name == lit else .7), False, True))
            Z.append((x0, F[1], x1, F[3] + HEAD * u, "BAR", name))
            Z.append((x0, F[1] - FOOT * u, x1, F[1], "NUM", name))
            if name == lit:
                words.append((min(max(mid, F[0] + 14 * u), F[2] - 14 * u), F[3] + 5 * u, f"{round(100 * v)} %", 9.5 * u, rgb(TEXT), False, True))
        p.flush()
        if not lit:
            words += [(F[0] + 1 * u, F[3] + 5 * u, "Avant", 9.5 * u, rgb(FAINT)), (F[2] - 1 * u, F[3] + 5 * u, "Après", 9.5 * u, rgb(FAINT), True)]
        for q in words:
            text(*q)

    def click(self, op, context, what, key, menu):
        s = context.scene
        if menu:
            return {"PASS_THROUGH"}
        if what == "NOW":
            s.ak_onion = not s.ak_onion
            return {"FINISHED"}
        if what == "NUM":
            flip(s, *split(key))
            return {"FINISHED"}
        return bpy.ops.nemo_kit.pelure_barre("INVOKE_DEFAULT", name=key) and {"CANCELLED"}


barres = Barres()


class AK_OT_pelure_barre(bpy.types.Operator):
    "Régler l'opacité d'un dessin voisin. Alt : les deux côtés. Maj : toutes les barres"
    bl_idname = "nemo_kit.pelure_barre"
    bl_label = "Opacité de la pelure"
    bl_options = {"UNDO", "INTERNAL"}
    name: StringProperty(options={"SKIP_SAVE"})

    def invoke(self, context, event):
        s = context.scene
        if not self.name:                               # venu tout droit du clavier et de la souris : quelle barre est dessous ?
            v, what, key = vitrine.hit(context, event)
            if v is not barres or what != "BAR":
                return {"PASS_THROUGH"}
            self.name = key
        self.F = barres.frame(context.region)
        if self.F is None:
            return {"CANCELLED"}
        self.was = etat(s)
        self.start = {q: (bars(s, q), count(s, q)) for q in SIDES}
        self.first, self.last = self.name, None
        s.ak_onion = True
        context.window_manager.modal_handler_add(self)
        self.pull(context, event)
        return {"RUNNING_MODAL"}

    def pull(self, context, event):
        s, (x0, y0, x1, y1), C = context.scene, self.F, barres.columns(self.F)
        x, v = event.mouse_region_x, min(1.0, max(0.0, (event.mouse_region_y - y0) / (y1 - y0)))
        v = 0.0 if v < .03 else 1.0 if v > .97 else round(v, 2)
        w = (x1 - x0) / len(C)
        j = next(n for n, q in enumerate(C) if q[0] == self.name)
        if not C[j][1] - .3 * w <= x <= C[j][2] + .3 * w:       # il faut vraiment passer sur la voisine : une main qui dérive un peu ne la dérègle pas
            to = min(len(C) - 1, max(0, int((x - x0) / w)))
            to = to if C[to][0] != "NOW" else to + (1 if to > j else -1)
        else:
            to = j
        if event.shift:                                 # toutes ensemble, en gardant leurs rapports
            side, i = split(self.first)
            b, n = self.start[side]
            k = v / max(b[i] if i < n else 1.0, .01)
            for q, (b, n) in self.start.items():
                write(s, q, [min(1.0, a * k) for a in b], n)
            to = next(n for n, q in enumerate(C) if q[0] == self.first)
        else:
            a = v if self.last is None else self.last
            step = 1 if to >= j else -1
            for n in range(j, to + step, step):         # un geste vif saute des barres : elles suivent la ligne tirée
                if C[n][0] != "NOW":
                    side, i = split(C[n][0])
                    t = v if n == to else a + (v - a) * abs(n - j) / max(1, abs(to - j))
                    put(s, side, i, t)
                    if event.alt:
                        put(s, "OUT" if side == "IN" else "IN", i, t)
        self.name, self.last = C[to][0], v
        hold["key"] = self.name
        redraw(context)

    def modal(self, context, event):
        if event.type in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            self.pull(context, event)
            return {"RUNNING_MODAL"}
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            rend(context.scene, self.was)
            self.cancel(context)
            return {"CANCELLED"}
        if event.type == "LEFTMOUSE" and event.value == "RELEASE":
            self.cancel(context)
            return {"FINISHED"}
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        hold["key"] = ""
        redraw(context)


def redraw(context):
    for a in reperes.partout(context):
        if a.type in {"NLA_EDITOR", "VIEW_3D", "DOPESHEET_EDITOR"}:
            a.tag_redraw()


class AK_OT_pelure_do(bpy.types.Operator):
    bl_idname = "nemo_kit.pelure_do"
    bl_label = "Pelure d'oignon"
    bl_options = {"UNDO", "INTERNAL"}
    do: EnumProperty(items=[("OPEN", "Régler dessin par dessin…", ""), ("EVEN", "Dégradé régulier", "")])

    @classmethod
    def description(cls, _context, p):
        return {"OPEN": "Ouvre le volet : une barre d'opacité par dessin voisin", "EVEN": "Les barres reprennent un dégradé, réglé par une seule opacité"}[p.do]

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def execute(self, context):
        if self.do == "OPEN":
            docking.montre("AK_PT_pelure")
        else:
            context.scene.ak_onion_hand = False
        redraw(context)
        return {"FINISHED"}


# ---------------------------------------------------------------- le volet, et la petite fenêtre de la timeline
def settings(l, context):
    """Les mêmes réglages aux deux endroits"""
    s = context.scene
    r = l.row(align=True)
    if s.ak_onion_hand:
        r.operator("nemo_kit.pelure_do", text="Dégradé régulier", icon="LOOP_BACK").do = "EVEN"
    else:
        r.prop(s, "ak_onion_opacity", slider=True)
    r = l.row(align=True)
    r.label(text="Couleurs")
    q = r.row(align=True)
    q.ui_units_x = 3
    q.prop(s, "ak_onion_color_in", text="")
    q.prop(s, "ak_onion_color_out", text="")
    l.row().prop(s, "ak_onion_by", expand=True)
    c = l.column(align=True)
    c.prop(s, "ak_onion_line")
    q = c.column(align=True)
    q.active = s.ak_onion_by == "DRAWING"
    q.prop(s, "ak_onion_keys")
    q.prop(s, "ak_onion_loop", text="Boucler : la première pose à la fin")
    for a in reperes.partout(context):
        if a.type == "VIEW_3D":
            c.prop(a.spaces.active.overlay, "use_gpencil_onion_skin_active_object", text="Seulement le calque choisi")
            break


class AK_PT_pelure(bpy.types.Panel):
    bl_label = "Pelure d'oignon"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Planche"

    @classmethod
    def poll(cls, context):
        return docking.here(cls, context) and in_comp(context.scene) and T() is not None and context.scene.ak_2d

    def draw(self, context):
        barres.reserve(self.layout, context)
        settings(self.layout, context)


FIND = [("Pelure d'oignon, dessin par dessin", "Onion skin, light table, table lumineuse, papier calque, opacité, barres, fantômes, ghost", "nemo_kit.pelure_do", {"do": "OPEN"}, 0)]
classes = (AK_OT_pelure_barre, AK_OT_pelure_do, AK_PT_pelure)


def register():
    Sc, _changed = bpy.types.Scene, anim2d._changed
    Sc.ak_onion_hand = BoolProperty(name="Dessin par dessin", default=False, update=_changed)
    color = dict(subtype="COLOR_GAMMA", size=3, min=0, max=1, update=_changed)
    Sc.ak_onion_bars_in = FloatVectorProperty(name="Opacités d'avant", size=BARS, min=0, max=1, default=pelure.fade(.5), update=_changed)
    Sc.ak_onion_bars_out = FloatVectorProperty(name="Opacités d'après", size=BARS, min=0, max=1, default=pelure.fade(.5), update=_changed)
    Sc.ak_onion_color_in = FloatVectorProperty(name="Couleur d'avant", description="La couleur des dessins précédents", default=rgb(cells.RED)[:3], **color)
    Sc.ak_onion_color_out = FloatVectorProperty(name="Couleur d'après", description="La couleur des dessins suivants", default=rgb(cells.BLUE)[:3], **color)
    for c in classes:
        bpy.utils.register_class(c)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:                                              # les vitrines ne prennent que le clic nu : Alt et Maj ont leur propre entrée
        km = kc.keymaps.new(name="NLA Generic", space_type="NLA_EDITOR")
        _keys.extend((km, km.keymap_items.new("nemo_kit.pelure_barre", "LEFTMOUSE", "PRESS", **{m: True})) for m in ("alt", "shift"))


def unregister():
    for km, i in _keys:
        km.keymap_items.remove(i)
    _keys.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for n in ("hand", "bars_in", "bars_out", "color_in", "color_out"):
        delattr(bpy.types.Scene, "ak_onion_" + n)
    _was.clear()
