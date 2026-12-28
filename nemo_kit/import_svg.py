"""Lire un SVG : groupes, tracés, formes, transformations, feuilles de style, dégradés, découpes, symboles, textes et images.
Seul le contenu du fichier est lu : aucun script, aucune adresse web, et les images liées doivent être à côté du SVG."""
import base64
import gzip
import math
import os
import re
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from .shapes2d import IDENT, Doc, Grad, Group, Path, Picture, Shape, Words, bounds, det, mul
from .shapes_motif import repeat
from .svg_habits import Looks
from .svg_lu import INK, NUM, XLINK, color, decl, fits, length, matrix, nums, path, sheet

MAX, DEEP, NODES = 120 << 20, 80, 200000
INHERIT = {"fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "stroke-dasharray", "stroke-dashoffset", "color",
           "visibility", "clip-rule", "font-family", "font-size", "font-weight", "font-style", "text-anchor", "letter-spacing"}
OWN = {"opacity", "display", "clip-path", "mask", "filter", "mix-blend-mode", "stop-color", "stop-opacity", "transform", "font", "marker-start", "marker-mid", "marker-end", "marker", "flood-color", "flood-opacity", "text-decoration", "vector-effect"}
WORDS = {"path": "Tracé", "rect": "Rectangle", "circle": "Ellipse", "ellipse": "Ellipse", "line": "Ligne", "polyline": "Ligne", "polygon": "Polygone", "image": "Image", "text": "Texte", "g": "Groupe", "svg": "Groupe", "use": "Symbole", "a": "Groupe"}


