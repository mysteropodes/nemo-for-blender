"""Au repos, l'aperçu se calcule tout seul, sans qu'on lance la lecture : la relecture se fait pendant l'attente, une seule fois, et rien ne se recompte quand rien n'a changé"""
import os, sys, time; sys.path.insert(0, os.path.dirname(__file__))
from apercu_projets import *
from apercu_aide import *
from bl_ext.user_default.nemo_kit import temps_lecture
FICHE, CALCULE, FAIT = AC.apercu_fiche.fiche, AC.calcule, AG.fait
def monte(): AG.reglages().apercu = True; AG.REPOS = 1e9; simple(50); S().frame_set(0); recadre(); C.update(fiches=0, cartes=0)
def compte():
    def f(*a): C["fiches"] += 1; time.sleep(C.get("lent", 0)); return FICHE(*a)
    def g(*a, **q): C["cartes"] += 1; return CALCULE(*a, **q)
    def h(*a): C.setdefault("t", time.perf_counter() - C["t0"]); return FAIT(*a)
    AC.apercu_fiche.fiche, AC.calcule, AG.fait = f, g, h
def objet(): return next(o for o in S().objects if o.type not in {"CAMERA", "LIGHT"} and not o.get("ak_ctl") and AC.visibles(S(), 0, 0, W().view_layer)[o][0])
def inchange():
    AC.ombre(); k = dict(carte()); C.update(cartes=0); AC.ombre(); ok("relue sans changement : la carte n'est pas refaite", carte() == k and not C["cartes"], C["cartes"])
    C["avant"] = k
def oeil():
    """Ce que Blender ne signale pas toujours : la carte le voit quand même"""
    k, o = C["avant"], objet()
    for q, met, ote in (("caché dans Blender", lambda: o.hide_set(True), lambda: o.hide_set(False)), ("œil du kit", lambda: setattr(o, "ak_visible", False), lambda: setattr(o, "ak_visible", True)), ("raccourci", lambda: (setattr(o, "ak_duree", True), setattr(o, "ak_entree", 10), setattr(o, "ak_sortie", 20)), lambda: setattr(o, "ak_duree", False))):
        with AC.muet(): met(); AC.ombre(); a = dict(carte())
        ok(f"{q} : les clés changent", a != k and a[0] != k[0], o.name)
        with AC.muet(): ote(); AC.ombre(); b = dict(carte())
        ok(f"{q}, rendu : les clés reviennent", b == k, sum(b[f] != k[f] for f in k))
def part():
    """Une compo lourde à relire, et une main qui vient de bouger"""
    C["lent"] = .3 / max(1, len(AC._fiches)); C["fiches"] = 0; C.pop("t", None); AG.REPOS = .6; AC._etat["tout"] = True; AG.geste(); C["t0"] = time.perf_counter()
def parti(): return "t" in C
def seul(): print("INFO premier calcul après", round(C.get("t", -1), 2), "s,", C["fiches"], "fiches relues sur", len(AC._fiches), flush=True); ok("le calcul part seul", parti()); vite("dès la fin du repos, la relecture est faite", C.get("t", 99) < 1.2, C.get("t")); ok("chaque fiche n'est relue qu'une fois", C["fiches"] <= len(AC._fiches) * 1.5, (C["fiches"], len(AC._fiches)))
def rempli(): ok("et la barre se remplit sans lecture", len(AG.pretes(S())) > 3 and not AL._lit, len(AG.pretes(S())))
def froid():
    """Un projet qui s'ouvre : rien n'est lu, et la souris ne s'arrête pas"""
    AG.vide(); AC.oublie(); C["fiches"] = 0; C["lent"] = .01; C["k"] = 0
def remue(): C["k"] += 1; AG.geste(True); AG._tour()       # le minuteur de Blender, lui, attend la fin du dessin
def lu_(): remue(); return not AC.en_cours() or C["k"] > 400
def lue_(): C["lent"] = 0; ok("la compo finit de se lire même si la souris ne s'arrête pas", not AC.en_cours() and C["fiches"] <= 2 * len(AC._fiches), (C["k"], C["fiches"], len(AC._fiches)))
def passe():
    """La souris ne s'arrête jamais, même pendant que la vue se dessine"""
    C["tour"], C["souris"] = AG.libre, 0; AG.libre = lambda: (AG.geste(True), C.update(souris=C["souris"] + 1), C["tour"]())[2]
def barre(): return len(AG.pretes(S())) > 3
def barree(): AG.libre = C["tour"]; ok("et la barre avance, la souris toujours en mouvement", barre() and C["souris"] > 3, (len(AG.pretes(S())), C["souris"]))
lance([monte, *[rien] * 5, compte, carte, rien, inchange, oeil, rien, part, quand(parti, 1, 200), seul, quand(lambda: len(AG.pretes(S())) > 3, 1, 300), rempli, froid, lambda: [None for _ in range(400) if not lu_()], lue_, passe, quand(barre, 1, 100), barree], .1)
