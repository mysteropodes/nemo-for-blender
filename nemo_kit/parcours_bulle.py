"""Parcours guidés : le dessin d'une leçon. L'ombre autour de l'élément, son cadre, et la bulle : sa place, son texte, ses boutons"""
import re
import time
import traceback
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import gfx
from .lignes_texte import morceaux
from .parcours_etat import MARK
from .style import ACCENT, ACCENT_HI, DIM, FAINT, PANEL, PANEL3, TEXT, rgb

WIDTH, GAP, PAD, ROUND = 292, 14, 14, 6
SHADE = .42                                             # ce qui reste de lumière autour de l'élément
GREEN = "7FC8B4"
_shader = None


def pole(w):
    """La tête de lecture de la timeline : Blender la dessine après nous, donc par-dessus la bulle"""
    for a in w.screen.areas:
        if a.type == "DOPESHEET_EDITOR":
            r = next(r for r in a.regions if r.type == "WINDOW")
            x = r.view2d.view_to_region(w.scene.frame_current, 0, clip=False)[0]
            if 0 <= x <= r.width:
                return r.x + x, r.y, r.y + r.height
    return None


def crossed(P, x0, y0, x1, y1):
    return x0 - 6 < P[0] < x1 + 6 and y0 < P[2] and y1 > P[1]


def spot(w, rects, W, H, u, P=None):
    """La meilleure place : près de l'élément, sans le couvrir, de préférence dans une seule zone"""
    e, g = 8 * u, GAP * u
    top = max((a.y + a.height for a in w.screen.areas), default=w.height)
    low = min((a.y for a in w.screen.areas), default=0)
    every = [(r.x, r.y, r.x + r.width, r.y + r.height) for a in w.screen.areas for r in a.regions if r.width > 8 and r.height > 8]
    zones = [z for z in every if z[2] - z[0] > 60 and z[3] - z[1] > 60]
    held = lambda x, y: (max(e, min(x, w.width - W - e)), max(low + e, min(y, top - H - e)))
    view = max(((r.x, r.y, r.x + r.width, r.y + r.height) for a in w.screen.areas if a.type == "VIEW_3D" for r in a.regions if r.type == "WINDOW"), key=lambda z: (z[2] - z[0]) * (z[3] - z[1]), default=(0, 0, w.width, w.height))
    if not rects:
        return held((view[0] + view[2] - W) / 2, (view[1] + view[3] - H) / 2)
    x0, y0, x1, y1 = (f(r[i] for r in rects) for i, f in enumerate((min, min, max, max)))
    C = []
    for r in [*rects, (x0, y0, x1, y1)]:
        mx, my = (r[0] + r[2] - W) / 2, (r[1] + r[3] - H) / 2
        for y in (my, r[3] - H, r[1]):
            C += [(r[2] + g, y), (r[0] - g - W, y)]
        for x in (mx, r[0], r[2] - W):
            C += [(x, r[3] + g), (x, r[1] - g - H)]
    for z in zones:                                     # au plus près, à l'intérieur de chaque zone
        if z[2] - z[0] >= W + 2 * e and z[3] - z[1] >= H + 2 * e:
            for x, y in list(C[:12]):
                C.append((max(z[0] + e, min(x, z[2] - W - e)), max(z[1] + e, min(y, z[3] - H - e))))
            C += [(x, y) for x in (z[0] + e, z[2] - W - e) for y in (z[1] + e, z[3] - H - e)]
    best = None
    for x, y in C:
        x, y = held(x, y)
        cover = sum(max(0, min(x + W, r[2] + g * .7) - max(x, r[0] - g * .7)) * max(0, min(y + H, r[3] + g * .7) - max(y, r[1] - g * .7)) for r in rects)
        seams = sum(1 for z in every if x < z[2] and x + W > z[0] and y < z[3] and y + H > z[1])
        dx, dy = max(rects[0][0] - x - W, x - rects[0][2], 0), max(rects[0][1] - y - H, y - rects[0][3], 0)
        note = cover * 1000 + (500 * u if P and crossed(P, x, y, x + W, y + H) else 0) + (dx * dx + dy * dy) ** .5 + 260 * u * max(0, seams - 1) + .1 * abs(x + W / 2 - (x0 + x1) / 2) + .1 * abs(y + H / 2 - (y0 + y1) / 2)
        if best is None or note < best[0]:
            best = note, x, y
    return best[1], best[2]


