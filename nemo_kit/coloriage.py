"""Colorier toute une suite d'après un modèle : un dessin déjà colorié (ou la fiche couleur d'un personnage, sur un autre calque) donne ses couleurs à tous les autres.
Le pot suit une zone à la fois, et il lui faut les mêmes traits. Ici le dessin entier se compare au modèle : il peut avoir été refait à la main, bougé, tourné.
On va de proche en proche, du dessin colorié vers le plus loin. Ce qui a été posé à la main n'est jamais touché, et ce qui laisse un doute se signale."""
import json
import bpy
import numpy as np
from . import anim2d, bucket, couleur, fill2d, liens, paint, traits_pose, zones_feuille as feuille, zones_paires as paires
from .comp import PX

VIDES = "ak_a_verifier"                                 # sur le calque de couleur : {empreinte du trait: [endroits restés sans couleur]}
SUR, SANS = 1, -1_000_000                               # pot_auto : posé sans hésiter ; un doute : moins le numéro de zone voulu, ou SANS quand il n'y en a pas
POSES = 12                                              # une fiche couleur : au plus tant de dessins


class Modele:
    """Un dessin colorié : ses zones, et pour chacune son apparence, son contour, son numéro, et s'il restait un doute"""

    def __init__(self, zones, looks, contours, nums, doutes=None):
        self.zones, self.looks, self.contours, self.nums = zones, looks, contours, nums
        self.doutes = doutes or [False] * len(looks)
        self.teintes = [paires.VIDE if q is None else teinte(q) for q in looks]


_teintes = {}


def teinte(look):
    """Un numéro par apparence : deux zones de la même couleur se valent"""
    q = tuple(round(v, 3) for v in look["color"]), round(look["alpha"], 3), look[bucket.D0][2], *((tuple(round(v, 3) for v in look[bucket.COL2]),) if look[bucket.D0][2] else ()), *(look.get(n) for n in bucket.TEINTES)
    return _teintes.setdefault(q, len(_teintes))


def aplats(o, c, f, tous=True):
    """Les aplats que montre l'image f, du dessous au dessus : (contours, apparence, numéro de zone, posé tout seul ?, dessin, traits)"""
    out = []
    for x in [c] if c else []:
        dr = bucket.shown(x.data.layers[0], f)
        for z, rows in couleur.zones(dr).items():
            out.append((bucket.outline(dr, rows), bucket.look_of(dr, rows[0]), z, int(bucket.column(dr, bucket.AUTO)[rows[0]]), dr, rows))
    for q in o.data.layers:                             # le calque de trait passe devant sa couleur
        dr = None if q.hide else bucket.shown(q, f)
        for rows in bucket.groups(dr).values() if dr else ():
            out.append((bucket.outline(dr, rows), bucket.look_of(dr, rows[0]), None, 0, dr, rows))
    return [a for a in out if tous or not a[3]]


def trou(context, looks=()):
    """Les trous à fermer : ceux du pot, ou plus si un aplat du modèle en a demandé davantage"""
    return max([context.scene.ak_pot.gap / PX, *(abs(q[bucket.SEED][2]) - 1e-4 for q in looks)])


def modele(context, o, f, numeros=None, limites="LAYER"):
    """Le dessin de l'image f, tel qu'il est colorié → Modele, ou None s'il ne l'est pas. numeros() : un numéro pour ce qui ne concernait que ce dessin"""
    A = aplats(o, couleur.mate(o), f)
    murs = bucket.walls(context, o, f, limites)
    if not A or not murs:
        return None
    z = feuille.Zones(murs, trou(context, [a[1] for a in A]))
    vu = feuille.peinte(z, [a[0] for a in A])
    n = {k: A[k][2] if (A[k][2] or 0) > 0 else numeros and numeros() for k in dict.fromkeys(vu) if k >= 0}
    q = Modele(z, [None if k < 0 else A[k][1] for k in vu], [None if k < 0 else A[k][0] for k in vu], [None if k < 0 else n[k] for k in vu])
    q.source = {k: (n[k], A[k]) for k in n}             # pour ranger ce dessin comme les autres au moment d'écrire
    return q


