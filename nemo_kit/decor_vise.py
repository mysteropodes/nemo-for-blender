"""Choisir et déplacer un objet de la scène 3D dans l'image de la compo, quand son calque est déplié dans la timeline.
Un clic prend le groupe entier, un double-clic descend d'un cran, Cmd (Ctrl) prend l'objet exact. Seul un objet déjà choisi se tire : le décor, lui, reste en place"""
import bpy
from bpy.props import BoolProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_location_3d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from mathutils.geometry import intersect_line_line
from . import decor_liste, decor_objets as objets
from .decor_marques import MARQUE, ailleurs, du
from .gfx import Pen, text
from .machine import CMD
from .outil_actif import current
from .reperes import T, comp_view
from .style import ACCENT_HI, TEXT, rgb

AXES = ("E5484D", "46A758", "3E8BFF")                   # rouge, vert, bleu : X, Y et Z, comme partout en 3D
LONG, PRES = 64, 9                                      # longueur d'une flèche et portée de la souris, en points
ARETES = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))
_tire = {}                                              # pendant un glisser : {"axe": 0, 1, 2 ou None}


# ---------------------------------------------------------------- où sont-ils dans l'image
def _dit(context):
    """La vue montre-t-elle les objets à prendre ?"""
    c = context.scene
    return bool(T()) and MARQUE in c and context.region_data is not None and comp_view(context) and context.mode == "OBJECT" and objets.ouvert(c) and objets.scene3d(c) is not None


def _monde(context, o):
    """Sa place dans la compo : celle de la scène, vue par sa caméra"""
    g = context.view_layer.depsgraph
    return du(context.scene).evaluated_get(g).matrix_world @ o.evaluated_get(g).matrix_world


def coins(context, o):
    """Les huit coins de sa boîte. Un vide a celle de ce qu'il porte, dans son repère"""
    g, L = context.view_layer.depsgraph, [o] if o.type != "EMPTY" else [q for q in o.children_recursive[:400] if q.type in {"MESH", "CURVE", "FONT", "SURFACE", "META"} and not q.hide_viewport]
    ici, P = o.evaluated_get(g).matrix_world.inverted_safe(), []
    for q in L:
        e = q.evaluated_get(g)
        P += [ici @ e.matrix_world @ Vector(v) for v in e.bound_box]
    if not P:
        return []
    a, b = (Vector(f(v[i] for v in P) for i in range(3)) for f in (min, max))
    m = _monde(context, o)
    return [m @ Vector((x, y, z)) for z in (a.z, b.z) for x, y in ((a.x, a.y), (b.x, a.y), (b.x, b.y), (a.x, b.y))]


def _ecran(context, p):
    return location_3d_to_region_2d(context.region, context.region_data, p)


def fleches(context, o):
    """[(axe, base, bout)] à l'écran, le long des axes de la scène 3D"""
    c, m = context.scene, _monde(context, o)
    k = du(c).evaluated_get(context.view_layer.depsgraph).matrix_world.to_3x3()
    a, out = _ecran(context, m.translation), []
    for i in range(3) if a else ():
        d = k.col[i].normalized()
        e = (context.region_data.view_matrix @ m.translation).length * .02
        b = _ecran(context, m.translation + d * e)
        v = b - a if b else None
        plat = region_2d_to_vector_3d(context.region, context.region_data, a).normalized().dot(d)
        if v and v.length > 1e-3 and abs(plat) < .985:  # vu de face, un axe n'a pas de sens à l'écran
            court = max(.35, (1 - plat * plat) ** .5)
            out.append((i, a, a + v.normalized() * T().px(LONG) * court))
    return out


def _sur(context, o, x, y):
    """La flèche sous la souris, ou None"""
    best = T().px(PRES), None
    for i, a, b in fleches(context, o):
        v, q = b - a, Vector((x, y)) - a
        s = q.dot(v) / v.length_squared
        if .2 < s < 1.15 and (q - v * s).length < best[0]:
            best = (q - v * s).length, i
    return best[1]


