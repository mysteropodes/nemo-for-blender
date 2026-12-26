"""« Paires de traits » : voir quel trait devient lequel, le corriger en tirant de l'un à l'autre, et juger tout de suite du mouvement."""
import time
import bpy
import numpy as np
from . import anim2d, jumeaux, pair_span, tween
from .gfx import Pen, clip, text, width
from .machine import CMD
from .pair_bow import Bow
from .pair_view import Board, ink
from .style import ACCENT_HI, PANEL3, TEXT, rgb
from .units import T, in_comp
from .reperes import dans_la_compo

WAIT = .4                                               # temps d'arrêt aux deux bouts de l'aperçu, en secondes
KEYS = {"X": "ALONE", "DEL": "ALONE", "BACK_SPACE": "ALONE", "R": "FLIP", "A": "AUTO", "TAB": "NEXT", "RET": "DONE", "NUMPAD_ENTER": "DONE", "SPACE": "PLAY",
        "LEFT_ARROW": "BEFORE", "RIGHT_ARROW": "AFTER"}


def swing(head, way, rest, dt, fps, last):
    """L'aperçu va du départ à l'arrivée puis revient, avec un arrêt à chaque bout : jamais de saut d'un bout à l'autre → (image, sens, arrêt restant)"""
    dt, rest = max(0.0, dt - rest), max(0.0, rest - dt)
    head += way * dt * fps
    if dt and not 0 < head < last:
        return (0.0, 1, WAIT) if way < 0 else (float(last), -1, WAIT)
    return head, way, rest


