"""Point d'ancrage animable, comme dans After : chronomètre, clés, expressions, Z en 3D.
Sans chronomètre rien ne change : l'ancrage reste l'origine de l'objet et pivot.py déplace le dessin autour d'elle.
Avec, la valeur vit dans une propriété du calque et trois contraintes natives reculent le calque d'autant, dans son propre repère, après échelle et rotation.
Ce qui est attaché au calque suit donc tout seul, et le rendu marche sans Nemo Kit."""
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Matrix, Vector
from . import tl_data, units
from .comp import PX
from .gfx import Pen
from .style import rgb
from .units import T, in_comp

KEY, HOME, PATH, NAME = "ak_anc", "ak_anc0", '["ak_anc"]', "AK Ancrage "      # valeur affichée et place de l'origine, en pixels depuis le coin haut gauche du calque
SPAN = 327.68                                           # course des contraintes, en unités Blender : 32 768 pixels de chaque côté
SIDE = (-1, 1, 1)                                       # sens du recul : After compte Y vers le bas et Z vers le fond
_handle = None


def on(o):
    return KEY in o


def _action():
    """Le même petit mouvement pour tous : d'un bout à l'autre de la course, un emplacement par axe"""
    a = bpy.data.actions.get("AK Ancrage")
    if a and len(a.slots) == 3:
        return a
    a = bpy.data.actions.new("AK Ancrage")
    a.use_fake_user = True
    strip = a.layers.new("AK").strips.new(type="KEYFRAME")
    for i in range(3):
        fc = strip.channelbag(a.slots.new("OBJECT", "XYZ"[i]), ensure=True).fcurves.new("location", index=i)
        for x in (0, 1):
            fc.keyframe_points.insert(x, SPAN * (2 * x - 1)).interpolation = "LINEAR"
        fc.update()
    return a


def ensure(o):
    """Passe à l'ancrage animable, sans rien changer à l'image"""
    if on(o):
        return
    v = [round(x, 4) for x in now(o)]
    o[KEY], o[HOME] = v, list(v)
    a = _action()
    for i in range(3):
        c = o.constraints.new("ACTION")
        c.name, c.action, c.action_slot, c.mix_mode, c.use_eval_time, c.frame_start, c.frame_end = NAME + "XYZ"[i], a, a.slots[i], "AFTER_FULL", True, 0, 1
        d = c.driver_add("eval_time").driver
        d.type = "SCRIPTED"
        for n, k in (("a", KEY), ("h", HOME)):
            q = d.variables.new()
            q.name = n
            q.targets[0].id, q.targets[0].data_path = o, f'["{k}"][{i}]'
        d.expression = f"0.5{'+' if SIDE[i] > 0 else '-'}(a-h)*{1 / (2 * SPAN * PX):.12g}"
    o.update_tag()


def forget(o):
    """Retire le mécanisme, sans compenser"""
    if o.animation_data:
        for p in [d.data_path for d in o.animation_data.drivers if d.data_path.startswith(f'constraints["{NAME}') or d.data_path == PATH]:
            o.driver_remove(p)
    for c in [c for c in o.constraints if c.name.startswith(NAME)]:
        o.constraints.remove(c)
    for k in (KEY, HOME):
        if k in o:
            del o[k]
    o.update_tag()


def rest(o):
    """Plus ni clé ni expression : l'ancrage redevient l'origine de l'objet. Un ancrage en profondeur garde son mécanisme"""
    from . import exprs, pivot
    if not on(o) or T().curves_for(o, PATH) or exprs.rec(o, PATH) or o.animation_data and any(d.data_path == PATH for d in o.animation_data.drivers):
        return
    p = point(o)
    if abs(p.z) > 1e-5:
        return
    forget(o)
    if p.length > 1e-7:
        pivot.shift(o, p)


# ---------------------------------------------------------------- valeurs
def now(o):
    """Valeur affichée : X, Y, Z en pixels"""
    if on(o):
        return list(o[KEY])
    from . import pivot
    s = pivot.spot(o, "TL") if pivot.able(o) else Vector()
    return [-s.x * PX, s.y * PX, 0.0]


def point(o, v=None):
    """L'ancrage dans le repère du dessin"""
    if not on(o):
        return Vector()
    v, h = v or o[KEY], o[HOME]
    return Vector([(a - b) / PX * -s for a, b, s in zip(v, h, SIDE)])


