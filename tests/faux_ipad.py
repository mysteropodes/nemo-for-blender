"""Fait passer un Blender d'ordinateur pour celui d'un iPad, pour essayer le kit sans iPad. À copier sous le nom sitecustomize.py dans le site-packages d'un Blender réservé à cela.
Il imite ce que dit la construction officielle pour iOS : Python se dit « darwin », l'appareil « iPad13,4 », ctypes manque, et le kit ne peut lancer aucun programme.
FAUX_IPAD=ctypes laisse ctypes. Il n'imite ni l'écran tactile, ni la mémoire, ni la carte graphique d'un iPad : seul un vrai iPad les juge."""
import os
import platform
import subprocess
import sys
import types


class _Sans:
    """Ce Python est construit sans ctypes. Les outils des essais, lancés après le kit, y ont droit"""

    @staticmethod
    def find_spec(nom, _chemin=None, _cible=None):
        if nom.split(".")[0] in {"ctypes", "_ctypes"} and not _passe(lambda g: os.sep + "tests" + os.sep in g.get("__file__", "")):
            raise ModuleNotFoundError(f"No module named {nom!r}", name=nom)


def _passe(dit):
    """L'appel passe-t-il par un fichier que dit() reconnaît ?"""
    f = sys._getframe(2)
    while f:
        if dit(f.f_globals):
            return True
        f = f.f_back
    return False


_vrai, _init = os.uname(), subprocess.Popen.__init__


def _popen(self, *a, **k):
    if _passe(lambda g: ".nemo_kit" in g.get("__name__", "")):
        print("FAUX IPAD : programme refusé", a[:1], flush=True)
        raise PermissionError(1, "Operation not permitted")
    _init(self, *a, **k)


if os.environ.get("FAUX_IPAD") != "ctypes":
    sys.meta_path.insert(0, _Sans)
sys.modules["_scproxy"] = types.SimpleNamespace(_get_proxy_settings=dict, _get_proxies=dict)
os.uname = lambda: os.uname_result(("Darwin", _vrai.nodename, "24.0.0", "Darwin", "iPad13,4"))
platform.uname.cache_clear() if hasattr(platform.uname, "cache_clear") else setattr(platform, "_uname_cache", None)
subprocess.Popen.__init__ = _popen
sys.platform = "darwin"
