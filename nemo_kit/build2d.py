"""D'un document vectoriel (shapes2d.py) à des calques : formes modifiables à la plume, dossiers, caches, images et textes."""
import json
import math
import os
import time
from collections import Counter
import bpy
from . import fx, fx_juste, fx_pile, fx_table, mattes, mattes_image, precomp, sysfonts
from .aplats import flat_material
from .comp import PX, drop_scene, setup
from .dossier_effets import BLOC
from .empile import sync_stack
from .layers import plane_mesh
from .net import Net
from .pixels import png, read_png
from .reperes import T
from .shapes2d import Doc, Grad, Group, Picture, Shape, Words, at, bounds, det, even, frame, inverse, moved, mul, ramp, shapes_of, shoelace, solid, tidy, to_linear
from .traces2d import filled, sure_fill, touching, triangles, weld, write

MOST = 2500                                             # calques : au-delà, la compo ne serait plus utilisable


def clean(name, default="Calque"):
    s = "".join(c if c.isprintable() else " " for c in str(name or "")).strip()
    return " ".join(s.split())[:60] or default


# ---------------------------------------------------------------- matière
def gradient(m, g, origin, w, h):
    """Dégradé du document, dans le repère du calque : il se déplace et se déforme avec lui"""
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    net = Net(nt, "AK_degrade", (b.location.x - 2200, b.location.y + 500))
    # calque (unités, Y vers le haut) → document → repère du dégradé
    to = inverse(g.m) or (1 / max(w, 1), 0, 0, 1 / max(h, 1), 0, 0)
    a, b_, c, d, e, f = mul(to, (PX, 0, 0, -PX, *origin))
    p = net("ShaderNodeTexCoord").outputs["Object"]
    u, v = (net.math("ADD", net.vec("DOT_PRODUCT", p, (x, y, 0)), z) for x, y, z in ((a, c, e), (b_, d, f)))
    if not g.radial:
        t = u
    else:
        fx_, fy = g.focal
        k = 1 - fx_ * fx_ - fy * fy
        if (fx_ or fy) and k > .001:                    # foyer décentré : on suit le rayon jusqu'au cercle
            qx, qy = net.math("SUBTRACT", u, fx_), net.math("SUBTRACT", v, fy)
            s = net.math("ADD", net.math("MULTIPLY", qx, fx_), net.math("MULTIPLY", qy, fy))
            q2 = net.math("ADD", net.math("MULTIPLY", qx, qx), net.math("MULTIPLY", qy, qy))
            t = net.math("DIVIDE", net.math("ADD", s, net.math("SQRT", net.math("ADD", net.math("MULTIPLY", s, s), net.math("MULTIPLY", q2, k)))), k)
        else:
            t = net.vec("LENGTH", net.xyz(u, v))
        if g.inner:
            t = net.math("DIVIDE", net.math("SUBTRACT", t, g.inner), 1 - g.inner)
    raw = t
    if g.spread == "reflect":
        t = net.math("PINGPONG", t, 1.0)
    elif g.spread == "repeat":
        t = net.math("FRACT", t)
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.name = r.label = "Dégradé"
    r.location = b.location.x - 500, b.location.y + 500
    S, E = ramp(g.stops), r.color_ramp.elements
    while len(E) > 1:
        E.remove(E[-1])
    E[0].position = S[0][0]
    for t_, _c, _a in S[1:]:
        E.new(t_)
    for q, (t_, col, al) in zip(E, S):
        q.color = (*to_linear(col), al)
    nt.links.new(t, r.inputs[0])
    nt.links.new(r.outputs[0], b.inputs["Emission Color"])
    al = r.outputs[1] if any(q[2] < .999 for q in S) else None
    for side, op in zip(g.clear, ("GREATER_THAN", "LESS_THAN")):       # un dégradé de PDF peut s'arrêter net à ses bouts
        if side:
            k = net.math(op, raw, 0.0 if op == "GREATER_THAN" else 1.0)
            al = k if al is None else net.math("MULTIPLY", al, k)
    if al is not None:
        nt.links.new(al, b.inputs["Alpha"])
    m.diffuse_color = (*to_linear(g.mean()), 1)


