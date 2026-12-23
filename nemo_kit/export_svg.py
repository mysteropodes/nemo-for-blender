"""Export SVG : l'image courante en dessin vectoriel, pour Illustrator, Figma ou une page web. Un groupe par calque, un groupe par dossier, dans l'ordre de la pile.
Trois chemins, du plus propre au plus sûr : la source elle-même (courbes, contour, dégradé), la forme telle que les effets l'ont changée, ou une image PNG du calque
quand un SVG simple ne sait pas dire l'effet. Ce qui passe en image ou ne passe pas est dit à la fin, jamais perdu en silence."""
import base64
import html
import math
import os
import re
import shutil
import tempfile
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, StringProperty
from mathutils import Matrix
from . import bench, comp, comp_layer, connect, folders, fx, index, machine, mattes, paint, palette, pixels, precomp, svg2d, svg_trace as tr, sysfonts, tl_vue
from .blending import image_node
from .comp import PX
from .fusion import special
from .fusion_modes import NAMES
from .layers import color_source
from .net import Net
from .shapes2d import bounds, to_linear, to_srgb
from .svg_read import pieces, plane, read_ramp
from .units import T

FLAT = {"fill", "invert", "tint", "hue", "bright", "levels", "curves", "expo", "postcol", "seuil", "tri", "bw", "vib", "swap"}      # changent une couleur unie en une autre
SHAPE = {"boole", "corner", "offset", "pucker", "zigzag", "turb", "wave", "twirl", "bulge", "pin", "rope", "repeat", "effector", "echo", "texte", "chemin", "mask", "warp", "bend", "polar"}
STILL = fx.CONTROL | {"follow", "poster", "turn"}       # déjà comptés dans la place du calque, ou dans l'image courante
BLEND = {k: k.lower().replace("_", "-") for k in "MULTIPLY SCREEN OVERLAY DARKEN LIGHTEN COLOR_DODGE COLOR_BURN HARD_LIGHT SOFT_LIGHT DIFFERENCE EXCLUSION HUE SATURATION COLOR LUMINOSITY".split()}
HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n'
num, S255 = tr.num, lambda c: "#" + "".join(f"{round(min(max(v, 0), 1) * 255):02x}" for v in c[:3])


def nth(name):
    """Le rang de l'effet qui a fait cette matière : « AK Contour 2 v16 » → 2. Son mot dépend de la langue où le fichier est né, pas son rang"""
    m = re.match(r"AK .+ (\d+) v\d", name or "")
    return int(m[1]) if m else 0


def lin(v):
    """Valeurs d'écran → lumière"""
    v = np.asarray(v, float)
    return np.where(v <= .04045, v / 12.92, ((np.maximum(v, 0) + .055) / 1.055) ** 2.4)


def disp(v):
    v = np.asarray(v, float)
    return np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)


def luma(c):
    """Clarté d'une couleur sRVB, comme la jugent les caches (mattes.luma)"""
    r, g, b = to_linear(c[:3])
    return min(1.0, max(0.0, .2126 * r + .7152 * g + .0722 * b) ** (1 / 2.2))


def span(L):
    """Le plus petit cadre qui les contient tous"""
    L = [b for b in L if b]
    return (min(b[0] for b in L), min(b[1] for b in L), max(b[2] for b in L), max(b[3] for b in L)) if L else None


def group(inner, **k):
    a = "".join(f' {n.replace("_", "-")}="{v}"' for n, v in k.items() if v not in (None, ""))
    return f"<g{a}>{inner}</g>" if a else inner


