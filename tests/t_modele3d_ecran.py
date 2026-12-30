"""Un modèle 3D et son ambiance dans la fenêtre : l'import, le volet, la vue, l'heure, l'annulation, la copie, l'effacement"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ecran import *
import modeles_essai as E
from bl_ext.user_default.nemo_kit import ambiance as A, comp, modele3d_copie as K, modele3d_temps as P, modele3d_veille as V
D, N, C = bpy.data, bpy.ops.nemo_kit, {}
comp.setup(S(), 1280, 720, 25, 3, (.1, .1, .12), "2D"); E.plie(OUT); E.objets(OUT)

modeles = lambda: [o for o in S().objects if K.modele(o)]
dossiers = lambda: [c for c in D.collections if K.MODELE in c]
def depose():
    with vue(): N.import_footage("INVOKE_DEFAULT", directory=OUT, files=[{"name": "plie.glb"}])
def valide():
    if not modeles(): touche("RET")
def importe():
    L = modeles(); ok("le fichier glissé donne un calque, une ambiance l'éclaire", len(L) == 1 and A.du(S()) is not None, [o.name for o in S().objects]); C["o"] = L[0].name; bpy.ops.ed.undo_push(message="import")
    ok("choisi, prêt à être bougé", bpy.context.object == L[0] and L[0].select_get(), bpy.context.object)
o = lambda: D.objects[C["o"]]
def taille(): return round(o().evaluated_get(bpy.context.evaluated_depsgraph_get()).dimensions.x, 2)
def a12(): S().frame_set(12); C["plie"] = taille()
def a24(): S().frame_set(24); ok("la vue suit l'animation du fichier", taille() != C["plie"], (C["plie"], taille())); S().frame_set(12); bpy.ops.ed.undo_push(message='image 12')
def vite():
    o().ak_m3d_vitesse = 200; bpy.ops.ed.undo_push(message="vitesse")
def vite2(): ok("deux fois plus vite : autre pose à la même image", taille() != C["plie"], (C["plie"], taille()))
def annule():
    with vue(): bpy.ops.ed.undo()
def refait():
    with vue(): bpy.ops.ed.redo()
def revenu(): ok("annuler rend la vitesse et la pose", round(o().ak_m3d_vitesse) == 100 and taille() == C["plie"], (o().ak_m3d_vitesse, taille()))
def revite(): ok("rétablir aussi", round(o().ak_m3d_vitesse) == 200 and taille() != C["plie"], (o().ak_m3d_vitesse, taille()))
def tourne(): o().ak_m3d_anim = "Tourne"; bpy.ops.ed.undo_push(message="animation"); ok("l'autre animation du fichier", o()[P.CLIP] == "Tourne")
def double():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); o().select_set(True); bpy.context.view_layer.objects.active = o(); N.duplicate("EXEC_DEFAULT", True)
def doublee():
    L = modeles(); q = [x for x in L if x != o()]; ok("copié : deux calques, chacun ses matières", len(L) == 2 and q and q[0].material_slots[0].material != o().material_slots[0].material, L)
    if q: q[0][P.DEBUT] = 10.0; P.place(q[0], S()); ok("chacun son heure, chacun son dossier", K.dossier(q[0]) != K.dossier(o()), len(dossiers()))
def ambiance():
    with vue(): T.pick(bpy.context, [A.du(S())])
def coucher():
    with vue(): N.ambiance("EXEC_DEFAULT", True, nom="sunset")
    ok("une autre ambiance", A.du(S())["ak_ambiance_nom"] == "sunset" and len([x for x in S().objects if A.est(x)]) == 1)
def montre(): A.du(S()).ak_ambiance_montre = True; bpy.ops.ed.undo_push(message="montre")
def efface():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); q = A.du(S()); q.select_set(True); bpy.context.view_layer.objects.active = q; bpy.ops.object.delete("EXEC_DEFAULT", True)
def effacee(): ok("ambiance effacée : le fond est libre", A.du(S()) is None and A.FAITE not in S().world and not [n for n in S().world.node_tree.nodes if n.name.startswith("AK_amb")], A.du(S()))
def remise(): ok("annuler la rend, telle qu'elle était", A.du(S()) is not None and A.FAITE in S().world and A.du(S())["ak_ambiance_nom"] == "sunset")
def tout():
    with vue(): bpy.ops.object.select_all(action="DESELECT"); [x.select_set(True) for x in modeles()]; bpy.context.view_layer.objects.active = o(); bpy.ops.object.delete("EXEC_DEFAULT", True)
def vide(): ok("modèles effacés : leurs dossiers aussi", not dossiers(), dossiers())
def rendus(): ok("annuler les rend entiers", len(modeles()) == 2 and all(K.dossier(x) and len(K.dossier(x).objects) for x in modeles()), dossiers())
def moyen():
    with vue(): N.modele3d("EXEC_DEFAULT", True, filepath=OUT + "/objets.glb")
    ok("un second fichier n'ajoute pas d'ambiance", len([x for x in S().objects if A.est(x)]) == 1 and len(modeles()) == 3)
lance([lambda: ev(900, 600), depose, rien, valide, rien, rien, importe, shot("importe"), a12, a24, rien, shot("volet"), vite, rien, vite2, annule, rien, rien, revenu, refait, rien, rien, revite, tourne, rien, shot("tourne"), double, rien, rien, rien, doublee, rien, ambiance, rien, shot("ambiance"), coucher, montre, rien, rien, shot("coucher"),
       efface, rien, rien, rien, effacee, annule, rien, rien, annule, rien, rien, remise, tout, rien, rien, rien, vide, annule, rien, rien, annule, rien, rien, rendus, moyen, rien, rien, shot("deux")], .35)
