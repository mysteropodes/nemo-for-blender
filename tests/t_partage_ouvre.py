"""Travailler à plusieurs : ouvrir un projet reçu. Ses chemins sont désarmés avant le premier calcul de Blender, et rien n'y survit, même noté autrement que d'habitude"""
import os, sys; sys.path.insert(0, os.path.dirname(__file__))
from commun import *
from bl_ext.user_default.nemo_kit import partage_medias as M, partage_sur as S
import shutil
D = os.path.join(OUT, "dehors"); shutil.rmtree(D, ignore_errors=True); os.makedirs(D); P = os.path.join(OUT, "piege.blend")
def pose(nom, b):
    p = os.path.join(D, nom); open(p, "wb").write(b); os.utime(p, (1e9, 1.1e9)); return p
def lus(): return [n for n in ("n.obj", "c.mdd") if os.stat(os.path.join(D, n)).st_atime > 1.05e9]
def remet(): [os.utime(os.path.join(D, n), (1e9, 1.1e9)) for n in ("n.obj", "c.mdd")]
compo(320, 180); s = bpy.context.scene
def cube(nom): me = bpy.data.meshes.new(nom); me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)]); o = bpy.data.objects.new(nom, me); s.collection.objects.link(o); return o
a = cube("noeud"); g = bpy.data.node_groups.new("Lit", "GeometryNodeTree"); g.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry"); lit, mot, fin = g.nodes.new("GeometryNodeImportOBJ"), g.nodes.new("FunctionNodeInputString"), g.nodes.new("NodeGroupOutput"); mot.string = pose("n.obj", b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"); g.links.new(mot.outputs[0], lit.inputs[0]); g.links.new(lit.outputs[0], fin.inputs[0]); a.modifiers.new("n", "NODES").node_group = g
b = cube("cache"); m = b.modifiers.new("c", "MESH_CACHE"); m.cache_format = "MDD"; m.filepath = pose("c.mdd", b"\0" * 200); t = b.modifiers.new("t", "CLOTH"); t.point_cache.name = "../../ailleurs"
a["ak_son"] = rb"\\serveur\x.wav"; a["ak_de"] = 3; b["ak_son"] = os.path.join(D, "x.wav"); b["ak_fx1_fichier"] = os.path.join(D, "t.cube"); a["note"] = "C:\\garde"
x = bpy.data.texts.new("t"); x.filepath = os.path.join(D, "t.txt"); s.render.views[0].file_suffix = "/../../vue"
q = bpy.data.node_groups.new("Sort", "CompositorNodeTree"); f = q.nodes.new("CompositorNodeOutputFile"); f.file_name = "../../nom"; f.file_output_items.new("RGBA", "../../piste"); f.file_output_items.new("RGBA", "dossier/piste"); s.compositing_node_group = q
i = bpy.data.images.new("tmp", 4, 4); i.filepath_raw = os.path.join(OUT, "r.png"); i.file_format = "PNG"; i.save(); i = bpy.data.images.load(i.filepath_raw); i.name = "rangee"; i.pack(); i.packed_files[0].filepath = os.path.join(D, "x.py"); i.use_fake_user = True
bpy.ops.wm.save_as_mainfile(filepath=P, compress=False, relative_remap=False)
remet(); bpy.ops.wm.open_mainfile(filepath=P, load_ui=False, use_scripts=False); bpy.context.view_layer.update(); mesure = lus(); print("sans le kit, Blender lit", mesure)
med = M.Medias(os.path.join(OUT, "part"))
def avant(): S.nettoie(S.tout(), med)
bpy.ops.wm.read_homefile(use_empty=True); remet()
with S.muet(True): S.ouvre(P, avant)
bpy.context.view_layer.update(); O = bpy.data.objects; ok("le projet est là", {"noeud", "cache"} <= set(O.keys())); ok("rien n'a été lu ailleurs, même à l'ouverture" if mesure else "(ce disque ne dit pas ce qui est lu)", not lus(), lus())
ok("le handler de lecture ne reste pas", not any(f.__name__ == "_charge" for f in bpy.app.handlers.load_post))
a, b = O["noeud"], O["cache"]; ok("un son noté en octets ou en nombre s'en va", "ak_son" not in a and "ak_de" not in a, dict(a)); ok("noté comme d'habitude, il est ramené au dossier du partage", med.permis(b["ak_son"]), b["ak_son"]); ok("une table de couleurs ne garde que son nom", b["ak_fx1_fichier"] == "t.cube"); ok("les autres notes ne changent pas", a["note"] == "C:\\garde")
ok("une simulation ne range rien ailleurs", ".." not in b.modifiers["t"].point_cache.name, b.modifiers["t"].point_cache.name); ok("un texte oublie d'où il vient", not bpy.data.texts["t"].filepath); s = bpy.context.scene; ok("une vue non plus", not set("/\\") & set(s.render.views[0].file_suffix), s.render.views[0].file_suffix)
f = next(n for n in s.compositing_node_group.nodes if n.bl_idname == "CompositorNodeOutputFile"); L = [f.file_name, *(k.name for k in f.file_output_items)]; ok("un nœud de sortie n'écrit pas plus haut, et garde ses sous-dossiers", not any(".." in v for v in L) and "dossier/piste" in L, L); ok("une image rangée ne sortirait pas ailleurs", bpy.data.images["rangee"].packed_files[0].filepath == "//x.py")
# si le nettoyage échoue
bpy.ops.wm.read_homefile(use_empty=True); remet()
def casse(): raise RuntimeError("exprès")
refus = False
with S.muet(True):
    try: S.ouvre(P, casse)
    except S.Refuse: refus = True
ok("un nettoyage raté refuse le projet, sans rien lire", refus and not lus() and "noeud" not in bpy.data.objects, (refus, lus()))
