"""Mises à jour : une fois par jour, demande au dépôt s'il existe une version plus récente, et l'installe d'un clic, ou toute seule si on l'a choisi.
Rien ne part sur le réseau tant que Blender n'y est pas autorisé (Préférences › Système › Accès en ligne)."""
import hashlib
import json
import os
import sys
import sysconfig
import threading
import time
import tomllib
import traceback
import urllib.request
import bpy
from bpy.props import BoolProperty
from . import machine, rangement

INDEX = "https://github.com/{}/nemo-for-blender/releases/latest/download/index.json"
OWNER = "mysteropodes"                                              # compte GitHub du dépôt ; vide tant qu'il n'est pas publié
DAY, MAX = 24 * 3600, 50_000_000
# le système de ce Blender, pas celui du PC : le Blender classique tourne aussi sur un PC Windows ARM
# (sur iPad, demander à sysconfig peut échouer : le fichier qu'il lit n'est pas toujours dans l'app)
_puce = "arm64" if machine.IPAD else sysconfig.get_platform().split("-")[-1].lower()
HERE = {"darwin": "macos", "win32": "windows", "ios": "ios"}.get("ios" if machine.IPAD else sys.platform, "linux") + "-" + {"aarch64": "arm64", "amd64": "x64", "x86_64": "x64"}.get(_puce, _puce)
S = {"found": None, "job": None, "out": None, "say": "", "done": False}


def mine():
    if "mine" not in S:
        with open(os.path.join(os.path.dirname(__file__), "blender_manifest.toml"), "rb") as f:
            S["mine"] = tomllib.load(f)["version"]
    return S["mine"]


def number(v):
    return tuple(int(x) for x in v.split("-")[0].split("+")[0].split("."))


def _path():
    return os.path.join(rangement.dossier(), "maj.json")