def offset(o, v=None):
    return Matrix.Translation(-point(o, v))


def mat(o):
    """Matrice du calque sans son ancrage : sa place est celle du point d'ancrage. C'est elle qu'on range et qu'on réécrit"""
    return o.matrix_world @ Matrix.Translation(point(o)) if on(o) else o.matrix_world.copy()


def last(o):
    """L'ancrage se retire en dernier, une fois le calque posé sur le tracé qu'il suit"""
    for n in [c.name for c in o.constraints if c.name.startswith(NAME)]:
        o.constraints.move(o.constraints.find(n), len(o.constraints) - 1)


def receive(context):
    """Avant de coller des clés d'ancrage : les calques visés doivent avoir la propriété"""
    t = T()
    srcs, picked = {c["obj"] for c in t.key_clipboard}, t.picked_layers(context)
    for c in t.key_clipboard:
        if c["path"] == PATH:
            o = context.scene.objects.get(c["obj"])
            for o in picked if len(srcs) == 1 and picked else [o] if o else []:
                if able(o):
                    ensure(o)


def link(o, f):
    """Exécute f, qui lit et réécrit la place du calque, comme s'il n'avait pas d'ancrage animé"""
    C = [c for c in o.constraints if c.name.startswith(NAME) and c.enabled]
    for c in C:
        c.enabled = False
    bpy.context.view_layer.update()
    try:
        return f()
    finally:
        for c in C:
            c.enabled = True
        bpy.context.view_layer.update()


def zero(o):
    """Ce que les expressions comptent comme zéro : le coin haut gauche pour une image, un solide ou un dossier, l'origine du dessin pour un texte ou une forme, comme dans After"""
    return [0.0, 0.0, 0.0] if o.type == "MESH" else list(o[HOME])


def put(o, i, v):
    """Change X, Y ou Z : comme dans After, c'est le calque qui se déplace"""
    from . import autokey, exprs, pivot
    if not on(o) and i < 2 and not autokey.every(bpy.context.scene):
        p = Vector()
        p[i] = (v - now(o)[i]) / PX * -SIDE[i]
        pivot.shift(o, p)
        return
    ensure(o)
    a = list(o[KEY])
    a[i] = exprs.nudge(o, PATH, i, v) if exprs.on(o, PATH) else v
    o[KEY] = a
    o.update_tag()


def place(o, p, still=True):
    """Met l'ancrage au point p du dessin. still : la position compense, le calque ne bouge pas à l'image"""
    from . import exprs, pivot
    d = o.matrix_basis.to_3x3() @ (p - point(o))
    if not on(o):
        pivot.shift(o, p)
    else:
        h, z = o[HOME], point(o).z
        w = [h[i] + (p.x, p.y, z)[i] * PX * -SIDE[i] for i in range(3)]
        d = o.matrix_basis.to_3x3() @ (Vector((p.x, p.y, z)) - point(o))
        for i in range(3):
            put(o, i, w[i])
    if not still:
        return
    if on(o) and T().curves_for(o, PATH) and not exprs.on(o, "location"):      # ancrage animé : seule l'image affichée est compensée
        for i in range(2 + units.is_3d(o)):
            o.location[i] += d[i]
    else:
        pivot._offset(o, d)


def keyed(context, o):
    """Après un geste : une clé si la propriété est animée"""
    for p in (PATH, "location") if on(o) else ():
        T().key_if_animated(context, o, p, None)


def reset(o):
    from . import pivot
    home = pivot._home(o)
    p = home if home is not None else pivot.spot(o, "MC")
    if not on(o):
        pivot.shift(o, p)
        return
    h = o[HOME]
    for i in range(3):
        put(o, i, h[i] + p[i] * PX * -SIDE[i] if i < 2 else h[i])
    T().key_if_animated(bpy.context, o, PATH, None)
    rest(o)


def watch(context, o):
    """Chronomètre"""
    from . import exprs
    from .courbes import _drop
    f = context.scene.frame_current
    if T().curves_for(o, PATH):
        v = exprs.raw(o, PATH, f)
        _drop(o, PATH)
        if exprs.rec(o, PATH):                          # la valeur d'avant l'expression reste
            R = exprs.recs(o)
            R[PATH]["base"] = v
            exprs._save(o, R)
        else:
            o[KEY] = v
            rest(o)
        o.update_tag()
        return
    ensure(o)
    v = exprs.raw(o, PATH, f)
    o.keyframe_insert(PATH, frame=f)
    for fc in T().curves_for(o, PATH):
        for k in fc.keyframe_points:
            k.co.y = v[fc.array_index]
        fc.update()


