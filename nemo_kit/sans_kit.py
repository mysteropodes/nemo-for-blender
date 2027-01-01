"""Les modes de fusion dans la vue d'un Blender sans Nemo Kit. Deux étages, écrits juste avant l'enregistrement et retirés juste après :
1. sans rien demander : la matière de chaque calque fondu approche son mode par ce que Blender sait faire seul, « une lumière + une part de ce qui est dessous » ;
2. si la personne clique « Autoriser l'exécution » : un petit lecteur, en clair dans le projet, fond la vue comme le kit.
Le lecteur est appelé par un pilote et non lancé à l'ouverture : le kit retire le pilote avant que Blender ne le lise, et ne demande donc jamais rien."""
import ast
import pathlib
import re
import bpy
import numpy as np
from . import blending, decor_marques, fusion_ecran, fusion_modes, fusion_ordre, fx_table_090, profondeur
from .lecteur import FLAG, ROOT
from .net import Net

NODE, TEXT = "AK sans kit", "Nemo Kit – modes de fusion (blend modes)"
HEAD = '''# Nemo Kit – modes de fusion dans la vue. Écrit par Nemo Kit dans ce projet, pour les Blender qui ne l'ont pas.
# Il dessine les modes de fusion dans la vue 3D : rien n'est écrit hors du fichier, rien n'est envoyé, aucun réglage de Blender ne change.
# Sans lui, le projet s'ouvre, se lit et se rend quand même ; seule la vue montre des modes de fusion approchés.
#
# Nemo Kit – blend modes in the 3D view, for Blender without Nemo Kit. Nothing is written outside this file, nothing is sent, no preference changes.
# Without it the project still opens, plays and renders; only the view shows approximate blend modes.
#
# SPDX-License-Identifier: GPL-3.0-or-later
'''
_fits, _source = {}, []


