"""Avec fenêtre : les onglets à gauche des volets. À droite par défaut ; à gauche, un clic ouvre l'onglet visé, un glissé le déplace, un volet se lâche dans la bande, une fenêtre détachée et un projet d'avant suivent, et l'option s'enlève comme elle est venue."""
import os
import sys
sys.path.insert(0, os.environ["R"] + "/tests")
from disposer import *
from bl_ext.user_default.nemo_kit import onglets_cote as OC, onglets_icones as OI, parcours_lieux as lieux

lieux.home = W                                          # hors d'une leçon, la fenêtre se dit ici
Q = []
pas = lambda *F: Q.extend(F)
bascule = lambda: bpy.ops.nemo_kit.tabs_left()
icones = lambda: bpy.ops.nemo_kit.tabs_icons()
devant = lambda: reg("R").active_panel_category


def cotes():
    """Le côté des onglets de chaque groupe de volets, dans toutes les fenêtres"""
    return [r.alignment for w in bpy.context.window_manager.windows for a in w.screen.areas if panes.side_of(a) for r in a.regions if r.type == "UI"]


def tous(cote, n=2):
    return len(cotes()) >= n and set(cotes()) == {cote}, cotes()


def bande():
    return _dans(reg("R"), "R")


def milieu(i):
    r, (_n, bas, haut) = reg("R"), bande()[i]
    return r.x + (12 if r.alignment == "LEFT" else r.width - 12), r.y + (bas + haut) / 2


def _dans(r, g):
    with bpy.context.temp_override(window=W(), area=Zo(g), region=r):
        return DO.onglets(g, r, bpy.context)


def clique(i):
    return [lambda: ev(*milieu(i)), lambda: clic(*milieu(i)), rien, rien, rien, lambda: ok(f"un clic sur l'onglet {i + 1} ouvre celui-là", devant() == bande()[i][0], (devant(), bande()[i][0]))]


def degage():
    """Le contenu des volets est à côté des onglets, pas dessous, et remplit le reste"""
    r = reg("R")
    P, (b0, b1) = peek.panels(r), OC.bande(r)
    return bool(P) and larges() and all(q[1] >= b1 - 2 if b0 == 0 else q[3] <= b0 + 2 for q in P), (OC.bande(r), r.width, [(q[1], q[3]) for q in P])


def cadre():
    """Le volet que montre une leçon laisse la bande dehors"""
    (_w, q), r = lieux.pane(devant())[0], reg("R")
    b0, b1 = OC.bande(r)
    return q[0] >= r.x + b1 if b0 == 0 else q[2] <= r.x + b0, (q, r.x, b0, b1)


def monte():
    """L'onglet 5 sur le bord haut du premier"""
    (x, y), y1 = milieu(4), milieu(0)[1]
    R["n"] = bande()[4][0]
    return tire(x, y, 0, y1 + 8 - y)


def dans_la_bande():
    """Un volet de la colonne de gauche, pris par ses points, lâché dans la bande de droite"""
    R["v"] = next(D.name(q[0]) for q in peek.panels(reg("L")) if D.name(q[0]))
    (x, y), (X, Y) = points(R["v"]), milieu(2)
    return tire(x, y, X - x, Y - y)


def vieux():
    """Un projet enregistré avec les onglets de l'autre côté"""
    with bpy.context.temp_override(window=W(), area=Zo("R"), region=reg("R")):
        bpy.ops.screen.region_flip()
    R["avant"] = cotes()


pas(calme(), esc, fais("layout", do="RESET"), calme(), *att, v("à droite par défaut", lambda: tous("RIGHT")), v("le contenu est à côté des onglets", degage), shot("cote_avant"), lambda: R.update(noms=[q[0] for q in bande()]))
pas(bascule, *att, v("à gauche, dans chaque colonne", lambda: tous("LEFT")), v("le contenu est à côté des onglets, à gauche aussi", degage), v("mêmes onglets, même ordre", lambda: [q[0] for q in bande()] == R["noms"]), v("retenu pour les prochaines fois", lambda: OC.Choix("onglets.json", {"gauche": False}).all()["gauche"]), shot("cote_texte"))
for i in (0, 3, 1):
    pas(*clique(i))
pas(v("une leçon encadre le volet sans la bande", cadre))
pas(geste(monte), calme(), *att, v("un onglet glissé tout en haut y reste", lambda: (bande()[0][0] == R["n"], (R["n"], bande()))), v("toujours à gauche", lambda: tous("LEFT")))
pas(icones, *att, v("en icônes, à gauche", lambda: (OI.actif() and tous("LEFT")[0] and len({round(h - b) for _n, b, h in bande()}) == 1, bande())), v("le contenu est à côté des icônes", degage), shot("cote_icones"))
for i in (2, 5):
    pas(*clique(i))
pas(geste(dans_la_bande), calme(), *att, v("un volet lâché dans la bande y a son onglet", lambda: ([i for i, t in enumerate(D._now["G"]["R"]) if t[1] == [R["v"]]] in ([2], [3]), (R["v"], D._now["G"]["R"]))), shot("cote_volet"), icones, *att)
pas(vieux, v("un projet d'avant a ses onglets à droite", lambda: ("RIGHT" in R["avant"], R["avant"])), quand(lambda: tous("LEFT")[0]), v("il prend le côté choisi", lambda: tous("LEFT")))
pas(fais("pane", pane="R", do="FLOAT"), calme(), *att, *att, v("une fenêtre détachée suit", lambda: (len(bpy.context.window_manager.windows) == 2 and tous("LEFT")[0], (len(bpy.context.window_manager.windows), cotes()))), fais("pane", pane="R", do="DOCK"), calme(), *att, *att)
pas(bascule, *att, v("l'option s'enlève", lambda: tous("RIGHT")), v("le contenu reprend sa place", degage), *clique(1), shot("cote_fin"))
deroule(Q)
