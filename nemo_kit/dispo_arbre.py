"""La fenêtre découpée en zones, sous forme d'arbre : des colonnes de rangées de colonnes… Que du calcul : lire un arbre dans des rectangles, y poser ou en ôter une zone, retrouver les rectangles.
Une feuille est le nom d'une zone. Un nœud est {"d": "c" (colonnes, de gauche à droite) ou "r" (rangées, de haut en bas), "n": [enfants], "t": [tailles en points d'interface]}.
Les ordonnées montent, comme dans Blender."""
from itertools import combinations

SOUPLES = {"VIEW", "TIME"}                              # ce qui prend la place restante ; une colonne de volets, elle, garde sa largeur
COTES = {"gauche": ("c", 0), "droite": ("c", 1), "haut": ("r", 0), "bas": ("r", 1)}
MINI = 300                                              # largeur qu'on garde à la compo quand la fenêtre devient petite


def feuilles(n):
    return [] if n is None else [n] if isinstance(n, str) else [k for q in n["n"] for k in feuilles(q)]


def normal(n):
    """Sans nœud inutile : pas d'enfant unique, pas de colonnes dans des colonnes"""
    if n is None or isinstance(n, str):
        return n
    N, S = [], []
    for q, t in zip(n["n"], n["t"]):
        q = normal(q)
        if q is None:
            continue
        if not isinstance(q, str) and q["d"] == n["d"]:
            k = t / (sum(q["t"]) or 1)
            N += q["n"]
            S += [v * k for v in q["t"]]
        else:
            N.append(q)
            S.append(t)
    return None if not N else N[0] if len(N) == 1 else {"d": n["d"], "n": N, "t": S}


def forme(n):
    """L'arbre sans ses tailles : deux fenêtres rangées pareil ont la même"""
    return n if n is None or isinstance(n, str) else (n["d"], *[forme(q) for q in n["n"]])


def restreint(n, garde):
    """L'arbre où ne restent que ces zones ; la place des autres va à leur voisine"""
    def f(n):
        if isinstance(n, str):
            return n if n in garde else None
        N, S, plus = [], [], 0
        for q, t in zip(n["n"], n["t"]):
            q = f(q)
            if q is None and S:
                S[-1] += t
            elif q is None:
                plus += t
            else:
                N.append(q)
                S.append(t + plus)
                plus = 0
        return {"d": n["d"], "n": N, "t": S} if N else None
    return None if n is None else normal(f(n))


def ote(n, k):
    return restreint(n, set(feuilles(n)) - {k})


def echange(n, a, b):
    """Deux zones prennent la place l'une de l'autre"""
    if isinstance(n, str):
        return b if n == a else a if n == b else n
    return {**n, "n": [echange(q, a, b) for q in n["n"]]}


# ---------------------------------------------------------------- arbre et rectangles
def cadre(R, L=None):
    Q = [R[k] for k in (R if L is None else L)]
    return min(q[0] for q in Q), min(q[1] for q in Q), max(q[2] for q in Q), max(q[3] for q in Q)


def _bout(q, d):
    """Début et fin d'un rectangle dans ce sens ; les rangées se lisent de haut en bas"""
    return (q[0], q[2]) if d == "c" else (-q[3], -q[1])


def lit(R, u=1):
    """L'arbre d'un écran {nom: (x0, y0, x1, y1)}, ou None si les zones forment un moulinet"""
    if len(R) < 2:
        return next(iter(R), None)
    for d in "rc":
        G, fin = [], None
        for k in sorted(R, key=lambda k: _bout(R[k], d)):
            a, b = _bout(R[k], d)
            if fin is None or a > fin - 2:
                G.append([])
            G[-1].append(k)
            fin = b if fin is None else max(fin, b)
        if len(G) > 1:
            N = [lit({k: R[k] for k in g}, u) for g in G]
            if None in N:
                return None
            return {"d": d, "n": N, "t": [(lambda a: a[1] - a[0])(_bout(cadre(R, g), d)) / u for g in G]}
    return None


