"""Le dessin du panneau Projet : la fiche de l'élément choisi, les filtres, la liste ou la grille, et la barre du bas.
Le volet de Blender ne fait que réserver la place (project.py) ; tout ce qui se clique est noté dans projet_zones.py, projet_souris.py en fait des gestes."""
from types import SimpleNamespace
import bpy
from . import comp_lu, projet_filtres as F, projet_ligne as V, projet_lu as P, projet_vignettes as pics, projet_zones as Z, sound, tc
from .comp import get_background
from .gfx import Pen, arc, clip, fit, icon, text, width
from .projet_filtres import RED, WHITE
from .style import ACCENT, ACCENT_HI, BG, DIM, FAINT, PANEL3, TEXT, rgb
from .tl_data import tint

CARD, HEAD, FOOT, GAP = 58, 20, 30, 6                   # hauteurs, en points : la fiche, les titres de colonnes, la barre du bas ; l'écart entre eux
CLEAR = (0, 0, 0, 0)
TOOLS = (("IMPORT", "Importer"), ("COMP", "Nouvelle compo"), ("FOLDER", "Nouveau dossier"), ("TIDY", "Ranger…"))
now = {}                                                # ce que montre le volet : rempli par project.py à chaque mise en page
need = {}                                               # région → hauteur que le dessin aurait voulue : project.py la réserve au tour suivant


def s_():
    return bpy.context.preferences.system.ui_scale


def ellipsis(t, size, w):
    return t if width(t, size) <= w else fit(t, size, w)


# ---------------------------------------------------------------- ce qu'on dit d'un élément
def suffix(x):
    if x.kind in {"COMP", "SCENE"}:
        return "Compo" if x.kind == "COMP" else "3D"
    e = x.name.rpartition(".")[2]
    return e.upper()[:5] if x.kind != "FOLDER" and e != x.name else ""


def length(x):
    """Sa durée, « 4:12 » ; vide pour une image"""
    if x.kind == "COMP":
        c = x.ids[0]
        n = (c.frame_end + 1 - c.frame_start) * c.render.fps_base / c.render.fps
    elif x.kind == "SOUND":
        q = sound.peaks(x.path)
        n = len(q[1]) / q[0] if q else 0
    elif x.kind == "MOVIE":
        i = next((i for i in x.ids if isinstance(i, bpy.types.Image)), None)
        r = bpy.context.scene.render
        n = i.frame_duration * r.fps_base / r.fps if i is not None and i.has_data and i.frame_duration > 1 else 0
    else:
        n = 0
    return f"{int(n // 60)}:{int(n % 60):02d}" if n else ""


def about(x):
    """Les deux lignes sous le nom"""
    uses, lost = P.known()
    n = len({q for q, _o in uses.get(x.key, ())})
    used = f"Dans {n} compo{'s' * (n > 1)}" if n else "Inutilisé" if x.kind in P.MEDIA else ""
    if x.kind == "FOLDER":
        n = len(P.content(x.key[2:]))
        return f"{n} élément{'s' * (n > 1)}", ""
    if x.key in lost:
        return "Fichier introuvable", used
    if x.kind in {"COMP", "SCENE"}:
        c = x.ids[0]
        r = c.render
        return f"{r.resolution_x} × {r.resolution_y}, {r.fps / r.fps_base:g} i/s", f"Durée {tc.length(c, c.frame_end + 1 - c.frame_start)}"
    a = " · ".join(q for q in (V.size(x).replace("×", " × "), length(x)) if q)
    return a or {"SOUND": "Son", "DATA": "Données"}.get(x.kind, ""), used      # une suite dont rien n'est encore lu n'a pas de taille


# ---------------------------------------------------------------- petites pièces
def folder(p, x, y, w, h, c, opened=False):
    """Un dossier, teinté par son étiquette, un peu éteint pour laisser parler les images"""
    c = tuple(v * .82 + .06 for v in c[:3])
    r = h * .12
    p.rect(x, y + h * .3, x + w * .46, y + h, tuple(v * .68 for v in c) + (1.0,), r)
    p.rect(x, y, x + w, y + h * .84, tuple(v * .68 for v in c) + (1.0,), r)
    p.rect(x, y, x + w, y + h * (.6 if opened else .7), c + (1.0,), r)


