"""Le montage d'une compo en un artboard Rive : la hiérarchie des calques et de leurs parents, les opacités, les découpes, l'ordre d'affichage."""
from bisect import bisect_left
import numpy as np
from . import caches, comp, comp_lien, comp_lu, dossier, dossiers_lus, export_rive_cles as cles, film_marques, fx_pile, mattes_image, precomp
from .couleurs import srgb
from .dossier_effets import BLOC
from .export_rive_formes import Forms
from .export_rive_rml import Doc, E, tidy
from .fusion_modes import NAMES
from .fusion_ordre import special

BLEND = {"MULTIPLY": "multiply", "SCREEN": "screen", "OVERLAY": "overlay", "DARKEN": "darken", "LIGHTEN": "lighten", "COLOR_DODGE": "colorDodge", "COLOR_BURN": "colorBurn", "HARD_LIGHT": "hardLight", "SOFT_LIGHT": "softLight",
         "DIFFERENCE": "difference", "EXCLUSION": "exclusion", "HUE": "hue", "SATURATION": "saturation", "COLOR": "color", "LUMINOSITY": "luminosity", "ADD": "additive", "LINEAR_DODGE": "additive"}


def longest(V):
    """Les rangs de la plus longue suite croissante de V : ceux-là restent où ils sont"""
    ends, at, back = [], [], [None] * len(V)
    for i, v in enumerate(V):
        k = bisect_left(ends, v)
        back[i] = at[k - 1] if k else None
        ends[k:k + 1], at[k:k + 1] = [v], [i]
    out, i = set(), at[-1] if at else None
    while i is not None:
        out.add(i)
        i = back[i]
    return out


def highest(d):
    """Ce que ce calque dessine le plus haut. Un repère vide si c'est un état parmi d'autres ; None s'il n'y a pas où le mettre : un Solo ne montre qu'un de ses enfants"""
    q = d
    while q.tag not in ("Shape", "Image"):
        if q.tag == "Solo" or not q.kids:
            if d.tag == "Solo":
                return None
            d.kids.insert(0, E("Shape", "Repère"))
            return d.kids[0]
        q = q.kids[0]
    return q


