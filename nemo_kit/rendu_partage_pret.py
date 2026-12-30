"""Un rendu à plusieurs machines : ce projet peut-il se calculer ailleurs, image par image, et donner la même chose ? Sinon on dit pourquoi, et il se rend ici, seul."""
import os
import bpy
from . import partage_sur, projet_lu as P
from .apercu_fiche import HISTOIRE
from .rive_options import CLE

SANS_IMAGE = (bpy.types.Text, bpy.types.Brush, bpy.types.Screen, bpy.types.WorkSpace, bpy.types.Palette, bpy.types.PaintCurve, bpy.types.VectorFont, bpy.types.Sound)       # leurs chemins ne changent rien à l'image, ou voyagent autrement


def cites(x, vus):
    """Les fichiers que citent les réglages de x, à n'importe quelle profondeur. Comme partage_sur, qui les coupe chez l'autre"""
    if (x.as_pointer(), x.bl_rna.identifier) in vus:
        return
    vus.add((x.as_pointer(), x.bl_rna.identifier))
    for p in x.bl_rna.properties:
        if p.identifier == "library_weak_reference":    # d'où venait une copie, comme les brosses de Blender : plus rien ne s'y lit
            continue
        if p.type == "STRING" and p.subtype in {"FILE_PATH", "DIR_PATH"} and p.identifier != "filepath_raw" and not isinstance(x, bpy.types.RenderSettings):
            v = getattr(x, p.identifier)
            if v and v != "//":
                yield v
        elif p.type in {"POINTER", "COLLECTION"} and p.identifier != "rna_type" and p.fixed_type.identifier in partage_sur._menent() and not partage_sur._bloc(p):
            q = getattr(x, p.identifier)
            for k in (q if p.type == "COLLECTION" else (q,)):
                if k is not None:
                    yield from cites(k, vus)


def _simule(x):
    """Une image qui dépend des précédentes ne se calcule pas dans le désordre"""
    if isinstance(x, bpy.types.Object):
        return any(m.type in HISTOIRE for m in x.modifiers)
    if isinstance(x, bpy.types.NodeTree):
        return any("SimulationInput" in n.bl_idname for n in x.nodes)
    return isinstance(x, bpy.types.Scene) and x.rigidbody_world is not None


def _projet(chemins):
    chez_blender = os.path.normpath(bpy.utils.resource_path("LOCAL"))       # ses brosses : chacun a les mêmes
    for x in partage_sur.tout():
        if x.library is not None and P.full(x.library.filepath).startswith(chez_blender):
            continue
        if x.library is not None:
            return "le projet lit un autre fichier .blend"
        if isinstance(x, bpy.types.Object) and CLE in x:
            return "un calque Rive"
        if _simule(x) or getattr(x, "node_tree", None) is not None and x.node_tree.is_embedded_data and _simule(x.node_tree):
            return "une simulation, qui se calcule image après image"
        if isinstance(x, SANS_IMAGE) or isinstance(x, bpy.types.Image) and x.packed_file or not getattr(x, "users", 1):
            continue
        for v in cites(x, set()):
            p = P.full(v)
            if p not in chemins and os.path.exists(p):
                return f"un fichier qui ne voyage pas : {os.path.basename(p)}"
    return ""


def _compo(s):
    r = s.render
    if s.frame_step != 1 or r.use_multiview or r.use_border:
        return "un réglage de sortie particulier"
    return "" if s.camera else "aucune caméra"


def raison(scenes, medias, chemins):
    """Pourquoi ce projet ne peut pas se rendre à plusieurs, ou "". chemins : ce que medias.liste() a rendu avec ses fiches"""
    gros = next((n for F in medias.fichiers.values() for n, p in F.items() if os.path.isfile(p) and not medias._part(p)), None)
    if gros:
        return f"un fichier trop gros pour voyager : {gros}"
    return next((t for t in map(_compo, scenes) if t), "") or _projet(chemins)