def notes(**new):
    try:
        with open(_path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    if new:
        d.update(new)
        with open(_path(), "w", encoding="utf-8") as f:
            json.dump(d, f)
    return d


def url():
    if machine.IPAD:                                    # l'index ne connaît pas de paquet pour iPad : il s'installe à la main
        return ""
    return INDEX.format(OWNER) if OWNER or "{}" not in INDEX else ""


def repo():
    """Le dépôt local qui contient l'extension ; None si Blender s'occupe lui-même de la mettre à jour"""
    n = __package__.split(".")[1] if __package__.startswith("bl_ext.") else ""
    r = next((r for r in bpy.context.preferences.extensions.repos if r.module == n), None)
    return None if r is None or r.use_remote_url or r.source == "SYSTEM" else r


def allowed():
    return bool(url()) and bpy.app.online_access and repo() is not None


def _get(u, limit):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Nemo-Kit"}), timeout=15) as r:
        b = r.read(limit + 1)
    if len(b) > limit:
        raise ValueError("fichier trop gros")
    return b


def newest(index, here, blender):
    """La version la plus récente du dépôt qui marche avec ce Blender et ce système, si elle est plus récente que la nôtre"""
    L = [e for e in index.get("data", []) if e.get("id") == "nemo_kit" and number(e.get("blender_version_min", "0.0.0")) <= blender
         and not (e.get("blender_version_max") and number(e["blender_version_max"]) <= blender)
         and (not e.get("platforms") or HERE in e["platforms"])]
    e = max(L, key=lambda e: number(e["version"]), default=None)
    return e if e and number(e["version"]) > number(here) else None


def _look(here, blender, u):
    e = newest(json.loads(_get(u, 2_000_000)), here, blender)
    return ("found", e)


def _fetch(e, u, to):
    b = _get(urllib.request.urljoin(u, e["archive_url"]) if not e["archive_url"].startswith("https://") else e["archive_url"], MAX)
    kind, _s, want = e["archive_hash"].partition(":")
    if kind != "sha256" or hashlib.sha256(b).hexdigest() != want:
        raise ValueError("le fichier reçu n'est pas celui annoncé")
    with open(to, "wb") as f:
        f.write(b)
    return ("file", to)


def _start(f, *a):
    def work():
        try:
            S["out"] = f(*a)
        except Exception as e:                          # pas de réseau, dépôt absent… : ne gêne jamais le travail
            S["out"] = ("error", str(e))
    S["job"] = threading.Thread(target=work, name="nemo-kit-maj", daemon=True)
    S["job"].start()
    if not bpy.app.timers.is_registered(_poll):
        bpy.app.timers.register(_poll, first_interval=.3, persistent=True)


def check(quiet=True):
    if S["job"] or not allowed():
        return False
    S["say"], S["quiet"] = "" if quiet else "Recherche…", quiet
    _start(_look, mine(), bpy.app.version, url())
    return True


def install():
    e = S["found"]
    if e is None or S["job"]:
        return False
    S["say"] = "Téléchargement…"
    _start(_fetch, e, url(), os.path.join(bpy.app.tempdir, "nemo_kit-" + e["version"] + ".zip"))
    return True


def _redraw():
    _tag()
    bpy.app.timers.register(_tag, first_interval=.15)   # la barre du haut ne s'élargit qu'au dessin suivant


def _tag():
    """Toute la fenêtre, barre du haut comprise : Blender ne la donne pas dans screen.areas, mais ce réglage la redessine"""
    p = bpy.context.preferences
    dirty, p.view.show_tooltips = p.is_dirty, p.view.show_tooltips
    p.is_dirty = dirty


def _poll():
    if S["job"] and S["job"].is_alive():
        return .3
    S["job"] = None
    kind, v = S["out"] or ("", None)
    S["out"] = None
    if kind == "found":
        S["found"] = v
        notes(vu=time.time())
        S["say"] = "" if v else "Nemo Kit est à jour"
        if v and notes().get("auto"):
            install()
            return .3
    elif kind == "file":
        _put(v)
        return None                                     # le module vient d'être remplacé
    elif kind == "error":
        S["say"] = "" if S.get("quiet") and not S["found"] else "Mise à jour impossible : " + v
    _redraw()
    return None


def _posee():
    """La version qui est vraiment dans le dossier : sous Windows, un fichier ouvert la fait rester, et Blender finit quand même sans erreur"""
    S.pop("mine", None)
    try:
        return mine()
    except (OSError, ValueError, KeyError):
        return ""


def _put(path):
    notes(fait=S["found"]["version"])
    try:
        r = bpy.ops.extensions.package_install_files("EXEC_DEFAULT", filepath=path, repo=repo().module, enable_on_install=True, overwrite=True)
        S["done"] = "FINISHED" in r and _posee() == S["found"]["version"]
        S["say"] = "" if S["done"] else "Mise à jour impossible : Blender n'a pas pu remplacer l'ancienne version"
    except Exception:
        traceback.print_exc()
        S["say"] = "Mise à jour impossible : voir la console"
    try:
        os.remove(path)
    except OSError:
        pass
    _redraw()


class NK_OT_update(bpy.types.Operator):
    bl_idname, bl_label = "nemo_kit.update", "Mise à jour de Nemo Kit"
    look: BoolProperty(options={"SKIP_SAVE", "HIDDEN"})

    @classmethod
    def description(cls, context, p):
        return "Demander maintenant s'il existe une version plus récente" if p.look else "Télécharger et installer la nouvelle version. Le projet ouvert n'est pas touché"

    def execute(self, context):
        if not (check(False) if self.look else install()):
            self.report({"INFO"}, S["say"] or "Autoriser d'abord l'accès en ligne : Préférences › Système")
        return {"FINISHED"}



def button(l):
    """Dans la barre du haut, seulement quand il y a quelque chose à installer"""
    if S["found"]:
        r = l.row(align=True)
        r.enabled = S["job"] is None
        r.operator("nemo_kit.update", text=S["say"] or f"Installer Nemo Kit {S['found']['version']}", icon="IMPORT").look = False


def draw(l):
    c = l.column(align=True)
    c.label(text=f"Nemo Kit {mine()}")
    if not url():
        return
    if not bpy.app.online_access:
        c.label(text="Mises à jour : autoriser l'accès en ligne dans Préférences › Système", icon="INTERNET_OFFLINE")
        return
    if repo() is None:
        c.label(text="Mises à jour : par la page Extensions de Blender", icon="INTERNET")
        return
    r = c.row(align=True)
    if S["found"]:
        button(r)
    else:
        r.operator("nemo_kit.update", text=S["say"] or "Chercher une mise à jour", icon="FILE_REFRESH").look = True
    r.prop(bpy.context.window_manager, "nk_update_auto", text="Installer toute seule", toggle=True)


def _said():
    bpy.context.workspace.status_text_set(None)


def _news():
    """Le module qui vient d'être installé le dit, dans la barre du bas"""
    if notes().get("fait") == mine():
        notes(fait="")
        bpy.context.window_manager.windows[0].workspace.status_text_set(f"Nemo Kit {mine()} est installé")
        bpy.app.timers.register(_said, first_interval=10)
    return None


def _first():
    if allowed() and time.time() - notes().get("vu", 0) > DAY:
        check()
    return None


def register():
    bpy.utils.register_class(NK_OT_update)
    bpy.types.WindowManager.nk_update_auto = BoolProperty(name="Mises à jour automatiques", description="Installe les nouvelles versions de Nemo Kit sans demander, au démarrage de Blender",
                                                          get=lambda s: bool(notes().get("auto")), set=lambda s, v: notes(auto=bool(v)) and None)
    if not bpy.app.background:
        bpy.app.timers.register(_first, first_interval=4, persistent=True)
        bpy.app.timers.register(_news, first_interval=1, persistent=True)


def unregister():
    for f in (_first, _news, _poll, _tag):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
    del bpy.types.WindowManager.nk_update_auto
    bpy.utils.unregister_class(NK_OT_update)
