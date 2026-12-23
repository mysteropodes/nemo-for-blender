"""La timeline telle qu'on la voit : colonnes, barres et clés à la manière d'After, valeurs dans ses unités.
Ce qu'elle lit et écrit dans un calque est dans tl_valeurs.py"""
import traceback
import bpy
import gpu
from . import (comp_lien, drawings, ease_strip, expr, expr_dessin, expr_saisie, exprs, folders, fx, fx_clip, graph, index, keybar, keylabels, links, mattes_image, multiparent, precomp, sound, tc, temps_lecture, tl_bords, tl_data,
               tl_dessin, tl_rows, units)
from .gfx import Pen, clip, fit, icon, text, width
from .style import ACCENT, ACCENT_HI, BAR, BARS, BG, DIM, FAINT, KEY, PANEL, PANEL2, PANEL3, TEXT, VIOLET, rgb
from .tl_rows import FX_ROW, GR_ROW, MP_ROW, MT_ROW, TR_ROW
from .units import T

EYE, SOLO, LOCK, LABEL, TWIRL, NUM, TYPE, NAME = 13, 30, 47, 65, 81, 92, 116, 129
K_PREV, K_KEY, K_NEXT, WATCH, PROP, LINK, VALUE = 13, 28, 43, 104, 116, 208, 222
from .fusion_modes import NAMES as MODES

# ces places changent quand une colonne est masquée : voir columns.place
INDENT = 14                                            # retrait d'un calque rangé dans un dossier
_error = tl_dessin.error                               # la dernière erreur de dessin ; vide quand tout va bien


def cols(region):
    """Bords des colonnes de droite (voir columns.py)"""
    from .columns import cols
    return cols(region)


def type_tint(o):
    return rgb(BARS.get(o.type, BAR))[:3]


def bone_triangle_x(p, depth):
    return T().px(WATCH if p == T().ROW_BONES else WATCH + 10 + 8 * min(depth or 0, 8))


# ---------------------------------------------------------------- dessin
def timecode(sc, f=None):
    return tc.show(sc, f)


def draw_keys(p, o, path, ci, cy, XL, px, words):
    """Les clés d'une ligne de propriété : leur forme, leur couleur, leur numéro"""
    t, u = T(), T().px
    kinds, tags = t.key_shapes(o, path, ci), keylabels.on_line(t, o, path, ci)
    if len(kinds) > 1:
        p.rect(px(min(kinds)), cy - .75, px(max(kinds)), cy + .75, rgb(VIOLET, .55))
    ranks, free = keylabels.rank_of(o, path) if keylabels.numbers else {}, -1e9
    for f, (ks, left, right) in sorted(kinds.items()):
        eased = "EASE" in (left, right) or "AUTO" in (left, right)
        if ks:
            p.dot(XL(f), cy, u(9), rgb(ACCENT, .35))
        tag = tags.get(f)
        n = str(ranks.get(round(f, 3), ""))
        half = max(u(6), width(n, u(9)) / 2 + u(2.5)) if n else 0
        if n and XL(f) - half >= free:               # trop serrées pour se lire, elles gardent leur forme
            free = XL(f) + half
            c = rgb(keylabels.COLORS[tag - 1][1]) if tag else rgb("FFFFFF") if ks else rgb(VIOLET if eased else KEY)
            p.rect(XL(f) - half, cy - u(6.5), XL(f) + half, cy + u(6.5), c, u(2.5), rgb("FFFFFF") if ks else c, u(1.5) if ks else 0)
            words.append((XL(f), cy - u(3.2), n, u(9), rgb(BG)))
            continue
        if ks and tag:                              # choisie et colorée : un liseré blanc autour de sa couleur
            tl_dessin.glyph(p, left, right, XL(f), cy, u(7.5), rgb("FFFFFF"))
        tl_dessin.glyph(p, left, right, XL(f), cy, u(5.5), rgb(keylabels.COLORS[tag - 1][1]) if tag else rgb("FFFFFF") if ks else rgb(VIOLET if eased else KEY))