def sous(context, x, y):
    """(l'objet 3D sous la souris, le point touché). Un calque posé devant lui passe d'abord"""
    r, r3 = context.region, context.region_data
    a, d = region_2d_to_origin_3d(r, r3, (x, y)), region_2d_to_vector_3d(r, r3, (x, y)).normalized()
    oui, p, _n, _i, o, _m = context.scene.ray_cast(context.evaluated_depsgraph_get(), a, d)
    o = o.original if oui else None
    return (o, p) if o is not None and ailleurs(o) and not o.hide_select else (None, None)


def chaine(o):
    """L'objet, son parent, le parent de son parent…"""
    L = [o]
    while L[-1].parent is not None and ailleurs(L[-1].parent):
        L.append(L[-1].parent)
    return L


def vise(o, P, cran=False, juste=False):
    """Celui que prend un clic sur o. cran : un de moins haut que celui déjà choisi ; juste : o lui-même"""
    L = chaine(o)
    n = next((i for i, q in enumerate(L) if q in P), None)
    return o if juste else L[-1] if n is None else L[max(0, n - 1)] if cran else L[n]


# ---------------------------------------------------------------- à la souris
class AK_OT_decor_prise(bpy.types.Operator):
    "Choisir un objet de la scène 3D, ou tirer celui qui est choisi. X, Y ou Z : le long d'un axe. Maj : à la même hauteur"
    bl_idname, bl_label, bl_options = "nemo_kit.decor_prise", "Déplacer un objet 3D", {"REGISTER", "UNDO", "INTERNAL"}
    cran: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return _dit(context) and current(context) == "SELECT"

    def invoke(self, context, event):
        c, x, y = context.scene, event.mouse_region_x, event.mouse_region_y
        P = objets.pris(c)
        axe = _sur(context, P[-1], x, y) if P else None
        o, p = sous(context, x, y) if axe is None else (P[-1], None)
        if o is None:
            if not event.shift:                         # à côté, ou sur un calque
                objets.lache(c)
            return {"PASS_THROUGH"}
        self.o = o if axe is not None else vise(o, P, self.cran, event.ctrl or event.oskey)
        self.tient, self.maj, self.x, self.y = self.o in P, event.shift, x, y
        self.p = p if p is not None else _monde(context, o).translation
        self.parti = False
        _tire["axe"] = axe
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def debut(self, context):
        """Ce qui part : les objets choisis, sauf ceux qu'un autre emporte"""
        P, g = objets.pris(context.scene), context.view_layer.depsgraph
        self.k = du(context.scene).evaluated_get(g).matrix_world.inverted_safe()
        self.L = []
        for o in P:
            if not any(q in P for q in chaine(o)[1:]):
                m = o.evaluated_get(g).matrix_world @ o.evaluated_get(g).matrix_basis.inverted_safe()      # tout ce qui le porte
                self.L.append((o.name, o.location.copy(), m.to_3x3().inverted_safe()))
        self.parti = True
        context.workspace.status_text_set(bpy.app.translations.pgettext_iface("X, Y ou Z : le long d'un axe. Maj : à la même hauteur. Échap : annuler"))

    def sol(self, r, r3, q):
        """Où la souris touche le plan couché qui passe par le point pris, dans la scène 3D. None si elle vise l'horizon"""
        a, h = self.k @ region_2d_to_origin_3d(r, r3, q), (self.k @ self.p).z
        d = (self.k.to_3x3() @ region_2d_to_vector_3d(r, r3, q)).normalized()
        t = (h - a.z) / d.z if abs(d.z) > .02 else -1
        return a + d * t if t > 0 else None

    def ecart(self, context, x, y):
        """Le chemin de la souris, dans la scène 3D"""
        r, r3, axe = context.region, context.region_data, _tire.get("axe")
        if axe is None and self.plat:                   # sur un plan couché, à la hauteur du point pris
            P = [self.sol(r, r3, q) for q in ((self.x, self.y), (x, y))]
            if None not in P:
                return P[1] - P[0]
        if axe is None:
            a, b = (region_2d_to_location_3d(r, r3, q, self.p) for q in ((self.x, self.y), (x, y)))
            return self.k.to_3x3() @ (b - a)
        o, d = self.k @ self.p, Vector([float(i == axe) for i in range(3)])
        T_ = []
        for q in ((self.x, self.y), (x, y)):
            a = self.k @ region_2d_to_origin_3d(r, r3, q)
            v = self.k.to_3x3() @ region_2d_to_vector_3d(r, r3, q)
            h = intersect_line_line(a, a + v.normalized(), o, o + d)
            if h is None:
                return Vector()
            T_.append((h[1] - o).dot(d))
        return d * (T_[1] - T_[0])

    def pose(self, w):
        for n, p, m in self.L:
            bpy.data.objects[n].location = p + m @ w

    def modal(self, context, event):
        x, y, self.plat = event.mouse_x - context.region.x, event.mouse_y - context.region.y, event.shift
        if event.type in {"X", "Y", "Z"} and event.value == "PRESS" and self.parti:
            i = "XYZ".index(event.type)
            _tire["axe"] = None if _tire["axe"] == i else i
            self.pose(self.ecart(context, x, y))
        elif event.type == "MOUSEMOVE":
            if not self.parti and max(abs(x - self.x), abs(y - self.y)) > T().px(4):
                if not self.tient:                      # pas encore choisi : c'est le rectangle de sélection
                    _tire.clear()
                    bpy.ops.view3d.select_box("INVOKE_DEFAULT", mode="ADD" if self.maj else "SET", wait_for_input=False)
                    return {"CANCELLED"}
                self.debut(context)
            if self.parti:
                self.pose(self.ecart(context, x, y))
        elif event.type in {"ESC", "RIGHTMOUSE"}:
            if self.parti:
                self.pose(Vector())
            return self.fin(context, {"CANCELLED"})
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            if not self.parti:
                decor_liste.choisir(context, self.o, self.maj)
                decor_liste.amene(context, self.o)
            for n, *_q in self.L if self.parti else ():
                T().key_if_animated(context, bpy.data.objects[n], "location", None)
            return self.fin(context, {"FINISHED"})
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def fin(self, context, r):
        _tire.clear()
        context.workspace.status_text_set(None)
        T().redraw()
        context.area.tag_redraw()
        return r


