"""Dessiner dans l'espace : un calque de dessin dont les traits ont leur vraie place en 3D, un plan qui dit où va la main, et des volumes pour se guider.
Le trait devient un tube de couleur unie : il garde la même épaisseur de tous les côtés et passe derrière ce qui est devant lui."""
import math
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatVectorProperty, PointerProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Euler, Matrix, Vector
from . import bucket, fx_geo, paint
from .comp import PX, place_camera
from .empile import add_layer
from .reperes import T, in_comp

MARK, GUIDE, MOD = "ak_espace", "ak_guide", "Encre en volume"
PLANS = [("FACE", "Face", "Le plan de la compo, face à la caméra"), ("SIDE", "Côté", "Un plan debout, vu de profil"), ("FLOOR", "Sol", "Un plan couché"), ("VIEW", "Vue", "Toujours face à toi, même quand tu tournes"),
         ("SHAPES", "Sur les formes", "Le trait se pose sur les objets et les volumes guides")]
TURN = {"FACE": (0, 0, 0), "SIDE": (0, math.pi / 2, 0), "FLOOR": (-math.pi / 2, 0, 0)}
FORMS = [("BOX", "Boîte"), ("TUBE", "Cylindre"), ("BALL", "Sphère"), ("WALL", "Mur")]


def active(context):
    o = context.object
    return bool(o is not None and o.type == "GREASEPENCIL" and o.get(MARK))


def _kind(self, _context):
    if self.kind in TURN:
        self.rot = TURN[self.kind]


def _shown(self, context):
    for o in forms(context.scene):
        o.hide_set(not self.forms)


class Espace(bpy.types.PropertyGroup):
    kind: EnumProperty(name="Plan de dessin", items=PLANS, default="FACE", update=_kind)
    loc: FloatVectorProperty(name="Place du plan", subtype="TRANSLATION")
    rot: FloatVectorProperty(name="Inclinaison du plan", subtype="EULER")
    snap: BoolProperty(name="Partir d'un trait", description="Commencer près d'un trait déjà posé reprend sa profondeur", default=True)
    grid: BoolProperty(name="Grille du plan", description="Montrer où la main va dessiner", default=True)
    forms: BoolProperty(name="Volumes guides", description="Montrer les volumes. Ils n'apparaissent jamais au rendu", default=True, update=_shown)


# ---------------------------------------------------------------- le plan
def plane(context, at=None):
    """Le plan de dessin : son origine, et ses deux directions"""
    e = context.scene.ak_espace
    rot = context.region_data.view_rotation.to_matrix() if e.kind in ("VIEW", "SHAPES") else Euler(e.rot).to_matrix()
    return Matrix.Translation(Vector(at if at is not None else e.loc)) @ rot.to_4x4()


def ray(context, x, y):
    r, r3 = context.region, context.region_data
    return region_2d_to_origin_3d(r, r3, (x, y)), region_2d_to_vector_3d(r, r3, (x, y)).normalized()


def edge_on(context, m):
    """Le plan se voit-il presque par la tranche ? On n'y dessinerait que des lignes folles"""
    d = context.region_data.view_rotation @ Vector((0, 0, -1))
    return abs(d @ m.col[2].xyz) < .09


def meet(m, a, d):
    """Où ce rayon perce le plan"""
    n = m.col[2].xyz
    k = d @ n
    return a + d * ((m.translation - a) @ n / k) if abs(k) > 1e-5 else None


def on_forms(context, a, d, deps=None):
    """Le premier objet touché par le rayon → (point, direction de la surface), sans compter les dessins"""
    deps, a = deps or context.evaluated_depsgraph_get(), Vector(a)
    for _ in range(400):                                # les dessins déjà posés devant ne comptent pas
        good, p, n, _i, o, _m = context.scene.ray_cast(deps, a, d)
        if not good:
            return None
        if o.type in {"MESH", "CURVE", "FONT", "SURFACE", "META"} and not o.original.get(MARK):
            return p, n if n @ d < 0 else -n
        a = p + d * 1e-3
    return None


