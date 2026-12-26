"""Le dessin de « Paires de traits » : le départ, l'arrivée et le résultat côte à côte, et ce qui se trouve sous la souris."""
import math
import numpy as np
import gpu
from gpu_extras.batch import batch_for_shader
from . import gfx
from .couleurs import from_hex
from .gfx import Pen, text, width
from .style import ACCENT, ACCENT_HI, BG, DIM, FAINT, PANEL2, PANEL3, TEXT, rgb
from .vue_prise import libre

HUES = ("FF6B8B", "4EA9FF", "59D38A", "E8B64C", "B98CFF", "4FD6D6", "FF9A5C", "C6E05A", "F58BD8", "8FB4FF")
ALONE, DOUBT = "F2F0EC", "FFC24B"
N = 40                                                  # points montrés par trait


def ink(h, a=1.0, over=PANEL2):
    """La vue attend des couleurs linéaires. a : part de la couleur, le reste est le fond ; ainsi un trait pâle ne montre pas ses raccords"""
    return *(a * x + (1 - a) * y for x, y in zip(from_hex(h), from_hex(over))), 1.0


def lines(L):
    """Des traits en un seul envoi. L : [(points, couleur, épaisseur, pointillé)]"""
    a, b, c, w = [], [], [], []
    for P, color, thick, dash in L:
        k = np.arange(len(P) - 1)
        k = k[k % 4 < 2] if dash else k
        a.append(P[k])
        b.append(P[k + 1])
        c.append(np.tile(color, (len(k), 1)))
        w.append(np.full(len(k), thick))
    if not a or not sum(map(len, a)):
        return
    a, b, c, w = (np.concatenate(v) for v in (a, b, c, w))
    d = b - a
    n = np.linalg.norm(d, axis=1)
    u = np.where(n[:, None] > 1e-6, d / np.maximum(n, 1e-6)[:, None], (1.0, 0.0))
    v, hx, hy = np.column_stack([-u[:, 1], u[:, 0]]), n / 2 + w / 2, w / 2
    loc = np.stack([np.column_stack([x * (hx + 1), y * (hy + 1)]) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1)
    pos = ((a + b) / 2)[:, None] + loc[..., :1] * u[:, None] + loc[..., 1:] * v[:, None]
    four = lambda q: np.repeat(np.asarray(q, np.float32), 4, axis=0)
    i = np.arange(len(a), dtype=np.int32)[:, None] * 4
    D = {"pos": pos.reshape(-1, 2).astype(np.float32), "loc": loc.reshape(-1, 2).astype(np.float32), "hsize": four(np.column_stack([hx, hy])),
         "rb": four(np.column_stack([hy, np.zeros(len(a))])), "fill": four(c), "edge": four(c)}
    gpu.state.blend_set("ALPHA")
    sh = gfx._get()
    batch_for_shader(sh, "TRIS", D, indices=np.concatenate([i + (0, 1, 2), i + (0, 2, 3)]).astype(np.int32)).draw(sh)


def even(P, loop):
    """N points réguliers le long du trait, pour qu'un pointillé soit régulier"""
    P = np.concatenate([P, P[:1]]) if loop else P
    if len(P) < 2:
        return np.repeat(P, 2, axis=0) + ((0, 0), (.01, 0))
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s = np.unique(np.concatenate([np.linspace(0, d[-1], N), d[np.linspace(0, len(d) - 1, min(len(d), 24)).astype(int)]]))
    return np.column_stack([np.interp(s, d, P[:, k]) for k in (0, 1)])


class Board:
    """Trois cadres. Un trait se nomme (sous-calque, rang) ; side : 0 départ, 1 arrivée"""

    def __init__(self, area, region, units, world):
        self.area, self.region, self.u = area, region, units
        self.M = np.array(region.data.perspective_matrix) @ world
        self.zoom, self.pan, self.size = 1.0, np.zeros(2), None

    def flat(self, m, xyz):
        """Points du calque → plan de l'écran, comme la vue les montre"""
        P = np.column_stack([xyz, np.ones(len(xyz))]) @ (self.M @ m).T
        return P[:, :2] / np.maximum(P[:, 3:], 1e-6) * (self.region.width / 2, self.region.height / 2)

    def open(self, span):
        self.span, self.L = span, ({}, {})
        for n, s in span.sheets.items():
            for side, Z in enumerate((s.A, s.B)):
                for i in s.shown[side]:
                    self.L[side][n, i] = even(self.flat(s.m, Z[i]["xy"]), Z[i]["loop"])
        box = [np.concatenate(list(L.values())) if L else np.zeros((1, 2)) for L in self.L]
        box.append(np.concatenate(box))
        self.mid, self.wide = [(b.min(0) + b.max(0)) / 2 for b in box], [np.maximum(np.ptp(b, axis=0), 1) for b in box]
        self.zoom, self.pan, self.drawn = 1.0, np.zeros(2), {}

    def layout(self):
        """Les trois cadres : côte à côte, ou le résultat dessous si la vue est étroite"""
        u, (x0, y0, x1, y1) = self.u, libre(self.area)
        w, lo, hi, g = x1 - x0, y0 + u(46), y1 - u(44), u(8)
        self.bords = x0, y0, x1, y1
        if w > 1.45 * (hi - lo):
            c = (w - 4 * g) / 3
            self.R = [(g + k * (c + g), lo, g + k * (c + g) + c, hi) for k in range(3)]
        else:
            c, m = (w - 3 * g) / 2, lo + (hi - lo) * .45
            self.R = [(g, m + g / 2, g + c, hi), (2 * g + c, m + g / 2, 2 * g + 2 * c, hi), (g, lo, w - g, m - g / 2)]
        self.R = [(x0 + a, b, x0 + c, d) for a, b, c, d in self.R]
        fit = lambda k: min((self.R[k][2] - self.R[k][0]) / self.wide[k][0], (self.R[k][3] - self.R[k][1] - u(40)) / self.wide[k][1]) * .86
        s = min(fit(0), fit(1))
        self.k = [s, s, min(s, fit(2))]

    def place(self, no, P):
        x0, y0, x1, y1 = self.R[no]
        return (P - self.mid[no]) * self.k[no] * self.zoom + ((x0 + x1) / 2, (y0 + y1) / 2 - self.u(8)) + self.pan

    def panel(self, x, y):
        return next((k for k, (x0, y0, x1, y1) in enumerate(self.R) if x0 <= x <= x1 and y0 <= y <= y1), None)

    def scale(self, f, x, y):
        """Zoom autour de la souris, le même dans les trois cadres"""
        k = self.panel(x, y)
        new = min(20.0, max(.5, self.zoom * f))
        if k is not None:
            x0, y0, x1, y1 = self.R[k]
            at = np.array((x - (x0 + x1) / 2, y - (y0 + y1) / 2 + self.u(8)))
            self.pan = at - (at - self.pan) * new / self.zoom
        self.zoom = new

    def near(self, side, x, y):
        """Le trait sous la souris"""
        best, p = (self.u(12), None), np.array((x, y))
        for key, P in self.L[side].items():
            P = self.place(side, P)
            a, d = P[:-1], np.diff(P, axis=0)
            t = np.clip(((p - a) * d).sum(1) / np.maximum((d ** 2).sum(1), 1e-9), 0, 1)
            best = min(best, (float(np.linalg.norm(a + d * t[:, None] - p, axis=1).min()), key), key=lambda q: q[0])
        return best[1]

    def inside(self, side, a, b):
        """Les traits qui passent dans ce cadre de sélection"""
        lo, hi = np.minimum(a, b), np.maximum(a, b)
        hit = lambda P: ((P >= lo) & (P <= hi)).all(1).any()
        return {key for key, P in self.L[side].items() if hit(self.place(side, P))}

    # ---- à l'écran
    def hue(self, side, key):
        n, i = key
        s = self.span.sheets[n]
        i = i if side == 0 else next(iter(s.mates(1, i)), None)
        return None if i is None or i not in s.pairs else HUES[(s.shown[0].index(i) + 3 * n) % len(HUES)] if i in s.shown[0] else HUES[0]

    def look(self, side, key, lit):
        """(couleur, épaisseur, pointillé) d'un trait"""
        c, on = self.hue(side, key), (side, key) in lit
        return ink(c or ALONE, 1 if on or not lit else .24), self.u(4.5 if on else 2.4), c is None

    def draw_side(self, side, lit, manual, doubts):
        u = self.u
        lines([(self.place(side, P), *self.look(side, key, lit)) for key, P in sorted(self.L[side].items(), key=lambda q: (side, q[0]) in lit)])
        p = Pen()
        for key, P in self.L[side].items():
            on, Q = (side, key) in lit, self.place(side, P)
            m = Q[len(Q) // 2]
            if on and self.hue(side, key):              # par où le trait commence, et vers où il va
                self.arrow(p, Q[::-1] if side and self.span.sheets[key[0]].back.get(next(iter(self.span.sheets[key[0]].mates(1, key[1])), None)) else Q)
            if lit and not on:
                continue
            if (side, key) in manual:
                p.diamond(*m, u(6.5), ink(BG), ink(TEXT), u(1.6))
            elif (side, key) in doubts:
                p.dot(*m, u(6), ink(DOUBT))
                p.rect(m[0] - u(.9), m[1] - u(1), m[0] + u(.9), m[1] + u(3.6), ink(BG))
                p.dot(m[0], m[1] - u(3), u(1), ink(BG))
        p.flush()

    def arrow(self, p, Q):
        u = self.u
        p.dot(*Q[0], u(4.5), ink(BG), ink(TEXT), u(1.8))
        d = Q[-1] - Q[-min(6, len(Q))]
        a, tip = math.atan2(d[1], d[0]), Q[-1]
        p.line([(tip[0] - u(10) * math.cos(a + k), tip[1] - u(10) * math.sin(a + k)) for k in (.5,)] + [tuple(tip)] + [(tip[0] - u(10) * math.cos(a - .5), tip[1] - u(10) * math.sin(a - .5))], ink(TEXT), u(2.2))

    def draw_result(self, f, lit):
        if f not in self.drawn:
            self.drawn[f] = [(n, i, j, even(self.flat(self.span.sheets[n].m, xy), loop)) for n, L in self.span.at(f).items() for i, j, xy, loop in L if len(xy)]
        out = []
        for n, i, j, P in self.drawn[f]:
            side, key = (0, (n, i)) if i is not None else (1, (n, j))
            c, w, _d = self.look(side, key, lit)
            out.append((self.place(2, P), c, w, False))
        lines(out)

    def names(self, spot):
        """Les titres des cadres"""
        u = self.u
        for k, (x0, _y0, _x1, y1) in enumerate(self.R):
            text(x0 + u(12), y1 - u(20), spot[k], u(12), rgb(TEXT if k < 2 else ACCENT_HI))

    def frames(self):
        p = Pen()
        p.rect(0, 0, self.region.width, self.region.height, ink(BG))
        for k, r in enumerate(self.R):
            p.rect(*r, ink(PANEL2), self.u(6), ink(PANEL3), 1)
        p.flush()

    def buttons(self, L):
        """La barre du bas. L : [(nom, texte, touche, allumé, principal)], None pour pousser la suite à droite → {nom: cadre}"""
        u, out, size, (x0, y0, x1, _y1) = self.u, {}, self.u(11.5), self.bords
        wide = lambda b: width(b[1], size) + (width(b[2], size) + u(8) if b[2] else 0) + u(20)
        cut = L.index(None)
        tight = sum(wide(b) + u(6) for b in L if b) + u(16) > x1 - x0
        L = [b and (b[0], b[1], "" if tight else b[2], *b[3:]) for b in L]
        x, p, words = x0 + u(8), Pen(), []
        for k, b in enumerate(L):
            if b is None:
                x = max(x, x1 - u(2) - sum(wide(q) + u(6) for q in L[cut + 1:]))
                continue
            name, say, key, on, main = b
            w = wide(b)
            p.rect(x, y0 + u(10), x + w, y0 + u(36), ink(ACCENT if main else PANEL3, 1 if on else .3, BG), u(5))
            words.append((x + u(10), say, rgb(TEXT if on else FAINT)))
            if key:
                words.append((x + u(18) + width(say, size), key, rgb(TEXT if main else DIM, 1 if on else .5)))
            if on:
                out[name] = x, y0 + u(10), x + w, y0 + u(36)
            x += w + u(6)
        p.flush()
        for x, s, c in words:
            text(x, y0 + u(19), s, size, c)
        return out
