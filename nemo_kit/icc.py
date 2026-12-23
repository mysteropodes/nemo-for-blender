"""Couleurs d'un document → sRVB : profils ICC (courbes et matrice, ou tables), CMJN, Lab, niveaux de gris. Écrit d'après la norme ICC.1."""
import glob
import math
import os
import struct
import numpy as np

XYZ_SRGB = np.array([[3.1338561, -1.6168667, -.4906146], [-.9787684, 1.9161415, .0334540], [.0719453, -.2289914, 1.4052427]])     # depuis le blanc D50
D50 = np.array([.9642, 1.0, .8249])
PLACES = ("/Library/Application Support/Adobe/Color/Profiles/Recommended/CoatedFOGRA39.icc", "/Library/Application Support/Adobe/Color/Profiles/Recommended/USWebCoatedSWOP.icc",
          "/System/Library/ColorSync/Profiles/Generic CMYK Profile.icc", "C:/Program Files (x86)/Common Files/Adobe/Color/Profiles/Recommended/CoatedFOGRA39.icc", "C:/Windows/System32/spool/drivers/color/CoatedFOGRA39.icc", "/usr/share/color/icc/ghostscript/default_cmyk.icc")


def encode(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)


def lab_xyz(L):
    fy = (L[:, 0] + 16) / 116
    f = np.stack([fy + L[:, 1] / 500, fy, fy - L[:, 2] / 200], 1)
    return np.where(f > 6 / 29, f ** 3, (f - 16 / 116) * 3 * (6 / 29) ** 2) * D50


def xyz_srgb(X):
    return encode(X @ XYZ_SRGB.T)


def s15(b):
    return np.frombuffer(b, ">i4").astype(np.float64) / 65536


class Curve:
    """Une courbe « curv » ou « para »"""

    def __init__(self, d, at=0):
        kind, self.table = d[at:at + 4], None
        if kind == b"curv":
            n = struct.unpack(">I", d[at + 8:at + 12])[0]
            self.size = 12 + 2 * n
            v = np.frombuffer(d[at + 12:at + 12 + 2 * n], ">u2")
            self.p = (0, [v[0] / 256]) if n == 1 else (0, [1.0])
            if n > 1:
                self.table = v / 65535
        elif kind == b"para":
            t = struct.unpack(">H", d[at + 8:at + 10])[0]
            n = (1, 3, 4, 5, 7)[t]
            self.size, self.p = 12 + 4 * n, (t, list(s15(d[at + 12:at + 12 + 4 * n])))
        else:
            raise ValueError("courbe inconnue")

    def __call__(self, x):
        x = np.clip(x, 0, 1)
        if self.table is not None:
            return np.interp(x, np.linspace(0, 1, len(self.table)), self.table)
        t, p = self.p
        g, a, b, c, d, e, f = (p + [0] * 7)[:7]
        power = lambda s=0: np.maximum(a * x + b, 0) ** g + s
        if t == 0:
            return x ** g
        if t == 1:
            return np.where(x >= -b / a, power(), 0)
        if t == 2:
            return np.where(x >= -b / a, power(c), c)
        return np.where(x >= d, power(e), c * x + f)


def curves(d, at, n):
    out = []
    for _ in range(n):
        out.append(Curve(d, at))
        at += (out[-1].size + 3) // 4 * 4
    return out


def grid(x, table, dims):
    """Interpolation linéaire dans une table à n dimensions. x : m × n, table : (produit des dims) × sorties"""
    m, n = x.shape
    out = np.zeros((m, table.shape[1]))
    P = np.clip(x, 0, 1) * (np.array(dims) - 1)
    I = np.minimum(P.astype(np.int64), np.array(dims) - 2).clip(0)
    F = P - I
    step = np.array([int(np.prod(dims[k + 1:])) for k in range(n)])
    for corner in range(1 << n):
        bits = np.array([corner >> k & 1 for k in range(n)])
        w = np.where(bits, F, 1 - F).prod(1)
        idx = (np.minimum(I + bits, np.array(dims) - 1) * step).sum(1)
        out += w[:, None] * table[idx]
    return out


