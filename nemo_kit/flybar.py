"""La barre flottante du dessin, comme dans Nemo : posée sur la compo, elle change avec l'outil. Un clic allume un guide, ses réglages s'ouvrent au survol.
La poignée de gauche la déplace, le chevron la replie. Les guides sont dans guides2d.py, ce qu'ils font aux traits dans strokes2d.py."""
import math
import bpy
import numpy as np
from bpy.props import EnumProperty
from . import anim2d, bucket, canvas, fichiers, guides2d, rulers, strokes2d, viewer, vue_tournee
from .comp import frame
from .gfx import Pen, text, width
from .reperes import T, in_comp
from .style import ACCENT, ACCENT_HI, DIM, FAINT, PANEL, PANEL2, PANEL3, TEXT, rgb as flat

FILE = "barre_flottante.json"
rgb = rulers.rgb                                        # pour les formes ; les mots et le curseur, eux, gardent la couleur telle quelle (flat)
NAMES = {"brush": "Pinceau", "shadow": "Pinceau d'ombre", "sym": "Symétrie", "persp": "Perspective", "curve": "Règle courbe", "predict": "Trait prédictif", "multi": "Dessiner sur plusieurs images",
         "grid": "Grille", "look": "Filtre de vue", "flip": "Feuilleter", "mirror": "Vue en miroir", "pot": "Pot de peinture", "marks": "Traits d'ombre", "trim": "Couper aux croisements",
         "box": "Choisir au rectangle", "lasso": "Choisir au lasso"}
END = ("grid", "look")
SETS = {"BRUSH": ("brush", "shadow", "sym", "persp", "curve", "predict", "multi", *END), "BUCKET": ("pot", "marks", *END), "ERASER": ("brush", "trim", *END), "G_LINE": ("brush", "sym", "persp", "multi", *END),
        "G_BOX": ("brush", "sym", "multi", *END), "G_CIRCLE": ("brush", "sym", "multi", *END), "STROKES": ("box", "lasso", *END)}
ALWAYS = ("flip", "mirror") if vue_tournee.READY else ("flip",)      # vue en miroir : à partir de Blender 5.3
BRUSHES = (("Pen", "Stylo"), ("Ink Pen", "Encre"), ("Pencil", "Crayon"), ("Marker Bold", "Marqueur"), ("Airbrush", "Aérographe"))
NATIVE = {"trim": "builtin.trim", "box": "builtin.select_box", "lasso": "builtin.select_lasso"}
SAY = {"predict": "Une ligne, une ellipse ou un rectangle tracés à la main deviennent nets", "mirror": "Retourne la vue pour contrôler le dessin", "trim": "Entourer un bout de trait : il s'arrête aux croisements",
       "box": "Glisser un rectangle sur les traits", "lasso": "Entourer les traits"}
bar = {"x": .5, "y": 0.0, "show": True, "fold": False, "speed": 6, "reach": 2}     # retenu d'un projet à l'autre
over = {"open": "", "pin": "", "hot": None, "drag": None}
_zones, _handle, _cursor = {}, None, None


# ---------------------------------------------------------------- quand la montrer
def native(context):
    q = context.workspace.tools.from_space_view3d_mode(context.mode)
    return q.idname if q else ""


def visible(context):
    s = context.scene
    return bool(bar["show"] and in_comp(s) and s.ak_2d and context.region_data is not None and context.region_data.view_perspective == "CAMERA"
                and not context.window_manager.ak_native and not context.screen.is_animation_playing)


def tiles(context):
    from .outil_actif import current
    k = "ERASER" if native(context) == NATIVE["trim"] else current(context)
    return SETS.get(k, END) if anim2d.drawn(context.object) else END


def lit(context, k):
    s = context.scene
    f = s.ak_flot
    if k in NATIVE:
        return native(context) == NATIVE[k]
    if k == "mirror":
        r3 = context.region_data
        return bool(getattr(r3, "use_view_flip_x", False))
    return {"grid": s.ak_grid, "look": f.look != "NONE", "marks": f.marks}[k] if k in ("grid", "look", "marks") else bool(getattr(f, k, False))


# ---------------------------------------------------------------- réglages
def brush(context):
    p = context.scene.tool_settings.gpencil_paint
    return p.brush if p else None


