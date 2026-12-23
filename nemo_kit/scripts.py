"""Lancer les scripts d'After (.jsx, .jsxinc, .js) : chacun tourne dans son propre fil avec son moteur JavaScript, et demande au fil principal
tout ce qui touche à Blender. Une boîte de dialogue peut donc attendre un clic sans figer Blender. L'écran est dessiné par script_ui.py."""
import json
import os
import queue
import re
import subprocess
import tempfile
import threading
import traceback
import bpy
from . import js, machine, tl_reprise, units

WINDOWS = "$.os='Windows 10/64 10.0 (64-bit)';system.osName='Windows';system.osVersion='10.0';File.fs=Folder.fs='Windows';app.system='Windows'"
FILES = ("operators.js", "dom.js", "files.js", "scriptui.js")
open_ = []                                             # scripts dont une fenêtre est encore là
BIN = "@JSXBIN@"


def store(name, default):
    p = os.path.join(bpy.utils.extension_path_user(__package__, create=True), name)
    try:
        with open(p, encoding="utf-8") as f:
            return p, json.loads(tl_reprise.words(f.read()))      # un bouton d'avant la 0.7 cite d'anciennes commandes
    except (OSError, ValueError):
        return p, default


def keep(name, data):
    p, _d = store(name, None)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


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
        if q in seen or not os.path.isfile(q):
            return "// fichier absent : " + os.path.basename(q)
        return source(q, (*seen, path))
    t = re.sub(r"^[ \t]*(?://[ \t]*@|#)include[ \t]+(.+)$", inc, t, flags=re.M)
    return bare(t)


def check(t):
    if BIN in t:
        raise ValueError("Ce script est compilé (jsxbin) : son auteur l'a verrouillé, seul After sait le lire")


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
class Closed(Exception):
    pass


class Run:
    count = 0

    def __init__(self, path, dock=False, code=None):
        Run.count += 1
        self.id, self.pick, self.picked, self.seen = Run.count, None, None, False
        self.path, self.dock, self.code = path, dock, code
        self.name = os.path.splitext(os.path.basename(path))[0]
        self.jobs, self.asks = queue.Queue(), queue.Queue()      # vers le fil du script ; vers Blender
        self.ui, self.err, self.log, self.busy, self.dead, self.wait = [], "", [], False, False, None
        self.ok, self.stop, self.timers = set(), False, {}
        self.done = self.button = False                # une étape d'annulation refermée : le travail est fait ; lancé par un bouton
        self.thread = threading.Thread(target=self._loop, name="nemo-kit-script", daemon=True)
        self.thread.start()

    # --- côté script
    def _loop(self):
        try:
            self.js = js.Engine(self._host, *FILES, limit=20.0)
            self.js.run("$.fileName=" + json.dumps(self.path) + ";Folder.current=new Folder(" + json.dumps(os.path.dirname(self.path)) + ");" + (WINDOWS if machine.WIN else ""))
        except Exception as e:
            self.err = str(e)
            self.dead = True
            self.asks.put(("idle", None))
            return
        self._serve(lambda: not self.stop)
        self.dead = True
        self.js.close()
        self.asks.put(("idle", None))

    def _serve(self, alive):
        while alive():
            job = self.jobs.get()
            if job is None:
                self.stop = True
                return
            try:
                self.js.run(*job) if isinstance(job, tuple) else self.js.run(job)
            except js.Error as e:
                if not self.stop:
                    self.err = (f"ligne {e.line} : " if e.line else "") + french(str(e))
            except Exception as e:
                self.err = str(e)
            self._snap()
            if alive():
                self.asks.put(("idle", None))

    def _snap(self):
        try:
            self.ui = json.loads(self.js.run("__ui()"))
            self.log = json.loads(self.js.run("JSON.stringify(__log.slice(-40))"))
            self.done = self.js.run("''+(app.__ends||0)") != "0"
        except Exception as e:
            self.err = self.err or str(e)

    def _host(self, op, *a):
        if self.stop:
            raise Closed("arrêté")
        if op in LOCAL:
            return LOCAL[op](self, *a)
        if op == "modal":
            return self._modal(a[0])
        box = queue.Queue()
        self.asks.put((op, a, box))
        ok, r = box.get()
        if not ok:
            raise ValueError(r)
        return r

    def _modal(self, i):
        """Une boîte de dialogue : le script attend ici, et ses boutons continuent de marcher"""
        old, self.wait = self.wait, i
        self._snap()
        self.asks.put(("idle", None))
        self._serve(lambda: not self.stop and self.js.run(f"__isOpen({i})") == "true")
        self.wait = old
        if self.stop:
            raise Closed("arrêté")
        return None

    # --- côté Blender
    def send(self, code):
        """Donne du travail au script et sert ses demandes jusqu'à ce qu'il ait fini, ou qu'il attende un clic"""
        from . import script_host
        script_host._known.clear()                     # un « annuler » a pu tout recréer entre-temps
        self.jobs.put(code)
        self.busy = True
        try:
            while True:
                try:
                    q = self.asks.get(timeout=30)
                except queue.Empty:
                    if not self.thread.is_alive():
                        break
                    continue
                if q[0] == "idle":
                    break
                op, a, box = q
                try:
                    box.put((True, special(self, op, a) if op in SPECIAL else script_host.host(op, *a)))
                except Exception as e:
                    if not isinstance(e, (ValueError, RuntimeError)):
                        traceback.print_exc()
                    box.put((False, str(e).strip().splitlines()[-1] if str(e).strip() else type(e).__name__))
        finally:
            self.busy = False

    def start(self, pre=""):
        if pre:
            self.send(pre)
        if self.code is not None:
            check(self.code)
        s = repair(bare(self.code.replace("\r\n", "\n").replace("\r", "\n")) if self.code is not None else source(self.path))
        root = "__root" if self.dock else "__G"
        # dans une fonction, pour que « this » soit le volet ; __scope laisse les tâches différées voir les fonctions du script
        self.send((f"(function(){{__scope=function(__s){{return eval(__s)}};{s}\n}}).call({root})", "script"))

    def act(self, i, what, v=None, keys=None):
        self.err = ""
        self.send(f"__act({i},{json.dumps(what)},{json.dumps(v)},{json.dumps(keys or {})})")

    def close(self):
        self.stop = True
        for f in self.timers.values():
            if bpy.app.timers.is_registered(f):
                bpy.app.timers.unregister(f)
        self.jobs.put(None)
        self.asks.put(("idle", None))
        while not self.asks.empty():                   # personne ne doit rester à attendre une réponse
            q = self.asks.get()
            if len(q) == 3:
                q[2].put((False, "arrêté"))
        if self in open_:
            open_.remove(self)


