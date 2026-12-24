"""L'écriture d'un projet Rive CLI (fichier .rml), sans rien de Blender : éléments, repères, clés, tracés, peintures. Même repère que shapes2d.py : pixels, Y vers le bas.
Dans Rive, le premier de la liste est dessiné par-dessus les autres ; dans une forme, c'est l'inverse : la dernière peinture couvre les premières."""
import math
from xml.sax.saxutils import quoteattr
import numpy as np
from .export_rive_cles import HOLD, LINE, near, still, together
from .shapes2d import segments, straight

KEYS = {"x": 13, "y": 14, "rotation": 15, "scaleX": 16, "scaleY": 17, "opacity": 18, "vx": 24, "vy": 25, "inRotation": 84, "inDistance": 85, "outRotation": 86, "outDistance": 87, "color": 37, "stop": 38, "position": 39,
        "startX": 42, "startY": 33, "endX": 34, "endY": 35, "thickness": 47, "start": 114, "end": 115, "offset": 116, "length": 692, "dash": 690, "activeComponentId": 296}
NAMES = {"vx": "x", "vy": "y", "color": "colorValue", "stop": "colorValue", "dash": "offset"}      # le vrai mot de Rive, quand la même lettre sert à deux numéros
PLACE = ("x", "y", "rotation", "scaleX", "scaleY")
ZERO = {"x": 0, "y": 0, "rotation": 0, "scaleX": 1, "scaleY": 1, "opacity": 1, "start": 0, "offset": 0, "dash": 0, "startX": 0, "startY": 0, "endX": 0, "endY": 0}
FINE = {"rotation", "scaleX", "scaleY", "opacity", "start", "end", "offset", "position", "inRotation", "outRotation"}
KAPPA = .5522847


def num(v, n=3):
    t = f"{v:.{n}f}".rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t


def argb(c):
    """Couleur d'écran (r, v, b, opacité) → AARRVVBB"""
    q = [min(max(round(v * 255), 0), 255) for v in (c[3] if len(c) > 3 else 1.0, *c[:3])]
    return "".join(f"{v:02X}" for v in q)


class E:
    """Un élément : ses réglages, ses clés, ce qu'il contient ; hooks : découpes et règles d'ordre, qui s'accrochent à lui"""

    def __init__(self, tag, name="", kids=(), **a):
        self.tag, self.name, self.kids, self.a, self.anim, self.hooks, self.now, self.id = tag, name, list(kids), {}, {}, [], None, None
        for k, v in a.items():
            self.set(k, v)

    def set(self, k, v):
        """v : une valeur, ou une suite de clés"""
        if isinstance(v, list):
            s = still(v) if k not in ("color", "stop", "activeComponentId") else v[0][1] if len(v) == 1 else None
            if s is None:
                self.anim[k] = v
                self.a[k] = v[0][1]
                return self
            v = s
        self.anim.pop(k, None)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and k in ZERO and abs(v - ZERO[k]) < 1e-7:
            self.a.pop(k, None)
        else:
            self.a[k] = v
        return self

    def real(self):
        """Celui qui l'a remplacé, quand deux boîtes n'en font plus qu'une"""
        q = self
        while q.now is not None:
            q = q.now
        return q

    def has(self, *K):
        return any(k in self.a for k in K)

    def walk(self):
        yield self
        for q in (*self.hooks, *self.kids):
            yield from q.walk()


def tidy(e):
    """Une boîte qui n'en contient qu'une autre et ne dit pas la même chose : une seule suffit. Les boîtes vides s'en vont"""
    e.kids = [q for k in e.kids for q in [tidy(k) or (k if e.tag == "Solo" else None)] if q is not None]      # un état vide reste un état
    if e.tag != "Node":
        return e
    if not e.kids:
        return None if e.id is None else e
    if len(e.kids) > 1:
        return e
    q = e.kids[0]
    if q.tag not in ("Node", "Shape", "Image", "Solo") or e.has(*PLACE) and q.has(*PLACE) or e.has("opacity") and q.has("opacity") and ("opacity" in e.anim or "opacity" in q.anim) or e.id is not None and q.id is not None:
        return e
    if e.has("opacity") and q.has("opacity"):
        q.set("opacity", e.a.pop("opacity") * q.a["opacity"])
    q.a |= e.a
    q.anim |= e.anim
    q.hooks = e.hooks + q.hooks
    q.name, q.id, e.now = e.name or q.name, q.id or e.id, q
    return q


# ---------------------------------------------------------------- tracés
def points(sub):
    """Un tracé fixe → son élément. Rectangle et ovale restent des rectangles et des ovales, faciles à retoucher dans Rive"""
    z, P = sub
    out = E("PointsPath", "Tracé", isClosed=bool(z))
    for p in P:
        out.kids.append(vertex(p))
    return out


