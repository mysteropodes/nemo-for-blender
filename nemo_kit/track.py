"""Suivi du mouvement et stabilisation, comme le panneau Suivi d'After. Le suivi lui-même est celui de Blender (libmv) ;
ici : les points dans la vue, l'analyse, et l'écriture des clés sur la cible ou sur la vidéo."""
import json
import os
from contextlib import contextmanager
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Vector
from . import exprs, fx, remap, track_math as tm
from .blending import image_node
from .comp import PX
from .gfx import Pen, text
from .style import rgb
from .units import ROT, T, in_comp

AUTO, WAS = "AK auto", "ak_stab"
TINT = ("FFC14D", "5AD1FF", "8CF07A", "FF7AC8", "B79CFF", "FF8A66")
_handle, _grab = None, [None]


def _drawable(self, o):
    s = bpy.context.scene
    return in_comp(s) and o != bpy.context.object and o.name in s.objects and ("ak_calque" in o or o.type == "EMPTY")


class Suivi(bpy.types.PropertyGroup):
    kind: EnumProperty(name="Type", items=[("LOC", "Point", "Suit la position d'un détail contrasté"), ("FULL", "Point qui tourne et grandit", "Suit aussi la rotation et l'échelle du détail"),
                                          ("PLANE", "Surface plane", "Suit les quatre coins d'une surface : écran, affiche, écran de téléphone. Placer les coins à la main")])
    adapt: BoolProperty(name="S'adapter à chaque image", description="Compare avec l'image d'avant plutôt qu'avec la première : à cocher si le détail change d'aspect", default=False)
    target: PointerProperty(name="Cible", description="Le calque qui recevra le mouvement", type=bpy.types.Object, poll=_drawable)
    loc: BoolProperty(name="Position", default=True)
    rot: BoolProperty(name="Rotation", description="D'après deux points, ou un point qui tourne", default=False)
    size: BoolProperty(name="Échelle", description="D'après deux points, ou un point qui grandit", default=False)
    keep: BoolProperty(name="Garder l'écart", description="Le calque garde sa place par rapport au point, au lieu de venir dessus", default=False)
    result: EnumProperty(name="Résultat", items=[("SMOOTH", "Mouvement fluide", "Garde le mouvement de caméra, sans les secousses"), ("STILL", "Aucun mouvement", "Fige le cadre, comme sur un trépied")])
    soft: FloatProperty(name="Fluidité", description="Plus la valeur est haute, plus le mouvement est lisse", default=50, min=1, max=300, soft_max=100, precision=0, step=100, subtype="PERCENTAGE")
    crop: BoolProperty(name="Agrandir pour cacher les bords", default=True)


# ---------------------------------------------------------------- la vidéo et son temps
def video(o):
    return remap.source(o)


def first_file(src):
    """Le fichier à ouvrir : la vidéo, ou la première image de la suite"""
    img, p = image_node(src).image, bpy.path.abspath(image_node(src).image.filepath)
    if img.source == "SEQUENCE":
        d, (stem, ext) = os.path.dirname(p), os.path.splitext(os.path.basename(p))
        base = stem.rstrip("0123456789")
        k = int(src.get("ak_first", 1))
        return next((q for n in range(len(stem) - len(base), 0, -1) if os.path.exists(q := os.path.join(d, f"{base}{k:0{n}d}{ext}"))), p)
    return p


def clip_of(src, make=False):
    c, p = src.ak_clip, first_file(src)
    if (c is None or bpy.path.abspath(c.filepath) != p) and make:
        c = bpy.data.movieclips.load(p, check_existing=False)
        c.name = "Suivi · " + src.name
        src.ak_clip = c
    return c


def table(src, scene):
    """{image de la compo: image de la vidéo}, le long du calque"""
    a, b = (src.ak_entree, src.ak_sortie) if getattr(src, "ak_duree", False) else (scene.frame_start, scene.frame_end)
    if "ak_start" not in src:
        remap.adopt(src, scene)
    fps, n = src["ak_fps"], int(src["ak_n"])
    return {f: int(min(max(np.floor(remap.now(src, scene, f) * fps + 1e-3), 0), n - 1)) + 1 for f in range(max(a, scene.frame_start), min(b, scene.frame_end) + 1)}


def here(src, scene):
    t = table(src, scene)
    return t.get(scene.frame_current) or (t[min(t, key=lambda f: abs(f - scene.frame_current))] if t else 1)


def frame(src):
    """Cadre de la vidéo dans le repère du calque"""
    P = [v.co for v in src.data.vertices]
    return np.array([min(p.x for p in P), min(p.y for p in P)]), np.array([max(p.x for p in P), max(p.y for p in P)])


def local(src, uv):
    lo, hi = frame(src)
    return lo + np.asarray(uv, float) * (hi - lo)


# ---------------------------------------------------------------- les points
def points(src):
    c = src.ak_clip if src else None
    return [t for t in c.tracking.tracks if not t.name.startswith(AUTO)] if c else []


def marks(t):
    """{image de la vidéo: repère}, sans ceux où le suivi s'est arrêté"""
    return {m.frame: m for m in t.markers if not m.mute}


def nearest(t, f):
    M = marks(t) or {m.frame: m for m in t.markers}
    return M[min(M, key=lambda k: abs(k - f))] if M else None


def corners(m):
    """Les quatre coins du motif, dans la vidéo (0 à 1) : bas gauche, bas droite, haut droite, haut gauche"""
    return np.array([(m.co[0] + c[0], m.co[1] + c[1]) for c in m.pattern_corners])


