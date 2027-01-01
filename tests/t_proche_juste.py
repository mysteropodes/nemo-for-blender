"""Blender 5.3 garde un repérage du maillage qui devient faux dès qu'un script a lu ce maillage : les distances au bord valent n'importe quoi, ou Blender s'arrête. Nos nœuds n'en dépendent plus, et ceux d'un projet d'avant se réparent à l'ouverture."""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
import numpy as np
from bl_ext.user_default.nemo_kit import fx, fx_dosage_pose as pose, net, net_proche
C, A, D = bpy.context, bpy.ops.nemo_kit, bpy.data
garde = []


def lit(m):
    """Ce que fait tout script : lire le maillage. Puis de la mémoire reprise, pour que l'ancienne ne reste pas intacte par chance"""
    m.vertices[0].co; m.edges[0].vertices[0]
    garde.append([np.full(n, 7e3, np.float32) for n in (12, 8, 12, 8, 12, 8)])


def distances(vise, cible="EDGES", fois=30, sain=True):
    """Les distances lues sur une grille, après chaque lecture du maillage → combien de résultats différents"""
    m = D.meshes.new("m"); m.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)]); m.update(); o = D.objects.new("o", m); sc.collection.objects.link(o)
    g = D.node_groups.new("Nemo Kit – essai", "GeometryNodeTree"); [g.interface.new_socket("G", in_out=s, socket_type="NodeSocketGeometry") for s in ("INPUT", "OUTPUT")]
    q = net.Net(g); geo = q("NodeGroupInput").outputs[0]; n = q(vise, {0: geo}, **({"target_element": cible} if vise.endswith("Proximity") else {"domain": "POINT"}))
    if not sain: g.links.new(geo, n.inputs[0])
    grille = q("GeometryNodeMeshGrid", {2: 40, 3: 40}).outputs[0]; v = n.outputs["Distance"] if vise.endswith("Proximity") else n.outputs[0]
    q("NodeGroupOutput", {0: q("GeometryNodeStoreNamedAttribute", {0: grille, "Name": "d", "Value": v}, data_type="FLOAT", domain="POINT").outputs[0]}); o.modifiers.new("x", "NODES").node_group = g; R = set()
    for _ in range(fois):
        o.update_tag(); C.view_layer.update(); e = o.evaluated_get(C.evaluated_depsgraph_get()).data.attributes["d"].data; a = np.empty(len(e), np.float32); e.foreach_get("value", a); R.add(a.tobytes()); lit(m)
    D.objects.remove(o); return len(R), g


for vise, cible in (("GeometryNodeProximity", "EDGES"), ("GeometryNodeProximity", "POINTS"), ("GeometryNodeSampleNearest", "")):
    n, g = distances(vise, cible); ok(f"{vise} {cible} : toujours le même résultat", n == 1, n); ok("  un maillage à soi devant", sum(q.name.startswith(net_proche.SOI) for q in g.nodes) == 1); ok("  rien de plus la deuxième fois", net_proche.repare() == 0); D.node_groups.remove(g)
n, g = distances("GeometryNodeProximity", "FACES", 3); ok("les faces n'en ont pas besoin", not any(q.name.startswith(net_proche.SOI) for q in g.nodes)); D.node_groups.remove(g)

# la lueur dosée d'une image, là où le défaut s'est vu
compo(240, 136, (.05, .05, .08)); i = D.images.new("photo", 240, 136); i.filepath_raw, i.file_format = os.path.join(OUT, "photo.png"), "PNG"; i.save()
from bl_ext.user_default.nemo_kit.footage import add_image
add_image(C, os.path.join(OUT, "photo.png")); o = C.object; k = fx.add(C, o, "glow"); pose.pose(o, k, "glow"); R = set()


def halo(g):
    """Les transparences du halo, posé en instance"""
    if g.mesh is not None and "ak_a" in g.mesh.attributes:
        d = g.mesh.attributes["ak_a"].data; a = np.empty(len(d), np.float32); d.foreach_get("value", a); return a
    return next((h for q in g.instance_references() if hasattr(q, "mesh") for h in [halo(q)] if h is not None), None)


for _ in range(40):
    lit(o.data); o.update_tag(); C.view_layer.update(); a = halo(o.evaluated_get(C.evaluated_depsgraph_get()).evaluated_geometry()); R.add(a.tobytes())
ok("la lueur d'une image ne change pas d'un calcul à l'autre", len(R) == 1 and bool(np.isfinite(a).all()) and a.max() > .5, (len(R), float(a.max())))

# un projet d'avant : ses groupes n'ont pas ce maillage
n, g = distances("GeometryNodeProximity", "EDGES", 1, sain=False); mien = g.copy(); mien.name = "Mes nœuds"; [g.nodes.remove(q) for q in list(g.nodes) if q.name.startswith(net_proche.SOI)]
[q.nodes.remove(x) for q in (mien,) for x in list(q.nodes) if x.name.startswith(net_proche.SOI)]
g.use_fake_user = mien.use_fake_user = True; p = os.path.join(OUT, "avant.blend"); bpy.ops.wm.save_as_mainfile(filepath=p); bpy.ops.wm.open_mainfile(filepath=p); a_soi = lambda nom: any(q.name.startswith(net_proche.SOI) for q in D.node_groups[nom].nodes)
ok("à l'ouverture : nos groupes sont réparés", a_soi("Nemo Kit – essai")); ok("à l'ouverture : ceux de l'utilisateur, non", not a_soi("Mes nœuds"))