def get(context, k):
    s, b = context.scene, brush(context)
    if k == "size":
        return round(b.unprojected_size * 100) if b.use_locked_size == "SCENE" else b.size
    if k == "alpha":
        return round(b.strength * 100)
    if k == "steady":
        return round((b.smooth_stroke_radius - 10) / 15) + 1 if b.use_smooth_stroke else 0
    if k == "smooth":
        return round(b.gpencil_settings.active_smooth_factor * 100)
    if k in bar:
        return bar[k]
    a, n = k.split(".")
    return getattr({"f": s.ak_flot, "pot": s.ak_pot, "b": b}[a], n)


def put(context, k, v):
    s, b = context.scene, brush(context)
    if k == "size":
        if b.use_locked_size == "SCENE":
            b.unprojected_size = v / 100
        else:
            b.size = int(v)
    elif k == "alpha":
        b.strength = v / 100
    elif k == "steady":
        b.use_smooth_stroke = v > 0
        if v:
            b.smooth_stroke_radius, b.smooth_stroke_factor = int(10 + (v - 1) * 15), .9
    elif k == "smooth":
        b.gpencil_settings.active_smooth_factor = v / 100
    elif k in bar:
        bar[k] = v
    else:
        a, n = k.split(".")
        setattr({"f": s.ak_flot, "pot": s.ak_pot, "b": b}[a], n, v)


def picks(k):
    return [(i.identifier, i.name) for i in guides2d.Flot.bl_rna.properties[k].enum_items if i.identifier != "NONE"]


def rows(context, k):
    """Les rangées de réglages d'un bouton : (sorte, clé, mot, …)"""
    f, b = context.scene.ak_flot, brush(context)
    if k == "brush" and b:
        from .outil_actif import current
        size = ("step", "size", "Taille", 1, 300, 1, " px")
        if current(context) == "ERASER" or native(context) == NATIVE["trim"]:
            return [[size]]
        return [[("pick", "brush", BRUSHES)], [size, ("step", "alpha", "Opacité", 1, 100, 1, " %"), ("step", "steady", "Stabilisateur", 0, 6, 1, ""), ("step", "smooth", "Lissage du trait", 0, 100, 5, " %")],
                [("say", "", "Pression du stylet"), ("bool", "b.use_pressure_size", "Taille"), ("bool", "b.use_pressure_strength", "Opacité")]]
    if k == "pot":
        return [[("step", "pot.gap", "Fermer les trous", 0, 400, 2, " px"), ("step", "pot.grow", "Débord", -50, 50, 1, " px"), ("do", "REFRESH", "Recalculer")]]
    if k == "shadow":
        return [[*(("tint", i, "") for i in range(6)), ("bool", "f.marks", "Montrer"), ("do", "CLEAR", "Effacer")]]
    if k == "marks":
        return [[("do", "CLEAR", "Effacer")]]
    if k == "sym":
        return [[("pick", "f.smode", picks("smode")), ("step", "f.sectors", "Secteurs", 2, 24, 1, "") if f.smode == "RADIAL" else ("bool", "f.extend", "Prolonger"), ("do", "R_sym", "Réinitialiser")]]
    if k == "persp":
        return [[("pick", "f.pmode", picks("pmode")), ("step", "f.force", "Force", 5, 100, 5, " %"), ("bool", "f.rays", "Rayons"), ("bool", "f.lock", "Verrou"), ("do", "R_persp", "Réinitialiser")]]
    if k == "curve":
        return [[("pick", "f.ckind", picks("ckind")), ("do", "R_curve", "Réinitialiser")]]
    if k == "multi":
        return [[("pick", "f.scope", picks("scope"))]]
    if k == "grid":
        return [[("step", "f.step", "Pas", 4, 500, 10, " px")]]
    if k == "look":
        return [[("pick", "f.look", picks("look"))]]
    if k == "flip":
        return [[("say", "", "Garder appuyé"), ("step", "speed", "Vitesse", 2, 24, 1, " i/s"), ("step", "reach", "Dessins de chaque côté", 1, 6, 1, "")]]
    return [[("say", "", SAY[k])]] if k in SAY else []


