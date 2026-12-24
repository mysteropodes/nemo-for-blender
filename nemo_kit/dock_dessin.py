"""Ce qu'on voit pendant qu'on déplace un volet : la moitié ou le groupe visé en bleu translucide, le trait d'insertion, et une étiquette qui dit ce qui va se passer.
Le bleu passe par-dessus plusieurs éditeurs : chacun dessine sa part, le temps du geste seulement."""
import bpy
from . import dock_onglets, docking
from .gfx import Pen, text, width
from .style import rgb

vise = {}
_handles = []
OU = (("SpaceView3D", ("WINDOW", "HEADER", "TOOL_HEADER", "TOOLS", "UI")), ("SpaceDopeSheetEditor", ("WINDOW", "HEADER", "CHANNELS", "FOOTER", "UI")),
      ("SpaceNLA", ("WINDOW", "UI")), ("SpaceNodeEditor", ("WINDOW", "HEADER", "TOOLS", "UI")), ("SpaceTextEditor", ("WINDOW", "HEADER")), ("SpaceGraphEditor", ("WINDOW", "HEADER", "CHANNELS")))


def montre(on):
    """Le dessin n'existe que pendant le geste"""
    for t, h, k in _handles:
        t.draw_handler_remove(h, k)
    _handles.clear()
    vise.clear()
    for n, K in OU if on else ():
        t = getattr(bpy.types, n)
        for k in K:
            try:
                _handles.append((t, t.draw_handler_add(_draw, (), k, "POST_PIXEL"), k))
            except (TypeError, ValueError):
                pass                                    # cet éditeur n'a pas cette région
    redessine()


def redessine():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            for r in a.regions:
                r.tag_redraw()


def _dessous(a, r):
    """Une région posée par-dessus la vue, sans fond : le bleu de la vue s'y voit déjà"""
    if r.type == "WINDOW":
        return False
    m = next((q for q in a.regions if q.type == "WINDOW"), None)
    return m is not None and m.x <= r.x and r.x + r.width <= m.x + m.width and m.y <= r.y and r.y + r.height <= m.y + m.height


def _draw():
    c = bpy.context
    r, a = c.region, c.area
    if not vise or vise.get("fen") != c.window or r is None:
        return
    u, bleu, p = c.preferences.system.ui_scale, rgb("3D6BFF"), Pen()
    q, t = vise.get("boite"), vise.get("trait")
    if q and not _dessous(a, r):
        x0, y0, x1, y1 = (v - d for v, d in zip(q, (r.x, r.y, r.x, r.y)))
        if x1 > 0 and y1 > 0 and x0 < r.width and y0 < r.height:
            p.rect(x0 + u, y0 + u, x1 - u, y1 - u, bleu[:3] + (.32,), 6 * u, bleu, 2 * u)
    if t:
        x0, y0, x1, y1 = (v - d for v, d in zip(t, (r.x, r.y, r.x, r.y)))
        p.rect(x0, y0 - 1.5 * u, x1, y1 + 1.5 * u, bleu, 1.5 * u)
    x, y = vise["x"] - r.x, vise["y"] - r.y
    if 0 <= x < r.width and 0 <= y < r.height:
        _etiquette(p, r, x, y, u, bleu)
    else:
        p.flush()


def _poignee():
    """Au bord des en-têtes de la compo, de la timeline et de Kease : les mêmes points que sur les volets, pour dire que ça se prend"""
    c = bpy.context
    if not c.area or not dock_onglets.tete(c) or not docking._chez_nous():
        return
    u, p = c.preferences.system.ui_scale, Pen()
    for i in range(8):
        p.dot((2.5 + 3 * (i % 2)) * u, c.region.height / 2 + (1.5 - i // 2) * 3.5 * u, .8 * u, rgb("7C7C86"))
    p.flush()


def _etiquette(p, r, x, y, u, bleu):
    """Le nom de ce qu'on tient et ce qui va se passer, sur une ou deux lignes, sans sortir de la région"""
    L = [vise["nom"], *([vise["texte"]] if vise.get("texte") else [])]
    if width(" : ".join(L), 11 * u) + 40 * u < r.width:
        L = [" : ".join(L)]
    w, h = max(width(s, 11 * u) for s in L) + 16 * u, (6 + 15 * len(L)) * u
    x, y = max(4 * u, min(x + 14 * u, r.width - w - 4 * u)), min(max(4 * u, y - h - 8 * u), r.height - h - 4 * u)
    p.rect(x, y, x + w, y + h, rgb("26262C"), 5 * u, bleu, u)
    p.flush()
    for i, s in enumerate(L):
        text(x + 8 * u, y + h - (15 * i + 14) * u, s, 11 * u, rgb("FFFFFF"))


_fixes = []


def register():
    for n in ("SpaceView3D", "SpaceDopeSheetEditor", "SpaceNodeEditor") if not bpy.app.background else ():
        t = getattr(bpy.types, n)
        _fixes.append((t, t.draw_handler_add(_poignee, (), "HEADER", "POST_PIXEL")))


def unregister():
    montre(False)
    for t, h in _fixes:
        t.draw_handler_remove(h, "HEADER")
    _fixes.clear()