class Page:
    """Ce qu'on va écrire sur un dessin"""

    def __init__(self, f):
        self.f, self.pose, self.vides = f, [], []       # pose : [(contours, apparence, zone, pot_auto)]


def lit(B, M, debut=None):
    """Les couleurs du modèle M sur les zones B → ([zone du modèle ou None, est-ce elle ?, à vérifier ?], note, endroits perdus)"""
    out, _V, note, perdues = paires.couleurs(M.zones, B, M.teintes)
    for q in out:
        q[2] = bool(q[2] or q[0] is not None and M.doutes[q[0]])
    return out, note, perdues


def decoupe(B, M):
    """Un trou du trait a réuni deux couleurs du modèle : on le ferme"""
    V = paires.couleurs(M.zones, B, M.teintes)[1]
    q = {j: m for j in paires.meles(V, M.teintes) if (m := B.morceaux(j))}
    if q:
        B.coupe(q)


def colorie(context, o, c, f, pres, fiches):
    """Compare un dessin au dessin voisin, puis aux modèles → (Page, ce dessin comme Modele), ou (Page, None) s'il n'a aucun trait
    pres : le Modele d'à côté, ou None ; fiches : les modèles de départ"""
    page, s = Page(f), context.scene.ak_pot
    murs = bucket.walls(context, o, f, s.lines)
    if not murs:
        return page, None
    mains = aplats(o, c, f, False)
    B = feuille.Zones(murs, trou(context, [a[1] for a in mains]))
    if not B.nb:
        return page, None
    if pres is None:                                    # la fiche a plusieurs poses : la plus proche de ce dessin
        pres = min(fiches, key=lambda m: paires.couleurs(m.zones, B, m.teintes)[2]) if len(fiches) > 1 else fiches[0]
    toutes = [a[0] for a in mains]
    feuille.peinte(B, toutes)                           # peut ajouter une zone ouverte, peinte à la main
    decoupe(B, pres)
    vu = feuille.peinte(B, toutes)
    L = [(pres, *lit(B, pres))]
    L += sorted(((m, *lit(B, m)) for m in fiches if m is not pres), key=lambda q: q[2])[:1]
    ici, pris, debord = [], {a[2] for a in mains if a[2]}, s.grow / PX
    petit = paires.NET * B.aire.sum()
    for j in range(B.nb):
        if vu[j] >= 0:
            a = mains[vu[j]]
            ici.append((a[1], a[0], a[2] if (a[2] or 0) > 0 else None, False))
            continue
        ici.append(choisit(L, j, B, page, pris, debord, petit))
    for x, y in L[0][3]:                                # une couleur du modèle n'a pas trouvé sa zone
        if not any(a[2] in L[0][0].nums for a in mains if fill2d.inside((x, y), a[0])):
            page.vides.append((float(x), float(y)))
    return page, Modele(B, *(list(v) for v in zip(*ici)))


def choisit(L, j, B, page, pris, debord, petit):
    """La couleur de la zone j : celle du voisin s'il est sûr, sinon celle du modèle s'il l'est → (apparence, contours, zone, doute)"""
    vus = [(m, r[j]) for m, r, _n, _p in L if j < len(r)]
    if not vus:
        return None, None, None, True
    m, (i, vrai, doute) = next((q for q in vus if not q[1][2]), vus[0])
    look = None if i is None else m.looks[i]
    if look is None:
        if doute and B.aire[j] > petit:
            page.vides.append(B.coeur_de(j))
        return None, None, None, doute
    contours = B.contour(B.lab == j + 1, debord)
    if not contours:
        return None, None, None, True
    coeur = B.coeur_de(j)
    look = {**bucket.moved(look, m.contours[i], contours), bucket.SEED: (*coeur, max(B.ferme[j], 0.0) + 1e-4)}
    z = m.nums[i]
    bon = vrai and not doute and z is not None and z not in pris
    num = z if bon else -neuve(pris)
    pris.add(num)
    page.pose.append((contours, look, num, SUR if not doute else -z if vrai and z else SANS))
    return look, contours, z if vrai else None, doute


def neuve(pris):
    """Un numéro pour une zone qui ne concerne que ce dessin"""
    return max((-z for z in pris if z and z < 0), default=0) + 1