def inside(p, x, x0, y0, x1, y1, r, u):
    """Un dossier en grand : ses quatre premiers éléments ; faux s'il est vide"""
    L = [q for q in now["every"] if q.home == x.key[2:]]
    L.sort(key=lambda q: (q.kind == "FOLDER", P.natural(q.name)))
    if not L:
        return False
    p.rect(x0, y0, x1, y1, rgb(WHITE, .045), r)
    m, e = 5 * u, 3 * u
    n = 1 if len(L) == 1 else 2
    w, h = (x1 - x0 - 2 * m - (n - 1) * e) / n, (y1 - y0 - 2 * m - e) / 2 if len(L) > 2 else y1 - y0 - 2 * m
    for i, q in enumerate(L[:4]):
        a, b = x0 + m + i % 2 * (w + e), y1 - m - i // 2 * (h + e)
        if q.kind == "FOLDER":
            p.rect(a, b - h, a + w, b, rgb(WHITE, .05), 3 * u)
        picture(p, q, a, b - h, a + w, b, 3 * u, True, u)
    return True


def symbol(p, x, cx, cy, u, c):
    if x.kind == "DATA":                                # un tableau : sa ligne de titres, et ses cases
        p.rect(cx - u, cy + u * .35, cx + u, cy + u * .8, c, u * .15)
        for k in (.05, -.35, -.75):
            for a, b in ((-1, -.2), (0, 1)):
                p.line([(cx + u * a, cy + u * k), (cx + u * b, cy + u * k)], c, 1.25)
        return
    icon(p, {"COMP": "COMP", "SCENE": "CUBE", "IMAGE": "IMAGE", "MOVIE": "NEXT", "SEQUENCE": "IMAGE", "SOUND": "SOUND"}.get(x.kind, "IMAGE"), cx, cy, u, c)


def picture(p, x, x0, y0, x1, y1, r, fill, u):
    """La vignette d'un élément, ou de quoi le reconnaître en attendant → a-t-on une image ?"""
    c = tint(x.label) + (1.0,)
    if x.kind == "FOLDER":
        if not fill and inside(p, x, x0, y0, x1, y1, r, u):
            return True
        h = min(y1 - y0, (x1 - x0) * .8) * (.72 if fill else .62)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        folder(p, cx - h * .6, cy - h * .42, h * 1.2, h * .84, c, x.open)
        return True
    lost = x.key in P.known()[1]
    base = rgb(RED, .25) if lost else (*get_background(x.ids[0])[:3], 1.0) if x.kind == "COMP" else rgb(BG)
    t = None if lost or x.kind in {"SOUND", "DATA"} else pics.of(x)
    if t is None or not fill:
        p.rect(x0, y0, x1, y1, base if t is None else rgb(BG), r)
    if t:
        if x.kind == "COMP" and fill:
            p.rect(x0, y0, x1, y1, base, r)
        elif x.kind == "COMP":                          # le fond de la compo, seulement sous son image
            k, z = t[1] / t[2], (x1 - x0) / (y1 - y0)
            hx, hy = ((x1 - x0) / 2, (x1 - x0) / 2 / k) if k > z else ((y1 - y0) / 2 * k, (y1 - y0) / 2)
            p.box((x0 + x1) / 2, (y0 + y1) / 2, hx, hy, base, r)
        p.flush()
        pics.draw(t, x0, y0, x1, y1, r, fill)
        return True
    m = min(x1 - x0, y1 - y0)
    if lost:
        p.line([((x0 + x1) / 2, (y0 + y1) / 2 + m * .22), ((x0 + x1) / 2, (y0 + y1) / 2 - m * .03)], rgb(RED), max(u * 1.4, m * .05))
        p.dot((x0 + x1) / 2, (y0 + y1) / 2 - m * .2, max(u, m * .035), rgb(RED))
    elif x.kind != "SOUND" or not pics.wave(p, x.path, x0 + m * .14, y0 + m * .14, x1 - m * .14, y1 - m * .14, c, max(2 * u, m * .05)):
        symbol(p, x, (x0 + x1) / 2, (y0 + y1) / 2, min(m * .26, 9 * u), rgb(DIM))
    return False


