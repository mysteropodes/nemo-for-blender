"""Le film d'une zone : une vraie compo, dont les calques sont les montages posés, dans l'ordre des flèches. Elle se tient à jour seule, et garde ce qu'on y ajoute dans Motion."""
import bpy
from . import comp_lu, dossier, edit_clips as ec, edit_fondu, edit_range as er
from .comp import like
from .edit_plan import nom_libre
from .reperes import T

POSE = "ak_edit_place"                                  # sur ce que le film a posé lui-même : le numéro du montage, ou de la carte de son
FAIT = "ak_edit_fait"                                   # sur la compo du film : ce qu'elle montre déjà


def scene_de(z, cree=False):
    """La compo de cette zone"""
    s = er.cible(z["id"])
    if s is None and cree:
        s = bpy.data.scenes.new(nom_libre("Compo", {x.name for x in bpy.data.scenes}) if z["n"] in bpy.data.scenes else z["n"])
        modele = next((er.cible(e["id"]) for e in er.lis()["edits"]), None)
        if modele:
            like(s, modele)
        s.ak_timeline, s[ec.MONTAGE], s[er.FILM] = True, 1, z["id"]
        er.lie(z["id"], s)
        z["n"] = s.name
    return s


def voulu(p, z, ips):
    """Ce que le film doit montrer : [(numéro, compo ou son, première image, durée, transition)]"""
    S, fin, _pris, sons = p.film(z)
    out = []
    for e, s, d, q, x in S:
        a = round(s * ips)
        out.append((e["id"], er.cible(e["id"]), a, max(1, round((s + d) * ips) - a), [q["k"], x] if x else None))
    out += [(k["id"], er.cible(k["id"]), 0, round(fin * ips), None) for k in sons if S]
    return [q for q in out if q[1] is not None]


def _signe(L):
    return repr([(i, x.name, a, n, t) for i, x, a, n, t in L])


def _sur(s):
    """Travailler dans cette compo sans la montrer"""
    return bpy.context.temp_override(scene=s, view_layer=s.view_layers[0], selected_objects=[], active_object=None, object=None)


def _pose(s, L):
    """Pose, déplace ou retire ce qu'il faut. L : ce que voulu rend, avec les images comptées depuis le début de la compo"""
    c, a0 = bpy.context, s.frame_start
    la = {}
    for q in ec.lis(s).clips:
        if q.k and POSE in q.k:
            la.setdefault(q.k[POSE], []).append(q)
    ec.sale(s)
    for i, x, a, n, t in L:
        q = la[i].pop(0) if la.get(i) else None
        if q is not None and q.genre == "COMP" and comp_lu.comp_of(q.k) != x:
            la[i].append(q)
            q = None
        k = q.k if q else None
        if k is None:
            if isinstance(x, bpy.types.Scene) and comp_lu.loops(s, x):
                continue
            k = ec.pose(c, x, a0 + a, 1)
        b, was = T().span_of(k, s)[0], T().span_of(k, s)
        if b != a0 + a:
            T().move_span(k, a0 + a - b, True)
        T().give_span(k, s)
        if was[1] - was[0] + 1 != n and (isinstance(x, bpy.types.Scene) or was[1] - was[0] + 1 > n):
            T().set_span(k, a0 + a, a0 + a + n - 1)
        k[POSE] = i
        edit_fondu.note(k, t[0] if t else "coupe", t[1] if t else 0)
    ec.ote(c, s, [q for R in la.values() for q in R])


def accorde(p=None, tout=False):
    """Met chaque film d'accord avec le plan. Ne touche à rien quand rien n'a changé → les compos refaites"""
    p, faits = p or er.mesure(), []
    for z in p.d["zones"]:
        if not z["compo"]:
            continue
        s = scene_de(z)
        if s is None and not p.film(z)[0]:
            continue
        s = s or scene_de(z, True)
        if z["n"] != s.name:
            z["n"] = s.name
        L = voulu(p, z, er.seconde(s))
        if not tout and s.get(FAIT) == _signe(L):
            continue
        with _sur(s):
            with _large(s):
                _pose(s, L)
        s[FAIT] = _signe(L)
        faits.append(s)
    return faits


class _large(edit_fondu.geste):
    """Un film dont les montages se recouvrent : chacun reste sur la même piste, le suivant par-dessus"""

    def __init__(self, s):
        super().__init__(bpy.context, s)

    def __exit__(self, *_a):
        s = self.scene
        ec.sale(s)
        L = sorted((q for q in ec.lis(s).clips if q.k and POSE in q.k and not q.son), key=lambda q: q.a)
        for x, y in zip(L, L[1:]):                      # la fin comptée d'un montage est le début du suivant : renoue remettra le recouvrement
            if x.b >= y.a:
                ec.borne(s, x, x.a, y.a - 1)
        for q in L:
            q.k[ec.PISTE] = 1
        return super().__exit__()


def separe(k):
    """Ce montage posé par le film redevient libre"""
    k.pop(POSE, None)


def efface(z):
    """La zone s'en va ; son film reste dans le projet comme une compo ordinaire"""
    s = scene_de(z)
    if s is not None:
        s.pop(er.FILM, None)
        s.pop(FAIT, None)


def a_l_heure(scene, k, f):
    """(la compo que montre ce calque, l'image qu'elle joue) à l'image f"""
    s = comp_lu.comp_of(k) if dossier.is_ctl(k) else None
    return (s, s.frame_start + f - T().span_of(k, scene)[0]) if s else (None, f)
