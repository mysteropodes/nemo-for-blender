"""Habiller un objet de la scène 3D : sa matière et son opacité, réglées depuis la compo.
La matière d'origine n'est jamais touchée : l'objet en porte une jumelle, qui lit ses réglages sur lui, et la reprend quand on la retire. Ce qui est posé sur un groupe vaut pour tout ce qu'il porte."""
import hashlib
import bpy
from . import fx_pile, fx_table_3d as table, matiere3d_degrade as degrade, matiere3d_effets as effets, matiere3d_formes as formes
from .fx_table import FX
from .decor_duree_lue import NOM as DUREE
from .decor_lumiere import noeuds
from .decor_marques import ailleurs, modele
from .dossier_effets import held
from .fx_noeuds import attr
from .matiere3d_noeuds import surface
from .net import Net
from .reperes import OPA as CHEMIN, T, in_comp

OPA = CHEMIN[2:-2]
DE, RECETTE = "ak_matiere_de", "ak_recette"             # sur une jumelle : la matière d'origine, et ce qu'on y a ajouté
LIENS = "ak_liens3d"                                    # sur l'objet habillé : d'où venait chaque matière, de la donnée (D) ou de l'objet (O)
VOILE = "ak_voile"                                      # sur l'objet : ce que lui enlève l'opacité de ses parents, de 0 à 1
FIL = "ak_h"                                            # la variable de nos pilotes : elle les distingue d'une expression
SIGNE = "ak_signe"                                      # sur la jumelle : les nœuds de l'originale quand elle a été faite
DESSUS = "AK_compo_dessus"                             # le nœud qui dit où une compo couvre la matière
CORPS = {"MESH", "CURVE", "FONT", "SURFACE", "META"}


# ---------------------------------------------------------------- qui commande quoi
def pile(o):
    """Les effets 3D allumés de cet objet"""
    return [(i, k) for i, k, on in fx_pile.stack(o) if on and table.SUR in FX[k][2]]


def montants(o):
    """Ses parents, du plus proche au plus lointain. Un modèle importé est un calque : comme pour les autres, le parent n'y donne que la place"""
    out = []
    if modele(o):
        return out
    while o.parent is not None:
        o = o.parent
        out.append(o)
    return out


def dossiers_autour(o):
    """Les contrôles des dossiers de la timeline qui effacent ce modèle importé, d'après son pilote (precomp_opacite.veil)"""
    ad = o.animation_data if modele(o) else None
    return [v.targets[0].id for d in (ad.drivers if ad else ()) if d.data_path == '["ak_trans"]' for v in d.driver.variables if v.targets[0].id]


def porteur(o):
    """L'objet dont les réglages valent pour lui : lui-même, sinon le premier parent qui en a. Éteints, ils comptent encore : il montre alors sa matière"""
    return next((q for q in (o, *montants(o)) if any(table.SUR in FX[k][2] for _i, k, _on in fx_pile.stack(q))), None)


def corps(o):
    """Les objets visibles que cet objet commande"""
    return [q for q in ((o,) if modele(o) else (o, *o.children_recursive)) if q.type in CORPS and q.library is None]


# ---------------------------------------------------------------- les réglages d'un groupe, lus par ce qu'il porte
def _fils(o):
    ad = o.animation_data
    return [d for d in ad.drivers if len(d.driver.variables) and d.driver.variables[0].name.startswith(FIL)] if ad else []


def _tire(o, nom, index, lus, calcul):
    """Un pilote natif, qui marche sans l'extension"""
    d = (o.driver_add(f'["{nom}"]') if index is None else o.driver_add(f'["{nom}"]', index)).driver
    d.type = "SCRIPTED" if calcul else "AVERAGE"
    for n, (q, chemin) in enumerate(lus):
        v = d.variables.new()
        v.name = f"{FIL}{n}"
        v.targets[0].id, v.targets[0].data_path = q, chemin
    if calcul:
        d.expression = calcul


def _voulus(o, p):
    """[(réglage, rang, ce qu'il lit, calcul)] : ce que cet objet doit suivre"""
    out = []
    for i, kind in pile(p) if p is not None and p is not o else ():
        for q in FX[kind][3]:
            nom = fx_pile.prop(i, q[0])
            if nom not in p:                            # un réglage arrivé depuis : posé dès qu'on touche à cet effet
                continue
            out += [(nom, x, [(p, f'["{nom}"]' + ("" if x is None else f"[{x}]"))], "") for x in (range(4) if q[2] == table.C else (None,))]
    L = [q for q in montants(o) if OPA in q][:8]
    if L:
        out.append((VOILE, None, [(q, CHEMIN) for q in L], "1-" + "*".join(f"max(0,min(1,{FIL}{n}/100))" for n in range(len(L)))))
    return out


