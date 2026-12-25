"""Les caches et les masques d'un calque dans Rive, qui ne sait que découper : garder ce qui est dans un tracé, ou ce qui est en dehors.
Croiser et soustraire, c'est découper plusieurs fois. Ajouter et Différence demandent un seul tracé fait de plusieurs : possible pour des masques dessinés, en tête de liste"""
from . import caches, dossier, fx_pile, masques, mattes_image, plume_masque
from .export_rive_formes import Forms
from .export_rive_rml import E, moving, points
from .reperes import T

HARD = "modes de masques qui s'enchaînent (Ajouter ou Différence après un autre mode)"


def out_(q):
    """Ce cache garde-t-il ce qui est en dehors de lui ?"""
    return q.invert != (q.op == "SUB")


def turned(P):
    """Le même tracé, parcouru dans l'autre sens. Chaque point : x, y, poignée d'avant, poignée d'après"""
    return [[p[0], p[1], *p[4:6], *p[2:4]] for p in P[::-1]]


def area(P):
    """L'aire du tracé, négative quand il tourne dans l'autre sens. Une valeur animée est lue à sa première clé"""
    v = lambda a: a[0][1] if isinstance(a, (list, tuple)) else a
    L = [(v(p[i]), v(p[i + 1])) for p in P for i in (2, 0, 4)]
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(L, L[1:] + L[:1])) / 2


def soft(x):
    """Un masque dessiné au bord doux, ou dont l'extension bouge : Rive n'en a que le tracé"""
    return caches.DRAWN in x and (plume_masque.used(x) or bool(T().curves_for(x, fx_pile.path(masques.effect(x) or 0, "ext"))))


class Masks(Forms):
    def effects(self, o):
        E_ = super().effects(o)
        return [q for q in E_ if q[1] != "mask"] if soft(o) else E_

    def clips_of(self, k):
        """Les découpes que demandent les caches de k, calque ou contrôle d'un dossier → ([découpes], calques qui doivent se voir aussi)"""
        out, more = [], []
        for L in (caches.drawn(k), caches.plain(k)) if k else ():
            Q = [q for _i, q in L if caches.on(q) and mattes_image.sources(q)]
            n = next((i for i, q in enumerate(Q) if i and q.op != Q[1].op), len(Q)) if len(Q) > 1 and Q[1].op in ("ADD", "DIFF") else 0       # les premiers, à fondre en un seul tracé
            if any(q.op in ("ADD", "DIFF") for q in Q[n or 1:]) or n and not Q[0].dessin:
                self.miss(k, HARD if Q[0].dessin else "caches ajoutés l'un à l'autre")
                continue
            if n:
                c = self.melt(k, Q[:n], Q[1].op)
                if c is None:
                    self.miss(k, "masques en Différence" if Q[1].op == "DIFF" else "masques ajoutés l'un à l'autre")
                    continue
                out += c
            for q in Q[n:]:
                c, X = self.cut(k, q)
                out += c
                if not out_(q) and c:
                    more += X[:1] if len(X) == 1 else []
        return out, more

    def melt(self, k, Q, op):
        """Plusieurs masques dessinés en une seule découpe : Ajouter garde ce qui est dans l'un ou l'autre, Différence ce qui n'est que dans un → None si leurs tracés ne s'y prêtent pas"""
        X, flips = [q.obj for q in Q], sum(out_(q) for q in Q)
        key = tuple(X), op, flips
        if op == "ADD" and flips or any(q.mode == "LUMA" for q in Q):
            return None
        if key not in self.cuts:
            G = [self.rings(x) for x in X]
            if any(g is None or op == "ADD" and len(g) > 1 for g in G) or any(x in self.inner for x in X):
                return None
            box = E("Node", "Masques")
            self.node(k).kids.append(box)
            for x, g in zip(X, G):
                self.sheets[x] = box
                self.node(x).kids.append(self.ring(g, op))
            if flips % 2:
                box.kids.append(E("Shape", "Découpe", [E("Rectangle", "Tout", width=4e4, height=4e4)]))
            self.cuts[key] = box, "evenOdd" if op == "DIFF" else "nonZero"
        for q in Q:
            self.nearly(k, q, [q.obj])
        src, rule = self.cuts[key]
        return [E("ClippingShape", "Masques", sourceId=src, fillRule=rule)]

    def rings(self, x):
        """Les tracés d'un masque : [(fermé, points, animé ?)], ou None s'il change de forme d'un coup"""
        if not self.made:
            self.go(self.seen_at(x)[0])
        P = self.plan(x)
        if P["how"] == "SOURCE":
            way, *G = self.outline(x)
            return None if way == "many" else [(z, p, way == "move") for _m, S in G[0] for z, p in S]
        if P["how"] == "SHAPE" and not self.busy(x):
            return [(z, p, False) for S, *_q in self.rows_now(x) for z, p in S]
        return None

    def ring(self, g, op):
        """Une forme à découper. Pour s'ajouter, tous les tracés tournent dans le même sens"""
        way = lambda p: turned(p) if op == "ADD" and area(p) < 0 else p
        return E("Shape", "Découpe", [moving(z, way(p)) if live else points((z, way(p))) for z, p, live in g])

    def cut(self, o, q):
        X, away = [x for x in mattes_image.sources(q) if not q.coll or x.ak_visible], out_(q)
        if not X:
            return [], X
        many, key = len(X) > 1, (q.coll if q.coll else X[0], away)
        if many and away:
            self.miss(o, "cache inversé fait de plusieurs calques")
            return [], X
        if key not in self.cuts:
            S = []
            for x in X:
                if not self.made:
                    self.go(self.seen_at(x)[0])
                shape = self.silhouette(x, away)
                self.node(x).kids += shape
                S += shape
            top = dossier.ctl(q.coll) if many else None
            if many and top is not None and all(self.under(x, top) for x in X):
                self.cuts[key] = self.node(top), "nonZero"
            else:
                if many:
                    self.miss(o, "cache fait de plusieurs calques (un seul gardé)")
                self.cuts[key] = S[0] if S else None, "evenOdd" if away else self.rule(X[0]) if self.plan(X[0])["how"] == "SOURCE" else "nonZero"
        src, rule = self.cuts[key]
        if src is None:
            return [], X
        self.nearly(o, q, X)
        return [E("ClippingShape", "Masque" if q.dessin else "Cache", sourceId=src, fillRule=rule)], X

    def nearly(self, o, q, X):
        """Ce que la découpe ne dit pas tout à fait"""
        for x in X:
            P = self.plan(x)
            if soft(x):
                self.close(o, "masque au bord doux ou à l'extension animée (découpe nette, sur son tracé)")
            if q.mode == "LUMA" or self.own(x) * P["alpha"] < .9995 or self.moves(x, '["ak_opacite"]') or P["how"] == "PICTURE":
                self.close(o, "cache transparent, en image ou en luminance (découpe nette)")
            if P["line"]:
                self.close(o, "contour d'un cache (la découpe suit le tracé)")

    def under(self, x, top):
        while x is not None and x is not top:
            x = x.parent
        return x is top
