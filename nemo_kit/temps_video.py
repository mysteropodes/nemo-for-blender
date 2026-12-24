"""Le temps lu dans une vidéo ou un son : sa propriété, et sa valeur à une image"""
import bpy
from . import temps_lecture
from .fx_noeuds import image_node
from .reperes import T

PATH = '["ak_remap"]'


def now(o, scene, f=None):
    """Temps lu dans la vidéo à l'image f, en secondes"""
    f = temps_lecture.clock(scene, scene.frame_current)(o) if f is None else f
    if "ak_remap" in o:
        fc = next(iter(T().curves_for(o, PATH)), None) if T() else None
        return fc.evaluate(f) if fc else o["ak_remap"]
    v = (f - o["ak_start"]) * scene.render.fps_base / scene.render.fps * 100 / max(1, o.get("ak_stretch", 100))
    return max(0.0, min(v, o["ak_n"] / o["ak_fps"]))


ZERO = 10000                                            # Blender borne le compteur d'images : on part de loin, tout se règle ensuite par le décalage


def source(o):
    """Le calque qui porte la vidéo : lui-même, ou l'image cachée derrière son masque"""
    if not o or not hasattr(o, "material_slots"):
        return None
    for s in o.material_slots:
        nt = s.material and s.material.node_tree
        n = nt.nodes.get("AK_cache_coord") if nt else None
        if n:
            return n.object if n.object and n.object != o else None
    n = image_node(o)
    return o if n and n.image and n.image.source in {"MOVIE", "SEQUENCE"} else None


def _clip_fps(img):
    try:
        c = bpy.data.movieclips.load(bpy.path.abspath(img.filepath))
        v = c.fps
        bpy.data.movieclips.remove(c)
        return v
    except (RuntimeError, AttributeError):
        return 0


def adopt(o, scene):
    """Note d'où part la vidéo, sa cadence et sa longueur"""
    if "ak_start" in o:
        return
    u, img = image_node(o).image_user, image_node(o).image
    own = scene.render.fps / scene.render.fps_base
    o["ak_start"], o["ak_first"] = float(u.frame_start), int(u.frame_offset) + 1
    o["ak_n"] = max(1, img.frame_duration if img.source == "MOVIE" else u.frame_duration)
    o["ak_fps"] = float((_clip_fps(img) if img.source == "MOVIE" else 0) or own)
    o["ak_stretch"] = 100.0


def wire(scene, src, node):
    """Le numéro de l'image lue dépend du temps, du départ du calque et des réglages"""
    u = node.image_user
    u.driver_remove("frame_offset")
    u.frame_start, u.frame_duration, u.use_cyclic, u.use_auto_refresh = -ZERO, 10 ** 6, False, True
    d = u.driver_add("frame_offset").driver
    d.type = "SCRIPTED"

    def var(name, ident, path, kind="OBJECT"):
        v = d.variables.new()
        v.name, v.targets[0].id_type = name, kind
        v.targets[0].id, v.targets[0].data_path = ident, path
    var("n", src, '["ak_n"]')
    var("a", src, '["ak_first"]')
    var("s", src, '["ak_fps"]')
    if "ak_remap" in src:
        var("r", src, PATH)
        at = "r*s"
    else:
        var("z", src, '["ak_start"]')
        var("e", src, '["ak_stretch"]')
        var("f", scene, "render.fps", "SCENE")
        var("b", scene, "render.fps_base", "SCENE")
        at = "(frame-z)*s*b/f*100/max(e,1)"
        k = temps_lecture.sources(scene).get(src) if temps_lecture.used(scene) else None
        if k is not None:                               # vidéo d'un dossier remappé : elle suit le temps du dossier
            var("i", k, f'["{temps_lecture.NOW}"]')
            at = at.replace("frame", "i")
    if "ak_pas" in src:                                 # postérisation temporelle : le temps avance par paliers
        var("q", src, '["ak_pas"]')
        now_ = "i" if "(i-z)" in at else "frame"
        at = at.replace(f"({now_}-z)", f"(floor(({now_}-{scene.frame_start})/max(q,1)+.001)*max(q,1)+{scene.frame_start}-z)")
    d.expression = f"a+min(max(floor({at}+.001),0),n-1)-frame-{ZERO + 1}"
