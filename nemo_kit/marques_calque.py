"""Marqueurs posés sur un calque, comme dans After : une image, un commentaire, une durée, une couleur. Ils vivent dans le calque, au temps du calque,
donc ils le suivent quand on le déplace, l'étire ou le copie. La sélection ne vit que dans la session : (identifiant du calque, image)."""
import json
import bpy
from . import dossier, tl_data
from .gfx import fit, text, width
from .reperes import T
from .style import BG, rgb

KEY = "ak_marques_calque"
picked = set()
_said = []                                              # commentaires de ce dessin, écrits par-dessus les barres
_read = {}                                              # texte rangé dans le calque → sa lecture : une timeline se redessine sans cesse


# ---------------------------------------------------------------- lire, écrire
def of(o):
    """[{"f": image, "d": durée en images, "t": commentaire, "c": couleur ou None}], dans l'ordre du temps"""
    s = o.get(KEY) if o is not None else None
    if not s:
        return []
    if s not in _read:
        if len(_read) > 400:
            _read.clear()
        _read[s] = json.loads(s)
    return [dict(m) for m in _read[s]]


def put(o, L):
    """Range les marqueurs : un seul par image, le dernier de la liste gagne"""
    L = sorted({m["f"]: m for m in L}.values(), key=lambda m: m["f"])
    if L:
        s = json.dumps(L, ensure_ascii=False)
        if o.get(KEY) == s:
            return
        o[KEY] = s
    elif KEY in o:
        del o[KEY]
    o.update_tag()                                      # une expression peut les lire


def at(o, f):
    return next((m for m in of(o) if m["f"] == f), None)


def add(o, f, text="", long=0, color=None):
    """Pose un marqueur, ou rend celui qui est déjà à cette image"""
    m = at(o, f)
    if m is None:
        m = {"f": round(f), "d": max(0, round(long)), "t": text, "c": color}
        put(o, of(o) + [m])
    return m


def change(o, f, **k):
    put(o, [{**m, **k} if m["f"] == f else m for m in of(o)])


def remap(o, move):
    """Chaque marqueur va là où « move » envoie son image ; sa durée suit"""
    L = of(o)
    if L:
        put(o, [moved(m, move) for m in L])


def moved(m, move):
    a, b = round(move(m["f"])), round(move(m["f"] + m["d"]))
    return {**m, "f": a, "d": max(0, b - a)}


def shift(objs, d):
    for o in objs:
        remap(o, lambda f: f + d)


def hold(objs):
    """Pendant un geste, tout part des marqueurs du début : f(rang du calque, déplacement)"""
    old = [(o, of(o)) for o in objs]

    def go(i, move=lambda f: f):
        o, L = old[i]
        if L:
            put(o, [moved(m, move) for m in L])
    return go


# ---------------------------------------------------------------- choisis
def is_on(o, m):
    return (o.session_uid, m["f"]) in picked


def chosen(context):
    """[(calque, marqueur)] choisis, encore là, sur un calque libre"""
    return [(o, m) for o in T().layers(context) if not o.hide_select for m in of(o) if is_on(o, m)] if picked else []


def choose(o, f, more=False):
    if not more:
        picked.clear()
    picked.add((o.session_uid, f))


def erase(context):
    """Supprime les marqueurs choisis ; rend leur nombre"""
    L = chosen(context)
    for o in dict.fromkeys(o for o, _m in L):
        put(o, [m for m in of(o) if not is_on(o, m)])
    picked.clear()
    return len(L)


# ---------------------------------------------------------------- la place à l'écran
def lanes(context, rows, subs):
    """[(calque ou contrôle de dossier, bas, haut)] des barres qui portent des marqueurs"""
    t, flat = T(), context.scene.ak_2d
    out = [(o, y0, y1) for _i, o, y0, y1 in rows if KEY in o and not (flat and o.type == "GREASEPENCIL")]
    return out + [(k, y0, y1) for c, p, y0, y1, _d in subs if p == t.ROW_FOLDER for k in [dossier.ctl(c)] if k is not None and KEY in k]


