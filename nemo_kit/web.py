"""Export pour le web : GIF animé (avec ffmpeg, s'il est sur l'ordinateur) et Lottie (formes, textes, aplats et images, en vectoriel).
Le Lottie est écrit depuis les mouvements vraiment affichés, expressions et parents compris, avec le moins de clés possible. Ce qui n'existe pas en Lottie est nommé, jamais perdu en silence."""
import base64
import json
import math
import os
import shutil
import subprocess
import tempfile
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, IntProperty, PointerProperty, StringProperty
from . import avant_rendu, bench, caches, comp, dossier, dossiers_lus, export, expr_notes, exprs, formes_coupe, fusion, fx, fx_dosage_lu, fx_pile, lettres, index, machine, palette, parents_lus, pen_points, renders, source_text, trace, retard, legeres
from .aplats import color_source
from .comp import PX
from .fx_noeuds import image_node
from .lignes_texte import lignes
from .reperes import OPA, T
from .tl_vue import guides
from .viewer import before_render
from .web_temps import Temps


class AK_Web(bpy.types.PropertyGroup):
    width: IntProperty(name="Largeur", description="En pixels. La hauteur suit", default=640, min=16, max=4096)
    skip: IntProperty(name="Une image sur", description="2 : deux fois moins d'images, un fichier deux fois plus léger environ", default=2, min=1, max=10)
    loop: BoolProperty(name="En boucle", default=True)
    clear: BoolProperty(name="Fond transparent", description="GIF : les bords sont nets, sans demi-transparence. Lottie : sans le fond de la compo")
    colors: IntProperty(name="Couleurs", description="Moins de couleurs : fichier plus léger", default=256, min=4, max=256)
    grain: BoolProperty(name="Tramage", description="Adoucit les dégradés, alourdit le fichier", default=True)


# ---------------------------------------------------------------- GIF
def gif_command(exe, folder, out, rate, q, first):
    use = "sierra2_4a" if q.grain else "none"
    way = f"split[a][b];[a]palettegen=max_colors={q.colors}:reserve_transparent={int(q.clear)}:stats_mode={'full' if q.clear else 'diff'}[p];[b][p]paletteuse=dither={use}" + (":alpha_threshold=128" if q.clear else ":diff_mode=rectangle")
    return [exe, "-v", "error", "-y", "-framerate", f"{rate:.6g}", "-start_number", str(first), "-i", os.path.join(folder, "i_%04d.png"), "-filter_complex", f"scale={q.width}:-1:flags=lanczos,{way}", "-loop", "0" if q.loop else "-1", out]


_gif = {}


def gif(context, path):
    """Rend les images dans un dossier de passage, puis les assemble. En fenêtre, tout se fait sans bloquer Blender"""
    s, q = context.scene, context.scene.ak_web
    d = tempfile.mkdtemp(prefix="nemokit_gif_")
    keep = renders._keep(s)
    keep["render"].append(("resolution_percentage", s.render.resolution_percentage))
    keep["scene"].append(("frame_step", s.frame_step))
    renders.hold(s, keep)
    try:
        _ready(s, q, d)
    except (OSError, RuntimeError):
        renders._back(s, keep)
        shutil.rmtree(d, ignore_errors=True)
        raise
    _gif.update(scene=s.name, keep=keep, dir=d, out=path, rate=bench.fps(s) / q.skip, state="RENDER", said="")
    if bpy.app.background:
        bpy.ops.render.render(animation=True, scene=s.name)
        _assemble(True)
    else:
        for h, f in ((bpy.app.handlers.render_complete, _done), (bpy.app.handlers.render_cancel, _stop)):
            h.append(f)
        avant_rendu.accorde(s)
        fusion.arm(s)
        retard.pose()
        legeres.vraies()
        bpy.ops.render.render("INVOKE_DEFAULT", animation=True, scene=s.name)


