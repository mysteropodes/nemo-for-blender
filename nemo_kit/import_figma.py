"""Un cadre de Figma → un document de calques (shapes2d.py). Les formes restent des tracés, les textes se retapent, les images sont posées et découpées comme là-bas."""
import math
from dataclasses import dataclass
from . import figma_lu as F, modes
from .figma_texte import paragraph
from .pixels import read_png
from .shapes2d import IDENT, Doc, Grad, Group, Picture, Shape, is_rect, mul
from .shapes_motif import repeat

MOST = 20000                                            # éléments lus : au-delà, ce n'est plus une image
WHITE = (1.0, 1.0, 1.0)
OTHERS = {"INNER_SHADOW": "ombres intérieures, laissées de côté", "BACKGROUND_BLUR": "flous d'arrière-plan, laissés de côté"}


@dataclass
class Sheet(Group):
    blur: float = 0.0


@dataclass
class Photo(Picture):
    blur: float = 0.0


class Reader:
    def __init__(self, doc, store, images):
        self.doc, self.notes, self.store, self.images, self.kept, self.count = doc, doc.notes, store, images, {}, 0
        self.means = {}
        self.under = []                                 # ce qui est déjà peint, du fond vers le devant : (cadre, couleur)

    # -------- couleurs et images
    def mode(self, n):
        m, said = modes.pick(F.mode(n))
        if said:
            self.notes[said] += 1
        return m

    def file(self, ref):
        """L'image rangée une seule fois → (chemin, taille)"""
        if ref not in self.kept:
            got = self.images.get(ref)
            if isinstance(got, str):
                try:
                    with open(got, "rb") as f:
                        got = f.read()
                except OSError:
                    got = None
            self.kept[ref] = self.store.bytes(got, f"image {len(self.kept) + 1}") if got else ("", None)
        return self.kept[ref]

    def photo(self, n, p, m, subs, rule):
        """Une image, un cône ou un losange, découpé par la forme"""
        name, al, unit = n.get("name", ""), p.get("opacity", 1.0), None
        if p["type"] != "IMAGE":
            a, (w, h) = F.painted(p, n), F.size(n)
            if a is None:
                return None
            path, s, unit, tile = *self.store.array(a, name), (w, 0, 0, h, 0, 0), None
        else:
            path, s = self.file(p.get("imageRef"))
            if any((p.get("filters") or {}).values()):
                self.notes["réglages d'image (exposition, contraste…), laissés de côté"] += 1
            if not path:
                self.notes["images introuvables, remplacées par un gris"] += 1
                return Shape(name, subs, (.8, .8, .8), rule=rule, fill_a=al)
            unit, tile = F.laid(p, n, *s)
        q = Photo(name, mul(m, unit), path, s, al, self.mode(p))
        cut = [Shape("", subs, WHITE, rule=rule)]
        if tile:
            q.opacity, one = 1.0, Group("", [q])
            return repeat(Shape(name, subs, WHITE, rule=rule, fill_a=al), subs, one, (0, 0, *tile), m, self.notes)
        if F.inside(unit, n) and is_rect(subs):
            return q
        g = Sheet(name, [q], al, q.mode, clip=cut)
        q.opacity, q.mode = 1.0, "NORMAL"
        return g

    def paint(self, p, n, m):
        """→ (couleur ou dégradé, opacité), ou None si la peinture demande une image"""
        k = p.get("opacity", 1.0)
        if p["type"] == "SOLID":
            return F.rgb(p["color"], k)
        if p["type"] in {"GRADIENT_LINEAR", "GRADIENT_RADIAL"}:
            g = F.grad(p, n, m)
            return (g, k) if g else None
        return None

    # -------- formes
    def fills(self, n, m):
        """Un élément par peinture, du fond vers le devant"""
        out, table = [], n.get("fillOverrideTable") or {}
        plain = n["type"] == "RECTANGLE" or n["type"] in F.BOXES
        if plain and not n.get("cornerSmoothing"):
            L = {("nonzero", 0): F.box(n, m)}
        else:
            L = F.outlines(n.get("fillGeometry"), m)
            if F.whole(n) and L:                        # quatre points, comme une ellipse tracée ici
                L = {("nonzero", 0): F.shifted({**n, "strokeAlign": "CENTER"}, m, 0)}
        for (rule, key), subs in L.items():
            if not subs:
                continue
            own = (table.get(str(key)) or {}).get("fills") if key else None
            for p in F.seen(n.get("fills") if own is None else own):
                c = self.paint(p, n, m)
                if c:
                    out.append(Shape(n.get("name", ""), subs, c[0], rule=rule, fill_a=c[1], mode=self.mode(p)))
                elif p["type"] in {"IMAGE", "GRADIENT_ANGULAR", "GRADIENT_DIAMOND"}:
                    q = self.photo(n, p, m, subs, rule)
                    out += [q] if q else []
                else:
                    self.notes["vidéos et motifs, laissés de côté"] += 1
        return out

    def wire(self, n, m):
        """Le fil que suit le contour, quand il peut rester un vrai contour"""
        w = n.get("strokeWeight") or 0
        if n.get("individualStrokeWeights") or n.get("strokeCap", "NONE") not in F.CAPS and n.get("strokeCap", "NONE") != "NONE" or n.get("cornerSmoothing"):
            return None
        S = F.shifted(n, m, w)
        if S or n.get("strokeAlign", "CENTER") != "CENTER":
            return S
        S = F.thread(n, m)
        if S or n["type"] in {"VECTOR", "LINE", "TEXT_PATH"}:
            return S
        L = F.outlines(n.get("fillGeometry"), m)
        return next(iter(L.values())) if len(L) == 1 else None

    def strokes(self, n, m):
        out, w = [], n.get("strokeWeight") or 0
        L = F.seen(n.get("strokes"))
        if not L or not (w or n.get("individualStrokeWeights")):
            return out
        subs = self.wire(n, m)
        for p in L:
            c = self.paint(p, n, m)
            if c is None:
                self.notes["contours en image, laissés de côté"] += 1
                continue
            name = n.get("name", "")
            if subs and not isinstance(c[0], Grad):
                angle = math.radians(n.get("strokeMiterAngle") or 28.96)
                out.append(Shape(name, subs, None, c[0], w, cap=F.CAPS.get(n.get("strokeCap"), 1), join=F.JOINS.get(n.get("strokeJoin"), 1), limit=1 / max(math.sin(angle / 2), .05), dash=tuple(n.get("strokeDashes") or ()), line_a=c[1], mode=self.mode(p)))
            else:                                       # le contour tel que Figma l'a calculé, rempli
                out += [Shape(name, S, c[0], rule=rule, fill_a=c[1], mode=self.mode(p)) for (rule, _k), S in F.outlines(n.get("strokeGeometry"), m).items()]
        return out

    def drawn(self, n, m):
        """Les fonds et les contours d'un nœud, réunis en une seule forme quand c'est exactement la même image"""
        A, B = self.fills(n, m), self.strokes(n, m)
        a, b = A[0] if len(A) == 1 else None, B[0] if len(B) == 1 else None
        if isinstance(a, Shape) and b is not None and b.line is not None and b.line_a > .999 and a.mode == b.mode == "NORMAL" and all(z for z, _P in b.subs) and not b.dash:
            if n.get("strokeAlign") in {"INSIDE", "OUTSIDE"} or b.subs == a.subs or F.whole(n):
                a.subs, a.line, a.width, a.cap, a.join, a.limit = b.subs, b.line, b.width, b.cap, b.join, b.limit
                return [a]
        return A + B

    # -------- effets
    def effects(self, n):
        """→ (ombre, flou)"""
        drops, blur = [], 0.0
        for e in F.seen(n.get("effects")):
            k = e["type"]
            if k == "DROP_SHADOW":
                drops.append((e["offset"]["x"], e["offset"]["y"], e.get("radius", 0) / 2, *F.rgb(e["color"])))
                if e.get("spread"):
                    self.notes["étalement d'une ombre, laissé de côté"] += 1
            elif k == "LAYER_BLUR":
                blur = e.get("radius", 0) / 2
            else:
                self.notes[OTHERS.get(k, "effets de grain, de texture ou de verre, laissés de côté")] += 1
        if len(drops) > 1:
            self.notes["ombres empilées, réunies en une seule"] += 1
        drop = F.together(drops)
        return drop and (*drop[:4], F.matched(drop[3], drop[4], self.behind(n))), blur

    def behind(self, n):
        """La couleur unie qui se trouve sous le milieu d'un nœud"""
        b = n.get("absoluteBoundingBox")
        if b:
            x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            for x0, y0, x1, y1, c in reversed(self.under):
                c = self.mean(c) if isinstance(c, str) and x0 <= x <= x1 and y0 <= y <= y1 else c
                if c and x0 <= x <= x1 and y0 <= y <= y1:
                    return c
        return WHITE

    def mean(self, path):
        """La couleur moyenne d'une image, lue seulement quand quelque chose de transparent est posé dessus. None : l'image laisse voir ce qu'il y a derrière"""
        if path not in self.means:
            try:
                a = read_png(path)[::9, ::9].reshape(-1, 4)
                k = a[:, 3].sum()
                self.means[path] = tuple(float(v) for v in (a[:, :3] * a[:, 3:]).sum(0) / k) if k > .4 * len(a) else None
            except (RuntimeError, ValueError):
                self.means[path] = None
        return self.means[path]

    def settle(self, q, n):
        """La transparence qui donnera à l'écran la couleur que montre Figma"""
        if isinstance(q, Photo):
            self.lay(n, q.path)
        elif isinstance(q, Shape):
            c, a = self.behind(n), q.fill_a * q.opacity
            if q.fill is not None and not isinstance(q.fill, Grad) and q.mode == "NORMAL":
                if a > .9:
                    self.lay(n, q.fill)
                elif a > 0:
                    q.fill_a *= F.matched(q.fill, a, c) / a
            elif isinstance(q.fill, Grad):
                q.fill.stops = [(t, col, F.matched(col, k * a, c) / max(a, 1e-3)) for t, col, k in q.fill.stops]
                if a > .9 and min(k for _t, _c, k in q.fill.stops) > .9:
                    self.lay(n, q.fill.mean())
            if q.line is not None and 0 < q.line_a * q.opacity < .996:
                q.line_a *= F.matched(q.line, q.line_a * q.opacity, c) / (q.line_a * q.opacity)

    def lay(self, n, color):
        b = n.get("absoluteBoundingBox")
        if b:
            self.under.append((b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"], color))

    def finish(self, n, kids, clip=None, back=None):
        """Opacité, mode, ombre et flou du nœud entier"""
        drop, blur = self.effects(n)
        kids = [k for k in kids if k is not None]
        if not kids:
            return None
        base = dict(opacity=n.get("opacity", 1.0), mode=self.mode(n), hidden=n.get("visible") is False)
        if len(kids) == 1 and clip is None and n["type"] not in F.BOXES and (kids[0].mode == "NORMAL" or base["mode"] == "NORMAL"):
            q = kids[0]
            q.opacity, q.hidden, q.blur = q.opacity * base["opacity"], base["hidden"], blur
            q.mode = q.mode if base["mode"] == "NORMAL" else base["mode"]
            if not drop or not isinstance(q, Photo):
                q.shadow = drop
                q.keep = 1 if (drop or blur) and isinstance(q, Group) else 0
                self.settle(q, n)
                return q
            q.blur, q.opacity, q.mode, q.hidden = 0.0, 1.0, "NORMAL", False
        if n["type"] in F.DRAWN:
            for q in kids:
                self.settle(q, n)
        if drop and self.cased(n, back):
            back.shadow, drop = drop, None
        return Sheet(n.get("name", ""), kids, clip=clip, shadow=drop, keep=1 if drop or blur else 0, blur=blur, **base)

    def cased(self, n, back):
        """Un cadre au fond plein dont rien ne dépasse : son ombre est celle de son fond, plus nette et plus légère à calculer que celle du dossier"""
        def held(a, b):
            return a and b and a["x"] - 1 <= b["x"] and a["y"] - 1 <= b["y"] and b["x"] + b["width"] <= a["x"] + a["width"] + 1 and b["y"] + b["height"] <= a["y"] + a["height"] + 1
        if not isinstance(back, Shape) or not isinstance(back.fill, tuple) or back.fill_a * back.opacity < .996 or back.mode != "NORMAL":
            return False
        return n.get("clipsContent") or all(held(n.get("absoluteBoundingBox"), c.get("absoluteBoundingBox")) for c in n.get("children") or [] if c.get("visible", True))

    # -------- textes
    def text(self, n, m):
        one = lambda L: next((c for c in (self.paint(p, n, m) for p in reversed(F.seen(L))) if c), None)
        return paragraph(n, m, one, self.notes)

    # -------- l'arbre
    def kids(self, n, m):
        """Les enfants, du fond vers le devant. Un masque découpe ceux qui le suivent, jusqu'au masque d'après"""
        out, hold = [], None
        inside = n["type"] == "INSTANCE"
        for c in n.get("children") or []:
            shown = c.get("visible", True)
            if inside and not shown:                    # une variante du composant, jamais voulue ici
                continue
            if c.get("isMask") and shown:
                hold = self.mask(c, m)
                if hold is not None:
                    out.append(hold)
                continue
            q = self.node(c, m)
            if q is not None:
                (out if hold is None else hold.kids).append(q)
        return [q for q in out if not isinstance(q, Group) or q.kids]

    def mask(self, n, m):
        g, q = Sheet(n.get("name", ""), [], keep=1), self.node(n, m)
        if q is None:
            return g
        how = n.get("maskType", "ALPHA")
        solid = isinstance(q, Shape) and (how == "VECTOR" or how == "ALPHA" and not isinstance(q.fill, Grad) and q.fill is not None and q.fill_a * q.opacity > .996 and q.line is None and not q.blur)
        if solid:
            q.shadow = None
            g.clip = [q]
        elif how == "VECTOR":
            subs = [s for L in F.outlines(n.get("fillGeometry"), mul(m, F.matrix(n.get("relativeTransform")))).values() for s in L]
            g.clip = [Shape("", subs, WHITE)]
        else:
            g.luma, g.alpha = Group("", [q]), how != "LUMINANCE"
        return g

    def node(self, n, up):
        self.count += 1
        if self.count > MOST:
            self.notes["éléments en trop, laissés de côté"] += 1
            return None
        mark = len(self.under)
        q = self.made(n, mul(up, F.matrix(n.get("relativeTransform"))))
        if isinstance(q, (Group, Photo)) and q.opacity < .996:
            L = self.under[mark:]
            del self.under[mark:]
            c = max(L, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))[4] if L else None      # ce qui y tient le plus de place
            c = self.mean(c) if isinstance(c, str) else c
            if c and q.mode == "NORMAL":
                q.opacity = F.matched(c, q.opacity, self.behind(n))
        return q

    def made(self, n, m):
        k = n["type"]
        if k == "TEXT":
            return self.finish(n, [self.text(n, m)])
        if k in F.DRAWN:
            return self.finish(n, self.drawn(n, m))
        if k in F.BOXES:
            return self.folder(n, m)
        self.notes["éléments d'un autre genre (tableaux, notes, connecteurs…), laissés de côté"] += 1
        return None

    def folder(self, n, m):
        """Un cadre ou un groupe : son fond, ce qu'il contient, son contour par-dessus"""
        back, rim = (self.fills(n, m), self.strokes(n, m)) if n["type"] not in {"GROUP", "TRANSFORM_GROUP"} else ([], [])
        for q in back:
            q.name = "Fond"
            self.settle(q, n)
        kids = self.repeated(n, m, self.kids(n, m))
        for q in rim:
            q.name = "Contour"
            self.settle(q, n)
        if kids and n.get("clipsContent") and n["type"] != "GROUP":
            cut = [Shape("", F.box(n, m), WHITE)]
            if not back and not rim:
                return self.finish(n, kids, cut)
            kids = [Sheet(n.get("name", ""), kids, clip=cut)]
        return self.finish(n, back + kids + rim, back=back[0] if len(back) == 1 else None)

    def repeated(self, n, m, kids):
        for q in n.get("transformModifiers") or []:
            if q.get("type") != "REPEAT" or not kids:
                continue
            (w, h), c, out = F.size(n), min(int(q.get("count") or 1), 200), []
            for i in range(c):
                if q.get("repeatType") == "RADIAL":
                    a = 2 * math.pi * i / c
                    co, si = math.cos(a), math.sin(a)
                    t = co, si, -si, co, w / 2 - co * w / 2 + si * h / 2, h / 2 - si * w / 2 - co * h / 2
                else:
                    tall, far = q.get("axis") == "VERTICAL", q.get("offset") or 0
                    side = h if tall else w
                    step = i * (side * (1 + far / 100) if q.get("unitType") == "RELATIVE" else side + far)
                    t = 1, 0, 0, 1, 0 if tall else step, step if tall else 0
                out += self.kids(n, mul(m, t))
            return out
        return kids


def read(n, store, images=None, alone=False):
    """Un nœud de Figma, avec sa géométrie → document. images : {référence: octets ou chemin}. alone : une compo pour lui, dont le bord coupe déjà ce qui dépasse, sans dossier de plus"""
    if alone and not n.get("cornerRadius") and not any(n.get("rectangleCornerRadii") or ()):
        n = {**n, "clipsContent": False}
    w, h = F.size(n)
    d = Doc(n.get("name") or "Figma", w, h, None)
    r = Reader(d, store, images or {})
    q = r.made({**n, "visible": True}, IDENT)
    d.root = q if isinstance(q, Group) and q.clip is None and not q.shadow else Group(d.name, [q] if q else [], keep=1)
    d.root.keep = 1
    return d

