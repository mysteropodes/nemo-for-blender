"""Combien de pixels de l'image pour un pixel de la compo : au rendu, la définition choisie ; dans la vue, son zoom.
Les effets qui étalent les pixels (flou, mosaïque, ombre…) s'y règlent, et montrent dans la vue ce que donnera le rendu."""
import bpy
from bpy.app.handlers import persistent

ZOOM, PART = "ak_zoom_vue", "ak_vue_partielle"         # deux nœuds : l'échelle connue, et si l'image ne montre qu'une partie du cadre
_wait = {}


def pixels(net, img, scene):
    """La taille de l'image, mesurée par le compositeur, rapportée à celle de la compo. Une image rognée ne dit plus son échelle : on prend celle qu'on connaît.
    La mesure voit seule un rognage qui change les proportions ; pour les autres, le rendu et la vue le disent"""
    r = scene.render
    d = net("ShaderNodeSeparateXYZ", {0: net("CompositorNodeImageInfo", {0: img}).outputs["Dimensions"]}).outputs
    x, y = net.math("DIVIDE", d[0], float(r.resolution_x)), net.math("DIVIDE", d[1], float(r.resolution_y))
    known = []
    for name, v in zip((ZOOM, PART), _final(scene)):
        n = net("ShaderNodeValue")
        n.name = name
        n.outputs[0].default_value = v
        known.append(n.outputs[0])
    odd = net.math("GREATER_THAN", net.math("ABSOLUTE", net.math("SUBTRACT", x, y)), 1.5 / min(r.resolution_x, r.resolution_y))
    cut = net.math("MAXIMUM", odd, known[1])
    return net.math("ADD", net.math("MULTIPLY", cut, known[0]), net.math("MULTIPLY", net.math("SUBTRACT", 1.0, cut), x))


def _final(scene):
    """(échelle, rognée) au rendu"""
    r = scene.render
    full = scene["ak_taille"][0] if "ak_taille" in scene else r.resolution_x       # export à une autre taille : export.py a changé celle de la compo
    return r.resolution_x / full * r.resolution_percentage / 100, float(r.use_border and r.use_crop_to_border)


def _put(scene, zoom, part):
    g = scene.compositing_node_group
    for n in g.nodes if g else ():
        v = zoom if n.name.startswith(ZOOM) else part if n.name.startswith(PART) else None
        if v is not None and abs(n.outputs[0].default_value - v) > 1e-3:
            n.outputs[0].default_value = v


def _later():
    name, *v = _wait.pop("vue", ("", 1.0, 0.0))
    s = bpy.data.scenes.get(name)
    if s and not bpy.app.is_job_running("RENDER"):
        _put(s, *v)


def seen(scene, zoom, part):
    """La vue vient de se dessiner à ce zoom : l'arbre le saura juste après, jamais pendant le dessin ni pendant un rendu"""
    g = scene.compositing_node_group
    n = g and (g.nodes.get(ZOOM), g.nodes.get(PART))
    if not n or None in n or all(abs(q.outputs[0].default_value - v) <= 1e-3 for q, v in zip(n, (zoom, part))) or bpy.app.is_job_running("RENDER"):
        return
    _wait["vue"] = scene.name, zoom, float(part)
    if not bpy.app.timers.is_registered(_later):
        bpy.app.timers.register(_later, first_interval=0)


@persistent
def _render(scene, *_a):
    _put(scene, *_final(scene))


@persistent
def _save(*_a):
    """Le fichier garde les valeurs du rendu : il sort juste même dans un Blender sans le kit"""
    for s in bpy.data.scenes:
        _put(s, *_final(s))


HOOKS = (("render_init", _render), ("save_pre", _save))


def register():
    for k, f in HOOKS:
        getattr(bpy.app.handlers, k).append(f)


def unregister():
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
    for k, f in HOOKS:
        if f in getattr(bpy.app.handlers, k):
            getattr(bpy.app.handlers, k).remove(f)
