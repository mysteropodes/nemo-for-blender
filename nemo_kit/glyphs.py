"""Dessins des lettres incluses dans un PDF ou un .ai : polices TrueType et CFF (Type 2). Écrit d'après les normes OpenType, CFF et PDF."""
import re
import struct
import unicodedata
from .cff import CFF, SID
from .shapes2d import IDENT, Path, mul

SIGNS = dict(zip("""space exclam quotedbl numbersign dollar percent ampersand quotesingle parenleft parenright asterisk plus comma hyphen period slash zero one two three four five six seven eight nine colon semicolon less equal greater question at bracketleft backslash
bracketright asciicircum underscore grave braceleft bar braceright asciitilde quoteright quoteleft quotedblleft quotedblright quotesinglbase quotedblbase endash emdash bullet ellipsis dagger daggerdbl perthousand guilsinglleft guilsinglright fraction Euro trademark
fi fl florin minus dotlessi exclamdown cent sterling currency yen brokenbar section dieresis copyright ordfeminine guillemotleft logicalnot registered macron degree plusminus twosuperior threesuperior acute mu paragraph periodcentered cedilla onesuperior
ordmasculine guillemotright onequarter onehalf threequarters questiondown multiply divide AE ae OE oe Oslash oslash germandbls Eth eth Thorn thorn Lslash lslash circumflex tilde caron breve ring dotaccent ogonek hungarumlaut nbspace""".split(),
                 " !\"#$%&'()*+,-./0123456789:;<=>?@[\\]^_`{|}~’‘“”‚„–—•…†‡‰‹›⁄€™ﬁﬂƒ−ı¡¢£¤¥¦§¨©ª«¬®¯°±²³´µ¶·¸¹º»¼½¾¿×÷ÆæŒœØøßÐðÞþŁłˆ˜ˇ˘˚˙˛˝\xa0"))
ACCENTS = {"acute": "\u0301", "grave": "\u0300", "circumflex": "\u0302", "tilde": "\u0303", "dieresis": "\u0308", "ring": "\u030a", "cedilla": "\u0327", "caron": "\u030c", "macron": "\u0304", "breve": "\u0306", "ogonek": "\u0328", "dotaccent": "\u0307", "hungarumlaut": "\u030b"}


def char(name):
    """Caractère d'un nom de glyphe (« eacute » → é), ou vide"""
    base = name.split(".")[0]
    if base in SIGNS:
        return SIGNS[base]
    if len(base) == 1:
        return base
    m = re.fullmatch(r"uni([0-9A-Fa-f]{4})+|u([0-9A-Fa-f]{4,6})", base)
    if m:
        try:
            return chr(int(m[2] or base[3:7], 16))
        except ValueError:
            return ""
    if base[1:] in ACCENTS:
        c = unicodedata.normalize("NFC", base[0] + ACCENTS[base[1:]])
        return c if len(c) == 1 else ""
    return ""


