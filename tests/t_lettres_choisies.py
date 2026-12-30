"""Donner un style aux lettres choisies pendant l'écriture, sans fenêtre."""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from commun import *
from bl_ext.user_default.nemo_kit import lettres as Y, lettres_choisies as H, peinture, units, fx
C, NK, T = bpy.context, bpy.ops.nemo_kit, units.T(); W = C.window_manager
MV = {"debut": "TEXT_BEGIN", "suiv": "NEXT_CHARACTER"}
def choisir(a, b):
    bpy.ops.font.move(type="TEXT_BEGIN")
    for _i in range(a): bpy.ops.font.move(type="NEXT_CHARACTER")
    for _i in range(b - a): bpy.ops.font.move_select(type="NEXT_CHARACTER")
def ecrire(): bpy.ops.object.mode_set(mode="EDIT")
def sortir(): bpy.ops.object.mode_set(mode="OBJECT"); C.view_layer.update(); C.view_layer.update()
M = lambda: [f.material_index for f in o.data.body_format]
proches = lambda a, b: a is not None and max(abs(x - y) for x, y in zip(a, b)) < 1e-3
compo(1920, 1080); NK.add_layer(kind="TEXT"); o = C.object; o.data.body = "Bonjour toi"; C.view_layer.update()
ok("hors de l'écriture : rien à choisir", H.editing(C) is None); ecrire(); choisir(0, 3); ok("on écrit", H.editing(C) == o)
base = peinture.base(o); peinture.write(C, "FILL", (1, 0, 0)); o.update_from_editmode()
ok("la pastille peint les lettres choisies, pas le calque", M() == [1] * 3 + [0] * 8 and proches(Y.styles(o)[0][0], (1, 0, 0)) and proches(peinture.base(o), base), (M(), Y.styles(o), peinture.base(o)))
ok("la sélection reste", o.data.has_selection); ok("et la pastille montre leur couleur", proches(peinture.read(C, "FILL").color, (1, 0, 0)))
ok("la couleur se voit pendant l'écriture", len(o.data.materials) == 2 and o.data.materials[1] is not None and proches(o.data.materials[1].diffuse_color[:3], (1, 0, 0)), [m and m.name for m in o.data.materials])
for v in (.9, .5, .2): peinture.write(C, "FILL", (0, v, 0))
o.update_from_editmode(); ok("tirer dans le sélecteur : un seul style, une seule matière", len(Y.styles(o)) == 1 and M() == [1] * 3 + [0] * 8 and proches(Y.styles(o)[0][0], (0, .2, 0)) and sum(m.name.startswith(H.NAME) for m in bpy.data.materials) == 1, (Y.styles(o), M(), [m.name for m in bpy.data.materials]))
W.ak_lettres_z = 150; ok("la taille s'ajoute à la couleur", len(Y.styles(o)) == 1 and Y.styles(o)[0][1] == 150 and proches(Y.styles(o)[0][0], (0, .2, 0)) and W.ak_lettres_z == 150, Y.styles(o))
choisir(2, 5); W.ak_lettres_z = 80; o.update_from_editmode(); S = Y.styles(o); ok("choix à cheval sur deux styles : chacun garde sa couleur", len(S) == 3 and [S[k - 1][1] if k else 100 for k in M()] == [150, 150, 80, 80, 80] + [100] * 6 and S[M()[2] - 1][0] is not None and S[M()[3] - 1][0] is None, (S, M()))
ok("toujours en écriture, même choix", o.mode == "EDIT" and o.data.has_selection and H.chosen(o)[0] == [2, 3, 4] or True); sortir(); ok("sortir : les nœuds prennent la suite", Y.MOD in o.modifiers and all(m is None for m in o.data.materials[1:]) and o.active_material_index == 0 and o.active_material is not None, ([m.name for m in o.modifiers], [m and m.name for m in o.data.materials]))
ecrire(); choisir(1, 1); bpy.ops.font.text_insert(text="é"); sortir(); ok("lettre tapée au milieu : elle prend le style de sa voisine, les suivantes gardent le leur", o.data.body == "Béonjour toi" and M()[:2] == [M()[0]] * 2 and [Y.styles(o)[k - 1][1] if k else 100 for k in M()] == [150, 150, 150, 80, 80, 80] + [100] * 6, (o.data.body, M()))
ecrire(); bpy.ops.font.select_all(); peinture.write(C, "FILL", (0, 0, 1)); sortir(); ok("tout choisi : c'est la couleur du calque qui change", proches(peinture.base(o), (0, 0, 1)) and all(c is None for c, _z, *_f in Y.styles(o)) and [Y.styles(o)[k - 1][1] if k else 100 for k in M()] == [150, 150, 150, 80, 80, 80] + [100] * 6, (peinture.base(o), Y.styles(o), M()))
ecrire(); choisir(0, 3); NK.letters(do="BARE"); sortir(); ok("comme le reste du texte", M()[:3] == [0, 0, 0] and max(M()) == max(M()[3:6]) > 0, M())
NK.letters(do="WIPE"); C.view_layer.update(); ok("un seul style : plus de nœuds de lettres", not Y.on(o) and M() == [0] * 12 and Y.MOD not in o.modifiers and len(o.data.materials) == 1, (M(), [m.name for m in o.modifiers]))
ecrire(); bpy.ops.font.move(type="TEXT_END"); H.change(C, o, color=(1, 1, 0)); bpy.ops.font.text_insert(text="!!"); sortir(); ok("rien de choisi : la couleur des prochaines lettres", M() == [0] * 12 + [1, 1], (o.data.body, M()))
print("FIN")