def draw_bands(ctx, p, w, X, px, xs, xe, flat):
    """Bandes du haut : zone de travail, puis marqueurs"""
    from . import cells
    t, region, sc, u = T(), ctx.region, ctx.scene, T().px
    wa, wb = t.work_span(sc)
    y0, y1 = t.work_band(region)
    m0, m1 = t.marker_band(region)
    with clip(0, 0, w, m0):                             # un calque défilé s'arrête sous les bandes, sans mordre sur la règle
        p.flush()
    p.rect(0, m0, w, y1, rgb(PANEL2))
    p.rect(0, m0, w, m0 + 1, rgb(BG))
    p.rect(px(wa), y0 + u(3), px(wb + 1), y1 - u(2), rgb(ACCENT, .45 if sc.use_preview_range else .28), u(3))
    for x in (xs, xe - u(5)):
        p.rect(x, y0 + u(2), x + u(5), y1 - u(1), rgb(ACCENT), u(2))
    if flat:
        cells.draw_onion(ctx, p, X)
    for mk in sc.timeline_markers:
        x, c = X(mk.frame), rgb(ACCENT_HI if mk.select else KEY)
        p.rect(round(x), 0, round(x) + 1, m0, c[:3] + (.25,))
        p.rect(x - u(4), m0 + u(7), x + u(4), m1 - u(3), c, u(1.5))
        p.tri((x - u(4), m0 + u(8)), (x + u(4), m0 + u(8)), (x, m0 + u(3)), c)


