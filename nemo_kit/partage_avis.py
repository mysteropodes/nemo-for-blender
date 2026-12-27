"""Travailler à plusieurs : les commentaires entre les machines. Ceux de qui n'est invité qu'à commenter attendent à part, réunis, et ne se rangent que de temps en temps : écrire sans arrêt ne fige pas l'hôte.
Vers chaque personne on ne retient que les numéros à redire ; elle reçoit leur dernier état quand elle a lu ce qui était déjà parti."""
import json
import time
from . import partage_colis as colis, partage_fil, remarques, remarques_compo

AVIS, AVIS_TOUS = 2 ** 23, 2 ** 26                      # octets de commentaires en attente : d'une personne qui ne fait que commenter, et de toutes ensemble
ECRITS, PAQUET = 4 * 2 ** 20, 4 * 2 ** 20               # octets : tout ce qu'ajoutent pendant un partage ceux qui ne font que commenter ; des commentaires, dans un seul message
DEBIT, REPOS, COUT = 2 * 2 ** 20, 10, .5                          # octets de commentaires par seconde vers une même personne ; un rangement d'une seconde laisse ensuite dix secondes à Blender


def recu(s, n, m, droit):
    """Des commentaires, dans leur forme et avec le nom de qui parle : il sera peut-être parti quand on les rangera → le message à ranger, None s'il attend à part"""
    if not isinstance(m["L"], list):
        raise ValueError("commentaires illisibles")
    L = [r for r in map(remarques.propre, m["L"][:2000]) if r]
    if not s.hote or droit == "modifier":
        return {"t": "rem", "c": m["c"], "L": L, "nom": s.gens[n]["nom"] if s.hote else "", "tel": [] if s.hote else [str(i) for i in m.get("tel", ())[:2000]]}
    if L and m["c"] in s.etat.compos:                   # une compo inventée ne prend pas la place d'une vraie
        if s.couts.get(n, 0) > COUT:                    # réunir sans fin ses petits messages ferait attendre les autres
            refus(s, n, m["c"])
            return None
        t = time.monotonic()
        k = n, m["c"]
        q = s.avis.get(k) or {"nom": s.gens[n]["nom"], "L": {}, "poids": 0}
        s.avis[k] = q
        if not all([_attend(s, n, q, r) for r in {r["id"]: r for r in L}.values()]):
            refus(s, n, m["c"])
        if not q["L"]:
            del s.avis[k]
        s.couts[n] = s.couts.get(n, 0) + time.monotonic() - t
    return None


def _attend(s, n, q, r):
    """Le commentaire rejoint ceux qui attendent. Seul ce qui arrive est réuni et pesé : un petit message ne coûte jamais le prix des autres → faux s'il n'y a plus de place"""
    vieux, avant, fois = q["L"].get(r["id"], (None, 0, 0))
    plus = remarques.octets(r)
    if avant + plus > 2 * remarques.UN or sum(x["poids"] for k, x in s.avis.items() if k[0] == n) + plus > AVIS or sum(x["poids"] for x in s.avis.values()) + plus > AVIS_TOUS:
        return False
    if vieux:
        r = remarques.reunit(vieux, r)
        plus = remarques.octets(r) - avant
    q["L"][r["id"]] = r, avant + plus, fois + 1
    q["poids"] += plus
    return True


def refus(s, n, c):
    """Il le sait : son commentaire est resté chez lui"""
    s.envoie({"t": "ok", "c": c, "v": {}, "refus": True}, a=n)


def tour(s):
    """À chaque passage, quand le projet peut être touché : range ce qui attend, puis redit à chacun ce qu'il n'a pas encore"""
    t = time.monotonic()
    if s.avis and t > s.avis_apres:
        n, c = k = min(s.avis, key=lambda k: s.servis.get(k[0], 0))        # chacun son tour
        q = s.avis.pop(k)
        range_(s, n, {"c": c, "nom": q["nom"], "L": [x[0] for x in q["L"].values()], "fois": {i: x[2] for i, x in q["L"].items()}}, "commenter")
        s.servis[n] = time.monotonic()
        s.couts.pop(n, None)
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
    lot, tel, poids = [], [], 0
    for k in [k for k in D if k[0] == c]:
        r = ici.get(k[1])
        p = len(json.dumps(r)) + 2 if r else 0
        if lot and (poids + p > PAQUET or len(lot) >= 2000):
            break
        if D.pop(k):
            tel.append(k[1])
        if p > PAQUET:
            _trop(s, r)
        elif r:
            lot.append(r)
            poids += p
    if lot:
        s.dits[n] = time.monotonic() + poids / DEBIT
        s.envoie({"t": "rem", "c": c, "L": lot, "tel": tel}, a=n)
    return None


def _trop(s, r):
    s.dit = f"Trop gros pour être partagé : {r['texte'][:40] or 'Commentaire'}"


def range_(s, n, m, droit):
    """fois : combien de messages ont été réunis pour chaque commentaire. tel : ceux que l'hôte rend tels quels, même si la version d'ici se croit plus récente"""
    q, L = colis.compos().get(m["c"]), m["L"]
    if q is None:
        return
    refuses, rendre = [], []
    if s.hote and droit != "modifier":
        ici = {r["id"]: r for r in remarques_compo.de(q)}
        plein = len(ici) > 4000                         # il en reste pour les autres
        siennes, recus, L = s.siennes.setdefault(s.jetons.get(n, n), {}), {x["id"]: x for x in L}, []      # le même deux fois : une seule réponse
        for x in recus.values():
            avant = sum(siennes.values())
            r = None if plein and x["id"] not in ici else remarques.admet(ici.get(x["id"]), x, siennes, m["nom"], min(remarques.PLACE, avant + ECRITS - s.ecrits), m["c"], m.get("fois", {}).get(x["id"], 1))
            s.ecrits += sum(siennes.values()) - avant
            if r is None:
                refuses.append(x["id"])
            elif r is not ici.get(x["id"]):             # sinon rien de neuf : rien à redire
                L.append(r)
            if (r or x["id"] in ici) and ((r or ici[x["id"]]) != x or (n, m["c"], x["id"]) in s.rendus):      # chez lui, il n'est pas comme ici ; et la suite a pu partir avant qu'il le sache
                s.rendus.add((n, m["c"], x["id"]))
                rendre.append(x["id"])
    tel = set(m.get("tel", ()))
    if tel:
        remarques_compo.ecrit(q, remarques.range_([*(r for r in remarques_compo.de(q) if r["id"] not in tel), *(r for r in L if r["id"] in tel)]), False)
        L = [r for r in L if r["id"] not in tel]
    if L:
        remarques_compo.ecrit(q, remarques.reunis(remarques_compo.de(q), L), False)
        if s.hote:
            dit(s, m["c"], L, n)
    if refuses:
        s.dit = f"{m['nom']} : un commentaire a été refusé"
        refus(s, n, m["c"])
    _note(s, n, m["c"], rendre, True)


def _note(s, n, c, I, tel=False):
    D = s.a_dire.setdefault(n, {})
    for i in I:
        D[c, i] = tel or D.get((c, i), False)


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
