"""Forme des clés, et dessin de secours quand celui de la timeline échoue."""
import traceback
import bpy
import gpu
from .gfx import Pen, fit, text
from .reperes import T
from .style import BG, DIM, PANEL, TEXT, rgb

error = []                                              # erreurs déjà dites : chacune ne sort qu'une fois dans la console


def glyph(p, left, right, x, y, r, c):
    """Une clé dit son interpolation des deux côtés, comme dans After : losange linéaire, rond automatique, sablier lissé, carré en maintien"""
    if left == right == "AUTO":
        p.dot(x, y, r, c)
        return
    if left == right == "LINEAR":
        p.diamond(x, y, r, c)
        return
    if left == right == "HOLD":
        p.rect(x - r * .8, y - r * .8, x + r * .8, y + r * .8, c, 1)
        return
    for way, kind in ((-1, left), (1, right)):
        e = x + way * r
        if kind == "LINEAR":
            p.tri((x, y + r), (e, y), (x, y - r), c)
        elif kind == "HOLD":
            p.rect(min(x, x + way * r * .8), y - r * .8, max(x, x + way * r * .8), y + r * .8, c)
        elif kind == "AUTO":                            # la moitié d'un rond, coupée net au milieu
            pts = [(x, y - r - 1), (e + way, y - r - 1), (e + way, y + r + 1), (x, y + r + 1)]
            p._add(pts, [(a - x, b - y) for a, b in pts], [(r, r)] * 4, (r, 0), c, c)
        else:
            p.tri((e, y + r), (e, y - r), (x + way * r * .1, y), c)
            p.rect(min(x, e), y - r * .22, max(x, e), y + r * .22, c)


def _plain():
    """Fond uni, noms et barres en aplat : de quoi continuer à travailler"""
    ctx, t = bpy.context, T()
    region, u, p, words = ctx.region, t.px, Pen(), []
    w, top = region.width, t.marker_band(region)[0]
    p.rect(0, 0, w, region.height - u(23), rgb(BG))
    try:
        for _i, o, y0, y1 in t.rows(ctx, region)[0]:
            if y1 > 0 and y0 < top:
                p.rect(0, y0 + 1, w, y1 - 1, rgb(PANEL))
                if region.type == "WINDOW":
                    a, b = t.span_of(o, ctx.scene)
                    p.rect(max(0, t.x_of(region, a, t.late(o))), y0 + u(4), min(w, t.x_of(region, b + 1, t.late(o))), y1 - u(4), rgb(DIM, .6))
                else:
                    words.append((u(12), (y0 + y1) / 2 - u(4), fit(o.name, u(11), w - u(20)), u(11), rgb(TEXT)))
    except Exception:                                   # la mise en page aussi est en panne : il reste la phrase
        words.clear()
    p.rect(0, top, w, region.height - u(23), rgb(PANEL))
    p.flush()
    for q in words:
        text(*q)
    if region.type == "WINDOW":
        text(u(12), top + u(9), "La timeline n'a pas pu se dessiner", u(11), rgb("FFB86C"))
    gpu.state.blend_set("NONE")


def safe(draw):
    """Une erreur de dessin ne laisse jamais une zone noire, et ne remplit pas la console"""
    def run():
        try:
            draw()
        except Exception:
            s = traceback.format_exc()
            if s not in error:
                error.append(s)
                print("Nemo Kit, dessin de la timeline :", s, sep="\n")
            _plain()
    return run
