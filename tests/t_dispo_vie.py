"""La vie d'une disposition : le fichier de la 0.8.0 au lancement, un projet rouvert avec une fenêtre détachée, la fenêtre et l'interface qui changent de taille, l'éditeur d'expression qui reste ouvert, un volet repris d'une fenêtre détachée"""
import sys, os, json; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *; from bl_ext.user_default.nemo_kit import expr_commandes, expr_ui, exprs
VIEUX = {"now": {"L": [["@AK_PT_project", ["AK_PT_project", "AK_PT_align"]]], "R": [["@AK_PT_selected", ["AK_PT_selected"]], ["@AK_PT_controls", ["AK_PT_controls"]]], "F": [["@AK_PT_rig", ["AK_PT_rig"], "R", 1]], "hidden": ["AK_PT_layers"], "bar": "LEFT", "kease": "L"},
         "saved": {"Vieux dessin": {"L": [["@AK_PT_controls", ["AK_PT_controls"]]], "R": [["@AK_PT_project", ["AK_PT_project"]]], "F": [], "hidden": [], "bar": "LEFT", "kease": "R"}}}
fin = [calme(), *att, *att]
def lance08():
    with open(D._path(), "w") as f: json.dump(VIEUX, f)
    D._start()
def note(k): return lambda: R.__setitem__(k, boites())
def pres(a, b, n=3): return a and b and set(a) == set(b) and all(abs(x - y) <= n for k in a for x, y in zip(a[k], b[k]))
def large(k): b = boites()[k]; return (b[2] - b[0]) / bpy.context.preferences.system.ui_scale
def sauve(): R["f"] = OUT + "/vie.blend"; bpy.ops.wm.save_as_mainfile(filepath=R["f"], copy=True); bpy.ops.wm.open_mainfile(filepath=R["f"], load_ui=True)
def coins(k): F_ = F.nos(); return OS_.lieu(F_[k], F.titre(F_[k])) if k in F_ else None
def cadre(l): return lambda: sys.modules["taille"].L.__setitem__(0, l)      # taille.py remet la fenêtre à cette largeur
def echelle(v_): return lambda: setattr(bpy.context.preferences.view, "ui_scale", v_)
def expr():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); expr_commandes.put(bpy.context.object, "location", "value"); bpy.ops.nemo_kit.expr_editor("EXEC_DEFAULT", path="location")
def reprend():
    """Le volet de W1 pris par ses points et déposé sous Propriétés, dans la principale : la souris reste suivie par la fenêtre d'où l'on part"""
    w = F.nos()["W1"]; k = P + "align"; x, y = points(k, w); a = Zo("R"); m = W(); X, Y = m.x + a.x + a.width / 2 - w.x, m.y + a.y + a.height * .12 - w.y
    e = lambda x, y, t="MOUSEMOVE", v_="NOTHING": simule(w, type=t, value=v_, x=int(x), y=int(y))
    return [lambda: (e(x - 30, y), e(x, y)), lambda: e(x, y, "LEFTMOUSE", "PRESS"), *[lambda q=q: e(x + (X - x) * q / 4, y + (Y - y) * q / 4) for q in range(1, 5)], rien, lambda: e(X, Y), rien, lambda: R.update(bleu=DG.vise.get("texte"), ou=DG.vise.get("ou")), shot("reprend"), lambda: e(X, Y, "LEFTMOUSE", "RELEASE"), rien]
