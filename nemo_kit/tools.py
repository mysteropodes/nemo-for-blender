"""La barre d'outils d'After : chaque outil agit à la souris dans la compo, avec les mêmes touches."""
import json
import math
import os
import bmesh
import bpy
import bpy.utils.previews
from bpy.props import EnumProperty
from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d, location_3d_to_region_2d
from mathutils import Matrix, Vector
from . import canvas, fx, paint, pen, puppet
from .blending import image_node
from .comp import comp_camera, place_camera
from .layers import add_layer, flat_material
from .units import T, box

# clé : (nom, aide, curseur) ; ceux sans curseur s'appuient sur un outil de Blender
TOOLS = {
    "SELECT": ("Sélection (V)", "Déplacer et redimensionner par le cadre", None), "HAND": ("Main (H)", "Glisser pour déplacer la vue", "HAND"),
    "TURN": ("Tourner la vue (H)", "Glisser autour du centre pour tourner la compo sans toucher au rendu. Maj : par pas de 15°. Double-clic : remettre droit. Depuis les autres outils : Alt+glisser", "SCROLL_XY"),
    "ZOOM": ("Zoom (Z)", "Clic : zoom avant. Alt+clic : zoom arrière. Glisser : zoom continu", "ZOOM_IN"),
    "ORBIT": ("Orbite de la caméra (C)", "Tourner la caméra autour du calque choisi, ou du centre", "SCROLL_XY"), "PAN": ("Panoramique de la caméra (C)", "Déplacer la caméra de côté", "SCROLL_XY"),
    "DOLLY": ("Avancer la caméra (C)", "Glisser vers le haut pour avancer", "SCROLL_Y"), "ROTATE": ("Rotation (W)", "", None),
    "ANCHOR": ("Point d'ancrage (Y)", "Glisser déplace le point d'ancrage sans bouger le calque", "CROSSHAIR"),
    "RECT": ("Rectangle (Q)", "", "CROSSHAIR"), "ROUND": ("Rectangle arrondi (Q)", "", "CROSSHAIR"), "ELLIPSE": ("Ellipse (Q)", "", "CROSSHAIR"),
    "POLYGON": ("Polygone (Q)", "", "CROSSHAIR"), "STAR": ("Étoile (Q)", "", "CROSSHAIR"),
    "CUBE": ("Cube 3D", "", "CROSSHAIR"), "SPHERE": ("Sphère 3D", "", "CROSSHAIR"), "CYLINDER": ("Cylindre 3D", "", "CROSSHAIR"), "CONE": ("Cône 3D", "", "CROSSHAIR"),
    "PEN": ("Plume (G)", "Clic : angle. Glisser : courbe. Premier point : fermer. Sur le tracé : ajouter un point. Alt+clic : angle ou courbe. Cmd+clic : supprimer. Sur une image choisie : masque", None), "TEXT": ("Texte (Cmd+T)", "Cliquer dans la compo, puis taper. Échap pour finir", "TEXT"),
    "BRUSH": ("Pinceau (Cmd+B)", "Peindre à main levée sur un calque Peinture. V pour finir", None),
    "STAMP": ("Tampon de duplication (Cmd+B)", "Sur une image : Alt+clic pour choisir la source, puis peindre. Le fichier d'origine n'est pas touché", None),
    "ERASER": ("Gomme (Cmd+B)", "Efface les traits du pinceau, ou les pixels d'une image choisie", None),
    "ROTO": ("Roto à la main (Alt+W)", "Détourer l'image choisie à la plume : fermer le tracé pour découper", None),
    "STROKES": ("Choisir des traits (A)", "Cliquer sur un trait du dessin pour le choisir et le déplacer. Maj pour en ajouter, Suppr pour l'effacer", None),
    "BUCKET": ("Pot de peinture (Cmd+B)", "Cliquer dans une zone pour la remplir, glisser pour diriger le dégradé, Alt+glisser pour fermer un trou d'un trait invisible. Réglages dans Propriétés", None), "G_LINE": ("Ligne (Q)", "Glisser pour tracer, clic du milieu ou Entrée pour valider", None),
    "G_BOX": ("Rectangle dessiné (Q)", "Glisser pour tracer, Entrée pour valider", None), "G_CIRCLE": ("Ellipse dessinée (Q)", "Glisser pour tracer, Entrée pour valider", None),
    "PUPPET": ("Coin de marionnette (Cmd+P)", "Cliquer sur un calque pour poser un coin, puis tirer un coin pour déformer", "CROSS"),
    "POINTS": ("Modifier les lignes (Maj+G)", "Tirer une ligne : elle plie en douceur. Tirer un de ses points : lui et son voisinage. Mode Aimant : un cercle qui pousse. Pour les dessins comme pour les tracés à la plume", None),
    "SHAPPER": ("Shapper (Cmd+P)", "Poser des pins en chaîne sur un calque, puis les tirer : il se plie comme un bras. Réglages, ressort et vent dans le volet Shapper", None)}
