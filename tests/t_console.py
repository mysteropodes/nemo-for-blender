"""La console au clavier et à la souris, la cadence pendant la lecture, et les touches de Resolve. Vraie fenêtre."""
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import console, fichiers, fx_pile, ips, shortcuts, tl_data, tools
fichiers.keep(console.FICHIER, {}); E = lambda: console._ouverte.get("e"); P = lambda: shortcuts.prefs(); B = lambda: bpy.context.view_layer.objects.active; NC = {" ": "SPACE"}
def tape(t): return [x for c in t for x in (lambda c=c: lettre(c), rien)]
def lettre(c):
    r, k = G("VIEW_3D", "WINDOW"), NC.get(c, c.upper()); x, y = r.x + r.width // 2, r.y + 30; ev(x, y, k, "PRESS", unicode=c); ev(x, y, k, "RELEASE")
def debut():
    P().clavier = "AFTER"
    with vue(): bpy.ops.nemo_kit.add_layer(kind="RECT"); B().name = "Carre"
    S().frame_set(10)
ouvre = lambda ou="VIEW_3D": [lambda: touche("SPACE", ou, shift=True), rien, rien, rien]
fx = lambda: len(fx_pile.stack(O("Carre"))) if hasattr(fx_pile, "stack") else len([k for k in O("Carre").keys() if k.startswith("fx")])
def lecture(): return W().screen.is_animation_playing
ligne_ecran = lambda i: next((r.x + (a + c) / 2, r.y + (b + d) / 2) for q, a, b, c, d in console._ouverte["cases"] if q == i for r in [G("VIEW_3D", "WINDOW")])
def resolve(k, nom, f, ou="DOPESHEET_EDITOR", **m): return [lambda: touche(k, ou, **m), rien, rien, rien, lambda: ok("Resolve, " + nom, f(), (S().frame_current, tl_data.work_span(S()) if hasattr(tl_data, "work_span") else ""))]
Q = [esc, rien, debut, rien, rien, *ouvre(), lambda: ok("Maj+Espace ouvre la console", E() is not None), lambda: ok("rien tapé : elle propose", len(E().R) >= 5, len(E().R)), lambda: ok("des touches sont affichées", sum(bool(E().touches.get(e[0])) for e in E().L) > 20, sum(bool(E().touches.get(e[0])) for e in E().L)), shot("console_vide"),
     *tape("gauss"), lambda: ok("ce qu'on tape s'écrit, sans l'espace du début", E().tape == "gauss", E().tape), lambda: ok("un effet en tête", E().L[E().R[0]][2] == "EFFET", E().L[E().R[0]][:3]), shot("console_gauss"), lambda: R.update(n=fx()), lambda: touche("RET"), *[rien] * 5,
     lambda: ok("Entrée : fermée, l'effet est posé", E() is None and fx() > R["n"], (R["n"], fx())),
     *ouvre("DOPESHEET_EDITOR"), lambda: ok("elle s'ouvre aussi depuis la timeline, l'habitude en tête", E() is not None and E().L[E().R[0]][2] == "EFFET", E() and E().L[E().R[0]][:3]), lambda: touche("TAB"), rien, lambda: ok("Tab : les effets seuls", {E().L[i][2] for i in E().R} == {"EFFET"}), shot("console_effets"),
     lambda: touche("TAB", shift=True), rien, *tape("carre"), lambda: ok("les calques de la compo s'y trouvent", any(E().L[i][2] == "CALQUE" for i in E().R)), lambda: touche("ESC"), rien, lambda: ok("Échap efface", E() is not None and E().tape == ""), lambda: touche("ESC"), rien, rien, lambda: ok("puis ferme", E() is None),
     *ouvre(), *tape("null"), rien, lambda: R.update(n=len(S().objects)), lambda: ev(*ligne_ecran(0)), rien, lambda: ev(*ligne_ecran(0), "LEFTMOUSE", "PRESS"), lambda: ev(*ligne_ecran(0), "LEFTMOUSE", "RELEASE") if E() else None, *[rien] * 5, lambda: ok("un clic lance la ligne", len(S().objects) == R["n"] + 1 and E() is None, (R["n"], len(S().objects))),
     lambda: S().frame_set(0), lambda: touche("SPACE"), *[rien] * 14, shot("cadence"), lambda: ok("la cadence se mesure pendant la lecture", lecture() and ips._compteur is not None and (ips._compteur.ips() or 0) > 3, (lecture(), ips._compteur and ips._compteur.ips())), lambda: touche("SPACE"), rien, rien, rien, lambda: ok("à l'arrêt, elle s'efface", not lecture()),
     lambda: setattr(P(), "clavier", "RESOLVE"), rien, rien, lambda: ok("le choix se relit", P().clavier == "RESOLVE" and P().after_keys), lambda: (T.pick(bpy.context, [O("Carre")]), S().frame_set(20)),
     *resolve("RIGHT_ARROW", "flèche : une image", lambda: S().frame_current == 21, "VIEW_3D"), *resolve("RIGHT_ARROW", "Maj+flèche : une seconde", lambda: S().frame_current == 46, "VIEW_3D", shift=True), lambda: S().frame_set(12),
     *resolve("I", "I : entrée", lambda: T.work_span(S())[0] == 12), lambda: S().frame_set(30), *resolve("O", "O : sortie", lambda: T.work_span(S()) == (12, 30), "VIEW_3D"), *resolve("X", "Alt+X : tout", lambda: T.work_span(S())[0] == S().frame_start, alt=True),
     *resolve("M", "M : marqueur", lambda: any(m.frame == 30 for m in S().timeline_markers)), *resolve("D", "D : calque éteint", lambda: not O("Carre").ak_visible), *resolve("D", "D : rallumé", lambda: O("Carre").ak_visible, "VIEW_3D"),
     lambda: (T.pick(bpy.context, [O("Carre")]), R.update(n=len(S().objects))), *resolve("B", "B : coupé à la tête", lambda: len(S().objects) == R["n"] + 1, "VIEW_3D"), lambda: S().frame_set(5), *resolve("DOWN_ARROW", "bas : coupe d'après", lambda: S().frame_current == 30),
     lambda: S().frame_set(3), *resolve("L", "L : lecture", lecture, "VIEW_3D"), *resolve("K", "K : arrêt", lambda: not lecture(), "VIEW_3D"), *resolve("J", "J : à l'envers", lecture), *resolve("K", "K : arrêt encore", lambda: not lecture()),
     lambda: setattr(P(), "clavier", "BLENDER"), rien, lambda: ok("Blender : plus de touches After", not P().after_keys and P().clavier == "BLENDER"), *ouvre(), lambda: ok("la console répond toujours", E() is not None), esc, rien, lambda: setattr(P(), "clavier", "AFTER"), rien]
deroule(Q)