# ---------------------------------------------------------------- icônes, dans une case de 24, y vers le bas
RAYS = [(3, 20), (9, 20), (15, 20), (21, 20)]
S_ = [(4 + 16 * i / 16, 12 - 7 * math.sin((i / 16 - .5) * 2 * math.pi) * .9) for i in range(17)]
ICONS = {
    "brush": [[(20, 4), (11.5, 12.5)], (7.5, 16.5, 4)], "shadow": [[(5, 19), (19, 5)], [(4, 12), (12, 4)], [(12, 20), (20, 12)]], "persp": [[(3, 7), (21, 7)], *[[(12, 7), q] for q in RAYS]],
    "sym": [[(12, 3), (12, 6)], [(12, 9), (12, 12)], [(12, 15), (12, 18)], [(8.5, 5), (4, 8), (4, 14), (8.5, 19)], [(15.5, 5), (20, 8), (20, 14), (15.5, 19)]],
    "curve": [S_], "predict": [[(3, 9), (6, 5), (9, 10), (13, 5), (17, 10), (21, 6)], [(3, 18), (21, 18)]], "multi": [[(4, 8), (15, 8), (15, 20), (4, 20), (4, 8)], [(8, 8), (8, 4), (20, 4), (20, 16), (15, 16)]],
    "grid": [[(4, 4), (20, 4), (20, 20), (4, 20), (4, 4)], [(4, 12), (20, 12)], [(12, 4), (12, 20)]], "look": ["half"], "flip": [[(12, 6), (4, 4), (4, 17), (12, 20), (12, 6), (20, 4), (20, 17), (12, 20)]],
    "mirror": [[(12, 3), (12, 21)], [(9, 7), (9, 17), (3, 17), (9, 7)], [(15, 7), (15, 17), (21, 17), (15, 7)]], "pot": [[(4, 12), (11, 5), (18, 12), (11, 19), (4, 12)], [(4, 12), (18, 12)], (20.5, 17.5, 2)],
    "marks": [[(5, 19), (19, 5)], [(4, 12), (12, 4)], [(12, 20), (20, 12)]], "trim": [[(5, 5), (16, 18)], [(19, 5), (8, 18)], (6.5, 19, 2.4), (17.5, 19, 2.4)],
    "box": [[(4, 6), (9, 6)], [(15, 6), (20, 6), (20, 10)], [(20, 14), (20, 18), (15, 18)], [(9, 18), (4, 18), (4, 14)], [(4, 10), (4, 6)]],
    "lasso": [[(12 + 8 * math.cos(t), 10 + 6 * math.sin(t)) for t in (math.pi * i / 10 for i in range(21))], [(7, 15), (6, 21)]], "fold": [[(14, 7), (9, 12), (14, 17)]], "open": [[(10, 7), (15, 12), (10, 17)]]}


def glyph(p, k, x, y, z, col):
    at = lambda q: (x + (q[0] - 12) * z, y - (q[1] - 12) * z)
    w = max(1.2, 1.7 * z)
    for q in ICONS[k]:
        if q == "half":
            L = [at((12 + 8 * math.sin(math.pi * i / 12), 12 - 8 * math.cos(math.pi * i / 12))) for i in range(25)]
            p.line(L, col, w)
            for a, b in zip(L[:12], L[1:13]):
                p.tri(at((12, 12)), a, b, col)
        elif isinstance(q, tuple):
            p.dot(*at(q), q[2] * z, col)
        else:
            p.line([at(v) for v in q], col, w)


# ---------------------------------------------------------------- dessin de la barre
def measure(item, u):
    kind, w = item[0], lambda t: width(t, u(10))
    if kind == "step":
        return w(item[2]) + u(6) + u(18) * 2 + max(w(f"{item[3]}{item[6]}"), w(f"{item[4]}{item[6]}")) + u(14)
    if kind == "pick":
        return sum(w(n) + u(14) for _k, n in item[2])
    if kind == "tint":
        return u(18)
    return w(item[2]) + (0 if kind == "say" else u(28) if kind == "bool" else u(14))