SHAPES, SOLIDS, CAMERA, PAINT = ("RECT", "ROUND", "ELLIPSE", "POLYGON", "STAR"), ("CUBE", "SPHERE", "CYLINDER", "CONE"), ("ORBIT", "PAN", "DOLLY"), ("BRUSH", "STAMP", "ERASER")
VIEWS = ("HAND", "TURN") if "view_camera_roll" in bpy.types.RegionView3D.bl_rna.properties else ("HAND",)
CYCLES = {"H": VIEWS, "Q": SHAPES, "C": CAMERA, "G": ("PEN", "POINTS"), "B": (*PAINT, "ROTO"), "P": ("PUPPET", "SHAPPER")}
DRAW = {"BRUSH": "builtin.brush", "BUCKET": "builtin_brush.Fill", "ERASER": "builtin_brush.Erase", "G_LINE": "builtin.line", "G_BOX": "builtin.box", "G_CIRCLE": "builtin.circle"}
DRAWN = ("G_LINE", "G_BOX", "G_CIRCLE")
CYCLES_2D = {"H": VIEWS, "G": ("PEN", "POINTS"), "Q": DRAWN, "C": ("SELECT",), "B": ("BRUSH", "BUCKET", "ERASER"), "P": ("PUPPET", "SHAPPER")}
PICTURE = {"G_LINE": "g_line", "G_BOX": "rect", "G_CIRCLE": "ellipse"}
HELP = {**dict.fromkeys(SHAPES, "Glisser pour dessiner, clic pour la taille par défaut. Maj : proportions égales, Alt : depuis le centre. Image choisie : pose un masque"),
        **dict.fromkeys(SOLIDS, "Glisser pour dessiner l'objet à sa taille, clic pour la taille par défaut")}
_icons = None


def icon(name):
    return _icons[name].icon_id if _icons and name in _icons else 0


def load(name):
    """Lit l'image maintenant, plutôt qu'au premier affichage"""
    if _icons and name in _icons:
        _icons[name].icon_size[:]


def current(context):
    """L'outil en cours, d'après l'état réel de Blender"""
    cur = context.workspace.tools.from_space_view3d_mode(context.mode)
    cur, m, o = cur.idname if cur else "", context.mode, context.object
    if m == "PAINT_GREASE_PENCIL":
        return next((k for k, v in DRAW.items() if v == cur), "ERASER" if "rase" in cur else "BRUSH")
    if m == "EDIT_GREASE_PENCIL":
        return "STROKES"
    if m == "PAINT_TEXTURE":
        return "STAMP" if "clone" in cur else "ERASER"
    if m == "EDIT_CURVE":
        return "PEN"
    if m == "EDIT_TEXT":
        return "TEXT"
    if cur.startswith("ak."):
        return cur[3:].upper()
    return "ROTATE" if cur == "builtin.rotate" else "SELECT"


# ---------------------------------------------------------------- géométrie
def on_plane(context, x, y, z=0.0):
    """Point de la compo sous la souris"""
    r, r3 = context.region, context.region_data
    a, d = region_2d_to_origin_3d(r, r3, (x, y)), region_2d_to_vector_3d(r, r3, (x, y))
    return a + d * ((z - a.z) / d.z) if abs(d.z) > 1e-6 else a


