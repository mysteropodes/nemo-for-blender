"""Ranger les volets à sa façon : chaque volet change de place, d'onglet, de colonne, part dans une fenêtre ou se cache ; la barre d'outils passe à gauche, à droite ou en haut.
On prend un volet par les quatre points de son titre : glisser le déplace, cliquer ouvre son menu. La disposition vaut pour tous les projets, et plusieurs se gardent sous un nom.
Tant qu'on n'a rien déplacé, les volets sont ceux de toujours : même ordre, mêmes identifiants, rien n'est réinscrit."""
import copy
import hashlib
import json
import bpy
from bpy.props import EnumProperty, StringProperty
from . import floating, kease, panes, peek, units, vue_tournee
from .gfx import Pen, text, width
from .style import rgb
from .units import T

FILE = "disposition.json"
START = {"L": [["Projet", ["AK_PT_project"]], ["Effets", ["AK_PT_controls"]]],
         "R": [["Outils", ["AK_PT_tools"]], ["Shapper", ["AK_PT_rig"]], ["Suivi", ["AK_PT_track"]], ["Rendu", ["AK_PT_queue"]], ["Boutons", ["AK_PT_kbar"]],
               ["Propriétés", ["AK_PT_selected", "AK_PT_tween", "AK_PT_align", "AK_PT_text", "AK_PT_presets", "AK_PT_layers", "AK_PT_comp"]],
               ["Scripts", ["AK_PT_scripts_open", "AK_PT_scripts"]], ["Texte", ["AK_PT_text_presets", "AK_PT_animators"]]],
         "F": [], "hidden": [], "bar": "LEFT", "kease": "R"}
SHORT = {"AK_PT_presets": "Préréglages", "AK_PT_text": "Caractère", "AK_PT_comp": "Compo", "AK_PT_layers": "Calques", "AK_PT_tools": "Outils", "AK_PT_controls": "Effets", "AK_PT_kbar": "Boutons", "AK_PT_queue": "Rendu"}
SIDE = {"L": "Colonne de gauche", "R": "Colonne de droite"}
_class = {}                                             # volet : sa classe
_born = {}                                              # volet : ce que sa classe disait avant nous
_where = {}                                             # volet : « L », « R », « F:onglet », ou absent s'il est caché
_now, _saved = {}, {}                                   # disposition en cours, dispositions gardées
_done = [""]                                            # disposition déjà appliquée
_todo = {}                                              # à faire une fois les volets en place : onglet à montrer
menu_of = [""]                                          # volet dont le menu est ouvert


# ---------------------------------------------------------------- la disposition
def _own(k):
    return SHORT.get(k, label(k))


def _recode(d, write):
    """Dans le fichier, un onglet porte l'identifiant de son volet, pas son nom : la disposition survit à un changement de langue"""
    N = {**{_own(k): k for k in reversed(_class)}, **{n: L[0] for s in "LR" for n, L in START[s]}}
    back = {**{"@" + k: _own(k) for k in _class}, **{"@" + L[0]: n for s in "LR" for n, L in START[s]}}
    d = copy.deepcopy(d)
    for s in "LRF":
        for t in d.get(s) or []:
            t[0] = "@" + N[t[0]] if write and t[0] in N else t[0] if write else back.get(t[0], t[0])
    return d


def _keep():
    store({"now": _recode(_now, True), "saved": {n: _recode(d, True) for n, d in _saved.items()}})


def store(data=None):
    import os
    p = os.path.join(bpy.utils.extension_path_user(__package__, create=True), FILE)
    if data is None:
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return data


def tidy(d):
    """Une disposition toujours complète : ce qui n'existe plus s'en va, un volet nouveau rejoint son onglet d'origine"""
    d = {**copy.deepcopy(START), **copy.deepcopy(d or {})}
    seen = set()

    def keep(L):
        out = [k for k in L if isinstance(k, str) and k in _class and k not in seen]
        seen.update(out)
        return out
    d["hidden"] = keep(d["hidden"])
    d["F"] = [[t[0], q, *t[2:4]] for t in d["F"] if len(t) == 4 and (q := keep(t[1]))]
    for s in "LR":
        d[s] = [[t[0], q] for t in d[s] if (q := keep(t[1]))]
    for s in "LR":
        names = [n for n, _L in START[s]]
        for name, L in START[s]:
            for i, k in enumerate(L):
                if k in _class and k not in seen:
                    seen.add(k)
                    t = next((t for q in "LR" for t in d[q] if t[0] == name), None)
                    if t:
                        t[1].insert(i, k)
                    else:                               # juste après l'onglet qui le précédait
                        before = [j for j, t in enumerate(d[s]) if t[0] in names[:names.index(name)]]
                        d[s].insert(max(before, default=-1) + 1, [name, [k]])
    for k in _class:                                    # un volet que cette table ne connaît pas encore
        if k not in seen:
            name = _born[k]["bl_category"]
            t = next((t for q in "LR" for t in d[q] if t[0] == name), None)
            t[1].append(k) if t else d["R"].append([name, [k]])
    d["bar"] = d["bar"] if d["bar"] in {"LEFT", "RIGHT", "TOP"} else "LEFT"
    d["kease"] = d["kease"] if d["kease"] in {"L", "R"} else "R"
    return d


