"""La visionneuse : regarder un média du panneau Projet avant de le poser, et choisir son point d'entrée et son point de sortie (entree_sortie.py), comme la visionneuse source de DaVinci Resolve"""
import time
import traceback
from functools import partial
import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from . import entree_sortie, projet_lu as P, temps_video
from .film import Echec, Film
from .gfx import Pen, fit, text
from .reperes import T, in_comp, voisine
from .rulers import rgb
from .style import ACCENT, DIM, FAINT, TEXT, rgb as encre
from .vue_prise import libre

COTE = 1100                                             # plus grand côté affiché : une vidéo 4K défile sans attendre
_v = np.arange(256) / 255
LINEAIRE = np.where(_v <= .04045, _v / 12.92, ((_v + .055) / 1.055) ** 2.4).astype(np.float32)
_etat, _poignee, _dit = {}, None, set()


def minutage(n, fps):
    """L'image n (la première est 1) en minutes, secondes et images"""
    f = max(1, round(fps))
    s, i = divmod(max(0, n - 1), f)
    return f"{s // 60:02d}:{s % 60:02d}:{i:02d}"


def _texture(a):
    b = np.ones((a.shape[0], a.shape[1], 4), np.float32)
    b[..., :3] = LINEAIRE[(np.clip(a[..., :3], 0, 1) * 255 + .5).astype(np.uint8)]
    return gpu.types.GPUTexture((a.shape[1], a.shape[0]), format="RGBA16F", data=gpu.types.Buffer("FLOAT", b.size, b.ravel()))


