"""ctypes, ou de quoi s'en passer. Le Python d'un Blender pour iPad peut être construit sans lui : le kit s'ouvre quand même, et chaque moteur se dit absent au lieu d'empêcher tout le reste.
On écrit « from .natif import C » au lieu de « import ctypes as C »."""


class _Sorte(type):
    def __mul__(cls, _n):
        return cls


class Rien(metaclass=_Sorte):
    """Une sorte de nombre ou de structure qu'on peut nommer et déclarer, sans jamais s'en servir"""

    def __init__(self, *_a):
        pass


class _Biblios:
    """C.cdll : rien ne s'ouvre"""

    @staticmethod
    def LoadLibrary(nom):
        return ouvre(nom)


def ouvre(nom, *_a, **_k):
    raise OSError(f"ce Blender ne sait pas ouvrir {nom}")


class Absent:
    """Les noms de ctypes que le kit lit en s'ouvrant. windll n'y est pas : il n'existe que sous Windows"""
    Structure, CDLL, cdll = Rien, staticmethod(ouvre), _Biblios

    def __getattr__(self, nom):
        if nom.startswith("c_"):
            return Rien
        if nom in {"POINTER", "CFUNCTYPE"}:
            return lambda *_a: Rien
        raise AttributeError(nom)


try:
    import ctypes as C
except ImportError:
    C = Absent()
LA = not isinstance(C, Absent)                          # ctypes est-il là ?
