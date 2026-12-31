"""Parcours guidés, dans le menu Aide : une leçon assombrit l'interface, encadre le vrai élément et explique un geste dans une bulle.
L'étape n'avance que si le geste est vraiment fait : on mesure ce qui a changé depuis son début, jamais un état. Les clics et les touches passent toujours à l'interface.
La leçon se joue dans une compo d'exemple, et la fin de la leçon revient en arrière jusqu'à l'instant d'avant : le projet n'a pas bougé.
Les leçons sont dans les fichiers parcours_lecons_….py, rangées par thème dans parcours_lecons.py, les lieux de l'interface dans parcours_lieux.py, le dessin dans parcours_bulle.py, la vue et le ménage dans parcours_etat.py. Hors d'une leçon, rien ne tourne et rien ne se dessine."""
import os
import time
import traceback
import bpy
from bpy.props import StringProperty
from . import edit_mode, parcours_lieux, pen, points_souris, reperes, tools
from .parcours_bulle import PAD, WIDTH, crossed, paint, pole, spot, wrap
from .parcours_etat import MARK, by, finished, keep_look, lessons, over, purge, put_look, redraw, tick, windows
from .rendu_fond_fils import COPIE
from .reperes import T

MOVE, DONE = .32, .7                                    # durées : d'un élément à l'autre, et la coche avant l'étape suivante
SPACES = (("SpaceView3D", ("WINDOW", "HEADER", "TOOL_HEADER", "TOOLS", "UI", "ASSET_SHELF", "ASSET_SHELF_HEADER")), ("SpaceNLA", ("WINDOW", "HEADER", "UI")), ("SpaceNodeEditor", ("WINDOW", "HEADER", "TOOLS", "UI")),
          ("SpaceDopeSheetEditor", ("WINDOW", "HEADER", "CHANNELS", "UI", "FOOTER")), ("SpaceGraphEditor", ("WINDOW", "HEADER", "CHANNELS", "UI")))
now_on = None                                           # la leçon en cours
parcours_lieux.lesson = lambda: now_on
_handles, _count = [], [0]


# ---------------------------------------------------------------- la leçon en cours
class Mute:
    "Ce qu'un outil dirait en se fermant n'intéresse personne ici"
    @staticmethod
    def report(*_a):
        pass