def outline(kind, w, h):
    """[(point, poignée gauche, poignée droite)] d'une forme centrée"""
    x, y = w / 2, h / 2
    if kind == "ELLIPSE":
        k = .5522847498
        return [((x, 0), (x, -y * k), (x, y * k)), ((0, y), (x * k, y), (-x * k, y)), ((-x, 0), (-x, y * k), (-x, -y * k)), ((0, -y), (-x * k, -y), (x * k, -y))]
    if kind == "ROUND":
        r = min(w, h) * .2
        c, out = r * (1 - .5522847498), []
        for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            a, b = ((sx * x, sy * (y - r)), (sx * x, sy * (y - c))), ((sx * (x - r), sy * y), (sx * (x - c), sy * y))
            a, b = (a, b) if sx * sy > 0 else (b, a)
            out += [(a[0], a[0], a[1]), (b[0], b[1], b[0])]
        return out
    if kind == "POLYGON":
        pts = [(math.sin(math.pi * i / 3), math.cos(math.pi * i / 3)) for i in range(6)]
    elif kind == "STAR":
        pts = [((1 if i % 2 == 0 else .45) * math.sin(math.pi * i / 5), (1 if i % 2 == 0 else .45) * math.cos(math.pi * i / 5)) for i in range(10)]
    else:
        pts = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    return [((px * x, py * y),) * 3 for px, py in pts]


def write_shape(cu, kind, w, h):
    pts = outline(kind, max(w, 1e-3), max(h, 1e-3))
    if not cu.splines:
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(len(pts) - 1)
        sp.use_cyclic_u = True
    for p, (co, hl, hr) in zip(cu.splines[0].bezier_points, pts):
        p.handle_left_type = p.handle_right_type = "FREE"
        p.co, p.handle_left, p.handle_right, p.radius = (*co, 0), (*hl, 0), (*hr, 0), 0


def new_shape(context, kind):
    name = TOOLS[kind][0].split(" (")[0]
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.fill_mode, cu.resolution_u = "2D", "BOTH", 24
    write_shape(cu, kind, .01, .01)
    o = add_layer(context, bpy.data.objects.new(name, cu), flat_material(name, (.8, .8, .8)))
    o["ak_trace"] = 0.0
    from .shape_look import dress
    dress(o)
    return o


def write_solid(me, kind, w, h):
    b, up = bmesh.new(), Matrix.Rotation(-math.pi / 2, 4, "X")
    if kind == "CUBE":
        bmesh.ops.create_cube(b, size=1)
        size = (w, h, min(w, h))
    elif kind == "SPHERE":
        bmesh.ops.create_uvsphere(b, u_segments=64, v_segments=32, radius=.5)
        size = (w, h, w)
    else:
        bmesh.ops.create_cone(b, cap_ends=True, segments=96, radius1=.5, radius2=.5 if kind == "CYLINDER" else 0, depth=1, matrix=up)
        size = (w, h, w)
    bmesh.ops.scale(b, vec=[max(s, 1e-3) for s in size], verts=b.verts)
    for f in b.faces:
        f.smooth = kind == "SPHERE" or kind != "CUBE" and len(f.verts) < 5
    b.to_mesh(me)
    b.free()
    me.update()


def new_solid(context, kind):
    """Volume ombré par sa propre matière : pas besoin de lumière, et le bleu d'une couleur choisie reste ce bleu"""
    name = TOOLS[kind][0]
    me = bpy.data.meshes.new(name)
    write_solid(me, kind, .01, .01)
    m = flat_material(name, (.08, .2, .9))
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    g, dot, k = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeMapRange")
    for i, n in enumerate((g, dot, k)):
        n.location = (p.location.x - 700 + i * 200, p.location.y - 350)
    dot.operation, dot.inputs[1].default_value = "DOT_PRODUCT", Vector((-.45, .75, .6)).normalized()
    for i, v in ((1, -.7), (2, .85), (3, .3), (4, 1.12)):
        k.inputs[i].default_value = v
    nt.links.new(g.outputs["Normal"], dot.inputs[0])
    nt.links.new(dot.outputs["Value"], k.inputs[0])
    nt.links.new(k.outputs[0], p.inputs["Emission Strength"])
    m.use_backface_culling = True
    if context.scene.camera and context.scene.camera.data.type != "ORTHO":
        m.surface_render_method = "DITHERED"            # dans une compo 3D, les volumes se cachent entre eux
    o = add_layer(context, bpy.data.objects.new(name, me), m)
    o["ak_volume"] = True
    o.rotation_euler = (math.radians(24), math.radians(-32), 0)
    return o


