"""Le suivi de caméra 3D à l'écran : « Suivre la caméra » fait tout d'un clic, les points retrouvés s'affichent sur la vidéo, et un clic pose un texte, un solide, un objet nul ou le calque choisi dans le décor."""
import math
import traceback
from functools import partial
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, PointerProperty
from . import camera_monde, camera_solve, canvas
from .camera_solve import Echec
from .comp import frame, size_units
from .gfx import Pen, text
from .reperes import T, comp_view, in_comp, partout, voisine
from .rulers import rgb
from .style import ACCENT, BG, DIM, TEXT, rgb as encre
from .track_points import here, table, video

_etat = {}                                              # l'analyse en cours : {"part": 0 à 1, "dit": texte}
_cible = {}                                             # l'outil de pose : ce qu'il y a sous la souris
_trouve = {}                                            # le résultat de l'analyse, jusqu'à ce que AK_OT_camera_ecrit le pose
_garde = {}                                             # le nuage de points, relu seulement s'il change
_poignee, _dit = None, set()


def _redessine(context):
    for a in partout(context):
        if a.type in {"VIEW_3D", "NLA_EDITOR"}:
            a.tag_redraw()


# ---------------------------------------------------------------- l'analyse
class AK_OT_track_camera(bpy.types.Operator):
    "Retrouver la caméra qui a filmé cette vidéo, pour poser des calques 3D dans le décor. Prend le plan où est la tête de lecture ; les changements de plan, les passants et les logos sont écartés. Échap pour arrêter"
    bl_idname = "nemo_kit.track_camera"
    bl_label = "Suivre la caméra 3D"
    bl_options = {"REGISTER"}                           # c'est AK_OT_camera_ecrit qui change la compo, et qui s'annule

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and video(context.object) is not None and not _etat

    def travail(self, context):
        s, src = context.scene, bpy.data.objects[self.src]
        camera_monde.camera_libre(s)                    # ce qui empêcherait de poser la caméra se dit avant le calcul, pas après
        camera_monde.largeur(s, src)
        K = sorted(set(table(src, s).values()))
        if len(K) < 10:
            raise Echec("Cette vidéo est trop courte pour retrouver la caméra")
        clip, ici = camera_solve.clip_of(src, True), here(src, s)
        ici = min(K, key=lambda k: abs(k - ici))
        K = list(range(K[0], K[-1] + 1))                # vidéo accélérée : le suivi passe par toutes ses images
        K = yield from self.avance(camera_solve.seme_et_suit(context, clip, K, ici), 0, .6)
        if len(K) < 10:
            raise Echec("Le plan sous la tête de lecture est trop court pour retrouver la caméra")
        err, pied, part = yield from self.avance(camera_solve.trouve(context, clip, K), .6, .4)
        _trouve.update(scene=s.name, src=self.src, K=K, ici=ici, err=err / max(clip.size), pied=pied, part=part)

    @staticmethod
    def avance(gen, debut, part):
        while True:
            try:
                yield debut + part * min(1, next(gen))
            except StopIteration as e:
                return e.value

    def begin(self, context):
        self.src = video(context.object).name
        self.gen = self.travail(context)
        _trouve.clear()
        _etat.update(part=0.0)

    def pas(self, context):
        """Un morceau → encore à faire ?"""
        try:
            _etat["part"] = max(_etat["part"], next(self.gen))
            return True
        except StopIteration:
            pass
        except Echec as e:
            self.report({"WARNING"}, str(e))
        return False

    def end(self, context):
        self.gen.close()
        _etat.clear()
        _garde.clear()
        T().redraw()
        _redessine(context)

    def execute(self, context):
        self.begin(context)
        try:
            while self.pas(context):
                pass
        finally:
            self.end(context)
        return bpy.ops.nemo_kit.camera_ecrit("EXEC_DEFAULT", True) if _trouve else {"CANCELLED"}

    def invoke(self, context, event):
        if bpy.app.background:
            return self.execute(context)
        self.begin(context)
        self.timer = context.window_manager.event_timer_add(.01, window=context.window)
        context.window_manager.modal_handler_add(self)
        _redessine(context)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "TIMER" or event.type == "ESC":
            encore = False
            try:
                encore = event.type != "ESC" and self.pas(context)
            finally:
                if not encore:
                    self.cancel(context)
            if not encore:
                if not _trouve:
                    return {"CANCELLED"}
                bpy.app.timers.register(partial(_ecrit, context.window), first_interval=.01)
                return {"FINISHED"}
            _redessine(context)
        return {"RUNNING_MODAL"}

    def cancel(self, context):
        context.window_manager.event_timer_remove(self.timer)
        self.end(context)


