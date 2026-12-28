"""Un motif d'un document vectoriel : son dessin répété dans une forme"""
import math
from .shapes2d import Group, Shape, bounds, det, inverse, look, moved, mul, shapes_of, transform


def repeat(shape, subs, one, cell, M, notes, step=None):
    """Motif : le groupe `one` répété dans les cases (x, y, l, h) du repère M, découpé par la forme → groupe, ou None"""
    x, y, w, h = cell
    sx, sy = step or (w, h)
    b, k = bounds(transform(subs, inverse(M))), math.sqrt(abs(det(M)))
    I, J = range(math.floor((b[0] - x - w) / sx) + 1, math.ceil((b[2] - x) / sx)), range(math.floor((b[1] - y - h) / sy) + 1, math.ceil((b[3] - y) / sy))
    L = list(shapes_of(one))
    side = lambda q: max(q[2] - q[0], q[3] - q[1])
    tiny = all(isinstance(q, Shape) and side(bounds(q.subs)) * k < 1.2 for q in L)
    if not L or tiny or len(L) * len(I) * len(J) > 6000:
        notes["motifs trop fins, laissés de côté"] += 1
        return None
    spots = [mul(M, (1, 0, 0, 1, i * sx, j * sy)) if step else mul(M, (1, 0, 0, 1, x + i * w, y + j * h)) for j in J for i in I]
    if all(look(q) is not None for q in L) and not any(isinstance(q, Group) for q in one.kids):
        same, kids = {}, []                             # un calque par aspect, avec toutes ses répétitions
        for q in L:
            if look(q) in same:
                same[look(q)].subs = same[look(q)].subs + q.subs
            else:
                same[look(q)] = q
        for q in same.values():
            q.subs, q.width = [s for n in spots for s in transform(q.subs, n)], q.width * k
            kids.append(q)
    elif len(L) * len(spots) > 400:
        notes["motifs trop fins, laissés de côté"] += 1
        return None
    else:
        kids = [moved(q, n) for n in spots for q in one.kids]
    return Group("Motif", kids, shape.fill_a, clip=[Shape("", subs, (1, 1, 1), rule=shape.rule)], flat=sum(len(q.subs) if isinstance(q, Shape) else 5 for q in kids) > 250)
