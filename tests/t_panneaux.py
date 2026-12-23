"""Ranger les volets : prendre un titre par ses points, réordonner, changer de colonne, nouvel onglet, détacher, cacher ; colonnes échangées, barre d'outils, Kease ; dispositions gardées, réinitialiser"""
import sys, os, json; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import docking as D, floating as F, kease, panes, peek, ui as volets
def col_(s): return next((a for a in W().screen.areas if panes.side_of(a) == s), None)
def reg(s): return next(q for q in col_(s).regions if q.type == "UI")
def vus(s): return [D._name(q[0]) for q in peek.panels(reg(s))] if col_(s) else None
def onglets(s): return [t[0] for t in D._now[s]]
def boite(s, k): r = reg(s); q = next(q for q in peek.panels(r) if D._name(q[0]) == k); return r, q
def points(s, k): r, q = boite(s, k); return r.x + q[3] - 8, r.y + (q[4] + q[5]) / 2
def montre(t):
    def f(): panes.show(bpy.context, t); [a.tag_redraw() for a in W().screen.areas]
    return f
def glisse(s, k, but, fin=True, photo=None):
    def f():
        a, b = points(s, k); c, d = but(); G_ = tire(a, b, c - a, d - b, False); return G_ + ([rien, shot(photo)] if photo else []) + ([lambda: ev(c, d, "LEFTMOUSE", "RELEASE")] if fin else [])
    return geste(f)
def avant(s, k): return lambda: (reg(s).x + 120, reg(s).y + boite(s, k)[1][4] - 3)
def apres(s, k): return lambda: (reg(s).x + 120, reg(s).y + boite(s, k)[1][2] + 3)
def bande(s): return lambda: (reg(s).x + reg(s).width - 8, reg(s).y + 200)
def compo(fx=.5): return lambda: (A("VIEW_3D").x + A("VIEW_3D").width * fx, A("VIEW_3D").y + 300)
def v(n, f): return lambda: ok(n, *(lambda q: q if isinstance(q, tuple) else (q,))(f()))
def op(do, name=""):
    def f():
        with vue(): bpy.ops.nemo_kit.layout(do=do, name=name)
    return f
def vol(k, do, **m):
    def f():
        with vue(): bpy.ops.nemo_kit.arrange_pane(pane=k, do=do, **m)
    return f
att = [rien] * 8; long = [rien] * 22
def debut():
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT") if not S().get("ak_compo") else None; bpy.ops.nemo_kit.add_layer(kind="RECT")
def usine(): ok("au départ : rien n'est touché", D._mark(D._now) == "" and D._done[0] == "" and volets.AK_PT_selected.__name__ == "AK_PT_selected" and hasattr(bpy.types, "AK_PT_align"), D._done)
def fermer():
    w = F.floating("F:" + D._now["F"][0][0]); 
    with bpy.context.temp_override(window=w): bpy.ops.wm.window_close()
def menu_vu():
    R["m"] = 0; f = D.AK_MT_pane.draw
    def g(self, c): R["m"] += 1; f(self, c)
    D.AK_MT_pane.draw = g; bpy.utils.unregister_class(D.AK_MT_pane); bpy.utils.register_class(D.AK_MT_pane)
def fichier(): return json.load(open(os.path.join(bpy.utils.extension_path_user("bl_ext.user_default.nemo_kit"), D.FILE)))
def garder():
    with vue(): bpy.ops.nemo_kit.layout_save("EXEC_DEFAULT", name="Dessin")
