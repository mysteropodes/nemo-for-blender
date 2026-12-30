"""Ce que dessine un calque, en éléments Rive : tracés fixes ou animés, fond, contours, dégradés, images. Le premier rendu est dessiné par-dessus les autres.
Une forme que des effets changent, un texte qui change ou un dessin image par image devient une suite d'états, montrés l'un après l'autre par un « Solo »."""
import math
import os
import re
import xml.etree.ElementTree as ET
import bpy
import numpy as np
from . import dossier, export_rive_cles as cles, fx_dosage_lu, fx_pile, fx_table, pixels, svg_trace as tr, trace
from .aplats import color_source
from .comp import PX
from .couleurs import srgb
from .export_rive_lu import Read
from .export_rive_rml import E, moving, oval, paint, points, simple
from .shapes2d import bounds
from .svg_bits import FLAT, SHAPE
from .svg_look import DOSE

CAP, JOIN, SIDE = ("round", "butt", "square"), ("round", "miter", "bevel"), ("center", "inside", "outside")
OURS, STATES = FLAT | SHAPE | {"stroke", "trim", "ramp", "degrade", "shadow", "glow"}, 240


def read_d(t):
    """L'attribut « d » que l'export SVG écrit → [(fermé, points)]"""
    out, W, i = [], re.findall(r"[MLCZ]|-?[\d.]+(?:e-?\d+)?", t), 0
    while i < len(W):
        c, n = W[i], {"M": 2, "L": 2, "C": 6, "Z": 0}[W[i]]
        v = [float(q) for q in W[i + 1:i + 1 + n]]
        i += 1 + n
        if c == "Z":
            z, P = out[-1]
            if len(P) > 1 and math.dist(P[0][:2], P[-1][:2]) < 1e-3:       # le dernier point est le premier
                P[0][2:4] = P.pop()[2:4]
            out[-1] = True, P
        elif c == "M":
            out.append((False, [[*v, *v, *v]]))
        else:
            P = out[-1][1]
            if c == "C":
                P[-1][4:] = v[:2]
            P.append([*v[-2:], *(v[2:4] if c == "C" else v), *v[-2:]])
    return [s for s in out if len(s[1]) > 1]


def rounded(S, n=2):
    return tuple((z, tuple(tuple(round(v, n) for v in p) for p in P)) for z, P in S)


