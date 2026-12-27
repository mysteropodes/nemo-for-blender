"""Moteur JavaScript, pour les expressions et les scripts d'After. Sur Mac : JavaScriptCore, celui du système. Sous Windows et Linux : QuickJS-ng,
livré avec le kit (dossier wheels, sources dans moteur). NEMO_KIT_JS=<bibliothèque> essaie QuickJS sur n'importe quelle machine ;
NEMO_KIT_JS=kit prend celui du dossier wheels, même sur Mac."""
import ctypes as C
import glob
import hashlib
import json
import os
import re
import sys
import sysconfig
import threading
import zipfile
from . import langue, rangement

HERE = os.path.join(os.path.dirname(__file__), "js")
_lib = None
_verrou = threading.Lock()                              # un script a son propre fil : il ne doit pas voir le moteur à moitié chargé


class Error(Exception):
    def __init__(self, text, line=0):
        super().__init__(text)
        self.line = line


V = C.c_void_p
LATE = "trop long : sans doute une boucle sans fin"
WALL = "function __host(s){var r=__host0(s);if(r.slice(0,9)=='{\"__err\":')throw Error(JSON.parse(r).__err);return r}"


class Mac:
    """JavaScriptCore"""
    CB = C.CFUNCTYPE(V, V, V, V, C.c_size_t, C.POINTER(V), C.POINTER(V))

    @staticmethod
    def load():
        os.environ.setdefault("JSC_usePollingTraps", "1")       # sans quoi une boucle sans fin ne s'arrête jamais dans Blender
        J = C.CDLL("/System/Library/Frameworks/JavaScriptCore.framework/JavaScriptCore")
        for n, r, a in (("JSGlobalContextCreate", V, [V]), ("JSGlobalContextRelease", None, [V]), ("JSContextGetGlobalObject", V, [V]), ("JSContextGetGroup", V, [V]),
                        ("JSStringCreateWithUTF8CString", V, [C.c_char_p]), ("JSStringRelease", None, [V]), ("JSEvaluateScript", V, [V, V, V, V, C.c_int, C.POINTER(V)]),
                        ("JSObjectMakeFunctionWithCallback", V, [V, V, Mac.CB]), ("JSObjectSetProperty", None, [V, V, V, V, C.c_uint, V]), ("JSObjectGetProperty", V, [V, V, V, V]),
                        ("JSValueToStringCopy", V, [V, V, V]), ("JSStringGetMaximumUTF8CStringSize", C.c_size_t, [V]), ("JSStringGetUTF8CString", C.c_size_t, [V, C.c_char_p, C.c_size_t]),
                        ("JSValueMakeString", V, [V, V]), ("JSValueIsObject", C.c_bool, [V, V])):
            f = getattr(J, n)
            f.restype, f.argtypes = r, a
        return J

    def __init__(self, J, ask, limit):
        self.J, self.c = J, J.JSGlobalContextCreate(None)
        self.limit(limit)

        def call(ctx, _fn, _this, _n, args, _exc):
            q = self._str(ask(self._text(args[0])))
            v = J.JSValueMakeString(ctx, q)
            J.JSStringRelease(q)
            return v
        self._cb, q = self.CB(call), self._str("__host0")
        J.JSObjectSetProperty(self.c, J.JSContextGetGlobalObject(self.c), q, J.JSObjectMakeFunctionWithCallback(self.c, q, self._cb), 0, None)
        J.JSStringRelease(q)

    def limit(self, seconds):
        f = getattr(self.J, "JSContextGroupSetExecutionTimeLimit", None)
        if f:
            f.restype, f.argtypes = None, [V, C.c_double, V, V]
            f(self.J.JSContextGetGroup(self.c), seconds, None, None)

    def _str(self, s):
        return self.J.JSStringCreateWithUTF8CString(s.replace("\0", "").encode("utf-8", "replace"))

    def _text(self, v):
        s = self.J.JSValueToStringCopy(self.c, v, None)
        if not s:
            return ""
        n = self.J.JSStringGetMaximumUTF8CStringSize(s)
        b = C.create_string_buffer(n)
        self.J.JSStringGetUTF8CString(s, b, n)
        self.J.JSStringRelease(s)
        return b.value.decode("utf-8", "replace")

    def run(self, src, url):
        e, q, u = V(), self._str(src), self._str(url) if url else None
        v = self.J.JSEvaluateScript(self.c, q, None, u, 1, C.byref(e))
        self.J.JSStringRelease(q)
        if u:
            self.J.JSStringRelease(u)
        if v and not e.value:
            return self._text(v)
        line = 0
        if e.value and self.J.JSValueIsObject(self.c, e):
            def get(n):
                k = self._str(n)
                r = self._text(self.J.JSObjectGetProperty(self.c, e, k, None))
                self.J.JSStringRelease(k)
                return r
            m = re.search(r"\bscript:(\d+)", get("stack"))       # la ligne dans le script lancé, pas dans nos propres fichiers
            try:
                line = int(m.group(1)) if m else int(float(get("line")))
            except ValueError:
                pass
        text = self._text(e) if e.value else ""
        raise Error(LATE if not text or "execution terminated" in text else text, line)

    def close(self):
        self.J.JSGlobalContextRelease(self.c)


