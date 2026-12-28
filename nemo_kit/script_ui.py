"""Les fenêtres des scripts d'After, dessinées dans l'onglet « Scripts » de la colonne de droite, et la liste des scripts."""
import json
import os
import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from . import fichiers, panes, reperes, script_accord, scripts
from .lignes_texte import lignes

_nodes = {}                                            # « script_élément » → ce que le script affiche
_items = {}                                            # Blender ne garde pas les textes des menus : c'est à nous de le faire
_page = {}
_pics = None
ROWS = 12


def find(i):
    return next((r for r in scripts.open_ if r.id == i), None)


def redraw():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type in {"NLA_EDITOR", "VIEW_3D"}:
                a.tag_redraw()


# ---------------------------------------------------------------- champs : une case par élément réglable
def _node(self):
    return _nodes.get(self.name, {})


def _tell(self, what, v):
    """La réponse part juste après, hors du dessin, dans une opération annulable"""
    i, _s, e = self.name.partition("_")
    args = {"run": int(i), "eid": int(e), "what": what, "v": json.dumps(v)}

    def go():
        w = bpy.context.window or bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=w):
            bpy.ops.nemo_kit.script_act("EXEC_DEFAULT", True, **args)
    if bpy.app.background:
        go()
    else:
        bpy.app.timers.register(go, first_interval=0)


def _set_s(self, v):
    n = _node(self)
    v = v.replace(" ⏎ ", "\n")
    if n and n.get("s") != v:
        n["s"] = v
        _tell(self, "text", v)


def _set_f(self, v):
    n = _node(self)
    v = max(n.get("lo", 0), min(n.get("hi", 100), v))
    if n and n.get("v") != v:
        n["v"] = v
        _tell(self, "value", v)


def _enum(self, _c):
    L = [(str(k), "—" if q[3] else (" " * 3 * q[1] + (q[0] or " ")), "") for k, q in enumerate(_node(self).get("it", []))] or [("-", " ", "")]
    old = _items.get(self.name)
    if old != L:
        _items[self.name] = L
    return [(a, b, c, k) for k, (a, b, c) in enumerate(_items[self.name])]


def _get_e(self):
    return next((k for k, q in enumerate(_node(self).get("it", [])) if q[2]), 0)


def _set_e(self, v):
    n = _node(self)
    if n.get("it"):
        for k, q in enumerate(n["it"]):
            q[2] = k == v
        _tell(self, "pick", v)


class AK_JsField(bpy.types.PropertyGroup):
    s: StringProperty(get=lambda self: str(_node(self).get("s", "")).replace("\r", "\n").replace("\n", " ⏎ "), set=_set_s, description="Champ du script")
    f: FloatProperty(get=lambda self: float(_node(self).get("v") or 0), set=_set_f, description="Réglage du script")
    e: EnumProperty(items=_enum, get=_get_e, set=_set_e, description="Menu du script")


def _la():
    """L'onglet Motion est-il sous les yeux ? Lui seul a le volet des scripts"""
    return bpy.app.background or any(reperes.at_space(w.workspace) for w in bpy.context.window_manager.windows)


def _montre(i):
    """Met le volet Scripts devant. Hors de l'onglet Motion, le dit : sinon le script attendrait une réponse sans que rien ne se voie"""
    if _la():
        panes.show(bpy.context, "Scripts", "R")
        return
    n = find(i).name

    def dit():
        w = bpy.context.window or bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=w):
            bpy.context.window_manager.popup_menu(lambda m, _c: (m.layout.label(text=f"« {n} » attend une réponse", translate=False), m.layout.label(text="Ouvrir l'onglet Motion : le volet Scripts s'y met devant")), title="Script", icon="INFO")

    def suit():
        if find(i) is None:
            return None
        if not _la():
            return .3
        panes.show(bpy.context, "Scripts", "R")
        redraw()
        return None
    bpy.app.timers.register(dit, first_interval=.05)
    bpy.app.timers.register(suit, first_interval=.3)


