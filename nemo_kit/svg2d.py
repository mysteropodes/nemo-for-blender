"""Un document vectoriel (SVG, .ai, PDF) posé dans un dessin d'Animation 2D : ses contours deviennent des traits, ses fonds des aplats.
Tout se retouche ensuite comme ce qu'on dessine à la main. Et « Coller » accepte un SVG copié dans Figma ou dans une page web."""
import hashlib
import math
import os
import bpy
import numpy as np
from . import build2d, traces2d
from .comp import PX
from .shapes2d import Grad, Group, Picture, Shape, Words, at, det, even, flatten, mul, ramp, shapes_of, shoelace, to_linear, winding

FINE = .12                                              # écart permis entre la courbe et ses points, en pixels
MOST = 200000                                           # points : au-delà, le dessin ne se retouche plus


def under(subs):
    """Des tracés de Blender → tracés du document, pour un texte"""
    out = []
    for s in subs:
        P = [[*p.co[:2], *p.handle_left[:2], *p.handle_right[:2]] for p in s.bezier_points] if s.type == "BEZIER" else [[*p.co[:2]] * 3 for p in s.points]
        if len(P) > 1:
            out.append((True, P))
    return out


def dashed(q, closed, dash, shift):
    """Une ligne brisée coupée en tirets"""
    P = [*q, q[0]] if closed else list(q)
    D = [max(v, 0.0) for v in dash] * (1 + len(dash) % 2)
    if sum(D) < .2 or sum(math.dist(a, b) for a, b in zip(P, P[1:])) / sum(D) * len(D) > 4000:
        return [q], closed
    i, left, k = 0, D[0], shift % sum(D)
    while k >= left:
        k -= left
        i = (i + 1) % len(D)
        left = D[i]
    left -= k
    out, cur = [], [P[0]] if i % 2 == 0 else None
    for a, b in zip(P, P[1:]):
        ln, done = math.dist(a, b), 0.0
        while ln - done > left:
            done += left
            p = (a[0] + (b[0] - a[0]) * done / ln, a[1] + (b[1] - a[1]) * done / ln)
            if cur is not None:
                out.append(cur + [p])
            i = (i + 1) % len(D)
            left, cur = D[i], [p] if i % 2 == 0 else None
        left -= ln - done
        if cur is not None and ln:
            cur.append(b)
    if cur and len(cur) > 1:
        out.append(cur)
    return out, False


def inside(cut, pts):
    """Quels points sont dans la découpe ?"""
    return winding(cut, pts) != 0


def common(polys, rule, cut):
    """Ce que la découpe garde d'une surface → tracés fermés, ou None si c'est trop long à calculer"""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    every = polys + cut
    if sum(map(len, every)) > 8000:
        return None
    pts = [p for q in polys for p in q]
    box = np.array([p for q in cut for p in q])
    lo, hi = box.min(0), box.max(0)
    if len(cut) == 1 and len(cut[0]) == 4 and abs(abs(shoelace(cut[0])) - np.prod(hi - lo)) < .01 and (np.array(pts) >= lo - .01).all() and (np.array(pts) <= hi + .01).all():
        return polys                                    # tout tient dans un cadre droit
    cx, cy = every[0][0]
    E, i = [], 0
    for q in every:
        E += [(i + k, i + (k + 1) % len(q)) for k in range(len(q))]
        i += len(q)
    V, _e, F, *_r = delaunay_2d_cdt([Vector((x - cx, y - cy)) for q in every for x, y in q], E, [], 0, 1e-5)
    if not F:
        return []
    V = [(v[0] + cx, v[1] + cy) for v in V]
    F = [f if shoelace([V[i] for i in f]) > 0 else f[::-1] for f in F]
    mid = [tuple(np.mean([V[i] for i in f], 0)) for f in F]
    w = winding(polys, mid)
    keep = (w != 0 if rule == "nonzero" else w % 2 != 0) & inside(cut, mid)
    return [[tuple(p[:2]) for p in P] for _z, P in traces2d.weld(V, [f for f, k in zip(F, keep) if k])]