def widget(context, p, words, Z, item, x, y, h, u):
    """Un réglage ; note ses zones sensibles"""
    kind, k, hot, W = item[0], item[1], over["hot"], measure(item, u)
    mid, ty = y + h / 2, y + h / 2 - u(3.5)
    if kind == "say":
        words.append((x, ty, item[2], DIM))
    elif kind == "step":
        words.append((x, ty, item[2], DIM))
        a = x + width(item[2], u(10)) + u(6)
        p.rect(a, y, x + W, y + h, rgb(PANEL3), u(4))
        for sign, (m0, m1) in ((-1, (a, a + u(18))), (1, (x + W - u(18), x + W))):
            act = ("add", item, sign)
            col = rgb(TEXT if hot == act else DIM)
            c = (m0 + m1) / 2
            p.line([(c - u(3), mid), (c + u(3), mid)], col, u(1.2))
            if sign > 0:
                p.line([(c, mid - u(3)), (c, mid + u(3))], col, u(1.2))
            Z.append((m0, y, m1, y + h, act))
        v = get(context, k)
        words.append(((a + x + W) / 2, ty, f"{v:g}{item[6]}", TEXT, True))
        Z.append((a + u(18), y, x + W - u(18), y + h, ("slide", item)))
    elif kind == "pick":
        now = next((n for n, _w in BRUSHES if brush(context) and brush(context).name.split(".")[0] == n), "") if k == "brush" else get(context, k)
        p.rect(x, y, x + W, y + h, rgb(PANEL3), u(4))
        a = x
        for v, n in item[2]:
            w, act = width(n, u(10)) + u(14), ("pick", k, v)
            if v == now:
                p.rect(a, y, a + w, y + h, rgb(ACCENT), u(4))
            words.append((a + w / 2, ty, n, TEXT if v == now or hot == act else DIM, True))
            Z.append((a, y, a + w, y + h, act))
            a += w
    elif kind == "tint":
        on = context.scene.ak_flot.tint == k
        p.dot(x + u(9), mid, u(8), rgb(TEXT) if on else rgb(PANEL3))
        p.dot(x + u(9), mid, u(6), rgb(strokes2d.TINTS[k]))
        Z.append((x, y, x + W, y + h, ("pick", "f.tint", k)))
    else:
        act = ("flag", k) if kind == "bool" else ("do", k)
        on = kind == "bool" and get(context, k)
        p.rect(x, y, x + W, y + h, rgb(PANEL3), u(4))
        if kind == "bool":
            p.rect(x + u(6), mid - u(5), x + u(16), mid + u(5), rgb(ACCENT if on else PANEL2), u(3))
            if on:
                p.line([(x + u(8.5), mid), (x + u(10.5), mid - u(2.5)), (x + u(14), mid + u(2.5))], rgb(TEXT), u(1.4))
        words.append((x + (u(21) if kind == "bool" else u(7)), ty, item[2], TEXT if on or hot == act else DIM))
        Z.append((x, y, x + W, y + h, act))
    return x + W


def draw_bar(context, u):
    p, words, Z = Pen(), [], []
    x0, y0, x1, y1 = rulers.inner(context)
    m = u(6) + (u(rulers.W) if context.scene.ak_rulers else 0)
    x0, y0, x1, y1 = x0 + m, y0 + u(6), x1 - u(6), y1 - m
    L = () if bar["fold"] else tiles(context)
    n, h, c = len(L), u(32), u(28)
    W = u(16) + (n * c + u(9) + len(ALWAYS) * c if L else 0) + u(18) + u(4)
    if x1 - x0 < W or y1 - y0 < h:                      # vue trop petite
        return
    X, Y = x0 + bar["x"] * (x1 - x0 - W), y1 - h - bar["y"] * (y1 - y0 - h)
    X, Y = round(X), round(Y)
    line = rgb("3C3A42")
    p.rect(X, Y, X + W, Y + h, rgb(PANEL)[:3] + (.97,), u(7), line, 1)
    Z.append((X, Y, X + W, Y + h, ("none",)))
    grab = rgb(TEXT if over["hot"] == ("grip",) or over["drag"] == "grip" else FAINT)
    for i in (0, 1):
        for j in (-1, 0, 1):
            p.dot(X + u(7 + 4 * i), Y + h / 2 + u(5) * j, u(1.1), grab)
    Z.append((X, Y, X + u(16), Y + h, ("grip",)))
    x = X + u(16)
    for k in (*L, None, *ALWAYS) if L else ():
        if k is None:
            p.rect(x + u(4), Y + u(7), x + u(5), Y + h - u(7), line)
            x += u(9)
            continue
        on, hot = lit(context, k), over["hot"] == ("tile", k)
        if on or hot or over["pin"] == k:
            p.rect(x + u(1), Y + u(3), x + c - u(1), Y + h - u(3), rgb(ACCENT if on else PANEL3), u(5))
        glyph(p, k, x + c / 2, Y + h / 2, u(16) / 24, rgb(TEXT if on or hot else "B9B8BA"))
        Z.append((x, Y, x + c, Y + h, ("tile", k)))
        x += c
    act = ("fold",)
    glyph(p, "open" if bar["fold"] else "fold", x + u(9), Y + h / 2, u(16) / 24, rgb(TEXT if over["hot"] == act else DIM))
    Z.append((x, Y, x + u(18), Y + h, act))
    k = over["open"] or over["pin"]
    if k in (*L, *ALWAYS) and L:
        R = rows(context, k)
        rh, gap, pad = u(20), u(8), u(8)
        title = width(NAMES[k], u(10)) + u(12)
        w = max([title + sum(measure(i, u) for i in r) + gap * (len(r) - 1) for r in R] or [title - u(12)]) + 2 * pad
        H = max(1, len(R)) * (rh + u(5)) + u(7)
        low = Y - H - u(3) >= y0 - u(4)
        a, b = max(x0, min(X, x1 - w)), Y - H - u(3) if low else Y + h + u(3)
        p.rect(a, b, a + w, b + H, rgb(PANEL2)[:3] + (.97,), u(7), line, 1)
        Z.insert(0, (a, min(b, Y), a + w, max(b + H, Y + h), ("none",)))
        words.append((a + pad, b + H - u(6) - rh / 2 - u(3.5), NAMES[k], ACCENT_HI))
        for i, r in enumerate(R):
            x, y = a + pad + title, b + H - u(6) - rh - i * (rh + u(5))
            for item in r:
                x = widget(context, p, words, Z, item, x, y, rh, u) + gap
    p.flush()
    for q in words:
        text(q[0], q[1], q[2], u(10), flat(q[3]), center=len(q) > 4)
    _zones[context.region.as_pointer()] = Z


