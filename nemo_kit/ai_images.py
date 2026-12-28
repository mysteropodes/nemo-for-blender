"""Les images, les dégradés et les motifs d'un .ai ou d'un PDF"""
import math
import os
import re
import numpy as np
from .ai_couleurs import Func
from .modes import pick
from .pdf import END, Name, PdfError, Stream
from .shapes2d import IDENT, Grad, Picture, inverse, mul


# Les images, les dégradés et les motifs
class Pictures:
    # -------- dégradés
    def shading(self, sh, m, res):
        """→ Grad, ou couleur moyenne pour les sortes sans équivalent"""
        P = self.pdf
        sh = P.get(sh)
        d = sh.d if isinstance(sh, Stream) else sh
        cs, kind, f = self.space(d["ColorSpace"], res), P.get(d["ShadingType"]), P.get(d.get("Function"))
        F = [Func(P, q) for q in f] if isinstance(f, list) else [Func(P, f)] if f is not None else []
        color = lambda t: cs.rgb([v for q in F for v in q([t])] if F else [t])
        if kind not in (2, 3):
            self.notes["filets de dégradés et dégradés de forme libre, ramenés à une couleur moyenne"] += 1
            return self.mesh(sh, d, cs, F, color, m)
        c, dom = [float(v) for v in P.list(d["Coords"])], P.list(d.get("Domain")) or [0, 1]
        ext = [bool(v) for v in P.list(d.get("Extend"))] or [False, False]
        T = sorted({min(max(t, dom[0]), dom[1]) for q in F for t in q.stops()} | set(dom))
        C, i, room = [color(t) for t in T], 0, 40
        while i < len(T) - 1:                           # la conversion des couleurs n'est pas droite : des étapes en plus là où ça se voit
            t = (T[i] + T[i + 1]) / 2
            q = color(t)
            if room and T[i + 1] - T[i] > .02 * (dom[1] - dom[0]) and max(abs(a - (b + d) / 2) for a, b, d in zip(q, C[i], C[i + 1])) > .012:
                T.insert(i + 1, t)
                C.insert(i + 1, q)
                room -= 1
            else:
                i += 1
        stops = [((t - dom[0]) / ((dom[1] - dom[0]) or 1), q, 1.0) for t, q in zip(T, C)]
        clear = (not ext[0], not ext[1])
        if kind == 2:
            x0, y0, x1, y1 = c
            dx, dy = x1 - x0, y1 - y0
            if abs(dx) + abs(dy) < 1e-9:
                return stops[-1][1]
            return Grad(False, stops, mul(m, (dx, dy, -dy, dx, x0, y0)), clear=clear)
        x0, y0, r0, x1, y1, r1 = c
        if r0 > r1:
            x0, y0, r0, x1, y1, r1, clear = x1, y1, r1, x0, y0, r0, clear[::-1]
            stops = [(1 - t, q, a) for t, q, a in stops[::-1]]
        if r1 <= 0:
            return stops[-1][1]
        f = ((x0 - x1) / r1, (y0 - y1) / r1)
        k = math.hypot(*f)
        if k > .99:
            f = f[0] / k * .99, f[1] / k * .99
        if r0 / r1 > .001 and k > .01:
            self.notes["dégradés radiaux à deux cercles, approchés"] += 1
        return Grad(True, stops, mul(m, (r1, 0, 0, r1, x1, y1)), focal=f, inner=min(r0 / r1, .99), clear=(clear[0] and r0 > 0, clear[1]))

    def mesh(self, sh, d, cs, F, color, m):
        try:
            if not isinstance(sh, Stream):
                return color(.5) if F else (.5, .5, .5)
            P = self.pdf
            bc, bk, bf, dec = P.get(d["BitsPerCoordinate"]), P.get(d["BitsPerComponent"]), P.get(d.get("BitsPerFlag")) or 0, P.list(d["Decode"])
            n, kind, raw, i = 1 if F else cs.n, P.get(d["ShadingType"]), P.read(sh), 0
            bits, L = int.from_bytes(raw[:200000], "big"), min(len(raw), 200000) * 8
            read = lambda k: (bits >> max(L - i - k, 0)) & (1 << k) - 1
            C = []
            while i < L - 16 and len(C) < 4000:
                if kind in (6, 7):
                    flag = read(bf) & 3
                    i += bf + 2 * bc * ((12 if kind == 6 else 16) - (4 if flag else 0))
                    many = 2 if flag else 4
                else:
                    i += (bf if kind == 4 else 0) + 2 * bc
                    many = 1
                for _ in range(many):
                    v = []
                    for j in range(n):
                        a, b = dec[4 + 2 * j], dec[5 + 2 * j]
                        v.append(a + read(bk) / ((1 << bk) - 1) * (b - a))
                        i += bk
                    C.append(color(v[0]) if F else cs.rgb(v))
                i = (i + 7) // 8 * 8
            return tuple(sum(c[k] for c in C) / len(C) for k in range(3)) if C else (.5, .5, .5)
        except (KeyError, IndexError, TypeError, ValueError):
            return .5, .5, .5

    def tint(self, S, x, st, num, res):
        """La couleur du fond ou du trait"""
        if x in ("g", "rg", "k", "G", "RG", "K"):
            cs = self.space({"g": "DeviceGray", "rg": "DeviceRGB", "k": "DeviceCMYK"}[x.lower()], {})
            c = cs.rgb(num(cs.n))
            if x.islower():
                S.fcs, S.fill = cs, c
            else:
                S.lcs, S.line = cs, c
        elif x in ("cs", "CS"):
            cs = self.space(st[-1], res)
            c = cs.rgb(cs.start()) if cs.kind != "Pattern" else (0.0, 0.0, 0.0)
            if x == "cs":
                S.fcs, S.fill = cs, c
            else:
                S.lcs, S.line = cs, c
        elif x in ("sc", "scn", "SC", "SCN"):
            cs = S.fcs if x.islower() else S.lcs
            cs = cs or self.space("DeviceGray", {})
            if st and isinstance(st[-1], Name):
                c = self.pattern(st[-1], st[:-1], cs, S, res)
            else:
                c = None if cs.none else cs.rgb(st[-cs.n:])
            if x.islower():
                S.fill = c
            else:
                S.line = c

    def pattern(self, name, vals, cs, S, res):
        P = self.pdf
        s = P.get(P.dict(res.get("Pattern")).get(name))
        d = s.d if isinstance(s, Stream) else s if isinstance(s, dict) else None
        if d is None:
            return .5, .5, .5
        if P.get(d.get("PatternType")) == 2:
            return self.shading(d["Shading"], mul(self.base, tuple(P.list(d.get("Matrix")) or IDENT)), res)
        return Tile(s, self.base, cs.base.rgb(vals) if cs and cs.base and vals and P.get(d.get("PaintType")) == 2 else None)

    # -------- images
    def picture(self, S, s, res, name="Image"):
        """Une image du fichier, posée dans le carré unité"""
        stencil = self.pdf.get(s.d.get("ImageMask", s.d.get("IM")))
        key = id(s), (S.fill if isinstance(S.fill, tuple) else (id(S.fill), S.ctm)) if stencil else 0
        if key not in self.images:
            try:
                self.images[key] = *self.decode(s, res, S, name), s, S.fill       # gardés avec elle : Python redonne le numéro d'un objet disparu
            except (PdfError, KeyError, ValueError, TypeError, IndexError, RuntimeError, OSError) as e:
                self.notes["images illisibles, laissées de côté"] += 1
                self.images[key] = "", (0, 0), s, S.fill
        p, size, *_kept = self.images[key]
        if p:
            mode, why = pick(MODES.get(S.mode, "NORMAL"))
            if why:
                self.notes[why] += 1
            self.put(S, Picture(name, mul(S.ctm, (1, 0, 0, -1, 0, 1)), p, size, S.fa, mode))

    def decode(self, s, res, S, name):
        P, g = self.pdf, lambda *k: next((self.pdf.get(s.d[q]) for q in k if q in s.d), None)
        w, h = int(g("Width", "W")), int(g("Height", "H"))
        if not 0 < w * h <= 2 ** 28:
            raise PdfError("image trop grande")
        d, rest = P.read(s, True)
        if g("ImageMask", "IM"):
            if rest:
                raise PdfError("masque compressé")
            row = (w + 7) // 8
            a = 1 - np.unpackbits(np.frombuffer(d[:row * h].ljust(row * h, b"\0"), np.uint8).reshape(h, row), axis=1)[:, :w]
            if (g("Decode", "D") or [0])[0] == 1:
                a = 1 - a
            if isinstance(S.fill, Grad):
                kx, ky = max(1, 256 // w), max(1, 256 // h)     # un petit pochoir étiré garde un dégradé fin
                a = a.repeat(ky, 0).repeat(kx, 1)
                h, w = a.shape
                y, x = np.mgrid[:h, :w]
                c = spread(S.fill, mul(inverse(S.fill.m), mul(S.ctm, (1 / w, 0, 0, -1 / h, 0, 1))), x + .5, y + .5)
            else:
                c = S.fill if isinstance(S.fill, tuple) else (0, 0, 0)
            out = np.empty((h, w, 4), np.uint8)
            out[..., :3], out[..., 3] = np.round(np.array(c) * 255), a * 255
            return self.store.array(out, name)
        alpha = self.alpha(s, w, h)
        if rest in ("DCTDecode", "JPXDecode"):
            cs = self.space(g("ColorSpace", "CS"), res) if g("ColorSpace", "CS") is not None else None
            p, size = self.store.bytes(d, name)
            if not p:
                raise PdfError("image illisible")
            if alpha is None and (cs is None or cs.n < 4):
                return p, size
            from .pixels import read_png
            a = read_png(p)
            os.remove(p)
            h, w = a.shape[:2]
            if alpha is not None:
                a[..., 3] = self.fit(alpha, w, h)
            if cs and cs.n == 4:
                self.notes["photos JPEG en CMJN, couleurs approchées"] += 1
            return self.store.array(np.round(a * 255).astype(np.uint8), name)
        if rest:
            raise PdfError("compression " + rest)
        cs, bits = self.space(g("ColorSpace", "CS"), res), g("BitsPerComponent", "BPC") or 8
        n, dec = cs.n, g("Decode", "D")
        v = self.samples(d, w, h, n, bits)
        x = v.reshape(-1, n).astype(np.float64) if cs.kind == "Indexed" else v.reshape(-1, n) / (2 ** bits - 1)
        if dec and cs.kind != "Indexed":
            dec = np.array(dec, float).reshape(-1, 2)
            x = dec[:, 0] + x * (dec[:, 1] - dec[:, 0])
        elif cs.kind == "Lab":
            x = x * (100, 255, 255) - (0, 128, 128)
        rgb = np.round(np.clip(cs.many(x), 0, 1) * 255).astype(np.uint8).reshape(h, w, 3)
        m = g("Mask")
        if isinstance(m, list) and len(m) >= 2 * n:     # couleurs rendues transparentes
            lo, hi = np.array(m[::2][:n]), np.array(m[1::2][:n])
            q = v.reshape(-1, n)
            alpha = 1.0 - ((q >= lo) & (q <= hi)).all(1).reshape(h, w)
        if alpha is not None:
            if alpha.shape[0] > h or alpha.shape[1] > w:
                rgb = self.fit(rgb, alpha.shape[1], alpha.shape[0])
            h, w = rgb.shape[:2]
            rgb = np.concatenate([rgb, np.round(self.fit(alpha, w, h) * 255).astype(np.uint8)[..., None]], 2)
        return self.store.array(rgb, name)

    @staticmethod
    def fit(a, w, h):
        """Agrandit ou réduit au plus proche"""
        if a.shape[:2] == (h, w):
            return a
        return a[np.arange(h) * a.shape[0] // h][:, np.arange(w) * a.shape[1] // w]

    @staticmethod
    def samples(d, w, h, n, bits):
        row = (w * n * bits + 7) // 8
        a = np.frombuffer(d[:row * h].ljust(row * h, b"\0"), np.uint8).reshape(h, row)
        if bits == 8:
            return a[:, :w * n]
        if bits == 16:
            return np.frombuffer(a.tobytes(), ">u2").reshape(h, w * n)
        b = np.unpackbits(a, axis=1)[:, :w * n * bits].reshape(h, w * n, bits)
        return b @ (1 << np.arange(bits - 1, -1, -1))

    def alpha(self, s, w, h):
        m = self.pdf.get(s.d.get("SMask"))
        stencil = not isinstance(m, Stream)
        if stencil:
            m = self.pdf.get(s.d.get("Mask"))
        if not isinstance(m, Stream):
            return None
        d, rest = self.pdf.read(m, True)
        w, h = int(self.pdf.get(m.d["Width"])), int(self.pdf.get(m.d["Height"]))
        if rest or not 0 < w * h <= 2 ** 28:
            self.notes["transparences d'images illisibles"] += 1
            return None
        bits = 1 if stencil else self.pdf.get(m.d.get("BitsPerComponent")) or 8
        a = self.samples(d, w, h, 1, bits) / (2 ** bits - 1)
        dec = self.pdf.list(m.d.get("Decode"))
        flip = bool(dec) and dec[0] > dec[1]
        return 1 - a if flip != stencil else a

    def inline(self, S, lx, res):
        d = {}
        while (k := lx.next()) is not END and k != "ID":
            d[str(k)] = lx.next()
        a = lx.pos + 1
        m = re.compile(rb"[\s]EI(?=[\s]|$)").search(lx.data, a)
        lx.pos = m.end() if m else len(lx.data)
        raw = lx.data[a:m.start() if m else len(lx.data)]
        self.picture(S, Stream(d, raw, -1), res)


MODES = {"Normal": "NORMAL", "Compatible": "NORMAL", "Multiply": "MULTIPLY", "Screen": "SCREEN", "Overlay": "OVERLAY", "Darken": "DARKEN", "Lighten": "LIGHTEN", "ColorDodge": "COLOR_DODGE", "ColorBurn": "COLOR_BURN", "HardLight": "HARD_LIGHT",
         "SoftLight": "SOFT_LIGHT", "Difference": "DIFFERENCE", "Exclusion": "EXCLUSION", "Hue": "HUE", "Saturation": "SATURATION", "Color": "COLOR", "Luminosity": "LUMINOSITY"}


def spread(g, m, x, y):
    """Les couleurs d'un dégradé en ces points. m : d'eux au repère du dégradé"""
    u, v = m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]
    t = (np.hypot(u, v) - g.inner) / (1 - g.inner) if g.radial else u
    return np.stack([np.interp(t, [q[0] for q in g.stops], [q[1][i] for q in g.stops]) for i in range(3)], -1)


class Tile:
    """Motif en attente d'une forme à remplir"""

    def __init__(self, s, m, color):
        self.s, self.m, self.color = s, m, color