def badge(p, words, x1, y0, t, u):
    """Une durée, dans le coin d'une vignette"""
    w = width(t, 9 * u)
    p.rect(x1 - w - 11 * u, y0 + 4 * u, x1 - 4 * u, y0 + 17 * u, (0, 0, 0, .62), 3 * u)
    words.append((x1 - w - 7.5 * u, y0 + 7.5 * u, t, 9 * u, rgb(WHITE)))


def say(words):
    for q in words:
        text(*q)
    words.clear()


# ---------------------------------------------------------------- la fiche
def card(g, x, y1):
    p, u, words = g.p, g.u, []
    y0, w = y1 - CARD * u, min(88 * u, (g.x1 - g.x0) * .36)
    x0 = g.x0
    m = y0 + 4 * u + (88 * u - w) * 9 / 32                 # volet étroit : plus petite, au milieu de la hauteur
    picture(p, x, x0, m, x0 + w, m + w * 9 / 16, 5 * u, False, u)
    if P.montrable(x):                                  # cliquer sa vignette l'ouvre dans la visionneuse
        g.zone(x0, m, x0 + w, m + w * 9 / 16, "WATCH", x.key)
        if Z.hot(g.r, "WATCH", x.key):
            cx, cy = x0 + w / 2, m + w * 9 / 32
            p.dot(cx, cy, 11 * u, (0, 0, 0, .6))
            p.tri((cx - 3.5 * u, cy - 5 * u), (cx - 3.5 * u, cy + 5 * u), (cx + 5.5 * u, cy), rgb(WHITE))
    a, room = x0 + w + 11 * u, g.x1 - x0 - w - 13 * u
    words.append((a, y1 - 16 * u, ellipsis(x.name, 12.5 * u, room), 12.5 * u, rgb(TEXT)))
    for i, t in enumerate(about(x)):
        words.append((a, y1 - (32 + 15 * i) * u, ellipsis(bpy.app.translations.pgettext_iface(t), 10.5 * u, room), 10.5 * u, rgb(RED if t == "Fichier introuvable" else DIM)))
    p.flush()
    say(words)


# ---------------------------------------------------------------- la liste
def columns(g):
    """Les colonnes de droite, selon la largeur : fin du nom, type, dimensions"""
    w, u = g.x1 - g.x0, g.u
    end = g.x1 - 6 * u
    kind = end - 40 * u if w > 225 * u else end
    size = kind - 78 * u if w > 370 * u else kind
    return SimpleNamespace(end=end, kind=kind, size=size, name=size - 6 * u)


def head(g, c, y1):
    u, words = g.u, []
    y = y1 - 13.5 * u
    for k, n, x in (("LABEL", "", g.x0 - 1 * u), ("NAME", "Nom", g.x0 + 18 * u), ("KIND", "Type", c.kind)):
        if k == "KIND" and c.kind == c.end:
            continue
        on = now["sort"] == k
        t = bpy.app.translations.pgettext_iface(n) if n else ""
        words.append((x, y, t, 9.5 * u, rgb(TEXT if on or Z.hot(g.r, "SORT", k) else FAINT)))
        if on and n:
            icon(g.p, "OPEN", x + width(t, 9.5 * u) + 8 * u, y + 3.5 * u, 3.6 * u, rgb(ACCENT_HI), 1.3 * u)
        if not n:
            g.p.rect(x + 1.5 * u, y - .5 * u, x + 9.5 * u, y + 7.5 * u, CLEAR, 2 * u, rgb(TEXT if on else FAINT), 1.2 * u)
        g.zone(x - 4 * u, y1 - HEAD * u, x + (60 if n else 16) * u, y1, "SORT", k)
    g.p.rect(g.x0, y1 - HEAD * u, g.x1, y1 - HEAD * u + max(1, .8 * u), rgb(WHITE, .07))
    g.p.flush()
    say(words)


