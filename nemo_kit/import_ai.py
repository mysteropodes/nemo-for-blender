"""Lire un fichier Illustrator (.ai enregistré avec son PDF) ou la première page d'un PDF : calques, groupes, tracés, dégradés, découpes, textes et images."""
import math
import os
import re
import struct
from collections import Counter
from contextlib import contextmanager
from copy import copy
import numpy as np
from . import icc
from .glyphs import Font
from .modes import pick
from .pdf import END, Lexer, Name, Op, Pdf, PdfError, Ref, Stream
from .shapes2d import IDENT, Doc, Grad, Group, Path, Picture, Shape, Words, at, bounds, det, inverse, is_rect, mul, repeat, shapes_of

MAX, STEPS, DEEP = 700 << 20, 6_000_000, 14
MODES = {"Normal": "NORMAL", "Compatible": "NORMAL", "Multiply": "MULTIPLY", "Screen": "SCREEN", "Overlay": "OVERLAY", "Darken": "DARKEN", "Lighten": "LIGHTEN", "ColorDodge": "COLOR_DODGE", "ColorBurn": "COLOR_BURN", "HardLight": "HARD_LIGHT",
         "SoftLight": "SOFT_LIGHT", "Difference": "DIFFERENCE", "Exclusion": "EXCLUSION", "Hue": "HUE", "Saturation": "SATURATION", "Color": "COLOR", "Luminosity": "LUMINOSITY"}
OLD = "Ce fichier Illustrator n'a pas de contenu lisible hors d'Illustrator. L'ouvrir dans Illustrator, puis « Enregistrer sous » avec l'option « Créer un fichier compatible PDF »"


def text(b):
    if isinstance(b, bytes):
        return b[2:].decode("utf-16-be", "replace") if b[:2] == b"\xfe\xff" else b[3:].decode("utf-8", "replace") if b[:3] == b"\xef\xbb\xbf" else b.decode("latin-1")
    return str(b or "")


# ---------------------------------------------------------------- fonctions et couleurs
def calc(pdf, src):
    """Fonction de type 4 : la petite calculette à pile du PDF → fonction Python qui l'interprète"""
    lx = Lexer(src)

    def block(deep=0):
        out = []
        while (x := lx.next()) is not END and x != "}":
            if deep > 20 or len(out) > 5000:
                raise PdfError("fonction trop longue")
            out.append(block(deep + 1) if isinstance(x, Op) and x == "{" else x)
        return out
    while (x := lx.next()) is not END and x != "{":
        pass
    code = block()
    two = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b, "div": lambda a, b: a / b if b else 0, "idiv": lambda a, b: int(a / b) if b else 0, "mod": lambda a, b: math.fmod(a, b) if b else 0,
           "exp": lambda a, b: a ** b if a > 0 or b == int(b) and (a or b >= 0) else 0, "atan": lambda a, b: math.degrees(math.atan2(a, b)) % 360, "eq": lambda a, b: a == b, "ne": lambda a, b: a != b, "gt": lambda a, b: a > b, "ge": lambda a, b: a >= b,
           "lt": lambda a, b: a < b, "le": lambda a, b: a <= b, "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b, "bitshift": lambda a, b: a << min(b, 31) if b >= 0 else a >> -b}
    one = {"abs": abs, "neg": lambda a: -a, "ceiling": math.ceil, "floor": math.floor, "round": lambda a: math.floor(a + .5), "truncate": int, "sqrt": lambda a: math.sqrt(max(a, 0)), "sin": lambda a: math.sin(math.radians(a)), "cos": lambda a: math.cos(math.radians(a)),
           "ln": lambda a: math.log(a) if a > 0 else 0, "log": lambda a: math.log10(a) if a > 0 else 0, "cvi": int, "cvr": float, "not": lambda a: not a if isinstance(a, bool) else ~a}

    def run(code, st):
        for x in code:
            if not isinstance(x, Op):
                if isinstance(x, list):
                    st.append(x)
                else:
                    st.append(x)
            elif x in two:
                b, a = st.pop(), st.pop()
                st.append(two[x](a, b))
            elif x in one:
                st.append(one[x](st.pop()))
            elif x == "if":
                f, c = st.pop(), st.pop()
                if c:
                    run(f, st)
            elif x == "ifelse":
                g, f, c = st.pop(), st.pop(), st.pop()
                run(f if c else g, st)
            elif x == "pop":
                st.pop()
            elif x == "exch":
                st[-1], st[-2] = st[-2], st[-1]
            elif x == "dup":
                st.append(st[-1])
            elif x == "copy":
                n = int(st.pop())
                if 0 < n <= len(st):
                    st += st[-n:]
            elif x == "index":
                st.append(st[-1 - int(st.pop())])
            elif x == "roll":
                j, n = int(st.pop()), int(st.pop())
                if 0 < n <= len(st):
                    j %= n
                    st[-n:] = st[-j:] + st[-n:-j] if j else st[-n:]
            if len(st) > 200:
                raise PdfError("fonction trop longue")
    return lambda v: (st := list(v), run(code, st))[0]