def _reliee(o, p):
    """Ses liens sont-ils déjà les bons ?"""
    lit = lambda d: (d.data_path[2:-2], [(v.targets[0].id, v.targets[0].data_path) for v in d.driver.variables])
    return [(nom, lus) for nom, _x, lus, _c in _voulus(o, p)] == [lit(d) for d in _fils(o)]


def relie(o, p):
    """o suit les réglages de p, et l'opacité de tous ses parents"""
    if _reliee(o, p):
        return
    V, F = _voulus(o, p), _fils(o)
    for d in F:
        o.animation_data.drivers.remove(d)
    if p is not o:                                       # les siens ne sont que le reflet de ceux du groupe
        for k in [k for k in o.keys() if k.startswith("fx") and "_" in k]:
            del o[k]
    o.pop(VOILE, None)
    for nom, x, lus, calcul in V:
        if nom not in o:
            v = 0.0 if nom == VOILE else p[nom]
            o[nom] = tuple(v) if x is not None else float(v)
        _tire(o, nom, x, lus, calcul)


# ---------------------------------------------------------------- les matières jumelles
def _amont(nt, prise):
    """Les nœuds qui mènent à cette prise, du plus proche au plus lointain"""
    vus, todo = [], [l.from_node for l in prise.links]
    while todo:
        n = todo.pop(0)
        if n not in vus:
            vus.append(n)
            todo += [l.from_node for q in n.inputs for l in q.links]
    return vus


def _lue(n, nom):
    """Ce qui entre dans cette prise : une autre prise, ou sa valeur"""
    q = n.inputs.get(nom)
    return None if q is None else q.links[0].from_socket if q.is_linked else tuple(q.default_value) if hasattr(q.default_value, "__len__") else q.default_value


def par_dessus(m):
    """Là où une compo affichée (compo_objet.py) couvre cette matière, ou None : ni la couleur ni le dégradé de l'objet ne la cachent"""
    n = m.node_tree.nodes.get(DESSUS)
    return n and n.outputs[0]


def origine(m):
    """→ (la couleur ou l'image de cette matière, son relief)"""
    out = m.node_tree and m.node_tree.get_output_node("EEVEE")
    L = _amont(m.node_tree, out.inputs["Surface"]) if out else []
    p = next((n for n in L if n.type == "BSDF_PRINCIPLED"), None)
    if p is not None:
        n = p.inputs["Normal"]
        eclat = p.inputs["Emission Strength"]
        nom = "Emission Color" if not eclat.is_linked and eclat.default_value > 0 and not p.inputs["Base Color"].is_linked and max(p.inputs["Base Color"].default_value[:3]) < .01 else "Base Color"
        return _lue(p, nom), n.links[0].from_socket if n.is_linked else None
    q = next((n for n in L if n.type.startswith(("BSDF", "EMISSION")) and "Color" in n.inputs), None)
    return (_lue(q, "Color") if q else tuple(m.diffuse_color)), None


def sienne(o):
    """Sa couleur d'origine, si elle est unie"""
    for s in o.material_slots if o.type in CORPS else ():
        m = s.material and s.material.get(DE, s.material)
        v = origine(m)[0] if isinstance(m, bpy.types.Material) else None
        if isinstance(v, tuple):
            return (*v[:3], 1.0)
    return next((c for c in map(sienne, o.children_recursive) if c), None) if o.type not in CORPS else (.8, .8, .8, 1.0)


def _descend(o, chemin, plein):
    """Cette valeur quitte-t-elle son état plein, maintenant ou à une autre image ?"""
    F = T().curves_of(o)
    L = [p.co.y for f in F if f.data_path == chemin for p in f.keyframe_points]
    if o.animation_data and any(d.data_path == chemin and d not in _fils(o) for d in o.animation_data.drivers):
        return True                                     # une expression : elle peut tout donner
    return any(abs(v - plein) > .01 for v in L or [o.get(chemin[2:-2], plein)])


def recette(o, p):
    """Ce que contient la jumelle : deux objets de même recette et de même origine se la partagent. Vide : l'objet garde la sienne"""
    P = [q for q in (o, *montants(o), *dossiers_autour(o)) if OPA in q]
    L = [q for q in pile(p) if q[1] not in table.FORMES] if p is not None else []
    if not L and not P:
        return ""
    vide = any(_descend(q, CHEMIN, 100.0) for q in P) or any(k == "wipe" or k == "matiere" and _descend(p, fx_pile.path(i, "verre"), 0.0) for i, k in L)
    return ("m" if modele(o) else "o") + "".join(f"+{i}{k}{_variante(p, i) if k == 'matiere' else ''}" for i, k in L) + "~" * vide


