"""Les mots d'un SVG : nombres, longueurs, matrices, couleurs, tracés, feuille de style"""
import math
import re
from .shapes2d import IDENT, Path, mul

XLINK, INK = "{http://www.w3.org/1999/xlink}href", "{http://www.inkscape.org/namespaces/inkscape}"
NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
UNITS = {"": 1, "px": 1, "pt": 4 / 3, "pc": 16, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96, "em": 16, "rem": 16, "ex": 8, "q": 96 / 101.6}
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


MODES = {"multiply": "MULTIPLY", "screen": "SCREEN", "plus-lighter": "ADD", "color-dodge": "COLOR_DODGE", "color-burn": "COLOR_BURN", "overlay": "OVERLAY", "darken": "DARKEN", "lighten": "LIGHTEN", "hard-light": "HARD_LIGHT",
         "soft-light": "SOFT_LIGHT", "difference": "DIFFERENCE", "exclusion": "EXCLUSION", "hue": "HUE", "saturation": "SATURATION", "color": "COLOR", "luminosity": "LUMINOSITY"}