NAME = {}
for _n in [*SIGNS, *SID, *(a + b for a in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz" for b in ("", *ACCENTS))]:
    _c = char(_n)
    if _c:
        NAME.setdefault(_c, _n)


# ---------------------------------------------------------------- TrueType
class TrueType:
    def __init__(self, d):
        if d[:4] == b"ttcf":
            d = d[struct.unpack(">I", d[12:16])[0]:]
        n = struct.unpack(">H", d[4:6])[0]
        T = {}
        for i in range(n):
            k, _c, a, s = struct.unpack(">4sIII", d[12 + 16 * i:28 + 16 * i])
            T[k] = d[a:a + s]
        self.t, self.cff = T, None
        if b"CFF " in T:
            self.cff = CFF(T[b"CFF "])
        head = T.get(b"head", b"")
        self.upem = struct.unpack(">H", head[18:20])[0] or 1000 if len(head) >= 54 else 1000
        if not self.cff:
            long = struct.unpack(">h", head[50:52])[0]
            loca = T[b"loca"]
            self.loca = struct.unpack(f">{len(loca) // 4}I", loca[:len(loca) // 4 * 4]) if long else [2 * v for v in struct.unpack(f">{len(loca) // 2}H", loca[:len(loca) // 2 * 2])]
        self.maps = self.cmap(T.get(b"cmap", b""))

    def cmap(self, d):
        out = {}
        for i in range(struct.unpack(">H", d[2:4])[0] if len(d) > 4 else 0):
            p, e, a = struct.unpack(">HHI", d[4 + 8 * i:12 + 8 * i])
            s, m = d[a:], {}
            try:
                f = struct.unpack(">H", s[:2])[0]
                if f == 0:
                    m = dict(enumerate(s[6:262]))
                elif f == 6:
                    first, n = struct.unpack(">HH", s[6:10])
                    m = {first + k: v for k, v in enumerate(struct.unpack(f">{n}H", s[10:10 + 2 * n]))}
                elif f == 4:
                    n = struct.unpack(">H", s[6:8])[0] // 2
                    row = lambda k: struct.unpack(f">{n}H", s[k:k + 2 * n])
                    E, S, D, R = row(14), row(16 + 2 * n), row(16 + 4 * n), row(16 + 6 * n)
                    for k in range(n):
                        for c in range(S[k], min(E[k], 0xFFFE) + 1):
                            if R[k] == 0:
                                g = c + D[k] & 0xFFFF
                            else:
                                q = 16 + 6 * n + 2 * k + R[k] + 2 * (c - S[k])
                                g = struct.unpack(">H", s[q:q + 2])[0]
                                g = g + D[k] & 0xFFFF if g else 0
                            if g:
                                m[c] = g
                elif f == 12:
                    for k in range(min(struct.unpack(">I", s[12:16])[0], 20000)):
                        a0, b0, g0 = struct.unpack(">III", s[16 + 12 * k:28 + 12 * k])
                        for c in range(a0, min(b0, a0 + 70000) + 1):
                            m[c] = g0 + c - a0
            except struct.error:
                pass
            out[p, e] = {k: v for k, v in m.items() if v}
        return out

    def gid(self, code, uni):
        for k in ((3, 1), (3, 10), (0, 3), (0, 4), (0, 1)):
            if uni and self.maps.get(k, {}).get(ord(uni[0])):
                return self.maps[k][ord(uni[0])]
        for k in ((3, 0), (1, 0)):
            m = self.maps.get(k, {})
            for c in (code, 0xF000 + code):
                if m.get(c):
                    return m[c]
        return next((m[code] for m in self.maps.values() if m.get(code)), 0)

    def draw(self, g, m=IDENT, deep=0):
        if self.cff:
            return self.cff.draw(g, m)
        if g + 1 >= len(self.loca) or deep > 6:
            return []
        d = self.t[b"glyf"][self.loca[g]:self.loca[g + 1]]
        if len(d) < 10:
            return []
        n, i = struct.unpack(">h", d[:2])[0], 10
        s = 1 / self.upem if not deep else 1
        m = mul(m, (s, 0, 0, s, 0, 0))
        if n < 0:
            out = []
            while True:
                f, sub = struct.unpack(">HH", d[i:i + 4])
                i += 4
                x, y = struct.unpack(">hh" if f & 1 else ">bb", d[i:i + (4 if f & 1 else 2)])
                i += 4 if f & 1 else 2
                a, b, c, e = 1, 0, 0, 1
                k = 1 if f & 8 else 2 if f & 0x40 else 4 if f & 0x80 else 0
                v = [q / 16384 for q in struct.unpack(f">{k}h", d[i:i + 2 * k])]
                i += 2 * k
                a, b, c, e = (v[0], 0, 0, v[0]) if k == 1 else (v[0], 0, 0, v[1]) if k == 2 else v if k == 4 else (1, 0, 0, 1)
                out += self.draw(sub, mul(m, (a, b, c, e, x if f & 2 else 0, y if f & 2 else 0)), deep + 1)
                if not f & 0x20 or len(out) > 2000:
                    return out
        ends = struct.unpack(f">{n}H", d[i:i + 2 * n])
        i += 2 * n
        i += 2 + struct.unpack(">H", d[i:i + 2])[0]
        N, F = (ends[-1] + 1 if n else 0), []
        while len(F) < N:
            f = d[i]
            i += 1
            F.append(f)
            if f & 8:
                F += [f] * d[i]
                i += 1
        XY = []
        for short, same in ((2, 16), (4, 32)):
            v, L = 0, []
            for f in F[:N]:
                if f & short:
                    v += d[i] if f & same else -d[i]
                    i += 1
                elif not f & same:
                    v += struct.unpack(">h", d[i:i + 2])[0]
                    i += 2
                L.append(v)
            XY.append(L)
        P, a = Path(m), 0
        for e in ends:
            Q = [(XY[0][k], XY[1][k], F[k] & 1) for k in range(a, e + 1)]
            a = e + 1
            if len(Q) < 2:
                continue
            k = next((k for k, q in enumerate(Q) if q[2]), None)
            if k is None:                               # aucun point sur la courbe : partir d'un milieu
                Q.insert(0, ((Q[0][0] + Q[-1][0]) / 2, (Q[0][1] + Q[-1][1]) / 2, 1))
                k = 0
            Q = Q[k:] + Q[:k + 1]
            P.move(*Q[0][:2])
            c = None
            for x, y, on in Q[1:]:
                if on:
                    P.quad(*c, x, y) if c else P.line(x, y)
                    c = None
                else:
                    if c:
                        P.quad(*c, (c[0] + x) / 2, (c[1] + y) / 2)
                    c = x, y
            P.close()
        return P.done()


# ---------------------------------------------------------------- police d'un PDF
def tounicode(d):
    from .pdf import END, Lexer
    lx, out, st = Lexer(d), {}, []
    text = lambda b: b.decode("utf-16-be", "replace") if len(b) > 1 else b.decode("latin-1")
    while (x := lx.next()) is not END and len(out) < 70000:
        if x in ("beginbfchar", "beginbfrange") and isinstance(x, str):
            st = []
        elif x == "endbfchar":
            for a, b in zip(st[::2], st[1::2]):
                if isinstance(a, bytes) and isinstance(b, bytes):
                    out[int.from_bytes(a, "big")] = text(b)
        elif x == "endbfrange":
            for a, b, c in zip(st[::3], st[1::3], st[2::3]):
                if isinstance(a, bytes) and isinstance(b, bytes):
                    a, b = int.from_bytes(a, "big"), int.from_bytes(b, "big")
                    for k in range(min(b - a, 65535) + 1):
                        if isinstance(c, list):
                            if k < len(c) and isinstance(c[k], bytes):
                                out[a + k] = text(c[k])
                        elif isinstance(c, bytes) and c:
                            out[a + k] = text(c[:-1] + bytes([c[-1] + k & 255]))
        else:
            st.append(x)
    return out


class Font:
    """decode(octets) → [(code, texte, largeur, est-ce une espace ?)] ; draw(code, matrice) → tracés, 1 cadratin = 1"""

    def __init__(self, pdf, f):
        self.pdf, self.wide = pdf, f.get("Subtype") == "Type0"
        self.name = str(pdf.get(f.get("BaseFont")) or "").split("+")[-1]
        q = pdf.get(f.get("ToUnicode"))
        self.uni = tounicode(pdf.read(q)) if hasattr(q, "raw") else {}
        self.widths, self.face, self.names, self.cache = {}, None, {}, {}
        base = pdf.dict(pdf.list(f.get("DescendantFonts"))[0]) if self.wide else f
        if not isinstance(base, dict):
            base = {}
        fd = pdf.dict(base.get("FontDescriptor"))
        self.default = 1.0 if self.wide else (pdf.get(fd.get("MissingWidth")) or 0) / 1000
        self.kind = base.get("Subtype")
        if self.wide:
            self.default = (pdf.get(base.get("DW")) or 1000) / 1000
            W, i = pdf.list(base.get("W")), 0
            while i < len(W):
                if i + 1 < len(W) and isinstance(W[i + 1], list):
                    for k, v in enumerate(W[i + 1]):
                        self.widths[W[i] + k] = pdf.get(v) / 1000
                    i += 2
                elif i + 2 < len(W):
                    for k in range(W[i], min(W[i + 1], W[i] + 70000) + 1):
                        self.widths[k] = W[i + 2] / 1000
                    i += 3
                else:
                    break
            g = pdf.get(base.get("CIDToGIDMap"))
            self.gids = pdf.read(g) if hasattr(g, "raw") else None
        else:
            first = pdf.get(f.get("FirstChar")) or 0
            self.widths = {first + k: v / 1000 for k, v in enumerate(pdf.list(f.get("Widths"))) if isinstance(v, (int, float))}
            enc = pdf.get(f.get("Encoding"))
            b = enc if isinstance(enc, str) else pdf.get(enc.get("BaseEncoding")) if isinstance(enc, dict) else None
            self.symbolic = b is None and not isinstance(enc, dict)
            codec = {"MacRomanEncoding": "mac-roman", "WinAnsiEncoding": "cp1252"}.get(b, "cp1252")
            for c in range(32, 256):
                u = bytes([c]).decode(codec, "ignore")
                if u and u in NAME and (b or c < 127):
                    self.names[c] = NAME[u]
            if b is None:
                self.names.update({39: "quoteright", 96: "quoteleft"})
            if isinstance(enc, dict):
                c = 0
                for v in pdf.list(enc.get("Differences")):
                    if isinstance(v, int):
                        c = v
                    elif isinstance(v, str):
                        self.names[c] = str(v)
                        c += 1
        for k in ("FontFile2", "FontFile3"):
            s = pdf.get(fd.get(k))
            if hasattr(s, "raw"):
                d = pdf.read(s)
                try:
                    self.face = TrueType(d) if d[:4] in (b"\0\1\0\0", b"true", b"OTTO", b"ttcf") else CFF(d)
                except (struct.error, IndexError, KeyError, ValueError, TypeError):
                    self.face = None

    def decode(self, s):
        out = []
        codes = [s[i] << 8 | s[i + 1] for i in range(0, len(s) - 1, 2)] if self.wide else s
        for c in codes:
            u = self.uni.get(c) or ("" if self.wide else char(self.names.get(c, "")))
            out.append((c, u, self.widths.get(c, self.default), not self.wide and c == 32))
        return out

    def gid(self, c):
        f = self.face
        if self.wide:
            if isinstance(f, TrueType) and not f.cff:
                return struct.unpack(">H", self.gids[2 * c:2 * c + 2])[0] if self.gids and 2 * c + 1 < len(self.gids) else c
            f = f.cff if isinstance(f, TrueType) else f
            return f.bycid.get(c, 0) if f.cid else c
        n = self.names.get(c, "")
        if isinstance(f, TrueType) and not f.cff:
            return f.gid(c, "" if self.symbolic else char(n))
        f = f.cff if isinstance(f, TrueType) else f
        if self.symbolic and c in f.codes:
            return f.codes[c]
        return f.byname.get(n) or f.codes.get(c, 0)

    def draw(self, c, m):
        """None : la police n'est pas dans le fichier"""
        if self.face is None:
            return None
        if c not in self.cache:
            try:
                self.cache[c] = self.face.draw(self.gid(c))
            except (struct.error, IndexError, KeyError, ValueError, TypeError):
                self.cache[c] = []
        from .shapes2d import transform
        return transform(self.cache[c], m)