class Forms(Read):
    # ------------------------------------------------------------ par quel chemin
    def effects(self, o):
        off = self.drop.get(o, ())
        return [q for q in super().effects(o) if q[1] not in off and not fx_dosage_lu.on(o, q[0])]

    def fin(self, o, i, k):
        if super().fin(o, i, k):                        # Rive n'a pas d'image de secours : le reste de l'effet passe, sans ce détail
            self.miss(o, f"détail de l'effet {fx_table.FX[k][0]}")
        return False

    def _plan(self, o):
        """Le même tri que pour le SVG, sans les images de secours : un effet que Rive n'a pas est laissé de côté, et signalé"""
        self.drop.pop(o, None)
        P = super()._plan(o)
        K = {k for i, k, _h in super().effects(o) if not fx_dosage_lu.on(o, i)}
        for k in sorted({k for i, k, _h in super().effects(o) if fx_dosage_lu.on(o, i)}):     # montré en entier, il tromperait
            self.miss(o, DOSE.format(fx_table.FX[k][0]))
        for off in (K - OURS, K - OURS | FLAT & K, K - OURS | FLAT & K | {"ramp", "degrade"}, K):
            if P["how"] != "IMAGE" or not off or dossier.LOW in o:
                break
            self.drop[o] = off
            P = super()._plan(o)
        for k in self.drop.get(o, ()):
            self.miss(o, f"effet {fx_table.FX[k][0]}")
        for _i, k in P["halo"]:
            self.miss(o, f"effet {fx_table.FX[k][0]}")
        if P["how"] == "IMAGE":
            self.miss(o, P["why"])
        L = P["line"]
        if P["how"] == "SHAPE" and len(L) == 1 and not SHAPE & P["K"] and "warp" not in P and o.type != "MESH" and max(L[0][1][k] for k in ("effd", "efff", "onde", "trem")) <= .01 and all(s[0] for _m, S in self.source(o) for s in S):
            P["how"] = "SOURCE"                         # Rive sait poser un contour dedans ou dehors
        return P

    # ------------------------------------------------------------ couleurs
    def hue(self, o, block, path, get, tol=.012):
        """Une couleur de Blender → une couleur d'écran, ou ses clés"""
        see = lambda c: (*(srgb(max(v, 0.0)) for v in tuple(c)[:3]), 1.0)
        here = None if block is o else block
        W = [self.moves(o, path, i, here) for i in range(3)]
        if not any(W):
            return see(get())
        if "bake" not in W:
            L = [cles.from_curve(self.curve(block, path, i), self.F[0]) if w else [[0.0, get()[i], cles.HOLD, None]] for i, w in enumerate(W)]
            return cles.colors(L, see, tol)
        L = self.ask(o, ("hue", path), lambda: see(get()))
        if self.made:
            self.cook(o, "expressions, liens et courbes spéciales")
        return cles.tint([f - self.F[0] for f, _v in L], [v for _f, v in L], tol)

    def ground(self, o, slot, S):
        """La couleur du fond, ou son dégradé"""
        P = self.plan(o)
        solid = P["tint"] and len(P["tint"]) == 1 and P["tint"][0][1] == "fill" and self.fxv(o, P["tint"][0][0], "fill", "opacite") > 99.9
        if solid:
            p = fx_pile.prop(P["tint"][0][0], "couleur")
            return self.hue(o, o, f'["{p}"]', lambda: self.fxv(o, P["tint"][0][0], "fill", "couleur"))
        if "grad" in P:
            return self.slope(o, "fond", lambda: self.plan(o)["grad"], [s for _m, q in S for s in q])
        m = o.material_slots[slot].material if slot < len(o.material_slots) else None
        n = next((n for n in m.node_tree.nodes if n.type == "RGB"), None) if m and m.node_tree and slot else color_source(o)
        if m and (o, m.name) in self.tone:
            if any(self.curve(o, f'["{fx_pile.prop(i, q[0])}"]') for i, k, _h in P["tint"] for q in fx_table.FX[k][3]) or n and self.curve(n.id_data, n.outputs[0].path_from_id("default_value")):
                self.close(o, "effets de couleur animés (couleur fixe)")
            return (*self.tone[o, m.name], 1.0)
        if n is None:
            return .9, .9, .9, 1.0
        return self.hue(o, n.id_data, n.outputs[0].path_from_id("default_value"), lambda: n.outputs[0].default_value)

    def ramp_of(self, o, g, S):
        """Un dégradé lu à l'instant → (sorte, [place…], [(position, couleur)]). S : les tracés qu'il remplit, pour savoir combien de fois il se répète"""
        def f(t):
            c = g["f"](t)
            return (*(float(v) for v in c[:3]), float(self.seen(c[3], c[:3])) if c[3] < .9995 else 1.0)
        L = tr.stops(f, g["knots"], 16) if not g.get("hard") else [(min(max(k, 0), 1), f(k)) for k in sorted(g["knots"]) if k > -.001]
        L = [(float(t), tuple(float(v) for v in c)) for t, c in L]
        b = bounds(S)
        C = [(x, y) for x in (b[0], b[2]) for y in (b[1], b[3])]
        if "axis" in g:
            a, b_, c = g["axis"]
            q = max(a * a + b_ * b_, 1e-18)
            T = [a * x + b_ * y + c for x, y in C]
            n0, n1 = (math.floor(min(T) + 1e-3), math.ceil(max(T) - 1e-3)) if g["spread"] != "pad" else (0, 1)
            x, y = -c * a / q, -c * b_ / q
            kind, place = "line", [x + a / q * n0, y + b_ / q * n0, x + a / q * n1, y + b_ / q * n1]
        else:
            M = np.array([*g["uv"], (0, 0, 1)], float)
            far = max(math.hypot(*(M @ (x, y, 1))[:2]) for x, y in C)
            M = np.linalg.inv(M) if abs(np.linalg.det(M)) > 1e-15 else np.eye(3)
            kind, n0, n1 = "ring", 0, math.ceil(far) if g["spread"] != "pad" else 1
            place = list(oval((M[0, 0], M[1, 0], M[0, 1], M[1, 1], M[0, 2], M[1, 2])))
            place[2:4] = place[2] * n1, place[3] * n1
            r = g["inner"]
            L = [(r + t * (1 - r), c) for t, c in L]
            if max(map(abs, g["focal"])) > .01:
                self.close(o, "dégradé rond au foyer décalé (centré)")
        n1 = min(max(n1, n0 + 1), n0 + 24)
        if n1 - n0 > 1 or n0:
            back = lambda k: g["spread"] == "reflect" and k % 2
            L = [((k - n0 + (1 - t if back(k) else t)) / (n1 - n0), c) for k in range(n0, n1) for t, c in (reversed(L) if back(k) else L)]
        return kind, place, L

    def slope(self, o, key, get, S):
        """Un dégradé, fixe ou animé → ce que « paint » attend"""
        R = self.ask(o, ("ramp", key), lambda: self.ramp_of(o, get(), S)) if self.busy(o) else [(0, self.ramp_of(o, get(), S))]
        kind, place, L = R[0][1]
        if all(np.allclose(r[1], place, atol=.01) and len(r[2]) == len(L) and all(abs(a[0] - b[0]) < 1e-3 and np.allclose(a[1], b[1], atol=.004) for a, b in zip(r[2], L)) for _f, r in R):
            return {kind: place, "stops": L}
        self.cook(o, "dégradés animés")
        F, T = [f - self.F[0] for f, _r in R], sorted({round(t, 3) for _f, r in R for t, _c in r[2]})
        T = T if len(T) <= 16 else [i / 15 for i in range(16)]
        place = cles.reduce_all(F, [r[1][:4] + r[1][4:] for _f, r in R], .1)
        C = [[tuple(float(np.interp(t, [q[0] for q in r[2]], [q[1][i] for q in r[2]])) for i in range(4)) for _f, r in R] for t in T]
        if kind == "ring":
            if max(abs(r[1][2] - r[1][3]) for _f, r in R) > .02 * max(r[1][2] for _f, r in R):
                self.close(o, "dégradé ovale animé (rond)")
            x, y, r = place[:3]
            end = cles.together([x, r], lambda v: (v[0] + v[1],), (.1,))[0]
            return {"line": [x, y, end, y], "round": True, "stops": list(zip(T, map(lambda c: cles.tint(F, c), C)))}
        return {"line": place, "stops": list(zip(T, map(lambda c: cles.tint(F, c), C)))}

    # ------------------------------------------------------------ une forme
    def form(self, name, paths, paints):
        """Une forme. paths : tracés fixes, ou éléments déjà faits. Un dégradé ovale demande une forme étirée, dont les points sont comptés à l'envers"""
        for tag, what, a, kids in paints:
            if isinstance(what, dict) and len(what.get("ring", ())) == 5:
                x, y, r, s, t = what["ring"]
                if abs(r - s) > 1e-3 * max(r, s) and s > 1e-6 and len(paints) == 1 and tag == "Fill" and paths and not isinstance(paths[0], E):
                    c, d, k = math.cos(t), math.sin(t), s / r
                    f = lambda u, v: ((u - x) * c + (v - y) * d, ((v - y) * c - (u - x) * d) / k)
                    inner = [(z, [[w for i in (0, 2, 4) for w in f(*p[i:i + 2])] for p in P]) for z, P in paths]
                    return E("Shape", name, [*map(points, inner), paint(tag, {**what, "ring": (0.0, 0.0, r)}, **a)], x=x, y=y, rotation=t, scaleY=k)
                what["ring"] = x, y, (r + s) / 2 if abs(r - s) > 1e-3 * max(r, s) else r
        flat = not any(q.tag in ("TrimPath", "DashPath") for *_p, kids in paints for q in kids)
        out = E("Shape", name, [p if isinstance(p, E) else flat and simple(p) or points(p) for p in paths])
        for tag, what, a, kids in paints:
            q = paint(tag, what, **a)
            if isinstance(what, dict) and what.get("round"):
                q.kids[0].tag = "RadialGradient"
            q.kids += kids
            out.kids.append(q)
        return out

    def num_fx(self, o, i, kind, k, tol=.05, scale=1.0, add=0.0):
        p = fx_pile.prop(i, k)
        return self.track(o, f'["{p}"]', 0, lambda: float(self.fxv(o, i, kind, k)), tol, scale, add)

    def part(self, o, i, kind, serial, turn=0.0):
        """Un tracé partiel, ou rien s'il garde tout"""
        a, b = (self.num_fx(o, i, kind, k, .1, .01) for k in ("debut", "fin"))
        if a == 0 and b == 1:
            return []
        return [E("TrimPath", start=a, end=b, offset=turn, modeValue="sequential" if serial else "synchronized")]

    def gone(self, o, w, kids, cap):
        """L'épaisseur d'un contour, mise à zéro quand son tracé partiel ne garde rien : Rive y laisserait un point, celui des bouts ronds ou carrés"""
        T = [(q.anim.get(k) or [[0.0, q.a.get(k, 0), cles.HOLD, None]] for k in ("start", "end")) for q in kids if q.tag == "TrimPath"]
        if cap == "butt" or not T:
            return w
        T, F = [tuple(q) for q in T], [f - self.F[0] for f in self.F]
        on = [all(abs(cles.read(a, f) - cles.read(b, f)) > 1e-5 for a, b in T) for f in F]
        if all(on):
            return w
        if not any(on):
            return 0
        if isinstance(w, list):
            return cles.reduce(F, [cles.read(w, f) * k for f, k in zip(F, on)], .05)
        return cles.steps(F, [w * k for k in on])

    def lines(self, o, P, cut):
        """Les contours d'un calque → [(« Stroke », couleur, réglages, ce qu'il contient)]"""
        out = []
        for i, v in P["line"]:
            w, S = self.num_fx(o, i, "stroke", "largeur"), [s for _m, q in self.source(o) for s in q]
            if w == 0:
                continue
            key = f'["{fx_pile.prop(i, "couleur")}"]'
            if v["grad"] > .5 or "ink" in P:
                c = self.ink(o, i, v)
                kind, place, L = self.ramp_of(o, c, S) if isinstance(c, dict) else (0, 0, 0)
                c = {kind: place, "stops": L} if kind else (*c[0], 1.0)
                if self.curve(o, key):
                    self.close(o, "contour en dégradé animé (fixe)")
            elif any(m[0] == o for m in self.tone):
                c = (*self.ink(o, i, v)[0], 1.0)
            else:
                c = self.hue(o, o, key, lambda i=i: self.fxv(o, i, "stroke", "couleur"))
            kids = [*cut, *self.part(o, i, "stroke", False)]
            if v["tiret"] > .01:
                gap = self.num_fx(o, i, "stroke", "vide" if v["vide"] > .01 else "tiret")
                kids.append(E("DashPath", "Tirets", [E("Dash", length=self.num_fx(o, i, "stroke", "tiret")), E("Dash", length=gap)], dash=self.num_fx(o, i, "stroke", "tdecal", .1, -1.0)))
            w = self.gone(o, w, kids, CAP[round(v["bout"])])
            if w == 0:
                continue
            a = dict(thickness=w, cap=CAP[round(v["bout"])], join=JOIN[round(v["joint"])])
            if v["place"] > .5:
                a["position"] = SIDE[round(v["place"])]
            out.append(("Stroke", c, a, kids))
        return out

    # ------------------------------------------------------------ la source telle quelle
    def outline(self, o):
        """Les tracés de la source : (« one », tracés), (« move », tracés à clés) ou (« many », [(image, rang)], états)"""
        copy = lambda L: [(m, [(bool(z), [list(p) for p in P]) for z, P in S]) for m, S in L]

        def get():
            if o.type != "CURVE" or any(s.type != "BEZIER" for s in o.data.splines):
                return copy(self.source(o))
            out = {}                                    # les poignées telles quelles : « source » efface celles d'un segment qui passe par la droite, et la forme sauterait
            for s, q in zip(o.data.splines, self.points_of(o)):
                if len(q["pts"]) > 1:
                    out.setdefault(s.material_index, []).append((bool(q["closed"]), [[v for h in p[:3] for v in (h[0] * PX, -h[1] * PX)] for p in q["pts"]]))
            return sorted(out.items())
        if not self.busy(o):
            return "one", copy(self.source(o))
        L = self.ask(o, "paths", get)
        K = [tuple((m, rounded(S)) for m, S in q) for _f, q in L]
        if len(set(K)) == 1:
            return "one", copy(self.source(o))
        F, form = [f - self.F[0] for f, _q in L], lambda q: [(m, [(z, len(P)) for z, P in S]) for m, S in q]
        if o.type == "CURVE" and all(form(q) == form(L[0][1]) for _f, q in L):
            fc = trace.curve(o)
            must = [k.co.x - self.F[0] for k in fc.keyframe_points] if fc else []
            M = [[v for _m, S in q for _z, P in S for p in P for v in p] for _f, q in L]
            T = cles.reduce_all(F, M, .12, must if len(must) < len(F) / 2 else ())
            if len(T[0]) > len([m for m in must if F[0] <= m <= F[-1]]) + 2 or not fc:
                self.cook(o, "tracés animés")
            T = iter(T)
            return "move", [(m, [(z, [[next(T) for _ in range(6)] for _p in P]) for z, P in S]) for m, S in L[0][1]]
        self.cook(o, "texte ou tracé qui change de forme")
        seen = {}
        return "many", [(f, seen.setdefault(k, len(seen))) for f, k in zip(F, K)], [next(q for (_f, q), k in zip(L, K) if k == s) for s in seen]

    def rule(self, o):
        """Des lettres aux tracés qui se recouvrent restent pleines ; un tracé dessiné, lui, se troue"""
        return "nonZero" if o.type == "FONT" else "evenOdd"

    def plain_(self, o, P):
        way, *G = self.outline(o)
        trims = [(i, k) for i, k, _h in P["E"] if k == "trim"]
        cut = [q for i, _k in trims[:1] for q in self.part(o, i, "trim", self.fxv(o, i, "trim", "suite") > .5, self.num_fx(o, i, "trim", "decal", .3, 1 / 360))]
        full = self.filled(o)

        def draw(S):
            every = [s for _m, q in S for s in q]
            if not every:
                return []
            made = lambda q: [moving(z, T) if way == "move" else (z, T) for z, T in q]
            flat = [(m, [(z, [[k[0][1] for k in p] for p in T]) for z, T in q]) for m, q in S] if way == "move" else S
            line = self.lines(o, P, cut)
            fill = [("Fill", self.ground(o, m, flat), {"fillRule": self.rule(o)}, list(cut)) for m, _q in S] if full else []
            fresh = lambda q: (*q[:3], [E(k.tag, k.name, k.kids, **{**k.a, **k.anim}) for k in q[3]])      # un tracé partiel par peinture
            oval_ = any(isinstance(f[1], dict) and len(f[1].get("ring", ())) == 5 and abs(f[1]["ring"][2] - f[1]["ring"][3]) > .01 for f in fill)
            if len(S) == 1 and not (oval_ and line):
                return [self.form("Tracé", made(every), [fresh(q) for q in (*fill, *line)])] if fill or line else []
            out = [self.form("Fond", made(q), [fresh(f)]) for (_m, q), f in zip(S, fill)][::-1]
            return ([self.form("Contour", made(every), [fresh(q) for q in line])] if line else []) + out
        if way != "many":
            return draw(G[0])
        return self.solo(o, G[0], [draw(S) for S in G[1]])

    def solo(self, o, L, states):
        """Des états montrés l'un après l'autre. L : [(image, rang de l'état)]"""
        if len(states) == 1:
            return states[0]
        X = [E("Node", f"État {i + 1}", k) for i, k in enumerate(states)]
        q = E("Solo", "Images", X)
        return [q.set("activeComponentId", [[float(f), X[i], cles.HOLD, None] for f, i in ((f, i) for n, (f, i) in enumerate(L) if not n or L[n - 1][1] != i)])]

    # ------------------------------------------------------------ une forme changée par ses effets, un dessin
    def lay(self, A, f, mid=(0, 0)):
        return f(lambda S: tr.d(S, 3), None) if self.inks is not None else super().lay(A, f, mid)

    def see(self, o, co):
        return np.c_[co[:, 0] * PX, -co[:, 1] * PX] if self.inks is not None else super().see(o, co)

    def paint(self, what, tint, *k):
        if self.inks is None:
            return super().paint(what, tint, *k)
        self.inks.append(what)
        return f'{k[0] if k else "fill"}="{len(self.inks) - 1}"'

    def rows_now(self, o):
        """Ce que le calque dessine à cette image, dans son repère, du bas vers le haut : [(tracés, règle, épaisseur, peinture)]"""
        P, self.inks = self.plan(o), []
        try:
            if P["how"] == "DRAW":
                t = self.drawing(o, np.eye(3), None)
            else:
                if any(np.ptp(p.co[:, 2]) > .05 for p in self.parts(o) if len(p.co)):
                    self.close(o, "relief d'une forme (vue à plat)")
                t = self.evaluated(o, P, np.eye(3), None)
        finally:
            inks, self.inks = self.inks, None
        out = []

        def walk(e, a):
            for q in e:
                if q.tag == "g":
                    walk(q, a * float(q.get("opacity", 1)))
                    continue
                S = read_d(q.get("d", ""))
                if not S:
                    continue
                line = q.get("stroke")
                c = inks[int(line or q.get("fill"))]
                if isinstance(c, dict):
                    kind, place, L = self.ramp_of(o, c, S)
                    c = {kind: tuple(place), "stops": tuple((t, (*v[:3], v[3] * a)) for t, v in L)}
                else:
                    k = tuple(float(v) for v in c[0][:3])
                    c = *k, float(self.seen(c[1], k)) * a if c[1] < .9995 else a
                out.append((S, q.get("fill-rule", "nonzero"), float(q.get("stroke-width", 0)) if line else 0.0, c))
        walk(ET.fromstring(f"<r>{t}</r>"), 1.0)
        return out

    def states(self, o, P):
        L = self.ask(o, "rows", lambda: self.rows_now(o)) if self.busy(o) else [(self.F[0], self.rows_now(o))]
        form = [tuple((rounded(S), rule, round(w, 2)) for S, rule, w, _c in R) for _f, R in L]
        F = [f - self.F[0] for f, _R in L]

        def draw(R, C=None):
            out = []
            for n, (S, rule, w, c) in enumerate(R):
                c = C[n] if C else dict(c) if isinstance(c, dict) else c
                out.append(self.form("Trait" if w else "Forme", S, [("Stroke", c, dict(thickness=w, cap="round", join="round"), []) if w else ("Fill", c, {"fillRule": "evenOdd" if rule == "evenodd" else "nonZero"}, [])]))
            return out[::-1]
        if len(set(form)) == 1:                         # la forme ne bouge pas : seules ses couleurs peuvent changer
            R = [r for _f, r in L]
            if any(isinstance(c, dict) for r in R for *_q, c in r):
                if any(q[3] != p[3] for r in R for p, q in zip(R[0], r)):
                    self.close(o, "dégradé animé d'une forme changée par un effet (fixe)")
                return draw(R[0])
            C = [cles.tint(F, [r[n][3] for r in R]) for n in range(len(R[0]))]
            if any(len(c) > 1 for c in C):
                self.cook(o, "couleurs changées par un effet")
            return draw(R[0], C)
        keys = [(k, repr([c for *_q, c in R])) for k, (_f, R) in zip(form, L)]
        if len(set(keys)) > STATES:
            n = math.ceil(len(set(keys)) / STATES)
            keys = [keys[i // n * n] for i in range(len(keys))]
            self.close(o, "formes trop nombreuses (une image sur plusieurs)")
        self.cook(o, "dessins image par image" if P["how"] == "DRAW" else "formes changées par un effet")
        seen, R = {}, {}
        for (_f, r), k in zip(L, [(k, repr([c for *_q, c in R])) for k, (_f, R) in zip(form, L)]):
            R.setdefault(k, r)
        return self.solo(o, [(f, seen.setdefault(k, len(seen))) for f, k in zip(F, keys)], [draw(R[k]) for k in seen])

    # ------------------------------------------------------------ une image
    def photo(self, o, node):
        img, b = node.image, self._local(o)
        if img not in self.images:
            path = bpy.path.abspath(img.filepath_from_user()) if img.source == "FILE" else ""
            data = bytes(img.packed_file.data) if img.packed_file else open(path, "rb").read() if path and os.path.isfile(path) else b""
            kind = pixels.kind(data)
            if kind not in (".png", ".jpg", ".jpeg"):   # un format que Rive ne lit pas : refait en PNG
                data, kind = self.redo(img), ".png"
            name = re.sub(r"[^\w\-]+", "_", os.path.splitext(img.name)[0]).strip("_") or "image"
            while any(name + kind == f for _e, f, _d in self.images.values()):
                name += "_"
            self.images[img] = E("ImageAsset", img.name), name + kind, data
        e, _file, data = self.images[img]
        if not data:
            self.miss(o, "image introuvable")
            return []
        w, h = img.size
        return [E("Image", "Image", assetId=e, x=(b[0] + b[2]) / 2 * PX, y=-(b[1] + b[3]) / 2 * PX, scaleX=(b[2] - b[0]) * PX / max(w, 1), scaleY=(b[3] - b[1]) * PX / max(h, 1))]

    def redo(self, img):
        w, h = img.size
        if not w or not h or not img.has_data and not len(img.pixels):
            return b""
        a = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)[::-1]
        p = os.path.join(bpy.app.tempdir, "nemokit_rive.png")
        pixels.png(p, np.round(np.clip(a, 0, 1) * 255).astype(np.uint8))
        with open(p, "rb") as f:
            data = f.read()
        os.remove(p)
        return data

    # ------------------------------------------------------------ un calque
    def drawing_of(self, o):
        """Tout ce que dessine un calque, dans son repère, du dessus vers le dessous"""
        P = self.plan(o)
        if P["how"] == "IMAGE":
            return []
        if P["how"] == "PICTURE":
            return self.photo(o, P["node"])
        return self.plain_(o, P) if P["how"] == "SOURCE" else self.states(o, P)

    def silhouette(self, o, invert):
        """La forme d'un calque, sans peinture, pour découper les autres"""
        P = self.plan(o)
        big = [E("Rectangle", "Tout", width=4e4, height=4e4)] if invert else []
        if P["how"] == "PICTURE":
            b = self._local(o)
            return [E("Shape", "Découpe", [*big, E("Rectangle", "Cadre", x=(b[0] + b[2]) / 2 * PX, y=-(b[1] + b[3]) / 2 * PX, width=(b[2] - b[0]) * PX, height=(b[3] - b[1]) * PX)])]
        if P["how"] == "SOURCE":
            way, *G = self.outline(o)
            if way == "one":
                return [E("Shape", "Découpe", [*big, *(simple(s) or points(s) for _m, q in G[0] for s in q)])]
            if way == "move":
                return [E("Shape", "Découpe", [*big, *(moving(z, T) for _m, q in G[0] for z, T in q)])]
        elif P["how"] == "SHAPE" and not self.busy(o):
            return [E("Shape", "Découpe", [*big, *(points(s) for S, *_q in self.rows_now(o) for s in S)])]
        self.miss(o, "cache dont la forme change d'un coup")
        return []
