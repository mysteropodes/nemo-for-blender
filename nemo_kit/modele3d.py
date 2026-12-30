"""Un modèle 3D (.glb, .gltf, .fbx, .obj) posé dans une compo comme un calque.
Blender lit le fichier dans une scène de passage. Ses objets vont dans un dossier qu'aucune scène ne montre, et le calque les dessine tous d'un bloc, par des nœuds de géométrie :
il se choisit, se déplace, se copie et s'aligne comme les autres, et le projet se rend sans le kit. Ses matières se règlent comme celles d'un objet 3D (matiere3d.py), son animation dans modele3d_temps.py."""
import math
import os
import uuid
import bpy
from mathutils import Matrix, Vector
from . import formats, modele3d_temps as temps
from .comp import drop_scene, size_units
from .decor_marques import MARQUE, MODELE, modele
from .empile import add_layer
from .modele3d_copie import NOM, NUMERO, branche, jette, menage, noeuds
from .net import Net

PART = .6                                               # la part de la compo qu'il occupe à son arrivée
DEBOUT = Matrix.Rotation(-math.pi / 2, 4, "X")          # dans Blender le haut est Z et l'avant −Y ; dans une compo, Y et vers la caméra


def modeles(scene):
    return [o for o in scene.objects if modele(o)]


# ---------------------------------------------------------------- lire le fichier
def _lit(chemin):
    ext = os.path.splitext(chemin)[1].lower()
    if ext == ".obj":
        bpy.ops.wm.obj_import(filepath=chemin)
    elif ext == ".fbx":
        bpy.ops.wm.fbx_import(filepath=chemin)
    else:
        bpy.ops.import_scene.gltf(filepath=chemin, disable_bone_shape=True)      # sinon il dessine les os, en passant par une fenêtre


def _marche():
    """Le module glTF est livré avec Blender, mais on peut l'avoir éteint"""
    if not hasattr(bpy.types, "IMPORT_SCENE_OT_gltf"):
        raise RuntimeError("Pour lire ce fichier, activer « glTF 2.0 » dans les extensions de Blender")


def lis(chemin, scene):
    """Le contenu du fichier → (son dossier, cadence de ses clés). Rien n'arrive dans la compo"""
    base = os.path.basename(chemin)
    if not os.path.isfile(chemin):
        raise RuntimeError(f"Fichier introuvable : {base}")
    if chemin.lower().endswith((".glb", ".gltf")):
        _marche()
    avant = {*bpy.data.scenes}, {*bpy.data.collections}
    t = bpy.data.scenes.new("NK import")
    t.render.fps, t.render.fps_base = scene.render.fps, scene.render.fps_base
    try:
        try:
            with bpy.context.temp_override(scene=t, view_layer=t.view_layers[0], collection=t.collection):
                _lit(chemin)
        except RuntimeError as e:
            print(e)
            jette(list(t.objects))
            _seul(t, avant)
            raise RuntimeError(f"Modèle 3D illisible : {base}") from None
        _seul(t, avant)
        t.view_layers[0].update()
        L, ips = list(t.objects), t.render.fps / t.render.fps_base
        if not any(o.type == "MESH" and len(o.data.polygons) for o in L):
            jette(L)
            raise RuntimeError(f"Rien à montrer dans {base}")
        return _range(os.path.splitext(base)[0], L), ips
    finally:
        drop_scene(t)


def _seul(t, avant):
    """Un .glb peut contenir plusieurs scènes : on garde la principale, celle que les autres logiciels montrent. Blender en fait des scènes et des dossiers de plus, à jeter"""
    vus = {o for d in _allumes(t.view_layers[0].layer_collection) for o in d.objects}
    jette([o for o in t.objects if o not in vus])
    for c in [c for c in bpy.data.collections if c not in avant[1]]:
        for o in c.objects:
            if o.name not in t.collection.objects:
                t.collection.objects.link(o)
        bpy.data.collections.remove(c)
    for s in [s for s in bpy.data.scenes if s != t and s not in avant[0]]:
        drop_scene(s)


def _allumes(d):
    """Ce dossier et ceux qu'il contient, sauf les exclus"""
    return [] if d.exclude else [d.collection, *(q for e in d.children for q in _allumes(e))]


def _range(nom, L):
    """Ses objets dans un dossier à lui. Ses lumières et ses caméras restent dehors : la compo a les siennes"""
    c = bpy.data.collections.new(nom)
    c[MODELE], c[NUMERO] = 1, uuid.uuid4().hex[:12]
    loin = [o for o in L if o.type in {"LIGHT", "CAMERA"} and not o.children]
    for o in L:
        if o not in loin:
            c.objects.link(o)
            if o.name == nom:
                o.name = nom + " (objet)"               # le nom du fichier est pour le calque
    jette(loin)
    _depliages(c)
    return c


