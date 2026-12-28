"""Un .fla lu → ce qu'il faut poser : les calques de chaque scène et de chaque symbole, rangés comme build2d les attend, et le cadre de chaque symbole. Rien de Blender ici : import_fla.py les pose"""
import os
from dataclasses import dataclass
from . import fla_formes, fla_images, fla_lu
from .fla_lu import inside, num
from .fla_temps import MOVING, Rail, bezier, boxed, tracks
from .shapes2d import Doc, Group, Picture, Shape, frame, shapes_of, tidy

STILL = 5                                               # secondes d'une scène qui n'a qu'une image


@dataclass
class Cel:
    """Un calque dessiné image par image : [(début, fin, formes, courbe de l'interpolation ou None)]"""
    name: str
    cels: list
    opacity: float = 1.0
    mode: str = "NORMAL"
    hidden: bool = False


@dataclass
class Moved:
    """Un symbole, une image ou un texte, avec ses clés"""
    name: str
    track: object
    opacity: float = 1.0
    mode: str = "NORMAL"
    hidden: bool = False


def short(name):
    return (name or "").rsplit("/", 1)[-1]


# ---------------------------------------------------------------- le fichier entier
class Reader:
    """Ce que toutes les compos du fichier partagent : ses images déjà extraites, ses formes déjà lues, le cadre de chaque symbole"""

    def __init__(self, path, store):
        self.F = fla_lu.read(path)
        self.store, self.notes = store, self.F.notes
        self._images, self._shapes, self._boxes, self._tracks = {}, {}, {}, {}
        if not self.F.scenes:
            raise ValueError(f"Rien à importer dans {os.path.basename(path)} : le document est vide")
        long = max(s.long for s in self.F.scenes)
        if long == 1:
            long = max(1, round(STILL * self.F.fps))
            self.notes[f"plans d'une seule image, posés sur {STILL} secondes"] += 1
        self.fixed = {n for n, (_kind, tl) in self.F.symbols.items() if tl.long == 1}
        for tl in [*self.F.scenes, *(q[1] for q in self.F.symbols.values())]:
            if tl.long == 1:                            # une seule image : elle reste affichée, au lieu de disparaître à la suivante
                for c in tl.layers:
                    for k in c.keys:
                        k.n = long

    def image(self, name):
        """→ (chemin, (largeur, hauteur)), ou (vide, None)"""
        if name not in self._images:
            d, out = self.F.archive.get(self.F.images.get(name, "")), ("", None)
            if d:
                a = fla_images.decode(d)
                title = os.path.splitext(short(name))[0]
                out = self.store.array(a, title) if a is not None else self.store.bytes(d, title)
            if not out[0]:
                self.notes["images introuvables ou illisibles"] += 1
            self._images[name] = out
        return self._images[name]

    def shapes(self, e, name):
        if id(e) not in self._shapes:
            self._shapes[id(e)] = fla_formes.read(e, name, self.image, self.notes)
        return self._shapes[id(e)]

    def tracks(self, tl, i):
        c = tl.layers[i]
        if id(c) not in self._tracks:
            up = tl.layers[c.up] if 0 <= c.up < i else None
            rail = Rail([e for k in up.keys for e in k.items]) if up is not None and up.kind == "guide" and any(k.tween == "MOVE" for k in c.keys) else None
            self._tracks[id(c)] = tracks(c, self.notes, rail)
        return self._tracks[id(c)]

    def used(self):
        """Les symboles qui servent, ceux du dedans d'abord"""
        out, busy = [], set()

        def walk(tl):
            for c in tl.layers:
                for k in c.keys:
                    for e in k.items:
                        n = e.get("libraryItemName")
                        if e.tag != "DOMSymbolInstance" or n in busy or n in out:
                            continue
                        if n not in self.F.symbols:
                            self.notes["symboles introuvables dans le fichier"] += 1
                            continue
                        busy.add(n)
                        walk(self.F.symbols[n][1])
                        busy.discard(n)
                        out.append(n)
        for s in self.F.scenes:
            walk(s)
        return out

    def box(self, name):
        """Le cadre de tout ce qu'un symbole montre, du début à la fin, ou None s'il est vide"""
        if name not in self._boxes:
            self._boxes[name] = None                    # un symbole rangé dans lui-même s'arrête là
            if name in self.F.symbols:
                self._boxes[name] = self.around(self.F.symbols[name][1])
        return self._boxes[name]

    def around(self, tl):
        B = []
        for i, c in enumerate(tl.layers):
            up = tl.layers[c.up] if 0 <= c.up < i else None
            if c.kind in {"guide", "folder"} or not c.seen or up is not None and up.kind == "mask":      # sous un masque, rien ne dépasse du masque
                continue
            for k in c.keys:
                for e in k.items:
                    if e.tag not in MOVING:
                        B += [frame(q) for q in self.shapes(e, c.name)]
            for t in self.tracks(tl, i):
                b = self.own(t)
                if b:
                    B += [boxed(p.matrix(t.pivot), b) for p in t.poses()]
        B = [b for b in B if b]
        return (min(b[0] for b in B), min(b[1] for b in B), max(b[2] for b in B), max(b[3] for b in B)) if B else None

    def own(self, t):
        """Le cadre d'un élément, dans son propre repère"""
        e, more = t.stops[0].node.item, 0
        if t.tag == "DOMSymbolInstance":
            b = self.box(t.name)
            more = 2 * max((max(num(q, "blurX", 5.0), num(q, "blurY", 5.0)) + num(q, "distance") for q in inside(e, "filters")), default=0)
        elif t.tag == "DOMBitmapInstance":
            b = (0, 0, *(self.image(t.name)[1] or (0, 0)))
        else:
            x, y = num(e, "left"), num(e, "top")
            b = x, y, x + num(e, "width"), y + num(e, "height")
        return b and (b[0] - more, b[1] - more, b[2] + more, b[3] + more)


