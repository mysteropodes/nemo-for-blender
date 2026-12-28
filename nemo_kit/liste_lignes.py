"""La liste de la timeline : les lignes sous un calque (effet, groupe, cache, parents, os, propriété) selon ce qu'elle porte.
« L » est la liste en cours de dessin, comme dans liste_calque.py"""
from . import caches, caches_lecture, decor_liste, decor_objets, drawings, ease_strip, expr, expr_dessin, expr_saisie, exprs, fx, fx_clip, fx_groupes, graph, links, masques_ui, mattes_image, multiparent, tl_data, tl_places, units
from .decor_marques import ailleurs
from .gfx import fit, icon
from .liste_calque import folder, glow, toggles
from .style import ACCENT, ACCENT_HI, BG, DIM, PANEL2, TEXT, rgb
from .tl_places import EYE, K_KEY, K_NEXT, K_PREV
from .tl_rows import FX_ROW, GP_ROW, GR_ROW, MP_ROW, MT_ROW, TR_ROW


def bone_triangle_x(L, path, depth):
    return L.u(tl_places.WATCH if path == L.t.ROW_BONES else tl_places.WATCH + 10 + 8 * min(depth or 0, 8))


def line(L, o, path, y0, y1, ci):
    """Une ligne sous un calque, selon ce qu'elle porte"""
    t, u = L.t, L.u
    if path == t.ROW_FOLDER:
        return folder(L, o, y0, y1, ci)
    if path.startswith(decor_objets.LIGNE):
        return decor_liste.ligne(L, o, path, y0, y1, ci)
    if path == ease_strip.CV:
        return ease_strip.draw_row(L.p, L.say, o, y0, y1, L.w)
    if path.startswith(expr_saisie.EX):
        return expr_dessin.draw_row(L.p, L.say, o, path, y0, y1, L.w)
    cy, ty = (y0 + y1) / 2, (y0 + y1) / 2 - u(4)
    L.p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(PANEL2), u(5))
    over = glow(L, o, y0, y1, path, ci)
    if path.startswith(FX_ROW):
        return effect(L, o, path, y0, y1, cy, ty)
    if path.startswith(GP_ROW):
        i, g = path[len(GP_ROW):].split(":")
        icon(L.p, "SHUT" if fx_groupes.folded(tl_data.plis(o), i, g) else "OPEN", u(tl_places.WATCH), cy, u(5), L.dim, u(1.2))
        return L.say(u(tl_places.PROP), ty, fx_groupes.NAMES[g], L.s, rgb(TEXT, .75))
    if path.startswith(GR_ROW):
        k = path[len(GR_ROW):]
        icon(L.p, "SHUT" if k in tl_data.plis(o) else "OPEN", u(tl_places.WATCH - 24), cy, u(5), L.dim, u(1.2))
        return L.say(u(tl_places.WATCH - 14), ty, {"TR": "Transformation", "MK": "Masques"}.get(k, "Effets"), L.s, L.white)
    if path == TR_ROW:
        icon(L.p, "OPEN" if t.shown(o) else "SHUT", u(tl_places.WATCH - 12), cy, u(5), L.dim, u(1.2))
        return L.say(u(tl_places.WATCH), ty, "Géométrie", L.s, rgb(TEXT, .75))
    if path == MP_ROW:
        return parents(L, o, cy, ty)
    if path.startswith(MT_ROW):
        return matte(L, o, int(path[len(MT_ROW):]), y0, y1, cy, ty)
    if path.startswith("\x00"):
        name = path[len(t.ROW_BONE):] if path.startswith(t.ROW_BONE) else None
        x = bone_triangle_x(L, path, ci)
        icon(L.p, "OPEN" if (o.ak_os_liste if name is None else t.bone_shown(o, name)) else "SHUT", x, cy, u(7), L.dim, u(1.4))
        return L.say(x + u(12), ty, "Os" if name is None else name, L.s, rgb(ACCENT_HI) if name and name == L.bone and o == L.act else L.white)
    prop(L, o, path, y0, y1, ci, cy, ty, over)


def effect(L, o, path, y0, y1, cy, ty):
    """Le titre d'un effet"""
    p, u = L.p, L.u
    e = next((q for q in fx.stack(o) if FX_ROW + str(q[0]) == path), None)
    if not e:
        return
    if fx_clip.lit(o, e[0]):
        p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(ACCENT, .22), u(5))
    p.rect(u(EYE - 5), cy - u(5), u(EYE + 5), cy + u(5), rgb(ACCENT if e[2] else BG, .9), u(2))
    L.say(u(EYE), ty, "fx", u(8), rgb("FFFFFF") if e[2] else L.dim, center=True)
    if fx.params(e[1], o, e[0]):
        icon(p, "SHUT" if f"FX{e[0]}" in tl_data.plis(o) else "OPEN", u(tl_places.WATCH - 12), cy, u(5), L.dim, u(1.2))
    L.say(u(tl_places.WATCH - 2), ty, fx.title(o, e[0], e[1]), L.s, L.white if e[2] else L.dim)