def draw_bars():
    ctx, t = bpy.context, T()
    if not t.is_open(ctx):
        return
    region, sc, u = ctx.region, ctx.scene, t.px
    rows, subs, y_top, _rh = T().rows(ctx, region)
    w, p, X = region.width, Pen(), lambda f: t.x_of(region, f)
    px = lambda f, late=0: max(-50, min(w + 50, t.x_of(region, f, late)))
    p.rect(0, 0, w, region.height - u(23), rgb(BG))      # tout sauf la règle du temps
    p.flush()
    wa, wb = t.work_span(sc)
    xs, xe = X(wa), X(wb + 1)
    seen, curves = lambda y0, y1: y0 < y_top and y1 > 0, graph.on(ctx)
    for i, o, y0, y1 in () if curves else rows:
        if seen(y0, y1):
            p.rect(0, y0 + 1, w, y1 - 1, rgb(PANEL3 if o.select_get() else PANEL))
    for o, path, y0, y1, ci in () if curves else subs:
        if seen(y0, y1):
            p.rect(0, y0 + 1, w, y1 - 1, rgb(PANEL if path == t.ROW_FOLDER else PANEL2))
    p.rect(max(0, xs), 0, min(w, xe), y_top, rgb(ACCENT, .055))          # zone de travail teintée, le reste assombri
    p.rect(0, 0, max(0, min(w, xs)), y_top, rgb(BG, .5))
    p.rect(max(0, min(w, xe)), 0, w, y_top, rgb(BG, .5))
    fps = max(1, round(sc.render.fps / (sc.render.fps_base or 1)))
    ppf = 1 / max(t.frames_per_pixel(region), 1e-6)
    step = next((s for s in (1, 5, fps, 2 * fps, 5 * fps, 10 * fps, 30 * fps, 60 * fps, 300 * fps) if s * ppf >= u(48)), 1200 * fps)
    f = sc.frame_start + (int(region.view2d.region_to_view(0, 0)[0]) - sc.frame_start) // step * step
    while X(f) <= w:
        x = round(X(f))
        p.rect(x, 0, x + 1, y_top, rgb(TEXT, .045))
        f += step
    flat, hid, dirs = sc.ak_2d, folders.marked(sc, "ak_hide"), folders.picked(ctx)
    for i, o, y0, y1 in () if curves else rows:
        if not seen(y0, y1) or flat and o.type == "GREASEPENCIL":
            continue
        sel, on, (a, b) = o.select_get(), o.ak_visible and o not in hid, t.span_of(o, sc)
        c, d = t.tint_of(o), t.late(o)
        x0, x1 = px(a, d), px(b + 1, d)
        b0, b1 = y0 + u(3), y1 - u(3)
        p.rect(x0, b0, x1, b1, c + ((1 if sel else .72) * (1 if on else .3),), u(6), rgb(TEXT, .95) if sel else c + (.0,), u(1.5) if sel else 0)
        if o.get("ak_son"):
            sound.draw(p, o, sc, lambda f: t.x_of(region, f, d), x0, x1, b0, b1, w, rgb(BG, .5 if on else .25), u(2.5))
        tl_bords.draw(p, o, x0, x1, (y0 + y1) / 2, c)
    words = []
    for o, path, y0, y1, ci in () if curves else subs:
        if not seen(y0, y1):
            continue
        cy = (y0 + y1) / 2
        if path == t.ROW_FOLDER:
            r, c = folders.span(o, sc), t.FOLDER_TINTS.get(o.color_tag, rgb(KEY)[:3])
            if r:                                       # la barre d'un dossier va du premier début à la dernière fin
                d = t.late(o)
                x0, x1, sel = px(r[0], d), px(r[1] + 1, d), o in dirs
                p.rect(x0, y0 + u(5), x1, y1 - u(5), c + ((.55 if sel else .3) * (.4 if o.ak_hide else 1),), u(4), rgb(TEXT, .95) if sel else c + (.8,), u(1.5) if sel else 1)
                tl_bords.draw(p, None if o.ak_lock else precomp.ctl(o), x0, x1, cy, (0, 0, 0), 4)
            continue
        if path.startswith("\x00"):
            continue
        d = t.late(o, path)
        XL = lambda f: t.x_of(region, f, d)
        if path == drawings.PATH:
            drawings.draw(p, o, XL, y0, y1, w, t.span_of(o, sc)[1], u)
            continue
        draw_keys(p, o, path, ci, cy, XL, lambda f: px(f, d), words)
    if not curves:
        temps_lecture.heads(ctx, p, X, rows, subs, seen, u, rgb("F5A623"))
    from . import gestes_dessin
    from . import cells
    graph.draw(ctx, p, X, y_top, words) if curves else cells.draw(ctx, p, X, rows, y_top, words) if flat else gestes_dessin.draw(ctx, p, X, rows, subs, y_top, words)
    if flat and not curves:
        ease_strip.draw(ctx, p, X, subs, y_top, words)
    if not curves:
        drops(p, w, u, False)
    draw_bands(ctx, p, w, X, px, xs, xe, flat)
    m0 = t.marker_band(region)[0]
    x = X(sc.frame_current)
    p.rect(round(x) - u(1) / 2, 0, round(x) + u(1) / 2 + .5, y_top, rgb(ACCENT))
    if t.frame_box:
        p.rect(*t.frame_box, rgb(ACCENT, .14), u(2), rgb(ACCENT_HI, .9), 1)
    b0, b1 = t.foot(region)
    p.rect(0, 0, w, b1, rgb(PANEL2))
    p.flush()
    for a in words:
        if a[1] < m0 - u(2) or gestes_dessin.offset:
            text(*a, center=not curves and len(a[2]) < 12 and not a[2].startswith("="))
    expr_dessin.draw(ctx, subs, b1, m0, curves)
    gpu.state.blend_set("NONE")
    for mk in sc.timeline_markers:
        if -u(10) <= X(mk.frame) <= w:
            text(X(mk.frame) + u(8), m0 + u(5), mk.name, u(10), rgb(ACCENT_HI if mk.select else TEXT, .9))
    for f in tl_rows.over:
        f(ctx, subs)
    if not rows:
        t_ = "Compo vide : menu Calque › Nouveau, ou glisser un fichier ici"        # au milieu, et jamais sous la tête de lecture posée au début
        tw = width(t_, u(12))
        text(max(u(16), (w - tw) / 2, min(X(sc.frame_start) + u(16), w - tw - u(8))), y_top - u(60), t_, u(12), rgb(DIM))


def type_icon(o):
    from .blending import image_node
    if o.get("ak_adjust"):
        return "ADJUST"
    if sound.pure(o):
        return "SOUND"
    return "IMAGE" if o.type == "MESH" and image_node(o) else o.type if o.type in {"MESH", "FONT", "CURVE", "EMPTY", "CAMERA", "LIGHT"} else "AUTRE"


