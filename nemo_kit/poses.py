"""Contrôleur de poses : des clés deviennent des positions d'une manette (centre, droite, gauche, haut, bas) ou d'un curseur (autant de poses qu'on veut).
La manette peut aussi être créée vide, puis associée aux clés choisies dans la timeline, d'un ou de plusieurs calques. On anime ensuite la manette seule. Tout passe par des pilotes simples, sans Python : la lecture reste fluide. Rien n'est perdu, les clés de départ se retrouvent d'un clic."""
import bpy
from bpy.props import EnumProperty, FloatProperty, StringProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from . import bench, poses_os
from .gfx import Pen
from .poses_faites import FREE, HAND, KIND, SIDE, build, chosen, release, ties
from .reperes import T, in_comp
from .style import rgb

NEED = "centre, droite, gauche, haut, bas"


def stick(context):
    """Le manche de la manette choisie"""
    for o in bench.picked(context, True):
        if KIND in o:
            return o if o.parent and KIND in o.parent else next((h for h in o.children if KIND in h), None)
    return None


def followers(context, hand):
    return [o for o in context.scene.objects if any(o.get(HAND + t) == hand for t in ties(o))]


class AK_OT_poses(bench.Op, bpy.types.Operator):
    "Transformer en poses les clés choisies dans la timeline, ou toutes celles des calques sélectionnés"
    bl_idname = "nemo_kit.poses"
    bl_label = "Contrôleur de poses"
    kind: EnumProperty(items=[("JOY", "Manette", "Cinq instants, dans l'ordre, deviennent : centre, droite, gauche, haut, bas. Le manche mélange les poses. Les clés choisies dans la timeline, sinon toutes celles des calques choisis"), ("SLIDER", "Curseur", "Chaque instant devient un cran du curseur, de gauche à droite. Les clés choisies dans la timeline, sinon toutes celles des calques choisis"), ("LINK", "Associer aux clés choisies", "La manette choisie mène les propriétés dont les clés sont choisies dans la timeline, sur un ou plusieurs calques")])
    hand: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _c, p):
        return p.bl_rna.properties["kind"].enum_items[p.kind].description

    def execute(self, context):
        hand, kind = bpy.data.objects.get(self.hand) if self.hand else stick(context), self.kind
        if kind == "LINK":
            if hand is None:
                M = [h for h in context.scene.objects if KIND in h and h.parent and KIND in h.parent]
                if len(M) != 1:
                    return self.no("Choisir aussi la manette, avec les clés" if M else "Pas encore de manette : Calque, Nouveau, Manette ou Curseur")
                hand = M[0]
            kind = hand[KIND]
        elif hand and (hand[KIND] != kind or followers(context, hand)):
            hand = None                                 # un bouton « Manette » en fait une neuve, sauf si une vide attend
        L, X, P = chosen(context)
        n = len(X)
        if not L and not P:
            return self.no("Choisir dans la timeline les clés à associer")
        if kind == "JOY" and n < 5:
            return self.no(f"Une manette demande cinq instants : {NEED}. Ici : {n}")
        if n < 2:
            return self.no("Un curseur demande au moins deux instants avec des clés : une pose par instant")
        if kind == "SLIDER" and n > 40:
            return self.no(f"{n} instants avec des clés : 40 poses au plus")
        more = f". Les cinq premiers instants sur {n} : {NEED}" if kind == "JOY" and P and n > 5 else ""
        hand, n, lost = build(context, L, kind, X, P, hand)
        if hand is None:
            return self.no("Aucune clé utilisable. " + " ; ".join(lost[:3]))
        T().pick(context, [hand])
        context.view_layer.update()
        bench.redraw()
        self.report({"WARNING"} if lost else {"INFO"}, f"{n} propriétés suivent {hand.parent.name}" + more + (f". Laissé de côté : {' ; '.join(sorted(set(lost))[:3])}" if lost else ""))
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
        D = [(o, t) for o in context.scene.objects for t in ties(o) if o in S or o.get(HAND + t) in H]
        if not D:
            return self.no("Sélectionner la manette, ou les calques qui la suivent")
        L, hands = list(dict.fromkeys(o for o, _t in D)), {o.get(HAND + t) for o, t in D}
        for o, t in D:
            release(context, o, self.do == "BAKE", t)
        for h in hands:
            if h and not any(o.get(HAND + t) == h for o in bpy.data.objects for t in ties(o)):
                base = h.parent
                if base and FREE in base or self.do == "KEYS" and T().curves_of(h):
                    continue                            # faite à la main, ou déjà animée : elle attend d'autres clés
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


