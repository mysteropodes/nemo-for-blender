"""Tirer le bord d'une colonne de l'espace Motion : partout où Blender montre la double flèche, des deux côtés du bord, la colonne s'élargit. Le reste de la bande d'onglets sert toujours à déplacer le groupe"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import dispositions, docking, etapes, zones
Q = []; pas = lambda *F: Q.extend(F); Z = lambda k: zones.zones(W().screen)[k]; U = lambda: bpy.context.preferences.system.ui_scale
calme = quand(lambda: not etapes.occupe() and len(W().screen.areas) == 4, 6); larges = lambda: {k: a.width for k, a in zones.zones(W().screen).items()}
def usine(): docking.commit(dispositions.usine(), save=False)
def tete(k): r = next(r for r in Z(k).regions if r.type == "HEADER"); return r.y + r.height / 2
def bord(g, o): a = Z(g); return (a.x + a.width - 1 - o if g == "L" else a.x + o)
def essaie(nom, g, o, y, signe):
    """Appuie à o points du bord, dans la colonne si o est positif, et tire de 60 points"""
    def f():
        x, h = bord(g, o * U()), y(); R["l"] = larges()
        def fin():
            n, d = larges(), 60 * signe * (1 if g == "L" else -1); ok(nom, set(n) == set(R["l"]) and abs(n[g] - R["l"][g] - d) < 8, (R["l"], n))
        return tire(x, h, 60 * signe) + [rien, rien, rien, fin]
    return geste(f)
pas(esc, esc, usine, calme)
for g in "LR":
    for o in (-3, 1, 3):
        for q, part in (("en bas", .25), ("au milieu", .6)):
            pas(essaie(f"{'gauche' if g == 'L' else 'droite'}, {o} points, {q} : la colonne suit", g, o, lambda g=g, part=part: Z(g).y + Z(g).height * part, 1), calme, usine, calme)
pas(essaie("gauche, à la hauteur de l'en-tête de la compo", "L", 2, lambda: tete("VIEW"), 1), calme, usine, calme)
def echap():
    a = Z("R"); x, y = a.x + 2, a.y + a.height * .4; R["l"] = larges()
    return tire(x, y, -60, fin=False) + [lambda: R.update(p=larges()), lambda: ev(x - 60, y, "ESC", "PRESS"), lambda: ev(x - 60, y, "ESC", "RELEASE"), lambda: ev(x - 60, y, "LEFTMOUSE", "RELEASE"), rien, rien, rien, lambda: ok("Échap : la colonne revient", R["p"] != R["l"] == larges(), (R["l"], R["p"], larges()))]
pas(geste(echap), calme, usine, calme)
def modal(): R["m"] = [m.bl_idname for m in W().modal_operators]
def bande():
    a = Z("L"); x, y = a.x + a.width - 12 * U(), a.y + a.height * .3
    return [lambda: ev(x - 40, y), lambda: ev(x, y), lambda: ev(x, y), lambda: ev(x, y, "LEFTMOUSE", "PRESS"), modal, lambda: ev(x, y, "LEFTMOUSE", "RELEASE"), rien, lambda: ok("au milieu de la bande d'onglets, on tient toujours le groupe", R["m"] == ["NEMO_KIT_OT_pane_grip"], R["m"])]
def haut_timeline():
    a = Z("TIME"); x, y = a.x + 700, a.y + a.height; R["h"] = a.height
    return tire(x, y, 0, 50) + [rien, rien, rien, lambda: ok("le haut de la timeline se tire toujours", abs(Z("TIME").height - R["h"] - 50) < 8, (R["h"], Z("TIME").height))]
pas(geste(bande), calme, geste(haut_timeline), calme, shot("bords"))
deroule(Q)
