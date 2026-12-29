"""Une tête dessinée en quelques traits, dans plusieurs poses : la même forme, déplacée, tournée et agrandie"""
import math
import numpy as np
a = np.linspace(0, 2 * math.pi, 48, endpoint=False); rond = np.c_[np.cos(a), np.sin(a)]
def seg(a, b, n=24): t = np.linspace(0, 1, n)[:, None]; return np.array(a) * (1 - t) + np.array(b) * t
def va(P, p): c, s = math.cos(p[2]) * p[3], math.sin(p[2]) * p[3]; P = np.asarray(P, float); return np.c_[P[:, 0] * c - P[:, 1] * s + p[0], P[:, 0] * s + P[:, 1] * c + p[1]]
TETE = [rond, rond * .14 + (-.35, .25), rond * .14 + (.35, .25), seg((-.4, -.4), (.4, -.4)) + np.c_[np.zeros(24), -.12 * np.sin(np.linspace(0, math.pi, 24))], seg((-.9, .75), (-.5, 1.5)), seg((.9, .75), (.5, 1.5))]
def pose(o, f, p, L=TETE, r=.03):
    """Le dessin de l'image f, dans la pose (x, y, angle, échelle)"""
    dr = o.data.layers[0].frames.new(f).drawing; dr.add_strokes([len(q) for q in L]); dr.set_types(type="POLY")
    for i, (s, q) in enumerate(zip(dr.strokes, L)):
        for k, v in zip(s.points, va(q, p)): k.position, k.radius, k.opacity = (*v, 0), r, 1
        s.cyclic = i < 3
    dr.tag_positions_changed(); return dr
