"""Le flou de profondeur entre les calques 3D : net là où l'on fait le point, de plus en plus flou devant et derrière.
Le flou ordinaire de Blender se fait après coup, d'après la profondeur de l'image ; or des calques à demi transparents n'en ont pas, et même le calque net devient flou.
Ici chaque calcul de l'image part d'un point différent de l'objectif : c'est juste pour tout, bords, ombres et transparences compris. Il en faut seulement assez."""
import math
import bpy
from . import decor_marques
from .comp import PX, comp_camera, deepen
from .eclairage import NETTE, tient

PROFONDEUR = "ak_profondeur"                            # sur la compo : le flou est à nous ; celui d'un projet d'avant se rend comme avant
PLUS = 256                                             # calculs par image, au rendu


def camera(scene):
    c = scene.camera
    return c if c and c.type == "CAMERA" and c.get("ak_camera") else comp_camera(scene)


def possible(scene):
    return bool(scene.get("ak_compo")) and decor_marques.MARQUE not in scene


def actif(scene):
    c = camera(scene)
    return PROFONDEUR in scene and c is not None and c.data.type == "PERSP" and c.data.dof.use_dof


def _un(d, loin):
    """L'ouverture qui floute de 1 % de la largeur du cadre un calque infiniment loin"""
    f = d.lens / 1000
    return f * f / max(loin - f, 1e-4) / (d.sensor_width / 1000) / .01


def dose(d):
    """Le flou, en % de la largeur du cadre, pour le plus lointain"""
    return _un(d, distance(d)) / max(d.dof.aperture_fstop, 1e-6)


def ouvre(d, v):
    d.dof.aperture_fstop = _un(d, distance(d)) / max(v, .01)


def distance(d, dg=None):
    """À quelle distance de la caméra l'image est nette. dg : tel que Blender l'a calculé pour cette image"""
    o, c = d.dof.focus_object, next((c for c in bpy.data.objects if c.type == "CAMERA" and c.data == d), None)
    if o is None or c is None:
        return max(.01, (c.evaluated_get(dg).data if dg and c else d).dof.focus_distance)
    if dg:
        o, c = o.evaluated_get(dg), c.evaluated_get(dg)
    return max(.01, -(c.matrix_world.normalized().inverted() @ o.matrix_world.translation).z)


def etranger(scene):
    """Un flou de profondeur qui n'est pas le nôtre : celui d'une scène 3D ou d'un projet d'avant, que la vue de Blender montre elle-même"""
    c = scene.camera
    return c.data.dof.use_dof and PROFONDEUR not in scene


def _met(c, d):
    tient(c, NETTE, d * PX, c.data, "dof.focus_distance", 1 / PX, "De la caméra à ce qui est net, en pixels", min=1.0)
    bpy.context.view_layer.update()


def _plan(c):
    """À quelle distance, droit devant la caméra, se trouve le plan de la compo"""
    vers, haut = -c.matrix_world.col[2].z, c.matrix_world.translation.z
    return max(.01, -haut / vers if vers < -.05 else haut)


def allume(scene, on, cible=None):
    """cible : le calque net. Sans lui, le point se fait sur le plan de la compo → la compo vient-elle de passer en 3D"""
    neuve = on and deepen(scene)
    c, e = camera(scene), scene.eevee
    f = c.data.dof
    if on:
        if PROFONDEUR not in scene:
            scene[PROFONDEUR] = 1
            bpy.context.view_layer.update()
            _met(c, _plan(c))
            f.use_dof = True
            ouvre(c.data, 4.0)
        e.use_bokeh_jittered, e.bokeh_overblur, e.bokeh_max_size = True, 0.0, 0.0      # une taille nulle éteint l'autre flou, qui ramollirait d'un pixel le calque net
        if cible is not None:
            v = dose(c.data)
            f.focus_object = cible
            ouvre(c.data, v)
    elif PROFONDEUR in scene:
        e.use_bokeh_jittered, e.bokeh_overblur, e.bokeh_max_size = False, 5.0, 100.0    # les réglages d'origine de Blender
    f.use_dof = on
    return neuve


def libre(c):
    """Le point garde sa distance d'aujourd'hui, mais ne suit plus de calque"""
    f = c.data.dof
    d, f.focus_object = distance(c.data), None
    _met(c, d)


def regle(scene, choix):
    """Avant un export : assez de calculs pour que le flou ne montre pas ses points, d'autant plus qu'il est large"""
    if choix == "VITE" or not actif(scene):
        return
    r, e = scene.render, scene.eevee
    large = dose(camera(scene).data) / 100 * r.resolution_x * r.resolution_percentage / 100
    e.taa_render_samples = max(e.taa_render_samples, min(PLUS, int(math.pi / 4 * (large / 3) ** 2)))