def field(i):
    """Champs du panneau Propriétés"""
    def get(o):
        return now(o)[i]

    def write(o, v):
        from .pivot import able
        if able(o):
            put(o, i, v)
            if on(o):
                units._key(o, PATH, i)
    return get, write


# ---------------------------------------------------------------- dans la vue
def world(o):
    """Place du point d'ancrage dans la compo"""
    return o.matrix_world @ point(o)


def able(o):
    from . import pivot
    return pivot.able(o) and not o.hide_select


def marks(context):
    """Les calques dont on montre la cible : tous avec l'outil Y, sinon ceux dont l'ancrage est animé (le point de Blender reste sur l'origine du dessin)"""
    try:
        if context.region_data is None or context.mode != "OBJECT" or not in_comp(context.scene) or not context.space_data.overlay.show_overlays or context.screen.is_animation_playing:
            return []
        from .tools import current
        k = current(context)
        return [o for o in context.selected_objects if (k == "ANCHOR" or on(o)) and able(o)] if k in {"SELECT", "ROTATE", "ANCHOR"} else []
    except (AttributeError, ReferenceError):
        return []


def _draw():
    """La cible d'After : un rond et une croix"""
    c = bpy.context
    try:
        p, u = Pen(), T().px if T() else (lambda v: v)
        from .rulers import rgb
        from .snap import mark
        for w3 in mark or [world(o) for o in marks(c)]:
            q = location_3d_to_region_2d(c.region, c.region_data, w3)
            if q is None:
                continue
            for col, w, r in ((rgb("10141C"), 3.2, 5.5), (rgb("FFFFFF"), 1.2, 4.5)):
                p.dot(q.x, q.y, u(r), (0, 0, 0, 0), col, u(w))
                for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    p.line([(q.x + x * u(3), q.y + y * u(3)), (q.x + x * u(9), q.y + y * u(9))], col, u(w))
        p.flush()
    except ReferenceError:
        pass


def turning(context):
    """Calques à ancrage animé, avec l'outil Rotation : l'anneau de Blender se poserait sur l'origine du dessin"""
    try:
        if context.mode != "OBJECT" or not in_comp(context.scene):
            return []
        from .tools import current
        L = [o for o in context.selected_objects if not o.hide_select]
        return L if any(on(o) for o in L) and current(context) == "ROTATE" else []
    except (AttributeError, ReferenceError):
        return []


class AK_GGT_turn(bpy.types.GizmoGroup):
    """L'anneau de rotation, posé sur le point d'ancrage"""
    bl_idname = "AK_GGT_turn"
    bl_label = "Rotation autour du point d'ancrage"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"3D", "PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and context.space_data.overlay.show_overlays and bool(turning(context))

    def setup(self, context):
        for i, h in enumerate(("FF3352", "8BDC00", "2890FF")):
            g = self.gizmos.new("GIZMO_GT_dial_3d")
            q = g.target_set_operator("transform.rotate")
            q.constraint_axis, q.orient_type, q.release_confirm = tuple(i == j for j in range(3)), "LOCAL", True
            g.draw_options, g.line_width, g.color, g.alpha, g.color_highlight, g.alpha_highlight = {"CLIP"}, 3, rgb(h)[:3], .9, (1, 1, 1), 1

    def draw_prepare(self, context):
        L = turning(context)
        if not L:
            return
        c = sum((world(o) for o in L), Vector()) / len(L)
        m = L[0].matrix_world.to_quaternion().to_matrix().to_4x4()
        for g, a in zip(self.gizmos, (Matrix.Rotation(1.5708, 4, "Y"), Matrix.Rotation(-1.5708, 4, "X"), Matrix())):
            g.matrix_basis = Matrix.Translation(c) @ m @ a
            g.hide = a != Matrix() and not any(units.is_3d(o) for o in L)


classes = (AK_GGT_turn,)


def register():
    global _handle
    tl_data.FIRST[PATH] = -1                            # la première de Transformer
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
