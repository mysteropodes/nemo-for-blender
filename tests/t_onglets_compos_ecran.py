"""Avec fenêtre : beaucoup de compos ouvertes. La lecture reste visible et répond au clic ; clic droit sur un onglet : fermer, fermer les autres, ceux de droite, tous. Aucune compo n'est effacée."""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from ecran import *
from bl_ext.user_default.nemo_kit import comp, onglets_compo as oc, parcours_lieux as lieux, projet_vignettes

projet_vignettes.later = lambda: None                   # sans carte graphique, chaque vignette de compo prend un demi-gigaoctet
lieux.home = W                                          # hors d'une leçon, la fenêtre se dit ici
D, Q = bpy.data, []
pas = lambda *F: Q.extend(F)
N = 24
nom = "Plan numéro {:02d}".format
U = lambda: bpy.context.preferences.system.ui_scale
noms = lambda: [c.name for c in oc.ouverts(S())]
tete = lambda: G("DOPESHEET_EDITOR", "HEADER")


def cree():
    S().name = nom(1)
    for i in range(2, N + 1):
        s = D.scenes.new(nom(i))
        comp.setup(s, 640, 360, 25, 4, (0, 0, 0), "2D", 1)
        s.ak_timeline = True


def vus():
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR")):
        L, reste = oc.montres(bpy.context, bpy.context.area)
    return [q[0].name for q in L], reste


def milieu(p):
    """Le milieu d'un repère des leçons, dans la fenêtre"""
    x0, y0, x1, y1 = (p[0] if isinstance(p, list) else p).rect
    return (x0 + x1) / 2, (y0 + y1) / 2


def lecture(quoi):
    """Le bouton de lecture est à l'écran, là où les leçons le montrent"""
    def g():
        x, y = milieu(lieux.play())
        r = tete()
        return [lambda: ok(quoi + " : la lecture tient dans la barre", r.x < x < r.x + r.width, (round(x), r.x + r.width)), lambda: ev(x + 2, y), lambda: ev(x, y), rien, lambda: dit(quoi)]
    return geste(g)


def dit(quoi):
    c = dessous("DOPESHEET_EDITOR", "HEADER")
    ok(quoi + " : c'est bien le bouton de lecture sous la souris", "play" in c or "lecture" in c or "apercu" in c, c)


def sur(n):
    """La souris sur l'onglet n"""
    def g():
        x, y = milieu(lieux.tab(n))
        return [lambda: ev(x + 2, y), lambda: ev(x, y), rien, lambda: ok("l'onglet " + n + " est là où les leçons le montrent", f'name="{n}"' in dessous("DOPESHEET_EDITOR", "HEADER"), dessous("DOPESHEET_EDITOR", "HEADER"))]
    return geste(g)


def droit(n, lettre):
    """Clic droit sur l'onglet n, puis la ligne du menu dont cette lettre est soulignée"""
    def g():
        x, y = milieu(lieux.tab(n))
        return [lambda: ev(x + 2, y), lambda: ev(x, y), rien, lambda: clic(x, y, "RIGHTMOUSE"), rien, rien, shot("menu_" + lettre), lambda: ev(x + 3, y, lettre, "PRESS"), lambda: ev(x + 3, y, lettre, "RELEASE"), rien, lambda: ev(x, y - 200), rien, rien]
    return geste(g)


def liste():
    """Le menu des onglets qui n'ont pas la place, et de ceux qui sont fermés"""
    with bpy.context.temp_override(window=W(), area=A("DOPESHEET_EDITOR"), region=tete()):
        bpy.ops.wm.call_menu(name="AK_MT_onglets")


def annule():
    touche("Z", oskey=True)


def ouvre(n):
    return lambda: bpy.ops.nemo_kit.open_comp(name=n)


pas(esc, esc, lecture("une seule compo"), cree, rien, rien, rien, shot("beaucoup"), lambda: ok("les onglets en trop sont dans le menu", vus()[1] > 0 and len(vus()[0]) + vus()[1] == N, vus()), lecture("24 compos"), sur(nom(2)))
pas(ouvre(nom(20)), rien, rien, rien, lambda: ok("la compo ouverte a toujours son onglet à l'écran", nom(20) in vus()[0], vus()), sur(nom(20)), lecture("la vingtième ouverte"), shot("vingtieme"))
tous = [nom(i) for i in range(1, N + 1)]
pas(lambda: bpy.ops.ed.undo_push(message="Départ"), rien, droit(nom(20), "O"), lambda: ok("clic droit, fermer à droite : ceux d'après s'en vont", noms() == tous[:20], noms()), annule, rien, rien, rien, rien, lambda: ok("Cmd+Z les remet", noms() == tous, noms()))
pas(ouvre(nom(20)), rien, rien, rien, droit(nom(20), "F"), lambda: ok("fermer l'onglet affiché : son voisin s'ouvre", S().name == nom(21) and nom(20) not in noms(), (S().name, noms())), sur(nom(21)))
pas(liste, rien, rien, shot("liste"), esc, rien, ouvre(nom(20)), rien, *[rien] * 10, lambda: ok("rouvrir une compo remet son onglet", nom(20) in noms() and oc.FERME not in D.scenes[nom(20)], noms()))
pas(ouvre(nom(1)), *[rien] * 4, lambda: ok("et il reste quand on en ouvre une autre", noms() == tous, noms()), droit(nom(3), "L"), lambda: ok("fermer les autres : il ne reste que celui-là, et on le voit", noms() == [nom(3)] and S().name == nom(3), (S().name, noms())), shot("seul"), lecture("un seul onglet"))
pas(lambda: ok("le seul onglet ne se ferme pas", not any(oc.vises(q[0], S(), S()) for q in oc.QUOI)), *[ouvre_puis for i in (5, 6, 7) for ouvre_puis in (ouvre(nom(i)), *[rien] * 10)], lambda: ok("trois compos rouvertes", noms() == [nom(i) for i in (3, 5, 6, 7)], noms()))
pas(droit(nom(5), "T"), lambda: ok("tout fermer : reste la compo affichée", noms() == [nom(7)] and S().name == nom(7), (S().name, noms())), lambda: ok("aucune compo n'est effacée", all(n in D.scenes for n in tous)))
pas(lambda: ok("quand la place manque, l'onglet affiché est toujours dedans", all(a <= i < b and (sum(L[a:b]) <= p or b - a == 1) for L in ([80] * 30, [30, 300, 60, 200] * 5, [500] * 3) for p in (100, 330, 900) for i in range(len(L)) for d in (0, i, 99) for a, b in [oc.fenetre(L, i, p, d)])))
deroule(Q)
