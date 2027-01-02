"""L'aperçu : une note rangée sur la compo (dernier export, script) ne change aucune clé ; la même propriété, lue par un pilote, une expression de pilote ou une matière, les change"""
import sys, os; sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
from bl_ext.user_default.nemo_kit import apercu_cles as AC, apercu_lus
compo(640, 360); sc.frame_start, sc.frame_end = 1, 10
m = bpy.data.meshes.new("m"); m.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)]); o = bpy.data.objects.new("Calque", m); sc.collection.objects.link(o)
vl = bpy.context.view_layer


def cles():
    AC._annule()                                        # tout est relu
    return dict(AC.carte(sc, vl, 1, 10, "v"))


def change(n, v):
    A = cles(); sc[n] = v; B = cles(); assert len(A) == len(B) == 10
    return sum(A[f] != B[f] for f in A)


ok("une note ne change rien", change("ak_taille", [640, 360, 50]) == 0 and change("note d'un script", 1) == 0)
ok("ce que le kit lit compte", change("ak_net", 1) == 10)
for n in ("piloté", "calculé", "matière", "matière 2"): sc[n] = 0.0
ok("pas encore lues : rien ne change", sum(change(n, .5) for n in ("piloté", "calculé", "matière", "matière 2")) == 0)
d = o.driver_add("location", 0).driver; d.type = "AVERAGE"; w = d.variables.new(); w.targets[0].id_type = "SCENE"; w.targets[0].id = sc; w.targets[0].data_path = '["piloté"]'
ok("lue par un pilote", change("piloté", .7) == 10)
d = o.driver_add("location", 1).driver; d.type = "SCRIPTED"; d.expression = "depsgraph.scene['calculé']"
ok("lue par une expression de pilote", change("calculé", .7) == 10)
t = bpy.data.materials.new("Matière"); m.materials.append(t); T_ = t.node_tree.nodes
a = T_.new("ShaderNodeAttribute"); a.attribute_type, a.attribute_name = "VIEW_LAYER", "matière"
ok("lue par une matière", change("matière", .7) == 10)
a = T_.new("ShaderNodeAttribute"); a.attribute_type, a.attribute_name = "VIEW_LAYER", '["matière 2"]'
ok("lue par une matière, écrite entre crochets", change("matière 2", .7) == 10)
ok("une note ne change toujours rien", change("ak_taille", [1, 1, 1]) == 0)
AC.oublie(); ok("oublié puis relu, même réponse", change("piloté", .9) == 10 and change("ak_web_dit", "x") == 0)

# ce que Blender n'écrit qu'une fois le calque calculé ou le fichier ouvert : les alertes d'un groupe de nœuds, le format d'une image. Lire le film n'est pas le changer
o.driver_remove("location"); G = bpy.data.node_groups.new("Alerte", "GeometryNodeTree"); G.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry"); G.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry")
i, w, z = G.nodes.new("NodeGroupInput"), G.nodes.new("GeometryNodeWarning"), G.nodes.new("NodeGroupOutput"); w.inputs[0].default_value = True; w.inputs[1].default_value = "x"; G.links.new(i.outputs[0], z.inputs[0])
n = G.nodes.new("GeometryNodeSwitch"); n.input_type = "GEOMETRY"; G.links.new(w.outputs[0], n.inputs[0]); G.links.new(i.outputs[0], n.inputs[1]); G.links.new(i.outputs[0], n.inputs[2]); G.links.new(n.outputs[0], z.inputs[0])
q = o.modifiers.new("A", "NODES"); q.node_group = G; o.hide_viewport = False; q.show_viewport = True; C0 = cles()
from bl_ext.user_default.nemo_kit import apercu_fiche as AF
avant = AF.fiche(o, 1, 10).fixe, len(q.node_warnings); vl.update(); bpy.context.evaluated_depsgraph_get(); apres = AF.fiche(o, 1, 10).fixe, len(q.node_warnings)
ok("les alertes d'un calque, connues une fois calculé, ne changent pas sa fiche", avant[1] == 0 and apres[1] == 1 and avant[0] == apres[0], (avant[1], apres[1]))
p = bpy.data.images.new("p", 4, 4); p.file_format = "PNG"; avant = AF.fiche(p, 1, 10).fixe; p.file_format = "TARGA"; p.resolution = (5000, 5000)
ok("le format et la résolution d'une image, connus une fois son fichier ouvert, ne changent pas sa fiche", avant == AF.fiche(p, 1, 10).fixe)