# ---------------------------------------------------------------- le chantier
class Build:
    def __init__(self, context, doc):
        self.context, self.scene, self.doc, self.notes = context, context.scene, doc, doc.notes
        self.order, self.mattes, self.made, self.posed, self.doubts, self.known = [], [], [], [], 0, {}

    def place(self, x, y):
        return (x - self.doc.w / 2) / PX, (self.doc.h / 2 - y) / PX

    def add(self, o, coll, item):
        o["ak_calque"] = True
        coll.objects.link(o)
        self.order.append(o)
        self.made.append(o)
        T().prepare_opacity(o)
        o["ak_opacite"] = 100.0 * min(1.0, max(0.0, item.opacity))
        if item.hidden:
            o.ak_visible = False
        m = o.active_material
        if item.mode != "NORMAL" and m:
            m.ak_mode = item.mode
        return o

    # -------- formes
    def sort(self, s):
        return even(s.subs, s.rule)

    def shape(self, s, coll):
        fill, line = s.fill, s.line if s.width > 0 else None
        if len(self.order) > MOST:
            self.notes["calques au-delà de la limite, laissés de côté"] += 1
            return None
        full, cross, area = self.sort(s) if fill is not None else ([], False, 0.0)
        if fill is not None and not full:
            fill = None
        if fill is None and line is None:
            return None
        welded = None
        if fill is not None and cross:
            cut = triangles(full, s.rule)
            if cut:
                welded, area = weld(*cut), sum(abs(shoelace([cut[0][i] for i in f])) for f in cut[1])
        full = [(True, P) for _c, P in full]            # un fond se ferme toujours, son contour non
        same = fill is None or welded is None and len(full) == len(s.subs) and (line is None or all(c for c, _P in s.subs))
        if fill is not None and line is not None and (not same or abs(s.fill_a - s.line_a) > .004):
            top = self.curve(s, clean(s.name, "Tracé") + " (contour)", s.subs, None, line, coll, s.line_a)      # au-dessus : créé d'abord
            self.curve(s, s.name, welded or full, fill, None, coll, s.fill_a, area)
            return top
        return self.curve(s, s.name, s.subs if fill is None else welded or full, fill, line, coll, s.fill_a if fill is not None else s.line_a, area)

    def curve(self, s, name, subs, fill, line, coll, alpha, area=0.0):
        x0, y0, x1, y1 = bounds(subs)
        ox, oy = (x0 + x1) / 2, (y0 + y1) / 2
        name = clean(name, "Tracé")
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions, cu.fill_mode = "2D", "BOTH"
        write(cu, subs, ox, oy)
        if isinstance(line, Grad):
            self.notes["contours en dégradé, ramenés à une couleur unie"] += 1
            line = line.mean()
        color = fill if isinstance(fill, tuple) else (.8, .8, .8)
        m = flat_material(name, to_linear(color))
        cu.materials.append(m)
        if isinstance(fill, Grad):
            gradient(m, fill, (ox, oy), x1 - x0, y1 - y0)
        o = bpy.data.objects.new(name, cu)
        o["ak_trace"] = 0.0
        o.location.x, o.location.y = self.place(ox, oy)
        q = type("q", (), {"opacity": s.opacity * alpha, "hidden": s.hidden, "mode": s.mode})
        self.add(o, coll, q)
        if area and len(subs) > 1 and line is None and abs(filled(o) - area) > .02 * area:
            n = sum(len(x[1]) for x in subs)
            if n < 3000 and self.doubts < 40:
                self.doubts += 1
                sure_fill(o, m)
            if not o.modifiers or abs(filled(o) - area) > .02 * area:
                o = self.solid(o, s, ox, oy)
        st = []
        if line is not None:
            st.append([1, "stroke", True])
            vals = {"couleur": (*to_linear(line), 1.0), "largeur": s.width, "fond": 100.0 if fill is not None else 0.0, "bout": float(s.cap), "joint": float(s.join)}
            if s.dash and max(s.dash) > 0:
                D = list(s.dash) * (1 + len(s.dash) % 2)
                if len(D) > 2:
                    self.notes["tirets à plusieurs longueurs, ramenés à la première"] += 1
                vals.update(tiret=max(D[0], .1), vide=max(D[1], .02), tdecal=s.shift)
                if s.cap != 1 and D[1] <= s.width * .2:
                    vals["bout"] = 1.0
            self.effect(o, 1, "stroke", vals)
        if s.blur:
            st.append([len(st) + 1, "blur", True])
            self.effect(o, len(st), "blur", {"rayon": s.blur * 2.1})
        if s.shadow and (line is None or fill is not None or s.fill is None):
            st.append([len(st) + 1, "shadow", True])
            self.drop(o, len(st), s.shadow)
        if st:
            o["ak_fx"] = json.dumps(st)
            fx.rebuild(o)
        return o

    def drop(self, o, i, shadow):
        x, y, r, rgb, al = shadow
        self.effect(o, i, "shadow", {"direction": math.degrees(math.atan2(x, -y)) % 360, "distance": math.hypot(x, y), "lissage": r * 2.1, "couleur": (*to_linear(rgb), 1.0), "opacite": 100.0 * al})

    def solid(self, old, s, ox, oy):
        """Forme que Blender ne sait pas remplir comme un tracé : une surface toute faite"""
        cut = triangles(s.subs, s.rule)
        if cut is None:
            self.notes["tracés trop complexes, mal remplis"] += 1
            return old
        me = bpy.data.meshes.new(old.name)
        me.from_pydata([((x - ox) / PX, (oy - y) / PX, 0) for x, y in cut[0]], [], [f[::-1] for f in cut[1]])
        me.materials.append(old.data.materials[0])
        o, coll, cu = bpy.data.objects.new(old.name, me), old.users_collection[0], old.data
        o.location = old.location
        self.order.remove(old)
        self.made.remove(old)
        q = type("q", (), {"opacity": old["ak_opacite"] / 100, "hidden": not old.ak_visible, "mode": s.mode})
        name = old.name
        bpy.data.objects.remove(old)
        bpy.data.curves.remove(cu)
        o.name = name
        self.notes["tracés trop complexes pour la plume, posés en surface"] += 1
        return self.add(o, coll, q)

    def effect(self, o, i, kind, vals):
        vals = {"qualite": 1.0, **vals} if kind in fx_table.FINE else vals
        fx_juste.marque(o, i, kind)
        for q in fx_table.FX[kind][3]:
            if q[2] != fx_table.L:
                fx.declare(o, i, q)
                if q[0] in vals:
                    o[fx_pile.prop(i, q[0])] = vals[q[0]]

    # -------- images et textes
    def picture(self, p, coll):
        if not p.path:
            self.notes["images introuvables ou illisibles"] += 1
            return None
        from .footage import image_material
        name = clean(p.name, "Image")
        try:
            img = bpy.data.images.load(p.path, check_existing=True)
            w, h = img.size
        except RuntimeError:
            w = h = 0
        if not w or not h:
            self.notes["images introuvables ou illisibles"] += 1
            return None
        m, _t = image_material(name, img)
        a, b, c, d, _e, _f = p.m
        sx, sy = math.hypot(a, b), math.hypot(c, d)
        cx, cy = at(p.m, .5, .5)
        o = bpy.data.objects.new(name, plane_mesh(name, w / PX, h / PX))
        o.data.materials.append(m)
        o.location.x, o.location.y = self.place(cx, cy)
        if sx < 1e-6 or sy < 1e-6 or abs(a * c + b * d) > 1e-3 * sx * sy:      # image penchée : la déformation passe dans ses points
            for v in o.data.vertices:
                x, y = v.co.x * PX / w, -v.co.y * PX / h
                v.co.x, v.co.y = (a * x + c * y) / PX, -(b * x + d * y) / PX
        else:
            k = -1 if det(p.m) < 0 else 1
            o.ak_scale_free = abs(sx / w - sy / h) > 1e-4 or k < 0
            o.scale = (sx / w, k * sy / h, 1)
            o.rotation_euler.z = -math.atan2(b, a)
        return self.soften(self.add(o, coll, p), p)

    def words(self, t, coll):
        name = clean(t.name or t.body.replace("\n", " "), "Texte")
        cu = bpy.data.curves.new(name, "FONT")
        cu.body = t.body
        got = sysfonts.find(t.family or "sans-serif", t.bold, t.italic)
        ratio = 1.2
        if got:
            try:
                cu.font = bpy.data.fonts.load(got[0], check_existing=True)
                ratio = got[1]
            except RuntimeError:
                got = None
        if t.family and (not got or not got[2]):
            self.notes[f"police absente : {t.family.split(',')[0].strip(chr(32) + chr(39) + chr(34))}"] += 1
        a, b, c, d, _e, _f = t.m
        k = math.hypot(a, b) or 1
        cu.align_x, cu.align_y = {"middle": "CENTER", "end": "RIGHT"}.get(t.anchor, "LEFT"), "TOP_BASELINE"
        cu.size = t.size * k * ratio / PX
        if t.track:
            cu.space_character = max(0.0, 1 + t.track / max(t.size * .5, 1e-3))
        fill = t.fill
        color = fill if isinstance(fill, tuple) else fill.mean() if fill else (.8, .8, .8)
        if isinstance(fill, Grad):
            self.notes["textes en dégradé, ramenés à une couleur unie"] += 1
        m = flat_material(name, to_linear(color))
        cu.materials.append(m)
        o = bpy.data.objects.new(name, cu)
        o.location.x, o.location.y = self.place(*at(t.m, 0, 0))
        o.rotation_euler.z = -math.atan2(b, a)
        ky = det(t.m) / k / k
        if abs(ky - 1) > 1e-3:
            o.ak_scale_free = True
            o.scale.y = ky
        if hasattr(t, "pose"):                          # un paragraphe règle lui-même son cadre et ses lignes
            o.location.x, o.location.y = self.place(*t.pose(o, got))
            self.posed.append((o, t))
        self.add(o, coll, t)
        if t.line is not None:
            line = t.line.mean() if isinstance(t.line, Grad) else t.line
            self.effect(o, 1, "stroke", {"couleur": (*to_linear(line), 1.0), "largeur": t.width, "fond": 100.0 if fill is not None else 0.0, "joint": 1.0, "bout": 1.0})
        if t.shadow:
            self.drop(o, 2, t.shadow)
        if t.line is not None or t.shadow:
            o["ak_fx"] = json.dumps([[1, "stroke", True]] * (t.line is not None) + [[2, "shadow", True]] * bool(t.shadow))
            fx.rebuild(o)
        return self.soften(o, t)

    def soften(self, o, item):
        """Le flou d'une image, d'un texte ou d'un groupe entier, après ses autres effets"""
        blur = getattr(item, "blur", 0)
        if blur:
            st = json.loads(o.get("ak_fx") or "[]")
            i = max((q[0] for q in st), default=0) + 1
            self.effect(o, i, "blur", {"rayon": blur * 2.1})
            o["ak_fx"] = json.dumps([*st, [i, "blur", True]])
            if not isinstance(item, Group):
                fx.rebuild(o)
        return o

    # -------- groupes
    def folder(self, name, up, opened=False):
        c = bpy.data.collections.new(clean(name, "Groupe"))
        c["ak_dossier"] = 1
        up.children.link(c)
        c.ak_ouvert = opened
        return c

    def one(self, item, coll):
        """→ ce qui représente l'élément : calque, dossier ou None"""
        x = self.known[id(item)] = self.item(item, coll)
        return x

    def item(self, item, coll):
        if isinstance(item, Shape):
            return self.shape(item, coll)
        if isinstance(item, Picture):
            return self.picture(item, coll)
        if isinstance(item, Words):
            return self.words(item, coll)
        cuts = []
        if item.clip is not None:
            cuts.append((self.cutter(item, coll), "ALPHA"))
        if item.luma is not None:
            cuts.append((self.veil(item, coll), "ALPHA" if item.alpha else "LUMA"))
        if item.over is not None:
            cuts.append((item.over, "ALPHA"))           # pas encore fabriqué : il est en dessous
        cuts = [q for q in cuts if q[0] is not None]
        if len(item.kids) == 1 and not item.keep and not isinstance(item.kids[0], Group) and item.mode == "NORMAL":        # un seul calque : pas besoin d'un dossier
            k = item.kids[0]
            k.opacity *= item.opacity
            k.hidden = k.hidden or item.hidden
            k.name = k.name or item.name
            n = len(self.order)
            self.one(k, coll)
            for o in self.order[n:]:
                self.mattes += [(o, x, how) for x, how in cuts]
            return self.order[-1] if len(self.order) > n else None
        c = self.folder(item.name, coll)
        self.inside(item, c)
        k = precomp.make(self.scene, c, False)
        k["ak_opacite"] = 100.0 * item.opacity
        if solid(item):
            k[BLOC] = 1
        if item.shadow:
            self.drop(k, 1, item.shadow)
            k["ak_fx"] = json.dumps([[1, "shadow", True]])
        self.soften(k, item)
        if item.hidden:
            c.ak_hide = True
        if item.mode != "NORMAL":
            self.spread(c, item.mode)
        self.mattes += [(k, x, how) for x, how in cuts]
        return c

    def spread(self, c, mode):
        """Un groupe se fond d'un bloc, comme une précomp"""
        c.ak_mode = mode

    def cutter(self, item, coll):
        name = clean(item.name, "Groupe") + " (cache)" if item.name else "Cache"
        S = [s for s in item.clip if s.subs]
        if not S:                                       # découpe vide : rien ne se voit
            item.hidden = True
            return None
        for s in S:
            s.name, s.fill, s.line, s.opacity, s.fill_a, s.hidden = name, (1.0, 1.0, 1.0), None, 1.0, 1.0, False
        if len(S) > mattes_image.MOST or len(S) > 1 and not touching(S):       # ensemble, elles ne font qu'une forme
            S = [Shape(name, [q for s in S for q in s.subs], (1.0, 1.0, 1.0), rule="nonzero" if touching(S) else S[0].rule)]
        if len(S) == 1:
            return self.shape(S[0], coll)
        c = self.folder(name, coll)
        for s in reversed(S):
            self.shape(s, c)
        precomp.make(self.scene, c, False)
        return c

    def veil(self, item, coll):
        """Masque : une image, ou des calques dont la luminance (ou la transparence) découpe"""
        g = item.luma
        name = clean(item.name, "Groupe") + " (masque)" if item.name else "Masque"
        if isinstance(g, Picture):
            g.name = name
            return self.picture(g, coll)
        if not g.kids:
            item.hidden = True
            return None
        c = self.folder(name, coll)
        self.inside(g, c)
        precomp.make(self.scene, c, False)
        return c

    def inside(self, g, coll):
        for k in reversed(g.kids):                      # le dernier dessiné est le calque du dessus
            self.one(k, coll)

    def run(self):
        s, root = self.scene, self.folder(self.doc.name, self.scene.collection, True)
        first = min((o.ak_ordre for o in s.objects if o), default=0)
        self.inside(self.doc.root, root)
        top = precomp.make(s, root, False)
        n = len(self.order)
        for i, o in enumerate(self.order):
            o.ak_ordre = first - n + i
        root["ak_rang"] = first - n - .5
        self.context.view_layer.update()
        if self.posed:
            self.posed[0][1].settle(self.context, self.posed)
        precomp.settle(s)
        for o, x, how in self.mattes:
            seen = isinstance(x, (Group, Shape, Picture, Words))
            if seen:
                x = self.known.get(id(x))
                if x is None:
                    continue
            q = o.ak_mattes.add()
            if isinstance(x, bpy.types.Collection):
                q.coll = x
            else:
                q.obj = x
            q["mode"], q.exact = [m[0] for m in mattes_image.MODE].index(how), True
            q.halos = True
            if not seen:
                mattes.hide(x)
        sync_stack(s)
        if self.mattes:
            mattes.settle(s)
        T().refresh_visibility(s)
        T().pick(self.context, [top])
        self.context.view_layer.objects.active = top
        return root


