"""Un son dans un montage ouvert : sa ligne de volume et ses deux ronds de fondu, à tirer sur le plan"""
import math
import bpy
from . import edit_mode as M, edit_range as er, son_fondu, son_fondu_ui
from .edit_place import borne
from .style import ACCENT_HI, BG

BAS, HAUT, TITRE = -48.0, 12.0, 14                      # les deux bouts de la ligne, en dB ; la place du nom au-dessus


def _corps(b):
    return b[1] + TITRE + 2, max(1, b[3] - TITRE - 6)


def y_volume(b, db):
    y, h = _corps(b)
    return y + h * (1 - (borne(db, BAS, HAUT) - BAS) / (HAUT - BAS))


def ronds(b, c, L, m):
    """(x du fondu du début, x du fondu de la fin) : leurs ronds, jamais collés aux bords qu'on rogne"""
    n, p = (c.k.get(k, 0) / m.ips * L.pps for k in (son_fondu.DEBUT, son_fondu.FIN))
    return b[0] + max(12, min(n, b[2] - 12)), b[0] + b[2] - max(12, min(p, b[2] - 12))


def tient(b):
    """Ce plan est-il assez grand pour ses réglages ?"""
    return b[3] >= 30 and b[2] >= 50


def touche(q, x, y):
    """« volume », « debut », « fin » ou None"""
    if q[0] != "clip" or not M.vue.ouvert or q[3]:
        return None
    m, L = M.montage(q[1]), M.place(er.mesure(), q[1])
    c = m.clip(q[2])
    if not c.son or not tient(L.boite(c)):
        return None
    b = L.boite(c)
    X = ronds(b, c, L, m)
    for k, v in zip(("debut", "fin"), X):
        if math.hypot(x - v, y - _corps(b)[0]) < 7:
            return k
    return "volume" if abs(y - y_volume(b, c.k.ak_niveau)) < 4 and y > b[1] + TITRE else None


def prend(context, i, c, k, b, event):
    M.sel[:] = [("clip", i, c.k.name)]
    M.montre(context, i)
    if k == "volume" and event.alt:
        c.k.ak_niveau = 0
        return None
    n = c.k.ak_niveau if k == "volume" else c.k.get(son_fondu.DEBUT if k == "debut" else son_fondu.FIN, 0)
    return {**b, "k": "son", "m": i, "cle": c.k.name, "quoi": k, "de": n}


def _met(g, v):
    c = M.montage(g["m"]).clip(g["cle"])
    if g["quoi"] == "volume":
        c.k.ak_niveau = v
    else:
        son_fondu_ui.regle(c.k, son_fondu.DEBUT if g["quoi"] == "debut" else son_fondu.FIN, v)


def suit(g, x, y):
    m, L = M.montage(g["m"]), M.place(er.mesure(), g["m"])
    c = m.clip(g["cle"])
    b = L.boite(c)
    if g["quoi"] == "volume":
        v = borne(g["de"] - (y - g["y0"]) / _corps(b)[1] * (HAUT - BAS), BAS, HAUT)
        v = 0.0 if abs(v) < .8 else round(v, 1)         # un cran à zéro
        g["mot"] = f"{v:+.1f} dB".replace(".", ",")
    else:
        d = (x - b[0]) if g["quoi"] == "debut" else (b[0] + b[2] - x)
        v = int(borne(round((d if d > 12 else 0) / L.pps * m.ips), 0, c.b - c.a + 1))
        g["mot"] = f"{v / m.ips:.2f} s".replace(".", ",")
    _met(g, v)


def renonce(g):
    if g["bouge"]:
        _met(g, g["de"])


def dessine(q, c, b, L, m, vif):
    """La ligne, la pente des fondus, et les ronds quand le plan est choisi ou sous la souris"""
    if not c.k or not tient(b):
        return
    y, h = _corps(b)
    v = y_volume(b, c.k.ak_niveau)
    x0, x1 = (b[0] + c.k.get(son_fondu.DEBUT, 0) / m.ips * L.pps, b[0] + b[2] - c.k.get(son_fondu.FIN, 0) / m.ips * L.pps)
    q.trait([(b[0], y + h if x0 > b[0] else v), (min(x0, x1), v), (max(x0, x1), v), (b[0] + b[2], y + h if x1 < b[0] + b[2] else v)], "FFFFFF", 1.4, a=.95 if vif else .55)
    if vif:
        for x in ronds(b, c, L, m):
            q.rond(x, y, 4, "FFFFFF", BG, 1.2)
            q.rond(x, y, 1.6, ACCENT_HI)
