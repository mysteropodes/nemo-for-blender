"""Ce que le lasso montre dans la vue : le tour en cours, ce qui est pris, son cadre et ses poignées. Rien de ceci ne se voit au rendu"""
import math
import bpy
import numpy as np
from . import gfx, lasso_main
from .comp import PX
from .gfx import Pen
from .lasso_coupe import trame
from .lignes_prises import unit
from .outil_actif import current
from .style import ACCENT_HI, rgb
from .traits_points import project

PARTS = ((-1, -1), (1, -1), (1, 1), (-1, 1), (0, -1), (1, 0), (0, 1), (-1, 0))       # les huit poignées
LOIN = 24                                               # de la poignée qui tourne au cadre
vue = {"trace": [], "o": "", "souris": None, "survol": None, "mot": "", "M": None}       # trace : le tour en cours, dans le plan du calque
_fond = {"p": None, "pas": 0, "P": None}                # p : les contours d'où ils viennent ; P : les points des aplats pris, calculés une fois par place
_handle = None


def actif(context):
    return context.mode == "OBJECT" and lasso_main.in_comp(context.scene) and current(context) == "LASSO"


def ecran(context, o, P):
    return project(context, o, np.asarray(P, float) * PX)


def poignees(S):
    """{part: place à l'écran} des huit poignées et de celle qui tourne, à partir des quatre coins"""
    m, u, v = S.mean(0), (S[1] - S[0]) / 2, (S[3] - S[0]) / 2
    out = {p: m + u * p[0] + v * p[1] for p in PARTS}
    out["TOURNE"] = m + v + v / max(np.linalg.norm(v), 1e-6) * unit(LOIN)
    return out


def touche(context, o, p, x, y):
    """Ce que la souris prend : une poignée, « TOURNE », « DEDANS », ou rien"""
    S, at = ecran(context, o, p.cadre), np.array((x, y), float)
    H = poignees(S)
    petit = [np.linalg.norm(S[1] - S[0]) < unit(36), np.linalg.norm(S[3] - S[0]) < unit(36)]
    for k in ("TOURNE", *PARTS):
        if k != "TOURNE" and (k[0] == 0 and petit[0] or k[1] == 0 and petit[1]):
            continue                                    # un petit cadre ne garde que ses coins : le milieu reste à prendre
        if np.linalg.norm(H[k] - at) < unit(9):
            return k
    q = np.linalg.solve(np.stack([S[1] - S[0], S[3] - S[0]], 1), at - S[0]) if abs(np.linalg.det(np.stack([S[1] - S[0], S[3] - S[0]], 1))) > 1e-6 else (-1, -1)
    return "DEDANS" if 0 <= q[0] <= 1 and 0 <= q[1] <= 1 else None


def tirets(p, S, clair, sombre, w, ferme):
    """Une ligne qui se voit sur toutes les couleurs : un fond sombre, des tirets clairs réguliers tout du long"""
    S = np.concatenate([S, S[:1]]) if ferme else np.asarray(S)
    if len(S) < 2:
        return
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(S, axis=0), axis=1))]
    pas, plein = max(unit(9), s[-1] / 1500), .55
    en = lambda d: np.stack([np.interp(d, s, S[:, i]) for i in (0, 1)], -1)
    p.line(S[::max(1, len(S) // 1500)], sombre, w + unit(1.4))
    for a in np.arange(0, s[-1], pas):
        b = min(a + pas * plein, s[-1])
        p.line([en(a), *S[(s > a) & (s < b)], en(b)], clair, w)


def _trace(c, p, line, white, dark):
    o = bpy.data.objects.get(vue["o"])
    if o is None or not vue["trace"]:
        return
    S = ecran(c, o, np.array(vue["trace"]))
    if vue["souris"] is not None:
        S = np.concatenate([S, np.array([vue["souris"]], float)])
    p.line([S[-1], S[0]], white[:3] + (.35,), unit(1))
    tirets(p, S, white, dark[:3] + (.8,), unit(1.3), False)
    near = vue["souris"] is not None and len(S) > 3 and np.linalg.norm(S[0] - S[-1]) < unit(9)
    p.dot(*S[0], unit(5 if near else 3.5), line if near else white, dark, unit(1.2))


def _pris(c, p, o, q, line, white, dark):
    M = vue["M"] if vue["M"] is not None else np.eye(3)
    va = lasso_main.va
    pas = unit(7) / max(np.linalg.norm(np.diff(ecran(c, o, [(0, 0), (1, 0)]), axis=0)), 1e-6)
    if _fond["p"] is not q.vus or not .7 < pas / max(_fond["pas"], 1e-9) < 1.4:
        aplats = [P for P, _f, plein in q.vus if plein]
        _fond.update(p=q.vus, pas=pas, P=trame(aplats, pas, 2500) if aplats else np.zeros((0, 2)))
    if len(_fond["P"]):
        for x, y in ecran(c, o, va(M, _fond["P"])):
            p.box(x, y, unit(.9), unit(.9), white[:3] + (.85,), 0, dark[:3] + (.5,), unit(.5))
    for P, ferme, _plein in q.vus:
        S = ecran(c, o, va(M, P))
        p.line(S[::max(1, len(S) // 600)], line, unit(1.3), closed=ferme)
    S = ecran(c, o, va(M, q.cadre))
    p.line(S, dark[:3] + (.55,), unit(2.2), closed=True)
    p.line(S, white, unit(1), closed=True)
    H = poignees(S)
    p.line([H[(0, 1)], H["TOURNE"]], white, unit(1))
    for k, at in H.items():
        on = vue["survol"] == k
        r = unit(5 if on else 4)
        p.dot(*at, r, line if on else white, dark, unit(1.2)) if k == "TOURNE" else p.box(*at, r, r, line if on else white, unit(1), dark, unit(1.2), math.atan2(*(S[1] - S[0])[::-1]))
    return S


def _draw():
    c = bpy.context
    try:
        if c.region_data is None or c.screen.is_animation_playing or not actif(c):
            return
        p, line, white, dark, S = Pen(), rgb(ACCENT_HI), rgb("FFFFFF"), rgb("10141C"), None
        o, q = lasso_main.cible(c), lasso_main.tenue(c)
        if q and o:
            S = _pris(c, p, o, q, line, white, dark)
        _trace(c, p, line, white, dark)
        if S is not None and vue["mot"]:
            size = unit(11)
            w = gfx.width(vue["mot"], size) + unit(14)
            x, y = S[:, 0].mean(), S[:, 1].min() - unit(26)
            p.rect(x - w / 2, y - unit(5), x + w / 2, y + unit(14), dark[:3] + (.9,), unit(4))
        p.flush()
        if S is not None and vue["mot"]:
            gfx.text(x, y, vue["mot"], size, white, center=True)
    except ReferenceError:
        pass


def register():
    global _handle
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    _fond["p"] = None