def draw_list():
    ctx, t = bpy.context, T()
    if not t.is_open(ctx):
        return
    from . import columns
    region, sc, u = ctx.region, ctx.scene, t.px
    rows, subs, y_top, _rh = T().rows(ctx, region)
    w, p, c, words = region.width, Pen(), cols(region), []
    say = lambda *a, **k: words.append((a, k))
    white, dim, faint = rgb(TEXT), rgb(DIM), rgb(FAINT)
    act, now, s = ctx.view_layer.objects.active, sc.frame_current, u(11)
    clock = temps_lecture.clock(sc, now)
    seen = lambda y0, y1: y0 < y_top and y1 > 0
    p.rect(0, 0, w, region.height - u(23), rgb(BG))      # tout sauf la recherche
    p.flush()
    hid, dirs = folders.marked(sc, "ak_hide"), folders.picked(ctx)
    masks = {}                                          # calque ou dossier → un calque s'en sert de cache
    for o in t.layers(ctx):
        for q in o.ak_mattes:
            masks[mattes_image.target(q)] = o

    def tail(o, y0, y1, cy, ty):
        """Colonnes de droite d'un calque ou d'un dossier : fx, cache, parent"""
        if "fx" in c:
            st = fx.stack(o)
            mods = [m for m in o.modifiers if m.name not in ("Encre", mattes_image.MOD)]
            if st or mods:
                live = any(q[2] for q in st) if st else any(m.show_viewport for m in mods)
                say(c["fx"], ty, "fx", s, white if live else faint, center=True)
        if "matte" in c and (precomp.is_ctl(o) or mattes_image.can(o)):
            x, n = c["matte"], len(o.ak_mattes)
            q = o.ak_mattes[0] if n else None
            icon(p, "WHIP", x + u(8), cy, u(6), white if n else dim, u(1.1))
            p.rect(x + u(18), y0 + u(4), x + c["mw"] - u(38 if n == 1 else 6), y1 - u(4), rgb(BG, .55), u(4))
            z = mattes_image.target(q) if q else None
            say(x + u(24), ty, fit("Pas de cache" if not n else z.name if n == 1 and z else f"{n} caches", u(10), c["mw"] - u(66 if n == 1 else 34)), u(10), white if n else dim)
            if n == 1:
                toggles(q, x, cy, ty)
        if c["parent"] < c["end"]:
            icon(p, "WHIP", c["parent"] + u(8), cy, u(6), white if precomp.up(o) else dim, u(1.1))
            p.rect(c["parent"] + u(18), y0 + u(4), c["end"] - u(4), y1 - u(4), rgb(BG, .55), u(4))
            say(c["parent"] + u(24), ty, fit(t.parent_name(o) if precomp.up(o) else "Aucun", u(10), c["end"] - c["parent"] - u(32)), u(10), white if precomp.up(o) else dim)

    def mode(m, y0, y1, cy, ty):
        """Colonne Mode : m porte le mode de fusion, une matière ou un dossier"""
        if "mode" in c and m:
            p.rect(c["mode"], y0 + u(4), c["mode"] + c["modew"], y1 - u(4), rgb(BG, .55), u(4))
            say(c["mode"] + u(6), ty, fit(MODES.get(m.ak_mode, "Normal"), u(10), c["modew"] - u(20)), u(10), white if m.ak_mode != "NORMAL" else dim)
            icon(p, "OPEN", c["mode"] + c["modew"] - u(8), cy, u(5), dim, u(1.2))

    def toggles(q, x, cy, ty):
        """Les deux bascules d'After : alpha ou luminance, puis inversé"""
        icon(p, "ALPHA" if q.mode == "ALPHA" else "LUMA", x + c["mw"] - u(28), cy, u(6), white, u(1.2))
        icon(p, "INVERT", x + c["mw"] - u(12), cy, u(6), rgb(ACCENT_HI) if q.invert else dim, u(1.2))
    def badges(x, cy):
        """Contre le bord droit du nom : sert de cache, guide, timide. Rend la place où le nom s'arrête"""
        at = c["name"]
        if "shy" in c:                                  # sa colonne : un clic l'allume
            icon(p, "SHY", c["shy"], cy, u(5), white if x.ak_shy else faint, u(1.1))
        for k, there, hue in (("MASK", x in masks, rgb(ACCENT_HI)), ("GUIDE", x.ak_guide, rgb(ACCENT_HI)), ("SHY", x.ak_shy and "shy" not in c, dim)):
            if there:
                at -= u(14)
                icon(p, k, at + u(5), cy, u(5 if k != "GUIDE" else 4.2), hue, u(1.1))
        return at
    for i, o, y0, y1 in rows:
        if not seen(y0, y1):
            continue
        cy, ty, sel, on, locked, dx = (y0 + y1) / 2, (y0 + y1) / 2 - u(4), o.select_get(), o.ak_visible, o.hide_select, INDENT * min(tl_rows.depth.get(o.name, 0), 6)
        p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb(PANEL3 if sel else PANEL), u(5))
        if sel:
            p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb(ACCENT, .34 if o == act else .2), u(5))
        icon(p, "EYE", u(EYE), cy, u(6), faint if o in hid else white, u(1.2)) if on else p.dot(u(EYE), cy, u(1.5), faint)
        icon(p, "SOLO", u(SOLO), cy, u(8), rgb("E7C74C")) if o.ak_solo else p.dot(u(SOLO), cy, u(1.5), faint)
        icon(p, "LOCK", u(LOCK), cy, u(6), faint if "ak_verrou" in o else white, u(1.2)) if locked else p.dot(u(LOCK), cy, u(1.5), faint)
        on = on and o not in hid                        # éteint par son dossier : œil et nom grisés
        if dx:
            p.rect(u(TYPE), y0, u(TYPE) + 1, y1, rgb(DIM, .45))
        p.dot(u(LABEL), cy, u(5), t.tint_of(o) + (1,))
        icon(p, "OPEN" if t.is_unfolded(o) else "SHUT", u(TWIRL), cy, u(7), dim, u(1.4))
        icon(p, type_icon(o), u(TYPE + dx), cy, u(6), dim if not on else white, u(1.2))
        say(u(NUM), ty, str(i + 1), u(10), rgb(ACCENT_HI) if index.KEY in o and index.keyed(o) else dim)      # en couleur : son rang change dans le temps
        say(u(NAME + dx), ty, fit(comp_lien.title(o), s, badges(o, cy) - u(NAME + dx + 6)), s, white if on and not locked else dim)
        tail(o, y0, y1, cy, ty)
        columns.draw(c, say, sc, o, None, ty, u(10), locked)
        if "fx" in c and not sound.pure(o):
            icon(p, "CUBE", c["cube"], cy, u(6), white if units.is_3d(o) else faint, u(1.1))
            icon(p, "BLUR", c["blur"], cy, u(6), (white if sc.render.use_motion_blur else dim) if o.ak_flou else faint, u(1.1))
        mode(o.active_material if o.get("ak_calque") else None, y0, y1, cy, ty)
    hues = graph.tints(graph.lines(ctx)) if graph.on(ctx) else {}
    bone = act.data.bones.active.name if act and act.type == "ARMATURE" and act.data.bones.active else None
    for o, path, y0, y1, ci in subs:
        if not seen(y0, y1):
            continue
        cy, ty = (y0 + y1) / 2, (y0 + y1) / 2 - u(4)
        if path == t.ROW_FOLDER:
            p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb(PANEL3), u(5))
            if o in dirs:
                p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb(ACCENT, .34), u(5))
            dot = lambda x: p.dot(u(x), cy, u(1.5), faint)
            dot(EYE) if o.ak_hide else icon(p, "EYE", u(EYE), cy, u(6), white, u(1.2))
            icon(p, "SOLO", u(SOLO), cy, u(8), rgb("E7C74C")) if o.ak_solo else dot(SOLO)
            icon(p, "LOCK", u(LOCK), cy, u(6), white, u(1.2)) if o.ak_lock else dot(LOCK)
            col, dx = t.FOLDER_TINTS.get(o.color_tag, rgb(KEY)[:3]) + (1,), INDENT * min(ci or 0, 6)
            p.dot(u(LABEL), cy, u(5), col)
            icon(p, "OPEN" if o.ak_ouvert else "SHUT", u(TWIRL), cy, u(7), white, u(1.6))
            icon(p, "COMP" if comp_lien.shown(o) else "FOLDER", u(TYPE + dx), cy, u(7), col)
            name, n = fit(comp_lien.title(o), u(12), badges(o, cy) - u(NAME + dx + 30)), sum(not precomp.inner(x) for x in t.folder_layers(ctx, o))
            say(u(NAME + dx), ty, name, u(12), dim if o.ak_hide else white)
            say(u(NAME + dx + 8) + width(name, u(12)), ty, str(n), u(9), dim)
            if precomp.ctl(o):
                tail(precomp.ctl(o), y0, y1, cy, ty)
                mode(o, y0, y1, cy, ty)
            columns.draw(c, say, sc, precomp.ctl(o), o, ty, u(10), o.ak_lock)
            continue
        if path == ease_strip.CV:
            ease_strip.draw_row(p, say, o, y0, y1, w)
            continue
        if path.startswith(expr_saisie.EX):
            expr_dessin.draw_row(p, say, o, path, y0, y1, w)
            continue
        p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb(PANEL2), u(5))
        if path.startswith(FX_ROW):
            s_ = next((q for q in fx.stack(o) if FX_ROW + str(q[0]) == path), None)
            if s_:
                if fx_clip.lit(o, s_[0]):
                    p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb(ACCENT, .22), u(5))
                p.rect(u(EYE - 5), cy - u(5), u(EYE + 5), cy + u(5), rgb(ACCENT if s_[2] else BG, .9), u(2))
                say(u(EYE), ty, "fx", u(8), rgb("FFFFFF") if s_[2] else dim, center=True)
                if fx.params(s_[1], o, s_[0]):
                    icon(p, "SHUT" if f"FX{s_[0]}" in tl_data.plis(o) else "OPEN", u(WATCH - 12), cy, u(5), dim, u(1.2))
                say(u(WATCH - 2), ty, fx.title(o, s_[0], s_[1]), s, white if s_[2] else dim)
            continue
        if path.startswith(GR_ROW):
            k = path[len(GR_ROW):]
            icon(p, "SHUT" if k in tl_data.plis(o) else "OPEN", u(WATCH - 24), cy, u(5), dim, u(1.2))
            say(u(WATCH - 14), ty, "Transformation" if k == "TR" else "Effets", s, white)
            continue
        if path == TR_ROW:
            icon(p, "OPEN" if t.shown(o) else "SHUT", u(WATCH - 12), cy, u(5), dim, u(1.2))
            say(u(WATCH), ty, "Géométrie", s, rgb(TEXT, .75))
            continue
        if path == MP_ROW:
            icon(p, "OPEN" if any(q in t.shown(o) for q in multiparent.paths(o)) else "SHUT", u(WATCH - 12), cy, u(5), dim, u(1.2))
            say(u(WATCH), ty, "Parents", s, rgb(TEXT, .75))
            q = multiparent.main(o)                     # celui qui compte le plus en ce moment
            say(u(VALUE), ty, fit(q.name if q else "Aucun", s, c["name"] - u(VALUE + 6)), s, dim)
            continue
        if path.startswith(MT_ROW):
            n = int(path[len(MT_ROW):])
            if n < len(o.ak_mattes):
                q = o.ak_mattes[n]
                z = mattes_image.target(q)
                icon(p, "MASK", u(WATCH), cy, u(5), dim, u(1.1))
                say(u(PROP), ty, f"Cache {n + 1}", s, rgb(TEXT, .75))
                if n:                                   # comment il se combine avec ceux du dessus
                    say(u(PROP + 58), ty, "ajouté" if q.op == "ADD" else "croisé", s, rgb(ACCENT_HI))
                x = c["cache"]
                icon(p, "WHIP", x + u(8), cy, u(6), white, u(1.1))
                wide = c.get("mw", u(104)) - u(38 if "mw" in c else 6)
                p.rect(x + u(18), y0 + u(4), x + wide, y1 - u(4), rgb(BG, .55), u(4))
                say(x + u(24), ty, fit(z.name if z else "?", u(10), wide - u(28)), u(10), white)
                if "matte" in c:
                    toggles(q, x, cy, ty)
                    icon(p, "CROSS", c["parent"] + u(8), cy, u(5), dim, u(1.2))        # Parent masqué : le menu du cache le retire
            continue
        if path.startswith("\x00"):
            name = path[len(t.ROW_BONE):] if path.startswith(t.ROW_BONE) else None
            x = bone_triangle_x(path, ci)
            icon(p, "OPEN" if (o.ak_os_liste if name is None else t.bone_shown(o, name)) else "SHUT", x, cy, u(7), dim, u(1.4))
            say(x + u(12), ty, "Os" if name is None else name, s, rgb(ACCENT_HI) if name and name == bone and o == act else white)
            continue
        if hues and (o.name, path, ci) in graph.picks or fx_clip.lit(o, None, path, ci):
            p.rect(u(3), y0 + 1, w + u(9), y1 - 1, rgb(ACCENT, .22), u(5))
        frames = [f for f, _s in t.key_marks(o, path, ci)]
        now = clock(o)
        if frames:                                      # navigateur de clés : ◀ ◆ ▶
            here = any(abs(f - now) < .5 for f in frames)
            icon(p, "PREV", u(K_PREV), cy, u(7), white if min(frames) < now - .5 else faint)
            icon(p, "NEXT", u(K_NEXT), cy, u(7), white if max(frames) > now + .5 else faint)
            p.diamond(u(K_KEY), cy, u(5), rgb(ACCENT_HI) if here else (0, 0, 0, 0), rgb(ACCENT_HI if here else DIM), u(1.2))
        icon(p, "PENCIL" if path == drawings.PATH else "WATCH", u(WATCH), cy, u(6), rgb(ACCENT_HI) if frames else dim, u(1.3))
        expr_dessin.mark(p, say, o, path, cy)
        label = multiparent.label(o, multiparent.number(path)) if path.startswith(multiparent.HEAD) else fx.label(o, path) if ci is None else f"{fx.label(o, path)} {'XYZW'[ci]}"
        say(u(PROP), ty, fit(label, s, u(VALUE - PROP - 6)), s, white if frames else rgb(TEXT, .75))
        if path == "scale" and ci is None and units.ae(o, path) and not o.ak_scale_free:
            icon(p, "LINK", u(LINK), cy, u(6), dim, u(1.1))
        q = fx.spec(o, path)
        if q and q[2][2] == fx.C:
            col = tuple(o.path_resolve(path))
            p.rect(u(VALUE), cy - u(6), u(VALUE + 30), cy + u(6), tuple(max(0, c) ** (1 / 2.2) for c in col[:3]) + (1,), u(3), rgb(DIM, .6), 1)
        for _i, val, xa, xb in t.value_boxes(o, path, ci):
            hue = hues.get((o.name, path, _i or 0))     # la valeur prend la couleur de sa courbe
            if hue:
                p.rect(xa, y0 + u(2), xb, y0 + u(3.5), rgb(hue))
            say(xa, ty, val, s, rgb(hue) if hue else rgb("F08A80" if links.drivers(o, path) or expr.has(o, path) or exprs.on(o, path) else ACCENT_HI))      # rouge : une expression commande
        if path != drawings.PATH:
            icon(p, "WHIP", c["parent"] + u(8), cy, u(5.5), rgb("F08A80") if links.drivers(o, path) else faint, u(1.1))
    # titres des colonnes, à hauteur des marqueurs
    m0, m1 = t.marker_band(region)
    hy, hs = (m0 + m1) / 2 + u(5), u(10)
    top = Pen()
    for k, x in (("EYE", u(EYE)), ("SOLO", u(SOLO)), ("LOCK", u(LOCK))):
        icon(top, k, x, hy, u(5), dim, u(1.1))
    drops(p, w, u)
    b0, b1 = t.foot(region)
    p2 = Pen()
    p2.rect(0, 0, w, b1, rgb(PANEL2))
    columns.buttons(p2, region)
    with clip(0, 0, w, m0):
        p.flush()
        for a, k in words:
            if b1 - u(4) < a[1] < m0:
                text(*a, **k)
    p2.rect(0, m0, w, t.work_band(region)[1], rgb(PANEL2))
    p2.flush()
    if "fx" in c:
        icon(top, "CUBE", c["cube"], hy, u(5), dim, u(1.1))
    if "shy" in c:
        icon(top, "SHY", c["shy"], hy, u(5), dim, u(1.1))
    if "fx" in c:
        icon(top, "BLUR", c["blur"], hy, u(5), dim, u(1.1))
    top.flush()
    ty = hy - u(4)
    text(u(NUM), ty, "N°", hs, dim)
    q = "Nom du calque"
    text(u(NAME), ty, q if fit(q, hs, c["name"] - u(NAME + 6)) == q else "Nom", hs, dim)
    if "fx" in c:
        text(c["fx"], ty, "fx", hs, dim, center=True)
    if "mode" in c:
        text(c["mode"] + u(6), ty, "Mode", hs, dim)
    if "matte" in c:
        text(c["matte"] + u(4), ty, "Cache", hs, dim)
    if c["parent"] < c["end"]:
        text(c["parent"] + u(4), ty, "Parent et lien" if c["end"] - c["parent"] > u(100) else "Parent", hs, dim)
    columns.titles(c, text, ty, hs)
    if t.whip:
        x0, y0, x1, y1 = t.whip
        with clip(0, 0, w + u(20), m0):                 # la liste a défilé : le fil part de derrière les titres
            p.line([(x0, y0), (x1, y1)], rgb(ACCENT_HI), u(1.5))
            p.dot(x1, y1, u(4), rgb(ACCENT_HI))
            p.flush()
    gpu.state.blend_set("NONE")