def line(g, c, i, x, y1, h):
    """Une ligne de la liste"""
    p, u, words, y0 = g.p, g.u, g.words, y1 - h
    on, over, aimed = x.key in V.chosen, Z.hot(g.r, "ROW", x.key), V._hold["over"] is not None and x.key == "D:" + V._hold["over"]
    if aimed or on or over:
        p.rect(g.x0, y0 + .5 * u, g.x1, y1 - .5 * u, rgb(ACCENT, .5 if aimed else .34) if on or aimed else rgb(WHITE, .075), 5 * u, rgb(ACCENT_HI), 1.2 * u if aimed else 0)
    g.zone(g.x0, y0, g.x1, y1, "ROW", x.key)
    a, cy = g.x0 + (13 + 13 * x.depth) * u, (y0 + y1) / 2
    k = (3 if Z.hot(g.r, "LABEL", x.key) else 1.5) * u   # son étiquette, en liseré, comme sur les calques
    p.rect(g.x0, y0 + 2 * u, g.x0 + 1.5 * u + k, y1 - 2 * u, tint(x.label) + (1.0,), min(k, 1.5 * u))
    g.zone(g.x0 - 4 * u, y0, g.x0 + 8 * u, y1, "LABEL", x.key)
    if x.kind == "FOLDER":
        icon(p, "OPEN" if x.open else "SHUT", a + 4 * u, cy, 4 * u, rgb(TEXT if Z.hot(g.r, "FOLD", x.key) else DIM), 1.4 * u)
        g.zone(a - 5 * u, y0, a + 12 * u, y1, "FOLD", x.key)
    a += 13 * u
    t = h - 6 * u
    w = t * (1.0 if h < 34 * u else 1.5)
    if x.kind == "FOLDER":
        k = min(t * .72, 26 * u)
        folder(p, a + (w - k * 1.25) / 2, cy - k / 2, k * 1.25, k, tint(x.label) + (1.0,), x.open)
    else:
        picture(p, x, a, cy - t / 2, a + w, cy + t / 2, 3 * u, True, u)
    a += w + 8 * u
    tail(g, c, x, cy, over)
    room, lost = c.name - a - g.used * u, x.key in P.known()[1]
    two = h >= 40 * u and x.kind != "FOLDER"
    here = x.kind == "COMP" and x.ids[0] == now["scene"]
    words.append((a, cy + (2.5 if two else -4) * u, ellipsis(x.name, 11.5 * u, room), 11.5 * u, rgb("FF8A8D" if lost else ACCENT_HI if here and not on else "96959B" if P.idle(x) and not on else TEXT)))
    if two:
        words.append((a, cy - 11.5 * u, ellipsis(" · ".join(q for q in about(x) if q), 9.5 * u, room), 9.5 * u, rgb("B9C6F5" if on else DIM)))


def tail(g, c, x, cy, over):
    """Le bout d'une ligne : sa taille, son type"""
    p, u, words, g.used = g.p, g.u, g.words, 0
    y = cy - 3.4 * u
    if x.kind != "FOLDER":
        plus = (over or Z.hot(g.r, "ADD", x.key)) and now["comp"] and not (x.kind == "COMP" and comp_lu.loops(now["scene"], x.ids[0]))
        if plus:                                        # sous la souris : de quoi l'ajouter à la compo, d'un clic
            q = c.name - 7 * u
            hot = Z.hot(g.r, "ADD", x.key)
            p.rect(q - 8 * u, cy - 8 * u, q + 8 * u, cy + 8 * u, rgb(ACCENT, 1 if hot else .75), 5 * u)
            for d in ((4 * u, 0), (0, 4 * u)):
                p.line([(q - d[0], cy - d[1]), (q + d[0], cy + d[1])], rgb(WHITE), 1.5 * u)
            g.zone(q - 10 * u, cy - 10 * u, q + 10 * u, cy + 10 * u, "ADD", x.key)
            g.used = 20
        if c.size < c.kind:
            words.append((c.size, y, V.size(x), 9.5 * u, rgb(DIM)))
        if c.kind < c.end:
            words.append((c.kind, y, bpy.app.translations.pgettext_iface(suffix(x)), 9.5 * u, rgb(DIM)))