class Lesson:
    """Une leçon jouée : l'étape, ce qu'elle a mesuré à son début, le cadre et la bulle"""

    def __init__(self, course, w):
        self.course, self.win = course, w.as_pointer()
        self.i, self.phase, self.base, self.done_at, self.since = -1, "OPEN", None, 0, time.time()
        self.order, self.hot, self.then, self.save = "", "", "", ""
        self.remonte = 0, 0                             # combien de fois cette étape a fait défiler le volet, et quand
        self.away = None                                # l'élément ne se voit pas : (phrase, bouton, ce que fait le bouton)
        self.rects, self.was, self.at, self.on, self.still = [], [], 0, self.win, True        # cadres visés, cadres de départ, début du trajet, fenêtre
        self.bubble, self.bubble0, self.drag, self.buttons = None, None, None, {}
        self.seen, self.lay_key, self.ears, self.free = 0, None, {}, True
        self.scene0, self.space0, self.look = w.scene.name, w.workspace.name, None
        _count[0] += 1
        self.n = _count[0]

    # ---- début
    def open(self):
        w, P = by(self.win), bpy.context.preferences
        with over(w):
            tools.leave(Mute, bpy.context)
            if w.screen.is_animation_playing:
                bpy.ops.screen.animation_cancel(restore_frame=False)
        self.steps, dirty = P.edit.undo_steps, P.is_dirty
        P.edit.undo_steps = 256                         # assez pour revenir au début de la leçon
        P.is_dirty = dirty
        with over(w):
            bpy.ops.ed.undo_push(message="Avant la leçon")
        ws = reperes.space()
        if w.workspace != ws:
            w.workspace = ws
        self.phase, self.since = "MAKE", time.time()

    def make(self):
        """La compo d'exemple"""
        from .parcours_lieux import stage
        w = by(self.win)
        self.look = keep_look(w)
        s = stage(w)
        s[MARK] = self.scene0
        with over(w):
            self.course.make(s)
            for o in s.objects:
                o.select_set(False)
            w.view_layer.objects.active = None
            w.view_layer.update()
            bpy.ops.ed.undo_push(message="Leçon")
        self.phase, self.since = "FIT", time.time()

    def fit(self):
        """La vue et la timeline montrent toute la compo ; à faire une fois la compo dessinée"""
        from .anim2d import zoom_cells
        w = by(self.win)
        with over(w):
            bpy.ops.nemo_kit.tool(tool="SELECT")
            T().redraw()
            from . import canvas
            canvas.fit(bpy.context)
            if not w.scene.ak_2d:
                zoom_cells(bpy.context, 0)
        for n, sp in enumerate(SPACES):
            S = getattr(bpy.types, sp[0])
            for r in sp[1]:
                try:
                    _handles.append((S, S.draw_handler_add(draw, (), r, "POST_PIXEL"), r))
                except (TypeError, ValueError, RuntimeError):       # cet éditeur n'a pas cette zone
                    pass
        bpy.app.handlers.load_pre.append(_loading)
        bpy.app.handlers.save_post.append(_saved)
        self.phase = "STEP"
        self.go(0)

    # ---- étapes
    @property
    def step(self):
        return self.course.steps[self.i] if 0 <= self.i < len(self.course.steps) else None

    @property
    def ended(self):
        return self.i >= len(self.course.steps)

    def scene(self):
        w = by(self.win)
        return w.scene if w and MARK in w.scene else None

    def go(self, i):
        self.i = max(0, min(i, len(self.course.steps)))
        self.base, self.done_at, self.since, self.drag, self.lay_key, self.remonte = None, 0, time.time(), None, None, (0, 0)
        self.was, self.bubble0, self.at, self.still = self.now(), self.bubble_now(), time.time(), False
        if self.step and self.step.before:              # ce que l'étape demande déjà fait : on a pu passer la précédente
            w = by(self.win)
            with over(w):
                if self.step.before() is not False:
                    w.view_layer.update()
                    bpy.ops.ed.undo_push(message="Leçon")
        if self.ended:
            tick(self.course.name)
        redraw()

    def beat(self):
        """Un battement : dix par seconde, soixante pendant un trajet. Rend le délai du prochain"""
        w = by(self.win)
        if w is None:
            self.stop()
            return None
        t = time.time()
        if self.phase in ("OPEN", "MAKE", "FIT"):
            if self.phase == "OPEN":
                self.open()
            elif t - self.since > .15:
                self.make() if self.phase == "MAKE" else self.fit()
            return .05
        if self.phase == "CLOSE":
            return self.close()
        if self.order:
            order, self.order = self.order, ""
            self.obey(order)
            return .01
        s = self.scene()
        if s is None:
            if not lessons() and self.again():          # annulé jusqu'avant la leçon : on y revient
                return .05
            self.end(stay=True)                         # une autre compo est affichée : la leçon s'arrête là
            return .01
        self.listen()
        self.look_at(t)
        if self.remonte[0] < 3 and t - self.remonte[1] > .5 and not reperes.gesture() and parcours_lieux.montre_tout(self.since):
            self.remonte = self.remonte[0] + 1, t
        step = self.step
        if step and (self.base is not None or not self.away) and not reperes.gesture() and t - self.since > .2:
            with over(w):
                v = step.measure()                      # même si l'élément vient de partir : c'est souvent le geste réussi qui l'enlève
            if self.base is None:
                self.base = v, None
            elif not self.done_at and (step.done(self.base[0], v) if step.done else v != self.base[0]):
                self.done_at = t
                redraw()
        if self.done_at and t - self.done_at > DONE:
            self.go(self.i + 1)
        if not self.still:
            self.still = t - self.at > MOVE             # le dernier dessin se fait toujours une fois arrivé
            redraw()
            return 1 / 60
        return .1

    def again(self):
        w = by(self.win)
        with over(w):
            try:
                bpy.ops.ed.redo()
            except RuntimeError:
                return False
        s = next(iter(lessons()), None)
        if s is None:
            return False
        w.scene = s
        self.go(self.i)
        return True

    def obey(self, order):
        if order == "QUIT":
            self.end()
        elif order == "SKIP":
            self.go(self.i + 1)
        elif order == "BACK":
            self.go(self.i - 1)
        elif order == "NEXT":
            self.then = self.course.next
            self.end()
        elif order == "SHOW" and self.away and self.away[2]:
            with over(by(self.win)):
                self.away[2]()
            redraw()

    # ---- fin
    def end(self, then="", stay=False):
        self.then = then or self.then
        self.stay = stay
        self.phase = "CLOSE"
        unplug()
        redraw()

    def close(self):
        """Revient à l'instant d'avant la leçon"""
        w, wm = by(self.win), bpy.context.window_manager
        if reperes.gesture():                             # le geste en cours d'abord
            return .1
        here = w.scene.name if self.stay and MARK not in w.scene else self.scene0
        try:
            with over(w):
                if w.screen.is_animation_playing:
                    bpy.ops.screen.animation_cancel(restore_frame=False)
                tools.leave(Mute, bpy.context)
            for _ in range(300):
                if not lessons():
                    break
                with over(w):
                    if bpy.ops.ed.undo() != {"FINISHED"}:
                        break
        except RuntimeError:
            traceback.print_exc()
        purge()
        w = by(self.win)
        s = bpy.data.scenes.get(here)
        if s and w.scene != s:
            w.scene = s
        if self.look:
            put_look(self.look)
        for q in windows():                             # l'outil d'avant : la vue garde le sien, seul celui de la leçon se rend
            if q.as_pointer() == self.win:
                with over(q):
                    try:
                        bpy.ops.nemo_kit.tool(tool="SELECT")
                    except RuntimeError:
                        pass
        ws = bpy.data.workspaces.get(self.space0)
        if ws and w.workspace != ws:
            w.workspace = ws
        with over(w):
            bpy.ops.ed.undo_push(message="Après la leçon")      # sans elle, Rétablir rouvrirait la leçon
        self.stop()
        if self.save:
            path, copy = self.save, bpy.path.abspath(self.save) != bpy.data.filepath
            with over(w):
                bpy.ops.wm.save_as_mainfile(filepath=path, copy=copy)
        if self.then:
            start(self.then, w)
        return None

    def stop(self):
        """Plus rien ne tourne ni ne se dessine"""
        global now_on
        unplug()
        P = bpy.context.preferences
        if hasattr(self, "steps"):
            dirty = P.is_dirty
            P.edit.undo_steps = self.steps
            P.is_dirty = dirty
        now_on = None
        redraw()

    # ---- cadre
    def now(self):
        """Les cadres là où ils en sont de leur trajet"""
        k = self.ease()
        if k >= 1 or not self.was:
            return list(self.rects)
        A = self.was + [self.was[-1]] * (len(self.rects) - len(self.was))
        return [tuple(a + (b - a) * k for a, b in zip(p, q)) for p, q in zip(A, self.rects)]

    def ease(self):
        k = min(1.0, (time.time() - self.at) / MOVE)
        return 1 - (1 - k) ** 3

    def bubble_now(self):
        if not self.bubble:
            return None
        k = self.ease()
        if k >= 1 or not self.bubble0:
            return self.bubble
        (x, y), (u, v) = self.bubble0[:2], self.bubble[:2]
        x, y = x + (u - x) * k, y + (v - y) * k
        return x, y, x + self.bubble[2] - u, y + self.bubble[3] - v

    def look_at(self, t):
        """Où est l'élément en ce moment. Demandé à chaque dessin, calculé au plus toutes les 30 ms"""
        if t - self.seen < .03 or self.phase != "STEP":
            return
        self.seen = t
        from .parcours_lieux import Away
        R, on, away = [], self.win, None
        if self.step:
            try:
                got = self.step.where()
                on, R = got[0].window.as_pointer(), [tuple(q.rect) for q in got if q.window == got[0].window]
            except Away as e:
                away = e.args
            except (ReferenceError, KeyError, StopIteration, AttributeError, IndexError, TypeError):
                away = "Cet élément n'est plus là.", "", None
        change = R != self.rects or on != self.on or (away or ("",))[0] != (self.away or ("",))[0]
        if on != self.on:
            self.was, self.bubble0 = [], None
        self.rects, self.on, self.away = R, on, away
        self.place()
        if change:
            bpy.app.timers.register(redraw, first_interval=0)      # les autres zones suivent

    # ---- bulle
    def texts(self):
        c, st = self.course, self.step
        if self.ended:
            return "Leçon terminée", c.end or "La compo d'exemple disparaît, et ton projet revient comme avant."
        return st.title, st.text() if callable(st.text) else st.text

    def place(self):
        """Taille et place de la bulle : à côté de l'élément, jamais dessus ni hors de la fenêtre"""
        w = by(self.on)
        u = bpy.context.preferences.system.ui_scale
        P, b = pole(w), self.bubble
        cut = bool(P and b and not self.drag and crossed(P, *b))
        key = (self.i, tuple(tuple(round(q) for q in r) for r in self.rects), w.width, w.height, u, (self.away or ("", ""))[:2], len(w.screen.areas), tuple(a.width for a in w.screen.areas))
        if key == self.lay_key and not (cut and self.free):
            return
        self.lay_key = key
        W, title, text = WIDTH * u, *self.texts()
        self.lines = wrap(text, 12 * u, W - 2 * PAD * u)
        self.extra = wrap(self.away[0], 12 * u, W - 2 * PAD * u) if self.away else []
        H = (PAD + 12 + 16 + 20 + 18 * len(self.lines) + (8 + 18 * len(self.extra) if self.extra else 0) + 14 + 26 + PAD - 2) * u
        if self.drag:                                   # posée à la main : elle y reste pour cette étape
            x, y = self.drag
            self.bubble = x, y, x + W, y + H
            return
        x, y = spot(w, self.rects, W, H, u, pole(w))
        self.bubble = x, y, x + W, y + H
        self.free = not (P and crossed(P, *self.bubble))      # faux : aucune place n'évite la tête de lecture, inutile d'en rechercher une à chaque dessin

    def listen(self):
        """Une oreille par fenêtre : elle entend la bulle et Échap, et laisse passer tout le reste"""
        for w in windows():
            p = w.as_pointer()
            if self.ears.get(p) != self.n and w.scene and MARK in w.scene:
                with bpy.context.temp_override(window=w):
                    bpy.ops.nemo_kit.parcours_ear("INVOKE_DEFAULT")
                self.ears[p] = self.n


