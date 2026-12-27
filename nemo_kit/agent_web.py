"""Parler à une IA par internet, ou à celle qui tourne sur cette machine. Chaque clé reste dans un fichier à part, lisible par cette personne seulement :
jamais dans un projet, jamais affichée, et envoyée à son service seulement."""
import json
import os
import threading
import time
import urllib.error
import urllib.request
import bpy
from . import agent_services as A, rangement
from .fichiers import Choix

PERDU = "ChatGPT ne reconnaît plus cette connexion : se reconnecter"
MAX = 40_000_000                                        # octets : la plus grosse réponse lue
REGLAGES = Choix("agent.json", {"service": "", "modeles": {}, "adresse": "", "hote": "", "client": ""})
JETON = {}                                              # service sans clé : ce qui donne de quoi entrer, frais (agent_connexion.py)
_listes = {}                                            # service : ses modèles, demandés dans cette séance


class Refus(Exception):
    """Une phrase à montrer telle quelle"""


# ---------------------------------------------------------------- les clés
def fichier(service):
    return os.path.join(rangement.dossier(), f"agent_{service}.cle")


def cle(service):
    try:
        with open(fichier(service), encoding="utf-8") as f:
            return f.read(1000).strip()
    except (OSError, ValueError):
        return ""


def ecrit(p, t):
    """Un secret, lisible par cette personne seulement. L'ancien n'est remplacé qu'une fois le nouveau écrit"""
    q = p + ".neuf"
    if os.path.exists(q):
        os.remove(q)
    with os.fdopen(os.open(q, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(t)
    os.replace(q, p)


def garde(service, k):
    """Range la clé. Vide : l'oublie"""
    k, p = k.strip(), fichier(service)
    if k and (not k.isascii() or not k.isprintable() or " " in k or not 8 <= len(k) <= 600):
        raise Refus("Cela ne ressemble pas à une clé : la copier en entier, sans espace")
    _listes.pop(service, None)
    if k:
        ecrit(p, k)
    elif os.path.exists(p):
        os.remove(p)


# ---------------------------------------------------------------- le service choisi
def service():
    s = REGLAGES.all()["service"]
    return s if s in A.SERVICES else ""


def base(s):
    return A.adresse(REGLAGES.all()["adresse"]) if s == "autre" else A.SERVICES[s][1]


def local(s):
    return A.ici(base(s))


def modele(s):
    return str(REGLAGES.all()["modeles"].get(s) or "")


def prend(s, m):
    REGLAGES.put("modeles", {**REGLAGES.all()["modeles"], s: m})


def nom(s):
    """Son nom à l'écran ; pour une adresse à soi, le serveur"""
    return A.SERVICES[s][0] if s != "autre" else base(s).split("//")[-1].split("/")[0] or A.SERVICES[s][0]


def pret():
    """Peut-on écrire à l'IA ?"""
    s = service()
    return bool(s and base(s) and modele(s) and (local(s) or s == "autre" or cle(s)))


def permis(s):
    """Blender laisse-t-il sortir ? Une IA de cette machine ne sort pas"""
    return local(s) or bpy.app.online_access


# ---------------------------------------------------------------- les demandes
class _Reste(urllib.request.HTTPRedirectHandler):
    """Une demande qui porte la clé ne suit aucun renvoi vers une autre adresse"""

    def redirect_request(self, *_a):
        return None


def _porte(url):
    """Ce qui reste sur cette machine ne passe par aucun intermédiaire réglé dans le système"""
    return urllib.request.build_opener(_Reste, *([urllib.request.ProxyHandler({})] if A.ici(url) else []))


def _corps(e):
    try:
        return A.message(json.loads(e.read(100_000)))
    except (OSError, ValueError, AttributeError):
        return ""


def _flux(t, r):
    """Une réponse qui arrive par morceaux : seul compte ce qui est fini"""
    L, n = [], 0
    for b in r:
        n += len(b)
        if t.stop or n > MAX:
            raise Refus("La réponse est trop grosse" if n > MAX else "")
        if not b.startswith(b"data:") or b[5:].strip() == b"[DONE]":
            continue
        e = json.loads(b[5:])
        if e["type"] == "response.output_item.done":
            L.append(e["item"])
        elif e["type"] in ("response.completed", "response.incomplete"):
            return {**e["response"], "output": e["response"].get("output") or L}
        elif e["type"] in ("response.failed", "error"):
            dit = A.message(e.get("response") or e)
            raise _refus(t, 429 if "limit" in dit else 500, dit)
    raise ValueError


def _refus(t, code, dit, attente=""):
    dit = dit.replace(t.cle, "…") if t.cle else dit
    x = Refus(PERDU if code == 401 and t.service in JETON else A.pourquoi(t.nom, code, dit, attente))
    x.passager, x.dit = code in (429, 500, 502, 503, 504, 529) and not A.a_sec(code, dit), dit
    return x


def ouvre(t):
    """De quoi entrer chez un service sans clé, demandé au moment de s'en servir"""
    if t.service in JETON and not t.cle:
        t.cle = JETON[t.service](t)
        t.entetes = A.entetes(t.genre, t.cle, t.modele)


def _demande(t, url, corps=None, delai=600, entetes=None):
    b = corps if corps is None or isinstance(corps, bytes) else json.dumps(corps, ensure_ascii=False).encode("utf-8", "replace")
    q = urllib.request.Request(url, b, t.entetes if entetes is None else entetes)
    try:
        with _porte(url).open(q, timeout=delai) as r:
            if isinstance(corps, dict) and corps.get("stream"):
                return _flux(t, r)
            b = r.read(MAX + 1)
        if len(b) > MAX:
            raise Refus("La réponse est trop grosse")
        d = json.loads(b)
    except urllib.error.HTTPError as e:
        if 300 <= e.code < 400:
            raise Refus(f"{t.nom} renvoie vers une autre adresse : la clé n'y est pas envoyée") from None
        raise _refus(t, e.code, _corps(e), (e.headers.get("Retry-After") or "") if e.headers else "") from None
    except TimeoutError:
        raise Refus(f"{t.nom} n'a pas répondu à temps") from None
    except (ValueError, KeyError, TypeError, AttributeError):
        raise Refus(f"{t.nom} a envoyé une réponse illisible") from None
    except OSError:
        raise Refus(f"{t.nom} ne répond pas : est-il ouvert sur cette machine ?" if A.ici(url) else f"Impossible de joindre {t.nom} : vérifier la connexion") from None
    if not isinstance(d, dict):
        raise Refus(f"{t.nom} a envoyé une réponse illisible")
    return d


class Travail:
    """Une demande qui ne bloque pas Blender : elle tourne à part et rend `out` ; `mal` dit ce qui a manqué. Tout est lu avant de partir : à côté, on ne touche pas à Blender"""

    def __init__(self, s, fait):
        self.service, self.nom, self.base, self.genre, self.cle, self.modele = s, nom(s), base(s), A.SERVICES[s][2], "" if s in JETON else cle(s), modele(s)
        self.fichier = fichier(s)
        self.entetes = A.entetes(self.genre, self.cle, self.modele)
        self.out, self.mal, self.stop, self.depuis = None, "", False, time.time()

        def va():
            try:
                self.out = fait(self)
            except Refus as e:
                self.mal = str(e)
            except Exception as e:                      # jamais le texte brut : il pourrait citer la demande
                self.mal = f"La demande a échoué ({type(e).__name__})"
        self.fil = threading.Thread(target=va, name="nemo-kit-agent", daemon=True)
        self.fil.start()

    @property
    def occupe(self):
        return self.fil.is_alive()


def suite(consigne, outils, fil):
    """Demander la suite du fil → (tour, fin). Une panne passagère se retente deux fois"""
    def fait(t):
        par = (t.service, t.modele)
        ouvre(t)
        chemin, corps = A.demande(t.genre, t.modele, consigne, outils, fil, par)
        for k in range(3):
            try:
                return A.reponse(t.genre, _demande(t, t.base + chemin, corps), par)
            except Refus as e:
                if k == 2 or not getattr(e, "passager", False):
                    raise
            for _ in range(30 * (k + 1)):
                if t.stop:
                    raise Refus("")
                time.sleep(.1)
    return fait


def liste(t):
    """Les modèles de ce service : dit aussi si la clé marche"""
    ouvre(t)
    L = A.modeles(_demande(t, t.base + "/models" + ("?limit=1000" if t.genre == "claude" else ""), delai=30))
    if not L:
        raise Refus(f"{t.nom} est ouvert, mais il n'a encore aucun modèle : en télécharger un" if A.ici(t.base) else f"{t.nom} ne propose aucun modèle avec cette clé")
    return L


def connus(s):
    return _listes.get(s, [])


def retient(s, L):
    """La liste est arrivée. Un modèle déjà choisi reste s'il existe encore"""
    _listes[s] = L
    if modele(s) not in L:
        prend(s, A.choisit(s, L))
