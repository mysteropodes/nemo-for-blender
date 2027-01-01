"""Un texte animé lettre par lettre : Blender écrit ses lettres une fois, puis elles bougent ici.
Tant que la compo est ouverte, le calque ne montre à Blender que des mots sans remplissage : il ne garde que ses clés et ses réglages, et ne recalcule plus rien. Tout revient à la fermeture.
Les calculs sont ceux des nœuds « Animateur » du kit (nemo_kit/text_range.py) ; ils se comparent à Blender à l'ouverture, et au moindre écart le calque garde l'ancienne lecture."""
import re
import numpy as np
import bpy
from . import lit_formes, refus_2d as refus

TEXTES, ANIMATEUR, FIN = {"Nemo Kit – Texte t2", "Nemo Kit – Texte coupé t2"}, "Nemo Kit – Animateur t2", "Nemo Kit – Lettres t2"
OPACITE, TEINTE = "ak_lettre", "ak_lcoul"
JUSTE = 2e-4                                            # écart permis avec Blender, en unités de la scène : un cinquantième de point


def _hasard(graine, n):
    """Le tirage de Blender pour ce nombre entier (le mélange de Bob Jenkins, « lookup3 ») → 0 à 1"""
    a, b, c = (np.full(len(n), 0xDEADBEEF + 8 + 13 & 0xFFFFFFFF, np.uint32) for _i in range(3))
    tourne = lambda x, k: x << np.uint32(k) | x >> np.uint32(32 - k)
    a, b = a + np.uint32(graine & 0xFFFFFFFF), b + n.astype(np.int64).astype(np.uint32)
    c = (c ^ b) - tourne(b, 14)
    a = (a ^ c) - tourne(c, 11)
    b = (b ^ a) - tourne(a, 25)
    c = (c ^ b) - tourne(b, 16)
    a = (a ^ c) - tourne(c, 4)
    b = (b ^ a) - tourne(a, 14)
    c = (c ^ b) - tourne(b, 24)
    return c / 0xFFFFFFFF


def _part(v, unite, rangs):
    """De combien l'animateur agit sur chaque lettre. v : ses réglages ; unite : le numéro de la lettre, du mot ou de la ligne"""
    n = unite.max() + 1
    ou = _hasard(v["Graine"], unite) * (n - 1) if v["Mélanger"] else unite.astype(float)
    a, b = ((v[k] + v["Décalage"]) / 100 * n for k in ("Début", "Fin"))
    bas, haut = min(a, b), max(a, b)
    x = np.clip((ou + .5 - bas) / max(haut - bas, 1e-4), 0, 1)
    d = x * 2 - 1
    w = (lambda: np.clip(np.minimum(ou + 1, haut) - np.maximum(ou, bas), 0, 1), lambda: x, lambda: 1 - x, lambda: 1 - np.abs(d),
         lambda: np.sqrt(np.maximum(1 - d * d, 0)), lambda: (1 + np.cos(d * np.pi)) / 2)[v["Forme"]]()
    w2, w3 = w * w, w * w * w
    w = (1 - v["Lissage bas"] / 100) * (w3 - 2 * w2 + w) + (1 - v["Lissage haut"] / 100) * (w3 - w2) + 3 * w2 - 2 * w3
    return w * v["Quantité"] / 100


def _pousse(v, w, ligne):
    """L'approche : chaque lettre pousse les suivantes de sa ligne, selon l'alignement du texte"""
    out = np.zeros(len(w))
    if v["Approche"]:
        for k in np.unique(ligne):
            ici = ligne == k
            q = v["Approche"] / 100 * w[ici]
            avant = np.cumsum(q) - q
            out[ici] = avant - (avant.max() + avant.min()) * v["Ancrage"]
    return out


