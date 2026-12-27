"""Travailler à plusieurs : les commentaires entre les machines. Ceux de qui n'est invité qu'à commenter attendent à part, réunis, et ne se rangent que de temps en temps : écrire sans arrêt ne fige pas l'hôte.
Vers chaque personne on ne retient que les numéros à redire ; elle reçoit leur dernier état quand elle a lu ce qui était déjà parti."""
import json
import time
from . import partage_colis as colis, partage_fil, remarques, remarques_compo

AVIS, AVIS_TOUS = 2 ** 23, 2 ** 26                      # octets de commentaires en attente : d'une personne qui ne fait que commenter, et de toutes ensemble
ECRITS, PAQUET = 4 * 2 ** 20, 4 * 2 ** 20               # octets : tout ce qu'ajoutent pendant un partage ceux qui ne font que commenter ; des commentaires, dans un seul message
DEBIT, REPOS = 2 * 2 ** 20, 10                          # octets de commentaires par seconde vers une même personne ; un rangement d'une seconde laisse ensuite dix secondes à Blender


def recu(s, n, m, droit):
    """Des commentaires, dans leur forme et avec le nom de qui parle : il sera peut-être parti quand on les rangera → le message à ranger, None s'il attend à part"""
    if not isinstance(m["L"], list):
        raise ValueError("commentaires illisibles")
    L = [r for r in map(remarques.propre, m["L"][:2000]) if r]
    m = {"t": "rem", "c": m["c"], "L": L, "nom": s.gens[n]["nom"] if s.hote else ""}
    if not s.hote or droit == "modifier":
        return m
    q = s.avis.get((n, m["c"]))
    if q:
        m["L"] = remarques.reunis(q["L"], L)
    m["poids"] = len(json.dumps(m["L"])) + 200          # une compo inventée prend de la place aussi
    autres = {k: x["poids"] for k, x in s.avis.items() if k != (n, m["c"])}
    if sum(p for k, p in autres.items() if k[0] == n) + m["poids"] > AVIS or sum(autres.values()) + m["poids"] > AVIS_TOUS:
        refus(s, n, m["c"])
    else:
        s.avis[n, m["c"]] = m
    return None


def refus(s, n, c):
    """Il le sait : son commentaire est resté chez lui"""
    s.envoie({"t": "ok", "c": c, "v": {}, "refus": True}, a=n)


def tour(s):
    """À chaque passage, quand le projet peut être touché : range ce qui attend, puis redit à chacun ce qu'il n'a pas encore"""
    t = time.monotonic()
    if s.avis and t > s.avis_apres:
        n, c = k = next(iter(s.avis))
        range_(s, n, s.avis.pop(k), "commenter")
        s.avis_apres = time.monotonic() + max(.2, (time.monotonic() - t) * REPOS)
    for n, D in list(s.a_dire.items()):
        if n not in s.gens:
            del s.a_dire[n]
        elif D and t > s.dits.get(n, 0) and not s.fil.retard(n):
            _dit(s, n, D)


def _dit(s, n, D):
    """Un seul message, pris dans une seule compo ; la suite au passage d'après"""
    c = next((c for c, _i in D if c in s.etat.compos), None)
    if c is None:
        return D.clear()
    q = colis.compos().get(c)
    ici = {r["id"]: r for r in remarques_compo.de(q)} if q else {}
    lot, poids = [], 0
    for k in [k for k in D if k[0] == c]:
        r = ici.get(k[1])
        p = len(json.dumps(r)) + 2 if r else 0
        if lot and (poids + p > PAQUET or len(lot) >= 2000):
            break
        del D[k]
        if p > PAQUET:
            _trop(s, r)
        elif r:
            lot.append(r)
            poids += p
    if lot:
        s.dits[n] = time.monotonic() + poids / DEBIT
        s.envoie({"t": "rem", "c": c, "L": lot}, a=n)
    return None


def _trop(s, r):
    s.dit = f"Trop gros pour être partagé : {r['texte'][:40] or 'Commentaire'}"


def range_(s, n, m, droit):
    q, L = colis.compos().get(m["c"]), m["L"]
    if q is None:
        return
    refuses = []
    if s.hote and droit != "modifier":
        ici = {r["id"]: r for r in remarques_compo.de(q)}
        plein = len(ici) > 4000                         # il en reste pour les autres
        siennes, recus, L = s.siennes.setdefault(n, {}), {x["id"]: x for x in L}, []      # le même deux fois : une seule réponse
        for x in recus.values():
            avant = sum(siennes.values())
            r = None if plein and x["id"] not in ici else remarques.admet(ici.get(x["id"]), x, siennes, m["nom"], min(remarques.PLACE, avant + ECRITS - s.ecrits), m["c"])
            s.ecrits += sum(siennes.values()) - avant
            if r is None:
                refuses.append(x["id"])
            elif r is not ici.get(x["id"]):             # sinon rien de neuf : rien à redire
                L.append(r)
    if L:
        remarques_compo.ecrit(q, remarques.reunis(remarques_compo.de(q), L), False)
        if s.hote:
            dit(s, m["c"], L, n)
    if refuses:
        s.dit = f"{m['nom']} : un commentaire a été refusé"
        refus(s, n, m["c"])
        _note(s, n, m["c"], refuses)                    # il revoit ceux d'ici tels qu'ils sont


def _note(s, n, c, I):
    s.a_dire.setdefault(n, {}).update(dict.fromkeys((c, i) for i in I))


def dit(s, c, L, sauf=None):
    """Des commentaires ont changé ici. L'hôte note à qui les redire ; un invité les envoie, en paquets que l'hôte accepte"""
    if s.hote:
        for n in s.gens:
            if n and n != sauf:
                _note(s, n, c, [r["id"] for r in L])
        return
    commente = s.role != "modifier"
    gros, lot, poids = partage_fil.PETIT - 2000 if commente else PAQUET, [], 0
    for r in L:
        if commente and remarques.octets(r) > gros and r["auteur"] != s.nom:
            r = {**r, "traits": []}                     # d'une remarque d'un autre, l'hôte ne prend que la coche et les réponses
        t = len(json.dumps(r)) + 2
        if t > gros:
            _trop(s, r)
            continue
        if lot and (poids + t > gros or len(lot) >= 2000):
            s.envoie({"t": "rem", "c": c, "L": lot})
            lot, poids = [], 0
        lot.append(r)
        poids += t
    if lot:
        s.envoie({"t": "rem", "c": c, "L": lot})