# ---------------------------------------------------------------- texte de la bulle : mots et touches
def wrap(text, size, width):
    """[[(mot, est-ce une touche ?, place, largeur)]] : ‹P› s'écrit comme une touche"""
    lines, x, space = [[]], 0, gfx.width(" ", size)
    for para in text.split("\n"):
        if lines[-1]:
            lines.append([])
            x = 0
        for glued, gap in morceaux(para):
            bits = [(b.strip("‹›"), b[0] == "‹") for b in re.findall(r"‹[^›]*›|[^‹]+", glued)]
            wide = [gfx.width(b, size * (.92 if key else 1)) + (size * .8 if key else 0) for b, key in bits]
            if lines[-1] and x + sum(wide) > width:
                lines.append([])
                x = 0
            for (b, key), n in zip(bits, wide):
                lines[-1].append((b, key, x, n))
                x += n
            x += space * gap
    return lines


def write(p, late, lines, x, y, size, step, color):
    """Les capsules des touches dans p, les mots dans late, écrits après elles"""
    for L in lines:
        for word, key, dx, n in L:
            if key:
                p.rect(x + dx, y - size * .36, x + dx + n, y + size * .98, tint(PANEL3), size * .25, tint(FAINT, .8), 1)
                late.append((x + dx + n / 2, y, word, size * .92, rgb(TEXT), True))
            else:
                late.append((x + dx, y, word, size, color, False))
        y -= step
    return y


# ---------------------------------------------------------------- dessin
_raw = [False]                                          # dessine-t-on dans la compo ? Blender y attend des couleurs linéaires


def lin(v):
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def tint(h, a=1.0):
    c = rgb(h, a)
    return (*(lin(v) for v in c[:3]), a) if _raw[0] else c


def shader():
    """Assombrit toute la zone sauf jusqu'à trois rectangles arrondis"""
    global _shader
    if _shader is None:
        i, s = gpu.types.GPUShaderCreateInfo(), gpu.types.GPUStageInterfaceInfo("ak_parcours_iface")
        s.smooth("VEC2", "at")
        i.push_constant("MAT4", "ModelViewProjectionMatrix")
        for n in ("r0", "r1", "r2"):
            i.push_constant("VEC4", n)
        i.push_constant("VEC4", "opt")                  # décalage de la zone, arrondi, lumière qui reste ; négative dans la compo, dessinée sur un calque vide au-dessus de l'image
        i.vertex_in(0, "VEC2", "pos")
        i.vertex_out(s)
        i.fragment_out(0, "VEC4", "fragColor")
        i.vertex_source("void main(){ at=pos+opt.xy; gl_Position=ModelViewProjectionMatrix*vec4(pos,0.0,1.0); }")
        i.fragment_source("float far(vec4 r){ vec2 h=(r.zw-r.xy)*0.5; vec2 q=abs(at-(r.xy+r.zw)*0.5)-h+opt.z; return min(max(q.x,q.y),0.0)+length(max(q,vec2(0.0)))-opt.z; }"
                          " void main(){ float d=min(far(r0),min(far(r1),far(r2))); float k=mix(1.0,abs(opt.w),clamp(d+0.5,0.0,1.0));"
                          " fragColor=opt.w<0.0 ? vec4(0.0,0.0,0.0,1.0-k) : vec4(vec3(k),1.0); }")
        _shader = gpu.shader.create_from_info(i)
    return _shader


def paint(r):
    """L'ombre, les cadres et la bulle de la leçon r, dans la zone que Blender dessine"""
    if r is None or r.phase != "STEP":
        return
    c = bpy.context
    try:
        w, reg = c.window, c.region
        if w is None or MARK not in w.scene or reg.width < 2 or reg.height < 2:
            return
        r.look_at(time.time())
        _raw[0] = c.area.type == "VIEW_3D" and reg.type == "WINDOW"
        here = w.as_pointer() == r.on
        u, ox, oy = c.preferences.system.ui_scale, reg.x, reg.y
        R = r.now() if here else []
        light = .72 if r.ended or not r.rects else SHADE
        grow = 4 * u
        F = [(a - grow, b - grow, x + grow, y + grow) for a, b, x, y in R[:3]]
        sh, none = shader(), (-9e4, -9e4, -8e4, -8e4)
        gpu.state.blend_set("ALPHA" if _raw[0] else "MULTIPLY")
        gpu.state.depth_test_set("NONE")
        sh.bind()
        for n in range(3):
            sh.uniform_float(f"r{n}", F[n] if n < len(F) else none)
        sh.uniform_float("opt", (ox, oy, ROUND * u, -light if _raw[0] else light))
        batch_for_shader(sh, "TRI_FAN", {"pos": ((0, 0), (reg.width, 0), (reg.width, reg.height), (0, reg.height))}).draw(sh)
        p = gfx.Pen()
        ink = tint(GREEN if r.done_at else ACCENT_HI)
        for a, b, x, y in F:
            p.rect(a - ox - 1, b - oy - 1, x - ox + 1, y - oy + 1, (0, 0, 0, 0), (ROUND + 1) * u, ink, 2 * u)
        p.flush()
        if here and r.bubble:
            _bubble(r, ox, oy, u)
        gpu.state.blend_set("NONE")
    except Exception:                                   # un dessin raté ne doit pas en gêner d'autres
        traceback.print_exc()