class Quick:
    """QuickJS-ng, derrière la petite porte de moteur/nemo_js.c."""
    CB = C.CFUNCTYPE(None, V, C.c_size_t)
    # RegExp.$1 et les siens : du vieux JavaScript que les scripts d'After emploient encore
    OLD = "(function(){var P=RegExp.prototype,ex=P.exec,m=null;P.exec=function(s){var r=ex.call(this,s);if(r)m=r;return r};for(var i=1;i<10;i++)(function(i){Object.defineProperty(RegExp,'$'+i,{configurable:true,get:function(){return m&&m[i]||''}})})(i);" \
          "[['lastMatch',function(){return m?m[0]:''}],['leftContext',function(){return m?m.input.slice(0,m.index):''}],['rightContext',function(){return m?m.input.slice(m.index+m[0].length):''}],['input',function(){return m?m.input:''}]," \
          "['lastParen',function(){return m&&m.length>1?m[m.length-1]||'':''}]].forEach(function(q){Object.defineProperty(RegExp,q[0],{configurable:true,get:q[1]})})})();"

    @staticmethod
    def path():
        p = os.environ.get("NEMO_KIT_JS")
        return p if p and p != "kit" else own(*shipped())

    @staticmethod
    def load():
        J = C.CDLL(Quick.path())
        for n, r, a in (("nj_new", V, [Quick.CB, C.c_double]), ("nj_free", None, [V]), ("nj_limit", None, [V, C.c_double]), ("nj_reply", None, [V, C.c_char_p, C.c_size_t]),
                        ("nj_run", C.c_int, [V, C.c_char_p, C.c_size_t, C.c_char_p]), ("nj_text", V, [V, C.POINTER(C.c_size_t)]), ("nj_stack", C.c_char_p, [V])):
            f = getattr(J, n)
            f.restype, f.argtypes = r, a
        return J

    def __init__(self, J, ask, limit):
        self.J, self.old = J, False

        def call(p, n):
            b = ask(C.string_at(p, n).decode("utf-8", "replace")).encode("utf-8", "replace")
            J.nj_reply(self.c, b, len(b))
        self._cb = self.CB(call)
        self.c = J.nj_new(self._cb, limit)
        self.run(read("quickjs.js"), None)

    def limit(self, seconds):
        self.J.nj_limit(self.c, seconds)

    def run(self, src, url):
        if not self.old and re.search(r"\bRegExp\.(\$\d|lastMatch|lastParen|leftContext|rightContext|input)", src):
            self.old = True
            self.run(self.OLD, None)
        raw = not src.startswith("__said(")
        b, n = src.replace("\0", "").encode("utf-8", "replace"), C.c_size_t()
        bad = self.J.nj_run(self.c, b, len(b), url.encode() if url else None)
        p = self.J.nj_text(self.c, C.byref(n))
        text = C.string_at(p, n.value).decode("utf-8", "replace") if p else ""
        if not bad:
            return text
        if bad == 2:
            raise Error(LATE)
        stack = (self.J.nj_stack(self.c) or b"").decode("utf-8", "replace")
        at = re.search(r"\bscript:(\d+)", stack) or re.search(r":(\d+):\d+", stack)
        here = re.match(r"\s*at .*?([^\s(:]+):\d+:\d+", stack)
        try:                                            # le nom de ce qui manque se lit dans le code, à l'endroit de l'erreur
            text = self.run(f"__said({json.dumps(text)},{json.dumps(stack)},{json.dumps(src if here and here.group(1) == (url or 'nemo') else '')})", None) if raw else text
        except Error:
            pass
        raise Error(text, int(at.group(1)) if at else 0)

    def close(self):
        self.J.nj_free(self.c)