# ---------------------------------------------------------------- 1. approcher un mode par une matière
def _dec(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def _enc(c):
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def fit(mode):
    """(teintes du calque, lumière à ajouter, part du dessous à garder), au plus près de la formule du mode ; None si rien n'en approche"""
    mode = {"DARKER_COLOR": "DARKEN", "LIGHTER_COLOR": "LIGHTEN"}.get(mode, mode)
    f = fusion_modes.FORMULAS[mode]
    if mode in {"NORMAL", "DISSOLVE", "HARD_MIX"} or re.search(r"lum|\bk\b", f):
        return None
    if mode not in _fits:
        X, b = np.linspace(0, 1, 17), np.linspace(0, 1, 17)
        E, keep = np.linspace(0, 1, 33)[:, None, None] ** 2.2, np.concatenate((np.linspace(0, 1, 33), np.geomspace(1.05, 64, 24)))[None, :, None]
        out, seen, L = [], np.clip(_enc(E + keep * _dec(b)), 0, 1), {"min": np.minimum, "max": np.maximum, "abs": np.abs, "sqrt": np.sqrt, "step": lambda e, x: (x >= e) * 1.0, "mix": lambda a, b, t: a + (b - a) * t, "__builtins__": {}}
        for x in X:
            want = eval(f, {**L, "b": b, "s": float(_enc(x ** 2.2))})
            i, j = np.unravel_index(((seen - want) ** 2).sum(2).argmin(), seen.shape[:2])
            out.append((float(E[i, 0, 0]), float(keep[0, j, 0])))
        _fits[mode] = X.tolist(), [q[0] for q in out], [q[1] for q in out]
    return _fits[mode]


def _curve(net, color, X, Y):
    n = net("ShaderNodeRGBCurve", {"Color": color})
    P = n.mapping.curves[3].points
    for x in X[1:-1]:
        P.new(x, 0)
    for p, x, y in zip(P, X, Y):
        p.location, p.handle_type = (x, y), "VECTOR"
    n.mapping.update()
    return n.outputs[0]


def approach(m, mode):
    """La matière garde la sienne partout, sauf dans la vue de la compo d'un Blender sans le kit (FLAG)"""
    nt, q = m.node_tree, fit(mode)
    b, out = (blending._find(nt, k) for k in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL")) if nt else (None, None)
    if not q or not b or not out or not out.inputs["Surface"].is_linked:
        return
    net, old, big = Net(nt, NODE, (b.location.x, b.location.y - 900)), out.inputs["Surface"].links[0].from_socket, max(1.0, *q[2])
    feed = lambda k: b.inputs[k].links[0].from_socket if b.inputs[k].is_linked else b.inputs[k].default_value
    alpha = feed("Alpha")
    tone = net("ShaderNodeGamma", {"Color": feed("Emission Color"), "Gamma": 1 / 2.2}).outputs[0]
    light = net("ShaderNodeEmission", {"Color": _curve(net, tone, q[0], q[1]), "Strength": alpha}).outputs[0]
    gain, rest = net.math("MULTIPLY", alpha, big), net.math("SUBTRACT", 1.0, alpha)
    keep = net.vec("MULTIPLY_ADD", _curve(net, tone, q[0], [v / big for v in q[2]]), net.xyz(gain, gain, gain), net.xyz(rest, rest, rest))
    both = net("ShaderNodeAddShader", {0: light, 1: net("ShaderNodeBsdfTransparent", {"Color": keep}).outputs[0]}).outputs[0]
    mix = net("ShaderNodeMixShader", {0: net("ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name=FLAG).outputs["Fac"], 1: old, 2: both})
    mix.label = NODE
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


def _plain(m):
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.name.startswith(NODE)]:
        if n.type == "MIX_SHADER" and n.outputs[0].is_linked:
            nt.links.new(n.inputs[1].links[0].from_socket, n.outputs[0].links[0].to_socket)
        nt.nodes.remove(n)


# ---------------------------------------------------------------- 2. le lecteur
def _piece(name, *keep, drop=()):
    """Le texte d'un module du kit, ou seulement quelques-unes de ses définitions, sans ses liens vers les autres"""
    s = (pathlib.Path(__file__).parent / name).read_text(encoding="utf-8")
    if keep:
        L = s.splitlines()
        s = "\n\n\n".join("\n".join(L[n.lineno - 1:n.end_lineno]) for n in ast.parse(s).body if getattr(n, "name", "") in keep)
    for n in drop:
        s = re.sub(rf"(^@.*\n)*^def {n}\(.*\n((    .*)?\n)*", "\n\n", s, flags=re.M)
    return re.sub(r"^( +)from \.\w* import .*$", r"\1pass", re.sub(r"^from \.\w* import .*\n", "", s, flags=re.M), flags=re.M)


def source():
    """Le lecteur : les formules, le constructeur de nœuds, la vue des modes de fusion, et ce qui remplace le kit"""
    if not _source:
        first, last = _piece("lecteur.py").split("# ---------------------------------------------------------------- mise en route")
        _source.append("\n\n".join((HEAD, "from bpy_extras.view3d_utils import location_3d_to_region_2d", _piece("fusion_modes.py").split("# ------")[0], _piece("net.py"), "class net_proche:\n    sain = staticmethod(lambda n: False)", f"ITEMS = {blending.ITEMS!r}", _piece("dossiers_lus.py", "tree"), _piece("comp.py", "_fond", "get_background", "frame"),
                                    f"MARQUE, MONDE, FOND, PROFONDEUR = {decor_marques.MARQUE!r}, {decor_marques.MONDE!r}, {decor_marques.FOND!r}, {profondeur.PROFONDEUR!r}",
                                    _piece("decor_marques.py", "est", "du"), _piece("ombres.py"), _piece("profondeur.py", "etranger"), _piece("curves.py", "curve", "mark"),
                                    f"class fx_table_090:\n    ENTIERS = set({sorted(fx_table_090.ENTIERS)!r})",
                                    first, *(_piece(f"fusion_{k}.py") for k in ("ordre", "tranches", "ecran", "vue")), "# ------ mise en route" + last)))
    return _source[0]


def _reader(scenes):
    t = bpy.data.texts.new(TEXT)
    t.write(source())
    t.use_fake_user = True
    for s in scenes:
        s[ROOT] = 0.0
        d = s.driver_add(f'["{ROOT}"]').driver
        d.type, d.expression = "SCRIPTED", f'bpy.data.texts["{t.name}"].as_module().voir()'
        d.is_valid = False                              # « en panne » le temps de l'enregistrement : le kit ne le lit pas. Blender lui rend sa chance à l'ouverture


def wished():
    a = bpy.context.preferences.addons.get(__package__)
    return a is None or getattr(a.preferences, "reader", True)


# ---------------------------------------------------------------- autour de l'enregistrement
def lay(scenes):
    """scenes : les compos que fusion.py vient de préparer pour le fichier"""
    for s in scenes:
        s[FLAG] = 1.0
        objs = fusion_ordre.drawn(s, lambda o: True)
        low = min(fusion_ordre.world(o).translation.z for o in objs)
        boxes = {o: c.ak_mode for c in s.collection.children_recursive if fusion_ordre.KEY in c for o in c.all_objects}       # un dossier fondu : chacun de ses calques prend son mode
        for o in objs:
            for m in {q.material for q in o.material_slots if fusion_ordre.world(o).translation.z > low + 1e-4} - {None}:       # tout en bas, il n'y a rien à fondre
                mode = m.ak_mode if fusion_ordre.KEY in m and m.ak_mode != "NORMAL" else boxes.get(o, "NORMAL")
                if mode != "NORMAL" and m.node_tree and not m.library and not any(n.name.startswith(NODE) for n in m.node_tree.nodes):
                    approach(m, mode)
    if scenes and fusion_ordre.LIVE and wished():
        for s in scenes:                                # ce qu'un calque d'effets change à la vue : sa petite scène à part part avec le projet
            fx = fusion_ordre.cuts(s) + [k for k in fusion_ordre.blocks(s) if fusion_ordre.kinds(k)]
            if fx:
                fusion_ecran._asides(s, (8, 8), fx)
        _reader(scenes)


def lift():
    """Retire tout, après l'enregistrement comme à l'ouverture"""
    for s in bpy.data.scenes:
        if FLAG in s:
            del s[FLAG]
        if ROOT in s:
            s.driver_remove(f'["{ROOT}"]')
            del s[ROOT]
    for m in bpy.data.materials:
        if m.node_tree and not m.library and any(n.name.startswith(NODE) for n in m.node_tree.nodes):
            _plain(m)
    for t in [t for t in bpy.data.texts if t.name.startswith(TEXT)]:
        bpy.data.texts.remove(t)


@bpy.app.handlers.persistent
def _loaded(*_a):
    lift()


def register():
    bpy.app.handlers.load_post.insert(0, _loaded)
    bpy.app.handlers.blend_import_post.insert(0, _loaded)


def unregister():
    for h in (bpy.app.handlers.load_post, bpy.app.handlers.blend_import_post):
        if _loaded in h:
            h.remove(_loaded)
