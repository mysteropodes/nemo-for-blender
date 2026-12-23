"""Compo posée dans une autre : son cadre, qui la coupe à la taille de sa compo d'origine, ses durées et sa cadence"""
import json
import bpy
from mathutils import Matrix, Vector
from . import folder_time, paint, precomp, precomp_opacite, temps_lecture
from .comp import size_units
from .comp_empreinte import _alive
from .comp_lien import COMP, CROP, EDGE, FRAME, IPS, SPAN, TITLE, comp_of, links, scan
from .units import T


# ---------------------------------------------------------------- ses durées et sa cadence
def _spans(scene, k):
    """La durée qu'un calque du contenu a d'office : celle de sa compo"""
    s, done = comp_of(k), False
    for m, x in links(s, scan(scene, k)).items():
        want = list(x.get(SPAN) or (s.frame_start, s.frame_end))
        if list(m.get(SPAN) or ()) != want:
            m[SPAN], done = want, True
    return done


def _clockwork(scene, k):
    """La cadence et le début de l'origine, que lit le temps du calque"""
    s, done = comp_of(k), False
    ips = s.render.fps / s.render.fps_base
    if abs(k.get(IPS, 0) - ips) > 1e-6:
        k[IPS], done = ips, True
    if temps_lecture.KEY not in k:
        start(scene, k, T().span_of(k, scene)[0])
        done = True
    if k.get(temps_lecture.ZERO) != float(s.frame_start):
        k[temps_lecture.ZERO], done = float(s.frame_start), True
    if done:
        folder_time.wire(k, scene)
        k.update_tag()
    was, c = k.get(TITLE), precomp.folder(k, scene)
    if was != s.name:                                   # la compo a changé de nom : le calque qui portait l'ancien suit
        if was and c.name.startswith(was) and c.name[len(was):].strip(" .0123456789") == "":
            c.name = k.name = s.name + c.name[len(was):]
        k[TITLE] = s.name
    return done


def start(scene, k, f):
    """Le temps ordinaire d'une compo posée à l'image f : sa première image, puis à vitesse normale"""
    s = comp_of(k)
    ips = s.render.fps / s.render.fps_base
    n = max(1, round((s.frame_end + 1 - s.frame_start) / ips * temps_lecture.rate(scene)))
    k[IPS] = ips
    folder_time.natural(k, scene, s.frame_start, f, f + n - 1)


# ---------------------------------------------------------------- le cadre
def ensure_frame(scene, k, c=None):
    """Un repère invisible, au centre du cadre de la compo posée : il suit son point d'ancrage et sert à rogner"""
    f, c = k.get(FRAME), c or precomp.folder(k, scene)
    if f is not None and f.parent == k and f.name in c.objects:
        return f
    base = f.matrix_parent_inverse.copy() if f is not None else Matrix()
    if f is None or f.parent != k:
        f = bpy.data.objects.new(k.name + " – cadre", None)
        f[EDGE], f.empty_display_size, f.hide_select = 1, .0001, True
    for old in list(f.users_collection):
        old.objects.unlink(f)
    c.objects.link(f)
    f.parent, f.matrix_parent_inverse = k, base
    k[FRAME] = f
    return f


def _covers(m, inner, outer):
    """Le cadre posé recouvre-t-il tout celui qui le contient, bien à plat ?"""
    if any(abs(m[i][j]) > 1e-5 for i, j in ((0, 1), (1, 0), (2, 0), (2, 1))):
        return False
    return all(abs(m[i][i]) * inner[i] / 2 + 1e-4 >= outer[i] / 2 + abs(m[i][3]) for i in (0, 1))


def crop(scene):
    """Rogne chaque compo posée à son cadre. Quand il recouvre déjà toute l'image, il n'y a rien à rogner, donc rien à calculer"""
    from . import fx, fx_under
    done, where = False, precomp.homes(scene)
    for c in scene.collection.children_recursive:
        k = precomp.ctl(c)
        s = comp_of(k)
        if s is None:
            continue
        up = [precomp.ctl(q) for q in where[c] if precomp.ctl(q)]
        far = next((q for q in up if COMP in q), None)
        stop = up.index(far) if far else len(up)
        f, size = ensure_frame(scene, k), size_units(s)
        alive = any(_alive(q) & {"location", "scale", "rotation_euler", '["ak_anc"]'} or q.constraints or not (q.parent is None or precomp.is_ctl(q.parent)) for q in (k, *up[:stop]))
        root = far.get(FRAME) if far else None
        m = f.matrix_world if root is None else root.matrix_world.inverted_safe() @ f.matrix_world
        need = alive or not _covers(m, size, size_units(comp_of(far) if far else scene))
        want = [round(size[0], 4), round(size[1], 4)] if need else []
        if [round(v, 4) for v in k.get(CROP, ())] != want or CROP not in k:
            was = list(k.get(CROP, ()))
            k[CROP] = want or ""
            if want or was:
                done = True
                for o in c.all_objects:
                    paint.own(o)                        # un dessin posé par une version d'avant
                    if not precomp.inner(o) and o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}:
                        fx.rebuild(o)
                for q in c.children_recursive:          # ombres et contours des dossiers rangés dedans
                    low = precomp.ctl(q).get(precomp_opacite.BACK) if precomp.ctl(q) else None
                    if low is not None:
                        for x in [x for x in low.modifiers if x.name == "AK Dossier"]:
                            low.modifiers.remove(x)
                        fx_under.build(low, q, [w for w in fx.stack(precomp.ctl(q)) if w[1] in precomp_opacite.UNDER and w[2]])
    return done


def frames(o):
    """[(taille, repère)] des compos posées qui rognent ce calque. L'ombre d'une compo posée, elle, sort du cadre de cette compo"""
    try:
        names = json.loads(o.get("ak_fxs", "") or "[0, []]")[1]
    except (TypeError, ValueError, IndexError):
        return []
    L = [k for k in map(bpy.data.objects.get, names) if k and not (precomp_opacite.LOW in o and k == o.parent)]
    return [(list(k[CROP]), k[FRAME]) for k in L if k.get(CROP) and k.get(FRAME)]


def holes(net, o):
    """Pour la matière d'un calque : 1 dans le cadre des compos où il est posé, 0 dehors"""
    out = []
    for size, f in frames(o):
        if size and f:
            g = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord", object=f).outputs["Object"]}).outputs
            x, y = (net.math("LESS_THAN", net.math("ABSOLUTE", g[i]), size[i] / 2) for i in (0, 1))
            out.append(net.math("MULTIPLY", x, y))
    return out


def box(k):
    """Coins du cadre d'une compo posée, dans le repère de son contrôle"""
    s, f = comp_of(k), k.get(FRAME)
    if s is None or f is None:
        return None
    w, h = (v / 2 for v in size_units(s))
    return [f.matrix_parent_inverse @ Vector((x, y, z)) for x in (-w, w) for y in (-h, h) for z in (0, 0)]
