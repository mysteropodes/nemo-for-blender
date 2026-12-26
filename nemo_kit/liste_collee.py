"""Une liste collée depuis un tableur, un mail ou un fichier : ses lignes, ses colonnes, et ce que veut dire chaque case. Que du texte, rien de Blender."""
import csv
import io
import re

OUI, NON = {"oui", "vrai", "yes", "true", "1", "x", "on"}, {"non", "faux", "no", "false", "0", "", "off"}


def coupe(texte, virgule=False):
    """Le signe qui sépare les colonnes : la tabulation d'un tableur, sinon le point-virgule. La virgule, dans un fichier seulement : dans une liste tapée, elle est dans les phrases"""
    if "\t" in texte:
        return "\t"
    if ";" in texte:
        return ";"
    return "," if virgule and "," in texte else None


def lignes(texte, virgule=False):
    """[[case, …], …], toutes de la même longueur, sans les lignes vides"""
    texte = texte.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    s = coupe(texte, virgule)
    if s is None:
        L = [[q.strip()] for q in texte.split("\n")]
    else:
        L = [[c.strip() for c in q] for q in csv.reader(io.StringIO(texte), delimiter=s)]
    L = [q for q in L if any(q)]
    n = max(map(len, L), default=0)
    return [q + [""] * (n - len(q)) for q in L]


def clef(t):
    return " ".join(t.casefold().split())


def titres(L, noms):
    """La première ligne donne-t-elle les noms des colonnes ? → [rang du réglage, ou None pour une colonne inconnue], ou None si c'est déjà une copie"""
    N = [clef(n) for n in noms]
    T = [N.index(clef(c)) if clef(c) in N else None for c in L[0]] if L else []
    return T if any(i is not None for i in T) and sum(i is not None for i in T) * 2 >= sum(bool(c) for c in L[0]) else None


def nombre(t):
    """« 1 234,5 % » → 1234.5 ; None si ce n'est pas un nombre"""
    t = re.sub(r"[\s\u00a0\u202f]", "", t).rstrip("%°").removesuffix("px").replace(",", ".")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if abs(v) < 1e9 else None


def nombres(t, n):
    """« 120 ; 40 », « 120 x 40 » → n nombres, ou None"""
    L = [nombre(q) for q in re.split(r"[;x/|]|\s+", t.strip()) if q.strip()]
    return L if len(L) == n and None not in L else None


def couleur(t):
    """« #f80 », « FF8800 » → (rouge, vert, bleu) de 0 à 1, telles qu'on les lit à l'écran ; None sinon"""
    t = t.strip().lstrip("#")
    if len(t) == 3:
        t = "".join(c * 2 for c in t)
    return tuple(int(t[i:i + 2], 16) / 255 for i in (0, 2, 4)) if re.fullmatch(r"[0-9a-fA-F]{6}", t) else None


def case(t):
    """« oui », « non » → vrai ou faux ; None si on ne sait pas"""
    t = clef(t)
    return True if t in OUI else False if t in NON else None