# ---------------------------------------------------------------- la suite entière
class Travail:
    """Un coloriage en cours : avance() dessin par dessin, puis ecrit() d'un coup"""

    def __init__(self, context, o, f, vises, fiche=None):
        """f : l'image du dessin modèle ; vises : les images à colorier ; fiche : un autre calque, déjà colorié, qui sert de modèle"""
        self.context, self.o, self.c = context, o, couleur.mate(o)
        self.S = couleur.signs(o)
        self.haut = max((abs(z) for x in (self.c.data.layers[0].frames if self.c else ()) for z in couleur.zones(x.drawing)), default=0)
        self.f, self.pages, self.jumeaux = f, [], {}
        if fiche is None:
            self.fiches = [m for m in [modele(context, o, f, self.numero, context.scene.ak_pot.lines)] if m]
        else:
            L = [m for k in sorted(anim2d.keys(fiche))[:POSES] if (m := modele(context, fiche, k, self.numero))]
            for m in L:                                 # ses numéros ne sont pas ceux de ce calque
                neufs = {n: self.numero() for n in dict.fromkeys(m.nums) if n is not None}
                m.nums = [neufs.get(n) for n in m.nums]
            self.fiches = commun(L)
        self.source = self.fiches[0].source if self.fiches and fiche is None else {}
        self.vises = [k for k in vises if self.S.get(k) and (fiche is not None or self.S[k] != self.S.get(f))]
        self.meme = [k for k in vises if fiche is None and k != f and self.S.get(k) and self.S[k] == self.S.get(f)]
        self.fiche = fiche

    def numero(self):
        self.haut += 1
        return self.haut

    def avance(self):
        """Un dessin à la fois : rend la part faite, de 0 à 1"""
        depart = self.fiches[0] if self.fiche is None else None
        n, vus = 0, {}
        ways = ([k for k in self.vises if k > self.f], [k for k in reversed(self.vises) if k < self.f]) if self.fiche is None else (self.vises, ())
        for way in ways:
            pres = depart
            for k in way:
                if self.S[k] in vus:                    # le même dessin, à une autre image
                    self.jumeaux[k] = vus[self.S[k]]
                else:
                    page, m = colorie(self.context, self.o, self.c, k, pres, self.fiches)
                    self.pages.append(page)
                    vus[self.S[k]], pres = k, m or pres
                n += 1
                yield n / max(len(self.vises), 1)

    def ecrit(self):
        """Pose tout sur le calque de couleur → (dessins coloriés, zones à vérifier)"""
        o, S = self.o, self.S
        c = couleur.mate(o)
        if c is None:
            c = couleur.create(self.context, o)
        couleur.timing(o, c, S)
        q, V = c.data.layers[0], vides(c)
        dessin = lambda k: next(x.drawing for x in q.frames if x.frame_number == k)
        self.range_modele(c, dessin)
        doutes = 0
        for p in self.pages:
            pose(c, p, S)
            V[S[p.f]] = p.vides
            doutes += len(p.vides) + sum(a < 0 for *_q, a in p.pose)
        for k, d in [*self.jumeaux.items(), *((k, self.f) for k in self.meme)]:
            kind = next(x.keyframe_type for x in q.frames if x.frame_number == k)
            liens.put(c, d, k)
            next(x for x in q.frames if x.frame_number == k).keyframe_type = kind
        couleur.keep(c, S)
        note_vides(c, {s: L for s, L in V.items() if s in S.values()})
        anim2d.touch(c)
        anim2d.touch(o)
        return len(self.pages) + len(self.jumeaux) + len(self.meme), doutes

    def range_modele(self, c, dessin):
        """Les couleurs du dessin modèle rejoignent le calque de couleur, avec le numéro qu'elles ont partout"""
        ote = {}
        for z, (contours, look, avant, _a, dr, rows) in self.source.values():
            if avant is None:                           # posé sur le calque de trait
                couleur.lay(dessin(self.f), contours, look, z)
                ote.setdefault(dr.as_pointer(), (dr, []))[1].extend(rows)
            else:
                mien = couleur.zones(dessin(self.f)).get(avant)
                if mien:
                    bucket.put(dessin(self.f), bucket.ZONE, mien, z)
                    bucket.put(dessin(self.f), bucket.AUTO, mien, 0)
        for dr, rows in ote.values():
            dr.remove_strokes(indices=sorted(rows))


