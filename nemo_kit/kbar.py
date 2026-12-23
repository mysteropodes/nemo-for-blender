"""La barre de boutons : ses outils à portée de clic, comme KBar dans After. Un bouton lance un script, un bout de code, une expression, un effet ou une commande.
Maj, Alt et Cmd peuvent cacher une autre action derrière le même bouton. Tout est rangé dans boutons.json, dans le dossier de l'utilisateur."""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote
import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from . import fx, panes, scripts, tl_reprise

KINDS = (("CMD", "Commande", "Une commande de la recherche (Ctrl+Espace)"), ("FX", "Effet", "Pose un effet sur les calques choisis"), ("EXPR", "Expression", "Écrit une expression sur les propriétés choisies"),
         ("JS", "Code", "Un bout de script d'After"), ("FILE", "Fichier de script", "Un script .jsx sur le disque"))
MODS = {"ctrl": "Cmd", "alt": "Alt", "shift": "Maj", "altshift": "Alt+Maj", "ctrlalt": "Cmd+Alt", "ctrlshift": "Cmd+Maj", "ctrlaltshift": "Cmd+Alt+Maj"}
MENUS = {2279: ("nemo_kit.add_layer", {"kind": "ADJUST"}), 2538: ("nemo_kit.markers_clear", {}), 2517: ("nemo_kit.kbar_source", {}), 2156: ("nemo_kit.arrange", {"action": "FIT"}), 2732: ("nemo_kit.arrange", {"action": "FITW"}), 2733: ("nemo_kit.arrange", {"action": "FITH"}),
         "fit to comp width": ("nemo_kit.arrange", {"action": "FITW"}), "fit to comp height": ("nemo_kit.arrange", {"action": "FITH"}), "fit to comp": ("nemo_kit.arrange", {"action": "FIT"}), "delete all markers": ("nemo_kit.markers_clear", {}),
         "reveal layer source in project": ("nemo_kit.kbar_source", {})}
FA = "/Library/Application Support/Adobe/CEP/extensions/KBar3"
SOURCE = "~/Library/Preferences/aescripts/kbar/toolbars.json"
EXPR = """(function(){var c=app.project.activeItem,L=c.selectedProperties,n=0;for(var i=0;i<L.length;i++)if(L[i].canSetExpression){L[i].expression=__E;n++}if(!n)alert("Choisir d'abord une propriété dans la timeline");})()"""
_data, _pics, _items = {}, None, []
here = lambda *a: os.path.join(bpy.utils.extension_path_user(__package__, create=True), *a)


# ---------------------------------------------------------------- le fichier
def data():
    if not _data:
        _data.update(scripts.store("boutons.json", {"bars": []})[1])
    return _data


def save():
    scripts.keep("boutons.json", data())
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type in {"NLA_EDITOR", "VIEW_3D"}:
                a.tag_redraw()


def bar(wm=None):
    B = data()["bars"]
    n = (wm or bpy.context.window_manager).ak_bar
    return next((b for b in B if b["name"] == n), B[0] if B else None)


def find(i):
    return next(((b, q) for b in data()["bars"] for q in b["b"] if q.get("id") == i), (None, None))


def new_id():
    data()["last"] = n = data().get("last", 0) + 1
    return n


# ---------------------------------------------------------------- reprendre une barre KBar
def convert(b, root=""):
    """Un bouton de KBar → le nôtre"""
    k, ic, q = b.get("type"), b.get("icon") or {}, {"n": (b.get("name") or "").strip(" \u200b"), "d": (b.get("description") or "").strip()}
    path = lambda p: os.path.join(root, p[7:]) if (p or "").startswith("kzip://") else os.path.expanduser(p or "")
    if k == 8:
        return {"k": "SEP"}
    if k == 0:
        q |= {"k": "EXPR", "v": b.get("expression") or ""}
    elif k == 1:
        q |= {"k": "FILE", "v": path(b.get("filePath")), "a": b.get("argument") or ""}
    elif k == 2:
        q |= {"k": "JS", "v": b.get("script") or "", "a": b.get("argument") or ""}
    elif k == 3:
        q |= {"k": "FX", "v": b.get("matchName") or b.get("displayName") or ""}
    elif k == 5:
        q |= {"k": "MENU", "v": str(b.get("menuCommand") or "")}
    elif k == 4:
        q |= {"k": "NO", "v": path(b.get("presetPath")), "why": "Préréglage d'After (.ffx) : son format est fermé"}
    else:
        q |= {"k": "NO", "v": b.get("extensionId") or "", "why": "Ouvre un panneau d'After"}
    q["i"] = {"t": {0: "txt", 1: "fa", 2: "img"}.get(ic.get("type"), "txt"), "v": ic.get("path") or "", "c": ic.get("color") or ""}
    m = {k: convert(v, root) for k, v in (b.get("modifiers") or {}).items() if v}
    if m:
        q["m"] = m
    return q