def _bubble(r, ox, oy, u):
    x0, y0, x1, y1 = r.bubble_now()
    x0, y0, x1, y1 = round(x0 - ox), round(y0 - oy), round(x1 - ox), round(y1 - oy)
    p, late, pad = gfx.Pen(), [], PAD * u
    for k in range(5):                                  # une ombre douce
        p.rect(x0 - k * 2 * u, y0 - (k * 2 + 3) * u, x1 + k * 2 * u, y1 + (k * 2 - 3) * u, (0, 0, 0, .10), (8 + k * 2) * u)
    p.rect(x0, y0, x1, y1, tint(PANEL), 8 * u, tint(FAINT, .55), 1)
    c, n = r.course, len(r.course.steps)
    title, _t = r.texts()
    y = y1 - pad - 9 * u
    late.append((x0 + pad, y, gfx.fit(f"{c.theme}  ·  {c.title}", 10 * u, x1 - x0 - 2 * pad - 44 * u), 10 * u, rgb(DIM), False))
    if not r.ended:
        t = f"{r.i + 1} / {n}"
        late.append((x1 - pad - gfx.width(t, 10 * u), y, t, 10 * u, rgb(DIM), False))
    y -= 10 * u
    step = (x1 - x0 - 2 * pad) / n                      # une barrette par étape
    for k in range(n):
        p.rect(x0 + pad + k * step, y - 1 * u, x0 + pad + (k + 1) * step - 3 * u, y + 1 * u, tint(ACCENT_HI if k < r.i or k == r.i and r.done_at else ACCENT if k == r.i else PANEL3), 1 * u)
    y -= 22 * u
    tx = x0 + pad
    if r.done_at or r.ended:                             # la coche
        q = tx + 8 * u, y + 5 * u
        p.dot(*q, 8 * u, tint(GREEN))
        p.line([(q[0] - 3.6 * u, q[1] - .2 * u), (q[0] - 1 * u, q[1] - 3 * u), (q[0] + 4 * u, q[1] + 3 * u)], tint(PANEL), 1.8 * u)
        tx += 23 * u
    late.append((tx, y, gfx.fit(title, 14 * u, x1 - pad - tx), 14 * u, rgb(TEXT), False))
    y = write(p, late, r.lines, x0 + pad, y - 20 * u, 12 * u, 18 * u, rgb(TEXT, .82))
    if r.extra:
        y = write(p, late, r.extra, x0 + pad, y - 8 * u, 12 * u, 18 * u, rgb(ACCENT_HI))
    # boutons
    r.buttons, by0, by1 = {}, y0 + pad - 2 * u, y0 + pad + 24 * u

    def button(k, label, x, right=False, main=False, flat=False):
        n = gfx.width(label, 11.5 * u) + (8 if flat else 22) * u
        a = x - n if right else x
        hot = r.hot == k
        if not flat or hot:
            p.rect(a, by0, a + n, by1, tint(ACCENT if main else PANEL3, 1 if main or not flat else .7), 5 * u, tint(ACCENT_HI, .9) if hot else tint(FAINT, .35), 1)
        late.append((a + n / 2, by0 + 9 * u, label, 11.5 * u, rgb(TEXT if main or hot or not flat else DIM), True))
        r.buttons[k] = a + ox, by0 + oy, a + n + ox, by1 + oy
        return a - 6 * u if right else a + n + 6 * u
    if r.ended:
        button("QUIT", "Fermer", x0 + pad - 4 * u, flat=True)
        if c.next:
            button("NEXT", "Leçon suivante", x1 - pad, right=True, main=True)
    else:
        button("QUIT", "Quitter", x0 + pad - 4 * u, flat=True)
        x = x1 - pad
        if r.away and r.away[1]:
            x = button("SHOW", r.away[1], x, right=True, main=True)
        x = button("SKIP", "Passer", x, right=True)
        if r.i:
            button("BACK", "Précédent", x, right=True)
    p.flush()
    for x, y, s, size, color, mid in late:
        gfx.text(x, y, s, size, color, center=mid)
