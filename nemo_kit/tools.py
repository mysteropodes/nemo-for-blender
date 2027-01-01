"""La barre d'outils d'After : chaque outil agit à la souris dans la compo, avec les mêmes touches."""
import math
import os
import bmesh
import bpy
import bpy.utils.previews
from bpy.props import EnumProperty
from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d, location_3d_to_region_2d
from mathutils import Matrix, Vector
from . import fond_contour, hors_saisie, lasso_main, masques, paint, pen, pinceau_garde, reperes, temps_contenu
from .aplats import flat_material
from .cadres import box
from .comp import comp_camera, place_camera
from .empile import add_layer
from .fx_noeuds import image_node
from .outil_actif import DRAW, current, focus
from .outils_familles import CAMERA, DRAWN, PAINT, SHAPES, SOLIDS, VIEWS
from .pen import cut
from .reperes import T
from .outils_clic import twice

# clé : (nom, aide, curseur) ; ceux sans curseur s'appuient sur un outil de Blender
TOOLS = {
    "SELECT": ("Sélection (V)", "Déplacer et redimensionner par le cadre", None), "HAND": ("Main (H)", "Glisser pour déplacer la vue. Double-clic sur l'outil : tout voir", "HAND"),
    "TURN": ("Tourner la vue (H)", "Glisser autour du centre pour tourner la compo sans toucher au rendu. Maj : par pas de 15°. Double-clic : remettre droit. Depuis les autres outils : Alt+glisser", "SCROLL_XY"),
    "ZOOM": ("Zoom (Z)", "Clic : zoom avant. Alt+clic : zoom arrière. Glisser : encadrer la zone à agrandir. Alt+glisser : zoom continu. Double-clic sur l'outil : 100 %", "ZOOM_IN"),
    "ORBIT": ("Orbite de la caméra (C)", "Tourner la caméra autour du calque choisi, ou du centre", "SCROLL_XY"), "PAN": ("Panoramique de la caméra (C)", "Déplacer la caméra de côté", "SCROLL_XY"),
    "DOLLY": ("Avancer la caméra (C)", "Glisser vers le haut pour avancer", "SCROLL_Y"), "ROTATE": ("Rotation (W)", "", None),
    "ANCHOR": ("Point d'ancrage (Y)", "Glisser déplace le point d'ancrage sans bouger le calque", "CROSSHAIR"),
    "RECT": ("Rectangle (Q)", "", "CROSSHAIR"), "ROUND": ("Rectangle arrondi (Q)", "", "CROSSHAIR"), "ELLIPSE": ("Ellipse (Q)", "", "CROSSHAIR"),
    "POLYGON": ("Polygone (Q)", "", "CROSSHAIR"), "STAR": ("Étoile (Q)", "", "CROSSHAIR"),
    "CUBE": ("Cube 3D", "", "CROSSHAIR"), "SPHERE": ("Sphère 3D", "", "CROSSHAIR"), "CYLINDER": ("Cylindre 3D", "", "CROSSHAIR"), "CONE": ("Cône 3D", "", "CROSSHAIR"),
    "PEN": ("Plume (G)", "Clic : angle. Glisser : courbe. Premier point : fermer. Sur le tracé : ajouter un point. Alt+clic : angle ou courbe. Cmd+clic : supprimer. Avec un calque choisi : forme ou masque, au choix en haut de la compo", None), "TEXT": ("Texte (Cmd+T)", "Cliquer dans la compo, puis taper. Glisser : dessiner le cadre du texte. Échap pour finir", "TEXT"),
    "BRUSH": ("Pinceau (Cmd+B)", "Peindre à main levée sur un calque Peinture. V pour finir", None),
    "STAMP": ("Tampon de duplication (Cmd+B)", "Sur une image : Alt+clic pour choisir la source, puis peindre. Le fichier d'origine n'est pas touché", None),
    "ERASER": ("Gomme (Cmd+B)", "Efface les traits du pinceau, ou les pixels d'une image choisie", None),
    "ROTO": ("Roto à la main (Alt+W)", "Dessiner un masque sur le calque choisi : fermer le tracé pour découper, en commencer un autre pour un masque de plus", None),
    "STROKES": ("Choisir des traits (A)", "Cliquer sur un trait du dessin pour le choisir et le déplacer. Maj pour en ajouter, Suppr pour l'effacer", None),
    "LASSO": ("Lasso (L)", "Entourer un bout du dessin, à main levée ou clic par clic : traits et aplats se coupent au bord du lasso. Puis le tirer, le tourner, l'agrandir, le copier ou l'effacer", None),
    "BUCKET": ("Pot de peinture (Cmd+B)", "Cliquer dans une zone pour la remplir, glisser pour diriger le dégradé, Alt+glisser pour fermer un trou d'un trait invisible. Réglages dans Propriétés", None), "G_LINE": ("Ligne (Q)", "Glisser pour tracer, clic du milieu ou Entrée pour valider", None),
    "G_BOX": ("Rectangle dessiné (Q)", "Glisser pour tracer, Entrée pour valider", None), "G_CIRCLE": ("Ellipse dessinée (Q)", "Glisser pour tracer, Entrée pour valider", None),
    "PUPPET": ("Coin de marionnette (Cmd+P)", "Cliquer sur un calque pour poser un coin, puis tirer un coin pour déformer", "CROSS"),
    "FEATHER": ("Plume de contour progressif (G)", "Adoucir le bord d'un masque ou d'une forme, plus ou moins selon l'endroit. Tirer le tracé vers l'extérieur ou l'intérieur. Alt : tout le tour. Cmd+clic : bord net ici", None),
    "POINTS": ("Modifier les lignes (Maj+G)", "Tirer une ligne : elle plie en douceur. Tirer un de ses points : lui et son voisinage. Mode Aimant : un cercle qui pousse. Pour les dessins comme pour les tracés à la plume", None),
    "SHAPPER": ("Shapper (Cmd+P)", "Poser des pins en chaîne sur un calque, puis les tirer : il se plie comme un bras. Réglages, ressort et vent dans le volet Shapper", None)}