def tabs(d):
    """(côté, onglet) de toute la disposition"""
    return [(s, t) for s in "LRF" for t in d[s]]


def find(d, k):
    """(côté, onglet, rang) d'un volet, ou None"""
    return next(((s, t, t[1].index(k)) for s, t in tabs(d) if k in t[1]), None)


def label(k):
    return _class[k].bl_label


def fresh(d, k):
    """Le nom d'un onglet à lui tout seul"""
    n, used, i = _own(k), {t[0] for _s, t in tabs(d)}, 2
    out = n
    while out in used:
        out, i = f"{n} {i}", i + 1
    return out


def take(d, k):
    """Retire un volet de sa place"""
    for s, t in tabs(d):
        if k in t[1]:
            t[1].remove(k)
            if not t[1]:
                d[s].remove(t)
    if k in d["hidden"]:
        d["hidden"].remove(k)


def put(d, k, side, tab=None, at=None):
    """Pose un volet : dans un onglet au rang donné, ou dans son propre onglet"""
    old = find(d, k)
    if tab and old and old[1][0] == tab and at is not None and old[2] < at:
        at -= 1
    alone = old and len(old[1][1]) == 1 and old[1][0]
    take(d, k)
    t = next((t for t in d[side] if t[0] == tab), None) if tab else None
    if t is None:
        t = [alone or fresh(d, k), []]
        d[side].append(t)
    t[1].insert(len(t[1]) if at is None else at, k)
    return t[0]


def home(tab):
    """Où se trouve aujourd'hui un onglet que le code appelle par son nom d'origine : (nom, côté)"""
    k = next((L[0] for s in "LR" for n, L in START[s] if n == tab and L[0] in _class), None)
    q = find(_now, k) if k and _now else None
    if q:
        return q[1][0], q[0] if q[0] != "F" else "F:" + q[1][0]
    return tab, None


def reveal(tab):
    """Un volet caché qu'on demande revient à sa place d'origine"""
    k = next((L[0] for s in "LR" for n, L in START[s] if n == tab), None)
    if k in _now.get("hidden", ()):
        d = copy.deepcopy(_now)
        d["hidden"].remove(k)
        commit(d, k)


# ---------------------------------------------------------------- pour les volets
def here(cls, context):
    """Ce volet a-t-il sa place dans cette zone ?"""
    s = panes.side(context)
    return bool(s) and _where.get(cls.__name__) == s


# ---------------------------------------------------------------- appliquer
def on_top():
    return bool(_now) and _now["bar"] == "TOP"


def _places(d):
    return {k: "F:" + t[0] if s == "F" else s for s, t in tabs(d) for k in t[1]}


def _rank(d):
    """Ce qui décide du rangement des volets, sans la barre ni Kease"""
    return [[s, t[0], t[1]] for s, t in tabs(d)] + [["hidden", "", sorted(d["hidden"])]]


def _mark(d):
    a = _rank(d)
    return "" if a == _rank(tidy({})) else hashlib.md5(json.dumps(a).encode()).hexdigest()[:6]


def _shut():
    """Les volets repliés, pour qu'ils le restent"""
    out = set()
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            for r in a.regions if panes.side_of(a) else ():
                if r.type == "UI":
                    for q in peek.panels(r):
                        if q[6]:
                            out.add(next((k for k in _class if q[0] == k or q[0].startswith(k + "_") and q[0][len(k) + 1:] in _done), q[0]))
    return out