class Profile:
    def __init__(self, d):
        if len(d) < 132 or d[36:40] != b"acsp":
            raise ValueError("Profil de couleur illisible")
        self.space, self.pcs = d[16:20], d[20:24]
        n = min(struct.unpack(">I", d[128:132])[0], 200)
        T = {}
        for i in range(n):
            k, a, s = struct.unpack(">4sII", d[132 + 12 * i:144 + 12 * i])
            T[k] = d[a:a + s]
        self.n = {b"GRAY": 1, b"RGB ": 3, b"CMYK": 4, b"Lab ": 3}.get(self.space, 0)
        self.srgb = self.space == b"RGB " and (b"sRGB" in T.get(b"desc", b"") or b"s\0R\0G\0B" in T.get(b"desc", b""))
        self.lut = None
        if self.srgb:
            return
        lut = T.get(b"A2B1") or T.get(b"A2B0")
        if self.space == b"RGB " and b"rXYZ" in T and b"rTRC" in T:
            self.trc = [Curve(T[k]) for k in (b"rTRC", b"gTRC", b"bTRC")]
            self.m = np.stack([s15(T[k][8:20]) for k in (b"rXYZ", b"gXYZ", b"bXYZ")], 1)
        elif lut:
            self.lut = self.read(lut)
        elif self.space == b"GRAY" and b"kTRC" in T:
            self.trc = [Curve(T[b"kTRC"])]
        else:
            raise ValueError("Profil de couleur non géré")
        self.black = 0.0
        if self.space == b"CMYK":                       # compensation du point noir, comme les logiciels d'Adobe
            self.black = float(np.clip(self.xyz(np.ones((1, 4)))[0, 1], 0, .05))

    def read(self, d):
        """Table de conversion → fonction : valeurs 0 à 1 → Lab ou XYZ"""
        kind, i, o = d[:4], d[8], d[9]
        if i != self.n or o != 3:
            raise ValueError("Table de couleur non gérée")
        if kind in (b"mft1", b"mft2"):
            g = d[10]
            if kind == b"mft1":
                ni, no, at, t, k = 256, 256, 48, np.dtype("u1"), 255
            else:
                ni, no, at, t, k = *struct.unpack(">HH", d[48:52]), 52, np.dtype(">u2"), 65535
            if g < 2 or g ** i * 3 > 5e7:
                raise ValueError("Table de couleur trop grande")
            take = lambda a, n: np.frombuffer(d, t, n, a) / k
            A = take(at, ni * i).reshape(i, ni)
            at += ni * i * t.itemsize
            C = take(at, g ** i * 3).reshape(-1, 3)
            at += g ** i * 3 * t.itemsize
            B = take(at, no * 3).reshape(3, no)

            def run(x):
                x = np.stack([np.interp(x[:, j], np.linspace(0, 1, ni), A[j]) for j in range(i)], 1)
                x = grid(x, C, (g,) * i)
                x = np.stack([np.interp(x[:, j], np.linspace(0, 1, no), B[j]) for j in range(3)], 1)
                if self.pcs == b"Lab ":
                    s = 65535 / 65280 if kind == b"mft2" else 1.0
                    return x * s * (100, 255, 255) - (0, 128, 128)
                return x * (1 + 32767 / 32768)
            return run
        if kind != b"mAB ":
            raise ValueError("Table de couleur non gérée")
        ob, om, omc, oc, oa = struct.unpack(">5I", d[12:32])
        B, M, MC = curves(d, ob, 3), curves(d, omc, 3) if omc else None, s15(d[om:om + 48]) if om else None
        A, dims = curves(d, oa, i) if oa else None, None
        if oc:
            dims, size = tuple(d[oc:oc + i]), d[oc + 16]
            if min(dims) < 1 or np.prod([float(v) for v in dims]) * 3 > 5e7:
                raise ValueError("Table de couleur trop grande")
            C = np.frombuffer(d, "u1" if size == 1 else ">u2", int(np.prod(dims)) * 3, oc + 20).reshape(-1, 3) / (255 if size == 1 else 65535)

        def run(x):
            each = lambda F, x: np.stack([f(x[:, j]) for j, f in enumerate(F)], 1)
            if A:
                x = each(A, x)
            if dims:
                x = grid(x, C, dims)
            if M:
                x = each(M, x)
            if MC is not None:
                x = x @ MC[:9].reshape(3, 3).T + MC[9:]
            x = each(B, x)
            return x * (100, 255, 255) - (0, 128, 128) if self.pcs == b"Lab " else x * (1 + 32767 / 32768)
        return run

    def xyz(self, x):
        if self.lut:
            v = self.lut(x)
            return lab_xyz(v) if self.pcs == b"Lab " else v
        if self.space == b"GRAY":
            return self.trc[0](x[:, :1]) * D50
        return np.stack([f(x[:, j]) for j, f in enumerate(self.trc)], 1) @ self.m.T

    def __call__(self, x):
        """x : m × n, de 0 à 1 → m × 3 en sRVB"""
        x = np.asarray(x, np.float64)
        if self.srgb:
            return np.clip(x, 0, 1)
        out = []
        for i in range(0, len(x), 1 << 18):
            X = self.xyz(x[i:i + (1 << 18)])
            if self.black:
                X = (X - self.black * D50) / (1 - self.black)
            out.append(xyz_srgb(X))
        return np.concatenate(out) if out else np.zeros((0, 3))


_cmyk = None


def cmyk(x):
    """CMJN sans profil : celui d'Adobe s'il est installé, sinon celui du système, sinon une formule"""
    global _cmyk
    if _cmyk is None:
        _cmyk = False
        for p in PLACES:
            try:
                with open(p, "rb") as f:
                    _cmyk = Profile(f.read(20 << 20))
                break
            except (OSError, ValueError, struct.error, IndexError):
                continue
    x = np.asarray(x, np.float64)
    return _cmyk(x) if _cmyk else (1 - x[:, :3]) * (1 - x[:, 3:])


def lab(x):
    """Lab → sRVB, m × 3"""
    return xyz_srgb(lab_xyz(np.asarray(x, np.float64)))


_known = {}


def load(d):
    """Profil d'après ses octets, ou None s'il n'est pas lisible"""
    k = hash(d)
    if k not in _known:
        try:
            _known[k] = Profile(d)
        except (ValueError, struct.error, IndexError, KeyError, ZeroDivisionError):
            _known[k] = None
    return _known[k]
