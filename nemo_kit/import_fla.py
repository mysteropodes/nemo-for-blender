"""Importer un .fla : chaque scène devient une compo, chaque symbole utilisé aussi, posé partout où il servait, avec sa position, son échelle et son heure.
Un calque d'une seule image donne des formes modifiables à la plume (build2d.py) ; un calque animé image par image, un calque de dessin avec ses poses (svg2d.py).
Les interpolations deviennent des clés ordinaires. Ici, seulement ce qui demande Blender : le fichier est lu par fla_lu.py, fla_formes.py, fla_images.py et fla_temps.py."""
import math
import os
import bpy
from mathutils import Matrix
from . import build2d, comp_layer, dossier, dossier_effets, fla_formes, fla_images, fla_lu, folder_time, paint, precomp, projet_lu, projet_range, svg2d
from .comp import PX, drop_scene, setup
from .comp_cadre import ensure_frame
from .comp_lien import HERE
from .comp_lu import COMP
from .empile import sync_stack
from .fla_lu import inside, matrix, num
from .fla_page import Cel, Moved, Page, Reader, short
from .fla_temps import clock, split, unwrap
from .layers import plane_mesh
from .reperes import T
from .shapes2d import Doc, Group, Shape, flatten, segments, shoelace, straight
from .temps_lecture import KEY, PATH, rate
from .tl_durees import quiet

WIDE = 16384                                            # pixels : le plus grand côté d'une compo


# ---------------------------------------------------------------- les clés
def curve(o, path, i, K):
    """K : [(image, valeur, genre, poignée gauche, poignée droite)]. Une valeur qui ne change pas n'a pas besoin de clés"""
    v = [q[1] for q in K]
    if i is None:
        o[path[2:-2]] = v[0]
    else:
        getattr(o, path)[i] = v[0]
    if max(v) - min(v) < 1e-6:
        return
    o.keyframe_insert(path, index=-1 if i is None else i, frame=K[0][0])
    fc = next(c for c in T().curves_for(o, path) if i is None or c.array_index == i)
    P = fc.keyframe_points
    P.add(len(K) - len(P))
    for p, (f, y, how, l, r) in zip(P, K):
        p.co = f, y
        p.interpolation = how
        p.handle_left_type = p.handle_right_type = "FREE"
        p.handle_left, p.handle_right = l, r
    fc.update()


def lane(track, get, name):
    """Les clés d'une valeur → ce que demande curve"""
    out, S = [], track.stops
    for n, s in enumerate(S):
        v, to = get(s.pose), S[n + 1] if n + 1 < len(S) else None
        if out and out[-1][2] == "CONSTANT" and to is None and abs(out[-1][1] - v) < 1e-9:
            continue
        left = out[-1][5] if out else None
        q = [s.at, v, "CONSTANT", left or (s.at - 1, v), (s.at + 1, v), None]
        if s.dense and to:
            q[2] = "LINEAR"
            out.append(q)
            out += [[s.at + j, get(p), "LINEAR", (s.at + j - 1, get(p)), (s.at + j + 1, get(p)), None] for j, p in enumerate(s.dense, 1)]
            continue
        if s.ease and to:
            P, w = s.ease.get(name) or s.ease["all"], get(to.pose)
            even = all(abs(x - y) < 1e-6 for x, y in P)
            q[2] = "LINEAR" if even else "BEZIER"
            q[4] = s.at + P[1][0] * s.n, v + (w - v) * P[1][1]
            q[5] = s.at + P[2][0] * s.n, v + (w - v) * P[2][1]
        out.append(q)
    thin = [q for n, q in enumerate(out) if not (n and q[2] == "CONSTANT" and out[n - 1][2] == "CONSTANT" and abs(out[n - 1][1] - q[1]) < 1e-9)]
    return [q[:5] for q in thin]