def parents(L, o, cy, ty):
    """Le titre des influences d'un calque à plusieurs parents"""
    u = L.u
    icon(L.p, "OPEN" if any(q in L.t.shown(o) for q in multiparent.paths(o)) else "SHUT", u(tl_places.WATCH - 12), cy, u(5), L.dim, u(1.2))
    L.say(u(tl_places.WATCH), ty, "Parents", L.s, rgb(TEXT, .75))
    q = multiparent.main(o)                             # celui qui compte le plus en ce moment
    L.say(u(tl_places.VALUE), ty, fit(q.name if q else "Aucun", L.s, L.c["name"] - u(tl_places.VALUE + 6)), L.s, L.dim)


def matte(L, o, i, y0, y1, cy, ty):
    """Un des caches d'un calque qui en a plusieurs, ou un de ses masques"""
    p, u, c = L.p, L.u, L.c
    if i >= len(o.ak_mattes):
        return
    q = o.ak_mattes[i]
    if q.dessin:
        return masques_ui.row(L, o, i, y0, y1, cy, ty)
    n = [k for k, _q in caches.plain(o)].index(i)
    z = mattes_image.target(q)
    icon(p, "MASK", u(tl_places.WATCH), cy, u(5), L.dim, u(1.1))
    L.say(u(tl_places.PROP), ty, f"Cache {n + 1}", L.s, rgb(TEXT, .75))
    if n:                                               # comment il se combine avec ceux du dessus
        L.say(u(tl_places.PROP + 58), ty, caches_lecture.JOINED.get(q.op, "croisé"), L.s, rgb(ACCENT_HI))
    x = c["cache"]
    icon(p, "WHIP", x + u(8), cy, u(6), L.white, u(1.1))
    wide = c.get("mw", u(104)) - u(38 if "mw" in c else 6)
    p.rect(x + u(18), y0 + u(4), x + wide, y1 - u(4), rgb(BG, .55), u(4))
    L.say(x + u(24), ty, fit(z.name if z else "?", u(10), wide - u(28)), u(10), L.white)
    if "matte" in c:
        toggles(L, q, x, cy)
        icon(p, "CROSS", c["cross"], cy, u(5), L.dim, u(1.2))        # hors de la liste : le menu du cache le retire


def prop(L, o, path, y0, y1, ci, cy, ty, over):
    """Une propriété : son chronomètre, ses clés, sa valeur et son fil"""
    p, u, t, say = L.p, L.u, L.t, L.say
    if L.hues and (o.name, path, ci) in graph.picks or fx_clip.lit(o, None, path, ci):
        p.rect(u(3), y0 + 1, L.w + u(9), y1 - 1, rgb(ACCENT, .22), u(5))
    frames = [f for f, _s in t.key_marks(o, path, ci)]
    now = L.clock(o)
    if frames:                                          # navigateur de clés : ◀ ◆ ▶
        here = any(abs(f - now) < .5 for f in frames)
        icon(p, "PREV", u(K_PREV), cy, u(7), L.white if min(frames) < now - .5 else L.faint)
        icon(p, "NEXT", u(K_NEXT), cy, u(7), L.white if max(frames) > now + .5 else L.faint)
        p.diamond(u(K_KEY), cy, u(5), rgb(ACCENT_HI) if here else (0, 0, 0, 0), rgb(ACCENT_HI if here else DIM), u(1.2))
    icon(p, "PENCIL" if path == drawings.PATH else "WATCH", u(tl_places.WATCH), cy, u(6), rgb(ACCENT_HI) if frames else L.white if over == "WATCH" else L.dim, u(1.3))
    expr_dessin.mark(p, say, o, path, cy)
    label = multiparent.label(o, multiparent.number(path)) if path.startswith(multiparent.HEAD) else fx.label(o, path) if ci is None else f"{fx.label(o, path)} {'XYZW'[ci]}"
    say(u(tl_places.PROP), ty, fit(label, L.s, u(tl_places.VALUE - tl_places.PROP - 6)), L.s, L.white if frames else rgb(TEXT, .75))
    if path == "scale" and ci is None and units.ae(o, path) and not o.ak_scale_free:
        icon(p, "LINK", u(tl_places.LINK), cy, u(6), L.dim, u(1.1))
    if fx.swatch(o, path):
        col = tuple(o.path_resolve(path))
        p.rect(u(tl_places.VALUE), cy - u(6), u(tl_places.VALUE + 30), cy + u(6), tuple(max(0, v) ** (1 / 2.2) for v in col[:3]) + (1,), u(3), rgb(DIM, .6), 1)
    for _i, val, xa, xb in t.value_boxes(o, path, ci):
        hue = L.hues.get((o.name, path, _i or 0))       # la valeur prend la couleur de sa courbe
        if hue:
            p.rect(xa, y0 + u(2), xb, y0 + u(3.5), rgb(hue))
        say(xa, ty, val, L.s, rgb(hue) if hue else rgb("F08A80" if links.drivers(o, path) or expr.has(o, path) or exprs.on(o, path) else ACCENT_HI))      # rouge : une expression commande
    if path != drawings.PATH and not ailleurs(o):
        icon(p, "WHIP", L.c["whip"], cy, u(5.5), rgb("F08A80") if links.drivers(o, path) else L.faint, u(1.1))
