"""La compo : vue de dessus, 100 px = 1 unité, X/Y comme dans After (Y vers le haut)."""
import bpy
from mathutils import Vector
from bpy_extras.view3d_utils import location_3d_to_region_2d
from . import decor_marques, finesse, reperes, tc

PX = 100.0                 # pixels par unité Blender
ORTHO_Z = 50.0


def size_units(scene):
    return scene.render.resolution_x / PX, scene.render.resolution_y / PX


def pixels(scene):
    """Taille de la compo en pixels, même pendant un export à une autre taille"""
    return tuple(scene["ak_taille"])[:2] if "ak_taille" in scene else (scene.render.resolution_x, scene.render.resolution_y)


def drop_scene(scene):
    """Supprime une scène, et ce qu'un rendu en garde. Sans cela Blender 5.3 relit la scène supprimée à la modification suivante : il tombe sous Windows (une scène lue par le compositeur d'une autre garde son moteur EEVEE ; seul ce réglage, réécrit, le libère)"""
    scene.render.use_persistent_data = False
    fen = bpy.context.window_manager.windows
    if not any(w.screen.is_scrubbing for w in fen):
        bpy.data.scenes.remove(scene)
        return
    # la tête de lecture est tirée : scenes.remove y cherche une lecture en cours, n'en trouve pas, et Blender 5.3 tombe
    autre = next((s for s in bpy.data.scenes if s != scene and s.library is None), None)
    for w in [w for w in fen if w.scene == scene and autre]:
        w.scene = autre
    bpy.data.batch_remove([scene])


GREY = (.0232, .0232, .0232)                            # le fond d'une nouvelle compo : gris foncé, 2A2A2A à l'écran


def comp_camera(scene):
    return next((o for o in scene.objects if o.type == "CAMERA" and o.get("ak_camera") and "ak_cp_de" not in o), None)        # pas celle d'une compo filmée (filmed.py)


def _fond(scene):
    """Le fond de la compo. Quand elle montre le ciel d'une scène 3D, le sien attend de côté"""
    return scene.get(decor_marques.MONDE) if decor_marques.MARQUE in scene else scene.world


def set_background(scene, color):
    w = _fond(scene)
    if w is None or not w.get("ak_fond"):
        w = bpy.data.worlds.new("Fond compo")
        w["ak_fond"] = True
        if decor_marques.MARQUE in scene:
            scene[decor_marques.MONDE] = w
        else:
            scene.world = w
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    b = scene.world.node_tree.nodes.get(decor_marques.NOEUD) if decor_marques.MARQUE in scene and scene.world else None
    if b:
        b.inputs[0].default_value = (*color, 1.0)       # hors de la durée de la scène 3D, ou quand elle est cachée


def get_background(scene):
    w = _fond(scene)
    if w and w.get("ak_fond"):
        bg = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
        if bg:
            return tuple(bg.inputs["Color"].default_value)[:3]
    return (0.0, 0.0, 0.0)


KEPT = "ak_camera_3d"      # sur la compo repassée en 2D : sa caméra 3D, sortie de la scène avec ses clés, ses liens et ses réglages
FRAMING = ("show_safe_areas", "show_safe_center", "show_composition_thirds", "show_composition_center", "show_passepartout", "passepartout_alpha")


def _swap(scene, was, cam):
    """cam prend la place de was dans la compo ; les repères du cadre la suivent"""
    for c in list(was.users_collection) or [scene.collection]:
        c.objects.link(cam)
        if was.name in c.objects:
            c.objects.unlink(was)
    for n in FRAMING:
        setattr(cam.data, n, getattr(was.data, n))
    scene.camera = cam


def _aside(scene, cam):
    """La compo repasse en 2D : sa caméra 3D attend de côté, une caméra à plat la remplace"""
    flat = bpy.data.objects.new(cam.name, cam.data.copy())
    flat.data.animation_data_clear()
    flat["ak_camera"] = True
    _swap(scene, cam, flat)
    scene[KEPT] = cam
    return flat


def _back(scene, flat):
    """La caméra 3D revient comme on l'avait laissée. Une compo dupliquée entre-temps en reçoit une copie"""
    cam = scene[KEPT]
    if cam.users_scene or any(s != scene and s.get(KEPT) == cam for s in bpy.data.scenes):
        cam = cam.copy()
        cam.data = cam.data.copy()
        for d in (cam, cam.data):
            if d.animation_data and d.animation_data.action:
                d.animation_data.action = d.animation_data.action.copy()
    _swap(scene, flat, cam)
    del scene[KEPT]
    bpy.data.cameras.remove(flat.data)                  # l'objet part avec
    return cam


