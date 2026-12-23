"""La liste de la timeline : les titres des colonnes, leurs bords, et le titre qu'on déplace. « L » est la liste en cours de dessin"""
from . import col_places, columns, tl_places, tl_survol
from .gfx import Pen, fit, icon, text, width
from .style import ACCENT, ACCENT_HI, BG, FAINT, PANEL3, TEXT, rgb
from .tl_places import EYE, LOCK, SOLO

NAMES = {"MODE": "Mode", "MATTE": "Cache", "PARENT": "Parent", "OPTIONS": "fx", **columns.TITLE}


def under(L, m0, m1):
    """Derrière les titres : la case survolée, les bords qui se tirent"""
    p, u, x = L.p, L.u, tl_survol.edge
    if tl_survol.spot and tl_survol.spot[0] == "TITLE":
        p.rect(tl_survol.spot[1] + u(1), m0 + u(3), tl_survol.spot[2] - u(1), m1 - u(1), rgb(TEXT, .08), u(4))
    for _n, b in col_places.borders(L.c["slots"]):
        p.rect(b - .5, m0 + u(5), b + .5, m1 - u(3), rgb(FAINT, .55))
    if x is not None:
        p.rect(x - u(1), m0 + u(3), x + u(1), m1 - u(1), rgb(ACCENT_HI), u(1))


def draw(L, m0, m1):
    """Titres des colonnes, à hauteur des marqueurs"""
    top, c, u, dim, hy, hs = Pen(), L.c, L.u, L.dim, (m0 + m1) / 2 + L.u(5), L.u(10)
    for k, x in (("EYE", u(EYE)), ("SOLO", u(SOLO)), ("LOCK", u(LOCK)), ("CUBE", c.get("cube")), ("SHY", c.get("shy")), ("BLUR", c.get("blur"))):
        if x is not None:
            icon(top, k, x, hy, u(5), dim, u(1.1))
    top.flush()
    ty = hy - u(4)
    text(u(tl_places.NUM), ty, "N°", hs, dim)
    q = "Nom du calque"
    text(u(tl_places.NAME), ty, q if width(q, hs) <= c["name"] - u(tl_places.NAME + 6) else "Nom", hs, dim)
    if "fx" in c:
        text(c["fx"], ty, "fx", hs, dim, center=True)
    if "mode" in c:
        text(c["mode"] + u(6), ty, fit("Mode", hs, c["modew"] - u(6)), hs, dim)
    if "matte" in c:
        text(c["matte"] + u(4), ty, fit("Cache", hs, c["mw"] - u(8)), hs, dim)
    if c["pw"]:
        text(c["parent"] + u(4), ty, "Parent et lien" if c["pw"] > u(100) else fit("Parent", hs, c["pw"] - u(8)), hs, dim)
    columns.titles(c, text, ty, hs)


def moving(L, b1, m0, m1):
    """Par-dessus la liste : la hauteur du bord qu'on tire, ou le titre qu'on déplace et l'endroit où il tombera"""
    p, u = Pen(), L.u
    if tl_survol.held and tl_survol.edge is not None:
        p.rect(tl_survol.edge - .5, b1, tl_survol.edge + .5, m0, rgb(ACCENT_HI, .6))
    if tl_survol.title:
        k, mx, line = tl_survol.title
        if line is not None:
            p.rect(line - u(1), b1, line + u(1), m1, rgb(ACCENT), u(1))
        if k == "SHY":
            p.rect(mx - u(12), m0 + u(3), mx + u(12), m1 - u(1), rgb(PANEL3), u(4), rgb(ACCENT_HI), 1)
            icon(p, "SHY", mx, (m0 + m1) / 2 + u(1), u(5), L.white, u(1.1))
        else:
            s = "fx, flou, 3D" if k == "OPTIONS" else NAMES[k]
            w = width(s, u(10)) / 2 + u(9)
            p.rect(mx - w, m0 + u(3), mx + w, m1 - u(1), rgb(PANEL3), u(4), rgb(ACCENT_HI), 1)
            p.flush()
            text(mx, (m0 + m1) / 2 - u(2), s, u(10), rgb(TEXT), center=True)
    p.flush()
