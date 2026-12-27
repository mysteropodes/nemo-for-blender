"""Travailler à plusieurs : la porte. Avoir l'invitation ne suffit pas pour entrer : la personne frappe, l'hôte voit son nom et un numéro, et accepte ou refuse. Avant cela elle ne reçoit rien, et rien de ce qu'elle dit n'est gardé.
Le numéro s'affiche aussi chez elle : deux personnes au même nom ne se confondent pas."""
import time
from . import partage_code

FRAPPENT, PATIENTE = 8, 300                             # à la porte en même temps ; secondes avant de renvoyer qui n'a pas eu de réponse


def frappe(s, n, nom, droit):
    """Quelqu'un s'est présenté. Déjà accepté pendant ce partage, il revient sans redemander : une coupure ne dérange pas l'hôte"""
    j = s.jetons[n]
    if (j, droit) in s.connus:
        return _entre(s, n, nom, droit)
    if len(s.attendent) >= FRAPPENT or any(s.jetons.get(k) == j for k in s.attendent):
        return s.fil.renvoie(n)
    s.attendent[n] = {"nom": nom, "role": droit, "numero": partage_code.numero(j), "vu": time.monotonic()}
    s.dit = f"{nom} veut entrer"


def _entre(s, n, nom, droit):
    s.connus.add((s.jetons[n], droit))
    s.fil.laisse(n)
    s.arrivees.append((n, nom, droit))


def accepte(s, n):
    q = s.attendent.pop(n, None)
    if q is not None and n in s.fil.tous():
        s.dit = ""
        _entre(s, n, q["nom"], q["role"])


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
    s.attendent.pop(n, None)
    s.sortis.discard(n)
    s.rendus = {q for q in s.rendus if q[0] != n}
    for d in (s.dits, s.servis, s.redites, s.a_dire, s.couts):
        d.pop(n, None)
