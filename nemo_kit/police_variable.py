"""Lire une police variable (TrueType) : ses axes, et, pour ceux qu'on veut régler, les polices fixes dont le mélange redonne tous les états.
Une police variable garde un dessin de départ et des écarts. Chaque écart compte plus ou moins selon la place du réglage dans sa zone ; dessin = départ + somme des écarts pesés.
Ici, chaque zone devient une police fixe « départ + cet écart ». Ses lettres ont les mêmes points, dans le même ordre, que celles de départ : des nœuds savent donc les mélanger, sans le kit."""
import struct
from array import array
import sys

MOTS = {"wght": "Graisse", "wdth": "Largeur", "slnt": "Inclinaison", "ital": "Italique", "opsz": "Taille optique", "GRAD": "Contraste de graisse"}
MAX_GLYPHES, MAX_ZONES = 6000, 14


class Refus(Exception):
    """Une phrase à montrer telle quelle"""


def _tables(b):
    if b[:4] not in (b"\0\1\0\0", b"true"):
        return {}
    n = struct.unpack(">H", b[4:6])[0]
    return {b[k:k + 4].decode("latin-1"): b[slice(*(lambda o, l: (o, o + l))(*struct.unpack(">II", b[k + 8:k + 16])))] for k in range(12, 12 + 16 * n, 16)}


def _nom(t, i):
    """Un mot de la table des noms, en anglais"""
    if "name" not in t:
        return ""
    d, out = t["name"], ""
    n, base = struct.unpack(">HH", d[2:6])
    for k in range(n):
        plat, _e, lang, kind, size, at = struct.unpack(">6H", d[6 + 12 * k:18 + 12 * k])
        if kind == i and (not out or lang == 0x409):
            out = d[base + at:base + at + size].decode("utf-16-be" if plat in (0, 3) else "mac-roman", "replace")
    return out


def axes(b):
    """[(étiquette, nom, plus petit, départ, plus grand)] ; vide quand la police n'est pas variable, ou pas lisible ici"""
    try:
        t = _tables(b)
        if not {"fvar", "gvar", "glyf", "loca", "hmtx", "cmap", "maxp", "head", "hhea"} <= set(t):
            return []
        d = t["fvar"]
        at, _r, n, size = struct.unpack(">4H", d[4:12])
        out = []
        for k in range(n):
            tag, lo, mid, hi, _f, i = struct.unpack(">4s3iHH", d[at + k * size:at + k * size + 20])
            tag = tag.decode("latin-1")
            out.append((tag, MOTS.get(tag) or _nom(t, i) or tag, lo / 65536, mid / 65536, hi / 65536))
        return out
    except (struct.error, IndexError, ValueError):
        return []


def _avar(t, n):
    """La correspondance entre le réglage ramené de -1 à 1 et la place dans les zones, axe par axe : [(avant, après)]"""
    neutre = [[(-1.0, -1.0), (0.0, 0.0), (1.0, 1.0)] for _ in range(n)]
    d = t.get("avar")
    if not d or struct.unpack(">H", d[:2])[0] != 1:
        return neutre
    out, p = [], 8
    for _ in range(n):
        m = struct.unpack(">H", d[p:p + 2])[0]
        L = struct.unpack(f">{2 * m}h", d[p + 2:p + 2 + 4 * m])
        out.append([(L[k] / 16384, L[k + 1] / 16384) for k in range(0, 2 * m, 2)])
        p += 2 + 4 * m
    return [q if len(q) > 2 else neutre[0] for q in out]


# ---------------------------------------------------------------- les écarts
def _numeros(d, p):
    """Les points que touche un écart → (liste, ou None pour tous ; place suivante)"""
    n = d[p]
    p += 1
    if n & 0x80:
        n = (n & 0x7F) << 8 | d[p]
        p += 1
    if not n:
        return None, p
    out, last = [], 0
    while len(out) < n:
        c = d[p]
        p += 1
        for _ in range((c & 0x7F) + 1):
            if c & 0x80:
                last += d[p] << 8 | d[p + 1]
                p += 2
            else:
                last += d[p]
                p += 1
            out.append(last)
    return out, p


def _ecarts(d, p, n):
    out = []
    while len(out) < n:
        c = d[p]
        p, m = p + 1, (c & 0x3F) + 1
        if c & 0x80:
            out += [0] * m
        elif c & 0x40:
            out += struct.unpack(f">{m}h", d[p:p + 2 * m])
            p += 2 * m
        else:
            out += struct.unpack(f">{m}b", d[p:p + m])
            p += m
    return out, p