def apply():
    """Réinscrit les volets à leur nouvelle place. Un identifiant propre à chaque disposition : Blender range alors les volets dans cet ordre, et retrouve l'état de chacun quand on y revient"""
    mark = _mark(_now)
    if mark == _done[0]:
        _where.clear()
        _where.update(_places(_now))
        return False
    shut = _shut() if not bpy.app.background else set()
    order = [k for _s, t in tabs(_now) for k in t[1]] + list(_now["hidden"])
    for k in order:
        bpy.utils.unregister_class(_class[k])
    _where.clear()
    _where.update(_places(_now))
    if not mark:                                        # la disposition d'usine : exactement ce que disent les classes
        _restore()
        order = list(_class)
    else:
        for i, k in enumerate(order):
            c, q = _class[k], find(_now, k)
            opt = set(_born[k].get("bl_options") or ()) - {"DEFAULT_CLOSED"}
            if q and len(q[1][1]) > 1:
                opt.discard("HIDE_HEADER")              # plusieurs volets dans l'onglet : chacun a besoin de son titre
            c.bl_idname, c.bl_category, c.bl_order, c.bl_options = f"{k}_{mark}", q[1][0] if q else _born[k]["bl_category"], i, opt | ({"DEFAULT_CLOSED"} if k in shut else set())
    for k in order:
        bpy.utils.register_class(_class[k])
    _done[0] = mark
    return True


def _restore():
    for k, c in _class.items():
        for a in ("bl_idname", "bl_category", "bl_order", "bl_options"):
            if a in _born[k]["own"]:
                setattr(c, a, _born[k]["own"][a])
            elif a in vars(c):
                delattr(c, a)


def commit(d, show=None, save=True):
    """Nouvelle disposition ; les volets bougent juste après, jamais pendant un dessin"""
    _now.clear()
    _now.update(tidy(d))
    if save:
        _keep()
    if show:
        _todo["show"] = show
    if not bpy.app.timers.is_registered(_step):
        bpy.app.timers.register(_step, first_interval=.01)


def _step():
    front = _todo.get("front") or [r.active_panel_category for w in bpy.context.window_manager.windows for a in w.screen.areas if panes.side_of(a) in ("L", "R") for r in a.regions if r.type == "UI"]
    _todo["front"] = front                              # deux changements de suite : le second garde les onglets d'avant le premier
    apply()
    k = _todo.pop("show", None)
    q = find(_now, k) if k else None

    def back():                                         # les onglets qui étaient devant y restent, où qu'ils soient passés
        _todo.pop("front", None)
        for s in "LR":
            for t in _now[s]:
                if t[0] in front:
                    panes.front(t[0], s)
        if q:
            panes.front(q[1][0], q[0] if q[0] != "F" else "F:" + q[1][0])
    bpy.app.timers.register(back, first_interval=.15)
    try:
        watch()
    except (RuntimeError, ReferenceError, StopIteration):
        pass
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


# ---------------------------------------------------------------- ce que les zones doivent suivre
def _viewers():
    for w in bpy.context.window_manager.windows:
        if units.at_space(w.workspace):
            for a in w.screen.areas:
                if a.type == "VIEW_3D":
                    yield w, a


def _bar():
    """La barre d'outils du bon côté. En haut, c'est l'en-tête de la compo qui la dessine"""
    want = _now["bar"]
    for w, a in _viewers():
        sp, r = a.spaces.active, next((q for q in a.regions if q.type == "TOOLS"), None)
        if r is None:
            continue
        moved = w.screen.get("ak_barre", "LEFT")
        if want == moved and (want == "LEFT" or sp.show_region_toolbar == (want != "TOP")):
            continue
        with bpy.context.temp_override(window=w, screen=w.screen, area=a, region=r):
            if want != "TOP" and r.alignment != want:
                bpy.ops.screen.region_flip()
            sp.show_region_toolbar = want != "TOP"
        w.screen["ak_barre"] = want


def watch():
    """Deux fois par seconde : une fenêtre fermée rend son volet, une colonne vidée se referme, une colonne qui se remplit revient"""
    if not _now or floating._todo:
        return
    lost = [t for t in _now["F"] if not floating.floating("F:" + t[0])]
    if lost and not _todo.get("window"):
        d = copy.deepcopy(_now)
        for t in lost:
            _dock(d, t[0])
        commit(d)
        return
    w = floating.main()
    if not units.at_space(w.workspace) or w.screen.show_fullscreen:
        return
    _bar()
    for q, a in _viewers():
        vue_tournee.settle(a, q.scene)
    for s in "LR":
        dock = floating.docked(s)
        if dock and not _now[s]:
            w.screen["ak_vide_" + s] = True
            floating._do(lambda s=s: floating._remove(s))
            return
        if _now[s] and w.screen.get("ak_vide_" + s):
            del w.screen["ak_vide_" + s]
            if not dock and not floating.floating(s):
                floating.attach(s)
                return
    a, t = floating.docked("KEASE"), floating.docked("TIME")
    if a and t and ("L" if a.x < t.x else "R") != _now["kease"] and w.screen.get("ak_kease", "R") != _now["kease"]:
        w.screen["ak_kease"] = _now["kease"]
        floating._do(lambda: floating._remove("KEASE"), lambda: None, lambda: floating._split("KEASE"), lambda: floating._fill("KEASE"))