def row_height():
    return round(22 + 34 * now["zoom"] ** 1.4)


def listing(g, y1):
    c, h = columns(g), row_height() * g.u
    head(g, c, y1)
    y1 -= (HEAD + 3) * g.u
    for i, x in enumerate(now["rows"]):
        if y1 - i * h > g.low and y1 - (i + 1) * h < g.r.height:      # le reste est hors de vue
            line(g, c, i, x, y1 - i * h, h)
    g.p.flush()
    say(g.words)


# ---------------------------------------------------------------- la grille
def grid(w, u):
    """(colonnes, largeur d'une case, hauteur d'une case)"""
    want = (78 + 130 * now["zoom"]) * u
    n = max(1, round((w + 8 * u) / (want + 8 * u)))
    a = (w - (n - 1) * 8 * u) / n
    return n, a, a * 9 / 16 + 25 * u


def path(g, y1):
    """Projet / Tournage / Essais"""
    u, x, words = g.u, g.x0, []
    trail, h = [], now["home"]
    F = {q.key[2:]: q for q in now["every"] if q.kind == "FOLDER"}
    while h in F:
        trail.insert(0, (h, F[h].name))
        h = F[h].home
    if trail:
        up = F[trail[-1][0]].home
        g.p.rect(x, y1 - 19 * u, x + 19 * u, y1 - u, rgb(WHITE, .12 if Z.hot(g.r, "UP", up) else .055), 5 * u)
        g.p.line([(x + 11 * u, y1 - 6 * u), (x + 7.5 * u, y1 - 10 * u), (x + 11 * u, y1 - 14 * u)], rgb(TEXT), 1.4 * u)
        g.zone(x, y1 - 20 * u, x + 20 * u, y1, "UP", up)
        x += 27 * u
    for i, (k, n) in enumerate([("", bpy.app.translations.pgettext_iface("Projet")), *trail]):
        t = ("/  " if i else "") + ellipsis(n, 10.5 * u, 110 * u)
        words.append((x, y1 - 14 * u, t, 10.5 * u, rgb(TEXT if i == len(trail) or Z.hot(g.r, "HOME", k) else DIM)))
        a = width(t, 10.5 * u)
        g.zone(x, y1 - 20 * u, x + a, y1, "HOME", k)
        x += a + 6 * u
    g.p.flush()
    say(words)


def tile(g, x, x0, y1, w, h):
    p, u, words = g.p, g.u, g.words
    t = w * 9 / 16
    on, over, aimed = x.key in V.chosen, Z.hot(g.r, "ROW", x.key), V._hold["over"] is not None and x.key == "D:" + V._hold["over"]
    y0 = y1 - t
    if x.kind == "FOLDER":
        p.rect(x0, y0, x0 + w, y1, rgb(WHITE, .03), 6 * u)
    picture(p, x, x0, y0, x0 + w, y1, 6 * u, False, u)
    if x.kind != "FOLDER" and length(x):
        badge(p, words, x0 + w, y0, length(x), u)
    if on or over or aimed:
        p.rect(x0 - 1.5 * u, y0 - 1.5 * u, x0 + w + 1.5 * u, y1 + 1.5 * u, CLEAR, 7 * u, rgb(ACCENT if on or aimed else WHITE, 1 if on or aimed else .25), (2 if on or aimed else 1.2) * u)
    k = (16 if x.kind == "FOLDER" else 9) * u
    if x.kind == "FOLDER":
        folder(p, x0 + 1 * u, y0 - 15.5 * u, 11.5 * u, 9.5 * u, tint(x.label) + (1.0,))
    else:
        p.box(x0 + 5 * u, y0 - 11 * u, 3.6 * u, 3.6 * u, tint(x.label) + (1.0,), 2 * u)
    words.append((x0 + 5 * u + k, y0 - 14.5 * u, ellipsis(x.name, 10.5 * u, w - k - 6 * u), 10.5 * u, rgb("FF8A8D" if x.key in P.known()[1] else TEXT if on or over else "B9B8BC")))
    g.zone(x0, y1 - h, x0 + w, y1, "ROW", x.key)
    g.zone(x0, y0 - 18 * u, x0 + 11 * u, y0 - 4 * u, "LABEL", x.key)
    p.flush()
    say(words)