def under(context, p, only=None):
    """Le calque sous le point, celui de devant d'abord"""
    L = [o for o in context.scene.objects if o.get("ak_calque") and o.visible_get() and not o.hide_select and (only is None or o.type in only)]
    for o in sorted(L, key=lambda o: (not o.select_get(), getattr(o, "ak_ordre", 0))):
        q = o.matrix_world.inverted() @ p
        c = box(o)
        if min(v.x for v in c) <= q.x <= max(v.x for v in c) and min(v.y for v in c) <= q.y <= max(v.y for v in c):
            return o
    return None


def focus(context, o):
    for x in context.selected_objects:
        x.select_set(False)
    if o:
        o.select_set(True)
        context.view_layer.objects.active = o


def zoom_at(context, x, y, z):
    """Change le zoom en gardant le même point sous la souris"""
    r, r3 = context.region, context.region_data
    r3.update()
    p = on_plane(context, x, y)
    r3.view_camera_zoom = max(-30, min(600, z))
    for _ in range(2):
        r3.update()
        a = location_3d_to_region_2d(r, r3, p)
        ox, oy = r3.view_camera_offset
        D = []
        for d in ((.01, 0), (0, .01)):                  # vue tournée : chaque décalage bouge en x et en y
            r3.view_camera_offset = (ox + d[0], oy + d[1])
            r3.update()
            b = location_3d_to_region_2d(r, r3, p)
            D.append((b - a) / .01 if a is not None and b is not None else Vector((0, 0)))
        (e, g), (h, i) = D
        det = e * i - g * h
        if a is None or abs(det) < 1e-6:
            r3.view_camera_offset = (ox, oy)
            return
        r3.view_camera_offset = (ox + ((x - a.x) * i - (y - a.y) * h) / det, oy + ((y - a.y) * e - (x - a.x) * g) / det)