# ---------------------------------------------------------------- gestes de rangement
def _dock(d, tab):
    """Rend un onglet détaché à sa colonne"""
    t = next((t for t in d["F"] if t[0] == tab), None)
    if t:
        d["F"].remove(t)
        d[t[2]].insert(min(t[3], len(d[t[2]])), t[:2])


def detach(k):
    """Un volet dans sa propre fenêtre"""
    d = copy.deepcopy(_now)
    s, t, _i = find(d, k)
    if s == "F" or _todo.get("window"):
        return
    if len(t[1]) > 1:
        name = put(d, k, s)
        t = next(q for q in d[s] if q[0] == name)
    i = d[s].index(t)
    d[s].remove(t)
    d["F"].append([t[0], t[1], s, i])
    _todo["window"] = True

    def open_():
        try:
            floating.window("F:" + t[0], s)
            commit(d, k)
        finally:
            _todo.pop("window", None)
    floating._do(open_)


def move(k, do):
    d = copy.deepcopy(_now)
    q = find(d, k)
    if do == "HIDE":
        take(d, k)
        d["hidden"].append(k)
        return commit(d)
    if do == "SHOW":
        if k in d["hidden"]:                            # tidy() le remet à sa place d'origine
            d["hidden"].remove(k)
        return commit(d, k)
    if q is None:
        return None
    s, t, i = q
    if do in {"UP", "DOWN"}:
        j = i + (1 if do == "DOWN" else -1)
        if 0 <= j < len(t[1]):
            t[1][i], t[1][j] = t[1][j], t[1][i]
    elif do in {"TAB_UP", "TAB_DOWN"}:
        L = d[s]
        i, j = L.index(t), L.index(t) + (1 if do == "TAB_DOWN" else -1)
        if 0 <= j < len(L):
            L[i], L[j] = L[j], L[i]
    elif do == "TAB_SIDE" and s != "F":
        d[s].remove(t)
        d["L" if s == "R" else "R"].append(t)
    elif do == "OWN":
        put(d, k, s if s != "F" else t[2])
    elif do in {"L", "R"}:
        put(d, k, do)
    elif do == "DOCK" and s == "F":
        _todo["shut"] = t[0]
        name = t[0]
        _dock(d, name)
        floating._do(lambda: floating._close("F:" + name))
    return commit(d, k)


def button(l, context):
    """Dans une fenêtre qui ne montre qu'un onglet : le remettre à sa place"""
    s = panes.side(context)
    if s.startswith("F:"):
        k = next((k for k, w in _where.items() if w == s), "")
        o = l.operator("nemo_kit.arrange_pane", text="", icon="FULLSCREEN_EXIT", emboss=False)
        o.pane, o.do = k, "DOCK"
        return True
    return False


class AK_OT_arrange_pane(bpy.types.Operator):
    "Ranger ce volet ailleurs. La disposition vaut pour tous les projets"
    bl_idname = "nemo_kit.arrange_pane"
    bl_label = "Ranger un volet"
    bl_options = {"INTERNAL"}
    pane: StringProperty()
    do: StringProperty()
    tab: StringProperty()

    @classmethod
    def description(cls, context, p):
        return {"DOCK": "Remettre ce volet à sa place dans la fenêtre principale", "TOGGLE": "Afficher ou cacher ce volet", "HIDE": "Cacher ce volet. Il revient par Fenêtre > Disposition > Volets affichés"}.get(p.do, cls.__doc__)

    def execute(self, context):
        if self.pane not in _class:
            return {"CANCELLED"}
        if self.do == "FLOAT":
            detach(self.pane)
        elif self.do == "INTO":
            d = copy.deepcopy(_now)
            s = next((s for s, t in tabs(d) if t[0] == self.tab), None)
            if s:
                put(d, self.pane, s, self.tab)
                commit(d, self.pane)
        elif self.do == "TOGGLE":
            move(self.pane, "SHOW" if self.pane in _now["hidden"] else "HIDE")
        else:
            move(self.pane, self.do)
        return {"FINISHED"}