def anime(v, lettres, A, t, pivot, opacite, teinte):
    """Un animateur, par-dessus ce qui précède. A (n, 2, 2) et t (n, 2) : la place de chaque lettre ; lettres : (numéros, mots, lignes)"""
    unite = lettres[v["Selon"]]
    w = _part(v, unite, lettres[0])
    c = pivot.copy()
    if v["Selon"] > 0:                                  # un mot ou une ligne tourne et grandit autour de son propre milieu
        for k in np.unique(unite):
            c[unite == k] = pivot[unite == k].mean(0)
    s, a = 1 + (v["Échelle"] / 100 - 1) * w, -np.radians(v["Rotation"]) * w
    d = np.stack([v["Position X"] / 100 * w + _pousse(v, w, lettres[2]), -v["Position Y"] / 100 * w], 1)
    R = np.stack([np.stack([np.cos(a), -np.sin(a)], 1), np.stack([np.sin(a), np.cos(a)], 1)], 1) * s[:, None, None]
    va = lambda p: c + np.einsum("nij,nj->ni", R, p - c) + d
    opacite = opacite * np.clip(1 + (v["Opacité"] / 100 - 1) * w, 0, 1)
    if v["Colorer"]:
        k = np.clip(w, 0, 1)[:, None]
        teinte = teinte * (1 - k) + np.array([*v["Couleur"][:3], 1.0]) * k
    return R @ A, va(t), va(pivot), opacite, teinte


def _entrees(m):
    return {it.name: getattr(m.properties.inputs, it.identifier) for it in m.node_group.interface.items_tree if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.name != "Géométrie"}


def convient(o):
    """Ses effets sont-ils ceux d'un texte animé, et rien d'autre ? → (celui qui écrit, les animateurs, celui qui remplit) ou None"""
    if o.type != "FONT" or refus.kit("lettres").on(o) or refus.courbes(o.data) or o.mode != "OBJECT":
        return None
    M = [m for m in o.modifiers if m.show_viewport]
    noms = [m.node_group.name if m.type == "NODES" and m.node_group else "" for m in M]
    if len(M) < 3 or noms[0] not in TEXTES or noms[-1] != FIN or set(noms[1:-1]) != {ANIMATEUR}:
        return None
    if any("show_viewport" in c or c.startswith((f'modifiers["{M[0].name}"]', f'modifiers["{M[-1].name}"]')) for c in refus.courbes(o)):
        return None
    if any(_entrees(m)["Trembler"].value for m in M[1:-1]):         # le tremblé suit un bruit de Blender
        return None
    mat = _entrees(M[-1])["Matière"].value
    if mat is None or lit_formes._images(mat) or lit_formes._lus(mat) - {OPACITE, TEINTE} or lit_formes._lus(mat, "INSTANCER"):
        return None
    return M[0], M[1:-1], M[-1]


LISENT = re.compile(r"sourceRect")                       # une expression qui mesure un texte


def _regarde(objets):
    """Ceux de ces textes que rien d'autre ne lit : ni une expression, ni un effet, ni une contrainte d'un autre objet"""
    if any(LISENT.search(str(v.to_dict() if hasattr(v, "to_dict") else v)) for o in bpy.data.objects if (v := o.get("ak_exprs"))):
        return []
    U = bpy.data.user_map(subset=objets)
    return [o for o in objets if all(isinstance(u, (bpy.types.Scene, bpy.types.Collection)) or u == o or isinstance(u, bpy.types.Object) and u.parent == o and not _vise(u, o) for u in U[o])]


def _vise(u, o):
    """u, attaché à ce texte, s'en sert-il encore autrement ?"""
    P = [*(c for c in u.constraints if getattr(c, "target", None) == o), *(m for m in u.modifiers if m.type != "NODES" and getattr(m, "object", None) == o)]
    return bool(P) or any(e.value == o for m in u.modifiers if m.type == "NODES" and m.node_group for e in _entrees(m).values() if hasattr(e, "value"))