with_ = lambda k: DI.find(D._now, P + k)
Q = [calme(), esc, lance08, *fin, v("0.8.0 : Kease à gauche de la timeline, comme avant", lambda: ((Zo("KEASE").x < Zo("TIME").x if kease.there() else Zo("KEASE") is None) and pareil(), forme())), v("0.8.0 : les volets où ils étaient, celui qui était détaché rentre à droite", lambda: (vus("L") == [P + "project", P + "align"] and vus("R")[0] == P + "selected" and with_("rig")[0] == "R" and P + "layers" in D._now["hidden"], (vus("L"), vus("R"), with_("rig"), D._now["devant"], D._now["hidden"]))), shot("v08"),
     fais("layout", do="LOAD", name="Vieux dessin"), *fin, v("0.8.0 : la disposition enregistrée s'ouvre", lambda: (with_("project")[0] == "R" and with_("controls")[0] == "L" and pareil(), (D._nom[0], forme()))), shot("v08_dessin"),
     lambda: [D.supprime(n) for n in list(D._saved)], *fin, fais("layout", do="LOAD", name="@standard"), *fin,
     montre("Propriétés"), *att, fais("arrange_pane", pane=P + "align", do="FLOAT"), *fin, v("Aligner dans sa fenêtre", lambda: (list(F.nos()) == ["W1"], list(F.nos()))),
     lambda: OS_.pose(F.nos()["W1"], [420, 300, 380, 440], F.titre(F.nos()["W1"])), *fin, *att, lambda: R.update(c=coins("W1")), note("b"), sauve, *fin, *fin, *fin,
     v("projet rouvert : une seule fenêtre détachée, à sa place", lambda: (list(F.nos()) == ["W1"] and len(bpy.context.window_manager.windows) == 2 and coins("W1") == R["c"], (R["c"], coins("W1"), len(bpy.context.window_manager.windows)))), v("et les zones comme avant", lambda: (pres(boites(), R["b"]), (boites(), R["b"]))),
     expr, *fin, v("l'éditeur d'expression s'ouvre", lambda: (expr_ui.window() is not None,)), fais("layout", do="LOAD", name="@animation"), *fin, *fin,
     v("changer de disposition ferme les volets détachés, pas l'éditeur d'expression", lambda: (expr_ui.window() is not None and not F.nos() and len(bpy.context.window_manager.windows) == 2, list(F.nos()))), v("il garde son titre", lambda: (sys.platform != "darwin" or "Expression" in [OS_._title(n) for n in OS_._cocoa_windows()],)),
     fais("layout", do="LOAD", name="@standard"), *fin, *fin, v("de retour : Aligner dans sa fenêtre, à sa place", lambda: (coins("W1") == R["c"], coins("W1"))),
     geste(reprend), *fin, v("repris de sa fenêtre et posé sous Propriétés : la fenêtre vide se ferme", lambda: (not F.nos() and with_("align")[0] not in ("R", "L") and Zo(with_("align")[0]).y < Zo("R").y, (R["bleu"], R["ou"], forme()))), shot("repris"),
     lambda: bpy.app.timers.register(lambda: None), fais("layout", do="RESET"), *fin, note("b"), lambda: R.update(l=large("L"), r=large("R")),
     cadre(1150), *fin, *fin, *fin, v("fenêtre plus petite : les colonnes gardent leur largeur", lambda: ((W().width < 1300 or sys.platform != "darwin") and abs(large("L") - R["l"]) < 25 and larges() and pareil(), (W().width, R["l"], large("L"), large("R")))), shot("petite"), cadre(1800), *fin, *fin, *fin, v("fenêtre de retour : tout pareil", lambda: (abs(large("L") - R["l"]) < 4 and abs(large("R") - R["r"]) < 4 and pareil(), (W().width, W().height, boites(), R["b"]))),
     echelle(1.3), *fin, *fin, *fin, v("interface agrandie : les colonnes suivent", lambda: (abs(large("L") - R["l"]) < 12 and larges(), (R["l"], large("L")))), shot("echelle"), echelle(1), *fin, *fin, *fin, v("interface de retour : tout pareil", lambda: (abs(large("L") - R["l"]) < 4 and abs(large("R") - R["r"]) < 4 and pareil(), (large("L"), large("R")))),
     v("la disposition n'a pas l'air changée", lambda: (not D.changee(D._nom[0]), D._nom[0])), v("dessin sans erreur", lambda: (not skin._error, skin._error))]
deroule(Q, .07)
