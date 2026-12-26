"""Les options d'un calque Rive : cadrage, fond, instance du ViewModel, boucle, souris avec des clés, plus de douze contrôles rangés par groupes, fichier réexporté, vignettes des artboards.
Le fichier est fabriqué ici même (riv_neuf.py)"""
import sys, os, shutil
sys.path.insert(0, os.environ["AK_TESTS"])
from commun import *
import riv_neuf
from bl_ext.user_default.nemo_kit import langue, expose, fx_cartes, fx_pile, rive_atelier as A, rive_calque as R, rive_moteur as M, rive_options as P, rive_vignettes as V, rive_volet as U
ICI = os.path.join(OUT, "rive_options")
ROUGE, VERT, BLEU, JAUNE, GRIS, NOIR = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 0, 255), (64, 64, 64, 255), (0, 0, 0, 255)
C, X = bpy.context, bpy.ops.nemo_kit


def regle(o, nom, cle=None):
    i, _ou, _nom, genre, _v = next(q for q in R.fiche(o)["regles"] if q[2] == nom)
    return fx_pile.prop(i, cle or R.GENRES[genre][1])


def choisit(o, quoi, v):
    r = X.rive_joue(quoi=quoi, choix=v); C.view_layer.update(); R.finit(); return r


def vu(nom, f, *points):
    """Les couleurs de ces points au rendu ; y vers le bas, comme dans la compo"""
    px = rendu("ro_" + nom, f)
    return [px(x, 199 - y) for x, y in points]


def pres(L, *V, n=8): return all(proche(a, b, n) for a, b in zip(L, V))


def cles(o, p, *K):
    for f, v in K:
        o[p] = v; o.keyframe_insert(f'["{p}"]', frame=f)
    for c in R.T().curves_for(o, f'["{p}"]'):
        for k in c.keyframe_points: k.interpolation = "CONSTANT"


class Faux:
    """Une mise en page qui note ce qu'on y écrit"""
    def __init__(self): self.ecrits = []
    def __getattr__(self, _nom):
        def f(*_a, **k): self.ecrits.append(k.get("text", "")); return self
        return f


def essais():
    shutil.rmtree(ICI, ignore_errors=True); os.makedirs(ICI); p = os.path.join(ICI, "bouton.riv")
    with open(p, "wb") as f: f.write(riv_neuf.bouton())
    compo(200, 200, (0, 0, 0)); sc.frame_end = 40; sc.frame_set(0)
    X.import_footage(filepath=p, directory=ICI, files=[{"name": "bouton.riv"}]); R.finit(); o = C.object; d = R.fiche(o)
    noms = [q[2] for q in d["regles"]]
    ok("dix-sept réglages, dix-sept contrôles", noms == ["dessus", "enfonce", "teinte"] + [f"n{n:02d}" for n in range(1, 14)] + ["Bloc/taille"], noms)
    ok("chacun sa valeur de départ", o[regle(o, "n13")] == 13 and o[regle(o, "Bloc/taille")] == 5, (o[regle(o, "n13")], o[regle(o, "Bloc/taille")]))
    ok("sans option : rien de spécial à demander au moteur", P.facon(d, M.contenu(p)[0]) == (None, -2, -1) and not {"inst", "boucle", "cadre", "place", "nu", "boite", "souris"} & set(d), d.keys())
    ok("l'image, au milieu de la compo", pres((z := vu("base", 0, (50, 100), (150, 100), (5, 55), (5, 5))), ROUGE, JAUNE, GRIS, NOIR), z)
    f, L = Faux(), []
    U.lignes(f, o, d, R.T())
    ok("rangés par groupes", [t for t in f.ecrits if t in ("State machine", "Bloc")] == ["State machine", "Bloc"] and "taille" in f.ecrits, f.ecrits[:12])
    ok("en lignes, pas en cartes", {q[0] for q in d["regles"]} == U.controles(o))
    ok("ne s'expose pas, et dit pourquoi", expose.why_not(o, f'["{regle(o, "n01")}"]') == "Un calque Rive calcule ses images une fois pour tous les exemplaires : dupliquer plutôt la compo", expose.why_not(o, f'["{regle(o, "n01")}"]'))
    cadre(o); instance(o); boucle(o); souris(o); reexporte(o, p); vignettes(o)


def cadre(o):
    choisit(o, "FOND", "1")
    ok("sans le fond du fichier", pres((z := vu("nu", 0, (50, 100), (5, 55))), ROUGE, NOIR), z)
    choisit(o, "FOND", "0"); ok("le fond revient", pres(vu("nu2", 0, (5, 55)), GRIS) and "nu" not in R.fiche(o))
    choisit(o, "TAILLE", "1")
    ok("à la taille de la compo", R.fiche(o)["taille"] == [200, 200] and abs(o.dimensions.y * 100 - 200) < .1, tuple(o.dimensions))
    ok("contenir : la même image, avec du vide autour", pres((z := vu("contenir", 0, (50, 100), (5, 5))), ROUGE, NOIR), z)
    choisit(o, "PLACE", "0:-1"); ok("en haut", pres((z := vu("haut", 0, (50, 50), (50, 150))), ROUGE, NOIR), z)
    choisit(o, "PLACE", "0:0"); choisit(o, "CADRE", "2"); ok("couvrir", pres((z := vu("couvrir", 0, (5, 5), (100, 5))), GRIS, GRIS), z)
    choisit(o, "CADRE", "0"); ok("étirer", pres((z := vu("etirer", 0, (50, 100), (50, 70), (5, 5))), ROUGE, ROUGE, GRIS), z)
    L = [q for q, _t in U.montre(R.fiche(o), M.contenu(R.fiche(o)["src"]))]
    ok("l'alignement ne sert pas quand on étire", "PLACE" not in L and "CADRE" in L, L)
    choisit(o, "CADRE", "1"); choisit(o, "TAILLE", "0")
    ok("retour à la taille du fichier", R.fiche(o)["taille"] == [200, 100] and "CADRE" not in [q for q, _t in U.montre(R.fiche(o), M.contenu(R.fiche(o)["src"]))], R.fiche(o)["taille"])