def near_stroke(context, x, y, reach=14):
    """Le point de trait posé sous la souris, dans l'espace"""
    o, best = context.object, (reach * T().ui_scale(), None)
    for lay in o.data.layers:
        dr = None if lay.hide else bucket.shown(lay, context.scene.frame_current)
        at = dr.attributes.get("position") if dr else None
        if not at or not len(at.data):
            continue
        P = np.empty(len(at.data) * 3, np.float32)
        at.data.foreach_get("vector", P)
        P = np.c_[P.reshape(-1, 3), np.ones(len(at.data))]
        m = np.array(context.region_data.perspective_matrix @ o.matrix_world @ lay.matrix_local)
        q = P @ m.T
        front = q[:, 3] > 1e-6
        w = np.where(front, q[:, 3], 1)
        s = np.c_[(q[:, 0] / w + 1) / 2 * context.region.width, (q[:, 1] / w + 1) / 2 * context.region.height]
        d = np.where(front, np.hypot(s[:, 0] - x, s[:, 1] - y), 1e9)
        i = int(d.argmin())
        if d[i] < best[0]:
            best = float(d[i]), o.matrix_world @ lay.matrix_local @ Vector(P[i, :3])
    return best[1]


def size_at(context, p):
    """Combien d'unités vaut un pixel de l'écran à cette profondeur"""
    r, r3 = context.region, context.region_data
    side = r3.view_rotation @ Vector((1, 0, 0))
    a, b = location_3d_to_region_2d(r, r3, p), location_3d_to_region_2d(r, r3, p + side)
    return 1 / max(1e-6, (b - a).length) if a and b else .01


# ---------------------------------------------------------------- le calque
def body(net, geo, I):
    """Traits → tubes fermés par des boules, à l'épaisseur du trait"""
    A = lambda n, t: net("GeometryNodeInputNamedAttribute", {"Name": n}, data_type=t).outputs["Attribute"]
    keep = lambda g, n, v, t, d: net("GeometryNodeStoreNamedAttribute", {"Geometry": g, "Name": n, "Value": v}, data_type=t, domain=d).outputs[0]
    cur = net("GeometryNodeRealizeInstances", {0: net("GeometryNodeGreasePencilToCurves", {0: geo}).outputs[0]}).outputs[0]
    line = net("FunctionNodeCompare", {0: A("material_index", "INT"), 1: float(paint.LINE)}, data_type="FLOAT", operation="EQUAL").outputs[0]
    cur = net("GeometryNodeSeparateGeometry", {0: cur, 1: line}, domain="CURVE").outputs[0]
    cur = keep(keep(cur, "ak_ink", A("vertex_color", "FLOAT_COLOR"), "FLOAT_COLOR", "POINT"), "ak_ink_a", A("opacity", "FLOAT"), "FLOAT", "POINT")
    rad = A("radius", "FLOAT")
    ring = net("GeometryNodeCurvePrimitiveCircle", {"Resolution": 10, "Radius": 1.0}).outputs[0]
    tube = net("GeometryNodeCurveToMesh", {0: cur, 1: ring, "Scale": rad}).outputs[0]
    ends = net("GeometryNodeCurveEndpointSelection", {0: 1, 1: 1}).outputs[0]
    ball = net("GeometryNodeMeshIcoSphere", {"Radius": 1.0, "Subdivisions": 2}).outputs[0]
    dots = net("GeometryNodeInstanceOnPoints", {0: cur, 1: ends, 2: ball, "Scale": rad}).outputs[0]
    dots = net("GeometryNodeRealizeInstances", {0: dots}).outputs[0]
    out = net("GeometryNodeSetMaterial", {"Geometry": fx_geo.join(net, tube, dots), "Material": I["Matière"]}).outputs[0]
    return fx_geo.join(net, out, keep(keep(geo, "opacity", 0.0, "FLOAT", "POINT"), "fill_opacity", 0.0, "FLOAT", "CURVE"))     # les traits bruts restent, invisibles : la gomme et la sélection s'en servent


