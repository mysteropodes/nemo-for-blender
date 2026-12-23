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
from .shapes2d import IDENT, Doc, Grad, Group, Path, Picture, Shape, Words, at, bounds, det, frame, mul, repeat

MAX, DEEP, NODES = 120 << 20, 80, 200000
XLINK, INK = "{http://www.w3.org/1999/xlink}href", "{http://www.inkscape.org/namespaces/inkscape}"
NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
UNITS = {"": 1, "px": 1, "pt": 4 / 3, "pc": 16, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96, "em": 16, "rem": 16, "ex": 8, "q": 96 / 101.6}
INHERIT = {"fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity", "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "stroke-dasharray", "stroke-dashoffset", "color",
           "visibility", "clip-rule", "font-family", "font-size", "font-weight", "font-style", "text-anchor", "letter-spacing"}
OWN = {"opacity", "display", "clip-path", "mask", "filter", "mix-blend-mode", "stop-color", "stop-opacity", "transform", "font", "marker-start", "marker-mid", "marker-end", "marker", "flood-color", "flood-opacity", "text-decoration", "vector-effect"}
MODES = {"multiply": "MULTIPLY", "screen": "SCREEN", "plus-lighter": "ADD", "color-dodge": "COLOR_DODGE", "color-burn": "COLOR_BURN", "overlay": "OVERLAY", "darken": "DARKEN", "lighten": "LIGHTEN", "hard-light": "HARD_LIGHT",
         "soft-light": "SOFT_LIGHT", "difference": "DIFFERENCE", "exclusion": "EXCLUSION", "hue": "HUE", "saturation": "SATURATION", "color": "COLOR", "luminosity": "LUMINOSITY"}
COLORS = {k: v for k, v in (q.split(":") for q in """aliceblue:f0f8ff antiquewhite:faebd7 aqua:00ffff aquamarine:7fffd4 azure:f0ffff beige:f5f5dc bisque:ffe4c4 black:000000 blanchedalmond:ffebcd blue:0000ff blueviolet:8a2be2 brown:a52a2a
burlywood:deb887 cadetblue:5f9ea0 chartreuse:7fff00 chocolate:d2691e coral:ff7f50 cornflowerblue:6495ed cornsilk:fff8dc crimson:dc143c cyan:00ffff darkblue:00008b darkcyan:008b8b darkgoldenrod:b8860b darkgray:a9a9a9 darkgreen:006400
darkgrey:a9a9a9 darkkhaki:bdb76b darkmagenta:8b008b darkolivegreen:556b2f darkorange:ff8c00 darkorchid:9932cc darkred:8b0000 darksalmon:e9967a darkseagreen:8fbc8f darkslateblue:483d8b darkslategray:2f4f4f darkslategrey:2f4f4f
darkturquoise:00ced1 darkviolet:9400d3 deeppink:ff1493 deepskyblue:00bfff dimgray:696969 dimgrey:696969 dodgerblue:1e90ff firebrick:b22222 floralwhite:fffaf0 forestgreen:228b22 fuchsia:ff00ff gainsboro:dcdcdc ghostwhite:f8f8ff
gold:ffd700 goldenrod:daa520 gray:808080 grey:808080 green:008000 greenyellow:adff2f honeydew:f0fff0 hotpink:ff69b4 indianred:cd5c5c indigo:4b0082 ivory:fffff0 khaki:f0e68c lavender:e6e6fa lavenderblush:fff0f5 lawngreen:7cfc00
lemonchiffon:fffacd lightblue:add8e6 lightcoral:f08080 lightcyan:e0ffff lightgoldenrodyellow:fafad2 lightgray:d3d3d3 lightgreen:90ee90 lightgrey:d3d3d3 lightpink:ffb6c1 lightsalmon:ffa07a lightseagreen:20b2aa lightskyblue:87cefa
lightslategray:778899 lightslategrey:778899 lightsteelblue:b0c4de lightyellow:ffffe0 lime:00ff00 limegreen:32cd32 linen:faf0e6 magenta:ff00ff maroon:800000 mediumaquamarine:66cdaa mediumblue:0000cd mediumorchid:ba55d3
mediumpurple:9370db mediumseagreen:3cb371 mediumslateblue:7b68ee mediumspringgreen:00fa9a mediumturquoise:48d1cc mediumvioletred:c71585 midnightblue:191970 mintcream:f5fffa mistyrose:ffe4e1 moccasin:ffe4b5 navajowhite:ffdead
navy:000080 oldlace:fdf5e6 olive:808000 olivedrab:6b8e23 orange:ffa500 orangered:ff4500 orchid:da70d6 palegoldenrod:eee8aa palegreen:98fb98 paleturquoise:afeeee palevioletred:db7093 papayawhip:ffefd5 peachpuff:ffdab9 peru:cd853f
pink:ffc0cb plum:dda0dd powderblue:b0e0e6 purple:800080 rebeccapurple:663399 red:ff0000 rosybrown:bc8f8f royalblue:4169e1 saddlebrown:8b4513 salmon:fa8072 sandybrown:f4a460 seagreen:2e8b57 seashell:fff5ee sienna:a0522d
silver:c0c0c0 skyblue:87ceeb slateblue:6a5acd slategray:708090 slategrey:708090 snow:fffafa springgreen:00ff7f steelblue:4682b4 tan:d2b48c teal:008080 thistle:d8bfd8 tomato:ff6347 turquoise:40e0d0 violet:ee82ee wheat:f5deb3
white:ffffff whitesmoke:f5f5f5 yellow:ffff00 yellowgreen:9acd32""".split())}
WORDS = {"path": "Tracé", "rect": "Rectangle", "circle": "Ellipse", "ellipse": "Ellipse", "line": "Ligne", "polyline": "Ligne", "polygon": "Polygone", "image": "Image", "text": "Texte", "g": "Groupe", "svg": "Groupe", "use": "Symbole", "a": "Groupe"}