# ---------------------------------------------------------------- le document
class Svg:
    """L'image courante d'une compo en SVG. only : ces calques seulement (None : tous)"""

    def __init__(self, context, only=None, fit=False, back=True, text=False, link="", scale=1, exact=False):
        self.c, self.s, self.only, self.fit, self.back, self.text, self.link, self.scale, self.exact = context, context.scene, only, fit, back, text, link, scale, exact
        r = self.s.render
        self.W, self.H = r.resolution_x, r.resolution_y
        self.defs, self.ids, self.lost, self.drawn, self.boxes, self.asked = [], {}, {}, {}, [], []
        self.bg, self.iso, self.warp, self.under = np.array([palette.srgb(v) for v in comp.get_background(self.s)[:3]]), 0, None, None
        self.undo, self.tmp, self.stage, self.tone, self.cache = [], None, None, {}, {}

    # ------------------------------------------------------------ petites choses
    def miss(self, o, what):
        self.lost.setdefault(what, []).append(o.name)

    def pic(self, o, why):
        self.drawn.setdefault(why, []).append(o.name)

    def seen(self, a, c=None):
        """L'opacité à écrire. Blender mélange de la lumière, Illustrator, Figma et les navigateurs des valeurs d'écran : à opacité égale, leur fondu serait plus appuyé.
        On la revoit pour que la couleur c, posée sur le fond de la compo, donne la même image"""
        a = np.asarray(a, float)
        if self.exact:
            return a
        b, a_ = self.bg, a[..., None]
        c = np.broadcast_to((0.0,) * 3 if c is None and b.mean() > .5 else (1.0,) * 3 if c is None else c, a.shape + (3,))
        e = b - c
        e = np.where(np.abs(e).max(-1, keepdims=True) < .15, np.where(c.mean(-1, keepdims=True) < .5, 1, 0) - c, e)
        w = c + e - disp(lin(c) * a_ + lin(c + e) * (1 - a_))
        return np.clip((w * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-6), 0, 1)

    def name(self, text, default="calque"):
        """Un identifiant valide et unique"""
        s = re.sub(r"[^\w.\-]+", "_", str(text), flags=re.UNICODE).strip("_.-") or default
        s = s if s[0].isalpha() else "_" + s
        n = self.ids[s] = self.ids.get(s, 0) + 1
        return s if n == 1 else self.name(f"{s}_{n}") if f"{s}_{n}" in self.ids else self._own(f"{s}_{n}")

    def _own(self, s):
        self.ids[s] = 1
        return s

    def label(self, text):
        """id, et le vrai nom à côté quand l'id a dû le changer : Illustrator écrit la même chose, et l'import du kit le relit"""
        i = self.name(text)
        return {"id": i} | ({"data_name": html.escape(text)} if i != text else {})

    def define(self, kind, body, base="", **k):
        i = self.name(base or {"clipPath": "decoupe", "mask": "cache"}.get(kind, "degrade"))
        self.defs.append(f'<{kind} id="{i}"' + "".join(f' {n}="{v}"' for n, v in k.items() if v not in (None, "")) + f">{body}</{kind}>")
        return f"url(#{i})"

    def set(self, x, k, v):
        """Change un réglage le temps de l'export"""
        was = getattr(x, k)
        if was != v:
            self.undo.append((x, k, was))
            setattr(x, k, v)

    # ------------------------------------------------------------ préparer, remettre
    def __enter__(self):
        try:
            return self.ready()
        except BaseException:                           # la sortie n'est pas appelée quand l'entrée échoue : la compo est remise ici
            self.__exit__()
            raise

    def ready(self):
        s = self.s
        self.nodes = index.arranged(s)
        self.up = folders.parents(folders.tree(s))
        say, f, out, seen = tl_vue.judge(s), s.frame_current, precomp.outside(s, s.frame_current), []
        from .folder_time import case, clock
        at = clock(s, f)
        self.show = {o for o in folders.flat(self.nodes) if self._shown(o, say, out, case(at(o)))}
        L = [o for o in self.show if self.only is None or o in self.only]
        todo, src = list(L), set()
        while todo:                                     # ceux qui servent de cache se lisent même l'œil fermé
            for q in mattes.live(todo.pop()):
                for x in mattes.sources(q):
                    if x not in src:
                        src.add(x)
                        todo.append(x)
        for x in src - set(L):
            self.set(x, "hide_viewport", False)
        for o in {*L, *src}:
            for m in o.modifiers:
                if m.name == mattes.MOD:
                    self.set(m, "show_viewport", False)
        self.c.view_layer.update()
        self.dg = self.c.evaluated_depsgraph_get()
        cam = s.camera or comp.comp_camera(s)
        if cam:
            eye = cam.evaluated_get(self.dg)
            self.eye = eye.calc_matrix_camera(self.dg, x=self.W, y=self.H) @ eye.matrix_world.normalized().inverted()
        else:
            self.eye = Matrix.Diagonal((2 * PX / self.W, 2 * PX / self.H, -.001, 1))
        self.sample([o for o in {*L, *src} if self.plan(o)["how"] != "IMAGE"])
        return self

    def _shown(self, o, say, out, f):
        on, (a, b) = say(o)
        return on and a <= f <= b and o not in out

    def __exit__(self, *_e):
        for x, k, v in reversed(self.undo):
            try:
                setattr(x, k, v)
            except ReferenceError:
                pass
        if self.stage:
            self.strike(self.stage)
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)
        self.c.view_layer.update()

    # ------------------------------------------------------------ où est le calque
    def val(self, o, k, d=0.0):
        """Un réglage du calque à l'image courante. Blender y recopie ses clés et ses expressions, et une valeur posée par un script s'y voit tout de suite"""
        return o.get(k, d)

    def fxv(self, o, i, kind, k):
        return self.val(o, fx.prop(i, k), next(q[3] for q in fx.FX[kind][3] if q[0] == k))

    def grid(self, o):
        """3 × 3 : pixels du calque → document. Le reste de la division dit s'il y a une perspective"""
        M = self.eye @ o.evaluated_get(self.dg).matrix_world
        A = np.array([[M[i][0], M[i][1], M[i][3]] for i in (0, 1, 3)])
        A = np.array([[self.W / 2, 0, self.W / 2], [0, -self.H / 2, self.H / 2], [0, 0, 1]]) @ A @ np.diag([1 / PX, -1 / PX, 1])
        return A / A[2, 2] if A[2, 2] > 1e-9 else None

    def straight(self, A):
        return abs(A[2, :2]).max() * 2000 < 1e-3

    def see(self, o, co):
        """Points 3D du calque → document"""
        M = np.array(self.eye @ o.evaluated_get(self.dg).matrix_world)
        q = np.c_[co, np.ones(len(co))] @ M.T
        w = np.maximum(q[:, 3], 1e-6)
        return np.c_[(q[:, 0] / w + 1) * self.W / 2, (1 - q[:, 1] / w) * self.H / 2]

    def lay(self, A, f, mid=(0, 0)):
        """Dessine dans le repère du calque (f(tracés → d, décimales)) si une matrice suffit, sinon points déjà projetés. → f(warp, décimales) dans son groupe"""
        if self.straight(A):
            a, b, c, d, e, g = A[0, 0], A[1, 0], A[0, 1], A[1, 1], A[0, 2], A[1, 2]
            k = max(math.hypot(a, b), math.hypot(c, d), 1e-6)
            n = min(5, 2 + max(0, math.ceil(math.log10(k) - .3)))
            if max(abs(a - 1), abs(b), abs(c), abs(d - 1)) < 1e-6:
                t = f"translate({num(e, 3)} {num(g, 3)})" if abs(e) + abs(g) > 5e-4 else ""
            else:
                t = self.mat(A)
            return group(f(lambda S: tr.d(S, n), None), transform=t)

        def warp(P):
            q = np.c_[P, np.ones(len(P))] @ A.T
            return q[:, :2] / np.maximum(q[:, 2:], 1e-6)
        p, u, v = warp(np.array([mid, (mid[0] + 1, mid[1]), (mid[0], mid[1] + 1)], float))
        J = np.array([[*(q[i] - p[i] for q in (u, v)), 0] for i in (0, 1)] + [[0, 0, 1]])        # un dégradé ne sait pas fuir : le biais au milieu du calque
        J[:2, 2] = p - J[:2, :2] @ np.array(mid, float)
        self.warp = J
        try:
            return f(lambda S: tr.d(tr.moved(tr.finer(S), warp), 2), warp)
        finally:
            self.warp = None

    def parts(self, o):
        if o not in self.cache:
            self.cache[o] = pieces(o, self.dg)
        return self.cache[o]

    def box(self, o, halo=None):
        """Cadre de ce que dessine le calque, dans le document"""
        P = [self.see(o, p.co) for p in self.parts(o) if halo is None or p.halo == halo]
        P = np.concatenate(P) if P else None
        return (*P.min(0), *P.max(0)) if P is not None and len(P) else None

    # ------------------------------------------------------------ par quel chemin passe un calque
    def plan(self, o):
        """{how: SOURCE | SHAPE | DRAW | PICTURE | IMAGE, why, line: contours, …}"""
        k = ("plan", o)
        if k not in self.cache:
            self.cache[k] = self._plan(o)
        return self.cache[k]

    def _plan(self, o):
        E = [(i, k, h) for i, k, on, h in fx.full(o) if on and k not in STILL]
        K = {k for _i, k, _h in E}
        P = {"E": E, "K": K, "halo": [(i, k) for i, k, _h in E if k in ("shadow", "glow")], "alpha": 1.0, "line": [], "tint": [(i, k, h) for i, k, h in E if k in FLAT]}
        image = lambda why: {**P, "how": "IMAGE", "why": why}
        said = lambda L: image(" et ".join(sorted({fx.FX[k][0] for k in L})))
        rest = K - {"shadow", "glow"}
        if precomp.LOW in o:
            return image("effets d'un dossier")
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
        bad = rest - FLAT - SHAPE - {"stroke", "trim", "ramp"}
        for i, k, _h in E:
            if k == "mask":
                if self.fxv(o, i, k, "doux") > .01:
                    bad |= {k}
                P["alpha"] *= self.fxv(o, i, k, "opacite") / 100
        if "mask" in K and P["halo"]:
            bad |= {"mask"}
        if bad:
            return said(bad)
        for i, k, h in E:
            if k == "ramp" and (h is not None or P["tint"]):
                return said({"ramp"})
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
        if any(m.type not in {"NODES", "HOOK"} for m in o.modifiers) or any(m.type == "NODES" and not m.name.startswith("AK ") for m in o.modifiers):
            P["warp"] = True                            # un os, une grille, un groupe de nœuds à lui
        hard = SHAPE & K or "warp" in P or o.type == "MESH" and self._square(o) is None
        for i, k, _h in E:
            if k == "stroke":
                v = {q[0]: self.val(o, fx.prop(i, q[0]), q[3]) for q in fx.FX["stroke"][3]}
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
        if o.type != "MESH" or len(me.vertices) != 4 or not me.uv_layers.active or any(m.name != mattes.MOD for m in o.modifiers):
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
        g["f"] = lambda x: (*(palette.srgb((u + (v - u) * x) * (1 - keep) + z * keep) for u, v, z in zip(a, b, base)), 1.0)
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
            for s, q in zip(o.data.splines, connect.shown(o)):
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
                for a, b in tr.segments((z, P)):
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
        a = float(self.seen(a, self.under if tint else c)) if a < .9995 else 1.0
        return f'{n}="{S255(c)}"' + (f' {n}-opacity="{num(a, 3)}"' if a < .9995 else "")

    def gradient(self, g, tint):
        def f(t):                                       # avec l'opacité telle qu'elle s'écrit : c'est elle qui doit tomber juste entre deux repères
            c, a = tuple(g["f"](t)[:3]), g["f"](t)[3]
            q, k = tint(c, a) if tint else (c, a)
            return (*q, float(self.seen(k, self.under if tint else c)) if k < .9995 else 1.0)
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
                return tuple(palette.srgb(v) for v in tuple(self.fxv(o, P["tint"][0][0], "fill", "couleur"))[:3]), 1.0
            return P["grad"]
        m = o.material_slots[slot].material if slot < len(o.material_slots) else None
        if m and (o, m.name) in self.tone:
            return self.tone[o, m.name], 1.0
        b = next((n for n in m.node_tree.nodes if n.type == "RGB"), None) if m and m.node_tree and slot else color_source(o)
        return tuple(palette.srgb(v) for v in tuple(b.outputs[0].default_value)[:3]) if b else (.9, .9, .9), 1.0

    def ink(self, o, i, v):
        """Couleur du contour i"""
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
                return {"f": lambda t: (*(palette.srgb(a + (b - a) * t) for a, b in zip(c, c2)), 1.0), "knots": [], "spread": "pad", "focal": (0, 0), "inner": 0.0, "axis": tuple(w)}
        m = next((m for m in self.tone if m[0] == o and nth(m[1]) == i), None)
        return self.tone[m] if m else tuple(palette.srgb(q) for q in c), 1.0

    # ------------------------------------------------------------ dessiner
    def body(self, o, tint=None, halo=True, fade=1.0):
        """Ce que montre le calque, dans le repère du document, sans son opacité → morceaux de SVG. fade : l'opacité, quand une ombre ou une lueur se voit au travers"""
        P, A = self.plan(o), self.grid(o)
        if A is None:                                   # derrière la caméra
            return ""
        out = ""
        if halo and P["how"] != "IMAGE":
            for i, k in sorted(P["halo"], key=lambda q: q[1] != "shadow"):
                self.pic(o, fx.FX[k][0].lower())
                out += group(self.shoot(o, (i, k), tint), opacity=num(self.seen(fade), 3) if fade < .9995 else None)
        if fade < .9995:
            return out + group(self.body(o, tint, False), opacity=num(self.seen(fade, self.main(o)), 3))
        if P["how"] == "IMAGE":
            if tint is None:
                self.pic(o, P["why"])
            return out + self.shoot(o, None, tint)
        if P["how"] == "PICTURE":
            return out + self.picture(o, P["node"], A, tint)
        if P["how"] == "DRAW":
            return out + self.drawing(o, A, tint)
        if P["how"] == "SHAPE":
            return out + self.evaluated(o, P, A, tint)
        if self.text and o.type == "FONT" and tint is None and self.straight(A) and not P["K"] - FLAT - {"shadow", "glow"} and "grad" not in P:
            t = self.words(o, A)
            if t:
                return out + t
        return out + self.plain(o, P, A, tint)

    def filled(self, o):
        """La source a-t-elle un fond ? C'est la géométrie qui le dit : un tracé ouvert n'en a pas toujours"""
        own = {s.material.name for s in o.material_slots if s.material}
        return any(m in own for p in self.parts(o) if not p.halo for m in p.mat)

    def plain(self, o, P, A, tint):
        """La source telle quelle : mêmes points, mêmes poignées"""
        S, cut, full = self.source(o), next((i for i, k, _h in P["E"] if k == "trim"), None), self.filled(o)
        if cut is not None:
            v = lambda k: self.fxv(o, cut, "trim", k)
            args = v("debut") / 100, v("fin") / 100, v("decal") / 360, v("suite") > .5
            S = [(m, tr.trim(q, *args)) for m, q in S]
        L = [(i, v) for i, v in P["line"] if v["largeur"] > .001 and v["fin"] - v["debut"] > .001]
        every = [s for _m, q in S for s in q]
        if not every:
            return ""
        one = len(L) == 1 and len(S) == 1 and L[0][1]["debut"] < .001 and L[0][1]["fin"] > 99.999      # fond et contour dans le même tracé : plus simple à retoucher

        def draw(d, _warp):
            out, line = "", [self.stroke(o, i, v, tint) for i, v in L]
            for m, q in S if full else ():
                out += f'<path d="{d(q)}" {self.paint(self.color(o, m), tint)} fill-rule="evenodd"' + (f" {line[0]}" if one else "") + "/>"
            if not (one and full):
                for (i, v), a in zip(L, line):
                    q = every if v["debut"] < .001 and v["fin"] > 99.999 else tr.trim(every, v["debut"] / 100, v["fin"] / 100)
                    out += f'<path d="{d(q)}" fill="none" {a}/>'
            return out
        b = bounds(every)
        if not self.straight(A) and "grad" in P:
            self.miss(o, "dégradé vu en perspective (approché)")
        return self.lay(A, draw, ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2))

    def stroke(self, o, i, v, tint):
        """Les attributs d'un contour simple"""
        a = self.paint(self.ink(o, i, v), tint, "stroke") + f' stroke-width="{num(v["largeur"], 3)}"'
        cap, join = round(v["bout"]), round(v["joint"])
        a += ' stroke-linecap="%s"' % ("round", "butt", "square")[cap] if cap != 1 else ""
        a += ' stroke-linejoin="%s"' % ("round", "miter", "bevel")[join] if join != 1 else ""
        if v["tiret"] > .01:
            g = v["vide"] if v["vide"] > .01 else v["tiret"]
            a += f' stroke-dasharray="{num(max(v["tiret"], .2), 3)} {num(g, 3)}"' + (f' stroke-dashoffset="{num(v["tdecal"], 3)}"' if abs(v["tdecal"]) > .001 else "")
        return a

    def evaluated(self, o, P, A, tint):
        """La forme telle que les effets l'ont faite, avec des courbes retrouvées dans ses contours"""
        own, L = {s.material.name: n for n, s in enumerate(o.material_slots) if s.material}, dict(P["line"])
        todo = []
        for n, p in enumerate(self.parts(o)):
            if p.halo:
                continue
            fade, zones = 1.0 - p.tags.get("ak_echo", 0.0), []
            for i, k, _h in P["E"]:
                if k == "effector":
                    w = next((v for q, v in p.tags.items() if q.startswith("ak_") and q.endswith(str(i)) and q not in ("ak_echo", "ak_halo")), 0.0)
                    fade *= 1 - w * (1 - self.fxv(o, i, k, "opacite") / 100)
                    zones.append((w * self.fxv(o, i, k, "dose") / 100, tuple(self.fxv(o, i, k, "couleur"))[:3]))
            sets = {}
            for f, m in zip(p.faces, p.mat):
                if m is None:
                    continue
                k = m,
                if "ak_lettre" in p.at and m in own:                   # lettre par lettre : chacune a sa couleur et son opacité
                    v = f[0]
                    k = m, round(float(p.at["ak_lettre"][v, 0]), 3), tuple(np.round(p.at["ak_lcoul"][v], 3).tolist()) if "ak_lcoul" in p.at else (0, 0, 0, 0)
                sets.setdefault(k, []).append(f)
            for k, F in sets.items():
                z = float(np.mean([p.co[f[0], 2] for f in F[:50]]))
                todo.append((round(z, 4), k[0] not in own, p, k, F, fade, zones))
        todo.sort(key=lambda q: q[:2])
        deep = any(np.ptp(p.co[:, 2]) > .05 for *_z, p, _k, _F, _a, _b in todo)

        def draw(_d, warp):
            out = ""
            for _z, _o, p, k, F, fade, zones in todo:
                Q = self.see(o, p.co) if warp or deep else np.c_[p.co[:, 0] * PX, -p.co[:, 1] * PX]
                R = tr.loops(Q, F)
                if not R:
                    continue
                if k[0] in own:
                    c = self.color(o, own[k[0]])
                elif nth(k[0]) in L:
                    c = self.ink(o, nth(k[0]), L[nth(k[0])])
                else:
                    continue
                if not isinstance(c, dict):
                    c, a = c
                    if len(k) > 1 and k[2][3] > 0:      # la couleur d'une lettre, déjà multipliée par sa part
                        c = to_srgb(tuple(u * (1 - k[2][3]) + v for u, v in zip(to_linear(c), k[2])))
                    for w, z in zones:
                        c = to_srgb(tuple(u + (v - u) * w for u, v in zip(to_linear(c), z)))
                    c, fade = (c, a * fade * (k[1] if len(k) > 1 else 1.0)), 1.0 if a * fade > .0005 else 0.0
                q = f'<path d="{tr.d([tr.fit(r) for r in R])}" {self.paint(c, tint)}/>'
                out += group(q, opacity=num(self.seen(fade), 3) if fade < .9995 else None) if fade > .0005 else ""
            return out
        if deep:                                        # une forme qui a du relief se projette point par point
            return draw(None, True)
        return self.lay(A, draw)

    def drawing(self, o, A, tint):
        """Un dessin de l'Animation 2D : aplats, et traits dont l'épaisseur suit le stylet"""
        own, m = tuple(palette.srgb(v) for v in tuple(next(n for n in o.active_material.node_tree.nodes if n.type == "RGB").outputs[0].default_value)[:3]), Matrix()
        mods = [q for q in o.modifiers if q.name in (paint.MOD, mattes.MOD)]
        data = o.data
        if len(mods) < len(o.modifiers):                # des os ou une déformation : on lit les traits juste avant l'encre
            for q in mods:
                self.set(q, "show_viewport", False)
            self.c.view_layer.update()
            data = o.evaluated_get(self.c.evaluated_depsgraph_get()).data
        rows = []
        for lay in data.layers:
            f = max((q for q in lay.frames if q.frame_number <= self.s.frame_current), key=lambda q: q.frame_number, default=None)
            if f is None or lay.hide:
                continue
            holes = {}
            A_ = f.drawing.attributes
            for i, s in enumerate(f.drawing.strokes):
                P = np.array([p.position for p in s.points], float).reshape(-1, 3)
                Q = np.c_[P[:, 0] * PX, -P[:, 1] * PX]
                fill = s.material_index == 1 or s.fill_id != 0
                if fill:
                    c, a = tuple(s.fill_color), s.fill_opacity
                    look = own if c[3] <= 0 else to_srgb(tuple(u + (v - u) * c[3] for u, v in zip(to_linear(own), c[:3]))), a
                    if "pot_couleur2" in A_ and "pot_debut" in A_ and A_["pot_debut"].data[i].vector[2] > .5:
                        look = self.bucket(A_, i, *look)
                    if s.fill_id and s.fill_id in holes:
                        holes[s.fill_id].append(tr.fit(Q))
                    else:
                        S = [tr.fit(Q)]
                        if s.fill_id:
                            holes[s.fill_id] = S
                        rows.append((S, look, "evenodd", 1.0))
                        if len(rows) > 1 and not isinstance(look, dict) and look[1] < .9995:
                            self.miss(o, "aplats transparents (ils laissent voir le reste du dessin)")
                if s.material_index == 0 and not s.hide_stroke:
                    R = np.array([p.radius for p in s.points]) * PX
                    V = np.array([(*p.vertex_color, p.opacity) for p in s.points])
                    c = V[:, :4].mean(0)
                    look = to_srgb(tuple(u + (v - u) * c[3] for u, v in zip(to_linear(own), c[:3]))) if c[3] > 0 else own
                    if np.ptp(V[:, 4]) > .05 or np.ptp(V[:, :3], 0).max() > .05:
                        self.miss(o, "traits dont l'opacité ou la couleur change en route (moyenne à la place)")
                    if np.ptp(R) < .02 * max(R.max(), .1) and len(Q) > 1:      # même épaisseur partout : un vrai trait
                        rows.append(([tr.fit(Q, s.cyclic)], (look, float(V[:, 4].mean())), "line", float(R.mean() * 2)))
                    else:
                        rows.append((tr.brush(Q, R, s.cyclic), (look, float(V[:, 4].mean())), "nonzero", 1.0))

        def draw(d, _warp):
            out = ""
            for S, look, rule, w in rows:
                if rule == "line":
                    out += f'<path d="{d(S)}" fill="none" {self.paint(look, tint, "stroke")} stroke-width="{num(w, 3)}" stroke-linecap="round" stroke-linejoin="round"/>'
                else:
                    out += f'<path d="{d(S)}" {self.paint(look, tint)}' + (' fill-rule="evenodd"' if rule == "evenodd" and len(S) > 1 else "") + "/>"
            return out
        return self.lay(A, draw) if rows else ""

    def bucket(self, A, i, c, a):
        """Dégradé du pot de peinture (paint.gradient) : les couleurs se mélangent déjà comme on les voit"""
        e, p, q = tuple(A["pot_couleur2"].data[i].color), A["pot_debut"].data[i].vector, A["pot_fin"].data[i].vector
        x, y, w, h = p[0], p[1], q[0] - p[0], q[1] - p[1]
        ln = max(w * w + h * h, 1e-9)
        z = [[v ** (1 / 2.2) for v in to_linear(q)] for q in (c, to_srgb(e[:3]))]
        g = {"f": lambda t: (*to_srgb(tuple(max(u + (v - u) * t, 0) ** 2.2 for u, v in zip(*z))), a * (1 + (e[3] - 1) * t)), "knots": [], "spread": "pad", "focal": (0, 0), "inner": 0.0}
        if p[2] > 1.5:
            r = math.sqrt(ln)
            return {**g, "uv": [plane(lambda q: (q[0] - x) / r), plane(lambda q: (q[1] - y) / r)]}
        return {**g, "axis": plane(lambda q: ((q[0] - x) * w + (q[1] - y) * h) / ln)}

    def words(self, o, A):
        """Le texte en vrai texte : il se modifie, mais ne sera juste que si la police est installée là où on l'ouvre"""
        from . import explode
        cu, path = o.data, bpy.path.abspath(o.data.font.filepath) if o.data.font else ""
        try:
            fam, style, ratio, *_ = sysfonts.sfnt(path) or ("",) * 4
        except (OSError, KeyError, ValueError, TypeError, IndexError):
            fam = ""
        if not fam:
            self.miss(o, "texte modifiable (police inconnue, tracés à la place)")
            return ""
        size, low = cu.size * PX / ratio, style.lower()
        a = f'font-family="{html.escape(fam)}" font-size="{num(size, 3)}" {self.paint(self.color(o), None)}'
        a += ' font-weight="bold"' if "bold" in low else ""
        a += ' font-style="italic"' if "italic" in low or "oblique" in low else ""
        L = [(t, at) for t, _f, at, _s in explode.cut(self.c, o, "LINE")]
        t = "".join(f'<tspan x="{num(p[0] * PX)}" y="{num(-p[1] * PX)}">{html.escape(t)}</tspan>' for t, p in L)
        return self.lay(A, lambda _d, _w: f'<text xml:space="preserve" {a}>{t}</text>')

    # ------------------------------------------------------------ images
    def picture(self, o, node, A, tint):
        """Une image du disque, à sa place"""
        img, b = node.image, self._local(o)
        path = bpy.path.abspath(img.filepath_from_user()) if img.source == "FILE" else ""
        data = bytes(img.packed_file.data) if img.packed_file else open(path, "rb").read() if path and os.path.isfile(path) else b""
        kind = pixels.kind(data)
        if tint or not self.straight(A) or kind not in (".png", ".jpg"):
            if not data and img.source == "FILE" and not img.has_data:
                self.miss(o, "image introuvable")
                return ""
            return self.shoot(o, None, tint)
        ref = "data:image/%s;base64,%s" % ("png" if kind == ".png" else "jpeg", base64.b64encode(data).decode())
        if self.link and path and not img.packed_file:
            try:
                ref = html.escape(os.path.relpath(path, os.path.dirname(self.link)).replace(os.sep, "/"))
            except ValueError:                          # sur un autre disque, sous Windows
                pass
        w, h = (b[2] - b[0]) * PX, (b[3] - b[1]) * PX
        return self.lay(A, lambda _d, _w: f'<image x="{num(b[0] * PX)}" y="{num(-b[3] * PX)}" width="{num(w)}" height="{num(h)}" preserveAspectRatio="none" xlink:href="{ref}"/>')

    def scene(self, name="Nemo Kit – tranche SVG"):
        """Une scène de passage, vide, avec les réglages de rendu de la compo"""
        s = bpy.data.scenes.new(name)
        r, k = s.render, self.s.render
        r.engine = k.engine
        r.resolution_x, r.resolution_y, r.resolution_percentage, r.pixel_aspect_x, r.pixel_aspect_y = k.resolution_x, k.resolution_y, 100, k.pixel_aspect_x, k.pixel_aspect_y
        r.fps, r.fps_base, r.film_transparent, r.dither_intensity = k.fps, k.fps_base, True, 0
        r.use_compositing = r.use_sequencer = r.use_file_extension = r.use_stamp = False
        s.view_settings.view_transform = self.s.view_settings.view_transform
        s.view_settings.look, s.view_settings.exposure, s.view_settings.gamma = self.s.view_settings.look, self.s.view_settings.exposure, self.s.view_settings.gamma
        s.eevee.taa_render_samples = max(16, min(64, self.s.eevee.taa_render_samples))
        im = r.image_settings
        im.media_type, im.file_format, im.color_mode, im.color_depth = "IMAGE", "PNG", "RGBA", "16"
        s.frame_start, s.frame_end = self.s.frame_start, self.s.frame_end
        s.frame_set(self.s.frame_current)
        return s

    def strike(self, s):
        for o in list(s.collection.objects):
            s.collection.objects.unlink(o)
        bpy.data.scenes.remove(s)

    def expose(self, s):
        """Rend cette scène → pixels de 0 à 1, première ligne en haut"""
        self.tmp = self.tmp or tempfile.mkdtemp(prefix="nemokit_svg_")
        p = os.path.join(self.tmp, "calque.png")
        s.render.filepath = p
        for l in s.view_layers:
            l.update()
        bpy.ops.render.render(write_still=True, scene=s.name)
        return pixels.read_png(p)

    def shoot(self, o, only=None, tint=None):
        """Le calque (ou seulement son ombre, ou sa lueur) rendu à part, en PNG. Sans son opacité : elle va sur le groupe"""
        b = self.box(o, True if only else None)
        if b is None:
            return ""
        x0, y0 = max(0, math.floor(b[0]) - 3), max(0, math.floor(b[1]) - 3)
        x1, y1 = min(self.W, math.ceil(b[2]) + 3), min(self.H, math.ceil(b[3]) + 3)
        if x1 <= x0 or y1 <= y0:
            return ""
        glow = bool(only) and only[1] == "glow"
        if self.stage is None:
            self.stage = self.scene()
            self.stage.camera = self.s.camera or comp.comp_camera(self.s)
        s, h, g = self.stage, o.copy(), None
        made = [h]
        s.collection.objects.link(h)
        h.hide_render = h.hide_viewport = False
        for m in [m for m in h.modifiers if m.name == mattes.MOD]:
            h.modifiers.remove(m)
        if only:
            for i, k in self.plan(o)["halo"]:
                m = next((m for m in h.modifiers if re.fullmatch(rf"AK .+ {i}", m.name)), None)
                if m and i != only[0]:
                    m.show_render = False
            g = bpy.data.node_groups.new("Nemo Kit – halo", "GeometryNodeTree")
            for way in ("INPUT", "OUTPUT"):
                g.interface.new_socket("Géométrie", in_out=way, socket_type="NodeSocketGeometry")
            net = Net(g)
            sep = net("GeometryNodeSeparateComponents", {0: net("NodeGroupInput").outputs[0]})
            mark = net("GeometryNodeInputNamedAttribute", {"Name": "ak_halo"}, data_type="BOOLEAN").outputs["Attribute"]
            net("NodeGroupOutput", {0: net("GeometryNodeSeparateGeometry", {0: sep.outputs["Instances"], 1: mark}, domain="INSTANCE").outputs[0]})
            h.modifiers.new("halo", "NODES").node_group = g
        r, z = s.render, self.scale
        r.resolution_percentage = 100 * z
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0 / self.W, x1 / self.W, 1 - y1 / self.H, 1 - y0 / self.H
        r.film_transparent = not glow                   # une lueur s'ajoute à la lumière : on la prend sur du noir
        try:
            a = self.expose(s)
        finally:
            for q in made:
                bpy.data.objects.remove(q)
            if g:
                bpy.data.node_groups.remove(g)
        own, c, b = max(self.own(o) * (1 - self.val(o, "ak_trans", 0.0)), .002), a[..., :3], self.bg
        if glow:                                        # l'écran d'un SVG et la lumière ajoutée de Blender tombent d'accord sur le fond de la compo
            b = b if self.iso else np.where(b > .9, 0, b)
            g = np.minimum(1, disp(lin(b) + lin(c) / own))
            if self.iso:                                # dans un groupe fermé, rien à éclairer dessous : un simple calque
                k = np.minimum(1, a[..., :3].max(2))
                a = np.dstack((np.clip((g - b * (1 - k[..., None])) / np.maximum(k, 1e-3)[..., None], 0, 1), k))
            else:
                c = 1 - (1 - g) / (1 - b)
                k = c.max(2)
                a = np.dstack((c / np.maximum(k, 1e-4)[..., None], k))
        else:
            k = np.minimum(1, a[..., 3] / own)
            a = np.dstack((c, k if tint else self.seen(k, c)))
        if tint:
            lum = (lin(c) @ np.array([.2126, .7152, .0722])) ** (1 / 2.2)
            k, by = tint((1.0, 1.0, 1.0), 1.0)[0], tint((0.0, 0.0, 0.0), 1.0)[1] < .5      # by : ce cache lit la clarté
            a = np.dstack((np.full(a.shape[:2] + (3,), k[0]), self.seen(a[..., 3] * (lum if by else 1), self.under)))
        a[a[..., 3] < .002] = 0
        rows, cols = np.flatnonzero(a[..., 3].any(1)), np.flatnonzero(a[..., 3].any(0))
        if not len(rows):
            return ""
        i0, i1, j0, j1 = rows[0] // z * z, rows[-1] + 1, cols[0] // z * z, cols[-1] + 1
        p = os.path.join(self.tmp, "image.png")
        pixels.png(p, np.round(np.clip(a[i0:i1, j0:j1], 0, 1) * 255).astype(np.uint8))
        with open(p, "rb") as f:
            ref = base64.b64encode(f.read()).decode()
        t = f'<image x="{num(x0 + j0 / z)}" y="{num(y0 + i0 / z)}" width="{num((j1 - j0) / z)}" height="{num((i1 - i0) / z)}" preserveAspectRatio="none" xlink:href="data:image/png;base64,{ref}"/>'
        return group(t, style="mix-blend-mode:screen") if glow and not tint and not self.iso else t

    def sample(self, L):
        """Les effets de couleur sur une couleur unie donnent une autre couleur unie : on la lit dans un seul petit rendu, un carré par calque"""
        jobs = []
        for o in L:
            P = self.plan(o)
            if not P["tint"] or "grad" in P or o.type not in {"MESH", "CURVE", "FONT"}:
                continue
            M = [q.material for q in o.material_slots if q.material]
            jobs += [(o, m) for m in M] + [(o, m) for i, _v in P["line"] for m in {m for p in self.parts(o) for m in p.mat if nth(m) == i} for m in [bpy.data.materials.get(m)] if m]
        if not jobs:
            return
        s, made = self.scene("Nemo Kit – tranche couleurs"), []
        n = math.ceil(math.sqrt(len(jobs)))
        s.render.resolution_x = s.render.resolution_y = n * 8
        cam = bpy.data.objects.new("vue", bpy.data.cameras.new("vue"))
        cam.data.type, cam.data.ortho_scale, cam.location.z = "ORTHO", n, 5
        s.collection.objects.link(cam)
        s.camera = cam
        try:
            for k, (o, m) in enumerate(jobs):
                me = bpy.data.meshes.new("carré")
                me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
                me.materials.append(m)
                h = bpy.data.objects.new("carré", me)
                for q in o.keys():
                    if q.startswith(("fx", "ak_opacite", "ak_trans")):
                        h[q] = o[q]
                h["ak_opacite"], h["ak_trans"] = 100.0, 0.0
                h.location = (k % n - (n - 1) / 2, (n - 1) / 2 - k // n, 0)
                s.collection.objects.link(h)
                made.append(h)
            a = self.expose(s)
            for k, (o, m) in enumerate(jobs):
                c = a[k // n * 8 + 4, k % n * 8 + 4]
                if c[3] > .5:
                    self.tone[o, m.name] = tuple(float(v) for v in c[:3])
                else:
                    self.miss(o, "effets de couleur")
        finally:
            for h in made:
                me = h.data
                bpy.data.objects.remove(h)
                bpy.data.meshes.remove(me)
            c = cam.data
            bpy.data.objects.remove(cam)
            bpy.data.cameras.remove(c)
            bpy.data.scenes.remove(s)

    # ------------------------------------------------------------ caches
    def own(self, o):
        """Opacité propre du calque, masque compris"""
        return max(0.0, min(1.0, self.val(o, "ak_opacite", 100.0) / 100))

    def veil(self, k, deep=0):
        """Les caches d'un calque ou d'un dossier → l'attribut à poser sur son groupe"""
        run = None
        L = [q for q in k.ak_mattes if mattes.target(q)]
        if not L or deep > 4:
            return {}
        for n, q in enumerate(L):
            if len(L) == 1:
                c = self.blade(q)
                if c is not None:
                    return {"clip_path": self.define("clipPath", c)}
            ink = (0.0,) * 3 if q.invert else (1.0,) * 3
            tint = lambda c, a, ink=ink, lum=q.mode == "LUMA": (ink, a * (luma(c) if lum else 1.0))
            t = ""
            for x in reversed(self.stack(mattes.sources(q))):
                a = self.own(x) * self.plan(x)["alpha"] * (1 - self.val(x, "ak_trans", 0.0) if q.coll else 1)
                on = (not q.coll or x.ak_visible) and (not x.ak_duree or x.ak_entree <= self.s.frame_current <= x.ak_sortie)
                if on and a > .0005:
                    t += group(self.body(x, tint, False), **self.veil(x, deep + 1), opacity=num(self.seen(a, self.under), 3) if a < .9995 else None)
            full = f'<rect x="{-self.W}" y="{-self.H}" width="{3 * self.W}" height="{3 * self.H}" fill="#fff"/>'
            t = full + t if q.invert else t
            area = dict(maskUnits="userSpaceOnUse", x=-self.W, y=-self.H, width=3 * self.W, height=3 * self.H)
            if run:
                t = group(full, mask=run) + t if q.op == "ADD" and not q.invert else group(t, mask=run) if q.op != "ADD" else group(full, mask=run) + group(full, mask=self.define("mask", t, **area))
            run = self.define("mask", t, **area)
        return {"mask": run}

    def stack(self, L):
        rank = {o: n for n, o in enumerate(folders.flat(self.nodes))}
        return sorted(L, key=lambda o: rank.get(o, 1e9))

    def blade(self, q):
        """Un cache net et plein se dit par une découpe, plus simple qu'un masque. None s'il en faut un"""
        X = [x for x in mattes.sources(q) if not q.coll or x.ak_visible]
        if q.invert or q.mode != "ALPHA":
            return None
        out = []
        for x in X:
            P, A = self.plan(x), self.grid(x)
            if A is None or P["how"] not in ("SOURCE", "SHAPE") or self.own(x) * P["alpha"] < .9995 or mattes.live(x) or "grad" in P and min(P["grad"]["f"](t / 8)[3] for t in range(9)) < .999 or x.ak_duree and not x.ak_entree <= self.s.frame_current <= x.ak_sortie:
                return None
            if P["how"] == "SOURCE" and not P["K"] - FLAT - {"shadow", "glow", "ramp"}:
                S = [s for _m, q_ in self.source(x) for s in q_]
                t = self.lay(A, lambda d, _w: f'<path d="{d(S)}" clip-rule="evenodd"/>')
            else:
                F = [(p, [f for f, m in zip(p.faces, p.mat) if m]) for p in self.parts(x) if not p.halo]
                t = "".join(f'<path d="{tr.d([tr.fit(r) for r in tr.loops(self.see(x, p.co), f)])}"/>' for p, f in F if f)
            out.append(re.sub(r"<g transform=(\"[^\"]*\")><path ", r"<path transform=\1 ", t).replace("</g>", ""))       # pas de groupe dans une découpe
        return "".join(out)

    # ------------------------------------------------------------ la pile
    def leaves(self, nodes):
        return [o for o in folders.flat(nodes) if self.wanted(o)]

    def wanted(self, o):
        return o in self.show and (self.only is None or o in self.only) and (bool(o.get("ak_calque")) or o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}) and not precomp.inner(o) and o.type not in {"CAMERA", "LIGHT", "EMPTY", "ARMATURE", "LATTICE"}

    def apart(self, L):
        """Ces calques se touchent-ils ? L'opacité d'un dossier s'applique calque par calque : sur le groupe entier, l'image ne serait la même que s'ils ne se recouvrent pas"""
        if len(L) > 60 or any(special(o) or self.own(o) < .9995 for o in L):
            return False
        B = [self.box(o) for o in L]
        B = [b for b in B if b]
        return all(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1] for i, a in enumerate(B) for b in B[i + 1:])

    def blend(self, x):
        m = special(x)
        if m in (None, "NORMAL"):
            return None
        if m in BLEND:
            return f"mix-blend-mode:{BLEND[m]}"
        if m in ("ADD", "LINEAR_DODGE"):                # n'existe pas en SVG : Écran est le plus proche
            self.miss(x, "mode de fusion Addition, remplacé par Écran")
            return "mix-blend-mode:screen"
        self.miss(x, f"mode de fusion {NAMES.get(m, m)}")
        return None

    def far(self, n):
        o = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
        return (self.eye @ o.evaluated_get(self.dg).matrix_world).translation.z if o else 0.0

    def line(self, o):
        """Un calque et les dossiers qui le contiennent"""
        while o is not None:
            yield o
            o = self.up.get(o)

    def walk(self, nodes, veil=1.0):
        """Une liste de la timeline → SVG, du bas vers le haut"""
        out, L = "", list(nodes)
        three = [i for i, n in enumerate(L) if n[0] == "OBJ" and n[1].get("ak_3d")]
        if len(three) > 1 and self.s.camera and self.s.camera.data.type == "PERSP":       # entre eux, les calques 3D se rangent par distance
            for i, n in zip(three, sorted((L[i] for i in three), key=self.far)):
                L[i] = n
        for n in reversed(L):
            out += self.folder(n[1], n[2], veil) if n[0] == "COLL" else self.layer(n[1], veil) if self.wanted(n[1]) else ""
        return out

    def main(self, o):
        """La couleur qui compte le plus dans un calque, pour juger ses opacités"""
        if self.plan(o)["how"] in ("IMAGE", "PICTURE", "DRAW"):
            return None
        c = self.color(o)
        return tuple(c["f"](.5)[:3]) if isinstance(c, dict) else c[0]

    def layer(self, o, veil):
        P = self.plan(o)
        a, style, masked = self.own(o) * veil * P["alpha"], self.blend(o), any(mattes.target(q) for q in o.ak_mattes)
        if a < .0005:
            return ""
        shut = a < .9995 or bool(style) or masked
        self.iso += shut
        through = a < .9995 and bool(P["halo"]) and P["how"] != "IMAGE"
        t = self.body(o, fade=a if through else 1.0)
        self.iso -= shut
        if not t:
            return ""
        self.boxes.append(self.box(o))
        self.step()
        look = dict(opacity=num(self.seen(a, self.main(o)), 3) if a < .9995 and not through else None, style=style)
        if masked:
            self.under = self.main(o)
            look |= self.veil(o)
            self.under = None
        return group(t, **self.label(comp_layer.title(o)), **look) + "\n"

    def folder(self, c, nodes, veil):
        L = self.leaves(nodes)
        if not L:
            return ""
        k, a = precomp.ctl(c), 1.0
        mode = self.blend(c)
        if k:
            a = max(0.0, min(1.0, self.val(k, "ak_opacite", 100.0) / 100))
        own, masked = veil * a < .9995 and bool(mode or self.apart(L)), bool(k) and any(mattes.target(q) for q in k.ak_mattes)
        shut = own or masked or bool(mode)
        self.iso += shut
        t = self.walk(nodes, 1.0 if own else veil * a)
        self.iso -= shut
        low = k.get(precomp.BACK) if k else None
        if low is not None and self.only is None and any(on for _i, _k, on in fx.stack(k)):
            t = self.shoot(low) + t
            self.pic(k, "effets d'un dossier")
            self.boxes.append(self.box(low))
        if not t:
            return ""
        size, f = (list(k.get(comp_layer.CROP, ())), k.get(comp_layer.FRAME)) if k else ((), None)
        if size and f:                                  # une compo posée, plus petite que l'image : rognée à son cadre, comme au rendu
            x, y = size[0] / 2, size[1] / 2
            P = self.see(f, [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)])
            t = group(t, clip_path=self.define("clipPath", '<path d="M' + "L".join(f"{num(u, 2)} {num(v, 2)}" for u, v in P) + 'Z"/>')) + "\n"
        return group("\n" + t, **self.label(comp_layer.title(c)), **(self.veil(k) if masked else {}), opacity=num(self.seen(veil * a, self.main(L[0]) if len(L) == 1 else None), 3) if own else None, style=mode) + "\n"

    def step(self):
        self.done = getattr(self, "done", 0) + 1
        if self.total > 20:
            self.c.window_manager.progress_update(self.done / self.total * 100)

    def build(self):
        s = self.s
        L = self.leaves(self.nodes)
        self.total = len(L)
        for o in folders.flat(self.nodes):
            if o.get("ak_adjust") and o in self.show and self.only is None and any(on for _i, _k, on in fx.stack(o)):
                self.miss(o, "calque d'effets")
        if s.render.use_motion_blur and L:
            self.lost.setdefault("flou de mouvement", [])
        mixed = any(special(x) for o in L for x in self.line(o))
        self.iso = int(mixed)
        self.c.window_manager.progress_begin(0, 100)
        try:
            t = self.walk(self.nodes)
        finally:
            self.c.window_manager.progress_end()
        b = span(self.boxes) if self.fit else None
        if b:
            lo, hi = [math.floor(v + .01) for v in b[:2]], [math.ceil(v - .01) for v in b[2:]]
        x, y, w, h = (*lo, max(hi[0] - lo[0], 1), max(hi[1] - lo[1], 1)) if b else (0, 0, self.W, self.H)
        if mixed:                                       # comme dans la compo, les modes de fusion voient les calques du dessous, pas la couleur du fond
            t = f'<g style="isolation:isolate">\n{t}</g>\n'
        if self.back:
            t = f'<rect id="{self.name("Arrière-plan")}" x="{x}" y="{y}" width="{w}" height="{h}" fill="#{palette.hexa(comp.get_background(s))}"/>\n' + t
        d = "<defs>\n" + "\n".join(self.defs) + "\n</defs>\n" if self.defs else ""
        link = ' xmlns:xlink="http://www.w3.org/1999/xlink"' if "xlink:" in t or "xlink:" in d else ""
        self.count = len(L)
        return f'{HEAD}<svg xmlns="http://www.w3.org/2000/svg"{link} version="1.1" width="{w}" height="{h}" viewBox="{x} {y} {w} {h}">\n{d}{t}</svg>\n'