def within(q, closed, cut):
    """Les morceaux d'une ligne qui sont dans la découpe"""
    P = [*q, q[0]] if closed else list(q)
    if inside(cut, P).all() and len(cut) == 1:
        mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(P, P[1:])]
        if inside(cut, mids).all():
            return [q], closed
    fine, step = [P[0]], max(1.0, sum(math.dist(a, b) for a, b in zip(P, P[1:])) / 4000)
    for a, b in zip(P, P[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        fine += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    out, cur = [], []
    for p, k in zip(fine, inside(cut, fine)):
        if k:
            cur.append(p)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    lean = lambda c: [p for i, p in enumerate(c) if i in (0, len(c) - 1) or abs((c[i - 1][0] - p[0]) * (c[i + 1][1] - p[1]) - (c[i - 1][1] - p[1]) * (c[i + 1][0] - p[0])) > 1e-6]
    return [lean(c) for c in out if len(c) > 1], False


class Sheet:
    """Rassemble les traits et les aplats, du fond vers le devant"""

    def __init__(self, context, doc, place, scale=1.0):
        self.context, self.doc, self.place, self.scale, self.cuts, self.rows, self.count, self.notes = context, doc, place, scale, [], [], 0, doc.notes

    def spot(self, x, y):
        return self.place((x - self.doc.w / 2) / PX, (self.doc.h / 2 - y) / PX)

    def put(self, polys, closed, **look):
        polys = [q for q in polys if len(q) > 1]
        self.count += sum(map(len, polys))
        if self.count > MOST:
            self.notes["formes en trop pour un seul dessin, laissées de côté"] += 1
        elif polys:
            self.rows.append(([[self.spot(*p) for p in q] for q in polys], closed, look))

    def paint(self, fill):
        """→ apparence d'un aplat : couleur, ou dégradé à deux couleurs"""
        if not isinstance(fill, Grad):
            return {"color": (*to_linear(fill), 1.0)}
        S = ramp(fill.stops)
        if len(fill.stops) > 2:
            self.notes["dégradés à plusieurs couleurs, ramenés à la première et à la dernière"] += 1
        a, b = S[0], S[-1]
        lo, hi = (a[0], b[0]) if not fill.radial else (0.0, b[0] or 1.0)
        ends = [at(fill.m, t, 0) for t in (lo, hi)]
        return {"color": (*to_linear(a[1]), a[2]), "end": (*to_linear(b[1]), b[2]), "axis": (self.spot(*ends[0]), self.spot(*ends[1])), "kind": 2.0 if fill.radial else 1.0}

    def shape(self, s, alpha):
        if s.blur:
            self.notes["flous, laissés de côté"] += 1
        if s.shadow:
            self.notes["ombres, laissées de côté"] += 1
        if s.mode != "NORMAL":
            self.notes["modes de fusion, laissés de côté"] += 1
        if s.fill is not None:
            full, cross, _area = even(s.subs, s.rule)
            if full and cross:
                cut = traces2d.triangles(full, s.rule)
                full = traces2d.weld(*cut) if cut else full
            polys = [flatten((True, P), FINE) for _z, P in full]
            polys = [q for q in polys if len(q) > 2 and abs(shoelace(q)) > 1e-3]
            for cut in self.cuts:
                got = common(polys, "evenodd", cut) if polys else polys
                if got is None:
                    self.notes["formes trop détaillées pour être découpées, laissées entières"] += 1
                polys = polys if got is None else got
            if alpha * s.fill_a < .99:
                self.notes["aplats transparents : ils laissent voir les calques du dessous, pas le dessin lui-même"] += 1
            self.put(polys, True, fill=True, alpha=alpha * s.fill_a, **self.paint(s.fill))
        if s.line is not None and s.width > 0:
            line = s.line
            if isinstance(line, Grad):
                self.notes["contours en dégradé, ramenés à une couleur unie"] += 1
                line = line.mean()
            for z, P in s.subs:
                Q = [flatten((z, P), FINE)]
                if s.dash and max(s.dash) > 0:
                    D = list(s.dash) * (1 + len(s.dash) % 2)
                    if s.cap:                           # nos bouts sont ronds : chaque tiret perd ce qu'ils ajoutent
                        k = min(s.width * (1 if s.cap == 1 else 0), max(0.0, min(D[::2]) - .1))
                        D = [v - k if n % 2 == 0 else v + k for n, v in enumerate(D)]
                        s.shift -= k / 2
                    Q, z = dashed(Q[0], z, D, s.shift)
                for cut in self.cuts:
                    T = [within(q, z, cut) for q in Q]
                    z = z and len(T) == 1 and T[0][1]
                    Q = [q for t, _z in T for q in t]
                self.put(Q, z, fill=False, alpha=alpha * s.line_a, color=(*to_linear(line), 1.0), width=s.width)

    def words(self, t, alpha):
        """Le texte devient ses contours : dans un dessin, il n'y a pas de texte à retaper"""
        b, c = build2d.Build(self.context, self.doc), bpy.data.collections.new("Texte")
        self.context.scene.collection.children.link(c)
        o = b.words(t, c)
        self.context.view_layer.update()
        cu = o.to_curve(self.context.evaluated_depsgraph_get())
        back = (PX, 0, 0, -PX, self.doc.w / 2, self.doc.h / 2)      # du calque au document
        w = o.matrix_basis
        m = mul(back, (w[0][0], w[1][0], w[0][1], w[1][1], w[0][3], w[1][3]))
        subs = [(z, [[*at(m, *p[:2]), *at(m, *p[2:4]), *at(m, *p[4:])] for p in P]) for z, P in under(cu.splines)]
        o.to_curve_clear()
        data, mats = o.data, [q.material for q in o.material_slots if q.material]
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(data)
        for q in mats:
            if not q.users:
                bpy.data.materials.remove(q)
        bpy.data.collections.remove(c)
        self.shape(Shape(t.name, subs, fill=t.fill, line=t.line, width=t.width * math.sqrt(abs(det(t.m))), rule="nonzero"), alpha)
        self.notes["textes, devenus des tracés"] += 1

    def blade(self, S):
        """Contour d'une découpe, tous ses morceaux tournés dans le même sens"""
        out = []
        for s in S:
            full, cross, _a = even(s.subs, s.rule)
            cut = traces2d.triangles(full, s.rule) if len(S) > 1 or cross or len(full) > 1 else None
            subs = traces2d.weld(*cut) if cut else full
            out += [flatten((True, P), FINE) for _z, P in subs]
        return [q for q in out if len(q) > 2]

    def walk(self, item, alpha=1.0):
        if item.hidden:
            return
        alpha *= item.opacity
        if isinstance(item, Group):
            had, veil = len(self.cuts), item.luma
            if item.clip is not None:
                self.cuts.append(self.blade(item.clip))
            if isinstance(veil, Group) and (item.alpha or all(isinstance(q, Shape) and isinstance(q.fill, tuple) and min(q.fill) > .9 for q in shapes_of(veil))):
                self.cuts.append(self.blade([q for q in shapes_of(veil) if isinstance(q, Shape) and q.fill is not None]))
            elif veil is not None or item.over is not None:
                self.notes["masques nuancés, laissés de côté : le contenu entier est dessiné"] += 1
            if all(self.cuts):                          # une découpe vide ne montre rien
                for k in item.kids:
                    self.walk(k, alpha)
            del self.cuts[had:]
        elif isinstance(item, Shape):
            self.shape(item, alpha)
        elif isinstance(item, Words):
            self.words(item, alpha)
        elif isinstance(item, Picture):
            self.notes["images, laissées de côté : un dessin n'en contient pas"] += 1

    def write(self, dr):
        """Pose le tout devant ce qui est déjà dessiné"""
        from .anim2d import FIELD
        from .bucket import COL2, D0, D1, SEED, number, put
        from .paint import FILL, LINE
        n, gid = len(dr.strokes), number(dr)
        flat = [(q, z, look, k) for k, (Q, z, look) in enumerate(self.rows) for q in Q]
        if not flat:
            return 0
        first = sum(len(s.points) for s in dr.strokes)
        sizes = [len(q) for q, *_ in flat]
        dr.add_strokes(sizes)

        def lay(name, kind, V, domain="CURVE"):
            """Une valeur par trait, ou par point, d'un seul coup : un dessin importé en a parfois des centaines de milliers"""
            a = dr.attributes.get(name) or dr.attributes.new(name, kind, domain)
            f, w, typ = FIELD[kind]
            every = np.empty(len(a.data) * w, typ)
            a.data.foreach_get(f, every)
            V = np.asarray(V, typ).reshape(len(flat), -1)
            every[(n if domain == "CURVE" else first) * w:] = (V if domain == "CURVE" else np.repeat(V, sizes, 0)).ravel()
            a.data.foreach_set(f, every)
        L = [look for _q, _z, look, _k in flat]
        F = np.array([q["fill"] for q in L])
        co = np.zeros((sum(sizes), 3), np.float32)
        co[:, :2] = [p for q, *_ in flat for p in q]
        A = dr.attributes["position"].data
        every = np.empty(len(A) * 3, np.float32)
        A.foreach_get("vector", every)
        every[first * 3:] = co.ravel()
        A.foreach_set("vector", every)
        dr.set_types(type="POLY", indices=list(range(n, n + len(flat))))
        lay("cyclic", "BOOLEAN", [z for _q, z, *_ in flat])
        lay("radius", "FLOAT", [.01 if q["fill"] else q["width"] / 2 / PX * self.scale for q in L], "POINT")
        lay("opacity", "FLOAT", [1.0 if q["fill"] else q["alpha"] for q in L], "POINT")
        lay("material_index", "INT", np.where(F, FILL, LINE))
        if not F.all():
            lay("vertex_color", "FLOAT_COLOR", [(0, 0, 0, 0) if q["fill"] else q["color"] for q in L], "POINT")
        if F.any():
            lay("hide_stroke", "BOOLEAN", F)
            lay("fill_id", "INT", [gid + k if q["fill"] else 0 for q, (*_r, k) in zip(L, flat)])
            lay("fill_opacity", "FLOAT", [1.0 if not q["fill"] else q["alpha"] * (q["color"][3] if "end" not in q else 1.0) for q in L])
            lay("fill_color", "FLOAT_COLOR", [q["color"] if q["fill"] else (0, 0, 0, 0) for q in L])
        for i, (q, _z, look, _k) in enumerate(flat, n):
            if "end" in look:
                (x0, y0), (x1, y1) = look["axis"]
                for name, v in ((SEED, (*q[0], 0.0)), (COL2, look["end"]), (D0, (x0, y0, look["kind"])), (D1, (x1, y1, 0.0))):
                    put(dr, name, (i,), v)
        dr.tag_positions_changed()
        return len(flat)


def here(context):
    """Le calque de dessin où poser le document, s'il y en a un de choisi"""
    from .anim2d import drawn
    o = context.object
    return o if o is not None and o.select_get() and drawn(o) and not o.hide_select else None


def draw(context, path, page=0, new=False):
    """→ (calque, nombre de tracés, remarques)"""
    from . import anim2d, documents, paint
    from .shapes2d import tidy
    doc = documents.read(path, documents.store(path), page)
    tidy(doc)
    o = None if new else here(context)
    if o is None:
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        o = paint.new_layer(context, build2d.clean(doc.name, "Dessin"))
        context.view_layer.update()
    m = o.matrix_world.inverted_safe()
    s = Sheet(context, doc, lambda x, y: tuple(m @ m.__class__.Translation((x, y, 0)).to_translation())[:2], math.sqrt(abs(m[0][0] * m[1][1] - m[0][1] * m[1][0])) or 1.0)
    s.walk(doc.root)
    f = context.scene.frame_current
    k = anim2d.holder(anim2d.keys(o), f)
    if k is None:
        anim2d.blank(o, f)
        k = f
    lay = o.data.layers.active or o.data.layers[0]
    fr = next((q for q in lay.frames if q.frame_number == k), None) or lay.frames.new(k)
    n = s.write(fr.drawing)
    anim2d.touch(o)
    o.data.update_tag()
    return o, n, doc.notes


# ---------------------------------------------------------------- coller un SVG copié ailleurs
_seen = {"mark": ""}


def _mark(text):
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest() if text else ""


def copied(context):
    """On vient de copier des calques ici : le SVG qui traînait dans le presse-papiers ne passe plus devant"""
    _seen["mark"] = _mark(context.window_manager.clipboard)


def fresh(text):
    """Ce texte est-il arrivé dans le presse-papiers après nos propres calques ?"""
    return _mark(text) != _seen["mark"]


def waiting(text):
    """Le presse-papiers contient-il un SVG, copié après nos propres calques ?"""
    head = text[:4000].lstrip().lower()
    return "<svg" in head and head[:1] == "<" and "</svg>" in text[-200:].lower() and fresh(text)


def paste(context, text, flat=False):
    """→ phrase à dire, ou None si ce n'était pas un SVG"""
    from . import documents
    if not waiting(text):
        return None
    p = os.path.join(bpy.app.tempdir, "SVG collé" + ".svg")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    if flat:
        _o, _n, said = draw(context, p)
    else:
        c, said = documents.comp(context, p)
        del c["ak_source"]                              # rien à relire plus tard : il n'y a pas de fichier
    return documents.notes(said) or "SVG collé"
