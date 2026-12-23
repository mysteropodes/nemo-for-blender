"""Lire un fichier Photoshop (.psd, .psb) : calques à leur place avec leurs pixels, groupes, masques, masques d'écrêtage, opacités et modes. Écrit d'après la description publique du format."""
import math
import mmap
import os
import struct
import zlib
from collections import Counter
import numpy as np
from . import icc
from .modes import NAMES, pick
from .shapes2d import Doc, Grad, Group, Path, Picture, Shape

LAYERS, AREA = 4000, 2 ** 28
MODES = {"norm": "NORMAL", "pass": "NORMAL", "diss": "DISSOLVE", "dark": "DARKEN", "mul ": "MULTIPLY", "idiv": "COLOR_BURN", "lbrn": "LINEAR_BURN", "dkCl": "DARKER_COLOR", "lite": "LIGHTEN", "scrn": "SCREEN", "div ": "COLOR_DODGE", "lddg": "ADD", "lgCl": "LIGHTER_COLOR",
         "over": "OVERLAY", "sLit": "SOFT_LIGHT", "hLit": "HARD_LIGHT", "vLit": "VIVID_LIGHT", "lLit": "LINEAR_LIGHT", "pLit": "PIN_LIGHT", "hMix": "HARD_MIX", "diff": "DIFFERENCE", "smud": "EXCLUSION", "fsub": "SUBTRACT", "fdiv": "DIVIDE", "hue ": "HUE", "sat ": "SATURATION",
         "colr": "COLOR", "lum ": "LUMINOSITY"}
LONG = {b"LMsk", b"Lr16", b"Lr32", b"Layr", b"Mt16", b"Mt32", b"Mtrn", b"Alph", b"FMsk", b"lnk2", b"FEid", b"FXid", b"PxSD"}
ADJUST = {b"levl", b"curv", b"brit", b"blnc", b"blwh", b"hue ", b"hue2", b"selc", b"thrs", b"nvrt", b"post", b"mixr", b"grdm", b"phfl", b"expA", b"vibA", b"clrL", b"CgEd"}
CHANNELS = {0: 1, 1: 1, 2: 1, 3: 3, 4: 4, 8: 1, 9: 3}


class Bytes:
    """Lecture bornée : au-delà de la fin, une erreur claire"""

    def __init__(self, d, at=0, end=None):
        self.d, self.at, self.end = d, at, len(d) if end is None else min(end, len(d))

    def raw(self, n):
        if n < 0 or self.at + n > self.end:
            raise ValueError("Fichier Photoshop tronqué ou abîmé")
        self.at += n
        return self.d[self.at - n:self.at]

    def get(self, f):
        v = struct.unpack(">" + f, self.raw(struct.calcsize(">" + f)))
        return v[0] if len(v) == 1 else v

    def part(self, n):
        """Lecteur sur les n octets suivants, qui sont sautés ici"""
        if n < 0 or self.at + n > self.end:
            raise ValueError("Fichier Photoshop tronqué ou abîmé")
        self.at += n
        return Bytes(self.d, self.at - n, self.at)

    def left(self):
        return self.end - self.at


class Layer:
    def __init__(self):
        self.name, self.box, self.chan, self.key, self.opacity, self.fill = "", (0, 0, 0, 0), [], "norm", 255, 255
        self.clip = self.hidden = False
        self.kind, self.mask, self.tags = 0, None, {}


