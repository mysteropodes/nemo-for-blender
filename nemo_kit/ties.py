"""Les paires de traits choisies à la main : ce qui est écrit sur les traits, et ce que le calcul en fait.
Un dessin sert deux fois, il est l'arrivée d'un intervalle et le départ du suivant : chaque côté a sa marque."""
import numpy as np

LINK = "ak_lien"                                        # au départ : numéro commun aux deux traits, -1 pour « seul », 0 : le calcul décide
FROM = "ak_lien_de"                                     # la même chose à l'arrivée ; absente des anciens projets, où ak_lien sert des deux côtés
SENSE = "ak_sens"                                       # au départ : 1, les deux traits vont dans le même sens ; 2, en sens contraire ; 0 : le calcul décide
MARKS = LINK, FROM, SENSE


def mark(q, name):
    return int(q["at"][name][2][0][0]) if name in q["at"] else 0


def marked(q, **v):
    """Le même trait avec d'autres marques"""
    at = {n: a for n, a in q["at"].items() if n not in v}
    return {**q, "at": {**at, **{n: ("INT", "CURVE", np.array([[k]], np.int32)) for n, k in v.items() if k is not None}}}


def read(A, B):
    """Range dans chaque trait la paire qui lui est imposée : A part, B arrive"""
    for L, name in ((A, LINK), (B, FROM)):
        for q in L:
            q["tie"] = mark(q, name if name in q["at"] else LINK)


def tie(q):
    return q.get("tie", 0)


def doubts(P, info):
    """À quel point chaque paire est douteuse : elle coûte cher, et un trait resté libre irait presque aussi bien"""
    if not info:
        return {}
    cost = info[0]
    free = [np.setdiff1d(np.arange(n), L) for n, L in zip(cost.shape, (list(P), [q[0] for q in P.values()]))]
    best = lambda v: float(v.min()) if len(v) else 1.0
    return {i: float(cost[i, j]) - .5 * min(1.0, best(cost[i, free[1]]), best(cost[free[0], j])) for i, (j, *_r) in P.items()}


def turned(P, A, B, probe, info):
    """Les paires, avec le sens choisi à la main. Une boucle retournée repart du point le plus proche"""
    out, unsure = {}, doubts(P, info)
    for i, (j, st, back) in P.items():
        A[i]["doubt"] = unsure.get(i, 0.0)
        want = mark(A[i], SENSE)
        if want and back != (want == 2):
            back = want == 2
            if A[i]["loop"] and B[j]["loop"]:
                a, b = (probe(q, True) - probe(q, True).mean(0) for q in (A[i], B[j]))
                k = len(b)
                turn = [(((-np.arange(k) if back else np.arange(k)) + s) % k) for s in range(k)]
                st = int(np.argmin([((a - b[t]) ** 2).sum() for t in turn])) / k
        out[i] = j, st, back
    return out


def together(A, B, I, J, pairs):
    """Ces traits-ci deviennent ces traits-là : qui va avec qui, sans regarder le reste du dessin → {trait de A: trait de B}"""
    I, J = sorted(I), sorted(J)
    if len(I) == 1 and len(J) == 1:
        return {I[0]: J[0]}
    bare = lambda q: {k: v for k, v in marked(q, **dict.fromkeys(MARKS)).items() if not k.startswith("_")}
    X, Y = [bare(A[i]) for i in I], [bare(B[j]) for j in J]
    got = {I[i]: J[q[0]] for i, q in pairs(X, Y)[0].items()}
    left, free = [i for i in I if i not in got], [j for j in J if j not in got.values()]
    if left and free:                                   # trop différents pour le calcul, mais demandés : chacun à sa place dans son groupe
        def seat(L, all_):
            c = np.array([np.asarray(q["xy"])[:, :2].mean(0) for q in all_])
            return (np.array([np.asarray(q["xy"])[:, :2].mean(0) for q in L]) - c.mean(0)) / max(float(c.std()), 1e-6)
        far = np.linalg.norm(seat([A[i] for i in left], X)[:, None] - seat([B[j] for j in free], Y)[None], axis=2)
        for k in np.argsort(far, axis=None):
            r, c = divmod(int(k), len(free))
            if left[r] not in got and free[c] not in got.values():
                got[left[r]] = free[c]
    return got