def _depliages(c):
    """Réunis, deux maillages dont les dépliages n'ont pas le même nom perdraient leurs images : mêmes noms partout"""
    for me in {o.data for o in c.objects if o.type == "MESH"}:
        vrai = {}
        for sens in (0, 1):                             # en deux fois : un nom peut être déjà pris par le suivant
            for i, u in enumerate(me.uv_layers):
                was = u.name
                u.name = f"nk{i}" if not sens else "UVMap" + f".{i:03}" * (i > 0)
                vrai[u.name] = vrai.pop(was, was)
        neufs = {was: n for n, was in vrai.items() if n != was}
        for m in filter(None, me.materials) if neufs else ():
            for n in m.node_tree.nodes:
                if n.type in {"UVMAP", "NORMAL_MAP", "TANGENT"} and n.uv_map in neufs:
                    n.uv_map = neufs[n.uv_map]


# ---------------------------------------------------------------- le calque
def _noeuds(c):
    """Ce qui dessine le dossier c : tous ses objets, réunis, debout et à la bonne taille"""
    g = bpy.data.node_groups.new(NOM, "GeometryNodeTree")
    g.is_modifier = True
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    net = Net(g)
    lu = net("GeometryNodeCollectionInfo", {"Collection": c})
    un = net("GeometryNodeRealizeInstances", {0: lu.outputs[0]})
    place = net("GeometryNodeTransform", {0: un.outputs[0]})
    place.name = "Place"
    net("NodeGroupOutput", {0: place.outputs[0]})
    return g


def _coins(o):
    """Son cadre, tel qu'il se dessine maintenant"""
    bpy.context.view_layer.update()
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    P = [Vector(p) for p in e.bound_box]
    return (*(Vector(f(p[i] for p in P) for i in range(3)) for f in (min, max)), [m and m.original for m in e.data.materials])


def _pose(o, taille):
    """Centré sur son calque, et assez grand pour qu'on le voie : l'échelle du calque reste à 100 %"""
    n = noeuds(o).nodes["Place"]
    n.inputs["Translation"].default_value, n.inputs["Rotation"].default_value, n.inputs["Scale"].default_value = (0, 0, 0), DEBOUT.to_euler(), (1, 1, 1)
    a, b, M = _coins(o)
    large, haut = max(b.x - a.x, (b.z - a.z) * .6), b.y - a.y
    k = min(taille[0] * PART / max(large, 1e-6), taille[1] * PART / max(haut, 1e-6))
    n.inputs["Scale"].default_value, n.inputs["Translation"].default_value = (k, k, k), -(a + b) / 2 * k
    return M


def habille(o, scene):
    """Donne au calque la taille de son modèle, et ses matières à lui, qui passent devant celles du fichier"""
    M = _pose(o, size_units(scene)) or [None]
    o.data.materials.clear()
    for m in M:
        o.data.materials.append(m)
    for s, m in zip(o.material_slots, M):
        s.link = "OBJECT"                               # elles tiennent au calque : sa copie aura les siennes
        s.material = m or bpy.data.materials.new(o.name)
        s.material[MODELE] = 1


def ajoute(context, chemin):
    """Le modèle devient un calque 3D de la compo ouverte → (le calque, la compo vient-elle de passer en 3D ?)"""
    from .layers import set_3d
    s = context.scene
    if MARQUE in s:
        raise RuntimeError("Cette compo montre une scène 3D : le modèle s'importe dans cette scène, avec Fichier > Importer")
    c, ips = lis(chemin, s)
    o = bpy.data.objects.new(c.name, bpy.data.meshes.new(c.name))
    o.modifiers.new(NOM, "NODES").node_group = _noeuds(c)
    o[MODELE] = c
    add_layer(context, o)
    neuve = set_3d(s, [o], True, True)
    temps.commence(o, c, s, ips)
    habille(o, s)
    return o, neuve


def change(o, chemin, scene):
    """Un autre fichier dans le même calque : il garde sa place, ses clés et son opacité"""
    from . import fx
    c, ips = lis(chemin, scene)
    s = o.get(temps.DEBUT)
    for q in o.material_slots:
        q.link = "DATA"
    o.pop("ak_liens3d", None)
    if noeuds(o).users > 1:
        o.modifiers[NOM].node_group = noeuds(o).copy()
    if o.data.users > 1:
        o.data = o.data.copy()
    branche(o, c)
    temps.commence(o, c, scene, ips, s)
    habille(o, scene)
    fx.rebuild(o)
    menage()


def perdues(c):
    """Les images de ses matières que Blender n'a pas trouvées"""
    I = {n.image for o in c.objects if o.type == "MESH" for m in o.data.materials if m and m.node_tree for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
    return sorted(i.name for i in I if i.source == "FILE" and not i.packed_file and not os.path.isfile(bpy.path.abspath(i.filepath)))