def read(path):
    """[(nom de la barre, boutons)] d'un toolbars.json ou d'un .kbar partagé"""
    if path.lower().endswith(".json"):
        with open(path, encoding="utf-8") as f:
            d = json.loads(tl_reprise.words(f.read()))
        return [(t.get("name") or "Barre", [convert(b) for b in t["buttons"]]) for t in d.get("toolbars", [])]
    root = here("boutons_fichiers", os.path.splitext(os.path.basename(path))[0])
    with zipfile.ZipFile(path) as z:
        man = json.loads(tl_reprise.words(z.read("manifest.json").decode("utf-8")))
        for n in z.namelist():                          # seulement les scripts, et jamais en dehors du dossier
            p = os.path.normpath(os.path.join(root, n))
            if p.startswith(root + os.sep) and n.lower().endswith((".jsx", ".jsxbin", ".jsxinc", ".js")):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(z.read(n))
    t = man.get("toolbar") or man
    return [(t.get("name") or os.path.splitext(os.path.basename(path))[0], [convert(b, root) for b in t.get("buttons", [])])]


def bring(path):
    """Ajoute les barres du fichier ; une barre du même nom est remplacée"""
    got, D = read(path), data()
    want = []
    for name, L in got:
        for q in L:
            q["id"] = new_id()
            want += [x["i"] for x in (q, *q.get("m", {}).values()) if x.get("i")]
        old = next((b for b in D["bars"] if b["name"] == name), None)
        if old:
            old["b"] = L
        else:
            D["bars"].append({"name": name, "b": L})
    draw_icons(want)
    save()
    return len(got), sum(q["k"] != "SEP" for _n, L in got for q in L)


# ---------------------------------------------------------------- les icônes
def name_of(ic):
    return hashlib.md5((ic["t"] + ic["v"] + ic["c"]).encode()).hexdigest()[:16]


def _svg(ic, css, glyphs):
    """Le dessin à convertir : le sien, ou un signe de la police d'icônes de KBar déjà installée"""
    if ic["t"] == "img":
        head, _c, body = ic["v"].partition(",")
        if "svg" not in head:
            return base64.b64decode(body), "png"
        t = base64.b64decode(body).decode() if "base64" in head else unquote(body)
        if ic["c"] and "currentColor" in t:
            t = t.replace("currentColor", ic["c"])
        return t.encode(), "svg"
    d, w = glyphs.get(css.get(ic["v"].replace("fa-", ""), ""), (None, 0))
    if d is None:
        return None, ""
    c = re.sub(r"rgba?\((\d+)\D+(\d+)\D+(\d+).*", r"rgb(\1,\2,\3)", ic["c"]) or "#d6dae2"
    x = (1792 - w) / 2
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-60 -60 1912 1912"><g transform="translate({x},1536) scale(1,-1)"><path fill="{c}" d="{d}"/></g></svg>'.encode(), "svg"


