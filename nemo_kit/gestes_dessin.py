"""Ce que les gestes montrent par-dessus la timeline : boîtes, cases d'influence, repère d'aimantation et TimeOffset"""
from . import expr_saisie, links, tlinks
from .gestes_zones import ease_tabs, key_box, layer_box, written
from .gfx import width
from .style import ACCENT, ACCENT_HI, BG, PANEL3, TEXT, rgb
from .units import T

hover = None                                           # zone sous la souris, pour l'allumer au dessin
guide = None                                           # image aimantée pendant un geste
offset = None                                          # TimeOffset en cours : (image, écart)
tire = False                                           # des clés choisies sont en train d'être tirées


def draw(context, p, X, rows, subs, y_top, words):
    """Par-dessus la timeline : boîtes, cases d'influence, repère d'aimantation et TimeOffset"""
    t, region, u = T(), context.region, T().px
    name = hover[0] if hover else None
    line, lit = rgb(ACCENT_HI, .75), rgb("FFFFFF", .95)
    written.clear()
    for o, path, y0, y1, ci in subs:                   # l'expression s'écrit sur la ligne de sa propriété
        if path.startswith("\x00") or not (0 < y1 and y0 < y_top):
            continue
        s = "" if expr_saisie.is_open(o, path) else links.shown(o, path)
        if s:
            fr = [k.co.x for fc in t.curves_for(o, path, ci) for k in fc.keyframe_points]
            x = max(u(10), X(max(fr) + t.late(o, path)) + u(16) if fr else X(context.scene.frame_start) + u(10))
            s = "= " + s
            w = width(s, u(10))
            p.rect(x, y0 + u(5), x + w + u(16), y1 - u(5), rgb(BG, .85), u(4), rgb("E5695E", .9 if name == "EXPR" else .45), 1)
            words.append((x + u(8), (y0 + y1) / 2 - u(4), s, u(10), rgb("F08A80")))
            written.append((x, x + w + u(16), y0, y1, o, path, ci))
    b = keys = key_box(region, subs)
    if b:
        x0, y0, x1, y1 = b[:4]
        p.rect(x0, y0, x1, y1, rgb(ACCENT, .10), u(3), line, 1)
        for k, r in (("K_LEFT", (x0 - u(1), y0, x0 + u(2), y1)), ("K_RIGHT", (x1 - u(2), y0, x1 + u(1), y1)), ("K_TOP", (x0, y1 - u(2), x1, y1 + u(1))), ("K_BOTTOM", (x0, y0 - u(1), x1, y0 + u(2)))):
            p.rect(*r, lit if name == k else rgb(ACCENT_HI, .55), u(1))
    b = layer_box(region, rows, not keys)
    if b:
        _x, y0, x1, y1, _r, ends = b
        for k, y in (("L_TOP", y1), ("L_BOTTOM", y0)):
            p.rect(0, y - u(1), x1, y + u(1), lit if name == k else rgb(ACCENT_HI, .6))
            for i in range(3):                         # trois crans au milieu : ce bord se tire
                p.rect(x1 / 2 + u(6) * (i - 1) - u(1), y - u(3), x1 / 2 + u(6) * (i - 1) + u(1), y + u(3), lit if name == k else rgb(ACCENT_HI, .8), u(1))
        for k, x in zip(("L_LEFT", "L_RIGHT"), ends or ()):
            p.rect(x - u(1), y0, x + u(1), y1, lit if name == k else rgb(ACCENT_HI, .35))
    tlinks.draw(context, p, X, rows, subs)
    if hover and hover[2]:
        for side, a, b, y, v in ease_tabs(region, subs, *hover[2]):
            on = name == "EASE" and a <= hover[2][0] <= b
            p.rect(a, y - u(8), b, y + u(8), rgb(PANEL3), u(4), rgb(ACCENT_HI, 1 if on else .6), 1)
            words.append(((a + b) / 2, y - u(4), f"{v:.0f} %", u(10), rgb("FFFFFF" if on else TEXT)))
    if guide is not None:
        x = round(X(guide))
        p.rect(x, 0, x + 1, y_top, rgb("FFB86C"))
    if offset:
        c, n = offset
        x0, x1 = X(c), X(c + n)
        col = "FF6B5E" if n < 0 else ACCENT_HI
        p.rect(min(x0, x1), 0, max(x0, x1) + 1, region.height - u(23), rgb(col, .22), 0, rgb(col, .9), 1)
        say = f"{n:+d} image{'s' * (abs(n) > 1)}"
        w = u(70)
        y = y_top - u(58)
        x = x1 + (u(6) if n >= 0 else -w - u(6))
        p.rect(x, y, x + w, y + u(18), rgb(col), u(4))
        words.append((x + w / 2, y + u(5), say, u(11), rgb(BG)))
