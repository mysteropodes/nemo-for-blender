"""Le dossier où le kit range ses réglages, à part de tous les projets."""
import glob
import hashlib
import os
import sys
import bpy


def dossier(path=""):
    """Ce dossier, ou un dossier dedans. Deux Blender peuvent le créer au même instant : ce n'est pas une erreur"""
    p = bpy.utils.extension_path_user(__package__, path=path)
    os.makedirs(p, exist_ok=True)
    return p


def copie(place, name, data):
    """Notre copie d'un fichier du kit que Blender ou Windows garde ouvert, la seule qu'on ouvre. Windows verrouille un fichier ouvert : si c'était celui du kit,
    Blender ne pourrait plus remplacer le kit en l'éteignant, en le rallumant ou en le mettant à jour. Le nom suit le contenu : une nouvelle version s'écrit à côté de l'ancienne."""
    d = dossier(place)
    p = os.path.join(d, hashlib.sha256(data).hexdigest()[:12] + "-" + name)
    if not os.path.isfile(p) or os.path.getsize(p) != len(data):
        t = f"{p}.{os.getpid()}"
        with open(t, "wb") as f:
            f.write(data)
        try:
            os.replace(t, p)
        except OSError:                                 # un autre Blender vient d'écrire la même
            os.remove(t)
    for q in glob.glob(os.path.join(glob.escape(d), "*-" + name)):
        if q != p:
            try:
                os.remove(q)                            # les anciennes ; sous Windows, celle d'un Blender ouvert reste jusqu'à la prochaine fois
            except OSError:
                pass
    return p


def copie_de(place, path):
    """La copie de ce fichier du kit ; lui-même si on ne peut rien écrire"""
    try:
        with open(path, "rb") as f:
            return copie(place, os.path.basename(path), f.read())
    except OSError:
        return path


def vivant(pid):
    """Ce programme tourne-t-il encore ?"""
    if not pid:
        return False
    if sys.platform == "win32":
        import ctypes as C
        k, code = C.windll.kernel32, C.c_ulong()
        k.OpenProcess.restype = C.c_void_p
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return False
        k.GetExitCodeProcess(C.c_void_p(h), C.byref(code))
        k.CloseHandle(C.c_void_p(h))
        return code.value == 259
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