# ---------------------------------------------------------------- à la souris
class AK_OT_canvas(bpy.types.Operator):
    "Agir dans la compo avec l'outil choisi"
    bl_idname = "nemo_kit.canvas"
    bl_label = "Outil dans la compo"
    bl_options = {"REGISTER", "UNDO"}
    tool: EnumProperty(items=[(k, v[0], "") for k, v in TOOLS.items()], options={"HIDDEN"})

    def invoke(self, context, event):
        from .mouse import comp_view
        if not comp_view(context):
            return {"PASS_THROUGH"}
        self.x, self.y, self.moved, self.o = event.mouse_region_x, event.mouse_region_y, False, None
        k, r3 = self.tool, context.region_data
        if k == "TURN" or k == "HAND" and event.alt:
            return bpy.ops.nemo_kit.canvas_turn("INVOKE_DEFAULT") and {"FINISHED"}
        if k == "HAND":
            bpy.ops.view3d.move("INVOKE_DEFAULT")
            return {"FINISHED"}
        if k == "TEXT":
            return self.text(context)
        self.p = on_plane(context, self.x, self.y)
        if k == "ZOOM":
            self.z, self.off = r3.view_camera_zoom, tuple(r3.view_camera_offset)
        elif k in CAMERA:
            cam = comp_camera(context.scene)
            if cam is None or context.scene.camera != cam:
                return {"CANCELLED"}
            self.cam, self.m = cam, cam.matrix_world.copy()
            a = context.object
            self.target = a.matrix_world.translation.copy() if a and a.select_get() and a != cam else Vector()
        elif k == "PUPPET":
            return self.pin(context)
        else:
            img = context.object
            self.src = img if k in SHAPES and img and img.select_get() and len(context.selected_objects) == 1 and image_node(img) else None
            self.o = new_shape(context, k) if k in SHAPES else new_solid(context, k)
            self.o.location.xy = self.p.xy
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def text(self, context):
        p = on_plane(context, self.x, self.y)
        o = under(context, p, {"FONT"})
        if o is None:
            cu = bpy.data.curves.new("Texte", "FONT")
            cu.body, cu.size, cu.align_x, cu.align_y = "Texte", 1.0, "LEFT", "TOP_BASELINE"
            o = add_layer(context, bpy.data.objects.new("Texte", cu), flat_material("Texte", (.9, .9, .9)))
            o.location.xy = p.xy
        focus(context, o)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.font.select_all()
        return {"FINISHED"}

    def pin(self, context):
        near = None
        for o in context.scene.objects:
            if o.get("ak_pin") and o.visible_get():
                q = location_3d_to_region_2d(context.region, context.region_data, o.matrix_world.translation)
                d = (q - Vector((self.x, self.y))).length if q else 99
                if d < 14 and (near is None or d < near[0]):
                    near = d, o
        if near:
            self.o = near[1]
        else:
            lay = under(context, self.p)
            if lay is None or lay.type not in {"MESH", "CURVE", "FONT"} or lay.get("ak_volume"):
                self.report({"INFO"}, "Cliquer sur une image, une forme ou un texte")
                return {"CANCELLED"}
            q = lay.matrix_world.inverted() @ self.p
            self.o = puppet.add_pin(context, lay, q.x, q.y)
        focus(context, self.o)
        self.start = self.o.location.copy()
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        k = self.tool
        if event.type == "MOUSEMOVE":
            dx, dy = event.mouse_region_x - self.x, event.mouse_region_y - self.y
            if not self.moved and max(abs(dx), abs(dy)) < 4:
                return {"RUNNING_MODAL"}
            self.moved = True
            self.drag(context, event, dx, dy)
            context.area.tag_redraw()
            return {"RUNNING_MODAL"}
        if event.type in {"ESC", "RIGHTMOUSE"}:
            return self.cancel_all(context)
        if event.type != "LEFTMOUSE" or event.value != "RELEASE":
            return {"RUNNING_MODAL"}
        if k == "ZOOM" and not self.moved:
            zoom_at(context, self.x, self.y, self.z + (-12 if event.alt else 12))
        elif k in CAMERA and self.moved and T():
            for p in ("location", "rotation_euler"):
                T().key_if_animated(context, self.cam, p, None)
        elif k == "PUPPET" and self.moved and T():
            T().key_if_animated(context, self.o, "location", None)
        elif self.o and k != "PUPPET":
            if not self.moved:
                self.size(4.0, 4.0)
            if getattr(self, "src", None):
                self.mask(context)
        return {"FINISHED"}

    def size(self, w, h):
        write_shape(self.o.data, self.tool, w, h) if self.tool in SHAPES else write_solid(self.o.data, self.tool, w, h)

    def drag(self, context, event, dx, dy):
        k = self.tool
        if k == "ZOOM":
            context.region_data.view_camera_offset = self.off
            zoom_at(context, self.x, self.y, self.z + (dx + dy) * .25)
        elif k in CAMERA:
            if self.cam.data.type == "ORTHO":           # le cadre reste exactement le même au moment du passage
                place_camera(context.scene, "3D")
                context.view_layer.update()
                self.m = self.cam.matrix_world.copy()
                self.report({"INFO"}, "La compo passe en 3D pour que la caméra puisse bouger")
            t = canvas.of(context)                      # vue tournée : la caméra suit la main, pas l'axe de la compo
            (ax, ay), (bx, by) = t.flat(0, 0), t.flat(dx, dy)
            dx, dy = bx - ax, by - ay
            axes = self.m.to_3x3()
            dist = max(1.0, (self.m.translation - self.target).length)
            if k == "ORBIT":
                r = Matrix.Rotation(math.radians(-dx * .3), 4, "Y") @ Matrix.Rotation(math.radians(dy * .3), 4, axes.col[0])
                m = Matrix.Translation(self.target) @ r @ Matrix.Translation(-self.target) @ self.m
            else:
                per = dist * self.cam.data.sensor_width / self.cam.data.lens / max(200, context.region.width)
                v = axes.col[0] * -dx * per + axes.col[1] * -dy * per if k == "PAN" else -axes.col[2] * dy * dist * .004
                m = Matrix.Translation(v) @ self.m
            self.cam.matrix_world = m
        elif k == "PUPPET":
            p = on_plane(context, event.mouse_region_x, event.mouse_region_y)
            par = self.o.parent.matrix_world.inverted()
            d = par @ p - par @ self.p
            self.o.location = (self.start.x + d.x, self.start.y + d.y, self.start.z)
        else:
            p = on_plane(context, event.mouse_region_x, event.mouse_region_y)
            w, h = p.x - self.p.x, p.y - self.p.y
            if event.shift:
                n = max(abs(w), abs(h))
                w, h = math.copysign(n, w), math.copysign(n, h)
            if event.alt or event.oskey:
                self.o.location.xy = self.p.xy
                w, h = w * 2, h * 2
            else:
                self.o.location.xy = (self.p.x + w / 2, self.p.y + h / 2)
            self.size(abs(w), abs(h))

    def mask(self, context):
        cut(self, context, self.src, self.o)

    def cancel_all(self, context):
        if self.tool == "ZOOM":
            context.region_data.view_camera_zoom, context.region_data.view_camera_offset = self.z, self.off
        elif self.tool in CAMERA:
            self.cam.matrix_world = self.m
        elif self.tool == "PUPPET":
            self.o.location = self.start
        elif self.o:
            bpy.data.objects.remove(self.o)
        return {"CANCELLED"}


