"""Outils des essais de disposition : ce que montre chaque groupe, et de vrais glissés d'un volet, d'un onglet ou d'une zone."""
from ecran import *
from bl_ext.user_default.nemo_kit import agrandit, dispo_arbre as AR, dispo_fournies as DF, dispositions as DI, dock_dessin as DD, dock_geste as DG, dock_menus as M_, dock_onglets as DO, docking as D, etapes, fenetres_os as OS_, floating as F, kease, panes, peek, zones as Z
P = "AK_PT_"; att = [rien] * 5
def Zo(k, w=None): return Z.zones((w or W()).screen).get(k)
def reg(g, w=None): return next(r for r in Zo(g, w).regions if r.type == "UI")
def vus(g, w=None): return [D.name(q[0]) for q in peek.panels(reg(g, w))] if Zo(g, w) else None
def onglets(g): return [t[0] for t in D._now["G"].get(g, [])]
def points(k, w=None): g = DI.find(D._now, k)[0]; r = reg(g, w); q = next(q for q in peek.panels(r) if D.name(q[0]) == k); return r.x + q[3] - 8, r.y + (q[4] + q[5]) / 2
def bouts(g): r = reg(g); return r, {n: (a, b) for n, a, b in _dans(r, g)}
def _dans(r, g):
    with bpy.context.temp_override(window=W(), area=Zo(g), region=r): return DO.onglets(g, r, bpy.context)
def onglet(g, n): r, T_ = bouts(g); a, b = T_[n]; return r.x + r.width - 9, r.y + (a + b) / 2
def pied(g): r = reg(g); return r.x + r.width - 9, r.y + 12
def dans(k, fx=.5, fy=.5): a = Zo(k); return a.x + a.width * fx, a.y + a.height * fy
def glisse(de, a, fin=True, photo=None):
    """Un glissé d'un point à l'autre ; photo : prise juste avant de lâcher"""
    def f():
        (x, y), (X, Y) = de(), a(); return tire(x, y, X - x, Y - y, False) + ([rien, rien, lambda: ev(X, Y), rien, rien, shot(photo)] if photo else []) + ([lambda: ev(X, Y, "LEFTMOUSE", "RELEASE")] if fin else [])
    return geste(f)
calme = lambda n=3: quand(lambda: not etapes.occupe() and D._now["arbre"] is not None and Z.boites(W().screen) is not None, n)
def v(n, f): return lambda: ok(n, *(lambda q: q if isinstance(q, tuple) else (q,))(f()))
def fais(op, **k):
    def f():
        with vue(): getattr(bpy.ops.nemo_kit, op)("EXEC_DEFAULT", **k)
    return f
def montre(t): return lambda: panes.show(bpy.context, t)
def forme(): return AR.forme(Z.lit(W().screen))
def pareil(): return AR.forme(D._visible()) == forme()      # sans Kease là où il n'est pas installé
def usine(): return AR.forme(DI.ARBRE if kease.there() else AR.restreint(DI.ARBRE, {"L", "VIEW", "R", "TIME"}))
def larges(): return all(abs(a.width - r.width) < 5 for a in W().screen.areas if panes.side_of(a) for r in a.regions if r.type == "UI")
def boites(): return Z.boites(W().screen)
def fichier(): import json; return json.load(open(os.path.join(bpy.utils.extension_path_user("bl_ext.user_default.nemo_kit"), D.FILE)))