def _ready(s, q, d):
    a, b = T().work_span(s) if s.use_preview_range else (s.frame_start, s.frame_end)
    export.configure(s, "PNG", os.path.join(d, "i"))
    s.render.filepath = os.path.join(d, "i_####")
    s.render.film_transparent = q.clear
    s.render.resolution_percentage = min(100, max(1, math.ceil(q.width * 100 / s.render.resolution_x)))
    s.frame_start, s.frame_end, s.frame_step = int(a), int(b), q.skip
    before_render(s)


def _done(*_a):
    _gif["state"] = "READY"
    bpy.app.timers.register(_assemble, first_interval=.3)


def _stop(*_a):
    _gif["state"] = "STOP"
    bpy.app.timers.register(_assemble, first_interval=.3)


def _assemble(wait=False):
    for h, f in ((bpy.app.handlers.render_complete, _done), (bpy.app.handlers.render_cancel, _stop)):
        if f in h:
            h.remove(f)
    s = bpy.data.scenes.get(_gif.get("scene", ""))
    if s is None:
        return None
    if "keep" in _gif:
        renders._back(s, _gif.pop("keep"))
    if _gif["state"] == "STOP":
        shutil.rmtree(_gif["dir"], ignore_errors=True)
        _gif.clear()
        return None
    if "run" not in _gif:
        L = sorted(f for f in os.listdir(_gif["dir"]) if f.endswith(".png"))
        for n, f in enumerate(L):                       # ffmpeg veut des numéros qui se suivent
            os.rename(os.path.join(_gif["dir"], f), os.path.join(_gif["dir"], f"o{n}"))
        for n in range(len(L)):
            os.rename(os.path.join(_gif["dir"], f"o{n}"), os.path.join(_gif["dir"], f"i_{n:04d}.png"))
        _gif["run"] = subprocess.Popen(gif_command(machine.ffmpeg(), _gif["dir"], _gif["out"], _gif["rate"], s.ak_web, 0), stderr=subprocess.PIPE, **machine.HUSH)
    r = _gif["run"]
    if wait:
        r.wait()
    elif r.poll() is None:
        return .3
    err = r.stderr.read().decode("utf-8", "replace").strip()
    ok = r.returncode == 0 and os.path.exists(_gif["out"])
    s["ak_web_dit"] = f"{os.path.basename(_gif['out'])} · {os.path.getsize(_gif['out']) / 1e6:.2g} Mo" if ok else "GIF raté : " + (err.splitlines() or ["ffmpeg s'est arrêté"])[-1][:120]
    print("Nemo Kit, GIF :", s["ak_web_dit"])
    shutil.rmtree(_gif["dir"], ignore_errors=True)
    _gif.clear()
    bench.redraw()
    return None


# ---------------------------------------------------------------- Lottie : des valeurs aux clés
R3 = lambda v: round(float(v), 3)
MODE = {k: i + 1 for i, k in enumerate("MULTIPLY SCREEN OVERLAY DARKEN LIGHTEN COLOR_DODGE COLOR_BURN HARD_LIGHT SOFT_LIGHT DIFFERENCE EXCLUSION HUE SATURATION COLOR LUMINOSITY ADD".split())}


