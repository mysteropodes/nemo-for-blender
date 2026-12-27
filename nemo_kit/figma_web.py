"""Demander un fichier à Figma, avec la clé d'accès de la personne.
La clé reste sur sa machine, dans un fichier à elle : jamais dans un projet, jamais affichée, et envoyée à Figma seulement."""
import gzip
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from . import figma_lu as F, rangement

API = "https://api.figma.com/v1/"
MAX, PICTURE = 600_000_000, 120_000_000                 # octets : un fichier entier, une image
VARS = ("FIGMA_TOKEN", "FIGMA_API_KEY")
SHARED = os.path.join("~", ".config", "figma", "token")  # là où d'autres outils en ligne de commande la rangent
_kept = {}                                              # réponses de cette séance : le nombre de demandes par minute (ou par mois) est compté


class Refused(Exception):
    """Une phrase à montrer telle quelle"""


# ---------------------------------------------------------------- la clé
def _own():
    return os.path.join(rangement.dossier(), "figma.cle")


def _line(path):
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as f:
            return f.read(500).strip()
    except (OSError, ValueError):
        return ""


def key():
    return next((k for k in (_line(_own()), *(os.environ.get(v, "").strip() for v in VARS), _line(SHARED)) if k), "")


def mine():
    """La clé a-t-elle été entrée ici ?"""
    return os.path.exists(_own())


def keep(k):
    """Range la clé, lisible par cette personne seulement. Vide : l'oublie"""
    k, p = k.strip(), _own()
    if k and (not k.isascii() or not k.isprintable() or " " in k or not 20 <= len(k) <= 300):
        raise Refused("Cette clé n'a pas la forme d'une clé d'accès Figma")
    if os.path.exists(p):
        os.remove(p)
    _kept.clear()
    if k:
        with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
            f.write(k)


# ---------------------------------------------------------------- les demandes
class _Stay(urllib.request.HTTPRedirectHandler):
    """Une demande qui porte la clé ne suit aucun renvoi vers une autre adresse"""

    def redirect_request(self, *_a):
        return None


def _why(e):
    wait = e.headers.get("Retry-After", "") if e.headers else ""
    if e.code == 429:
        s = int(wait) if wait.isdigit() else 0
        when = f" Réessayer dans {s} s." if 0 < s < 120 else f" Réessayer dans {round(s / 60)} min." if 0 < s < 7200 else f" Réessayer dans {round(s / 3600)} h." if s else " Réessayer plus tard."
        return "Figma a reçu trop de demandes de ce compte." + when
    return {401: "Figma refuse la clé d'accès : elle est fausse ou périmée", 403: "Figma refuse l'accès : la clé est fausse, périmée, sans le droit de lire les fichiers, ou ce fichier n'est pas partagé avec ce compte",
            404: "Fichier introuvable chez Figma : vérifier le lien, et que ce compte peut l'ouvrir"}.get(e.code, f"Figma ne répond pas comme prévu (erreur {e.code})")


def _read(r, most, job):
    out, n = [], 0
    while True:
        if job.stop:
            raise Refused("")
        b = r.read(1 << 18)
        if not b:
            return b"".join(out)
        n += len(b)
        job.got = n
        if n > most:
            raise Refused("Le fichier est trop gros")
        out.append(b)


