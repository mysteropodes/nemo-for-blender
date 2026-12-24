"""Lire les octets d'un fichier Photoshop : compressions, descripteurs, couleurs"""
import struct
import zlib
import numpy as np
from . import icc

LAYERS, AREA = 4000, 2 ** 28
LONG = {b"LMsk", b"Lr16", b"Lr32", b"Layr", b"Mt16", b"Mt32", b"Mtrn", b"Alph", b"FMsk", b"lnk2", b"FEid", b"FXid", b"PxSD"}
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