def ensure(t, f):
    """Un repère à cette image, copie du plus proche"""
    m = next((m for m in t.markers if m.frame == f), None)
    if m is not None and not m.mute:
        return m
    q = nearest(t, f)
    co, pat, a, b = tuple(q.co), [tuple(c) for c in q.pattern_corners], tuple(q.search_min), tuple(q.search_max)
    m = t.markers.insert_frame(f, co=co)
    m.mute = False
    m.pattern_corners, m.search_min, m.search_max = pat, a, b
    return m


def shape(m, pat, room=None):
    """Pose le motif et sa zone de recherche. pat : coins par rapport au centre"""
    pat = np.asarray(pat, float)
    lo, hi = pat.min(0), pat.max(0)
    room = (hi - lo) * .75 if room is None else room
    m.search_min, m.search_max = (-9, -9), (9, 9)
    m.pattern_corners = [tuple(c) for c in pat]
    m.search_min, m.search_max = tuple(lo - room), tuple(hi + room)


def add(src, scene, uv=(.5, .5), name=None, half=None):
    c = clip_of(src, True)
    f, (w, h) = here(src, scene), c.size
    n = 1
    while name is None and f"Point {n}" in c.tracking.tracks:
        n += 1
    t = c.tracking.tracks.new(name=name or f"Point {n}", frame=f)
    m = t.markers[0]
    m.co = uv
    kind = scene.ak_suivi.kind
    r = np.array(half or ((.18, .18 * w / h) if kind == "PLANE" else (max(12, w * .012) / w, max(12, w * .012) / h)))
    shape(m, np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * r, r * (.35 if kind == "PLANE" else 2.4))
    tune(t, scene)
    return t


def tune(t, scene):
    s = scene.ak_suivi
    t.motion_model = {"LOC": "Loc", "FULL": "LocRotScale", "PLANE": "Perspective"}[s.kind]
    t.pattern_match = "PREV_FRAME" if s.adapt else "KEYFRAME"
    t.use_brute, t.use_normalization, t.correlation_min, t.frames_limit, t.margin = True, True, .7, 0, 0


# ---------------------------------------------------------------- l'analyse
@contextmanager
def desk(context, clip, k):
    """Le suivi de Blender ne marche que dans son éditeur de clip : une petite zone de l'écran en devient un le temps du calcul, sans être redessinée"""
    w = context.window or context.window_manager.windows[0]
    scr = w.screen
    a = next((a for a in scr.areas if a.type == "CLIP_EDITOR"), None) or min(scr.areas, key=lambda a: (a.type == "VIEW_3D", a == context.area, a.width * a.height))
    was = a.ui_type
    try:
        if a.type != "CLIP_EDITOR":
            a.type = "CLIP_EDITOR"
        sp = a.spaces.active
        sp.clip, sp.mode, sp.view = clip, "TRACKING", "CLIP"
        sp.clip_user.frame_current = k                  # sinon l'éditeur prêté garde une image ancienne, et Blender peut planter
        with context.temp_override(window=w, screen=scr, area=a, region=next(r for r in a.regions if r.type == "WINDOW")):
            yield
    finally:
        if a.ui_type != was:
            a.ui_type = was


@contextmanager
def moment(context, clip, f):
    """Le temps du calcul, l'éditeur prêté montre l'image f de la vidéo, sans toucher à l'image courante de la compo.
    Le départ du clip reste à 1 : le cache d'images de Blender ne remarque pas quand il change"""
    s = context.scene
    cur, a, b = s.frame_current, s.frame_start, s.frame_end
    try:
        clip.frame_start, s.frame_start, s.frame_end = 1, 1, max(2, clip.frame_duration)
        with desk(context, clip, f):
            yield
    finally:
        s.frame_start, s.frame_end = a, b
        if s.frame_current != cur:
            s.frame_current = cur


def run(context, clip, f, n, back=False):
    """Suit les points choisis sur n images à partir de l'image f de la vidéo"""
    if not os.path.exists(bpy.path.abspath(clip.filepath)):        # Blender plante sur une vidéo absente
        raise ValueError("Vidéo introuvable : " + os.path.basename(clip.filepath))
    end = max(1, f - n) if back else min(clip.frame_duration, f + n)
    for t in clip.tracking.tracks:
        t.frames_limit = n
    with moment(context, clip, f):
        bpy.ops.clip.track_markers("EXEC_DEFAULT", backwards=back, sequence=True)
    return end


def chosen(src):
    P = points(src)
    return [t for t in P if t.select] or P


