"""Le champ d'expression d'After, dans la timeline : la ligne « Expression : Opacité » sous la propriété, et son code en face, dans la zone des barres.
text_field.py tient le texte et le curseur, expr_complete.py les propositions, exprs.py le calcul. Ici : la mise en page, le dessin, la souris et les touches."""
import json
import os
import re
import time
import traceback
import blf
import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty
from . import expr, expr_complete, exprs, fx, js, links, precomp, tl_appui, tl_defile, tl_rows, units
from .machine import CMD
from .gfx import Pen, clip, fit, icon, text as say_ui, width
from .style import ACCENT, ACCENT_HI, BG, DIM, FAINT, GUTTER, PANEL3, TEXT, rgb
from .text_field import Field, cells, inside, match, painted
from .units import T

EX = "\x00EX:"                                         # ligne de la timeline : EX + propriété
VU = "ak_expr_vu"                                      # sur le calque : {propriété: [lignes montrées ou 0, graphe du résultat]} des expressions dépliées
MOST, SHOWN = 8, 8                                     # lignes montrées sans tirer le bord ; propositions montrées
RED, WARN = "F08A80", "F2C14E"
COLORS = {"fun": "DCDCAA", "num": "6FD3E8", "str": "E5A97F", "key": "C99BF0", "com": "7E8790", "word": "DAD8D4", "pun": "B5C27A", "op": "B4B2AE"}
ICONS = {"ON": 20, "GRAPH": 40, "WHIP": 60, "WORDS": 79, "BIG": 102}         # à partir de la colonne des valeurs
PASS = ("TIMER", "WHEEL", "TRACKPAD", "MOUSE", "NDOF", "WINDOW", "BUTTON", "PEN", "ERASER", "EVT", "ACTION", "INBETWEEN", "NONE", "MIDDLE")
live = None                                            # le champ où l'on écrit (Edit), ou rien
aim = ["", ""]                                         # calque et propriété visés par un menu
_scroll, _font = {}, [None]


def clip_get():
    return bpy.context.window_manager.clipboard


def clip_set(s):
    bpy.context.window_manager.clipboard = s


# ---------------------------------------------------------------- ce qui est écrit, ce qui est déplié
def has(o, p):
    return bool(exprs.rec(o, p) or links.drivers(o, p) or expr.has(o, p))


def path_in(o, p):
    """La propriété écrite comme dans After, vue de son propre calque"""
    r = exprs.ref(o, p)
    return r.partition(").")[2] if r and r.startswith("thisComp.layer(") else r


def source(o, p):
    """Le texte de l'expression, en JavaScript ; un lien du pickwhip ou un tremblement posé par un menu s'y écrit aussi"""
    r = exprs.rec(o, p)
    if r:
        return r["t"]
    n, src = links.notes(o).get(p), links.source(o, p)
    if not n or not links.drivers(o, p):
        return links.shown(o, p)
    s = re.sub(r"\bvalue\b", "valeur", n["text"].strip().rstrip(";"))
    s = re.sub(r"(?<![\w.])(sin|cos|tan|abs|min|max|pow|sqrt|floor|ceil|round|exp|log|atan2)\(", r"Math.\1(", s)
    S, D, ci, r = exprs.shape(src or o, n["src"] if src else p) or [], exprs.shape(o, p) or [], n.get("ci"), "value"
    if src:
        r = path_in(src, n["src"])
        r = f"thisComp.layer({json.dumps(src.name, ensure_ascii=False)})." + r if r else "value"
        if n.get("sci") in S:
            r, S = f"{r}[{S.index(n['sci'])}]", []
    if s == "valeur" and ci is None and len(S) >= len(D) > 1:
        return r                                        # un lien tout simple : les deux propriétés entières

    def one(e, k):
        """Une composante : l'ancien langage calcule chaque axe à part"""
        return re.sub(r"\bvaleur\b(?!\s*\[)", lambda _m: r + (f"[{min(k, len(S) - 1)}]" if S else ""), e).replace("valeur", r)
    if len(D) < 2:
        return one(s, 0)
    each = links.split(s)
    return "[" + ", ".join(one(each[k].strip(), k) if each and k < len(each) else one(s, k) if not each and ci in (None, d) else f"value[{k}]" for k, d in enumerate(D)) + "]"


def start_text(o, p):
    return path_in(o, p) or "value"


def folds(o):
    try:
        return json.loads(o.get(VU, "{}"))
    except (TypeError, ValueError):
        return {}


def fold(o, p, on=True, lines=None, post=None):
    d = folds(o)
    if on:
        q = d.get(p, [0, 0])
        d[p] = [q[0] if lines is None else lines, q[1] if post is None else int(post)]
    else:
        d.pop(p, None)
    if d:
        o[VU] = json.dumps(d)
    elif VU in o:
        del o[VU]


def editing(o, p):
    return live is not None and live.path == p and live.name == o.name


def is_open(o, p):
    return editing(o, p) or VU in o and p in folds(o) and has(o, p)


def fault(o, p):
    """(ligne, message) de l'expression qui ne marche pas, ou None"""
    if editing(o, p):
        return live.err
    r = exprs.rec(o, p)
    return (r.get("line", 0), r["err"]) if r and r.get("err") and r["on"] else None


def height(o, p):
    """Hauteur de la ligne « Expression » sous cette propriété, 0 si elle est repliée"""
    if not is_open(o, p):
        return 0
    u = T().px
    t, n = live.f.text if editing(o, p) else source(o, p), folds(o).get(p, [0])[0]
    return int(max(u(36), (n or min(MOST, t.count("\n") + 1)) * line_h() + u(14)) + (u(17) if fault(o, p) else 0))


def below(_context, o, p):
    """La ligne que la timeline ajoute sous une propriété"""
    h = height(o, p) if p and not p.startswith("\x00") else 0
    return [(EX + p, h)] if h else ()


def line_h():
    return int(T().px(16))


def size():
    return T().px(12)


def font():
    if _font[0] is None:
        try:
            _font[0] = blf.load(os.path.join(bpy.utils.system_resource("DATAFILES", path="fonts"), "DejaVuSansMono.woff2"))
        except Exception:
            _font[0] = -1
        if _font[0] < 0:
            _font[0] = 1
    return _font[0]


def cell_w():
    """Largeur d'une case"""
    f = font()
    blf.size(f, size())
    return (blf.dimensions(f, "0" * 21)[0] - blf.dimensions(f, "0")[0]) / 20


def mono(x, y, s, color):
    f = font()
    blf.size(f, size())
    blf.color(f, *color)
    blf.position(f, round(x), round(y), 0)
    blf.draw(f, s)