def lag(o):
    return T().late(o, T().BAR)


def hit(context, mx, my, rows, subs):
    """(calque, marqueur, "MOVE" ou "END") sous la souris, ou None"""
    t, r, u = T(), context.region, T().px
    for o, y0, y1 in lanes(context, rows, subs):
        if not y0 <= my < y1 or o.hide_select:
            continue
        L, d = of(o), lag(o)
        for m in sorted(L, key=lambda m: abs(t.x_of(r, m["f"] + d) - mx)):
            if abs(t.x_of(r, m["f"] + d) - mx) <= u(6) and my >= y0 + (y1 - y0) * .3:
                return o, m, "MOVE"
        for m in L:
            if m["d"] and abs(t.x_of(r, m["f"] + m["d"] + d) - mx) <= u(4) and my >= y0 + (y1 - y0) * .3:
                return o, m, "END"
    return None


def under(context, mx, my):
    t = T()
    if not t.foot(context.region)[1] < my < t.marker_band(context.region)[0]:
        return None
    return hit(context, mx, my, *t.rows(context, context.region)[:2])


def tint(m):
    c = m.get("c")
    return tl_data.tint(c) if isinstance(c, int) else tuple(c) if c else (1.0, 1.0, 1.0)


def draw(ctx, p, rows, subs, seen):
    """Sur la barre : une étiquette en haut, son commentaire à droite, et une bande quand il dure"""
    _said.clear()
    t, r, u = T(), ctx.region, T().px
    for o, y0, y1 in lanes(ctx, rows, subs):
        if not seen(y0, y1):
            continue
        L, d, top, low = of(o), lag(o), y1 - u(4), y0 + u(4)
        for m, after in zip(L, L[1:] + [None]):
            x, c, on = t.x_of(r, m["f"] + d), tint(m), is_on(o, m)
            end = t.x_of(r, m["f"] + m["d"] + d)
            if end < -u(200) or x > r.width + u(10):
                continue
            if m["d"]:
                p.rect(max(x, -9), low, min(end, r.width + 9), top, c + (.38,), 0)
                p.rect(max(x, -9), top - u(2), min(end, r.width + 9), top, c + (1,), 0)
                p.rect(end - u(1), low, end + u(.5), top, c + (1,), 0)
            p.rect(x - u(.5), low, x + u(.5), top, rgb(BG, .8), 0)
            for g, q in ((u(1.5), rgb("FFFFFF") if on else rgb(BG, .85)), (0, (*c, 1))):       # un liseré, blanc quand il est choisi
                p.rect(x - u(4) - g, top - u(5) - g, x + u(4) + g, top + g, q, u(1.5))
                p.tri((x - u(4) - g * 1.6, top - u(4.5)), (x + u(4) + g * 1.6, top - u(4.5)), (x, top - u(10) - g * 1.6), q)
            if m["t"]:
                room = (t.x_of(r, after["f"] + d) - u(6) if after else r.width) - x - u(8)
                s = fit(m["t"].replace("\n", " "), u(10), room) if room > u(12) else ""
                if s:
                    p.rect(x + u(6), low + u(1), x + u(11) + width(s, u(10)), top - u(m["d"] and 2), rgb(BG, .72), u(2.5))
                    _said.append((x + u(8.5), (low + top) / 2 - u(3.5), s, u(10), rgb("FFFFFF", .95)))


def write(top):
    """Les commentaires, après les barres ; un calque défilé passe sous les bandes du haut"""
    for a in _said:
        if a[1] < top - u_(9):
            text(*a)


def u_(n):
    return T().px(n)


# ---------------------------------------------------------------- expressions, scripts
def told(o, scene):
    """[(secondes, commentaire, durée en secondes)], comme les expressions et les scripts d'After les attendent"""
    fps = scene.render.fps / scene.render.fps_base
    return [((m["f"] - scene.frame_start) / fps, m["t"], m["d"] / fps) for m in of(o)]


def layer(name):
    return bpy.data.objects.get(name) if isinstance(name, str) else None
