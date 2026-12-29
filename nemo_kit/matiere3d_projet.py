"""Poser sur un objet 3D une matière faite avec les nœuds de Blender, sans quitter la compo, puis reprendre celle d'avant. L'objet la porte lui-même : une forme partagée avec d'autres objets n'en change pas."""
import bpy
from . import matiere3d, matiere3d_aspects as aspects

MONTRE = "ak_affiche"                                    # sur une matière faite par compo_objet.py : la compo qu'elle affiche
AVANT = "ak_avant3d"                                    # sur l'objet : à qui étaient ses matières, une lettre par emplacement ; celles qu'il portait lui-même suivent, numérotées


def liste():
    """Les matières du projet qui vont à un objet 3D : ni les nôtres, ni celles des calques"""
    prises = {m for o in bpy.data.objects if "ak_calque" in o or "ak_ctl" in o for s in o.material_slots if (m := s.material)}
    return sorted((m for m in bpy.data.materials if not m.is_grease_pencil and matiere3d.RECETTE not in m and m not in prises and MONTRE not in m and not m.name.startswith((".", "AK "))), key=lambda m: m.name.lower())


def vraie(s):
    """La matière de cet emplacement, sous la jumelle qui la cache"""
    m = s.material
    return m.get(matiere3d.DE) if m is not None and matiere3d.RECETTE in m else m


def portees(o):
    """Les matières de Blender que montre cet objet, ou ce qu'il porte"""
    return list(dict.fromkeys(m for q in matiere3d.corps(o) for s in q.material_slots if (m := vraie(s)) is not None))


def pose(o, m):
    """m partout sur cet objet et ce qu'il porte. Nos aspects s'en vont : ils passeraient devant"""
    for q in (o, *o.children_recursive):
        if aspects.numero(q) is not None:
            aspects.retire(q)
    met(o, lambda _q, _avant: m)


def met(o, donne):
    """À chaque corps q que commande cet objet, donne(q, m) remplace chacune de ses matières m. Ses aspects restent, par-dessus"""
    for q in matiere3d.corps(o):
        echange(q, donne)
    matiere3d.refait(o)


def echange(q, donne):
    matiere3d.deshabille(q)
    if not q.material_slots:
        if q.data.library is not None:
            return
        q.data.materials.append(None)
    if AVANT not in q:
        q[AVANT] = "".join(s.link[0] for s in q.material_slots)
        for n, s in enumerate(q.material_slots):
            if s.link == "OBJECT" and s.material is not None:
                q[f"{AVANT}{n}"] = s.material
    L = [s.material for s in q.material_slots]
    faites = {m: donne(q, m) for m in dict.fromkeys(L)}
    for s, m in zip(q.material_slots, L):
        s.link = "OBJECT"
        s.material = faites[m]


def posee(o):
    return any(AVANT in q for q in matiere3d.corps(o))


def reprend(o):
    """Les matières d'avant la première qu'on a posée"""
    for q in matiere3d.corps(o):
        L = q.pop(AVANT, None)
        if L is None:
            continue
        matiere3d.deshabille(q)
        for n, s in enumerate(q.material_slots):
            s.material = q.pop(f"{AVANT}{n}", None)
            if L[n:n + 1] != "O":
                s.link = "DATA"
    matiere3d.refait(o)
