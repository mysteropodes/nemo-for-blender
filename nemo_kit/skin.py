"""La timeline telle qu'on la voit : colonnes, barres et clés à la manière d'After, valeurs dans ses unités.
Ce qu'elle lit et écrit dans un calque est dans tl_valeurs.py"""
import traceback
from types import SimpleNamespace
import bpy
import gpu
from . import apercu_lecture, caches, columns, decor_liste, decor_objets, drawings, ease_strip, expr_dessin, filtre_animes, folders, folders_ops, gestes_glisse, graph, keybar, keylabels, liste_calque, liste_lignes, liste_titres, marques, marques_calque, mattes_image, precomp, reperes, son_fondu_barre, sound, tc, tempo_ui, temps_lecture, tl_bords, tl_dessin, tl_places, tl_rows, tl_survol
from .columns import cols
from .gfx import Pen, clip, text, width
from .liste_calque import INDENT
from .style import ACCENT, ACCENT_HI, BAR, BARS, BG, DIM, FAINT, KEY, PANEL, PANEL2, PANEL3, TEXT, VIOLET, rgb
from .tl_places import EYE, K_KEY, K_NEXT, K_PREV, LOCK, SOLO       # noqa : d'autres fichiers les lisent ici
from .tl_rows import FX_ROW, GP_ROW, GR_ROW, MP_ROW, MT_ROW, TR_ROW        # noqa
from .units import T

_error = tl_dessin.error                               # la dernière erreur de dessin ; vide quand tout va bien


def type_tint(o):
    return rgb(BARS.get(o.type, BAR))[:3]


def bone_triangle_x(p, depth):
    return liste_lignes.bone_triangle_x(SimpleNamespace(u=T().px, t=T()), p, depth)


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
        x, own = X(mk.frame), marques.tint(sc, mk)
        c = (*own, 1) if own else rgb(ACCENT_HI if mk.select else KEY)
        p.rect(round(x), 0, round(x) + 1, m0, c[:3] + (.45 if own else .25,))
        if own and mk.select:                           # choisi : un liseré blanc autour de sa couleur
            p.rect(x - u(5.5), m0 + u(5.5), x + u(5.5), m1 - u(1.5), rgb("FFFFFF"), u(2.5))
        p.rect(x - u(4), m0 + u(7), x + u(4), m1 - u(3), c, u(1.5))
        p.tri((x - u(4), m0 + u(8)), (x + u(4), m0 + u(8)), (x, m0 + u(3)), c)


def draw_time(p, sc, region, X, y_top, u):
    """Les traits du temps : les secondes, ou les temps et les mesures quand le tempo est montré"""
    if sc.ak_tempo_on:
        return tempo_ui.draw(p, sc, region, y_top, u)
    fps = max(1, round(sc.render.fps / (sc.render.fps_base or 1)))
    ppf = 1 / max(T().frames_per_pixel(region), 1e-6)
    step = next((s for s in (1, 5, fps, 2 * fps, 5 * fps, 10 * fps, 30 * fps, 60 * fps, 300 * fps) if s * ppf >= u(48)), 1200 * fps)
    f = sc.frame_start + (int(region.view2d.region_to_view(0, 0)[0]) - sc.frame_start) // step * step
    while X(f) <= region.width:
        x = round(X(f))
        p.rect(x, 0, x + 1, y_top, rgb(TEXT, .045))
        f += step