def track(X, V, tol, hard=()):
    """Valeurs image par image → propriété Lottie. V : (image) ou (image, composante)"""
    V = np.asarray(V, float)
    one = V.ndim == 1
    V = V[:, None] if one else V
    out = lambda v: [R3(c) for c in v]
    if np.ptp(V, 0).max() <= tol:
        return {"a": 0, "k": R3(V[0][0]) if one else out(V[0])}
    X = np.asarray(X, float)
    H = set(hard)
    for c in V.T:
        H |= set(bench.breaks(c, tol))
    cuts, at = {0, len(X) - 1}, {x: i for i, x in enumerate(X)}
    for c in V.T:
        cuts |= {at[k[0]] for k in bench.fit(X, c, tol, H)} if np.ptp(c) > tol else set()
    H |= {0, len(X) - 1}
    todo, C = sorted(cuts), []
    while len(todo) > 1:                                # un aller-retour entre deux valeurs égales ne s'écrit pas : on le coupe à son sommet
        a, b = todo[0], todo[1]
        away = np.abs(V[a:b + 1] - V[a])
        flat = (np.abs(V[b] - V[a]) < tol) & (away.max(0) > tol)
        if b - a > 1 and flat.any():
            todo.insert(1, a + min(max(int(away[:, flat.argmax()].argmax()), 1), b - a - 1))
            continue
        C.append((a, b))
        todo.pop(0)
    K = []
    for a, b in C:
        w, o, i = X[b] - X[a], ([], []), ([], [])
        for c in V.T:
            l0, l1, m0, m1 = bench._one(X, c, a, b, H, tol * 1.5) or (1 / 3, 1 / 3, *bench._bend(X, c, a, b, H))
            d = c[b] - c[a]
            still = abs(d) < 1e-9
            o[0].append(R3(l0))
            o[1].append(R3(l0 if still else m0 * w * l0 / d))
            i[0].append(R3(1 - l1))
            i[1].append(R3(1 - l1 if still else 1 - m1 * w * l1 / d))
        K.append({"t": R3(X[a] - X[0]), "s": out(V[a]), "o": {"x": o[0], "y": o[1]}, "i": {"x": i[0], "y": i[1]}})
    K.append({"t": R3(X[-1] - X[0]), "s": out(V[-1])})
    return {"a": 1, "k": K}


def outline(q, back=False):
    """Un tracé de la plume → tracé Lottie, en pixels, Y vers le bas"""
    P = [(p[0], p[2], p[1]) for p in q["pts"]][::-1] if back else [(p[0], p[1], p[2]) for p in q["pts"]]
    P = [P[-1], *P[:-1]] if back and q["closed"] else P
    f = lambda a, b: [R3((a[0] - b[0]) * PX), R3(-(a[1] - b[1]) * PX)]
    z = (0, 0)
    return {"c": bool(q["closed"]), "v": [f(c, z) for c, _l, _r in P], "i": [f(l, c) for c, l, _r in P], "o": [f(r, c) for c, _l, r in P]}


def straight(k):
    """Les segments droits perdent leurs poignées inutiles : plus léger, et « Arrondir les angles » en a besoin"""
    V, n = k["v"], len(k["v"])
    for a in range(n if k["c"] else n - 1):
        b = (a + 1) % n
        dx, dy = V[b][0] - V[a][0], V[b][1] - V[a][1]
        l = math.hypot(dx, dy)
        if l > 0 and all(abs(h[0] * dy - h[1] * dx) / l < .02 for h in (k["o"][a], k["i"][b])):
            k["o"][a], k["i"][b] = [0, 0], [0, 0]
    return k


def _loose(sh):
    """Une pose de « Tracé » → tracés de la plume"""
    return [{"closed": s[0], "pts": [[p[1:3], p[3:5], p[5:7], False] for p in s[1:]]} for s in sh]