CYCLES = {"H": VIEWS, "Q": SHAPES, "C": CAMERA, "G": ("PEN", "POINTS", "FEATHER"), "B": (*PAINT, "ROTO"), "P": ("PUPPET", "SHAPPER")}
CYCLES_2D = {"H": VIEWS, "G": ("PEN", "POINTS"), "Q": DRAWN, "C": ("SELECT",), "B": ("BRUSH", "BUCKET", "ERASER"), "P": ("PUPPET", "SHAPPER")}
PICTURE = {"G_LINE": "g_line", "G_BOX": "rect", "G_CIRCLE": "ellipse"}
HELP = {**dict.fromkeys(SHAPES, "Glisser pour dessiner, clic pour la taille par défaut. Maj : proportions égales, Alt : depuis le centre, Espace : la déplacer. Double-clic sur l'outil : aux mesures de la compo. Calque choisi : forme ou masque, au choix en haut de la compo"),
        **dict.fromkeys(SOLIDS, "Glisser pour dessiner l'objet à sa taille, clic pour la taille par défaut")}
OWN = {"ANCHOR": "nemo_kit.anchor_drag", "TEXT": "nemo_kit.text_draw"}      # leur geste a son opérateur
_icons = None


def icon(name):
    return _icons[name].icon_id if _icons and name in _icons else 0


def load(name):
    """Lit l'image maintenant, plutôt qu'au premier affichage"""
    if _icons and name in _icons:
        _icons[name].icon_size[:]


# ---------------------------------------------------------------- géométrie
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
    fond_contour.dress(o)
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
        if abs(o.matrix_world.determinant()) < 1e-12:   # réduit à rien : on ne peut pas cliquer dessus
            continue
        q = o.matrix_world.inverted() @ p
        c = box(o)
        if min(v.x for v in c) <= q.x <= max(v.x for v in c) and min(v.y for v in c) <= q.y <= max(v.y for v in c):
            return o
    return None


# ---------------------------------------------------------------- à la souris
# ---------------------------------------------------------------- choisir un outil
def set_brush(kind, name):
    try:
        bpy.ops.brush.asset_activate(asset_library_type="ESSENTIALS", relative_asset_identifier=f"brushes/essentials_brushes-{kind}.blend/Brush/{name}")
    except RuntimeError:
        pass
    pinceau_garde.rend()