def sealed(g):
    """Rien ne dépasse du cadre calculé du groupe : le dessiner dans une image à sa taille ne coupe rien"""
    return g.over is None and not any(getattr(q, "blur", 0) or getattr(q, "shadow", None) or isinstance(q, Words) for q in (g, *g.kids, *shapes_of(g)))


def soft(context, doc, store, whole=False):
    """Les masques qu'une découpe ne sait pas suivre (dégradé, image, flou, opacités empilées) deviennent une image. whole : les groupes transparents aussi"""
    end = time.time() + 15                              # secondes accordées aux motifs

    def flat(g):
        """Le groupe, dessiné dans une image à sa taille"""
        b = g.clip and frame(Group("", g.clip)) or frame(g)
        x0, y0, x1, y1 = (math.floor(b[0]), math.floor(b[1]), math.ceil(b[2]), math.ceil(b[3])) if b else (0, 0, 0, 0)
        x0, y0, x1, y1 = max(x0, -doc.w), max(y0, -doc.h), min(x1, 2 * doc.w), min(y1, 2 * doc.h)
        if time.time() > end or x1 <= x0 or y1 <= y0:
            if not g.flat:
                return g
            doc.notes["motifs de trop, laissés de côté"] += 1
            return None
        p = store.file(g.name or "motif")
        q, w, h = moved(g, (1, 0, 0, 1, -x0, -y0)), x1 - x0, y1 - y0
        q.flat, q.opacity, q.mode, q.hidden, cut, q.clip = False, 1.0, "NORMAL", False, q.clip, None
        draw = lambda G, p: rasterize(context, Doc("Motif", w, h, G, Counter()), p, 2.0)
        draw(Group("Motif", [q], keep=1), p)
        if cut:                                         # deux dessins multipliés : bien plus rapide qu'un cache sur des milliers de formes
            for s in cut:
                s.fill, s.line, s.name = (1.0, 1.0, 1.0), None, "Forme"
            draw(Group("Découpe", cut, keep=1), p + ".tmp.png")
            a, m = read_png(p), read_png(p + ".tmp.png")
            a[..., 3] = a[..., 3] * m[..., 3]
            os.remove(p + ".tmp.png")
            png(p, (a * 255 + .5).astype("uint8"))
        return Picture(g.name or "Motif", (w, 0, 0, h, x0, y0), p, opacity=g.opacity, mode=g.mode, hidden=g.hidden)

    def walk(g):
        for k in g.kids:
            if isinstance(k, Group) and not k.flat:
                walk(k)
        g.kids = [k for k in (flat(k) if isinstance(k, Group) and (k.flat or whole and solid(k) and sealed(k)) else k for k in g.kids) if k is not None]
        q = g.luma
        if isinstance(q, Group):
            S = list(shapes_of(q))
            if len(S) > mattes_image.MOST or any(not isinstance(s, Shape) or isinstance(s.fill, Grad) or isinstance(s.line, Grad) or s.blur for s in S) or not g.alpha and len(S) > 1:
                p = store.file("masque")
                w, h = rasterize(context, Doc("Masque", doc.w, doc.h, q, doc.notes), p, 2.0)
                g.luma = Picture("Masque", (w, 0, 0, h, 0, 0), p)
    walk(doc.root)