def _pose(vue, key):
    if any(w == vue["window"] for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(**vue):
            if bpy.ops.nemo_kit.project_add.poll():
                bpy.ops.nemo_kit.project_add("EXEC_DEFAULT", True, key=key)


class AK_OT_preview_media(bpy.types.Operator):
    "Regarder ce média, et choisir son entrée (I) et sa sortie (O) avant de le poser dans la compo"
    bl_idname = "nemo_kit.preview_media"
    bl_label = "Visionneuse"
    key: bpy.props.StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return context.window is not None and in_comp(context.scene) and not _etat

    def invoke(self, context, event):
        x, vue = P.find(self.key), voisine(context, "VIEW_3D")
        if x is None or not P.montrable(x) or vue is None or vue["window"] != context.window:      # le clavier va à la fenêtre d'où l'on part
            return {"CANCELLED"}
        img = next(i for i in x.ids if isinstance(i, bpy.types.Image) and P.SOURCE.get(i.source) == x.kind)
        try:
            premier, n = entree_sortie.etendue(img)
            self.film = Film(img, COTE, premier)
        except (Echec, RuntimeError, OSError) as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        fps = (temps_video._clip_fps(img) if img.source == "MOVIE" else 0) or context.scene.render.fps / context.scene.render.fps_base
        a, b = entree_sortie.bornes(x.path) or (1, n)
        self.path, self.vue, self.timer, self.tire = x.path, vue, context.window_manager.event_timer_add(1 / 60, window=context.window), None
        _etat.update(region=vue["region"].as_pointer(), nom=x.name, n=n, fps=fps, a=min(a, n), b=min(b, n), k=min(a, n), vu=0, tex=None, vitesse=0, depuis=(0, 0), barre=None, poser=None, taille=(self.film.w, self.film.h))
        self.montre()
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def montre(self):
        """Lit l'image demandée, si ce n'est pas celle qu'on voit"""
        e = _etat
        if e["vu"] != e["k"]:
            e["vu"] = e["k"]
            try:
                e["tex"] = _texture(self.film.lit(e["k"]))
            except Echec:                               # une image abîmée : on garde la précédente à l'écran
                pass
        self.vue["area"].tag_redraw()

    def va(self, k):
        _etat["k"] = max(1, min(_etat["n"], int(k)))

    def joue(self, v):
        e = _etat
        if v > 0 and e["k"] >= e["n"]:
            e["k"] = 1
        e["vitesse"], e["depuis"] = v, (time.perf_counter(), e["k"])

    def modal(self, context, event):
        try:
            r = self.suit(context, event)
        except Exception:
            self.ferme(context)
            raise
        if r != {"RUNNING_MODAL"}:
            self.ferme(context)
        return r

    def suit(self, context, event):
        e, t, appui = _etat, event.type, event.value == "PRESS"
        if t == "TIMER":
            if e["vitesse"]:
                t0, k0 = e["depuis"]
                k = k0 + int((time.perf_counter() - t0) * e["fps"] * e["vitesse"])
                self.va(k)
                if not 1 <= k <= e["n"]:
                    e["vitesse"] = 0
            self.montre()
            return {"RUNNING_MODAL"}
        r = self.vue["region"]
        x0, y0, x1, y1 = libre(self.vue["area"])
        x, y, taille = event.mouse_x - r.x - x0, event.mouse_y - r.y - y0, (x1 - x0, y1 - y0)
        if t == "MOUSEMOVE":
            if self.tire:
                self.glisse(x)
            return {"RUNNING_MODAL"}
        if t == "LEFTMOUSE":
            return self.clic(context, x, y, taille) if appui else self.lache()
        if not appui:
            return {"RUNNING_MODAL"}
        pas = round(e["fps"]) if event.shift else 1
        if t in {"ESC", "RIGHTMOUSE"}:
            return {"FINISHED"}
        if t in {"RET", "NUMPAD_ENTER", "F9"}:
            return self.pose(context)
        if t in {"LEFT_ARROW", "RIGHT_ARROW"}:
            e["vitesse"] = 0
            self.va(e["k"] + (pas if t == "RIGHT_ARROW" else -pas))
        elif t in {"HOME", "END", "UP_ARROW", "DOWN_ARROW"}:
            e["vitesse"] = 0
            self.va({"HOME": 1, "END": e["n"], "UP_ARROW": e["a"], "DOWN_ARROW": e["b"]}[t])
        elif t == "SPACE":
            self.joue(0 if e["vitesse"] else 1)
        elif t == "K":
            self.joue(0)
        elif t in {"J", "L"}:                           # chaque appui double la vitesse
            s, v = 1 if t == "L" else -1, e["vitesse"]
            self.joue(max(-8, min(8, v * 2)) if v * s > 0 else s)
        elif t == "X" and event.alt:
            e["a"], e["b"] = 1, e["n"]
        elif t == "I":
            self.borne("a", 1 if event.alt else e["k"])
        elif t == "O":
            self.borne("b", e["n"] if event.alt else e["k"])
        self.montre()
        return {"RUNNING_MODAL"}

    def borne(self, q, k):
        """Une entrée posée après la sortie repousse la sortie à la fin, et l'inverse"""
        e = _etat
        e[q] = k
        if e["a"] > e["b"]:
            e["b" if q == "a" else "a"] = e["n"] if q == "a" else 1

    def clic(self, context, x, y, taille):
        e, px = _etat, T().px
        if not (0 <= x < taille[0] and 0 <= y < taille[1]):      # à côté de la visionneuse : on la quitte
            return {"FINISHED"}
        P, B = e["poser"], e["barre"]
        if P and P[0] <= x <= P[2] and P[1] <= y <= P[3]:
            return self.pose(context)
        if B and abs(y - B[2]) < px(16) and B[0] - px(8) <= x <= B[1] + px(8):
            en = lambda k: B[0] + (B[1] - B[0]) * (k - 1) / max(1, e["n"] - 1)
            self.tire = next((q for q, s in (("a", -1), ("b", 1)) if abs(x - en(e[q]) - s * px(4)) < px(6) and y > B[2] + px(3)), "k")
            e["vitesse"] = 0
            self.glisse(x)
        elif B:
            self.joue(0 if e["vitesse"] else 1)
        return {"RUNNING_MODAL"}

    def glisse(self, x):
        e = _etat
        g, d, _y = e["barre"]
        k = max(1, min(e["n"], 1 + round((x - g) / max(1, d - g) * (e["n"] - 1))))
        if self.tire != "k":
            e[self.tire] = min(k, e["b"]) if self.tire == "a" else max(k, e["a"])
            k = e[self.tire]
        self.va(k)

    def lache(self):
        self.tire = None
        return {"RUNNING_MODAL"}

    def pose(self, context):
        """Le calque se pose une fois la visionneuse fermée : la compo ne change pas pendant qu'un opérateur modal tourne"""
        bpy.app.timers.register(partial(_pose, self.vue, self.key), first_interval=.01)
        return {"FINISHED"}

    def note(self):
        e = _etat
        if e["n"] > 1:
            entree_sortie.note(self.path, (e["a"], e["b"]) if (e["a"], e["b"]) != (1, e["n"]) else None)

    def ferme(self, context):
        if _etat:
            self.note()
        self.film.ferme()
        context.window_manager.event_timer_remove(self.timer)
        _etat.clear()
        for a in context.window.screen.areas:
            a.tag_redraw()

    def cancel(self, context):
        self.ferme(context)


# ---------------------------------------------------------------- à l'écran
def _dessine(L, H0):
    """Dans ce qu'on voit de la vue : L de large, H0 de haut, à partir du coin en bas à gauche"""
    e, px, p = _etat, T().px, Pen()
    film, bas = e["n"] > 1, px(74 if e["n"] > 1 else 48)
    (w, h), (W, H) = e["taille"], (L - px(32), H0 - bas - px(24))
    k = min(W / w, H / h)
    w, h = w * k, h * k
    x, y = (L - w) / 2, bas + (H0 - bas - h) / 2
    if e["tex"] and k > 0:
        s = gpu.shader.from_builtin("IMAGE")
        b = batch_for_shader(s, "TRI_FAN", {"pos": ((x, y), (x + w, y), (x + w, y + h), (x, y + h)), "texCoord": ((0, 0), (1, 0), (1, 1), (0, 1))})
        gpu.state.blend_set("NONE")
        s.bind()
        s.uniform_sampler("image", e["tex"])
        b.draw(s)
        gpu.state.blend_set("ALPHA")
    p = Pen()
    g, d, yb = px(20), L - px(20), px(52)
    lp = px(124)
    e["poser"] = (d - lp, px(8), d, px(34))
    p.rect(*e["poser"], rgb(ACCENT), px(6))
    if film:
        e["barre"] = (g, d, yb)
        en = lambda i: g + (d - g) * (i - 1) / (e["n"] - 1)
        a, b, t = en(e["a"]), en(e["b"]), en(e["k"])
        p.rect(g, yb - px(2), d, yb + px(2), rgb("FFFFFF", .16), px(2))
        p.rect(a, yb - px(2), max(b, a + 1), yb + px(2), rgb(ACCENT), px(2))
        for q, s in ((a, -1), (b, 1)):                  # deux crochets, tournés vers ce qu'on garde
            p.rect(min(q, q + s * px(2)), yb - px(7), max(q, q + s * px(2)), yb + px(11), rgb("FFFFFF"))
            p.rect(min(q, q - s * px(5)), yb + px(9), max(q, q - s * px(5)), yb + px(11), rgb("FFFFFF"))
        p.rect(t - px(.75), yb - px(9), t + px(.75), yb + px(9), rgb("FF5A4F"))
        p.dot(t, yb, px(5), rgb("FF5A4F"))
    p.flush()
    text(d - lp / 2, px(16), "Poser (Entrée)", px(11), encre("FFFFFF"), center=True)
    libre = d - lp - px(16)
    if film:
        tm = lambda i: minutage(i, e["fps"])
        text(g, px(22), tm(e["k"]), px(13), encre(TEXT))
        text(g + px(92), px(22), fit(f"{tm(e['a'])} → {tm(e['b'])}   ·   {tm(e['b'] - e['a'] + 2)}" + (f"   ·   ×{abs(e['vitesse'])}" if abs(e["vitesse"]) > 1 else ""), px(11), libre - g - px(92)), px(11), encre(DIM))
        text(g, px(7), fit("I  O : entrée, sortie   ·   J K L, Espace : lire   ·   Alt+X : tout reprendre   ·   Échap : fermer", px(10), libre - g), px(10), encre(FAINT))
    else:
        text(g, px(16), "Échap : fermer", px(10), encre(FAINT))
    text(g, H0 - px(18), fit(e["nom"], px(11), L - g * 2), px(11), encre(DIM))


def _draw():
    r = bpy.context.region
    if not _etat or r.as_pointer() != _etat["region"]:
        return
    try:
        p, (x0, y0, x1, y1) = Pen(), libre(bpy.context.area)
        p.rect(0, 0, r.width, r.height, rgb("0B0B0D"))
        p.flush()
        with gpu.matrix.push_pop():                     # les barres de la vue passent par-dessus l'image : tout se pose à côté d'elles
            gpu.matrix.translate((x0, y0))
            _dessine(x1 - x0, y1 - y0)
    except Exception:                                   # une erreur de dessin se dit une fois, et ne casse pas la vue
        t = traceback.format_exc()
        if t not in _dit:
            _dit.add(t)
            print(t)


def register():
    global _poignee
    bpy.utils.register_class(AK_OT_preview_media)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    _etat.clear()
    bpy.utils.unregister_class(AK_OT_preview_media)