def vide(ctx, rows, subs):
    """Le mot au milieu d'une timeline sans aucune ligne. Une compo posée ou un dossier replié n'ont pas de ligne de calque, mais la leur suffit"""
    if rows or subs:
        return ""
    if T().layers(ctx):
        if ctx.space_data.dopesheet.filter_text.strip():
            return "Aucun calque de ce nom"
        if ctx.scene.ak_shy_on:
            return "Les calques timides sont masqués"
        if filtre_animes.allume(ctx.scene):
            return "Aucun calque animé"
    return "Compo vide : menu Calque › Nouveau, ou glisser un fichier ici"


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
            p.rect(0, y0 + 1, w, y1 - 1, rgb(PANEL if path == t.ROW_FOLDER or path.startswith(decor_objets.LIGNE) else PANEL2))
    p.rect(max(0, xs), 0, min(w, xe), y_top, rgb(ACCENT, .055))          # zone de travail teintée, le reste assombri
    p.rect(0, 0, max(0, min(w, xs)), y_top, rgb(BG, .5))
    p.rect(max(0, min(w, xe)), 0, w, y_top, rgb(BG, .5))
    draw_time(p, sc, region, X, y_top, u)
    flat, hid, dirs = sc.ak_2d, folders.marked(sc, "ak_hide"), folders.picked(ctx)
    for i, o, y0, y1 in () if curves else rows:
        if not seen(y0, y1) or flat and o.type == "GREASEPENCIL":
            continue
        sel, on, (a, b) = o.select_get(), o.ak_visible and o not in hid, t.span_of(o, sc)
        c, d = t.tint_of(o), t.late(o)
        x0, x1 = px(a, d), px(b + 1, d)
        b0, b1 = y0 + u(3), y1 - u(3)
        gestes_glisse.draw(p, o, sc, lambda f: px(f, d), b0, b1, c)
        p.rect(x0, b0, x1, b1, c + ((1 if sel else .72) * (1 if on else .3),), u(6), rgb(TEXT, .95) if sel else c + (.0,), u(1.5) if sel else 0)
        if o.get("ak_son"):
            sound.draw(p, o, sc, lambda f: t.x_of(region, f, d), x0, x1, b0, b1, w, rgb(BG, .5 if on else .25), u(2.5))
            son_fondu_barre.draw(p, region, o, sc, y0, y1)
        tl_bords.draw(p, o, x0, x1, (y0 + y1) / 2, c)
    words = []
    for o, path, y0, y1, ci in () if curves else subs:
        if not seen(y0, y1):
            continue
        cy = (y0 + y1) / 2
        if path == t.ROW_FOLDER:
            r, c = folders.span(o, sc), t.folder_tint(o, rgb(KEY)[:3])
            if r:                                       # la barre d'un dossier va du premier début à la dernière fin
                d = t.late(o)
                x0, x1, sel = px(r[0], d), px(r[1] + 1, d), o in dirs
                p.rect(x0, y0 + u(5), x1, y1 - u(5), c + ((.55 if sel else .3) * (.4 if o.ak_hide else 1),), u(4), rgb(TEXT, .95) if sel else c + (.8,), u(1.5) if sel else 1)
                tl_bords.draw(p, None if o.ak_lock else precomp.ctl(o), x0, x1, cy, (0, 0, 0), 4)
            continue
        if path.startswith("\x00"):
            if path.startswith(decor_objets.LIGNE):
                decor_liste.barre(p, sc, o, path, y0, y1, px, u)
            continue
        d = t.late(o, path)
        XL = lambda f: t.x_of(region, f, d)
        if path == drawings.PATH:
            drawings.draw(p, o, XL, y0, y1, w, t.span_of(o, sc)[1], u)
            continue
        draw_keys(p, o, path, ci, cy, XL, lambda f: px(f, d), words)
    if not curves:
        marques_calque.draw(ctx, p, rows, subs, seen)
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
    x = X(apercu_lecture.tete(sc))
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
    if not curves:
        marques_calque.write(m0)
    for mk in sc.timeline_markers:
        if -u(10) <= X(mk.frame) <= w:
            text(X(mk.frame) + u(8), m0 + u(5), mk.name, u(10), rgb(ACCENT_HI if mk.select else TEXT, .9))
    for f in tl_rows.over:
        f(ctx, subs)
    t_ = vide(ctx, rows, subs)
    if t_:                                              # au milieu, et jamais sous la tête de lecture posée au début
        tw = width(t_, u(12))
        text(max(u(16), (w - tw) / 2, min(X(sc.frame_start) + u(16), w - tw - u(8))), y_top - u(60), t_, u(12), rgb(DIM))


