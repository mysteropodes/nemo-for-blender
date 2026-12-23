"""Compo posée dans une autre : ses marques, et ce qu'elles disent. Qui montre quoi, d'où vient chaque reflet. Ne change rien au projet ; le reste est dans comp_layer.py"""
import json
import bpy
from . import folders, precomp

COMP, PLAN, KNOWN, FRAME, CROP, IPS, TITLE = "ak_cp", "ak_cp_plan", "ak_cp_vus", "ak_cp_cadre", "ak_cp_rogne", "ak_cp_ips", "ak_cp_titre"      # sur le contrôle : l'origine, l'ordre du contenu et les calques vus la dernière fois, le repère du cadre, le rognage, la cadence et le nom de l'origine
OF, SEEN, NAMED, SPAN = "ak_cp_de", "ak_cp_vu", "ak_cp_nom", "ak_cp_bornes"     # sur un reflet : son calque d'origine, les deux empreintes, les deux noms, la durée de l'origine
EDGE, HERE = "ak_cadre", "ak_cp_ici"                    # sur le repère du cadre ; sur une compo qui en contient une autre
LINKS = (OF, SEEN, NAMED, SPAN)


# ---------------------------------------------------------------- lecture
def comp_of(k):
    """La compo que montre ce contrôle de dossier"""
    s = k.get(COMP) if k is not None and precomp.is_ctl(k) else None
    return s if isinstance(s, bpy.types.Scene) else None


def shown(c):
    """La compo que montre ce dossier, ou None pour un dossier ordinaire"""
    return comp_of(precomp.ctl(c)) if isinstance(c, bpy.types.Collection) else None


def source(o):
    s = o.get(OF)
    return s if isinstance(s, bpy.types.Object) else None


def title(x):
    """Le nom à montrer : celui du calque d'origine, sans le numéro que Blender ajoute aux reflets"""
    o = precomp.ctl(x) if isinstance(x, bpy.types.Collection) else x
    for _ in range(12):
        s = source(o) if o is not None else None
        if s is None:
            break
        o = s
        x = (precomp.folder_any(o) or o) if precomp.is_ctl(o) else o
    return x.name


def uses(scene):
    """Contrôles des compos posées directement dans celle-ci : ceux qu'un autre reflet a apportés n'en sont pas"""
    out = []

    def walk(c):
        for q in c.children:
            k = precomp.ctl(q)
            if k is not None and COMP in k:
                out.append(k)
            else:
                walk(q)
    if scene.library is None:
        walk(scene.collection)
    return out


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


def scan(scene, k=None):
    """Arbre des calques d'une compo, ou de ce qu'un calque-compo en montre. Caméras et lumières restent chez elles"""
    def prune(ns):
        return [n if n[0] == "OBJ" else ["COLL", n[1], prune(n[2])] for n in ns if n[0] == "COLL" or n[1].type not in {"CAMERA", "LIGHT"}]
    nodes = folders.tree(scene)
    if k is not None:
        nodes = folders.branch(nodes, precomp.folder(k, scene)) or []
    else:
        for c in scene.collection.children_recursive:
            if c.get("ak_dossier") and precomp.ctl(c) is None:
                precomp.make(scene, c, False)
    return prune(nodes)


def every(nodes):
    """Tous les objets d'un arbre : calques et contrôles de dossiers, dans l'ordre"""
    out = []
    for n in nodes:
        x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
        if x is not None:
            out.append(x)
        if n[0] == "COLL":
            out += every(n[2])
    return out


def links(s, nodes):
    """{reflet: calque d'origine}, pour les reflets encore bons"""
    out, taken, here = {}, set(), set(s.objects)
    for m in every(nodes):
        x = source(m)
        if x is not None and x in here and x not in taken:
            taken.add(x)
            out[m] = x
    return out


def mine(nodes):
    """Le même, vu d'ici seulement : dit si l'ordre ou le contenu a changé sur place. Un reflet y garde son nom d'avant, le renommer n'est pas le déplacer"""
    def name(x):
        return x[NAMED][0] if NAMED in x else x.name

    def walk(ns):
        out = []
        for n in ns:
            x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
            out.append(name(x) if n[0] == "OBJ" else [name(x), n[1].ak_hide, n[1].ak_guide, precomp.T().folder_tag(n[1]), n[1].ak_mode, walk(n[2])])
        return out
    return json.dumps(walk(nodes), ensure_ascii=False)


def _living(nodes, s):
    """L'arbre d'une compo posée, sans les reflets dont l'origine a été effacée : un dossier défait laisse son contenu"""
    here, out = set(s.objects), []
    for n in nodes:
        x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
        dead = SEEN in x and source(x) not in here
        if n[0] == "COLL":
            inside = _living(n[2], s)
            out += inside if dead else [["COLL", n[1], inside]]
        elif not dead:
            out.append(n)
    return out


def plan(nodes, of=None):
    """L'ordre et le rangement, écrits avec les noms des calques d'origine"""
    def walk(ns):
        out = []
        for n in ns:
            x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
            name = x.name if of is None else of[x].name if x in of else "?" + x.name
            out.append(name if n[0] == "OBJ" else [name, n[1].ak_hide, n[1].ak_guide, precomp.T().folder_tag(n[1]), n[1].ak_mode, walk(n[2])])
        return out
    return json.dumps(walk(nodes), ensure_ascii=False)
