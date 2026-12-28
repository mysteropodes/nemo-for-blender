"""Les fondus du son dans la barre du calque : leur courbe, et les deux points à tirer"""
from . import son_fondu, sound
from .reperes import T
from .style import ACCENT_HI, TEXT, rgb

SIDES = {"in": (son_fondu.DEBUT, "Fondu au début"), "out": (son_fondu.FIN, "Fondu à la fin")}
LOIN, PRISE, COURTE = 17, 6, 64                         # place du point quand il n'y a pas de fondu, sa prise, et la barre trop courte pour en avoir, en pixels d'interface


def points(region, o, scene):
    """{côté: abscisse du point} d'une barre choisie, ou qui a déjà des fondus"""
    if not o.get("ak_son") or o.hide_select or not (o.select_get() or son_fondu.a(o)):
        return {}
    q = sound.bords(o, scene)
    if q is None:
        return {}
    t, d = T(), T().late(o, T().BAR)
    x0, x1 = (t.x_of(region, f, d) for f in q)
    if x1 - x0 < t.px(COURTE):
        return {}
    a, z = (t.x_of(region, f, d) for f in (q[0] + o.get(son_fondu.DEBUT, 0), q[1] - o.get(son_fondu.FIN, 0)))
    return {"in": min(max(a, x0 + t.px(LOIN)), x1), "out": max(min(z, x1 - t.px(LOIN)), x0)}


def hit(context, mx, my, rows):
    """(calque, côté) du point sous la souris, ou None"""
    t = T()
    for _i, o, y0, y1 in rows:
        if (y0 + y1) / 2 <= my < y1:
            P = points(context.region, o, context.scene)
            return next(((o, s) for s, x in P.items() if abs(mx - x) <= t.px(PRISE)), None)
    return None


def draw(p, region, o, scene, y0, y1):
    """La courbe de chaque fondu et son point, par-dessus la forme d'onde"""
    t, P, q = T(), points(region, o, scene), sound.fondus(o, scene)
    u, d, low, high = t.px, t.late(o, t.BAR), y0 + T().px(4), y1 - T().px(6)
    if q:
        a, b, n, m = q
        for r, f0, long in (((a, b, n, 0), a, n), ((a, b, 0, m), b - m, m)):
            if long:
                p.line([(t.x_of(region, f, d), low + (high - low) * son_fondu.gain(r, f)) for f in (f0 + long * k / 12 for k in range(13))], rgb(TEXT, .85), u(1.2))
    for s, x in P.items():
        k = SIDES[s][0]
        p.dot(x, high, u(3), rgb(ACCENT_HI) if o.get(k) else rgb(TEXT, .55))
