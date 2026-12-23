"""Contrôleur de poses : des clés deviennent des positions d'une manette (centre, droite, gauche, haut, bas) ou d'un curseur (autant de poses qu'on veut).
On anime ensuite la manette seule. Tout passe par des pilotes simples, sans Python : la lecture reste fluide. Rien n'est perdu, les clés de départ se retrouvent d'un clic."""
import json
import bpy
from bpy.props import EnumProperty, FloatProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from . import bench, exprs, layers, trace, traj
from .gfx import Pen
from .style import rgb
from .units import T, in_comp

KEY, HAND, KIND, SIDE = "ak_manette", "ak_manche", "ak_manette_genre", 1.0


def times(L):
    """Les instants où ces calques ont des clés, dans l'ordre"""
    return sorted({round(k.co.x, 2) for o in L for fc in T().curves_of(o) for k in fc.keyframe_points})


def _save(fc):
    return {"p": fc.data_path, "i": fc.array_index, "k": [[k.co.x, k.co.y, k.interpolation, k.easing, k.handle_left_type, *k.handle_left, k.handle_right_type, *k.handle_right, k.back, k.amplitude, k.period] for k in fc.keyframe_points]}


def _load(o, c):
    v = o.path_resolve(c["p"])
    many = hasattr(v, "__len__")
    o.keyframe_insert(c["p"], index=c["i"] if many else -1, frame=c["k"][0][0])
    fc = next(f for f in T().curves_for(o, c["p"]) if not many or f.array_index == c["i"])
    P = fc.keyframe_points
    while len(P):
        P.remove(P[0], fast=True)
    for k in c["k"]:
        P.insert(k[0], k[1], options={"FAST"})
    for q, k in zip(P, c["k"]):
        q.interpolation, q.easing, q.back, q.amplitude, q.period = k[2], k[3], *k[10:13]
        q.handle_left_type, q.handle_right_type = k[4], k[7]
        q.handle_left, q.handle_right = k[5:7], k[8:10]
    fc.update()


def _var(d, name, hand, ch):
    v = d.variables.new()
    v.name, v.type = name, "TRANSFORMS"
    v.targets[0].id, v.targets[0].transform_type, v.targets[0].transform_space = hand, ch, "LOCAL_SPACE"


def drive(owner, path, i, V, hand, kind):
    """Un pilote qui passe par les valeurs V selon la place du manche"""
    try:
        fc = owner.driver_add(path, i) if i is not None else owner.driver_add(path)
    except TypeError:
        fc = owner.driver_add(path)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    d = fc.driver
    if kind == "SLIDER":
        d.type = "SUM"
        _var(d, "x", hand, "LOC_X")
        P = fc.keyframe_points
        while len(P):
            P.remove(P[0], fast=True)
        for n, v in enumerate(V):
            P.insert(-SIDE + 2 * SIDE * n / (len(V) - 1), v, options={"FAST"}).interpolation = "LINEAR"
        fc.extrapolation = "CONSTANT"
        fc.update()
        return
    d.type, e, used = "SCRIPTED", f"{V[0]:.6g}", set()
    for v, s in zip(V[1:], ("max(x,0)", "max(-x,0)", "max(y,0)", "max(-y,0)")):
        if abs(v - V[0]) > 1e-7:
            e += f"{v - V[0]:+.6g}*{s}"
            used.add("x" if "x,0" in s else "y")
    for n in sorted(used):
        _var(d, n, hand, "LOC_" + n.upper())
    d.expression = e


def controller(context, kind, name, at):
    """Le cadre et son manche : deux nuls. Le manche va de -100 à 100 et ne sort pas du cadre"""
    base, hand = bpy.data.objects.new(name, None), bpy.data.objects.new(f"{name} · manche", None)
    base.empty_display_type, hand.empty_display_type = "PLAIN_AXES", "PLAIN_AXES"      # c'est _draw qui les montre
    base.empty_display_size, hand.empty_display_size = .01, .01
    layers.add_layer(context, base)
    layers.add_layer(context, hand)
    base.location = at
    base.scale = (.9, .9, .9) if kind == "JOY" else (1.2, .14, .14)
    hand.parent = base
    if kind == "SLIDER":
        hand.scale = (.14 / 1.2 * 5, 5, 5)
        hand.lock_location[1] = True
    c = hand.constraints.new("LIMIT_LOCATION")
    c.name, c.owner_space, c.use_transform_limit = "Cadre", "LOCAL", True
    y = SIDE if kind == "JOY" else 0
    for k, v in (("min_x", -SIDE), ("max_x", SIDE), ("min_y", -y), ("max_y", y)):
        setattr(c, k, v)
        setattr(c, "use_" + k, True)
    if kind == "SLIDER":
        hand.location.x = -SIDE
    hand.color = base.color = (1, .55, .1, 1)
    base[KIND], hand[KIND] = kind, kind
    return base, hand