def _ecrit(fenetre):
    """Juste après l'analyse : écrire des clés pendant qu'un opérateur modal tourne encore peut faire tomber Blender"""
    if any(w == fenetre for w in bpy.context.window_manager.windows):
        with bpy.context.temp_override(window=fenetre):
            if bpy.ops.nemo_kit.camera_ecrit.poll():
                bpy.ops.nemo_kit.camera_ecrit("EXEC_DEFAULT", True)
    _trouve.clear()


class AK_OT_camera_ecrit(bpy.types.Operator):
    "Poser dans la compo la caméra que l'analyse vient de retrouver"
    bl_idname = "nemo_kit.camera_ecrit"
    bl_label = "Suivre la caméra 3D"
    bl_options = {"INTERNAL", "UNDO"}

    @classmethod
    def poll(cls, context):
        return bool(_trouve) and context.mode == "OBJECT" and context.scene.name == _trouve["scene"] and _trouve["src"] in context.scene.objects

    def execute(self, context):
        q = dict(_trouve)
        _trouve.clear()
        try:
            m = camera_monde.pose(context, context.scene.objects[q["src"]], q["K"], q["ici"])
        except Echec as e:
            self.report({"WARNING"}, str(e))
            return {"CANCELLED"}
        err, part, plan = q["err"], q["part"], m[camera_monde.PLAN]
        note = "Suivi excellent" if err < .0002 else "Bon suivi" if err < .0006 else "Suivi moyen : vérifier que les calques posés ne glissent pas"
        self.report({"INFO"} if err < .0006 and part >= .9 else {"WARNING"}, " ".join((f"Caméra retrouvée, images {plan[0]} à {plan[1]}.", note + ".", *(["Une partie du plan seulement."] if part < .9 else []), *(["Caméra sur pied : pas de profondeur."] if q["pied"] else []))))
        _garde.clear()
        T().redraw()
        _redessine(context)
        return {"FINISHED"}


# ---------------------------------------------------------------- poser dans le décor
def _actif(context):
    """(vidéo, monde) à montrer : ceux du calque choisi, sinon les premiers dont le plan contient l'image courante"""
    L = camera_monde.mondes(context.scene)
    o, f = context.object, context.scene.frame_current
    v = video(o) if o else None
    return next((q for q in L if v == q[0] or o == q[1]), None) or next((q for q in L if q[1][camera_monde.PLAN][0] <= f <= q[1][camera_monde.PLAN][1]), None) or (L[0] if L else None)


def _nuage(m):
    cle = m.name, len(m[camera_monde.POINTS]), tuple(m[camera_monde.POINTS][:6])
    if _garde.get("cle") != cle:
        _garde.update(cle=cle, X=camera_monde.nuage(m))
    return _garde["X"]