def tiles(g, y1):
    n, w, h = grid(g.x1 - g.x0, g.u)
    path(g, y1)
    y1 -= 27 * g.u
    for i, x in enumerate(now["rows"]):
        top = y1 - i // n * h
        if top > g.low and top - h < g.r.height:
            tile(g, x, g.x0 + i % n * (w + 8 * g.u), top, w, h)


# ---------------------------------------------------------------- la barre du bas
def tool(p, k, x, y, u, c):
    if k == "LIST":
        for d in (-3.5, 0, 3.5):
            p.line([(x - 5 * u, y + d * u), (x + 5 * u, y + d * u)], c, 1.4 * u)
    elif k == "GRID":
        for a in (-3, 3):
            for b in (-3, 3):
                p.box(x + a * u, y + b * u, 2.1 * u, 2.1 * u, c, u * .7)
    elif k == "IMPORT":
        p.line([(x, y + 5.5 * u), (x, y - 1.5 * u)], c, 1.4 * u)
        p.line([(x - 3 * u, y + 1.2 * u), (x, y - 1.8 * u), (x + 3 * u, y + 1.2 * u)], c, 1.4 * u)
        p.line([(x - 5.5 * u, y - 2.5 * u), (x - 5.5 * u, y - 5.3 * u), (x + 5.5 * u, y - 5.3 * u), (x + 5.5 * u, y - 2.5 * u)], c, 1.4 * u)
    elif k == "COMP":
        icon(p, "COMP", x, y, 6.3 * u, c, 1.3 * u)
    elif k == "FOLDER":
        p.line([(x - 6 * u, y - 4.5 * u), (x - 6 * u, y + 4.5 * u), (x - 1.8 * u, y + 4.5 * u), (x - .4 * u, y + 2.8 * u), (x + 6 * u, y + 2.8 * u), (x + 6 * u, y - 4.5 * u)], c, 1.4 * u, True)
        p.line([(x - 2 * u, y - .8 * u), (x + 2 * u, y - .8 * u)], c, 1.3 * u)
        p.line([(x, y - 2.8 * u), (x, y + 1.2 * u)], c, 1.3 * u)
    elif k == "TIDY":                                   # une baguette et ses éclats
        p.line([(x - 5 * u, y - 5 * u), (x + 1.5 * u, y + 1.5 * u)], c, 1.8 * u)
        for a, b, d in ((4, 4, 2.2), (-2.5, 4.6, 1.5), (4.8, -2.2, 1.5)):
            p.diamond(x + a * u, y + b * u, d * u, c)


def foot(g):
    """Toujours en bas du volet, même quand la liste défile"""
    p, u, r, words = g.p, g.u, g.r, []
    y0, y1 = g.low - FOOT * u, g.low
    cy = (y0 + y1) / 2
    p.rect(g.w0, y0, g.w1, y1, rgb(PANEL3), 0)
    p.rect(g.w0, y1 - max(1, u * .8), g.w1, y1, rgb(WHITE, .07))
    g.zone(g.w0, y0, g.w1, y1, "BAR", "")
    x = g.x0 + 9 * u
    for k in ("LIST", "GRID"):
        on = now["grid"] == (k == "GRID")
        if on:
            p.rect(x - 10 * u, cy - 9 * u, x + 10 * u, cy + 9 * u, rgb(WHITE, .1), 5 * u)
        tool(p, k, x, cy, u, rgb(TEXT if on or Z.hot(r, "MODE", k) else DIM))
        g.zone(x - 11 * u, y0, x + 11 * u, y1, "MODE", k)
        x += 23 * u
    room = g.x1 - 9 * u - (len(TOOLS) - .4) * 24 * u - x    # ce que laissent les outils
    a, b = x - 1 * u, x + max(1, min(70 * u, room - 6 * u))
    g.track = a, b
    if room > 30 * u:
        k = a + (b - a) * now["zoom"]
        p.line([(a, cy), (b, cy)], rgb(WHITE, .16), 3 * u)
        p.line([(a, cy), (k, cy)], rgb(ACCENT), 3 * u)
        p.dot(k, cy, 5 * u, rgb(WHITE if Z.hot(r, "ZOOM", "") else "D5D5DB"))
        g.zone(a - 6 * u, y0, b + 6 * u, y1, "ZOOM", "")
    x = g.x1 - 9 * u
    for k, _n in reversed(TOOLS):
        hot = Z.hot(r, "TOOL", k)
        if hot:
            p.rect(x - 11 * u, cy - 10 * u, x + 11 * u, cy + 10 * u, rgb(WHITE, .1), 5 * u)
        tool(p, k, x, cy, u, rgb(WHITE if hot else "B9B8BC"))
        g.zone(x - 12 * u, y0, x + 12 * u, y1, "TOOL", k)
        x -= 24 * u
    p.flush()
    say(words)
    hint(g, y1)


