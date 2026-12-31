"""Ranger les volets un par un : prendre un titre par ses points, réordonner, changer de colonne, nouvel onglet, détacher, fermer ; colonnes échangées, barre d'outils"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *; from bl_ext.user_default.nemo_kit import edit_mode, ui as volets, projet_zones as PZ
def boite(g, k): r = reg(g); return r, next(q for q in peek.panels(r) if D.name(q[0]) == k)
def avant(g, k): return lambda: (reg(g).x + 120, reg(g).y + boite(g, k)[1][4] - 3)
def apres(g, k): return lambda: (reg(g).x + 120, reg(g).y + boite(g, k)[1][2] + 3)
def vol(k, do, **m): return fais("arrange_pane", pane=P + k, do=do, **m)
def debut():
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT") if not S().get("ak_compo") else None; bpy.ops.nemo_kit.add_layer(kind="RECT")
def caches(): return [k for k in D._now["hidden"] if k not in DI.DISCRETS]      # ceux qui ne s'ouvrent qu'à la demande sont cachés au départ
def usine(): ok("les volets sont ceux de toujours", D._rank(D._now) == D._rank(DI.tidy({})) and volets.AK_PT_selected.__name__ == "AK_PT_selected", D._done)
def fermer():
    with bpy.context.temp_override(window=F.nos()["W1"]): bpy.ops.wm.window_close()
def menu_vu():
    R["m"] = 0; f = M_.AK_MT_pane.draw
    def g(self, c): R["m"] += 1; f(self, c)
    M_.AK_MT_pane.draw = g; bpy.utils.unregister_class(M_.AK_MT_pane); bpy.utils.register_class(M_.AK_MT_pane)
prise = lambda k: lambda: points(P + k)
fin = [calme(), *att]
Q = [calme(), esc, lambda: [D.supprime(n) for n in list(D._saved)], *fin, debut, *att, usine, montre("Propriétés"), *att,
     v("lecture des volets : ceux de l'onglet, dans l'ordre", lambda: (vus("R")[:3] == [P + "selected", P + "align", P + "presets"], vus("R"))),
     glisse(prise("align"), avant("R", P + "selected"), photo="trait"), *fin, v("Aligner passe au-dessus de Propriétés", lambda: (vus("R")[:2] == [P + "align", P + "selected"], vus("R"))),
     menu_vu, lambda: clic(*points(P + "align")), *att, v("clic sur les points : le menu du volet", lambda: (R["m"] > 0 and M_.menu_of[0] == P + "align", R["m"])), shot("menu"), esc, *att,
     montre("Projet"), *att, glisse(prise("align"), apres("L", P + "project"), photo="colonne"), *fin, v("Aligner passe sous Projet, colonne de gauche", lambda: (vus("L") == [P + "project", P + "align"] and P + "align" not in vus("R"), (vus("L"), vus("R")))), shot("gauche"), lambda: ok("déplacé un volet : Projet se dessine toujours", bool(PZ.box(reg("L"), "TOOL")), len(PZ._all.get(reg("L").as_pointer(), ()))),
     v("les deux se voient en entier : Projet laisse sa place à Aligner", lambda: (boite("L", P + "align")[1][2] >= -2 and boite("L", P + "project")[1][2] > boite("L", P + "align")[1][4] - 6, (boite("L", P + "align")[1][1:], boite("L", P + "project")[1][1:]))),
     glisse(prise("align"), lambda: (reg("L").x + reg("L").width - 8, reg("L").y + 200), photo="onglet"), *fin, v("déposé sur les onglets : son propre onglet", lambda: (onglets("L") == ["Projet", "Assets", "Effets", "Aligner"] and vus("L") == [P + "align"], (onglets("L"), vus("L")))), shot("son_onglet"),
     glisse(prise("align"), lambda: dans("VIEW"), photo="detacher"), *fin, *att, v("déposé dans la compo : sa fenêtre, qui ne montre que lui", lambda: (vus("G1", F.nos()["W1"]) == [P + "align"], D._now["fen"])),
     fermer, *fin, *att, *att, *fin, v("fenêtre fermée : il revient à sa place", lambda: (not D._now["fen"] and onglets("L") == ["Projet", "Assets", "Effets", "Aligner"], (D._now["fen"], onglets("L")))),
     fais("layout", do="RESET"), *fin, montre("Propriétés"), *att, usine, v("revenir : l'ordre d'origine", lambda: (vus("R")[:3] == [P + "selected", P + "align", P + "presets"], vus("R"))),
     fais("layout", do="SWAP"), *fin, v("colonnes échangées", lambda: (Zo("R").x < Zo("VIEW").x < Zo("L").x and larges(), forme())), shot("echange"), fais("layout", do="SWAP"), *fin, usine,
     vol("layers", "HIDE"), *fin, v("volet fermé", lambda: (P + "layers" not in vus("R") and caches() == [P + "layers"], (caches(), vus("R")))), vol("layers", "SHOW"), *fin, v("volet rouvert", lambda: (not caches(), caches())), usine,
     vol("rig", "HIDE"), *fin, montre("Shapper"), *fin, *att, v("Shapper fermé, puis demandé par une commande : il revient", lambda: (vus("R") == [P + "rig"], vus("R"))),
     vol("project", "R"), *fin, vol("controls", "R"), *fin, v("colonne de gauche vidée : elle se ferme", lambda: (Zo("L") is None and onglets("L") == ["Assets"], D._now["G"]["L"])), shot("vide"),
     lambda: bpy.ops.nemo_kit.edit(), *fin, *att, v("dans Edit, elle revient avec Assets", lambda: (Zo("L") is not None and vus("L") == ["AK_PT_assets"], (Zo("L"), D._now["G"]["L"]))), shot("vide_edit"),
     lambda: edit_mode.quitte(bpy.context), *fin, *att, v("hors d'Edit, elle se referme", lambda: (Zo("L") is None, forme())),
     montre("Projet"), *fin, *att, glisse(prise("project"), lambda: (Zo("VIEW").x + 30, dans("VIEW")[1]), photo="bord"), *fin, v("déposé au bord gauche de la compo : une colonne revient", lambda: (vus("G1") == [P + "project"] and Zo("G1").x < Zo("VIEW").x, (vus("G1"), forme()))), shot("revenue"),
     fais("layout", do="RESET"), *fin, fais("layout", do="BAR", name="TOP"), *fin, v("barre d'outils en haut", lambda: (not A("VIEW_3D").spaces.active.show_region_toolbar,)), shot("barre_haut"), fais("layout", do="BAR", name="RIGHT"), *fin, v("barre d'outils à droite", lambda: (G("VIEW_3D", "TOOLS").alignment == "RIGHT" and A("VIEW_3D").spaces.active.show_region_toolbar, G("VIEW_3D", "TOOLS").alignment)), shot("barre_droite"),
     fais("layout", do="RESET"), *fin, v("barre d'outils revenue à gauche", lambda: (G("VIEW_3D", "TOOLS").alignment == "LEFT",)), usine, shot("fin"), v("dessin sans erreur", lambda: (not skin._error, skin._error))]
deroule(Q, .08)
