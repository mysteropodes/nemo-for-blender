"""L'aperçu sur le disque : des images rangées sous une clé, relues sans attendre, et un ménage qui se fait tout seul. Ne connaît pas Blender.
Un fichier par image, jamais réécrit en place : une panne au mauvais moment en laisse un de moins, pas un de faux."""
import os
import shutil
import struct
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
try:
    import zstandard
except ImportError:                                     # livré avec Blender ; sans lui, plus lent mais pareil
    zstandard = None

FIN, TETE = ".nkimage", struct.Struct("<4sBIII")        # la fin du nom de nos fichiers : le ménage ne touche à rien d'autre. Marque, façon de serrer, largeur, hauteur, somme de contrôle
GO = 1 << 30
VIEUX = 30 * 86400                                      # une image que personne n'a relue depuis un mois s'en va
ATTENTE = 12                                            # images qui attendent d'être écrites, au plus : elles occupent la mémoire


def serre(pixels):
    if zstandard:
        return 1, zstandard.ZstdCompressor(level=1).compress(pixels)
    return 0, zlib.compress(pixels, 1)


def desserre(facon, octets, n):
    if facon == 1:
        return zstandard.ZstdDecompressor().decompress(octets, max_output_size=n)
    return zlib.decompress(octets)


def retaille(a, taille):
    """Une image d'une autre taille, au point le plus proche : un brouillon, en attendant la vraie"""
    w, h = taille
    y, x = np.arange(h) * a.shape[0] // h, np.arange(w) * a.shape[1] // w
    return a[y[:, None], x]


