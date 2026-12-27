"""Les commentaires montrés sur l'image et dans la timeline : la pastille numérotée à sa place, la note dessinée, et une marque à l'image du commentaire."""
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from . import remarques, remarques_compo
from .gfx import Pen, text
from .reperes import T, comp_view, in_comp, in_timeline
from .rulers import rgb
from .style import BG, DIM, rgb as encre

choisi, essai, _poignees = [None], {"traits": [], "place": None, "teinte": "E5484D"}, []   # le commentaire choisi ; ce qu'on est en train de dessiner

_touches = []


def montre():
    return bool(getattr(bpy.context.window_manager, "ak_remarques_vues", False))


class Cadre:
    """Passe de l'image (u, v depuis le coin haut gauche) à la vue, et retour. Suit le zoom et la vue tournée"""

    def __init__(self, context, region=None, r3=None):
        s, cam = context.scene, context.scene.camera
        self.bon = False
        if cam is None:
            return
        vu = cam.matrix_world if cam.data.type == "ORTHO" else cam.matrix_world.normalized()
        r, r3 = region or context.region, r3 or context.region_data
        P = [location_3d_to_region_2d(r, r3, vu @ v) for v in cam.data.view_frame(scene=s)]
        if any(p is None for p in P):
            return
        L = [(v.x, v.y) for v in cam.data.view_frame(scene=s)]
        x0, x1, y0, y1 = min(q[0] for q in L), max(q[0] for q in L), min(q[1] for q in L), max(q[1] for q in L)
        coin = lambda x, y: P[min(range(4), key=lambda i: abs(L[i][0] - x) + abs(L[i][1] - y))]
        self.o, a, b = coin(x0, y1), coin(x1, y1), coin(x0, y0)
        self.a, self.b = a - self.o, b - self.o
        self.det = self.a.x * self.b.y - self.a.y * self.b.x
        self.haut, self.bon = self.b.length, abs(self.det) > 1

    def vue(self, u, v):
        return self.o.x + self.a.x * u + self.b.x * v, self.o.y + self.a.y * u + self.b.y * v

    def image(self, x, y):
        x, y = x - self.o.x, y - self.o.y
        return (x * self.b.y - y * self.b.x) / self.det, (self.a.x * y - self.a.y * x) / self.det


def numeros(s):
    """[(numéro affiché, commentaire)] : le même numéro dans le panneau, sur l'image et dans la timeline"""
    return list(enumerate(remarques.visibles(remarques_compo.de(s)), 1))


def ici(s):
    """Ceux qui se montrent sur l'image affichée. Coché, un commentaire ne se montre plus qu'à son image, quand on l'a choisi"""
    return [(n, r) for n, r in numeros(s) if r["image"] == s.frame_current and r["id"] == choisi[0] or not r["fait"] and r["image"] in (None, s.frame_current)]


def trace(p, c, traits, px):
    for t in traits:
        P, w = t["points"], max(1.5 * px, t["epais"] * c.haut)
        L = [c.vue(P[i], P[i + 1]) for i in range(0, len(P), 2)]
        if len(L) == 1:
            p.dot(*L[0], w / 2, rgb(t["teinte"]))
        else:
            p.line(L, rgb(t["teinte"], .95), w)


def _place(r):
    """Où va la pastille : à sa place, sinon au début du dessin"""
    return r["place"] or (r["traits"][0]["points"][:2] if r["traits"] else None)


def _dessine():
    c = bpy.context
    if not in_comp(c.scene) or not comp_view(c) or not montre() and not essai["traits"] and not essai["place"]:
        return
    joue = c.screen.is_animation_playing
    L = ici(c.scene) if montre() and not joue else []
    if not L and not essai["traits"] and not essai["place"]:
        return
    k = Cadre(c)
    if not k.bon:
        return
    p, u, mots = Pen(), T().px, []
    for n, r in L:
        trace(p, k, r["traits"], u(1))
        q = _place(r)
        if q:
            x, y = k.vue(*q)
            on = r["id"] == choisi[0]
            p.dot(x, y, u(12 if on else 10), rgb(r["teinte"], .5 if r["fait"] else 1), rgb("FFFFFF"), u(2 if on else 1.4))
            mots.append((x, y, str(n)))
    trace(p, k, essai["traits"], u(1))
    if essai["place"]:
        p.dot(*k.vue(*essai["place"]), u(10), rgb(essai["teinte"]), rgb("FFFFFF"), u(2))
    p.flush()
    for x, y, t in mots:
        text(x, y - u(3.5), t, u(10), (1, 1, 1, 1), center=True)


def touche(context, mx, my):
    """Le commentaire dont la pastille est sous la souris, dans la compo ou dans la timeline"""
    if not montre() or not in_comp(context.scene):
        return None
    u, a = T().px, context.area.type
    if a == "VIEW_3D" and comp_view(context) and not context.screen.is_animation_playing:
        k = Cadre(context)
        for _n, r in reversed(ici(context.scene)) if k.bon else ():
            q = _place(r)
            if q and max(abs(x - y) for x, y in zip(k.vue(*q), (mx, my))) <= u(11):
                return r
    if a == "DOPESHEET_EDITOR":
        b = T().marker_band(context.region)
        if b[0] <= my < b[1]:
            L = [(abs(T().x_of(context.region, r["image"] + .5) - mx), i, r) for i, (_n, r) in enumerate(numeros(context.scene)) if r["image"] is not None]
            if L and min(L)[0] <= u(6):
                return min(L)[2]
    return None


def _marques():
    """Une goutte à l'image de chaque commentaire, dans la bande des marqueurs"""
    c = bpy.context
    if not montre() or not in_comp(c.scene) or not in_timeline(c):
        return
    L = [r for _n, r in numeros(c.scene) if r["image"] is not None]
    if not L:
        return
    p, u, r_ = Pen(), T().px, c.region
    a, _b = T().marker_band(r_)
    for r in L:
        x = T().x_of(r_, r["image"] + .5)
        if -u(8) < x < r_.width + u(8):
            on = r["id"] == choisi[0]
            p.dot(x, a + u(6), u(6 if on else 5), encre(DIM if r["fait"] else r["teinte"]), encre("FFFFFF" if on else BG), u(1.2))
    p.flush()


def register():
    if not bpy.app.background:
        _poignees.append((bpy.types.SpaceView3D, bpy.types.SpaceView3D.draw_handler_add(_dessine, (), "WINDOW", "POST_PIXEL")))
        _poignees.append((bpy.types.SpaceDopeSheetEditor, bpy.types.SpaceDopeSheetEditor.draw_handler_add(_marques, (), "WINDOW", "POST_PIXEL")))


        for n, e in (("3D View", "VIEW_3D"), ("Dopesheet", "DOPESHEET_EDITOR")) if bpy.context.window_manager.keyconfigs.addon else ():      # ajouté après les autres raccourcis, donc lu avant : hors d'une pastille, le clic passe son tour
            km = bpy.context.window_manager.keyconfigs.addon.keymaps.new(name=n, space_type=e)
            _touches.append((km, km.keymap_items.new("nemo_kit.remarque_clic", "LEFTMOUSE", "PRESS")))


def unregister():
    for km, i in _touches:
        km.keymap_items.remove(i)
    _touches.clear()
    for t, h in _poignees:
        t.draw_handler_remove(h, "WINDOW")
    _poignees.clear()