# ---------------------------------------------------------------- le dessin
def _draw():
    c = bpy.context
    try:
        if not _dit(c) or not c.space_data.overlay.show_overlays or c.screen.is_animation_playing:
            return
        P, p, u = objets.pris(c.scene), Pen(), T().px
        for o in P:
            Q = [_ecran(c, q) for q in coins(c, o)]
            for a, b in ARETES if Q and all(Q) else ():
                p.line([tuple(Q[a]), tuple(Q[b])], rgb(ACCENT_HI, .85), u(1.2))
        axe, L = _tire.get("axe"), fleches(c, P[-1]) if P else []
        for i, a, b in L:
            if not _tire or axe in (None, i):
                p.line([tuple(a), tuple(b)], rgb(AXES[i], .5 if _tire and axe is None else 1), u(3 if axe == i else 2))
                p.dot(b.x, b.y, u(5), rgb(AXES[i]), rgb("10141C"), u(1))
        if L:
            p.dot(L[0][1].x, L[0][1].y, u(3), rgb(TEXT), rgb("10141C"), u(1))
        p.flush()
        for i, _a, b in L if not _tire else ():
            text(b.x + u(8), b.y - u(4), "XYZ"[i], u(10), rgb(AXES[i]))
    except (AttributeError, ReferenceError):
        pass


_handle, _touches = None, []


def register():
    global _handle
    bpy.utils.register_class(AK_OT_decor_prise)
    if bpy.app.background:
        return
    _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")
    kc = bpy.context.window_manager.keyconfigs.addon
    km = kc.keymaps.new(name="3D View Tool: Tweak (fallback)", space_type="VIEW_3D", region_type="WINDOW", tool=True) if kc else None      # l'outil Sélection
    for v in ("PRESS", "DOUBLE_CLICK") if km else ():
        for m in ((), ("shift",), (CMD,)):
            k = km.keymap_items.new("nemo_kit.decor_prise", "LEFTMOUSE", v, **{q: True for q in m})
            k.properties.cran = v == "DOUBLE_CLICK"
            _touches.append((km, k))


def unregister():
    global _handle
    for km, k in _touches:
        km.keymap_items.remove(k)
    _touches.clear()
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    bpy.utils.unregister_class(AK_OT_decor_prise)