def draw():
    paint(now_on)


# ---------------------------------------------------------------- l'oreille
class AK_OT_parcours_ear(bpy.types.Operator):
    "Entend la bulle d'une leçon. Tout ce qui n'est pas pour elle passe à l'interface"
    bl_idname = "nemo_kit.parcours_ear"
    bl_label = "Bulle du parcours"
    bl_options = {"INTERNAL"}

    def invoke(self, context, event):
        if now_on is None:
            return {"CANCELLED"}
        self.n, self.win, self.held = now_on.n, context.window.as_pointer(), None
        self.clock = context.window_manager.event_timer_add(.25, window=context.window)      # sans lui, l'oreille resterait ouverte jusqu'au prochain mouvement de souris
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        if self.clock:
            context.window_manager.event_timer_remove(self.clock)
            self.clock = None

    def modal(self, context, event):
        r = now_on
        if r is None or r.n != self.n or r.phase == "CLOSE":
            self.cancel(context)
            return {"FINISHED", "PASS_THROUGH"}
        if event.type == "TIMER" or r.phase != "STEP":
            return {"PASS_THROUGH"}
        x, y = event.mouse_x, event.mouse_y
        b = r.bubble_now() if self.win == r.on else None
        inside = b is not None and b[0] <= x <= b[2] and b[1] <= y <= b[3]
        hit = next((k for k, q in r.buttons.items() if q[0] <= x <= q[2] and q[1] <= y <= q[3]), "") if inside else ""
        if event.type == "MOUSEMOVE":
            if self.held:                               # la bulle se tire par son fond
                w, (dx, dy) = context.window, self.held
                r.drag = max(0, min(x - dx, w.width - (b[2] - b[0]))), max(0, min(y - dy, w.height - (b[3] - b[1])))
                r.lay_key, r.seen = None, 0
                redraw()
                return {"RUNNING_MODAL"}
            if hit != r.hot:
                r.hot = hit
                redraw()
            return {"PASS_THROUGH"}
        if event.type == "LEFTMOUSE":
            if event.value == "RELEASE" and self.held is not None:
                self.held = None
                return {"RUNNING_MODAL"}
            if inside and event.value in {"PRESS", "DOUBLE_CLICK"}:
                if hit:
                    r.order = hit
                else:
                    self.held = x - b[0], y - b[1]
                return {"RUNNING_MODAL"}
            return {"RUNNING_MODAL"} if inside else {"PASS_THROUGH"}
        if inside and event.type in {"RIGHTMOUSE", "MIDDLEMOUSE"}:
            return {"RUNNING_MODAL"}
        if event.type == "ESC" and event.value == "PRESS" and context.mode == "OBJECT" and not (edit_mode.on() and edit_mode.vue.ouvert) and not pen.active(context) and not points_souris.active(context):      # en plein texte, en plein tracé dans les points d'une forme ou dans un montage ouvert, Échap finit d'abord ce travail
            r.order = "QUIT"
            return {"RUNNING_MODAL"}
        return {"PASS_THROUGH"}


