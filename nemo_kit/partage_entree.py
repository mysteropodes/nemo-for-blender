"""Travailler à plusieurs : la porte. Avoir l'invitation ne suffit pas pour entrer : la personne frappe, l'hôte voit son nom et un numéro, et accepte ou refuse. Avant cela elle ne reçoit rien du projet, et rien de ce qu'elle dit n'est gardé.
Le numéro s'affiche des deux côtés. Il dépend de la liaison elle-même et d'un tirage de chacun, l'invité s'engageant sur le sien avant de voir l'autre (partage_code.py) : quelqu'un qui se glisserait entre les deux, même avec l'invitation, n'a qu'une chance sur dix mille d'afficher le même.
Une fois accepté, on reçoit un laissez-passer pour revenir après une coupure. Il ne se montre jamais : on prouve qu'on l'a. Un seul à la fois peut s'en servir."""
import hmac
import os
import re
import time
import unicodedata
import uuid
from . import partage_code

PLACES, CHEZ, PATIENTE = 8, 3, 300                      # à la porte en même temps, pour chaque rôle ; depuis une même adresse ; secondes avant de renvoyer qui n'a pas eu de réponse
PASSES = {}                                             # chez un invité, tant que Blender est ouvert : {secret de l'invitation: (qui je suis pour cet hôte, laissez-passer)}
VIDES = re.compile("[\u115f\u1160\u2800\u3164\uffa0]")       # des lettres qui ne se voient pas


# ---------------------------------------------------------------- chez l'invité
def presente(s, n):
    """Ce qui s'ajoute au premier message"""
    s.tirage = os.urandom(16)
    moi, passe = PASSES.get(s.invitation, ("", b""))
    return {"gage": partage_code.gage(s.tirage), **({"retour": [moi, partage_code.preuve(passe, s.fil.marque(n))]} if moi else {})}


def repond(s, n, m, _b):
    """L'hôte a tiré à son tour : le numéro se connaît des deux côtés"""
    if s.hote or s.numero or s.etat is not None:
        raise ValueError("message refusé")
    s.numero = partage_code.numero(s.fil.marque(n), s.tirage, _tirage(m["b"]))
    s.dit = f"On vous a annoncé. Votre numéro : {s.numero}"
    s.fil.envoie(n, {"t": "cle", "a": s.tirage.hex()})


def retient(s, q):
    if isinstance(q, list) and len(q) == 2 and re.fullmatch(r"[0-9a-f]{32}", str(q[0])) and re.fullmatch(r"[0-9a-f]{64}", str(q[1])):
        PASSES[s.invitation] = q[0], bytes.fromhex(q[1])


# ---------------------------------------------------------------- chez l'hôte
def _tirage(v):
    if not re.fullmatch(r"[0-9a-f]{32}", str(v)):
        raise ValueError("pas encore présenté")
    return bytes.fromhex(v)


def frappe(s, n, m, nom, droit):
    """Quelqu'un se présente. Déjà accepté pendant ce partage, il revient sans redemander : une coupure ne dérange pas l'hôte"""
    if n in s.frappent:
        raise ValueError("déjà présenté")
    qui, preuve = m["retour"] if isinstance(m.get("retour"), list) and len(m["retour"]) == 2 else ("", "")
    passe, role = s.connus.get(str(qui), (b"", ""))
    if role == droit and hmac.compare_digest(partage_code.preuve(passe, s.fil.marque(n)).encode(), str(preuve).encode()):
        for k in [k for k, j in s.jetons.items() if j == qui and k != n]:
            s.chasse(k)                                 # sa liaison d'avant : un seul à la fois
        return _entre(s, n, un_seul(s, nom), droit, qui)
    if not re.fullmatch(r"[0-9a-f]{64}", str(m.get("gage"))):
        raise ValueError("pas encore présenté")
    s.frappent[n] = m["gage"], nom, droit, os.urandom(16)
    s.fil.envoie(n, {"t": "porte", "b": s.frappent[n][3].hex()})


def montre(s, n, m, _b):
    """Il a montré son tirage, celui sur lequel il s'était engagé : on peut le proposer à l'hôte"""
    if not s.hote or n not in s.frappent or n in s.attendent:
        raise ValueError("pas encore présenté")
    gage, nom, droit, b = s.frappent[n]
    a = _tirage(m["a"])
    if partage_code.gage(a) != gage:
        raise ValueError("pas encore présenté")
    ou = s.fil.adresse(n)
    if sum(q["role"] == droit for q in s.attendent.values()) >= PLACES or sum(q["ou"] == ou for q in s.attendent.values()) >= CHEZ:
        s.dit = "Trop de monde à la porte : une personne n'a pas pu frapper"
        s.fil.envoie(n, {"t": "non", "r": "pleine"})        # sa liaison se ferme peu après, faute d'avoir été présentée
        return
    s.saluent.add(n)
    nom = un_seul(s, nom)
    s.attendent[n] = {"nom": nom, "role": droit, "numero": partage_code.numero(s.fil.marque(n), a, b), "vu": time.monotonic(), "ou": ou}
    s.dit = f"« {nom} » veut entrer"


def _meme(t):
    return unicodedata.normalize("NFKC", t).casefold()


def un_seul(s, nom):
    """Personne ne porte le nom d'un autre"""
    pris, n, k = {_meme(q["nom"]) for q in (*s.gens.values(), *s.attendent.values())}, nom, 2
    while _meme(n) in pris:
        n, k = f"{nom[:34]} ({k})", k + 1
    return n


def lisible(nom):
    return VIDES.sub("", nom).strip()


def _entre(s, n, nom, droit, qui):
    s.jetons[n] = qui
    s.saluent.add(n)
    s.fil.laisse(n)
    s.arrivees.append((n, nom, droit))


def accepte(s, n):
    q = s.attendent.pop(n, None)
    if q is not None and n in s.fil.tous():
        qui = uuid.uuid4().hex
        s.connus[qui] = os.urandom(32), q["role"]
        s.dit = ""
        _entre(s, n, q["nom"], q["role"], qui)


def passe(s, n):
    """À lui donner avec le projet"""
    qui = s.jetons.get(n)
    return [qui, s.connus[qui][0].hex()] if qui in s.connus else None


def refuse(s, n):
    """L'invitation est tombée entre d'autres mains : elle ne marche plus"""
    q = s.attendent.pop(n, None)
    if q is not None:
        s.dit = ""
        s.renouvelle(q["role"])
        s.fil.renvoie(n)


def veille(s):
    t = time.monotonic()
    for n in [n for n, q in s.attendent.items() if t - q["vu"] > PATIENTE]:
        del s.attendent[n]
        s.fil.renvoie(n)


def sorti(s, n):
    """Plus rien à retenir d'une liaison finie"""
    for d in (s.attendent, s.frappent, s.dits, s.servis, s.redites, s.a_dire, s.couts, *(() if any(k[0] == n for k in s.avis) else (s.jetons,))):
        d.pop(n, None)
    s.sortis.discard(n)
    s.rendus = {q for q in s.rendus if q[0] != n}