class AK_OT_track(bpy.types.Operator):
    "Analyser la vidéo à partir de l'image courante. Échap pour arrêter"
    bl_idname = "nemo_kit.track"
    bl_label = "Analyser"
    bl_options = {"REGISTER", "UNDO"}
    back: BoolProperty(options={"SKIP_SAVE"})
    one: BoolProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return ("Revenir d'une image" if p.back else "Avancer d'une image") if p.one else ("Analyser vers le début" if p.back else "Analyser vers la fin") + ". Échap pour arrêter"

    @classmethod
    def poll(cls, context):
        return bool(points(video(context.object)))

    def begin(self, context):
        s, src = context.scene, video(context.object)
        self.src, self.t = src.name, table(src, s)
        self.pts = chosen(src)
        if not self.one:                                # comme After : un point posé ici mais jamais analysé part avec les autres
            f = here(src, s)
            self.pts += [t for t in points(src) if t not in self.pts and len(t.markers) < 2 and f in marks(t)]
        for t in src.ak_clip.tracking.tracks:
            t.select = t in self.pts
        self.f = here(src, s)
        for t in self.pts:
            ensure(t, self.f)
            tune(t, s)
        self.names = [t.name for t in self.pts]
        self.last = 1 if self.back else max(self.t.values(), default=1)
        if self.back:
            self.last = min(self.t.values(), default=1)
        if self.one:
            self.last = self.f + (-1 if self.back else 1)

    def step(self, context, n):
        """Un morceau d'analyse → encore à faire ?"""
        c = bpy.data.objects[self.src].ak_clip
        n = min(n, abs(self.last - self.f))
        if n <= 0:
            return False
        try:
            f = run(context, c, self.f, n, self.back)
        except ValueError as e:
            self.report({"ERROR"}, str(e))
            return False
        self.f = f
        alive = [t for t in (c.tracking.tracks[k] for k in self.names) if f in marks(t)]
        for t in c.tracking.tracks:
            t.select = t in alive
        return bool(alive) and f != self.last

    def show(self, context):
        F = [f for f, v in self.t.items() if v == self.f]
        if F:
            context.scene.frame_current = F[-1] if self.back else F[0]

    def end(self, context):
        c = bpy.data.objects[self.src].ak_clip
        T_ = [c.tracking.tracks[k] for k in self.names]
        for t in c.tracking.tracks:
            t.select = t.name in self.names
        lost = [t.name for t in T_ if self.f not in marks(t)]
        self.show(context)
        if lost:
            k = [max(marks(t)) if not self.back else min(marks(t)) for t in T_ if t.name in lost]
            F = [f for f, v in self.t.items() if v == k[0]]
            if F:
                context.scene.frame_current = F[0]
            self.report({"WARNING"}, f"{', '.join(lost)} : perdu à l'image {F[0] if F else k[0]}. Replacer le point ici, puis relancer")
        T().redraw()

    def execute(self, context):
        self.begin(context)
        while self.step(context, 200):
            pass
        self.end(context)
        return {"FINISHED"}

    def invoke(self, context, event):
        if self.one or bpy.app.background:
            return self.execute(context)
        self.begin(context)
        self.timer = context.window_manager.event_timer_add(.01, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        stop = event.type in {"ESC", "RIGHTMOUSE"}
        if event.type == "TIMER" or stop:
            if stop or not self.step(context, 8):
                context.window_manager.event_timer_remove(self.timer)
                self.end(context)
                return {"FINISHED"}
            self.show(context)
        return {"RUNNING_MODAL"}


# ---------------------------------------------------------------- écrire des clés
def dense(o, path, i, X, Y, line=True):
    """Une clé par image, à la place de celles qui étaient là"""
    v = o.path_resolve(path)
    if i is None:
        fx_put(o, path, float(Y[0]))
    else:
        v[i] = float(Y[0])
    o.keyframe_insert(path, index=-1 if i is None else i, frame=float(X[0]))
    fc = next(c for c in T().curves_for(o, path) if i is None or c.array_index == i)
    P = fc.keyframe_points
    for k in reversed(range(len(P))):
        if X[0] - .01 <= P[k].co.x <= X[-1] + .01:
            P.remove(P[k], fast=True)
    a = len(P)
    P.add(len(X))
    n = len(P)
    co, typ = np.empty(n * 2, np.float32), np.empty(n, np.int32)
    P.foreach_get("co", co)
    P.foreach_get("interpolation", typ)
    co[a * 2:], typ[a:] = np.stack((X, Y), 1).astype(np.float32).ravel(), 1
    P.foreach_set("co", co)
    P.foreach_set("interpolation", typ)
    fc.update()


def fx_put(o, path, v):
    o[path[2:-2]] = v


def path_of(src, t, scene, tab=None):
    """[(image de la compo, place du point dans le calque, coins)] là où le suivi a réussi"""
    M = marks(t)
    out = []
    for f, k in (tab or table(src, scene)).items():
        if k in M:
            out.append((f, local(src, M[k].co), local(src, corners(M[k]))))
    return out


def together(src, scene, P):
    """Les images communes à tous ces points → (images, places N×points×2, coins N×points×4×2)"""
    tab = table(src, scene)
    L = [{f: (a, b) for f, a, b in path_of(src, t, scene, tab)} for t in P]
    F = [f for f in tab if all(f in q for q in L)]
    return F, np.array([[q[f][0] for q in L] for f in F]), np.array([[q[f][1] for q in L] for f in F])


def turns(A, C, kind):
    """Rotation et échelle image par image, depuis la première : d'après l'écart entre les points, ou les coins du motif si un seul point"""
    Q = A if A.shape[1] > 1 else C[:, 0]
    M = [tm.fit(Q[0], q) for q in Q]
    z = np.array([complex(m[0, 0], m[1, 0]) for m in M])
    return np.unwrap(np.angle(z)), abs(z)


def up(o, f):
    return exprs.matrix(o.parent, f) @ o.matrix_parent_inverse if o.parent else None


def attach(context, src, target, P):
    """Donne à la cible le mouvement des points"""
    s = context.scene.ak_suivi
    F, A, C = together(src, context.scene, P)
    if len(F) < 2:
        return "Analyser d'abord : ces points n'ont pas deux images en commun"
    M = [exprs.matrix(src, f) for f in F]
    W = np.array([[(m @ Vector((*p, 0)))[:3] for p in a] for m, a in zip(M, A)])
    lead = W[:, 0]
    cur = min(range(len(F)), key=lambda k: abs(F[k] - context.scene.frame_current)) if s.keep else 0      # avec l'écart, ce qu'on voit maintenant est juste
    if s.loc:
        d = Vector((0, 0, 0))
        if s.keep:
            d = exprs.matrix(target, F[cur]).translation - Vector(lead[cur])
        L = []
        for f, p in zip(F, lead):
            q, u = Vector(p) + d, up(target, f)
            L.append((u.inverted_safe() @ q if u else q)[:2])
        L = np.array(L)
        for i in (0, 1):
            dense(target, "location", i, F, L[:, i])
    if s.rot or s.size:
        a, k = turns(W[..., :2], np.array([[[(m @ Vector((*p, 0)))[:2] for p in c] for c in q] for m, q in zip(M, C)]), s.kind)
        r0, s0 = exprs.post(target, ROT, F[cur]), exprs.post(target, "scale", F[cur])
        if s.rot:
            dense(target, ROT, 2, F, r0[2] + a - a[cur])
        if s.size:
            for i in (0, 1):
                dense(target, "scale", i, F, s0[i] * k / k[cur])
    return ""


def pin(context, src, target, P):
    """Quatre points, ou les quatre coins d'une surface : l'effet Quatre coins de la cible les épouse"""
    from .fx_points import CORNERS, frame as box
    F, A, C = together(src, context.scene, P)
    if len(F) < 2:
        return "Analyser d'abord : ces points n'ont pas deux images en commun"
    if len(P) >= 4:
        q = A[0, :4]
        c = q.mean(0)
        turn = sorted(range(4), key=lambda i: np.arctan2(q[i, 1] - c[1], q[i, 0] - c[0]))      # bas gauche, bas droite, haut droite, haut gauche
        Q = A[:, turn]
    elif context.scene.ak_suivi.kind == "PLANE":
        Q = C[:, 0]
    else:
        return "Choisir quatre points, ou le type « Surface plane »"
    i = next((i for i, k, on in fx.stack(target) if k == "pin"), None)
    if i is None:
        if not fx.fits(target, "pin"):
            return "Ce calque ne peut pas recevoir l'effet Perspective par les coins"
        i = fx.add(context, target, "pin")
        if i is None:
            return "Ce calque a déjà trop d'effets"
        fx.rebuild(target)
    x0, y0, x1, y1 = box(target)
    order = {(0, 0): 0, (1, 0): 1, (1, 1): 2, (0, 1): 3}
    V = np.empty((len(F), 4, 2))
    for n, f in enumerate(F):
        m, back = exprs.matrix(src, f), exprs.matrix(target, f).inverted_safe()
        V[n] = [(back @ (m @ Vector((*p, 0))))[:2] for p in Q[n]]
    for a, b, u, v in CORNERS:
        p = V[:, order[(u, v)]]
        dense(target, fx.path(i, a), None, F, (p[:, 0] - (x1 if u else x0)) * PX)
        dense(target, fx.path(i, b), None, F, -(p[:, 1] - (y1 if v else y0)) * PX)
    target.update_tag()
    return ""


# ---------------------------------------------------------------- stabiliser
KEYS = (("location", (0, 1)), (ROT, (2,)), ("scale", (0, 1)))


def remember(o):
    """Garde les clés d'avant la stabilisation, pour pouvoir la refaire ou l'enlever"""
    if WAS in o:
        return
    out = {}
    for p, I in KEYS:
        v = o.path_resolve(p)
        for i in I:
            fc = next((c for c in T().curves_for(o, p) if c.array_index == i), None)
            out[f"{p}|{i}"] = {"v": v[i], "k": [(*k.co, *k.handle_left, *k.handle_right, k.interpolation, k.handle_left_type, k.handle_right_type) for k in fc.keyframe_points] if fc else []}
    o[WAS] = json.dumps(out)


def restore(o):
    """Remet les clés d'avant"""
    if WAS not in o:
        return False
    for name, q in json.loads(o[WAS]).items():
        p, i = name.split("|")
        i = int(i)
        fc = next((c for c in T().curves_for(o, p) if c.array_index == i), None)
        if q["k"]:
            if fc is None:
                o.keyframe_insert(p, index=i)
                fc = next(c for c in T().curves_for(o, p) if c.array_index == i)
            while len(fc.keyframe_points):
                fc.keyframe_points.remove(fc.keyframe_points[-1], fast=True)
            fc.keyframe_points.add(len(q["k"]))
            for k, r in zip(fc.keyframe_points, q["k"]):
                k.co, k.interpolation, k.handle_left_type, k.handle_right_type = r[:2], r[6], r[7], r[8]
                k.handle_left, k.handle_right = r[2:4], r[4:6]
            fc.update()
        elif fc is not None:
            while len(fc.keyframe_points):
                fc.keyframe_points.remove(fc.keyframe_points[-1], fast=True)
            exprs._drop(o, fc)
        o.path_resolve(p)[i] = q["v"]
    del o[WAS]
    o.update_tag()
    return True


def correct(o, F, C):
    """Compose chaque image du calque avec sa correction (matrices 3×3 dans son repère) et l'écrit en clés"""
    from mathutils import Matrix
    L, R_, S_ = [], [], []
    for f, c in zip(F, C):
        b = [exprs.post(o, p, f) for p in ("location", ROT, "scale")]
        a = b[1][2]
        th, k = np.arctan2(c[1, 0], c[0, 0]), np.hypot(c[0, 0], c[1, 0])
        q = Matrix.Rotation(a, 2) @ Vector((c[0, 2] * b[2][0], c[1, 2] * b[2][1]))
        L.append((b[0][0] + q.x, b[0][1] + q.y))
        R_.append(a + th)
        S_.append((b[2][0] * k, b[2][1] * k))
    L, R_, S_ = np.array(L), np.array(R_), np.array(S_)
    for i in (0, 1):
        dense(o, "location", i, F, L[:, i])
    if np.ptp(R_) > 1e-6 or abs(R_[0] - exprs.post(o, ROT, F[0])[2]) > 1e-6:
        dense(o, ROT, 2, F, R_)
    if np.ptp(S_[:, 0]) > 1e-6 or abs(S_[0, 0] - exprs.post(o, "scale", F[0])[0]) > 1e-6:
        for i in (0, 1):
            dense(o, "scale", i, F, S_[:, i])


def settle(scene, lo, hi, H):
    """Corrections d'après le chemin de l'image H (matrices : première image → chaque image) → (matrices, agrandissement)"""
    s, c = scene.ak_suivi, (lo + hi) / 2
    V = np.array([tm.split(m, c) for m in H])
    V[:, 2] = np.unwrap(V[:, 2])
    W = np.zeros_like(V) if s.result == "STILL" else tm.smooth(V, s.soft / 100 * scene.render.fps / scene.render.fps_base)
    C = [tm.join(w, c) @ np.linalg.inv(m) for w, m in zip(W, H)]
    z = 1.0
    if s.crop:
        z = tm.cover(C, lo, hi)
        C = [tm.zoom(z, c) @ m for m in C]
    return C, z


def steady(context, o, src, P):
    """Stabilise d'après des points posés à la main : un point fixe la position, deux ou plus aussi la rotation et l'échelle"""
    s = context.scene.ak_suivi
    F, A, _C = together(src, context.scene, P)
    if len(F) < 2:
        return "Analyser d'abord : ces points n'ont pas deux images en commun"
    H = []
    for a in A:
        m = tm.fit(A[0], a)
        th, k = np.arctan2(m[1, 0], m[0, 0]) if s.rot else 0.0, np.hypot(m[0, 0], m[1, 0]) if s.size else 1.0
        z = k * np.exp(1j * th)
        p, q = A[0].mean(0), a.mean(0)
        H.append(tm.build(z, q - np.array([z.real * p[0] - z.imag * p[1], z.imag * p[0] + z.real * p[1]])))
    restore(o)
    remember(o)
    lo, hi = frame(src)
    C, _z = settle(context.scene, lo, hi, H)
    correct(o, F, C)
    return ""


STEP = 24


def scan(context, src, note=lambda k: None):
    """Suit tout seul une centaine de détails par morceaux de vidéo → gardé dans le clip"""
    s, c = context.scene, clip_of(src, True)
    K = sorted(set(table(src, s).values()))
    if len(K) < 2:
        return False
    tr = c.tracking.tracks
    for t in [t for t in tr if t.name.startswith(AUTO)]:
        tr.remove(t) if hasattr(tr, "remove") else None
    w, h = c.size
    for a in range(K[0], K[-1], STEP):
        note((a - K[0]) / max(1, K[-1] - K[0]))
        old = {t.name for t in tr}
        for t in tr:
            t.select = False
        with moment(context, c, a):
            for th in (.3, .06, .01, .001):             # d'abord les détails francs ; s'il y en a peu, on est moins exigeant
                bpy.ops.clip.detect_features("EXEC_DEFAULT", placement="FRAME", margin=int(w * .02), threshold=th, min_distance=int(w * .055))
                new = [t for t in tr if t.name not in old]
                if len(new) >= 25:
                    break
        for n, t in enumerate(new):
            t.name = f"{AUTO} {a}.{n}"
            t.motion_model, t.pattern_match, t.use_brute, t.use_normalization, t.correlation_min = "Loc", "KEYFRAME", True, True, .75
            t.select, t.hide = True, False
            m = t.markers[0]
            r = np.array((max(10, w * .008) / w, max(10, w * .008) / h))
            shape(m, np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * r, r * 3)
        if new:
            run(context, c, a, min(STEP, K[-1] - a))
        for t in new:
            t.select, t.hide = False, True
    src["ak_suivi_auto"] = json.dumps([K[0], K[-1]])
    return True


def journey(src, scene):
    """Chemin de l'image d'après les détails suivis : [(image de la vidéo, matrice)] et part de détails d'accord"""
    M = [{k: local(src, m.co) for k, m in marks(t).items()} for t in src.ak_clip.tracking.tracks if t.name.startswith(AUTO)]
    K = sorted({k for m in M for k in m})
    lo, hi = frame(src)
    tol, H, good = float((hi - lo).max()) * .0025, {K[0]: np.eye(3)} if K else {}, []
    for a, b in zip(K, K[1:]):
        P = [(m[a], m[b]) for m in M if a in m and b in m]
        if len(P) >= 2:
            S_, ok = tm.robust([p for p, _q in P], [q for _p, q in P], tol)
            good.append(ok.mean())
        else:
            S_ = np.eye(3)
        H[b] = S_ @ H[a]
    return H, float(np.mean(good)) if good else 0.0


def automatic(context, o, src, note=lambda k: None):
    s = context.scene
    K = sorted(set(table(src, s).values()))
    done = json.loads(src.get("ak_suivi_auto", "[0,-1]"))
    if src.ak_clip is None or clip_of(src, True) is None or not any(t.name.startswith(AUTO) for t in src.ak_clip.tracking.tracks) or done[0] > K[0] or done[1] < K[-1]:
        try:
            if not scan(context, src, note):
                return "Cette vidéo n'a qu'une image", 1
        except ValueError as e:
            return str(e), 1
    H, good = journey(src, s)
    if good < .2:
        return "Pas assez de détails à suivre dans cette vidéo. Poser des points à la main", 1
    tab = {f: k for f, k in table(src, s).items() if k in H}
    F = list(tab)
    restore(o)
    remember(o)
    lo, hi = frame(src)
    C, z = settle(s, lo, hi, [H[tab[f]] for f in F])
    correct(o, F, C)
    return "", z


class AK_OT_track_do(bpy.types.Operator):
    bl_idname = "nemo_kit.track_do"
    bl_label = "Suivi"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(items=[("ADD", "Ajouter un point", "Pose un point au milieu de la vidéo ; le tirer sur un détail contrasté"), ("DROP", "Supprimer le point", "Enlève le point"),
                            ("APPLY", "Appliquer", "Donne le mouvement des points à la cible"), ("PIN", "Incruster (Quatre coins)", "La cible épouse la surface suivie, ou les quatre points"),
                            ("STEADY", "Stabiliser d'après les points", "La vidéo bouge à l'envers pour que les points restent en place"),
                            ("AUTO", "Stabilisation automatique", "Analyse toute la vidéo et enlève les secousses, sans rien poser"),
                            ("BACK", "Retirer la stabilisation", "Remet les clés d'avant"), ("NULL", "Nouvel objet nul comme cible", "Crée un objet nul et le choisit comme cible"), ("SELECT", "Choisir le point", "")])
    name: StringProperty(options={"SKIP_SAVE"})
    more: BoolProperty(options={"SKIP_SAVE"})

    @classmethod
    def description(cls, context, p):
        return next(i.description for i in p.bl_rna.properties["do"].enum_items if i.identifier == p.do)

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and in_comp(context.scene) and video(context.object) is not None

    def invoke(self, context, event):
        self.more = event.shift
        return self.execute(context)

    def execute(self, context):
        s, o = context.scene, context.object
        src, u, bad = video(o), s.ak_suivi, ""
        P = chosen(src)
        if self.do == "ADD":
            n = len(points(src))
            t = add(src, s, (.5 + .06 * (n % 4) * (-1 if n % 2 else 1), .5))
            for q in points(src):
                q.select = q == t
        elif self.do == "SELECT":
            for q in points(src):
                q.select = q.name == self.name or (self.more and q.select)
        elif self.do == "DROP":
            bad = drop(src, [t.name for t in P if not self.name or t.name == self.name] or [self.name])
        elif self.do == "NULL":
            bpy.ops.nemo_kit.add_layer("EXEC_DEFAULT", kind="NULL")
            u.target = context.object
            u.target.name = "Suivi " + src.name
            T().pick(context, [o])
        elif self.do in {"APPLY", "PIN"}:
            if u.target is None or u.target.name not in s.objects:
                bad = "Choisir d'abord un calque cible"
            elif u.target in {o, src}:
                bad = "La cible doit être un autre calque"
            else:
                bad = (attach if self.do == "APPLY" else pin)(context, src, u.target, P)
        elif self.do == "STEADY":
            bad = steady(context, o, src, P)
        elif self.do == "AUTO":
            wm = context.window_manager
            wm.progress_begin(0, 100)
            try:
                bad, z = automatic(context, o, src, lambda k: wm.progress_update(int(k * 100)))
            finally:
                wm.progress_end()
            if not bad:
                self.report({"WARNING"} if z > 1.35 else {"INFO"}, f"Vidéo stabilisée, agrandie à {z * 100:.0f} %" + (" : baisser la fluidité pour moins agrandir" if z > 1.35 else "") if u.crop else "Vidéo stabilisée")
        elif self.do == "BACK" and not restore(o):
            bad = "Ce calque n'est pas stabilisé"
        if bad:
            self.report({"WARNING"}, bad)
            return {"CANCELLED"}
        T().redraw()
        return {"FINISHED"}


def drop(src, names):
    c = src.ak_clip
    for t in c.tracking.tracks:
        t.select, t.hide = t.name in names, t.hide and t.name not in names
    with desk(bpy.context, c, 1):
        bpy.ops.clip.delete_track("EXEC_DEFAULT")
    return ""


# ---------------------------------------------------------------- dans la vue
def shown(context):
    """(calque vidéo, image de la vidéo, points) quand on peut les toucher"""
    try:
        o = context.object
        if context.mode != "OBJECT" or o is None or not o.select_get() or not in_comp(context.scene) or context.scene.ak_2d or not T() or context.screen.is_animation_playing:
            return None, 0, []
        src = video(o)
        P = points(src) if src else []
        return (src, here(src, context.scene), P) if P else (None, 0, [])
    except (AttributeError, ReferenceError):
        return None, 0, []


def screen(context, src, uv):
    return location_3d_to_region_2d(context.region, context.region_data, src.matrix_world @ Vector((*local(src, uv), 0)))


def under(context, mx, my):
    """(point, partie) sous la souris : C centre, 0-3 coin du motif, S0-S3 coin de la recherche"""
    src, f, P = shown(context)
    m, u, best = Vector((mx, my)), T().px(1) if T() else 1, None
    for t in P:
        k = nearest(t, f)
        if k is None:
            continue
        L = [(q, str(i), 7) for i, q in enumerate(corners(k))]
        a, b, c = np.array(k.search_min), np.array(k.search_max), np.array(k.co)
        L += [(c + (a[0] if x else b[0], a[1] if y else b[1]), f"S{i}", 7) for i, (x, y) in enumerate(((1, 1), (0, 1), (0, 0), (1, 0)))]
        for q, part, r in L:
            p = screen(context, src, q)
            d = (p - m).length if p else 99
            if d < r * u and (best is None or d < best[0]):
                best = d, t, part
        if best is None or best[1] != t:                # l'intérieur du motif le déplace
            Q = [screen(context, src, q) for q in corners(k)]
            if all(Q) and _in(Q, m):
                d = 8 * u
                if best is None or d < best[0]:
                    best = d, t, "C"
    return (src, f, *best[1:]) if best else None


def _in(Q, m):
    n = 0
    for a, b in zip(Q, Q[1:] + Q[:1]):
        if (a.y > m.y) != (b.y > m.y) and m.x < (b.x - a.x) * (m.y - a.y) / (b.y - a.y) + a.x:
            n += 1
    return n % 2 == 1


class AK_OT_track_point(bpy.types.Operator):
    "Déplacer le point de suivi, agrandir son motif ou sa zone de recherche"
    bl_idname = "nemo_kit.track_point"
    bl_label = "Déplacer un point de suivi"
    bl_options = {"REGISTER", "UNDO"}

    def uv(self, context, event, src):
        c, a = (event.mouse_region_x, event.mouse_region_y), (context.region, context.region_data)
        m = src.matrix_world.inverted_safe()
        p, d = m @ region_2d_to_origin_3d(*a, c), m.to_3x3() @ region_2d_to_vector_3d(*a, c)
        p = p + d * (-p.z / d.z) if abs(d.z) > 1e-6 else p
        lo, hi = frame(src)
        return (np.array(p[:2]) - lo) / (hi - lo)

    def invoke(self, context, event):
        h = under(context, event.mouse_region_x, event.mouse_region_y) if context.region_data and context.region.type == "WINDOW" else None
        if not h:
            return {"PASS_THROUGH"}
        src, self.f, t, self.part = h
        self.src, self.point = src.name, t.name
        for q in points(src):
            q.select = q == t or (event.shift and q.select)
        m = ensure(t, self.f)
        self.co, self.pat, self.room = np.array(m.co), np.array([tuple(c) for c in m.pattern_corners]), (np.array(m.search_min), np.array(m.search_max))
        self.at = self.uv(context, event, src)
        _grab[0] = t.name, self.part
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def put(self, d):
        src = bpy.data.objects[self.src]
        m = ensure(src.ak_clip.tracking.tracks[self.point], self.f)
        a, b = self.room
        gap = ((self.pat.min(0) - a) + (b - self.pat.max(0))) / 2
        if self.part == "C":
            m.co = self.co + d
        elif self.part[0] == "S":
            i = int(self.part[1])
            k = d * ((-1, 1, 1, -1)[i], (-1, -1, 1, 1)[i])
            shape(m, self.pat, np.maximum(gap + k, 0))
        elif bpy.context.scene.ak_suivi.kind == "PLANE":                # chaque coin est libre
            pat = self.pat.copy()
            pat[int(self.part)] += d
            c = pat.mean(0)
            m.co = self.co + c
            shape(m, pat - c, gap)
        else:
            i = int(self.part)
            r = np.maximum(abs(self.pat).max(0) + d * ((-1, 1, 1, -1)[i], (-1, -1, 1, 1)[i]), .004)
            shape(m, np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)]) * r, gap)

    def modal(self, context, event):
        src = bpy.data.objects.get(self.src)
        if src is None:
            return {"CANCELLED"}
        if event.type == "MOUSEMOVE":
            self.put(self.uv(context, event, src) - self.at)
            context.area.tag_redraw()
        elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
            _grab[0] = None
            T().redraw()
            return {"FINISHED"}
        elif event.type in {"ESC", "RIGHTMOUSE"} and event.value == "PRESS":
            self.part = "C"
            self.put(np.zeros(2))
            m = ensure(src.ak_clip.tracking.tracks[self.point], self.f)
            shape(m, self.pat, ((self.pat.min(0) - self.room[0]) + (self.room[1] - self.pat.max(0))) / 2)
            _grab[0] = None
            return {"CANCELLED"}
        return {"RUNNING_MODAL"}


