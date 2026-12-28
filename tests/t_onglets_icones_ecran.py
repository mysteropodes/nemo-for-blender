"""Avec fenêtre : les onglets des volets en icônes. En texte par défaut ; en icônes, un clic ouvre l'onglet visé, un glissé le déplace, et l'option s'enlève comme elle est venue."""
import os
import sys
sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import dock_onglets, docking, etapes, onglets_icones as OI, parcours_lieux as lieux, zones

lieux.home = W                                          # hors d'une leçon, la fenêtre se dit ici
Q, SYS = [], bpy.context.preferences.system
pas = lambda *F: Q.extend(F)
libre = lambda: not etapes.occupe()
bascule = lambda: bpy.ops.nemo_kit.tabs_icons()


def region(g="R"):
    a = zones.zones(W().screen)[g]
    return a, next(r for r in a.regions if r.type == "UI")


def onglets(g="R"):
    a, r = region(g)
    with bpy.context.temp_override(window=W(), area=a, region=r):
        return dock_onglets.onglets(g, r, bpy.context)


def place(i):
    r, (_n, bas, haut) = region()[1], onglets()[i]
    return r.x + r.width - 12, r.y + (bas + haut) / 2


def clique(i):
    def vu():
        n = onglets()[i][0]
        ok(f"un clic sur l'onglet {i + 1} ouvre celui-là", region()[1].active_panel_category == n, (region()[1].active_panel_category, n))
    return [lambda: ev(*place(i)), lambda: clic(*place(i)), rien, rien, rien, vu]


def glisse(i, j):
    """L'onglet i sur le bord haut de l'onglet j"""
    def f():
        (x, y), (_x, y1) = place(i), place(j)
        R["n"] = onglets()[i][0]
        return tire(x, y, 0, y1 + 8 - y)
    return geste(f)


def cadre():
    """Le volet que montre une leçon s'arrête avant la bande"""
    (_w, q), r = lieux.pane(region()[1].active_panel_category)[0], region()[1]
    droite = r.x + r.width - OI.bande() * bpy.context.preferences.system.ui_scale
    return q[2] <= droite, (q, droite)


def icones():
    noms = {t[0]: {docking._class[k].bl_icon for k in t[1] if k in docking._class} for L in docking._now["G"].values() for t in L}
    ok("une seule icône par onglet", all(len(q) == 1 for q in noms.values()), noms)
    tous = [next(iter(q)) for q in noms.values()]
    ok("aucun onglet sans icône, et toutes différentes", len(set(tous)) == len(tous) and not {"NONE", "MENU_PANEL"} & set(tous), noms)
    ok("chaque volet du kit a son icône à lui", set(docking._class) <= {*OI.TETES, *OI.SEULS}, set(docking._class) - {*OI.TETES, *OI.SEULS})


pas(esc, esc, quand(libre, 6), lambda: ok("en texte par défaut", not SYS.show_panel_tabs_compact and not OI.actif()), icones, lambda: R.update(texte=onglets()), shot("icones_avant"))
pas(bascule, rien, rien, rien, lambda: ok("en icônes, tous les onglets tiennent et ont la même hauteur", SYS.show_panel_tabs_compact and len({round(h - b) for _n, b, h in onglets()}) == 1 and onglets()[-1][1] > 0, onglets()),
    lambda: ok("mêmes onglets, même ordre", [q[0] for q in onglets()] == [q[0] for q in R["texte"]]), shot("icones_apres"))
for i in (0, 3, len(OI.TETES) - 8, 7):
    pas(*clique(i))
pas(lambda: ok("une leçon encadre le volet sans la bande", *cadre()), shot("icones_proprietes"))
pas(glisse(4, 0), quand(libre, 6), rien, rien, lambda: ok("un onglet glissé tout en haut y reste", onglets()[0][0] == R["n"], (R["n"], onglets())), icones, shot("icones_glisse"))
pas(lambda: bpy.ops.nemo_kit.arrange_pane(pane="AK_PT_masques", do="OWN"), quand(libre, 6), rien, rien, lambda: ok("un volet mis seul a son icône", docking._class["AK_PT_masques"].bl_icon == "MOD_MASK"), icones, shot("icones_seul"))
pas(bascule, rien, rien, rien, lambda: ok("l'option s'enlève", not SYS.show_panel_tabs_compact and len({round(h - b) for _n, b, h in onglets()}) > 3), *clique(2), shot("icones_fin"))
deroule(Q)
