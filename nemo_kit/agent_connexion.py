"""Se relier à une IA par le navigateur, sans clé à copier : on accepte sur la page du service, qui revient ici.
ChatGPT prête son abonnement aux logiciels libres (developers.openai.com/siwc) ; OpenRouter crée une clé pour Nemo Kit (openrouter.ai/docs, OAuth PKCE).
Ce qui revient reste dans le fichier de ce service, comme une clé : voir agent_web.py."""
import base64
import hashlib
import http.server
import json
import secrets
import threading
import time
import urllib.parse
import uuid
from . import agent_services as A, agent_web as W

ADRESSES = {"chatgpt": "https://auth.openai.com/api/accounts/authorize", "jeton": "https://auth.openai.com/api/accounts/oauth/token", "decouvre": "https://auth.openai.com/.well-known/openid-configuration",
            "openrouter": "https://openrouter.ai/auth"}
CHEZ = "https://auth.openai.com"                        # qui signe
POUR = "https://api.openai.com/v1"                      # où sert ce qu'il donne
DROIT = "chatgpt.tokens.use.direct"                     # se servir de l'abonnement
PERDUS = ("invalid_grant", "invalid_refresh_token", "token_expired", "refresh_token")
ATTEND = 600                                            # secondes : le temps d'accepter dans le navigateur
FORME = {"Content-Type": "application/x-www-form-urlencoded", "User-Agent": "Nemo-Kit"}
_verrou = threading.Lock()                              # un jeton ne se renouvelle qu'une fois à la fois


def _court(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


class Porte:
    # attend le navigateur sur cette machine seulement, le temps d'une connexion. À ouvrir avant la page : son adresse en fait partie

    def __init__(self, service):
        self.service, self.recu = service, {}
        self.etat, self.nonce, self.preuve = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        self.chemin = "/auth/callback" if service == "chatgpt" else "/" + self.etat
        self.serveur = http.server.HTTPServer(("127.0.0.1", 0), self._guichet())
        self.serveur.timeout = .3
        self.retour = f"http://{'127.0.0.1' if service == 'chatgpt' else 'localhost'}:{self.serveur.server_port}{self.chemin}"
        self.client = W.REGLAGES.all()["client"]
        defi = {"code_challenge": _court(hashlib.sha256(self.preuve.encode()).digest()), "code_challenge_method": "S256"}
        if service == "chatgpt":
            if not W.REGLAGES.all()["hote"]:
                W.REGLAGES.put("hote", "urn:uuid:" + str(uuid.uuid4()))      # tiré au sort : ne dit rien de la machine
            q = {"client_id": self.client or "dynamic_agent_client", **({} if self.client else {"agent_name_hint": "Nemo Kit"}), "ext_agent_host_id": W.REGLAGES.all()["hote"], "response_type": "code", "redirect_uri": self.retour,
                 "scope": "openid profile email offline_access resource.invoke " + DROIT, "resource": POUR, "state": self.etat, "nonce": self.nonce, **defi}
        else:
            q = {"callback_url": self.retour, "key_label": "Nemo Kit", "state": self.etat, **defi}
        self.url = ADRESSES[service] + "?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)

    def _guichet(porte):
        class Guichet(http.server.BaseHTTPRequestHandler):
            timeout = 5

            def do_GET(self):
                u = urllib.parse.urlsplit(self.path)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                # un autre site ouvert dans le navigateur peut frapper ici : sans le mot de passe de cette connexion, rien ne s'ouvre
                bon = secrets.compare_digest(u.path.encode(), porte.chemin.encode()) and ("code" in q or "error" in q) and (porte.service != "chatgpt" or secrets.compare_digest(q.get("state", "").encode(), porte.etat.encode()))
                if bon:
                    porte.recu.update(q)
                b = ("<!doctype html><meta charset=utf-8><title>Nemo Kit</title><body style='font:20px system-ui;text-align:center;margin-top:20vh'>" + ("Cette page peut se fermer. La suite est dans Blender." if bon else "")).encode()
                self.send_response(200 if bon else 404)
                for k, v in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(b))), ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"), ("Connection", "close")):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(b)

            def log_message(self, *_a):
                pass
        return Guichet

    def attend(self, t):
        fin = time.time() + ATTEND
        try:
            while not self.recu:
                if t.stop or time.time() > fin:
                    raise W.Refus("" if t.stop else "Personne n'a accepté dans le navigateur : recommencer")
                self.serveur.handle_request()
        finally:
            self.serveur.server_close()
        if "code" not in self.recu:
            raise W.Refus("La connexion a été refusée dans le navigateur")
        return self.recu


# ---------------------------------------------------------------- relier : tournent à part, et rendent (ce qui se garde, les modèles)
def relie(porte):
    return lambda t: {"chatgpt": _chatgpt, "openrouter": _openrouter}[porte.service](t, porte)


def entre(t, k):
    """Essaie cette clé : ses modèles"""
    t.cle, t.entetes = k, A.entetes(t.genre, k)
    return W.liste(t)