def pose(c, page, S):
    """Écrit une page sur le calque de couleur, à la place de ce qui y avait été posé tout seul"""
    if any(S.get(k) != S[page.f] for k in liens.groups(c).get(page.f, ())):
        liens.free(c, [page.f])
    dr = bucket.shown(c.data.layers[0], page.f)
    auto = bucket.column(dr, bucket.AUTO)
    vieux = sorted(i for rows in couleur.zones(dr).values() if auto[rows[0]] for i in rows)
    if vieux:
        dr.remove_strokes(indices=vieux)
    if page.pose:
        traits_pose.add(dr, traits(page.pose, bucket.number(dr)))


def traits(L, gid):
    """Tous les aplats d'une page, écrits comme bucket.lay_down les écrirait un par un"""
    n = [len(contours) for contours, *_q in L]
    tours = [q for contours, *_q in L for q in contours]
    par = lambda v: np.repeat(np.array(v), n, axis=0)
    P = np.concatenate(tours) if tours else np.zeros((0, 2))
    a = {"position": ("FLOAT_VECTOR", "POINT", np.c_[P, np.zeros(len(P))]), "radius": ("FLOAT", "POINT", np.full((len(P), 1), .01)), "opacity": ("FLOAT", "POINT", np.ones((len(P), 1)))}
    colonne = lambda v: par(v).reshape(-1, 1)
    looks = [q[1] for q in L]
    a |= {"curve_type": ("INT8", "CURVE", np.ones((len(tours), 1))), "cyclic": ("BOOLEAN", "CURVE", np.ones((len(tours), 1), bool)), "hide_stroke": ("BOOLEAN", "CURVE", np.ones((len(tours), 1), bool)),
          "material_index": ("INT", "CURVE", np.full((len(tours), 1), paint.FILL)), "fill_id": ("INT", "CURVE", colonne(range(gid, gid + len(L)))), "fill_opacity": ("FLOAT", "CURVE", colonne([q["alpha"] for q in looks])),
          "fill_color": ("FLOAT_COLOR", "CURVE", par([q["color"] for q in looks])), bucket.ZONE: ("INT", "CURVE", colonne([q[2] for q in L])), bucket.AUTO: ("INT", "CURVE", colonne([q[3] for q in L]))}
    for name in (bucket.SEED, bucket.COL2, bucket.D0, bucket.D1):
        a[name] = bucket.KIND[name], "CURVE", par([q[name] for q in looks])
    for name in bucket.TEINTES:
        if any(q.get(name) for q in looks):
            a[name] = "INT", "CURVE", colonne([q.get(name) or 0 for q in looks])
    return {"sizes": [len(q) for q in tours], "attrs": a}


_pres = {}                                              # le dernier modèle lu : un trait qu'on retouche se compare toujours au même voisin


def suit(context, o, c, f, S, B):
    """Un dessin colorié tout seul vient de changer : il se recolorie d'après son voisin → vrai si c'est fait"""
    dr = bucket.shown(c.data.layers[0], f)
    auto = bucket.column(dr, bucket.AUTO) if dr is not None else np.zeros(0)
    if not ((auto != 0) & (auto <= SUR)).any():
        return False
    k = min((k for k in B if S.get(k) and k != f and couleur.zones(bucket.shown(c.data.layers[0], k))), key=lambda k: abs(k - f), default=None)
    if k is None:
        return False
    cle = c.name, k, S[k], tuple(bucket.shown(c.data.layers[0], k).strokes[r[0]].fill_color[:] for r in couleur.zones(bucket.shown(c.data.layers[0], k)).values())
    if cle not in _pres:
        _pres.clear()
        _pres[cle] = modele(context, o, k, None, context.scene.ak_pot.lines)
    if _pres[cle] is None:
        return False
    page, m = colorie(context, o, c, f, _pres[cle], [])
    if m is None or not page.pose:
        return False
    pose(c, page, S)
    note_vides(c, {**{s: L for s, L in vides(c).items() if s in S.values()}, S[f]: page.vides})
    return True