def hint(g, y):
    """Le nom de l'outil survolé : ces dessins n'ont pas la bulle de Blender"""
    kind, k = Z.over["kind"], Z.over["arg"]
    if Z.over["region"] != g.r.as_pointer() or kind not in {"TOOL", "MODE", "ZOOM", "CHIP"} or k in {"ALL", "LOST"}:
        return
    n = F.NAMES.get(k) if kind == "CHIP" else dict(TOOLS).get(k) or {"LIST": "Liste", "GRID": "Grille", "": "Taille des vignettes"}[k]
    q, u = Z.box(g.r, kind, k), g.u
    y = q[1] - 28 * u if kind == "CHIP" else y
    t = bpy.app.translations.pgettext_iface(n)
    w = width(t, 10.5 * u) + 14 * u
    x = min(max(g.x0, (q[0] + q[2] - w) / 2), g.x1 - w)
    g.p.rect(x, y + 5 * u, x + w, y + 25 * u, rgb("0B0A0D"), 5 * u, rgb(WHITE, .14), u)
    g.p.flush()
    text(x + 7 * u, y + 11.5 * u, t, 10.5 * u, rgb(TEXT))


# ---------------------------------------------------------------- tout ensemble
def height(w, u):
    """Hauteur du dessin sous la recherche, en pixels, pour une largeur w"""
    n = len(now["rows"])
    if now["grid"]:
        c, _a, h = grid(w, u)
        body = 27 * u + max(1, -(-n // c)) * h
    else:
        body = (HEAD + 3 + max(n, 2) * row_height()) * u
    return (F.tall(now) + GAP) * u + body + (FOOT + 6) * u


def nothing(g, y):
    u = g.u
    L = ("Glisse ici des images, des vidéos,", "des sons, des SVG, des PSD") if len(now["every"]) < 2 else ("Rien de tel dans le projet",) if not now["rows"] else ()
    for i, t in enumerate(L):
        text((g.x0 + g.x1) / 2, y - (22 + 15 * i) * u, bpy.app.translations.pgettext_iface(t), 10.5 * u, rgb(FAINT), center=True)


def draw(r, q, u, shared):
    """r : la région ; q : la place du volet, donnée par peek.panels ; shared : un autre volet est posé dessous, la barre s'arrête à lui"""
    L = Z.start(r)
    pad = 9 * u
    g = SimpleNamespace(p=Pen(), r=r, u=u, x0=q[1] + pad, x1=q[3] - pad, w0=q[1], w1=q[3], low=FOOT * u + (max(0, q[2]) if shared else 0), words=[], used=0, zone=lambda *a: L.append(a))
    g.zone(q[1], q[2], q[3], q[5], "FLOOR", "")
    card(g, now["card"], q[5] - 4 * u)
    want = height(g.x1 - g.x0, u)
    y = q[2] + need.get(r.as_pointer(), want) + 5 * u
    y = F.bar(g, now, round(y)) - GAP * u
    with clip(0, g.low, r.width, r.height):
        (tiles if now["grid"] else listing)(g, y)
        if len(now["rows"]) < 2:
            nothing(g, y - (HEAD + (row_height() if now["rows"] else 0)) * u)
    foot(g)
    now["track"] = {**now.get("track", {}), r.as_pointer(): g.track}
    return want