def _variante(p, i):
    """Ce qui change les nœuds de la matière : son rendu, et le sens de son dégradé si elle en a un"""
    return f"{int(p.get(fx_pile.prop(i, 'rendu'), 0))}{f'd{degrade.sens(p, i)}' if _descend(p, fx_pile.path(i, degrade.CLE), 0.0) else ''}"


def _signe(m):
    """L'état des nœuds de cette matière"""
    return hashlib.md5(noeuds(m.node_tree).encode()).hexdigest() if m is not None else ""


def _perime():
    """Une matière retouchée dans ses nœuds : sa jumelle ne lui ressemble plus, elle est à refaire"""
    for q in bpy.data.materials:
        if len(q.get(RECETTE, "")) > 1 and q.get(DE) is not None and q.get(SIGNE) != _signe(q[DE]):
            q[RECETTE] = "?"


def jumelle(m, p, r):
    """La matière m, avec ce que demande cette recette"""
    q = next((q for q in bpy.data.materials if q.get(RECETTE) == r and q.get(DE) == m), None)
    if q is not None:
        return q
    q = m.copy() if m is not None else bpy.data.materials.new("Objet 3D")
    q[DE], q[RECETTE], q[SIGNE] = m, r, _signe(m)
    q.use_transparency_overlap = False                  # à moitié effacé, un objet ne montre pas ses faces du dedans
    if r.endswith("~"):
        q.surface_render_method = "BLENDED"             # sinon, ce qui est à moitié transparent se dessine en grains
    nt = q.node_tree
    out = nt.get_output_node("EEVEE") or nt.nodes.new("ShaderNodeOutputMaterial")
    prise = out.inputs["Surface"]
    sh = prise.links[0].from_socket if prise.is_linked else None
    net = Net(nt, at=(out.location.x - 2600, out.location.y - 900))
    L = pile(p) if p is not None else []
    i = next((i for i, k in reversed(L) if k == "matiere"), None)       # deux matières : la dernière l'emporte
    couleur, normale = origine(q)
    if i is not None:
        glisse = (lambda c, face: degrade.teinte(net, i, degrade.sens(p, i), c, face)) if _descend(p, fx_pile.path(i, degrade.CLE), 0.0) else None
        sh = surface(net, i, effets.teinte(net, L, couleur), normale, int(p.get(fx_pile.prop(i, "rendu"), 0)) == 1, glisse, par_dessus(q))
    else:
        _repeint(net, prise, L)
    M = []
    if sh is not None:
        sh, M = effets.passe(net, L, sh, normale)
    _efface(net, sh, prise, out, M, r[0] == "m")
    return q


def _repeint(net, prise, L):
    """Les effets de couleur, sans autre matière : sur chaque couleur dont la sienne est faite"""
    if any(k in table.COULEURS for _i, k in L):
        for n in _amont(net.tree, prise):
            if n.type == "BSDF_PRINCIPLED" or n.type.startswith(("BSDF", "EMISSION")) and n.inputs[0].type == "RGBA":
                c = n.inputs[0]
                net.tree.links.new(effets.teinte(net, L, c.links[0].from_socket if c.is_linked else tuple(c.default_value)), c)


def _efface(net, sh, prise, out, masques, calque=False):
    """L'opacité de l'objet, et celle de ses parents, juste avant la sortie"""
    a, nt = attr(net, OPA), net.tree
    lu = net.math("MULTIPLY", a, .01)
    la = a.node.outputs["Alpha"]                        # 0 quand l'objet n'a pas d'opacité à lui : il est alors plein
    al = net.math("MULTIPLY", net("ShaderNodeMix", {0: la, 2: 1.0, 3: lu}, data_type="FLOAT", clamp_factor=True).outputs[0], net.math("SUBTRACT", 1.0, attr(net, VOILE)))
    if calque:                                          # et celle des dossiers de la timeline où il est rangé
        al = net.math("MULTIPLY", al, net.math("SUBTRACT", 1.0, held(net, attr(net, "ak_trans"))))
    for m in masques:
        al = net.math("MULTIPLY", al, m)
    vide = net("ShaderNodeBsdfTransparent", {0: (1, 1, 1, 1)}).outputs[0]
    n = net("ShaderNodeMixShader", {0: al, 1: vide})
    if sh is not None:
        nt.links.new(sh, n.inputs[2])
    nt.links.new(n.outputs[0], prise)
    out.location.x = net.x + 200


def habille(o, p, r):
    """Donne à cet objet les jumelles de ses matières"""
    if not o.material_slots:
        if o.data.library is not None:
            return
        o.data.materials.append(None)
    if LIENS not in o:
        o[LIENS] = "".join(s.link[0] for s in o.material_slots)
    for s in o.material_slots:
        m = s.material
        m = m.get(DE) if m is not None and RECETTE in m else m
        q = jumelle(m, p, r)
        s.link = "OBJECT"
        if s.material != q:
            s.material = q


