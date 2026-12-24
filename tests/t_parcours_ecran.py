"""Une leçon des parcours guidés, jouée du début à la fin avec de vrais gestes, au centre des cadres qu'elle montre : si le cadre est mal placé, le geste rate et l'étape n'avance pas.
PART=<nom de la leçon>. Pour chaque étape : elle n'avance pas seule, l'élément est encadré, la bulle est dans la fenêtre et ne le couvre pas. À la fin : le projet est comme avant."""
import os, sys
sys.path.insert(0, os.environ["AK_TESTS"])
from parcours_aide import *


def ligne(d):
    """Le milieu de la ligne à d points du haut de l'élément encadré"""
    x0, _y0, x1, y1 = r().rects[0]; return (x0 + x1) / 2 + 20, y1 - d * bpy.context.preferences.system.ui_scale


JEU = {
    "tour": [cl(), gl(40, 0, 0, .55, .46), gl(90, -60), cl(fx=.6), cl(), t("Z", **CLE)],
    "cles": [cl(), t("P"), cl(), cl(), gl(420), cl(), t("F9"), cl()],
    "touches": [t("P"), t("S"), t("R", shift=True), t("T"), t("U"), t("U")],
    "bornes": [gl(-300), gl(120), t("I", shift=True), t("O", alt=True), t("D", shift=True, **CLE)],
    "parents": [vers(0, 1), gl(150, -40), gl(60), [*cl(fx=.7), rien, rien, rien, lambda: touche("RET")]],
    "dossiers": [[*cl(0), rien, *cl(1, shift=True)], t("G", **CLE), cl(), gl(100, -40, fx=.25), [deux], cl()],
    "graphe": [cl(), t("F3", shift=True), t("F9"), cl(fx=.75), t("F3", shift=True)],
    "vue": [t("PERIOD"), t("COMMA"), [*t("H"), rien, *gl(120, 60)], choix(83), choix(151)],
    "affichage": [choix(130, dx=40), cl(), choix(63), [*cl(), rien, rien, *gl(200, -200, 1, .3, .7)], cl()],
    "selection": [cl(), coin(), cl(), gl(60, 60), gl(80)],
    "formes": [cl(), gl(200, -160, fx=.2, fy=.7), gl(200, -160, fx=.6, fy=.7, shift=True), [lambda: clic(1000, 600, "Q")], cl(fx=.05, fy=.186)],
    "plume": [cl(), [*ou(400, 500), rien, *ou(700, 200), rien, *ou(900, 520)], ou(400, 500), cl()],
    "texte": [cl(), [*ou(500, 360), rien, *tape("Salut")], cl(), [geste(lambda: tire(*ligne(95), 40, 0))]],     # la Taille est à 95 points du haut du volet ; son milieu dépend de ce qui tient dans la fenêtre
    "effet": [cl(fx=.25, fy=.46), gl(40, fx=.72, fy=.225), cl(fx=.18, fy=.41), t("E"), cl(fx=.166)],
    "effet_cles": [t("E"), cl(), gl(60), cl()],
    "dessin": [cl(), trait(P1), [*t("F5"), rien, *t("F5"), rien, *t("F5")], t("F7"), cl(fx=.3), trait([(x + 160, y) for x, y in P1])],
    "intervalles": [cl(), t("T"), t("K"), t("RET")],
    "couleur": [cl(), cl(fx=.065, fy=.583), ou(300, 500), t("RET")],
    "cycle": [gl(330, 0, 0, .03), [*cl(t="RIGHTMOUSE"), rien, rien, rien, shot("cycle_menu"), lambda: ev(900, 700, "A", "PRESS")], trait([(560, 300), (640, 260), (720, 300)]), t("RET")],
}


L = [travail, rien, rien, note, ouvre]
for i in range(len(C.steps)):
    L += [pret(i), *montre(i), lambda i=i: cadre(i), shot(f"{N}_{i + 1:02d}"), rien, rien, rien, lambda i=i: seule(i), *JEU[N][i], quand(lambda i=i: r() is None or r().i > i, 1, 40), lambda i=i: faite(i)]
L += [pret(len(C.steps)), lambda: ok(f"{N} terminée", r() and r().ended), lambda: ok(f"{N} cochée", N in P.finished()), shot(f"{N}_fin"),
      lambda: clic(*[(b[0] + b[2]) / 2 if n == 0 else (b[1] + b[3]) / 2 for b in [r().buttons["QUIT"]] for n in (0, 1)]), quand(lambda: r() is None, 1, 60), rien, rien, rien,
      lambda: ok(f"{N} fermée", r() is None and not P._handles and not P.lessons()),
      lambda: ok(f"{N} projet comme avant", not ecarts(avant, empreinte()), str(ecarts(avant, empreinte()))[:600]),
      lambda: ok(f"{N} plus rien ne tourne", not bpy.app.timers.is_registered(P._beat) and not [m for w in bpy.context.window_manager.windows for m in w.modal_operators], [m.bl_idname for w in bpy.context.window_manager.windows for m in w.modal_operators]), shot(f"{N}_apres")]
deroule(L)