def vertex(p):
    x, y, u, v, s, t = p
    a, b = math.hypot(u - x, v - y), math.hypot(s - x, t - y)
    if max(a, b) < 1e-4:
        return E("StraightVertex", vx=x, vy=y)
    return E("CubicDetachedVertex", vx=x, vy=y, inRotation=math.atan2(v - y, u - x) if a > 1e-4 else 0.0, inDistance=a, outRotation=math.atan2(t - y, s - x) if b > 1e-4 else 0.0, outDistance=b)


def simple(sub):
    """Ce tracé est-il un rectangle droit ou un ovale droit ? → l'élément, sinon None"""
    z, P = sub
    if not z or len(P) != 4:
        return None
    X, Y = [p[0] for p in P], [p[1] for p in P]
    x0, x1, y0, y1 = min(X), max(X), min(Y), max(Y)
    w, h, e = x1 - x0, y1 - y0, 2e-3 * max(x1 - x0, y1 - y0, 1e-3)
    if min(w, h) < 1e-3:
        return None
    where = dict(width=w, height=h, x=(x0 + x1) / 2, y=(y0 + y1) / 2)
    S = segments(sub)
    if all(straight(a, b, 1e-3) and min(abs(a[0] - b[0]), abs(a[1] - b[1])) < e for a, b in S):
        return E("Rectangle", "Rectangle", **where)
    cx, cy = where["x"], where["y"]
    for (a, b) in S:                                    # quatre pointes, sur les axes, et les poignées d'un cercle
        if min(abs(a[0] - cx), abs(a[1] - cy)) > e or min(abs(b[0] - cx), abs(b[1] - cy)) > e:
            return None
        for h_, p, q in ((a[4:], a, b), (b[2:4], b, a)):
            c = (p[0] + (q[0] - cx) * KAPPA, p[1] + (q[1] - cy) * KAPPA)
            if math.dist(h_, c) > 3 * e:
                return None
    return E("Ellipse", "Ellipse", **where)


def moving(z, T, tol=.15):
    """Un tracé animé. T : pour chaque point, six suites de clés (x, y, gauche x, gauche y, droite x, droite y), aux mêmes instants"""
    out = E("PointsPath", "Tracé", isClosed=bool(z))
    for x, y, *H in T:
        v = E("CubicDetachedVertex", vx=x, vy=y)
        flat = True
        for (hx, hy), a, d in ((H[:2], "inRotation", "inDistance"), (H[2:], "outRotation", "outDistance")):
            L = (x, y, hx, hy)
            far = max(math.hypot(p[1] - r[1], q[1] - s[1]) for p, q, r, s in zip(hx, hy, x, y))
            if far < 1e-3:
                v.a |= {a: 0.0, d: 0.0}
                continue
            flat, last = False, [next((math.atan2(q[1] - s[1], p[1] - r[1]) for p, q, r, s in zip(hx, hy, x, y) if math.hypot(p[1] - r[1], q[1] - s[1]) > 1e-3), 0.0)]

            def polar(V, last=last):                    # Rive tourne et étire la poignée, Blender la fait aller tout droit
                dx, dy = V[2] - V[0], V[3] - V[1]
                r = math.hypot(dx, dy)
                if r > 1e-3:
                    last[0] = near(math.atan2(dy, dx), last[0])
                return last[0], r
            R, D = together(L, polar, (tol / far, tol))
            v.set(a, R).set(d, D)
        out.kids.append(E("StraightVertex").set("vx", x).set("vy", y) if flat else v)
    return out


# ---------------------------------------------------------------- peintures
def paint(tag, what, **a):
    """what : (r, v, b, opacité), des clés de couleur, ou un dégradé {stops, line ou ring}"""
    e = E(tag, "Fond" if tag == "Fill" else "Contour", **a)
    if isinstance(what, dict):
        if "line" in what:
            x0, y0, x1, y1 = what["line"]
            g = E("LinearGradient", "Dégradé", startX=x0, startY=y0, endX=x1, endY=y1)
        else:
            x, y, r = what["ring"]
            g = E("RadialGradient", "Dégradé", startX=x, startY=y, endX=x + r, endY=y)
        g.kids = [E("GradientStop", stop=c, position=t) for t, c in what["stops"]]
    else:
        g = E("SolidColor", "Couleur", color=what)
    e.kids.append(g)
    return e


def oval(M):
    """Un cercle d'un pixel vu à travers la matrice M (2 × 3) : son centre, ses deux rayons, son angle"""
    U, S, _V = np.linalg.svd(np.array([[M[0], M[2]], [M[1], M[3]]], float))
    if np.linalg.det(U) < 0:
        U = U @ np.diag((1, -1))
    return M[4], M[5], float(S[0]), float(S[1]), math.atan2(U[1, 0], U[0, 0])


