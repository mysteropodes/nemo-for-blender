"""Écouter un son de la bibliothèque sans le faire entrer dans le projet, et voir sa forme. Un long fichier se lit par bouts, quand la main ne fait rien"""
import os
import time
import bpy
from .apercu_son import FORT

BOUT, FIN, POINTS = 12.0, 900.0, 60                     # secondes lues d'un coup ; au-delà, la forme s'arrête ; crêtes par seconde
_formes, _todo = {}, []
_joue = {"main": None, "chemin": None, "duree": 0.0, "debut": 0.0}
APRES = []                                              # à prévenir quand quelque chose change


def _dis():
    for f in APRES:
        f()


# ---------------------------------------------------------------- la forme et la durée
class Forme:                                            # duree : None tant qu'on ne sait pas, 0 si le fichier est illisible ; d : les crêtes lues, POINTS par seconde
    def __init__(self, chemin):
        self.chemin, self.duree, self.d, self.lu = chemin, None, None, 0.0

    def avance(self):
        """Lit un bout de plus → vrai tant qu'il en reste"""
        import aud
        import numpy as np
        try:
            s = aud.Sound(self.chemin)
            r = s.specs[0]
            if self.duree is None:
                self.duree, self.d = max(.0, s.length / r), np.zeros(0, np.float32)
                if self.duree <= 0:
                    return False
            x = np.abs((s.limit(self.lu, self.lu + BOUT) if self.duree > BOUT else s).data())
            x = x.max(axis=1) if x.ndim > 1 else x
            n = max(1, round(r / POINTS))
            self.d = np.concatenate([self.d, np.pad(x, (0, -len(x) % n)).reshape(-1, n).max(axis=1)])
            self.lu += BOUT
        except Exception:                               # format inconnu, fichier parti
            self.duree = self.duree if self.d is not None and len(self.d) else 0.0
            return False
        return self.lu < min(self.duree, FIN)


def _mesure():
    if not _todo:
        return None
    t = time.monotonic()
    while _todo and time.monotonic() - t < .02:
        f = _todo[-1]                                   # le dernier demandé est celui qu'on regarde
        if not f.avance() and f in _todo:
            _todo.remove(f)
    _dis()
    return .01 if _todo else None


def forme(chemin):
    """La forme de ce son, qui se remplit peu à peu"""
    f = _formes.get(chemin)
    if f is None:
        if len(_formes) > 3000:
            _formes.clear()
        f = _formes[chemin] = Forme(chemin)
        _todo.append(f)
        del _todo[:-60]                                 # ceux qu'on a dépassés en défilant ne comptent plus
        for k in [k for k, q in _formes.items() if q.duree is None and q not in _todo]:
            del _formes[k]
        if not bpy.app.timers.is_registered(_mesure):
            bpy.app.timers.register(_mesure, first_interval=.01)
    return f


# ---------------------------------------------------------------- l'écoute
def joue(chemin, part=0.0, force=1.0):
    """Lit ce fichier à partir de cette part, de 0 à 1"""
    import aud
    arrete(False)
    if not os.path.isfile(chemin):
        return False
    try:
        s = aud.Sound(chemin)
        d = s.length / s.specs[0]
    except Exception as e:                              # un fichier illisible
        print("Nemo Kit, écoute d'un son :", e)
        return False
    try:
        h = aud.Device().play(s)
        h.volume = force * FORT[0]
        if part > 0:
            h.position = part * d
    except Exception as e:                              # pas de sortie son sur cet ordinateur : le fichier, lui, va bien
        print("Nemo Kit, écoute d'un son :", e)
        return True
    _joue.update(main=h, chemin=chemin, duree=d)
    if not bpy.app.timers.is_registered(_suit):
        bpy.app.timers.register(_suit, first_interval=.03)
    _dis()
    return True


def force(v):
    if _joue["main"]:
        _joue["main"].volume = v * FORT[0]


def arrete(dis=True):
    h = _joue["main"]
    _joue.update(main=None, chemin=None)
    if h:
        try:
            h.stop()
        except Exception:
            pass
    if dis:
        _dis()


def ici():
    """(le fichier qu'on entend, où il en est de 0 à 1), ou (None, 0)"""
    h = _joue["main"]
    try:
        if h and h.status:
            return _joue["chemin"], min(1.0, h.position / max(_joue["duree"], .01))
    except Exception:
        pass
    return None, 0.0


def _suit():
    """La ligne avance pendant l'écoute"""
    if ici()[0] is None:
        _joue.update(main=None, chemin=None)
        _dis()
        return None
    _dis()
    return .03


def register():
    pass


def unregister():
    arrete(False)
    APRES.clear()
    for f in (_suit, _mesure):
        if bpy.app.timers.is_registered(f):
            bpy.app.timers.unregister(f)