def _entre(xs, dx, touches, bouts):
    """Les points non touchés suivent leurs voisins du même contour"""
    a = 0
    for z in bouts:
        L = [k for k in range(a, z + 1) if k in touches]
        for q, i in enumerate(L):
            j = L[(q + 1) % len(L)]
            k = i + 1 if i < z else a
            while k != j and k not in touches:
                u, v, x = xs[i], xs[j], xs[k]
                du, dv = dx[i], dx[j]
                if u > v:
                    u, v, du, dv = v, u, dv, du
                dx[k] = (du if du == dv else 0) if u == v else du if x <= u else dv if x >= v else du + (x - u) * (dv - du) / (v - u)
                k = k + 1 if k < z else a
        a = z + 1


class Dessins:                                          # les lettres d'une police TrueType
    def __init__(self, b):
        t = self.t = _tables(b)
        if not {"glyf", "loca", "hmtx", "cmap", "maxp", "head", "hhea"} <= set(t):
            raise Refus("Le format de cette police n'est pas lu")
        self.n = struct.unpack(">H", t["maxp"][4:6])[0]
        long = struct.unpack(">h", t["head"][50:52])[0]
        self.loca = struct.unpack(f">{self.n + 1}{'I' if long else 'H'}", t["loca"][:(self.n + 1) * (4 if long else 2)])
        if not long:
            self.loca = [2 * k for k in self.loca]
        m = struct.unpack(">H", t["hhea"][34:36])[0]
        H = struct.unpack(f">{'Hh' * m}{self.n - m}h", t["hmtx"][:4 * m + 2 * (self.n - m)])
        self.large = [H[2 * min(k, m - 1)] for k in range(self.n)]
        self.bord = [H[2 * k + 1] if k < m else H[m + k] for k in range(self.n)]
        self._lus = {}

    # ------------------------------------------------ dessins
    def glyphe(self, i):
        """("simple", xs, ys, sur la courbe ?, bouts) ou ("compose", [(glyphe, x, y, matrice, drapeaux)]) ou None"""
        if i in self._lus:
            return self._lus[i]
        a, z = self.loca[i], self.loca[i + 1]
        d = self.t["glyf"][a:z]
        out = None
        if len(d) >= 10:
            nc = struct.unpack(">h", d[:2])[0]
            out = self._simple(d, nc) if nc >= 0 else self._compose(d)
        self._lus[i] = out
        return out

    @staticmethod
    def _simple(d, nc):
        bouts = struct.unpack(f">{nc}H", d[10:10 + 2 * nc])
        p = 10 + 2 * nc
        p += 2 + struct.unpack(">H", d[p:p + 2])[0]
        n, F = (bouts[-1] + 1 if nc else 0), []
        while len(F) < n:
            f = d[p]
            p += 1
            r = 1
            if f & 8:
                r += d[p]
                p += 1
            F += [f] * r
        out = []
        for court, meme in ((2, 16), (4, 32)):
            v, L = 0, []
            for f in F[:n]:
                if f & court:
                    v += d[p] if f & meme else -d[p]
                    p += 1
                elif not f & meme:
                    v += struct.unpack(">h", d[p:p + 2])[0]
                    p += 2
                L.append(v)
            out.append(L)
        return "simple", out[0], out[1], [f & 1 for f in F[:n]], bouts

    @staticmethod
    def _compose(d):
        p, out = 10, []
        while True:
            f, g = struct.unpack(">HH", d[p:p + 4])
            p += 4
            kind = ("hh" if f & 2 else "HH") if f & 1 else ("bb" if f & 2 else "BB")
            x, y = struct.unpack(">" + kind, d[p:p + struct.calcsize(kind)])
            p += struct.calcsize(kind)
            k = 1 if f & 8 else 2 if f & 0x40 else 4 if f & 0x80 else 0
            m = [v / 16384 for v in struct.unpack(f">{k}h", d[p:p + 2 * k])]
            p += 2 * k
            out.append((g, x, y, (1, 0, 0, 1) if not k else (m[0], 0, 0, m[0]) if k == 1 else (m[0], 0, 0, m[1]) if k == 2 else tuple(m), f))
            if not f & 0x20:
                return "compose", out

    def lettres(self):
        """{caractère: numéro de son dessin}"""
        d, out = self.t["cmap"], {}
        n = struct.unpack(">H", d[2:4])[0]
        for o in sorted({struct.unpack(">HHI", d[4 + 8 * k:12 + 8 * k])[2] for k in range(n)}):
            f = struct.unpack(">H", d[o:o + 2])[0]
            if f == 4:
                self._cmap4(d, o, out)
            elif f == 12:
                for k in range(struct.unpack(">I", d[o + 12:o + 16])[0]):
                    a, z, g = struct.unpack(">3I", d[o + 16 + 12 * k:o + 28 + 12 * k])
                    out |= {c: g + c - a for c in range(a, min(z, a + self.n) + 1)}
        return out

    def utiles(self):
        """Les dessins qu'une touche du clavier atteint"""
        L = sorted(g for g in {0, *self.lettres().values()} if g < self.n)
        if len(L) > MAX_GLYPHES:
            raise Refus("Cette police a trop de caractères pour être réglée ici")
        return L

    @staticmethod
    def _cmap4(d, o, out):
        n = struct.unpack(">H", d[o + 6:o + 8])[0] // 2
        lit = lambda k, c: struct.unpack(f">{n}{c}", d[k:k + 2 * n])
        fins, debuts, deltas, sauts = lit(o + 14, "H"), lit(o + 16 + 2 * n, "H"), lit(o + 16 + 4 * n, "h"), lit(o + 16 + 6 * n, "H")
        for k in range(n):
            for c in range(debuts[k], fins[k] + 1):
                if sauts[k]:
                    p = o + 16 + 6 * n + 2 * k + sauts[k] + 2 * (c - debuts[k])
                    g = struct.unpack(">H", d[p:p + 2])[0] if p + 2 <= len(d) else 0
                    out[c] = (g + deltas[k]) & 0xFFFF if g else 0
                else:
                    out[c] = (c + deltas[k]) & 0xFFFF

    def ossature(self, i, fond=0):
        """Ce qui doit être pareil d'une police à l'autre pour mélanger deux dessins : les points de chaque contour"""
        q = self.glyphe(i) if i < self.n else None
        if q is None or fond > 6:
            return ()
        return (tuple(q[4]), tuple(q[3])) if q[0] == "simple" else tuple(self.ossature(c[0], fond + 1) for c in q[1])


