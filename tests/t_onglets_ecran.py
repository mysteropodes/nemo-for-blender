"""Les onglets des volets de côté : ils se montrent dans l'ordre de la disposition, un clic ouvre celui qu'on vise, et on peut en glisser un tout en haut"""
import os, sys; sys.path.insert(0, os.environ["R"] + "/tests")
from ecran import *
from bl_ext.user_default.nemo_kit import dispositions, dock_onglets, docking, etapes, zones
Q = []; pas = lambda *F: Q.extend(F); DANS = lambda: [t[0] for t in docking._now["G"]["R"] if not all(getattr(docking._class.get(k), "eteint", bool)() for k in t[1])]      # Kitsu ne se montre qu'une fois allumé
def region(): a = zones.zones(W().screen)["R"]; return a, next(r for r in a.regions if r.type == "UI")
def montres():
    """Les onglets tels que Blender les montre, de haut en bas : il les nomme dans cet ordre quand on lui en demande un qui n'existe pas"""
    try: region()[1].active_panel_category = "?"
    except TypeError as e: return str(e).split("not found in ('")[1].rsplit("')", 1)[0].split("', '")
def place(i):
    """Le milieu du i-ème onglet de la bande, dans la fenêtre"""
    a, r = region()
    with bpy.context.temp_override(window=W(), area=a, region=r): _n, bas, haut = dock_onglets.onglets("R", r, bpy.context)[i]
    return r.x + r.width - 9, r.y + (bas + haut) / 2
pose = quand(lambda: not etapes.occupe() and len(montres() or ()) == len(DANS()), 6)
def trois():
    """Trois onglets, comme dans le ticket : « Outils », le seul volet sans titre, n'est pas en tête"""
    d = docking.a_jour(); d["G"]["R"] = [["Planche", ["AK_PT_planche", "AK_PT_bouches"]], ["Brosses", ["AK_PT_brosses_volet"]], ["Outils", ["AK_PT_tools"]]]
    d["hidden"] = [k for k in docking._class if k not in {q for _g, t in dispositions.tabs(d) for q in t[1]}]; d["devant"]["R"] = "Brosses"; docking.commit(d, save=False)
def clique(i): return [lambda: ev(*place(i)), lambda: clic(*place(i)), rien, rien, rien, lambda: ok(f"un clic sur l'onglet {i + 1} ouvre celui-là", region()[1].active_panel_category == montres()[i], (region()[1].active_panel_category, montres()))]
def glisse(i, j, haut):
    """Glisse l'onglet i sur le bord haut ou bas de l'onglet j"""
    def f():
        (x, y), (_x, y1) = place(i), place(j); R["n"] = montres()[i]; return tire(x, y, 0, y1 + (8 if haut else -8) - y)
    return geste(f)
pas(esc, esc, pose, lambda: ok("au départ, les onglets sont dans l'ordre de la disposition", montres() == DANS(), (montres(), DANS())), shot("onglets_depart"))
for i in (1, 4): pas(*clique(i))
pas(trois, pose, lambda: ok("trois onglets : ceux de la disposition, dans son ordre", montres() == DANS() == [t[0] for t in docking._now["G"]["R"]], (montres(), DANS())), shot("onglets_trois"))
for i in range(3): pas(*clique(i))
pas(glisse(2, 0, True), pose, lambda: ok("le dernier onglet glissé tout en haut y reste", montres()[0] == R["n"] and montres() == DANS(), (R["n"], montres(), DANS())))
pas(glisse(1, 0, True), pose, lambda: ok("le deuxième aussi", montres()[0] == R["n"] and montres() == DANS(), (R["n"], montres(), DANS())), shot("onglets_ranges"))
for i in range(3): pas(*clique(i))
deroule(Q)