class AK_GT_track(bpy.types.Gizmo):
    """Zone sensible, sans dessin"""
    bl_idname = "AK_GT_track"

    def draw(self, context):
        pass

    def test_select(self, context, location):
        try:
            return 0 if under(context, *location) else -1
        except (ReferenceError, AttributeError):
            return -1


class AK_GGT_track(bpy.types.GizmoGroup):
    bl_idname = "AK_GGT_track"
    bl_label = "Points de suivi"
    bl_space_type = "VIEW_3D"
    bl_region_type = "WINDOW"
    bl_options = {"PERSISTENT"}

    @classmethod
    def poll(cls, context):
        return context.region_data is not None and bool(shown(context)[2])

    @classmethod
    def setup_keymap(cls, keyconfig):
        km = keyconfig.keymaps.new(name="Nemo Kit : points de suivi", space_type="VIEW_3D", region_type="WINDOW")
        km.keymap_items.new("gizmogroup.gizmo_tweak", "LEFTMOUSE", "PRESS", any=True)
        return km

    def setup(self, context):
        self.gizmos.new("AK_GT_track").target_set_operator("nemo_kit.track_point")


def _draw():
    c = bpy.context
    try:
        if c.region_data is None:
            return
        src, f, P = shown(c)
        if not P:
            return
        p, u, white, dark = Pen(), T().px, rgb("FFFFFF"), rgb("10141C")
        words = []
        for n, t in enumerate(P):
            tint = rgb(TINT[n % len(TINT)])
            M = marks(t)
            K = sorted(M)
            if len(K) > 1:                              # le chemin suivi
                way = [screen(c, src, M[k].co) for k in K[::max(1, len(K) // 400)]]
                if all(way):
                    p.line(way, tint[:3] + (.75,), u(1.2))
            k = nearest(t, f)
            if k is None:
                continue
            on, a = t.select, 1 if f in M else .35
            Q = [screen(c, src, q) for q in corners(k)]
            co, lo, hi = np.array(k.co), np.array(k.search_min), np.array(k.search_max)
            S = [screen(c, src, co + q) for q in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
            m = screen(c, src, co)
            if not all(Q) or not all(S) or not m:
                continue
            for L, col, w in ((S, white[:3] + (.45 * a if on else .15,), 1), (Q, tint[:3] + (a,), 1.6 if on else 1)):
                p.line(L + L[:1], dark[:3] + (.35 * a,), u(w + 1.4))
                p.line(L + L[:1], col, u(w))
            if on:
                for q in Q:
                    p.rect(q.x - u(3), q.y - u(3), q.x + u(3), q.y + u(3), white[:3] + (a,))
            r = u(6)
            for d in ((r, 0), (0, r)):
                p.line([(m.x - d[0], m.y - d[1]), (m.x + d[0], m.y + d[1])], dark[:3] + (.5 * a,), u(2.6))
                p.line([(m.x - d[0], m.y - d[1]), (m.x + d[0], m.y + d[1])], white[:3] + (a,), u(1.2))
            words.append((max(q.x for q in S) + u(5), max(q.y for q in S) - u(9), t.name, tint[:3] + (a,)))
        p.flush()
        for x, y, w, col in words:
            text(x, y, w, u(11), col)
    except (ReferenceError, AttributeError, IndexError):
        pass


# ---------------------------------------------------------------- le volet
class AK_PT_track(bpy.types.Panel):
    bl_label = "Suivi et stabilisation"
    bl_space_type, bl_region_type, bl_category = "NLA_EDITOR", "UI", "Suivi"

    @classmethod
    def poll(cls, context):
        from . import docking
        return docking.here(cls, context) and in_comp(context.scene)

    def draw_header_preset(self, context):
        from . import floating
        floating.button(self.layout, context, "R")

    def draw(self, context):
        lay, s, o = self.layout, context.scene.ak_suivi, context.object
        src = video(o) if o and o.select_get() else None
        if src is None:
            c = lay.column()
            c.enabled = False
            c.label(text="Choisir un calque vidéo")
            return
        do = lambda l, k, t=None, i="NONE", **m: [setattr(q := l.operator("nemo_kit.track_do", text=t, icon=i), "do", k)] + [setattr(q, a, v) for a, v in m.items()]
        c = lay.column(align=True)
        c.label(text="Stabilisation automatique")
        c.prop(s, "result", text="")
        if s.result == "SMOOTH":
            c.prop(s, "soft", slider=True)
        c.prop(s, "crop")
        r = c.row(align=True)
        do(r, "AUTO", "Refaire" if WAS in o else "Stabiliser")
        if WAS in o:
            do(r, "BACK", "Retirer")
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Suivi du mouvement")
        c.prop(s, "kind", text="")
        c.prop(s, "adapt")
        P = points(src)
        f = here(src, context.scene)
        for t in P:
            r = c.row(align=True)
            q = r.operator("nemo_kit.track_do", text=f"{t.name}   {len(marks(t))} im." + ("" if f in marks(t) else "  ·  absent ici"), depress=t.select)
            q.do, q.name = "SELECT", t.name
            q = r.operator("nemo_kit.track_do", text="", icon="X")
            q.do, q.name = "DROP", t.name
        do(c, "ADD", "Ajouter un point", "ADD")
        if not P:
            return
        r = c.row(align=True)
        r.scale_x, r.alignment = 2.4, "CENTER"
        for back, one, i in ((True, False, "TRACKING_BACKWARDS"), (True, True, "TRACKING_BACKWARDS_SINGLE"), (False, True, "TRACKING_FORWARDS_SINGLE"), (False, False, "TRACKING_FORWARDS")):
            q = r.operator("nemo_kit.track", text="", icon=i)
            q.back, q.one = back, one
        lay.separator()
        c = lay.column(align=True)
        c.label(text="Donner le mouvement à")
        r = c.row(align=True)
        r.prop(s, "target", text="")
        do(r, "NULL", "", "EMPTY_AXIS")
        r = c.row(align=True)
        for n in ("loc", "rot", "size"):
            r.prop(s, n, toggle=True)
        c.prop(s, "keep")
        do(c, "APPLY", "Appliquer")
        if s.kind == "PLANE" or len(P) >= 4:
            do(c, "PIN", "Incruster (Quatre coins)")
        do(c, "STEADY", "Stabiliser d'après les points")


class AK_OT_show_track(bpy.types.Operator):
    "Ouvrir le volet Suivi"
    bl_idname = "nemo_kit.show_track"
    bl_label = "Suivi et stabilisation"

    def execute(self, context):
        from . import panes
        panes.show(context, "Suivi", "R")
        return {"FINISHED"}


classes = (Suivi, AK_OT_track, AK_OT_track_do, AK_OT_track_point, AK_GT_track, AK_GGT_track, AK_PT_track, AK_OT_show_track)


def register():
    global _handle
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.ak_suivi = PointerProperty(type=Suivi)
    bpy.types.Object.ak_clip = PointerProperty(type=bpy.types.MovieClip)
    if not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(_draw, (), "WINDOW", "POST_PIXEL")


def unregister():
    global _handle
    if _handle:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
        _handle = None
    del bpy.types.Scene.ak_suivi, bpy.types.Object.ak_clip
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