class Reader(Looks):
    def __init__(self, data, base="", store=None):
        if data[:2] == b"\x1f\x8b":
            import io
            data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(MAX + 1)
        if len(data) > MAX:
            raise ValueError("Ce SVG est trop volumineux")
        try:
            self.root = ET.fromstring(data)
        except ET.ParseError as e:
            raise ValueError(f"SVG illisible : {e}") from None
        self.base, self.store, self.notes, self.count, self.inside = base, store, Counter(), 0, 0
        if self.tag(self.root) != "svg":
            raise ValueError("Ce fichier n'est pas un SVG")
        self.ids, css = {}, []
        for e in self.root.iter():
            if e.get("id"):
                self.ids.setdefault(e.get("id"), e)
            if self.tag(e) == "style":
                css.append("".join(e.itertext()))
        self.css = sheet("\n".join(css)[:4 << 20])
        self.grads, self.sorted = {}, None

    @staticmethod
    def tag(e):
        return e.tag.rpartition("}")[2] if isinstance(e.tag, str) else ""

    def href(self, e):
        return e.get(XLINK) or e.get("href") or ""

    def link(self, s):
        m = re.search(r"#([^)'\"]+)", s or "")
        return self.ids.get(m[1]) if m else None

    def rules(self, tag, ident, classes):
        """Les règles qui peuvent aller à cet élément, dans l'ordre : dans une grande feuille, les essayer toutes prendrait des minutes"""
        if self.sorted is None:
            self.sorted = {}
            for q in self.css:
                k = re.search(r"[#.][^#.]+", q[2][-1])
                self.sorted.setdefault(k[0] if k else re.match(r"[\w-]*", q[2][-1])[0], []).append(q)
        L = [self.sorted[k] for k in (tag, "", f"#{ident}", *("." + c for c in classes)) if k in self.sorted]
        return L[0] if len(L) == 1 else sorted((q for K in L for q in K), key=lambda q: q[:2])

    def style(self, e, up, trail):
        """Style calculé : hérité, attributs, feuille de style, puis attribut style"""
        s = {k: v for k, v in up.items() if k in INHERIT}
        for k, v in e.attrib.items():
            if k in INHERIT or k in OWN:
                s[k] = v
        me = (self.tag(e), e.get("id"), set((e.get("class") or "").split()))
        for _w, _i, P, d in self.rules(*me):
            if fits(P[-1], *me):
                rest, i = P[:-1], len(trail) - 1
                while rest and i >= 0:
                    if fits(rest[-1], *trail[i]):
                        rest = rest[:-1]
                    i -= 1
                if not rest:
                    s.update(d)
        s.update(decl(e.get("style")))
        for k in [k for k, v in s.items() if v == "inherit"]:
            s[k] = up.get(k, "")
        f = s.get("font")
        if f:                                           # raccourci : style graisse taille/interligne famille
            m = re.match(rf"(.*?)({NUM}(?:px|pt|em|%)?)(?:/\S+)?\s+(.+)", f)
            if m:
                s["font-size"], s["font-family"] = m[2], m[3]
                s["font-weight"], s["font-style"] = "bold" if "bold" in m[1] or re.search(r"[6-9]00", m[1]) else "normal", "italic" if "italic" in m[1] else "normal"
            del s["font"]
        em = length(up.get("font-size"), 16, 16, 16)
        s["font-size"] = str(length(s.get("font-size"), em, em, em))
        return s, me

    def name(self, e):
        n = e.get(INK + "label") or e.get("data-name")
        if not n and e.get("id"):
            n = re.sub(r"_x([0-9A-Fa-f]{2,4})_", lambda m: chr(int(m[1], 16)), e.get("id"))        # Illustrator code ainsi les caractères interdits
            n = re.sub(r"_\d+_$", "", n).replace("_", " ").strip()
        if not n:
            t = next((c for c in e if self.tag(c) == "title"), None)
            n = "".join(t.itertext()).strip()[:60] if t is not None else ""
        return n

    # -------- peinture
    def paint(self, s, st, box, m, a=1.0):
        """→ (couleur, Grad ou None, opacité)"""
        s = (s or "").strip()
        now = color(st.get("color", "black")) or ((0, 0, 0), 1)
        if s in ("", "none"):
            return None, a
        if s.startswith("url("):
            e = self.link(s)
            t = self.tag(e) if e is not None else ""
            if t in ("linearGradient", "radialGradient"):
                g = self.grad(e, box, m)
                if isinstance(g, tuple):
                    return g[0], a * g[1]
                return g, a
            if t == "pattern":                          # posé à part par tiles()
                return None, a
            rest = s[s.find(")") + 1:].strip()
            return self.paint(rest, st, box, m, a) if rest else (None, a)
        if s.startswith("context-"):
            return None, a
        q = color(s, now[0])
        return (q[0], a * q[1]) if q else ((0.0, 0.0, 0.0), a)

    def grad(self, e, box, m):
        """→ Grad, ((couleur), opacité) pour un dégradé d'une seule étape, ou None"""
        chain, seen = [], set()
        while e is not None and id(e) not in seen and len(chain) < 20:
            seen.add(id(e))
            chain.append(e)
            e = self.link(self.href(e)) if self.href(e).startswith("#") else None
        get = lambda k, d=None: next((c.get(k) for c in chain if c.get(k) is not None), d)
        stops, low = [], 0.0
        for q in next(([x for x in c if self.tag(x) == "stop"] for c in chain if any(self.tag(x) == "stop" for x in c)), []):
            st, _me = self.style(q, {}, [])
            v = str(q.get("offset", "0")).strip()
            low = max(low, min(1.0, (nums(v) or [0])[0] / (100 if v.endswith("%") else 1)))
            c = color(st.get("stop-color", "black"), (color(st.get("color")) or ((0, 0, 0), 1))[0]) or ((0, 0, 0), 1)
            o = st.get("stop-opacity", "1")
            stops.append((low, c[0], c[1] * (nums(o) or [1])[0] / (100 if o.endswith("%") else 1)))
        if not stops:
            return None
        radial, user = self.tag(chain[0]) == "radialGradient", get("gradientUnits") == "userSpaceOnUse"
        x0, y0, x1, y1 = box
        W, H = (self.w, self.h) if user else (1, 1)
        L = lambda k, d, whole: length(get(k, d), whole)
        M = m if user else mul(m, (max(x1 - x0, 1e-6), 0, 0, max(y1 - y0, 1e-6), x0, y0))
        M = mul(M, matrix(get("gradientTransform")))
        f, r0 = (0.0, 0.0), 0.0
        if radial:
            cx, cy, r = L("cx", "50%", W), L("cy", "50%", H), L("r", "50%", math.sqrt((W * W + H * H) / 2))
            if r <= 0:
                return stops[-1][1], stops[-1][2]
            f = (L("fx", str(cx), W) - cx) / r, (L("fy", str(cy), H) - cy) / r
            k = math.hypot(*f)
            if k > .99:
                f = f[0] / k * .99, f[1] / k * .99
            r0 = L("fr", "0", W) / r
            if r0 and k > .01:
                self.notes["dégradés radiaux à deux cercles, approchés"] += 1
            M = mul(M, (r, 0, 0, r, cx, cy))
        else:
            ax, ay, bx, by = L("x1", "0%", W), L("y1", "0%", H), L("x2", "100%", W), L("y2", "0%", H)
            dx, dy = bx - ax, by - ay
            if abs(dx) + abs(dy) < 1e-9:
                return stops[-1][1], stops[-1][2]
            M = mul(M, (dx, dy, -dy, dx, ax, ay))
        if len(stops) == 1:
            return stops[0][1], stops[0][2]
        return Grad(radial, stops, M, get("spreadMethod", "pad"), f, min(r0, .99))

    # -------- éléments
    def outline(self, e, m, st):
        """Tracés d'une forme, ou None"""
        t, P = self.tag(e), Path(m)
        w, h, em = self.w, self.h, float(st["font-size"])
        L = lambda k, whole: length(e.get(k), whole, em)
        if t == "path":
            return path(e.get("d") or "", m)
        if t == "rect":
            rx, ry = e.get("rx"), e.get("ry")
            rx, ry = rx if rx not in (None, "auto") else ry, ry if ry not in (None, "auto") else rx
            a, b = L("width", w), L("height", h)
            if a > 0 and b > 0:
                P.rect(L("x", w), L("y", h), a, b, length(rx, w, em), length(ry, h, em))
        elif t in ("circle", "ellipse"):
            d = math.sqrt((w * w + h * h) / 2)
            rx, ry = (L("r", d),) * 2 if t == "circle" else (length(e.get("rx") or e.get("ry"), w, em), length(e.get("ry") or e.get("rx"), h, em))
            if rx > 0 and ry > 0:
                P.oval(L("cx", w), L("cy", h), rx, ry)
        elif t == "line":
            P.move(L("x1", w), L("y1", h))
            P.line(L("x2", w), L("y2", h))
        elif t in ("polyline", "polygon"):
            v = nums(e.get("points"))
            for i in range(0, len(v) - 1, 2):
                (P.line if i else P.move)(v[i], v[i + 1])
            if t == "polygon":
                P.close()
        else:
            return None
        return P.done()

    def shape(self, e, st, m):
        subs = self.outline(e, m, st)
        if not subs:
            return None
        box = bounds(self.outline(e, IDENT, st)) if "url(" in st.get("fill", "") + st.get("stroke", "") else (0, 0, 1, 1)
        fill, fa = self.paint(st.get("fill", "black"), st, box, m, self.ratio(st.get("fill-opacity")))
        line, la = self.paint(st.get("stroke"), st, box, m, self.ratio(st.get("stroke-opacity")))
        if self.tag(e) == "line":
            fill = None
        k = math.sqrt(abs(det(m)))
        if st.get("vector-effect") == "non-scaling-stroke":
            k = 1.0
        elif line is not None and abs(math.hypot(*m[:2]) - math.hypot(*m[2:4])) > .02 * k:
            self.notes["contours étirés dans un seul sens, ramenés à une épaisseur moyenne"] += 1
        w = length(st.get("stroke-width", "1"), math.sqrt((self.w ** 2 + self.h ** 2) / 2), float(st["font-size"])) * k
        dash = st.get("stroke-dasharray", "none")
        if any(st.get(q, "none") not in ("none", "") for q in ("marker", "marker-start", "marker-mid", "marker-end")) and line is not None:
            self.notes["pointes de flèche (marker), laissées de côté"] += 1
        out = Shape(self.name(e) or WORDS[self.tag(e)], subs, fill, line, w, "evenodd" if st.get("fill-rule") == "evenodd" else "nonzero",
                     {"round": 0, "square": 2}.get(st.get("stroke-linecap"), 1), {"round": 0, "bevel": 2}.get(st.get("stroke-linejoin"), 1), (nums(st.get("stroke-miterlimit")) or [4])[0],
                     () if dash in ("none", "") else tuple(v * k for v in nums(dash)), length(st.get("stroke-dashoffset")) * k, fa, la)
        q = self.link(st.get("fill")) if st.get("fill", "").startswith("url(") else None
        if q is not None and self.tag(q) == "pattern":
            g = self.tiles(q, subs, box, m, out)
            if g:
                return Group(out.name, [g, out] if line is not None else [g])
        return out

    def tiles(self, e, subs, box, m, shape):
        """Motif répété, découpé par la forme"""
        chain, seen = [], set()
        while e is not None and id(e) not in seen and len(chain) < 10:
            seen.add(id(e))
            chain.append(e)
            e = self.link(self.href(e)) if self.href(e).startswith("#") else None
        get = lambda k, d=None: next((c.get(k) for c in chain if c.get(k) is not None), d)
        x0, y0, x1, y1 = box
        user = get("patternUnits") == "userSpaceOnUse"
        L = lambda k, whole: length(get(k), whole)
        x, y, w, h = (L("x", self.w), L("y", self.h), L("width", self.w), L("height", self.h)) if user else (x0 + L("x", 1) * (x1 - x0), y0 + L("y", 1) * (y1 - y0), L("width", 1) * (x1 - x0), L("height", 1) * (y1 - y0))
        body = next((c for c in chain if len(c)), None)
        M = mul(m, matrix(get("patternTransform")))
        from .shapes2d import inverse
        back = inverse(M)
        if w <= 0 or h <= 0 or body is None or back is None or self.inside > 2:
            return None
        self.inside += 1
        inner = IDENT
        if get("viewBox"):
            inner = self.view(body, w, h)
        elif get("patternContentUnits") == "objectBoundingBox":
            inner = (x1 - x0, 0, 0, y1 - y0, 0, 0)
        st, me = self.style(body, {"fill": "black", "font-size": "16"}, [])
        one = Group("", [q for q in (self.item(c, st, inner, [me], 1) for c in body) if q is not None])
        self.inside -= 1
        return repeat(shape, subs, one, (x, y, w, h), M, self.notes)

    @staticmethod
    def ratio(s, d=1.0):
        v = nums(s)
        return min(1.0, max(0.0, v[0] / (100 if str(s).strip().endswith("%") else 1))) if v else d

    def picture(self, e, m):
        s = self.href(e)
        data = p = None
        if s.startswith("data:"):
            head, _, body = s.partition(",")
            try:
                data = base64.b64decode(re.sub(r"\s", "", urllib.parse.unquote(body))) if ";base64" in head else urllib.parse.unquote_to_bytes(body)
            except ValueError:
                data = None
        elif s and not re.match(r"[a-zA-Z][\w+.-]*:|//", s) and self.base:
            p = os.path.realpath(os.path.join(self.base, urllib.parse.unquote(s)))
            if not p.startswith(os.path.realpath(self.base) + os.sep) or not os.path.isfile(p):
                p = None
        if data is not None and self.store:
            p, size = self.store.bytes(data, self.name(e) or "image")
        elif p:
            from .pixels import size_of
            size = size_of(p)
        else:
            size = None
        if not p or not size or not size[0] or not size[1]:
            self.notes["images introuvables, sur le web ou illisibles"] += 1
            return None
        W, H = size
        x, y = length(e.get("x"), self.w), length(e.get("y"), self.h)
        w, h = length(e.get("width"), self.w), length(e.get("height"), self.h)
        w, h = w or (h * W / H if h else W), h or (w * H / W if w else H)
        fit = (e.get("preserveAspectRatio") or "xMidYMid").split()
        g = None
        if fit[0] != "none":
            k = (max if "slice" in fit else min)(w / W, h / H)
            nx, ny = (w - W * k) * {"xMin": 0, "xMax": 1}.get(fit[0][:4], .5), (h - H * k) * {"YMin": 0, "YMax": 1}.get(fit[0][4:], .5)
            if "slice" in fit and (nx < -.01 or ny < -.01):
                q = Path(m)
                q.rect(x, y, w, h)
                g = q.done()
            x, y, w, h = x + nx, y + ny, W * k, H * k
        pic = Picture(self.name(e) or "Image", mul(m, (w, 0, 0, h, x, y)), p, (W, H))
        return Group(pic.name, [pic], clip=[Shape("", g, (1, 1, 1))]) if g else pic

    def text(self, e, st, m, trail):
        """Un calque de texte par morceau placé"""
        out, pen, cur = [], [length((e.get("x") or "0").replace(",", " ").split()[0], self.w), length((e.get("y") or "0").replace(",", " ").split()[0], self.h)], [None]
        box = (0, 0, 1, 1)

        def put(s, st, pre):
            s = s if pre else re.sub(r"\s+", " ", s)
            if not s.strip() and (cur[0] is None or not s):
                return
            size = float(st["font-size"])
            weight = st.get("font-weight", "400")
            fill, a = self.paint(st.get("fill", "black"), st, box, m, self.ratio(st.get("fill-opacity")))
            line, _la = self.paint(st.get("stroke"), st, box, m)
            q = Words("", s if pre or cur[0] else s.lstrip(), mul(m, (1, 0, 0, 1, *pen)), size, fill, st.get("font-family", ""), weight in ("bold", "bolder") or (nums(weight) or [0])[0] >= 600, st.get("font-style") in ("italic", "oblique"),
                      st.get("text-anchor", "start"), a, line=line, width=length(st.get("stroke-width", "1")) * math.sqrt(abs(det(m))), track=length(st.get("letter-spacing"), 0, size))
            same = lambda p: (p.size, p.fill, p.family, p.bold, p.italic, p.m, p.opacity) == (q.size, q.fill, q.family, q.bold, q.italic, q.m, q.opacity)
            if cur[0] is not None and same(cur[0]):
                cur[0].body += q.body
            else:
                if cur[0] is not None and cur[0].m == q.m:         # suite de ligne d'un autre style : place estimée
                    w = len(cur[0].body) * cur[0].size * .52
                    self.notes["textes de plusieurs styles sur une ligne, à recaler"] += 1
                    pen[0] += w
                    q.m = mul(m, (1, 0, 0, 1, *pen))
                out.append(q)
                cur[0] = q

        def walk(x, st, trail, pre, deep=0):
            if x.text:
                put(x.text, st, pre)
            for c in x:
                t = self.tag(c)
                if t in ("tspan", "textPath", "a") and deep < 20:
                    s2, me = self.style(c, st, trail)
                    if t == "textPath":
                        self.notes["textes le long d'un tracé, remis droits"] += 1
                    for i, k in enumerate(("x", "y")):
                        v = (c.get(k) or "").replace(",", " ").split()
                        if v:
                            pen[i] = length(v[0], (self.w, self.h)[i], float(s2["font-size"]))
                            cur[0] = None
                            if len(v) > 2:
                                self.notes["textes espacés lettre par lettre, remis à l'espacement normal"] += 1
                        v = (c.get("d" + k) or "").replace(",", " ").split()
                        if v and (nums(v[0]) or [0])[0]:
                            pen[i] += length(v[0], 0, float(s2["font-size"]))
                            cur[0] = None
                    if s2.get("display") != "none":
                        walk(c, s2, trail + [me], pre, deep + 1)
                if c.tail:
                    put(c.tail, st, pre)
        walk(e, st, trail, e.get("{http://www.w3.org/XML/1998/namespace}space") == "preserve" or "pre" in st.get("white-space", ""))
        for q in out:
            q.body = q.body.rstrip()
        out = [q for q in out if q.body]
        n = self.name(e)
        if len(out) == 1:
            out[0].name = n
            return out[0]
        return Group(n or "Texte", out) if out else None

    def view(self, e, w, h):
        """Repère du viewBox dans un cadre de w × h"""
        v = nums(e.get("viewBox"))
        if len(v) != 4 or v[2] <= 0 or v[3] <= 0:
            return IDENT
        fit = (e.get("preserveAspectRatio") or "xMidYMid").split()
        kx, ky = w / v[2], h / v[3]
        if fit[0] == "none":
            return kx, 0, 0, ky, -v[0] * kx, -v[1] * ky
        k = (max if "slice" in fit else min)(kx, ky)
        ox, oy = (w - v[2] * k) * {"xMin": 0, "xMax": 1}.get(fit[0][:4], .5), (h - v[3] * k) * {"YMin": 0, "YMax": 1}.get(fit[0][4:], .5)
        return k, 0, 0, k, ox - v[0] * k, oy - v[1] * k

    def item(self, e, up, m, trail, deep=0, used=False):
        t = self.tag(e)
        self.count += 1
        if t not in WORDS and t not in ("switch", "symbol") or deep > DEEP or self.count > NODES:
            if t == "foreignObject":
                self.notes["blocs HTML (foreignObject), laissés de côté"] += 1
            return None
        st, me = self.style(e, up, trail)
        if st.get("display") == "none" and t != "g" or t == "symbol" and not used:          # un symbole ne se voit que là où on s'en sert
            return None
        m, trail, out = mul(m, matrix(st.get("transform"))), trail + [me], None
        seen = st.get("visibility", "visible") == "visible"
        if t in ("g", "a", "switch", "svg", "symbol"):
            out = Group(self.name(e) if t != "switch" else "", keep=bool(self.name(e)) and t == "g")
            if t in ("svg", "symbol"):
                w, h = length(e.get("width", "100%"), self.w), length(e.get("height", "100%"), self.h)
                m = mul(m, mul((1, 0, 0, 1, length(e.get("x"), self.w), length(e.get("y"), self.h)), self.view(e, w, h)))
            for c in e:
                q = self.item(c, st, m, trail, deep + 1)
                if q is not None:
                    out.kids.append(q)
                    if t == "switch":
                        break
        elif t == "use":
            r = self.link(self.href(e))
            if r is None or r is e or any(q[1] and q[1] == r.get("id") for q in trail[:-1]):
                return None
            n = mul(m, (1, 0, 0, 1, length(e.get("x"), self.w), length(e.get("y"), self.h)))
            if self.tag(r) in ("symbol", "svg") and e.get("width"):
                r = ET.Element(r.tag, {**r.attrib, "width": e.get("width"), "height": e.get("height", "100%")})
                r.extend(self.link(self.href(e)))
            q = self.item(r, st, n, trail + [("", r.get("id"), set())], deep + 1, True)
            if q is not None:
                out = q if not self.name(e) and st.get("opacity", "1") == "1" else Group(self.name(e) or q.name, [q])
        elif t == "text":
            out = self.text(e, st, m, trail) if seen else None
        elif t == "image":
            out = self.picture(e, m) if seen else None
        elif seen:
            out = self.shape(e, st, m)
        if out is None:
            return None
        return self.dress(out, st, m, up, trail, deep)

    def read(self, name):
        e = self.root
        v = nums(e.get("viewBox"))
        if len(v) != 4 or v[2] <= 0 or v[3] <= 0:
            v = None
        W, H = e.get("width"), e.get("height")
        w = length(W) if W and "%" not in W else 0
        h = length(H) if H and "%" not in H else 0
        if v:
            w, h = w or (h * v[2] / v[3] if h else v[2]), h or (w * v[3] / v[2] if w else v[3])
        self.w, self.h = w or 300, h or 150
        m = self.view(e, self.w, self.h)
        W0, H0 = self.w, self.h
        if v:                                           # les pourcentages se comptent dans le viewBox
            self.w, self.h = v[2], v[3]
        st, me = self.style(e, {"fill": "black", "font-size": "16"}, [])
        root = Group(name, keep=True)
        for c in e:
            q = self.item(c, st, m, [me])
            if q is not None:
                root.kids.append(q)
        while len(root.kids) == 1 and isinstance(root.kids[0], Group) and not root.kids[0].keep and root.kids[0].clip is None and root.kids[0].luma is None and root.kids[0].mode == "NORMAL" and root.kids[0].opacity == 1 and not root.kids[0].hidden:
            root.kids = root.kids[0].kids
        if self.count > NODES:
            self.notes["éléments au-delà de la limite, laissés de côté"] += self.count - NODES
        return Doc(name, W0, H0, root, self.notes)


def read(path, store=None):
    """store (pixels.Store) range les images incluses dans le SVG"""
    if os.path.getsize(path) > MAX:
        raise ValueError("Ce SVG est trop volumineux")
    with open(path, "rb") as f:
        data = f.read()
    return Reader(data, os.path.dirname(os.path.abspath(path)), store).read(os.path.splitext(os.path.basename(path))[0])
