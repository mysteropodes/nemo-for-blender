"""L'étiquette d'un dossier : les mêmes couleurs que pour un calque, gardées par une copie ; « Géométrie » ne se montre que sur demande"""
import os
import sys
import bpy
sys.path.insert(0, os.environ["R"] + "/tests")
from commun import compo, ok
from bl_ext.user_default.nemo_kit import folders, folders_ops, precomp, tl_data, tl_rows, units

C, NK, T = bpy.context, bpy.ops.nemo_kit, units.T()
GRIS = (.1, .1, .1)
proche = lambda a, b: all(abs(x - y) < 1e-3 for x, y in zip(a, b))


def forme(nom):
    NK.add_layer(kind="RECT")
    C.object.name = nom
    return C.object


compo()
sc = C.scene
a, b, seul = forme("A"), forme("B"), forme("Seul")
c, d = folders.new(C, [a], "Un"), folders.new(C, [b], "Deux")
folders.focus(C, c)
k = precomp.ctl(c)
ok("sans étiquette : la couleur par défaut", T.folder_tint(c, GRIS) == GRIS)
c.color_tag = "COLOR_03"
ok("une étiquette d'avant se voit encore", T.folder_tint(c, GRIS) == T.FOLDER_TINTS.get("COLOR_03") and T.folder_tag(c) == "COLOR_03", T.folder_tint(c, GRIS))
NK.layer_label(name=k.name, index=9)
ok("la même palette que les calques", proche(T.folder_tint(c, GRIS), tl_data.tint(9)), T.folder_tint(c, GRIS))
ok("le contenu garde sa couleur, l'autre dossier aussi", not a.ak_teinte_choisie and not d.ak_teinte_choisie)
ok("la nouvelle couleur compte comme un changement", T.folder_tag(c) != "COLOR_03", T.folder_tag(c))
NK.label_color("EXEC_DEFAULT", name=k.name, color=(.2, .4, .6))
ok("une couleur libre", proche(T.folder_tint(c, GRIS), (.2, .4, .6)), T.folder_tint(c, GRIS))
T.pick(C, [k, precomp.ctl(d), seul])
NK.layer_label(name=k.name, index=2)
ok("dossiers et calque choisis ensemble", all(proche(x.ak_teinte, tl_data.tint(2)) and x.ak_teinte_choisie for x in (c, d, seul)), [tuple(x.ak_teinte) for x in (c, d, seul)])
T.pick(C, [seul])
NK.layer_label(name=k.name, index=5)
ok("un dossier pas choisi : lui seul", proche(c.ak_teinte, tl_data.tint(5)) and proche(seul.ak_teinte, tl_data.tint(2)))
avant = set(bpy.data.collections)
folders.focus(C, c)
NK.duplicate()
neufs = [x for x in bpy.data.collections if x not in avant and precomp.ctl(x)]
ok("la copie garde la couleur", len(neufs) == 1 and proche(T.folder_tint(neufs[0], GRIS), tl_data.tint(5)), [(x.name, T.folder_tint(x, GRIS)) for x in neufs])
# « Géométrie »
ok("rien n'est déplié au départ", not T.is_unfolded(k) and not tl_rows._props(k), T.shown(k))
c.ak_ouvert = False
folders_ops.geometry(sc, c)
ok("montrer la géométrie ouvre le dossier", c.ak_ouvert and "location" in T.shown(k), T.shown(k))
folders_ops.geometry(sc, c)
ok("la cacher le laisse ouvert", c.ak_ouvert and not T.is_unfolded(k))
folders.focus(C, c)
NK.folder(do="GEO")
ok("par le menu du dossier", T.is_unfolded(k))
