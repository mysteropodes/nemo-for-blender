"""Ce qui change d'un système à l'autre : touche Cmd ou Ctrl, dossiers, corbeille, ouverture d'un fichier, ffmpeg. Le reste du kit passe par ici.
NEMO_KIT_MACHINE=win32, linux ou ios fait croire au kit qu'il est ailleurs, pour essayer."""
import glob
import ntpath
import os
import posixpath
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import quote
try:
    from .natif import C
except ImportError:                                     # lu hors du paquet, par un essai ou par langues/anglais.py
    from natif import C

# le Python des Blender pour iPad se dit « darwin », comme celui du Mac : le nom de l'appareil (iPad13,4) les sépare
KIND = os.environ.get("NEMO_KIT_MACHINE") or ("ios" if sys.platform == "darwin" and os.uname().machine.startswith(("iPad", "iPhone")) else sys.platform)
MAC, WIN, IPAD = KIND == "darwin", KIND == "win32", KIND == "ios"
APPLE = MAC or IPAD                                     # clavier, polices et moteur JavaScript d'Apple
CMD = "oskey" if APPLE else "ctrl"                        # la touche de commande, dans les évènements de Blender
HOME = os.path.expanduser("~")
CORBEILLE = "Corbeille Nemo Kit"                        # sur iPad seulement
GET_FFMPEG = "brew install ffmpeg" if MAC else "winget install ffmpeg" if WIN else "sudo apt install ffmpeg"
HUSH = {"creationflags": 0x08000000} if sys.platform == "win32" else {}      # pas de fenêtre noire derrière une commande


def words(t):
    """Un texte de l'interface, avec les touches de ce clavier"""
    if APPLE or "Cmd" not in t:
        return t
    t = re.sub(r"\bCtrl ?\+ ?Cmd\b", "Ctrl", t)
    t = re.sub(r"\b(?:Cmd,? (?:ou|or) Ctrl|Ctrl,? (?:ou|or) Cmd)\b|Cmd ?或 ?Ctrl|Ctrl ?或 ?Cmd", "Ctrl", t)
    return re.sub(r"(?<![A-Za-z])Cmd(?![A-Za-z])", "Ctrl", t)      # en chinois, le mot touche ses voisins


# ---------------------------------------------------------------- chemins
def slashes(p):
    """Toujours des « / », pour les scripts comme pour nous"""
    return p.replace("\\", "/") if WIN else p


def full(p, cur=""):
    """Chemin complet d'après ce qu'un script écrit : ~/x, x, /c/x, C:\\x. Avec des « / »"""
    if not WIN:
        p = os.path.expanduser(p)
        return posixpath.normpath(p if p.startswith("/") else posixpath.join(cur or os.getcwd(), p))
    p = p.replace("\\", "/")
    if p == "~" or p.startswith("~/"):
        p = HOME.replace("\\", "/") + p[1:]
    m = re.match(r"/([A-Za-z])(?=/|$)", p)              # /c/Users : l'écriture d'After sous Windows
    if m:
        p = m.group(1).upper() + ":" + (p[2:] or "/")
    if re.fullmatch(r"[A-Za-z]:", p):
        p += "/"
    if not re.match(r"[A-Za-z]:/|//", p):
        p = ntpath.join(cur or os.getcwd(), p)
    return ntpath.normpath(p).replace("\\", "/")


def short(p):
    """~ à la place du dossier personnel"""
    p, h = slashes(p), slashes(HOME).rstrip("/")
    return "~" + p[len(h):] if p == h or p.startswith(h + "/") else p


