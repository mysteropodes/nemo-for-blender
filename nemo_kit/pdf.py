"""Lecteur de PDF, le format que Illustrator range dans ses fichiers .ai : objets, table des références, flux compressés.
Rien n'est exécuté ; tailles et profondeurs sont bornées, un fichier abîmé se relit en cherchant ses objets un par un."""
import re
import zlib

WHITE, DELIM = b"\0\t\n\f\r ", b"()<>[]{}/%"
MAX_STREAM, MAX_TOTAL, DEPTH = 400 << 20, 1500 << 20, 60
TOKEN = re.compile(rb"[\0\t\n\f\r ]*(?:%[^\r\n]*[\0\t\n\f\r ]*)*(?:(?P<num>[+-]?(?:\d+\.?\d*|\.\d+)(?=[\0\t\n\f\r ()<>\[\]{}/%]|$))|/(?P<name>[^\0\t\n\f\r ()<>\[\]{}/%]*)|(?P<open><<|\[)|(?P<close>>>|\])|(?P<str>\()|<(?P<hex>[0-9A-Fa-f\0\t\n\f\r ]*)>|(?P<word>[^\0\t\n\f\r ()<>\[\]{}/%]+)|(?P<other>[{}<>)]))")
ESC = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


class PdfError(Exception):
    pass


class Name(str):
    __slots__ = ()


class Op(str):
    """Un opérateur ou un mot clé"""
    __slots__ = ()


class Ref:
    __slots__ = ("n",)

    def __init__(self, n):
        self.n = n


class Stream:
    __slots__ = ("d", "raw", "key", "out")

    def __init__(self, d, raw, key):
        self.d, self.raw, self.key, self.out = d, raw, key, None


END = object()


class Lexer:
    def __init__(self, data, pos=0):
        self.data, self.pos = data, pos

    def string(self):
        d, i, deep, out = self.data, self.pos, 1, bytearray()
        n = len(d)
        while i < n:
            c = d[i:i + 1]
            if c == b"\\":
                e = d[i + 1:i + 2]
                i += 2
                if e in ESC:
                    out += ESC[e]
                elif e.isdigit() and e < b"8":
                    k = 1
                    while k < 3 and d[i:i + 1] in (b"0", b"1", b"2", b"3", b"4", b"5", b"6", b"7"):
                        e, i, k = e + d[i:i + 1], i + 1, k + 1
                    out.append(int(e, 8) & 255)
                elif e == b"\r":
                    i += d[i:i + 1] == b"\n"
                elif e != b"\n":
                    out += e
                continue
            if c == b"(":
                deep += 1
            elif c == b")":
                deep -= 1
                if not deep:
                    self.pos = i + 1
                    return bytes(out)
            out += c
            i += 1
        self.pos = n
        return bytes(out)

    def next(self, depth=0):
        """Prochain élément : nombre, Name, bytes, liste, dictionnaire, Op ou END"""
        m = TOKEN.match(self.data, self.pos)
        if not m or m.end() == self.pos and self.pos >= len(self.data):
            self.pos = len(self.data)
            return END
        self.pos, k, v = m.end(), m.lastgroup, m.group(m.lastgroup)
        if k == "num":
            return float(v) if b"." in v else int(v)
        if k == "name":
            return Name(re.sub(rb"#([0-9A-Fa-f]{2})", lambda q: bytes([int(q[1], 16)]), v).decode("utf-8", "replace") if b"#" in v else v.decode("utf-8", "replace"))
        if k == "word":
            return {b"true": True, b"false": False, b"null": None}.get(v, Op(v.decode("latin-1")))
        if k == "str":
            return self.string()
        if k == "hex":
            v = re.sub(rb"[^0-9A-Fa-f]", b"", v)
            return bytes.fromhex((v + b"0" * (len(v) % 2)).decode())
        if k == "open":
            if depth > DEPTH:
                raise PdfError("PDF trop imbriqué")
            out = []
            while True:
                x = self.next(depth + 1)
                if x is END or isinstance(x, Op) and x in ("]", ">>"):
                    break
                if isinstance(x, Op) and x == "R" and len(out) > 1 and isinstance(out[-2], int):
                    out[-2:] = [Ref(out[-2])]
                    continue
                out.append(x)
            if v == b"[":
                return out
            return {str(a): b for a, b in zip(out[::2], out[1::2]) if isinstance(a, Name)}
        return Op(v.decode("latin-1"))