class Lettres:
    """Un texte animé, dont Blender ne calcule plus les lettres jusqu'à ferme()"""

    def __init__(self, o, M):
        self.o, (self.texte, self.animateurs, self.fin) = o, M
        self.matiere, self.eteints = _entrees(self.fin)["Matière"].value, []
        self.reglages = [_entrees(m) for m in self.animateurs]
        self.vrai, self.donnees, self.leger = self._sommets(), None, None
        self.avant = self.derniers = None

    # ---------------------------------------------------------------- à l'ouverture
    def _sommets(self):
        """La surface que Blender calcule en ce moment → (points, numéro de lettre, opacité, teinte)"""
        e = self.o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = e.to_mesh()
        try:
            lu = lit_formes._Lu(m) if m is not None and len(m.polygons) else None
            if lu is None or any(lu.attribut(n)[1] != "POINT" for n in ("ak_l0", OPACITE, TEINTE)) or np.ptp(lu.xyz[:, 2]) != 0:
                return None
            return lu, lu.attribut("ak_l0")[0][:, 0].astype(int), lu.attribut(OPACITE)[0][:, 0], lu.attribut(TEINTE)[0]
        finally:
            e.to_mesh_clear()

    def eteint(self, *M):
        for m in M:
            m.show_viewport = False
            self.eteints.append(m.name)

    def rallume(self, m):
        m.show_viewport = True
        self.eteints.remove(m.name)

    def copies(self):
        """Les lettres au repos, espaces compris, une par une"""
        g = self.o.evaluated_get(bpy.context.evaluated_depsgraph_get()).evaluated_geometry()       # à garder : les copies meurent avec elle
        n = g.instances_pointcloud()
        v = {k: lit_formes.valeurs(n.attributes[k]) for k in ("ak_l0", "ak_l1", "ak_l2", "ak_piv")}
        self.lettres = [v[k][:, 0].astype(int) for k in ("ak_l0", "ak_l1", "ak_l2")]
        self.pivot = v["ak_piv"][:, :2].astype(float)

    def repos(self):
        """Leurs contours au repos, et la comparaison avec ce que Blender montrait → vrai si tout concorde"""
        q = self._sommets()
        if q is None or self.vrai is None or not np.array_equal(self.lettres[0], np.arange(len(self.pivot))):
            return False
        lu, qui, _a, _c = q
        xy, taille = lu.xyz[:, :2].astype(float), np.diff(lu.debut, append=lu.nl)
        aretes, de = lit_formes._aretes(xy, lu.bouts, lu.debut, taille), qui[lu.bouts[lu.debut]]
        L = [(k, *lit_formes.contours(xy, aretes, de == k)) for k in np.unique(de)]
        self.tailles, self.points = np.concatenate([t for _k, t, _p in L]), np.concatenate([p for _k, _t, p in L]).astype(float)
        self.cote = self.points.T.copy()
        self.de = np.concatenate([np.full(len(t), k) for k, t, _p in L])           # la lettre de chaque contour
        self.z = float(lu.xyz[0, 2])
        A, t, opacite, teinte = self._places(self._valeurs())
        la, qv, av, cv = self.vrai
        self.vrai = None
        if len(la.xyz) != len(xy) or not np.array_equal(qv, qui):
            return False
        ecarts = np.einsum("nij,nj->ni", A[qui], xy) + t[qui] - la.xyz[:, :2], opacite[qui] - av, teinte[qui] - cv
        return all(np.abs(e).max() < JUSTE for e in ecarts)

    def allege(self):
        """Blender n'a plus qu'un texte sans remplissage. Il garde ses mots : le nom du calque et les expressions en dépendent"""
        self.eteint(self.texte, self.fin)
        self.donnees, self.leger = self.o.data, self.o.data.copy()
        self.leger.fill_mode, self.leger.resolution_u = "NONE", 1
        self.o.data = self.leger

    def ferme(self):
        if self.leger:
            self.o.data = self.donnees
            bpy.data.curves.remove(self.leger)
            self.leger = None
        for n in self.eteints:
            self.o.modifiers[n].show_viewport = True
        self.eteints = []

    # ---------------------------------------------------------------- à chaque image
    def _valeurs(self):
        return [{k: tuple(v) if hasattr(v := e.value, "__len__") else v for k, e in L.items()} for L in self.reglages]

    def _places(self, V):
        n = len(self.pivot)
        q = np.repeat(np.eye(2)[None], n, 0), np.zeros((n, 2)), self.pivot, np.ones(n), np.zeros((n, 4))
        for v in V:
            q = anime(v, self.lettres, *q)
        return q[0], q[1], q[3], q[4]

    def _ranges(self, points, groupe):
        """Les contours qui se voient, groupe par groupe → [(groupe, tailles, points)]"""
        if not len(self.tailles):
            return []
        grand, debut = lit_formes.grands(self.tailles, points)
        g = groupe[self.de]
        if grand.all() and (g == g[0]).all():
            return [(int(g[0]), self.tailles, points)]
        ordre = np.flatnonzero(grand)
        ordre = ordre[np.argsort(g[ordre], kind="stable")]
        g, tailles = g[ordre], self.tailles[ordre]
        depart = np.r_[0, np.cumsum(tailles, dtype=np.intp)]             # où commence chaque contour, une fois rangé
        rang = np.repeat(debut[ordre] - depart[:-1], tailles) + np.arange(depart[-1])
        p, neuf = points[rang], np.flatnonzero(np.diff(g, prepend=-1))
        return [(int(g[a]), tailles[a:b], p[depart[a]:depart[b]]) for a, b in zip(neuf, [*neuf[1:], len(g)])]

    def morceaux(self):
        """Comme lit_formes.morceaux ; la même liste tant que rien ne bouge"""
        V = self._valeurs()
        if V == self.avant:
            return self.derniers
        A, t, opacite, teinte = self._places(V)
        de = np.repeat(self.de, self.tailles)
        points = np.empty(self.points.shape, np.float32)
        for c, (a, b) in enumerate(A.transpose(1, 2, 0)):                       # colonne par colonne, comme plus bas
            points[:, c] = a[de] * self.cote[0] + b[de] * self.cote[1] + t[:, c][de]
        lus = {n: np.round(v.astype(np.float32) * 1024) / 1024 for n, v in ((TEINTE, teinte), (OPACITE, opacite[:, None])) if n in lit_formes._lus(self.matiere)}
        noms, la = sorted(lus), np.unique(self.de)
        tout = np.concatenate([lus[n] for n in noms], 1) if lus else np.zeros((len(A), 1), np.float32)
        la_tout, groupe = tout[la], np.zeros(len(A), int)
        if (la_tout == la_tout[0]).all():               # le plus souvent, toutes les lettres ont la même couleur
            tete = la_tout[:1]
        else:
            tete, rang = np.unique(la_tout, axis=0, return_inverse=True)
            groupe[la] = rang.ravel()
        if len(points):
            x, y = points[:, 0], points[:, 1]           # cinq fois plus vite que les deux ensemble
            cadre = tuple(float(v) for v in (x.min(), y.min(), x.max(), y.max()))
        out = []
        for k, tailles, p in self._ranges(points, groupe):
            lettre = la[groupe[la] == k][0]
            vu = {n: float(lus[n][lettre, 0]) if lus[n].shape[1] == 1 else lus[n][lettre].astype(float) for n in noms}
            out.append(lit_formes.Morceau(self.matiere, tailles, p, self.z, cadre, None, vu))
        self.avant, self.derniers = V, out
        return out


def prends(objets):
    """Prend en charge ceux de ces calques qui s'y prêtent → {calque: Lettres}, à fermer. Ils doivent être visibles pour Blender"""
    T = {o: M for o in objets if (M := convient(o))}
    T = {o: Lettres(o, T[o]) for o in _regarde(list(T))} if T else T
    if not T:
        return T
    try:
        for x in T.values():
            x.eteint(*x.animateurs, x.fin)
        bpy.context.view_layer.update()
        for x in T.values():
            x.copies()
            x.rallume(x.fin)
        bpy.context.view_layer.update()
        for o, x in list(T.items()):
            if x.repos():
                x.allege()
            else:
                x.ferme()
                del T[o]
        bpy.context.view_layer.update()
    except BaseException:
        for x in T.values():
            x.ferme()
        raise
    return T