def draw_icons(L):
    """Prépare les images des icônes, une fois pour toutes"""
    todo = {name_of(ic): ic for ic in L if ic["t"] != "txt"}
    folder = here("boutons_icones")
    os.makedirs(folder, exist_ok=True)
    todo = {n: ic for n, ic in todo.items() if not os.path.exists(os.path.join(folder, n + ".png"))}
    css, glyphs = {}, {}
    try:
        with open(FA + "/styles/85.css", encoding="utf-8") as f:
            for names, c in re.findall(r'((?:\.fa-[\w-]+:before,?)+)\{content:"(.)"\}', f.read()):
                css |= {n: c for n in re.findall(r"\.fa-([\w-]+):before", names)}
        with open(FA + "/img/fontawesome-webfont.svg", encoding="utf-8") as f:
            for g in re.findall(r"<glyph[^>]*/>", f.read()):
                u, d, w = re.search(r'unicode="&#x([0-9a-f]+);"', g), re.search(r'\sd="([^"]*)"', g), re.search(r'horiz-adv-x="(\d+)"', g)
                if u and d:
                    glyphs[chr(int(u[1], 16))] = d[1], int(w[1]) if w else 1536
    except OSError:
        pass

    def one(n):
        try:
            body, ext = _svg(todo[n], css, glyphs)
            if body is None:
                return
            out = os.path.join(folder, n + ".png")
            with tempfile.TemporaryDirectory() as tmp:
                src = os.path.join(tmp, "a." + ext)
                with open(src, "wb") as f:
                    f.write(body)
                if shutil.which("sips"):
                    subprocess.run(["sips", "-s", "format", "png", "-Z", "64", src, "--out", out], capture_output=True, timeout=20)
                elif ext == "png":
                    shutil.copy(src, out)
        except (ValueError, OSError, subprocess.SubprocessError):
            pass                                        # ce bouton gardera son nom
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(one, todo))


def pic(ic):
    """Numéro de l'icône pour l'interface, 0 si elle n'a pas d'image"""
    if not ic or ic["t"] == "txt" or _pics is None:
        return 0
    n = name_of(ic)
    if n not in _pics:
        p = here("boutons_icones", n + ".png")
        if not os.path.exists(p):
            return 0
        _pics.load(n, p, "IMAGE")
    return _pics[n].icon_id


# ---------------------------------------------------------------- lancer
_locked = {}


def why_not(q):
    """Pourquoi ce bouton ne peut pas marcher ici, ou rien"""
    if q["k"] == "NO":
        return q.get("why", "Pas d'équivalent")
    if q["k"] == "FX" and not effect(q["v"]):
        return "Cet effet n'a pas d'équivalent ici"
    if q["k"] == "MENU" and not menu(q["v"]):
        return "Cette commande de menu n'a pas d'équivalent ici"
    if q["k"] == "JS" and scripts.BIN in q["v"]:
        return "Code verrouillé par son auteur (jsxbin) : seul After sait le lire"
    if q["k"] == "FILE":
        p = q["v"]
        if p not in _locked:
            try:
                with open(p, "rb") as f:
                    _locked[p] = scripts.BIN.encode() in f.read()
            except OSError:
                _locked[p] = None
        if _locked[p] is None:
            return "Fichier introuvable : " + os.path.basename(p)
        if _locked[p]:
            return "Script verrouillé par son auteur (jsxbin) : seul After sait le lire"
    return ""


def effect(name):
    from .script_host import find_fx
    return name if name in fx.FX else find_fx(name)


def menu(v):
    from . import script_host
    n = v.strip().rstrip("….").lower()
    k = int(n) if n.isdigit() else n
    if k in MENUS:
        return MENUS[k]
    i = k if isinstance(k, int) else script_host.menu(v)
    return ("", i) if i and (i in script_host.IDS or i >= 900000) else None


def command(name):
    from .finder import CMDS
    return next((c for c in CMDS if c[0].rstrip("… ") == name.rstrip("… ")), None)


def call(op, args, mode="EXEC_DEFAULT"):
    m, n = op.split(".")
    return getattr(getattr(bpy.ops, m), n)(mode, True, **args)


def press(q, op, context):
    k, v = q["k"], q["v"]
    stop = why_not(q)
    if stop:
        op.report({"WARNING"}, f"{q['n']} : {stop}")
        return {"CANCELLED"}
    if k == "FX":
        call("nemo_kit.fx_add", {"kind": effect(v)})
    elif k == "CMD":
        c = command(v)
        if c is None:
            op.report({"WARNING"}, f"Commande inconnue : {v}")
            return {"CANCELLED"}
        from .finder import run
        run(context, c)
    elif k == "MENU":
        o, a = menu(v)
        if o:
            call(o, a)
        else:
            from .script_host import run_menu
            run_menu(a)
    else:
        code = EXPR.replace("__E", json.dumps(v)) if k == "EXPR" else v if k == "JS" else None
        info = {"argument": q.get("a", ""), "name": q["n"], "id": str(q.get("id", ""))}
        pre = "var kbar={version:'3.1.0',button:" + json.dumps(info) + ",JSON:JSON};"
        scripts.launch(v if k == "FILE" else q["n"] or "Bouton", code=code, op=op, pre=pre)
    return {"FINISHED"}