def nums(s):
    return [float(v) for v in re.findall(NUM, s or "")]


def length(s, whole=0.0, em=16.0, default=0.0):
    m = re.match(rf"\s*({NUM})\s*([a-zA-Z%]*)", str(s if s is not None else ""))
    if not m:
        return default
    v, u = float(m[1]), m[2].lower()
    return v * whole / 100 if u == "%" else v * em if u == "em" else v * UNITS.get(u, 1)


def matrix(s):
    m = IDENT
    for k, a in re.findall(r"(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^)]*)\)", s or ""):
        v = nums(a)
        if not v:
            continue
        t = math.tan(math.radians(v[0]))
        if k == "matrix":
            n = tuple(v[:6]) if len(v) >= 6 else IDENT
        elif k == "translate":
            n = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif k == "scale":
            n = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif k == "rotate":
            c, s_ = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            n = (c, s_, -s_, c, 0, 0)
            if len(v) > 2:
                n = mul(mul((1, 0, 0, 1, v[1], v[2]), n), (1, 0, 0, 1, -v[1], -v[2]))
        else:
            n = (1, 0, t, 1, 0, 0) if k == "skewX" else (1, t, 0, 1, 0, 0)
        m = mul(m, n)
    return m


def color(s, now=(0, 0, 0)):
    """→ ((r, v, b), opacité) ou None"""
    s = (s or "").strip().lower()
    if s.startswith("#"):
        h = s[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        try:
            v = [int(h[i:i + 2], 16) / 255 for i in range(0, len(h), 2)]
        except ValueError:
            return None
        return (tuple(v[:3]), v[3] if len(v) > 3 else 1.0) if len(v) > 2 else None
    if s == "currentcolor":
        return now, 1.0
    if s == "transparent":
        return (0, 0, 0), 0.0
    m = re.match(r"(rgba?|hsla?)\(([^)]*)\)", s)
    if m:
        P = re.findall(rf"({NUM})(%|deg)?", m[2])
        if len(P) < 3:
            return None
        a = (float(P[3][0]) / (100 if P[3][1] == "%" else 1)) if len(P) > 3 else 1.0
        if m[1].startswith("rgb"):
            return tuple(min(1, max(0, float(v) / (100 if u == "%" else 255))) for v, u in P[:3]), a
        import colorsys
        return colorsys.hls_to_rgb(float(P[0][0]) / 360 % 1, min(1, float(P[2][0]) / 100), min(1, float(P[1][0]) / 100)), a
    h = COLORS.get(s)
    return (tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)), 1.0) if h else None


# ---------------------------------------------------------------- tracé
class Data:
    """L'attribut d, lu morceau par morceau : les drapeaux d'arc peuvent être collés aux nombres"""
    N, F, S = re.compile(NUM), re.compile("[01]"), re.compile(r"[\s,]*")

    def __init__(self, s):
        self.s, self.i = s, 0

    def skip(self):
        self.i = self.S.match(self.s, self.i).end()

    def num(self, flag=False):
        self.skip()
        m = (self.F if flag else self.N).match(self.s, self.i)
        if not m:
            raise ValueError
        self.i = m.end()
        return float(m[0])

    def more(self):
        self.skip()
        return bool(self.N.match(self.s, self.i))

    def word(self):
        self.skip()
        c = self.s[self.i:self.i + 1]
        self.i += 1
        return c


