"""Un champ de code : texte, curseur, sélection, annulation, parenthèses fermées toutes seules, couleurs. Rien de Blender ici : expr_field.py le dessine et lui passe les touches."""
import re
import unicodedata
from bisect import bisect_right

PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'", "`": "`"}
QUOTES, CLOSE = "\"'`", ")]}\"'`"
TAB = 2
KEYWORDS = frozenset("async await break case catch class const continue debugger default delete do else export extends false finally for function get if import in instanceof let new null of return set static super switch this throw true try typeof undefined var void while with yield".split())
SCAN = re.compile(r"""(?P<com>//[^\n]*|/\*[\s\S]*?(?:\*/|\Z))|(?P<str>"(?:\\[\s\S]|[^"\\\n])*"?|'(?:\\[\s\S]|[^'\\\n])*'?)|(?P<num>(?:0[xX][\da-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d+)?)n?)"""
                  r"""|(?P<word>[^\W\d][\w$]*|[$#][\w$]*)|(?P<gap>\s+)|(?P<tick>`)|(?P<pun>[()\[\]{}])|(?P<op>.)""")
REGEX = re.compile(r"/(?![*/])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\[\n])+/[a-z]*")


def tokens(text):
    """[(début, fin, sorte)] ; sortes : com, str, num, key (mot réservé), fun (nom appelé), word, pun, op"""
    out, i, n, deep = [], 0, len(text), []               # deep : gabarits `…${ }…` ouverts, avec les accolades en cours

    def template(i):
        """Du texte d'un gabarit jusqu'à « ${ », à son guillemet ou à la fin"""
        a = i
        while i < n:
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == "`":
                out.append((a - (a == i0), i + 1, "str"))
                return i + 1
            if text.startswith("${", i):
                if i > a or a == i0:
                    out.append((a - (a == i0), i, "str"))
                out.append((i, i + 2, "pun"))
                deep.append(0)
                return i + 2
            i += 1
        out.append((a - (a == i0), n, "str"))
        return n
    i0 = -1
    while i < n:
        c = text[i]
        last = next((q for q in reversed(out) if q[2] != "com"), None) if c == "/" else None
        if c == "/" and (not last or last[2] in ("op", "key") or text[last[0]] in "([{"):     # une expression régulière, pas une division
            m = REGEX.match(text, i)
            if m:
                out.append((i, m.end(), "str"))
                i = m.end()
                continue
        if c == "}" and deep and deep[-1] == 0:
            deep.pop()
            out.append((i, i + 1, "pun"))
            i0 = -1
            i = template(i + 1)
            continue
        m = SCAN.match(text, i)
        kind, j = m.lastgroup, m.end()
        if kind == "tick":
            i0 = i + 1
            i = template(i0)
            i0 = -1
            continue
        if kind == "pun" and deep:
            deep[-1] += (c == "{") - (c == "}")
        if kind == "word":
            kind = "key" if m[0] in KEYWORDS and not (out and text[out[-1][0]:out[-1][1]] == ".") else "fun" if re.compile(r"\s*(\?\.)?\(").match(text, j) else "word"
        if kind != "gap":
            out.append((i, j, kind))
        i = j
    return out


def inside(text, pos):
    """Sorte du mot où tombe le curseur s'il est dans un texte ou un commentaire, sinon None"""
    for a, b, kind in tokens(text):
        if a >= pos:
            return None
        if kind == "com" and (pos < b or b == pos and not text[a:b].endswith("*/")):
            return kind
        if kind == "str" and pos <= b:
            shut = text[b - 1] in "\"'`" and b - a > 1 and text[b - 1] == text[a] or text[b - 1] == "`" and text[a] != "`" and b - a >= 1
            if pos < b or not shut:
                return kind
    return None


