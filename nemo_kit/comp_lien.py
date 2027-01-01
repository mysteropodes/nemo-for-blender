"""Compo posée dans une autre : ses marques, et ce qu'elles disent. Qui montre quoi, d'où vient chaque reflet. Ne change rien au projet ; le reste est dans comp_layer.py"""
import json
import bpy
from . import dossier, dossiers_lus, precomp
from .comp_lu import NAMED, OF, SEEN, shown
from .film_marques import filmed_
from .reperes import T

EDGE, HERE = "ak_cadre", "ak_cp_ici"                    # sur le repère du cadre ; sur une compo qui en contient une autre


def source(o):
    s = o.get(OF)
    return s if isinstance(s, bpy.types.Object) else None


def title(x):
    """Le nom à montrer : celui du calque d'origine, sans le numéro que Blender ajoute aux reflets"""
    o = dossier.ctl(x) if isinstance(x, bpy.types.Collection) else x
    for _ in range(12):
        s = source(o) if o is not None else None
        if s is None:
            break
        o = s
        x = (dossier.folder_any(o) or o) if dossier.is_ctl(o) else o
    return x.name


def scan(scene, k=None, eyes=False):
    """Arbre des calques d'une compo, ou de ce qu'un calque-compo en montre. Caméras et lumières restent chez elles, sauf dans une compo filmée (filmed.py), qui a besoin des siennes. eyes : les garder, pour comparer avec une compo filmée"""
    def prune(ns, eyes):
        return [n if n[0] == "OBJ" else ["COLL", n[1], prune(n[2], eyes or filmed_(dossier.ctl(n[1])))] for n in ns if n[0] == "COLL" or eyes or n[1].type not in {"CAMERA", "LIGHT"}]
    nodes = dossiers_lus.tree(scene)
    if k is not None:
        nodes = dossiers_lus.branch(nodes, dossier.folder(k, scene)) or []
    else:
        for c in scene.collection.children_recursive:
            if c.get("ak_dossier") and dossier.ctl(c) is None:
                try:
                    precomp.make(scene, c, False)
                except AttributeError:                  # Blender dessine, rien ne peut changer : ce dossier attend le prochain passage
                    nodes = _menes(nodes)
                    break
    return prune(nodes, eyes or filmed_(k))


def _menes(ns):
    """L'arbre sans les dossiers qui n'ont pas de contrôle"""
    return [n if n[0] == "OBJ" else ["COLL", n[1], _menes(n[2])] for n in ns if n[0] == "OBJ" or dossier.ctl(n[1]) is not None]


def every(nodes):
    """Tous les objets d'un arbre : calques et contrôles de dossiers, dans l'ordre"""
    out = []
    for n in nodes:
        x = n[1] if n[0] == "OBJ" else dossier.ctl(n[1])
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
            x = n[1] if n[0] == "OBJ" else dossier.ctl(n[1])
            out.append(name(x) if n[0] == "OBJ" else [name(x), n[1].ak_hide, n[1].ak_guide, T().folder_tag(n[1]), n[1].ak_mode, walk(n[2])])
        return out
    return json.dumps(walk(nodes), ensure_ascii=False)


def _living(nodes, s):
    """L'arbre d'une compo posée, sans les reflets dont l'origine a été effacée : un dossier défait laisse son contenu"""
    here, out = set(s.objects), []
    for n in nodes:
        x = n[1] if n[0] == "OBJ" else dossier.ctl(n[1])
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
            x = n[1] if n[0] == "OBJ" else dossier.ctl(n[1])
            name = x.name if of is None else of[x].name if x in of else "?" + x.name
            out.append(name if n[0] == "OBJ" else [name, n[1].ak_hide, n[1].ak_guide, precomp.T().folder_tag(n[1]), n[1].ak_mode, walk(n[2])])
        return out
    return json.dumps(walk(nodes), ensure_ascii=False)