# ---------------------------------------------------------------- lancer, arrêter
def _beat():
    r = now_on
    if r is None:
        return None
    try:
        after = r.beat()
        return .02 if now_on not in (None, r) else after        # une autre leçon vient de prendre la place
    except Exception:                                   # plutôt que de laisser l'interface sombre
        traceback.print_exc()
        if r.phase != "CLOSE":
            r.end()
            return .05
        r.stop()
        return None


def unplug():
    for S, h, reg in _handles:
        S.draw_handler_remove(h, reg)
    _handles.clear()
    for L, f in ((bpy.app.handlers.load_pre, _loading), (bpy.app.handlers.save_post, _saved)):
        if f in L:
            L.remove(f)


def start(name, w=None):
    global now_on
    from .parcours_lecons import COURSES
    w = w or bpy.context.window
    while w.parent:
        w = w.parent
    if now_on:
        now_on.end(then=name)
        return
    now_on = Lesson(COURSES[name], w)
    if not bpy.app.timers.is_registered(_beat):
        bpy.app.timers.register(_beat, first_interval=.02)


def _loading(*_a):
    """Un autre fichier s'ouvre : la leçon s'efface, sans rien toucher au projet qui arrive"""
    if now_on:
        now_on.stop()


def _saved(*a):
    """Enregistré pendant une leçon : elle s'arrête, puis le même fichier s'enregistre de nouveau, sans la compo d'exemple"""
    r = now_on
    if r and r.phase == "STEP" and a and isinstance(a[0], str) and a[0] and os.path.basename(a[0]) != COPIE:      # la copie d'un rendu n'est pas un enregistrement
        r.save = a[0]
        r.end()