def refresh(run):
    """Range l'écran du script pour le dessin ; ouvre l'onglet, ou le sélecteur de fichiers s'il le demande"""
    wm = bpy.context.window_manager
    head = f"{run.id}_"
    for k in [k for k in _nodes if k.startswith(head)]:
        del _nodes[k]

    def walk(L):
        for n in L:
            _nodes[head + str(n["id"])] = n
            walk(n.get("c", ()))
    if run in scripts.open_:
        walk(run.ui)
    want = {k for k, n in _nodes.items() if n["t"] in {"edittext", "slider", "scrollbar", "dropdownlist"}}
    for i in reversed(range(len(wm.ak_js))):
        if wm.ak_js[i].name not in want:
            wm.ak_js.remove(i)
    have = {q.name for q in wm.ak_js}
    for k in want - have:
        wm.ak_js.add().name = k
    if run in scripts.open_ and (not run.seen or run.asked is not None and run.asked is not run.told):
        run.seen, run.told = True, run.asked
        _montre(run.id)
    if run.pick and not bpy.app.background:
        i = run.id

        def go():
            w = bpy.context.window or bpy.context.window_manager.windows[0]
            with bpy.context.temp_override(window=w, area=w.screen.areas[0]):
                bpy.ops.nemo_kit.script_pick("INVOKE_DEFAULT", run=i)
        bpy.app.timers.register(go, first_interval=.05)
    redraw()


# ---------------------------------------------------------------- dessin
def pic(path):
    """Numéro d'icône d'une image du script"""
    global _pics
    if not path or script_accord.server("", path) or not os.path.isfile(path):
        return 0
    if _pics is None:
        _pics = bpy.utils.previews.new()
    if path not in _pics:
        try:
            _pics.load(path, path, "IMAGE")
        except (KeyError, RuntimeError):
            return 0
    return _pics[path].icon_id


def _wide(context):
    return max(18, int(context.region.width / (7.2 * context.preferences.system.ui_scale)))


def _act(lay, run, n, what="click", v=None, **kw):
    q = lay.operator("nemo_kit.script_act", translate=False, **kw)
    q.run, q.eid, q.what, q.v, q.tip = run.id, n["id"], what, json.dumps(v), n.get("tip", "")
    return q


def _rows(L):
    """Une fenêtre placée au pixel : ce qui est à la même hauteur va sur la même ligne"""
    out = []
    for n in sorted(L, key=lambda n: (n["b"][1] + n["b"][3], n["b"][0])):
        m = (n["b"][1] + n["b"][3]) / 2
        r = next((r for r in out if any(q["b"][1] < m < q["b"][3] for q in r)), None)
        r.append(n) if r else out.append([n])
    return [sorted(r, key=lambda n: n["b"][0]) for r in out]