class AK_OT_layout(bpy.types.Operator):
    "Disposition des volets"
    bl_idname = "nemo_kit.layout"
    bl_label = "Disposition"
    do: EnumProperty(items=[("RESET", "Réinitialiser la disposition", ""), ("SWAP", "Échanger les deux colonnes", ""), ("BAR", "Barre d'outils", ""), ("KEASE", "Kease", ""),
                            ("LOAD", "Reprendre une disposition", ""), ("DROP", "Supprimer une disposition", "")])
    name: StringProperty()

    @classmethod
    def description(cls, context, p):
        return {"RESET": "Remettre tous les volets, la barre d'outils et Kease à leur place d'origine. Les dispositions gardées restent",
                "SWAP": "Projet et Effets à droite, Propriétés à gauche, et inversement"}.get(p.do, cls.__doc__)

    def execute(self, context):
        d = copy.deepcopy(_now)
        if self.do in {"RESET", "LOAD"}:
            for t in d["F"]:                            # les fenêtres ouvertes se referment, leurs volets rejoignent la disposition
                floating._do(lambda n=t[0]: floating._close("F:" + n))
            d = {} if self.do == "RESET" else _saved.get(self.name, {})
        elif self.do == "SWAP":
            d["L"], d["R"] = d["R"], d["L"]
        elif self.do == "BAR":
            d["bar"] = self.name
        elif self.do == "KEASE":
            d["kease"] = self.name
        elif self.do == "DROP":
            _saved.pop(self.name, None)
        commit(d)
        return {"FINISHED"}


class AK_OT_layout_save(bpy.types.Operator):
    "Garder la disposition des volets sous un nom, pour tous les projets"
    bl_idname = "nemo_kit.layout_save"
    bl_label = "Enregistrer la disposition"
    name: StringProperty(name="Nom", default="Ma disposition")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=280, confirm_text="Enregistrer")

    def draw(self, context):
        self.layout.prop(self, "name")

    def execute(self, context):
        n = self.name.strip()
        if not n:
            return {"CANCELLED"}
        d = copy.deepcopy(_now)
        for t in list(d["F"]):                          # une fenêtre ne se garde pas : son volet est noté à sa place dans la colonne
            _dock(d, t[0])
        _saved[n] = d
        _keep()
        self.report({"INFO"}, f"Disposition gardée : {n}")
        return {"FINISHED"}


# ---------------------------------------------------------------- à la souris : les quatre points du titre
drag = {}                                               # volet tenu, place visée


def _ui(context):
    r = context.region
    return r if context.area and r and r.type == "UI" and panes.side_of(context.area) else None


def _name(idname):
    return next((k for k in _class if idname == (k if not _done[0] else f"{k}_{_done[0]}")), None)


def _under(w, x, y):
    """La zone et sa région sous la souris, dans cette fenêtre"""
    for a in w.screen.areas:
        if a.x <= x < a.x + a.width and a.y <= y < a.y + a.height:
            return a, next((r for r in a.regions if r.type != "WINDOW" and r.width > 1 and r.height > 1 and r.x <= x < r.x + r.width and r.y <= y < r.y + r.height), None) or next((r for r in a.regions if r.type == "WINDOW"), None)
    return None, None


