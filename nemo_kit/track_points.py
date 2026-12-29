"""Suivi du mouvement : la vidéo, son temps, les points suivis, le calcul"""
import os
import bpy
import numpy as np
from contextlib import contextmanager
from . import legeres, temps_video
from .fx_noeuds import image_node

AUTO, WAS = "AK auto", "ak_stab"


# ---------------------------------------------------------------- la vidéo et son temps
def video(o):
    return temps_video.source(o)


def first_file(src):
    """Le fichier à ouvrir : la vidéo, ou la première image de la suite"""
    img, p = image_node(src).image, bpy.path.abspath(legeres.chemin(image_node(src).image))
    if img.source == "SEQUENCE":
        d, (stem, ext) = os.path.dirname(p), os.path.splitext(os.path.basename(p))
        base = stem.rstrip("0123456789")
        k = int(src.get("ak_first", 1))
        return next((q for n in range(len(stem) - len(base), 0, -1) if os.path.exists(q := os.path.join(d, f"{base}{k:0{n}d}{ext}"))), p)
    return p


def clip_of(src, make=False):
    c, p = src.ak_clip, first_file(src)
    if (c is None or bpy.path.abspath(c.filepath) != p) and make:
        if not os.path.exists(p):
            raise ValueError("Vidéo introuvable : " + os.path.basename(p))
        c = bpy.data.movieclips.load(p, check_existing=False)
        c.name = "Suivi · " + src.name
        src.ak_clip = c
    return c


def _course(src, scene):
    """(première image, dernière, ce que montre la vidéo à l'image f)"""
    a, b = (src.ak_entree, src.ak_sortie) if getattr(src, "ak_duree", False) else (scene.frame_start, scene.frame_end)
    if "ak_start" not in src:
        temps_video.adopt(src, scene)
    fps, n = src["ak_fps"], int(src["ak_n"])
    return max(a, scene.frame_start), min(b, scene.frame_end), lambda f: int(min(max(np.floor(temps_video.now(src, scene, f) * fps + 1e-3), 0), n * src.get(temps_video.TOURS, 1) - 1)) % n + 1


def table(src, scene):
    """{image de la compo: image de la vidéo}, le long du calque"""
    a, b, at = _course(src, scene)
    return {f: at(f) for f in range(a, b + 1)}


def here(src, scene):
    a, b, at = _course(src, scene)                      # une seule image : la vue le demande à chaque dessin
    return at(min(max(scene.frame_current, a), b)) if a <= b else 1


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
    pas, choisis = -1 if back else 1, [t for t in clip.tracking.tracks if t.select]
    vieux = [(t, i) for t in choisis for i in marks(t) if min(f, end) <= i <= max(f, end) and i != f]
    for t, i in vieux:                                  # les repères d'un suivi plus ancien s'éteignent : ce qui reste éteint n'a pas été refait
        t.markers.find_frame(i).mute = True
    while f != end:
        for t in clip.tracking.tracks:
            t.frames_limit = abs(end - f)
        with moment(context, clip, f):
            bpy.ops.clip.track_markers("EXEC_DEFAULT", backwards=back, sequence=True)
        # Échap pressée une fois, même bien avant, et Blender n'avance plus que d'une image par appel : on relance tant qu'il reste du chemin
        faits = set().union(*map(marks, choisis))
        if f + pas not in faits:
            break
        while f != end and f + pas in faits:
            f += pas
    for t, i in vieux:
        if (i - f) * pas > 0:                           # plus loin que l'arrêt : l'ancien suivi reste
            t.markers.find_frame(i).mute = False
    return end


def chosen(src):
    P = points(src)
    return [t for t in P if t.select] or P


def drop(src, names):
    c = src.ak_clip
    for t in c.tracking.tracks:
        t.select, t.hide = t.name in names, t.hide and t.name not in names
    with desk(bpy.context, c, 1):
        bpy.ops.clip.delete_track("EXEC_DEFAULT")
    return ""
