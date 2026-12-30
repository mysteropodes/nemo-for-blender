"""Ce que Blender ne sait pas faire d'une fenêtre détachée : lui donner un nom, la garder au-dessus de la principale, lire et choisir sa place. Demandé directement à macOS ou à Windows.
Sous Linux, Wayland ne laisse pas un programme décider : l'option « Toujours au-dessus » de la fenêtre sert à ça.
Une place est [x, y, largeur, hauteur], bords compris, dans les unités du système."""
import os
from . import machine
from .natif import C

_connues = {}                                           # fenêtre de Blender : celle du système, quand on l'a vue s'ouvrir


# ---------------------------------------------------------------- macOS
class Rect(C.Structure):
    _fields_ = [(k, C.c_double) for k in "xywh"]


def _send(o, name, res=None, *args):
    lib = C.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
    lib.sel_registerName.restype, lib.sel_registerName.argtypes = C.c_void_p, [C.c_char_p]
    f = C.CFUNCTYPE(res or C.c_void_p, C.c_void_p, C.c_void_p, *[type(a) for a in args])(("objc_msgSend", lib))
    return f(o, lib.sel_registerName(name.encode()), *args)


def _class(name):
    lib = C.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
    lib.objc_getClass.restype, lib.objc_getClass.argtypes = C.c_void_p, [C.c_char_p]
    return lib.objc_getClass(name.encode())


def _array(o):
    return [_send(o, "objectAtIndex:", None, C.c_ulong(i)) for i in range(_send(o, "count", C.c_ulong))]


def _cocoa_windows():
    return _array(_send(_send(_class("NSApplication"), "sharedApplication"), "windows"))


def _title(w):
    return (_send(_send(w, "title"), "UTF8String", C.c_char_p) or b"").decode()


class _Mac:
    monte = True                                        # les ordonnées montent

    def liste(self):
        return [n for n in _cocoa_windows() if _send(n, "isVisible", C.c_bool)]

    def ordre(self):
        return _array(_send(_send(_class("NSApplication"), "sharedApplication"), "orderedWindows"))

    def titre(self, n):
        return _title(n)

    def nomme(self, n, name):
        s = _send(_class("NSString"), "stringWithUTF8String:", None, C.c_char_p(name.encode()))
        _send(n, "setTitle:", None, C.c_void_p(s))

    def taille(self, n):
        r = _send(_send(n, "contentView"), "frame", Rect)
        return r.w, r.h

    def principale(self, L, noms, w):
        return next((n for n in L if "Blender" in _title(n)), None)

    def accroche(self, n, top):
        if not _send(n, "parentWindow"):
            _send(top, "addChildWindow:ordered:", None, C.c_void_p(n), C.c_long(1))

    def lieu(self, n):
        r = _send(n, "frame", Rect)
        return [r.x, r.y, r.w, r.h]

    def pose(self, n, r):
        _send(n, "setFrame:display:", None, Rect(*r), C.c_bool(True))

    def estompe(self, n, on):
        _send(n, "setAlphaValue:", None, C.c_double(.45 if on else 1))

    def ecrans(self):
        L = [_send(e, "visibleFrame", Rect) for e in _array(_send(_class("NSScreen"), "screens"))]
        return [[r.x, r.y, r.w, r.h] for r in L]