class Func:
    def __init__(self, pdf, f, deep=0):
        f = pdf.get(f)
        d = f.d if isinstance(f, Stream) else f
        self.kind, self.dom, self.rng = d["FunctionType"], pdf.list(d["Domain"]), pdf.list(d.get("Range"))
        if deep > 6:
            raise PdfError("fonction trop imbriquée")
        if self.kind == 0:
            self.size, bits = pdf.list(d["Size"]), d["BitsPerSample"]
            n, total = len(self.rng) // 2, int(np.prod([float(s) for s in self.size]))
            raw = np.frombuffer(pdf.read(f), np.uint8)
            if total * n > 5e7:
                raise PdfError("fonction trop grande")
            if bits in (8, 16, 32):
                T = np.frombuffer(raw.tobytes()[:total * n * bits // 8], f">u{bits // 8}").astype(np.float64)
            else:
                b = np.unpackbits(raw)[:total * n * bits].reshape(-1, bits)
                T = b @ (2.0 ** np.arange(bits - 1, -1, -1))
            dec = np.array(pdf.list(d.get("Decode")) or self.rng, float).reshape(-1, 2)
            self.table = dec[:, 0] + T.reshape(total, n) / (2 ** bits - 1) * (dec[:, 1] - dec[:, 0])
            self.enc = pdf.list(d.get("Encode")) or [v for s in self.size for v in (0, s - 1)]
        elif self.kind == 2:
            self.c0, self.c1, self.n = pdf.list(d.get("C0")) or [0], pdf.list(d.get("C1")) or [1], pdf.get(d["N"])
        elif self.kind == 3:
            self.parts, self.cuts, self.enc = [Func(pdf, q, deep + 1) for q in pdf.get(d["Functions"])], pdf.list(d["Bounds"]), pdf.list(d["Encode"])
        elif self.kind == 4:
            self.run = calc(pdf, pdf.read(f))
        else:
            raise PdfError("fonction inconnue")

    def __call__(self, v):
        v = [min(max(x, a), b) for x, a, b in zip(v, self.dom[::2], self.dom[1::2])]
        if self.kind == 0:
            x = np.array([[(e0 + (x - a) / ((b - a) or 1) * (e1 - e0)) / max(s - 1, 1) for x, a, b, e0, e1, s in zip(v, self.dom[::2], self.dom[1::2], self.enc[::2], self.enc[1::2], self.size)]])
            k = len(self.size)                          # la première entrée varie le plus vite
            out = icc.grid(x[:, ::-1], self.table, tuple(self.size[::-1])) if k < 7 else self.table[:1]
            out = list(out[0])
        elif self.kind == 2:
            t = v[0] ** self.n if v[0] or self.n > 0 else 0
            out = [a + t * (b - a) for a, b in zip(self.c0, self.c1)]
        elif self.kind == 3:
            i = sum(1 for c in self.cuts if v[0] >= c)
            i = min(i, len(self.parts) - 1)
            B = [self.dom[0], *self.cuts, self.dom[1]]
            a, b, e0, e1 = B[i], B[i + 1], self.enc[2 * i], self.enc[2 * i + 1]
            out = self.parts[i]([e0 + (v[0] - a) / (b - a) * (e1 - e0) if b != a else e0])
        else:
            out = [float(q) for q in self.run(v) if not isinstance(q, list)]
        return [min(max(x, a), b) for x, a, b in zip(out, self.rng[::2], self.rng[1::2])] if self.rng else out

    def stops(self):
        """Positions où regarder un dégradé"""
        a, b = self.dom[:2]
        if self.kind == 2:
            return [a, b] if self.n == 1 else [a + (b - a) * i / 12 for i in range(13)]
        if self.kind == 3:
            out, B = [], [a, *self.cuts, b]
            for f, p, q in zip(self.parts, B, B[1:]):
                S = f.stops()
                lo, hi = S[0], S[-1]
                out += [p + (q - p) * (s - lo) / ((hi - lo) or 1) for s in S]          # un sens d'encodage inverse ne change que l'ordre
                out[-1:] = [q - (b - a) * 1e-5, q] if q != b else [q]
            return out
        return [a + (b - a) * i / 24 for i in range(25)]


class Space:
    """Espace de couleur : rgb(valeurs) → (r, v, b) ; many(m × n, valeurs brutes) → m × 3"""

    def __init__(self, pdf, cs, res, deep=0):
        cs = pdf.get(cs)
        if isinstance(cs, str) and cs not in ("DeviceGray", "DeviceRGB", "DeviceCMYK", "Pattern", "G", "RGB", "CMYK", "I"):
            cs = pdf.get(pdf.dict(res.get("ColorSpace")).get(cs)) or "DeviceGray"
        A = cs if isinstance(cs, list) else [cs]
        k = pdf.get(A[0])
        k = {"G": "DeviceGray", "RGB": "DeviceRGB", "CMYK": "DeviceCMYK", "I": "Indexed", "CalRGB": "DeviceRGB", "CalGray": "DeviceGray"}.get(k, k)
        if deep > 5:
            raise PdfError("couleur trop imbriquée")
        self.kind, self.base, self.f, self.profile, self.memo = k, None, None, None, {}
        self.n = {"DeviceGray": 1, "DeviceRGB": 3, "DeviceCMYK": 4, "Lab": 3, "Indexed": 1}.get(k, 1)
        self.top, self.none = 1.0, False
        if k == "ICCBased":
            s = pdf.get(A[1])
            self.n = pdf.get(s.d["N"])
            self.profile = icc.load(pdf.read(s))
            if self.profile is None or self.profile.n != self.n:
                self.profile, self.kind = None, {1: "DeviceGray", 3: "DeviceRGB", 4: "DeviceCMYK"}.get(self.n, "DeviceGray")
        elif k == "Indexed":
            self.base = Space(pdf, A[1], res, deep + 1)
            self.top = pdf.get(A[2])
            t = pdf.get(A[3])
            t = pdf.read(t) if isinstance(t, Stream) else t
            n = self.base.n
            t = np.frombuffer(t[:len(t) // n * n], np.uint8).reshape(-1, n) / 255
            if self.base.kind == "Lab":
                t = t * (100, 255, 255) - (0, 128, 128)
            self.table = self.base.many(t)
        elif k in ("Separation", "DeviceN"):
            names = pdf.get(A[1])
            self.n = len(names) if isinstance(names, list) else 1
            self.none = names == "None" or isinstance(names, list) and all(pdf.get(q) == "None" for q in names)
            self.base, self.f = Space(pdf, A[2], res, deep + 1), Func(pdf, A[3])
        elif k == "Pattern":
            self.base = Space(pdf, A[1], res, deep + 1) if len(A) > 1 else None

    def start(self):
        return [0.0] * (self.n - 1) + [1.0] if self.kind == "DeviceCMYK" else [1.0] * self.n if self.f else [0.0] * self.n

    def many(self, x):
        k = self.kind
        if self.profile:
            return self.profile(x)
        if k == "DeviceGray":
            return np.repeat(np.clip(x[:, :1], 0, 1), 3, 1)
        if k == "DeviceRGB":
            return np.clip(x, 0, 1)
        if k == "DeviceCMYK":
            return icc.cmyk(np.clip(x, 0, 1))
        if k == "Lab":
            return icc.lab(x)
        if k == "Indexed":
            return self.table[np.clip(x[:, 0].astype(np.int64), 0, len(self.table) - 1)]
        if self.f:
            if self.n == 1:                             # une seule encre : 256 valeurs suffisent
                T = self.base.many(np.array([self.f([i / 255]) for i in range(256)], float))
                return T[np.clip(np.round(x[:, 0] * 255), 0, 255).astype(np.int64)]
            U, back = np.unique(np.round(x * 32).astype(np.int16), axis=0, return_inverse=True)
            return self.base.many(np.array([self.f(list(u / 32)) for u in U], float))[back.reshape(-1)]
        return np.zeros((len(x), 3))

    def rgb(self, v):
        v = tuple([float(q) for q in v if isinstance(q, (int, float))][:self.n])
        if len(v) < self.n:
            v += (0.0,) * (self.n - len(v))
        if v not in self.memo:
            c = self.base.rgb(self.f(list(v))) if self.f else tuple(float(q) for q in self.many(np.array([v], float))[0])
            self.memo[v] = c
        return self.memo[v]


# ---------------------------------------------------------------- état graphique
class State:
    def __init__(self, ctm):
        self.ctm, self.ctx = ctm, ()
        self.fcs = self.lcs = None
        self.fill = self.line = (0.0, 0.0, 0.0)
        self.fa = self.la = 1.0
        self.width, self.cap, self.join, self.limit, self.dash, self.shift, self.mode = 1.0, 0, 0, 10.0, (), 0.0, "Normal"
        self.font, self.size, self.tc, self.tw, self.tz, self.tl, self.rise, self.tr = None, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0


class Tile:
    """Motif en attente d'une forme à remplir"""

    def __init__(self, s, m, color):
        self.s, self.m, self.color = s, m, color


class Reader:
    def __init__(self, pdf, notes, store):
        self.pdf, self.notes, self.store, self.steps = pdf, notes, store, 0
        self.fonts, self.spaces, self.images, self.last = {}, {}, {}, None
        self.off = self.hidden_layers()
        self.words, self.root, self.above, self.marks = [], None, (), []

    def hidden_layers(self):
        P = self.pdf
        oc = P.dict(P.dict(P.trailer.get("Root")).get("OCProperties"))
        d = P.dict(oc.get("D"))
        ids = lambda v: {r.n for r in (P.get(v) or []) if isinstance(r, Ref)}
        off = ids(d.get("OFF"))
        return (ids(oc.get("OCGs")) - ids(d.get("ON")) if P.get(d.get("BaseState")) == "OFF" else set()) | off

    def space(self, v, res):
        k = str(v) if isinstance(v, str) and not str(v).startswith("Device") else None
        key = (id(res), k) if k else repr(v) if isinstance(v, str) else id(v)
        if key not in self.spaces:
            try:
                self.spaces[key] = Space(self.pdf, v, res)
            except (PdfError, KeyError, IndexError, TypeError, ValueError, AttributeError):
                self.spaces[key] = Space(self.pdf, "DeviceGray", {})
                self.notes["couleurs illisibles, mises en gris"] += 1
        return self.spaces[key]

    # -------- sortie
    def up(self, ctx):
        """Le groupe où dessiner : calques du document d'abord, puis découpes. Un groupe déjà recouvert n'est jamais rouvert, l'ordre serait faux"""
        at = self.root
        for g in (*self.above, *(m for m in self.marks if m), *ctx):
            k = at.kids[-1] if at.kids else None
            if getattr(k, "model", None) is not g:
                k = copy(g)
                k.kids, k.model = list(g.kids), g
                at.kids.append(k)
            at = k
        return at

    def put(self, S, item):
        self.up(S.ctx).kids.append(item)
        return item

    @contextmanager
    def apart(self, root=None, above=()):
        """Dessiner ailleurs un moment : contenu d'un groupe, d'un masque, d'un motif"""
        keep = self.root, self.above, self.marks
        self.root, self.above, self.marks = root or self.root, above, []
        try:
            yield
        finally:
            self.root, self.above, self.marks = keep

    def shape(self, S, subs, rule, fill, line, name="Tracé"):
        if not subs or not fill and not line:
            return
        k = math.sqrt(abs(det(S.ctm)))
        F, L = S.fill if fill else None, S.line if line else None
        mode, why = pick(MODES.get(S.mode, "NORMAL"))
        if why:
            self.notes[why] += 1
        s = Shape(name, subs, None, None, max(S.width * k, .25), rule, (1, 0, 2)[S.cap if 0 <= S.cap < 3 else 0], (1, 0, 2)[S.join if 0 <= S.join < 3 else 0], S.limit, tuple(v * k for v in S.dash) if sum(S.dash) > 0 else (), S.shift * k, S.fa, S.la, mode=mode)
        if isinstance(L, Tile):
            L = L.color or (.5, .5, .5)
            self.notes["contours en motif, ramenés à une couleur unie"] += 1
        up = self.up(S.ctx)
        if isinstance(F, Tile):
            g = self.tiles(S, F, s)
            if g:
                g.mode, g.name = mode, name
                self.put(S, g)
            F = None
        s.fill, s.line = F, L
        if F is None and L is None:
            return
        p = up.kids[-1] if up.kids else None            # le contour dessiné juste après son fond, sur le même tracé : un seul calque
        if F is None and p is self.last and isinstance(p, Shape) and p.line is None and p.fill is not None and p.mode == mode and self.same(p.subs, subs):
            p.line, p.width, p.cap, p.join, p.limit, p.dash, p.shift, p.line_a = L, s.width, s.cap, s.join, s.limit, s.dash, s.shift, s.line_a
            return
        self.last = self.put(S, s)

    @staticmethod
    def same(A, B):
        return len(A) == len(B) and all(p[0] == q[0] and len(p[1]) == len(q[1]) and all(abs(x - y) < .02 for a, b in zip(p[1], q[1]) for x, y in zip(a, b)) for p, q in zip(A, B))

    def tiles(self, S, t, s):
        P, d = self.pdf, t.s.d
        b, sx, sy = P.list(d.get("BBox")), P.get(d.get("XStep")) or 0, P.get(d.get("YStep")) or 0
        M = mul(t.m, tuple(P.list(d.get("Matrix")) or IDENT))
        if len(b) < 4 or not sx or not sy or inverse(M) is None or self.deep > 3:
            return None
        one = Group("")
        q = State(IDENT)
        if t.color:
            q.fill = q.line = t.color
        with self.apart(one):
            self.run(P.read(t.s), P.dict(d.get("Resources")), q)
        g = repeat(s, s.subs, one, (b[0], b[1], b[2] - b[0], b[3] - b[1]), M, self.notes, (abs(sx), abs(sy)))
        return g

    # -------- dégradés
    def shading(self, sh, m, res):
        """→ Grad, ou couleur moyenne pour les sortes sans équivalent"""
        P = self.pdf
        sh = P.get(sh)
        d = sh.d if isinstance(sh, Stream) else sh
        cs, kind, f = self.space(d["ColorSpace"], res), P.get(d["ShadingType"]), P.get(d.get("Function"))
        F = [Func(P, q) for q in f] if isinstance(f, list) else [Func(P, f)] if f is not None else []
        color = lambda t: cs.rgb([v for q in F for v in q([t])] if F else [t])
        if kind not in (2, 3):
            self.notes["filets de dégradés et dégradés de forme libre, ramenés à une couleur moyenne"] += 1
            return self.mesh(sh, d, cs, F, color, m)
        c, dom = [float(v) for v in P.list(d["Coords"])], P.list(d.get("Domain")) or [0, 1]
        ext = [bool(v) for v in P.list(d.get("Extend"))] or [False, False]
        T = sorted({min(max(t, dom[0]), dom[1]) for q in F for t in q.stops()} | set(dom))
        C, i, room = [color(t) for t in T], 0, 40
        while i < len(T) - 1:                           # la conversion des couleurs n'est pas droite : des étapes en plus là où ça se voit
            t = (T[i] + T[i + 1]) / 2
            q = color(t)
            if room and T[i + 1] - T[i] > .02 * (dom[1] - dom[0]) and max(abs(a - (b + d) / 2) for a, b, d in zip(q, C[i], C[i + 1])) > .012:
                T.insert(i + 1, t)
                C.insert(i + 1, q)
                room -= 1
            else:
                i += 1
        stops = [((t - dom[0]) / ((dom[1] - dom[0]) or 1), q, 1.0) for t, q in zip(T, C)]
        clear = (not ext[0], not ext[1])
        if kind == 2:
            x0, y0, x1, y1 = c
            dx, dy = x1 - x0, y1 - y0
            if abs(dx) + abs(dy) < 1e-9:
                return stops[-1][1]
            return Grad(False, stops, mul(m, (dx, dy, -dy, dx, x0, y0)), clear=clear)
        x0, y0, r0, x1, y1, r1 = c
        if r0 > r1:
            x0, y0, r0, x1, y1, r1, clear = x1, y1, r1, x0, y0, r0, clear[::-1]
            stops = [(1 - t, q, a) for t, q, a in stops[::-1]]
        if r1 <= 0:
            return stops[-1][1]
        f = ((x0 - x1) / r1, (y0 - y1) / r1)
        k = math.hypot(*f)
        if k > .99:
            f = f[0] / k * .99, f[1] / k * .99
        if r0 / r1 > .001 and k > .01:
            self.notes["dégradés radiaux à deux cercles, approchés"] += 1
        return Grad(True, stops, mul(m, (r1, 0, 0, r1, x1, y1)), focal=f, inner=min(r0 / r1, .99), clear=(clear[0] and r0 > 0, clear[1]))

    def mesh(self, sh, d, cs, F, color, m):
        try:
            if not isinstance(sh, Stream):
                return color(.5) if F else (.5, .5, .5)
            P = self.pdf
            bc, bk, bf, dec = P.get(d["BitsPerCoordinate"]), P.get(d["BitsPerComponent"]), P.get(d.get("BitsPerFlag")) or 0, P.list(d["Decode"])
            n, kind, raw, i = 1 if F else cs.n, P.get(d["ShadingType"]), P.read(sh), 0
            bits, L = int.from_bytes(raw[:200000], "big"), min(len(raw), 200000) * 8
            read = lambda k: (bits >> max(L - i - k, 0)) & (1 << k) - 1
            C = []
            while i < L - 16 and len(C) < 4000:
                if kind in (6, 7):
                    flag = read(bf) & 3
                    i += bf + 2 * bc * ((12 if kind == 6 else 16) - (4 if flag else 0))
                    many = 2 if flag else 4
                else:
                    i += (bf if kind == 4 else 0) + 2 * bc
                    many = 1
                for _ in range(many):
                    v = []
                    for j in range(n):
                        a, b = dec[4 + 2 * j], dec[5 + 2 * j]
                        v.append(a + read(bk) / ((1 << bk) - 1) * (b - a))
                        i += bk
                    C.append(color(v[0]) if F else cs.rgb(v))
                i = (i + 7) // 8 * 8
            return tuple(sum(c[k] for c in C) / len(C) for k in range(3)) if C else (.5, .5, .5)
        except (KeyError, IndexError, TypeError, ValueError):
            return .5, .5, .5

    def pattern(self, name, vals, cs, S, res):
        P = self.pdf
        s = P.get(P.dict(res.get("Pattern")).get(name))
        d = s.d if isinstance(s, Stream) else s if isinstance(s, dict) else None
        if d is None:
            return .5, .5, .5
        if P.get(d.get("PatternType")) == 2:
            return self.shading(d["Shading"], mul(self.base, tuple(P.list(d.get("Matrix")) or IDENT)), res)
        return Tile(s, self.base, cs.base.rgb(vals) if cs and cs.base and vals and P.get(d.get("PaintType")) == 2 else None)

    # -------- images
    def picture(self, S, s, res, name="Image"):
        """Une image du fichier, posée dans le carré unité"""
        key = id(s), S.fill if self.pdf.get(s.d.get("ImageMask", s.d.get("IM"))) else 0
        if key not in self.images:
            try:
                self.images[key] = self.decode(s, res, S, name)
            except (PdfError, KeyError, ValueError, TypeError, IndexError, RuntimeError, OSError) as e:
                self.notes["images illisibles, laissées de côté"] += 1
                self.images[key] = "", (0, 0)
        p, size = self.images[key]
        if p:
            mode, why = pick(MODES.get(S.mode, "NORMAL"))
            if why:
                self.notes[why] += 1
            self.put(S, Picture(name, mul(S.ctm, (1, 0, 0, -1, 0, 1)), p, size, S.fa, mode))

    def decode(self, s, res, S, name):
        P, g = self.pdf, lambda *k: next((self.pdf.get(s.d[q]) for q in k if q in s.d), None)
        w, h = int(g("Width", "W")), int(g("Height", "H"))
        if not 0 < w * h <= 2 ** 28:
            raise PdfError("image trop grande")
        d, rest = P.read(s, True)
        if g("ImageMask", "IM"):
            if rest:
                raise PdfError("masque compressé")
            row = (w + 7) // 8
            a = 1 - np.unpackbits(np.frombuffer(d[:row * h].ljust(row * h, b"\0"), np.uint8).reshape(h, row), axis=1)[:, :w]
            if (g("Decode", "D") or [0])[0] == 1:
                a = 1 - a
            c = S.fill if isinstance(S.fill, tuple) else S.fill.mean() if isinstance(S.fill, Grad) else (0, 0, 0)
            out = np.empty((h, w, 4), np.uint8)
            out[..., :3], out[..., 3] = np.round(np.array(c) * 255), a * 255
            return self.store.array(out, name)
        alpha = self.alpha(s, w, h)
        if rest in ("DCTDecode", "JPXDecode"):
            cs = self.space(g("ColorSpace", "CS"), res) if g("ColorSpace", "CS") is not None else None
            p, size = self.store.bytes(d, name)
            if not p:
                raise PdfError("image illisible")
            if alpha is None and (cs is None or cs.n < 4):
                return p, size
            from .pixels import read_png
            a = read_png(p)
            os.remove(p)
            h, w = a.shape[:2]
            if alpha is not None:
                a[..., 3] = self.fit(alpha, w, h)
            if cs and cs.n == 4:
                self.notes["photos JPEG en CMJN, couleurs approchées"] += 1
            return self.store.array(np.round(a * 255).astype(np.uint8), name)
        if rest:
            raise PdfError("compression " + rest)
        cs, bits = self.space(g("ColorSpace", "CS"), res), g("BitsPerComponent", "BPC") or 8
        n, dec = cs.n, g("Decode", "D")
        v = self.samples(d, w, h, n, bits)
        x = v.reshape(-1, n).astype(np.float64) if cs.kind == "Indexed" else v.reshape(-1, n) / (2 ** bits - 1)
        if dec and cs.kind != "Indexed":
            dec = np.array(dec, float).reshape(-1, 2)
            x = dec[:, 0] + x * (dec[:, 1] - dec[:, 0])
        elif cs.kind == "Lab":
            x = x * (100, 255, 255) - (0, 128, 128)
        rgb = np.round(np.clip(cs.many(x), 0, 1) * 255).astype(np.uint8).reshape(h, w, 3)
        m = g("Mask")
        if isinstance(m, list) and len(m) >= 2 * n:     # couleurs rendues transparentes
            lo, hi = np.array(m[::2][:n]), np.array(m[1::2][:n])
            q = v.reshape(-1, n)
            alpha = 1.0 - ((q >= lo) & (q <= hi)).all(1).reshape(h, w)
        if alpha is not None:
            if alpha.shape[0] > h or alpha.shape[1] > w:
                rgb = self.fit(rgb, alpha.shape[1], alpha.shape[0])
            h, w = rgb.shape[:2]
            rgb = np.concatenate([rgb, np.round(self.fit(alpha, w, h) * 255).astype(np.uint8)[..., None]], 2)
        return self.store.array(rgb, name)

    @staticmethod
    def fit(a, w, h):
        """Agrandit ou réduit au plus proche"""
        if a.shape[:2] == (h, w):
            return a
        return a[np.arange(h) * a.shape[0] // h][:, np.arange(w) * a.shape[1] // w]

    @staticmethod
    def samples(d, w, h, n, bits):
        row = (w * n * bits + 7) // 8
        a = np.frombuffer(d[:row * h].ljust(row * h, b"\0"), np.uint8).reshape(h, row)
        if bits == 8:
            return a[:, :w * n]
        if bits == 16:
            return np.frombuffer(a.tobytes(), ">u2").reshape(h, w * n)
        b = np.unpackbits(a, axis=1)[:, :w * n * bits].reshape(h, w * n, bits)
        return b @ (1 << np.arange(bits - 1, -1, -1))

    def alpha(self, s, w, h):
        m = self.pdf.get(s.d.get("SMask"))
        stencil = not isinstance(m, Stream)
        if stencil:
            m = self.pdf.get(s.d.get("Mask"))
        if not isinstance(m, Stream):
            return None
        d, rest = self.pdf.read(m, True)
        w, h = int(self.pdf.get(m.d["Width"])), int(self.pdf.get(m.d["Height"]))
        if rest or not 0 < w * h <= 2 ** 28:
            self.notes["transparences d'images illisibles"] += 1
            return None
        bits = 1 if stencil else self.pdf.get(m.d.get("BitsPerComponent")) or 8
        a = self.samples(d, w, h, 1, bits) / (2 ** bits - 1)
        dec = self.pdf.list(m.d.get("Decode"))
        flip = bool(dec) and dec[0] > dec[1]
        return 1 - a if flip != stencil else a

    # -------- objets et état
    def form(self, S, s, res, name=""):
        """Un groupe d'Illustrator (form XObject)"""
        P, d = self.pdf, s.d
        if self.deep > DEEP:
            return
        q = copy(S)
        q.ctm = mul(S.ctm, tuple(P.list(d.get("Matrix")) or IDENT))
        if P.dict(d.get("Group")).get("S") == "Transparency":
            mode, why = pick(MODES.get(S.mode, "NORMAL"))
            if why:
                self.notes[why] += 1
            q.ctx += (Group(name, opacity=S.fa, mode=mode),)
            q.fa = q.la = 1.0
            q.mode = "Normal"
        b = P.list(d.get("BBox"))
        if len(b) == 4:
            c = Path(q.ctm)
            c.rect(b[0], b[1], b[2] - b[0], b[3] - b[1])
            q.ctx += (Group("", clip=[Shape("", c.done(), (1, 1, 1))]),)
        keep, self.base = self.base, q.ctm
        above, q.ctx = (*self.above, *(m for m in self.marks if m), *q.ctx), ()
        with self.apart(above=above):
            self.run(P.read(s), P.dict(d.get("Resources")) or res, q)
        self.base = keep

    def gs(self, S, d):
        P = self.pdf
        for k, v in d.items():
            v = P.get(v)
            if k == "ca":
                S.fa = min(1.0, max(0.0, v))
            elif k == "CA":
                S.la = min(1.0, max(0.0, v))
            elif k == "BM":
                S.mode = next((x for x in (v if isinstance(v, list) else [v]) if x in MODES), "Normal")
            elif k == "LW":
                S.width = v
            elif k in ("LC", "LJ"):
                setattr(S, "cap" if k == "LC" else "join", v)
            elif k == "ML":
                S.limit = v
            elif k == "D":
                S.dash, S.shift = tuple(P.list(v[0])), v[1]
            elif k == "Font":
                S.font, S.size = self.font(v[0]), P.get(v[1])
            elif k == "SMask":
                n = next((i for i, g in enumerate(S.ctx) if g.luma is not None), None)
                if n is not None:
                    S.ctx = S.ctx[:n]
                if isinstance(v, dict) and isinstance(P.get(v.get("G")), Stream) and self.deep < DEEP:
                    g, q = Group("Masque"), State(S.ctm)
                    with self.apart(g):
                        self.form(q, P.get(v["G"]), {})
                    if v.get("TR") not in (None, "Identity"):
                        self.notes["masques de fusion inversés, à vérifier"] += 1
                    S.ctx += (Group("", luma=g, alpha=P.get(v.get("S")) == "Alpha"),)

    def font(self, v):
        d = self.pdf.dict(v)
        if id(d) not in self.fonts:
            if d.get("Subtype") == "Type3":
                self.fonts[id(d)] = None
                self.notes["textes en police dessinée (Type 3), laissés de côté"] += 1
            else:
                try:
                    self.fonts[id(d)] = Font(self.pdf, d)
                except (KeyError, IndexError, TypeError, ValueError, AttributeError, struct.error):
                    self.fonts[id(d)] = None
        return self.fonts[id(d)]

    # -------- texte
    def show(self, S, T, s):
        f = S.font
        if f is None or not isinstance(s, bytes):
            return
        z = S.size * S.tz
        for code, u, w, blank in f.decode(s):
            m = mul(S.ctm, mul(T.m, (z, 0, 0, S.size, 0, S.rise)))
            if S.tr != 3 and S.tr != 7:
                g = f.draw(code, m)
                x, y = at(m, 0, 0)
                size = math.hypot(m[2], m[3])
                key = (S.fill if S.tr in (0, 2, 4, 6) else None, S.line if S.tr in (1, 2, 5, 6) else None, S.fa, S.la, S.mode, S.ctx[-1:] and id(S.ctx[-1]))
                b = T.block
                back = math.hypot(x - T.end[0], y - T.end[1]) if b else 0
                if b is None or b[0] != key or back > 3 * size and (abs(x - b[4][0]) > 40 * size or abs(y - T.end[1]) > 2.5 * size):
                    self.flush(S, T)
                    b = T.block = [key, [], "", copy(S), (x, y), m, f, size]
                elif back > 3 * size or abs(y - T.end[1]) > .7 * size:
                    b[2] += " " if b[2] and not b[2].endswith(" ") else ""
                b[2] += u
                if g is None:
                    b.append(u)
                else:
                    b[1] += g
            T.m = mul(T.m, (1, 0, 0, 1, (w * S.size + S.tc + (S.tw if blank else 0)) * S.tz, 0))
            T.end = at(mul(S.ctm, T.m), 0, 0)

    def flush(self, S, T):
        b, T.block = T.block, None
        if not b:
            return
        body = " ".join(b[2].split())
        self.words.append(body)
        q = b[3]
        if len(b) > 8 and body:                         # police absente du fichier : un vrai texte, avec une police de la machine
            m = b[5]
            mode, _why = pick(MODES.get(q.mode, "NORMAL"))
            self.put(q, Words(body, body, mul(m, (1, 0, 0, -1, 0, 0)), 1.0, q.fill if not isinstance(q.fill, Tile) else (.5, .5, .5), re.sub(r"[,-].*", "", b[6].name), "bold" in b[6].name.lower(), bool(re.search("ital|obli", b[6].name.lower())), opacity=q.fa, mode=mode))
        elif b[1]:
            self.shape(q, b[1], "nonzero", b[0][0] is not None, b[0][1] is not None, body or "Texte")

    # -------- le programme de la page
    def run(self, data, res, S):
        P, lx, st, stack, path, clip = self.pdf, Lexer(data), [], [], None, None
        self.deep += 1
        T, bad = None, 0
        num = lambda n: [float(v) if isinstance(v, (int, float)) else 0.0 for v in st[-n:]] if len(st) >= n else [0.0] * n
        while True:
            x = lx.next()
            if x is END:
                break
            if not isinstance(x, Op):
                st.append(x)
                if len(st) > 2000:
                    st = []
                continue
            self.steps += 1
            if self.steps > STEPS:
                self.notes["fin du dessin ignorée : il est trop long"] += 1
                break
            try:
                if x == "q":
                    if len(stack) < 500:
                        stack.append(copy(S))
                elif x == "Q":
                    if stack:
                        S = stack.pop()
                elif x == "cm":
                    S.ctm = mul(S.ctm, tuple(num(6)))
                elif x in ("m", "l", "c", "v", "y", "re", "h"):
                    if path is None:
                        path = Path(S.ctm)
                    if x == "m":
                        path.move(*num(2))
                    elif x == "l":
                        path.line(*num(2))
                    elif x == "c":
                        path.curve(*num(6))
                    elif x == "v":
                        path.curve(*path.pen, *num(4))
                    elif x == "y":
                        a = num(4)
                        path.curve(*a, *a[2:])
                    elif x == "re":
                        path.rect(*num(4))
                    else:
                        path.close()
                elif x in ("f", "F", "f*", "S", "s", "B", "B*", "b", "b*", "n"):
                    if path is not None:
                        if x in ("s", "b", "b*") and path.cur:
                            path.close()
                        subs = path.done()
                        rule = "evenodd" if "*" in x else "nonzero"
                        if x != "n":
                            self.shape(S, subs, rule, x[0] in "fFBb", x[0] in "SsBb", self.kind(subs))
                        if clip:
                            S.ctx += (Group("", clip=[Shape("", subs, (1, 1, 1), rule=clip)]),)
                    path = clip = None
                elif x in ("W", "W*"):
                    clip = "evenodd" if "*" in x else "nonzero"
                elif x in ("g", "rg", "k", "G", "RG", "K"):
                    cs = self.space({"g": "DeviceGray", "rg": "DeviceRGB", "k": "DeviceCMYK"}[x.lower()], {})
                    c = cs.rgb(num(cs.n))
                    if x.islower():
                        S.fcs, S.fill = cs, c
                    else:
                        S.lcs, S.line = cs, c
                elif x in ("cs", "CS"):
                    cs = self.space(st[-1], res)
                    c = cs.rgb(cs.start()) if cs.kind != "Pattern" else (0.0, 0.0, 0.0)
                    if x == "cs":
                        S.fcs, S.fill = cs, c
                    else:
                        S.lcs, S.line = cs, c
                elif x in ("sc", "scn", "SC", "SCN"):
                    cs = S.fcs if x.islower() else S.lcs
                    cs = cs or self.space("DeviceGray", {})
                    if st and isinstance(st[-1], Name):
                        c = self.pattern(st[-1], st[:-1], cs, S, res)
                    else:
                        c = None if cs.none else cs.rgb(st[-cs.n:])
                    if x.islower():
                        S.fill = c
                    else:
                        S.line = c
                elif x == "w":
                    S.width = num(1)[0]
                elif x == "J":
                    S.cap = int(num(1)[0])
                elif x == "j":
                    S.join = int(num(1)[0])
                elif x == "M":
                    S.limit = num(1)[0]
                elif x == "d":
                    if len(st) > 1 and isinstance(st[-2], list):
                        S.dash, S.shift = tuple(float(v) for v in st[-2] if isinstance(v, (int, float))), num(1)[0]
                elif x == "gs":
                    self.gs(S, P.dict(P.dict(res.get("ExtGState")).get(st[-1])))
                elif x == "Do":
                    s = P.get(P.dict(res.get("XObject")).get(st[-1]))
                    if isinstance(s, Stream) and not self.veiled(s.d.get("OC")):
                        if P.get(s.d.get("Subtype")) == "Form":
                            self.form(S, s, res)
                        else:
                            self.picture(S, s, res)
                elif x == "sh":
                    self.pour(S, self.shading(P.dict(res.get("Shading")).get(st[-1]), S.ctm, res))
                elif x in ("BDC", "BMC"):
                    self.marks.append(self.layer(st, res) if x == "BDC" else None)
                elif x == "EMC":
                    if self.marks:
                        self.marks.pop()
                elif x == "BT":
                    T = Text()
                elif x == "ET":
                    if T:
                        self.flush(S, T)
                    T = None
                elif x == "BI":
                    self.inline(S, lx, res)
                elif T is not None:
                    self.type(S, T, x, st, num, res)
                elif x in ("Tf", "Tc", "Tw", "Tz", "TL", "Ts", "Tr"):
                    self.type(S, Text(), x, st, num, res)
            except (KeyError, IndexError, TypeError, ValueError, AttributeError, OverflowError, ZeroDivisionError) as e:
                bad += 1
                if bad > 2000:
                    break
            st = []
        if bad:
            self.notes["éléments illisibles, laissés de côté"] += bad
        self.deep -= 1

    @staticmethod
    def kind(subs):
        if is_rect(subs):
            return "Rectangle"
        if len(subs) == 1 and len(subs[0][1]) == 4 and subs[0][0]:
            P = subs[0][1]
            c = [sum(p[k] for p in P) / 4 for k in (0, 1)]
            if all(abs((p[0] - p[2]) * (p[5] - p[1]) - (p[1] - p[3]) * (p[4] - p[0])) < 1e-2 * (abs(p[4] - p[0]) + abs(p[5] - p[1])) ** 2 and abs(p[4] - p[0]) + abs(p[5] - p[1]) > 1e-3 for p in P):
                return "Ellipse"
        return "Ligne" if len(subs) == 1 and len(subs[0][1]) == 2 else "Tracé"

    def veiled(self, r):
        return isinstance(r, Ref) and r.n in self.off

    def layer(self, st, res):
        if len(st) < 2 or st[-2] != "OC":
            return None
        r = self.pdf.dict(res.get("Properties")).get(st[-1])
        d = self.pdf.dict(r)
        if "OCGs" in d and "Name" not in d:             # appartenance à plusieurs calques : le premier
            q = self.pdf.get(d["OCGs"])
            r = q[0] if isinstance(q, list) and q else d["OCGs"]
            d = self.pdf.dict(r)
        g = Group(text(self.pdf.get(d.get("Name"))) or "Calque", keep=2, hidden=self.veiled(r))
        return g

    def pour(self, S, g):
        """Un dégradé versé dans la découpe en cours : la découpe devient la forme"""
        mode, why = pick(MODES.get(S.mode, "NORMAL"))
        if why:
            self.notes[why] += 1
        n = next((i for i in range(len(S.ctx) - 1, -1, -1) if S.ctx[i].clip), None)
        if n is None:
            b = Path()
            b.rect(-1, -1, self.w + 2, self.h + 2)
            s, q = Shape("", b.done(), g), S
        else:
            s, q = S.ctx[n].clip[0], copy(S)
            q.ctx = S.ctx[:n] + S.ctx[n + 1:]
        self.last = self.put(q, Shape("Dégradé", s.subs, g, rule=s.rule, fill_a=S.fa, mode=mode))

    def inline(self, S, lx, res):
        d = {}
        while (k := lx.next()) is not END and k != "ID":
            d[str(k)] = lx.next()
        a = lx.pos + 1
        m = re.compile(rb"[\s]EI(?=[\s]|$)").search(lx.data, a)
        lx.pos = m.end() if m else len(lx.data)
        raw = lx.data[a:m.start() if m else len(lx.data)]
        self.picture(S, Stream(d, raw, -1), res)

    def type(self, S, T, x, st, num, res):
        if x == "Tf":
            f = self.pdf.dict(res.get("Font")).get(st[-2])
            S.font, S.size = self.font(f) if f is not None else None, num(1)[0]
        elif x == "Tc":
            S.tc = num(1)[0]
        elif x == "Tw":
            S.tw = num(1)[0]
        elif x == "Tz":
            S.tz = num(1)[0] / 100
        elif x == "TL":
            S.tl = num(1)[0]
        elif x == "Ts":
            S.rise = num(1)[0]
        elif x == "Tr":
            S.tr = int(num(1)[0])
        elif x in ("Td", "TD"):
            a = num(2)
            if x == "TD":
                S.tl = -a[1]
            T.line = T.m = mul(T.line, (1, 0, 0, 1, *a))
        elif x == "Tm":
            T.line = T.m = tuple(num(6))
        elif x in ("T*", "'", '"'):
            if x == '"':
                S.tw, S.tc = num(3)[0], num(2)[0]
            T.line = T.m = mul(T.line, (1, 0, 0, 1, 0, -S.tl))
            if x != "T*":
                self.show(S, T, st[-1])
        elif x == "Tj":
            self.show(S, T, st[-1])
        elif x == "TJ":
            for v in st[-1]:
                if isinstance(v, bytes):
                    self.show(S, T, v)
                elif isinstance(v, (int, float)):
                    T.m = mul(T.m, (1, 0, 0, 1, -v / 1000 * S.size * S.tz, 0))

    # -------- la page
    def page(self, page, name, art=False):
        P = self.pdf
        box = P.list(page.get("CropBox")) or P.list(page.get("MediaBox"))
        trim = P.list(page.get("TrimBox")) if art else []
        box = trim if len(trim) == 4 and trim[0] >= box[0] - 1 and trim[2] <= box[2] + 1 else box or [0, 0, 612, 792]
        x0, x1, y0, y1 = min(box[0], box[2]), max(box[0], box[2]), min(box[1], box[3]), max(box[1], box[3])
        u, turn = P.get(page.get("UserUnit")) or 1, (P.get(page.get("Rotate")) or 0) % 360
        w, h = (x1 - x0) * u, (y1 - y0) * u
        if not 0 < w < 1e6 or not 0 < h < 1e6:
            raise PdfError("Dimensions de la page illisibles")
        m = (u, 0, 0, -u, -x0 * u, y1 * u)
        for _ in range(turn // 90):
            m, w, h = mul((0, 1, -1, 0, h, 0), m), h, w
        self.w, self.h, self.base, self.deep = w, h, m, 0
        self.root = root = Group(name, keep=1)
        c = P.get(page.get("Contents"))
        data = b"\n".join(P.read(q) for q in (P.get(v) for v in (c if isinstance(c, list) else [c])) if isinstance(q, Stream))
        self.run(data, P.dict(page.get("Resources")), State(m))
        return Doc(name, w, h, root, self.notes)


class Text:
    def __init__(self):
        self.m = self.line = IDENT
        self.block, self.end = None, (0.0, 0.0)


def read(path, store, page=0):
    """page : le plan de travail, à partir de 1 ; 0 prend le premier qui n'est pas vide"""
    if os.path.getsize(path) > MAX:
        raise ValueError("Ce fichier est trop volumineux")
    with open(path, "rb") as f:
        data = f.read()
    ai = path.lower().endswith((".ai", ".ait"))
    if data[:4] == b"%!PS" or data[:4] == b"\xc5\xd0\xd3\xc6" or data.find(b"%PDF-", 0, 4096) < 0:
        raise ValueError(OLD if ai else "Ce fichier n'est pas un PDF")
    try:
        pdf = Pdf(data)
        pages = pdf.pages()
        if not pages:
            raise ValueError("Aucune page lisible dans ce fichier")
        for n in [min(page, len(pages)) - 1] if page > 0 else range(min(len(pages), 100)):
            r = Reader(pdf, Counter(), store)
            doc = r.page(pages[n], os.path.splitext(os.path.basename(path))[0], ai)
            if any(True for _ in shapes_of(doc.root)):
                break
    except PdfError as e:
        raise ValueError(str(e)) from None
    except (TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError, struct.error):
        raise ValueError("Ce fichier est abîmé : il est impossible de le lire") from None
    said = " ".join(r.words).lower()
    if ai and "without pdf content" in said:
        raise ValueError(OLD)
    if len(pages) > 1 and page == 0:
        doc.notes[f"plan de travail {n + 1} importé, sur {len(pages)} (le numéro se choisit dans les options d'importation)"] += 1
    return doc


def count(path):
    """Nombre de pages ou de plans de travail"""
    try:
        with open(path, "rb") as f:
            return len(Pdf(f.read(MAX)).pages())
    except (OSError, PdfError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError, struct.error):
        return 0
