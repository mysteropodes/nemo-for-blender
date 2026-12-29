"""Le rendu d'une compo montrée par sa caméra (filmed.py) : le compositeur calcule la scène qui la filme, puis pose son image à la place de la feuille."""
import os
import tempfile
import bpy
import numpy as np
from . import comp_lu, filmed, fx, fx_table
from .comp import size_units
from .filmed import picture, roll, throw
from .fusion_menage import clean, empty
from .film_marques import SHEET
from .fusion_ordre import TEMP
from .net import Net
from .reperes import SHOT
from .temps_lecture import REEL

UV = "ak_repere"                                        # les coordonnées de la feuille, en deux morceaux pour rester précises


def tints(k):
    """[(dossier, effets de couleur)] que la feuille reçoit, à refaire au rendu"""
    out = {}
    for i, kind, on_, h in fx.full(k[SHEET]):
        if h is not None and on_ and kind in fx_table.TINT:
            out.setdefault(h, []).append([i % 100, kind, on_])
    return out.items()


def _fit(k, t, scene):
    """Blender rend toutes les scènes à la taille de la compo qui se rend : la caméra cadre plus large, et l'on ne garde que le cadre de la compo filmée → (part de la largeur, part de la hauteur)"""
    s, eye_ = comp_lu.comp_of(k), t.camera
    cam = eye_.copy()
    cam.data = d = eye_.data.copy()
    t.collection.objects.link(cam)
    t.camera = cam
    r, R = s.render, scene.render
    w, h = r.resolution_x * r.pixel_aspect_x, r.resolution_y * r.pixel_aspect_y
    W, H = R.resolution_x * R.pixel_aspect_x, R.resolution_y * R.pixel_aspect_y
    t.render.pixel_aspect_x, t.render.pixel_aspect_y = R.pixel_aspect_x, R.pixel_aspect_y
    wide = d.sensor_fit == "HORIZONTAL" or d.sensor_fit == "AUTO" and w >= h
    sensor = d.sensor_height if d.sensor_fit == "VERTICAL" else d.sensor_width
    across, upright = (sensor, sensor * h / w) if wide else (sensor * w / h, sensor)
    t.render.resolution_x, t.render.resolution_y = R.resolution_x, R.resolution_y
    tall = W / H >= w / h                               # l'image d'ici est plus large : on cale sur la hauteur
    new = upright if tall else across
    d.sensor_fit = "VERTICAL" if tall else "HORIZONTAL"
    d.sensor_width = d.sensor_height = new
    k_ = sensor / new
    for path, q in (("shift_x", k_), ("shift_y", k_), ("ortho_scale", 1 / k_)):
        if abs(q - 1) > 1e-7:
            v = getattr(d, path)
            d.driver_remove(path)                       # un pilote passe avant les clés
            x = d.driver_add(path).driver
            n = x.variables.new()
            n.name = "v"
            n.targets[0].id_type, n.targets[0].id, n.targets[0].data_path = "CAMERA", eye_.data, path
            x.expression = f"v*{q:.9g}"
            setattr(d, path, v * q)
    return ((w / h) / (W / H), 1.0) if tall else (1.0, (W / H) / (w / h))


def take(k, scene, n):
    """Pour un rendu : la scène qui filme, et la part de son image que tient le cadre"""
    t = roll(k, f"{TEMP}prise {n}")
    t[REEL] = scene
    t.use_fake_user = True                              # les tranches la montrent en décor, ce que Blender ne compte pas : sans cela, elle manquerait dans le projet enregistré
    part = _fit(k, t, scene) if t.camera is not None else (1.0, 1.0)
    t.frame_current, t.frame_subframe = scene.frame_current, scene.frame_subframe
    for l in t.view_layers:
        l.update()
    return t, part


