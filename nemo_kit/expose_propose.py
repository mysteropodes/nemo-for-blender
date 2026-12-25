"""Ce que le kit propose d'exposer tout seul : les textes, les couleurs que plusieurs calques partagent, les images fixes. Ne change rien au projet."""
import colorsys
import bpy
from . import expose, fond_contour, fx_noeuds, fx_pile
from .comp_lien import scan
from .comp_lu import shown

LIMIT = 12                                              # au-delà, une liste ne se lit plus


def _layers(s):
    """Les calques qu'on voit, du haut vers le bas. Ceux d'une compo posée dedans ont leur propre original"""
    def walk(ns):
        for n in ns:
            if n[0] == "COLL":
                if not (n[1].ak_hide or n[1].ak_guide or shown(n[1])):
                    yield from walk(n[2])
            elif n[1].ak_visible and not n[1].ak_guide:
                yield n[1]
    return list(walk(scan(s)))


def _srgb(v):
    return 12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055


def color_name(c):
    """« Bleu », « Orange »… : le nom d'une couleur de Blender"""
    h, s, v = colorsys.rgb_to_hsv(*(_srgb(max(0.0, min(1.0, x))) for x in c[:3]))
    if v < .12:
        return "Noir"
    if s < .12:
        return "Blanc" if v > .92 else "Gris"
    h *= 360
    if 12 <= h < 48 and v < .65:
        return "Marron"
    return next(n for top, n in ((12, "Rouge"), (42, "Orange"), (68, "Jaune"), (165, "Vert"), (195, "Turquoise"), (258, "Bleu"), (292, "Violet"), (345, "Rose"), (361, "Rouge")) if h < top)


def _colors(o):
    """[(propriété, couleur)] d'un calque : son fond, et son contour s'il se voit"""
    out, c = [], expose.raw(o, expose.COL)
    if c is not None and (not fond_contour.able(o) or fond_contour.fill_get(o)):
        out.append((expose.COL, c))
    q = fond_contour.stroke(o) if fond_contour.able(o) else None
    if q and q[2]:
        p = fx_pile.path(q[0], "couleur")
        v = expose.raw(o, p)
        if v is not None:
            out.append((p, v))
    return out


def proposals(s):
    """[(genre, nom, [(calque, propriété, axe)])], sans ce qui est déjà exposé ni ce qui se refuse"""
    texts, images, tones = [], [], {}

    def free(o, p):
        return expose.find(s, o, p) is None and not expose.why_not(o, p)
    for o in _layers(s):
        if o.type == "FONT" and o.data.body.strip() and free(o, expose.TXT):
            texts.append((expose.TXT, expose.default_name(o, expose.TXT), [(o, expose.TXT, None)]))
        elif fx_noeuds.image_node(o) and free(o, expose.IMG):
            images.append((expose.IMG, expose.default_name(o, expose.IMG), [(o, expose.IMG, None)]))
        for p, c in _colors(o):
            if free(o, p):
                tones.setdefault(tuple(round(v, 3) for v in c[:3]), []).append((o, p, None))
    names, colors = {e.nom for e in s.ak_expose}, []
    for c, L in sorted(((c, L) for c, L in tones.items() if len({o for o, _p, _i in L}) > 1), key=lambda q: -len(q[1])):
        base = n = color_name(c)
        i = 2
        while n in names:
            n, i = f"{base} {i}", i + 1
        names.add(n)
        colors.append((expose.COL, n, L))
    return (texts + colors + images)[:LIMIT]