def new_layer(context, name="Dessin dans l'espace"):
    o = paint.sheet(name, context.scene.frame_start)
    m = o.data.materials[paint.LINE]
    o.modifiers.remove(o.modifiers[paint.MOD])
    md = o.modifiers.new(MOD, "NODES")
    md.node_group = fx_geo.group("Encre en volume", [], body)
    for it in md.node_group.interface.items_tree:
        if it.in_out == "INPUT" and it.name == "Matière":
            getattr(md.properties.inputs, it.identifier).value = m
    o[MARK] = o["ak_3d"] = True
    return add_layer(context, o)


def deepen(context):
    """Une compo à plat reçoit une caméra en perspective, sans que le cadre bouge → vrai si elle vient de changer"""
    c = context.scene.camera
    if not in_comp(context.scene) or c is None or c.data.type != "ORTHO":
        return False
    place_camera(context.scene, "3D")
    context.view_layer.update()
    return True


# ---------------------------------------------------------------- la vue
def walk(context, free):
    """Quitte le cadre de la caméra pour tourner autour du dessin, ou y revient"""
    r3, c = context.region_data, context.scene.camera
    if r3 is None or not free:
        if r3 and c:
            r3.view_perspective = "CAMERA"
        return
    if r3.view_perspective == "CAMERA" and c:
        at = Vector(context.scene.ak_espace.loc)
        q = c.matrix_world.to_quaternion()
        away = max(1.0, (c.matrix_world.translation - at).length)
        near = size_at(context, at)
        r3.view_perspective = "PERSP"
        r3.view_location, r3.view_distance = at, away
        r3.update()
        r3.view_distance = away * near / size_at(context, at)      # le dessin garde sa taille à l'écran
        # un léger pas de côté : on voit tout de suite qu'il y a une profondeur
        r3.view_rotation = Euler((math.radians(-14), math.radians(24), 0)).to_quaternion() @ q


# ---------------------------------------------------------------- les volumes guides
def forms(scene):
    return [o for o in scene.objects if o.get(GUIDE)]


def _glass():
    """Une matière à peine teintée, la même pour tous les volumes"""
    m = bpy.data.materials.get("Volume guide")
    if m is None:
        m = bpy.data.materials.new("Volume guide")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out, mix, clear, glow = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeEmission"))
        glow.inputs[0].default_value, mix.inputs[0].default_value = (.12, .3, 1, 1), .14
        for a, b in ((clear.outputs[0], mix.inputs[1]), (glow.outputs[0], mix.inputs[2]), (mix.outputs[0], out.inputs[0])):
            nt.links.new(a, b)
        m.surface_render_method = "BLENDED"
        m.use_transparency_overlap = False
    return m


def add_form(context, k):
    """Un volume posé sur le plan de dessin, visible à l'écran seulement"""
    import bmesh
    b, m = bmesh.new(), plane(context) if context.scene.ak_espace.kind not in ("VIEW", "SHAPES") else Matrix.Translation(Vector(context.scene.ak_espace.loc))
    if k == "BOX":
        bmesh.ops.create_cube(b, size=3)
    elif k == "TUBE":
        bmesh.ops.create_cone(b, cap_ends=True, segments=32, radius1=1.4, radius2=1.4, depth=4, matrix=Matrix.Rotation(math.pi / 2, 4, "X"))
    elif k == "BALL":
        bmesh.ops.create_uvsphere(b, u_segments=32, v_segments=16, radius=1.8)
    else:
        bmesh.ops.create_grid(b, x_segments=6, y_segments=6, size=3)
    name = dict(FORMS)[k]
    d = bpy.data.meshes.new(name)
    b.to_mesh(d)
    b.free()
    d.materials.append(_glass())
    o = bpy.data.objects.new(name, d)
    context.collection.objects.link(o)
    o.matrix_world = m
    o[GUIDE] = o["ak_3d"] = True
    o.hide_render, o.show_wire = True, True
    return o


def register():
    bpy.utils.register_class(Espace)
    bpy.types.Scene.ak_espace = PointerProperty(type=Espace)


def unregister():
    del bpy.types.Scene.ak_espace
    bpy.utils.unregister_class(Espace)