def own_image(o):
    """Peindre sur une copie rangée dans le projet : le fichier importé reste intact"""
    n = image_node(o)
    if n is None or n.image.source in {"MOVIE", "SEQUENCE"}:
        return None
    mine = next((s.material for s in o.material_slots if s.material and s.material.node_tree == n.id_data), None)
    if mine and (mine.users - mine.use_fake_user > 1 or o.data.users > 1):      # une copie du calque montre la même matière : elle garde la sienne
        if o.data.users > 1:
            o.data = o.data.copy()
        if mine.users - mine.use_fake_user > 1:
            temps_contenu._apart(o, mine)
        n = image_node(o)
    others = {u for u in bpy.data.user_map(subset=[n.image])[n.image] if isinstance(u, bpy.types.Material) and u.node_tree != n.id_data}
    if not n.image.get("ak_retouche") or others:
        im = n.image.copy()
        im.name = n.image.name.removesuffix(" (retouche)") + " (retouche)"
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
        for a in reperes.partout(context):
            if a.type == "VIEW_3D":
                a.spaces.active.overlay.show_cursor = False
    if o.type == "CURVE":
        from .commands import tight
        tight([o])


@bpy.app.handlers.persistent
def _saving(*_a):
    """Les retouches faites sans changer d'outil partent avec le projet"""
    for i in bpy.data.images:
        if i.get("ak_retouche") and i.is_dirty:
            i.pack()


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

    def invoke(self, context, event):
        if twice(self.tool, event):                     # double-clic sur le bouton
            return bpy.ops.nemo_kit.tool_twice(tool=self.tool)
        return self.execute(context)

    def execute(self, context):
        from . import outils_familles
        done = self.take(context)
        if done == {"FINISHED"}:
            outils_familles.took(self.now)
        return done

    def take(self, context):
        from . import outils_familles
        k, wm, o = self.tool, context.window_manager, context.object
        n = image_node(o) if o and o.select_get() else None
        still = bool(n and n.image and n.image.source not in {"MOVIE", "SEQUENCE"})
        if k in CYCLES:                                 # la même touche passe à l'outil suivant du groupe, comme dans After
            flat = context.scene.ak_2d
            g, now = (CYCLES_2D if flat else CYCLES)[k], current(context)
            if k == "B" and not flat and not still:     # sans image, ni tampon ni détourage ; une vidéo se détoure, mais ne se retouche pas
                g = ("BRUSH", "ROTO") if n else ("BRUSH", "ERASER")
            k = g[(g.index(now) + 1) % len(g)] if now in g else (wm.ak_shape if k == "Q" and not flat else outils_familles.last("VIEW") if k == "H" else g[0])
        if k == "ROTO" and not (o and o.select_get() and masques.able(o)):
            self.report({"WARNING"}, "Choisir d'abord le calque ou le dossier à découper")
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
        elif k in {"POINTS", "FEATHER", "LASSO"}:
            use("ak." + k.lower())
        elif k == "SHAPPER":
            use("ak.shapper")
            bpy.ops.nemo_kit.rig_do(do="OPEN")
        elif k == "STROKES":
            o = context.object
            if not (o and o.type == "GREASEPENCIL"):
                self.report({"INFO"}, "Choisir d'abord un calque de dessin")
                return {"CANCELLED"}
            lasso_main.choisis(context)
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
        "bl_keymap": (*((("nemo_kit.canvas_turn", {"type": "LEFTMOUSE", "value": "PRESS", "alt": True, "shift": -1}, None),) if k in ALT_FREE and len(VIEWS) > 1 else ()), ("nemo_kit.vue3d_tour", {"type": "LEFTMOUSE", "value": "PRESS", "alt": True}, None), (OWN[k], {"type": "LEFTMOUSE", "value": "PRESS", "any": True}, None) if k in OWN else ("nemo_kit.canvas", {"type": "LEFTMOUSE", "value": "PRESS", "any": True}, {"properties": [("tool", k)]}),)})


ALT_FREE = ("ANCHOR", "TEXT", "PUPPET", *CAMERA)          # outils sans rôle pour Alt : Alt+glisser y tourne la vue
OUTILS = [_tool(k) for k, v in TOOLS.items() if v[2] and (k != "TURN" or len(VIEWS) > 1)]
classes = (AK_OT_tool,)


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
    hors_saisie.quitte[:] = [leave]
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.save_pre.append(_saving)


def unregister():
    global _icons
    if _saving in bpy.app.handlers.save_pre:
        bpy.app.handlers.save_pre.remove(_saving)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.ak_shape, bpy.types.WindowManager.ak_solid
    bpy.utils.previews.remove(_icons)
    _icons = None