def place_camera(scene, mode):
    """2D = orthographique. 3D = perspective réglée pour que Z = 0 garde exactement le même cadre."""
    cam = comp_camera(scene)
    if cam is not None and decor_marques.MARQUE in scene:       # elle suit la caméra d'une scène 3D (decor.py)
        return cam
    if cam is None:
        cam = bpy.data.objects.new("Caméra compo", bpy.data.cameras.new("Caméra compo"))
        cam.data.show_passepartout = all(q.data.show_passepartout for q in bpy.data.objects if q.type == "CAMERA" and q.get("ak_camera"))      # « Voir autour de la compo » vaut pour tout le projet
        cam["ak_camera"] = True
        scene.collection.objects.link(cam)
    elif mode == "2D" and cam.data.type == "PERSP":
        cam = _aside(scene, cam)
    elif mode == "3D" and cam.data.type == "ORTHO" and scene.get(KEPT):
        cam = _back(scene, cam)
    big = max(size_units(scene))
    d = cam.data
    if scene.camera and mode == "3D" and d.type == "PERSP" and cam.users_scene:     # déjà en 3D : la caméra placée à la main reste où elle est, et celle qui filme aussi
        was = d.ortho_scale
        d.ortho_scale = big
        if abs(big - was) > 1e-5 and not cam.animation_data and tuple(cam.rotation_euler) == (0, 0, 0) and (cam.location - Vector((0, 0, was * d.lens / d.sensor_width))).length < 1e-4:
            cam.location.z = big * d.lens / d.sensor_width      # jamais touchée : elle suit la nouvelle taille
        return cam
    d.sensor_fit, d.sensor_width, d.lens = "AUTO", 36.0, 50.0
    d.clip_start, d.clip_end, d.passepartout_alpha = 0.5, 1000.0, 1.0
    d.ortho_scale = big
    d.type = "PERSP" if mode == "3D" else "ORTHO"
    cam.rotation_euler = (0, 0, 0)
    cam.location = (0, 0, big * d.lens / d.sensor_width if mode == "3D" else ORTHO_Z)
    scene.camera = cam
    cam.hide_select = mode != "3D"
    return cam


def deepen(scene):
    """Une compo à plat reçoit une caméra en perspective, sans que le cadre bouge → vrai si elle vient de changer"""
    if not scene.get("ak_compo") or scene.camera is None or scene.camera.data.type != "ORTHO" or decor_marques.MARQUE in scene:
        return False
    place_camera(scene, "3D")
    return True


def unpack(scene):
    """La scène de départ de Blender range tout dans un dossier « Collection » que personne n'a créé : un calque d'effets n'y toucherait ni le fond ni ce qui est dehors. Ses objets passent à la racine"""
    L = list(scene.collection.children)
    c = L[0] if len(L) == 1 else None
    if c is None or c.name not in reperes.usine("Collection", "Collection") or c.library or c.override_library or c.children or c.keys() or c.hide_viewport or c.hide_render or c.color_tag != "NONE":
        return
    if sum(c.name in s.collection.children for s in bpy.data.scenes) > 1 or any(o.instance_collection == c for o in bpy.data.objects):
        return
    for o in list(c.objects):
        if o.name not in scene.collection.objects:
            scene.collection.objects.link(o)
        c.objects.unlink(o)
    bpy.data.collections.remove(c)


def setup(scene, w, h, fps, seconds, color, mode, start=0):
    if "ak_compo" not in scene:
        unpack(scene)
        if scene.frame_current == 1:                    # la place de départ de Blender : un calque ajouté là commencerait une image trop tard
            scene.frame_current = start
    r = scene.render
    if decor_marques.MARQUE not in scene and "ak_compo" not in scene:      # sinon, le moteur et les couleurs sont ceux de la scène 3D, ou ceux qu'on a choisis depuis
        r.engine = "BLENDER_EEVEE"
        scene.view_settings.view_transform = "Standard"      # couleurs exactes, comme dans After
        scene.view_settings.look = "None"
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    tc.apply(scene, fps)
    scene.frame_start, scene.frame_end = start, start + max(1, round(seconds * r.fps / r.fps_base)) - 1    # After compte à partir de 0
    if "ak_compo" not in scene:
        scene[finesse.MARQUE] = finesse.JUSTE
    scene["ak_compo"] = True
    scene["ak_flou_vu"] = 1
    set_background(scene, color)
    place_camera(scene, mode)


def like(scene, model):
    """Mêmes taille, cadence, durée, fond et caméra qu'une autre compo"""
    r, cam = model.render, comp_camera(model)
    fps = r.fps / r.fps_base
    setup(scene, r.resolution_x, r.resolution_y, fps, (model.frame_end + 1 - model.frame_start) / fps, get_background(model), "3D" if cam and cam.data.type == "PERSP" else "2D", model.frame_start)
    scene.frame_end = model.frame_end
    scene.ak_tc_start, scene.ak_tc_drop, scene.ak_timeline = model.ak_tc_start, model.ak_tc_drop, model.ak_timeline
    for n in ("film_transparent", "use_motion_blur", "motion_blur_shutter", "filter_size"):
        setattr(scene.render, n, getattr(r, n))
    for n in ("taa_samples", "taa_render_samples"):
        setattr(scene.eevee, n, getattr(model.eevee, n))
    if decor_marques.MARQUE not in scene and decor_marques.MARQUE not in model:
        r.engine != scene.render.engine and setattr(scene.render, "engine", r.engine)
        for n in ("view_transform", "look", "exposure", "gamma"):
            setattr(scene.view_settings, n, getattr(model.view_settings, n))


def frame(context, region=None, r3=None):
    """Cadre de la compo dans la vue, en pixels : x0, y0, x1, y1. Vue tournée : le cadre tel qu'il serait droit, autour du même centre (voir canvas.py)"""
    region, r3, s = region or context.region, r3 or context.space_data.region_3d, context.scene
    cam = s.camera
    if not cam or not r3 or r3.view_perspective != "CAMERA":
        return None
    seen = r3.view_matrix.inverted()                    # la caméra telle que la vue l'a dessinée : pendant la lecture, l'objet a déjà une image d'avance
    p = [location_3d_to_region_2d(region, r3, seen @ v) for v in cam.data.view_frame(scene=s)]
    if any(q is None for q in p):
        return None
    return min(q.x for q in p), min(q.y for q in p), max(q.x for q in p), max(q.y for q in p)