def _group(lay, run, n, wide):
    C = [c for c in n.get("c", ()) if c["vi"]]
    if not C:
        return
    if len(C) > 1 and all(c.get("b") for c in C):
        for r in _rows(C):
            row = lay.row(align=all("button" in c["t"] for c in r)) if len(r) > 1 else lay
            for c in r:
                _draw(row, run, c, wide // len(r))
        return
    if n.get("or") == "row" and n["t"] != "tab" or n["t"] == "group" and n.get("or") != "column" and n.get("or") != "stack":
        total = sum({"button": 14, "iconbutton": 5, "image": 5, "checkbox": 4 + len(c["s"]), "radiobutton": 4 + len(c["s"]), "statictext": len(c["s"])}.get(c["t"], 10) for c in C)
        if len(C) == 2 and C[0]["t"] == "statictext" and C[1]["t"] in {"edittext", "slider", "dropdownlist"}:
            q = lay.split(factor=max(.2, min(.6, (len(C[0]["s"]) + 2) / wide)))
            for c in C:
                _draw(q, run, c, wide // 2)
        elif total > wide * 1.6 and len(C) > 3:         # trop large pour la colonne : on passe à la ligne
            g = lay.grid_flow(columns=0, even_columns=True, align=True)
            for c in C:
                _draw(g, run, c, wide // 2)
        else:
            row = lay.row(align=all("button" in c["t"] or c["t"] == "image" for c in C))
            pics = sum(c["t"] in {"image", "iconbutton"} and not c["s"] for c in C)
            for c in C:
                _draw(row, run, c, (wide - 5 * pics) // max(1, len(C) - pics))
        return
    col = lay.column()
    for c in C:
        _draw(col, run, c, wide)


def _draw(lay, run, n, wide):
    if not n["vi"]:
        return
    t, field = n["t"], bpy.context.window_manager.ak_js.get(f"{run.id}_{n['id']}")
    if not n["en"]:
        lay = lay.column()
        lay.enabled = False
    icon = pic(n.get("im"))
    if t == "statictext":
        c = lay.column(align=True)
        c.scale_y = .8 if len(n["s"]) > wide else 1
        for part in n["s"].replace("\r", "\n").split("\n"):
            for s in lignes(part, max(10, wide)) or [""]:
                c.label(text=s, translate=False)
    elif t in {"button", "iconbutton", "custombutton"}:
        _act(lay, run, n, text=n["s"], icon_value=icon, depress=t == "iconbutton" and n.get("v") is True)
    elif t == "checkbox":
        _act(lay, run, n, text=n["s"], icon="CHECKBOX_HLT" if n.get("v") else "CHECKBOX_DEHLT", emboss=False)
    elif t == "radiobutton":
        _act(lay, run, n, text=n["s"], icon="RADIOBUT_ON" if n.get("v") else "RADIOBUT_OFF", emboss=False)
    elif t == "edittext" and field:
        if n.get("ro"):
            c = lay.box().column(align=True)
            c.scale_y = .8
            for part in str(n["s"]).replace("\r", "\n").split("\n")[:30]:
                for s in lignes(part, max(10, wide - 4)) or [""]:
                    c.label(text=s, translate=False)
        else:
            lay.prop(field, "s", text="")
    elif t in {"slider", "scrollbar"} and field:
        lay.prop(field, "f", text="")
    elif t == "progressbar":
        hi = n.get("hi") or 100
        lay.progress(factor=max(0, min(1, (n.get("v") or 0) / hi)), text=f"{(n.get('v') or 0) / hi * 100:.0f} %")
    elif t == "dropdownlist" and field:
        if n["s"]:
            lay = lay.split(factor=.4)
            lay.label(text=n["s"], translate=False)
        lay.prop(field, "e", text="")
    elif t in {"listbox", "treeview"}:
        box, key = lay.box().column(align=True), f"{run.id}_{n['id']}"
        L = n.get("it", [])
        a = max(0, min(_page.get(key, 0), len(L) - ROWS))
        for k, q in list(enumerate(L))[a:a + ROWS]:
            if q[3]:
                box.separator()
                continue
            r = box.row(align=True)
            r.alignment = "EXPAND"
            _act(r, run, n, "pick", k, text="    " * q[1] + q[0] + ("    " + q[4] if q[4] else ""), depress=q[2], icon="CHECKMARK" if q[5] else "NONE")
        if len(L) > ROWS:
            r = box.row(align=True)
            for s, d in (("TRIA_UP", -ROWS), ("TRIA_DOWN", ROWS)):
                p = r.operator("nemo_kit.script_page", text="", icon=s)
                p.key, p.at = key, max(0, min(len(L) - ROWS, a + d))
            r.label(text=f"{a + 1}–{min(len(L), a + ROWS)} sur {len(L)}")
    elif t == "image":
        if icon:
            lay.label(text="", icon_value=icon)
    elif t == "tabbedpanel":
        C, k = n.get("c", []), max(0, n.get("tab", 0))
        r = lay.row(align=True)
        for i, c in enumerate(C):
            _act(r, run, n, "tab", i, text=c["s"], depress=i == k)
        if C:
            _group(lay.box().column(), run, C[min(k, len(C) - 1)], wide)
    elif t == "panel":
        if not n.get("c"):
            lay.separator(type="LINE")
            return
        b = lay.box().column()
        if n["s"]:
            b.label(text=n["s"], translate=False)
        _group(b, run, n, wide - 4)
    else:
        _group(lay, run, n, wide)


# ---------------------------------------------------------------- opérateurs
class AK_OT_script_act(bpy.types.Operator):
    bl_idname = "nemo_kit.script_act"
    bl_label = "Script"
    bl_options = {"UNDO", "INTERNAL"}
    run: IntProperty()
    eid: IntProperty()
    what: StringProperty()
    v: StringProperty(default="null")
    tip: StringProperty()
    keys: StringProperty(default="{}")

    @classmethod
    def description(cls, _c, p):
        return p.tip or "Bouton du script"

    def invoke(self, context, e):
        self.keys = json.dumps({"altKey": e.alt, "shiftKey": e.shift, "ctrlKey": e.ctrl, "metaKey": e.oskey, "twice": e.value == "DOUBLE_CLICK"})
        return self.execute(context)

    def execute(self, context):
        r = find(self.run)
        if r is None or r.busy:
            return {"CANCELLED"}
        scripts.answer(r, self.eid, self.what, json.loads(self.v), json.loads(self.keys), self)
        return {"FINISHED"}


class AK_OT_script_page(bpy.types.Operator):
    "Voir la suite de la liste"
    bl_idname = "nemo_kit.script_page"
    bl_label = "Suite"
    bl_options = {"INTERNAL"}
    key: StringProperty()
    at: IntProperty()

    def execute(self, _c):
        _page[self.key] = self.at
        redraw()
        return {"FINISHED"}


class AK_OT_script_close(bpy.types.Operator):
    "Fermer ce script"
    bl_idname = "nemo_kit.script_close"
    bl_label = "Fermer le script"
    bl_options = {"INTERNAL"}
    run: IntProperty()

    def execute(self, _c):
        r = find(self.run)
        if r:
            r.close()
            refresh(r)
        return {"FINISHED"}


class AK_OT_script_run(bpy.types.Operator):
    "Lancer ce script"
    bl_idname = "nemo_kit.script_run"
    bl_label = "Lancer un script"
    bl_options = {"UNDO", "INTERNAL"}
    path: StringProperty()

    @classmethod
    def description(cls, _c, p):
        return p.path

    def execute(self, context):
        try:
            scripts.launch(self.path, op=self)
        except (OSError, ValueError) as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        p, d = fichiers.store("scripts_recents.json", [])
        fichiers.keep("scripts_recents.json", ([self.path] + [q for q in d if q != self.path])[:10])
        return {"FINISHED"}


class AK_OT_script_open(bpy.types.Operator):
    "Choisir un script .jsx sur le disque et le lancer"
    bl_idname = "nemo_kit.script_open"
    bl_label = "Exécuter ce script"
    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.jsx;*.jsxinc;*.js", options={"HIDDEN"})

    def invoke(self, context, _e):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, _c):
        return bpy.ops.nemo_kit.script_run("EXEC_DEFAULT", True, path=self.filepath)


class AK_OT_script_folder(bpy.types.Operator):
    "Ajouter un dossier de scripts à la liste"
    bl_idname = "nemo_kit.script_folder"
    bl_label = "Ajouter ce dossier"
    directory: StringProperty(subtype="DIR_PATH")

    def invoke(self, context, _e):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, _c):
        _p, d = fichiers.store("scripts_dossiers.json", [])
        q = os.path.normpath(self.directory)
        if q not in d:
            fichiers.keep("scripts_dossiers.json", d + [q])
        scripts.library(True)
        redraw()
        return {"FINISHED"}


class AK_OT_script_panel(bpy.types.Operator):
    "Montrer les scripts .jsx dans la colonne de droite"
    bl_idname = "nemo_kit.script_panel"
    bl_label = "Volet Scripts"

    def execute(self, context):
        scripts.library(True)
        panes.show(context, "Scripts", "R")
        return {"FINISHED"}


class AK_OT_script_pick(bpy.types.Operator):
    "Le script demande un fichier"
    bl_idname = "nemo_kit.script_pick"
    bl_label = "Choisir"
    bl_options = {"UNDO", "INTERNAL"}
    run: IntProperty(options={"HIDDEN"})
    filepath: StringProperty(subtype="FILE_PATH")
    directory: StringProperty(subtype="DIR_PATH")
    files: CollectionProperty(type=bpy.types.OperatorFileListElement)

    def invoke(self, context, _e):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, _c):
        r = find(self.run)
        if r and r.pick:
            L = [os.path.join(self.directory, f.name) for f in self.files if f.name] if r.pick["multi"] else []
            scripts.picked(r, [os.path.normpath(self.directory)] if r.pick["do"] == "folder" else L or [self.filepath])
        return {"FINISHED"}

    def cancel(self, _c):
        r = find(self.run)
        if r and r.pick:
            scripts.picked(r, None)


# ---------------------------------------------------------------- volets
class _P:
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Scripts"

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context)