class Variable(Dessins):
    def __init__(self, b, choix):
        """choix : les étiquettes des axes à régler ; les autres restent à leur départ"""
        self.axes = axes(b)
        if not self.axes:
            raise Refus("Cette police n'est pas variable, ou son format n'est pas lu")
        super().__init__(b)
        tags = [a[0] for a in self.axes]
        self.choix = [tags.index(c) for c in choix if c in tags]
        self.avar = _avar(self.t, len(tags))
        g = self.t["gvar"]
        na, ns, at, ng, fl, self.data = struct.unpack(">HHIHHI", g[4:20])
        self.partages = [self._place(g, at + 2 * na * k) for k in range(ns)]
        self.na = na
        self.ou = struct.unpack(f">{ng + 1}{'I' if fl & 1 else 'H'}", g[20:20 + (ng + 1) * (4 if fl & 1 else 2)])
        if not fl & 1:
            self.ou = [2 * k for k in self.ou]
        self._pris = {}

    def _place(self, d, p):
        return tuple(k / 16384 for k in struct.unpack(f">{self.na if hasattr(self, 'na') else len(self.axes)}h", d[p:p + 2 * len(self.axes)]))

    # ------------------------------------------------ écarts d'un dessin
    def variations(self, i):
        """{zone: (dx, dy)} ; les quatre derniers points disent la place et la largeur de la lettre"""
        if i in self._pris:
            return self._pris[i]
        q, out = self.glyphe(i), {}
        g, a, z = self.t["gvar"], self.data + self.ou[i], self.data + self.ou[i + 1]
        if z > a:
            xs, ys, bouts = ([], [], ()) if q is None else (q[1], q[2], q[4]) if q[0] == "simple" else ([c[1] for c in q[1]], [c[2] for c in q[1]], ())
            n = len(xs) + 4
            nt, at = struct.unpack(">HH", g[a:a + 4])
            p, d = a + 4, a + at
            tous, d = _numeros(g, d) if nt & 0x8000 else (None, d)
            for _ in range(nt & 0xFFF):
                size, ix = struct.unpack(">HH", g[p:p + 4])
                p += 4
                if ix & 0x8000:
                    peak = self._place(g, p)
                    p += 2 * self.na
                else:
                    peak = self.partages[ix & 0xFFF]
                lo, hi = tuple(min(v, 0.0) for v in peak), tuple(max(v, 0.0) for v in peak)
                if ix & 0x4000:
                    lo, hi = self._place(g, p), self._place(g, p + 2 * self.na)
                    p += 4 * self.na
                fin = d + size
                if all(not v or k in self.choix for k, v in enumerate(peak)) and any(peak):
                    e = d
                    pts, e = _numeros(g, e) if ix & 0x2000 else (tous, e)
                    m = n if pts is None else len(pts)
                    dx, e = _ecarts(g, e, m)
                    dy, e = _ecarts(g, e, m)
                    if pts is not None:
                        dx, dy = self._complete(pts, dx, dy, xs, ys, bouts, n)
                    zone = tuple((k, lo[k], peak[k], hi[k]) for k in self.choix if peak[k])
                    if zone in out:
                        dx, dy = [u + v for u, v in zip(dx, out[zone][0])], [u + v for u, v in zip(dy, out[zone][1])]
                    out[zone] = dx, dy
                d = fin
        self._pris[i] = out
        return out

    @staticmethod
    def _complete(pts, dx, dy, xs, ys, bouts, n):
        X, Y, T = [0] * n, [0] * n, set()
        for k, u, v in zip(pts, dx, dy):
            if k < n:
                X[k] += u
                Y[k] += v
                T.add(k)
        if bouts:
            _entre(xs, X, T, bouts)
            _entre(ys, Y, T, bouts)
        return X, Y

    # ------------------------------------------------ une police par zone
    def trace(self, i, zone, fond=0):
        """Le dessin d'une lettre dans cette zone, ses morceaux réunis → (xs, ys, sur, bouts, gauche, droite)"""
        q = self.glyphe(i)
        dx, dy = self.variations(i).get(zone) or ((0,) * 9999, (0,) * 9999)
        if q is None:
            X, Y, S, B, n = [], [], [], [], 0
            x0 = 0
        elif q[0] == "simple":
            n = len(q[1])
            X, Y, S, B = [u + v for u, v in zip(q[1], dx)], [u + v for u, v in zip(q[2], dy)], q[3], list(q[4])
            x0 = min(q[1], default=0)
        else:
            return self._reunit(i, q[1], zone, dx, dy, fond)
        g = x0 - self.bord[i] if n else 0
        return X, Y, S, B, g + dx[n], g + self.large[i] + dx[n + 1]

    def _reunit(self, i, morceaux, zone, dx, dy, fond):
        X, Y, S, B, n, garde = [], [], [], [], len(morceaux), None
        if fond > 6:
            raise Refus("Cette police est abîmée")
        for k, (g, x, y, (a, b, c, d), f) in enumerate(morceaux):
            x1, y1, s, bouts, u, v = self.trace(g, zone, fond + 1)
            px, py = [a * p + c * q for p, q in zip(x1, y1)], [b * p + d * q for p, q in zip(x1, y1)]
            if f & 2:
                ex, ey = x + dx[k], y + dy[k]
            else:                                       # accroché point sur point
                ex, ey = X[x] - px[y], Y[x] - py[y]
            B += [len(X) + q for q in bouts]
            X, Y, S = X + [p + ex for p in px], Y + [p + ey for p in py], S + s
            if f & 0x200:
                garde = u, v
        if garde is None:
            h = struct.unpack(">h", self.t["glyf"][self.loca[i] + 2:self.loca[i] + 4])[0] - self.bord[i]
            garde = h + dx[n], h + self.large[i] + dx[n + 1]
        return X, Y, S, B, *garde

    def zones(self):
        out = {}
        for i in self.utiles():
            for z in self.variations(i):
                out[z] = out.get(z, 0) + 1
            q = self.glyphe(i)
            for c in q[1] if q and q[0] == "compose" else ():
                for z in self.variations(c[0]):
                    out[z] = out.get(z, 0) + 1
        if len(out) > MAX_ZONES:
            raise Refus("Trop d'axes à la fois pour cette police : en régler moins")
        return sorted(out)

    def police(self, zone):
        """Les octets d'une police fixe : le dessin de départ, plus l'écart de cette zone"""
        glyf, loca, hm, points, tours = bytearray(), array("I", [0]), array("h"), 0, 0
        bons = set(self.utiles())
        mot = lambda v: max(-32768, min(32767, round(v)))
        for i in range(self.n):
            large, bord = self.large[i], 0
            if i in bons:
                X, Y, S, B, g, r = self.trace(i, zone)
                X, Y, large = [mot(v) for v in X], [mot(v) for v in Y], max(0, round(r - g))
                if X:
                    bord = mot(min(X) - g)
                    glyf += struct.pack(f">5h{len(B)}HH", len(B), min(X), min(Y), max(X), max(Y), *B, 0) + bytes(S)
                    for L in (X, Y):
                        glyf += struct.pack(f">{len(L)}h", *(mot(v - u) for u, v in zip([0, *L], L)))
                    glyf += b"\0" * (-len(glyf) % 4)
                    points, tours = max(points, len(X)), max(tours, len(B))
            loca.append(len(glyf))
            hm.extend((large if large < 32768 else 32767, bord))
        for L in (loca, hm):
            if sys.byteorder == "little":
                L.byteswap()
        t = {k: self.t[k] for k in ("cmap", "OS/2", "name", "kern") if k in self.t}
        head, hhea, maxp = bytearray(self.t["head"]), bytearray(self.t["hhea"]), bytearray(self.t["maxp"][:32].ljust(32, b"\0"))
        head[8:12], head[50:52], hhea[34:36], maxp[6:10] = b"\0\0\0\0", b"\0\1", struct.pack(">H", self.n), struct.pack(">HH", points, tours)
        maxp[10:32] = struct.pack(">11H", 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0)
        t |= {"head": bytes(head), "hhea": bytes(hhea), "maxp": bytes(maxp), "glyf": bytes(glyf), "loca": loca.tobytes(), "hmtx": hm.tobytes(), "post": struct.pack(">IIhhIIIII", 0x30000, 0, 0, 0, 0, 0, 0, 0, 0)}
        return _range(t)