class AK_OT_camera_pose(bpy.types.Operator):
    "Cliquer dans l'image : le calque se pose à cet endroit du décor et y reste. Maj : face à la caméra au lieu de couché sur la surface. Échap pour renoncer"
    bl_idname = "nemo_kit.camera_pose"
    bl_label = "Poser dans le décor"
    bl_options = {"REGISTER", "UNDO"}
    kind: EnumProperty(items=[("NULL", "Objet nul", "Un repère, à donner comme parent"), ("TEXT", "Texte", "Un texte dans le décor"), ("SOLID", "Solide", "Un aplat dans le décor"), ("LAYER", "Calque choisi", "Les calques sélectionnés")])

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and bool(camera_monde.mondes(context.scene))

    def invoke(self, context, event):
        if not comp_view(context):
            vue = voisine(context, "VIEW_3D")
            if vue is None:
                return {"CANCELLED"}
            with context.temp_override(**vue):
                return bpy.ops.nemo_kit.camera_pose("INVOKE_DEFAULT", kind=self.kind) if comp_view(bpy.context) else {"CANCELLED"}
        src, m = _actif(context)
        if self.kind == "LAYER":
            self.noms = [o.name for o in context.selected_objects if o not in {src, m} and o.type != "CAMERA"]
            if not self.noms:
                self.report({"INFO"}, "Choisir d'abord le calque à poser")
                return {"CANCELLED"}
        self.m = m.name
        a, b = m[camera_monde.PLAN]
        if not a <= context.scene.frame_current <= b:
            context.scene.frame_set(min(max(context.scene.frame_current, a), b))
        _cible.update(region=context.region.as_pointer(), M=None, k=1)
        context.window.cursor_modal_set("CROSSHAIR")
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw()
        return {"RUNNING_MODAL"}

    def vise(self, context, event):
        f, s = frame(context), context.scene
        if not f:
            return None
        x, y = canvas.of(context).flat(event.mouse_region_x, event.mouse_region_y)
        w, h = size_units(s)
        uv = np.array(((x - f[0]) / (f[2] - f[0]) - .5, (y - f[1]) / (f[3] - f[1]) - .5)) * (w, h)
        if abs(uv[0]) > w / 2 or abs(uv[1]) > h / 2:
            return None
        m = bpy.data.objects[self.m]
        return camera_monde.vise(s, m, _nuage(m), uv, not event.shift)

    def modal(self, context, event):
        if event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            return self.fin(context, {"CANCELLED"})
        if event.type in {"MOUSEMOVE", "LEFT_SHIFT", "RIGHT_SHIFT"}:
            q = self.vise(context, event)
            _cible.update(M=q and q[0], k=q[1] if q else 1)
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "PRESS":
            q = self.vise(context, event)
            if q is None:
                self.report({"INFO"}, "Pas de détail suivi à cet endroit : viser près d'un point")
                return {"RUNNING_MODAL"}
            self.pose(context, *q)
            return self.fin(context, {"FINISHED"})
        elif event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE", "TRACKPADPAN", "TRACKPADZOOM", "MIDDLEMOUSE"}:
            return {"PASS_THROUGH"}
        return {"RUNNING_MODAL"}

    def pose(self, context, M, k):
        m = bpy.data.objects[self.m]
        if self.kind == "LAYER":
            L = [bpy.data.objects[n] for n in self.noms if n in bpy.data.objects]
        else:
            bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind=self.kind)
            L = [context.object]
            k *= {"SOLID": .2, "TEXT": .6}.get(self.kind, 1)
        for o in L:
            camera_monde.accroche(context, o, m, M, k, self.kind != "LAYER")
        T().pick(context, L)
        T().redraw()

    def fin(self, context, r):
        _cible.clear()
        context.window.cursor_modal_restore()
        _redessine(context)
        return r

    def cancel(self, context):
        self.fin(context, None)


class AK_OT_camera_oublie(bpy.types.Operator):
    "Retirer le suivi de caméra. Les calques déjà posés restent où ils sont à l'image courante"
    bl_idname = "nemo_kit.camera_oublie"
    bl_label = "Retirer le suivi de caméra"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and _actif(context) is not None

    def execute(self, context):
        src, m = _actif(context)
        for o in list(m.children):
            T().attach(o, None)
        c, src.ak_clip3d, src.ak_cam_monde = src.ak_clip3d, None, None
        bpy.data.objects.remove(m)
        if c and c.users == 0:
            bpy.data.movieclips.remove(c)
        _garde.clear()
        T().redraw()
        return {"FINISHED"}


# ---------------------------------------------------------------- à l'écran
def _avancement(r):
    t = T()
    p, w, h = Pen(), t.px(300), t.px(64)
    x, y = (r.width - w) / 2, (r.height - h) / 2
    k = _etat["part"]
    p.rect(x, y, x + w, y + h, rgb(BG), t.px(10), rgb(DIM, .35), 1)
    p.rect(x + t.px(16), y + t.px(14), x + w - t.px(16), y + t.px(18), rgb(DIM, .3), t.px(2))
    if k > .01:
        p.rect(x + t.px(16), y + t.px(14), x + t.px(16) + (w - t.px(32)) * k, y + t.px(18), rgb(ACCENT), t.px(2))
    p.flush()
    text(x + t.px(16), y + t.px(36), "Lecture du plan" if k < .6 else "Calcul de la caméra", t.px(12), encre(TEXT))
    text(x + w - t.px(16), y + t.px(36), f"{k * 100:.0f} %  ·  Échap : arrêter", t.px(11), encre(DIM), right=True)