def cut(op, context, src, shape):
    """La forme devient le masque de l'image"""
    context.view_layer.update()
    focus(context, src)
    shape.select_set(True)
    context.view_layer.objects.active = shape
    if bpy.ops.nemo_kit.matte() == {"FINISHED"}:
        name = src.name
        shape.name = f"{name} – masque"
        if not any(q[1] == "mask" for q in fx.stack(shape)):
            fx.add(context, shape, "mask")              # Contour progressif, Extension, Opacité, Inverser
        focus(context, shape)
        op.report({"INFO"}, f"Masque posé sur {name}. Pour une forme libre, désélectionner l'image d'abord")


# ---------------------------------------------------------------- choisir un outil
def set_brush(kind, name):
    try:
        bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=f"brushes/essentials_brushes-{kind}.blend/Brush/{name}")
    except RuntimeError:
        pass


def own_image(o):
    """Peindre sur une copie rangée dans le projet : le fichier importé reste intact"""
    n = image_node(o)
    if n is None or n.image.source in {"MOVIE", "SEQUENCE"}:
        return None
    if not n.image.get("ak_retouche"):
        im = n.image.copy()
        im.name = n.image.name + " (retouche)"
        im["ak_retouche"] = True
        im.pack()
        n.image = im
    return n.image


def leave(op, context):
    """Quitte la plume, le texte ou la peinture en gardant le travail"""
    o, m = context.object, context.mode
    if m == "OBJECT" and pen.active(context):
        pen.finish(op, context, bpy.data.objects.get(pen.cur["o"]) or o)
        pen.sel.update(o="", s=-1, i=-1)
    if m == "OBJECT" or o is None:
        return
    bpy.ops.object.mode_set(mode="OBJECT")
    if m == "EDIT_GREASE_PENCIL" and context.scene.ak_pot.follow:      # un trait a pu bouger : ses aplats le suivent
        from . import bucket
        bucket.refresh(context, o, context.scene.frame_current)
    if m == "PAINT_TEXTURE":
        n = image_node(o)
        if n and n.image.is_dirty:
            n.image.pack()
        for a in context.screen.areas:
            if a.type == "VIEW_3D":
                a.spaces.active.overlay.show_cursor = False
    if o.type == "CURVE":
        from .commands import tight
        tight([o])