class Zone:
    """La place d'un champ à l'écran, pour le dessiner et pour viser dedans"""

    def __init__(self, region, o, p, y0, y1):
        u = T().px
        self.o, self.p, self.on, self.err = o, p, editing(o, p), fault(o, p)
        self.f = live.f if self.on else Field(source(o, p))
        self.x0, self.x1, self.bottom = u(5), region.width - u(5), y0
        self.y1, self.y0 = y1 - u(3), y0 + u(4) + (u(17) if self.err else 0)
        self.lh, self.cw = line_h(), cell_w()
        self.gx = self.x0 + int(max(2, len(str(self.f.count))) * self.cw + u(18))        # fin de la colonne des numéros
        self.tx, self.tx1 = self.gx + u(14), self.x1 - u(14)
        self.rows = max(1, int((self.y1 - self.y0 - u(6)) // self.lh))
        self.gap, self.head = self.cw + u(2), T().x_of(region, bpy.context.scene.frame_current)
        self.wide = max(4, int((self.tx1 - self.tx - self.gap) / self.cw))
        self.s = _scroll.setdefault((o.name, p), [0, 0])
        self.s[0] = max(0, min(self.s[0], self.f.count - self.rows))

    @property
    def cut(self):
        """Case où passe la tête de lecture : Blender la dessine par-dessus tout, alors le texte s'écarte d'une lettre pour qu'elle n'en cache aucune"""
        return max(0, int((self.head - self.tx) / self.cw + self.s[1])) if self.tx < self.head < self.tx1 else 1e9

    def chase(self):
        """Fait défiler jusqu'au curseur"""
        k, x = self.f.where(self.f.b)
        s = self.s
        s[0] = min(max(s[0], k - self.rows + 1), k)
        s[1] = 0 if x < self.wide - 1 else min(max(s[1], x - self.wide + 2), max(0, x - 4))

    def base(self, k):
        """Ligne d'écriture de la ligne k"""
        return self.y1 - T().px(4) - (k - self.s[0] + 1) * self.lh + int(self.lh * .28)

    def X(self, x):
        return self.tx + (x - self.s[1]) * self.cw + self.gap * (x >= self.cut)

    def pos(self, mx, my):
        k = self.s[0] + int((self.y1 - T().px(4) - my) // self.lh)
        mx = max(self.tx + (self.cut - self.s[1]) * self.cw, mx - self.gap) if self.tx < self.head < min(mx, self.tx1) else mx
        return self.f.at(max(0, min(self.f.count - 1, k)), max(0, (mx - self.tx) / self.cw + self.s[1]))

    def thumb(self):
        """Ascenseur : (bas, haut), ou None si tout tient"""
        n = self.f.count
        if n <= self.rows:
            return None
        a, b = self.y0 + T().px(3), self.y1 - T().px(3)
        h = max(T().px(12), (b - a) * self.rows / n)
        top = b - (b - a - h) * self.s[0] / (n - self.rows)
        return top - h, top


def zones(context, region):
    t = T()
    return [Zone(region, o, p[len(EX):], y0, y1) for o, p, y0, y1, _c in t.rows(context, region)[1] if p.startswith(EX)]


def hit(region, subs, mx, my):
    """Sur un champ : ("FIELD" ou "FIELD_H" pour son bord du bas, (calque, propriété))"""
    for o, p, y0, y1, _c in subs:
        if p.startswith(EX) and y0 <= my < y1 and not o.hide_select:
            return ("FIELD_H" if my < y0 + T().px(5) else "FIELD"), (o, p[len(EX):])
    return None


# ---------------------------------------------------------------- dessin
def draw(context, subs, low, high, curves=False):
    """Les champs, par-dessus la timeline ; en éditeur de graphes, seulement celui où l'on écrit"""
    region, Z = context.region, None
    for o, p, y0, y1, _c in subs:
        if not p.startswith(EX) or y1 <= low or y0 >= high or curves and not editing(o, p[len(EX):]):
            continue
        z = Zone(region, o, p[len(EX):], y0, y1)
        paint(z, low, high)
        if z.on:
            Z = z
    if Z and live.pop:
        popup(Z, region, low, high)
    elif live:
        live.box = None


def band(x0, y0, x1, y1, low, high):
    return clip(x0, max(y0, low), x1, max(max(y0, low) + 1, min(y1, high)))


def paint(z, low, high):
    u, f, p = T().px, z.f, Pen()
    if z.on and live.chase:
        z.chase()
        live.chase = False
    r = exprs.rec(z.o, z.p)
    off = bool(r and not r["on"]) and not z.on
    p.rect(0, z.bottom + 1, z.x1 + u(5), z.y1 + u(2), rgb("1A191D"))
    p.rect(z.x0, z.y0, z.x1, z.y1, rgb(GUTTER), u(3), rgb(RED if z.err else ACCENT_HI if z.on else PANEL3, .9 if z.on or z.err else 1), 1)
    p.rect(z.x0 + 1, z.y0 + 1, z.gx, z.y1 - 1, rgb("1D1C21"), u(2))
    rows = range(z.s[0], min(f.count, z.s[0] + z.rows + 1))
    (i, j), S = f.sel, f.starts
    if z.err and z.err[0]:
        k = z.err[0] - 1
        if k in rows:
            y = z.base(k) - z.lh * .28
            p.rect(z.x0 + 1, y, z.x1 - 1, y + z.lh, rgb("E5695E", .22))
            p.rect(z.x0 + 1, y, z.x0 + u(3), y + z.lh, rgb("E5695E"))
    if z.on:
        for k in rows:
            a, b = S[k], S[k] + len(f.line(k))
            if i < j and i <= b and j > a:
                x0, x1 = f.where(max(i, a))[1], f.where(min(j, b))[1] + (.5 if j > b else 0)
                y = z.base(k) - z.lh * .28
                p.rect(max(z.tx, z.X(x0)), y, min(z.tx1, z.X(x1 - .001)), y + z.lh, rgb("4A6C7C", .85))
        two = match(f.text, f.b) if i == j else None
        for q in two or ():
            k, x = f.where(q)
            if k in rows and z.X(x) >= z.tx:
                y = z.base(k) - z.lh * .2
                p.rect(z.X(x) - 1, y, z.X(x) + z.cw + 1, y + z.lh * .92, rgb(ACCENT_HI, .16), u(2), rgb(ACCENT_HI, .7), 1)
    th = z.thumb()
    if th:
        p.rect(z.x1 - u(10), th[0], z.x1 - u(4), th[1], rgb(DIM, .45), u(3))
    p.rect(z.x1 / 2 - u(9), z.bottom + u(1.2), z.x1 / 2 + u(9), z.bottom + u(2.6), rgb(DIM, .6), u(1))       # ce bord se tire
    with band(0, z.bottom, z.x1 + u(5), z.y1 + u(2), low, high):
        p.flush()
    L = painted(f.text)
    with band(z.x0, z.y0, z.gx, z.y1, low, high):
        for k in rows:
            n = str(k + 1)
            here = z.on and k == f.spot(f.b)[0]
            mono(z.gx - u(9) - len(n) * z.cw, z.base(k), n, rgb(RED) if z.err and z.err[0] == k + 1 else rgb(TEXT, .8) if here else rgb(FAINT))
    with band(z.tx - 1, z.y0, z.tx1 + 2, z.y1, low, high):
        for k in rows:
            y = z.base(k)
            for x, s, kind in L[k]:
                if x + cells(s) >= z.s[1] and x < z.s[1] + z.wide + 1:
                    for x, s in split(x, s, z.cut):
                        mono(z.X(x), y, s, rgb(COLORS[kind], .45 if off else 1))
        if z.on and not live.dark():
            k, x = f.where(f.b)
            if k in rows:
                y = z.base(k) - z.lh * .2
                p.rect(z.X(x) - u(.5), y, z.X(x) + max(1, u(1)), y + z.lh * .92, rgb("FFFFFF"))
                p.flush()
    if z.err:
        with band(z.x0, z.bottom, z.x1, z.y0, low, high):
            warn(p, z.x0 + u(9), z.bottom + u(12), u(6))
            p.flush()
            say_ui(z.x0 + u(9), z.bottom + u(8.5), "!", u(9), rgb(BG), center=True)
            line = f"Ligne {z.err[0]} : " if z.err[0] else ""
            line = fit(line + z.err[1], u(12), z.x1 - z.x0 - u(26))
            say_ui(aside(z, z.x0 + u(20), width(line, u(12))), z.bottom + u(8), line, u(12), rgb(RED))


def split(x, s, cut):
    """Un mot commencé case x, en deux morceaux s'il passe la case cut"""
    if not x < cut < x + cells(s):
        return ((x, s),)
    k = next(k for k in range(len(s) + 1) if x + cells(s[:k]) >= cut)
    return (x, s[:k]), (x + cells(s[:k]), s[k:])


def aside(z, x, w):
    """À droite de la tête de lecture si elle passait sur ce qu'on va écrire là"""
    n = z.head + T().px(6)
    return n if x - 1 < z.head < x + w and n + w < z.x1 else x


def warn(p, x, y, r):
    p.tri((x, y + r), (x - r * 1.1, y - r * .85), (x + r * 1.1, y - r * .85), rgb(WARN))


def popup(z, region, low, high):
    """La liste des propositions, sous le début du mot"""
    u, (start, items, k) = T().px, live.pop
    n, first = min(SHOWN, len(items)), max(0, min(k - SHOWN + 1, len(items) - SHOWN))
    first = max(first, live.first if live.first <= k < live.first + SHOWN else first)
    live.first = first = max(0, min(first, len(items) - n))
    h, part = u(18), items[first:first + n]
    w = max(cells(q[0].rstrip("(") + ("()" if q[0].endswith("(") else "")) for q in items) * z.cw + u(20)
    hint = max((width(q[2], u(10)) if q[2] else 0 for q in items), default=0)
    w = min(region.width - u(12), max(u(120), w + (hint + u(16) if hint else 0)))
    row, x = z.f.where(start)
    x0 = max(u(4), min(aside(z, z.X(x) - u(9), w), region.width - w - u(6)))
    y1 = z.base(row) - z.lh * .28 - u(2)
    if y1 - n * h - u(6) < low and high - y1 > y1 - low:
        y1 = z.base(row) + z.lh * .8 + u(2) + n * h + u(6)
    y1 = min(high - 1, max(y1, low + n * h + u(8)))
    y0 = y1 - n * h - u(6)
    live.box = x0, y0, x0 + w, y1, first, h
    p = Pen()
    p.rect(x0 + u(2), y0 - u(3), x0 + w + u(2), y1 - u(3), (0, 0, 0, .35), u(5))
    p.rect(x0, y0, x0 + w, y1, rgb("2A2830"), u(5), rgb(ACCENT_HI, .6), 1)
    p.rect(x0 + u(3), y1 - u(3) - (k - first + 1) * h, x0 + w - u(3), y1 - u(3) - (k - first) * h, rgb(ACCENT, .75), u(3))
    if len(items) > n:
        a, b = y0 + u(3), y1 - u(3)
        t = (b - a) * n / len(items)
        top = b - (b - a) * first / len(items)
        p.rect(x0 + w - u(4), top - t, x0 + w - u(2), top, rgb(DIM, .8), u(1))
    p.flush()
    with clip(x0, max(low, y0), x0 + w - u(4), min(high, y1)):
        for i, (s, _w, kind) in enumerate(part):
            y = y1 - u(3) - (i + 1) * h + u(5.5)
            fun = s.endswith("(")
            mono(x0 + u(9), y, s.rstrip("(") + "()" * fun, rgb(COLORS["fun"] if fun else "FFFFFF"))
            if kind:
                say_ui(x0 + w - u(10), y, kind, u(10), rgb(TEXT, .6), right=True)


def mark(p, say, o, path, cy):
    """Sur la ligne de la propriété : le triangle qui déplie l'expression, et l'alerte si elle ne marche pas"""
    from . import skin
    u = T().px
    if editing(o, path) or has(o, path):
        icon(p, "OPEN" if is_open(o, path) else "SHUT", u(skin.WATCH - 13), cy, u(6), rgb(DIM), u(1.3))
        if fault(o, path):
            warn(p, u(skin.WATCH - 28), cy, u(5.5))
            say(u(skin.WATCH - 28), cy - u(3.5), "!", u(8), rgb(BG), center=True)


def draw_row(p, say, o, row, y0, y1, w):
    """À gauche : « Expression : Opacité » et ses icônes"""
    from . import skin
    u, path = T().px, row[len(EX):]
    r, d = exprs.rec(o, path), folds(o).get(path, [0, 0])
    p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb("17161A"), u(5))
    cy = y1 - u(17)
    name = f"Expression : {fx.label(o, path)}"
    room = u(skin.VALUE - skin.PROP + 5)
    s = next((q for q in (11, 10, 9) if fit(name, u(q), room) == name), 9)
    say(u(skin.PROP), cy - u(4), fit(name, u(s), room), u(s), rgb(TEXT, .85))
    X = {k: u(skin.VALUE + v) for k, v in ICONS.items()}
    on = active(o, path) or editing(o, path)
    x = X["ON"]
    if on:
        p.rect(x - u(8), cy - u(8), x + u(8), cy + u(8), rgb(ACCENT, .22), u(3), rgb(ACCENT, .5), 1)
    for q in (-2.4, 2.4):
        p.rect(x - u(5), cy + u(q) - u(.9), x + u(5), cy + u(q) + u(.9), rgb(ACCENT_HI if on else DIM), u(.5))
    if not on:
        p.line([(x - u(4), cy - u(6)), (x + u(4), cy + u(6))], rgb(DIM), u(1.2))
    x, c = X["GRAPH"], rgb(ACCENT_HI if d[1] else DIM)
    if d[1]:
        p.rect(x - u(8), cy - u(8), x + u(8), cy + u(8), rgb(ACCENT, .22), u(3), rgb(ACCENT, .5), 1)
    p.line([(x - u(5.5), cy + u(5.5)), (x - u(5.5), cy - u(5)), (x + u(6), cy - u(5))], c, u(1.2))
    p.line([(x - u(4), cy - u(2.5)), (x - u(1.5), cy + u(3)), (x + u(1.5), cy - u(1.5)), (x + u(5), cy + u(3))], c, u(1.2))
    icon(p, "WHIP", X["WHIP"], cy, u(6.5), rgb(TEXT, .8), u(1.2))
    x = X["WORDS"]
    p.dot(x, cy, u(6.5), rgb(TEXT, .75))
    p.tri((x - u(2), cy + u(3.2)), (x - u(2), cy - u(3.2)), (x + u(3.2), cy), rgb("17161A"))
    x, c = X["BIG"], rgb(DIM)                          # le grand éditeur : une fenêtre et une flèche vers le coin
    p.rect(x - u(5), cy - u(5), x + u(5), cy + u(5), (0, 0, 0, 0), u(1.5), c, u(1.1))
    p.line([(x - u(2), cy - u(2)), (x + u(2.4), cy + u(2.4))], c, u(1.1))
    p.line([(x - u(.4), cy + u(2.6)), (x + u(2.6), cy + u(2.6)), (x + u(2.6), cy - u(.4))], c, u(1.1))
    if fault(o, path):
        warn(p, u(skin.WATCH), cy, u(6))
        say(u(skin.WATCH), cy - u(4), "!", u(9), rgb(BG), center=True)


# ---------------------------------------------------------------- allumer, couper, montrer le graphe du résultat
def active(o, p):
    r = exprs.rec(o, p)
    if r:
        return r["on"]
    D = links.drivers(o, p)
    if D:
        return not all(d.mute for d in D)
    return any(not m.mute for fc in T().curves_for(o, p) for m in fc.modifiers if m.type in expr.MINE)


def switch(o, p):
    if exprs.rec(o, p):
        exprs.switch(o, p)
        return
    on = active(o, p)
    for d in links.drivers(o, p):
        d.mute = on
    for fc in T().curves_for(o, p):
        for m in fc.modifiers:
            if m.type in expr.MINE:
                m.mute = on
        fc.update()
    o.update_tag()


def results(context, f0, f1):
    """Pour l'éditeur de graphes : [(couleur, [(image, valeur affichée)])] des propriétés dont on veut le graphe après expression"""
    from . import graph
    sc, out = context.scene, []
    if sc.ak_graph_norm and sc.ak_graph_kind == "VALUE":
        return out                                      # courbes ramenées à la même hauteur : le résultat n'a plus d'échelle commune
    a, b = max(sc.frame_start, int(f0)), min(sc.frame_end, int(f1) + 1)
    for o in T().picked_layers(context):
        for p, q in folds(o).items():
            if not q[1] or p == exprs.TEXT or not has(o, p) or not active(o, p) or b <= a:
                continue
            V = [exprs.out(o, p, exprs.post(o, p, f)) for f in range(a, b + 1)]
            many = isinstance(V[0], list)
            C = list(zip(*V)) if many else [V]
            if sc.ak_graph_kind == "SPEED":
                n = graph.fps(sc)
                D = [[(y - x) * n for x, y in zip(c, c[1:])] for c in C]
                C = [[sum(v * v for v in q) ** .5 for q in zip(*D)]] if many else D
                many = False
            for i, c in enumerate(C):
                out.append((graph.AXES[i % 4] if many else RED, [(a + k, v) for k, v in enumerate(c)]))
    return out


# ---------------------------------------------------------------- écrire
class Edit:
    """Une expression en train d'être écrite"""

    def __init__(self, o, p, text=None):
        self.name, self.path, self.was = o.name, p, exprs.rec(o, p)
        self.had = source(o, p) if has(o, p) else ""
        self.err = fault(o, p)
        self.f = Field(self.had or start_text(o, p), whole=True)
        self.tried = self.synced = self.f.text
        self.free = js.available() and (bool(self.was) or not self.had)       # un lien ou un tremblement ne se remplace qu'à la validation
        self.shown = False                              # l'essai en cours a changé le calque
        self.pop, self.first, self.box, self.chase, self.cost, self.touch = None, 0, None, True, 0.0, time.monotonic()
        if text is not None:
            self.f.set(text)

    @property
    def o(self):
        return bpy.data.objects.get(self.name)

    def dark(self):
        """Curseur éteint : il clignote quand on s'arrête"""
        return (time.monotonic() - self.touch) % 1.06 > .6

    def names(self, kind, layer=None, effect=None):
        o = bpy.context.scene.objects.get(layer) if layer else self.o
        if kind == "layer":
            return [x.name for x in T().layers(bpy.context)]
        if kind == "comp":
            return [s.name for s in bpy.data.scenes if units.in_comp(s)]
        st = [q for q in fx.stack(o) if q[1] in fx.FX] if o else []
        if kind == "effect":
            return [fx.title(o, i, k) for i, k, _on in st]
        n = int(effect) if effect.isdigit() else 0
        i, k = next(((i, k) for c, (i, k, _on) in enumerate(st, 1) if c == n or effect.lower() in {x.lower() for x in fx.names(o, i, k)}), (0, None))
        if kind == "param":
            return [q[1][0] for q in exprs.settings(o, i, k)] if k else []
        if k == "object":                               # « shape » : la sorte de ce que rend l'effet, puis les noms rangés dedans
            v = exprs.data(o.get(fx.prop(i, "objet"), ""))
            return ["object", *(v if isinstance(v, dict) else ())]
        return [{"string": "string", "array": "array", "matrix": "array", "layer": "layer", "menu": "prop", "integer": "prop"}.get(k, "prop array")] if k else []

    def look(self, force=False):
        """Cherche des propositions"""
        self.first = 0
        try:
            at, L = expr_complete.suggest(self.f.text, self.f.b, self.names, force) if self.f.a == self.f.b else (0, [])
        except Exception:
            traceback.print_exc()
            L = []
        self.pop = (at, L, 0) if L else None

    def take(self, k=None):
        at, L, i = self.pop
        expr_complete.accept(self.f, at, L[i if k is None else k])
        self.pop = None
        if self.f.text[self.f.b - 1:self.f.b] in tuple("\"'"):
            self.look()

    # -------------------------------------------------- clavier
    def key(self, kind, char="", shift=False, alt=False, cmd=False, ctrl=False):
        """Une touche. Rend « OK » pour valider, « NO » pour annuler, sinon rien"""
        f, pop, was = self.f, self.pop, self.f.text
        self.touch, self.chase, self.pop = time.monotonic(), True, None
        mac = CMD == "oskey"
        word, end = (alt, cmd) if mac else (cmd, False)
        far = "line" if end else "word" if word else "char"
        if kind == "ESC":
            return None if pop else "NO"
        if kind == "NUMPAD_ENTER" or kind == "RET" and cmd:
            return "OK"
        if kind in ("RET", "TAB") and pop and not shift:
            self.pop = pop
            self.take()
        elif kind == "RET":
            f.newline()
        elif kind == "TAB":
            f.tab(shift)
        elif kind in ("UP_ARROW", "DOWN_ARROW"):
            d = 1 if kind[0] == "D" else -1
            if pop and not (shift or cmd or alt):
                self.pop = pop[0], pop[1], (pop[2] + d) % len(pop[1])
            elif cmd:
                f.move(d, "all", shift)
            else:
                f.rise(d, shift)
        elif kind in ("PAGE_UP", "PAGE_DOWN"):
            f.rise(8 if kind[5] == "D" else -8, shift)
        elif kind in ("LEFT_ARROW", "RIGHT_ARROW"):
            f.move(1 if kind[0] == "R" else -1, far, shift)
        elif kind in ("HOME", "END"):
            f.move(1 if kind == "END" else -1, "all" if cmd else "line", shift)
        elif kind in ("BACK_SPACE", "DEL"):
            f.erase(1 if kind == "DEL" else -1, far)
            if f.text != was and pop:
                self.look()
        elif ctrl and mac and kind in "AE":
            f.move(1 if kind == "E" else -1, "line", shift)
        elif ctrl and kind == "SPACE":
            self.look(True)
        elif cmd and not alt and kind in "ACXVZY" and len(kind) == 1:
            if kind == "A":
                f.every()
                self.chase = False
            elif kind == "V":
                f.insert(clip_get())
            elif kind in "CX":
                if f.picked:
                    clip_set(f.picked)
                    if kind == "X":
                        f.insert("")
            elif kind == "Y" or shift:
                f.redo()
            else:
                f.undo()
        elif char and not cmd and (not ctrl or alt):    # Option + touche : { [ ] } | ~ sur un clavier français
            f.type(char)
            self.look()
        else:
            self.pop, self.chase = pop, False
        return None

    # -------------------------------------------------- calcul
    def tick(self):
        """Quand on s'arrête d'écrire : l'essai à l'écran. Rend vrai s'il faut redessiner"""
        o, now = self.o, self.f.text
        if o is None:
            return False
        r = exprs.rec(o, self.path)
        if now == self.tried and self.shown and r and r["t"] != self.synced:          # écrit entre-temps dans le grand éditeur
            self.f.set(r["t"])
            self.tried = self.synced = self.f.text
            return True
        if now == self.tried or self.pop or time.monotonic() - self.touch < max(.35, min(2, self.cost * 4)):
            return False
        return self.attempt()

    def attempt(self):
        self.tried = self.f.text
        if not self.free or not self.tried.strip():
            return False
        t, o = time.monotonic(), self.o
        exprs.put(o, self.path, self.tried, hold=True)
        r = exprs.rec(o, self.path)
        self.shown, self.synced, self.cost = True, r["t"], time.monotonic() - t
        self.err = (r.get("line", 0), r["err"]) if r.get("err") else None
        T().redraw()
        return True

    def keep(self):
        """Valide"""
        global live
        live, o, p, t = None, self.o, self.path, self.f.text
        if o is None:
            return
        if t == self.had and not self.shown:            # rien n'a bougé
            fold(o, p)
            return
        if t == self.had and self.was:
            exprs.restore(o, p, self.was)
            return
        if not t.strip():
            links.remove(o, p)
            fold(o, p, False)
        elif js.available():
            if self.shown and t == self.tried and not self.err:
                exprs._held.discard((o.name, p))        # déjà calculée
            else:
                exprs.put(o, p, t)
            fold(o, p)
        else:
            links.put(o, p, None, t)
            fold(o, p)
        bpy.ops.ed.undo_push(message="Expression")
        T().redraw()

    def drop(self):
        """Annule : l'expression d'avant revient, ou rien s'il n'y en avait pas"""
        global live
        live, o = None, self.o
        if o is None:
            return
        if self.shown:
            exprs.restore(o, self.path, self.was)
        T().redraw()


def close(ok=True):
    if live:
        live.keep() if ok else live.drop()


# ---------------------------------------------------------------- ouvrir
def timeline(context):
    """(fenêtre, zone, région des barres) de la timeline : celle d'ici, sinon la première affichée"""
    t = T()
    L = [(context.window, context.area)] if context.area and context.area.type == "DOPESHEET_EDITOR" else []
    L += [(w, a) for w in context.window_manager.windows for a in w.screen.areas if a.type == "DOPESHEET_EDITOR"]
    for w, a in L:
        r = next((r for r in a.regions if r.type == "WINDOW"), None)
        if r and w:
            with context.temp_override(window=w, screen=w.screen, area=a, region=r):
                if t.is_open(bpy.context):
                    return w, a, r
    return None


def row_of(context, region, o, p):
    return next((q for q in T().rows(context, region)[1] if q[0] == o and q[1] == EX + p), None)


def can(o, p):
    from . import trace
    return o is not None and p != trace.PATH and (p != exprs.TEXT or o.type == "FONT")


def edit(context, o, p, text=None):
    """Ouvre le champ dans la timeline ; faux si la propriété ne peut pas s'y montrer"""
    q = timeline(context) if can(o, p) and T() else None
    if not q:
        return False
    close()
    t, fresh = T(), None
    if p == units.OPA and "ak_opacite" not in o:
        t.prepare_opacity(o)
    if p == exprs.TEXT and "ak_texte" not in o:
        o["ak_texte"] = 0.0
    if p not in t.shown(o):
        fresh = set(t.shown(o))
        t.show(o, fresh | {p})
    with context.temp_override(window=q[0], screen=q[0].screen, area=q[1], region=q[2]):
        r = bpy.ops.nemo_kit.expr_field("INVOKE_DEFAULT", name=o.name, path=p, text=text or "", fill=int(text is not None))
        if "RUNNING_MODAL" in r:
            return True
    if fresh is not None:
        t.show(o, fresh)
    return False


def pick(context, o):
    if not o.select_get():
        T().pick(context, [o])
    context.view_layer.objects.active = o


def insert(context, s, whole=None, all=False):
    """Écrit au curseur ; si on n'écrivait pas, l'expression visée devient ce texte, comme dans After"""
    if live:
        live.f.set(s) if all else live.f.insert(whole if whole and live.f.sel == (0, len(live.f.text)) else s)
        live.touch, live.chase, live.pop = time.monotonic(), True, None
        T().redraw()
        return True
    o = bpy.data.objects.get(aim[0])
    return bool(o) and edit(context, o, aim[1], whole or s)


class AK_OT_expr_field(bpy.types.Operator):
    "Écrire l'expression dans la timeline. Entrée du pavé numérique, Cmd + Entrée ou clic dehors : valider. Échap : annuler"
    bl_idname = "nemo_kit.expr_field"
    bl_label = "Écrire l'expression"
    bl_options = {"INTERNAL"}
    name: StringProperty()
    path: StringProperty()
    text: StringProperty()
    fill: IntProperty()

    def invoke(self, context, event):
        global live
        o, t, sc = bpy.data.objects.get(self.name), T(), context.scene
        if o is None or live:
            return {"CANCELLED"}
        live = self.e = Edit(o, self.path, self.text if self.fill else None)
        q = row_of(context, context.region, o, self.path)
        if q is None:
            live = None
            return {"CANCELLED"}
        self.region, self.area, self.drag, self.last, self.lit, self.blink, self.shape = context.region, context.area, None, (0, 0, 0, 0), 0, None, None
        self.reach(context)
        self.timer = context.window_manager.event_timer_add(.1, window=context.window)
        context.window_manager.modal_handler_add(self)
        t.redraw()
        return {"RUNNING_MODAL"}

    def reach(self, context):
        """Fait défiler la timeline jusqu'au champ"""
        t, sc, o = T(), context.scene, self.e.o
        q = row_of(context, self.region, o, self.e.path)
        if q:
            low, high = t.foot(self.region)[1] + t.px(2), t.marker_band(self.region)[0]
            if q[2] < low:
                sc.ak_defile = int(sc.ak_defile + min(low - q[2], high - q[3]))
            elif q[3] > high:
                sc.ak_defile = int(max(0, sc.ak_defile - (q[3] - high)))

    def zone(self, context):
        q = row_of(context, self.region, self.e.o, self.e.path)
        return q and Zone(self.region, self.e.o, self.e.path, q[2], q[3])

    @tl_appui.starts
    def modal(self, context, event):
        if live is not self.e:                          # fini : on attend un battement, pour ne voler aucun clic
            return self.end(context) if event.type.startswith("TIMER") else {"PASS_THROUGH"}
        try:
            if self.e.o is None or self.region.width < 8:
                raise ReferenceError
            return self.event(context, event)
        except ReferenceError:                          # calque supprimé ou volet fermé
            self.clear()
            return self.end(context)
        except Exception:
            traceback.print_exc()
            return {"RUNNING_MODAL"}

    def clear(self):
        global live
        if live is self.e:
            live = None

    def end(self, context):
        context.window_manager.event_timer_remove(self.timer)
        if context.window:
            context.window.cursor_modal_restore()
        T().redraw()
        return {"FINISHED"}

    def cancel(self, context):
        self.clear()

    def event(self, context, event):
        k, e, down = event.type, self.e, event.value in {"PRESS", "DOUBLE_CLICK"}
        if k.startswith("TIMER"):
            n = e.f.count, bool(e.err)
            if e.tick():
                self.region.tag_redraw()
            if self.blink != e.dark():
                self.blink = e.dark()
                self.region.tag_redraw()
            if n != (e.f.count, bool(e.err)):
                self.resize(context)
            return {"PASS_THROUGH"}
        if k in {"LEFTMOUSE", "RIGHTMOUSE", "MIDDLEMOUSE"} or k.startswith(PASS):
            return self.mouse(context, event, k, down)
        if down:
            n = e.f.count
            r = e.key(k, event.unicode, event.shift, event.alt, getattr(event, CMD), event.ctrl)
            if r:
                close(r == "OK")
                T().redraw()
            elif n != e.f.count:
                self.resize(context)
            self.region.tag_redraw()
        return {"RUNNING_MODAL"}                        # aucune touche ne part ailleurs

    def resize(self, context):
        self.reach(context)
        T().redraw()

    def mouse(self, context, event, k, down):
        e, u = self.e, T().px
        mx, my = event.mouse_x - self.region.x, event.mouse_y - self.region.y
        here = 0 <= mx < self.region.width and 0 <= my < self.region.height
        b = e.box if e.pop else None
        on_list = bool(b) and here and b[0] <= mx <= b[2] and b[1] <= my <= b[3]
        if k in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"} and self.drag is None and not on_list and not here:
            return {"PASS_THROUGH"}
        z = self.zone(context)
        if z is None:
            close()
            return {"PASS_THROUGH"}
        band_ = T().foot(self.region)[1] < my < T().marker_band(self.region)[0]
        on = here and band_ and z.bottom <= my <= z.y1 + u(3)
        if k in {"MOUSEMOVE", "INBETWEEN_MOUSEMOVE"}:
            if self.drag == "BAR":
                a, c = z.y0, z.y1
                z.s[0] = max(0, min(z.f.count - z.rows, round((c - my) / max(1, c - a) * z.f.count - z.rows / 2)))
            elif self.drag:
                p, (a, c) = z.pos(mx, my), self.drag
                q = e.f.word(p) if self.lit == 2 else e.f.row(p) if self.lit == 3 else (p, p)
                e.f.a, e.f.b = (a, max(c, q[1])) if p >= a else (c, min(a, q[0]))
                e.touch, e.chase = time.monotonic(), True
            else:
                s = "DEFAULT" if on_list or not on else "MOVE_Y" if my < z.bottom + u(5) else "TEXT" if z.gx < mx < z.x1 - u(12) else "DEFAULT"
                if s != self.shape:
                    context.window.cursor_modal_set(s) if on or on_list else context.window.cursor_modal_restore()
                    self.shape = s
                return {"RUNNING_MODAL"} if on or on_list else {"PASS_THROUGH"}
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if k in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN"} and (on or on_list):
            d = {"WHEELUPMOUSE": -1, "WHEELDOWNMOUSE": 1}.get(k) or (event.mouse_y - event.mouse_prev_y) / z.lh
            if on_list:
                e.pop = *e.pop[:2], max(0, min(len(e.pop[1]) - 1, e.pop[2] + (1 if d > 0 else -1)))
            elif z.thumb():
                self.roll = getattr(self, "roll", 0) + d
                z.s[0] = max(0, min(z.f.count - z.rows, z.s[0] + int(self.roll)))
                self.roll -= int(self.roll)
            else:
                return {"PASS_THROUGH"}
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if k == "LEFTMOUSE" and event.value == "RELEASE" and self.drag:
            self.drag = None
            return {"RUNNING_MODAL"}
        if not down or k not in {"LEFTMOUSE", "RIGHTMOUSE"}:
            return {"PASS_THROUGH"}
        if on_list:
            i = b[4] + int((b[3] - u(3) - my) // b[5])
            if k == "LEFTMOUSE" and 0 <= i < len(e.pop[1]):
                e.take(i)
                e.touch, e.chase = time.monotonic(), True
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        e.pop = None
        if k == "RIGHTMOUSE" and on:
            menu(context, e.o, e.path)
            return {"RUNNING_MODAL"}
        if on:
            if my < z.bottom + u(5):
                bpy.ops.nemo_kit.expr_size("INVOKE_DEFAULT", name=e.name, path=e.path)
                return {"RUNNING_MODAL"}
            if mx > z.x1 - u(12) and z.thumb():
                self.drag = "BAR"
                return {"RUNNING_MODAL"}
            now, (t0, x, y, n) = time.monotonic(), self.last
            n = n % 3 + 1 if now - t0 < .4 and abs(mx - x) + abs(my - y) < u(5) else 2 if event.value == "DOUBLE_CLICK" and n < 2 else 1
            self.last, p = (now, mx, my, n), z.pos(mx, my)
            self.lit = 3 if mx < z.gx else n            # sur le numéro : toute la ligne
            a, c = e.f.row(p) if self.lit == 3 else e.f.word(p) if n == 2 else (e.f.a, p) if event.shift else (p, p)
            e.f.go(a)
            e.f.go(c, True)
            self.drag, e.touch, e.chase = (a, c), now, True
            self.region.tag_redraw()
            return {"RUNNING_MODAL"}
        if k == "LEFTMOUSE" and self.own_icon(context, event):
            return {"PASS_THROUGH"}                     # fouet ou menu du langage : ils écrivent au curseur
        close()
        return {"PASS_THROUGH"}

    def own_icon(self, context, event):
        from . import skin
        r = next((r for r in self.area.regions if r.type == "CHANNELS"), None)
        if r is None or not (r.x <= event.mouse_x < r.x + r.width and r.y <= event.mouse_y < r.y + r.height):
            return False
        q, x, y, u = row_of(context, r, self.e.o, self.e.path), event.mouse_x - r.x, event.mouse_y - r.y, T().px
        return bool(q) and q[2] <= y < q[3] and any(abs(x - u(skin.VALUE + ICONS[n])) <= u(9) for n in ("WHIP", "WORDS"))


class AK_OT_expr_size(bpy.types.Operator):
    "Tirer le bord du champ d'expression : plus ou moins de lignes"
    bl_idname = "nemo_kit.expr_size"
    bl_label = "Hauteur du champ d'expression"
    bl_options = {"INTERNAL"}
    name: StringProperty()
    path: StringProperty()

    @tl_appui.follows
    def invoke(self, context, event):
        o = bpy.data.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        self.y, self.old = event.mouse_y, folds(o).get(self.path)
        q = row_of(context, context.region, o, self.path)
        if q is None:
            return {"CANCELLED"}
        self.n = Zone(context.region, o, self.path, q[2], q[3]).rows
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        o = bpy.data.objects.get(self.name)
        if o is None:
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            n = max(1, min(40, round(self.n + (self.y - event.mouse_y) / line_h())))
            if n != self.n or folds(o).get(self.path, [0])[0]:
                fold(o, self.path, lines=n)
                T().redraw()
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            fold(o, self.path, bool(self.old), *(self.old or ()))
            T().redraw()
            return {"CANCELLED"}
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


# ---------------------------------------------------------------- fouet
def reach(context, region, o, p, mx, my):
    """Ce que vise le fouet : (texte à écrire au curseur, texte si toute l'expression est remplacée), ou None"""
    from . import skin
    t = T()
    rows, subs, y_top, _h = t.rows(context, region)
    if not t.foot(region)[1] < my < t.marker_band(region)[0]:
        return None
    row, sub = t.row_at(rows, y_top, my), t.row_at(subs, y_top, my)
    q = row[1] if row else precomp.ctl(sub[0]) if sub and sub[1] == t.ROW_FOLDER else sub[0] if sub else None
    if q is None:
        return None
    lead = "" if q == o else f"thisComp.layer({json.dumps(q.name, ensure_ascii=False)})."
    if row or sub[1] == t.ROW_FOLDER:
        s = lead[:-1] or "thisLayer"
        return s, s
    path, ci = sub[1], sub[4]
    if path.startswith(skin.FX_ROW):
        s = next((f"{lead}effect({json.dumps(fx.title(q, i, k), ensure_ascii=False)})" for i, k, _on in fx.stack(q) if skin.FX_ROW + str(i) == path), None)
        return s and (s, s)
    path = path[len(EX):] if path.startswith(EX) else path
    if path.startswith("\x00") or (q, path) == (o, p):
        return None
    s = path_in(q, path)
    if not s:
        return None
    S, D = exprs.shape(q, path) or [], exprs.shape(o, p) or []
    if len(S) > 1 and ci is None and not sub[1].startswith(EX):          # lâché sur le X d'une position : sa première valeur
        ci = next((i for i, _v, xa, xb in t.value_boxes(q, path, ci) if xa - t.px(3) <= mx <= xb + t.px(3)), None)
    s = lead + s
    if len(S) > 1 and ci in S:
        s, S = f"{s}[{S.index(ci)}]", []
    if len(D) > 1 and not S:
        return s, f"temp = {s};\n[{', '.join(['temp'] * len(D))}]"
    return s, s + "[0]" * (len(S) > 0 and not D and p != exprs.TEXT)


class AK_OT_expr_whip(bpy.types.Operator):
    "Tirer jusqu'à une propriété, un calque ou un effet : sa référence s'écrit dans l'expression"
    bl_idname = "nemo_kit.expr_whip"
    bl_label = "Fouet d'expression"
    bl_options = {"INTERNAL"}
    name: StringProperty()
    path: StringProperty()

    @tl_appui.follows
    def invoke(self, context, event):
        self.at = event.mouse_region_x, event.mouse_region_y
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def rolled(self, d):
        self.at = self.at[0], self.at[1] + d

    @tl_defile.rolling(lambda self, event: True)
    def modal(self, context, event):
        t, o = T(), bpy.data.objects.get(self.name)
        if event.type == "MOUSEMOVE":
            t.whip = (*self.at, event.mouse_region_x, event.mouse_region_y)
            t.redraw()
        elif event.type in {"ESC", "RIGHTMOUSE"} or event.type == "LEFTMOUSE" and event.value == "RELEASE":
            t.whip = None
            t.redraw()
            q = reach(context, context.region, o, self.path, event.mouse_region_x, event.mouse_region_y) if o and event.type == "LEFTMOUSE" and tl_defile.seen(context, event.mouse_region_y) else None
            if q:
                aim[:] = self.name, self.path
                insert(context, *q)
            return {"FINISHED"}
        return {"RUNNING_MODAL"}


# ---------------------------------------------------------------- clics dans la colonne des calques
def click(op, context, event, sub, mx):
    """Clic sur la ligne « Expression ». op : l'opérateur des clics de la timeline, qui ouvre les menus au relâchement"""
    from . import skin
    o, p, u = sub[0], sub[1][len(EX):], T().px
    if o.hide_select:
        return True
    pick(context, o)
    k = next((k for k, x in ICONS.items() if abs(mx - u(skin.VALUE + x)) <= u(9.5)), None)
    if k == "ON":
        switch(o, p)
    elif k == "GRAPH":
        on = not folds(o).get(p, [0, 0])[1]
        fold(o, p, post=on)
        if on and not context.scene.ak_graph:
            op.report({"INFO"}, "Le résultat de l'expression se verra dans l'éditeur de graphes (Maj+F3)")
    elif k == "WHIP":
        bpy.ops.nemo_kit.expr_whip("INVOKE_DEFAULT", name=o.name, path=p)
    elif k == "WORDS":
        aim[:] = o.name, p
        op.menu = "AK_MT_words"
    elif k == "BIG":
        bpy.ops.nemo_kit.expr_editor("INVOKE_DEFAULT", path=p)
    elif event.value == "DOUBLE_CLICK":
        edit(context, o, p)
    return True


def press(context, kind, d):
    """Clic dans un champ, ou sur son bord du bas"""
    pick(context, d[0])
    if kind == "FIELD_H":
        bpy.ops.nemo_kit.expr_size("INVOKE_DEFAULT", name=d[0].name, path=d[1])
    else:
        edit(context, *d)
    return {"FINISHED"}


def unfold(o, P):
    """EE : toutes les expressions du calque, dépliées"""
    P = P + [p for p in T().base_props(o) if p not in P and expr.has(o, p)]
    for p in P:
        fold(o, p)
    return P


def twirl(o, p):
    """Le triangle de la propriété"""
    fold(o, p, not is_open(o, p))


def stopwatch(op, context, o, p):
    """Alt + clic sur le chronomètre : crée l'expression et ouvre le champ ; s'il y en a une, l'enlève, comme dans After"""
    pick(context, o)
    context.window_manager.ak_expr_path = p
    if has(o, p):
        links.remove(o, p)
        fold(o, p, False)
        op.report({"INFO"}, "Expression supprimée")
    elif not edit(context, o, p):
        op.menu = "AK_MT_expr_prop"


# ---------------------------------------------------------------- menus et commandes
class AK_OT_expr_open(bpy.types.Operator):
    "Écrire l'expression de cette propriété, dans la timeline"
    bl_idname = "nemo_kit.expr_open"
    bl_label = "Expression"
    path: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    ci: IntProperty(default=-1, options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return bool(T()) and context.object is not None

    def execute(self, context):
        p = self.path or context.window_manager.ak_expr_path or "location"
        if not edit(context, context.object, p):        # pas de timeline à l'écran, ou calque caché : la petite fenêtre
            bpy.ops.nemo_kit.expr_text("INVOKE_DEFAULT", path=p, ci=self.ci)
        return {"FINISHED"}


class AK_OT_expr_do(bpy.types.Operator):
    "Agir sur l'expression"
    bl_idname = "nemo_kit.expr_do"
    bl_label = "Expression"
    bl_options = {"INTERNAL"}
    do: EnumProperty(items=[(k, k, "") for k in ("CUT", "COPY", "PASTE", "ALL", "BIG", "SWITCH", "FREEZE", "REMOVE")])

    def execute(self, context):
        o, p, d = bpy.data.objects.get(aim[0]), aim[1], self.do
        if o is None:
            return {"CANCELLED"}
        if d in {"CUT", "COPY", "PASTE", "ALL"}:
            if not live:
                if d == "COPY":
                    clip_set(source(o, p))
                    return {"FINISHED"}
                edit(context, o, p)
            if live:
                live.key({"CUT": "X", "COPY": "C", "PASTE": "V", "ALL": "A"}[d], cmd=True)
        else:
            close()
            pick(context, o)
            if d == "BIG":
                bpy.ops.nemo_kit.expr_editor("INVOKE_DEFAULT", path=p)
            elif d == "FREEZE" and exprs.rec(o, p):
                bpy.ops.nemo_kit.expr("EXEC_DEFAULT", do="FREEZE", path=p)
            elif d != "FREEZE":
                switch(o, p) if d == "SWITCH" else links.remove(o, p)
                bpy.ops.ed.undo_push(message="Expression")
        T().redraw()
        return {"FINISHED"}


class AK_MT_expr_field(bpy.types.Menu):
    bl_label = "Expression"

    def draw(self, context):
        l, o = self.layout, bpy.data.objects.get(aim[0])
        if o is None:
            return
        r = exprs.rec(o, aim[1])
        for d, name, i in (("CUT", "Couper", "NONE"), ("COPY", "Copier", "COPYDOWN"), ("PASTE", "Coller", "PASTEDOWN"), ("ALL", "Tout sélectionner", "NONE"), ("BIG", "Grand éditeur d'expression…", "WORDWRAP_ON"),
                           ("SWITCH", "Désactiver l'expression" if active(o, aim[1]) else "Activer l'expression", "NONE"), ("FREEZE", "Convertir l'expression en images clés", "NONE"), ("REMOVE", "Supprimer l'expression", "X")):
            c = l.column()
            c.enabled = d != "FREEZE" or bool(r)
            c.operator("nemo_kit.expr_do", text=name, icon=i).do = d
            if d == "ALL":
                l.separator()
                l.menu("AK_MT_words", text="Insérer une expression")
            elif d == "BIG":
                l.separator()


def menu(context, o, p):
    aim[:] = o.name, p
    bpy.ops.wm.call_menu(name="AK_MT_expr_field")


@bpy.app.handlers.persistent
def _loaded(*_a):
    global live
    live = None
    _scroll.clear()


classes = (AK_OT_expr_field, AK_OT_expr_size, AK_OT_expr_whip, AK_OT_expr_open, AK_OT_expr_do, AK_MT_expr_field)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.load_pre.append(_loaded)
    tl_rows.below.append(below)


def unregister():
    global live
    live = None
    if below in tl_rows.below:
        tl_rows.below.remove(below)
    if _loaded in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_loaded)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