def path(d, m=IDENT):
    P, q, last, ctl = Path(m), Data(d), "", None
    try:
        while True:
            c = q.word()
            if not c or c not in "MmLlHhVvCcSsQqTtAaZz":
                break
            first = True
            while first or c not in "Zz" and q.more():
                k, rel = c.upper(), c.islower()
                x0, y0 = P.pen
                bx, by = (x0, y0) if rel else (0, 0)
                pt = lambda: (q.num() + bx, q.num() + by)
                now = None
                if k == "Z":
                    if P.cur:
                        P.close()
                elif k == "M":
                    a = pt()
                    P.move(*a) if first else P.line(*a)
                elif k == "L":
                    P.line(*pt())
                elif k == "H":
                    P.line(q.num() + bx, y0)
                elif k == "V":
                    P.line(x0, q.num() + by)
                elif k in "CS":
                    a = pt() if k == "C" else (2 * x0 - ctl[0], 2 * y0 - ctl[1]) if last in "CS" and ctl else (x0, y0)
                    b, e = pt(), pt()
                    P.curve(*a, *b, *e)
                    now = b
                elif k in "QT":
                    a = pt() if k == "Q" else (2 * x0 - ctl[0], 2 * y0 - ctl[1]) if last in "QT" and ctl else (x0, y0)
                    e = pt()
                    P.quad(*a, *e)
                    now = a
                elif k == "A":
                    rx, ry, t, big, way = q.num(), q.num(), q.num(), q.num(True), q.num(True)
                    P.arc(rx, ry, t, big, way, *pt())
                last, ctl, first = k, now, False
    except ValueError:
        pass                                            # tracé abîmé : on garde ce qui précède, comme les navigateurs
    return P.done()


# ---------------------------------------------------------------- feuille de style
def sheet(text):
    """[(précision, rang, [sélecteurs simples du plus loin au plus proche], {propriété: valeur})]"""
    out, text = [], re.sub(r"/\*.*?\*/|<!--|-->", "", text, flags=re.S)
    text = re.sub(r"@(?:import|charset|namespace)[^;]*;", "", text)
    text = re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", r"\1", text)
    text = re.sub(r"@[\w-]+[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", text)
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text)[:20000]:
        d = decl(body)
        for s in sel.split(","):
            P = s.replace(">", " ").split()
            if P and not re.search(r"[:\[+~]", s):
                out.append((sum(100 * p.count("#") + 10 * p.count(".") + bool(re.match(r"[a-zA-Z]", p)) for p in P), len(out), P, d))
    return sorted(out, key=lambda q: q[:2])


def decl(s):
    return {k.strip().lower(): v.replace("!important", "").strip() for k, _, v in (q.partition(":") for q in (s or "").split(";")) if v}


def fits(simple, tag, ident, classes):
    m = re.match(r"([\w-]+|\*)?", simple)
    return (not m[0] or m[0] in ("*", tag)) and all((v == ident) if k == "#" else (v in classes) for k, v in re.findall(r"([#.])([^#.]+)", simple[m.end():]))


# ---------------------------------------------------------------- lecture
class Reader:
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
        self.grads = {}

    @staticmethod
    def tag(e):
        return e.tag.rpartition("}")[2] if isinstance(e.tag, str) else ""

    def href(self, e):
        return e.get(XLINK) or e.get("href") or ""

    def link(self, s):
        m = re.search(r"#([^)'\"]+)", s or "")
        return self.ids.get(m[1]) if m else None

    def style(self, e, up, trail):
        """Style calculé : hérité, attributs, feuille de style, puis attribut style"""
        s = {k: v for k, v in up.items() if k in INHERIT}
        for k, v in e.attrib.items():
            if k in INHERIT or k in OWN:
                s[k] = v
        me = (self.tag(e), e.get("id"), set((e.get("class") or "").split()))
        for _w, _i, P, d in self.css:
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

    def item(self, e, up, m, trail, deep=0):
        t = self.tag(e)
        self.count += 1
        if t not in WORDS and t not in ("switch", "symbol") or deep > DEEP or self.count > NODES:
            if t == "foreignObject":
                self.notes["blocs HTML (foreignObject), laissés de côté"] += 1
            return None
        st, me = self.style(e, up, trail)
        if st.get("display") == "none" and t != "g":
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
            q = self.item(r, st, n, trail + [("", r.get("id"), set())], deep + 1)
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