def french(m):
    m = re.sub(r"^(Error|TypeError|ReferenceError|SyntaxError|RangeError): ", "", m)
    m = re.sub(r"Can't find variable: (\S+)", r"« \1 » n'existe pas ici", m)
    m = re.sub(r"(?:null|undefined) is not an object \(evaluating '(.+?)'\)", r"rien à lire dans « \1 » (calque ou propriété absente ?)", m)
    return re.sub(r"(.+) is not a function.*", r"« \1 » n'existe pas ici", m)[:300]


# ---------------------------------------------------------------- fichiers : lire est libre, écrire ou lancer se demande
def allow(run, what, target):
    p, d = store("scripts_autorisations.json", {})
    if what in run.ok or what in d.get(run.path, []):
        return True
    q = {"write": "écrire ou modifier des fichiers", "system": "lancer une commande sur cet ordinateur", "launch": "ouvrir un fichier ou une application", "save": "enregistrer le projet"}[what]
    r = run.js.run(f"(function(){{var r=__ask('Autorisation',{json.dumps(f'Le script « {run.name} » veut {q} :' + chr(10) + str(target)[:400])},[['Refuser',0],['Autoriser cette fois',1],['Toujours pour ce script',2]]);return r||0}})()")
    if r == "2":
        d.setdefault(run.path, []).append(what)
        keep("scripts_autorisations.json", d)
    if r in {"1", "2"}:
        run.ok.add(what)
        return True
    raise ValueError("refusé par l'utilisateur")


def _path(_r, p, cur):
    if not p:
        return ""
    return machine.full(p, cur)


def _stat(_r, p):
    try:
        s = os.stat(p)
        return [2 if os.path.isdir(p) else 1, s.st_mtime, s.st_size]
    except (OSError, ValueError):
        return [0, 0, 0]


def _read(_r, p, enc):
    with open(p, "rb") as f:
        t = decode(f.read(64_000_000), enc or "")
    return t if (enc or "").upper() == "BINARY" else t.replace("\r\n", "\n").replace("\r", "\n")


def _write(r, p, t, enc):
    allow(r, "write", p)
    b = t.encode("latin-1", "replace") if (enc or "").upper() in {"BINARY", "ASCII"} else t.encode("utf-16" if "16" in (enc or "") else "utf-8", "surrogatepass")
    with open(p, "wb") as f:
        f.write(b)
    return True


def _guard(what, fn):
    def go(r, *a):
        allow(r, what, a[0])
        try:
            return fn(*a)
        except OSError:
            return False
    return go