# ---------------------------------------------------------------- le document
class Doc:
    """Un artboard, sa timeline et la machine d'états qui la joue"""

    def __init__(self, name, w, h, fps, speed, length, loop):
        self.name, self.w, self.h, self.fps, self.speed, self.length, self.loop, self.n, self.assets = name, w, h, fps, speed, length, loop, 20, []

    def ident(self, e):
        e = e.real()
        if e.id is None:
            self.n += 1
            e.id = f"0:{self.n}"
        return e.id

    def value(self, k, v):
        if isinstance(v, E):
            return self.ident(v)
        if isinstance(v, tuple):
            return argb(v)
        if isinstance(v, bool):
            return "true" if v else "false"
        return num(v, 6 if k in FINE else 3) if isinstance(v, (int, float)) else str(v)

    def rate(self, root):
        """Rive compte ses clés en images entières : des clés posées entre deux images demandent une timeline plus fine"""
        F = [k[0] for e in root.walk() for K in e.anim.values() for k in K]
        return next((n for n in (1, 2, 4, 5, 10, 20, 50) if all(abs(f * n - round(f * n)) < .01 for f in F)), 100)

    def line(self, e, deep, out):
        a = {NAMES.get(k, k): self.value(k, v) for k, v in e.a.items()}
        if e.name:
            a["name"] = e.name
        if e.id:
            a["id"] = e.id
        t = "  " * deep + f"<{e.tag}" + "".join(f" {k}={quoteattr(v)}" for k, v in a.items())
        if not e.kids and not e.hooks:
            out.append(t + "/>")
            return
        out.append(t + ">")
        for q in (*e.hooks, *e.kids):
            self.line(q, deep + 1, out)
        out.append("  " * deep + f"</{e.tag}>")

    def keys(self, k, K, n, out):
        """Les clés d'une propriété"""
        out.append(f'        <KeyedProperty propertyKey="{KEYS[k]}">')
        kind, seen = {"color": "Color", "stop": "Color", "activeComponentId": "Id"}.get(k, "Double"), {}
        for q in K:                                     # deux clés au même instant : la dernière gagne
            seen[round(q[0] * n)] = q
        for f, (_f, v, way, c) in sorted(seen.items()):
            t = f'          <KeyFrame{kind} value="{self.value(k, v)}" frame="{f}"' + (f' interpolationType="{way}"' if way != HOLD else "")
            if c is None or way in (HOLD, LINE):
                out.append(t + "/>")
                continue
            tag = "CubicEaseInterpolator" if way == "cubic" else "CubicValueInterpolator"
            m = 4 if way == "cubic" or k in FINE else 3
            out.append(t + f'><{tag} x1="{num(c[0], 4)}" y1="{num(c[1], m + 1)}" x2="{num(c[2], 4)}" y2="{num(c[3], m + 1)}"/></KeyFrame{kind}>')
        out.append("        </KeyedProperty>")

    def text(self, root, back):
        """Le fichier entier. root : une boîte dont le contenu va dans l'artboard ; back : la couleur du fond, ou None"""
        A = [e for e in root.walk() if e.anim]
        for e in root.walk():                           # tous les numéros d'abord : une clé peut viser plus loin
            for v in (*e.a.values(), *(k[1] for K in e.anim.values() for k in K)):
                if isinstance(v, E):
                    self.ident(v)
        for e in A:
            self.ident(e)
        n, L = self.rate(root), []
        for e in root.kids:
            self.line(e, 2, L)
        q = quoteattr(self.name)
        out = ['<Rive version="1" kind="fragment">', f'  <Artboard defaultStateMachineId="0:7" styleId="0:5" clip="true" width="{num(self.w)}" height="{num(self.h)}" name={q} id="0:2">', '    <LayoutComponentStyle name="Artboard Style" id="0:5"/>']
        if back:
            out.append(f'    <Fill name="Background"><SolidColor colorValue="{argb(back)}" name="Color"/></Fill>')
        out += L
        out.append(f'    <LinearAnimation fps="{self.fps * n}" duration="{self.length * n}"' + (f' speed="{num(self.speed, 6)}"' if abs(self.speed - 1) > 1e-6 else "") + (' loopValue="loop"' if self.loop else "") + ' name="Timeline 1" id="0:6">')
        for e in A:
            out.append(f'      <KeyedObject objectId="{e.id}">')
            for k, K in e.anim.items():
                self.keys(k, K, n, out)
            out.append("      </KeyedObject>")
        out += ["    </LinearAnimation>", '    <StateMachine name="State Machine 1" id="0:7">', '      <StateMachineLayer name="Layer 1" id="0:8">', '        <AnyState x="200" y="-120"/>', '        <ExitState x="400" y="-120"/>',
                '        <EntryState>', '          <StateTransition stateToId="0:12"/>', "        </EntryState>", '        <AnimationState x="200" animationId="0:6" id="0:12"/>', "      </StateMachineLayer>", "    </StateMachine>", "  </Artboard>"]
        out += [f'  <ImageAsset file={quoteattr(f)} name={quoteattr(t)} id="{self.ident(e)}"/>' for e, f, t in self.assets]
        self.count = sum(len(K) for e in A for K in e.anim.values())
        return "\n".join([*out, "</Rive>", ""])