class AK_OT_kbar_press(bpy.types.Operator):
    bl_idname = "nemo_kit.kbar_press"
    bl_label = "Bouton"
    bl_options = {"UNDO", "INTERNAL"}
    id: IntProperty(options={"HIDDEN"})
    mod: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, _c, p):
        _b, q = find(p.id)
        if not q:
            return "Bouton"
        L = [q["n"] + (" — " + q["d"] if q.get("d") else "")]
        L += [f"{MODS[k]} : {m['n']}" + (" (pas ici)" if why_not(m) else "") for k, m in q.get("m", {}).items()]
        return "\n".join(L + ([why_not(q)] if why_not(q) else []))

    def invoke(self, context, e):
        self.mod = "".join(n for n, on in (("ctrl", e.oskey or e.ctrl), ("alt", e.alt), ("shift", e.shift)) if on)
        return self.execute(context)

    def execute(self, context):
        _b, q = find(self.id)
        if not q:
            return {"CANCELLED"}
        try:
            return press(q.get("m", {}).get(self.mod, q), self, context)
        except (OSError, ValueError, RuntimeError) as e:
            self.report({"ERROR"}, str(e).strip().splitlines()[-1])
            return {"CANCELLED"}


class AK_OT_pane_show(bpy.types.Operator):
    "Ouvrir ce volet dans la colonne de droite"
    bl_idname = "nemo_kit.pane_show"
    bl_label = "Montrer un volet"
    bl_options = {"INTERNAL"}
    name: StringProperty()

    def execute(self, context):
        panes.show(context, self.name, "R")
        return {"FINISHED"}


class AK_OT_markers_clear(bpy.types.Operator):
    "Supprimer tous les marqueurs de la composition"
    bl_idname = "nemo_kit.markers_clear"
    bl_label = "Supprimer tous les marqueurs"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        context.scene.timeline_markers.clear()
        return {"FINISHED"}


