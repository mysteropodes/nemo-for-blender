"""Quelle compo montre un dossier, et lesquelles s'emboîtent"""
import json
import bpy
from mathutils import Vector
from . import dossier
from .comp import size_units

COMP, PLAN, KNOWN, FRAME, CROP, IPS, TITLE = "ak_cp", "ak_cp_plan", "ak_cp_vus", "ak_cp_cadre", "ak_cp_rogne", "ak_cp_ips", "ak_cp_titre"      # sur le contrôle : l'origine, l'ordre du contenu et les calques vus la dernière fois, le repère du cadre, le rognage, la cadence et le nom de l'origine


# ---------------------------------------------------------------- lecture
def comp_of(k):
    """La compo que montre ce contrôle de dossier"""
    s = k.get(COMP) if k is not None and dossier.is_ctl(k) else None
    return s if isinstance(s, bpy.types.Scene) else None


def shown(c):
    """La compo que montre ce dossier, ou None pour un dossier ordinaire"""
    return comp_of(dossier.ctl(c)) if isinstance(c, bpy.types.Collection) else None


def uses(scene):
    """Contrôles des compos posées directement dans celle-ci : ceux qu'un autre reflet a apportés n'en sont pas"""
    out = []

    def walk(c):
        for q in c.children:
            k = dossier.ctl(q)
            if k is not None and COMP in k:
                out.append(k)
            else:
                walk(q)
    if scene.library is None:
        walk(scene.collection)
    return out


def within(scene, name, title):
    """comp("…").layer("…") lu depuis la compo où elle est posée : le calque qui le montre ici. Pour les compos faites d'un seul calque (precomp_choix.py)"""
    for k in uses(scene):
        if comp_of(k).name == name and k.get("ak_cp_boite"):
            return next((x for x in dossier.folder_any(k).all_objects if x.get(OF) and x[OF].name == title), None)
    return None


def parts(scene):
    """Compos utilisées par celle-ci, à tous les étages"""
    out, todo = [], [scene]
    while todo:
        for k in uses(todo.pop()):
            s = comp_of(k)
            if s is not None and s not in out:
                out.append(s)
                todo.append(s)
    return out


def loops(scene, s):
    """Poser la compo s dans scene formerait-il une boucle ?"""
    return s == scene or scene in parts(s)


def said_loop(s):
    return f"« {s.name} » ne se pose pas ici : elle se retrouverait dans elle-même"


def host(scene, c):
    """La compo à qui appartient vraiment le contenu du dossier c"""
    while c is not None:
        s = shown(c)
        if s is not None:
            return s
        c = next((p for p in scene.collection.children_recursive if c.name in p.children), None)
    return scene


def refused(scene, items, dest):
    """La première compo, parmi ces calques et dossiers, qui se retrouverait dans elle-même"""
    home = host(scene, dest)
    for x in items:
        for c in [x, *x.children_recursive] if isinstance(x, bpy.types.Collection) else ():
            s = shown(c)
            if s is not None and loops(home, s):
                return s
    return None


def box(k):
    """Coins du cadre d'une compo posée, dans le repère de son contrôle"""
    s, f = comp_of(k), k.get(FRAME)
    if s is None or f is None:
        return None
    w, h = (v / 2 for v in size_units(s))
    return [f.matrix_parent_inverse @ Vector((x, y, z)) for x in (-w, w) for y in (-h, h) for z in (0, 0)]


def frames(o):
    """[(taille, repère)] des compos posées qui rognent ce calque. L'ombre d'une compo posée, elle, sort du cadre de cette compo"""
    try:
        names = json.loads(o.get("ak_fxs", "") or "[0, []]")[1]
    except (TypeError, ValueError, IndexError):
        return []
    L = [k for k in map(bpy.data.objects.get, names) if k and not (dossier.LOW in o and k == o.parent)]
    return [(list(k[CROP]), k[FRAME]) for k in L if k.get(CROP) and k.get(FRAME)]


def holes(net, o):
    """Pour la matière d'un calque : 1 dans le cadre des compos où il est posé, 0 dehors"""
    out = []
    for size, f in frames(o):
        if size and f:
            g = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord", object=f).outputs["Object"]}).outputs
            x, y = (net.math("LESS_THAN", net.math("ABSOLUTE", g[i]), size[i] / 2) for i in (0, 1))
            out.append(net.math("MULTIPLY", x, y))
    return out


OF, SEEN, NAMED, SPAN = "ak_cp_de", "ak_cp_vu", "ak_cp_nom", "ak_cp_bornes"     # sur un reflet : son calque d'origine, les deux empreintes, les deux noms, la durée de l'origine
HABIT = "ak_cp_habit"                                   # les réglages de l'exemplaire que porte ce reflet : expose_habit.py
A_LUI, SON_TEMPS = "ak_cp_media", "ak_cp_temps"         # le temps d'une vidéo échangée sur l'exemplaire : la vidéo du modèle, et son temps : expose_video.py
LINKS = (OF, SEEN, NAMED, SPAN, HABIT, A_LUI, SON_TEMPS)


def fresh(n):
    """Une copie faite par une commande ordinaire : un calque de plus, ou une compo posée une fois de plus"""
    for k in (*LINKS, PLAN, KNOWN):
        if k in n:
            del n[k]
