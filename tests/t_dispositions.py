"""Les dispositions : celles qui sont fournies, ce qu'on y change est retenu, revenir, enregistrer, enregistrer sous, supprimer ; fenêtres détachées avec leur place ; agrandir et revenir ; le menu Fenêtre ; ni la sélection ni l'annulation n'en souffrent"""
import sys, os, json; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *
def debut():
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT") if not S().get("ak_compo") else None; bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.ed.undo_push(message="un"); bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); bpy.ops.ed.undo_push(message="deux")
    R["n"] = len(S().objects); R["sel"] = {o.name for o in bpy.context.selected_objects if o.select_get()}
def sel(): return {o.name for o in W().view_layer.objects if o.select_get()}
def tout(): return sorted(k for _g, t in DI.tabs(D._now) for k in t[1]) + sorted(D._now["hidden"]) == sorted(D._class) or sorted([k for _g, t in DI.tabs(D._now) for k in t[1]] + D._now["hidden"]) == sorted(D._class)
def va(n): return [fais("layout", do="LOAD", name=n), calme(), *att, calme()]
def suit(n, t): return [*va(n), v(f"disposition {t}", lambda: (pareil() and tout() and larges() and D._nom[0] == n and not D.changee(n), (forme(), {k: (q[2] - q[0], q[3] - q[1]) for k, q in boites().items()}, larges(), D.changee(n), [(k, a_, b_) for a, b in [(D._now, DF.garde(D._saved, n))] for k in a for a_, b_ in [(a[k], b.get(k))] if a_ != b_ and k in ("bar", "hidden", "plies", "boite", "arbre", "fen", "colonnes", "G")]))), shot("d_" + n[1:])]
def tient(): R["x"] = Zo("L").width
def coins(): return {k: q for k, q in boites().items()}
def proche(a, b, t=3): return set(a) == set(b) and all(abs(x - y) <= t for k in a for x, y in zip(a[k], b[k]))
def survole(k, fx=.5, fy=.5): return lambda: ev(*dans(k, fx, fy))
def agr(x, y): return [lambda: (ev(x(), y()), ev(x(), y(), "ACCENT_GRAVE", "PRESS"), ev(x(), y(), "ACCENT_GRAVE", "RELEASE")), *att, *att]
def plein(): return W().screen.show_fullscreen
def lieux(): return {n: OS_.lieu(w, F.titre(w)) for n, w in F.nos().items()}
def cmdz(): touche("Z", "VIEW_3D", oskey=True)
Q = [calme(), esc, debut, *att, lambda: [D.supprime(n) for n in list(D._saved)], calme(), *att,
     *suit("@animation", "Animation"), *suit("@texte", "Texte"), *suit("@dessin", "Dessin 2D"), *suit("@petit", "Petit écran"), *suit("@standard", "Standard"),
     v("la sélection n'a pas bougé", lambda: (sel() == R["sel"] and R["sel"], (sel(), R["sel"]))),
     # retenir les changements
     tient, geste(lambda: (lambda a: tire(a.x + a.width + 3, a.y + a.height // 2, 90, 0, False))(Zo("L"))), rien, v("pendant qu'on tire, le volet suit déjà", lambda: (Zo("L").width > R["x"] + 60 and larges(), [(a.width, r.width) for a in W().screen.areas if panes.side_of(a) for r in a.regions if r.type == "UI"])), geste(lambda: (lambda a: [lambda: ev(a.x + a.width + 3, a.y + a.height // 2, "LEFTMOUSE", "RELEASE")])(Zo("L"))), *att, *att, *att, v("bord tiré à la souris : le volet suit", lambda: (abs(Zo("L").width - R["x"] - 90) < 4 and larges(), (R["x"], Zo("L").width))), v("la disposition est notée changée", lambda: (D.changee("@standard"),)), shot("tire"),
     *va("@animation"), *va("@standard"), v("on y revient : le changement est retenu", lambda: (abs(Zo("L").width - R["x"] - 90) < 6, Zo("L").width)),
     fais("layout", do="RESET"), calme(), *att, v("Revenir : comme au dernier enregistrement", lambda: (abs(Zo("L").width - R["x"]) < 6 and not D.changee("@standard"), Zo("L").width)),
     # enregistrer sous
     glisse(lambda: onglet("L", "Effets"), lambda: dans("L", .4, .06)), calme(), *att, fais("layout_save", name="À moi"), *att, lambda: R.update(b=coins()), *va("@texte"), *va("À moi"),
     v("Enregistrer sous, partir, revenir : tout est à la même place", lambda: (proche(coins(), R["b"]) and D._nom[0] == "À moi", (coins(), R["b"]))), shot("a_moi"),
     v("le fichier la garde", lambda: (lambda f: (f["version"] == 2 and f["nom"] == "À moi" and "garde" in f["dispositions"]["À moi"], (f["nom"], list(f["dispositions"]))))(fichier())),
     # fenêtres détachées
     glisse(lambda: onglet("R", "Shapper"), lambda: dans("VIEW", .5, .5), photo="z_fenetre"), calme(), *att, *att, v("onglet lâché dans la compo : sa fenêtre", lambda: (len(F.nos()) == 1 and vus("G2", F.nos()["W1"]) == [P + "rig"], (list(F.nos()), D._now["fen"]))),
     lambda: OS_.pose(F.nos()["W1"], [500, 300, 360, 420]), *att, *att, *att, *att, *att, fais("layout", do="SAVE"), *att, lambda: R.update(l=lieux()), *va("@standard"), v("une autre disposition : la fenêtre se ferme", lambda: (not F.nos() and tout(), D._now["fen"])),
     *va("À moi"), *att, v("de retour : la fenêtre se rouvre à sa place et à sa taille", lambda: (lambda a, b: (a.keys() == b.keys() and all(abs(x - y) < 6 for k in a if a[k] and b[k] for x, y in zip(a[k], b[k])), (a, b)))(lieux(), R["l"])),
     lambda: (ev(600, 600), D.choisit("@standard")), calme(), *att, fais("layout", do="DROP", name="À moi"), *att, v("supprimée", lambda: ("À moi" not in D._saved and "À moi" not in fichier()["dispositions"], list(D._saved))),
     fais("layout", do="RESET"), calme(), *att,
     # agrandir
     lambda: R.update(b=coins()), *agr(lambda: dans("TIME")[0], lambda: dans("TIME")[1]), v("la touche agrandit la timeline", lambda: (plein() and len(W().screen.areas) == 1 and W().screen.areas[0].type == "DOPESHEET_EDITOR", [a.type for a in W().screen.areas])), shot("plein_time"),
     *agr(lambda: 700, lambda: 500), v("la même touche rend tout comme avant", lambda: (not plein() and coins() == R["b"], coins())),
     *agr(lambda: dans("R")[0], lambda: dans("R")[1]), *att, v("Propriétés agrandi remplit la fenêtre", lambda: (plein() and larges(), [(a.width, r.width) for a in W().screen.areas for r in a.regions if r.type == "UI"])), shot("plein_r"), *agr(lambda: 700, lambda: 500), *att, *att, v("et revient à sa largeur", lambda: (coins() == R["b"] and larges(), coins())),
     # menu Fenêtre
     fais("arrange_pane", pane=P + "track", do="TOGGLE"), calme(), *att, v("menu Fenêtre, Suivi : devant", lambda: (reg("R").active_panel_category == "Suivi", reg("R").active_panel_category)),
     fais("arrange_pane", pane=P + "track", do="TOGGLE"), calme(), *att, v("une deuxième fois : fermé", lambda: ("Suivi" not in onglets("R") and P + "track" in D._now["hidden"], onglets("R"))),
     fais("arrange_pane", pane=P + "track", do="TOGGLE"), calme(), *att, v("une troisième : revenu, devant", lambda: (reg("R").active_panel_category == "Suivi", (onglets("R"), reg("R").active_panel_category))),
     fais("pane", pane="L", do="SHOW"), calme(), *att, v("colonne de gauche fermée", lambda: (Zo("L") is None, forme())), fais("arrange_pane", pane=P + "controls", do="TOGGLE"), calme(), *att, v("Effets demandé : sa colonne se rouvre à sa place, Effets devant", lambda: (Zo("L") and reg("L").active_panel_category == "Effets" and proche(coins(), R["b"], 8), coins())),
     lambda: ev(*dans("VIEW")), fais("layout", do="RESET"), calme(), *att,
     # annuler
     v("sélection toujours là", lambda: (sel() == R["sel"], sel())), cmdz, *att, v("Cmd+Z défait le dernier calque, pas la disposition", lambda: (len(S().objects) < R["n"] and pareil(), (len(S().objects), R["n"], forme()))),
     v("dessin sans erreur", lambda: (not skin._error, skin._error))]
deroule(Q, .07)
