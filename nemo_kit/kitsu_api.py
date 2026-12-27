"""Parler à un serveur Kitsu : se connecter par le navigateur, lire, écrire, envoyer une vidéo. Aucun mot de passe n'est gardé, et la clé d'accès reste en mémoire : elle disparaît avec Blender.
Les adresses et les formes viennent du serveur lui-même (Zou 1.2) et de son client Python."""
import base64
import hashlib
import hmac
import http.server
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

GROS = 50_000_000                                       # une réponse plus lourde n'est pas une liste de plans
ATTENTE = 300                                           # secondes pour dire oui dans le navigateur
PAGE = """<!doctype html><meta charset="utf-8"><title>Nemo Kit</title><body style="font:16px system-ui;background:#1d1d22;color:#eee;display:grid;place-items:center;height:95vh"><p>{}</p>"""


# Ce qu'on dit à l'utilisateur quand le serveur n'a pas répondu comme prévu
class Refus(Exception):
    def __init__(self, texte, code=0):
        super().__init__(texte)
        self.code = code


def adresse(t):
    """L'adresse du serveur telle qu'on la tape, remise au propre : « kitsu.studio.com/ » → « https://kitsu.studio.com ». Une page copiée depuis le navigateur marche aussi"""
    t = t.strip()
    if not t:
        raise Refus("Écris d'abord l'adresse du serveur Kitsu")
    if "://" not in t:
        t = ("http://" if chez_soi(t.split("/")[0].rsplit(":", 1)[0]) else "https://") + t
    try:
        u = urllib.parse.urlsplit(t)
        bon = u.scheme in {"http", "https"} and u.hostname and not u.username and (u.port or True)
    except ValueError:
        bon = False
    if not bon:
        raise Refus("Cette adresse ne va pas : l'écrire comme https://kitsu.monstudio.com")
    return f"{u.scheme}://{u.netloc}"


def chez_soi(nom):
    return nom in {"localhost", "127.0.0.1", "::1", "[::1]"}


def claire(serveur):
    """Rien ne protège ce qui passe : http ailleurs que sur cette machine"""
    u = urllib.parse.urlsplit(serveur)
    return u.scheme == "http" and not chez_soi(u.hostname or "")