# ---------------------------------------------------------------- Windows : l'accroche passe par la fenêtre « propriétaire »
class _Windows:
    monte = False

    def __init__(self):
        U, H = C.windll.user32, C.c_void_p
        R = C.POINTER(C.c_long * 4)
        for n, r, a in (("GetWindowThreadProcessId", C.c_uint, [H, C.POINTER(C.c_uint)]), ("GetWindowTextW", C.c_int, [H, C.c_wchar_p, C.c_int]), ("SetWindowTextW", C.c_int, [H, C.c_wchar_p]), ("IsWindowVisible", C.c_int, [H]),
                        ("GetClientRect", C.c_int, [H, R]), ("GetWindow", H, [H, C.c_uint]), ("SetWindowLongPtrW", H, [H, C.c_int, H]), ("GetClassNameW", C.c_int, [H, C.c_wchar_p, C.c_int]),
                        ("GetWindowRect", C.c_int, [H, R]), ("SetWindowPos", C.c_int, [H, H, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint])):
            f = getattr(U, n)
            f.restype, f.argtypes = r, a
        self.U = U

    def _text(self, h, f):
        b = C.create_unicode_buffer(512)
        f(h, b, 512)
        return b.value

    def liste(self):
        L, EACH, U = [], C.WINFUNCTYPE(C.c_int, C.c_void_p, C.c_ssize_t), self.U

        def each(h, _p):
            pid = C.c_uint()
            U.GetWindowThreadProcessId(h, C.byref(pid))
            if pid.value == os.getpid() and U.IsWindowVisible(h) and self._text(h, U.GetClassNameW).startswith("GHOST"):
                L.append(h)
            return 1
        U.EnumWindows.argtypes = [EACH, C.c_ssize_t]
        U.EnumWindows(EACH(each), 0)
        return L

    ordre = liste                                       # EnumWindows va déjà du dessus vers le dessous

    def titre(self, h):
        return self._text(h, self.U.GetWindowTextW)

    def nomme(self, h, name):
        self.U.SetWindowTextW(h, name)

    def taille(self, h):
        r = (C.c_long * 4)()
        self.U.GetClientRect(h, C.byref(r))
        return r[2], r[3]

    def principale(self, L, noms, w):
        return min((h for h in L if self.titre(h) not in noms and h not in _connues.values()), key=lambda h: abs(self.taille(h)[0] - w.width) + abs(self.taille(h)[1] - w.height), default=None)     # ici, Blender compte en vrais pixels

    def accroche(self, h, top):
        if self.U.GetWindow(h, 4) != top:               # 4 : sa propriétaire
            self.U.SetWindowLongPtrW(h, -8, top)

    def lieu(self, h):
        r = (C.c_long * 4)()
        self.U.GetWindowRect(h, C.byref(r))
        return [r[0], r[1], r[2] - r[0], r[3] - r[1]]

    def pose(self, h, r):
        self.U.SetWindowPos(h, None, *(round(v) for v in r), 0x14)       # sans l'activer ni changer l'ordre

    def ecrans(self):
        L, F = [], C.WINFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p, C.POINTER(C.c_long * 4), C.c_ssize_t)

        def each(_m, _dc, r, _p):
            q = r.contents
            L.append([q[0], q[1], q[2] - q[0], q[3] - q[1]])
            return 1
        self.U.EnumDisplayMonitors.argtypes = [C.c_void_p, C.c_void_p, F, C.c_ssize_t]
        self.U.EnumDisplayMonitors(None, None, F(each), 0)
        return L


_os = []


def systeme():
    if not _os:
        _os.append(_Mac() if machine.MAC else _Windows() if machine.WIN else None)
    return _os[0]


# ---------------------------------------------------------------- pour floating
def liste():
    s = systeme()
    return s.liste() if s else []


def apprend(w, avant):
    """La fenêtre du système qui vient de s'ouvrir est celle-ci"""
    neuves = [n for n in liste() if n not in avant]
    if len(neuves) == 1:
        _connues[w.as_pointer()] = neuves[0]


def oublie():
    _connues.clear()


def native(w, nom="", libres=None):
    """Blender ne dit pas quelle fenêtre du système est la sienne : on l'a vue s'ouvrir, ou on la reconnaît à son nom, puis à ses proportions"""
    s = systeme()
    L = liste() if libres is None else libres
    n = _connues.get(w.as_pointer())
    if n in L:
        return n
    k = w.width / max(1, w.height)

    def loin(n):
        a, b = s.taille(n)
        return s.titre(n) != nom, abs(a / max(1, b) - k)
    return min((n for n in L if n not in _connues.values()), key=loin, default=None)


def tient(main, ours):
    """Donne son nom à chaque fenêtre détachée [(fenêtre, nom)] et l'accroche à la principale. Rappelée souvent : Blender remet ses titres"""
    s = systeme()
    if not s or not ours:
        return
    L = s.liste()
    top = s.principale(L, {n for _w, n in ours}, main)
    libres = [n for n in L if n != top]
    for w, nom in ours:
        n = native(w, nom, libres)
        if n is None:
            break
        libres.remove(n)
        if s.titre(n) != nom:
            s.nomme(n, nom)
        if top:
            s.accroche(n, top)


def lieu(w, nom=""):
    n = native(w, nom) if systeme() else None
    return [round(v) for v in systeme().lieu(n)] if n else None


def pose(w, r, nom=""):
    n = native(w, nom) if systeme() else None
    if n and r:
        systeme().pose(n, r)


def dessus():
    """Titres des fenêtres, celle du dessus d'abord ; vide quand le système ne le dit pas"""
    s = systeme()
    return [s.titre(n) for n in s.ordre()] if s else []


def estompe(w, on, nom=""):
    """La fenêtre qu'on déplace laisse voir où elle va tomber. Seulement sur Mac"""
    s = systeme()
    n = native(w, nom) if hasattr(s, "estompe") else None
    if n:
        s.estompe(n, on)


def ecrans():
    s = systeme()
    return s.ecrans() if s else []


def sous_souris(w, x, y, larg, haut):
    """La place d'une fenêtre de cette taille dont le titre tombe sous la souris ; x, y : dans la fenêtre w, depuis le bas"""
    s = systeme()
    n = native(w) if s else None
    if n is None:
        return None
    b, k = s.lieu(n), s.taille(n)[0] / max(1, w.width)
    X, Y = b[0] + x * k - 40, b[1] + y * k if s.monte else b[1] + b[3] - y * k
    return [round(X), round(Y - haut * k + 14 if s.monte else Y - 14), round(larg * k), round(haut * k) + 28]