class AK_OT_pane_grip(bpy.types.Operator):
    "Déplacer un volet par les points de son titre"
    bl_idname = "nemo_kit.pane_grip"
    bl_label = "Déplacer un volet"
    bl_options = {"INTERNAL"}

    @classmethod
    def poll(cls, context):
        return bool(_now) and _ui(context) is not None

    def invoke(self, context, event):
        u, x, y = context.preferences.system.ui_scale, event.mouse_region_x, event.mouse_region_y
        q = next((q for q in peek.panels(context.region) if q[5] <= y <= q[4] and q[3] - 19 * u <= x <= q[3]), None)
        k = _name(q[0]) if q else None
        if k is None:
            return {"PASS_THROUGH"}                     # tout le reste appartient à Blender
        self.k, self.x, self.y, self.far = k, event.mouse_x, event.mouse_y, False
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        w = context.window
        if event.type == "MOUSEMOVE":
            if not self.far and max(abs(event.mouse_x - self.x), abs(event.mouse_y - self.y)) > 5 * context.preferences.system.ui_scale:
                self.far = True
                w.cursor_modal_set("HAND")
                context.workspace.status_text_set("Déposer entre deux volets, sur les onglets, ou dans la compo pour détacher. Échap : annuler")
            if self.far:
                self.aim(w, event.mouse_x, event.mouse_y)
            return {"RUNNING_MODAL"}
        stop = event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS"
        if not stop and not (event.type == "LEFTMOUSE" and event.value == "RELEASE"):
            return {"RUNNING_MODAL"}
        to = dict(drag)
        drag.clear()
        if self.far:
            w.cursor_modal_restore()
            context.workspace.status_text_set(None)
        _redraw(w)
        if stop:
            return {"CANCELLED"}
        if not self.far:
            menu_of[0] = self.k
            bpy.ops.wm.call_menu(name="AK_MT_pane")
            return {"FINISHED"}
        self.drop(to)
        return {"FINISHED"}

    def aim(self, w, x, y):
        """Où tomberait le volet"""
        a, r = _under(w, x, y)
        s, u = panes.side_of(a) if a else "", bpy.context.preferences.system.ui_scale
        drag.clear()
        drag.update(k=self.k, region=r.as_pointer() if r else 0, x=x - r.x if r else 0, y=y - r.y if r else 0, do="")
        if s and r and r.type == "UI":
            L = [(q, n) for q in peek.panels(r) if (n := _name(q[0]))]
            edge = max((q[3] for q, _n in L), default=r.width - 24 * u)
            if drag["x"] > edge + 2 * u or not L:
                drag.update(do="TAB", side=s, x0=edge + 2 * u)
            else:
                at = next((i for i, (q, _n) in enumerate(L) if drag["y"] > (q[2] + q[4]) / 2), len(L))
                line = L[at][0][4] + 2 * u if at < len(L) else L[-1][0][2] - 4 * u
                drag.update(do="IN", side=s, tab=r.active_panel_category, before=L[at][1] if at < len(L) else None, after=L[-1][1], line=line, x0=L[0][0][1], x1=edge)
        elif a and a.type == "VIEW_3D" and not w.parent:
            left, right = x < a.x + 90 * u, x > a.x + a.width - 90 * u
            side = "L" if left and not floating.docked("L") else "R" if right and not floating.docked("R") else None
            drag.update(do="EDGE", side=side, x0=a.x - r.x, x1=a.x + a.width - r.x) if side else drag.update(do="FLOAT")
        _redraw(w)

    def drop(self, to):
        d = copy.deepcopy(_now)
        if to.get("do") == "FLOAT":
            detach(self.k)
        elif to.get("do") in {"TAB", "EDGE"} and to["side"] in ("L", "R"):
            q = find(d, self.k)
            if q and q[0] == to["side"] and len(q[1][1]) == 1:
                return
            put(d, self.k, to["side"])
            commit(d, self.k)
        elif to.get("do") == "IN":
            s = to["side"] if to["side"] in ("L", "R") else "F"
            t = next((t for t in d[s] if t[0] == to["tab"]), None)
            if t:                                       # rang parmi tous les volets de l'onglet, même ceux qui ne se montrent pas en ce moment
                at = t[1].index(to["before"]) if to["before"] in t[1] else t[1].index(to["after"]) + 1 if to["after"] in t[1] else len(t[1])
                put(d, self.k, s, t[0], at)
                commit(d, self.k)


def _redraw(w):
    for a in w.screen.areas:
        if a.type in {"VIEW_3D", "NLA_EDITOR"}:
            for r in a.regions:
                if r.type in {"UI", "WINDOW"}:
                    r.tag_redraw()


def _draw():
    """La place visée, et le nom du volet à côté de la souris"""
    if not drag:
        return
    r = bpy.context.region
    u, blue, p = T().px if T() else (lambda v: v), rgb("3D6BFF"), Pen()
    if drag["region"] != r.as_pointer():
        return
    do = drag["do"]
    if do == "IN":
        p.rect(drag["x0"], drag["line"] - u(1.5), drag["x1"], drag["line"] + u(1.5), blue, u(1.5))
    elif do == "TAB":
        p.rect(drag["x0"], u(2), r.width - u(1), r.height - u(2), blue[:3] + (.35,), u(4))
    elif do == "EDGE":
        x = drag["x0"] if drag["side"] == "L" else drag["x1"] - u(90)
        p.rect(max(0, x), 0, min(r.width, x + u(90)), r.height, blue[:3] + (.25,))
    n = label(drag["k"])
    tip = {"TAB": "nouvel onglet", "EDGE": "nouvelle colonne", "FLOAT": "détacher"}.get(do, "")
    t = f"{n} : {tip}" if tip else n
    w = width(t, u(11)) + u(16)
    x, y = min(drag["x"] + u(12), r.width - w - u(4)), max(u(4), drag["y"] - u(26))
    x = max(u(4), x)
    p.rect(x, y, x + w, y + u(20), rgb("26262C"), u(5), blue, u(1))
    p.flush()
    text(x + u(8), y + u(6), t, u(11), rgb("FFFFFF"))