class Scene(Forms):
    def build(self, name, loop=True, step=lambda _k: None):
        """→ le texte du fichier .rml. Les images à écrire à côté sont dans self.images"""
        self.wanted_order()
        self.told_apart()
        self.compose()                                  # premier passage : chacun demande ce qu'il faut relever
        self.run(step)
        root = tidy(self.compose())
        self.rules(root)
        r = self.s.render
        rate = r.fps / r.fps_base
        doc = Doc(name, self.W, self.H, r.fps, rate / r.fps, len(self.F), loop)
        doc.assets = [(e, f, e.name) for e, f, data in self.images.values() if data]
        back = (*(srgb(v) for v in comp.get_background(self.s)[:3]), 1.0) if self.back else None
        t = doc.text(root, back)
        self.count, self.keys = len(self.L), doc.count
        return t

    def wanted_order(self):
        """Les calques à dessiner, du dessus vers le dessous"""
        flat3 = self.s.camera and self.s.camera.data.type == "PERSP"

        def walk(nodes):
            L = list(nodes)
            three = [i for i, n in enumerate(L) if n[0] == "OBJ" and n[1].get("ak_3d")]
            if flat3 and len(three) > 1:                # entre eux, les calques 3D se rangent par distance
                for i, n in zip(three, sorted((L[i] for i in three), key=self.far)):
                    L[i] = n
            for n in L:
                if n[0] == "OBJ":
                    yield n[1]
                    continue
                k = dossier.ctl(n[1])
                if k and film_marques.FILM in k:
                    self.miss(k, "compo montrée par sa caméra")
                else:
                    yield from walk(n[2])
        keep = set(self.L)
        self.L = [o for o in walk(self.nodes) if o in keep]
        self.rank = {o: i for i, o in enumerate(self.L)}

    def told_apart(self):
        """Ce que la compo montre et que Rive n'aura pas"""
        s = self.s
        for o in dossiers_lus.flat(self.nodes):
            if o not in self.show or self.only is not None and o not in self.only:
                continue
            if o.get("ak_adjust") and any(on for _i, _k, on in fx_pile.stack(o)):
                self.miss(o, "calque d'effets")
            elif o.type in {"LIGHT", "SPEAKER", "VOLUME", "LIGHT_PROBE"}:
                self.miss(o, "lumières et sons" if o.type != "VOLUME" else "objet 3D")
        for c in s.collection.children_recursive:
            k = dossier.ctl(c)
            if k and any(o in self.rank for o in c.all_objects):
                if any(on for _i, _k, on in fx_pile.stack(k)) and k.get(dossier.BACK) is not None:
                    self.miss(k, "effets d'un dossier")
                if special(c) not in (None, "NORMAL"):
                    self.miss(k, "mode de fusion d'un dossier")
        if s.render.use_motion_blur and self.L:
            self.lost.setdefault("flou de mouvement", [])
        ed = s.sequence_editor
        if ed and any(q.type == "SOUND" and not q.mute for q in getattr(ed, "strips_all", ())):
            self.lost.setdefault("sons", [])

    # ------------------------------------------------------------ la hiérarchie
    def compose(self):
        self.root, self.inner, self.cuts, self.crops, self.draws, self.kids = E("Artboard"), {}, {}, {}, {}, {}
        self.home, self.off = self.root, (self.W / 2, self.H / 2)
        cam = self.camera()
        if cam:
            self.home, self.off = self.chain(self.root, cam, "Caméra"), (0.0, 0.0)
        for o in self.L:
            if not self.made:
                self.go(self.seen_at(o)[0])
                if self.plan(o)["tint"]:
                    self.sample([o])
            self.layer(o)
        self.sort(self.root)
        return self.root

    def chain(self, up, boxes, name):
        """Des boîtes l'une dans l'autre → la dernière"""
        for i, a in enumerate(boxes):
            q = E("Node", name if not i else "")
            for k, v in a.items():
                q.set(k, v)
            up.kids.append(q)
            up = q
        return up

    def node(self, o):
        """La boîte d'un calque ou d'un parent, faite à la première demande"""
        if o not in self.inner:
            deep = self.deep(o)
            up = o.parent if o.parent is not None and not deep else None
            into = self.node(up) if up is not None else self.root if deep else self.home
            self.inner[o] = self.chain(into, self.place(o, up, self.off), comp_lien.title(o))
        return self.inner[o]

    def layer(self, o):
        inside, body = self.node(o), self.drawing_of(o)
        if not body:
            return
        mode = special(o)
        if mode not in (None, "NORMAL"):
            if mode in BLEND:
                for q in (q for k in body for q in k.walk() if q.tag in ("Shape", "Image")):
                    q.a["blendModeValue"] = BLEND[mode]
            else:
                self.miss(o, f"mode de fusion {NAMES.get(mode, mode)}")
        clips, more = self.clips(o)
        here, a = self.present(o, more), self.fade(o)
        d = E("Node", "Dessin", body)
        d.set("opacity", a)
        if here:
            d = E("Node", "Dessin", [d])
            d.set("opacity", here)
        d.hooks = clips
        inside.kids.append(d)
        self.draws[o] = d

    def fade(self, o):
        """L'opacité du calque, celle de ses dossiers comprise : Rive multiplie celle d'un parent, After et Blender non"""
        L = [self.veil_of(o, self.plan(o)["alpha"])]
        c = self.up.get(o)
        while c is not None:
            k = precomp.ctl(c)
            if k is not None and "ak_opacite" in k:
                L.append(self.veil_of(k))
                if L[-1] != 1.0 and k.get(BLOC) and sum(q in self.rank for q in c.all_objects) > 1:
                    self.close(k, "opacité d'un dossier en bloc (posée sur chacun de ses calques)")
            c = self.up.get(c)
        fixed = float(np.prod([v for v in L if not isinstance(v, list)] or [1.0]))
        K = [v for v in L if isinstance(v, list)]
        if len(K) > 1:
            K = cles.together(K, lambda v: (float(np.prod(v)) * fixed,), (.004,))
            fixed = 1.0
        a = cles.scaled(K[0], fixed) if K else fixed
        return self.lit(a, self.main(o)) if K or a < .9995 else 1.0

    # ------------------------------------------------------------ découpes
    def clips(self, o):
        """Caches du calque et de ses dossiers, cadres des compos posées → ([découpes], calques qui doivent se voir aussi)"""
        out, more = [], []
        for size, f in comp_lu.frames(o):
            if f not in self.crops:
                self.crops[f] = E("Shape", "Cadre", [E("Rectangle", "Cadre", width=size[0] * 100, height=size[1] * 100)])
                self.node(f).kids.append(self.crops[f])
            out.append(E("ClippingShape", "Cadre de la compo", sourceId=self.crops[f]))
        for k in self.line(o):
            k = dossier.ctl(k) if k is not o else o
            Q = [q for q in k.ak_mattes if caches.target(q) and mattes_image.sources(q)] if k else []
            if len(Q) > 1 and any(q.op == "ADD" for q in Q[1:]):
                self.miss(k, "caches ajoutés l'un à l'autre")
                continue
            for q in Q:
                c, X = self.cut(k, q)
                out += c
                if not q.invert and c:
                    more += X[:1] if len(X) == 1 else []
        return out, more

    def cut(self, o, q):
        X = [x for x in mattes_image.sources(q) if not q.coll or x.ak_visible]
        if not X:
            return [], X
        many, key = len(X) > 1, (q.coll if q.coll else X[0], q.invert)
        if many and q.invert:
            self.miss(o, "cache inversé fait de plusieurs calques")
            return [], X
        if key not in self.cuts:
            S = []
            for x in X:
                if not self.made:
                    self.go(self.seen_at(x)[0])
                shape = self.silhouette(x, q.invert)
                self.node(x).kids += shape
                S += shape
            top = dossier.ctl(q.coll) if many else None
            if many and top is not None and all(self.under(x, top) for x in X):
                self.cuts[key] = self.node(top), "nonZero"
            else:
                if many:
                    self.miss(o, "cache fait de plusieurs calques (un seul gardé)")
                self.cuts[key] = S[0] if S else None, "evenOdd" if q.invert else self.rule(X[0]) if self.plan(X[0])["how"] == "SOURCE" else "nonZero"
        src, rule = self.cuts[key]
        if src is None:
            return [], X
        for x in X:
            P = self.plan(x)
            if q.mode == "LUMA" or self.own(x) * P["alpha"] < .9995 or self.moves(x, '["ak_opacite"]') or P["how"] == "PICTURE":
                self.close(o, "cache transparent, en image ou en luminance (découpe nette)")
            if P["line"]:
                self.close(o, "contour d'un cache (la découpe suit le tracé)")
        return [E("ClippingShape", "Cache", sourceId=src, fillRule=rule)], X

    def under(self, x, top):
        while x is not None and x is not top:
            x = x.parent
        return x is top

    # ------------------------------------------------------------ l'ordre d'affichage
    def sort(self, e):
        """Range le contenu de chaque boîte d'après son calque le plus haut → ce rang"""
        own = {id(d): self.rank[o] for o, d in self.draws.items()}

        def walk(q):
            if id(q) in own:
                return own[id(q)]
            if q.tag not in ("Node", "Artboard"):
                return 1e9
            R = sorted(((walk(k), i, k) for i, k in enumerate(q.kids)), key=lambda t: t[:2])
            q.kids = [k for *_r, k in R]
            return R[0][0] if R else 1e9
        walk(e)

    def rules(self, root):
        """Un calque rangé loin de son parent dans la pile : une règle le dessine juste au-dessus de son voisin du dessous"""
        spot = {id(d.real()): o for o, d in self.draws.items()}
        order = [spot[id(q)] for q in root.walk() if id(q) in spot]
        stay = longest([self.rank[o] for o in order])
        keep, want = {o for i, o in enumerate(order) if i in stay}, sorted(order, key=self.rank.get)
        if len(keep) == len(want):
            return
        floor = E("Shape", "Repère")
        root.kids.append(floor)

        for o, below in zip(want, [*want[1:], None]):
            if o in keep:
                continue
            d = self.draws[o].real()
            t = floor if below is None else highest(self.draws[below].real())
            if t is None:
                t = self.beside(root, self.draws[below].real())
            target = E("DrawTarget", "Au-dessus", drawableId=t, placementValue="before")
            d.hooks.append(E("DrawRules", "Ordre", [target], drawTargetId=target))

    def beside(self, root, d):
        """Un repère vide juste au-dessus d'un Solo, dans la même boîte"""
        up = next(q for q in root.walk() if any(k is d for k in q.kids))
        i = next(i for i, k in enumerate(up.kids) if k is d)
        if i and up.kids[i - 1].name == "Repère":
            return up.kids[i - 1]
        up.kids.insert(i, E("Shape", "Repère"))
        up.kids[i].hooks = list(d.hooks) if any(h.tag == "DrawRules" for h in d.hooks) else []
        return up.kids[i]
