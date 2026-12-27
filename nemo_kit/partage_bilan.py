"""Travailler à plusieurs : au calme, l'hôte dit où en est chaque compo, et chacun vérifie qu'il a la même.
Les messages suffisent presque toujours. Quand trois personnes déplacent, effacent et rangent les mêmes calques à la même seconde, il arrive que deux machines ne finissent pas dans le même ordre : ici, tout se remet d'accord."""
import hashlib
import time
import bpy
from . import comp_empreinte, partage_colis as colis, partage_empreinte as E

CALME, ENCORE, ATTENTE = 2.0, 20.0, 30.0                # secondes : après le dernier changement, avant de le redire une fois, avant de ne plus attendre une réponse


def bouge(s):
    """Quelque chose vient de changer dans le projet commun"""
    s.bilan, s.bilans = time.monotonic() + CALME, 2


def place(o):
    """Où est ce calque, et d'où il part : un dossier rangé pendant qu'on le déplace ne donne pas toujours le même repère partout. Ce que des clés commandent n'en est pas"""
    live = comp_empreinte._alive(o)
    v = [[round(x, 3) + 0.0 for x in getattr(o, p)] for p in comp_empreinte.MOVES if p not in live]
    return hashlib.md5(repr((v, [round(x, 3) + 0.0 for r in o.matrix_parent_inverse for x in r])).encode()).hexdigest()[:8]


def dit(s):
    """L'hôte, au calme : le rangement et les versions de chaque compo"""
    t = time.monotonic()
    if not s.bilans or t < s.bilan or len(s.gens) < 2:
        return
    s.bilan, s.bilans = t + ENCORE, s.bilans - 1
    for u, k in colis.compos().items():
        c = s.etat.compos.get(u)
        if c is not None:
            s.envoie({"t": "bilan", "c": u, "de": c.auteur_arbre, "v": {i: f.version for i, f in c.fiches.items()}, "arbre": colis.feuille(k), "reg": E.reglages(k), "de_reg": c.auteur_reglages, "noms": {i: o.name for i, o in E.suivis(k).items()}, "place": {i: place(o) for i, o in E.suivis(k).items()}})


def _encore(s, u, v):
    """La même chose ne se redemande que deux fois : si elle ne vient pas, elle ne viendra pas"""
    s.redemandes[u, v] = n = s.redemandes.get((u, v), 0) + 1
    return n < 3


def compare(s, m):
    """Un invité : ce qui manque ou date se redemande ; ce que l'hôte n'a pas lui est redit ; l'ordre se reprend"""
    if s.etat is None or s.envois and time.monotonic() - s.envoye < ATTENTE:
        return                                          # l'hôte n'a pas encore vu ce qui vient de partir d'ici : il fera un autre bilan
    s.envois = 0
    k, c, V = colis.compos().get(m["c"]), s.etat.compos.get(m["c"]), m["v"]
    if k is None or c is None:
        return s.envoie({"t": "redis", "c": m["c"], "neuve": True}) if _encore(s, m["c"], 0) else None
    S = E.suivis(k)
    L = [u for u, v in V.items() if u not in S or u not in c.fiches or c.fiches[u].version != v or c.fiches[u].perdu or place(S[u]) != m["place"].get(u)]
    L = [u for u in L if _encore(s, u, V[u])]
    trop = [u for u in c.fiches if u not in V and u not in s.redits] if s.role == "modifier" else ()
    for u in trop:                                      # jamais effacé d'ici : il repart comme un calque neuf, une fois
        s.redits.add(u)
        del c.fiches[u]
    if trop:
        s.etat.tout_sale = True
    if L:
        s.envoie({"t": "redis", "c": m["c"], **({"U": L} if len(L) <= 1000 else {})})        # beaucoup : toute la compo, une demande reste courte
    elif not trop:
        if colis.feuille(k) != m["arbre"]:
            s.fait(colis.pose, k, None, s.medias, {}, m["arbre"])
            c.arbre, c.auteur_arbre = colis.feuille(k), m["de"]
        if E.reglages(k) != m["reg"]:
            s.fait(colis.regle, k, m["reg"])
            c.reglages, c.auteur_reglages = E.reglages(k), m["de_reg"]
        s.fait(_nomme, S, c, m["noms"])
    return None


def _nomme(S, c, noms):
    """Deux calques qui ont échangé leurs noms : le premier prend le sien, l'autre aura le sien juste après"""
    L = {u: o for u, o in S.items() if o.name != noms.get(u, o.name)}
    for u, o in L.items():
        if colis.libre(noms[u], u) or bpy.data.objects[noms[u]].get(E.PART) in L:
            o.rename(noms[u], mode="ALWAYS")
    for u in L:
        if u in c.fiches:
            c.fiches[u].socle, c.fiches[u].tout = E.calque(S[u])