def _known(guid, other):
    """Un dossier de Windows : le Bureau et les Documents sont souvent déplacés dans le nuage"""
    try:
        import uuid
        b, out = (C.c_ubyte * 16).from_buffer_copy(uuid.UUID(guid).bytes_le), C.c_wchar_p()
        f = C.windll.shell32.SHGetKnownFolderPath
        f.argtypes = [C.c_void_p, C.c_uint, C.c_void_p, C.POINTER(C.c_wchar_p)]
        if f(C.byref(b), 0, None, C.byref(out)) == 0 and out.value:
            p = out.value
            C.windll.ole32.CoTaskMemFree.argtypes = [C.c_void_p]
            C.windll.ole32.CoTaskMemFree(C.cast(out, C.c_void_p))
            return p
    except (AttributeError, OSError, ValueError):
        pass
    return other


def _xdg(name, other):
    """Un dossier de Linux : son nom suit la langue (Bureau, Schreibtisch…)"""
    try:
        with open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "user-dirs.dirs"), encoding="utf-8") as f:
            m = re.search(rf'^XDG_{name}_DIR="(.+)"', f.read(), re.M)
        if m:
            return m.group(1).replace("$HOME", HOME)
    except (OSError, ValueError):
        pass
    return other


def desktop():
    if IPAD:                                            # pas de Bureau : le dossier de Blender dans l'app Fichiers
        return documents()
    p = os.path.join(HOME, "Desktop")
    p = _known("B4BFCC3A-DB2C-424C-B029-7FE99A87C641", p) if WIN else p if MAC else _xdg("DESKTOP", p)
    return p if os.path.isdir(p) else HOME


def documents():
    p = os.path.join(HOME, "Documents")
    p = _known("FDD39AD0-238F-46AF-ADB4-6C85480369C7", p) if WIN else p if APPLE else _xdg("DOCUMENTS", p)
    return p if os.path.isdir(p) else HOME


def places():
    """Les dossiers qu'un script d'After connaît par leur nom"""
    d, m = slashes(desktop()), slashes(documents())
    if IPAD:                                            # une app n'y voit que son propre dossier
        lib = HOME + "/Library/Application Support"
        return {"desktop": d, "myDocuments": m, "userData": lib, "startup": m, "commonFiles": lib, "appData": lib, "system": "/System", "trash": m + "/" + CORBEILLE}
    if MAC:
        return {"desktop": d, "myDocuments": m, "userData": HOME + "/Library/Application Support", "startup": "/Applications", "commonFiles": "/Library/Application Support",
                "appData": "/Library/Application Support", "system": "/System", "trash": HOME + "/.Trash"}
    if WIN:
        e = lambda n, other: slashes(os.environ.get(n) or other)
        return {"desktop": d, "myDocuments": m, "userData": e("APPDATA", HOME + "/AppData/Roaming"), "startup": e("PROGRAMFILES", "C:/Program Files"), "commonFiles": e("COMMONPROGRAMFILES", "C:/Program Files/Common Files"),
                "appData": e("PROGRAMDATA", "C:/ProgramData"), "system": e("SYSTEMROOT", "C:/Windows"), "trash": ""}
    data = os.environ.get("XDG_DATA_HOME") or HOME + "/.local/share"
    return {"desktop": d, "myDocuments": m, "userData": os.environ.get("XDG_CONFIG_HOME") or HOME + "/.config", "startup": "/usr/bin", "commonFiles": "/usr/share", "appData": "/usr/share", "system": "/usr", "trash": data + "/Trash/files"}


def after(*tail):
    """Les fichiers d'After sur cette machine, la version la plus récente d'abord : after("Scripts") ou after("prefs")"""
    if MAC:
        prog, own = "/Applications/Adobe After Effects*/Scripts", HOME + "/Library/Preferences/Adobe/After Effects/*/"
    elif WIN:
        prog = os.path.join(os.environ.get("PROGRAMFILES") or "C:/Program Files", "Adobe", "Adobe After Effects*", "Support Files", "Scripts")
        own = os.path.join(os.environ.get("APPDATA") or HOME + "/AppData/Roaming", "Adobe", "After Effects", "*", "")
    else:
        return []
    if tail == ("prefs",):
        return sorted(glob.glob(own + "*.txt"))
    return sorted(glob.glob(prog), reverse=True) + sorted(glob.glob(own + "Scripts"), reverse=True)