# ---------------------------------------------------------------- compressions
def packbits(d, counts, w):
    """PackBits, toutes les lignes à la fois → lignes × w"""
    d = np.frombuffer(d, np.uint8)
    h = len(counts)
    end = np.minimum(np.cumsum(counts.astype(np.int64)), len(d))
    pos = np.concatenate([[0], end[:-1]]) if h else end
    rows, src, size, lit, dst = [], [], [], [], []
    act, x = np.nonzero(pos < end)[0], np.zeros(h, np.int64)
    pos = pos.copy()
    while len(act):
        p = pos[act]
        n = d[p].astype(np.int64)
        copy, rep = n < 128, n > 128
        L = np.where(copy, n + 1, np.where(rep, 257 - n, 0))
        rows.append(act)
        src.append(p + 1)
        size.append(L)
        lit.append(copy)
        dst.append(x[act])
        x[act] += L
        pos[act] = p + np.where(copy, n + 2, np.where(rep, 2, 1))
        act = act[(pos[act] < end[act]) & (x[act] < w)]
    out = np.zeros((h, w), np.uint8)
    if not rows:
        return out
    rows, src, size, lit, dst = (np.concatenate(v) for v in (rows, src, size, lit, dst))
    for a in range(0, len(size), 1 << 20):              # par paquets, pour la mémoire
        s = size[a:a + (1 << 20)]
        k = np.repeat(np.arange(len(s)), s)
        step = np.arange(len(k)) - np.repeat(np.cumsum(s) - s, s)
        q = k + a
        X, P = dst[q] + step, src[q] + step * lit[q]
        good = (X < w) & (P < len(d))
        out[rows[q][good], X[good]] = d[P[good]]
    return out


def plane(b, how, w, h, depth, big, counts=None):
    """Un canal → tableau h × w brut (u8, u16 ou f32)"""
    row = (w + 7) // 8 if depth == 1 else w * depth // 8
    if how == 0:
        raw = np.frombuffer(b.raw(min(row * h, b.left())), np.uint8)
        a = np.zeros(row * h, np.uint8)
        a[:len(raw)] = raw
        a = a.reshape(h, row)
    elif how == 1:
        if counts is None:
            counts = np.frombuffer(b.raw(h * (4 if big else 2)), ">u4" if big else ">u2")
        a = packbits(b.raw(min(int(counts.sum()), b.left())), counts, row)
    elif how in (2, 3):
        raw = zlib.decompressobj().decompress(b.raw(b.left()), row * h)
        a = np.frombuffer(raw.ljust(row * h, b"\0"), np.uint8).reshape(h, row)
        if how == 3:
            if depth == 8:
                a = np.cumsum(a, 1, dtype=np.uint8)
            elif depth == 16:
                return np.cumsum(np.frombuffer(a.tobytes(), ">u2").reshape(h, w), 1, dtype=np.uint16)
            elif depth == 32:                           # octets rangés par poids, puis différences
                a = np.cumsum(a, 1, dtype=np.uint8).reshape(h, 4, w).transpose(0, 2, 1)
                return np.frombuffer(np.ascontiguousarray(a).tobytes(), ">f4").reshape(h, w).astype(np.float32)
    else:
        raise ValueError("Compression inconnue dans ce fichier Photoshop")
    if depth == 16:
        return np.frombuffer(a.tobytes(), ">u2").reshape(h, w).astype(np.uint16)
    if depth == 32:
        return np.frombuffer(a.tobytes(), ">f4").reshape(h, w).astype(np.float32)
    return 255 * (1 - np.unpackbits(a, axis=1)[:, :w]) if depth == 1 else a


