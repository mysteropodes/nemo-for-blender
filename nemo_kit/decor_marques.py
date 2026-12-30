"""Les marques d'une scène 3D posée dans une compo (decor.py), et ce qu'elles disent à ceux qui parcourent les calques."""
import bpy

MARQUE = "ak_decor"                                     # sur la compo : la scène 3D qu'elle montre ; sur son calque : 1
MONDE = "ak_decor_monde"                                # sur la compo : le fond qu'elle avait avant
NOEUD = "ak_decor_fond"                                 # dans le ciel de la compo : le nœud qui porte sa propre couleur de fond
PROF = "ak_profondeur"                                  # sur le calque : à quelle distance de la caméra de la scène se tient le plan de la compo
MODELE = "ak_modele3d"                                  # sur un calque : le dossier des objets de son modèle 3D (modele3d.py)
FOND = -5e3                                             # rang du calque dans la pile : sous tous les autres. Ce qui passe devant se lit dans la profondeur


_loin = set()                                           # les objets de la scène 3D qu'on voit dans la compo ouverte, par leur identité : la timeline les montre, mais ils vivent dans leur scène (decor_objets.py)


def ailleurs(o):
    """Est-ce un objet d'une scène 3D, montré dans la timeline d'une compo sans en être un calque ?"""
    return bool(_loin) and o.session_uid in _loin and MARQUE in bpy.context.scene


def rafraichit(o):
    """Le montrer de nouveau à Blender. Un objet d'une scène posée y perdrait ses liens vers son groupe : on n'y rafraîchit que sa place et sa forme"""
    o.update_tag(**({"refresh": {"OBJECT", "DATA"} if o.data is not None else {"OBJECT"}} if ailleurs(o) else {}))


def est(o):
    """Ce calque est-il une scène 3D ?"""
    return getattr(o, "type", None) == "EMPTY" and MARQUE in o      # un dossier n'a pas de type


def modele(o):
    """Ce calque est-il un modèle 3D importé ?"""
    return isinstance(o, bpy.types.Object) and MODELE in o


def du(scene):
    """Le calque de la scène 3D posée dans cette compo, ou None"""
    return next((o for o in scene.objects if est(o)), None) if MARQUE in scene else None


def scenes3d(compos):
    """Les scènes 3D que montrent ces compos"""
    return {q for q in (s.get(MARQUE) for s in compos) if isinstance(q, bpy.types.Scene)}


def sans(op, L):
    """Ces calques, sans la scène 3D : elle suit la caméra de sa compo, elle ne se copie pas et ne se range pas ailleurs"""
    out = [o for o in L if not (isinstance(o, bpy.types.Object) and est(o))]
    if op is not None and len(out) < len(L):
        op.report({"INFO"}, "La scène 3D ne se copie pas et ne se range pas ailleurs : régler son début et sa fin, la masquer ou la remplacer")
    return out


def lache(op, context):
    """Ne plus choisir la scène 3D, avant une commande qui copierait ou effacerait ce qui est choisi"""
    for o in set(context.selected_objects) - set(sans(op, context.selected_objects)):
        o.select_set(False)
