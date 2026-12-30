"""Les polices de Google Fonts : la liste, livrée avec le kit, et le fichier d'une police, demandé à Google une seule fois puis gardé sur la machine.
Google ne reçoit que le nom de la police, comme quand on ouvre une page web qui s'en sert. Aucune clé, aucun compte."""
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from . import police_unie

FEUILLE, FICHIERS = "https://fonts.googleapis.com/css2", "https://fonts.gstatic.com/"
MAX = 60_000_000                                        # octets : les polices chinoises et japonaises en font une dizaine de millions
GENRES = {"s": "Sans empattements", "e": "À empattements", "t": "Titres", "m": "Manuscrites", "c": "Chasse fixe"}
GRAISSES = {"1": "Thin", "2": "ExtraLight", "3": "Light", "4": "Regular", "5": "Medium", "6": "SemiBold", "7": "Bold", "8": "ExtraBold", "9": "Black"}
UNIES = "unies"                                         # à côté des fichiers de Google : les mêmes, chaque lettre d'un seul tenant
DEBUTS = b"\0\1\0\0", b"OTTO", b"true"                  # un vrai fichier de police
_liste = {}


class Refus(Exception):
    """Une phrase à montrer telle quelle"""


# ---------------------------------------------------------------- la liste
def liste():
    """{nom: (genre, styles)}. Un style : « 4 » droit, « 7i » gras italique"""
    if not _liste:
        with open(os.path.join(os.path.dirname(__file__), "polices_google.txt"), encoding="utf-8") as f:
            for l in f:
                nom, genre, droites, italiques = l.rstrip("\n").split("|")
                _liste[nom] = genre, [*droites, *(g + "i" for g in italiques)]
    return _liste


def nom_style(s):
    """« 7i » → « Bold Italic », comme l'écrivent les polices elles-mêmes"""
    return " ".join(q for q in (GRAISSES[s[0]] if s != "4i" else "", "Italic" if s.endswith("i") else "") if q)


def proche(nom, s):
    """Le style de cette police le plus près de celui-là"""
    L = liste()[nom][1]
    return min(L, key=lambda q: (abs(int(q[0]) - int(s[0])) + 10 * (q[1:] != s[1:]), q))


def trouve(cherche, genre="", seulement=None):
    """Les noms qui contiennent tous les mots cherchés ; ceux qui commencent par eux d'abord"""
    mots = cherche.lower().split()
    L = [n for n, q in liste().items() if (not genre or q[0] == genre) and (seulement is None or n in seulement) and all(m in n.lower() for m in mots)]
    return sorted(L, key=lambda n: not n.lower().startswith(" ".join(mots))) if mots else L


# ---------------------------------------------------------------- les fichiers
def fichier(nom, s):
    """Le nom du fichier d'une police. Il ne contient jamais de quoi sortir du dossier"""
    if nom not in liste() or s not in liste()[nom][1]:
        raise Refus("Cette police n'est pas dans la liste de Google Fonts")
    return f"{nom.replace(' ', '')}-{nom_style(s).replace(' ', '')}.ttf"


def gardees(dossier):
    """{nom: styles} déjà sur cette machine"""
    la, out = set(os.listdir(dossier)) if os.path.isdir(dossier) else set(), {}
    if la:
        for nom, (_g, L) in liste().items():
            S = [s for s in L if fichier(nom, s) in la]
            if S:
                out[nom] = S
    return out


def _lit(url, travail):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Nemo-Kit"}), timeout=30) as r:
        out, n = [], 0
        while b := r.read(1 << 17):
            n += len(b)
            if n > MAX:
                raise Refus("Le fichier est trop gros")
            if travail is not None and travail.stop:
                raise Refus("")
            out.append(b)
        return b"".join(out), r.geturl()


def prend(dossier, nom, s, travail=None):
    """Le chemin du fichier de cette police, demandé à Google s'il n'est pas déjà là"""
    p = os.path.join(dossier, fichier(nom, s))
    if os.path.isfile(p):
        return p
    try:
        q = urllib.parse.quote_plus(nom) + (":ital,wght@1," if s.endswith("i") else ":wght@") + s[0] + "00"
        u = re.search(rb"url\(['\"]?([^)'\"]+)", _lit(f"{FEUILLE}?family={q}", travail)[0])
        u = u[1].decode("ascii", "replace") if u else ""
        if not u.startswith(FICHIERS):                  # l'adresse vient de la réponse : on n'en suit pas une autre
            raise Refus("Google Fonts a envoyé une réponse illisible")
        b, venu = _lit(u, travail)
    except urllib.error.HTTPError as e:
        raise Refus("Google Fonts ne donne pas cette police" if e.code in (400, 404) else f"Google Fonts ne répond pas comme prévu (erreur {e.code})") from None
    except (OSError, ValueError):                       # pas de réseau, réponse coupée
        raise Refus("Impossible de joindre Google Fonts : vérifier la connexion") from None
    if not venu.startswith(FICHIERS) or b[:4] not in DEBUTS:
        raise Refus("Google Fonts a envoyé une réponse illisible")
    return _ecrit(p, b)


def _ecrit(p, b):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        part = f"{p}.{os.getpid()}.part"
        with open(part, "wb") as f:
            f.write(b)
        os.replace(part, p)
    except OSError:
        raise Refus("La police n'a pas pu être enregistrée sur cette machine") from None
    return p


def unie(dossier, nom, s, travail=None):
    """Le chemin de cette police, chaque lettre d'un seul tenant : c'est elle qu'on pose. Celle de Google reste à côté, pour régler sa graisse"""
    p = os.path.join(dossier, UNIES, fichier(nom, s))
    if os.path.isfile(p):
        return p
    with open(prend(dossier, nom, s, travail), "rb") as f:
        b = f.read()
    stop = lambda: travail is not None and travail.stop
    b = police_unie.police(b, stop) or b
    if stop():
        raise Refus("")
    return _ecrit(p, b)


def jette(dossier, nom, s):
    """Un fichier abîmé : le redemander la prochaine fois"""
    for d in (dossier, os.path.join(dossier, UNIES)):
        p = os.path.join(d, fichier(nom, s))
        if os.path.isfile(p):
            os.remove(p)


class Travail:
    """Va chercher une police sans bloquer Blender. `chemin` une fois fini, ou `mal` : ce qui a manqué"""

    def __init__(self, dossier, nom, s, prend=unie):
        self.voulu, self.chemin, self.mal, self.stop = (nom, s), "", "", False

        def va():
            try:
                self.chemin = prend(dossier, nom, s, self)
            except Refus as e:
                self.mal = str(e)
            except Exception as e:
                self.mal = f"La police n'a pas pu être lue ({type(e).__name__})"
        self.fil = threading.Thread(target=va, name="nemo-kit-polices", daemon=True)
        self.fil.start()

    @property
    def occupe(self):
        return self.fil.is_alive()