# ---------------------------------------------------------------- agir
def launch(p):
    """Ouvre un fichier, un dossier ou une adresse avec le programme habituel"""
    if WIN:
        os.startfile(os.path.normpath(p) if os.path.exists(p) else p)
        return True
    if IPAD:                                            # une adresse s'ouvre dans le navigateur ; un fichier, non
        import webbrowser
        return "://" in p and not p.startswith("file:") and webbrowser.open(p)
    try:
        return subprocess.run(["open" if MAC else "xdg-open", p]).returncode == 0
    except OSError:                                     # pas de xdg-open sur ce Linux
        return False


def _free(folder, base):
    """Un nom libre dans ce dossier"""
    q, n = os.path.join(folder, base), 1
    stem, ext = os.path.splitext(base)
    while os.path.lexists(q):
        n += 1
        q = os.path.join(folder, f"{stem} {n}{ext}")
    return q


def trash(p):
    """À la corbeille, jamais effacé pour de bon"""
    p = os.path.abspath(p)
    if not os.path.lexists(p):
        return False
    if WIN:
        class Op(C.Structure):
            _fields_ = [("hwnd", C.c_void_p), ("func", C.c_uint), ("a", C.c_wchar_p), ("b", C.c_wchar_p), ("flags", C.c_ushort), ("stopped", C.c_int), ("maps", C.c_void_p), ("title", C.c_wchar_p)]
        two = C.create_unicode_buffer(p + "\0")          # la liste finit par deux zéros
        op = Op(None, 3, C.cast(two, C.c_wchar_p), None, 0x40 | 0x10 | 0x4 | 0x400, 0, None, None)      # effacer, avec retour possible, sans rien demander
        return C.windll.shell32.SHFileOperationW(C.byref(op)) == 0 and not op.stopped and not os.path.lexists(p)
    if IPAD:                                            # la vraie corbeille est fermée aux apps : un dossier à voir dans l'app Fichiers
        d = os.path.join(documents(), CORBEILLE)
        os.makedirs(d, exist_ok=True)
        shutil.move(p, _free(d, os.path.basename(p)))
        return True
    if MAC:
        os.rename(p, _free(HOME + "/.Trash", os.path.basename(p)))
        return True
    root = os.path.join(os.environ.get("XDG_DATA_HOME") or HOME + "/.local/share", "Trash")
    for d in ("files", "info"):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    q = _free(os.path.join(root, "files"), os.path.basename(p))
    note = os.path.join(root, "info", os.path.basename(q) + ".trashinfo")
    with open(note, "w", encoding="utf-8") as f:
        f.write(f"[Trash Info]\nPath={quote(p)}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\n")
    try:
        shutil.move(p, q)
    except OSError:
        os.remove(note)
        raise
    return True


def ffmpeg():
    """Chemin de ffmpeg, ou None. Lancé d'un clic, Blender ne voit pas toujours les dossiers du terminal"""
    p = None if IPAD else shutil.which("ffmpeg")
    if p or IPAD:
        return p
    if WIN:
        e = os.environ.get
        L = [os.path.join(e("LOCALAPPDATA") or "", "Microsoft", "WinGet", "Links", "ffmpeg.exe"), os.path.join(HOME, "scoop", "shims", "ffmpeg.exe"),
             os.path.join(e("PROGRAMDATA") or "", "chocolatey", "bin", "ffmpeg.exe"), "C:/ffmpeg/bin/ffmpeg.exe", os.path.join(e("PROGRAMFILES") or "", "ffmpeg", "bin", "ffmpeg.exe")]
    else:
        L = ["/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/opt/local/bin/ffmpeg", "/usr/bin/ffmpeg", "/snap/bin/ffmpeg", HOME + "/bin/ffmpeg", HOME + "/.local/bin/ffmpeg"]
    return next((q for q in L if os.path.isfile(q) and os.access(q, os.X_OK)), None)