# ---------------------------------------------------------------- menus
def _op(l, k, do, text, icon="BLANK1", **more):
    o = l.operator("nemo_kit.arrange_pane", text=text, icon=icon)
    o.pane, o.do = k, do
    for n, v in more.items():
        setattr(o, n, v)


class AK_MT_pane(bpy.types.Menu):
    """Tout ce qu'on peut faire d'un volet"""
    bl_label = "Volet"

    def draw(self, context):
        k = getattr(context, "ak_pane", "") or menu_of[0]
        k = k if isinstance(k, str) else k.string
        l, q = self.layout, find(_now, k)
        if k not in _class:
            return
        l.label(text=label(k))
        l.separator()
        if q is None:
            _op(l, k, "SHOW", "Afficher")
            return
        s, t, i = q
        if s == "F":
            _op(l, k, "DOCK", "Rattacher", "FULLSCREEN_EXIT")
        else:
            _op(l, k, "FLOAT", "Détacher dans une fenêtre", "WINDOW")
            o = "L" if s == "R" else "R"
            _op(l, k, o, "Passer dans la colonne de gauche" if o == "L" else "Passer dans la colonne de droite")
            if len(t[1]) > 1:
                _op(l, k, "OWN", "Mettre dans son propre onglet")
            l.context_string_set("ak_pane", k)
            l.menu("AK_MT_pane_into", icon="BLANK1")
        if len(t[1]) > 1:
            c = l.column()
            c.enabled = i > 0
            _op(c, k, "UP", "Monter", "TRIA_UP")
            c = l.column()
            c.enabled = i < len(t[1]) - 1
            _op(c, k, "DOWN", "Descendre", "TRIA_DOWN")
        if s != "F":
            l.separator()
            j = _now[s].index(t)
            c = l.column()
            c.enabled = j > 0
            _op(c, k, "TAB_UP", "Monter l'onglet")
            c = l.column()
            c.enabled = j < len(_now[s]) - 1
            _op(c, k, "TAB_DOWN", "Descendre l'onglet")
            if len(t[1]) > 1:
                _op(l, k, "TAB_SIDE", "Passer tout l'onglet de l'autre côté")
        l.separator()
        _op(l, k, "HIDE", "Masquer", "HIDE_ON")
        l.menu("AK_MT_layout", icon="BLANK1")


def _which(context):
    k = getattr(context, "ak_pane", None)
    return k if isinstance(k, str) else getattr(k, "string", "") or menu_of[0]


class AK_MT_pane_into(bpy.types.Menu):
    bl_label = "Ranger avec"

    def draw(self, context):
        k, last = _which(context), None
        for s, t in tabs(_now):
            if s != "F" and k not in t[1]:
                if last and last != s:
                    self.layout.separator()
                last = s
                _op(self.layout, k, "INTO", t[0], tab=t[0])


class AK_MT_panes(bpy.types.Menu):
    """Coché : affiché. Un clic le cache ou le ramène"""
    bl_label = "Volets affichés"

    def draw(self, context):
        for s in "LRF":
            if _now[s]:
                self.layout.label(text=SIDE.get(s, "Dans une fenêtre"))
            for t in _now[s]:
                for k in t[1]:
                    _op(self.layout, k, "TOGGLE", label(k), "CHECKMARK")
        if _now["hidden"]:
            self.layout.label(text="Cachés")
        for k in _now["hidden"]:
            _op(self.layout, k, "TOGGLE", label(k))


class AK_MT_pane_move(bpy.types.Menu):
    bl_label = "Déplacer un volet"

    def draw(self, context):
        for s, t in tabs(_now):
            for k in t[1]:
                r = self.layout.row()
                r.context_string_set("ak_pane", k)
                r.menu("AK_MT_pane", text=label(k), icon="BLANK1")


class AK_MT_layout_drop(bpy.types.Menu):
    bl_label = "Supprimer une disposition"

    def draw(self, context):
        for n in _saved:
            o = self.layout.operator("nemo_kit.layout", text=n, icon="TRASH", translate=False)
            o.do, o.name = "DROP", n


