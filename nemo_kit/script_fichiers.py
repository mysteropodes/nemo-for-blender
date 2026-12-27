"""Les fichiers qu'un script d'After lit, écrit, copie, déplace ou jette. Tout ce qui écrit se demande ici, sur le vrai chemin (script_accord.py)."""
import json
import os
import re
import shutil
import stat
from . import js, machine
from .script_accord import allow, beside, closed, far, real, server

BIN = "@JSXBIN@"


# ---------------------------------------------------------------- lire un script
def decode(b, enc=""):
    if b[:3] == b"\xef\xbb\xbf":
        return b[3:].decode("utf-8", "replace")
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return b.decode("utf-16", "replace")
    if enc.upper() in {"BINARY", "ASCII"}:
        return b.decode("latin-1")
    for e in ("utf-8", "mac_roman"):
        try:
            return b.decode(e)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def source(path, seen=()):
    """Le texte du script, ses #include compris"""
    with open(path, "rb") as f:
        t = decode(f.read()).replace("\r\n", "\n").replace("\r", "\n")
    check(t)

    def inc(m):
        q = m.group(1).strip().strip("\"'<>;")
        q = os.path.join(os.path.dirname(path), os.path.expanduser(q))
        if q in seen or server(path, q) or not os.path.isfile(q):
            return "// fichier absent : " + os.path.basename(q)
        return source(q, (*seen, path))
    t = re.sub(r"^[ \t]*(?://[ \t]*@|#)include[ \t]+(.+)$", inc, t, flags=re.M)
    return bare(t)


def check(t):
    if BIN in t:
        raise ValueError("Ce script est compilé (jsxbin) : son auteur l'a verrouillé, seul son logiciel d'origine sait le lire")


def bare(t):
    """Sans les consignes propres à ExtendScript (#target, #script…)"""
    t = re.sub(r"^[ \t]*#(?:target|targetengine|strict|script|engine|includepath)\b.*$", "", t, flags=re.M)
    return re.sub(r"^#!.*$", "", t)


def repair(s):
    """Le script prêt à lire : libertés d'ExtendScript remises d'aplomb s'il en prend, calculs entre tableaux ([10, 20] + [5, 5]) comme dans After"""
    e = js.Engine(lambda *_a: None, limit=10.0)
    try:
        test = lambda t: not e.run("(function(s){try{new Function(s);return ''}catch(e){return 'non'}})(" + json.dumps(t) + ")")
        good = test(s)
        for f in ("acorn.js", "operators.js", "repair.js"):
            e.run(js.read(f))
        if not good:
            t = e.run(f"__repair({json.dumps(s)})")
            if not test(t):
                return s                               # l'erreur se dira à sa vraie ligne
            s = t
        if len(s) < 600_000:
            t = e.run(f"__rewrite({json.dumps(s)},true)")
            if test(t):
                return t
    except js.Error:
        pass
    finally:
        e.close()
    return s


# ---------------------------------------------------------------- un script en marche


# ---------------------------------------------------------------- demandes du script
def regular(p):
    """Un vrai fichier : lire un port ou un tuyau attendrait sans fin"""
    if not stat.S_ISREG(os.stat(p).st_mode):
        raise ValueError("ce n'est pas un fichier : " + os.path.basename(p))
    return p


def _stat(r, p):
    far(r, p)
    try:
        s = os.stat(p)
        return [2 if os.path.isdir(p) else 1, s.st_mtime, s.st_size]
    except (OSError, ValueError):
        return [0, 0, 0]


def _read(r, p, enc):
    with open(regular(far(r, p)), "rb") as f:
        t = decode(f.read(64_000_000), enc or "")
    if p.lower().endswith((".jsx", ".jsxinc", ".js")):     # lu pour être lancé : « toujours » dépend aussi de lui
        r.text += t
    return t if (enc or "").upper() == "BINARY" else t.replace("\r\n", "\n").replace("\r", "\n")


def _source(r, p):
    """Un autre script, lancé par celui-ci : « toujours » dépend aussi de lui"""
    t = source(regular(far(r, p)))
    r.text += t
    return t


def place(r, p):
    """Le vrai chemin où ce script peut écrire, une fois accordé"""
    p = real(far(r, p))
    closed(r, p)
    if os.path.exists(p) and not os.path.isdir(p):
        regular(p)
    allow(r, "write", p)
    return p


def _write(r, p, t, enc):
    p = place(r, p)
    b = t.encode("latin-1", "replace") if (enc or "").upper() in {"BINARY", "ASCII"} else t.encode("utf-16" if "16" in (enc or "") else "utf-8", "surrogatepass")
    with open(p, "wb") as f:
        f.write(b)
    return True


def sur(fn):
    """Une erreur du disque se dit « faux », comme dans After"""
    def go(*a):
        try:
            return fn(*a)
        except OSError:
            return False
    return go


def _delete(r, p):
    p = beside(far(r, p))
    if not os.path.lexists(p):
        return False
    closed(r, p)
    allow(r, "delete", p)
    return machine.trash(p)


def _copy(r, a, b):
    a, b = (real(far(r, p)) for p in (a, b))
    regular(a)
    b = real(b + "/" + os.path.basename(a)) if os.path.isdir(b) else b
    closed(r, b)
    allow(r, "write", f"{a} → {b}")
    shutil.copy2(a, b)
    return True


def _move(r, a, b):
    a, b = (beside(far(r, p)) for p in (a, b))
    closed(r, a, b)
    allow(r, "write", f"{a} → {b}")
    if os.path.lexists(b):
        return False
    os.rename(a, b)
    return True


def _mkdir(r, p):
    os.makedirs(place(r, p), exist_ok=True)
    return True


def _list(r, p):
    far(r, p)
    try:
        return sorted([[e.name, e.is_dir()] for e in os.scandir(p) if not e.name.startswith(".")], key=lambda q: q[0].lower())
    except OSError:
        return []


OPS = {"stat": _stat, "fread": _read, "fwrite": _write, "mayWrite": lambda r, p: bool(place(r, p)), "list": _list, "source": _source,
       "fdel": sur(_delete), "fcopy": sur(_copy), "fmove": sur(_move), "mkdir": sur(_mkdir)}
