"""Fonctions et espaces de couleur d'un PDF ou d'un .ai"""
import math
import numpy as np
from . import icc
from .pdf import END, Lexer, Op, PdfError, Stream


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