def _copy(a, b):
    import shutil
    shutil.copy2(a, b)
    return True


def _move(a, b):
    if os.path.exists(b):
        return False
    os.rename(a, b)
    return True


def _system(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True, errors="replace", timeout=60, **machine.HUSH)
    return r.stdout + r.stderr


def _list(_r, p):
    try:
        return sorted([[e.name, e.is_dir()] for e in os.scandir(p) if not e.name.startswith(".")], key=lambda q: q[0].lower())
    except OSError:
        return []


def _blob(_r, s):
    """Une image écrite dans le texte du script"""
    import hashlib
    b = s.encode("latin-1", "replace")
    p = os.path.join(tempfile.gettempdir(), "ak_script_" + hashlib.md5(b).hexdigest()[:12] + ".png")
    if not os.path.exists(p):
        with open(p, "wb") as f:
            f.write(b)
    return p


_prefs = {}


def from_after():
    """Les réglages que ses scripts ont déjà enregistrés dans After, version la plus récente. Seulement lus"""
    if not _prefs:
        _prefs[""] = {}
        import glob
        for p in sorted(machine.after("prefs")):
            try:
                with open(p, "rb") as f:
                    b = f.read()
            except OSError:
                continue
            if b'["Settings_' not in b:
                continue
            t = re.sub(r'"\\\n\s*"', "", decode(b).replace("\r\n", "\n").replace("\r", "\n"))      # une longue valeur continue à la ligne
            for name, body in re.findall(r'^\["Settings_([^"]+)"\]\n((?:\t.*\n)*)', t, re.M):
                _prefs.setdefault(name, {}).update(re.findall(r'^\t"([^"]+)" = "(.*)"$', body, re.M))
    return _prefs


def _setting(_r, do, s, k, v=None):
    _p, d = store("scripts_reglages.json", {})
    if do != "put" and k not in d.get(s, {}):
        d = from_after()
    if do == "put":
        d.setdefault(s, {})[k] = v
        keep("scripts_reglages.json", d)
        return None
    return k in d.get(s, {}) if do == "has" else d.get(s, {}).get(k, "")


def _places(r):
    return {**machine.places(), "temp": machine.slashes(tempfile.gettempdir()), "appPackage": machine.slashes(os.path.dirname(r.path))}


def _sleep(_r, ms):
    import time
    time.sleep(min(5, ms / 1000))


LOCAL = {"path": _path, "home": lambda _r, p: machine.short(p), "stat": _stat, "fread": _read, "fwrite": _write, "mayWrite": lambda r, p: allow(r, "write", p), "list": _list,
         "fdel": _guard("write", machine.trash), "fcopy": _guard("write", _copy), "fmove": _guard("write", _move), "mkdir": _guard("write", lambda p: os.makedirs(p, exist_ok=True) or True), "system": _guard("system", _system),
         "launch": _guard("launch", machine.launch), "blob": _blob, "setting": _setting, "places": _places, "sleep": _sleep, "env": lambda _r, n: os.environ.get(n) if n in {"HOME", "USER", "TMPDIR", "LANG", "USERPROFILE", "USERNAME", "APPDATA", "TEMP"} else None, "source": lambda _r, p: source(p)}


# ---------------------------------------------------------------- ce qui demande une fenêtre de Blender
def _later(run, i, ms, again):
    def tick():
        run.timers.pop(i, None) if not again else None
        if run.stop or run.dead:
            return None
        if run.busy or run.wait or units.gesture():
            return .1
        run.send(f"__runTask({i})")
        after(run)
        return max(.03, ms / 1000) if again else None
    run.timers[i] = tick
    bpy.app.timers.register(tick, first_interval=max(.01, ms / 1000))


def special(run, op, a):
    if op == "later":
        return _later(run, *a)
    if op == "file":
        return bpy.data.filepath or None
    if op == "save":
        if not bpy.data.filepath:
            raise ValueError("Enregistrer d'abord le projet une première fois à la main")
        bpy.ops.wm.save_mainfile()
        return True
    if op == "pick":
        run.picked = None
        run.pick = {"do": a[0], "title": a[1], "multi": a[2]}
        return None
    if op == "shot":
        from . import script_host as h
        s = h.scene(a[0])
        s.frame_set(round(h.t2f(s, a[1])))
        old = s.render.filepath, s.render.image_settings.file_format
        s.render.filepath, s.render.image_settings.file_format = a[2], "PNG"
        try:
            bpy.ops.render.render(write_still=True, scene=s.name)
        finally:
            s.render.filepath, s.render.image_settings.file_format = old
        return None
    if op == "render":
        from . import renders, script_host as h
        jobs = [(h.scene(c).name, f) for c, f in a[0]]
        if any(f for _c, f in jobs):
            allow(run, "write", "\n".join(f for _c, f in jobs if f))
        # après le script : le rendu occupe Blender un moment
        go = lambda: renders.script([(bpy.data.scenes[c], f) for c, f in jobs if c in bpy.data.scenes]) and None
        go() if bpy.app.background else bpy.app.timers.register(go, first_interval=.3)
        return None
    raise ValueError(op)


