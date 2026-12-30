"""Couper un calque en ses formes, ses lettres ou ses lignes"""
import bpy
from mathutils import Vector
from . import lettres, lettres_pieces


# ---------------------------------------------------------------- lire un texte lettre par lettre
def _glyphs(context, data):
    """{rang de la lettre: [tracé Bézier, …]} : chaque lettre reçoit un numéro de matière, que ses contours gardent"""
    d = lettres.strip(data.copy())
    x = bpy.data.objects.new("AK essai", d)
    context.scene.collection.objects.link(x)
    try:
        for i, f in enumerate(d.body_format):
            f.material_index = i
        context.view_layer.update()
        cu = x.to_curve(context.evaluated_depsgraph_get())
        out = {}
        for sp in cu.splines:
            if sp.type == "BEZIER":
                out.setdefault(sp.material_index, []).append({"closed": sp.use_cyclic_u, "pts": [[p.co.copy(), p.handle_left.copy(), p.handle_right.copy(), False] for p in sp.bezier_points]})
        x.to_curve_clear()
        return out
    finally:
        bpy.data.objects.remove(x)
        bpy.data.curves.remove(d)


def _bare(data, body, fmt=None):
    """Le même texte, réduit à ces lettres, écrit à partir de zéro vers la droite"""
    d = lettres.strip(data.copy())
    d.body = body
    for i, f in enumerate(d.body_format):
        for k in ("use_bold", "use_italic", "use_underline", "use_small_caps", "kerning"):
            if fmt and i < len(fmt):
                setattr(f, k, fmt[i][k])
    d.align_x, d.align_y, d.offset_x, d.offset_y = "LEFT", "TOP_BASELINE", 0, 0
    while len(d.text_boxes) > 1:
        d.text_boxes.remove(d.text_boxes[-1])
    b = d.text_boxes[0]
    b.x = b.y = b.width = b.height = 0
    return d


def _low(G):
    return min(p[0].x for q in G for p in q["pts"]), min(p[0].y for q in G for p in q["pts"])


def _restyle(context, o, G, at, fmt):
    """Un texte à plusieurs styles : les contours et la place de chaque lettre sont ceux de son style"""
    real, seen, M = lettres_pieces.corners(context, o), {}, lettres.marks(o)
    L = lettres.styles(o)
    for i in list(G):
        key = o.data.body[i], M[i], tuple(fmt[i].values())
        if key not in seen:
            d = _bare(o.data, o.data.body[i], [fmt[i]])
            lettres_pieces.as_drawn(context, o, d, i)
            seen[key] = _glyphs(context, d)[0]
            bpy.data.curves.remove(d)
        S = seen[key]
        a = _low(S)
        if i in real:
            v = Vector((real[i].x - a[0], real[i].y - a[1], 0))
            at[i] = Vector((v.x, v.y - (L[M[i] - 1][3][0] / 100 * o.data.size if M[i] else 0), 0))      # sa ligne de base, même si elle monte
            G[i] = [{"closed": q["closed"], "pts": [[p[0] + v, p[1] + v, p[2] + v, p[3]] for p in q["pts"]]} for q in S]


def cut(context, o, by):
    """Les morceaux d'un texte : [(texte, mise en forme, décalage de sa ligne de base, contours)]"""
    data, body = o.data, o.data.body
    G = _glyphs(context, data)
    fmt = [{k: getattr(f, k) for k in ("use_bold", "use_italic", "use_underline", "use_small_caps", "kerning")} for f in data.body_format]
    seen, at = {}, {}
    for i, S in G.items():                              # l'endroit d'où chaque lettre est écrite
        key = body[i], tuple(fmt[i].values())
        if key not in seen:
            d = _bare(data, body[i], [fmt[i]])
            seen[key] = _low(_glyphs(context, d)[0])
            bpy.data.curves.remove(d)
        a = _low(S)
        at[i] = Vector((a[0] - seen[key][0], a[1] - seen[key][1], 0))
    if lettres.on(o):
        _restyle(context, o, G, at, fmt)
    for i, f in enumerate(fmt):
        f["rang"] = i
    runs, run, tall = [], [], max(data.size * .1, 1e-4)
    for i, ch in enumerate(body):
        down = run and i in at and abs(at[i].y - next(at[k].y for k in run if k in at)) > tall
        if by == "LETTER" or ch in "\n\r" or by == "WORD" and ch.isspace() or down:
            if run:
                runs.append(run)
            run = []
        if i in at or run and ch not in "\n\r" and by == "LINE":
            run.append(i)
    runs += [run] if run else []
    out = []
    for r in runs:
        while r and r[-1] not in at:
            r.pop()
        if r:
            out.append(("".join(body[i] for i in r), [fmt[i] for i in r], at[r[0]], [s for i in r for s in G.get(i, [])]))
    return out
