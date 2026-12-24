"""Les dispositions fournies, et ce qu'on retient de chacune : celle qui est enregistrée, et les changements faits depuis. Que du calcul, rien de Blender.
Comme dans After, une disposition se souvient de ce qu'on y a bougé ; « Revenir » rend celle qui est enregistrée, « Enregistrer les changements » la remplace."""
import copy
from . import dispo_arbre as arbre
from .dispositions import ancienne, complete, put, recode, tidy, usine

STANDARD = "@standard"


def _animation():
    """La timeline prend la moitié de l'écran, Kease est large, Effets est devant"""
    d = usine()
    d["arbre"] = {"d": "r", "n": [{"d": "c", "n": ["L", "VIEW", "R"], "t": [290, 1200, 292]}, {"d": "c", "n": ["TIME", "KEASE"], "t": [1360, 430]}], "t": [520, 524]}
    d["devant"] = {"L": "Effets", "R": "Propriétés"}
    return d


def _texte():
    """Caractère reste sous les yeux, avec les animations de texte juste dessous"""
    d = usine()
    d["G"]["G1"] = []
    put(d, "AK_PT_text", "G1")
    G = d["G"]
    G["G1"] += [t for t in G["R"] if t[0] == "Texte"]
    G["R"] = [t for t in G["R"] if t[0] != "Texte"]
    d["arbre"] = {"d": "r", "n": [{"d": "c", "n": ["L", "VIEW", {"d": "r", "n": ["R", "G1"], "t": [310, 383]}], "t": [270, 1200, 312]}, {"d": "c", "n": ["TIME", "KEASE"], "t": [1440, 345]}], "t": [700, 344]}
    d["devant"] = {"L": "Projet", "R": "Propriétés", "G1": "Texte"}
    return d


def _dessin():
    """Le plus de place possible à la compo : une seule colonne, les brosses sous les Propriétés, pas de Kease, une timeline basse"""
    d = usine()
    G = d["G"]
    G["G1"] = []
    put(d, "AK_PT_brosses_volet", "G1")
    G = d["G"]
    G["R"], G["L"] = G["L"] + G["R"], []
    d["arbre"] = {"d": "r", "n": [{"d": "c", "n": ["VIEW", {"d": "r", "n": ["R", "G1"], "t": [330, 446]}], "t": [1490, 300]}, "TIME"], "t": [780, 264]}
    d["devant"] = {"R": "Propriétés", "G1": "Brosses"}
    return d


def _petit():
    """Pour un portable : une seule colonne, la barre d'outils en haut"""
    d = usine()
    G = d["G"]
    G["R"], G["L"] = G["L"] + G["R"], []
    d["arbre"] = {"d": "r", "n": [{"d": "c", "n": ["VIEW", "R"], "t": [1020, 280]}, "TIME"], "t": [490, 310]}
    d["devant"], d["bar"], d["boite"] = {"R": "Propriétés"}, "TOP", [1300, 800]
    return d


FOURNIES = {STANDARD: ("Standard", usine), "@animation": ("Animation", _animation), "@texte": ("Texte", _texte), "@dessin": ("Dessin 2D", _dessin), "@petit": ("Petit écran", _petit)}


# ---------------------------------------------------------------- le classeur : {nom: {"garde": enregistrée, "la": avec les changements}}
def classeur(f):
    """Lit le fichier, qu'il vienne de la 0.8 ou d'après. Rend (nom de la disposition en cours, classeur)"""
    if f.get("version", 1) >= 2:
        D = {n: {c: tidy(recode(v[c], False)) for c in ("garde", "la") if v.get(c)} for n, v in f["dispositions"].items()}
        nom = f.get("nom")
        return nom if nom in D or nom in FOURNIES else STANDARD, D
    D = {n: {"garde": complete(tidy(recode(ancienne(v), False)))} for n, v in (f.get("saved") or {}).items()}
    if f.get("now"):                                    # les tailles se liront à l'écran
        D[STANDARD] = {"la": tidy(recode(ancienne(f["now"]), False))}
    return STANDARD, D


def fichier(nom, D):
    return {"version": 2, "nom": nom, "dispositions": {n: {c: recode(q, True) for c, q in v.items()} for n, v in D.items() if v}}


def garde(D, nom):
    """La disposition telle qu'elle est enregistrée"""
    q = D.get(nom, {}).get("garde")
    return tidy(q if q else FOURNIES.get(nom, FOURNIES[STANDARD])[1]())


def noms_de(D):
    """Dans l'ordre du menu : celles qui sont fournies, puis celles de l'utilisateur"""
    return [*FOURNIES, *(n for n in D if n not in FOURNIES)]


def titre(nom):
    return FOURNIES[nom][0] if nom in FOURNIES else nom


def pareilles(a, b):
    """Deux dispositions qu'on ne distingue pas à l'œil : mêmes volets aux mêmes places, à quelques points près"""
    if any(a[k] != b[k] for k in ("hidden", "bar")) or {g: L for g, L in a["G"].items() if L} != {g: L for g, L in b["G"].items() if L}:
        return False
    if sorted(a["plies"]) != sorted(b["plies"]) or arbre.forme(a["arbre"]) != arbre.forme(b["arbre"]) or [arbre.forme(f["a"]) for f in a["fen"]] != [arbre.forme(f["a"]) for f in b["fen"]]:
        return False
    if a["arbre"] is None or b["arbre"] is None:
        return True
    A, B = (arbre.rects(d["arbre"], (0, 0, *a["boite"])) for d in (a, b))
    return all(abs(x - y) < 12 for k in A for x, y in zip(A[k], B[k]))


def copie(d):
    return copy.deepcopy(d)
