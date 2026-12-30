"""Ce que l'export SVG sait dire d'un calque : par quel chemin il passe, son fond, son dégradé, ses contours."""
import math
import numpy as np
from . import caches, dossier, fx_degrade, fx_dosage_lu, fx_pile, fx_table, lettres, mattes_image, plume_masque, shapes2d, svg_trace as tr, text_lu
from .aplats import color_source
from .couleurs import srgb
from .comp import PX
from .fx_noeuds import image_node
from .shapes2d import bounds
from .svg_bits import FLAT, S255, SHAPE, STILL, nth, num
from .svg_read import plane, read_ramp


DOSE = "effet {0} dosé"


class Look:
    def fin(self, o, i, k):
        """Ce que des tracés ne savent pas dire : un dégradé en pointillé, la traînée ou le flou d'une lettre. Le calque passe en image"""
        return k == "degrade" and self.fxv(o, i, k, "gforce") > .01 or k == "texte" and bool({"t_tire", "t_flou"} & set(text_lu.used(o, i)))

    # ------------------------------------------------------------ par quel chemin passe un calque
    def plan(self, o):
        """{how: SOURCE | SHAPE | DRAW | PICTURE | IMAGE, why, line: contours, …}"""
        k = ("plan", o)
        if k not in self.cache:
            self.cache[k] = self._plan(o)
        return self.cache[k]

    def effects(self, o):
        """Les effets à dire : (numéro, sorte, dossier d'où il vient)"""
        return [(i, k, h) for i, k, on, h in fx_pile.full(o) if on and k not in STILL and not (k == "mask" and plume_masque.idle(o, i))]

    def _plan(self, o):
        E = self.effects(o)
        K = {k for _i, k, _h in E} | ({"texte"} if lettres.on(o) else set())             # plusieurs styles : les nœuds écrivent le texte, comme avec un animateur
        P = {"E": E, "K": K, "halo": [(i, k) for i, k, _h in E if k in ("shadow", "glow")], "alpha": 1.0, "line": [], "tint": [(i, k, h) for i, k, h in E if k in FLAT]}
        image = lambda why: {**P, "how": "IMAGE", "why": why}
        said = lambda L: image(" et ".join(sorted({fx_table.FX[k][0] for k in L})))
        rest = K - {"shadow", "glow"}
        if dossier.LOW in o:
            return image("effets d'un dossier")
        if dosed := {k for i, k, _h in E if fx_dosage_lu.on(o, i)}:       # un tracé montre un effet en entier, ou pas du tout
            return image(" et ".join(sorted(DOSE.format(fx_table.FX[k][0]) for k in dosed)))
        if o.type == "GREASEPENCIL":
            return said(rest) if rest else {**P, "how": "DRAW"}
        n, node = image_node(o), color_source(o)
        if n:
            if rest:
                return said(rest)
            if n.image.source not in {"FILE", "GENERATED"} or not self._whole(o):
                return image("vidéo ou suite d'images" if n.image.source not in {"FILE", "GENERATED"} else "image recadrée")
            return {**P, "how": "PICTURE", "node": n}
        if o.type not in {"MESH", "CURVE", "FONT"}:
            return image("objet 3D")
        bad = rest - FLAT - SHAPE - {"stroke", "trim", "ramp", "degrade"}
        for i, k, _h in E:
            if k == "mask":
                if self.fxv(o, i, k, "doux") > .01 or caches.DRAWN in o and plume_masque.wide(o):
                    bad |= {k}
                P["alpha"] *= self.fxv(o, i, k, "opacite") / 100
        if "mask" in K and P["halo"]:
            bad |= {"mask"}
        if bad:
            return said(bad)
        for i, k, h in E:
            if k in {"ramp", "degrade"} and (h is not None or P["tint"]):
                return said({k})
            if self.fin(o, i, k):
                return said({k})
        box = self._local(o)
        if node is None or node.type not in ("RGB", "VALTORGB"):
            return image("matière faite de nœuds")
        if node.type == "VALTORGB":
            if P["tint"] and not (len(P["tint"]) == 1 and P["tint"][0][1] == "fill" and self.fxv(o, P["tint"][0][0], "fill", "opacite") > 99.9):
                return said({k for _i, k, _h in P["tint"]})
            try:
                P["grad"] = read_ramp(node, box)
            except (ValueError, KeyError, IndexError, AttributeError):
                return image("dégradé inhabituel")
        r = next((i for i, k, _h in E if k == "ramp"), None)
        if r is not None:
            P["grad"] = self._axis(o, r, node, box)
        for i, k, _h in E:
            if k == "degrade":
                a = fx_pile.aim(o, i, k)
                base = tuple(node.outputs[0].default_value)[:3] if node.type == "RGB" else None
                g = fx_degrade.written(lambda q: self.fxv(o, i, k, q), base, lambda f: plane(lambda p: f(p[0] * PX, -p[1] * PX)), srgb)
                P.update({n: g for n, no in (("grad", 2), ("ink", 1)) if a != no})
        if any(m.type not in {"NODES", "HOOK"} for m in o.modifiers) or any(m.type == "NODES" and not m.name.startswith("AK ") for m in o.modifiers):
            P["warp"] = True                            # un os, une grille, un groupe de nœuds à lui
        hard = SHAPE & K or "warp" in P or o.type == "MESH" and self._square(o) is None
        for i, k, _h in E:
            if k == "stroke":
                v = {q[0]: self.val(o, fx_pile.prop(i, q[0]), q[3]) for q in fx_table.FX["stroke"][3]}
                if v["grad"] > 1.5:
                    return image("dégradé le long du contour")
                hard = hard or v["place"] > .5 or max(v["effd"], v["efff"], v["onde"], v["trem"]) > .01
                P["line"].append((i, v))
        hard = hard or len(P["line"]) > 1               # un second contour borde le premier : il n'a plus la même forme
        A = self.grid(o)
        if P["line"] and A is not None and not self.straight(A):
            hard = True                                 # vu de biais, un trait n'a plus la même épaisseur partout
        return {**P, "how": "SHAPE" if hard else "SOURCE"}

    def _whole(self, o):
        """Une image posée sur un simple rectangle, tout entière ?"""
        me = o.data
        if o.type != "MESH" or len(me.vertices) != 4 or not me.uv_layers.active or any(m.name != mattes_image.MOD for m in o.modifiers):
            return False
        b = self._local(o)
        for l, u in zip(me.loops, me.uv_layers.active.uv):
            c = me.vertices[l.vertex_index].co
            if abs((c.x - b[0]) / max(b[2] - b[0], 1e-9) - u.vector.x) + abs((c.y - b[1]) / max(b[3] - b[1], 1e-9) - u.vector.y) > 1e-3:
                return False
        return True

    def _square(self, o):
        """Le contour d'un solide, en pixels du calque"""
        me = o.data
        if len(me.polygons) != 1 or max((abs(v.co.z) for v in me.vertices), default=0) > 1e-4:
            return None
        return [tr.poly([(me.vertices[i].co.x * PX, -me.vertices[i].co.y * PX) for i in me.polygons[0].vertices])]

    def _local(self, o):
        """Cadre de la source, en unités"""
        if o.type == "MESH":
            P = [(v.co.x, v.co.y) for v in o.data.vertices]
        else:
            P = [(x / PX, -y / PX) for _m, S in self.source(o) for b in [bounds(S)] for x, y in ((b[0], b[1]), (b[2], b[3]))]
        return (min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)) if P else (0, 0, 1, 1)

    def _axis(self, o, i, node, box):
        """L'effet « Dégradé » (fx_color.color_step) : une couleur en haut, l'autre en bas, l'angle tourne autour du milieu"""
        a, b = (tuple(self.fxv(o, i, "ramp", k))[:3] for k in "ab")
        t, keep = math.radians(self.fxv(o, i, "ramp", "angle")), self.fxv(o, i, "ramp", "melange") / 100
        w, h = max(box[2] - box[0], 1e-9), max(box[3] - box[1], 1e-9)
        base = tuple(node.outputs[0].default_value)[:3] if node.type == "RGB" else None
        g = {"spread": "pad", "focal": (0, 0), "inner": 0.0, "knots": [],
             "axis": plane(lambda p: .5 - ((p[0] - box[0]) / w - .5) * math.sin(t) - ((p[1] - box[1]) / h - .5) * math.cos(t))}
        if base is None:
            keep, base = 0.0, a
        g["f"] = lambda x: (*(srgb((u + (v - u) * x) * (1 - keep) + z * keep) for u, v, z in zip(a, b, base)), 1.0)
        return g

    # ------------------------------------------------------------ les tracés de la source
    def source(self, o):
        """[(rang de matière, tracés)] en pixels du calque, avant les effets"""
        k = ("source", o)
        if k in self.cache:
            return self.cache[k]
        f = lambda p, l, r: [p[0] * PX, -p[1] * PX, l[0] * PX, -l[1] * PX, r[0] * PX, -r[1] * PX]
        out = {}
        if o.type == "MESH":
            out[0] = self._square(o) or []
        elif o.type == "CURVE" and all(s.type == "BEZIER" for s in o.data.splines):
            for s, q in zip(o.data.splines, self.points_of(o)):
                if len(q["pts"]) > 1:
                    out.setdefault(s.material_index, []).append((bool(q["closed"]), [f(*p[:3]) for p in q["pts"]]))
        else:
            x = o.evaluated_get(self.dg) if o.type == "CURVE" else o
            cu = x.to_curve(self.dg)
            for s in cu.splines:
                P = [f(p.co, p.handle_left, p.handle_right) for p in s.bezier_points] if s.type == "BEZIER" else [f(p.co, p.co, p.co) for p in s.points]
                if len(P) > 1:
                    out.setdefault(s.material_index, []).append((s.use_cyclic_u, P))
            x.to_curve_clear()
        for S in out.values():
            for z, P in S:                              # un segment droit n'a pas besoin de poignées
                for a, b in shapes2d.segments((z, P)):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    ln = math.hypot(dx, dy)
                    if ln > 0 and all(abs((h[0] - q[0]) * dy - (h[1] - q[1]) * dx) / ln < .004 for h, q in ((a[4:], a), (b[2:4], b))):
                        a[4:], b[2:4] = a[:2], b[:2]
        self.cache[k] = sorted(out.items())
        return self.cache[k]

    # ------------------------------------------------------------ couleurs
    def paint(self, what, tint, *k):
        """what : (couleur sRVB, opacité) ou un dégradé → attributs. tint : ce qu'en fait un cache"""
        n = k[0] if k else "fill"
        if isinstance(what, dict):
            return f'{n}="{self.gradient(what, tint)}"'
        c, a = tint(*what) if tint else what
        a = float(self.cast(a, c[0]) if tint else self.seen(a, c)) if a < .9995 else 1.0
        return f'{n}="{S255(c)}"' + (f' {n}-opacity="{num(a, 3)}"' if a < .9995 else "")

    def gradient(self, g, tint):
        def f(t):                                       # avec l'opacité telle qu'elle s'écrit : c'est elle qui doit tomber juste entre deux repères
            c, a = tuple(g["f"](t)[:3]), g["f"](t)[3]
            q, k = tint(c, a) if tint else (c, a)
            return (*q, float(self.cast(k, q[0]) if tint else self.seen(k, c)) if k < .9995 else 1.0)
        S = tr.stops(f, g["knots"]) if not g.get("hard") else [(min(max(k, 0), 1), f(k)) for k in sorted(g["knots"]) if k > -.001]
        r = g["inner"]
        body = "".join(f'<stop offset="{num(r + t * (1 - r), 4)}" stop-color="{S255(c)}"' + (f' stop-opacity="{num(c[3], 3)}"' if c[3] < .9995 else "") + "/>" for t, c in S)
        k = {"gradientUnits": "userSpaceOnUse", "spreadMethod": g["spread"] if g["spread"] != "pad" else None}
        J = self.warp
        if "axis" in g:
            a, b, c = g["axis"]
            q = max(a * a + b * b, 1e-18)
            x, y = -c * a / q, -c * b / q
            return self.define("linearGradient", body, x1=num(x, 3), y1=num(y, 3), x2=num(x + a / q, 3), y2=num(y + b / q, 3), gradientTransform=J is not None and self.mat(J) or None, **k)
        M = np.array([*g["uv"], (0, 0, 1)], float)
        M = np.linalg.inv(M) if abs(np.linalg.det(M)) > 1e-15 else np.eye(3)
        M = J @ M if J is not None else M
        (a, c, e), (b, d_, f_) = M[0], M[1]
        x, y = g["focal"]
        if abs(a - d_) + abs(b + c) < 1e-3 * abs(a) or abs(a + d_) + abs(b - c) < 1e-3 * abs(a):      # un vrai cercle
            u, v = a * x + c * y + e, b * x + d_ * y + f_
            return self.define("radialGradient", body, cx=num(e, 3), cy=num(f_, 3), r=num(math.hypot(a, b), 3), **({"fx": num(u, 3), "fy": num(v, 3)} if x or y else {}), **k)
        return self.define("radialGradient", body, cx="0", cy="0", r="1", **({"fx": num(x, 4), "fy": num(y, 4)} if x or y else {}), gradientTransform=self.mat(M), **k)

    @staticmethod
    def mat(M):
        return f"matrix({' '.join(num(v, 6) for v in (*M[:2, 0], *M[:2, 1]))} {num(M[0, 2], 3)} {num(M[1, 2], 3)})"

    def color(self, o, slot=0):
        """Couleur du fond d'un calque, effets de couleur compris"""
        P = self.plan(o)
        if "grad" in P:
            if P["tint"]:                               # une couleur unie par-dessus le dégradé
                return tuple(srgb(v) for v in tuple(self.fxv(o, P["tint"][0][0], "fill", "couleur"))[:3]), 1.0
            return P["grad"]
        m = o.material_slots[slot].material if slot < len(o.material_slots) else None
        if m and (o, m.name) in self.tone:
            return self.tone[o, m.name], 1.0
        b = next((n for n in m.node_tree.nodes if n.type == "RGB"), None) if m and m.node_tree and slot else color_source(o)
        return tuple(srgb(v) for v in tuple(b.outputs[0].default_value)[:3]) if b else (.9, .9, .9), 1.0

    def ink(self, o, i, v):
        """Couleur du contour i"""
        if "ink" in self.plan(o):
            return self.plan(o)["ink"]
        c, c2 = tuple(v["couleur"])[:3], tuple(v["couleur2"])[:3]
        if v["grad"] > .5:                              # dégradé droit : la géométrie du trait dit où l'on en est, il reste à retrouver son axe
            X = []
            for p in self.parts(o):
                if "ak_gr" in p.at and not p.halo:
                    k = np.unique(np.concatenate([f for f, m in zip(p.faces, p.mat) if nth(m) == i] or [np.zeros(0, int)]))
                    X.append(np.c_[p.co[k, 0] * PX, -p.co[k, 1] * PX, p.at["ak_gr"][k, 0]])
            X = np.concatenate(X) if X else np.zeros((0, 3))
            Y = X[(X[:, 2] > .002) & (X[:, 2] < .998)]
            Y = Y if len(Y) > 2 else X
            if len(Y) > 2:
                w = np.linalg.lstsq(np.c_[Y[:, :2], np.ones(len(Y))], Y[:, 2], rcond=None)[0]
                return {"f": lambda t: (*(srgb(a + (b - a) * t) for a, b in zip(c, c2)), 1.0), "knots": [], "spread": "pad", "focal": (0, 0), "inner": 0.0, "axis": tuple(w)}
        m = next((m for m in self.tone if m[0] == o and nth(m[1]) == i), None)
        return self.tone[m] if m else tuple(srgb(q) for q in c), 1.0
