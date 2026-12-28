"""Ce qui se tire dans la zone des barres : quelle zone est sous la souris"""
from . import expr_saisie, folders, gestes_glisse, marques_calque, son_fondu_barre, tl_bords
from .gestes_cles import chosen, influence
from .units import T

EDGE = 6                                               # largeur saisissable d'un bord, en pixels d'interface
written = []                                           # expressions affichées : (x0, x1, y0, y1, calque, propriété, composante)


def key_rows(subs):
    """[(rang, y0, y1, [(courbe, clé)])] des lignes de propriété qui ont des clés sélectionnées"""
    t, out = T(), []
    for n, (o, p, y0, y1, ci) in enumerate(subs):
        if p.startswith("\x00") or o.hide_select:
            continue
        ks = chosen(t.curves_for(o, p, ci))
        if ks:
            out.append((n, y0, y1, ks))
    return out


def key_box(region, subs):
    """Boîte autour des clés sélectionnées, à partir de deux lignes"""
    t, r = T(), key_rows(subs)
    if len(r) < 2:
        return None
    fr = [k.co.x + t.late(*subs[q[0]][:2]) for q in r for _f, k in q[3]]
    return t.x_of(region, min(fr)) - t.px(8), r[-1][1], t.x_of(region, max(fr)) + t.px(8), r[0][2], r


def layer_box(region, rows, ends=True):
    """Boîte des calques sélectionnés, à partir de deux ; les clés donnent les bords d'espacement"""
    t, r = T(), [q for q in rows if q[1].select_get() and not q[1].hide_select]
    if len(r) < 2:
        return None
    fr = [k.co.x + t.late(q[1]) for q in r for fc in t.all_curves([q[1]]) for k in fc.keyframe_points]
    ends = (t.x_of(region, min(fr)), t.x_of(region, max(fr))) if ends and fr and max(fr) > min(fr) else None
    return 0, r[-1][2], region.width, r[0][3], r, ends


def ease_tabs(region, subs, mx, my):
    """Cases d'influence de la clé sélectionnée la plus proche de la souris : [(côté, x0, x1, y, valeur)]"""
    t, u = T(), T().px
    for o, p, y0, y1, ci in subs:
        if not (y0 <= my < y1) or p.startswith("\x00") or o.hide_select:
            continue
        best = None
        for fc, k in chosen(t.curves_for(o, p, ci)):
            d = abs(t.x_of(region, k.co.x, t.late(o, p)) - mx)
            if d <= u(52) and (best is None or d < best[0]):
                best = d, fc, k
        if not best or best[2].interpolation == "CONSTANT":
            return []
        _d, fc, k = best
        x, out = t.x_of(region, k.co.x, t.late(o, p)), []
        for side, o2 in zip(("IN", "OUT"), t.around(fc, k)):
            if o2 is not None and abs(t.x_of(region, o2.co.x, t.late(o, p)) - x) >= u(46):
                a = x - u(45) if side == "IN" else x + u(9)
                out.append((side, a, a + u(36), (y0 + y1) / 2, influence(fc, k, side)))
        return out
    return []


def on_label(region, sc, mx, my):
    """Sur la case de la tête de lecture, dans la règle ?"""
    t = T()
    return my > region.height - t.px(23) and abs(mx - t.x_of(region, sc.frame_current)) <= t.px(28)


def hit(context, mx, my, event=None):
    """Zone de geste sous la souris : (nom, données) ou None"""
    t, region, sc = T(), context.region, context.scene
    u, e = t.px, t.px(EDGE)
    rows, subs, y_top, _rh = t.rows(context, region)
    if my >= t.marker_band(region)[0] or my <= t.foot(region)[1]:
        return None
    for side, a, b, y, v in ease_tabs(region, subs, mx, my):
        if a <= mx <= b and abs(my - y) <= u(9):
            return "EASE", (side, v)
    for x0, x1, y0, y1, o, p, ci in written:
        if x0 <= mx <= x1 and y0 <= my < y1:
            return "EXPR", (o, p, ci)
    z = expr_saisie.hit(region, subs, mx, my)
    if z:
        return z
    z = marques_calque.hit(context, mx, my, rows, subs)
    if z:
        return "TAG", z
    z = son_fondu_barre.hit(context, mx, my, rows)
    if z:
        return "FADE", z
    row, sub = t.row_at(rows, y_top, my), t.row_at(subs, y_top, my)
    if sub and not sub[1].startswith("\x00") and not sub[0].hide_select:
        o, p, _y0, _y1, ci = sub
        d = t.late(o, p)
        near = [f for f, _s in t.key_marks(o, p, ci) if abs(mx - t.x_of(region, f, d)) <= u(t.KEY_GRAB)]
        if near:
            return "KEY", (o, p, ci, min(near, key=lambda f: abs(mx - t.x_of(region, f, d))))
    if sub and sub[1] == t.ROW_FOLDER:                   # la barre d'un dossier emporte tout ce qu'il contient
        r = folders.span(sub[0], sc)
        if r and not sub[0].ak_lock:
            x0, x1 = t.x_of(region, r[0], t.late(sub[0])), t.x_of(region, r[1] + 1, t.late(sub[0]))
            side = tl_bords.side_at(mx, x0, x1)
            if side:
                return "EDGE", (sub[0], side)
            if x0 <= mx <= x1:
                return "F_MOVE", sub[0]
    b = keys = key_box(region, subs)
    if b and b[0] - e <= mx <= b[2] + e and b[1] - e / 2 <= my <= b[3] + e / 2:
        return ("K_LEFT" if mx < b[0] + e else "K_RIGHT" if mx > b[2] - e else "K_TOP" if my > b[3] - e else "K_BOTTOM" if my < b[1] + e else "K_FILL"), b
    if sub and not sub[1].startswith("\x00") and not sub[0].hide_select:         # le trait entre deux clés prend les deux
        o, p, y0, y1, ci = sub
        fr = sorted({f for f, _s in t.key_marks(o, p, ci)})
        if abs(my - (y0 + y1) / 2) <= u(4):
            for a, c in zip(fr, fr[1:]):
                if t.x_of(region, a, t.late(o, p)) < mx < t.x_of(region, c, t.late(o, p)):
                    return "SPAN", (o, p, ci, a, c)
    b = layer_box(region, rows, not keys)              # des clés choisies : c'est leur boîte qui espace
    if b and b[1] <= my <= b[3]:
        if my > b[3] - e * .7 or my < b[1] + e * .7:
            return ("L_TOP" if my > b[3] - e else "L_BOTTOM"), b
    if row and not row[1].hide_select:
        o = row[1]
        a, z = t.span_of(o, sc)
        x0, x1 = t.x_of(region, a, t.late(o)), t.x_of(region, z + 1, t.late(o))
        side = tl_bords.side_at(mx, x0, x1)
        if side:
            return "EDGE", (o, side)
    if b and b[5] and b[1] <= my <= b[3]:
        for name, x in zip(("L_LEFT", "L_RIGHT"), b[5]):
            if abs(mx - x) <= u(4):
                return name, b
    if row and not row[1].hide_select:
        inside = x0 <= mx <= x1
        if gestes_glisse.grabbed(context, o, mx, inside):
            return "B_SLIP", o
        if inside:
            return "B_MOVE", o
    if b and b[1] <= my <= b[3] and not sub:
        return "L_FILL", b
    return None