class AK_PT_scripts_open(_P, bpy.types.Panel):
    bl_label = "Scripts ouverts"
    bl_order = 0

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context) and bool(scripts.open_)

    def draw(self, context):
        wide = _wide(context)
        for r in reversed(scripts.open_):
            b = self.layout.box()
            row = b.row()
            row.label(text=r.name, icon="CONSOLE", translate=False)
            row.operator("nemo_kit.script_close", text="", icon="X", emboss=False).run = r.id
            if r.err:
                q = b.column(align=True)
                q.alert = True
                q.scale_y = .8
                for k, s in enumerate(lignes(r.err, wide - 6)):
                    q.label(text=s, icon="ERROR" if not k else "BLANK1", translate=False)
            wins = r.ui
            for n in reversed(wins):                   # la dernière boîte ouverte d'abord ; les autres attendent qu'on y réponde
                c = b.column()
                if n["s"] and n["s"] != r.name:
                    c.label(text=n["s"], translate=False)
                c.enabled = not r.wait or n["id"] == r.wait
                _group(c, r, {**n, "or": n.get("or") or "column", "t": "column"}, wide - 4)
            if r.log:
                q = b.column(align=True)
                q.scale_y = .75
                q.enabled = False
                for s in r.log[-4:]:
                    q.label(text=str(s)[:wide * 2], translate=False)