def match(text, pos):
    """Les deux parenthèses, crochets ou accolades qui se répondent autour du curseur, ou None"""
    P = [(a, text[a:b][-1]) for a, b, k in tokens(text) if k == "pun"]
    P = [(a + (text[a] == "$"), c) for a, c in P]
    for at in (pos - 1, pos):
        k = next((k for k, q in enumerate(P) if q[0] == at), None)
        if k is None:
            continue
        d, deep = (1 if P[k][1] in "([{" else -1), 0
        while 0 <= k < len(P):
            deep += 1 if P[k][1] in "([{" else -1
            if deep == 0:
                return tuple(sorted((at, P[k][0])))
            k += d
        return None
    return None


def cell(c):
    """Largeur d'un caractère, en cases"""
    return TAB if c == "\t" else 0 if unicodedata.combining(c) or c in "\u200d\ufe0f" else 2 if unicodedata.east_asian_width(c) in "WF" else 1


def cells(s):
    return len(s) if s.isascii() and "\t" not in s else sum(map(cell, s))


def clean(s):
    """Texte collé ou reçu : retours à la ligne simples, accents composés, rien d'invisible"""
    s = unicodedata.normalize("NFC", s.replace("\r\n", "\n").replace("\r", "\n").replace("\u2028", "\n").replace("\xa0", " "))
    return "".join(c for c in s if c in "\n\t" or ord(c) >= 32 and ord(c) != 127 and not 0xF700 <= ord(c) <= 0xF8FF)