class AK_OT_poses_drag(bench.Op, bpy.types.Operator):
    "Tirer la manette. Maj : un seul axe. Double-clic : retour au centre"
    bl_idname = "nemo_kit.poses_drag"
    bl_label = "Tirer la manette"
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, context, event):
        h = hit(context, event.mouse_region_x, event.mouse_region_y) if context.region_data and context.region.type == "WINDOW" else None
        if h is None:
            return {"PASS_THROUGH"}
        T().pick(context, [h])
        if poses_os.suit(h):
            return self.no("Ce curseur suit un os : tourner l'os, ou ne plus le suivre")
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
        g = self.gizmos.new("AK_GT_poses")
        g.use_tooltip = False
        g.target_set_operator("nemo_kit.poses_drag")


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


def elsewhere(l, context, but=None):
    """Les autres manettes de la compo, à qui donner les clés choisies"""
    H = [h for h in context.scene.objects if KIND in h and h != but and h.parent and KIND in h.parent]
    if not H or not any(KIND not in o for o in context.selected_objects):
        return
    c = l.column(align=True)
    c.label(text="Associer les clés choisies à")
    g = c.grid_flow(columns=2, even_columns=True, align=True)
    for h in sorted(H, key=lambda h: h.name)[:12]:
        b = g.operator("nemo_kit.poses", text=h.parent.name, icon="LINKED", translate=False)
        b.kind, b.hand = "LINK", h.name


class Pane(bench.Pane):
    bl_label = "Contrôleur de poses"

    def draw(self, context):
        l, L = self.layout, [o for o in context.selected_objects if o]
        c, h = l.column(align=True), stick(context)
        tied = [(o, t) for o in L for t in ties(o)]
        h = h or next((o.get(HAND + t) for o, t in tied), None)
        if h or tied:
            if h:
                F = followers(context, h)
                r = c.row(align=True)
                r.label(text=h.parent.name if h.parent else h.name, icon="EMPTY_ARROWS", translate=False)
                r.label(text=f"{len(F)} calque{'s' if len(F) > 1 else ''}" if F else "Libre")
                c.use_property_split = True
                q = c.column()
                q.enabled = not poses_os.suit(h)
                q.prop(h, "ak_manche_x", text="Manche X" if h[KIND] == "JOY" else "Curseur")
                if h[KIND] == "JOY":
                    c.prop(h, "ak_manche_y", text="Y")
                poses_os.volet(l, h)
                b = l.operator("nemo_kit.poses", text="Associer aux clés choisies", icon="LINKED")
                b.kind, b.hand = "LINK", h.name
                if not F:
                    w = l.column(align=True)
                    w.label(text="Une clé par pose, dans l'ordre :")
                    for t in ("centre, droite, gauche,", "haut, bas") if h[KIND] == "JOY" else ("de gauche à droite", ):
                        w.label(text=t)
                    return
            elsewhere(l, context, h)
            r = l.column(align=True)
            for k, n, i in (("KEYS", "Retrouver les poses", "LOOP_BACK"), ("BAKE", "Convertir en clés", "KEYFRAME_HLT")):
                r.operator("nemo_kit.poses_free", text=n, icon=i).do = k
            return
        c.label(text="Une clé par pose, dans l'ordre :")
        c.label(text="centre, droite, gauche,")
        c.label(text="haut, bas")
        r = l.row(align=True)
        r.scale_y = 1.25
        r.operator("nemo_kit.poses", text="Manette").kind = "JOY"
        r.operator("nemo_kit.poses", text="Curseur").kind = "SLIDER"
        l.operator("nemo_kit.poses_os", icon="BONE_DATA")
        elsewhere(l, context)


FIND = [("Nouvelle manette", "New Joystick, manette vide, contrôleur", "nemo_kit.add_layer", {"kind": "JOY"}, 0), ("Nouveau curseur", "New Slider, curseur vide, contrôleur", "nemo_kit.add_layer", {"kind": "SLIDER"}, 0), ("Associer la manette aux clés choisies", "Bind joystick, link, map to selected keyframes, lier", "nemo_kit.poses", {"kind": "LINK"}, 0),
        ("Manette de poses", "Joystick, contrôleur de visage, face rig", "nemo_kit.poses", {"kind": "JOY"}, 0), ("Curseur de poses", "Slider control, sélecteur de poses, morph", "nemo_kit.poses", {"kind": "SLIDER"}, 0),
        ("Manette : retrouver les poses", "Unbind joystick", "nemo_kit.poses_free", {"do": "KEYS"}, 0), ("Manette : convertir en clés", "Bake joystick", "nemo_kit.poses_free", {"do": "BAKE"}, 0), *poses_os.FIND]
classes = (AK_OT_poses, AK_OT_poses_free, AK_OT_poses_drag, AK_GT_poses, AK_GGT_poses, *poses_os.classes)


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
