"""Créer et ranger des calques. L'ordre de la timeline AE pilote l'empilement à l'image."""
import sys
import bpy
from bpy.props import EnumProperty, FloatVectorProperty
from mathutils import Vector
from . import anchor, multiparent, units
from .comp import size_units

STEP = 0.01     # écart de profondeur entre deux calques


def flat_material(name, color=(1, 1, 1)):
    """Couleur plate, insensible à la lumière. Principled pour que l'opacité (T) s'y branche."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    b.inputs["Roughness"].default_value = 1.0
    b.inputs["Specular IOR Level"].default_value = 0.0
    c = nt.nodes.new("ShaderNodeRGB")
    c.name = c.label = "Couleur"
    c.location = (b.location.x - 300, b.location.y + 200)
    c.outputs[0].default_value = (*color, 1)
    nt.links.new(c.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 1.0
    m.surface_render_method = "BLENDED"
    m.diffuse_color = (*color, 1)
    return m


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


def color_source(o):
    """Le nœud qui donne sa couleur au calque : couleur unie, dégradé, image… ou None"""
    for s in o.material_slots:
        if s.material and s.material.node_tree:
            b = next((n for n in s.material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b and b.inputs["Emission Color"].is_linked:
                from .fx_color import base
                s = base(b.inputs["Emission Color"].links[0].from_socket)
                return s.node if s else None
    return None


def flat_color(o, default=(0.8, 0.8, 0.8)):
    n = color_source(o)
    return tuple(n.outputs[0].default_value)[:3] if n and n.type == "RGB" else default


def stacked(scene):
    from .folders import ordered
    return [o for o in ordered(scene) if o.get("ak_calque") and not o.get("ak_3d")]


def add_layer(context, o, material=None):
    """Ajoute l'objet au-dessus de la pile, sélectionné, au centre de la compo (ou au curseur dans une scène 3D)."""
    context.collection.objects.link(o)
    if material:
        o.data.materials.append(material)
    if o.type != "EMPTY":
        o["ak_calque"] = True
    if not context.scene.get("ak_compo"):       # dans une scène 3D : au curseur, face à la caméra
        o["ak_3d"] = True
        o.location = context.scene.cursor.location
        if context.scene.camera:
            o.rotation_euler = context.scene.camera.matrix_world.to_euler()
    if hasattr(o, "ak_ordre"):
        others = [x.ak_ordre for x in context.scene.objects if x != o]
        o.ak_ordre = min(others, default=1) - 1
    tl = units.T()
    if tl and material:
        tl.prepare_opacity(o)
    for x in context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    context.view_layer.objects.active = o
    sync_stack(context.scene)
    return o


def sync_stack(scene):
    """Le calque 1 devant. Passe par delta_location : la position animable reste intacte."""
    from . import index
    if index.used(scene):                               # un calque change de rang en cours de route
        index.sync(scene)
        return
    objs = stacked(scene)
    if not objs or not hasattr(objs[0], "ak_ordre"):
        return
    n = len(objs)
    rank = {o: (n - i) * STEP for i, o in enumerate(objs)}
    for o in objs:
        z = index.lift(o, rank.get)
        if abs(o.delta_location.z - z) > STEP * 0.1:
            o.delta_location.z = z
    # l'ombre et les copies d'un dossier : juste derrière son calque le plus bas
    for c in scene.collection.children_recursive:
        k = c.get("ak_ctl")
        b = k.get("ak_fond") if k else None
        if b:
            z = min((rank[o] for o in c.all_objects if o in rank), default=STEP) - STEP / 2
            if abs(b.delta_location.z - z) > STEP * .1:
                b.delta_location.z = z


def _tick():
    try:
        if not bpy.app.is_job_running("RENDER"):
            from . import mattes, precomp, sound
            for w in bpy.context.window_manager.windows:
                if w.scene.get("ak_compo") and not units.gesture() and bpy.context.mode == "OBJECT" and precomp.adopt(w.scene) | precomp.settle(w.scene) | mattes.settle(w.scene):
                    units.T().refresh_visibility(w.scene)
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