def ask(path, job):
    """Une demande à Figma → sa réponse"""
    if path in _kept:
        return _kept[path]
    q = urllib.request.Request(API + path, headers={"X-Figma-Token": job.key, "User-Agent": "Nemo-Kit", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.build_opener(_Stay).open(q, timeout=120) as r:
            b = _read(r, MAX, job)
            if r.headers.get("Content-Encoding") == "gzip":
                b = gzip.decompress(b)
        out = json.loads(b)
    except urllib.error.HTTPError as e:
        raise Refused(_why(e)) from None
    except (OSError, EOFError, ValueError):             # pas de réseau, réponse coupée
        raise Refused("Impossible de joindre Figma : vérifier la connexion") from None
    if not isinstance(out, dict):
        raise Refused("Figma a envoyé une réponse illisible")
    _kept[path] = out
    while len(_kept) > 8:
        del _kept[next(iter(_kept))]
    return out


def picture(url, job):
    """Une image, à l'adresse que Figma a donnée. La clé n'y va pas"""
    if not url.startswith("https://"):
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Nemo-Kit"}), timeout=60) as r:
            return _read(r, PICTURE, job)
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- à côté de Blender
class Job:
    """Un travail qui ne bloque pas Blender : work(job) tourne à part et rend `out` ; `bad` dit ce qui a manqué"""

    def __init__(self, work, key=""):
        self.key = key                                  # lue avant de partir : à côté, on ne touche pas à Blender
        self.out, self.bad, self.say, self.got, self.stop, self.since = None, "", "Demande à Figma", 0, False, time.time()

        def run():
            try:
                self.out = work(self)
            except Refused as e:
                self.bad = str(e)
            except Exception as e:                      # jamais le texte brut : il pourrait citer la demande
                self.bad = f"L'import de Figma a échoué ({type(e).__name__})"
        self.thread = threading.Thread(target=run, name="nemo-kit-figma", daemon=True)
        self.thread.start()

    @property
    def busy(self):
        return self.thread.is_alive()


# ---------------------------------------------------------------- ce qu'on lui demande
def found(root, name, key="", ready=True):
    """Ce qu'il y a à importer sous un nœud. ready : la géométrie est déjà là"""
    return {"name": name, "key": key, "frames": F.sheets(root), "ready": ready}


def look(key, node):
    """Un lien → le cadre visé, ou la liste des cadres du fichier quand le lien n'en vise aucun"""
    def work(job):
        if node and node != "0:1":                      # 0:1 : la première page, pas un cadre
            d = ask(f"files/{key}/nodes?ids={urllib.parse.quote(node)}&geometry=paths", job)
            n = (d.get("nodes") or {}).get(node)
            if not n:
                raise Refused("Ce cadre n'existe plus dans le fichier Figma")
            return found(n["document"], d.get("name") or "Figma", key)
        d = ask(f"files/{key}?depth=3", job)
        return found(d["document"], d.get("name") or "Figma", key, False)
    return work


def load(path):
    """Un figma.json déjà téléchargé"""
    def work(job):
        job.say = "Lecture du fichier"
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            roots = [d["document"]] if "document" in d else [n["document"] for n in d["nodes"].values() if n]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise Refused("Ce fichier n'est pas un document de Figma (.json)") from None
        return {**found({"type": "DOCUMENT", "children": roots} if "document" not in d else roots[0], d.get("name") or "Figma"), "path": path}
    return work


def bring(what, idents):
    """Les cadres choisis, entiers, et leurs images → {"frames": [nœud], "images": {référence: octets ou chemin}}"""
    def work(job):
        frames = [f for f in what["frames"] if f["id"] in idents]
        if not what["ready"]:
            frames = []
            for i in range(0, len(idents), 20):
                d = ask(f"files/{what['key']}/nodes?ids={urllib.parse.quote(','.join(idents[i:i + 20]))}&geometry=paths", job)
                frames += [n["document"] for n in (d.get("nodes") or {}).values() if n]
        if "path" in what:
            return {"frames": frames, "images": beside(what["path"])}
        refs = list({r: 1 for f in frames for r in F.pictures(f)})
        if not refs:
            return {"frames": frames, "images": {}}
        urls = ((ask(f"files/{what['key']}/images", job).get("meta") or {}).get("images") or {})
        job.say, job.got = "Téléchargement des images", 0
        with ThreadPoolExecutor(6) as pool:
            got = pool.map(lambda r: picture(urls[r], job) if urls.get(r) else None, refs)
            return {"frames": frames, "images": {r: b for r, b in zip(refs, got) if b}}
    return work


def beside(path):
    """Les images rangées à côté d'un figma.json : {référence: chemin}"""
    here, out = os.path.dirname(path), {}
    for d in (here, os.path.join(here, "images"), os.path.join(here, "assets")):
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                out.setdefault(os.path.splitext(f)[0], os.path.join(d, f))
    return out