class Lottie:
    def __init__(self, context, q):
        self.c, self.s, self.q = context, context.scene, q
        s = self.s
        self.a, self.b = s.frame_start, s.frame_end
        self.F = list(range(self.a, self.b + 1))
        self.time = Temps(context, s, self.F)
        self.W, self.H = s.render.resolution_x, s.render.resolution_y
        self.assets, self.lost = [], {}

    def miss(self, o, what):
        self.lost.setdefault(what, []).append(o.name)

    def hard(self, *O):
        """Rangs des clés : la vitesse peut y changer d'un coup"""
        X = set()
        for o in O:
            if o in self.time.other:                    # ses clés sont à d'autres images : les cassures se lisent dans les valeurs
                continue
            for q in parents_lus.line(o):
                X |= {round(k.co.x) - self.a for fc in T().curves_of(q) for k in fc.keyframe_points if abs(k.co.x - round(k.co.x)) < .01}
        return {x for x in X if 0 < x < len(self.F) - 1}

    def sample(self, o, p, i=None):
        """Une valeur du calque à chaque image"""
        V = [exprs.post(o, p, f) for f in (self.time.read(o) if self.live(o, p) else self.time.read(o)[:1])]
        V = V if i is None else [v[i] for v in V]
        return V if len(V) > 1 else V * len(self.F)

    def live(self, o, p):
        return expr_notes.on(o, p) or bool(T().curves_for(o, p)) or bool(o.animation_data and any(d.data_path == p for d in o.animation_data.drivers))

    def prop(self, o, i, k, tol=.3, f=lambda v: v):
        """Un réglage d'effet, animé ou non"""
        d = next(q[3] for q in fx.FX[dict((n, s) for n, s, _on in fx_pile.stack(o))[i]][3] if q[0] == k)
        if fx_pile.prop(i, k) not in o:
            return {"a": 0, "k": f(d)}
        return track(self.F, [f(v) for v in self.sample(o, fx_pile.path(i, k))], tol, self.hard(o))

    def color(self, o, i, k):
        return self.prop(o, i, k, .004, lambda c: [*(palette.srgb(v) for v in list(c)[:3]), 1.0])

    def moves(self, o, up):
        """Position, rotation, échelle et opacité, tout compris"""
        M = self.time.place.get(o) or [exprs.matrix(o, f) for f in self.F]
        D = [m.to_scale() if m.to_3x3().determinant() >= 0 else None for m in M]
        X, Y = [self.W / 2 + m.translation.x * PX for m in M], [self.H / 2 - m.translation.y * PX for m in M]
        A = np.degrees(np.unwrap([math.atan2(m[1][0], m[0][0]) if d else math.atan2(-m[1][0], -m[0][0]) + math.pi for m, d in zip(M, D)]))
        G = [(math.hypot(m[0][0], m[1][0]) * 100, (m[0][0] * m[1][1] - m[0][1] * m[1][0]) / max(math.hypot(m[0][0], m[1][0]), 1e-9) * 100) for m in M]
        if any(abs(m[0][0] * m[0][1] + m[1][0] * m[1][1]) > .01 * max(1e-9, abs(m[0][0] * m[1][1] - m[0][1] * m[1][0])) for m in M):
            self.miss(o, "inclinaison due à un parent étiré")
        P = np.array(self.sample(o, OPA) if OPA[2:-2] in o else [100.0] * len(self.F), float)
        for c in up:                                    # l'opacité des dossiers s'ajoute à la sienne
            k = dossier.ctl(c)
            if k and OPA[2:-2] in k:
                P = P * np.array(self.sample(k, OPA), float) / 100
        h = self.hard(o)
        return {"p": {"s": True, "x": track(self.F, X, .1, h), "y": track(self.F, Y, .1, h)}, "r": track(self.F, -A, .1, h), "s": track(self.F, G, .1, h), "o": track(self.F, P, .3, h), "a": {"a": 0, "k": [0, 0]}}

    # ------------------------------------------------------------ dessins
    def paths(self, o):
        """[{ty: sh}] d'une forme, animée ou non"""
        shape = lambda L: [outline(q) for q in L if len(q["pts"]) > 1]
        if trace.animated(o):
            X = self.time.read(o)
            S = [trace.at(o, f) for f in X]
            P = [shape(_loose(x)) for x in S]
        elif pen_points.hooked(o) or o.data.animation_data and o.data.animation_data.drivers:
            now, P = self.s.frame_current, []
            for f in self.F:
                self.s.frame_set(f)
                self.c.view_layer.update()
                P.append(shape(pen_points.shown(o)))
            self.s.frame_set(now)
        else:
            return [{"ty": "sh", "ks": {"a": 0, "k": straight(q)}} for q in shape(pen_points.shown(o))]
        flat = lambda L: [c for q in L for k in "vio" for p in q[k] for c in p]
        if len({len(flat(p)) for p in P}) > 1:
            self.miss(o, "tracé animé dont le nombre de points change (figé à la première image)")
            P = P[:1] * len(P)
        A = np.array([flat(p) for p in P])
        if np.ptp(A, 0).max() < .05:
            return [{"ty": "sh", "ks": {"a": 0, "k": q}} for q in P[0]]
        n = len(P) - 1
        cuts, todo = {0, n}, [(0, n)]
        while todo:                                     # le moins de poses possible, à un quart de pixel près
            u, v = todo.pop()
            if v - u > 1:
                t = np.linspace(0, 1, v - u + 1)[:, None]
                e = np.abs(A[u:v + 1] - (A[u] * (1 - t) + A[v] * t)).max(1)
                if e.max() > .25:
                    k = u + int(np.clip(e.argmax(), 1, v - u - 1))
                    cuts.add(k)
                    todo += [(u, k), (k, v)]
        return [{"ty": "sh", "ks": {"a": 1, "k": [{"t": k, "s": [P[k][j]], "o": {"x": .333, "y": .333}, "i": {"x": .667, "y": .667}} for k in sorted(cuts)]}} for j in range(len(P[0]))]

    def entiers(self, o):
        """La pile, sans les effets dosés : ce format les montre en entier ou pas du tout"""
        return [q for q in fx_pile.stack(o) if not fx_dosage_lu.on(o, q[0])]

    def paint(self, o, paths):
        """Contours puis fond, chacun dans son groupe"""
        G, n = [], color_source(o)
        E = {k: i for i, k, on in reversed(self.entiers(o)) if on}
        cut = None
        if "trim" in E:
            i = E["trim"]
            cut = {"ty": "tm", "s": self.prop(o, i, "debut"), "e": self.prop(o, i, "fin"), "o": self.prop(o, i, "decal"), "m": 2 if o.get(fx_pile.prop(i, "suite"), 0) > .5 else 1}
        rd = [{"ty": "rd", "r": self.prop(o, E["corner"], fx.FX["corner"][3][0][0])}] if "corner" in E else []
        end = {"ty": "tr", "p": {"a": 0, "k": [0, 0]}, "a": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [100, 100]}, "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100}}
        keep = True
        for i, k, on in self.entiers(o):
            if k != "stroke" or not on:
                continue
            keep = keep and o.get(fx_pile.prop(i, "fond"), 100) > 0
            round_ = o.get(fx_pile.prop(i, "bout"), 0) < .5
            st = {"ty": "st", "c": self.color(o, i, "couleur"), "w": self.prop(o, i, "largeur", .05), "o": {"a": 0, "k": 100}, "lc": 2 if round_ else 1, "lj": 2, "ml": 4}
            if o.get(fx_pile.prop(i, "tiret"), 0) > .01:
                st["d"] = [{"n": "d", "v": self.prop(o, i, "tiret")}, {"n": "g", "v": self.prop(o, i, "vide" if o.get(fx_pile.prop(i, "vide"), 0) > .01 else "tiret")}, {"n": "o", "v": self.prop(o, i, "tdecal")}]
            if any(o.get(fx_pile.prop(i, e), 0) > .01 for e in ("effd", "efff")):
                self.miss(o, "contour effilé (épaisseur constante à la place)")
            part = [{"ty": "tm", "s": self.prop(o, i, "debut"), "e": self.prop(o, i, "fin"), "o": {"a": 0, "k": 0}, "m": 1}] if self.live(o, fx_pile.path(i, "debut")) or self.live(o, fx_pile.path(i, "fin")) or o.get(fx_pile.prop(i, "debut"), 0) > 0 or o.get(fx_pile.prop(i, "fin"), 100) < 100 else []
            G.append({"ty": "gr", "nm": fx_pile.title(o, i, k), "it": [*paths, *rd, *([cut] if cut else []), *part, st, end]})
        full = any(p["ks"]["k"]["c"] if not p["ks"]["a"] else p["ks"]["k"][0]["s"][0]["c"] for p in paths) if paths and paths[0]["ty"] == "sh" else True
        if keep and full:
            if "fill" in E:
                f = {"ty": "fl", "c": self.color(o, E["fill"], "couleur"), "o": self.prop(o, E["fill"], "opacite")}
            elif n and n.type == "VALTORGB":
                P = [p for q in paths for p in (q["ks"]["k"]["v"] if not q["ks"]["a"] else q["ks"]["k"][0]["s"][0]["v"])]
                Y = [p[1] for p in P] or [0, 0]
                L = sorted(n.color_ramp.elements, key=lambda e: e.position)
                f = {"ty": "gf", "t": 1, "o": {"a": 0, "k": 100}, "s": {"a": 0, "k": [0, max(Y)]}, "e": {"a": 0, "k": [0, min(Y)]}, "g": {"p": len(L), "k": {"a": 0, "k": [R3(v) for e in L for v in (e.position, *(palette.srgb(c) for c in e.color[:3]))]}}}
            else:
                f = {"ty": "fl", "c": {"a": 0, "k": [*(R3(palette.srgb(v)) for v in (n.outputs[0].default_value[:3] if n and n.type == "RGB" else (.8, .8, .8))), 1]}, "o": {"a": 0, "k": 100}}
                if n and n.id_data.animation_data and n.id_data.animation_data.action:
                    self.miss(o, "couleur animée (figée)")
            G.append({"ty": "gr", "nm": "Fond", "it": [*paths, *rd, *([cut] if cut else []), {**f, "r": 2}, end]})
        return G

    def image(self, o, node):
        img = node.image
        if img.source not in {"FILE", "GENERATED"}:
            self.miss(o, "vidéo ou suite d'images")
            return None
        path = bpy.path.abspath(img.filepath_from_user())
        if img.packed_file:
            data, kind = img.packed_file.data, img.file_format.lower()
        elif os.path.isfile(path):
            data, kind = open(path, "rb").read(), os.path.splitext(path)[1][1:].lower()
        else:
            self.miss(o, "image introuvable")
            return None
        kind = {"jpg": "jpeg", "svg": "svg+xml"}.get(kind, kind)
        if kind not in {"png", "jpeg", "webp", "svg+xml"}:
            self.miss(o, f"image .{kind}")
            return None
        w, h = img.size
        self.assets.append({"id": f"image_{len(self.assets)}", "w": w, "h": h, "u": "", "p": f"data:image/{kind};base64," + base64.b64encode(data).decode(), "e": 1})
        return self.assets[-1]

    def layer(self, o, up):
        seen = self.time.spans(o, up)
        a, b = T().span_of(o, self.s)
        for c in up:
            k = dossier.ctl(c)
            if k and k.ak_duree:
                a, b = max(a, k.ak_entree), min(b, k.ak_sortie)
            if k and any(on and what not in fx.CONTROL for _i, what, on in fx_pile.stack(k)):
                self.miss(k, "effets d'un dossier")
        if seen is not None:
            a, b = (seen[0][0], seen[-1][1]) if seen else (1, 0)
        a, b = max(a, self.a), min(b, self.b)
        if a > b:
            return None
        L = {"nm": o.name, "ip": R3(a - self.a), "op": R3(b - self.a + 1), "st": 0, "sr": 1, "ddd": 0, "ao": 0}
        can = {"stroke", "trim", "corner", "fill", "follow", "texte"}
        for i, k, on in fx_pile.stack(o):
            if on and k not in can or on and k == "texte":
                self.miss(o, f"effet {fx.FX[k][0]}")
            elif on and fx_dosage_lu.on(o, i):
                self.miss(o, f"effet {fx.FX[k][0]} dosé")
        if caches.live(o):
            self.miss(o, "cache ou masque")
        m = next((s.material for s in o.material_slots if s.material), None)
        mode = getattr(m, "ak_mode", "NORMAL")
        if mode in MODE:
            L["bm"] = MODE[mode]
        elif mode not in {"NORMAL", "MIX"}:
            self.miss(o, "mode de fusion")
        L["ks"] = self.moves(o, up)
        if o.type == "MESH":
            C = [v.co for v in o.data.vertices]
            if not C:
                return None
            x0, x1, y0, y1 = min(c.x for c in C), max(c.x for c in C), min(c.y for c in C), max(c.y for c in C)
            node = image_node(o)
            if node and node.image:
                A = self.image(o, node)
                if A is None:
                    return None
                kx, ky = A["w"] / ((x1 - x0) * PX), A["h"] / ((y1 - y0) * PX)
                L["ks"]["a"] = {"a": 0, "k": [R3(-x0 * PX * kx), R3(y1 * PX * ky)]}
                for q in L["ks"]["s"]["k"] if L["ks"]["s"]["a"] else [None]:
                    if q is None:
                        L["ks"]["s"]["k"] = [R3(v / k) for v, k in zip(L["ks"]["s"]["k"], (kx, ky))]
                    else:
                        q["s"] = [R3(v / k) for v, k in zip(q["s"], (kx, ky))]
                return {**L, "ty": 2, "refId": A["id"]}
            r = [[R3(x0 * PX), R3(-y1 * PX)], [R3(x1 * PX), R3(-y1 * PX)], [R3(x1 * PX), R3(-y0 * PX)], [R3(x0 * PX), R3(-y0 * PX)]]
            P = [{"ty": "sh", "ks": {"a": 0, "k": {"c": True, "v": r, "i": [[0, 0]] * 4, "o": [[0, 0]] * 4}}}]
        elif o.type == "FONT":
            if source_text.KEY in o:
                self.miss(o, "texte source animé (figé)")
            if lettres.on(o):
                self.miss(o, "couleurs des lettres (une seule)")
            P = [{"ty": "sh", "ks": {"a": 0, "k": straight(outline(q, True))}} for _t, _f, _at, S in formes_coupe.cut(self.c, o, "LINE") for q in S]
        else:
            P = self.paths(o)
        G = self.paint(o, P)
        return {**L, "ty": 4, "shapes": G} if G else None

    def build(self):
        s, up, out = self.s, dossiers_lus.parents(dossiers_lus.tree(self.s)), []
        cam = s.camera
        if cam and (cam.data.type == "PERSP" or cam.animation_data and cam.animation_data.action):
            self.miss(cam, "caméra 3D ou animée (vue de face à la place)")
        for o in s.objects:
            if o and index.KEY in o and index.keyed(o):
                self.miss(o, "ordre animé (celui de la liste à la place)")
        G = guides(s)
        for o in dossiers_lus.ordered(s):
            if o.type in {"CAMERA", "LIGHT", "EMPTY"} or not o.ak_visible or dossier.inner(o) or not o.get("ak_calque") or o in G:
                continue
            if o.type == "GREASEPENCIL" or o.get("ak_adjust"):
                self.miss(o, "dessin image par image" if o.type == "GREASEPENCIL" else "calque d'effets")
                continue
            chain, c = [], up.get(o)
            while c is not None:
                chain.append(c)
                c = up.get(c)
            if not self.time.shown(o, chain):
                continue
            L = self.layer(o, chain)
            R = L and self.time.spans(o, chain)
            if R and len(R) > 1 and not L["ks"]["o"]["a"]:                          # vu plusieurs fois : un seul calque, dont l'opacité s'éteint entre deux passages
                L["ks"]["o"] = {"a": 1, "k": self.time.blink(R, L["ks"]["o"]["k"])}
                R = None
            for r in (R or [None]) if L else ():
                out.append({**L, "ip": r[0] - self.a, "op": r[1] - self.a + 1} if r else L)
        if not self.q.clear:
            out.append({"nm": "Fond", "ty": 1, "sw": self.W, "sh": self.H, "sc": "#" + palette.hexa(comp.get_background(s)), "ip": 0, "op": len(self.F), "st": 0, "sr": 1, "ks": {"o": {"a": 0, "k": 100}, "r": {"a": 0, "k": 0}, "p": {"a": 0, "k": [0, 0]}, "a": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [100, 100]}}})
        for n, L in enumerate(out):
            L["ind"] = n + 1
        return {"v": "5.7.0", "fr": R3(bench.fps(s)), "ip": 0, "op": len(self.F), "w": self.W, "h": self.H, "nm": s.name, "ddd": 0, "assets": self.assets, "layers": out}


