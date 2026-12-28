"""Lire un fichier Illustrator (.ai enregistré avec son PDF) ou la première page d'un PDF : calques, groupes, tracés, dégradés, découpes, textes et images."""
import math
import os
import re
import struct
from collections import Counter
from contextlib import contextmanager
from copy import copy
from .ai_couleurs import Space
from .ai_images import MODES, Pictures, Tile
from .glyphs import Font
from .modes import pick
from .pdf import END, Lexer, Op, Pdf, PdfError, Ref, Stream
from .shapes2d import IDENT, Doc, Group, Path, Shape, Words, at, det, inverse, is_rect, mul, shapes_of
from .shapes_motif import repeat

MAX, STEPS, DEEP = 700 << 20, 6_000_000, 14
OLD = "Ce fichier .ai n'a pas de contenu lisible hors de son logiciel d'origine. L'ouvrir dans ce logiciel, puis « Enregistrer sous » avec l'option « Créer un fichier compatible PDF »"


def text(b):
    if isinstance(b, bytes):
        return b[2:].decode("utf-16-be", "replace") if b[:2] == b"\xfe\xff" else b[3:].decode("utf-8", "replace") if b[:3] == b"\xef\xbb\xbf" else b.decode("latin-1")
    return str(b or "")


# ---------------------------------------------------------------- état graphique
class State:
    def __init__(self, ctm):
        self.ctm, self.ctx = ctm, ()
        self.fcs = self.lcs = None
        self.fill = self.line = (0.0, 0.0, 0.0)
        self.fa = self.la = 1.0
        self.width, self.cap, self.join, self.limit, self.dash, self.shift, self.mode = 1.0, 0, 0, 10.0, (), 0.0, "Normal"
        self.font, self.size, self.tc, self.tw, self.tz, self.tl, self.rise, self.tr = None, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0


TINTS = {"g", "rg", "k", "G", "RG", "K", "cs", "CS", "sc", "scn", "SC", "SCN"}


def segment(path, x, num):
    """Un bout de tracé : point, droite, courbe, rectangle, fermeture"""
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


class Reader(Pictures):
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
                    segment(path, x, num)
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
                elif x in TINTS:
                    self.tint(S, x, st, num, res)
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
