"""Lettres d'une police CFF (Type 2), incluses dans un PDF ou un .ai"""
import struct
from .shapes2d import IDENT, Path, mul

SID = """.notdef space exclam quotedbl numbersign dollar percent ampersand quoteright parenleft parenright asterisk plus comma hyphen period slash zero one two three four five six seven eight nine colon semicolon less equal greater question at
A B C D E F G H I J K L M N O P Q R S T U V W X Y Z bracketleft backslash bracketright asciicircum underscore quoteleft a b c d e f g h i j k l m n o p q r s t u v w x y z braceleft bar braceright asciitilde exclamdown cent sterling fraction yen
florin section currency quotesingle quotedblleft guillemotleft guilsinglleft guilsinglright fi fl endash dagger daggerdbl periodcentered paragraph bullet quotesinglbase quotedblbase quotedblright guillemotright ellipsis perthousand questiondown grave
acute circumflex tilde macron breve dotaccent dieresis ring cedilla hungarumlaut ogonek caron emdash AE ordfeminine Lslash Oslash OE ordmasculine ae dotlessi lslash oslash oe germandbls onesuperior logicalnot mu trademark Eth onehalf plusminus Thorn
onequarter divide brokenbar degree thorn threequarters twosuperior registered minus eth multiply threesuperior copyright Aacute Acircumflex Adieresis Agrave Aring Atilde Ccedilla Eacute Ecircumflex Edieresis Egrave Iacute Icircumflex Idieresis Igrave
Ntilde Oacute Ocircumflex Odieresis Ograve Otilde Scaron Uacute Ucircumflex Udieresis Ugrave Yacute Ydieresis Zcaron aacute acircumflex adieresis agrave aring atilde ccedilla eacute ecircumflex edieresis egrave iacute icircumflex idieresis igrave ntilde
oacute ocircumflex odieresis ograve otilde scaron uacute ucircumflex udieresis ugrave yacute ydieresis zcaron""".split()


# ---------------------------------------------------------------- CFF
def number(d, b, i):
    """Le nombre qui commence par l'octet b : sa valeur, et où continue la lecture"""
    if b == 28:
        return struct.unpack(">h", d[i:i + 2])[0], i + 2
    if b < 247:
        return b - 139, i
    if b < 255:
        return (b - 247) * 256 + d[i] + 108 if b < 251 else -(b - 251) * 256 - d[i] - 108, i + 1
    return struct.unpack(">i", d[i:i + 4])[0] / 65536, i + 4


def chain(curve, st, b):
    """Des courbes à la suite, dont les bouts sont à plat ou debout"""
    if b in (26, 27):
        k = len(st) % 4
        extra = st[0] if k else 0
        for k in range(k, len(st) - 3, 4):
            q = st[k:k + 4]
            curve(extra, q[0], q[1], q[2], 0, q[3]) if b == 26 else curve(q[0], extra, q[1], q[2], q[3], 0)
            extra = 0
    elif b in (30, 31):
        flat, n = b == 31, len(st)
        k = 0
        while n - k >= 4:
            q, last = st[k:k + 4], st[k + 4] if n - k == 5 else 0
            curve(q[0], 0, q[1], q[2], last, q[3]) if flat else curve(0, q[0], q[1], q[2], q[3], last)
            flat, k = not flat, k + 4


def flex(curve, s, b):
    """Deux courbes presque plates, écrites en une fois"""
    if b == 35:
        curve(*s[:6])
        curve(*s[6:12])
    elif b == 34:
        curve(s[0], 0, s[1], s[2], s[3], 0)
        curve(s[4], 0, s[5], -s[2], s[6], 0)
    elif b == 36:
        curve(*s[:5], 0)
        curve(s[5], 0, *s[6:9], -(s[1] + s[3] + s[7]))
    elif b == 37:
        dx, dy = s[0] + s[2] + s[4] + s[6] + s[8], s[1] + s[3] + s[5] + s[7] + s[9]
        curve(*s[:6])
        curve(*s[6:10], *((s[10], -dy) if abs(dx) > abs(dy) else (-dx, s[10])))