SPECIAL = {"later", "file", "save", "pick", "shot", "render"}


def _pick(run, do, title, multi):
    """Le sélecteur de fichiers de Blender ; le script attend la réponse"""
    box = queue.Queue()
    run.asks.put(("pick", (do, title, multi), box))
    box.get()
    old, run.wait = run.wait, "pick"
    run._snap()
    run.asks.put(("idle", None))
    while not run.stop and run.wait == "pick":
        job = run.jobs.get()
        if job is None:
            run.stop = True
        elif job == "__picked":
            run.wait = None
        else:
            run.asks.put(("idle", None))
    run.wait = old
    if run.stop:
        raise Closed("arrêté")
    return run.picked


def _save(run):
    allow(run, "save", bpy.data.filepath or "projet")
    box = queue.Queue()
    run.asks.put(("save", (), box))
    ok, r = box.get()
    if not ok:
        raise ValueError(r)
    return r


def _shot(run, i, t, p):
    allow(run, "write", p)
    box = queue.Queue()
    run.asks.put(("shot", (i, t, p), box))
    ok, r = box.get()
    if not ok:
        raise ValueError(r)


LOCAL.update(pick=_pick, save=_save, shot=_shot)


# ---------------------------------------------------------------- lancer, répondre
def after(run, op=None):
    """Après chaque passage du script : redessiner, dire ce qui n'a pas marché"""
    from . import script_host, script_ui
    if run.ui or run.wait:
        if run not in open_:
            open_.append(run)
    elif run in open_ or not run.timers:
        run.close()
    script_host.tidy()
    script_ui.refresh(run)
    if op:
        if run.err and run.button and run.done:        # l'action est faite ; ce qui suivait n'était que son panneau
            print(f"{run.name} : {run.err}")
        elif run.err:
            op.report({"WARNING"}, f"{run.name} : {run.err}")
        elif script_host.notes:
            op.report({"INFO"}, f"{run.name} : sans équivalent ici — " + ", ".join(script_host.notes[:4]))


def launch(path, dock=None, code=None, op=None, pre=""):
    from . import script_host
    script_host.notes.clear()
    for r in [r for r in open_ if r.path == path]:     # relancé : l'ancienne fenêtre laisse la place
        r.close()
    r = Run(path, "ScriptUI Panels" in path if dock is None else dock, code)
    r.button = bool(pre)
    r.start(pre)
    after(r, op)
    return r


def answer(run, i, what, v=None, keys=None, op=None):
    from . import script_host
    script_host.notes.clear()
    run.act(i, what, v, keys)
    after(run, op)


def picked(run, paths):
    run.picked = paths
    run.pick = None
    run.send("__picked")
    after(run)


# ---------------------------------------------------------------- la bibliothèque : dossiers d'After et le sien
def folders():
    _p, d = store("scripts_dossiers.json", [])
    L = [q for q in d if os.path.isdir(q)]
    return L + machine.after("Scripts")


_lib = {}


def library(again=False):
    """[(nom, chemin, à ancrer, verrouillé)] sans doublons, le plus récent d'abord"""
    if _lib and not again:
        return _lib["list"]
    out, seen = [], set()
    for root in folders():
        for d, sub, files in os.walk(root):
            sub[:] = sorted(q for q in sub if not q.startswith((".", "(")))
            if d[len(root):].count(os.sep) > 2:
                sub[:] = []
            for f in sorted(files, key=str.lower):
                if f.lower().endswith((".jsx", ".jsxbin")) and not f.startswith(".") and f.lower() not in seen:
                    seen.add(f.lower())
                    p = os.path.join(d, f)
                    try:
                        with open(p, "rb") as h:
                            lock = BIN.encode() in h.read(4096)
                    except OSError:
                        continue
                    out.append((os.path.splitext(f)[0], p, "ScriptUI Panels" in p, lock))
    _lib["list"] = sorted(out, key=lambda q: q[0].lower())
    return _lib["list"]


@bpy.app.handlers.persistent
def _loading(*_a):
    for r in list(open_):
        r.close()


def register():
    bpy.app.handlers.load_pre.append(_loading)


def unregister():
    _loading()
    if _loading in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(_loading)