class AK_OT_pairs(bpy.types.Operator):
    "Voir quel trait devient lequel, et corriger : tirer d'un trait du départ à celui qu'il doit devenir"
    bl_idname = "nemo_kit.pairs"
    bl_label = "Paires de traits…"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and tween.here(context) is not None

    def invoke(self, context, event):
        self.area, self.region = anim2d.view(context)
        if self.area is None:                           # lancé depuis une autre fenêtre : la compo est ailleurs
            return dans_la_compo(context, "pairs")
        self.o, k, e = tween.here(context)
        k, e, _back = jumeaux.lead(self.o, k, e)        # un jumeau se corrige chez celui qu'il suit
        self.scene, self.at = context.scene, context.scene.frame_current
        self.all, self.open_, self.first = pair_span.spans(self.o), {}, (k, e)
        if (k, e) not in self.all:
            self.report({"INFO"}, "Il faut au moins une image entre les deux dessins")
            return {"CANCELLED"}
        self.board, self.bow = Board(self.area, self.region, T().px, np.array(self.o.matrix_world)), Bow(self)
        self.mouse, self.down, self.spots, self.note = (0, 0), None, {}, ""
        self.play, self.head, self.way, self.rest, self.clock, self.asked = True, 0.0, 1, WAIT, time.perf_counter(), False
        self.show(k, e)
        self.view = self.area.spaces.active
        self.handles, self.view.show_gizmo = self.view.show_gizmo, False       # ni poignées ni bulles d'aide par-dessus les dessins
        self.h = bpy.types.SpaceView3D.draw_handler_add(self.draw_all, (), "WINDOW", "POST_PIXEL")
        self.timer = context.window_manager.event_timer_add(1 / 30, window=context.window)
        context.window_manager.modal_handler_add(self)
        self.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def show(self, k, e):
        """Ouvre un intervalle ; ceux déjà vus gardent leurs corrections"""
        self.now = k, e
        if self.now not in self.open_:
            self.open_[self.now] = pair_span.Span(self.o, k, e)
        self.span = self.open_[self.now]
        self.board.open(self.span)
        self.board.layout()
        self.fresh()
        self.head, self.way, self.rest = 0.0, 1, WAIT

    def fresh(self):
        """Après chaque correction"""
        S = self.span.sheets
        self.board.drawn = {}
        self.sel, self.hot, self.lens = [set(), set()], None, None
        self.manual = {(0, (n, i)) for n, s in S.items() for i in s.pairs if s.forced(i)}
        self.manual |= {(1, (n, j)) for _z, (n, i) in tuple(self.manual) for j in S[n].pairs[i]} | {(d, (n, i)) for n, s in S.items() for d in (0, 1) for i in s.shown[d] if s.marks[d][i] < 0}
        self.doubts = {(0, (n, i)) for n, s in S.items() for i in s.doubts()}
        self.single = [(d, (n, i)) for n, s in S.items() for d in (0, 1) for i in s.singles(d) if s.marks[d][i] >= 0]

    # ---------------------------------------------------------------- corrections
    def mates(self, side, key):
        return {(1 - side, (key[0], j)) for j in self.span.sheets[key[0]].mates(side, key[1])}

    def lit(self):
        """Les traits mis en avant : choisis ou sous la souris, avec leurs pendants"""
        L = {(d, key) for d in (0, 1) for key in self.sel[d]}
        if self.hot and not (self.down and self.down["kind"] == "LINK"):
            L.add(self.hot)
        elif self.hot:
            return L | {self.hot}
        return L | {m for d, key in L for m in self.mates(d, key)}

    def link(self, L, M):
        """Ces traits du départ deviennent ces traits de l'arrivée"""
        def do():
            return sum(self.span.sheets[n].join([i for m, i in L if m == n], [j for m, j in M if m == n]) for n in {n for n, _i in L} & {n for n, _j in M})
        n = self.span.act(do)
        self.fresh()
        self.note = "" if n else "Ces traits ne sont pas sur le même sous-calque"
        rest = abs(len(L) - len(M))
        if n and rest:
            self.note = f"Traits de trop, laissés au calcul : {rest}"

    def targets(self):
        L = {(d, key) for d in (0, 1) for key in self.sel[d]}
        return L or ({self.hot} if self.hot else set())

    def correct(self, what):
        L, S = self.targets(), self.span.sheets
        if not L:
            self.note = "Montrer ou choisir un trait d'abord"
            return
        L |= {m for d, key in L for m in self.mates(d, key)} if what != "ALONE" else set()

        def do():
            for d, (n, i) in L:
                if what == "FLIP" and d == 0 and i in S[n].pairs:
                    S[n].flip(i)
                elif what != "FLIP":
                    S[n].free(d, i, -1 if what == "ALONE" else 0)
                    if what == "AUTO" and d == 0:
                        S[n].marks[3][i] = 0
        self.span.act(do)
        self.fresh()
        self.note = {"ALONE": "Laissé seul : il se trace ou s'efface", "FLIP": "Sens inversé", "AUTO": "Rendu au calcul"}[what]

    def seek(self, step=1):
        """La prochaine paire à vérifier : les douteuses, puis les traits seuls"""
        L = sorted(self.doubts, key=lambda q: -self.span.sheets[q[1][0]].doubt[q[1][1]]) + self.single
        if not L:
            self.note = "Rien à vérifier : chaque trait a sa paire"
            return
        k = (L.index(self.lens) + step) % len(L) if self.lens in L else 0
        self.lens = L[k]
        d, key = self.lens
        self.sel, self.hot = [set(), set()], None
        self.sel[d] = {key}
        self.note = f"À vérifier : {k + 1} sur {len(L)}. Cliquer le bon trait en face, X pour le laisser seul, Tab pour le suivant"

    def press(self, context, what):
        """Un bouton ou sa touche → vrai si l'outil se ferme"""
        self.note, asked, self.asked = "", self.asked, False
        if what in {"ALONE", "FLIP", "AUTO"}:
            self.correct(what)
        elif what == "NEXT":
            self.seek()
        elif what == "PLAY":
            self.play = not self.play
        elif what in {"UNDO", "REDO"}:
            self.span.undo(what == "UNDO")
            sel = self.sel
            self.fresh()
            self.sel = sel
        elif what in {"BEFORE", "AFTER"}:
            k = self.all.index(self.now) + (1 if what == "AFTER" else -1)
            if 0 <= k < len(self.all):
                self.show(*self.all[k])
        elif what == "ESC":
            n = sum(s.changed() for s in self.open_.values())
            if self.down and self.down["kind"] == "BOW":
                self.bow.back()
                self.down = None
            elif any(self.sel):
                self.sel = [set(), set()]
            elif n and not asked:
                self.asked, self.note = True, "Échap encore une fois pour abandonner les corrections, Entrée pour les garder"
            else:
                return True
        return what == "DONE"

    def close(self, context, keep):
        bpy.types.SpaceView3D.draw_handler_remove(self.h, "WINDOW")
        context.window_manager.event_timer_remove(self.timer)
        self.view.show_gizmo = self.handles
        self.area.tag_redraw()
        n = pair_span.apply(list(self.open_.values()), self.open_[self.first]) if keep else 0
        self.scene.frame_set(self.at)
        return {"FINISHED"} if n else {"CANCELLED"}

    # ---------------------------------------------------------------- souris et clavier
    def modal(self, context, event):
        x, y = event.mouse_x - self.region.x, event.mouse_y - self.region.y
        self.mouse, t, v = (x, y), event.type, event.value
        if t == "TIMER":
            self.tick(context)
            return {"RUNNING_MODAL"}
        self.board.layout()
        end = False
        if t == "MOUSEMOVE":
            self.move(x, y)
            if not self.down:                           # Blender voit passer la souris : c'est ce qui referme une bulle d'aide déjà ouverte
                self.area.tag_redraw()
                return {"PASS_THROUGH"}
        elif t in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            self.board.scale(1.15 if t == "WHEELUPMOUSE" else 1 / 1.15, x, y)
        elif t == "TRACKPADZOOM" or t == "TRACKPADPAN" and not event.shift:      # deux doigts : zoom, comme dans la compo
            d = event.mouse_x - event.mouse_prev_x if t == "TRACKPADZOOM" else event.mouse_y - event.mouse_prev_y
            self.board.scale(1.01 ** max(-40, min(40, d)), x, y)
        elif t == "TRACKPADPAN":
            self.board.pan += (event.mouse_x - event.mouse_prev_x, event.mouse_y - event.mouse_prev_y)
        elif t in {"LEFTMOUSE", "MIDDLEMOUSE"} and v in {"PRESS", "DOUBLE_CLICK"}:
            end = self.grab(context, x, y, v == "DOUBLE_CLICK", t == "MIDDLEMOUSE")
        elif t in {"LEFTMOUSE", "MIDDLEMOUSE"} and v == "RELEASE" and self.down:
            self.drop(x, y, event.shift)
        elif v == "PRESS" and t == "Z" and getattr(event, CMD):
            self.press(context, "REDO" if event.shift else "UNDO")
        elif v == "PRESS" and t == "TAB" and event.shift:
            self.note = ""
            self.seek(-1)
        elif v == "PRESS" and t in KEYS and not getattr(event, CMD):
            self.move(x, y)
            end = self.press(context, KEYS[t])
            if not self.lens:
                self.move(x, y)
        elif v == "PRESS" and t in {"ESC", "RIGHTMOUSE"}:
            if self.press(context, "ESC"):
                return self.close(context, False)
        self.area.tag_redraw()
        return self.close(context, True) if end else {"RUNNING_MODAL"}

    def tick(self, context):
        now = time.perf_counter()
        dt, self.clock = min(now - self.clock, .2), now
        if self.play and not (self.down and self.down["kind"] == "SCRUB"):
            old, fps = self.frame(), self.scene.render.fps / self.scene.render.fps_base
            self.head, self.way, self.rest = swing(self.head, self.way, self.rest, dt, fps, self.now[1] - self.now[0])
            if self.frame() != old:
                self.area.tag_redraw()

    def frame(self):
        """L'image montrée dans l'aperçu : le dernier dessin déjà paru"""
        return max(f for f in self.span.frames() if f <= self.now[0] + int(self.head))

    def move(self, x, y):
        d = self.down
        if d and max(abs(x - d["x"]), abs(y - d["y"])) > T().px(4):
            d["far"] = True
        k = self.board.panel(x, y)
        if d and d["kind"] == "PAN":
            self.board.pan = d["pan"] + (x - d["x"], y - d["y"])
        elif d and d["kind"] == "SCRUB":
            self.scrub(x)
        elif d and d["kind"] == "BOW":
            if d["far"]:
                self.bow.pull(x - d["x"], y - d["y"])
        elif not d or d["kind"] == "LINK":
            spot = self.board.near(k, x, y) if k in (0, 1) and not (d and k == d["side"] and d["far"]) else None
            self.hot = (k, spot) if spot else None

    def scrub(self, x):
        x0, _y0, x1, _y1 = self.board.R[2]
        self.play, self.head = False, min(1, max(0, (x - x0 - T().px(12)) / max(x1 - x0 - T().px(24), 1))) * (self.now[1] - self.now[0])

    def grab(self, context, x, y, twice, pan):
        for name, (x0, y0, x1, y1) in self.spots.items():
            if x0 <= x <= x1 and y0 <= y <= y1:
                return self.press(context, name)
        k = self.board.panel(x, y)
        self.note, self.asked = "", False
        if k is None:
            return False
        self.down = {"kind": "PAN" if pan else "SCRUB" if k == 2 else "BOX", "x": x, "y": y, "side": k, "far": False, "pan": self.board.pan.copy()}
        spot = self.board.near(k, x, y) if k < 2 and not pan else None
        grip = self.bow.hit(x, y) if k == 2 and not pan else None
        if spot:
            self.down.update(kind="LINK", spot=spot)
        elif grip is not None and twice:
            self.down = None
            self.bow.straight()
            self.note = "Trajectoire rendue à l'intervalle"
        elif grip is not None:
            self.down.update(kind="BOW")
            self.bow.grab(grip)
        return False

    def drop(self, x, y, shift):
        d, self.down = self.down, None
        k, side = self.board.panel(x, y), d["side"]
        if d["kind"] == "SCRUB" and not d["far"]:
            self.play = not self.play
        elif d["kind"] == "BOW":
            self.bow.end()
        elif d["kind"] == "BOX":
            got = self.board.inside(side, (d["x"], d["y"]), (x, y)) if d["far"] else set()
            self.choose(side, got, shift)
        elif d["kind"] == "LINK" and not d["far"]:
            self.choose(side, {d["spot"]}, shift, True)
        elif d["kind"] == "LINK" and k == 1 - side:
            spot = self.board.near(k, x, y)
            if spot:
                one, two = (S if key in S else {key} for S, key in ((self.sel[side], d["spot"]), (self.sel[k], spot)))
                self.link(*((one, two) if side == 0 else (two, one)))
        self.hot = None
        self.move(x, y)

    def choose(self, side, got, shift, click=False):
        """Un clic ou un cadre. S'il y a déjà un choix en face, les deux groupes s'apparient ; avec Maj, on complète le choix sans apparier"""
        if shift:
            self.sel[side] = self.sel[side] ^ got if click else self.sel[side] | got
        elif not got:
            self.sel = [set(), set()]
        elif self.sel[1 - side]:
            self.sel[side] |= got
            self.link(*self.sel)
        else:
            self.sel[side] = set() if got == self.sel[side] else got

    # ---------------------------------------------------------------- à l'écran
    def draw_all(self):
        if bpy.context.region != self.region:
            return
        b, u, lit = self.board, T().px, self.lit()
        b.layout()
        b.frames()
        for side in (0, 1):
            with clip(*b.R[side]):
                b.draw_side(side, lit, self.manual, self.doubts)
        f = self.frame()
        with clip(*b.R[2]):
            b.draw_result(f, lit)
            self.bow.draw()
        self.over(b, u, lit, f)
        num = lambda f: f - self.scene.frame_start if self.scene.ak_frames else f
        b.names((f"Départ : image {num(self.now[0])}", f"Arrivée : image {num(self.now[1])}", f"Résultat : image {num(f)}"))
        self.hint(u)
        some, k = bool(self.targets()), self.all.index(self.now)
        self.spots = b.buttons([("ALONE", "Laisser seul", "X", some, False), ("FLIP", "Inverser le sens", "R", some, False), ("AUTO", "Rendre au calcul", "A", some, False),
                                ("NEXT", "À vérifier", "Tab", bool(self.doubts or self.single), False), None, ("BEFORE", "Intervalle d'avant", "←", k > 0, False), ("AFTER", "Intervalle d'après", "→", k < len(self.all) - 1, False),
                                ("UNDO", "Annuler", "", bool(self.span.past), False), ("DONE", "Terminer", "", True, True)])

    def over(self, b, u, lit, f):
        """Ce qui passe par-dessus les cadres : le fil d'une paire, l'élastique, le cadre de sélection, la tête de lecture"""
        p, d = Pen(), self.down
        mid = lambda side, key: tuple(b.place(side, b.L[side][key])[len(b.L[side][key]) // 2])
        if d and d["kind"] == "LINK" and d["far"]:
            for key in self.sel[d["side"]] if d["spot"] in self.sel[d["side"]] else {d["spot"]}:
                p.line([mid(d["side"], key), self.mouse], ink(TEXT, .9), u(1.8))
            p.dot(*self.mouse, u(4), ink(TEXT))
        else:
            for side, key in lit:
                for _s, j in self.mates(0, key) if side == 0 else ():
                    if j in b.L[1]:
                        p.line([mid(0, key), mid(1, j)], ink(b.hue(0, key), .75), u(1.4))
        if d and d["kind"] == "BOX" and d["far"]:
            p.rect(*(f_(a, z) for f_ in (min, max) for a, z in zip((d["x"], d["y"]), self.mouse)), (*ink(ACCENT_HI)[:3], .14), 0, ink(ACCENT_HI), 1)
        x0, y0, x1, _y1 = b.R[2]
        x0, x1, y = x0 + u(12), x1 - u(12), y0 + u(10)
        p.rect(x0, y - u(1), x1, y + u(1), ink(PANEL3), u(1))
        p.dot(x0 + (x1 - x0) * (f - self.now[0]) / (self.now[1] - self.now[0]), y, u(4.5), ink(ACCENT_HI))
        p.flush()

    def hint(self, u):
        """Ce qu'il faut faire maintenant, et l'état des paires"""
        S, (x0, _y0, x1, h) = self.span.sheets, self.board.bords
        n = sum(len([i for i in s.pairs if i in s.shown[0]]) for s in S.values())
        d, a = len(self.doubts), len(self.single)
        state = f"Paires : {n}   À vérifier : {d}   Sans pendant : {a}"
        text(x1 - u(14), h - u(28), state, u(11.5), rgb(ACCENT_HI), right=True)
        if self.note:
            say = self.note
        elif any(self.sel):
            say = "Cliquer les traits d'en face pour les apparier. Dans le résultat, tirer une poignée courbe la trajectoire, un double-clic la rend droite"
        else:
            say = "Tirer d'un trait du départ à celui qu'il doit devenir. Encadrer pour en prendre plusieurs"
        size = u(12.5)
        while width(say, size) > x1 - x0 - width(state, u(11.5)) - u(50) and size > u(8):
            size -= 1
        text(x0 + u(14), h - u(28), say, size, rgb(TEXT))


def register():
    bpy.utils.register_class(AK_OT_pairs)


def unregister():
    bpy.utils.unregister_class(AK_OT_pairs)
