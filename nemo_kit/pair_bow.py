"""Dans « Paires de traits » : la trajectoire des traits choisis, posée sur le résultat, et ses deux poignées à tirer."""
import numpy as np
from .gfx import Pen
from .pair_view import ink, lines
from .style import ACCENT_HI, BG, TEXT

FINE = np.linspace(0, 1, 33)


class Bow:
    # plusieurs traits choisis se courbent ensemble : une seule trajectoire, celle du milieu du groupe

    def __init__(self, tool):
        self.tool = tool

    def keys(self):
        """Les traits de départ choisis, d'un côté ou de l'autre, qui ont un pendant"""
        S, sel = self.tool.span.sheets, self.tool.sel
        L = set(sel[0]) | {(n, i) for n, j in sel[1] for i in S[n].mates(1, j)}
        return sorted((n, i) for n, i in L if i in S[n].pairs)

    def shape(self):
        """(trajectoire, [départ, poignée, poignée, arrivée], une marque par image) sur l'écran, ou rien si le groupe ne bouge pas"""
        t = self.tool
        span, b, arc = t.span, t.board, t.span.q["arc"]
        way, four, ticks = [], [], []
        for n, i in self.keys():
            s = span.sheets[n]
            v = s.grips(i, arc)
            for q in s.parts(i):
                d = q.cq - q.cp
                four.append(b.flat(s.m, np.array([q.cp, q.cp + d / 3 + (*v[0], 0), q.cp + d * 2 / 3 + (*v[1], 0), q.cq])))
                way.append(b.flat(s.m, np.array([q.centre(x, arc) for x in FINE])))
                ticks.append(b.flat(s.m, np.array([q.centre(span.pace(n, f), arc) for f in span.frames()])))
        if not four:
            return None
        way, four, ticks = (b.place(2, np.mean(L, 0)) for L in (way, four, ticks))
        return (way, four, ticks) if np.linalg.norm(four[3] - four[0]) > b.u(8) else None

    def hit(self, x, y):
        """La poignée sous la souris : 0, 1, ou rien"""
        s = self.shape()
        if s is None:
            return None
        far = np.linalg.norm(s[1][1:3] - (x, y), axis=1)
        k = int(far.argmin())
        return k if far[k] < self.tool.board.u(11) else None

    # ---- le geste
    def grab(self, k):
        t = self.tool
        self.no, self.old = k, t.span.save()
        self.base = {(n, i): t.span.sheets[n].grips(i, t.span.q["arc"]) for n, i in self.keys()}

    def pull(self, dx, dy):
        """dx, dy : chemin de la souris depuis l'appui"""
        t, new = self.tool, {}
        b = t.board
        for (n, i), v in self.base.items():
            m = t.span.sheets[n].m
            o, ex, ey = b.flat(m, np.array([(0, 0, 0), (1, 0, 0), (0, 1, 0)], float))
            v = v.copy()
            v[self.no] += np.linalg.solve(np.column_stack([ex - o, ey - o]), np.array((dx, dy)) / (b.k[2] * b.zoom))
            new[n, i] = v
        self.show(new)

    def show(self, new):
        self.tool.span.bend(new)
        self.tool.board.drawn = {}

    def end(self):
        return self.tool.span.bent(self.old)

    def back(self):
        """Échap pendant le geste"""
        self.show({(n, i): self.old[n][3][i] for n, i in self.base})

    def straight(self):
        """Double-clic : la trajectoire de l'intervalle revient"""
        self.old = self.tool.span.save()
        self.show({key: np.zeros((2, 2)) for key in self.keys()})
        return self.end()

    def draw(self):
        s = self.shape()
        if s is None:
            return
        u, p, d = self.tool.board.u, Pen(), self.tool.down
        way, four, ticks = s
        lines([(way, ink(TEXT, .85), u(1.6), False)])
        for a, h in ((four[0], four[1]), (four[3], four[2])):
            p.line([tuple(a), tuple(h)], ink(ACCENT_HI, .7), u(1.2))
        for x, y in ticks:
            p.dot(x, y, u(2.2), ink(TEXT))
        held = self.no if d and d["kind"] == "BOW" else self.hit(*self.tool.mouse)
        for k in (0, 1):
            p.dot(*four[k + 1], u(6.5 if k == held else 5), ink(TEXT if k == held else ACCENT_HI), ink(BG), u(1.4))
        p.flush()
