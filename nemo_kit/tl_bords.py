"""Points d'entrée et de sortie des calques : on les choisit un par un ou à plusieurs, et on les tire ensemble.
La sélection ne vit que dans la session ; elle retient l'identifiant du calque, qui tient aux renommages et aux annulations."""
from . import dossier, dossiers_lus
from .reperes import T
from .style import BG, rgb

SIDES = ("in", "out")
REACH = 8                                               # largeur, dans la barre, où la souris prend un point
picked = set()                                          # {(identifiant du calque ou du contrôle de dossier, "in" ou "out")}
over = None                                             # le point sous la souris


def key(o, side):
    return o.session_uid, side


def is_on(o, side):
    return o is not None and key(o, side) in picked


def drop():
    """Rend vrai si quelque chose était choisi"""
    had = bool(picked)
    picked.clear()
    return had


def put(o, side, on=True):
    picked.add(key(o, side)) if on else picked.discard(key(o, side))


def chosen(context):
    """{calque ou contrôle: {"in", "out"}} des points choisis. Un calque supprimé ou verrouillé n'en a plus"""
    if not picked:
        return {}
    out = {}
    for o in T().layers(context):
        S = {s for s in SIDES if key(o, s) in picked}
        if S and not o.hide_select:
            out[o] = S
    return out


# ---------------------------------------------------------------- la place des traits
def marks(x0, x1, on=(), hot=None):
    """{côté: milieu du trait}. Barre courte : seuls restent les points choisis ou survolés, serrés vers les bords"""
    u, w = T().px, x1 - x0
    d = min(u(5), w / 4)
    return {s: x0 + d if s == "in" else x1 - d for s in SIDES if w > u(24) or s in on or s == hot}


def lit(o):
    """Ce que cette barre a de choisi, et de survolé"""
    if o is None or o.hide_select:
        return (), None
    return {s for s in SIDES if is_on(o, s)}, over[1] if over and over[0] == o.session_uid else None


def side_at(mx, x0, x1):
    """"in", "out" ou None : le point sous la souris. La zone est plus large que le trait, mais une barre courte garde de quoi être déplacée"""
    u, w = T().px, x1 - x0
    out, inn = u(2), min(u(REACH), w / 3)
    if x0 - out <= mx <= x0 + inn:
        return "in"
    return "out" if x1 - inn <= mx <= x1 + out else None


def in_box(context, rows, subs, rect):
    """[(calque ou contrôle, côté)] des points touchés par un rectangle"""
    region, out, r = context.region, [], T().px(1)
    for o, a, b, y0, y1 in bars(context, rows, subs):
        if y0 > rect[3] or y1 < rect[1]:
            continue
        for s, x in marks(T().x_of(region, a), T().x_of(region, b + 1), SIDES).items():
            if x - r <= rect[2] and x + r >= rect[0]:
                out.append((o, s))
    return out


def bars(context, rows, subs):
    """[(calque ou contrôle de dossier, entrée, sortie, bas, haut)] des barres que l'on peut tirer, au temps de la timeline"""
    t, scene, u = T(), context.scene, T().px
    flat = scene.ak_2d
    out = [(o, *(f + t.late(o) for f in t.span_of(o, scene)), y0 + u(3), y1 - u(3)) for _i, o, y0, y1 in rows if not o.hide_select and not (flat and o.type == "GREASEPENCIL")]
    for c, p, y0, y1, _d in subs:
        if p == t.ROW_FOLDER and not c.ak_lock and dossier.ctl(c):
            r = dossiers_lus.span(c, scene)
            if r:
                out.append((dossier.ctl(c), *(f + t.late(c) for f in r), y0 + u(5), y1 - u(5)))
    return out


# ---------------------------------------------------------------- dessin
def draw(p, o, x0, x1, cy, tint, h=5):
    """Un petit trait à chaque bout, discret, que le calque soit choisi ou non. Point choisi : le même, blanc, avec un contour blanc,
    donc plein et plus épais ; sur une barre très claire, un filet sombre l'en détache"""
    u = T().px
    on, hot = lit(o)
    pale = .3 * tint[0] + .59 * tint[1] + .11 * tint[2] > .75
    for s, x in marks(x0, x1, on, hot).items():
        w = 3 if s in on else 1
        if s in on and pale:
            p.rect(x - u(w + 1), cy - u(h + 3), x + u(w + 1), cy + u(h + 3), rgb(BG, .85), u(w + 1))
        p.rect(x - u(w), cy - u(h + w - 1), x + u(w), cy + u(h + w - 1), rgb("FFFFFF", 1 if s in on else .8 if s == hot else .45), u(w))


# ---------------------------------------------------------------- tirer
def pull(o, sides, span, d):
    """Nouvelle durée : chaque point est borné par l'autre bout de son calque ; les deux ensemble glissent sans s'arrêter"""
    a, b = span
    if len(sides) == 2:
        return a + d, b + d
    return (min(a + d, b), b) if "in" in sides else (a, max(b + d, a))


def grabs(edges, spans):
    """Images que l'aimant peut coller : celles des points tirés"""
    return [spans[o][0] if s == "in" else spans[o][1] + 1 for o, S in edges.items() for s in S]