class AK_MT_layout(bpy.types.Menu):
    bl_label = "Disposition"

    def draw(self, context):
        l = self.layout
        l.operator_context = "INVOKE_DEFAULT"

        def line(do, name, text, on=False):
            o = l.operator("nemo_kit.layout", text=text, icon="CHECKMARK" if on else "BLANK1")
            o.do, o.name = do, name
        line("SWAP", "", "Échanger les deux colonnes")
        l.menu("AK_MT_pane_move", icon="BLANK1")
        l.menu("AK_MT_panes", icon="BLANK1")
        l.separator()
        for k, n in (("LEFT", "Barre d'outils à gauche"), ("TOP", "Barre d'outils en haut"), ("RIGHT", "Barre d'outils à droite")):
            line("BAR", k, n, _now["bar"] == k)
        if kease.there():
            l.separator()
            for k, n in (("L", "Kease à gauche de la timeline"), ("R", "Kease à droite de la timeline")):
                line("KEASE", k, n, _now["kease"] == k)
        l.separator()
        for n in _saved:
            o = l.operator("nemo_kit.layout", text=n, icon="CHECKMARK" if tidy(_saved[n]) == _now else "BLANK1", translate=False)
            o.do, o.name = "LOAD", n
        l.operator("nemo_kit.layout_save", text="Enregistrer la disposition…", icon="ADD")
        if _saved:
            l.menu("AK_MT_layout_drop", icon="BLANK1")
        line("RESET", "", "Réinitialiser la disposition")


FIND = [(n, "Workspace, disposition, panneaux, volets, ranger, colonnes, " + e, "nemo_kit.layout", {"do": do, "name": v}, 0) for do, v, n, e in (
    ("RESET", "", "Réinitialiser la disposition", "reset workspace, reset layout"), ("SWAP", "", "Échanger les deux colonnes", "swap columns, gauche, droite"),
    ("BAR", "TOP", "Barre d'outils en haut", "toolbar top"), ("BAR", "LEFT", "Barre d'outils à gauche", "toolbar left"), ("BAR", "RIGHT", "Barre d'outils à droite", "toolbar right"))]
FIND.append(("Enregistrer la disposition…", "save workspace, save layout, panneaux, volets", "nemo_kit.layout_save", {}, 0))


# ---------------------------------------------------------------- inscription
classes = (AK_OT_arrange_pane, AK_OT_layout, AK_OT_layout_save, AK_OT_pane_grip, AK_MT_pane, AK_MT_pane_into, AK_MT_panes, AK_MT_pane_move, AK_MT_layout_drop, AK_MT_layout)
_handles = []
_key = []


def _collect():
    """Tous les volets de nos colonnes, dans leur ordre d'origine"""
    L = []
    for c in bpy.types.Panel.__subclasses__():
        L += [c, *c.__subclasses__()]
    known = [k for s in "LR" for _n, q in START[s] for k in q]
    mine = {c.__name__: c for c in L if c.__module__.startswith(__package__ + ".") and c.is_registered and c.bl_space_type == "NLA_EDITOR" and c.bl_region_type == "UI"}
    _class.clear()
    _class.update({k: mine[k] for k in [*[k for k in known if k in mine], *[k for k in mine if k not in known]]})
    _born.clear()
    for k, c in _class.items():
        _born[k] = {"bl_category": c.bl_category, "bl_options": getattr(c, "bl_options", None), "own": {a: vars(c)[a] for a in ("bl_idname", "bl_category", "bl_order", "bl_options") if a in vars(c)}}


def _start():
    d = store()
    _saved.clear()
    try:
        _saved.update({k: _recode(v, False) for k, v in (d.get("saved") or {}).items()})
        commit(_recode(d.get("now") or {}, False), save=False)
    except (TypeError, IndexError, KeyError, AttributeError):       # fichier abîmé : la disposition d'origine
        _saved.clear()
        commit({}, save=False)


def register():
    _collect()
    for c in classes:
        bpy.utils.register_class(c)
    _now.clear()
    _now.update(tidy({}))
    _where.clear()
    _where.update(_places(_now))
    _done[0] = ""
    if bpy.app.background:
        return
    _start()
    _handles.append((bpy.types.SpaceNLA, bpy.types.SpaceNLA.draw_handler_add(_draw, (), "UI", "POST_PIXEL"), "UI"))
    _handles.append((bpy.types.SpaceView3D, bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL"), "WINDOW"))
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:                                              # « Screen Editing » est lu avant les boutons : c'est le seul moyen de prendre le titre d'un volet
        km = kc.keymaps.new(name="Screen Editing", space_type="EMPTY")
        _key[:] = [km, km.keymap_items.new("nemo_kit.pane_grip", "LEFTMOUSE", "PRESS")]


def unregister():
    if _key:
        _key[0].keymap_items.remove(_key[1])
        _key.clear()
    for s, h, r in _handles:
        s.draw_handler_remove(h, r)
    _handles.clear()
    if bpy.app.timers.is_registered(_step):
        bpy.app.timers.unregister(_step)
    if _done[0]:
        for c in _class.values():
            bpy.utils.unregister_class(c)
        _restore()
        for c in _class.values():
            bpy.utils.register_class(c)
        _done[0] = ""
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