# ---------------------------------------------------------------- les guides dans la vue
def place(context):
    """(pixels de la compo → écran, échelle)"""
    f, s = frame(context), context.scene
    if not f:
        return None, 1
    t, k = canvas.of(context, f=f), (f[2] - f[0]) / s.render.resolution_x
    return (lambda q: t.screen(f[0] + q[0] * k, f[3] - q[1] * k)), k


def spots(context, at, u):
    """[(nom, x, y, couleur, dans la vue)] : une fuite hors de la vue garde sa poignée au bord"""
    x0, y0, x1, y1 = rulers.inner(context)
    m, out = u(14), []
    for n, q, col in guides2d.handles(context.scene.ak_flot, tiles(context)):
        x, y = at(q)
        a, b = max(x0 + m, min(x1 - m, x)), max(y0 + m, min(y1 - m, y))
        if (a, b) == (x, y) or n[0] == "v":
            out.append((n, a, b, col, (a, b) == (x, y)))
    return out


def _draw():
    c = bpy.context
    if viewer._busy:                                    # la vue recalculée pour un filtre ou une couche : la barre n'en fait pas partie
        return
    if not hasattr(c.scene, "ak_flot") or not visible(c):
        if _zones:
            _zones.clear()
        return
    u, f = (lambda v: v * T().ui_scale()), c.scene.ak_flot
    at, k = place(c)
    if at is None:
        return
    p = Pen()
    guides2d.draw(p, f, at, (0, 0, c.region.width, c.region.height), u, rgb, tiles(c))
    o, st = c.object, strokes2d.live
    if f.marks and anim2d.drawn(o):
        for lay in o.data.layers:
            dr = None if lay.hide else bucket.shown(lay, c.scene.frame_current)
            go = strokes2d.plane(o, c.scene)[0]
            for i, tint in strokes2d.shades(dr):
                p.line([at(q) for q in go(strokes2d.flat(dr, i))], rgb(strokes2d.TINTS[tint])[:3] + (.9,), u(1.6))
    now = strokes2d.current(c) if st["on"] and f.sym else None
    if now:                                             # les copies du trait en cours, avant même qu'il soit fini
        P, w, closed = now
        x = guides2d.cut(f, P)
        P = np.r_[P[:x[0] - 1], x[1][None]] if x else P
        col = rgb(strokes2d.TINTS[f.tint]) if f.shadow and strokes2d.tool(c) == "BRUSH" else (*brush(c).color, 1)
        P = P[::max(1, len(P) * len(guides2d.copies(f)) // 400)]
        for m, t in guides2d.copies(f):
            p.line([at(q) for q in P @ m.T + t], col, max(1, w * k), closed)
    for n, x, y, col, there in spots(c, at, u):
        hot, big = over["hot"] == ("handle", n), n[0] == "v"
        r = u(8 if big else 5)
        if big:
            solid = f.lock
            p.dot(x, y, r, rgb(col) if solid else rgb(col)[:3] + (.25 if hot else .02,), rgb(col)[:3] + (1 if there else .5,), u(1.6))
            if not solid:
                p.dot(x, y, u(2), rgb(col))
        else:
            p.dot(x, y, r, rgb(col), rgb("FFFFFF") if hot else rgb(PANEL2), u(1.4))
    p.flush()
    draw_bar(c, u)


def _cross(_a, pos):
    """La croix de perspective au bout du pinceau : une branche vers chaque fuite. Dessinée avec le curseur, la vue n'est pas recalculée"""
    c = bpy.context
    f = c.scene.ak_flot
    if not visible(c) or not f.persp or c.region is None or strokes2d.tool(c) not in {"BRUSH", "G_LINE"} or over["hot"]:
        return
    g = frame(c)
    if not g:
        return
    u, r = (lambda v: v * T().ui_scale()), c.region
    k, t = (g[2] - g[0]) / c.scene.render.resolution_x, canvas.of(c, f=g)
    x, y = t.flat(pos[0] - r.x, pos[1] - r.y)
    a = np.array(((x - g[0]) / k, (g[3] - y) / k))
    p, L = Pen(), 46 / k
    at = lambda q: (lambda e: (e[0] + r.x, e[1] + r.y))(t.screen(g[0] + q[0] * k, g[3] - q[1] * k))
    for i, d in enumerate(guides2d.axes(f, a)):
        col = flat(guides2d.RING if i < int(f.pmode) else guides2d.PERSP, .85)
        for e in (d, -d):
            guides2d.dash(p, at(a + e * L * .18), at(a + e * L * T().ui_scale()), col, u(1.1), u(5), u(3))
    p.flush()


def arm(on):
    """La croix ne coûte un redessin à chaque mouvement que si la perspective est allumée"""
    global _cursor
    wm = bpy.types.WindowManager
    if on and _cursor is None:
        _cursor = wm.draw_cursor_add(_cross, (0,), "VIEW_3D", "WINDOW")
    elif not on and _cursor is not None:
        wm.draw_cursor_remove(_cursor)
        _cursor = None


# ---------------------------------------------------------------- à la souris
def hit(context, x, y):
    if not visible(context):
        return None
    for a, b, c, d, act in reversed(_zones.get(context.region.as_pointer(), ())):
        if a <= x <= c and b <= y <= d:
            return act
    u, f = (lambda v: v * T().ui_scale()), context.scene.ak_flot
    if f.persp or f.sym or f.curve:
        at, _k = place(context)
        for n, a, b, _c, _in in reversed(spots(context, at, u)) if at else ():
            if math.hypot(a - x, b - y) < u(10) and not (f.lock and (n[0] == "v" or n == "horizon")):
                return "handle", n
    return None


class AK_GT_flybar(bpy.types.Gizmo):
    """Zone sensible, sans dessin. Blender l'interroge à chaque mouvement : c'est aussi elle qui suit le survol"""
    bl_idname = "AK_GT_flybar"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        h = hit(context, *location)
        arm(context.scene.ak_flot.persp and visible(context))
        k = h[1] if h and h[0] == "tile" else over["open"] if h and h[0] not in {"handle", "grip", "fold"} else ""
        if h != over["hot"] or k != over["open"]:
            over.update(hot=h, open=k)
            context.region.tag_redraw()
        return 0 if h else -1


class AK_GGT_flybar(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_flybar"
    bl_label = "Barre flottante"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return visible(context)

    @classmethod
    def setup_keymap(cls, keyconfig):
        km = keyconfig.keymaps.new(name="Nemo Kit : barre flottante", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        return km

    def setup(self, context):
        self.gizmos.new("AK_GT_flybar").target_set_operator("nemo_kit.flybar")


def toggle(context, k):
    """Un clic sur un bouton → vrai si le document a changé"""
    s = context.scene
    f = s.ak_flot
    if k in NATIVE:
        on = native(context) == NATIVE[k]
        if k == "trim":
            bpy.ops.nemo_kit.tool(tool="ERASER") if on else bpy.ops.wm.tool_set_by_id(name=NATIVE[k])
        else:
            bpy.ops.wm.tool_set_by_id(name="builtin.select" if on else NATIVE[k])
        return False
    if k == "mirror":
        if vue_tournee.READY:
            bpy.ops.nemo_kit.canvas_view(do="FLIP")
        return False
    if k in ("brush", "pot"):                           # rien à allumer : le clic garde les réglages ouverts
        over["pin"] = "" if over["pin"] == k else k
        return False
    if k == "grid":
        s.ak_grid = not s.ak_grid
    elif k == "look":
        f.look = "GRAY" if f.look == "NONE" else "NONE"
    else:
        if not f.done:
            guides2d.reset(f, s)
        setattr(f, k, not getattr(f, k))
    return True


class AK_OT_flybar(bpy.types.Operator):
    "Barre flottante du dessin"
    bl_idname = "nemo_kit.flybar"
    bl_label = "Barre flottante"
    bl_options = {"UNDO", "INTERNAL"}

    def invoke(self, context, event):
        h = hit(context, event.mouse_region_x, event.mouse_region_y)
        if not h:
            return {"PASS_THROUGH"}
        context.region.tag_redraw()
        self.h, self.x, self.y, self.timer = h, event.mouse_region_x, event.mouse_region_y, None
        kind, s = h[0], context.scene
        if kind == "none":
            return {"CANCELLED"}
        if kind == "fold":
            bar["fold"] = not bar["fold"]
            keep()
            return {"CANCELLED"}
        if kind == "tile" and h[1] != "flip":
            return self.end(context, toggle(context, h[1]))
        if kind == "pick":
            if h[1] == "brush":
                from .tools import set_brush
                set_brush("gp_draw", h[2])
                return {"CANCELLED"}
            put(context, h[1], h[2])
            return self.end(context, True)
        if kind == "flag":
            put(context, h[1], not get(context, h[1]))
            return self.end(context, h[1][0] == "f")
        if kind == "do":
            return self.run(context, h[1])
        if kind == "add":
            _s, k, _w, lo, hi, step, _e = h[1]
            v = get(context, k)
            v = (math.floor(v / step + 1e-6) + 1) * step if h[2] > 0 else (math.ceil(v / step - 1e-6) - 1) * step
            put(context, k, max(lo, min(hi, v)))
            return self.end(context, "." in k)
        if kind == "slide":
            self.v = get(context, h[1][1])
            context.window.cursor_modal_set("SCROLL_X")
        elif kind == "handle":
            self.old = [(k, tuple(getattr(s.ak_flot, k))) for k in ("v1", "v2", "v3", "s0", "s1", "c0", "c1", "c2", "c3")]
        elif kind == "grip":
            z = next(q for q in _zones[context.region.as_pointer()] if q[4] == ("grip",))
            self.off = self.x - z[0], self.y - z[3]
        elif kind == "tile":
            return self.leaf(context)
        over["drag"] = kind
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def end(self, context, changed):
        if self.h[0] == "add" and self.h[1][1] in bar:
            keep()
        context.area.tag_redraw()
        return {"FINISHED"} if changed else {"CANCELLED"}

    def run(self, context, k):
        if k[:2] == "R_":
            guides2d.reset(context.scene.ak_flot, context.scene, k[2:])
        elif k == "CLEAR":
            return bpy.ops.nemo_kit.shades_clear()
        else:
            return bpy.ops.nemo_kit.bucket_do(do=k)
        return self.end(context, True)

    def leaf(self, context):
        """Feuilleter : les dessins voisins défilent tant qu'on appuie"""
        o, s = context.object, context.scene
        ks = list(anim2d.keys(o)) if anim2d.drawn(o) else []
        k = anim2d.holder(ks, s.frame_current)
        if k is None or len(ks) < 2:
            self.report({"INFO"}, "Il faut au moins deux dessins pour feuilleter")
            return {"CANCELLED"}
        i, n = ks.index(k), bar["reach"]
        near = ks[max(0, i - n):i + n + 1]
        self.loop, self.i, self.back, self.onion = near + near[-2:0:-1], near.index(k), s.frame_current, s.ak_onion
        s.ak_onion = False
        self.timer = context.window_manager.event_timer_add(1 / bar["speed"], window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        kind, s = self.h[0], context.scene
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS" or event.type == "WINDOW_DEACTIVATE"
        done = stop or event.type == "LEFTMOUSE" and event.value == "RELEASE"
        if self.timer:
            if event.type == "TIMER":
                self.i = (self.i + 1) % len(self.loop)
                s.frame_set(self.loop[self.i])
            if not done:
                return {"RUNNING_MODAL"}
            context.window_manager.event_timer_remove(self.timer)
            s.frame_set(self.back)
            s.ak_onion = self.onion
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE" or done and not stop:
            self.move(context, event)
        if not done:
            return {"RUNNING_MODAL"}
        over["drag"] = None
        context.area.tag_redraw()
        if kind == "slide":
            context.window.cursor_modal_restore()
            if stop:
                put(context, self.h[1][1], self.v)
            if self.h[1][1] in bar:
                keep()
            return {"FINISHED"} if "." in self.h[1][1] and not stop else {"CANCELLED"}
        if kind == "handle":
            for k, v in self.old if stop else ():
                setattr(s.ak_flot, k, v)
            return {"CANCELLED"} if stop else {"FINISHED"}
        keep()
        return {"CANCELLED"}

    def move(self, context, event):
        x, y, kind = event.mouse_region_x, event.mouse_region_y, self.h[0]
        if kind == "slide":
            _s, k, _w, lo, hi, step, _e = self.h[1]
            put(context, k, max(lo, min(hi, self.v + round((x - self.x) / (4 * T().ui_scale())) * step)))
        elif kind == "handle":
            f, g = context.scene.ak_flot, frame(context)
            for k, v in self.old:
                setattr(f, k, v)
            t = canvas.of(context, f=g)
            (a, b), (c, d) = t.flat(self.x, self.y), t.flat(x, y)
            z = (g[2] - g[0]) / context.scene.render.resolution_x
            guides2d.move(f, self.h[1], (c - a) / z, (b - d) / z)
        else:
            u = lambda v: v * T().ui_scale()
            z = next((q for q in _zones.get(context.region.as_pointer(), ()) if q[4] == ("none",) and abs(q[3] - q[1] - u(32)) < 2), None)
            if z:
                x0, y0, x1, y1 = rulers.inner(context)
                m = u(6) + (u(rulers.W) if context.scene.ak_rulers else 0)
                free = x1 - u(6) - x0 - m - (z[2] - z[0]), y1 - m - y0 - u(6) - (z[3] - z[1])
                bar["x"] = max(0, min(1, (x - self.off[0] - x0 - m) / max(1, free[0])))
                bar["y"] = max(0, min(1, (y1 - m - (y - self.off[1])) / max(1, free[1])))
        context.area.tag_redraw()


class AK_OT_flybar_do(bpy.types.Operator):
    "Affiche ou masque la barre flottante du dessin, ou allume un de ses guides"
    bl_idname = "nemo_kit.flybar_do"
    bl_label = "Barre flottante du dessin"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("SHOW", "Barre flottante du dessin", ""), ("PLACE", "Remettre la barre flottante à sa place", ""), ("persp", "Perspective", ""), ("sym", "Symétrie", ""), ("curve", "Règle courbe", ""),
                            ("predict", "Trait prédictif", ""), ("multi", "Dessiner sur plusieurs images", ""), ("shadow", "Pinceau d'ombre", "")])

    @classmethod
    def poll(cls, context):
        return in_comp(context.scene)

    def execute(self, context):
        if self.do in ("SHOW", "PLACE"):
            bar["show"] = self.do == "PLACE" or not bar["show"]
            if self.do == "PLACE":
                bar.update(x=.5, y=0.0, fold=False)
            keep()
            arm(False)
        else:
            toggle(context, self.do)
        a = viewer.window(context)[0]
        if a:
            a.tag_redraw()
        return {"FINISHED"}


def keep():
    try:
        fichiers.keep(FILE, bar)
    except OSError:                                     # dossier en lecture seule : le choix vaut jusqu'à la fermeture
        pass


def load():
    d = fichiers.store(FILE, None)[1]
    if isinstance(d, dict):
        bar.update({k: type(v)(d[k]) for k, v in bar.items() if isinstance(d.get(k), (int, float))})


def menu(self, context):
    if context.scene.ak_2d:
        self.layout.separator()
        self.layout.operator("nemo_kit.flybar_do", text="Barre flottante du dessin", icon="CHECKBOX_HLT" if bar["show"] else "CHECKBOX_DEHLT").do = "SHOW"


FIND = [("Barre flottante du dessin", "Floating panel, Labs, Nemo, masquer, afficher", "nemo_kit.flybar_do", {"do": "SHOW"}, 0), ("Remettre la barre flottante à sa place", "Reset floating panel", "nemo_kit.flybar_do", {"do": "PLACE"}, 0),
        *[(n, e, "nemo_kit.flybar_do", {"do": k}, 0) for k, n, e in (("persp", "Dessin : perspective", "Perspective guide, point de fuite, vanishing point"), ("sym", "Dessin : symétrie", "Symmetry, miroir, mandala"),
          ("curve", "Dessin : règle courbe", "French curve, pistolet, ellipse"), ("predict", "Dessin : trait prédictif", "Predictive stroke, forme nette"), ("multi", "Dessiner sur plusieurs images", "Multi-frame drawing"),
          ("shadow", "Dessin : pinceau d'ombre", "Shadow brush, séparation d'ombre"))]]
classes = (AK_OT_flybar, AK_OT_flybar_do, AK_GT_flybar, AK_GGT_flybar)


def register():
    global _handle
    load()
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.AK_MT_v_guides.append(menu)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    arm(False)
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    bpy.types.AK_MT_v_guides.remove(menu)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