def conforme(n, R):
    """Ces rectangles sont-ils rangés comme cet arbre ?"""
    if isinstance(n, str):
        return n in R
    if n is None or not all(conforme(q, R) for q in n["n"]):
        return False
    B = [_bout(cadre(R, feuilles(q)), n["d"]) for q in n["n"]]
    return all(b[0] > a[1] - 2 for a, b in zip(B, B[1:]))


def mesure(n, R, u=1):
    """Le même arbre, avec les tailles de ces rectangles"""
    if isinstance(n, str):
        return n
    T = [(lambda a: (a[1] - a[0]) / u)(_bout(cadre(R, feuilles(q)), n["d"])) for q in n["n"]]
    return {"d": n["d"], "n": [mesure(q, R, u) for q in n["n"]], "t": T}


def _parts(n, long, u):
    """Les tailles des enfants dans cette longueur. Côte à côte, une colonne de volets garde sa largeur et la compo prend le reste ; l'une sur l'autre, chacun garde sa part"""
    T = [max(1, t) * u for t in n["t"]]
    S = [bool(SOUPLES & set(feuilles(q))) for q in n["n"]]
    if n["d"] == "c" and any(S):
        dur, mou = sum(t for t, s in zip(T, S) if not s), sum(t for t, s in zip(T, S) if s)
        reste = max(min(MINI * u, long * .5), long - dur)
        return [t * reste / mou if s else t * (long - reste) / dur for t, s in zip(T, S)]
    return [t * long / sum(T) for t in T]


def rects(n, boite, ecart=0, u=1):
    """{nom: rectangle} de l'arbre étalé dans cette boîte"""
    if isinstance(n, str):
        return {n: boite}
    x0, y0, x1, y1 = boite
    long = (x1 - x0 if n["d"] == "c" else y1 - y0) - ecart * (len(n["n"]) - 1)
    out, at = {}, 0
    for q, t in zip(n["n"], _parts(n, long, u)):
        out.update(rects(q, (x0 + at, y0, x0 + at + t, y1) if n["d"] == "c" else (x0, y1 - at - t, x1, y1 - at), ecart, u))
        at += t + ecart
    return out


def coupes(n):
    """Chaque séparation, de la plus grande à la plus petite : (sens, zones d'avant, zones d'après)"""
    if n is None or isinstance(n, str):
        return []
    F = [feuilles(q) for q in n["n"]]
    return [(n["d"], a, b) for a, b in zip(F, F[1:])] + [c for q in n["n"] for c in coupes(q)]


# ---------------------------------------------------------------- poser une zone
def place(n, k):
    """Contre quoi se trouve cette zone : (zones voisines, côté où elle est, sa part des deux)"""
    if n is None or isinstance(n, str):
        return None
    if k not in n["n"]:
        return next((p for q in n["n"] if (p := place(q, k))), None)
    i = n["n"].index(k)
    L = [j for j in (i - 1, i + 1) if 0 <= j < len(n["n"])]
    j = next((j for j in L if isinstance(n["n"][j], str)), L[0])
    cote = next(c for c, q in COTES.items() if q == (n["d"], int(j < i)))
    return feuilles(n["n"][j]), cote, n["t"][i] / ((n["t"][i] + n["t"][j]) or 1)


def _suite(n, vise):
    """(début, fin) des enfants qui se suivent et font exactement ces zones, s'ils sont plusieurs sans être tous"""
    F = [set(feuilles(q)) for q in n["n"]]
    return next(((i, j) for i in range(len(F)) for j in range(i + 2, len(F) + 1) if j - i < len(F) and set().union(*F[i:j]) == vise), None)


def reunies(n, L):
    """Ces zones forment-elles un seul rectangle ?"""
    return any(set(feuilles(q)) == set(L) or not isinstance(q, str) and _suite(q, set(L)) for q in noeuds(n) if q is not None)