class AK_OT_kbar_source(bpy.types.Operator):
    "Choisir dans le projet le fichier source du calque"
    bl_idname = "nemo_kit.kbar_source"
    bl_label = "Montrer la source dans le projet"

    @classmethod
    def poll(cls, context):
        return context.object is not None

    def execute(self, context):
        from .precomp import inner
        o = context.object
        im = next((n.image for m in getattr(o.data, "materials", None) or [] if m and m.node_tree for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)
        name = im.name if im else inner(o).name if inner(o) else o.name
        context.window_manager.ak_search = name
        panes.show(context, "Projet", "L")
        return {"FINISHED"}


# ---------------------------------------------------------------- régler les barres
class AK_OT_kbar_import(bpy.types.Operator):
    "Reprendre les barres de KBar : celles d'After sur cet ordinateur, ou un fichier .kbar partagé"
    bl_idname = "nemo_kit.kbar_import"
    bl_label = "Reprendre ces barres"
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.json;*.kbar", options={"HIDDEN"})
    mine: BoolProperty(options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, _e):
        if self.mine:
            self.filepath = os.path.expanduser(SOURCE)
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        try:
            a, b = bring(self.filepath)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
            self.report({"ERROR"}, f"Fichier illisible : {e}")
            return {"CANCELLED"}
        self.report({"INFO"}, f"{b} boutons repris, {a} barre{'s' if a > 1 else ''}")
        return {"FINISHED"}


def _cmds(self, context, text):
    from .finder import CMDS
    return [c[0] for c in CMDS if text.lower() in c[0].lower()]


def _fx(self, context):
    _items[:] = [(k, v[0], "") for k, v in fx.FX.items()]
    return _items


class AK_OT_kbar_add(bpy.types.Operator):
    "Ajouter un bouton à cette barre, ou changer celui-ci"
    bl_idname = "nemo_kit.kbar_add"
    bl_label = "Bouton"
    id: IntProperty(options={"HIDDEN", "SKIP_SAVE"})
    kind: EnumProperty(name="Action", items=KINDS)
    name: StringProperty(name="Nom")
    cmd: StringProperty(name="Commande", search=_cmds, search_options=set())
    fx: EnumProperty(name="Effet", items=_fx)
    text: StringProperty(name="Texte", description="Taper le code, ou coller un texte copié")
    clip: BoolProperty(name="Prendre le texte copié", description="Le code ou l'expression copié à l'instant, avec ses retours à la ligne")
    path: StringProperty(name="Fichier", subtype="FILE_PATH")
    arg: StringProperty(name="Argument", description="Transmis au script (kbar.button.argument)")
    mark: StringProperty(name="Signe", description="Deux ou trois lettres, ou un emoji ; vide : le nom")

    def invoke(self, context, _e):
        _b, q = find(self.id)
        self.clip = False
        if q:
            self.kind, self.name, self.arg = q["k"] if q["k"] in {k[0] for k in KINDS} else "CMD", q["n"], q.get("a", "")
            self.cmd, self.path = q["v"] if q["k"] == "CMD" else "", q["v"] if q["k"] == "FILE" else ""
            self.text = q["v"] if q["k"] in {"JS", "EXPR"} else ""
            if q["k"] == "FX" and effect(q["v"]):
                self.fx = effect(q["v"])
            self.mark = q["i"]["v"] if q["i"]["t"] == "txt" else ""
        else:
            self.name = self.text = self.path = self.arg = self.mark = self.cmd = ""
        return context.window_manager.invoke_props_dialog(self, width=380, title="Changer le bouton" if q else "Nouveau bouton", confirm_text="OK")

    def draw(self, _c):
        c = self.layout.column()
        c.row(align=True).prop(self, "kind", expand=True)
        c.prop(self, "name")
        c.prop(self, "mark")
        if self.kind in {"JS", "EXPR"}:
            c.prop(self, "text", text="Code" if self.kind == "JS" else "Expression")
            c.prop(self, "clip")
        else:
            c.prop(self, {"CMD": "cmd", "FX": "fx", "FILE": "path"}[self.kind])
        if self.kind in {"JS", "FILE"}:
            c.prop(self, "arg")

    def execute(self, context):
        _b, q = find(self.id)
        v = {"CMD": self.cmd, "FX": self.fx, "FILE": bpy.path.abspath(self.path), "JS": self.text, "EXPR": self.text}[self.kind]
        if self.clip and self.kind in {"JS", "EXPR"}:
            v = context.window_manager.clipboard
        if not v:
            self.report({"WARNING"}, "Rien à lancer : il manque l'action")
            return {"CANCELLED"}
        name = self.name.strip() or {"CMD": v.rstrip("…"), "FX": fx.FX[self.fx][0], "FILE": os.path.splitext(os.path.basename(v))[0]}.get(self.kind, "Bouton")
        if q is None:
            if not bar(context.window_manager):
                data()["bars"].append({"name": "Mes outils", "b": []})
            q = {"id": new_id(), "i": {"t": "txt", "v": "", "c": ""}, "d": ""}
            bar(context.window_manager)["b"].append(q)
        q |= {"k": self.kind, "n": name, "v": v, "a": self.arg}
        if self.mark or q["i"]["t"] == "txt":
            q["i"] = {"t": "txt", "v": self.mark, "c": ""}
        save()
        return {"FINISHED"}


class AK_OT_kbar_edit(bpy.types.Operator):
    "Ranger les boutons"
    bl_idname = "nemo_kit.kbar_edit"
    bl_label = "Ranger les boutons"
    bl_options = {"INTERNAL"}
    do: StringProperty()
    id: IntProperty()
    name: StringProperty(name="Nom")

    @classmethod
    def description(cls, _c, p):
        return {"UP": "Avancer", "DOWN": "Reculer", "DEL": "Enlever ce bouton", "SEP": "Ajouter un séparateur", "BAR": "Nouvelle barre", "BARDEL": "Enlever cette barre et ses boutons", "BARNAME": "Renommer cette barre", "PIN": "Garder cette barre au-dessus de la composition"}.get(p.do, "")

    def invoke(self, context, _e):
        if self.do in {"BAR", "BARNAME"}:
            self.name = bar().get("name", "") if self.do == "BARNAME" and bar() else "Nouvelle barre"
            return context.window_manager.invoke_props_dialog(self, title="Nom de la barre", confirm_text="OK")
        if self.do == "BARDEL":
            return context.window_manager.invoke_confirm(self, _e, title="Enlever la barre", message=f"« {bar()['name']} » et ses {len(bar()['b'])} boutons", confirm_text="Enlever")
        return self.execute(context)

    def execute(self, context):
        wm, D, B = context.window_manager, data(), bar()
        if self.do == "BAR" or self.do == "BARNAME" and B:
            n, k = self.name.strip() or "Barre", 2
            while any(b["name"] == n and b is not (B if self.do == "BARNAME" else None) for b in D["bars"]):
                n, k = f"{self.name.strip()} {k}", k + 1
            if self.do == "BAR":
                D["bars"].append({"name": n, "b": []})
            else:
                if D.get("pin") == B["name"]:
                    D["pin"] = n
                B["name"] = n
            wm.ak_bar = n
        elif self.do == "BARDEL" and B:
            D["bars"].remove(B)
        elif self.do == "PIN" and B:
            D["pin"] = "" if D.get("pin") == B["name"] else B["name"]
        elif self.do == "SEP" and B:
            B["b"].append({"id": new_id(), "k": "SEP"})
        else:
            b, q = find(self.id)
            if q:
                i = b["b"].index(q)
                b["b"].pop(i)
                if self.do != "DEL":
                    b["b"].insert(max(0, i - 1) if self.do == "UP" else i + 1, q)
        save()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def button(l, q, wide=False):
    r = l.row(align=True)
    r.active = not why_not(q)
    n, t = pic(q["i"]), q["i"]["v"] if q["i"]["t"] == "txt" else ""
    text = q["n"] or "Bouton" if wide else "" if n else (t or q["n"] or "?")[:3]
    r.operator("nemo_kit.kbar_press", text=text, icon_value=n, translate=False).id = q["id"]


def strip(l, room=18):
    """La barre épinglée, au-dessus de la composition"""
    D = data()
    b = next((b for b in D["bars"] if b["name"] == D.get("pin")), None)
    if b is None:
        return
    r = l.row(align=True)
    for q in b["b"][:room]:
        r.separator() if q["k"] == "SEP" else button(r, q)


class AK_OT_kbar_open(bpy.types.Operator):
    "Montrer cette barre"
    bl_idname = "nemo_kit.kbar_open"
    bl_label = "Montrer cette barre"
    bl_options = {"INTERNAL"}
    name: StringProperty()

    def execute(self, context):
        context.window_manager.ak_bar = self.name
        return {"FINISHED"}


class AK_MT_bars(bpy.types.Menu):
    bl_label = "Barres"

    def draw(self, context):
        l, B, D = self.layout, bar(), data()
        for b in D["bars"]:
            l.operator("nemo_kit.kbar_open", text=b["name"], translate=False, icon="CHECKMARK" if b is B else "PINNED" if D.get("pin") == b["name"] else "BLANK1").name = b["name"]
        l.separator()
        l.operator_context = "INVOKE_DEFAULT"
        l.operator("nemo_kit.kbar_edit", text="Nouvelle barre", icon="ADD").do = "BAR"


class AK_PT_kbar(bpy.types.Panel):
    bl_label = "Mes boutons"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Boutons"

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context)

    def draw(self, context):
        lay, wm, D = self.layout, context.window_manager, data()
        B = bar(wm)
        if B is None:
            c = lay.column(align=True)
            c.label(text="Un clic, une action.")
            c.label(text="Script, expression, effet, commande…")
            if os.path.exists(os.path.expanduser(SOURCE)):
                lay.operator("nemo_kit.kbar_import", text="Reprendre mes barres KBar", icon="IMPORT").mine = True
            lay.operator("nemo_kit.kbar_import", text="Ouvrir un fichier .kbar…", icon="FILE_FOLDER")
            lay.operator("nemo_kit.kbar_add", text="Nouveau bouton", icon="ADD")
            return
        r = lay.row(align=True)
        r.menu("AK_MT_bars", text=B["name"], translate=False)
        r.operator("nemo_kit.kbar_edit", text="", icon="PINNED" if D.get("pin") == B["name"] else "UNPINNED", depress=D.get("pin") == B["name"]).do = "PIN"
        r.prop(wm, "ak_bar_edit", text="", icon="PREFERENCES")
        r = lay.row(align=True)
        r.prop(wm, "ak_bar_find", text="", icon="VIEWZOOM", placeholder="Rechercher un bouton")
        r.prop(wm, "ak_bar_names", text="", icon="LONGDISPLAY")
        w = wm.ak_bar_find.lower().strip()
        L = [q for q in B["b"] if q["k"] != "SEP"] if not w else [q for b in D["bars"] for q in b["b"] if q["k"] != "SEP" and w in (q["n"] + " " + q.get("d", "")).lower()]
        if wm.ak_bar_edit and not w:
            self.edit(lay, B)
        elif wm.ak_bar_names or w:
            c = lay.column(align=True)
            for q in L[:60]:
                button(c, q, True)
        else:
            unit = 20 * context.preferences.system.ui_scale
            n = max(3, int(context.region.width / unit / 1.75))
            part = []
            for q in [*B["b"], {"k": "SEP"}]:
                if q["k"] != "SEP":
                    part.append(q)
                elif part:
                    g = lay.grid_flow(row_major=True, columns=n, even_columns=True, even_rows=True, align=True)
                    g.scale_y = 1.35
                    for x in part:
                        button(g, x)
                    for _k in range(-len(part) % n):
                        g.label(text="")
                    part = []
        if not L:
            lay.label(text="Aucun bouton")
        lay.operator("nemo_kit.kbar_add", text="Nouveau bouton", icon="ADD")

    def edit(self, lay, B):
        c = lay.column(align=True)
        for q in B["b"]:
            r = c.row(align=True)
            if q["k"] == "SEP":
                r.label(text="———")
            else:
                n = pic(q["i"])
                p = r.operator("nemo_kit.kbar_add", text=q["n"] or "Bouton", icon_value=n, translate=False)
                p.id = q["id"]
            for do, ic in (("UP", "TRIA_UP"), ("DOWN", "TRIA_DOWN"), ("DEL", "X")):
                p = r.operator("nemo_kit.kbar_edit", text="", icon=ic)
                p.do, p.id = do, q["id"]
        r = lay.row(align=True)
        for do, t in (("SEP", "Séparateur"), ("BARNAME", "Renommer"), ("BAR", "Nouvelle barre")):
            r.operator("nemo_kit.kbar_edit", text=t).do = do
        r = lay.row(align=True)
        r.operator("nemo_kit.kbar_import", text="Ouvrir un .kbar…", icon="FILE_FOLDER")
        if os.path.exists(os.path.expanduser(SOURCE)):
            r.operator("nemo_kit.kbar_import", text="Relire KBar", icon="FILE_REFRESH").mine = True
        lay.operator("nemo_kit.kbar_edit", text="Enlever cette barre", icon="TRASH").do = "BARDEL"


