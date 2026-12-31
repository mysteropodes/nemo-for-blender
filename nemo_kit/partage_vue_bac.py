"""Travailler à plusieurs : voir les autres dans le bac à sable du mode Edit. Leur souris avec leur nom, un cadre à leur couleur autour de ce qu'ils tiennent, la flèche qu'ils tirent.
Quelqu'un qui travaille dans un montage ouvert en grand se voit sur ce montage, à la même seconde ; et l'inverse."""
from . import edit_dessin, edit_mode as M, edit_range as er, partage_messages, partage_session as PS
from .edit_place import Courbe, borne, port
from .edit_plan import trouve

_places = {}                                            # {personne: (x, y)} : la souris dessinée glisse d'un message à l'autre


def _ou(v, p):
    """Où est cette souris, à l'écran d'ici, ou None"""
    if v.get("m"):
        i, t, r, f = v["m"]
        if M.vue.ouvert and M.vue.ouvert != i or trouve(p.d, i) is None:
            return None
        L = M.place(p, i)
        if L is None or not L.Y:
            return None
        k = int(borne(r, 0, len(L.Y) - 1))
        return L.X(t), L.y + (L.regle * f if r < 0 else L.Y[k] + L.A[k] * f)
    if v.get("p") and not M.vue.ouvert:
        return (v["p"][0] - M.vue.x) * M.vue.k, (v["p"][1] - M.vue.y) * M.vue.k
    return None


def ici():
    """Où l'on est soi-même, à dire aux autres"""
    if not M.on() or not M.E.get("souris"):
        return None
    (x, y), g, p = M.E["souris"], M.E["geste"], er.mesure()
    v = {"s": [q[0] for q in M.sel if len(q) == 1][:100], "g": []}
    if M.vue.ouvert:
        L = M.place(p, M.vue.ouvert)
        if L is None or not L.Y:
            return None
        r = next((i for i in reversed(range(len(L.Y))) if y >= L.y + L.Y[i]), -1)
        v["m"] = [M.vue.ouvert, round(max(0, L.t(x)), 3), r, round(borne((y - L.y) / L.regle if r < 0 else (y - L.y - L.Y[r]) / L.A[r], -5, 5), 3)]
    else:
        v["p"] = [round(c, 1) for c in M.vue.plan(x, y)]
        if g and g["bouge"] and g["k"] in {"bloc", "carte"}:
            v["g"] = [[q["id"], q["x"], q["y"]] for q, _a, _b in g["L"]][:200]
        elif g and g["k"] == "lien":
            v["l"] = g["de"]
    return v


def _dessine(q, p):
    s = PS.ouverte()
    if s is None:
        return
    encore = False
    for n, v in s.ici.items():
        b, g = v.get("b"), s.gens.get(n)
        if not b or g is None or n == s.moi:
            _places.pop(n, None)
            continue
        c = "#" + g["teinte"]
        if not M.vue.ouvert:
            for i in b["s"]:
                o = trouve(p.d, i)
                if o and i[0] != "l":
                    x, y, w, h = M.vue.ecran(p.rect(o))
                    q.rect((x - 3, y - 3, w + 6, h + 6), None, 0, 5, c, 2.2)
        la = _ou(b, p)
        if la is None:
            _places.pop(n, None)
            continue
        a = _places.get(n, la)
        if abs(la[0] - a[0]) + abs(la[1] - a[1]) > .5:
            la = a[0] + (la[0] - a[0]) * .45, a[1] + (la[1] - a[1]) * .45
            encore = True
        _places[n] = x, y = la
        if b.get("l") and not M.vue.ouvert and (o := trouve(p.d, b["l"])):
            a = port(M.vue.ecran(p.rect(o)))
            m = max(30, abs(x - a[0]) / 2)
            q.trait([Courbe.f(_Tire(a, (a[0] + m, a[1]), (x - m, y), (x, y)), i / 24) for i in range(25)], c, 2.4)
        w = q.large(g["nom"], 11) + 14
        q.couche()
        q.tri((x, y), (x + 5, y + 17), (x + 13.5, y + 10.5), c)
        q.rect((x + 11, y + 15, w, 19), c, 1, 5)
        q.mot(g["nom"], x + 18, y + 25, 0, "FFFFFF", 11)
        q.couche()
    if encore:
        M.anime()


class _Tire(Courbe):
    def __init__(self, p, u, v, q):
        self.p, self.u, self.v, self.q = p, u, v, q


def _voit():
    M.redessine()


def register():
    edit_dessin.PAR_DESSUS.append(_dessine)
    partage_messages.BAC[0] = ici
    PS.VOIR.append(_voit)


def unregister():
    edit_dessin.PAR_DESSUS.remove(_dessine)
    partage_messages.BAC[0] = None
    PS.VOIR.remove(_voit)
    _places.clear()