class CFF:
    def __init__(self, d):
        self.d = d
        _names, p = self.index(d[2])
        tops, p = self.index(p)
        strings, p = self.index(p)
        self.gsubr, p = self.index(p)
        top = self.dict(*tops[0])
        self.top, self.m = top, tuple(top.get((12, 7), (.001, 0, 0, .001, 0, 0)))
        self.glyphs = self.index(int(top[17][0]))[0]
        n, self.cid = len(self.glyphs), (12, 30) in top
        self.privs, self.select = [], None
        if self.cid:
            for a, b in self.index(int(top[12, 36][0]))[0]:
                f = self.dict(a, b)
                self.privs.append((self.private(f), tuple(f.get((12, 7), ())) or None))
            self.select = self.fdselect(int(top[12, 37][0]), n)
            if (12, 7) not in top and any(m for _p, m in self.privs):
                self.m = IDENT
        else:
            self.privs.append((self.private(top), None))
        self.charset, c = [0], int(top.get(15, [0])[0])
        if c > 2:
            f, c = d[c], c + 1
            while len(self.charset) < n and c < len(d):
                if f == 0:
                    self.charset.append(struct.unpack(">H", d[c:c + 2])[0])
                    c += 2
                else:
                    a = struct.unpack(">H", d[c:c + 2])[0]
                    left = d[c + 2] if f == 1 else struct.unpack(">H", d[c + 2:c + 4])[0]
                    self.charset += range(a, a + left + 1)
                    c += 3 if f == 1 else 4
        else:
            self.charset = list(range(n))
        text = lambda s: SID[s] if s < len(SID) else d[slice(*strings[s - 391])].decode("latin-1") if 0 <= s - 391 < len(strings) else ""
        self.byname = {} if self.cid else {text(s): g for g, s in list(enumerate(self.charset))[:n][::-1]}
        self.bycid = {s: g for g, s in enumerate(self.charset[:n])} if self.cid else {}
        self.codes = {}
        e = int(top.get(16, [0])[0])
        if e > 1 and not self.cid:                      # codage propre à la police
            f, k, c = d[e] & 127, d[e + 1], e + 2
            if f == 0:
                self.codes = {d[c + i]: i + 1 for i in range(k)}
            else:
                g = 1
                for i in range(k):
                    for q in range(d[c + 2 * i + 1] + 1):
                        self.codes[d[c + 2 * i] + q] = g
                        g += 1

    def index(self, p):
        d = self.d
        n = struct.unpack(">H", d[p:p + 2])[0]
        if not n:
            return [], p + 2
        s, a = d[p + 2], p + 3
        O = [int.from_bytes(d[a + s * i:a + s * i + s], "big") for i in range(n + 1)]
        base = a + s * (n + 1) - 1
        return [(base + x, base + y) for x, y in zip(O, O[1:])], base + O[-1]

    def dict(self, i, end):
        d, out, st = self.d, {}, []
        while i < end:
            b = d[i]
            i += 1
            if b <= 21:
                if b == 12:
                    b, i = (12, d[i]), i + 1
                out[b], st = st, []
            elif b == 28:
                st.append(struct.unpack(">h", d[i:i + 2])[0])
                i += 2
            elif b == 29:
                st.append(struct.unpack(">i", d[i:i + 4])[0])
                i += 4
            elif b == 30:
                s = ""
                while i < end:
                    v = d[i]
                    i += 1
                    for q in (v >> 4, v & 15):
                        s += "0123456789.EE -"[q] if q < 11 else "E-" if q == 12 else "-" if q == 14 else ""
                    if v & 15 == 15 or v >> 4 == 15:
                        break
                try:
                    st.append(float(s))
                except ValueError:
                    st.append(0.0)
            elif b >= 32:
                st.append(b - 139 if b < 247 else (b - 247) * 256 + d[i] + 108 if b < 251 else -(b - 251) * 256 - d[i] - 108)
                i += b >= 247
        return out

    def private(self, f):
        if 18 not in f or len(f[18]) < 2:
            return []
        n, a = int(f[18][0]), int(f[18][1])
        p = self.dict(a, a + n)
        return self.index(a + int(p[19][0]))[0] if 19 in p else []

    def fdselect(self, p, n):
        d = self.d
        if d[p] == 0:
            return list(d[p + 1:p + 1 + n])
        k, out = struct.unpack(">H", d[p + 1:p + 3])[0], []
        for i in range(k):
            a, f, b = struct.unpack(">HBH", d[p + 3 + 3 * i:p + 8 + 3 * i])
            out += [f] * (b - a)
        return out

    def draw(self, g, m=IDENT):
        if not 0 <= g < len(self.glyphs):
            return []
        fd = self.select[g] if self.select and g < len(self.select) else 0
        subrs, own = self.privs[fd] if fd < len(self.privs) else ([], None)
        M = mul(m, self.m if own is None else mul(self.m, own))
        P, st, steps = Path(M), [], [0]
        x = y = hints = 0
        d = self.d
        bias = lambda L: 107 if len(L) < 1240 else 1131 if len(L) < 33900 else 32768
        done = False

        def move(dx, dy):
            nonlocal x, y
            if P.cur:
                P.close()
            x, y = x + dx, y + dy
            P.move(x, y)

        def line(dx, dy):
            nonlocal x, y
            x, y = x + dx, y + dy
            P.line(x, y)

        def curve(a, b, c, e, f, h):
            nonlocal x, y
            x1, y1 = x + a, y + b
            x2, y2 = x1 + c, y1 + e
            x, y = x2 + f, y2 + h
            P.curve(x1, y1, x2, y2, x, y)

        def run(i, end, deep):
            nonlocal hints, done, st
            while i < end and not done:
                steps[0] += 1
                if steps[0] > 200000:
                    raise ValueError("glyphe trop long")
                b = d[i]
                i += 1
                if b >= 32 or b == 28:
                    v, i = number(d, b, i)
                    st.append(v)
                    continue
                if b in (1, 3, 18, 23):
                    hints += len(st) // 2
                elif b in (19, 20):
                    hints += len(st) // 2
                    i += (hints + 7) // 8
                elif b == 21:
                    move(*st[-2:])
                elif b == 22:
                    move(st[-1], 0)
                elif b == 4:
                    move(0, st[-1])
                elif b == 5:
                    for k in range(0, len(st) - 1, 2):
                        line(st[k], st[k + 1])
                elif b in (6, 7):
                    for k, v in enumerate(st):
                        line(v, 0) if (k % 2 == 0) == (b == 6) else line(0, v)
                elif b in (8, 24):
                    n = len(st) // 6 * 6 if b == 8 else (len(st) - 2) // 6 * 6
                    for k in range(0, n, 6):
                        curve(*st[k:k + 6])
                    if b == 24:
                        line(*st[n:n + 2])
                elif b == 25:
                    n = len(st) - 6
                    for k in range(0, n - 1, 2):
                        line(st[k], st[k + 1])
                    curve(*st[n:n + 6])
                elif b in (26, 27, 30, 31):
                    chain(curve, st, b)
                elif b in (10, 29):
                    L = subrs if b == 10 else self.gsubr
                    k = int(st.pop()) + bias(L)
                    if deep < 12 and 0 <= k < len(L):
                        run(*L[k], deep + 1)
                    continue
                elif b == 11:
                    return
                elif b == 14:
                    done = True
                elif b == 12:
                    b, i = d[i], i + 1
                    flex(curve, st, b)
                st = []
        try:
            run(*self.glyphs[g], 0)
        except (ValueError, IndexError, TypeError, struct.error):
            pass
        if P.cur:
            P.close()
        return P.done()