class Field:
    """a : ancre de la sélection, b : curseur"""

    def __init__(self, text="", whole=False):
        self.text = clean(text)
        self.b = len(self.text)
        self.a = 0 if whole else self.b
        self.goal = None                                # colonne visée en montant et en descendant
        self.auto = []                                  # fermetures posées toutes seules : les retaper passe par-dessus
        self._undo, self._redo, self._kind, self._memo = [], [], None, None

    # -------------------------------------------------- lecture
    @property
    def sel(self):
        return min(self.a, self.b), max(self.a, self.b)

    @property
    def picked(self):
        return self.text[slice(*self.sel)]

    @property
    def starts(self):
        """Début de chaque ligne"""
        if self._memo is None or self._memo[0] != self.text:
            self._memo = self.text, [0] + [m.end() for m in re.finditer("\n", self.text)]
        return self._memo[1]

    @property
    def count(self):
        return len(self.starts)

    def line(self, k):
        S = self.starts
        return self.text[S[k]:S[k + 1] - 1 if k + 1 < len(S) else len(self.text)]

    def spot(self, pos):
        """(ligne, rang dans la ligne)"""
        k = bisect_right(self.starts, pos) - 1
        return k, pos - self.starts[k]

    def where(self, pos):
        """(ligne, case)"""
        k, i = self.spot(pos)
        return k, cells(self.line(k)[:i])

    def at(self, k, x):
        """Place dans le texte la plus proche de la case x de la ligne k"""
        if k < 0:
            return 0
        if k >= self.count:
            return len(self.text)
        s, w = self.line(k), 0
        for i, c in enumerate(s):
            q = cell(c)
            if q and x < w + q / 2:
                return self.starts[k] + i
            w += q
        return self.starts[k] + len(s)

    # -------------------------------------------------- écriture
    def _keep(self, kind):
        """Un pas d'annulation par mot tapé, pas par lettre"""
        if kind is None or kind != self._kind:
            self._undo.append((self.text, self.a, self.b))
            del self._undo[:-300]
        self._kind = kind
        self._redo.clear()

    def put(self, i, j, s, kind=None, a=None, b=None):
        self._keep(kind)
        d = len(s) - (j - i)
        self.auto = [q + d * (q >= j) for q in self.auto if not i <= q < j]
        self.text = self.text[:i] + s + self.text[j:]
        self.b = i + len(s) if b is None else b
        self.a = self.b if a is None else a
        self.goal = None

    def set(self, text, whole=False):
        """Remplace tout, sans oublier ce qui précède"""
        text = clean(text)
        if text != self.text:
            self.put(0, len(self.text), text)
        if whole:
            self.a, self.b = 0, len(self.text)

    def insert(self, s):
        self.put(*self.sel, clean(s))

    def undo(self):
        self._step(self._undo, self._redo)

    def redo(self):
        self._step(self._redo, self._undo)

    def _step(self, here, there):
        if here:
            there.append((self.text, self.a, self.b))
            self.text, self.a, self.b = here.pop()
        self._kind, self.goal = None, None
        self.auto.clear()

    def type(self, c):
        """Un caractère du clavier"""
        c = clean(c)
        if not c:
            return
        (i, j), after = self.sel, self.text[self.sel[1]:self.sel[1] + 1]
        if i == j and c in CLOSE and after == c and i in self.auto:
            self.auto.remove(i)
            self.b = self.a = i + 1
            self._kind = None
            return
        if c in PAIRS and i != j:                       # la sélection se retrouve entre les deux
            s = self.text[i:j]
            self.put(i, j, c + s + PAIRS[c], None, i + 1, i + 1 + len(s))
            return
        if c in PAIRS and self._alone(c, i, after):
            self.put(i, j, c + PAIRS[c], None, i + 1, i + 1)
            self.auto.append(i + 1)
            return
        if c == "}" and i == j:                         # une accolade tapée au début d'une ligne revient d'un cran
            k, n = self.spot(i)
            head = self.text[i - n:i]
            if head and not head.strip() and len(head) >= TAB:
                self.put(i - TAB, j, c)
                return
        self.put(i, j, c, "space" if c.isspace() else "type")

    def _alone(self, c, i, after):
        """Faut-il poser aussi la fermeture ?"""
        if after and not after.isspace() and after not in ")]},;:.`":
            return False
        k = inside(self.text, i)
        before = self.text[i - 1:i]
        if c in QUOTES:
            return k is None and not (before.isalnum() or before in ("_", "$", c)) and after != c
        return k is None or c == "{" and before == "$"

    def newline(self):
        i, j = self.sel
        k, n = self.spot(i)
        head = self.line(k)[:n]
        pad = re.match(r"[ \t]*", head)[0]
        opened = head.rstrip()[-1:] in ("{", "[", "(") and inside(self.text, i) is None
        s = "\n" + pad + " " * TAB * opened
        at = i + len(s)
        if opened and self.text[j:j + 1] == PAIRS[head.rstrip()[-1]]:
            s += "\n" + pad
        self.put(i, j, s, None, at, at)

    def tab(self, back=False):
        i, j = self.sel
        p, q = self.spot(i)[0], self.spot(j)[0]
        if p == q and not back:
            k, x = self.where(i)
            self.put(i, j, " " * (TAB - x % TAB))
            return
        if q > p and j == self.starts[q]:
            q -= 1
        S, L, da, db = self.starts, [], 0, 0
        for k in range(p, q + 1):
            s = self.line(k)
            cut = min(TAB, len(s) - len(s.lstrip(" "))) if s[:1] != "\t" else 1
            t = s[cut:] if back else " " * TAB + s if s else s
            for name, pos in (("a", self.a), ("b", self.b)):
                if pos >= S[k] + (0 if back or i == j else 1):
                    d = max(len(t) - len(s), S[k] - pos)
                    da, db = (da + d, db) if name == "a" else (da, db + d)
            L.append(t)
        end = S[q] + len(self.line(q))
        if "\n".join(L) != self.text[S[p]:end]:
            self.put(S[p], end, "\n".join(L), None, max(0, self.a + da), max(0, self.b + db))

    def erase(self, d, unit="char"):
        """Efface la sélection, ou un caractère, un mot, une ligne avant (-1) ou après (1) le curseur"""
        i, j = self.sel
        if i != j:
            self.put(i, j, "")
            return
        if d < 0 and unit == "char" and i in self.auto and self.text[i - 1:i] and PAIRS.get(self.text[i - 1]) == self.text[i:i + 1]:
            self.put(i - 1, i + 1, "")
            return
        k, n = self.spot(i)
        if d < 0 and unit == "char" and n and not self.line(k)[:n].strip() and n % TAB == 0 and " " * TAB == self.text[i - TAB:i]:
            self.put(i - TAB, i, "")                    # dans le retrait : un cran d'un coup
            return
        q = self.next(i, d, unit)
        if q == i and unit == "line":
            q = self.next(i, d)
        if q != i:
            self.put(min(i, q), max(i, q), "", ("back" if d < 0 else "del") if unit == "char" else None)

    # -------------------------------------------------- déplacements
    def next(self, pos, d, unit="char"):
        t, n = self.text, len(self.text)
        if unit == "char":
            pos += d
            while 0 < pos < n and cell(t[pos]) == 0:
                pos += d
            return max(0, min(n, pos))
        if unit == "word":
            if d > 0:
                m = re.compile(r"\s*(?:[\w$]+|[^\w\s$]+|\Z)").match(t, pos)
                return m.end() if m else n
            m = re.search(r"(?:[\w$]+|[^\w\s$]+|^)\s*\Z", t[:pos])
            return m.start() if m else 0
        k = self.spot(pos)[0]
        if unit == "line":
            a, s = self.starts[k], self.line(k)
            if d > 0:
                return a + len(s)
            first = a + len(s) - len(s.lstrip())        # d'abord le début du texte, puis celui de la ligne
            return a if pos == first else first
        return n if d > 0 else 0

    def go(self, pos, keep=False):
        self.b = max(0, min(len(self.text), pos))
        if not keep:
            self.a = self.b
        self.goal, self._kind = None, None

    def move(self, d, unit="char", keep=False):
        if self.a != self.b and not keep and unit == "char":
            self.go(self.sel[d > 0])
        else:
            self.go(self.next(self.b, d, unit), keep)

    def rise(self, d, keep=False):
        """Monte (d < 0) ou descend de |d| lignes, en gardant la colonne"""
        k, x = self.where(self.b)
        x = self.goal if self.goal is not None else x
        q = k + d
        self.go((0 if q < 0 else len(self.text)) if not 0 <= q < self.count else self.at(q, x), keep)
        self.goal = x

    def every(self):
        self.a, self.b = 0, len(self.text)
        self._kind = None

    def word(self, pos):
        """(début, fin) du mot sous une place du texte"""
        for m in re.finditer(r"[\w$]+|[^\S\n]+|\n|[^\w\s$]", self.text):
            if m.start() <= pos < m.end() or pos == m.end() and re.match(r"[\w$]", m[0]):
                return m.span()
        return pos, pos

    def row(self, pos):
        """(début, fin) de la ligne, retour compris"""
        k = self.spot(pos)[0]
        return self.starts[k], self.starts[k + 1] if k + 1 < self.count else len(self.text)


_kept = {}


def painted(text):
    """Pour le dessin : par ligne, [(case, texte, sorte)]. Gardé en mémoire tant que le texte ne change pas"""
    if text in _kept:
        return _kept[text]
    out, k, start = [[] for _ in range(text.count("\n") + 1)], 0, 0
    lines = text.split("\n")
    for a, b, kind in tokens(text):
        while a > start + len(lines[k]):
            start += len(lines[k]) + 1
            k += 1
        q, s0, i = k, start, a
        for part in text[a:b].split("\n"):              # un commentaire ou un gabarit peut courir sur plusieurs lignes
            if part.strip():
                pad = len(part) - len(part.lstrip())
                out[q].append((cells(lines[q][:i - s0 + pad]), part.strip().replace("\t", " " * TAB), kind))
            s0 += len(lines[q]) + 1
            i, q = s0, q + 1
    if len(_kept) > 24:
        _kept.clear()
    _kept[text] = out
    return out
