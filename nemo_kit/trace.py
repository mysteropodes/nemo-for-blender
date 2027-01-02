"""La propriété « Tracé » d'After : animer la forme elle-même (M dans la timeline).
Chaque clé retient le numéro d'une pose ; entre deux clés, la forme passe d'une pose à l'autre selon la courbe de vitesse des clés."""
import json
import bpy
from . import autokey, follow
from .caches import family
from .pen_points import poses
from .reperes import T

PATH = '["ak_trace"]'
TIENT = "ak_poses_tenues"                               # les poses écrites depuis la 0.8.7 : un contour que la suivante n'a pas y attend la clé. Les autres le perdent aussitôt, et un vieux projet garde son image


def flat(o):
    """La forme actuelle en nombres : [[fermé, [lisse, x, y, x, y, x, y, largeur du contour progressif s'il y en a une], …], …]"""
    return [[sp.use_cyclic_u, *([int(p.handle_left_type == "ALIGNED"), *(round(v, 5) for h in (p.co, p.handle_left, p.handle_right) for v in h[:2]), *([round(p.tilt, 6)] if p.tilt else [])] for p in sp.bezier_points)] for sp in o.data.splines]


def curve(o):
    t = T()
    return next(iter(t.curves_for(o, PATH)), None) if t else None


def animated(o):
    return o.type == "CURVE" and "ak_trace" in o and curve(o) is not None


def wide(p):
    return p[7] if len(p) > 7 else 0.0


def split(sp, n):
    """Ajoute des points sur le plus long segment jusqu'à en avoir n, sans changer la forme"""
    from . import pen_points
    from mathutils import Vector
    v = lambda x, y: Vector((x, y, 0))
    q = {"closed": sp[0], "pts": [[v(*p[1:3]), v(*p[3:5]), v(*p[5:7]), bool(p[0])] for p in sp[1:]], "plume": [wide(p) for p in sp[1:]]}
    while 1 < len(q["pts"]) < n:
        a = max(pen_points.segments(q), key=lambda s: (q["pts"][s[0]][0] - q["pts"][s[1]][0]).length)[0]
        pen_points.insert(q, a, .5)
    return [q["closed"], *([int(p[3]), *(c for h in p[:3] for c in h[:2]), *([w] if w else [])] for p, w in zip(q["pts"], q["plume"]))]


def tenues(o):
    return set(json.loads(o.get(TIENT, "[]")))


def mix(a, b, f, tient=True):
    """Mélange de deux poses. Nombres de points différents : la plus simple reçoit des points en plus, comme After.
    tient : un contour que b n'a pas attend la clé pour partir"""
    out = []
    for x, y in zip(a, b):
        n = max(len(x), len(y)) - 1
        x, y = split(x, n) if len(x) - 1 < n else x, split(y, n) if len(y) - 1 < n else y
        out.append([x[0], *([int(p[0] and q[0]), *(u + (w - u) * f for u, w in zip(p[1:7], q[1:7])), *([wide(p) + (wide(q) - wide(p)) * f] if wide(p) or wide(q) else [])] for p, q in zip(x[1:], y[1:]))])
    return out + a[len(b):] if tient else out


def put(o, sh):
    cu = o.data
    if [len(sp.bezier_points) for sp in cu.splines] != [len(s) - 1 for s in sh]:
        cu.splines.clear()
        for s in sh:
            cu.splines.new("BEZIER").bezier_points.add(len(s) - 2)
    for sp, s in zip(cu.splines, sh):
        if sp.use_cyclic_u != bool(s[0]):
            sp.use_cyclic_u = bool(s[0])
        for p, q in zip(sp.bezier_points, s[1:]):
            k = "ALIGNED" if q[0] else "FREE"
            if p.handle_left_type != k:
                p.handle_left_type = p.handle_right_type = k
            p.co, p.handle_left, p.handle_right, p.radius = (q[1], q[2], 0), (q[3], q[4], 0), (q[5], q[6], 0), 0
            if p.tilt != wide(q):
                p.tilt = wide(q)
    cu.update_tag()