def build(context, L, kind):
    """→ (manche, propriétés prises, [ce qui n'a pas pu l'être])"""
    s, X = context.scene, times(L)
    X = X[:5] if kind == "JOY" else X
    work, lost = [], []
    for o in L:
        for fc in list(T().curves_of(o)):
            p, i = fc.data_path, fc.array_index
            if exprs.on(o, p) or p == "location" and traj.KEY in o:
                lost.append(f"{o.name} : trajectoire courbe" if p == "location" else f"{o.name} : expression")
            elif p == trace.PATH and o.type == "CURVE":
                S = [trace.at(o, x) for x in X]
                shape = lambda q: [len(t) for t in q]
                if any(q is None or shape(q) != shape(S[0]) for q in S):
                    lost.append(f"{o.name} : tracés sans le même nombre de points")
                else:
                    work.append((o, fc, p, i, S))
            elif not p.startswith("pose") and fc.driver is None:
                work.append((o, fc, p, i, [fc.evaluate(x) for x in X]))
    if not work:
        return None, 0, lost
    W, H = s.render.resolution_x / 200, s.render.resolution_y / 200
    n = 1
    base_name = "Manette" if kind == "JOY" else "Curseur"
    while f"{base_name} {n}" in bpy.data.objects:
        n += 1
    base, hand = controller(context, kind, f"{base_name} {n}", (W - 1.4, -H + 1.4 if kind == "JOY" else -H + .5, 0))
    keep = {}
    for o, fc, p, i, V in work:
        keep.setdefault(o, {"k": [], "t": trace.poses(o) if o.type == "CURVE" else None})["k"].append(_save(fc))
    for o, fc, p, i, V in work:
        many = p != trace.PATH and hasattr(o.path_resolve(p), "__len__")
        T_remove(o, fc)
        if p == trace.PATH:
            _path(o, V, hand, kind)
        elif max(V) - min(V) < 1e-7:
            v = o.path_resolve(p)
            if many:
                v[i] = V[0]
            else:
                _set(o, p, V[0])
        else:
            drive(o, p, i if many else None, V, hand, kind)
    for o, d in keep.items():
        o[KEY], o[HAND] = json.dumps(d), hand
        o.update_tag()
    return hand, len(work), lost


def T_remove(o, fc):
    """Enlève cette courbe de l'action du calque"""
    from bpy_extras import anim_utils
    a = o.animation_data
    bag = anim_utils.action_get_channelbag_for_slot(a.action, a.action_slot)
    bag.fcurves.remove(fc)


def _set(o, p, v):
    if p.startswith('["'):
        o[p[2:-2]] = v
    else:
        head, _, tail = p.rpartition(".")
        setattr(o.path_resolve(head) if head else o, tail, v)


