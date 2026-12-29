"""Le contour d'un caractère dans une police, tel que Blender le dessine, et sa découpe en mémoire : une lettre déjà vue ne se recalcule pas"""
import bpy
import numpy as np
from mathutils.geometry import delaunay_2d_cdt, interpolate_bezier
from .ecrire_maille import carved
from .ecrire_squelette import inked

_cuts = {}
MOST, THIN = 2000, 2e-4                                 # découpes gardées ; ce qu'un point écarté peut changer au contour, en parts de la taille


def known_as(font):
    return "" if font is None else f"{font.name}|{font.filepath}"


def loops(font, char):
    """Les contours du caractère, pour un texte de taille 1 ; font None : la police de Blender"""
    d = bpy.data.curves.new("ak_glyphe", "FONT")
    d.body, d.size = char, 1.0
    if font is not None:
        d.font = font
    o = bpy.data.objects.new("ak_glyphe", d)
    try:
        out = [_line(s) for s in o.to_curve(bpy.context.evaluated_depsgraph_get()).splines]
        o.to_curve_clear()
    finally:
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(d)
    return [L for L in out if len(L) > 2]


def _line(s):
    P, L = s.bezier_points, []
    for a, b in zip(P, [*P[1:], P[0]]):
        if (a.handle_right - a.co).length + (b.handle_left - b.co).length < 1e-6:
            L.append(a.co[:2])
        else:
            L += [v[:2] for v in interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, s.resolution_u + 1)[:-1]]
    return _light(np.array(L))


def _light(P):
    """Le même contour, sans les points que l'œil ne verrait pas : certaines polices en ont mille par lettre"""
    keep = [P[0]]
    for a, b in zip(P[1:], [*P[2:], P[0]]):
        d = b - keep[-1]
        w, off = np.hypot(*d), a - keep[-1]
        if w > .04 or np.hypot(*off) > .02 or abs(d[0] * off[1] - d[1] * off[0]) > THIN * w:
            keep.append(a)
    return np.array(keep)


def cut(font, char):
    """La découpe du caractère, avec ses contours ; None s'il n'a rien à écrire"""
    key = known_as(font), char
    if key not in _cuts:
        while len(_cuts) >= MOST:
            _cuts.pop(next(iter(_cuts)))
        L = loops(font, char)
        q = carved(L, char)
        _cuts[key] = {**q, "loops": L} if q else None
    return _cuts[key]


def filled(L):
    """→ (points, triangles) d'un contour rempli, sans point en plus"""
    B, E = [], []
    for q in L:
        n = len(B)
        B += [tuple(p) for p in q]
        E += [(n + i, n + (i + 1) % len(q)) for i in range(len(q))]
    V, _e, F, *_ = delaunay_2d_cdt(B, E, [], 0, 1e-6)
    V, F = np.array([tuple(v) for v in V]), np.array([f for f in F if len(f) == 3])
    return V, F[inked(V[F].mean(1), L)]
