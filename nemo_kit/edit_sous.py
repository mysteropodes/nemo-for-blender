"""Ce qu'il y a sous la souris dans le mode Edit, et où tomberait ce qu'elle tient"""
import math
import bpy
from . import comp_lu, edit_clips as ec, edit_mode as M
from .edit_dessin import courbe
from .edit_dessin_montage import boite_onglet, boite_ouvrir
from .edit_place import colle, dedans, port
from .edit_plan import trouve
from .edit_plume import Plume


def _q():
    return Plume(M.vue.W, M.vue.H, M.u())


def _montage(p, i, x, y):
    """Dans un montage : une piste, sa règle, un plan, ou le fond"""
    m, L = M.montage(i), M.place(p, i)
    if L.e > .5 and x < L.x + L.g:
        if abs(y - L.bas - 10) < 11:
            return "plus", i, "v" if x < L.x + 66 else "a"
        return next((("piste", i, r) for r in range(len(m.pistes)) if L.y + L.regle < y and L.y + L.Y[r] <= y <= L.y + L.Y[r] + L.A[r]), ("fond", i))
    if y < L.y + max(L.regle, 7):
        return "regle", i
    for c in reversed(m.clips):
        b = L.boite(c)
        if dedans(b, x, y) and c.k:
            bord = min(7, b[2] / 4)
            return "clip", i, c.k.name, 0 if b[2] < 14 else -1 if x < b[0] + bord else 1 if x > b[0] + b[2] - bord else 0
    return "edit", i


def sous(p, x, y):
    """Le nom de ce qu'il y a là, puis de quoi le retrouver"""
    v, d = M.vue, p.d
    if v.ouvert:
        return _montage(p, v.ouvert, x, y) if trouve(d, v.ouvert) and M.montage(v.ouvert) else ("vide",)
    q = _q()
    for l in d["liens"]:
        m = courbe(p, l).m
        if math.hypot(x - m[0], y - m[1]) < 16:
            return "lien", l["id"]
    for e in reversed(d["edits"]):
        r, i = v.ecran(p.rect(e)), e["id"]
        P = port(r)
        if r[2] >= 90 and dedans(boite_ouvrir(r), x, y, 2):
            return "agr", i
        if math.hypot(x - P[0], y - P[1]) < 13:
            return "port", i
        if dedans(boite_onglet(q, M.scene_de(i).name, r), x, y):
            return "edit", i
        if dedans(r, x, y):
            return ("edit", i) if v.k < .22 else _montage(p, i, x, y)
    for n in reversed(d["notes"]):
        if dedans(v.ecran(p.rect(n)), x, y):
            return "note", n["id"]
    for k in reversed(d["cartes"]):
        a, b, w, h = v.ecran(p.rect(k))
        if dedans((a, b - 16, w, h + 16), x, y):
            return "carte", k["id"], round((x - a) / w, 2)
    for l in d["liens"]:
        if courbe(p, l).pres(x, y, 8):
            return "lien", l["id"]
    noms = v.zones(p)
    for z in sorted(d["zones"], key=lambda z: z["w"] * z["h"]):
        r, nom = v.ecran(p.rect(z)), noms[z["id"]]
        if z["compo"] and r[2] >= 90 and dedans(boite_ouvrir(nom), x, y, 2):
            return "agr", z["id"]
        if abs(x - r[0] - r[2]) < 12 and abs(y - r[1] - r[3]) < 12:
            return "coin", z["id"]
        if dedans(boite_onglet(q, z["n"], nom), x, y) or dedans(r, x, y, 4) and not dedans(r, x, y, -5):
            return "zone", z["id"]
    return ("vide",)


# ---------------------------------------------------------------- viser
def _dessus(p):
    """Les montages où l'on peut poser, du dessus au dessous"""
    return [M.vue.ouvert] if M.vue.ouvert else [e["id"] for e in reversed(p.d["edits"])]


def _boucle(i, x):
    """Poser cette compo ici la ferait se contenir elle-même"""
    s = M.scene_de(i)
    return isinstance(x, bpy.types.Scene) and (x == s or comp_lu.loops(s, x))


