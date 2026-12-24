"""Le moteur officiel de Rive, appelé depuis Python : ouvrir un .riv, savoir ce qu'il contient, le faire avancer, en tirer des images. Rien de Blender ici.
La bibliothèque vient de moteur_rive/ (sources et construction). Sans elle, un calque Rive garde ses images déjà calculées, mais ne se recalcule pas."""
import ctypes as C
import hashlib
import json
import os
import platform
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
_lib, _infos, _marques = [None, False], {}, {}


def lib():
    """La bibliothèque, ou None si elle n'existe pas pour cette machine"""
    if not _lib[1]:
        _lib[1] = True
        nom = "lecteur_rive_macos_arm64.dylib" if sys.platform == "darwin" and platform.machine() == "arm64" else ""
        p = os.environ.get("NEMO_RIVE") or os.path.join(ICI, "moteurs", nom)
        if nom and os.path.isfile(p):
            try:
                _lib[0] = _declare(C.CDLL(p))
            except OSError as e:
                print("Nemo Kit : lecteur Rive illisible :", e)
    return _lib[0]


def _declare(d):
    for n, rend, *args in (("version", C.c_int), ("error", C.c_char_p), ("open", C.c_void_p, C.c_char_p), ("close", None, C.c_void_p), ("describe", C.c_char_p, C.c_void_p),
                           ("begin", C.c_int, C.c_void_p, C.c_int, C.c_int, C.c_int), ("set", C.c_int, C.c_void_p, C.c_int, C.c_char_p, C.c_char_p, C.c_double, C.c_char_p),
                           ("advance", C.c_int, C.c_void_p, C.c_double), ("draw", C.c_int, C.c_void_p, C.c_int, C.c_int, C.c_char_p, C.c_void_p)):
        f = getattr(d, "rvn_" + n)
        f.restype, f.argtypes = rend, args
    return d


class Fichier:                                          # un .riv ouvert, à n'utiliser que depuis un seul fil

    def __init__(self, path):
        self.d, self.h = lib(), None
        if self.d is None:
            raise RuntimeError("Le lecteur Rive n'existe pas encore pour cette machine")
        self.h = self.d.rvn_open(os.fsencode(path))
        if not self.h:
            raise RuntimeError(self.erreur())

    def erreur(self):
        return self.d.rvn_error().decode("utf-8", "replace")

    def sur(self, ok):
        if not ok:
            raise RuntimeError(self.erreur())

    def contenu(self):
        return json.loads(self.d.rvn_describe(self.h).decode("utf-8", "replace"))

    def joue(self, board, sorte, n):
        """sorte : 0 = ce que le fichier joue de lui-même, 1 = l'animation n, 2 = la state machine n"""
        self.sur(self.d.rvn_begin(self.h, board, sorte, n))

    def regle(self, ou, nom, genre, v):
        """ou : 0 = entrée de la state machine, 1 = ViewModel"""
        t = genre == "string"
        self.sur(self.d.rvn_set(self.h, ou, nom.encode(), genre.encode(), 0.0 if t else float(v), str(v).encode() if t else None))

    def avance(self, s):
        self.sur(self.d.rvn_advance(self.h, s))

    def dessine(self, w, h, path=None, octets=None):
        self.sur(self.d.rvn_draw(self.h, w, h, os.fsencode(path) if path else None, octets))

    def ferme(self):
        if self.h:
            self.d.rvn_close(self.h)
            self.h = None


def marque(path):
    """Ce qui change quand le fichier est réexporté. '' : le fichier n'est pas là"""
    try:
        s = os.stat(path)
    except OSError:
        return ""
    k = (s.st_mtime_ns, s.st_size)
    if _marques.get(path, (None,))[0] != k:
        with open(path, "rb") as f:
            _marques[path] = k, hashlib.blake2b(f.read(), digest_size=8).hexdigest()
    return _marques[path][1]


def contenu(path):
    """Artboards, animations, state machines et réglages du fichier, lus une fois"""
    m = marque(path)
    if not m:
        raise RuntimeError(f"Fichier introuvable : {os.path.basename(path)}")
    if _infos.get(path, (None,))[0] != m:
        f = Fichier(path)
        try:
            _infos[path] = m, f.contenu()
        finally:
            f.ferme()
    return _infos[path][1]


# ---------------------------------------------------------------- une suite d'images à calculer
def empreintes(base, table):
    """Une par image : elle dit tout ce qui a joué jusque-là. Changer un réglage à l'image 100 laisse les 99 premières intactes"""
    out, h = [], hashlib.blake2b(base.encode(), digest_size=8)
    for v in table:
        h.update(repr(v).encode())
        out.append(h.hexdigest())
    return out


# de quoi calculer les images d'un calque, à part de Blender. regles : [(où, nom, genre, valeur de départ dans le fichier)] ; table : à chaque image, les valeurs dans le même ordre
class Partie:

    def __init__(self, cle, path, joue, taille, ips, regles, table, base, dossier):
        self.cle, self.path, self.joue, self.taille, self.ips, self.regles, self.table, self.dossier = cle, path, joue, taille, ips, regles, table, dossier
        self.marques = empreintes(base, table)
        self.stop = False

    def fichier(self, i):
        return os.path.join(self.dossier, f"{i + 1:04d}.png")

    def passe(self, f, voulues, faite, arret=lambda: False):
        """Rejoue depuis le début, écrit les images voulues (rangs, à partir de 0). faite(rang) après chacune. False : interrompu"""
        reste = set(voulues)
        if not reste:
            return True
        f.joue(*self.joue)
        avant, dernier = [d for *_r, d in self.regles], max(reste)
        for i in range(dernier + 1):
            if self.stop or arret():
                return False
            if i:
                f.avance(1 / self.ips)
            for n, (ou, nom, genre, _d) in enumerate(self.regles):
                v = self.table[i][n]
                if v != avant[n]:
                    if genre != "trigger" or v and not avant[n]:
                        f.regle(ou, nom, genre, v)
                    avant[n] = v
            if i in reste:
                p = self.fichier(i)
                f.dessine(*self.taille, p + ".tmp")
                os.replace(p + ".tmp", p)               # jamais une image à moitié écrite, et une copie liée à une autre ne la change pas
                faite(i)
        return True