# ---------------------------------------------------------------- compression
def inflate(raw, most=MAX_STREAM):
    """Décompresse autant que possible, sans dépasser `most` octets"""
    for w in (15, -15):
        d, out = zlib.decompressobj(w), []
        try:
            got, src = 0, raw if w > 0 else raw[2:]
            while src and got < most:
                b = d.decompress(src, 1 << 22)
                out.append(b)
                got += len(b)
                src = d.unconsumed_tail
                if not b and not src:
                    break
            if got >= most:
                raise PdfError("Flux trop volumineux")
            return b"".join(out)
        except zlib.error:
            if out:                                     # fin abîmée : on garde le début
                return b"".join(out)
    return b""


def predict(data, p):
    import numpy as np
    k = p.get("Predictor", 1)
    if k < 2:
        return data
    n, bits, cols = p.get("Colors", 1), p.get("BitsPerComponent", 8), p.get("Columns", 1)
    row, bpp = (n * bits * cols + 7) // 8, max(1, n * bits // 8)
    if k == 2:
        if bits != 8:
            return data
        a = np.frombuffer(data[:len(data) // row * row], np.uint8).reshape(-1, cols, n)
        return np.cumsum(a, 1, dtype=np.uint8).tobytes()
    h = (len(data) + row) // (row + 1)
    data = data.ljust(h * (row + 1), b"\0")
    return unfilter(data, h, row, bpp)


def slant(a, n, bpp):
    """Les mêmes filtres, en biais : chaque point ne dépend que de ses voisins de gauche et du dessus, une diagonale entière se calcule donc d'un coup"""
    import numpy as np
    h, f = len(a), a[:, 0].astype(np.intp)
    A = np.zeros((h, n * bpp), np.int16)
    A[:, :a.shape[1] - 1] = a[:, 1:]
    A, w = A.reshape(-1, bpp), n + 1
    out = np.zeros(((h + 1) * w, bpp), np.int16)        # une ligne et une colonne de zéros autour
    for d in range(n + h - 1):
        y, m = max(0, d - n + 1), min(h, d + 1)
        s, k = (y + 1) * w + d - y + 1, m - y           # d'un point au suivant : une ligne plus bas, une colonne à gauche
        L, U, C = (out[s - q:s - q + (k - 1) * n + 1:n] for q in (1, w, w + 1))
        e = L + U - C
        p, q, r = abs(e - L), abs(e - U), abs(e - C)
        best = np.where((p <= q) & (p <= r), L, np.where(q <= r, U, C))
        t = y * n + d - y
        out[s:s + (k - 1) * n + 1:n] = A[t:t + (k - 1) * (n - 1) + 1:n - 1] + np.choose(f[y:m, None], (np.int16(0), L, U, L + U >> 1, best)) & 255
    return out.reshape(h + 1, w, bpp)[1:, 1:].reshape(h, -1)[:, :a.shape[1] - 1].astype(np.uint8).tobytes()


def unfilter(data, h, row, bpp):
    """Filtres de ligne du PNG, communs au PDF"""
    import numpy as np
    a, n = np.frombuffer(data, np.uint8, h * (row + 1)).reshape(h, row + 1), -(-row // bpp)
    if min(h, n) > 24 and 2 < a[:, 0].max() < 5:
        return slant(a, n, bpp)
    out, up = np.zeros((h, row), np.uint8), np.zeros(row, np.uint8)
    for y in range(h):
        f, line = a[y, 0], a[y, 1:]
        if f == 0:
            cur = line
        elif f == 2:
            cur = line + up
        elif f == 1:
            pad = np.zeros((row + bpp - 1) // bpp * bpp, np.uint8)
            pad[:row] = line
            cur = np.cumsum(pad.reshape(-1, bpp), 0, dtype=np.uint8).reshape(-1)[:row]
        else:
            cur, L, U = bytearray(row), line.tolist(), up.tolist()
            if f == 3:
                for i in range(row):
                    cur[i] = (L[i] + ((cur[i - bpp] if i >= bpp else 0) + U[i] >> 1)) & 255
            else:
                for i in range(row):
                    x, z = (cur[i - bpp], U[i - bpp]) if i >= bpp else (0, 0)
                    y_, e = U[i], x + U[i] - z
                    p, q, r = abs(e - x), abs(e - y_), abs(e - z)
                    cur[i] = (L[i] + (x if p <= q and p <= r else y_ if q <= r else z)) & 255
            cur = np.frombuffer(bytes(cur), np.uint8)
        out[y] = up = cur
    return out.tobytes()


def lzw(data, early=1):
    out, table, bits, acc, n, prev, size = [], [bytes([i]) for i in range(256)] + [b"", b""], 9, 0, 0, None, 0
    for byte in data:
        acc, n = (acc << 8 | byte) & 0xFFFFFF, n + 8
        if n < bits:
            continue
        n -= bits
        c = acc >> n & (1 << bits) - 1
        if c == 256:
            table, bits, prev = table[:258], 9, None
            continue
        if c == 257:
            break
        if prev is None:
            s = table[c] if c < len(table) else b""
        else:
            s = table[c] if c < len(table) else prev + prev[:1]
            table.append(prev + s[:1])
        out.append(s)
        size += len(s)
        if size > MAX_STREAM:
            raise PdfError("Flux trop volumineux")
        prev = s
        bits = 12 if len(table) + early > 2047 else 11 if len(table) + early > 1023 else 10 if len(table) + early > 511 else 9
    return b"".join(out)


def ascii85(data):
    out, acc = bytearray(), []
    for c in data.split(b"~>")[0]:
        if c == 122 and not acc:
            out += b"\0\0\0\0"
        elif 33 <= c <= 117:
            acc.append(c - 33)
            if len(acc) == 5:
                v = 0
                for q in acc:
                    v = v * 85 + q
                out += (v & 0xFFFFFFFF).to_bytes(4, "big")
                acc = []
    if len(acc) > 1:
        n = len(acc)
        v = 0
        for q in acc + [84] * (5 - n):
            v = v * 85 + q
        out += (v & 0xFFFFFFFF).to_bytes(4, "big")[:n - 1]
    return bytes(out)


def runs(data):
    out, i = bytearray(), 0
    while i < len(data) and data[i] != 128:
        c = data[i]
        if c < 128:
            out += data[i + 1:i + c + 2]
            i += c + 2
        else:
            out += data[i + 1:i + 2] * (257 - c)
            i += 2
    return bytes(out)


NAMES = {"Fl": "FlateDecode", "AHx": "ASCIIHexDecode", "A85": "ASCII85Decode", "LZW": "LZWDecode", "RL": "RunLengthDecode", "DCT": "DCTDecode", "CCF": "CCITTFaxDecode"}


# ---------------------------------------------------------------- le fichier
class Pdf:
    def __init__(self, data):
        at = data.find(b"%PDF-", 0, 4096)
        if at < 0:
            raise PdfError("Ce n'est pas un PDF")
        self.data, self.where, self.cache, self.trailer, self.spent = data, {}, {}, {}, 0
        self.packs, self.busy = {}, set()
        try:
            self.table(at)
            ok = isinstance(self.pages(), list) and self._pages
        except (PdfError, ValueError, IndexError, TypeError, KeyError, AttributeError, RecursionError):
            ok = False
        if not ok:
            self.scan()
        if "Encrypt" in self.trailer:
            raise PdfError("Ce fichier est protégé par un mot de passe")

    # -------- table des références
    def table(self, base):
        m = list(re.finditer(rb"startxref\s+(\d+)", self.data[-4096:])) or list(re.finditer(rb"startxref\s+(\d+)", self.data))
        if not m:
            raise PdfError("pas de table")
        todo, seen = [int(m[-1][1])], set()
        while todo and len(seen) < 500:
            p = todo.pop(0)
            if p in seen:
                continue
            seen.add(p)
            t = self.section(p + base if self.data[p:p + 5].strip()[:4] != b"xref" and self.data[p + base:p + base + 4] == b"xref" else p)
            for k, v in t.items():
                self.trailer.setdefault(k, v)
            todo = [int(t[k]) for k in ("XRefStm", "Prev") if isinstance(t.get(k), (int, float))] + todo

    def section(self, p):
        lx = Lexer(self.data, p)
        x = lx.next()
        if x == "xref":
            while True:
                a = lx.next()
                if a == "trailer":
                    t = lx.next()
                    if not isinstance(t, dict):
                        raise PdfError("table abîmée")
                    return t
                n = lx.next()
                if not isinstance(a, int) or not isinstance(n, int) or n > 10 ** 7:
                    raise PdfError("table abîmée")
                for i in range(n):
                    off, _gen, kind = lx.next(), lx.next(), lx.next()
                    if kind == "n":
                        self.where.setdefault(a + i, (off, None))
                    elif kind == "f":
                        self.where.setdefault(a + i, None)
                    else:
                        raise PdfError("table abîmée")
        if not isinstance(x, int):
            raise PdfError("table abîmée")
        s = self.object_at(p)
        if not isinstance(s, Stream):
            raise PdfError("table abîmée")
        d, w = self.read(s), [int(v) for v in s.d["W"]]
        idx, size, i = s.d.get("Index") or [0, s.d["Size"]], sum(w), 0
        num = lambda b, default=0: int.from_bytes(b, "big") if b else default
        for a, n in zip(idx[::2], idx[1::2]):
            for k in range(n):
                r = d[i:i + size]
                i += size
                if len(r) < size:
                    break
                kind, x1, x2 = num(r[:w[0]], 1), num(r[w[0]:w[0] + w[1]]), num(r[w[0] + w[1]:])
                self.where.setdefault(a + k, (x1, None) if kind == 1 else (x2, x1) if kind == 2 else None)
        return s.d

    def scan(self):
        """Table absente ou fausse : retrouver chaque objet dans le fichier"""
        self.where, self.cache, self.packs, self.trailer = {}, {}, {}, {}
        for m in re.finditer(rb"(?:^|[\r\n\0 ])(\d{1,8})\s+\d{1,5}\s+obj\b", self.data):
            self.where[int(m[1])] = (m.start(1), None)
        for m in re.finditer(rb"\btrailer\b", self.data):
            t = Lexer(self.data, m.end()).next()
            if isinstance(t, dict):
                self.trailer.update(t)
        for n in list(self.where):
            try:
                s = self.get(Ref(n))
            except (PdfError, ValueError, TypeError):
                continue
            d = s.d if isinstance(s, Stream) else s
            if not isinstance(d, dict):
                continue
            if d.get("Type") == "ObjStm":
                for k in self.pack(n):
                    if self.where.get(k) is None or self.where[k][1] is not None:
                        self.where[k] = (None, n)
            elif d.get("Type") == "XRef":
                self.trailer.update({k: v for k, v in d.items() if k in ("Root", "Encrypt", "Info")})
            elif d.get("Type") == "Catalog" and "Root" not in self.trailer:
                self.trailer["Root"] = Ref(n)
        if "Root" not in self.trailer:
            for n in list(self.where):
                d = self.get(Ref(n))
                if isinstance(d, dict) and d.get("Type") == "Catalog":
                    self.trailer["Root"] = Ref(n)

    # -------- objets
    def object_at(self, p, n=None):
        lx = Lexer(self.data, p)
        num, _gen, word = lx.next(), lx.next(), lx.next()
        if word != "obj" or n is not None and num != n:
            raise PdfError("objet introuvable")
        v = lx.next()
        if isinstance(v, int):                          # un objet qui n'est qu'un renvoi
            q = lx.pos
            if lx.next() == 0 and lx.next() == "R":
                return Ref(v)
            lx.pos = q
        if isinstance(v, dict):
            m = re.compile(rb"[\0\t\n\f\r ]*(?:%[^\r\n]*[\r\n]+)?stream(\r\n|\n|\r)").match(self.data, lx.pos)
            if m:
                a, ln = m.end(), self.get(v.get("Length"))
                if not isinstance(ln, int) or not re.match(rb"\s*endstream", self.data[a + ln:a + ln + 20]):
                    e = self.data.find(b"endstream", a)
                    ln = (e if e >= 0 else len(self.data)) - a
                return Stream(v, (a, ln), num)
        return v

    def pack(self, n):
        if n not in self.packs:
            s = self.object_at(self.where[n][0], n)
            d, lx = self.read(s), Lexer(self.read(s))
            head = [lx.next() for _ in range(2 * min(int(self.get(s.d["N"])), 200000))]
            first, out = int(self.get(s.d["First"])), {}
            for a, b in zip(head[::2], head[1::2]):
                out[a] = (d, first + b)
            self.packs[n] = out
        return self.packs[n]

    def get(self, v, depth=0):
        """Suit les renvois jusqu'à l'objet"""
        while isinstance(v, Ref):
            depth += 1
            if depth > 30:
                return None
            n = v.n
            if n not in self.cache:
                w = self.where.get(n)
                if w is None or n in self.busy:
                    return None
                self.busy.add(n)
                try:
                    if w[1] is None:
                        self.cache[n] = self.object_at(w[0], n)
                    else:
                        d, p = self.pack(w[1]).get(n, (b"null", 0))
                        self.cache[n] = Lexer(d, p).next()
                except PdfError:
                    if w[1] is None and self.cache.get("scan") is None:
                        raise
                    self.cache[n] = None
                finally:
                    self.busy.discard(n)
            v = self.cache[n]
        return v

    def dict(self, v):
        v = self.get(v)
        return v.d if isinstance(v, Stream) else v if isinstance(v, dict) else {}

    def list(self, v):
        v = self.get(v)
        return [self.get(x) for x in v] if isinstance(v, list) else []

    def filters(self, s):
        f, p = self.get(s.d.get("Filter", s.d.get("F"))), self.get(s.d.get("DecodeParms", s.d.get("DP")))
        f = [NAMES.get(self.get(x), self.get(x)) for x in (f if isinstance(f, list) else [f] if f else [])]
        p = [self.dict(x) for x in p] if isinstance(p, list) else [p or {}]
        return list(zip(f, p + [{}] * (len(f) - len(p))))

    def raw(self, s):
        return self.data[s.raw[0]:s.raw[0] + s.raw[1]] if isinstance(s.raw, tuple) else s.raw

    def read(self, s, pictures=False):
        """Contenu décompressé. pictures : s'arrête devant une image compressée → (octets, filtre restant ou None)"""
        if s.out is None:
            d, rest = self.raw(s), None
            for f, p in self.filters(s):
                p = {k: self.get(v) for k, v in p.items()}
                if f == "FlateDecode":
                    d = predict(inflate(d), p)
                elif f == "LZWDecode":
                    d = predict(lzw(d, p.get("EarlyChange", 1)), p)
                elif f == "ASCII85Decode":
                    d = ascii85(d)
                elif f == "ASCIIHexDecode":
                    q = re.sub(rb"[^0-9A-Fa-f]", b"", d.split(b">")[0])
                    d = bytes.fromhex((q + b"0" * (len(q) % 2)).decode())
                elif f == "RunLengthDecode":
                    d = runs(d)
                elif f != "Crypt":
                    rest = f
                    break
            self.spent += len(d)
            if self.spent > MAX_TOTAL:
                raise PdfError("Fichier trop volumineux")
            s.out = d, rest
        return s.out if pictures else s.out[0]

    # -------- pages
    _pages = None

    def pages(self):
        if self._pages is None:
            out, seen = [], set()

            def walk(r, got, deep=0):
                d = self.dict(r)
                if id(d) in seen or deep > DEPTH or len(out) > 2000:
                    return
                seen.add(id(d))
                got = {**got, **{k: d[k] for k in ("MediaBox", "CropBox", "Resources", "Rotate") if k in d}}
                if "Kids" in d:
                    for k in self.get(d["Kids"]) or []:
                        walk(k, got, deep + 1)
                elif d:
                    out.append({**got, **d})
            walk(self.dict(self.trailer.get("Root")).get("Pages"), {})
            self._pages = out
        return self._pages
