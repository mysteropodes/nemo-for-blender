"""Le dessin du champ d'expression dans la timeline, de ses propositions, de la ligne « Expression : … » et du graphe du résultat"""
from . import expr_notes, expr_saisie, expr_valeurs, exprs, fx_pile, liens_lus
from .expr_saisie import EX, Zone, editing, fault, folds, has, is_open, mono
from .gfx import Pen, clip, fit, icon, text as say_ui, width
from .reperes import T
from .style import ACCENT, ACCENT_HI, BG, DIM, FAINT, GUTTER, PANEL3, TEXT, rgb
from .text_field import cells, match, painted

SHOWN = 8                                               # propositions montrées
RED, WARN = "F08A80", "F2C14E"
COLORS = {"fun": "DCDCAA", "num": "6FD3E8", "str": "E5A97F", "key": "C99BF0", "com": "7E8790", "word": "DAD8D4", "pun": "B5C27A", "op": "B4B2AE"}
ICONS = {"ON": 20, "GRAPH": 40, "WHIP": 60, "WORDS": 79, "BIG": 102}         # à partir de la colonne des valeurs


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
    if Z and expr_saisie.live.pop:
        popup(Z, region, low, high)
    elif expr_saisie.live:
        expr_saisie.live.box = None


def band(x0, y0, x1, y1, low, high):
    return clip(x0, max(y0, low), x1, max(max(y0, low) + 1, min(y1, high)))


def paint(z, low, high):
    u, f, p = T().px, z.f, Pen()
    if z.on and expr_saisie.live.chase:
        z.chase()
        expr_saisie.live.chase = False
    r = expr_notes.rec(z.o, z.p)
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
        if z.on and not expr_saisie.live.dark():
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
    u, (start, items, k) = T().px, expr_saisie.live.pop
    n, first = min(SHOWN, len(items)), max(0, min(k - SHOWN + 1, len(items) - SHOWN))
    first = max(first, expr_saisie.live.first if expr_saisie.live.first <= k < expr_saisie.live.first + SHOWN else first)
    expr_saisie.live.first = first = max(0, min(first, len(items) - n))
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
    expr_saisie.live.box = x0, y0, x0 + w, y1, first, h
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
    from . import tl_places
    u = T().px
    if editing(o, path) or has(o, path):
        icon(p, "OPEN" if is_open(o, path) else "SHUT", u(tl_places.WATCH - 13), cy, u(6), rgb(DIM), u(1.3))
        if fault(o, path):
            warn(p, u(tl_places.WATCH - 28), cy, u(5.5))
            say(u(tl_places.WATCH - 28), cy - u(3.5), "!", u(8), rgb(BG), center=True)


def draw_row(p, say, o, row, y0, y1, w):
    """À gauche : « Expression : Opacité » et ses icônes"""
    from . import tl_places
    u, path = T().px, row[len(EX):]
    r, d = expr_notes.rec(o, path), folds(o).get(path, [0, 0])
    p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb("17161A"), u(5))
    cy = y1 - u(17)
    name = f"Expression : {fx_pile.label(o, path)}"
    room = u(tl_places.VALUE - tl_places.PROP + 5)
    s = next((q for q in (11, 10, 9) if fit(name, u(q), room) == name), 9)
    say(u(tl_places.PROP), cy - u(4), fit(name, u(s), room), u(s), rgb(TEXT, .85))
    X = {k: u(tl_places.VALUE + v) for k, v in ICONS.items()}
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
        warn(p, u(tl_places.WATCH), cy, u(6))
        say(u(tl_places.WATCH), cy - u(4), "!", u(9), rgb(BG), center=True)


# ---------------------------------------------------------------- allumer, couper, montrer le graphe du résultat
def active(o, p):
    r = expr_notes.rec(o, p)
    if r:
        return r["on"]
    D = liens_lus.drivers(o, p)
    if D:
        return not all(d.mute for d in D)
    return any(not m.mute for fc in T().curves_for(o, p) for m in fc.modifiers if m.type in expr_notes.MINE)


def results(context, f0, f1):
    """Pour l'éditeur de graphes : [(couleur, [(image, valeur affichée)])] des propriétés dont on veut le graphe après expression"""
    from . import graph
    sc, out = context.scene, []
    if sc.ak_graph_norm and sc.ak_graph_kind == "VALUE":
        return out                                      # courbes ramenées à la même hauteur : le résultat n'a plus d'échelle commune
    a, b = max(sc.frame_start, int(f0)), min(sc.frame_end, int(f1) + 1)
    for o in T().picked_layers(context):
        for p, q in folds(o).items():
            if not q[1] or p == expr_notes.TEXT or not has(o, p) or not active(o, p) or b <= a:
                continue
            V = [expr_valeurs.out(o, p, exprs.post(o, p, f)) for f in range(a, b + 1)]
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