def shipped():
    """(nom, contenu) du moteur de cette machine : dans la roue livrée avec le kit, sinon là où Blender l'a dépliée"""
    a = sysconfig.get_platform().split("-")             # win-amd64, linux-x86_64… : celui de ce Blender, qui peut être un Blender x64 sur un Windows ARM
    for p in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "wheels", "nemo_js-*.whl"))):
        if re.search(rf"-(?:many)?{a[0]}_(?:.*_)?{a[-1]}\.whl$", p):
            with zipfile.ZipFile(p) as z:
                n = next(n for n in z.namelist() if n.endswith((".dll", ".so", ".dylib")))
                return os.path.basename(n), z.read(n)
    import nemo_js
    with open(nemo_js.LIB, "rb") as f:
        return os.path.basename(nemo_js.LIB), f.read()


def own(name, data):
    """Notre copie du moteur, la seule qu'on ouvre. Windows verrouille une bibliothèque ouverte : si c'était celle de Blender, il ne pourrait plus la remplacer
    quand on éteint, rallume ou met à jour le kit, et ne la remettrait jamais. Le nom suit le contenu : une nouvelle version s'écrit à côté de l'ancienne."""
    import bpy
    d = rangement.dossier("moteur")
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


def lib():
    """(bibliothèque, sorte de moteur) ou False"""
    global _lib
    with _verrou:
        if _lib is None:
            kind = Mac if sys.platform == "darwin" and not os.environ.get("NEMO_KIT_JS") else Quick
            try:
                _lib = (kind.load(), kind)
            except (OSError, AttributeError, ImportError, ValueError, StopIteration, zipfile.BadZipFile) as e:
                _lib = False
                print("Nemo Kit : moteur JavaScript absent :", type(e).__name__, e)      # la raison, pour un signalement
    return _lib


def available():
    return bool(lib())


def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return langue.js(f.read())


class Engine:
    """Un monde JavaScript à part. host(op, …) répond aux __host(JSON) du script ; limit : secondes avant d'arrêter une boucle sans fin"""

    def __init__(self, host, *files, limit=2.0):
        J, kind = lib()
        self.fail = None

        def ask(t):
            try:
                return json.dumps(host(*json.loads(t)))
            except Exception as e:                      # l'erreur Python ressort en erreur JavaScript, avec son message
                self.fail = e
                return json.dumps({"__err": str(e) or type(e).__name__})
        self.c = kind(J, ask, limit)
        self.run(WALL)
        for f in files:
            self.run(read(f))

    def limit(self, seconds):
        self.c.limit(seconds)

    def run(self, src, url=None):
        return self.c.run(src, url)

    def call(self, name, *args):
        return self.run(f"{name}({','.join(json.dumps(a) for a in args)})")

    def close(self):
        if self.c:
            self.c.close()
            self.c = None
