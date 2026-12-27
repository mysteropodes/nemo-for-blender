"""Réarranger les fenêtres à la souris : les cinq zones de dépôt, les bords, un onglet, un groupe, la compo, la timeline et Kease ; Échap ; rien ne se perd"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *
def debut():
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT") if not S().get("ak_compo") else None; bpy.ops.nemo_kit.add_layer(kind="RECT")
def tout(): return sorted([k for _g, t in DI.tabs(D._now) for k in t[1]] + D._now["hidden"]) == sorted(D._class) and set(D._now["hidden"]) <= DI.DISCRETS
def note(): R["f"] = forme(); R["b"] = boites()
Q = [calme(), esc, fais("layout", do="RESET"), calme(), debut, *att, montre("Propriétés"), *att, shot("depart"), v("au départ : la fenêtre d'usine", lambda: (forme() == usine(), forme())),
     v("chaque volet remplit sa colonne", lambda: (larges(), [(a.width, r.width) for a in W().screen.areas if panes.side_of(a) for r in a.regions if r.type == "UI"])),
     # un volet sous un groupe
     glisse(lambda: points(P + "align"), lambda: dans("R", .4, .08), photo="z_bas"), calme(), *att, v("Aligner sous le groupe de droite : la colonne se coupe en deux", lambda: (vus("G1") == [P + "align"] and Zo("G1").y < Zo("R").y and abs(Zo("G1").x - Zo("R").x) < 3, (vus("G1"), forme()))), shot("coupe"),
     # Échap
     note, glisse(lambda: points(P + "align"), lambda: dans("L", .4, .5), fin=False, photo="z_centre"), esc, *att, v("Échap : rien n'a bougé, plus rien de bleu", lambda: (forme() == R["f"] and not DD.vise and not DD._handles, forme())), lambda: ev(400, 300, "LEFTMOUSE", "RELEASE"), rien,
     # un onglet
     montre("Outils"), *att, glisse(lambda: onglet("R", "Shapper"), lambda: dans("VIEW", .95, .5), photo="z_droite"), calme(), *att, v("onglet Shapper à droite de la compo : une nouvelle colonne", lambda: (onglets("G2") == ["Shapper"] and Zo("VIEW").x < Zo("G2").x < Zo("R").x, forme())), shot("colonne"),
     glisse(lambda: onglet("R", "Suivi"), lambda: dans("G2", .4, .5), photo="z_onglet"), calme(), *att, v("onglet Suivi au milieu du groupe : en onglet, devant", lambda: (onglets("G2") == ["Shapper", "Suivi"] and reg("G2").active_panel_category == "Suivi", (onglets("G2"), reg("G2").active_panel_category))),
     glisse(lambda: onglet("G2", "Suivi"), lambda: (onglet("G2", "Shapper")[0], onglet("G2", "Shapper")[1] + 20), photo="z_rang"), calme(), *att, v("dans la bande : l'onglet change de rang", lambda: (onglets("G2") == ["Suivi", "Shapper"], onglets("G2"))),
     # un groupe entier
     glisse(lambda: pied("G2"), lambda: (4, dans("L")[1]), photo="z_bord"), calme(), *att, v("tout le groupe au bord gauche de la fenêtre : toute la hauteur", lambda: (Zo("G2").x < 5 and Zo("G2").height > W().height - 90 and onglets("G2") == ["Suivi", "Shapper"], (forme(), Zo("G2").height))), shot("bord"),
     # la compo, la timeline, Kease
     note, glisse(lambda: (A("VIEW_3D").x + 300, G("VIEW_3D", "HEADER").y + 12), lambda: dans("R", .5, .85), photo="z_compo"), calme(), *att, v("la compo par le vide de son en-tête, au-dessus des Propriétés", lambda: (Zo("VIEW").y > Zo("R").y and abs(Zo("VIEW").x - Zo("R").x) < 3, forme())), shot("compo"),
     fais("layout", do="RESET"), calme(), *att, v("revenir à la disposition enregistrée", lambda: (forme() == usine() and tout(), forme())), shot("revenu"),
     *([glisse(lambda: (Zo("KEASE").x + 200, next(r for r in Zo("KEASE").regions if r.type == "HEADER").y + 12), lambda: dans("VIEW", .5, .05), photo="z_kease"), calme(), *att, v("Kease sous la compo", lambda: (Zo("KEASE").y < Zo("VIEW").y and Zo("KEASE").y > Zo("TIME").y and abs(Zo("KEASE").width - Zo("VIEW").width) < 4, forme())), shot("kease")] if kease.there() else []),
     lambda: R.update(t=T.px(1)), glisse(lambda: (G("DOPESHEET_EDITOR", "HEADER").x + G("DOPESHEET_EDITOR", "HEADER").width * .62, G("DOPESHEET_EDITOR", "HEADER").y + 12), lambda: dans("VIEW", .5, .97), photo="z_time"), calme(), *att, v("la timeline au-dessus de la compo", lambda: (Zo("TIME").y > Zo("VIEW").y, forme())), shot("time"),
     fais("layout", do="RESET"), calme(), *att, v("rien ne s'est perdu", lambda: (tout() and pareil() and larges(), forme())), v("dessin sans erreur", lambda: (not skin._error, skin._error))]
deroule(Q)