P = "AK_PT_"
Q = [esc, op("RESET"), debut, *att, usine, montre("Propriétés"), *att, shot("depart"),
     v("lecture des volets : ceux de l'onglet, dans l'ordre", lambda: (vus("R")[:3] == [P + "selected", P + "align", P + "presets"], vus("R"))),
     glisse("R", P + "align", avant("R", P + "selected"), photo="trait"), *att, v("Aligner passe au-dessus de Propriétés", lambda: (vus("R")[:2] == [P + "align", P + "selected"], vus("R"))),
     menu_vu, lambda: clic(*points("R", P + "align")), *att, v("clic sur les points : le menu du volet", lambda: (R["m"] > 0 and D.menu_of[0] == P + "align", R["m"])), shot("menu"), esc, *att,
     montre("Projet"), *att, glisse("R", P + "align", apres("L", P + "project"), photo="colonne"), *att, v("Aligner passe sous Projet, colonne de gauche", lambda: (vus("L") == [P + "project", P + "align"] and P + "align" not in vus("R"), (vus("L"), vus("R")))), shot("gauche"),
     glisse("L", P + "align", bande("L"), photo="onglet"), *att, v("déposé sur les onglets : son propre onglet", lambda: (onglets("L") == ["Projet", "Effets", "Aligner"] and vus("L") == [P + "align"], (onglets("L"), vus("L")))), shot("son_onglet"),
     glisse("L", P + "align", compo(), photo="detacher"), *long, v("déposé dans la compo : sa fenêtre", lambda: (len(D._now["F"]) == 1 and F.floating("F:Aligner") is not None, D._now["F"])),
     v("la fenêtre ne montre que lui", lambda: (lambda w: ([D._name(q[0]) for a in w.screen.areas for r in a.regions if r.type == "UI" for q in peek.panels(r)] == [P + "align"], [q[0] for a in w.screen.areas for r in a.regions if r.type == "UI" for q in peek.panels(r)]))(F.floating("F:Aligner"))),
     fermer, *long, v("fenêtre fermée : il revient à sa place", lambda: (not D._now["F"] and onglets("L") == ["Projet", "Effets", "Aligner"], D._now["L"])),
     op("RESET"), *att, montre("Propriétés"), *att, usine, v("réinitialiser : l'ordre d'origine", lambda: (vus("R")[:3] == [P + "selected", P + "align", P + "presets"], vus("R"))),
     op("SWAP"), *att, montre("Propriétés"), *att, v("colonnes échangées", lambda: (vus("L")[0] == P + "selected" and vus("R") == [P + "project"], (vus("L"), vus("R")))), shot("echange"), op("SWAP"), *att, usine,
     vol(P + "layers", "HIDE"), *att, v("volet caché", lambda: (P + "layers" not in vus("R") and D._now["hidden"] == [P + "layers"], vus("R"))), vol(P + "layers", "TOGGLE"), *att, v("volet ramené", lambda: (D._done[0] == "", D._now["hidden"])),
     vol(P + "rig", "HIDE"), *att, montre("Shapper"), *long, v("Shapper caché, puis demandé par le menu Fenêtre : il revient", lambda: (vus("R") == [P + "rig"], vus("R"))),
     vol(P + "project", "R"), *att, vol(P + "controls", "R"), *long, v("colonne de gauche vidée : elle se ferme", lambda: (col_("L") is None, D._now["L"])), shot("vide"),
     montre("Projet"), *att, glisse("R", P + "project", lambda: (A("VIEW_3D").x + 30, A("VIEW_3D").y + 300), photo="bord"), *long, *long, v("déposé au bord de la compo : la colonne revient", lambda: (col_("L") is not None and vus("L") == [P + "project"], vus("L"))), shot("revenue"),
     op("RESET"), *long, op("BAR", "TOP"), *att, v("barre d'outils en haut", lambda: (not A("VIEW_3D").spaces.active.show_region_toolbar,)), shot("barre_haut"), op("BAR", "RIGHT"), *att, v("barre d'outils à droite", lambda: (G("VIEW_3D", "TOOLS").alignment == "RIGHT" and A("VIEW_3D").spaces.active.show_region_toolbar, G("VIEW_3D", "TOOLS").alignment)), shot("barre_droite"),
     garder, op("RESET"), *att, v("barre d'outils revenue à gauche", lambda: (G("VIEW_3D", "TOOLS").alignment == "LEFT",)), op("LOAD", "Dessin"), *att, v("disposition gardée, reprise, écrite pour tous les projets", lambda: (D._now["bar"] == "RIGHT" and "Dessin" in fichier()["saved"] and fichier()["now"]["bar"] == "RIGHT", fichier()["now"]["bar"])),
     op("DROP", "Dessin"), op("RESET"), *att, *([op("KEASE", "L"), *long, v("Kease à gauche de la timeline", lambda: (F.docked("KEASE") and F.docked("KEASE").x < F.docked("TIME").x,)), shot("kease"), op("RESET"), *long, v("Kease revenu à droite", lambda: (F.docked("KEASE") and F.docked("KEASE").x > F.docked("TIME").x,))] if kease.there() else []), usine, shot("fin")]
deroule(Q)