# ---------------------------------------------------------------- commandes
def chosen(context):
    """Les calques choisis ; un dossier choisi compte pour tout ce qu'il contient"""
    out = set()
    for o in bench.picked(context, True):
        c = precomp.folder(o) if precomp.is_ctl(o) else None
        out |= set(c.all_objects) if c else {o}
    return out


def put(context, t):
    """Au presse-papiers, marqué comme venant d'ici : « Coller » dans le kit continue de rendre nos propres calques"""
    context.window_manager.clipboard = t
    svg2d.copied(context)


def told(*D):
    """Une phrase claire sur ce qui n'est pas du vecteur"""
    out = []
    for head, d in zip(("En images : ", "Non repris : "), D):
        q = " ; ".join(f"{k} ({', '.join(sorted(set(v))[:3])}{'…' if len(set(v)) > 3 else ''})" if v else k for k, v in d.items())
        out += [head + q] if q else []
    return ". ".join(out)


class AK_OT_svg(bench.Op, bpy.types.Operator):
    "Exporter l'image courante en dessin vectoriel : un groupe par calque, avec courbes, contours et dégradés"
    bl_idname = "nemo_kit.svg"
    bl_label = "Exporter en SVG"
    bl_options = {"REGISTER"}
    to: EnumProperty(items=[("FILE", "Fichier", ""), ("CLIP", "Presse-papiers", "")], options={"HIDDEN", "SKIP_SAVE"})
    what: EnumProperty(name="Calques", items=[("ALL", "Tous", "Tout ce que montre l'image courante"), ("PICKED", "Choisis", "Seulement les calques choisis")])
    frame: EnumProperty(name="Cadre", items=[("COMP", "Composition", "La taille de la composition"), ("FIT", "Ajusté au dessin", "Au plus près de ce qui est dessiné")])
    back: BoolProperty(name="Fond de la composition", description="Un rectangle de la couleur du fond, derrière tout")
    text: BoolProperty(name="Texte modifiable", description="Garde les textes simples en vrai texte. La police doit être installée là où l'on ouvre le fichier ; sinon, laisser les textes en tracés")
    link: BoolProperty(name="Lier les images", description="Le fichier renvoie aux images du disque au lieu de les contenir")
    exact: BoolProperty(name="Garder les valeurs d'opacité", description="Blender mélange de la lumière, Illustrator et Figma des couleurs d'écran : par défaut, les opacités sont revues pour que l'image reste la même. Ici, 50 % reste 50 %, et les transparences paraissent plus appuyées")
    fine: BoolProperty(name="Images deux fois plus fines", description="Pour les ombres, les flous et tout ce qui passe en image")
    suite: BoolProperty(name="Suite d'images", description="Un fichier par image de la zone de travail")
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.svg", options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})

    @classmethod
    def description(cls, _c, p):
        return "Copier les calques choisis en SVG, à coller dans Illustrator ou dans Figma" if p.to == "CLIP" else cls.__doc__

    def invoke(self, context, _event):
        if self.to == "CLIP":
            return self.execute(context)
        self.filepath = os.path.join(os.path.dirname(bpy.data.filepath) or machine.desktop(), bpy.path.clean_name(context.scene.name) + ".svg")
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def draw(self, _context):
        l = self.layout
        l.use_property_split, l.use_property_decorate = True, False
        l.prop(self, "what")
        l.prop(self, "frame")
        c = l.column()
        c.use_property_split = False                    # la colonne est étroite : la case d'abord, pour lire tout le nom
        for k in ("back", "text", "link", "exact", "fine", "suite"):
            c.prop(self, k)

    def execute(self, context):
        s, clip = context.scene, self.to == "CLIP"
        only = chosen(context) if clip or self.what == "PICKED" else None
        if only is not None and not only:
            return self.no("Sélectionner d'abord un calque")
        path = "" if clip else os.path.splitext(bpy.path.abspath(self.filepath))[0] if self.filepath.lower().endswith(".svg") else bpy.path.abspath(self.filepath)
        now, many = s.frame_current, self.suite and not clip
        a, b = (T().work_span(s) if s.use_preview_range else (s.frame_start, s.frame_end)) if many else (now, now)
        drawn, lost, size, n = {}, {}, 0, 0
        try:
            for f in range(int(a), int(b) + 1):
                if many:
                    s.frame_set(f)
                file = "" if clip else f"{path}_{f:04d}.svg" if many else path + ".svg"
                with Svg(context, only, clip or self.frame == "FIT", self.back and not clip, self.text and not clip, file if self.link else "", 2 if self.fine else 1, self.exact) as e:
                    t = e.build()
                if not e.count and not many:            # dans une suite, une image vide reste une image : pas de trou
                    return self.no("Rien à exporter : aucun calque visible à cette image")
                for D, d in ((drawn, e.drawn), (lost, e.lost)):
                    for k, v in d.items():
                        D.setdefault(k, []).extend(v)
                if clip:
                    put(context, t)
                else:
                    with open(file, "w", encoding="utf-8", newline="\n") as q:
                        q.write(t)
                size, n = size + len(t.encode()), n + 1
        except OSError as x:
            return self.no(f"Impossible d'écrire le fichier : {x.strerror}")
        finally:
            if many:
                s.frame_set(now)
        if clip:
            head = f"{e.count} calque{'s' * (e.count > 1)} copié{'s' * (e.count > 1)} en SVG"
        else:
            head = (f"{n} fichiers SVG" if many else os.path.basename(path) + ".svg") + f" · {size / 1000:.3g} Ko"
        more = told(drawn, lost)
        s["ak_web_dit"] = head + (". " + more if more else "")
        self.report({"WARNING"} if lost else {"INFO"}, s["ak_web_dit"])
        bench.redraw()
        return {"FINISHED"}


class AK_MT_export(bpy.types.Menu):
    bl_label = "Exporter"

    def draw(self, _context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"
        l.operator_enum("nemo_kit.export", "kind")
        l.separator()
        l.operator("nemo_kit.svg", text="SVG, image courante…").to = "FILE"


FIND = [("Exporter en SVG…", "Illustrator, Figma, Inkscape, vectoriel, vector, tracés, suite d'images", "nemo_kit.svg", {"to": "FILE"}, 0), ("Copier en SVG", "Copy as SVG, Illustrator, Figma, presse-papiers, clipboard, vectoriel", "nemo_kit.svg", {"to": "CLIP"}, 0)]
classes = (AK_OT_svg, AK_MT_export)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