def instance(o):
    o[regle(o, "n02")] = 77.0; o.update_tag()
    choisit(o, "INSTANCE", "1")
    ok("l'autre instance : ce qu'on n'a pas touché la suit", pres((z := vu("inst", 0, (50, 100))), BLEU) and list(o[regle(o, "teinte")])[:3] == [0, 0, 1], (z, list(o[regle(o, "teinte")])))
    ok("ce qu'on a réglé reste", o[regle(o, "n02")] == 77, o[regle(o, "n02")])
    o[regle(o, "teinte")] = (0.0, 1.0, 0.0, 1.0); o.update_tag(); choisit(o, "INSTANCE", "-1")
    ok("une couleur choisie ne bouge plus", pres((z := vu("inst2", 0, (50, 100))), VERT), z)
    o[regle(o, "teinte")] = (1.0, 0.0, 0.0, 1.0); o.update_tag(); R.finit()


def boucle(o):
    # une seconde de trajet, à 25 images par seconde : x va de 20 à 180
    ips = sc.render.fps / sc.render.fps_base; f = lambda s: int(o["ak_start"]) + round(s * ips)
    y = 100 + 18
    def x(nom, s):
        px = rendu("ro_" + nom, f(s)); L = [x for x in range(200) if px(x, 199 - y)[0] > 180 and px(x, 199 - y)[1] < 90]
        return (L[0] + L[-1] + 1) / 2 if L else None
    choisit(o, "JOUE", "1:4"); L = [x("une", .4), x("une2", 1.4)]
    ok("une fois, comme le fichier", abs(L[0] - 84) <= 2 and L[1] >= 170, L)
    choisit(o, "BOUCLE", "1"); L = [x("boucle", 1.4)]; ok("en boucle", abs(L[0] - 84) <= 2, L)
    choisit(o, "BOUCLE", "2"); L = [x("retour", 1.4)]; ok("aller-retour", abs(L[0] - 116) <= 2, L)
    choisit(o, "BOUCLE", "-1"); choisit(o, "JOUE", "0:0")
    ok("tout revient au fichier", P.facon(R.fiche(o), M.contenu(R.fiche(o)["src"])[0]) == (None, -2, -1))
    d = R.fiche(o); d.pop("lie"); ok("un calque de la 0.8.2 se calcule comme avant", P.facon(d, M.contenu(d["src"])[0]) == (None, -1, -1) and R.partie(o, d, sc, 3).marques != R.partie(o, R.fiche(o), sc, 3).marques)


def souris(o):
    ok("la souris est proposée : ce fichier l'écoute", "SOURIS" in [q for q, _t in U.montre(R.fiche(o), M.contenu(R.fiche(o)["src"]))])
    choisit(o, "SOURIS", "1"); d = R.fiche(o)
    ok("deux contrôles de plus", [q[2:4] for q in d["regles"]][-2:] == [["Souris", "point"], ["Clic", "boolean"]], d["regles"][-2:])
    ok("au centre, sans rien toucher", (o[regle(o, "Souris")], o[regle(o, "Souris", "py")], o[regle(o, "Clic")]) == (100, 50, 0), o[regle(o, "Souris")])
    ok("pas encore passée sur la zone", pres((z := vu("souris0", 1, (150, 100))), JAUNE), z)
    a = int(o["ak_start"])
    cles(o, regle(o, "Souris"), (a, 20.0), (a + 5, 150.0), (a + 20, 20.0)); cles(o, regle(o, "Clic"), (a, 0.0), (a + 10, 1.0), (a + 15, 0.0)); o.update_tag(); C.view_layer.update(); R.finit()
    L = [vu(f"souris{f}", a + f, (150, 100), (150, 60)) for f in (3, 8, 12, 18, 24)]
    ok("elle arrive, clique, relâche, repart", pres(L[0], JAUNE, GRIS) and pres(L[1], BLEU, GRIS) and pres(L[2], BLEU, ROUGE) and pres(L[3], BLEU, GRIS) and pres(L[4], JAUNE, GRIS), L)
    choisit(o, "SOURIS", "0"); ok("retirée, clés comprises", "Souris" not in [q[2] for q in R.fiche(o)["regles"]] and len(R.fiche(o)["regles"]) == 17 and pres(vu("sans", a + 12, (150, 100)), JAUNE))


def reexporte(o, p):
    R.guette(C); n = o[regle(o, "n02")]
    with open(p, "wb") as f: f.write(riv_neuf.bouton(fond=0xff800080))
    os.utime(p, (1, 1)); refaits = R.guette(C); R.finit()
    ok("réexporté : le calque suit de lui-même", refaits == [o] and pres((z := vu("reexporte", 0, (5, 55), (50, 100))), (128, 0, 128, 255), ROUGE), (refaits, z))
    ok("les réglages gardent leurs valeurs", o[regle(o, "n02")] == n == 77, n); ok("une seule fois", R.guette(C) == [])


def vignettes(o):
    L = V.images(R.fiche(o)["src"])
    ok("une vignette par artboard", [q[1] for q in L] == ["Bouton"] and os.path.isfile(os.path.join(V.rangement.dossier(os.path.join("rive_vues", M.marque(R.fiche(o)["src"]))), "0.png")), L)


if M.lib() is None or not M.complet(): print("A PART options Rive : pas de lecteur complet pour cette machine, rien à essayer")
else:
    essais(); A.ferme()