def at(o, f):
    """La forme à l'image f"""
    fc, ps = curve(o), poses(o)
    if fc is None or not fc.keyframe_points:
        return None
    K = [k for k in fc.keyframe_points if str(round(k.co.y)) in ps]
    if not K:
        return None
    a = max((k for k in K if k.co.x <= f + 1e-4), key=lambda k: k.co.x, default=None)
    b = min((k for k in K if k.co.x > f + 1e-4), key=lambda k: k.co.x, default=None)
    if a is None or b is None or a.interpolation == "CONSTANT" or round(a.co.y) == round(b.co.y):
        return ps[str(round((a or b).co.y))]
    t = (fc.evaluate(f) - a.co.y) / (b.co.y - a.co.y)
    x, y = ps[str(round(a.co.y))], ps[str(round(b.co.y))]
    return mix(x, y, t, len(x) > len(y) and round(a.co.y) in tenues(o))


def key(o, f):
    """Pose une clé avec la forme actuelle"""
    ps = poses(o)
    fc = curve(o)
    used = {round(k.co.y) for k in fc.keyframe_points} if fc else set()
    here = next((round(k.co.y) for k in fc.keyframe_points if abs(k.co.x - f) < .5), None) if fc else None
    twice = here is not None and sum(round(k.co.y) == here for k in fc.keyframe_points) > 1
    n = here if here is not None and not twice else max([*used, *(int(k) for k in ps), 0]) + 1
    ps = {k: v for k, v in ps.items() if int(k) in used}
    ps[str(n)] = flat(o)
    o["ak_poses"], o["ak_trace"] = json.dumps(ps), float(n)
    o[TIENT] = json.dumps(sorted(tenues(o) & used | {n}))
    o.keyframe_insert(PATH, frame=f)


def edited(context, o):
    """Après une retouche à la plume : nouvelle clé si le tracé est animé, comme dans After"""
    try:
        auto = autokey.every(context.scene) and not context.scene.ak_2d
        if o and o.type == "CURVE" and (animated(o) or auto and "ak_neuve" not in o):
            key(o, context.scene.frame_current)
            if T():
                T().redraw()
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _frame(scene, *_a):
    from .temps_lecture import clock
    from .blur import hour
    led, heures = None, {}                              # relire le temps des dossiers pour chaque calque prendrait, dans un long film, plus que le dessin
    for o in scene.objects:
        if o.type == "CURVE" and "ak_trace" in o:
            h = hour(scene, o)
            if h not in heures:
                heures[h] = clock(scene, h)
            sh = at(o, heures[h](o))
            if sh:
                put(o, sh)
                led = follow.led(scene) if led is None else led
                if o in led:
                    follow.ends(o)


class AK_OT_trace(bpy.types.Operator):
    "Afficher dans la timeline le tracé du calque et ceux de ses masques, pour les animer (M)"
    bl_idname = "nemo_kit.trace"
    bl_label = "Tracé"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        t = T()
        L = [o for o in family(t.picked_layers(context) or t.layers(context)) if o.type == "CURVE" and o.get("ak_calque")] if t else []
        if not L:
            return {"PASS_THROUGH"}
        on = all(PATH in t.shown(o) for o in L)
        for o in L:
            if "ak_trace" not in o:
                o["ak_trace"] = 0.0
            t.show(o, set(t.shown(o)) - {PATH} if on else set(t.shown(o)) | {PATH})
        t.redraw()
        return {"FINISHED"}


def register():
    bpy.utils.register_class(AK_OT_trace)
    bpy.app.handlers.frame_change_pre.append(_frame)


def unregister():
    if _frame in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(_frame)
    bpy.utils.unregister_class(AK_OT_trace)
