"""Combien de fois Blender calcule chaque image pour lisser les bords. 64 est son réglage ; à plat, 16 donnent la même image à l'œil, trois fois plus vite. Un flou de mouvement ou une scène éclairée garde les 64."""
from . import ombres

MARQUE = "ak_finesse"                                   # sur les compos nées depuis la 0.8.8 : une plus ancienne se rend comme avant tant qu'on ne choisit rien
VITE, FIN = 16, 64
CHOIX = [("AUTO", "Automatique", "Rapide pour une compo à plat ; soignée avec un flou de mouvement ou une scène 3D. Un projet plus ancien se rend comme avant"),
         ("VITE", "Rapide", "16 calculs par image. Un flou de mouvement peut montrer des marches"), ("FIN", "Soignée", "64 calculs par image")]


def _opaque(o):
    """Une matière d'un objet 3D, qui compte sur le nombre de calculs pour sa transparence"""
    return any(q.material and q.material.surface_render_method != "BLENDED" for q in o.material_slots)


def plate(scene):
    """Rien qui demande beaucoup de calculs : ni flou de mouvement, ni profondeur de champ, ni lampe, ni objet 3D"""
    c = scene.camera
    if scene.render.use_motion_blur or c and c.type == "CAMERA" and c.data.dof.use_dof or not ombres.inutiles(scene):
        return False
    return not any(_opaque(o) for o in {*scene.objects, *ombres.instances(scene)} if not o.hide_render)


def regle(scene, choix):
    """Avant un export, qui garde le réglage de la compo et le remet"""
    e = scene.eevee
    if choix == "VITE" or choix == "AUTO" and MARQUE in scene and e.taa_render_samples == FIN and plate(scene):
        e.taa_render_samples = min(VITE, e.taa_render_samples)
    elif choix == "FIN":
        e.taa_render_samples = max(FIN, e.taa_render_samples)