class AK_OT_tool(bpy.types.Operator):
    "Choisir un outil"
    bl_idname = "nemo_kit.tool"
    bl_label = "Outil"
    bl_options = {"REGISTER", "UNDO"}
    tool: EnumProperty(items=[(k, v[0], v[1]) for k, v in TOOLS.items()] + [("H", "Outil de vue suivant", ""), ("G", "Outil de plume suivant", ""), ("Q", "Outil de forme suivant", ""), ("C", "Outil de caméra suivant", ""), ("B", "Outil de peinture suivant", ""), ("P", "Outil de marionnette suivant", "")])

    @classmethod
    def description(cls, context, p):
        n, d, _c = TOOLS.get(p.tool, (p.tool, "", None))
        d = d or HELP.get(p.tool, "")
        return f"{n}. {d}" if d else n

    def execute(self, context):
        from . import toolbar
        done = self.take(context)
        if done == {"FINISHED"}:
            toolbar.took(self.now)
        return done

    def take(self, context):
        from . import toolbar
        k, wm, o = self.tool, context.window_manager, context.object
        n = image_node(o) if o and o.select_get() else None
        still = bool(n and n.image and n.image.source not in {"MOVIE", "SEQUENCE"})
        if k in CYCLES:                                 # la même touche passe à l'outil suivant du groupe, comme dans After
            flat = context.scene.ak_2d
            g, now = (CYCLES_2D if flat else CYCLES)[k], current(context)
            if k == "B" and not flat and not still:     # sans image, ni tampon ni détourage ; une vidéo se détoure, mais ne se retouche pas
                g = ("BRUSH", "ROTO") if n else ("BRUSH", "ERASER")
            k = g[(g.index(now) + 1) % len(g)] if now in g else (wm.ak_shape if k == "Q" and not flat else toolbar.last("VIEW") if k == "H" else g[0])
        if k == "ROTO" and not n:
            self.report({"WARNING"}, "Choisir d'abord l'image ou la vidéo à détourer")
            return {"CANCELLED"}
        if k == "STAMP" and not still:
            self.report({"WARNING"}, "Choisir d'abord une image fixe : une vidéo ne se retouche pas image par image dans Blender" if n else "Choisir d'abord une image fixe")
            return {"CANCELLED"}
        self.now = k
        leave(self, context)
        ts = context.scene.tool_settings
        ts.use_transform_data_origin = ts.use_transform_skip_children = False      # l'ancien outil Ancrage les allumait
        if k in SHAPES:
            wm.ak_shape = k
        elif k in SOLIDS:
            wm.ak_solid = k
        use = lambda name: bpy.ops.wm.tool_set_by_id(name=name, space_type="VIEW_3D")
        if TOOLS[k][2]:
            use("ak." + k.lower())
        elif k in {"PEN", "ROTO"}:
            pen.mouse = None
            use("ak." + k.lower())
        elif k == "POINTS":
            use("ak.points")
        elif k == "SHAPPER":
            use("ak.shapper")
            bpy.ops.nemo_kit.rig_do(do="OPEN")
        elif k == "STROKES":
            o = context.object
            if not (o and o.type == "GREASEPENCIL"):
                self.report({"INFO"}, "Choisir d'abord un calque de dessin")
                return {"CANCELLED"}
            bpy.ops.object.mode_set(mode="EDIT")
            ts.gpencil_selectmode_edit = "STROKE"
            use("builtin.select")
        elif k in PAINT or k in DRAW:
            return self.paint(context, k, use)
        else:
            ts.workspace_tool_type = "FALLBACK"
            context.scene.transform_orientation_slots[0].type = "LOCAL"      # le cadre tourne avec le calque
            use({"SELECT": "builtin.scale_cage", "ROTATE": "builtin.rotate"}[k])
            bpy.ops.wm.tool_set_by_id(name="builtin.select", space_type="VIEW_3D", as_fallback=True)
        from .cage import _watch
        _watch()
        return {"FINISHED"}

    def paint(self, context, k, use):
        ts, o = context.scene.tool_settings, context.object
        picture = o if o and o.select_get() and image_node(o) else None
        if k == "STAMP" or k == "ERASER" and picture:
            if picture is None or own_image(picture) is None:
                self.report({"WARNING"}, "Choisir une image fixe : une vidéo ne se retouche pas image par image dans Blender")
                return {"CANCELLED"}
            bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
            ip = ts.image_paint
            ip.mode, ip.use_occlude, ip.use_backface_culling, ip.use_normal_falloff, ip.use_clone_layer = "MATERIAL", False, False, False, False
            use("builtin_brush.clone" if k == "STAMP" else "builtin.brush")
            set_brush("mesh_texture", "Clone" if k == "STAMP" else "Erase Hard")
            context.space_data.overlay.show_cursor = k == "STAMP"
            if k == "STAMP":
                self.report({"INFO"}, "Alt+clic pour choisir la source, puis peindre")
            return {"FINISHED"}
        if k == "ERASER" and not (o and o.type == "GREASEPENCIL"):
            o = next((x for x in sorted(context.scene.objects, key=lambda x: getattr(x, "ak_ordre", 0)) if x.type == "GREASEPENCIL"), None)
            if o is None:
                self.report({"WARNING"}, "Rien à effacer : peindre d'abord avec le pinceau, ou choisir une image")
                return {"CANCELLED"}
            focus(context, o)
        focus(context, paint.get_layer(context))
        bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL")
        ts.gpencil_stroke_placement_view3d, ts.gpencil_sculpt.lock_axis = "ORIGIN", "AXIS_Z"
        if k == "BUCKET":
            use(DRAW[k])
            set_brush("gp_draw", "Fill")
        elif k in DRAWN:
            use(DRAW[k])
        elif k == "ERASER":
            use("builtin_brush.Erase")
            set_brush("gp_draw", "Eraser Hard")
        else:
            use("builtin.brush")
            set_brush("gp_draw", "Pen")
            ts.gpencil_paint.color_mode = "VERTEXCOLOR"
        b = ts.gpencil_paint.brush
        if b and b.color[1] > .99 and abs(b.color[0] - .2122) < .01:      # le vert d'usine de Blender : blanc, comme dans After
            b.color = 1, 1, 1
        return {"FINISHED"}


