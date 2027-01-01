"""La touche Verr. Maj est-elle enfoncée ? Blender ne le dit pas aux extensions : on le demande au système, sans rien écouter de ce qui se tape. None : ce système ne répond pas"""
import ctypes as C
import glob
import sys

_lu = {}                                                # ce qu'il faut pour demander, ouvert une seule fois


def _mac():
    f = C.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices").CGEventSourceFlagsState
    f.argtypes, f.restype = [C.c_int32], C.c_uint64
    return lambda: bool(f(0) & 0x10000)


def _windows():
    f = C.WinDLL("user32").GetKeyState
    f.argtypes, f.restype = [C.c_int], C.c_short
    return lambda: bool(f(0x14) & 1)


def _linux():
    return _voyants() or _x11()


def _voyants():
    """Les voyants des claviers : ils disent vrai sous X11 comme sous Wayland"""
    L = glob.glob("/sys/class/leds/*::capslock/brightness")

    def lit():
        for p in L:
            try:
                with open(p) as f:
                    if int(f.read()):
                        return True
            except (OSError, ValueError):               # un clavier débranché
                pass
        return False
    return lit if L else None


def _x11():
    X = C.CDLL("libX11.so.6")
    X.XOpenDisplay.restype, X.XOpenDisplay.argtypes = C.c_void_p, [C.c_char_p]
    X.XkbGetState.argtypes = [C.c_void_p, C.c_uint, C.c_void_p]
    d, etat = X.XOpenDisplay(None), (C.c_ubyte * 32)()
    return d and (lambda: X.XkbGetState(d, 0x100, etat) == 0 and bool(etat[6] & 2))      # 6 : les touches de modification en cours ; 2 : Verr. Maj


def enfoncee():
    if "f" not in _lu:
        try:
            _lu["f"] = {"darwin": _mac, "win32": _windows}.get(sys.platform, _linux)()
        except (OSError, AttributeError):
            _lu["f"] = None
    return _lu["f"]() if _lu["f"] else None