@bpy.app.handlers.persistent
def _loaded(*_a):
    """Un fichier enregistré pendant une leçon, par la fermeture de Blender : la compo d'exemple s'en va"""
    if lessons() and now_on is None:
        bpy.app.timers.register(purge, first_interval=0)


class AK_OT_parcours(bpy.types.Operator):
    "Une leçon courte, dans une compo d'exemple. Le projet n'est pas touché"
    bl_idname = "nemo_kit.parcours"
    bl_label = "Parcours guidé"
    bl_options = {"INTERNAL"}
    name: StringProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        from .parcours_lecons import COURSES
        c = COURSES.get(p.name)
        return c.tip if c and c.tip else cls.__doc__

    def execute(self, context):
        if reperes.space() is None:
            self.report({"WARNING"}, "Créer d'abord l'espace Motion, dans les préférences de Nemo Kit")
            return {"CANCELLED"}
        start(self.name, context.window)
        return {"FINISHED"}


class AK_OT_parcours_reset(bpy.types.Operator):
    "Enlève les coches des leçons finies"
    bl_idname = "nemo_kit.parcours_reset"
    bl_label = "Effacer les coches"
    bl_options = {"INTERNAL"}

    def execute(self, context):
        tick()
        return {"FINISHED"}


class AK_MT_parcours(bpy.types.Menu):
    bl_label = "Parcours guidés"

    def draw(self, context):
        from .parcours_lecons import THEMES
        done = finished()
        for n, (theme, L) in enumerate(THEMES):
            self.layout.menu(f"AK_MT_parcours_{n}", text=theme, icon="CHECKMARK" if all(c.name in done for c in L) else "BLANK1", translate=False)
        self.layout.separator()
        c = self.layout.column()
        c.enabled = bool(done)
        c.operator("nemo_kit.parcours_reset", icon="BLANK1")


def _menu(n):
    def draw(self, context):
        from .parcours_lecons import THEMES
        done = finished()
        for c in THEMES[n][1]:
            self.layout.operator("nemo_kit.parcours", text=c.title, icon="CHECKMARK" if c.name in done else "BLANK1", translate=False).name = c.name
    return type(f"AK_MT_parcours_{n}", (bpy.types.Menu,), {"bl_label": "Parcours guidés", "bl_idname": f"AK_MT_parcours_{n}", "draw": draw})


_menus = [_menu(n) for n in range(7)]                    # un par thème de parcours_lecons.py
classes = (AK_OT_parcours, AK_OT_parcours_ear, AK_OT_parcours_reset, *_menus, AK_MT_parcours)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.app.handlers.load_post.append(_loaded)


def unregister():
    if now_on:
        now_on.stop()
    if bpy.app.timers.is_registered(_beat):
        bpy.app.timers.unregister(_beat)
    if _loaded in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_loaded)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