def _tool(k):
    return type("AK_T_" + k.lower(), (bpy.types.WorkSpaceTool,), {
        "bl_space_type": "VIEW_3D", "bl_context_mode": "OBJECT", "bl_idname": "ak." + k.lower(), "bl_label": TOOLS[k][0], "bl_description": TOOLS[k][1] or HELP.get(k, ""),
        "bl_icon": "ops.generic.select", "bl_cursor": TOOLS[k][2], "bl_widget": None,
        "bl_keymap": (*((("nemo_kit.canvas_turn", {"type": "LEFTMOUSE", "value": "PRESS", "alt": True, "shift": -1}, None),) if k in ALT_FREE and len(VIEWS) > 1 else ()), ("nemo_kit.anchor_drag", {"type": "LEFTMOUSE", "value": "PRESS", "any": True}, None) if k == "ANCHOR" else ("nemo_kit.canvas", {"type": "LEFTMOUSE", "value": "PRESS", "any": True}, {"properties": [("tool", k)]}),)})


ALT_FREE = ("ANCHOR", "TEXT", "PUPPET", *CAMERA)          # outils sans rôle pour Alt : Alt+glisser y tourne la vue
_tools = [_tool(k) for k, v in TOOLS.items() if v[2] and (k != "TURN" or len(VIEWS) > 1)]
classes = (AK_OT_canvas, AK_OT_tool)


def register():
    global _icons
    _icons = bpy.utils.previews.new()
    d = os.path.join(os.path.dirname(__file__), "icons")
    for f in os.listdir(d):
        if f.endswith(".png") and not f.startswith("."):
            _icons.load(f[:-4], os.path.join(d, f), "IMAGE")
    W = bpy.types.WindowManager
    W.ak_shape = EnumProperty(items=[(k, TOOLS[k][0], "") for k in SHAPES])
    W.ak_solid = EnumProperty(items=[(k, TOOLS[k][0], "") for k in SOLIDS])
    for c in classes:
        bpy.utils.register_class(c)
    if not bpy.app.background:
        for t in _tools:
            bpy.utils.register_tool(t)


def unregister():
    global _icons
    if not bpy.app.background:
        for t in reversed(_tools):
            bpy.utils.unregister_tool(t)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_shape, bpy.types.WindowManager.ak_solid
    bpy.utils.previews.remove(_icons)
    _icons = None
