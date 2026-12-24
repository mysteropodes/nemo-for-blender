"""Ce qui habille un élément d'un SVG : découpe, masque, filtre, ombre"""
import math
from .shapes2d import Group, Picture, Shape, at, det, frame, mul
from .svg_lu import MODES, color, length, matrix, nums


# ---------------------------------------------------------------- lecture
# Ce qui habille un élément : découpe, masque, filtre, ombre
class Looks:
    def cut(self, e, m, box, deep):
        """Formes d'un clipPath, dans le document"""
        if e.get("clipPathUnits") == "objectBoundingBox":
            m = mul(m, (box[2] - box[0], 0, 0, box[3] - box[1], box[0], box[1]))
        m, out = mul(m, matrix(e.get("transform"))), []

        def walk(x, up, m, trail, n):
            st, me = self.style(x, up, trail)
            t = self.tag(x)
            m = mul(m, matrix(st.get("transform")))
            if st.get("display") == "none" or n > 10:
                return
            if t == "use":
                r = self.link(self.href(x))
                if r is not None:
                    walk(r, st, mul(m, (1, 0, 0, 1, length(x.get("x")), length(x.get("y")))), trail + [me], n + 1)
            elif t == "g":
                for c in x:
                    walk(c, st, m, trail + [me], n + 1)
            elif t == "text":
                self.notes["découpes par du texte, laissées de côté"] += 1
            elif (s := self.outline(x, m, st)):
                out.append(Shape(self.name(x), s, (1, 1, 1), rule="evenodd" if st.get("clip-rule") == "evenodd" else "nonzero"))
        st, me = self.style(e, {}, [])
        for c in e:
            walk(c, st, m, [me], 0)
        if e.get("clip-path"):
            self.notes["découpes elles-mêmes découpées, simplifiées"] += 1
        return out

    def veil(self, e, m, box, up, trail, deep):
        """Un masque : son contenu, dont la luminance découpe"""
        if e.get("maskContentUnits") == "objectBoundingBox":
            m = mul(m, (box[2] - box[0], 0, 0, box[3] - box[1], box[0], box[1]))
        st, me = self.style(e, {}, [])
        g = Group("Masque")
        for c in e:
            q = self.item(c, st, m, [me], deep + 1)
            if q is not None:
                g.kids.append(q)
        kind = st.get("mask-type", e.get("mask-type"))
        return g, kind == "alpha"

    def dress(self, out, st, m, up, trail, deep):
        """Opacité, fusion, découpe, masque et filtre de l'élément"""
        out.opacity *= self.ratio(st.get("opacity"))
        out.hidden = out.hidden or st.get("display") == "none"
        mode = st.get("mix-blend-mode", "normal")
        if mode != "normal":
            from .modes import pick
            out.mode, why = pick(MODES.get(mode, mode))
            if why:
                self.notes[why] += 1
        c, k, f = (self.link(st.get(q)) if "url(" in st.get(q, "") else None for q in ("clip-path", "mask", "filter"))
        if f is not None:
            self.filter(f, out, math.sqrt(abs(det(m))))
        local = lambda: self.local(out, m)
        if c is not None and self.tag(c) == "clipPath":
            out = Group(out.name, [out], clip=self.cut(c, m, local(), deep))
        if k is not None and self.tag(k) == "mask":
            g, alpha = self.veil(k, m, local(), up, trail, deep)
            out = Group(out.name, [out], luma=g, alpha=alpha)
        return out

    def local(self, item, m):
        """Cadre de l'élément dans son propre repère, pour les unités « objectBoundingBox »"""
        from .shapes2d import inverse
        b, i = frame(item), inverse(m)
        if not b or not i:
            return 0, 0, 1, 1
        P = [at(i, x, y) for x in (b[0], b[2]) for y in (b[1], b[3])]
        return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)

    def filter(self, e, out, k):
        kinds = [self.tag(c) for c in e if self.tag(c).startswith("fe")]
        if set(kinds) <= {"feGaussianBlur", "feFlood", "feBlend"} and kinds.count("feGaussianBlur") == 1:
            q = next(c for c in e if self.tag(c) == "feGaussianBlur")
            r = (nums(q.get("stdDeviation")) or [0])[0] * k
            L = [s for s in ([out] if not isinstance(out, Group) else []) + ([x for x in self.every(out)] if isinstance(out, Group) else [])]
            for s in L:
                if isinstance(s, Shape):
                    s.blur = r
                else:
                    self.notes["filtres (flou, ombre…) laissés de côté"] += 1
            return
        drop = self.shadow(e, k)
        if drop:
            L = [out] if not isinstance(out, Group) else list(self.every(out))
            (L[0] if len(L) == 1 and not isinstance(L[0], Picture) else out).shadow = drop
            if isinstance(out, Picture):
                self.notes["ombres d'image, laissées de côté"] += 1
            return
        self.notes["filtres (flou, ombre…) laissés de côté"] += 1

    def shadow(self, e, k):
        """L'ombre portée de Figma, d'Illustrator ou d'Inkscape : un décalage, un flou, une couleur. La première s'il y en a plusieurs"""
        num = lambda q, n, d=0.0: (nums(q.get(n)) or [d])[0]
        rgb, al, x, y, r, seen = (0.0, 0.0, 0.0), 1.0, 0.0, 0.0, 0.0, False
        for q in e:
            t = self.tag(q)
            st = self.style(q, {}, [])[0] if t in {"feFlood", "feDropShadow"} else {}
            if t == "feDropShadow" or t == "feFlood" and self.ratio(st.get("flood-opacity")) > 0:
                c = color(st.get("flood-color", "black"))
                rgb, al = (c[:3] if c else rgb), self.ratio(st.get("flood-opacity"))
            if t == "feDropShadow":
                return num(q, "dx", 2) * k, num(q, "dy", 2) * k, num(q, "stdDeviation", 2) * k, rgb, al
            if t in {"feTurbulence", "feImage", "feDisplacementMap", "feConvolveMatrix", "feDiffuseLighting", "feSpecularLighting"} or t == "feComposite" and q.get("operator") == "arithmetic":
                return None                             # une matière, un relief ou une ombre à l'intérieur : pas ce que fait notre ombre
            if t == "feOffset":
                if seen:                                # une deuxième ombre
                    self.notes["ombres multiples : la première seulement"] += 1
                    break
                x, y, seen = num(q, "dx") * k, num(q, "dy") * k, True
            elif t == "feGaussianBlur":
                r = num(q, "stdDeviation") * k
            elif t == "feColorMatrix" and seen:
                v = nums(q.get("values"))
                if len(v) == 20:
                    rgb, al = (v[4], v[9], v[14]), v[18]
        return (x, y, r, rgb, al) if seen else None

    @staticmethod
    def every(g):
        from .shapes2d import shapes_of
        return shapes_of(g)