def _range(t):
    """Les tables, remises dans un fichier de police"""
    n, somme = len(t), lambda b: sum(struct.unpack(f">{(len(b) + 3) // 4}I", b + b"\0" * (-len(b) % 4))) & 0xFFFFFFFF
    k = n.bit_length() - 1
    out, corps, at = struct.pack(">4s4H", b"\0\1\0\0", n, 16 << k, k, 16 * n - (16 << k)), b"", 12 + 16 * n
    for nom in sorted(t):
        out += nom.encode("latin-1") + struct.pack(">3I", somme(t[nom]), at + len(corps), len(t[nom]))
        corps += t[nom] + b"\0" * (-len(t[nom]) % 4)
    return out + corps


# ---------------------------------------------------------------- où l'on est dans les zones
def place(v, axe, avar):
    """Un réglage → sa place, de -1 à 1, telle que la police l'entend"""
    lo, mid, hi = axe[2:]
    x = max(lo, min(hi, v)) - mid
    x = x / (hi - mid) if x > 0 else x / (mid - lo) if x < 0 else 0.0
    for (a, u), (b, w) in zip(avar, avar[1:]):
        if a <= x <= b:
            return u if a == b else u + (x - a) * (w - u) / (b - a)
    return x


def part(zone, places):
    """Ce que pèse une zone quand les axes sont à ces places"""
    out = 1.0
    for k, lo, peak, hi in zone:
        x = places[k]
        if x == peak:
            continue
        if x <= lo or x >= hi:
            return 0.0
        out *= (x - lo) / (peak - lo) if x < peak else (hi - x) / (hi - peak)
    return out


