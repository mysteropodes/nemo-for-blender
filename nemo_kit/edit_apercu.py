"""Voir le résultat avant de lâcher : ce qu'on tient est vraiment posé dans la compo le temps du survol, joué en boucle dans la vue, puis retiré sans laisser de trace"""
import time
import bpy
from . import edit_clips as ec, edit_film, edit_fondu, edit_mode as M, edit_range as er
from .edit_plan import trouve

_S = {"cle": None, "defait": None, "avant": None, "plage": None, "t": 0.0, "faute": None}


def _joue():
    """Fait tourner le passage en boucle"""
    if _S["cle"] is None or _S["plage"] is None:
        return None
    s = bpy.context.scene
    a, b = _S["plage"]
    ips = er.seconde(s)
    s.frame_set(a + int((time.monotonic() - _S["t"]) * ips) % max(1, b - a + 1))
    return max(.05, 1 / ips)


def montre(cle, fait):
    """cle : ce qui est montré ; rien ne se refait tant qu'elle ne change pas. fait() → ((première, dernière) image du passage, de quoi défaire)"""
    if cle == _S["cle"] or cle == _S["faute"]:
        return
    retire()
    s = bpy.context.scene
    _S.update(cle=cle, avant=(s.name, s.frame_current), t=time.monotonic(), plage=None, defait=None)
    try:
        q = fait()
    except (RuntimeError, AttributeError, KeyError, TypeError, ValueError):
        _S["faute"], q = cle, None
    if q is None:
        return retire()
    _S["plage"], _S["defait"] = q
    if not bpy.app.timers.is_registered(_joue):
        bpy.app.timers.register(_joue)
    return None


def retire():
    """Remet tout comme avant le survol"""
    if _S["cle"] is None:
        return
    d, a = _S["defait"], _S["avant"]
    _S.update(cle=None, defait=None, plage=None)
    if d:
        d()
    s = bpy.data.scenes.get(a[0])
    if s:
        if bpy.context.window.scene != s:
            bpy.context.window.scene = s
        s.frame_set(a[1])
    M.redessine()


# ---------------------------------------------------------------- ce qui se montre
def media(x, v):
    """Un média, une compo ou un titre, au-dessus de tout, là où il tomberait"""
    def fait():
        s = M.montre(bpy.context, v["m"])
        m = ec.lis(s)
        a, n, fin = m.image(v["s"]), max(1, round(v["d"] * m.ips)), s.frame_end
        k = x(bpy.context, a, n) if callable(x) else ec.pose(bpy.context, x, a, m.nv + 1)
        k[ec.APERCU] = 1
        k[ec.PISTE] = m.nv + 1
        s.frame_end = max(fin, a + n - 1)
        nom = k.name
        ec.sale(s)

        def defait():
            q = bpy.data.objects.get(nom)
            if q:
                del q[ec.APERCU]
                ec.sale(s)
                ec.ote(bpy.context, s, [ec.lis(s).clip(nom)])
            s.frame_end = fin
            ec.accorde(s)
        return (a, a + min(n, round(2.8 * m.ips)) - 1), defait
    montre(("media", v["m"], round(v["s"], 2), getattr(x, "name", "")), fait)


def _sur_la_coupe(v, genre):
    s = M.montre(bpy.context, v["m"])
    m = ec.lis(s)
    c = m.clip(v["coupe"])
    old, d, a, nom = edit_fondu.lit(c) or ("coupe", 0), min(1.0, c.d / 2), c.a, c.k.name

    def met(g, t):
        with edit_fondu.geste(bpy.context, s):
            edit_fondu.note(ec.lis(s).clip(nom).k, g, t)
    met(genre, d)
    return (max(s.frame_start, a - round(m.ips / 2)), a + round((d + .5) * m.ips)), lambda: met(*old)


def _sur_la_fleche(v, genre):
    p = er.mesure()
    l = trouve(p.d, v["lien"])
    old, z = (l["k"], l["d"]), p.zone_du_lien(l)
    if z is None or not z["compo"]:
        return None

    def met(g, d):
        l["k"], l["d"] = g, d
        edit_film.accorde(er.mesure())
    met(genre, l["d"] or 1.0)
    S = next((q for q in p.film(z)[0] if q[3] is l), None)
    if S is None:
        met(*old)
        return None
    s = M.montre(bpy.context, z["id"], S[1])
    m = ec.lis(s)
    return (max(s.frame_start, m.image(S[1] - .6)), m.image(S[1] + S[4] + .6)), lambda: met(*old)


def transition(v, genre):
    montre(("passage", genre, v.get("lien") or (v["m"], v["coupe"])), lambda: (_sur_la_fleche if v.get("lien") else _sur_la_coupe)(v, genre))


def effet(i, nom, kind):
    """Un effet, sur ce plan"""
    from . import fx

    def fait():
        s = M.montre(bpy.context, i)
        c = ec.lis(s).clip(nom)
        n = fx.add(bpy.context, c.k, kind)
        return ((c.a, min(c.b, c.a + round(2.8 * ec.lis(s).ips))), lambda: edit_fondu.sans_effet(c.k, n)) if n is not None else None
    montre(("effet", kind, i, nom), fait)


def register():
    pass


def unregister():
    if bpy.app.timers.is_registered(_joue):
        bpy.app.timers.unregister(_joue)
    _S.update(cle=None, defait=None, plage=None)