def pose(n, k, contre, cote, taille=None, boite=None):
    """Pose une zone d'un côté d'une autre, ou d'un groupe de zones ; contre=None : au bord de toute la fenêtre. Sans taille, elle prend la moitié.
    boite : (largeur, hauteur) de la fenêtre en points d'interface, pour savoir combien fait la zone qu'on coupe"""
    if n is None:
        return k
    d, apres = COTES[cote]
    vise = set(feuilles(n) if contre is None else contre)
    connu = None
    if boite and vise <= set(feuilles(n)):
        a, b = _bout(cadre(rects(n, (0, 0, *boite)), vise), d)
        connu = b - a

    def f(n, long):
        """long : la taille de ce nœud, dans le sens de la coupe, si on la connaît"""
        if set(feuilles(n)) == vise:
            a = long or connu or (sum(n["t"]) if not isinstance(n, str) and n["d"] == d else 2 * (taille or 1))
            t = min(taille or a / 2, a * .9)
            return {"d": d, "n": [n, k] if apres else [k, n], "t": [a - t, t] if apres else [t, a - t]}
        if isinstance(n, str):
            return n
        q = _suite(n, vise)
        if q:                                           # plusieurs enfants qui se suivent : ils se réunissent d'abord
            i, j = q
            n = {"d": n["d"], "n": [*n["n"][:i], {**n, "n": n["n"][i:j], "t": n["t"][i:j]}, *n["n"][j:]], "t": [*n["t"][:i], sum(n["t"][i:j]), *n["t"][j:]]}
        return {**n, "n": [f(q, t if n["d"] == d else long) for q, t in zip(n["n"], n["t"])]}
    out = normal(f(n, None))
    return out if k in feuilles(out) else pose(n, k, None, cote, taille, boite)     # ces zones ne sont plus réunies : au bord


def remet(n, avant, k, cote="gauche", taille=300, boite=None):
    """Rend à une zone refermée la place qu'elle avait dans l'arbre d'avant"""
    p = place(restreint(avant, {*feuilles(n), k}), k) if avant and k in feuilles(avant) else None
    if n is None or p is None:
        return pose(n, k, None, cote, taille, boite)
    d, apres = COTES[p[1]]

    def long(q):
        """La taille qu'elle avait"""
        if isinstance(q, str):
            return None
        return q["t"][q["n"].index(k)] if k in q["n"] and q["d"] == d else next((t for x in q["n"] if (t := long(x))), None)
    groupe = p[0] if reunies(n, p[0]) else p[0][-1 if apres else 0:][:1]
    return pose(n, k, groupe, p[1], long(avant) or taille, boite)


def noeuds(n):
    return [n] if n is None or isinstance(n, str) else [n] + [x for q in n["n"] for x in noeuds(q)]


# ---------------------------------------------------------------- passer d'un arbre à l'autre
def restent(a, b, poids):
    """Les zones qu'on peut laisser où elles sont : le lot le plus précieux rangé pareil dans les deux arbres. Les autres se referment puis se rouvrent ailleurs"""
    L = sorted(set(feuilles(a)) & set(feuilles(b)), key=lambda k: -poids(k))[:11]
    S = sorted((s for i in range(len(L), 0, -1) for s in combinations(L, i)), key=lambda s: -sum(map(poids, s)))
    return set(next((s for s in S if forme(restreint(a, s)) == forme(restreint(b, s))), ()))


def plan(la, cible):
    """Dans quel ordre rouvrir les zones qui manquent : [(zone, voisines, côté, part)]. D'abord celles qui coupent une seule voisine en deux"""
    la, out = set(la), []
    manque = [k for k in feuilles(cible) if k not in la]
    while manque:
        P = [(k, place(restreint(cible, la | {k}), k)) for k in manque]
        k, p = next((q for q in P if q[1] and len(q[1][0]) == 1), P[0])
        out.append((k, *p))
        la.add(k)
        manque.remove(k)
    return out