def aimante(i, L, m, s, d, sauf=None, debut=True, fin=True):
    """La seconde s, collée à la coupe voisine ou à la tête de lecture si l'aimant est mis"""
    M.E["trait"] = None
    if M.E["aimant"]:
        P, t = m.coupes(sauf), M.tete(i)
        s, trait = colle(P if t is None else [*P, t], s, d, 9 / L.pps, debut, fin)
        if trait is not None:
            M.E["trait"] = i, trait
    return max(0, round(s * m.ips) / m.ips)


def vise(p, x, y, g):
    """Où tomberait ce que tient ce geste → {m, rang, s, d, neuve}, ou None. g : son (vrai pour un son), dur (secondes), prise (secondes avant la souris), media, sauf (nom de l'objet déplacé), dessus (se pose au-dessus de ce qui est là)"""
    M.E["trait"] = None
    for i in _dessus(p):
        m, L = M.montage(i), M.place(p, i)
        if not dedans((L.x, L.y, L.w + (0 if M.vue.ouvert else 30 * M.vue.k), L.h), x, y):
            continue
        if _boucle(i, g.get("media")) or L.e > .5 and x < L.x + L.g:
            return None
        rang = L.rang(y, "a" if g["son"] else "v")
        if m.nom(rang) in ec.verrous(M.scene_de(i)):
            return None
        c = m.clip(g["sauf"]) if g.get("sauf") else None
        s, d = aimante(i, L, m, max(0, L.t(x) - g["prise"]), g["dur"], c), g["dur"]
        a = m.image(s)
        b = a + max(1, round(d * m.ips)) - 1

        def libre(r):
            n, son = m.piste(r)
            return ec.place_libre(m, son, n, a, b, (c.k,) if c else ())
        monte = g.get("dessus") or i[0] == "z"          # dans un film, on ne rogne pas les montages : ce qu'on ajoute va au-dessus
        if not libre(rang) and (monte or g["son"] and c is None):
            R = [r for r, t in enumerate(m.pistes) if t == m.pistes[rang] and (r < rang if t == "v" else r > rang) and libre(r)]
            if not R:
                return {"m": i, "rang": 0 if not g["son"] else len(m.pistes) - 1, "s": s, "d": d, "neuve": True}
            rang = max(R) if not g["son"] else min(R)
        return {"m": i, "rang": rang, "s": s, "d": d}
    return None


def vise_effet(p, x, y, transition):
    """Où irait une transition (une coupe, une flèche) ou un effet (un plan) → {m, coupe}, {m, sur}, {lien}, ou None"""
    if transition and not M.vue.ouvert:
        for l in p.d["liens"]:
            q = courbe(p, l).m
            if math.hypot(x - q[0], y - q[1]) < 26:
                return {"lien": l["id"]}
    for i in _dessus(p):
        m, L = M.montage(i), M.place(p, i)
        if not dedans(L.r, x, y):
            continue
        for c in reversed(m.clips):
            b = L.boite(c)
            if not c.k or not dedans(b, x, y, 2) or c.son and not transition:
                continue
            if not transition:
                return {"m": i, "sur": c.k.name}
            n = next((q for q in m.clips if q.son == c.son and q.piste == c.piste and q.a == c.b + 1 and q.k), None) if x > b[0] + b[2] / 2 else None
            return _du_film(p, i, n or c)
        return None
    return None


def _du_film(p, i, c):
    """Dans le film d'une zone, la transition entre deux montages est celle de la flèche"""
    from .edit_film import POSE
    if i[0] == "z" and POSE in c.k:
        S = p.film(trouve(p.d, i))[0]
        m = M.montage(i)
        q = next((s[3] for s in S if s[0]["id"] == c.k[POSE] and m.image(s[1]) == c.a), None)
        return {"lien": q["id"]} if q else None
    return {"m": i, "coupe": c.k.name, "d": min(1.0, c.d / 2)}