class AK_OT_add_layer(bpy.types.Operator):
    "Ajouter un calque au-dessus des autres"
    bl_idname = "nemo_kit.add_layer"
    bl_label = "Nouveau calque"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(name="Type", items=[
        ("SOLID", "Solide", "Aplat de la taille de la compo"), ("TEXT", "Texte", "Tab pour modifier le texte"),
        ("RECT", "Rectangle", "Tracé modifiable"), ("ELLIPSE", "Ellipse", "Tracé modifiable"),
        ("NULL", "Objet nul", "Contrôleur invisible au rendu"), ("GRADIENT", "Dégradé", "Fond en dégradé vertical"),
        ("ADJUST", "Calque d'effets", "Ses effets touchent tout ce qui est dessous"),
        ("JOY", "Manette", "Un manche à tirer dans la compo. À associer ensuite à cinq clés choisies : centre, droite, gauche, haut, bas"),
        ("SLIDER", "Curseur", "Un curseur à tirer dans la compo. À associer ensuite à des clés choisies, une par cran")])
    color: FloatVectorProperty(name="Couleur", subtype="COLOR", size=3, min=0, max=1, default=(0.8, 0.8, 0.8))

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def draw(self, context):
        if self.kind not in {"NULL", "JOY", "SLIDER"}:
            self.layout.prop(self, "color")

    def execute(self, context):
        w, h = size_units(context.scene)
        if self.kind == "ADJUST":
            from .fx import adjust_layer
            adjust_layer(context)
            return {"FINISHED"}
        if self.kind in {"JOY", "SLIDER"}:
            from .poses import make
            make(context, self.kind, True)
            return {"FINISHED"}
        name = {"SOLID": "Solide", "TEXT": "Texte", "RECT": "Rectangle", "ELLIPSE": "Ellipse", "NULL": "Nul", "GRADIENT": "Dégradé"}[self.kind]
        if self.kind == "NULL":
            o = bpy.data.objects.new(name, None)
            o.empty_display_type, o.empty_display_size = "CUBE", 0.5
            add_layer(context, o)
            return {"FINISHED"}
        if self.kind in {"SOLID", "GRADIENT"}:
            data = plane_mesh(name, w, h)
        elif self.kind == "TEXT":
            data = bpy.data.curves.new(name, "FONT")
            data.body, data.size = "Texte", 2.0
            data.align_x, data.align_y = "CENTER", "CENTER"
        else:
            data = shape_curve(name, self.kind, 4.0)
        m = flat_material(name, self.color)
        if self.kind == "GRADIENT":
            make_gradient(m, self.color, tuple(c * 0.15 for c in self.color))
        add_layer(context, bpy.data.objects.new(name, data), m)
        return {"FINISHED"}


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
        c = sum((anchor.world(o) for o in objs), Vector()) / len(objs)
        null.location = (c.x, c.y, 0)
        if hasattr(null, "ak_ordre"):
            null.ak_ordre = min(o.ak_ordre for o in objs) - 1
        context.view_layer.update()
        for o in objs:
            for old in list(o.users_collection):
                old.objects.unlink(o)
            coll.objects.link(o)
            if multiparent.on(o):           # il garde ses parents
                multiparent.add(o, null) if not any(p in objs for p in multiparent.ups(o)) else None
            elif o.parent not in objs:      # une hiérarchie interne reste telle quelle
                if o.parent:
                    m = anchor.mat(o)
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
        return context.mode == "OBJECT" and bool(context.selected_objects)

    def execute(self, context):
        if self.action == "ANCHOR":
            from . import precomp
            dirs = [o for o in context.selected_objects if precomp.is_ctl(o)]
            for k in dirs:
                precomp.center(k)
            rest = [o for o in context.selected_objects if o not in dirs]
            from . import pivot
            for o in rest:
                if pivot.able(o):
                    pivot.move(o, pivot.spot(o, "MC"))
            return {"FINISHED"}
        w, h = size_units(context.scene)
        for o in context.selected_objects:
            if o.type == "CAMERA":
                continue
            if self.action in {"FIT", "FITW", "FITH"} and (o.type != "EMPTY" or "ak_ctl" in o):
                xs, ys = zip(*((c[0], c[1]) for c in units.box(o)))
                bw, bh = max(xs) - min(xs), max(ys) - min(ys)
                if bw > 1e-6 and bh > 1e-6:
                    k = {"FIT": max(w / bw, h / bh), "FITW": w / bw, "FITH": h / bh}[self.action]
                    o.scale = (k, k, o.scale.z)
            o.location.x = o.location.y = 0
        return {"FINISHED"}


def set_3d(scene, objs, on):
    for o in objs:
        if on:
            o["ak_3d"] = True
            o.delta_location.z = 0
        elif "ak_3d" in o:
            del o["ak_3d"]
    sync_stack(scene)


class AK_OT_layer_3d(bpy.types.Operator):
    "Calque 3D : sort de la pile et prend sa vraie profondeur. Il passe devant ou derrière les objets 3D selon sa position"
    bl_idname = "nemo_kit.layer_3d"
    bl_label = "Calque 3D"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return any(o.get("ak_calque") or o.type == "EMPTY" for o in context.selected_objects)

    def execute(self, context):
        objs = [o for o in context.selected_objects if o.get("ak_calque") or o.type == "EMPTY"]
        set_3d(context.scene, objs, not objs[0].get("ak_3d"))
        return {"FINISHED"}


classes = (AK_OT_add_layer, AK_OT_group, AK_OT_arrange, AK_OT_layer_3d)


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