def draw_list():
    ctx, t = bpy.context, T()
    if not t.is_open(ctx):
        return
    region, sc, u = ctx.region, ctx.scene, t.px
    rows, subs, y_top, _rh = T().rows(ctx, region)
    w, p, words, act = region.width, Pen(), [], ctx.view_layer.objects.active
    seen = lambda y0, y1: y0 < y_top and y1 > 0
    p.rect(0, 0, w, region.height - u(23), rgb(BG))      # tout sauf la recherche
    p.flush()
    masks = {}                                          # calque ou dossier → un calque s'en sert de cache
    for o in t.layers(ctx):
        for _i, q in caches.plain(o):
            masks[mattes_image.target(q)] = o
    L = SimpleNamespace(ctx=ctx, t=t, sc=sc, u=u, w=w, p=p, c=cols(region), say=lambda *a, **k: words.append((a, k)), s=u(11), white=rgb(TEXT), dim=rgb(DIM), faint=rgb(FAINT),
                        act=act, clock=temps_lecture.clock(sc, apercu_lecture.tete(sc)), hid=folders.marked(sc, "ak_hide"), dirs=folders.picked(ctx), masks=masks,
                        hues=graph.tints(graph.lines(ctx)) if graph.on(ctx) else {}, bone=act.data.bones.active.name if act and act.type == "ARMATURE" and act.data.bones.active else None)
    for i, o, y0, y1 in rows:
        if seen(y0, y1):
            liste_calque.layer(L, i, o, y0, y1)
    for o, path, y0, y1, ci in subs:
        if seen(y0, y1):
            liste_lignes.line(L, o, path, y0, y1, ci)
    m0, m1 = t.marker_band(region)
    drops(p, w, u)
    b1 = t.foot(region)[1]
    p2 = Pen()
    p2.rect(0, 0, w, b1, rgb(PANEL2))
    columns.buttons(p2, region)
    with clip(0, 0, w, m0):
        p.flush()
        for a, k in words:
            if b1 - u(4) < a[1] < m0:
                text(*a, **k)
    p2.rect(0, m0, w, t.work_band(region)[1], rgb(PANEL2))
    L.p = p2
    liste_titres.under(L, m0, m1)
    p2.flush()
    liste_titres.draw(L, m0, m1)
    if t.whip:
        x0, y0, x1, y1 = t.whip
        with clip(0, 0, w + u(20), m0):                 # la liste a défilé : le fil part de derrière les titres
            p.line([(x0, y0), (x1, y1)], rgb(ACCENT_HI), u(1.5))
            p.dot(x1, y1, u(4), rgb(ACCENT_HI))
            p.flush()
    liste_titres.moving(L, b1, m0, m1)
    for f in tl_survol.over:
        f(L)
    gpu.state.blend_set("NONE")


def drops(p, w, u, names=True):
    """Pendant qu'on glisse un calque dans la liste : le trait où il tombera, ou le dossier qui le recevra"""
    if folders_ops.drop:
        y, depth, into = folders_ops.drop
        if into:
            p.rect(u(3) if names else 0, into[0], w + u(9), into[1], rgb(ACCENT, .3), u(5), rgb(ACCENT_HI), u(1.5))
        else:
            p.rect(u(tl_places.TYPE - 8 + INDENT * depth) if names else 0, y - u(1), w, y + u(1), rgb(ACCENT_HI), u(1))


def foot(region):
    """Plus de barre d'outils en bas : seulement la place de la réglette de zoom"""
    u = T().px
    return u(14), u(14)


def native_rows(show=False):
    """Les lignes d'origine de Blender restent actives sous la timeline et volaient des clics : on les vide"""
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == "DOPESHEET_EDITOR" and a.ui_type == "DOPESHEET":
                ds, on = a.spaces.active.dopesheet, show or not w.scene.ak_timeline or reperes.a_blender(a.spaces.active)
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
