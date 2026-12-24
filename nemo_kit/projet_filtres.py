"""Les filtres du panneau Projet : une barre d'icônes avec leur nombre, et la ligne des fichiers introuvables"""
import bpy
from . import projet_lu as P, projet_zones as Z
from .gfx import icon, text, width
from .style import ACCENT, DIM, FAINT, TEXT, rgb

RED, WHITE = "E5484D", "FFFFFF"
BAR, LOST = 26, 26                                      # hauteurs, en points : la barre, la ligne des introuvables
NAMES = {"ALL": "Tout", "COMP": "Compos", "IMAGE": "Images", "MOVIE": "Vidéos", "SOUND": "Sons", "HERE": "Dans la compo", "IDLE": "Inutilisés"}


def tr(t):
    return bpy.app.translations.pgettext_iface(t)


def counted(now):
    """Les filtres qui servent à quelque chose dans ce projet → [(clé, combien d'éléments)]"""
    n = {}
    for x in now["every"]:
        for k in ("COMP", "IMAGE", "MOVIE", "SOUND"):
            n[k] = n.get(k, 0) + (x.kind in P.SHOWN[k])
        n["IDLE"] = n.get("IDLE", 0) + bool(P.idle(x))
        n["HERE"] = n.get("HERE", 0) + P.here(x)
    return [("ALL", 0)] + [(k, n.get(k, 0)) for k in NAMES if k != "ALL" and (n.get(k) or k in {now["show"], "HERE"})]


def tall(now):
    """Hauteur prise au-dessus de la liste, en points"""
    return BAR + (LOST + 4 if P.known()[1] else 0)


def sign(p, k, x, y, u, c):
    if k == "HERE":                                     # un cadre, avec quelque chose dedans
        p.rect(x - 6 * u, y - 4.5 * u, x + 6 * u, y + 4.5 * u, (0, 0, 0, 0), 2 * u, c, 1.2 * u)
        p.dot(x, y, 1.9 * u, c)
    elif k == "IDLE":                                   # un rond barré
        p.dot(x, y, 4.8 * u, c)
        p.dot(x, y, 3.6 * u, rgb("1C1B20"))
        p.line([(x - 4.4 * u, y - 4.4 * u), (x + 4.4 * u, y + 4.4 * u)], c, 1.3 * u)
    else:
        icon(p, {"COMP": "COMP", "IMAGE": "IMAGE", "MOVIE": "NEXT", "SOUND": "SOUND"}[k], x, y, 5.4 * u, c, 1.25 * u)


def bar(g, now, y1):
    """Une seule rangée, à toute largeur : les nombres s'en vont quand la place manque → bas du dessin"""
    p, u, r, words = g.p, g.u, g.r, []
    L, y0 = counted(now), y1 - BAR * u
    a = width(tr("Tout"), 10.5 * u) + 16 * u
    free = (g.x1 - g.x0 - a) / max(1, len(L) - 1)
    size = min(free, 46 * u)
    wide = size > 33 * u
    p.rect(g.x0, y0, g.x1, y1, rgb(WHITE, .04), 7 * u)
    x, cy = g.x0, (y0 + y1) / 2
    for k, n in L:
        w = a if k == "ALL" else size
        on, hot = k == now["show"], Z.hot(r, "CHIP", k)
        c = rgb(WHITE if on else TEXT if hot else DIM)
        if on or hot:
            p.rect(x + 2 * u, y0 + 2 * u, x + w - 2 * u, y1 - 2 * u, rgb(ACCENT) if on else rgb(WHITE, .07), 5.5 * u)
        if k == "ALL":
            words.append((x + 8 * u, cy - 3.8 * u, tr("Tout"), 10.5 * u, c))
        else:
            t = str(n) if wide else ""
            m = 13 * u + (width(t, 9.5 * u) + 4 * u if t else 0)
            sign(p, k, x + (w - m) / 2 + 6.5 * u, cy, u, c)
            if t:
                words.append((x + (w - m) / 2 + 17 * u, cy - 3.4 * u, t, 9.5 * u, c if on or hot else rgb(FAINT)))
        g.zone(x, y0, x + w, y1, "CHIP", k)
        x += w
    y0 = lost(g, now, words, y0 - 4 * u) if P.known()[1] else y0
    p.flush()
    for q in words:
        text(*q)
    return y0


def lost(g, now, words, y1):
    """Les fichiers introuvables : un clic les montre, le bouton les cherche"""
    p, u, n = g.p, g.u, len(P.known()[1])
    y0, on = y1 - LOST * u, now["show"] == "LOST"
    b = tr("Retrouver")
    w = width(b, 10.5 * u) + 16 * u
    p.rect(g.x0, y0, g.x1, y1, rgb(RED, .2 if on or Z.hot(g.r, "CHIP", "LOST") else .11), 7 * u)
    p.line([(g.x0 + 10 * u, y0 + 11.5 * u), (g.x0 + 10 * u, y1 - 7 * u)], rgb(RED), 1.8 * u)
    p.dot(g.x0 + 10 * u, y0 + 7.6 * u, 1.2 * u, rgb(RED))
    room = g.x1 - g.x0 - w - 24 * u
    long = tr("{0} fichier{1} introuvable{1}").format(n, "s" * (n > 1))
    words.append((g.x0 + 18 * u, y0 + 9.2 * u, long if width(long, 10.5 * u) <= room else str(n), 10.5 * u, rgb("FFB3B5")))
    p.rect(g.x1 - w - 2 * u, y0 + 3 * u, g.x1 - 3 * u, y1 - 3 * u, rgb(RED, .75 if Z.hot(g.r, "FIND", "") else .45), 5 * u)
    words.append((g.x1 - w + 5.5 * u, y0 + 9.2 * u, b, 10.5 * u, rgb(WHITE)))
    g.zone(g.x0, y0, g.x1, y1, "CHIP", "LOST")
    g.zone(g.x1 - w - 4 * u, y0, g.x1, y1, "FIND", "")
    return y0