def _points(c, r):
    q = _actif(c)
    if q is None or not (_cible or c.scene.ak_suivi.voir_3d and c.object in q and c.object.select_get()):
        return
    (_src, m), s, f, turn = q, c.scene, frame(c), canvas.of(c)
    if not f or not m[camera_monde.PLAN][0] <= s.frame_current <= m[camera_monde.PLAN][1]:
        return
    X, D = _nuage(m), s.camera.matrix_world.translation.z
    if not len(X):
        return
    W, (w, h), t, p = np.array(m.matrix_world), size_units(s), T(), Pen()

    def place(P):
        z = D - P[:, 2]
        uv = P[:, :2] * (D / np.maximum(z, 1e-6))[:, None]
        return [turn.screen(f[0] + (u / w + .5) * (f[2] - f[0]), f[1] + (v / h + .5) * (f[3] - f[1])) if d > 1e-3 and abs(u) <= w / 2 and abs(v) <= h / 2 else None for (u, v), d in zip(uv, z)], z
    at, z = place(X @ W[:3, :3].T + W[:3, 3])
    pres, loin = np.percentile(z, 5), max(np.percentile(z, 95), 1e-6)
    for q, d in zip(at, z):
        if q:
            k = float(np.clip((d - pres) / max(loin - pres, 1e-6), 0, 1))      # du plus près, en jaune, au plus loin, en bleu
            p.dot(*q, t.px(4.2 - 1.6 * k), (1 - .65 * k, .78 - .12 * k, .25 + .75 * k, .95), (0, 0, 0, .55), 1)
    if _cible.get("M") is not None and _cible.get("region") == r.as_pointer():
        M, k = np.array(_cible["M"]), _cible["k"]
        for rayon, c1, gros in ((1.1, rgb("FFFFFF"), 2), (.72, rgb("E5484D"), 2), (.3, rgb("FFFFFF"), 2)):
            A = np.linspace(0, 2 * math.pi, 41)
            C = np.stack([np.cos(A), np.sin(A), 0 * A], 1) * rayon * k @ M[:3, :3].T + M[:3, 3]
            L = [q for q in place(C)[0] if q]
            if len(L) > 1:
                p.line(L, c1, t.px(gros))
    p.flush()


def _draw():
    c = bpy.context
    if not in_comp(c.scene) or not comp_view(c):
        return
    try:
        _points(c, c.region)
        if _etat:
            _avancement(c.region)
    except Exception:                                   # une erreur de dessin se dit une fois, et ne casse pas la vue
        e = traceback.format_exc()
        if e not in _dit:
            _dit.add(e)
            print(e)


def draw(lay, context):
    """La partie « Caméra 3D » du volet Suivi"""
    q, src = _actif(context), video(context.object) if context.object and context.object.select_get() else None
    if src is None and q is None:
        return
    c = lay.column(align=True)
    c.label(text="Caméra 3D")
    if src is not None:
        r = c.row(align=True)
        r.scale_y = 1.3
        r.operator("nemo_kit.track_camera", text="Refaire" if camera_monde.monde(src) else "Suivre la caméra", icon="CAMERA_DATA")
    if q:
        c.label(text="Cliquer, puis viser dans l'image :")
        r = c.row(align=True)
        for k, n in (("TEXT", "Texte"), ("SOLID", "Solide"), ("NULL", "Nul")):
            r.operator("nemo_kit.camera_pose", text=n).kind = k
        if src is None and context.object != q[1] and context.object and context.object.select_get():
            c.operator("nemo_kit.camera_pose", text="Poser le calque choisi", icon="PINNED").kind = "LAYER"
        c.prop(context.scene.ak_suivi, "voir_3d")
        c.operator("nemo_kit.camera_oublie", text="Retirer", icon="X")


FIND = [("Suivre la caméra 3D", "3D Camera Tracker, Track Camera, matchmove, suivi 3D", "nemo_kit.track_camera", {}, 0),
        ("Poser un texte dans le décor", "Create Text and Camera, suivi 3D", "nemo_kit.camera_pose", {"kind": "TEXT"}, 0),
        ("Poser un solide dans le décor", "Create Solid and Camera, suivi 3D", "nemo_kit.camera_pose", {"kind": "SOLID"}, 0),
        ("Poser un objet nul dans le décor", "Create Null and Camera, suivi 3D", "nemo_kit.camera_pose", {"kind": "NULL"}, 0),
        ("Poser le calque choisi dans le décor", "suivi 3D, attacher", "nemo_kit.camera_pose", {"kind": "LAYER"}, 0)]
classes = (AK_OT_track_camera, AK_OT_camera_ecrit, AK_OT_camera_pose, AK_OT_camera_oublie)


def register():
    global _poignee
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.ak_clip3d = PointerProperty(type=bpy.types.MovieClip)
    bpy.types.Object.ak_cam_monde = PointerProperty(type=bpy.types.Object)
    if not bpy.app.background:
        _poignee = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _poignee
    if _poignee:
        bpy.types.SpaceView3D.draw_handler_remove(_poignee, "WINDOW")
        _poignee = None
    del bpy.types.Object.ak_cam_monde, bpy.types.Object.ak_clip3d
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