# La clé d'accès ne suit jamais une redirection vers un autre serveur
class _MemeServeur(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        a, b = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if (a.scheme, a.netloc) != (b.scheme, b.netloc):
            raise Refus(f"Le serveur renvoie vers une autre adresse : {b.scheme}://{b.netloc}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _raison(e):
    """La phrase du serveur, s'il en donne une, sinon ce que veut dire son numéro"""
    try:
        d = json.loads(e.read(20_000))
        dit = d.get("message") if isinstance(d, dict) else ""
    except (ValueError, OSError):
        dit = ""
    mots = {401: "Connexion à refaire : le serveur ne reconnaît plus cette session", 403: "Ton compte Kitsu n'a pas le droit de faire ça", 404: "Introuvable sur ce serveur",
            413: "Le serveur refuse un fichier aussi lourd", 429: "Trop de demandes : réessaie dans une minute"}
    return mots.get(e.code) or f"Le serveur a répondu {e.code}" + (f" : {str(dit)[:160]}" if dit else "")


# Un serveur, et la session ouverte dessus
class Serveur:
    def __init__(self, ou, cle="", qui=None):
        self.ou, self.cle, self.qui = ou, cle, qui or {}
        self._ouvre = urllib.request.build_opener(_MemeServeur()).open

    def __repr__(self):                                 # jamais la clé dans une console ou un rapport d'erreur
        return f"<Serveur {self.ou}>"

    def demande(self, chemin, corps=None, methode=None, entetes=None, attente=30):
        t = {"User-Agent": "Nemo-Kit", "Accept": "application/json", **(entetes or {})}
        if isinstance(corps, (dict, list)):
            corps, t["Content-Type"] = json.dumps(corps).encode(), "application/json"
        if self.cle:
            t["Authorization"] = "Bearer " + self.cle
        r = urllib.request.Request(self.ou + "/api/" + chemin, corps, t, method=methode or ("POST" if corps is not None else "GET"))
        try:
            with self._ouvre(r, timeout=attente) as a:
                b = a.read(GROS + 1)
        except urllib.error.HTTPError as e:
            raise Refus(_raison(e), e.code) from None
        except (OSError, ValueError) as e:              # pas de réseau, nom inconnu, certificat refusé, délai passé
            raise Refus(f"Serveur injoignable : {str(getattr(e, 'reason', e))[:160]}") from None
        if len(b) > GROS:
            raise Refus("La réponse du serveur est trop lourde")
        try:
            return json.loads(b) if b else None
        except ValueError:
            raise Refus("Ce serveur ne répond pas comme un Kitsu") from None

    def liste(self, chemin, **quoi):
        d = self.demande("data/" + chemin + ("?" + urllib.parse.urlencode(quoi) if quoi else ""))
        if not isinstance(d, list):
            raise Refus("Ce serveur ne répond pas comme un Kitsu")
        return d

    # ------------------------------------------------------------ entrer
    def _entre(self, d):
        if not isinstance(d, dict) or not d.get("access_token"):
            raise Refus("Le serveur n'a pas ouvert de session")
        self.cle, self.qui = d["access_token"], d.get("user") or {}
        return self

    def par_navigateur(self):
        """Ce serveur sait-il ouvrir une session depuis le navigateur ? Les plus anciens non. Un faux code suffit à le savoir : il est refusé, ou la page n'existe pas"""
        d = self.demande("")
        if not isinstance(d, dict) or "zou" not in str(d.get("api", "")).lower():
            raise Refus("Ce serveur ne répond pas comme un Kitsu")
        try:
            self.demande("auth/app-login/token", {"code": "essai", "code_verifier": "0" * 43})
        except Refus as e:
            if e.code in {404, 405}:
                return False
            if e.code not in {400, 422}:
                raise
        return True

    def mot_de_passe(self, mail, mot, double=""):
        """Pour un serveur d'avant la connexion par le navigateur. Rien n'est retenu"""
        try:
            return self._entre(self.demande("auth/login", {"email": mail, "password": mot, **({"totp": double} if double else {})}))
        except Refus as e:
            if e.code in {400, 401}:
                raise Refus("Mail ou mot de passe refusé") from None
            raise

    def sort(self):
        try:
            self.demande("auth/logout")
        except Refus:                                   # la clé est oubliée ici de toute façon
            pass
        self.cle, self.qui = "", {}

    # ------------------------------------------------------------ envoyer
    def envoie(self, tache, etat, texte, fichier, avance=None):
        """Une nouvelle version : un commentaire, son numéro, puis la vidéo. Si la vidéo ne passe pas, le commentaire est repris → numéro de la version"""
        c = self.demande(f"actions/tasks/{tache}/comment", {"task_status_id": etat, "comment": texte})
        try:
            p = self.demande(f"actions/tasks/{tache}/comments/{c['id']}/add-preview", {})
            corps, n, bord = morceaux(fichier, avance)
            self.demande(f"pictures/preview-files/{p['id']}", corps, "POST", {"Content-Type": "multipart/form-data; boundary=" + bord, "Content-Length": str(n)}, 600)
        except Exception:
            try:
                self.demande(f"data/tasks/{tache}/comments/{c['id']}", methode="DELETE")
            except Refus:
                pass
            raise
        return p.get("revision") or 1


def morceaux(fichier, avance=None):
    """Le fichier comme l'envoie un formulaire, lu par petits bouts : une longue vidéo ne remplit pas la mémoire → (bouts, longueur, séparateur)"""
    bord = "nemo" + secrets.token_hex(16)
    nom = "".join(c if c.isascii() and (c.isalnum() or c in "-_.") else "_" for c in os.path.basename(fichier))
    tete = f'--{bord}\r\nContent-Disposition: form-data; name="file"; filename="{nom}"\r\nContent-Type: video/mp4\r\n\r\n'.encode()
    fin, n = f"\r\n--{bord}--\r\n".encode(), os.path.getsize(fichier)

    def bouts():
        yield tete
        fait = 0
        with open(fichier, "rb") as f:
            while b := f.read(1 << 18):
                yield b
                fait += len(b)
                if avance:
                    avance(fait / n)
        yield fin
    return bouts(), len(tete) + n + len(fin), bord


# ---------------------------------------------------------------- la connexion par le navigateur
# Attend la réponse du navigateur, sur cette machine seulement. Kitsu demande à la personne si elle veut ouvrir sa session à Nemo Kit, puis revient ici avec un code qui ne sert qu'une fois.
# Le code ne vaut rien sans le secret, qui ne quitte pas Blender ; et l'on n'écoute que la réponse qui porte notre marque
class Porte:
    def __init__(self, serveur):
        self.serveur, self.secret, self.marque, self.rendu, self.ferme = serveur, secrets.token_urlsafe(48), secrets.token_urlsafe(24), None, False
        moi = self

        class Recoit(http.server.BaseHTTPRequestHandler):
            timeout = 5                                 # une visite muette ne bloque pas la porte

            def do_GET(self):
                q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
                bon = hmac.compare_digest(q.get("state", "").encode(), moi.marque.encode())
                if bon:
                    moi.rendu = q
                b = PAGE.format("C'est bon : tu peux revenir dans Blender." if bon and "code" in q else "Connexion annulée." if bon else "Rien à voir ici.").encode()
                self.send_response(200 if bon else 404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def log_message(self, *_a):                 # l'adresse porte le code : rien dans la console
                pass
        self.http = http.server.HTTPServer(("127.0.0.1", 0), Recoit)
        self.http.timeout = .5

    def page(self):
        defi = base64.urlsafe_b64encode(hashlib.sha256(self.secret.encode()).digest()).rstrip(b"=").decode()
        return self.serveur.ou + "/app-login?" + urllib.parse.urlencode({"port": self.http.server_port, "code_challenge": defi, "state": self.marque, "app_name": "Nemo Kit"}, quote_via=urllib.parse.quote)

    def attend(self):
        """Dans un fil à part. Rend le serveur, session ouverte"""
        fin = time.monotonic() + ATTENTE
        try:
            while self.rendu is None and not self.ferme and time.monotonic() < fin:
                self.http.handle_request()
        finally:
            self.http.server_close()
        if self.rendu is None:
            raise Refus("Connexion abandonnée" if self.ferme else "Pas de réponse du navigateur")
        if "code" not in self.rendu:
            raise Refus("Connexion refusée dans le navigateur")
        return self.serveur._entre(self.serveur.demande("auth/app-login/token", {"code": self.rendu["code"], "code_verifier": self.secret}))