# ---------------------------------------------------------------- commandes
class AK_OT_web(bench.Op, bpy.types.Operator):
    "Exporter la compo pour le web"
    bl_idname = "nemo_kit.web"
    bl_label = "Exporter pour le web"
    bl_options = {"REGISTER"}
    kind: EnumProperty(items=[("GIF", "GIF", "Une image animée, lue partout"), ("LOTTIE", "Lottie", "Une animation vectorielle légère (.json), pour un site ou une application")])
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.gif;*.json", options={"HIDDEN"})
    check_existing: BoolProperty(default=True, options={"HIDDEN"})

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["kind"].enum_items[p.kind].description

    def invoke(self, context, _event):
        if self.kind == "GIF" and not machine.ffmpeg():
            return self.execute(context)
        self.filepath = os.path.join(os.path.dirname(bpy.data.filepath) or machine.desktop(), bpy.path.clean_name(context.scene.name) + (".gif" if self.kind == "GIF" else ".json"))
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        s = context.scene
        path = os.path.splitext(bpy.path.abspath(self.filepath))[0] + (".gif" if self.kind == "GIF" else ".json")
        if self.kind == "GIF":
            if not machine.ffmpeg():
                self.report({"WARNING"}, "Le GIF a besoin de ffmpeg, absent de cet ordinateur. Pour l'installer, dans un terminal : " + machine.GET_FFMPEG)
                return {"CANCELLED"}
            if _gif or renders._now:
                return self.no("Un rendu est déjà en cours")
            gif(context, path)
            return {"FINISHED"}
        if s.ak_dans:                                   # toute la compo, pas le dossier ouvert seul
            s.ak_dans = ""
            T().refresh_visibility(s)
        E = Lottie(context, s.ak_web)
        d = E.build()
        if not [L for L in d["layers"] if L["nm"] != "Fond"]:
            return self.no("Aucun calque de cette compo n'existe en Lottie")
        t = json.dumps(d, separators=(",", ":"), ensure_ascii=False)
        with open(path, "w", encoding="utf-8") as f:
            f.write(t)
        lost = " ; ".join(f"{k} ({', '.join(sorted(set(v))[:3])}{'…' if len(set(v)) > 3 else ''})" for k, v in E.lost.items())
        s["ak_web_dit"] = f"{os.path.basename(path)} · {len(t.encode()) / 1000:.3g} Ko" + (f". Non repris : {lost}" if lost else "")
        self.report({"WARNING"} if lost else {"INFO"}, s["ak_web_dit"])
        bench.redraw()
        return {"FINISHED"}