# ---------------------------------------------------------------- poser le tout
class Ink(svg2d.Sheet):
    """Les fonds d'un .fla ne se croisent jamais : pas besoin de le vérifier, sur des centaines de dessins cela compte"""

    def shape(self, s, alpha):
        if s.fill is None or s.blur or s.mode != "NORMAL":
            return super().shape(s, alpha)
        polys = [q for q in (svg2d.flatten((True, P), .2) for _z, P in s.subs) if len(q) > 2]
        self.put(polys, True, fill=True, alpha=alpha * s.fill_a, **self.paint(s.fill))
        if s.line is not None:
            super().shape(Shape(s.name, s.subs, None, s.line, s.width, cap=s.cap, dash=s.dash, line_a=s.line_a), alpha)


class Stage(build2d.Build):
    """Le chantier d'une compo. mid : le point du document qui tombe au centre"""

    def __init__(self, context, doc, R, comps, mid):
        super().__init__(context, doc)
        self.R, self.comps, self.mid, self.late = R, comps, mid, []

    def place(self, x, y):
        return (x - self.mid[0]) / PX, (self.mid[1] - y) / PX

    def one(self, item, coll):
        n = len(self.order)
        x = super().one(item, coll)
        if x is None:
            return x
        L = [dossier.ctl(x)] if isinstance(x, bpy.types.Collection) else [o for o in self.order[n:] if isinstance(o, bpy.types.Object)]
        if getattr(item, "span", None):
            for o in L:
                self.last(o, *item.span)
        if getattr(item, "veil", None) is not None:
            self.mattes += [(o, item.veil, "ALPHA") for o in L]
        if getattr(item, "guide", False):
            for o in [x] if isinstance(x, bpy.types.Collection) else L:
                o.ak_guide = True
        return x

    def last(self, o, a, b):
        """Le calque ne se voit que de l'image a à l'image b, non comprise"""
        s = self.scene
        if a > s.frame_start or b <= s.frame_end:
            T().give_span(o, s)
            T().set_span(o, a, min(b, s.frame_end + 1) - 1)

    def sort(self, s):
        """Un fond de .fla ne se croise jamais et ses trous tournent à l'envers : rien à vérifier"""
        if s.rule != "evenodd":
            return super().sort(s)
        full = [q for q in s.subs if len(q[1]) > 2 or len(q[1]) == 2 and not all(straight(a, b) for a, b in segments((True, q[1])))]
        return full, False, abs(sum(shoelace(flatten((True, q[1]))) for q in full))

    def item(self, item, coll):
        if isinstance(item, Cel):
            return self.cel(item, coll)
        if isinstance(item, Moved):
            return self.moved(item, coll)
        if isinstance(item, Group) and len(item.kids) == 1 and not item.keep and isinstance(item.kids[0], (Cel, Moved)):
            k = item.kids[0]
            k.opacity, k.hidden = k.opacity * item.opacity, k.hidden or item.hidden
            return self.one(k, coll)
        return super().item(item, coll)

    def cel(self, item, coll):
        """Un calque de dessin, une case par image clé"""
        s = self.scene
        name = build2d.clean(item.name, "Dessin")
        o = paint.sheet(name, s.frame_start)
        lay, last = o.data.layers[0], None
        frames = {s.frame_start: lay.frames[0]}
        for a, b, S, tween in item.cels:
            if last is not None and last < a and last not in frames:
                frames[last] = lay.frames.new(last)
            f = frames[a] = frames.get(a) or lay.frames.new(a)
            ink = Ink(self.context, self.doc, lambda x, y: (x, y))
            ink.spot = self.place
            for q in S:
                ink.walk(q)
            ink.write(f.drawing)
            if tween:
                self.late.append((o, a, b, tween))
            last = b
        if last <= s.frame_end and last not in frames:
            lay.frames.new(last)
        return self.add(o, coll, item)

    # -------- symboles, images et textes
    def moved(self, item, coll):
        t = item.track
        e, words = t.stops[0].node.item, None
        name = build2d.clean(item.name, "Calque")
        if t.tag == "DOMSymbolInstance":
            o, x = self.comp(t, name, coll)
        elif t.tag == "DOMBitmapInstance":
            o = x = self.bitmap(t, name, coll, item)
        else:
            words = fla_formes.text(e, self.notes)
            if words is None:
                return None
            spot = self.spot(e, words)
            words.name, words.m, words.opacity, words.hidden, words.mode = name, (1, 0, 0, 1, 0, 0), item.opacity, item.hidden, item.mode
            o = x = self.words(words, coll)
            was = None                                  # un texte tourne autour de sa ligne de base
            for q in t.stops:
                M = q.pose.matrix(t.pivot)
                p = split(M, spot, q.pose.alpha)
                p.turn = unwrap(p.turn, q.pose.turn if was is None else was)
                q.pose, was = p, p.turn
                if q.dense:
                    q.dense = [split(d.matrix(t.pivot), spot, d.alpha) for d in q.dense]
        if o is None:
            return None
        self.animate(o, t, item)
        if isinstance(x, bpy.types.Collection):
            if item.hidden:
                x.ak_hide = True
            if item.mode != "NORMAL":
                self.spread(x, item.mode)
            look = fla_lu.mode(e.get("blendMode"), self.notes)
        else:
            look = "NORMAL"
        if look != "NORMAL" and item.mode == "NORMAL":
            self.spread(x, look)
        self.filters(o, e)
        self.colors(t)
        if not isinstance(x, bpy.types.Collection):
            self.last(o, t.stops[0].at, t.end)
        return x

    @staticmethod
    def spot(e, words):
        """La ligne de base du texte, dans le repère du texte"""
        from .shapes2d import at, inverse
        back = inverse(matrix(e))
        return at(back, *words.m[4:]) if back else (0.0, 0.0)

    def comp(self, t, name, coll):
        s, mid = self.comps[t.name]
        if s is None:                                   # un symbole rangé dans lui-même
            return None, None
        c = self.folder(name, coll)
        k = precomp.make(self.scene, c, False)
        k[COMP], k[dossier_effets.BLOC], self.scene[HERE] = s, 1, 1
        self.order.append(c)
        kind = t.stops[0].node.item.get("symbolType", "movie clip")
        long = 1 if t.name in self.R.fixed else self.R.F.symbols[t.name][1].long
        a = t.stops[0].at
        folder_time.start(self.scene, k, a)
        K = clock(t, long, kind)
        if K and [q[:2] for q in K] not in ([(a, 0)], [(a, 0), (t.end - 1, t.end - 1 - a)]):
            self.read(k, K)
        T().set_span(k, a, min(t.end - 1, self.scene.frame_end))
        f = ensure_frame(self.scene, k, c)
        f.matrix_parent_inverse = self.lean(t) @ Matrix.Translation(((mid[0] - t.pivot[0]) / PX, (t.pivot[1] - mid[1]) / PX, 0))
        return k, c

    @staticmethod
    def lean(t):
        m = Matrix()
        m[0][1] = -t.stops[0].pose.lean
        return m

    def read(self, k, K):
        """L'image du symbole que montre chaque image : en boucle, une fois, ou arrêtée"""
        from .courbes import _drop
        _drop(k, PATH)
        fps = rate(self.scene, k)
        k[KEY] = K[0][1] / fps
        for f, x, hold in K[:1]:
            k.keyframe_insert(PATH, frame=f)
        for fc in T().curves_for(k, PATH):
            P = fc.keyframe_points
            P.add(len(K) - 1)
            for p, (f, x, hold) in zip(P, K):
                p.co, p.interpolation = (f, x / fps), "CONSTANT" if hold else "LINEAR"
            fc.extrapolation = "CONSTANT"
            fc.update()
        folder_time.wire(k, self.scene)

    def bitmap(self, t, name, coll, item):
        from .footage import image_material
        path, size = self.R.image(t.name)
        try:
            img = bpy.data.images.load(path, check_existing=True) if path else None
        except RuntimeError:
            img = None
        if img is None or not size or not size[0] or not size[1]:
            return None
        w, h = size
        m, _t = image_material(name, img)
        o = bpy.data.objects.new(name, plane_mesh(name, w / PX, h / PX))
        o.data.materials.append(m)
        o.data.transform(self.lean(t) @ Matrix.Translation(((w / 2 - t.pivot[0]) / PX, (t.pivot[1] - h / 2) / PX, 0)))
        return self.add(o, coll, item)

    def animate(self, o, t, item):
        o.ak_scale_free = any(abs(s.pose.sx - s.pose.sy) > 1e-4 for s in t.stops)
        o.lock_scale[2] = True
        for path, i, get, name in (("location", 0, lambda p: self.place(p.x, p.y)[0], "position"), ("location", 1, lambda p: self.place(p.x, p.y)[1], "position"),
                                   ("rotation_euler", 2, lambda p: -p.turn, "rotation"), ("scale", 0, lambda p: p.sx, "scale"), ("scale", 1, lambda p: p.sy, "scale"),
                                   ('["ak_opacite"]', None, lambda p: 100.0 * p.alpha * item.opacity, "color")):
            curve(o, path, i, lane(t, get, name))

    def filters(self, o, e):
        blur, drop = 0.0, None
        for q in inside(e, "filters"):
            if q.tag == "BlurFilter" and not blur:
                blur = max(num(q, "blurX", 5.0), num(q, "blurY", 5.0)) * math.sqrt(num(q, "quality", 1.0) / 12)      # une moyenne sur n pixels a l'effet d'un flou de n / √12
            elif q.tag == "DropShadowFilter" and drop is None and q.get("inner") != "true":
                a, d = math.radians(num(q, "angle", 45.0)), num(q, "distance", 5.0)
                drop = d * math.cos(a), d * math.sin(a), num(q, "blurX", 5.0) * math.sqrt(num(q, "quality", 1.0) / 12), fla_lu.rgb(q.get("color")), max(0.0, min(1.0, num(q, "strength", 1.0) * num(q, "alpha", 1.0)))
            else:
                self.notes["filtres sans équivalent (lueur, biseau, réglage de couleur…), laissés de côté"] += 1
        if drop:
            self.drop(o, 1, drop)
            o["ak_fx"] = "[[1, \"shadow\", true]]"
        if blur:
            q = Group()                                 # un groupe : l'effet est refait plus bas, une seule fois
            q.blur = blur
            self.soften(o, q)
        if (drop or blur) and not dossier.is_ctl(o):
            from . import fx
            fx.rebuild(o)

    def colors(self, t):
        for s in t.stops:
            for c in inside(s.node.item, "color"):
                if c.tag == "Color" and any(abs(num(c, k, d) - d) > .004 for k, d in (("tintMultiplier", 0), ("brightness", 0), ("redMultiplier", 1), ("greenMultiplier", 1), ("blueMultiplier", 1), ("redOffset", 0), ("greenOffset", 0), ("blueOffset", 0))):
                    self.notes["teintes et luminosités de symboles, laissées de côté"] += 1
                    return

    def run(self):
        s = self.scene
        with quiet():
            for k in reversed(self.doc.root.kids):
                self.one(k, s.collection)
        n = len(self.order)
        for i, o in enumerate(self.order):
            if isinstance(o, bpy.types.Collection):
                o["ak_rang"] = float(i - n)
            else:
                o.ak_ordre = i - n
        self.context.view_layer.update()
        precomp.settle(s)
        for o, veil, _how in self.mattes:
            x = self.known.get(id(veil))
            if x is not None and o is not None:
                q = o.ak_mattes.add()
                setattr(q, "coll" if isinstance(x, bpy.types.Collection) else "obj", x)
                q["mode"], q.exact = [m[0] for m in build2d.mattes_image.MODE].index("ALPHA"), True
                q.halos = True
                build2d.mattes.hide(x)
        if self.late:
            from . import tween
            for o, a, b, c in self.late:
                if any(f.frame_number == b and len(f.drawing.strokes) for f in o.data.layers[0].frames):
                    tween.apply([(o, a, b)], {"step": 1, "curve": c, "arc": 0.0})
        T().refresh_visibility(s)