_bars = []


def _names(self, context):
    _bars[:] = [(b["name"], b["name"], "") for b in data()["bars"]] or [("-", "-", "")]
    return _bars


classes = (AK_OT_pane_show, AK_OT_markers_clear, AK_OT_kbar_press, AK_OT_kbar_source, AK_OT_kbar_import, AK_OT_kbar_add, AK_OT_kbar_edit, AK_OT_kbar_open, AK_MT_bars, AK_PT_kbar)


def register():
    global _pics
    for c in classes:
        bpy.utils.register_class(c)
    _pics = bpy.utils.previews.new()
    W = bpy.types.WindowManager
    W.ak_bar = EnumProperty(name="Barre", items=_names)
    W.ak_bar_edit = BoolProperty(name="Ranger", description="Changer, déplacer ou enlever les boutons")
    W.ak_bar_names = BoolProperty(name="Montrer les noms")
    W.ak_bar_find = StringProperty(name="Rechercher", description="Dans toutes les barres", options={"TEXTEDIT_UPDATE"})


def unregister():
    global _pics
    W = bpy.types.WindowManager
    del W.ak_bar, W.ak_bar_edit, W.ak_bar_names, W.ak_bar_find
    bpy.utils.previews.remove(_pics)
    _pics = None
    _data.clear()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
