"""Rudoyer les dispositions : bordures entre groupes empilés tirées en direct, puis changements de disposition mêlés d'annulations, de projets neufs, d'onglets de travail et d'écrans agrandis ; les menus, vus"""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from disposer import *
fin = [calme(), *att]
def va(n): return [fais("layout", do="LOAD", name=n), *fin]
def debut():
    with vue(): bpy.ops.nemo_kit.comp_new("EXEC_DEFAULT") if not S().get("ak_compo") else None; bpy.ops.nemo_kit.add_layer(kind="RECT"); bpy.ops.ed.undo_push(message="un"); bpy.ops.nemo_kit.add_layer(kind="ELLIPSE"); bpy.ops.ed.undo_push(message="deux")
def haut(k): a = Zo(k); return a.height if a else None
def menu(n):
    def f():
        ev(700, 700)
        with vue(): bpy.ops.wm.call_menu(name=n)
    return f
def tire_bord():
    a, b = Zo("R"), Zo("G1"); R["h"] = (a.height, b.height); return tire(a.x + a.width // 2, a.y - 3, 0, 80, False)
def lache_bord(): a = Zo("R"); return [lambda: ev(a.x + a.width // 2, a.y - 3, "LEFTMOUSE", "RELEASE")]
def cz(m={}): return lambda: touche("Z", "VIEW_3D", oskey=True, **m)
def espace(n): return lambda: setattr(W(), "workspace", bpy.data.workspaces[n])
def tout(): return sorted([k for _g, t in DI.tabs(D._now) for k in t[1]] + D._now["hidden"]) == sorted(D._class)
def sain(n): return v(n, lambda: (pareil() and tout() and larges() and not skin._error, (forme(), skin._error)))
SUITE = []
for i, n in enumerate(("@texte", "@petit", "@standard", "@dessin", "@animation", "@texte")):
    SUITE += [fais("layout", do="LOAD", name=n), cz(), rien, cz({"shift": True}), rien, cz(), *fin, cz({"shift": True}), rien]
    if i % 2: SUITE += [fais("arrange_pane", pane=P + "align", do="FLOAT"), *fin, cz(), rien, cz({"shift": True}), *fin]
MOI, AUTRE = "Motion", lambda: next(w.name for w in bpy.data.workspaces if w.name != W().workspace.name)
Q = [calme(), esc, debut, *att, lambda: [D.supprime(n) for n in list(D._saved)], *fin, *va("@texte"),
     geste(tire_bord), rien, v("entre deux groupes empilés, tirer redimensionne en direct", lambda: (haut("R") < R["h"][0] - 50 and haut("G1") > R["h"][1] + 50, (R["h"], haut("R"), haut("G1")))), geste(lache_bord), *fin, *att, *att, v("et la disposition le retient", lambda: (D.changee("@texte") and pareil(), haut("R"))), fais("layout", do="RESET"), *fin, v("revenir rend les hauteurs", lambda: (abs(haut("R") - R["h"][0]) < 5, haut("R"))),
     *va("@standard"), menu("AK_MT_window"), *att, shot("menu_fenetre"), esc, *att, menu("AK_MT_layout"), *att, shot("menu_disposition"), esc, *att, lambda: clic(points(P + "align")[0], points(P + "align")[1]), *att, shot("menu_volet"), esc, *att,
     *SUITE, *fin, sain("six dispositions mêlées d'annulations et de fenêtres détachées"), v("les deux calques sont toujours là", lambda: (len(S().objects) >= 2, [o.name for o in S().objects])),
     lambda: R.update(ws=W().workspace.name, au=AUTRE()), lambda: setattr(W(), "workspace", bpy.data.workspaces[R["au"]]), *att, lambda: D.choisit("@petit"), *att, v("changer depuis un autre onglet de travail ne touche pas ses zones", lambda: (W().workspace.name == R["au"] and "L" not in Z.zones(W().screen), (W().workspace.name, [a.type for a in W().screen.areas]))),
     lambda: setattr(W(), "workspace", bpy.data.workspaces[R["ws"]]), *att, *att, *att, *fin, sain("de retour, la fenêtre prend la disposition choisie entre-temps"), v("c'est bien Petit écran", lambda: (D._nom[0] == "@petit" and Zo("KEASE") is None, forme())),
     *va("@animation"), fais("arrange_pane", pane=P + "align", do="FLOAT"), *fin, lambda: bpy.ops.wm.read_homefile(load_ui=True), *att, *att, *att, *fin, *att, sain("projet neuf : la disposition est toujours là"), v("sa fenêtre détachée aussi", lambda: (list(F.nos()) == [f["id"] for f in D._now["fen"]] != [], (list(F.nos()), D._now["fen"]))), shot("neuf"),
     lambda: [D.supprime(n) for n in list(D._saved)], *fin, sain("à la fin")]
deroule(Q, .07)
