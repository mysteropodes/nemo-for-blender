"""La console au clavier et à la souris : la recherche de commandes l'ouvre dans une compo, et garde la liste de Blender ailleurs. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import console, fichiers, finder, fx_pile
fichiers.keep(console.FICHIER, {}); E = lambda: console._ouverte.get("e"); B = lambda: bpy.context.view_layer.objects.active; NC = {" ": "SPACE"}
def tape(t): return [x for c in t for x in (lambda c=c: lettre(c), rien)]
def lettre(c):
    r, k = G("VIEW_3D", "WINDOW"), NC.get(c, c.upper()); x, y = r.x + r.width // 2, r.y + 30; ev(x, y, k, "PRESS", unicode=c); ev(x, y, k, "RELEASE")
def entree(**m): r = G("VIEW_3D", "WINDOW"); x, y = r.x + r.width // 2, r.y + 30; ev(x, y, "RET", "PRESS", **m); ev(x, y, "RET", "RELEASE", **m)      # sans bouger la souris : la ligne survolée serait choisie
def debut():
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); B().name = "Carre"
    S().frame_set(10)
ouvre = lambda ou="VIEW_3D": [lambda: touche("SPACE", ou, ctrl=True), rien, rien, rien]
fx = lambda: len(fx_pile.stack(O("Carre"))) if hasattr(fx_pile, "stack") else len([k for k in O("Carre").keys() if k.startswith("fx")])
ligne_ecran = lambda i: next((r.x + (a + c) / 2, r.y + (b + d) / 2) for q, a, b, c, d in console._ouverte["cases"] if q == i for r in [G("VIEW_3D", "WINDOW")])
def bloque():
    """La console ne peut pas s'ouvrir, comme sans compo à l'écran"""
    console._ouverte["region"] = 0; R["repli"], R["attend"] = False, finder.AK_OT_find.wait; finder.AK_OT_find.wait = staticmethod(lambda fn: R.update(repli=True))
def libere(): console._ouverte.clear(); finder.AK_OT_find.wait = staticmethod(R["attend"])
Q = [esc, rien, debut, rien, rien, *ouvre(), lambda: ok("Ctrl+Espace ouvre la console", E() is not None), lambda: ok("rien tapé : elle propose", len(E().R) >= 5, len(E().R)), lambda: ok("des touches sont affichées", sum(bool(E().touches.get(e[0])) for e in E().L) > 20, sum(bool(E().touches.get(e[0])) for e in E().L)), shot("console_vide"),
     *tape("gauss"), lambda: ok("ce qu'on tape s'écrit, sans l'espace du début", E().tape == "gauss", E().tape), lambda: ok("un effet en tête", E().L[E().R[0]][2] == "EFFET", E().L[E().R[0]][:3]), shot("console_gauss"), lambda: R.update(n=fx()), lambda: touche("RET"), *[rien] * 5,
     lambda: ok("Entrée : fermée, l'effet est posé", E() is None and fx() > R["n"], (R["n"], fx())),
     *ouvre("DOPESHEET_EDITOR"), lambda: ok("elle s'ouvre aussi depuis la timeline, l'habitude en tête", E() is not None and E().L[E().R[0]][2] == "EFFET", E() and E().L[E().R[0]][:3]), lambda: touche("TAB"), rien, lambda: ok("Tab : les effets seuls", {E().L[i][2] for i in E().R} == {"EFFET"}), shot("console_effets"),
     lambda: touche("TAB", shift=True), rien, *tape("carre"), lambda: ok("les calques de la compo s'y trouvent", any(E().L[i][2] == "CALQUE" for i in E().R)), lambda: touche("ESC"), rien, lambda: ok("Échap efface", E() is not None and E().tape == ""), lambda: touche("ESC"), rien, rien, lambda: ok("puis ferme", E() is None),
     *ouvre(), *tape("null"), rien, lambda: R.update(n=len(S().objects)), lambda: ev(*ligne_ecran(0)), rien, lambda: ev(*ligne_ecran(0), "LEFTMOUSE", "PRESS"), lambda: ev(*ligne_ecran(0), "LEFTMOUSE", "RELEASE") if E() else None, *[rien] * 5, lambda: ok("un clic lance la ligne", len(S().objects) == R["n"] + 1 and E() is None, (R["n"], len(S().objects))),
     *ouvre(), lambda: setattr(E(), "genre", 2), *tape("null"), rien, lambda: R.update(n=len(S().objects)), lambda: entree(shift=True), *[rien] * 5, lambda: ok("Maj+Entrée lance, et la console reste ouverte", len(S().objects) == R["n"] + 1 and E() is not None and E().tape == "", (R["n"], len(S().objects))), *tape("null"), rien, entree, *[rien] * 5, lambda: ok("puis Entrée lance et ferme", len(S().objects) == R["n"] + 2 and E() is None, (R["n"], len(S().objects))),
     lambda: touche("Z", oskey=True), *[rien] * 4, lambda: ok("Cmd+Z n'enlève que le dernier", len(S().objects) == R["n"] + 1, len(S().objects)), lambda: touche("SPACE", shift=True), rien, rien, rien, lambda: ok("Maj+Espace n'est pas pris par le kit", E() is None),
     lambda: ok("les commandes de la recherche y sont toutes", {console.cle(c[2], c[3]) for c in finder.CMDS} <= {e[0] for e in console.entrees(S())}),
     bloque, lambda: touche("SPACE", ctrl=True), rien, rien, libere, lambda: ok("sans compo à l'écran, la liste de Blender prend le relais", R["repli"] and E() is None)]
deroule(Q)
