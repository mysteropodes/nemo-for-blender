"""Volets détachables et Kease : clés de la timeline vues par Kease, détacher, rattacher, fermer, enregistrer, changer d'onglet."""
GARDE = "Compo 1"
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import floating as F, panes, reperes, kease as K
Q = []; pas = lambda *f: Q.extend(f); att = (rien,) * 8
LA = K.there()                                          # sans Kease (module d'un autre auteur), tout le reste se vérifie quand même
V = ("L", "R", "KEASE") if LA else ("L", "R")
avec = pas if LA else lambda *f: None
if not LA: print("A PART ce qui touche à Kease : module d'un autre auteur, pas installé ici", flush=True)
WS = lambda: bpy.context.window_manager.windows
def op(p, d="SHOW"):
    def f():
        with vue(): R["r"] = bpy.ops.nemo_kit.pane(pane=p, do=d)
    return f
def etat(): return {k: F.state(k) for k in F.PANES}
def types(w=None): return sorted(a.ui_type for a in (w or WS()[0]).screen.areas)
def photo(n, k):
    def f():
        with bpy.context.temp_override(window=F.floating(k)): bpy.ops.screen.screenshot(filepath=f"{OUT}/{n}.png")
    return f
def trou(): return max([a.width - r.width for a in WS()[0].screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI"] + [0])
def larges(): return all(280 < r.width < 330 for a in WS()[0].screen.areas if a.type == "NLA_EDITOR" for r in a.regions if r.type == "UI")
def pn(): from bl_ext.user_default.kease.ui import panel; return panel.get()
def cles(): return [(round(k.co.x), round(k.handle_right.x, 1), round(k.handle_right.y, 2)) for k in T.curves_for(O("Rectangle"), "location")[0].keyframe_points]
def cree():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT")
    o = O("Rectangle")
    for f, x in ((10, 0), (40, 4), (70, 1)): o.location.x = x; o.keyframe_insert("location", frame=f)
    T.show(o, {"location"})
    for fc in T.curves_for(o, "location"):
        for k in fc.keyframe_points: k.select_control_point = k.co.x < 50
    R["c"] = cles()
    with vue(): bpy.ops.ed.undo_push(message="depart")
def courbe(): p = pn(); R["k"] = p.request("apply_curve", curve=[[(0, 0)], [(90, 0), (10, 100), (100, 100)]], section=None); R["m"] = p.message
pas(esc, esc, cree, rien, lambda: ok("depart : les volets sont ancres", [etat()[k] for k in V] == ["DOCK"] * len(V), etat()))
avec(lambda: ok("Kease lit la bibliotheque d'After (copie)", len(pn().groups) == 4, [g.name for g in pn().groups]))
avec(courbe, rien, lambda: ok("Kease agit sur les cles choisies dans la timeline", cles()[0][1:] != R["c"][0][1:] and cles()[2] == R["c"][2], (R["c"], cles(), R["m"])), shot("kease"))
avec(lambda: touche("Z", "DOPESHEET_EDITOR", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z annule Kease", cles() == R["c"], cles()))
def tuile():
    """Vrai clic sur le 3e préréglage du volet Kease"""
    from bl_ext.user_default.kease.ui import panel
    r = G("NODE_EDITOR", "WINDOW"); q = panel.layout_for(r).rect(("preset", 0, 2)); s = panel.scale()
    clic(r.x + (q.x + q.w / 2) * s, r.y + r.height - (q.y + q.h / 2) * s)
avec(tuile, rien, rien, rien, lambda: ok("clic sur un prereglage de Kease : applique aux cles choisies", cles() != R["c"], (cles(), pn().message)), lambda: touche("Z", "NODE_EDITOR", oskey=True), rien, rien, rien, lambda: ok("Cmd+Z au-dessus de Kease", cles() == R["c"], cles()))
def verrou(): O("Rectangle").hide_select = True; courbe(); O("Rectangle").hide_select = False
avec(verrou, lambda: ok("calque verrouille : Kease n'y touche pas", cles() == R["c"] and not R["k"], cles()))
def outil(): O("Rectangle").select_set(True); p = pn(); R["k"] = p.request("tool", name="overshoot"); R["m"] = p.message
avec(outil, rien, lambda: ok("Overshoot pose ses pilotes", O("Rectangle").animation_data.drivers and all("kease" in d.driver.expression.lower() for d in O("Rectangle").animation_data.drivers), R["m"]), lambda: touche("Z", "DOPESHEET_EDITOR", oskey=True), rien, rien, rien)
for k, n in (("KEASE", "kease"), ("L", "projet"), ("R", "proprietes"))[not LA:]:
    pas(op(k, "FLOAT"), *att, lambda k=k, n=n: ok(f"{n} : detache, plus dans la fenetre principale", etat()[k] == "FLOAT" and F.docked(k) is None, (etat(), types())), photo("f_" + n, k),
        lambda k=k, n=n: ok(f"{n} : titre et accroche a la fenetre", any(F._title(w) == F.titre(F.floating(k)) and F._send(w, "parentWindow") for w in F._cocoa_windows()), [F._title(w) for w in F._cocoa_windows()]))
pas(shot("tous_detaches"), lambda: ok("il ne reste que la compo et la timeline", types() == ["DOPESHEET", "VIEW_3D"], types()))
avec(courbe, rien, lambda: ok("Kease detache agit toujours", cles() != R["c"], R["m"]))
def scene(): W().scene = bpy.data.scenes.new("Autre")
pas(scene, rien, lambda: ok("les fenetres suivent la compo ouverte", {w.scene.name for w in WS()} == {"Autre"}), lambda: setattr(W(), "scene", bpy.data.scenes["Compo 1"]), rien)
def onglet(n):
    def f():
        with vue(): bpy.ops.nemo_kit.open_space(name=n)
    return f
pas(onglet(reperes.space3d().name), rien, rien, lambda: R.update(l3=WS()[0].scene.name, l=[(w.workspace.name, types(w)) for w in WS()]), onglet("Motion"), *att, lambda: ok("chaque onglet retrouve sa scene, volets detaches", R["l3"] in reperes.usine("Scene", "Scene") and {w.scene.name for w in WS()} == {"Compo 1"}, (R["l3"], [w.scene.name for w in WS()])), lambda: ok("aller-retour vers Scene 3D : les volets sont toujours la", all(etat()[k] == "FLOAT" for k in V), (R["l"], etat(), [types(w) for w in WS()])))
def garde(): p = OUT + "/volets.blend"; bpy.ops.wm.save_as_mainfile(filepath=p, check_existing=False); bpy.ops.wm.open_mainfile(filepath=p, load_ui=True)
pas(garde, *att, *att, lambda: ok("enregistre, rouvert : encore detaches et accroches", [etat()[k] for k in V] == ["FLOAT"] * len(V) and sum(bool(F._send(w, "parentWindow")) for w in F._cocoa_windows()) == len(V) and {F.titre(F.floating(k)) for k in V} <= {F._title(w) for w in F._cocoa_windows()}, (etat(), [(F._title(w), bool(F._send(w, "parentWindow"))) for w in F._cocoa_windows()])))
for k, n in (("L", "projet"), ("R", "proprietes"), ("KEASE", "kease"))[:len(V)]:
    pas(op(k, "DOCK"), *att, lambda k=k, n=n: ok(f"{n} : rattache", etat()[k] == "DOCK", (etat(), types())))
pas(*att, lambda: ok("rattaches a leur place, sans bande vide", len(WS()) == 1 and trou() < 60 and larges() and panes.side_of(F.docked("L")) == "L" and F.docked("L").x < F.docked("R").x and (not LA or F.docked("KEASE").x > A("DOPESHEET_EDITOR").x), (trou(), types(), [(a.type, a.width) for a in WS()[0].screen.areas])), shot("rattaches"))
avec(op("KEASE"), *att, lambda: ok("menu : ferme Kease", etat()["KEASE"] == "" and "KeaseNodeTree" not in types(), types()), op("KEASE"), *att, lambda: ok("menu : le rouvre", etat()["KEASE"] == "DOCK"))
avec(op("KEASE"), *att, op("KEASE", "FLOAT"), *att, *att, lambda: ok("detacher un volet ferme", etat()["KEASE"] == "FLOAT" and F.docked("KEASE") is None, etat()), op("KEASE"), *att, lambda: ok("menu : ferme la fenetre", etat()["KEASE"] == "" and len(WS()) == 1), op("KEASE"), *att)
pas(op("VIEW", "FLOAT"), *att, lambda: ok("compo en fenetre", etat()["VIEW"] == "FLOAT" and "VIEW_3D" not in types()), photo("f_compo", "VIEW"), op("TIME", "FLOAT"), *att, lambda: ok("timeline en fenetre", etat()["TIME"] == "FLOAT"), photo("f_timeline", "TIME"), op("VIEW", "DOCK"), *att, op("TIME", "DOCK"), *att, lambda: ok("puis rattachees", len(WS()) == 1 and {"VIEW_3D", "DOPESHEET"} <= set(types()), (etat(), types())))
def taille(l):
    def f():
        import taille as t; t.L[0] = l
    return f
pas(taille(640), *att, *att, lambda: ok("fenetre reduite a un tiers d'ecran", W().width < 700, W().width), taille(1800), *att, *att, *att, *att, lambda: ok("agrandie : les volets retrouvent leur largeur", W().width == 1800 and larges() and trou() < 60 and panes.side_of(F.docked("L")) == "L" and len(types()) == 2 + len(V), (W().width, trou(), [(a.type, a.width, [r.width for r in a.regions if r.type == "UI"]) for a in WS()[0].screen.areas])), shot("agrandie"),
    taille(640), *att, *att, taille(1800), *att, *att, *att, *att, lambda: ok("et une deuxieme fois", larges() and trou() < 60, trou()))
def barre(): clic(440, W().height - 12)
pas(esc, rien, barre, rien, rien, rien, shot("menu1"), lambda: ev(470, W().height - 130), rien, rien, rien, rien, rien, rien, shot("menu2"), esc, rien, lambda: ok("dessin sans erreur", not skin._error, skin._error))
deroule(Q, .09)