class Pane(bench.Pane):
    bl_label = "Export web"

    def draw(self, context):
        l, s = self.layout, context.scene
        q = s.ak_web
        c = bench.split(l)
        c.prop(q, "clear")
        c.label(text="GIF")
        c.prop(q, "width")
        c.prop(q, "skip")
        c.prop(q, "colors")
        r = l.row(align=True)
        r.prop(q, "loop", toggle=True)
        r.prop(q, "grain", toggle=True)
        r = l.row(align=True)
        r.scale_y = 1.25
        r.operator_context = "INVOKE_DEFAULT"
        for k, n in (("GIF", "GIF…"), ("LOTTIE", "Lottie…")):
            r.operator("nemo_kit.web", text=n).kind = k
        r.operator("nemo_kit.svg", text="SVG…").to = "FILE"
        if s.get("ak_web_dit"):
            c = l.column(align=True)
            c.scale_y = .8
            for t in lignes(s["ak_web_dit"], max(20, int(context.region.width / context.preferences.system.ui_scale / 7)))[:8]:
                c.label(text=t, translate=False)


FIND = [("Exporter en GIF…", "GifGun, animated gif", "nemo_kit.web", {"kind": "GIF"}, 0), ("Exporter en Lottie…", "Bodymovin, json, LottieFiles, animation web", "nemo_kit.web", {"kind": "LOTTIE"}, 0)]
classes = (AK_Web, AK_OT_web)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_web = PointerProperty(type=AK_Web)


def unregister():
    del bpy.types.Scene.ak_web
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