def _path(o, S, hand, kind):
    """Chaque coordonnée du tracé qui change d'une pose à l'autre reçoit son pilote"""
    trace.put(o, S[0])
    for s, sp in enumerate(S[0]):
        for n in range(len(sp) - 1):
            q = o.data.splines[s].bezier_points[n]
            q.handle_left_type = q.handle_right_type = "FREE"
            for c in range(6):
                V = [P[s][n + 1][c + 1] for P in S]
                if max(V) - min(V) > 1e-6:
                    drive(o.data, f"splines[{s}].bezier_points[{n}]." + ("co", "handle_left", "handle_right")[c // 2], c % 2, V, hand, kind)


def _undrive(o):
    """→ [(porteur, chemin, rang)] des pilotes de la manette, enlevés, et leur dernière valeur gardée"""
    hand, out = o.get(HAND), []
    for w in (o, o.data):
        for fc in list(w.animation_data.drivers) if w and w.animation_data else ():
            if any(t.id == hand for v in fc.driver.variables for t in v.targets):
                out.append((w, fc.data_path, fc.array_index))
    return out


def release(context, o, bake):
    """Rend ses clés au calque, ou garde le mouvement joué par la manette en vraies clés"""
    D, s, d = _undrive(o), context.scene, json.loads(o[KEY])
    a, b = s.frame_start, s.frame_end
    R = {}
    if bake:
        now = s.frame_current
        R, P = {q: [] for q in D if q[0] is o}, []
        for f in range(a, b + 1):
            s.frame_set(f)
            for q in R:
                v = o.path_resolve(q[1])
                R[q].append(v[q[2]] if hasattr(v, "__len__") else v)
            if d["t"] is not None:
                P.append(trace.flat(o))
        s.frame_set(now)
    for w, p, i in D:
        w.driver_remove(p, i) if hasattr(w.path_resolve(p), "__len__") else w.driver_remove(p)
    del o[KEY], o[HAND]
    if not bake:
        for c in d["k"]:
            if c["p"] == trace.PATH:
                o["ak_poses"] = json.dumps(d["t"])
            _load(o, c)
        s.frame_set(s.frame_current)
        return
    X = list(range(a, b + 1))
    for (_w, p, i), V in R.items():
        tol = .003 if p == "location" else .002 if "euler" in p or p == "scale" else max(1e-4, (max(V) - min(V)) * .003)
        bench.write(o, p, i, bench.fit(X, V, tol, bench.breaks(V, tol)))
    if P and any(q != P[0] for q in P):                 # le tracé : une pose par changement de direction
        import numpy as np
        A = np.array([[c for sp in q for p in sp[1:] for c in p[1:]] for q in P])
        cuts, todo = {0, len(X) - 1}, [(0, len(X) - 1)]
        while todo:
            u, v = todo.pop()
            if v - u > 1:
                t = np.linspace(0, 1, v - u + 1)[:, None]
                e = np.abs(A[u:v + 1] - (A[u] * (1 - t) + A[v] * t)).max(1)
                if e.max() > .01:
                    k = u + int(np.clip(e.argmax(), 1, v - u - 1))
                    cuts.add(k)
                    todo += [(u, k), (k, v)]
        o["ak_poses"] = "{}"
        for k in sorted(cuts):
            trace.put(o, P[k])
            trace.key(o, X[k])
        for q in trace.curve(o).keyframe_points:
            q.interpolation = "LINEAR"
    s.frame_set(s.frame_current)


class AK_OT_poses(bench.Op, bpy.types.Operator):
    "Transformer les clés des calques sélectionnés en poses"
    bl_idname = "nemo_kit.poses"
    bl_label = "Contrôleur de poses"
    kind: EnumProperty(items=[("JOY", "Manette", "Les cinq premiers instants qui ont des clés deviennent : centre, droite, gauche, haut, bas. Le manche mélange les poses"), ("SLIDER", "Curseur", "Chaque instant qui a des clés devient un cran du curseur, de gauche à droite")])

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["kind"].enum_items[p.kind].description

    def execute(self, context):
        L = [o for o in bench.picked(context) if KIND not in o]
        X = times(L)
        need = 5 if self.kind == "JOY" else 2
        if len(X) < need:
            return self.no(f"Il faut des clés à cinq instants : centre, droite, gauche, haut, bas. Il y en a {len(X)}" if self.kind == "JOY" else "Il faut des clés à deux instants au moins : une pose par instant")
        if self.kind == "SLIDER" and len(X) > 40:
            return self.no(f"{len(X)} instants avec des clés : 40 poses au plus")
        if any(KEY in o for o in L):
            return self.no("Un de ces calques suit déjà une manette : le libérer d'abord")
        hand, n, lost = build(context, L, self.kind)
        if hand is None:
            return self.no("Aucune clé utilisable. " + " ; ".join(lost[:3]))
        T().pick(context, [hand])
        context.view_layer.update()
        bench.redraw()
        self.report({"WARNING"} if lost else {"INFO"}, f"{n} propriétés suivent le manche" + (f". Laissé de côté : {' ; '.join(sorted(set(lost))[:3])}" if lost else ""))
        return {"FINISHED"}


class AK_OT_poses_free(bench.Op, bpy.types.Operator):
    "Libérer les calques de leur manette"
    bl_idname = "nemo_kit.poses_free"
    bl_label = "Libérer de la manette"
    do: EnumProperty(items=[("KEYS", "Retrouver les poses", "Les calques reprennent leurs clés de départ, pour changer une pose puis refaire la manette"), ("BAKE", "Convertir en clés", "Le mouvement donné par la manette devient de vraies clés, sur toute la compo")])

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    def execute(self, context):
        S = set(bench.picked(context, True))
        H = {o for o in S if KIND in o} | {c for o in S if KIND in o for c in o.children}
        L = [o for o in context.scene.objects if o and KEY in o and (o in S or o.get(HAND) in H)]
        if not L:
            return self.no("Sélectionner la manette, ou les calques qui la suivent")
        hands = {o[HAND] for o in L}
        for o in L:
            release(context, o, self.do == "BAKE")
        for h in hands:
            if h and not any(o.get(HAND) == h for o in bpy.data.objects):
                base = h.parent
                bpy.data.objects.remove(h)
                if base and KIND in base:
                    bpy.data.objects.remove(base)
        T().pick(context, L)
        bench.redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- la manette dans la compo : on tire le manche à la souris
_handle, _grab = None, [None]


def handles(context):
    """[(cadre, manche)] visibles"""
    if context.mode != "OBJECT" or not in_comp(context.scene) or context.scene.ak_2d or not T() or not context.space_data.overlay.show_overlays:
        return []
    return [(h.parent, h) for h in context.scene.objects if h.type == "EMPTY" and KIND in h and h.parent and KIND in h.parent and h.parent.visible_get() and h.visible_get()]


def spot(h):
    """Le manche dans son cadre, tel que Blender le borne"""
    y = SIDE if h[KIND] == "JOY" else 0
    return max(-SIDE, min(SIDE, h.location.x)), max(-y, min(y, h.location.y))


def hit(context, mx, my):
    m, best = Vector((mx, my)), None
    for b, h in handles(context):
        if h.hide_select:
            continue
        p = location_3d_to_region_2d(context.region, context.region_data, b.matrix_world @ Vector((*spot(h), 0)))
        d = (p - m).length if p else 1e9
        if d < 14 * T().px(1) and (best is None or d < best[0]):
            best = d, h
    return best[1] if best else None


class AK_OT_poses_drag(bpy.types.Operator):
    "Tirer la manette. Maj : un seul axe. Double-clic : retour au centre"
    bl_idname = "nemo_kit.poses_drag"
    bl_label = "Tirer la manette"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        h = hit(context, event.mouse_region_x, event.mouse_region_y) if context.region_data and context.region.type == "WINDOW" else None
        if h is None:
            return {"PASS_THROUGH"}
        T().pick(context, [h])
        self.hand, self.was = h.name, spot(h)
        if event.value == "DOUBLE_CLICK":
            h.location.xy = (0, 0) if h[KIND] == "JOY" else (-SIDE, 0)
            return self.done(context, h)
        self.at = self.local(context, event, h)
        _grab[0] = h.name
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def local(self, context, event, h):
        """Point sous la souris, dans le cadre"""
        a, c, m = (event.mouse_region_x, event.mouse_region_y), (context.region, context.region_data), h.parent.matrix_world.inverted_safe()
        p, d = m @ region_2d_to_origin_3d(*c, a), m.to_3x3() @ region_2d_to_vector_3d(*c, a)
        return p + d * (-p.z / d.z) if abs(d.z) > 1e-6 else p

    def done(self, context, h):
        _grab[0] = None
        T().key_if_animated(context, h, "location", None)
        bench.redraw()
        return {"FINISHED"}

    def modal(self, context, event):
        h = bpy.data.objects.get(self.hand)
        if h is None or h.parent is None:
            _grab[0] = None
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            d = self.local(context, event, h) - self.at
            if event.shift:
                d = Vector((d.x, 0, 0)) if abs(d.x) > abs(d.y) else Vector((0, d.y, 0))
            y = SIDE if h[KIND] == "JOY" else 0
            h.location.x, h.location.y = max(-SIDE, min(SIDE, self.was[0] + d.x)), max(-y, min(y, self.was[1] + d.y))
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            return self.done(context, h)
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            h.location.xy, _grab[0] = self.was, None
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class AK_GT_poses(bpy.types.Gizmo):
    """Zone sensible, sans dessin"""
    bl_idname = "AK_GT_poses"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        try:
            return 0 if hit(context, *location) else -1
        except (ReferenceError, AttributeError):
            return -1


class AK_GGT_poses(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_poses"
    bl_label = "Manettes de poses"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and bool(handles(context))

    @classmethod
    def setup_keymap(cls, keyconfig):
        km = keyconfig.keymaps.new(name="Nemo Kit : manettes de poses", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        km.keymap_items.new("nemo_kit.poses_drag", "LEFTMOUSE", "DOUBLE_CLICK")
        return km

    def setup(self, context):
        self.gizmos.new("AK_GT_poses").target_set_operator("nemo_kit.poses_drag")


def _draw():
    c = bpy.context
    try:
        if c.region_data is None:
            return
        p, u, white, dark, blue = Pen(), T().px, rgb("FFFFFF"), rgb("10141C"), rgb("3D6BFF")
        for b, h in handles(c):
            at = lambda x, y: location_3d_to_region_2d(c.region, c.region_data, b.matrix_world @ Vector((x, y, 0)))
            joy, k = h[KIND] == "JOY", at(*spot(h))
            Q = [at(*q) for q in (((-1, -1), (1, -1), (1, 1), (-1, 1)) if joy else ((-1, 0), (1, 0)))]
            if k is None or None in Q:
                continue
            on = _grab[0] == h.name or h.select_get() or b.select_get()
            if joy:
                p.line(Q + Q[:1], dark[:3] + (.6,), u(3.5))
                p.line(Q + Q[:1], (blue if on else white)[:3] + (.95,), u(1.3))
                for d in (((-1, 0), (1, 0)), ((0, -1), (0, 1))):
                    p.line([at(*q) for q in d], white[:3] + (.3,), u(1))
            else:
                p.line(Q, dark[:3] + (.6,), u(6))
                p.line(Q, (blue if on else white)[:3] + (.95,), u(2.5))
            p.dot(k.x, k.y, u(8), blue if on else white, dark, u(1.5))
        p.flush()
    except (ReferenceError, AttributeError):
        pass


def _field(i, name):
    """Un axe du manche dans le volet, de -100 à 100 ; l'écrire pose une clé si le chronomètre est allumé"""
    def put(o, v):
        o.location[i] = v / 100
        if T():
            T().key_if_animated(bpy.context, o, "location", None)
    return FloatProperty(name=name, get=lambda o: o.location[i] * 100, set=put, soft_min=-100, soft_max=100, precision=0, step=100, options=set())


class Pane(bench.Pane):
    bl_label = "Contrôleur de poses"

    def draw(self, context):
        l, L = self.layout, context.selected_objects
        c = l.column(align=True)
        if any(KEY in o or KIND in o for o in L):
            h = next((o[HAND] if KEY in o else o for o in L if KEY in o or KIND in o), None)
            h = next((q for q in h.children if KIND in q), h) if h else None
            if h:
                c.use_property_split = True
                c.prop(h, "ak_manche_x", text="Manche X" if h[KIND] == "JOY" else "Curseur")
                if h[KIND] == "JOY":
                    c.prop(h, "ak_manche_y", text="Y")
            r = l.row(align=True)
            for k, n, i in (("KEYS", "Retrouver les poses", "LOOP_BACK"), ("BAKE", "Convertir en clés", "KEYFRAME_HLT")):
                r.operator("nemo_kit.poses_free", text=n, icon=i).do = k
            return
        c.label(text="Une clé par pose, à la suite :")
        c.label(text="centre, droite, gauche, haut, bas")
        r = l.row(align=True)
        r.scale_y = 1.25
        r.operator("nemo_kit.poses", text="Manette").kind = "JOY"
        r.operator("nemo_kit.poses", text="Curseur").kind = "SLIDER"


FIND = [("Manette de poses", "Joystick, Joysticks 'n Sliders, contrôleur de visage, face rig", "nemo_kit.poses", {"kind": "JOY"}, 0), ("Curseur de poses", "Slider control, sélecteur de poses, morph", "nemo_kit.poses", {"kind": "SLIDER"}, 0),
        ("Manette : retrouver les poses", "Unbind joystick", "nemo_kit.poses_free", {"do": "KEYS"}, 0), ("Manette : convertir en clés", "Bake joystick", "nemo_kit.poses_free", {"do": "BAKE"}, 0)]
classes = (AK_OT_poses, AK_OT_poses_free, AK_OT_poses_drag, AK_GT_poses, AK_GGT_poses)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.ak_manche_x, bpy.types.Object.ak_manche_y = _field(0, "Manche X"), _field(1, "Manche Y")
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    del bpy.types.Object.ak_manche_x, bpy.types.Object.ak_manche_y
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