def eight(a):
    """Canal ramené à 8 bits"""
    if a.dtype == np.uint16:
        return ((a.astype(np.uint32) * 255 + 32767) // 65535).astype(np.uint8)
    if a.dtype == np.float32:
        return (np.clip(np.nan_to_num(a), 0, 1) * 255 + .5).astype(np.uint8)
    return a.astype(np.uint8)


# ---------------------------------------------------------------- descripteurs (couleurs des calques de remplissage)
def describe(b, deep=0):
    """Descripteur → dictionnaire ; ce qui n'est pas compris arrête la lecture"""
    if deep > 12:
        raise ValueError("descripteur trop profond")
    key = lambda: (lambda n: bytes(b.raw(n or 4)).decode("latin-1"))(b.get("I"))

    def text():
        return bytes(b.raw(2 * b.get("I"))).decode("utf-16-be", "replace").rstrip("\0")

    def value():
        k = bytes(b.raw(4))
        if k in (b"Objc", b"GlbO"):
            return describe(b, deep + 1)
        if k == b"VlLs":
            n = b.get("I")
            if n > 20000:
                raise ValueError("liste trop longue")
            return [value() for _ in range(n)]
        if k == b"doub":
            return b.get("d")
        if k == b"UntF":
            b.raw(4)
            return b.get("d")
        if k == b"long":
            return b.get("i")
        if k == b"comp":
            return b.get("q")
        if k == b"bool":
            return bool(b.raw(1)[0])
        if k == b"TEXT":
            return text()
        if k == b"enum":
            key()
            return key()
        if k in (b"tdta", b"alis"):
            return bytes(b.raw(b.get("I")))
        raise ValueError("descripteur inconnu")
    text()
    out = {"": key()}
    n = b.get("I")
    if n > 20000:
        raise ValueError("descripteur trop long")
    for _ in range(n):
        k = key()
        out[k] = value()
    return out


def rgb(c):
    """Couleur d'un descripteur → (r, v, b)"""
    if "Rd  " in c:
        return tuple(min(1.0, max(0.0, c[k] / 255)) for k in ("Rd  ", "Grn ", "Bl  "))
    if "Cyn " in c:
        return tuple(float(v) for v in icc.cmyk(np.array([[c[k] / 100 for k in ("Cyn ", "Mgnt", "Ylw ", "Blck")]]))[0])
    if "Gry " in c:
        return (1 - c["Gry "] / 100,) * 3
    if "Lmnc" in c:
        return tuple(float(v) for v in icc.lab(np.array([[c["Lmnc"], c["A   "], c["B   "]]]))[0])
    if "H   " in c:
        import colorsys
        return colorsys.hsv_to_rgb(c["H   "] / 360, c["Strt"] / 100, c["Brgh"] / 100)
    return .5, .5, .5


# ---------------------------------------------------------------- le document
class Reader:
    def __init__(self, d, notes, store):
        b = Bytes(d)
        if d[:4] != b"8BPS":
            raise ValueError("Ce fichier n'est pas un document Photoshop")
        b.raw(4)
        v = b.get("H")
        if v not in (1, 2):
            raise ValueError("Version de fichier Photoshop inconnue")
        self.big, self.notes, self.store = v == 2, notes, store
        b.raw(6)
        self.n, self.h, self.w, self.depth, self.mode = b.get("HIIHH")
        if self.mode not in CHANNELS and self.mode != 7 or self.depth not in (1, 8, 16, 32):
            raise ValueError("Mode de couleur Photoshop non géré")
        if not 0 < self.w <= 300000 or not 0 < self.h <= 300000 or not 0 < self.n <= 56:
            raise ValueError("Dimensions illisibles dans ce fichier Photoshop")
        q = b.part(b.get("I"))
        self.table = np.frombuffer(q.raw(768), np.uint8).reshape(3, 256).T if self.mode == 2 and q.left() >= 768 else None
        self.profile = self.resources(b.part(b.get("I")))
        n = b.get("Q" if self.big else "I")
        self.layers, self.first_alpha, self.merged_at = [], False, b.at + n
        if n:
            self.sections(b.part(n))
        self.b = Bytes(d, self.merged_at)
        if self.depth == 16:
            notes["pixels en 16 bits, ramenés à 8 bits"] += 1
        elif self.depth == 32:
            notes["pixels en 32 bits (HDR), ramenés à 8 bits"] += 1

    def resources(self, b):
        while b.left() >= 12:
            sign, k, n = b.raw(4), b.get("H"), b.raw(1)[0]
            b.raw(n + (n + 1) % 2)
            if bytes(sign) not in (b"8BIM", b"MeSa", b"AgHg", b"PHUT", b"DCSR"):
                break
            n = b.get("I")
            if k == 1039 and n < 20 << 20:
                p = icc.load(bytes(b.raw(n)))
                return p if p and p.n == CHANNELS.get(self.mode) and not p.srgb else None
            b.raw(min(n + n % 2, b.left()))
        return None

    # -------- les fiches des calques
    def sections(self, b):
        n = b.get("Q" if self.big else "I")
        if n:
            self.records(b.part(n))
        if self.layers or b.left() < 4:
            return
        b.raw(min(b.get("I"), b.left()))                # masque global, sans usage ici
        for k, q in self.tagged(b, 4):
            if k in (b"Lr16", b"Lr32", b"Layr") and not self.layers:
                self.records(q)

    def tagged(self, b, pad):
        """Blocs « 8BIM clé longueur »"""
        while b.left() >= 12:
            if bytes(b.raw(4)) not in (b"8BIM", b"8B64"):
                return
            k = bytes(b.raw(4))
            n = b.get("Q" if self.big and k in LONG else "I")
            if n > b.left():
                return
            yield k, b.part(n)
            b.raw(min(-n % pad, b.left()))

    def records(self, b):
        n = b.get("h")
        self.first_alpha, n = n < 0, abs(n)
        if n > LAYERS:
            raise ValueError("Ce fichier Photoshop a trop de calques")
        L = []
        for _ in range(n):
            y, l = Layer(), None
            l = b.get("4i")
            y.box = (l[1], l[0], l[3], l[2])            # gauche, haut, droite, bas
            ch = b.get("H")
            if ch > 100:
                raise ValueError("Fichier Photoshop abîmé")
            y.chan = [[b.get("h"), b.get("Q" if self.big else "I"), None] for _ in range(ch)]
            if bytes(b.raw(4)) not in (b"8BIM", b"8B64"):
                raise ValueError("Fichier Photoshop abîmé")
            y.key = bytes(b.raw(4)).decode("latin-1")
            o, c, f, _z = b.raw(4)
            y.opacity, y.clip, y.hidden = o, bool(c), bool(f & 2)
            q = b.part(b.get("I"))
            m = q.part(q.get("I"))
            if m.left() >= 18:
                t, g, bas, r, default, flags = *m.get("4i"), *m.raw(2)
                y.mask = ((g, t, r, bas), default, flags)
            q.raw(q.get("I"))
            k = q.raw(1)[0]
            y.name = bytes(q.raw(k)).decode("mac-roman", "replace")
            q.raw(min(-(k + 1) % 4, q.left()))
            for k, v in self.tagged(q, 2):
                y.tags[k] = v
            v = y.tags.get(b"luni")
            if v and v.left() >= 4:
                k = v.get("I")
                y.name = bytes(v.raw(min(2 * k, v.left()))).decode("utf-16-be", "replace").rstrip("\0") or y.name
            v = y.tags.get(b"lsct") or y.tags.get(b"lsdk")
            if v and v.left() >= 4:
                y.kind = v.get("I")
                if v.left() >= 8 and bytes(v.raw(4)) == b"8BIM":
                    y.key = bytes(v.raw(4)).decode("latin-1")
            v = y.tags.get(b"iOpa")
            if v and v.left():
                y.fill = v.raw(1)[0]
            L.append(y)
        for y in L:
            for c in y.chan:
                c[2] = b.part(min(c[1], b.left()))
        self.layers = L

    # -------- pixels
    def channel(self, y, i, w, h):
        c = next((c for c in y.chan if c[0] == i), None)
        if c is None or c[1] <= 2 or c[2].left() <= 2 or w <= 0 or h <= 0:
            return None
        if w * h > AREA:
            raise ValueError("calque trop grand")
        b = Bytes(c[2].d, c[2].at, c[2].end)
        return plane(b, b.get("H"), w, h, self.depth, self.big)

    def color(self, P, alpha=None):
        """Canaux du document → h × w × 3 en 8 bits, sRVB"""
        h, w = P[0].shape
        n = CHANNELS.get(self.mode, len(P))
        if self.mode == 2 and self.table is not None:
            return self.table[P[0].astype(np.uint8)]
        if self.mode == 7 or len(P) < n:
            n = 3 if len(P) >= 3 and self.mode != 7 else 1
            self.notes["couleurs multicouches, montrées en gris"] += self.mode == 7
        if self.depth == 32:                            # lumière linéaire
            E = [eight(np.where(p <= .0031308, p * 12.92, 1.055 * np.maximum(p, 0) ** (1 / 2.4) - .055).astype(np.float32)) for p in P[:n]]
            return np.stack(E * 3 if n == 1 else E, 2)
        E = [eight(p) for p in P[:n]]
        if self.mode in (0, 1, 2, 8) and self.profile is None or n == 1 and self.mode not in (1, 8):
            return np.repeat(E[0][..., None], 3, 2)
        if self.mode == 3 and self.profile is None:
            return np.stack(E, 2)
        X = np.stack(E, 2).reshape(-1, n)
        see = np.nonzero(alpha.reshape(-1))[0] if alpha is not None and not alpha.all() else None
        if see is not None:
            X = X[see]
        out = np.empty((len(X), 3), np.uint8)
        for a in range(0, len(X), 1 << 20):             # les aplats se répètent : une conversion par couleur
            q = X[a:a + (1 << 20)]
            code = q.astype(np.uint32) @ (256 ** np.arange(n, dtype=np.uint32))
            U, first, back = np.unique(code, return_index=True, return_inverse=True)
            v = q[first] / 255
            if self.mode == 4:
                v = 1 - v
                v = self.profile(v) if self.profile else icc.cmyk(v)
            elif self.mode == 9:
                v = icc.lab(v * (100, 255, 255) - (0, 128, 128))
            else:
                v = self.profile(v)
            out[a:a + len(q)] = np.round(np.clip(v, 0, 1) * 255).astype(np.uint8)[back.reshape(-1)]
        if see is not None:
            full = np.zeros((h * w, 3), np.uint8)
            full[see] = out
            out = full
        return out.reshape(h, w, 3)

    def masked(self, y, box):
        """Le masque du calque vu dans un cadre → h × w en 8 bits, ou None"""
        if not y.mask or y.mask[2] & 2:                 # pas de masque, ou masque désactivé
            return None
        (x0, y0, x1, y1), default, flags = y.mask
        l, t, r, b = box
        m = self.channel(y, -2, x1 - x0, y1 - y0)
        out = np.full((b - t, r - l), default, np.uint8)
        if m is not None:
            m = eight(m)
            a0, a1, b0, b1 = max(l, x0), min(r, x1), max(t, y0), min(b, y1)
            if a1 > a0 and b1 > b0:
                out[b0 - t:b1 - t, a0 - l:a1 - l] = m[b0 - y0:b1 - y0, a0 - x0:a1 - x0]
        return 255 - out if flags & 4 else out

    def picture(self, y, name, opacity, mode):
        l, t, r, b = y.box
        w, h = r - l, b - t
        if w <= 0 or h <= 0:
            return None
        n = CHANNELS.get(self.mode, 1)
        P = [self.channel(y, i, w, h) for i in range(n)]
        if P[0] is None:
            return None
        P = [p if p is not None else np.zeros_like(P[0]) for p in P]
        a = self.channel(y, -1, w, h)
        a = eight(a) if a is not None else np.full((h, w), 255, np.uint8)
        m = self.masked(y, y.box)
        if m is not None:
            a = ((a.astype(np.uint16) * m + 127) // 255).astype(np.uint8)
        c = self.color(P, a)
        p, size = self.store.array(np.dstack([c, a]), name)
        return Picture(name, (w, 0, 0, h, l, t), p, size, opacity, mode, y.hidden)

    # -------- calques sans pixels : aplats et dégradés
    def outline(self, y):
        """Masque vectoriel → tracés dans le document"""
        b = y.tags.get(b"vmsk") or y.tags.get(b"vsms")
        if not b or b.left() < 8:
            return None, "nonzero"
        b = Bytes(b.d, b.at + 8, b.end)
        P, first, last, closed, left, rule = Path(), None, None, True, 0, "nonzero"
        read = lambda: tuple(v / (1 << 24) for v in b.get("6i"))

        def finish():
            if first and last:
                if closed:
                    P.curve(last[5] * self.w, last[4] * self.h, first[1] * self.w, first[0] * self.h, first[3] * self.w, first[2] * self.h)
                    P.close()
        while b.left() >= 26:
            k = b.get("H")
            if k in (0, 3):
                finish()
                first = last = None
                closed, _n, op = k == 0, *b.get("Hh")
                if op in (0, 2, 3):
                    rule = "evenodd"
                b.raw(20)
            elif k in (1, 2, 4, 5):
                v = read()
                if last is None:
                    P.move(v[3] * self.w, v[2] * self.h)
                    first = v
                else:
                    P.curve(last[5] * self.w, last[4] * self.h, v[1] * self.w, v[0] * self.h, v[3] * self.w, v[2] * self.h)
                last = v
            else:
                b.raw(24)
        finish()
        return P.done(), rule

    def solid(self, y, name, opacity, mode):
        """Calque de remplissage dont les pixels ne sont pas dans le fichier → vraie forme"""
        for k in (b"SoCo", b"GdFl"):
            if k in y.tags:
                b = y.tags[k]
                try:
                    q = describe(Bytes(b.d, b.at + 4, b.end))
                    fill = rgb(q["Clr "]) if k == b"SoCo" else self.gradient(q)
                except (ValueError, KeyError, TypeError, IndexError):
                    return None
                subs, rule = self.outline(y)
                if not subs:
                    P = Path()
                    P.rect(0, 0, self.w, self.h)
                    subs = P.done()
                s = Shape(name, subs, fill, rule=rule, opacity=opacity, mode=mode, hidden=y.hidden)
                m = self.masked(y, (0, 0, self.w, self.h)) if any(c[0] == -2 and c[1] > 2 for c in y.chan) and b"vmsk" not in y.tags and b"vsms" not in y.tags else None
                if m is None:
                    return s
                s.name = ""
                return Group(name, [s], luma=self.stencil(m, name))
        return None

    def gradient(self, q):
        g, kind, turn, scale = q["Grad"], q.get("Type", "Lnr "), math.radians(q.get("Angl", 90.0)), q.get("Scl ", 100.0) / 100
        C = [(c["Lctn"] / 4096, rgb(c["Clr "])) for c in g["Clrs"]]
        O = [(c["Lctn"] / 4096, c["Opct"] / 100) for c in g.get("Trns", [])] or [(0, 1.0), (1, 1.0)]
        stops = []
        for t in sorted({t for t, _c in C} | {t for t, _o in O}):
            stops.append((t, tuple(float(np.interp(t, [a for a, _ in C], [c[i] for _, c in C])) for i in range(3)), float(np.interp(t, [a for a, _ in O], [o for _, o in O]))))
        if q.get("Rvrs"):
            stops = [(1 - t, c, o) for t, c, o in stops[::-1]]
        w, h, x, y = self.w, self.h, self.w / 2, self.h / 2
        dx, dy = math.cos(turn), -math.sin(turn)
        if kind == "Rdl ":
            r = math.hypot(w, h) / 2 * scale
            return Grad(True, stops, (r, 0, 0, r, x, y))
        if kind != "Lnr ":
            self.notes["dégradés en cône, en miroir ou en losange, ramenés à un dégradé droit"] += 1
        k = (abs(w * dx) + abs(h * dy)) * scale if abs(dx) > 1e-6 and abs(dy) > 1e-6 else (w * abs(dx) + h * abs(dy)) * scale
        return Grad(False, stops, (dx * k, dy * k, -dy * k, dx * k, x - dx * k / 2, y - dy * k / 2))

    def stencil(self, m, name):
        p, size = self.store.array(np.repeat(m[..., None], 3, 2), name + " (masque)")
        return Picture(name + " (masque)", (m.shape[1], 0, 0, m.shape[0], 0, 0), p, size)

    # -------- l'arbre
    def tree(self, name):
        stack, notes = [Group(name, keep=1)], self.notes
        self.bases = [None]
        for y in self.layers:                           # du calque du dessous à celui du dessus
            if y.kind == 3:
                stack.append(Group(keep=2))
                self.bases.append(None)
                continue
            if y.kind in (1, 2) and len(stack) > 1:
                item = stack.pop()
                self.bases.pop()
                item.name, item.opacity, item.hidden = y.name or "Groupe", y.opacity / 255, y.hidden
                item.mode = self.mode_of(y)
                m = self.masked(y, (0, 0, self.w, self.h))
                if m is not None and not (m == 255).all():
                    item.luma = self.stencil(m, item.name)
            else:
                item = self.layer(y)
                if item is None:
                    if not y.clip:
                        self.bases[-1] = None
                    continue
            if y.clip and self.bases[-1] is not None:   # masque d'écrêtage : la transparence du calque du dessous découpe
                base = self.bases[-1]
                if base.hidden:
                    item.hidden = True
                if isinstance(item, Group) and item.over is None:
                    item.over = base
                else:
                    item = Group("", [item], over=base)
            elif not y.clip:
                self.bases[-1] = item
            stack[-1].kids.append(item)
        while len(stack) > 1:                           # groupe jamais refermé : fichier abîmé
            g = stack.pop()
            g.name = g.name or "Groupe"
            stack[-1].kids.append(g)
        for g in (b"lfx2", b"lfxs", b"lmfx", b"lrFX"):
            n = sum(1 for y in self.layers if g in y.tags and g != b"lrFX")
            if n:
                notes["styles de calque (ombre, contour, lueur…), à refaire avec les effets"] += n
        n = sum(1 for y in self.layers if b"TySh" in y.tags or b"tySh" in y.tags)
        if n:
            notes["textes importés en image"] += n
        return Doc(name, self.w, self.h, stack[0], notes)

    def mode_of(self, y):
        want = MODES.get(y.key, "NORMAL")
        mode, why = pick(want)
        if why and mode == "NORMAL" and want != "DISSOLVE" and not y.kind:      # posé en normal, il cacherait tout ce qu'il devait seulement teinter
            why = f"mode de fusion « {NAMES[want]} » absent : calque importé, œil coupé"
            y.hidden = True
        if why:
            self.notes[why] += 1
        return mode

    def layer(self, y):
        if ADJUST & set(y.tags):
            self.notes["calques de réglage (niveaux, teinte, courbes…), à refaire avec les effets"] += 1
            return None
        name, opacity, mode = y.name or "Calque", y.opacity / 255 * y.fill / 255, self.mode_of(y)
        try:
            item = self.picture(y, name, opacity, mode) or self.solid(y, name, opacity, mode)
        except (ValueError, zlib.error, MemoryError, struct.error):
            self.notes["calques illisibles, laissés de côté"] += 1
            return None
        if item is None:
            self.notes["calques vides, laissés de côté"] += 1
        return item

    def merged(self, name):
        """L'image aplatie que Photoshop garde à la fin du fichier → (chemin, taille)"""
        b, n = self.b, self.n
        if b.left() < 3:
            raise ValueError("Ce fichier Photoshop ne contient pas d'image aplatie")
        if self.w * self.h > AREA:
            raise ValueError("Cette image est trop grande")
        how = b.get("H")
        use = min(n, CHANNELS.get(self.mode, 1) + self.first_alpha)
        if how == 1:
            counts = np.frombuffer(b.raw(n * self.h * (4 if self.big else 2)), ">u4" if self.big else ">u2").reshape(n, self.h)
            P = [plane(b, 1, self.w, self.h, self.depth, self.big, counts[i]) for i in range(use)]
        elif how == 0:
            P = [plane(b, 0, self.w, self.h, self.depth, self.big) for _ in range(use)]
        else:
            q = plane(b, how, self.w, self.h * n, self.depth, self.big)
            P = [q[i * self.h:(i + 1) * self.h] for i in range(use)]
        c = self.color(P)
        k = CHANNELS.get(self.mode, 1)
        if self.first_alpha and len(P) > k:             # Photoshop pose la transparence sur du blanc : on le retire
            a = eight(P[k])
            f = a[..., None].astype(np.float32) / 255
            c = np.clip(np.where(f > 0, (c - 255 * (1 - f)) / np.maximum(f, 1e-6), 0) + .5, 0, 255).astype(np.uint8)
            c = np.dstack([c, a])
        return self.store.array(c, name)


def open_file(path, store, notes=None):
    try:
        with open(path, "rb") as f:
            d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    except ValueError:
        raise ValueError("Ce fichier est vide") from None
    try:
        return Reader(d, Counter() if notes is None else notes, store)
    except (struct.error, IndexError, TypeError, OverflowError):
        raise ValueError("Fichier Photoshop tronqué ou abîmé") from None


def read(path, store):
    """Le document avec ses calques"""
    r = open_file(path, store)
    name = os.path.splitext(os.path.basename(path))[0]
    if r.layers:
        return r.tree(name)
    p, size = r.merged("Arrière-plan")
    return Doc(name, r.w, r.h, Group(name, [Picture("Arrière-plan", (r.w, 0, 0, r.h, 0, 0), p, size)], keep=1), r.notes)


def flat(path, store):
    """Une seule image → (chemin, taille, remarques)"""
    r = open_file(path, store)
    p, size = r.merged(os.path.splitext(os.path.basename(path))[0])
    return p, size, r.notes