_a_relire, _murs = set(), set()                         # les objets changés à l'instant, par leur nom ; ceux que Blender a relus en entier


def relit(o):
    """Dans la fenêtre, Blender perd parfois un pilote neuf, un réglage neuf du groupe, ou l'ordre d'un objet qui devient transparent, quand tout change dans le même instant : on les lui montre de nouveau"""
    if not bpy.app.background:
        _a_relire.update(q.name for q in (o, *montants(o)))
        if not bpy.app.timers.is_registered(_plus_tard):
            bpy.app.timers.register(_plus_tard, first_interval=.05)


def _plus_tard():
    """En deux temps. D'abord tout relire : les réglages neufs se liraient à zéro, mais les liens d'un objet relu en entier sont coupés. Puis, une fois que Blender a calculé, refaire ces liens"""
    trouve = lambda N: [o for o in map(bpy.data.objects.get, N) if o is not None]
    L = trouve(_murs)
    _murs.clear()
    _murs.update(_a_relire)
    _a_relire.clear()
    for o in trouve(_murs):
        o.update_tag()
    for o in L:
        for q in [v.targets[0] for d in (o.animation_data.drivers if o.animation_data else ()) for v in d.driver.variables if v.name.startswith((FIL, DUREE))]:
            q.id = q.id                                 # chacun : un pilote qui a lu trop tôt reste en panne jusque-là
        if o.library is None and o.animation_data and o.animation_data.action:
            o.parent = o.parent                         # rien ne bouge, mais Blender refait aussi les liens de ses clés : celles d'un réglage neuf ne se lisaient plus
    verre = [o.name for o in L if any(s.material and s.material.surface_render_method == "BLENDED" for s in o.material_slots)]

    encore = [1.5, 2.5]

    def compilee():                                     # la première fois, la carte graphique prépare la matière, plus ou moins vite : la vue se relit quand c'est fait
        for o in filter(None, map(bpy.data.objects.get, verre)):
            o.update_tag(refresh={"OBJECT", "DATA"})
        return encore.pop(0) if encore else None
    if verre:
        bpy.app.timers.register(compilee, first_interval=1.0)
    return .12 if _murs else None


def deshabille(o):
    """Ses matières d'origine reviennent"""
    L = o.pop(LIENS, "")
    for n, s in enumerate(o.material_slots):
        m = s.material
        if m is not None and RECETTE in m:
            s.material = m.get(DE)
            if L[n:n + 1] != "O":
                s.material = None
                s.link = "DATA"


def _refait(q):
    """Sans rien rafraîchir : dans la fenêtre, un pilote neuf sur un objet marqué dans le même instant ne tourne jamais"""
    p = porteur(q)
    relie(q, p)
    formes.pose(q, pile(p) if p is not None else [])
    r = recette(q, p)
    if r:
        habille(q, p, r)
    elif LIENS in q:
        deshabille(q)
    relit(q)


def refait(o):
    """Tout ce que commande cet objet, refait d'après ses réglages"""
    if not bpy.app.background and not all(_reliee(q, porteur(q)) for q in corps(o)):
        o.update_tag()
        bpy.context.view_layer.update()                 # les réglages tout neufs d'un groupe existent avant qu'on les lise : sinon ses objets clignotent
    for q in corps(o):
        _refait(q)
    menage()


def accorde(s):
    """Ce qui a changé sans passer par nous : un objet rangé dans un groupe habillé, une opacité qui s'anime, une matière remplacée → a-t-on touché à quelque chose ?"""
    _perime()
    L = [o for o in s.objects if o is not None and o.type in CORPS and o.library is None and (recette(o, porteur(o)) != _portee(o) or porteur(o) is not None and _voulus(o, porteur(o)) and not _fils(o))]
    for o in L:
        _refait(o)
    if L:
        menage()
    return bool(L)


def _portee(o):
    """La recette que cet objet porte déjà"""
    L = {s.material.get(RECETTE, "") if s.material else "" for s in o.material_slots} or {""}
    return L.pop() if len(L) == 1 else None


def menage():
    """Les jumelles dont plus personne ne se sert"""
    for m in [m for m in bpy.data.materials if RECETTE in m and not m.users]:
        bpy.data.materials.remove(m)
    formes.menage()


def a_nous(o):
    """Ce calque est-il en fait un objet de la scène 3D, ou un modèle importé ?"""
    if ailleurs(o) or modele(o) or LIENS in o:
        return True
    calque = any(q in o for q in ("ak_calque", "ak_ctl", "ak_adjust")) or any(in_comp(s) for s in o.users_scene)      # certains effets vont aux deux : un calque les garde à plat
    return not calque and bool(pile(o))