def semblables(L):
    """Ces polices fixes (leurs octets) ont-elles des lettres faites des mêmes points ? C'est le cas des graisses d'une même famille, quand elles sortent d'une police variable"""
    D = [Dessins(b) for b in L]
    C = [d.lettres() for d in D]
    for c in range(33, 0x250):
        if len({d.ossature(m[c]) if c in m else None for d, m in zip(D, C)}) > 1:
            return False
    return True


def tentes(places):
    """Les zones qui passent d'une police fixe à la suivante, d'après leurs places sur l'axe ; celle de départ, à 0, n'en a pas"""
    L = sorted(places)
    out = {}
    for i, x in enumerate(L):
        if x:
            out[x] = ((0, L[i - 1] if i else x, x, L[i + 1] if i + 1 < len(L) else x),)
    return out


def meme_cadre(b, autre):
    """La même police fixe, avec le cadre de la première : Blender règle la taille des lettres sur ce cadre, et deux graisses n'auraient pas la même"""
    ou = lambda d: next(struct.unpack(">I", d[k + 8:k + 12])[0] for k in range(12, 12 + 16 * struct.unpack(">H", d[4:6])[0], 16) if d[k:k + 4] == b"head") + 36
    i, j = ou(b), ou(autre)
    return autre[:j] + b[i:i + 8] + autre[j + 8:]
