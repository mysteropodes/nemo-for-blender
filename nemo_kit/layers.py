"""Créer et ranger des calques. L'ordre de la timeline AE pilote l'empilement à l'image."""
import bpy
from bpy.props import EnumProperty, FloatVectorProperty
from mathutils import Vector
from . import ancre, cadres, hors_saisie, parents_commandes, parents_lus, reperes
from .aplats import color_source, flat_material
from .comp import deepen, size_units
from .empile import add_layer, sync_stack
from .reperes import T


def make_gradient(m, a, b):
    """Remplace la couleur unie par un dégradé vertical réglable (rampe dans le panneau)"""
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc, sx, ramp = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB"))
    ramp.name = ramp.label = "Dégradé"
    for i, n in enumerate((tc, sx, ramp)):
        n.location = (p.location.x - 900 + i * 200, p.location.y + 450)
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*b, 1), (*a, 1)
    nt.links.new(tc.outputs["UV"], sx.inputs[0])
    nt.links.new(sx.outputs["Y"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], p.inputs["Emission Color"])


def _tick():
    try:
        if not bpy.app.is_job_running("RENDER"):
            from . import dossier_ouvert, mattes, precomp, sound
            for w in bpy.context.window_manager.windows:
                if w.scene.get("ak_compo") and not reperes.gesture() and bpy.context.mode == "OBJECT" and dossier_ouvert.adopt(w.scene) | precomp.settle(w.scene) | mattes.settle(w.scene):
                    reperes.T().refresh_visibility(w.scene)
                sync_stack(w.scene)
                if w.scene.get("ak_compo"):
                    sound.settle(w.scene)
    except Exception:
        pass            # pendant un chargement de fichier, on réessaie au prochain passage
    return 0.4


