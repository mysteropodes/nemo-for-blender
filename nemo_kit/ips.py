"""Les images par seconde pendant la lecture, en haut à gauche de la compo, comme dans Resolve : un point vert tant que la lecture tient la cadence, rouge dès qu'elle en perd.
On compte les images vraiment dessinées dans la vue, pas celles que Blender annonce."""
import time
from collections import deque
import bpy
from bpy.props import BoolProperty
from . import apercu_lecture, preferences
from .gfx import Pen, text, width
from .reperes import T, comp_view, in_comp, partout, point
from .rulers import rgb
from .style import BG, TEXT, rgb as encre

VERT, ROUGE = "3FCB62", "E5484D"
TIENT = .96                                             # au-dessus de cette part de la cadence, la lecture est en temps réel


class Compteur:
    """Cadence mesurée sur la dernière seconde, et images sautées depuis le début de la lecture"""

    def __init__(self, fenetre=1.0):
        self.fenetre, self.L = fenetre, deque()
        self.f, self.sautees = None, 0

    def note(self, f, t):
        """L'image f est à l'écran à l'instant t. Redessinée sans avoir changé, elle ne compte pas"""
        if f == self.f:
            return
        if self.f is not None and 1 < f - self.f < 1000:
            self.sautees += f - self.f - 1
        self.f = f
        self.L.append(t)
        while len(self.L) > 2 and t - self.L[0] > self.fenetre:
            self.L.popleft()

    def ips(self):
        return (len(self.L) - 1) / (self.L[-1] - self.L[0]) if len(self.L) > 4 and self.L[-1] > self.L[0] else None


_compteur, _poignee = None, None


def _voulu():
    a = bpy.context.preferences.addons.get(__package__)
    return a is None or a.preferences.ips


def _draw():
    global _compteur
    c = bpy.context
    joue = apercu_lecture.en_lecture() or any(w.screen.is_animation_playing for w in c.window_manager.windows)
    if not joue:
        _compteur = None
        return
    if not in_comp(c.scene) or not comp_view(c) or not _voulu():
        return
    if _compteur is None:
        _compteur = Compteur()
    f = apercu_lecture.image()
    _compteur.note(c.scene.frame_current if f is None else f, time.perf_counter())
    v, but = _compteur.ips(), c.scene.render.fps / c.scene.render.fps_base
    if v is None:
        return
    px, r, p, tient = T().px, c.region, Pen(), v >= but * TIENT
    v = min(v, but) if tient else v                     # à un cheveu près, c'est la cadence
    t = point(f"{v:.0f}" if tient or abs(v - round(v)) < .05 else f"{v:.1f}")
    if _compteur.sautees:
        t += f"  −{_compteur.sautees}"                  # les images sautées, sans un mot de plus
    cote = c.preferences.system.use_region_overlap
    gauche = sum(q.width for q in c.area.regions if q.type == "TOOLS" and q.alignment == "LEFT" and q.width > 1) if cote else 0
    haut = sum(q.height for q in c.area.regions if q.type in {"HEADER", "TOOL_HEADER"} and q.alignment == "TOP" and q.height > 1) if cote else 0
    x, y = gauche + px(5), r.height - haut - px(17)
    p.rect(x, y, x + px(15) + width(t, px(8.5)), y + px(12), rgb(BG, .85), px(3))
    p.dot(x + px(6), y + px(6), px(2), rgb(VERT if tient else ROUGE))
    p.flush()
    text(x + px(11), y + px(3), t, px(8.5), encre(TEXT if tient else ROUGE))


def _change(self, context):
    for a in partout(context):
        a.tag_redraw()


preferences.AK_Preferences.__annotations__["ips"] = BoolProperty(name="Images par seconde pendant la lecture", default=True, update=_change,
                                                                 description="En haut à gauche de la compo : la cadence réelle, en vert si elle tient, en rouge sinon")


def _menu(self, context):
    a = context.preferences.addons.get(__package__)
    if a:
        self.layout.prop(a.preferences, "ips")


MENUS = ("AK_MT_preview", "AK_MT_display")


def register():
    global _poignee
    for m in MENUS:
        getattr(bpy.types, m).append(_menu)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    for m in MENUS:
        getattr(bpy.types, m).remove(_menu)
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