def develop(k, scene):
    """Rend l'image de la compo filmée dans sa feuille, sans la vue : pour un export"""
    t = roll(k, TEMP + "développe")
    if t.camera is None:
        return throw(t)
    t[REEL] = scene
    t.frame_set(scene.frame_current)
    im = t.render.image_settings
    im.media_type, im.file_format, im.color_mode, im.color_depth = "IMAGE", "OPEN_EXR", "RGBA", "32"
    with tempfile.TemporaryDirectory(prefix="nemokit_film_") as d:
        t.render.filepath = os.path.join(d, "prise.exr")
        for l in t.view_layers:
            l.update()
        bpy.ops.render.render(write_still=True, scene=t.name)
        x = bpy.data.images.load(t.render.filepath)
        img, a = picture(k[SHEET]), np.empty(len(x.pixels), np.float32)
        x.pixels.foreach_get(a)
        if tuple(img.size) != tuple(x.size):
            img.scale(*x.size)
        img.pixels.foreach_set(a)
        img.update()
        bpy.data.images.remove(x)
    clean()
    for f in filmed.stale:
        f()


def grid(k, scene, n):
    """Une scène où la feuille, un peu plus grande que nature, écrit ses propres coordonnées : dit à chaque pixel d'ici quel pixel de l'image filmée il montre"""
    p = k[SHEET]
    name = f"{TEMP}repère {n}"
    w, h = size_units(comp_lu.comp_of(k))
    from .layers import plane_mesh
    q, m = bpy.data.objects.new(name, plane_mesh(name, w * 1.3, h * 1.3)), bpy.data.materials.new(name)
    q.data.materials.append(m)
    q.parent = p.parent
    q.matrix_parent_inverse = p.matrix_parent_inverse
    m.node_tree.nodes.clear()
    net = Net(m.node_tree)
    at = net.vec("MULTIPLY_ADD", net("ShaderNodeTexCoord").outputs["Object"], (1 / w, 1 / h, 0), (.5, .5, 0))
    big = net.vec("SNAP", at, (1 / 64, 1 / 64, 1 / 64))
    for x, v in ((UV + "_gros", big), (UV + "_fin", net.vec("SUBTRACT", at, big))):
        a = net("ShaderNodeOutputAOV", {0: v})
        a.aov_name = x
    net("ShaderNodeOutputMaterial", {0: net("ShaderNodeEmission").outputs[0]})
    u = scene.copy()
    u.name = name
    for x in ("ak_compo", SHOT):
        if x in u:
            del u[x]
    empty(u)
    u.collection.objects.link(q)
    u.camera, u.world, u.compositing_node_group, u.background_set = scene.camera, None, None, None
    if u.camera.data.dof.use_dof:                       # floues, ces coordonnées ne voudraient plus rien dire
        u.camera = u.camera.copy()
        u.camera.data = u.camera.data.copy()
        u.camera.data.dof.use_dof, u.camera.name = False, name
        u.collection.objects.link(u.camera)
    r = u.render
    r.engine, r.film_transparent, r.use_motion_blur, r.filter_size, r.use_compositing, r.use_freestyle = "BLENDER_EEVEE", True, False, 0.0, False, False
    u.eevee.taa_render_samples, u.eevee.use_shadows = 1, False      # elle n'écrit que des coordonnées
    for l in list(u.view_layers)[1:]:
        u.view_layers.remove(l)
    l = u.view_layers[0]
    l.use = True
    for x in (UV + "_gros", UV + "_fin"):
        l.aovs.add().name = x
    l.update()
    return u


def lay(net, img, u, part):
    """L'image filmée, mise en place"""
    rl = net("CompositorNodeRLayers")
    rl.scene = u
    at = net.vec("ADD", rl.outputs[UV + "_gros"], rl.outputs[UV + "_fin"])
    at = net.vec("MULTIPLY_ADD", at, (*part, 0), (.5 - part[0] / 2, .5 - part[1] / 2, 1))        # la troisième vaut l'opacité, pour ce nœud
    n = net("CompositorNodeMapUV", {"Image": img, "UV": at})
    for i in ("Extension X", "Extension Y"):
        if i in n.inputs:
            n.inputs[i].default_value = "Extend"
    return n.outputs[0]