def drops(p, w, u, names=True):
    """Pendant qu'on glisse un calque dans la liste : le trait où il tombera, ou le dossier qui le recevra"""
    if folders.drop:
        y, depth, into = folders.drop
        if into:
            p.rect(u(3) if names else 0, into[0], w + u(9), into[1], rgb(ACCENT, .3), u(5), rgb(ACCENT_HI), u(1.5))
        else:
            p.rect(u(TYPE - 8 + INDENT * depth) if names else 0, y - u(1), w, y + u(1), rgb(ACCENT_HI), u(1))


def foot(region):
    """Plus de barre d'outils en bas : seulement la place de la réglette de zoom"""
    u = T().px
    return u(14), u(14)


def native_rows(show=False):
    """Les lignes d'origine de Blender restent actives sous la timeline et volaient des clics : on les vide"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "DOPESHEET_EDITOR" and a.ui_type == "DOPESHEET":
                ds, on = a.spaces.active.dopesheet, show or not w.scene.ak_timeline
                if ds.show_summary != on or ds.show_only_errors == on:
                    ds.show_summary, ds.show_only_errors = on, not on


def _watch():
    try:
        native_rows()
        keybar.footer()
    except Exception:
        traceback.print_exc()
        return None
    return 2.0


_on = []


def register():
    for f, where in ((tl_dessin.safe(draw_bars), "WINDOW"), (tl_dessin.safe(draw_list), "CHANNELS")):
        _on.append((bpy.types.SpaceDopeSheetEditor.draw_handler_add(f, (), where, "POST_PIXEL"), where))
    bpy.app.timers.register(_watch, first_interval=.3, persistent=True)
    T().redraw()


def unregister():
    if bpy.app.timers.is_registered(_watch):
        bpy.app.timers.unregister(_watch)
    for h, where in _on:
        bpy.types.SpaceDopeSheetEditor.draw_handler_remove(h, where)
    _on.clear()
    native_rows(True)
    keybar.footer(True)
    T().redraw()
