"""Dessin 2D lissé (rectangles arrondis, traits, triangles) en un seul envoi à la carte graphique."""
import math
from contextlib import contextmanager
import blf
import gpu
from gpu_extras.batch import batch_for_shader

_shader = None


def _get():
    global _shader
    if _shader is None:
        i = gpu.types.GPUShaderCreateInfo()
        s = gpu.types.GPUStageInterfaceInfo("ak_iface")
        s.smooth("VEC2", "v_loc")
        s.smooth("VEC2", "v_half")
        s.smooth("VEC2", "v_rb")
        s.smooth("VEC4", "v_fill")
        s.smooth("VEC4", "v_edge")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        for n, (t, name) in enumerate((("VEC2", "pos"), ("VEC2", "loc"), ("VEC2", "hsize"), ("VEC2", "rb"), ("VEC4", "fill"), ("VEC4", "edge"))):
            i.vertex_in(n, t, name)
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "fragColor")
        i.vertex_source("void main(){ v_loc=loc; v_half=hsize; v_rb=rb; v_fill=fill; v_edge=edge;"
                        " gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
        # rb.y < 0 : triangle, loc.xy + half.x = distances aux trois côtés
        i.fragment_source("void main(){ float d; vec4 c=v_fill;"
                          " if(v_rb.y<0.0){ d=-min(min(v_loc.x,v_loc.y),v_half.x); }"
                          " else { vec2 q=abs(v_loc)-v_half+v_rb.x; d=min(max(q.x,q.y),0.0)+length(max(q,vec2(0.0)))-v_rb.x;"
                          "  if(v_rb.y>0.0) c=mix(v_fill,v_edge,clamp(d+v_rb.y+0.5,0.0,1.0)); }"
                          " fragColor=vec4(c.rgb,c.a*clamp(0.5-d,0.0,1.0)); }")
        _shader = gpu.shader.create_from_info(i)
    return _shader


class Pen:
    """Accumule des formes dans l'ordre, puis les dessine avec flush()."""

    def __init__(self):
        self.d = {k: [] for k in ("pos", "loc", "hsize", "rb", "fill", "edge")}
        self.i = []

    def _add(self, pts, locs, halves, rb, fill, edge):
        n, d = len(self.d["pos"]), self.d
        d["pos"] += pts
        d["loc"] += locs
        d["hsize"] += halves
        k = len(pts)
        d["rb"] += [rb] * k
        d["fill"] += [fill] * k
        d["edge"] += [edge] * k
        self.i += [(n, n + 1, n + 2)] + ([(n, n + 2, n + 3)] if k == 4 else [])

    def box(self, cx, cy, hx, hy, fill, r=0, edge=None, bw=0, ang=0.0):
        if hx <= 0 or hy <= 0:
            return
        c, s = (math.cos(ang), math.sin(ang)) if ang else (1.0, 0.0)
        ex, ey = (hx + 1, hy + 1) if (r or ang) else (hx, hy)     # sans arrondi : bords nets, au pixel
        loc = [(-ex, -ey), (ex, -ey), (ex, ey), (-ex, ey)]
        big = (hx, hy) if (r or ang) else (hx + 1, hy + 1)
        self._add([(cx + x * c - y * s, cy + x * s + y * c) for x, y in loc], loc, [big] * 4,
                  (min(r, hx, hy), bw), fill, edge or fill)

    def rect(self, x0, y0, x1, y1, fill, r=0, edge=None, bw=0):
        self.box((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, fill, r, edge, bw)

    def dot(self, x, y, r, fill, edge=None, bw=0):
        self.box(x, y, r, r, fill, r, edge, bw)

    def diamond(self, x, y, r, fill, edge=None, bw=0):
        k = r * 0.7071
        self.box(x, y, k, k, fill, 1, edge, bw, math.pi / 4)

    def line(self, pts, color, w=1.0, closed=False):
        pts = list(pts) + ([pts[0]] if closed else [])
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            n = math.hypot(bx - ax, by - ay)
            self.box((ax + bx) / 2, (ay + by) / 2, n / 2 + w / 2, w / 2, color, w / 2, ang=math.atan2(by - ay, bx - ax) or 1e-9)

    def tri(self, a, b, c, fill):
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0:
            b, c = c, b
        g = ((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3)
        out = []
        for p in (a, b, c):                       # agrandi pour laisser la place au bord lissé
            n = math.hypot(p[0] - g[0], p[1] - g[1]) or 1
            out.append((p[0] + (p[0] - g[0]) / n * 3, p[1] + (p[1] - g[1]) / n * 3))

        def dist(p, u, v):
            n = math.hypot(v[0] - u[0], v[1] - u[1]) or 1
            return ((v[0] - u[0]) * (p[1] - u[1]) - (v[1] - u[1]) * (p[0] - u[0])) / n
        self._add(out, [(dist(p, a, b), dist(p, b, c)) for p in out], [(dist(p, c, a), 0.0) for p in out], (0.0, -1.0), fill, fill)

    def flush(self):
        if self.i:
            sh = _get()
            gpu.state.blend_set("ALPHA")
            batch_for_shader(sh, "TRIS", self.d, indices=self.i).draw(sh)
        self.__init__()


@contextmanager
def clip(x0, y0, x1, y1):
    """Ce qui est dessiné dedans ne déborde pas du cadre"""
    old = gpu.state.scissor_get()
    gpu.state.scissor_test_set(True)
    gpu.state.scissor_set(old[0] + int(x0), old[1] + int(y0), max(1, int(x1 - x0)), max(1, int(y1 - y0)))
    try:
        yield
    finally:
        gpu.state.scissor_set(*old)


def text(x, y, s, size, color, right=False, center=False):
    blf.size(0, size)
    if right or center:
        w = blf.dimensions(0, s)[0]
        x -= w if right else w / 2
    blf.color(0, *color)
    blf.position(0, round(x), round(y), 0)
    blf.draw(0, s)


def width(s, size):
    blf.size(0, size)
    return blf.dimensions(0, s)[0]


def fit(s, size, maxw):
    if maxw <= 0:
        return ""
    if width(s, size) <= maxw:
        return s
    while s and width(s + "…", size) > maxw:
        s = s[:-1]
    return s + "…"


# ---- icônes au trait, dans une case de 2 × u ----
def arc(cx, cy, r, a0, a1, n=8, ry=None):
    ry = r if ry is None else ry
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def icon(p, kind, x, y, u, c, w=1.25):
    if kind == "EYE":
        p.line(arc(x, y - u * .75, u * 1.2, 145, 35, 8, u * 1.25), c, w)
        p.line(arc(x, y + u * .75, u * 1.2, 215, 325, 8, u * 1.25), c, w)
        p.dot(x, y, u * .36, c)
    elif kind == "SOLO":
        p.dot(x, y, u * .5, c)
    elif kind == "LOCK":
        p.rect(x - u * .65, y - u * .8, x + u * .65, y + u * .15, c, u * .2)
        p.line([(x - u * .4, y + u * .1)] + arc(x, y + u * .4, u * .4, 180, 0, 6) + [(x + u * .4, y + u * .1)], c, w)
    elif kind == "BLUR":                              # un rond et ses traînées
        p.line(arc(x + u * .3, y, u * .55, 0, 360, 14), c, w)
        for k in (-.45, 0, .45):
            p.line([(x - u, y + u * k), (x - u * (.5 if k else .4), y + u * k)], c, w)
    elif kind == "CUBE":
        k = u * .87
        h = [(x, y + u), (x + k, y + u / 2), (x + k, y - u / 2), (x, y - u), (x - k, y - u / 2), (x - k, y + u / 2)]
        p.line(h, c, w, True)
        for q in (h[1], h[3], h[5]):
            p.line([(x, y), q], c, w)
    elif kind in {"OPEN", "SHUT"}:
        q = [(x - u * .55, y + u * .3), (x, y - u * .3), (x + u * .55, y + u * .3)] if kind == "OPEN" else [(x - u * .3, y + u * .55), (x + u * .3, y), (x - u * .3, y - u * .55)]
        p.line(q, c, w)
    elif kind == "WATCH":
        p.dot(x, y - u * .1, u * .75, (0, 0, 0, 0), c, w)
        p.line([(x, y - u * .1), (x, y + u * .3)], c, w)
        p.line([(x - u * .25, y + u * .95), (x + u * .25, y + u * .95)], c, w)
    elif kind == "PENCIL":
        p.line([(x - u * .8, y - u * .8), (x - u * .6, y - u * .15), (x + u * .4, y + u * .85), (x + u * .85, y + u * .4), (x - u * .15, y - u * .6)], c, w, True)
    elif kind in {"PREV", "NEXT"}:
        s = 1 if kind == "NEXT" else -1
        p.tri((x - s * u * .3, y + u * .5), (x - s * u * .3, y - u * .5), (x + s * u * .45, y), c)
    elif kind == "LINK":
        p.box(x - u * .4, y, u * .55, u * .32, (0, 0, 0, 0), u * .32, c, w)
        p.box(x + u * .4, y, u * .55, u * .32, (0, 0, 0, 0), u * .32, c, w)
    elif kind == "WHIP":                              # spirale du lien parent
        p.line([(x + u * (.18 + .75 * t / 22) * math.cos(t * .57), y + u * (.18 + .75 * t / 22) * math.sin(t * .57)) for t in range(23)], c, w)
    elif kind == "MESH":
        p.rect(x - u * .75, y - u * .75, x + u * .75, y + u * .75, c, u * .25)
    elif kind == "FONT":
        p.line([(x - u * .65, y + u * .7), (x + u * .65, y + u * .7)], c, w * 1.25)
        p.line([(x, y + u * .7), (x, y - u * .8)], c, w * 1.25)
    elif kind == "CURVE":
        q = [(x + u * (1 if k % 2 == 0 else .45) * math.sin(k * math.pi / 5), y + u * (1 if k % 2 == 0 else .45) * math.cos(k * math.pi / 5)) for k in range(10)]
        p.line(q, c, w, True)
    elif kind == "EMPTY":
        p.rect(x - u * .75, y - u * .75, x + u * .75, y + u * .75, (0, 0, 0, 0), 1, c, w)
        p.line([(x - u * .75, y - u * .75), (x + u * .75, y + u * .75)], c, w * .8)
    elif kind == "CAMERA":
        p.rect(x - u, y - u * .55, x + u * .35, y + u * .55, c, u * .2)
        p.tri((x + u * .4, y), (x + u, y + u * .55), (x + u, y - u * .55), c)
    elif kind == "LIGHT":
        p.dot(x, y, u * .4, c)
        for k in range(8):
            a = k * math.pi / 4
            p.line([(x + u * .7 * math.cos(a), y + u * .7 * math.sin(a)), (x + u * math.cos(a), y + u * math.sin(a))], c, w)
    elif kind == "IMAGE":
        p.rect(x - u * .9, y - u * .7, x + u * .9, y + u * .7, (0, 0, 0, 0), u * .2, c, w)
        p.tri((x - u * .6, y - u * .4), (x + u * .5, y - u * .4), (x, y + u * .3), c)
    elif kind == "ADJUST":                            # rond à moitié plein : l'icône du calque d'effets
        p.dot(x, y, u * .8, (0, 0, 0, 0), c, w)
        p.line([(x + u * .28 * k, y - u * (.64 - (.28 * k) ** 2) ** .5) for k in (0, 1, 2)] + [(x + u * .28 * k, y + u * (.64 - (.28 * k) ** 2) ** .5) for k in (2, 1, 0)], c, w * 2)
    elif kind == "ALPHA":                             # cache alpha : une forme pleine sur du vide
        p.rect(x - u, y - u * .8, x + u, y + u * .8, (0, 0, 0, 0), u * .2, c, w)
        p.dot(x, y, u * .45, c)
    elif kind == "LUMA":                              # cache luminance : un soleil
        p.dot(x, y, u * .42, c)
        for k in range(8):
            a = k * math.pi / 4
            p.line([(x + u * .68 * math.cos(a), y + u * .68 * math.sin(a)), (x + u * math.cos(a), y + u * math.sin(a))], c, w)
    elif kind == "INVERT":                            # carré à moitié plein
        p.rect(x - u * .8, y - u * .8, x + u * .8, y + u * .8, (0, 0, 0, 0), u * .2, c, w)
        p.tri((x - u * .8, y - u * .8), (x + u * .8, y - u * .8), (x + u * .8, y + u * .8), c)
    elif kind == "MASK":                              # deux formes qui se croisent
        p.dot(x - u * .4, y, u * .65, (0, 0, 0, 0), c, w)
        p.dot(x + u * .4, y, u * .65, c)
    elif kind == "SOUND":
        p.rect(x - u, y - u * .35, x - u * .45, y + u * .35, c)
        p.tri((x - u * .6, y), (x + u * .1, y + u * .8), (x + u * .1, y - u * .8), c)
        p.line(arc(x + u * .1, y, u * .55, -55, 55, 8), c, w)
        p.line(arc(x + u * .1, y, u * .95, -50, 50, 8), c, w)
    elif kind == "SHY":                               # une tête qui dépasse d'un mur
        p.line([(x - u, y - u * .3), (x + u, y - u * .3)], c, w)
        p.line(arc(x, y - u * .3, u * .6, 0, 180, 8), c, w)
    elif kind == "GUIDE":                             # deux repères qui se croisent
        for d in (-.42, .42):
            p.line([(x + u * d, y - u), (x + u * d, y + u)], c, w)
            p.line([(x - u, y + u * d), (x + u, y + u * d)], c, w)
    elif kind == "CROSS":
        p.line([(x - u * .6, y - u * .6), (x + u * .6, y + u * .6)], c, w)
        p.line([(x - u * .6, y + u * .6), (x + u * .6, y - u * .6)], c, w)
    elif kind == "COMP":                              # une image et ses perforations
        p.rect(x - u * .9, y - u * .7, x + u * .9, y + u * .7, (0, 0, 0, 0), u * .15, c, w)
        for e in (-.45, 0, .45):
            p.rect(x - u * .75, y + u * (e - .12), x - u * .45, y + u * (e + .12), c)
            p.rect(x + u * .45, y + u * (e - .12), x + u * .75, y + u * (e + .12), c)
    elif kind == "FOLDER":
        p.rect(x - u * .9, y - u * .65, x + u * .9, y + u * .45, c, u * .2)
        p.rect(x - u * .9, y, x - u * .1, y + u * .75, c, u * .2)
    else:
        p.diamond(x, y, u * .8, (0, 0, 0, 0), c, w)