# les images d'un dossier. Tout ce qui touche au disque se fait à part : Blender n'attend jamais, sauf une image demandée à l'instant
class Disque:

    def __init__(self, dossier, limite, marge=10 * GO):
        self.dossier, self.limite, self.marge = dossier, limite, marge
        self.images, self.total, self.pret, self.plein = {}, 0, {}, False       # {clé: {taille: octets}}, leur poids, {(clé, taille): lecture en cours}
        self.verrou, self.lance, self.jete = threading.Lock(), 0, threading.Event()
        self.lit, self.ecrit = ThreadPoolExecutor(3, "nemo-kit-apercu-lit"), ThreadPoolExecutor(1, "nemo-kit-apercu-range")
        self.debut = self.ecrit.submit(self._menage, True)

    def ferme(self):
        """Ce qui attend est abandonné ; ce qui s'écrit finit"""
        self.jete.set()
        for p in (self.lit, self.ecrit):
            p.shutdown(wait=True, cancel_futures=True)
        self.pret.clear()

    # ------------------------------------------------ où
    def _chemin(self, cle, taille):
        return os.path.join(self.dossier, cle[:2], "%s_%dx%d%s" % (cle, *taille, FIN))

    def _tout(self):
        """[(date, octets, chemin, clé, taille)] de nos fichiers, et d'eux seuls"""
        out = []
        try:
            sous = [e.path for e in os.scandir(self.dossier) if len(e.name) == 2 and e.is_dir(follow_symlinks=False)]
        except OSError:
            return out
        for d in sous:
            try:
                for e in os.scandir(d):
                    cle, _, t = e.name.removesuffix(FIN).partition("_")
                    w, _, h = t.partition("x")
                    if e.name.endswith(FIN) and w.isdigit() and h.isdigit():
                        q = e.stat(follow_symlinks=False)
                        out.append((q.st_mtime, q.st_size, e.path, cle, (int(w), int(h))))
                    elif e.name.endswith(FIN + ".neuf") and time.time() - e.stat().st_mtime > 3600:      # une écriture coupée net
                        os.remove(e.path)
            except OSError:                             # un autre Blender fait le même ménage
                continue
        return out

    # ------------------------------------------------ le ménage
    def _place(self):
        """Octets que ce dossier peut occuper : sa limite, ou moins si le disque se remplit"""
        try:
            return min(self.limite, self.total + shutil.disk_usage(self.dossier).free - self.marge)
        except OSError:
            return 0

    def _menage(self, debut=False):
        """Relit le dossier (un autre Blender y range aussi), puis fait partir les plus anciennes. Un peu plus que nécessaire : on n'y revient pas à chaque image"""
        L = sorted(self._tout())
        if debut:
            try:
                os.makedirs(self.dossier, exist_ok=True)
            except OSError:
                pass
        with self.verrou:
            self.total = sum(q[1] for q in L)
        place, vieux, reste = self._place(), time.time() - VIEUX, self.total
        but = place * .9 if reste > place else place
        images = {}
        for date, poids, chemin, cle, taille in L:
            if reste > but or date < vieux:
                try:
                    os.remove(chemin)
                except FileNotFoundError:
                    pass
                except OSError:                         # ouvert ailleurs : au prochain ménage
                    images.setdefault(cle, {})[taille] = poids
                    continue
                reste -= poids
            else:
                images.setdefault(cle, {})[taille] = poids
        with self.verrou:
            self.images, self.total, self.plein = images, reste, place <= 0

    def regle(self, limite):
        if limite != self.limite:
            self.limite = limite
            self.ecrit.submit(self._menage)

    def vide(self):
        """Efface toutes nos images. Rend ce qui a été libéré, en octets"""
        def f():
            avant = self.total
            for *_q, chemin, _cle, _t in self._tout():
                try:
                    os.remove(chemin)
                except OSError:
                    pass
            self._menage()
            return avant - self.total
        self.pret.clear()
        return self.ecrit.submit(f).result()

    def jette_noms(self, cles):
        """Efface ces images-là, plus tard et à part"""
        with self.verrou:
            L = [(c, t, poids) for c in cles for t, poids in self.images.pop(c, {}).items()]
            self.total -= sum(q[2] for q in L)
        for q in [q for q in self.pret if q[0] in cles]:
            self.pret.pop(q).cancel()

        def f():
            for c, t, _poids in L:
                try:
                    os.remove(self._chemin(c, t))
                except OSError:
                    pass
        self.ecrit.submit(f)

    # ------------------------------------------------ ranger
    def a(self, cle, taille=None):
        q = self.images.get(cle)
        return bool(q) and (taille is None or taille in q)

    def libre(self):
        return not self.plein and self.lance < ATTENTE

    def range(self, cle, taille, pixels):
        """Range une image, plus tard et à part. pixels : quatre octets par point, qui ne changeront plus"""
        with self.verrou:
            self.lance += 1
            self.images.setdefault(cle, {})[taille] = 0
        self.ecrit.submit(self._range, cle, taille, pixels)

    def _range(self, cle, taille, pixels):
        chemin, poids = self._chemin(cle, taille), 0
        neuf = "%s.%d.neuf" % (chemin, os.getpid())
        try:
            if not self.jete.is_set():
                facon, s = serre(pixels)
                os.makedirs(os.path.dirname(chemin), exist_ok=True)
                with open(neuf, "wb") as f:
                    f.write(TETE.pack(b"NKAP", facon, *taille, zlib.crc32(s)))
                    f.write(s)
                os.replace(neuf, chemin)
                poids = TETE.size + len(s)
        except OSError:                                 # disque plein, débranché ou protégé : l'aperçu s'en passe
            self.plein = True
            try:
                os.remove(neuf)
            except OSError:
                pass
        finally:
            with self.verrou:
                self.lance -= 1
                self.total += poids
                if poids:
                    self.images.setdefault(cle, {})[taille] = poids
                else:
                    self._oublie(cle, taille)
        if poids and self.total > self._place():
            self._menage()

    def _oublie(self, cle, taille):
        q = self.images.get(cle)
        if q:
            q.pop(taille, None)
            if not q:
                self.images.pop(cle, None)

    # ------------------------------------------------ relire
    def choix(self, cle, taille):
        """La taille à relire : la même, sinon une plus grande, sinon une un peu plus petite. None : rien d'utile"""
        with self.verrou:
            L = [t for t, poids in (self.images.get(cle) or {}).items() if poids]       # pas encore écrite : elle est de toute façon en mémoire
        if taille in L:
            return taille
        L = [t for t in L if t[0] * 2 >= taille[0]]
        return min(L, key=lambda t: (t[0] < taille[0], abs(t[0] - taille[0]))) if L else None

    def demande(self, cle, taille):
        """Commence à relire cette image, si elle y est"""
        if (cle, taille) in self.pret:
            return True
        t = self.choix(cle, taille)
        if t is None:
            return False
        while len(self.pret) >= ATTENTE:                # demandées, jamais prises : la lecture est partie ailleurs
            self.pret.pop(next(iter(self.pret))).cancel()
        self.pret[cle, taille] = self.lit.submit(self._lit, cle, t, taille)
        return True

    def prend(self, cle, taille):
        """(points de 0 à 1, à sa vraie taille ?) ou None. N'attend que cette image-là"""
        if not self.demande(cle, taille):
            return None
        return self.pret.pop((cle, taille)).result()

    def _lit(self, cle, t, taille):
        chemin = self._chemin(cle, t)
        try:
            with open(chemin, "rb") as f:
                s = f.read()
            marque, facon, w, h, somme = TETE.unpack_from(s)
            s = memoryview(s)[TETE.size:]
            if marque != b"NKAP" or (w, h) != t or zlib.crc32(s) != somme:
                raise ValueError(chemin)
            a = np.frombuffer(desserre(facon, s, w * h * 4), np.uint8).reshape(h, w, 4)
        except Exception:                               # abîmée, ou effacée par un autre Blender : elle se recalcule
            with self.verrou:
                self._oublie(cle, t)
            try:
                os.remove(chemin)
            except OSError:
                pass
            return None
        try:
            os.utime(chemin)                            # elle vient de servir : elle partira après les autres
        except OSError:
            pass
        return (a if t == taille else retaille(a, taille)) * np.float32(1 / 255), t == taille