class AK_PT_scripts(_P, bpy.types.Panel):
    bl_label = "Scripts .jsx"
    bl_order = 1

    def draw(self, context):
        wm, lay = context.window_manager, self.layout
        r = lay.row(align=True)
        r.operator("nemo_kit.script_open", text="Exécuter un fichier…", icon="FILE_SCRIPT")
        r.operator("nemo_kit.script_folder", text="", icon="NEWFOLDER")
        L = scripts._lib.get("list")
        if L is None:
            lay.operator("nemo_kit.script_panel", text="Lister mes scripts .jsx", icon="FILE_REFRESH")
            return
        r = lay.row(align=True)
        r.prop(wm, "ak_script_find", text="", icon="VIEWZOOM", placeholder="Rechercher un script")
        r.prop(wm, "ak_script_locked", text="", icon="LOCKED")
        w = wm.ak_script_find.lower()
        L = [q for q in L if w in q[0].lower() and (wm.ak_script_locked or not q[3])]
        key = "biblio"
        a = max(0, min(_page.get(key, 0), len(L) - 20))
        c = lay.column(align=True)
        for n, p, dock, lock in L[a:a + 20]:
            q = c.row(align=True)
            q.enabled = not lock
            q.operator("nemo_kit.script_run", text=n, icon="LOCKED" if lock else "WINDOW" if dock else "PLAY", translate=False).path = p
        if len(L) > 20:
            r = lay.row(align=True)
            for s, d in (("TRIA_UP", -20), ("TRIA_DOWN", 20)):
                p = r.operator("nemo_kit.script_page", text="", icon=s)
                p.key, p.at = key, max(0, min(len(L) - 20, a + d))
            r.label(text=f"{a + 1}–{min(len(L), a + 20)} sur {len(L)}")
        elif not L:
            lay.label(text="Aucun script")


class AK_MT_scripts(bpy.types.Menu):
    bl_label = "Scripts"

    def draw(self, _c):
        l = self.layout
        l.operator("nemo_kit.script_open", text="Exécuter un fichier de script…", icon="FILE_SCRIPT")
        l.operator("nemo_kit.script_panel", text="Volet Scripts", icon="WINDOW")
        L = [p for p in fichiers.store("scripts_recents.json", [])[1] if os.path.exists(p)]
        if L:
            l.separator()
        for p in L:
            l.operator("nemo_kit.script_run", text=os.path.splitext(os.path.basename(p))[0], translate=False).path = p


classes = (AK_JsField, AK_OT_script_act, AK_OT_script_page, AK_OT_script_close, AK_OT_script_run, AK_OT_script_open, AK_OT_script_folder, AK_OT_script_panel, AK_OT_script_pick, AK_PT_scripts_open, AK_PT_scripts, AK_MT_scripts)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    W = bpy.types.WindowManager
    W.ak_js = CollectionProperty(type=AK_JsField, options={"SKIP_SAVE"})
    W.ak_script_find = StringProperty(name="Rechercher", options={"SKIP_SAVE", "TEXTEDIT_UPDATE"})
    W.ak_script_locked = BoolProperty(name="Montrer aussi les scripts verrouillés (jsxbin)", options={"SKIP_SAVE"})


def unregister():
    global _pics
    W = bpy.types.WindowManager
    for n in ("ak_js", "ak_script_find", "ak_script_locked"):
        delattr(W, n)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if _pics is not None:
        bpy.utils.previews.remove(_pics)
        _pics = None