def plane_mesh(name, w, h):
    me = bpy.data.meshes.new(name)
    x, y = w / 2, h / 2
    me.from_pydata([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    me.update()
    return me


def shape_curve(name, kind, size):
    """Tracé de Bézier plein, modifiable point par point (Tab), comme un calque de forme."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode, cu.resolution_u = "2D", "BOTH", 24
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(3)
    sp.use_cyclic_u = True
    r = size / 2
    if kind == "ELLIPSE":
        k = r * 0.5522847498
        pts = [((r, 0), (r, -k), (r, k)), ((0, r), (k, r), (-k, r)),
               ((-r, 0), (-r, k), (-r, -k)), ((0, -r), (-k, -r), (k, -r))]
    else:
        pts = [((x, y),) * 3 for x, y in ((r, r), (-r, r), (-r, -r), (r, -r))]
    for p, (co, hl, hr) in zip(sp.bezier_points, pts):
        p.handle_left_type = p.handle_right_type = "ALIGNED" if kind == "ELLIPSE" else "VECTOR"
        p.co, p.handle_left, p.handle_right = (*co, 0), (*hl, 0), (*hr, 0)
        p.radius = 0                                    # sinon Blender agrandit le cadre du calque de 100 px
    return cu


class AK_OT_group(bpy.types.Operator):
    "Range les calques sélectionnés dans un dossier de la timeline et les attache à un nul commun"
    bl_idname = "nemo_kit.group"
    bl_label = "Regrouper (précomposer)"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and bool(context.selected_objects)

    def execute(self, context):
        objs = list(context.selected_objects)
        coll = bpy.data.collections.new("Précomp")
        coll["ak_dossier"] = 1
        context.scene.collection.children.link(coll)
        null = bpy.data.objects.new(coll.name + " – contrôle", None)
        null.empty_display_type, null.empty_display_size = "CUBE", 0.5
        coll.objects.link(null)
        c = sum((ancre.world(o) for o in objs), Vector()) / len(objs)
        null.location = (c.x, c.y, 0)
        if hasattr(null, "ak_ordre"):
            null.ak_ordre = min(o.ak_ordre for o in objs) - 1
        context.view_layer.update()
        for o in objs:
            for old in list(o.users_collection):
                old.objects.unlink(o)
            coll.objects.link(o)
            if parents_lus.on(o):           # il garde ses parents
                parents_commandes.add(o, null) if not any(p in objs for p in parents_lus.ups(o)) else None
            elif o.parent not in objs:      # une hiérarchie interne reste telle quelle
                if o.parent:
                    m = ancre.mat(o)
                    o.parent = null
                    o.matrix_parent_inverse = null.matrix_world.inverted()
                    context.view_layer.update()
                    o.matrix_world = m
                else:
                    o.parent = null
                    o.matrix_parent_inverse = null.matrix_world.inverted()
            o.select_set(False)
        null.select_set(True)
        context.view_layer.objects.active = null
        return {"FINISHED"}


@hors_saisie.finit()
class AK_OT_arrange(bpy.types.Operator):
    "Placer les calques sélectionnés"
    bl_idname = "nemo_kit.arrange"
    bl_label = "Placer"
    bl_options = {"REGISTER", "UNDO"}
    action: EnumProperty(name="Action", items=[
        ("CENTER", "Centrer dans la compo", ""), ("FIT", "Ajuster à la compo", "Remplit le cadre sans déformer"), ("FITW", "Ajuster à la largeur", ""), ("FITH", "Ajuster à la hauteur", ""),
        ("ANCHOR", "Point d'ancrage au centre", "Ramène le pivot au centre du calque")])

    @classmethod
    def poll(cls, context):
        return hors_saisie.libre(context) and bool(context.selected_objects)

    def execute(self, context):
        if self.action == "ANCHOR":
            from . import dossier, precomp
            dirs = [o for o in context.selected_objects if dossier.is_ctl(o)]
            for k in dirs:
                precomp.center(k)
            rest = [o for o in context.selected_objects if o not in dirs]
            from . import anchor, pivot_place
            for o in rest:
                if pivot_place.able(o):
                    anchor.move(o, pivot_place.spot(o, "MC"))
            return {"FINISHED"}
        w, h = size_units(context.scene)
        for o in context.selected_objects:
            if o.type == "CAMERA":
                continue
            at = Vector()
            if self.action in {"FIT", "FITW", "FITH"} and (o.type != "EMPTY" or "ak_ctl" in o):
                xs, ys = zip(*((c[0], c[1]) for c in cadres.box(o)))
                bw, bh = max(xs) - min(xs), max(ys) - min(ys)
                if bw > 1e-6 and bh > 1e-6:
                    k = {"FIT": max(w / bw, h / bh), "FITW": w / bw, "FITH": h / bh}[self.action]
                    o.scale = (k, k, o.scale.z)
                    T().key_if_animated(context, o, "scale", None)
                    turn = o.rotation_euler.to_matrix() if o.rotation_mode != "QUATERNION" else o.rotation_quaternion.to_matrix()
                    at = turn @ Vector(((max(xs) + min(xs)) / 2 * k, (max(ys) + min(ys)) / 2 * k, 0))      # c'est le milieu du calque qui va au milieu, pas son ancrage
            o.location.x, o.location.y = -at.x, -at.y
            T().key_if_animated(context, o, "location", None)
        return {"FINISHED"}


def en_3d(o):
    """Peut-il passer en 3D ? Un calque, un nul ou un dossier entier"""
    return bool(o.get("ak_calque") or o.type == "EMPTY" or "ak_ctl" in o)


def set_3d(scene, objs, on, rang=False):
    """rang : garder sa place dans la pile, pour que rien ne bouge à l'image. → vrai si la compo vient de passer en perspective : sans elle, un calque tourné serait seulement écrasé et sa profondeur ne se verrait pas"""
    for o in objs:
        if on:
            o["ak_3d"] = reperes.RANG if rang else True
            o.delta_location.z = 0
        elif "ak_3d" in o:
            del o["ak_3d"]
    sync_stack(scene)
    return on and deepen(scene)


class AK_OT_layer_3d(bpy.types.Operator):
    "Calque 3D : il se tourne en X, Y et Z et s'éloigne ou s'approche. À la même profondeur, l'ordre de la timeline décide"
    bl_idname = "nemo_kit.layer_3d"
    bl_label = "Calque 3D"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return any(en_3d(o) for o in context.selected_objects)

    def execute(self, context):
        objs = [o for o in context.selected_objects if en_3d(o)]
        if set_3d(context.scene, objs, not objs[0].get("ak_3d"), True):
            self.report({"INFO"}, "La compo passe en 3D, avec une caméra")
        return {"FINISHED"}


classes = (AK_OT_group, AK_OT_arrange, AK_OT_layer_3d)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        bpy.app.timers.register(_tick, first_interval=1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