def build(context, doc, store=None):
    tidy(doc)
    if store:
        soft(context, doc, store)
    b = Build(context, doc)
    root = b.run()
    if store:
        store.keep([n.image for o in b.made for s in o.material_slots if s.material for n in s.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image])
    return root


# ---------------------------------------------------------------- une seule image
def rasterize(context, doc, path, scale=2.0):
    """Dessine le document dans un PNG transparent, avec Blender lui-même, dans une compo provisoire → (largeur, hauteur)"""
    tidy(doc)
    w, h = max(1, math.ceil(doc.w - 1e-3)), max(1, math.ceil(doc.h - 1e-3))
    scale = min(scale, 8192 / max(w, h))
    keep = {k: set(getattr(bpy.data, k)) for k in ("objects", "meshes", "curves", "materials", "images", "collections", "worlds", "cameras", "node_groups")}
    s = bpy.data.scenes.new("Aplatir")
    try:
        setup(s, w, h, 25, 1, (0, 0, 0), "2D")
        r = s.render
        r.film_transparent, r.resolution_percentage, r.filepath = True, max(1, round(scale * 100)), path
        r.use_file_extension = r.use_compositing = r.use_sequencer = False
        r.dither_intensity = 0
        s.eevee.taa_render_samples = 16
        im = r.image_settings
        im.media_type, im.file_format, im.color_mode, im.color_depth = "IMAGE", "PNG", "RGBA", "8"
        with context.temp_override(scene=s, view_layer=s.view_layers[0]):
            Build(bpy.context, Doc(doc.name, w, h, doc.root, doc.notes)).run()
            s.frame_set(0)
            bpy.ops.render.render(write_still=True, scene=s.name)
    finally:
        drop_scene(s)
        for k in ("objects", "collections", "meshes", "curves", "cameras", "worlds", "materials", "images", "node_groups"):
            for x in [x for x in getattr(bpy.data, k) if x not in keep[k] and not (k == "node_groups" and x.name.startswith("Nemo Kit"))]:
                if k not in ("materials", "images", "node_groups") or not x.users:
                    getattr(bpy.data, k).remove(x)
    if not os.path.exists(path):
        raise RuntimeError("Le dessin de l'image a échoué")
    return w, h
