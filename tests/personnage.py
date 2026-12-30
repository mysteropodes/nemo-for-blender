"""Un personnage en aplats, redessiné à chaque pose comme à la main : seuls ses bords visibles deviennent des traits, tremblés si on veut.
Sert à savoir si le coloriage reconnaît la tête, les bras, les gants… d'un dessin à l'autre."""
import math
import numpy as np
PEAU, HAUT, BAS, CUIR, POIL, BLANC, IRIS, ROUGE, SOULIER, VERT = (.85, .5, .3), (.05, .15, .7), (.15, .15, .15), (.2, .07, .02), (.8, .4, .03), (1, 1, 1), (.03, .03, .2), (.6, .02, .03), (.02, .02, .02), (.03, .4, .08)
def rond(x, y, a, b, n=48): t = np.linspace(0, 2 * math.pi, n, endpoint=False); return np.c_[x + a * np.cos(t), y + b * np.sin(t)]
def cadre(x0, y0, x1, y1): return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)
def tourne(P, c, a): v = np.asarray(P, float) - c; return np.c_[v[:, 0] * math.cos(a) - v[:, 1] * math.sin(a), v[:, 0] * math.sin(a) + v[:, 1] * math.cos(a)] + c
def corps(bras=0, jambes=0, tete=0, angle=0, taille=1, x=0, y=0, langue=False):
    """[(nom, contour, couleur)], du dessous au dessus ; environ quatre unités de haut"""
    P, g, d = [], (-1.45, .7), (1.45, .7)
    for nom, c, s, col in (("gauche", g, 1, ROUGE), ("droit", d, -1, VERT)):
        P.append((f"gant {nom}", tourne(rond(c[0], c[1] - 2.35, .33, .33), c, -s * (.25 + bras)), col))
        P.append((f"bras {nom}", tourne(cadre(c[0] - .25, c[1] - 2.1, c[0] + .25, c[1] + .1), c, -s * (.25 + bras)), PEAU))
        h = (-s * .5, -1.7); P.append((f"jambe {nom}", tourne(cadre(h[0] - .3, h[1] - 2.1, h[0] + .3, h[1] + .1), h, -s * jambes), BAS)); P.append((f"soulier {nom}", tourne(cadre(h[0] - .45, h[1] - 2.3, h[0] + .45, h[1] - 1.9), h, -s * jambes), SOULIER))
    P += [("torse", cadre(-1.2, -1.4, 1.2, 1), HAUT), ("ceinture", cadre(-1.2, -1.75, 1.2, -1.4), CUIR)]
    t = .3 * tete; P += [("cheveux", rond(t, 2.85, 1.4, 1), POIL), ("visage", rond(t, 2.4, 1.2, 1.2), PEAU)]
    for s in (-1, 1): e = t + s * (.4 + .1 * tete); P += [("oeil", rond(e, 2.55, .26, .32), BLANC), ("iris", rond(e + .06 * tete, 2.5, .1, .12), IRIS)]
    P.append(("bouche", rond(t, 1.8, .4, .16), ROUGE)); P += [("langue", rond(t, 1.74, .2, .08), VERT)] if langue else []
    return [(n, tourne(q, (0, 0), angle) * taille + (x, y), c) for n, q, c in P]
def dedans(P, q):
    n = np.zeros(len(P), int)
    for a, b in zip(q, np.roll(q, -1, 0)):
        if a[1] != b[1]: n += ((a[1] > P[:, 1]) != (b[1] > P[:, 1])) & (P[:, 0] < (b[0] - a[0]) * (P[:, 1] - a[1]) / (b[1] - a[1]) + a[0])
    return n % 2 == 1
def traits(C, main=0, graine=0, sans=()):
    """[(points, fermé)] : ce qu'on dessine de ce corps. main : tremblement ; sans : le contour de ces morceaux laisse un grand trou"""
    g, out = np.random.default_rng(graine), []
    for i, (nom, q, _c) in enumerate(C):
        P = np.concatenate([a + (b - a) * np.linspace(0, 1, max(int(np.linalg.norm(b - a) / .03), 2), endpoint=False)[:, None] for a, b in zip(q, np.roll(q, -1, 0))] + [q[:1]])
        vu = np.ones(len(P), bool)
        for _n, r, _c2 in C[i + 1:]: vu &= ~dedans(P, r)
        bords = np.flatnonzero(np.diff(np.r_[0, vu, 0].astype(int))); L = [(P[:-1], True)] if vu.all() else [(P[a:b], False) for a, b in zip(bords[::2], bords[1::2]) if b - a > 3]
        for X, ferme in L:
            if main:
                t = np.linspace(0, 2 * math.pi, len(X), endpoint=not ferme); k = min(main, .05 * np.linalg.norm(np.ptp(X, axis=0)))
                X = X + k * sum(np.c_[np.sin(f * t + g.uniform(0, 6)), np.sin(f * t + g.uniform(0, 6))] / f for f in (1, 2, 3))
            if nom in sans: X, ferme = X[:int(len(X) * .7)], False
            out.append((X, ferme))
    return [out[i] for i in g.permutation(len(out))] if main else out
def vraie(C, p):
    """La couleur du corps à cet endroit, ou None hors du corps"""
    return next((c for _n, q, c in reversed(C) if dedans(np.array([p]), q)[0]), None)
def pose_traits(o, f, L, r=.02):
    dr = o.data.layers[0].frames.new(f).drawing; dr.add_strokes([len(p) for p, _f in L]); dr.set_types(type="POLY")
    for s, (P, ferme) in zip(dr.strokes, L):
        s.cyclic = ferme
        for k, v in zip(s.points, P): k.position, k.radius, k.opacity = (*v, 0), r, 1
    dr.tag_positions_changed(); return dr