def commun(L):
    """Les poses d'une même fiche : la même couleur au même rang porte le même numéro d'une pose à l'autre"""
    if len(L) < 2:
        return L
    for m in L[1:]:
        out, *_r = paires.couleurs(L[0].zones, m.zones, L[0].teintes)
        pris = set()
        for j, (i, vrai, doute) in enumerate(out):
            n = L[0].nums[i] if vrai and not doute and i is not None else None
            if n is not None and m.teintes[j] == L[0].teintes[i] and n not in pris:
                pris.add(n)
                m.nums[j] = n
    return L


# ---------------------------------------------------------------- ce qui reste à vérifier
def vides(c):
    return {int(k): v for k, v in json.loads(c.data.get(VIDES, "{}")).items()}


def note_vides(c, V):
    V = {str(k): [[round(x, 4), round(y, 4)] for x, y in L] for k, L in V.items() if L}
    if V:
        c.data[VIDES] = json.dumps(V)
    elif VIDES in c.data:
        del c.data[VIDES]


def doutes(c, f, V=None, B=None):
    """Les endroits à vérifier sur le dessin de l'image clé f : [(x, y, coloriée ?)]"""
    dr = bucket.shown(c.data.layers[0], f)
    if dr is None:
        return []
    auto, seed = bucket.column(dr, bucket.AUTO), bucket.raw(dr, bucket.SEED)
    out, vus = [], set()
    for i in np.flatnonzero(auto < 0) if seed is not None else ():
        g = dr.strokes[int(i)].fill_id
        if g not in vus:
            vus.add(g)
            out.append((float(seed[i][0]), float(seed[i][1]), True))
    seuls = (vides(c) if V is None else V).get((couleur.book(c) if B is None else B).get(f), ())
    if seuls:
        Z = [bucket.outline(dr, r) for r in couleur.zones(dr).values() if auto[r[0]] in (0, couleur.VENU)]       # réglé dès qu'on y a versé une couleur soi-même
        out += [(x, y, False) for x, y in seuls if not any(fill2d.inside((x, y), q) for q in Z)]
    return out


def tous_doutes(c):
    """{image clé: combien}, chaque dessin une fois"""
    V, B, vus, out = vides(c), couleur.book(c), set(), {}
    for x in c.data.layers[0].frames:
        p = x.drawing.as_pointer() if x.drawing else None
        if p and p not in vus:
            vus.add(p)
            n = len(doutes(c, x.frame_number, V, B))
            if n:
                out[x.frame_number] = n
    return out


def valide(c, frames):
    """Ces dessins sont bons : ce qui était douteux devient une zone comme les autres"""
    V, B = vides(c), couleur.book(c)
    for f in frames:
        dr = bucket.shown(c.data.layers[0], f)
        if dr is None:
            continue
        V.pop(B.get(f), None)
        for z, rows in couleur.zones(dr).items():
            a = int(bucket.column(dr, bucket.AUTO)[rows[0]])
            if a < 0:
                if a != SANS and -a not in couleur.zones(dr):
                    bucket.put(dr, bucket.ZONE, rows, -a)
                bucket.put(dr, bucket.AUTO, rows, SUR)
    note_vides(c, V)
    anim2d.touch(c)


def calque(o):
    """Le calque de trait et son calque de couleur, d'où qu'on parte"""
    if not anim2d.drawn(o):
        return None, None
    o = couleur.line_of(o) or o
    return o, couleur.mate(o)


def colorie_tout(context, o, f, vises, fiche=None):
    """D'une traite, sans fenêtre → (dessins, zones à vérifier), ou None si le modèle n'est pas colorié"""
    t = Travail(context, o, f, vises, fiche)
    if not t.fiches:
        return None
    for _part in t.avance():
        pass
    return t.ecrit()


def fiche_ok(_self, x):
    """Ce qui peut servir de fiche couleur : un calque de dessin, pas un calque de couleur"""
    return anim2d.drawn(x) and couleur.FLAG not in x and bool(x.users_scene) and x != calque(bpy.context.object)[0]


def register():
    couleur.recolorie.append(suit)


def unregister():
    couleur.recolorie.clear()
    _pres.clear()