# ---------------------------------------------------------------- le document
def comps(context, path, store):
    """Tout le fichier → (les compos de ses scènes, celles de ses symboles, remarques)"""
    R = Reader(path, store)
    F, made, scenes = R.F, {}, []

    def build(tl, name, w, h, mid, back):
        long, s = tl.long, bpy.data.scenes.new(name)
        setup(s, w, h, F.fps, long / F.fps, back, "2D")
        s.frame_end = s.frame_start + long - 1
        s.frame_set(s.frame_start)
        if hasattr(s, "ak_timeline"):
            s.ak_timeline = True
        root = Group(name, Page(R, tl, long).level(-1)[::-1], keep=1)
        with context.temp_override(scene=s, view_layer=s.view_layers[0], collection=s.collection):
            b = Stage(bpy.context, Doc(name, w, h, root, R.notes), R, made, mid)
            b.run()
        store.keep([n.image for o in b.made for q in o.material_slots if q.material and q.material.node_tree for n in q.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image])
        return s
    wm = context.window_manager
    U = R.used()
    wm.progress_begin(0, len(U) + len(F.scenes))
    folder_time.held[0] = True                          # les compos s'accordent une seule fois, à la fin
    try:
        for i, n in enumerate(U):
            wm.progress_update(i)
            b, tl = R.box(n), F.symbols[n][1]
            if b is None:
                continue
            w, h = (min(WIDE, max(4, 2 * math.ceil((b[j + 2] - b[j]) / 2 + 1))) for j in (0, 1))
            if max(w, h) == WIDE:
                R.notes["symboles plus grands qu'une compo, coupés sur les bords"] += 1
            mid = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            made[n] = None, mid
            made[n] = build(tl, short(n), w, h, mid, (1, 1, 1)), mid
        for i, tl in enumerate(F.scenes):
            wm.progress_update(len(U) + i)
            w, h = (max(4, min(WIDE, round(v))) for v in (F.w, F.h))
            scenes.append(build(tl, tl.name, w, h, (F.w / 2, F.h / 2), build2d.to_linear(F.back)))
    finally:
        folder_time.held[0] = False
        wm.progress_end()
    for s in scenes:
        with context.temp_override(scene=s, view_layer=s.view_layers[0], collection=s.collection):
            sync_stack(s)
            comp_layer.settle(s)
            build2d.mattes.settle(s)
            T().refresh_visibility(s)
    return scenes, [s for s, _mid in made.values() if s is not None], R.notes


def bring(context, path, show=True):
    """L'importation : la première scène s'ouvre (sauf si show est faux), tout est rangé dans un dossier du projet au nom du fichier → (compos des scènes, remarques)"""
    from .documents import store
    st = store(path)
    title = os.path.splitext(os.path.basename(path))[0]
    old = set(bpy.data.scenes)
    try:
        scenes, inner, notes = comps(context, path, st)
    except Exception:                                   # rien ne reste d'un fichier abîmé
        for s in set(bpy.data.scenes) - old:
            drop_scene(s)
        raise
    home = projet_range.new(title)
    for s in scenes:
        s[projet_lu.RANG] = home
    if inner:
        deep = projet_range.new("Symboles", home)
        for s in inner:
            s[projet_lu.RANG] = deep
    if context.window and show:
        context.window.scene = scenes[0]
    return scenes, notes