def _openrouter(t, porte):
    q = porte.attend(t)
    d = W._demande(t, t.base + "/auth/keys", {"code": q["code"], "code_verifier": porte.preuve, "code_challenge_method": "S256"}, 30)
    k = d.get("key")
    if not isinstance(k, str) or A.reconnait(k, "autre") != "autre":
        raise W.Refus("La connexion n'a pas abouti : recommencer")
    return k, entre(t, k)


def _dit_id(j):
    """Ce que dit la carte d'identité rendue. Elle vient droit du service, par une liaison chiffrée : sa signature n'apprendrait rien de plus (OpenID Connect Core, 3.1.3.7)"""
    try:
        p = j.split(".")[1]
        d = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
        return d if isinstance(d, dict) else {}
    except (AttributeError, IndexError, ValueError):
        return {}


def _garde(d, client, avant=None):
    """Ce qui se garde d'une réponse. Le service peut changer le jeton qui renouvelle : le dernier reçu compte"""
    return {"client": client, "entre": d["access_token"], "renouvelle": d.get("refresh_token") or (avant or {}).get("renouvelle", ""), "fin": time.time() + int(d.get("expires_in") or 3600)}


def _chatgpt(t, porte):
    q = porte.attend(t)
    client = q.get("client_id") or porte.client
    if not client or porte.client and client != porte.client:
        raise W.Refus("La connexion n'a pas abouti : recommencer")
    try:
        d = W._demande(t, ADRESSES["jeton"], urllib.parse.urlencode({"grant_type": "authorization_code", "client_id": client, "code": q["code"], "code_verifier": porte.preuve, "redirect_uri": porte.retour, "resource": POUR}).encode(), 30, FORME)
    except W.Refus as e:
        if getattr(e, "dit", ""):                       # le détail du service n'aide personne
            raise W.Refus("La connexion n'a pas abouti : recommencer") from None
        raise
    i = _dit_id(d.get("id_token"))
    pour = i.get("aud") if isinstance(i.get("aud"), list) else [i.get("aud")]
    if i.get("iss") != CHEZ or client not in pour or i.get("nonce") != porte.nonce or not isinstance(i.get("exp"), (int, float)) or i["exp"] < time.time() - 300 or not isinstance(d.get("access_token"), str):
        raise W.Refus("La connexion n'a pas abouti : recommencer")
    if DROIT not in str(d.get("scope") or q.get("scope") or "").split():
        raise W.Refus("ChatGPT est relié, mais sans le droit de se servir de l'abonnement : recommencer, et l'accepter")
    return json.dumps(_garde(d, client)), entre(t, d["access_token"])


# ---------------------------------------------------------------- s'en servir
def _lu(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("entre") else {}
    except (OSError, ValueError):
        return {}


def _jeton(t):
    """De quoi parler à ChatGPT. Il ne vaut qu'une heure : il se renouvelle tout seul"""
    with _verrou:
        d = _lu(t.fichier)
        if d and d["fin"] - time.time() > 120:
            return d["entre"]
        if not d or not d["renouvelle"]:
            raise W.Refus(W.PERDU)
        try:
            n = W._demande(t, ADRESSES["jeton"], urllib.parse.urlencode({"grant_type": "refresh_token", "client_id": d["client"], "refresh_token": d["renouvelle"], "resource": POUR}).encode(), 30, FORME)
            n = _garde(n, d["client"], d)
        except (W.Refus, KeyError) as e:
            r = _lu(t.fichier)                          # un autre Blender ouvert vient peut-être de le faire
            if r and r["fin"] - time.time() > 120:
                return r["entre"]
            if isinstance(e, KeyError) or any(m in getattr(e, "dit", "") for m in PERDUS):
                raise W.Refus(W.PERDU) from None
            raise W.Refus(f"Impossible de joindre {t.nom} : vérifier la connexion") from None
        W.ecrit(t.fichier, json.dumps(n))
        return n["entre"]


def range_(service, k):
    """Garde ce que la connexion a rendu"""
    if service == "chatgpt":
        W.ecrit(W.fichier(service), k)
        W.REGLAGES.put("client", json.loads(k)["client"])      # le même compte, la prochaine fois
    else:
        W.garde(service, k)


def quitte(service):
    """Oublie la connexion ici, et la rend au service quand il sait la reprendre"""
    p = W.fichier(service)
    d = _lu(p) if service in W.JETON else {}
    W.garde(service, "")
    if not d.get("renouvelle"):
        return None

    def rend(t):
        q = W._demande(t, ADRESSES["decouvre"], None, 20, {"User-Agent": "Nemo-Kit"})
        u = str(q.get("revocation_endpoint"))
        if u.startswith(CHEZ + "/"):
            W._demande(t, u, urllib.parse.urlencode({"token": d["renouvelle"], "token_type_hint": "refresh_token", "client_id": d["client"]}).encode(), 20, FORME)
    return W.Travail(service, rend)


W.JETON["chatgpt"] = _jeton