# ---------------------------------------------------------------- une timeline → un document neutre
class Page:
    """Les calques d'une scène ou d'un symbole, rangés comme build2d les attend : du fond vers le devant"""

    def __init__(self, R, tl, long):
        self.R, self.tl, self.long, self.notes, self.veils = R, tl, long, R.notes, []

    def level(self, up):
        """Les calques rangés dans celui-ci, le premier devant"""
        out, L = [], self.tl.layers
        for i, c in enumerate(L):
            home = c.up if 0 <= c.up < i else -1
            if home != up and not (up == -1 and home >= 0 and L[home].kind == "normal"):
                continue
            q = Group(c.name, self.level(i)[::-1], keep=2) if c.kind == "folder" else self.layer(i)
            if c.kind == "folder" and not q.kids:
                continue
            if q is not None:
                q.opacity, q.mode, q.hidden = q.opacity * c.alpha, c.mode, not c.seen
                q.guide = c.kind == "guide"
                out.append(q)
            if c.kind in {"mask", "guide"}:
                kids = self.level(i)
                if c.kind == "mask":
                    if q is None:                       # masque vide : rien ne se voit dessous
                        continue
                    self.veils.append(q)
                    for k in kids:
                        k.veil = q
                out += kids
        return out

    def whole(self, a, b):
        return a <= 0 and b >= self.long

    def still(self, name, items, a, b, cut=False):
        """Des formes d'une seule image clé → un groupe à retoucher à la plume"""
        L = [q for e in items for q in self.R.shapes(e, name)]
        if not L:
            return None
        if cut:                                         # un masque : seul son contour compte
            S = [s for s in L if isinstance(s, Shape) and s.fill is not None]
            if len(S) > 1 and len(S) == len(L):
                L = [Shape(name, [p for s in S for p in s.subs], (1.0, 1.0, 1.0), rule="nonzero")]
        g = Group(name, L, keep=1)
        tidy(Doc(name, 1e9, 1e9, g, self.notes))
        g.keep = 0
        if not self.whole(a, b):
            g.span = a, b
        return g

    def drawn(self, name, runs, cut):
        """Les formes d'un calque : [(clé, éléments)] → ce qu'il faut poser, du fond vers le devant"""
        runs = [(k, L) for k, L in runs if L]
        if len(runs) < 2:
            return [g for k, L in runs for g in [self.still(name, L, k.at, k.at + k.n, cut)] if g]
        cels, over = [], []
        for k, L in runs:
            S = [q for e in L for q in self.R.shapes(e, name)]
            pics = [q for q in S if any(isinstance(x, Picture) for x in shapes_of(q))]
            S = [q for q in S if q not in pics] if pics else S
            if pics:                                    # un dessin ne contient pas d'image : elle devient un calque de la durée de sa pose
                g = Group(name, pics)
                g.span = k.at, k.at + k.n
                over.append(g)
            if S:
                e = bezier(num(k.node, "acceleration") / 100) if k.tween == "SHAPE" else None
                cels.append((k.at, k.at + k.n, S, e and (*e[1], *e[2])))
        if len(cels) == 1:
            a, b, S, _e = cels[0]
            g = Group(name, S)
            g.span = a, b
            return [g, *over]
        return [*([Cel(name, cels)] if cels else []), *over]

    def layer(self, i):
        """Un calque → un élément du document, ou None s'il est vide"""
        c, cut = self.tl.layers[i], self.tl.layers[i].kind == "mask"
        moves = [Moved(c.name, t) for t in self.R.tracks(self.tl, i) if t.tag != "DOMSymbolInstance" or self.R.box(t.name)]
        full = [k for k in c.keys if k.items]
        if len(full) == 1:                              # une seule image clé : l'ordre exact
            k, kids, run, left = full[0], [], [], {id(m.track.stops[0].node.item): m for m in moves}
            for e in k.items:
                if e.tag in MOVING:
                    kids += self.drawn(c.name, [(k, run)], cut)
                    run = []
                    kids += [left[id(e)]] if id(e) in left else []
                else:
                    run.append(e)
            kids += self.drawn(c.name, [(k, run)], cut)
        else:
            low, high = [], []
            for k in full:
                n = next((n for n, e in enumerate(k.items) if e.tag in MOVING), len(k.items))
                low.append((k, k.items[:n]))
                high.append((k, [e for e in k.items[n:] if e.tag not in MOVING]))
            kids = self.drawn(c.name, low, cut) + moves + self.drawn(c.name, high, cut)
        if not kids:
            return None
        if len(kids) == 1:
            return kids[0]
        for m in moves:
            m.name = short(m.track.name)[:60] or c.name
        return Group(c.name, kids, keep=2)
