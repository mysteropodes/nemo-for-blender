"""Compo posée dans une autre : son cadre, qui la coupe à la taille de sa compo d'origine, ses durées et sa cadence"""
import bpy
from mathutils import Matrix
from . import dossier, dossier_effets, folder_time, paint, temps_lecture
from .comp import size_units
from .comp_empreinte import _alive
from .comp_lien import EDGE, links, scan
from .comp_lu import COMP, CROP, FRAME, IPS, SPAN, TITLE, comp_of
from .folder_time import start
from .fx_noeuds import BOX
from .reperes import T
from .film_marques import filmed_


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
    was, c = k.get(TITLE), dossier.folder(k, scene)
    if was != s.name:                                   # la compo a changé de nom : le calque qui portait l'ancien suit
        if was and c.name.startswith(was) and c.name[len(was):].strip(" .0123456789") == "":
            c.name = k.name = s.name + c.name[len(was):]
        k[TITLE] = s.name
    return done


# ---------------------------------------------------------------- le cadre
WIDE = {"blur", "turb", "wave", "twirl", "bulge", "rough", "pin", "warp", "bend", "transfo", "bezier"}      # restés sur la compo d'un seul calque, ces effets la poussent plus loin que son cadre


def ensure_frame(scene, k, c=None):
    """Un repère invisible, au centre du cadre de la compo posée : il suit son point d'ancrage et sert à rogner"""
    f, c = k.get(FRAME), c or dossier.folder(k, scene)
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
    from . import fx, fx_pile, fx_under
    done, where = False, dossier.homes(scene)
    for c in scene.collection.children_recursive:
        k = dossier.ctl(c)
        s = comp_of(k)
        if s is None:
            continue
        up = [dossier.ctl(q) for q in where[c] if dossier.ctl(q)]
        far = next((q for q in up if COMP in q), None)
        stop = up.index(far) if far else len(up)
        f, size = ensure_frame(scene, k), size_units(s)
        alive = any(_alive(q) & {"location", "scale", "rotation_euler", '["ak_anc"]'} or q.constraints or not (q.parent is None or dossier.is_ctl(q.parent)) for q in (k, *up[:stop]))
        root = far.get(FRAME) if far else None
        if filmed_(far):                                # cachés d'ici, ses calques n'ont pas de place calculée par Blender
            m, q = Matrix(), f
            while q is not None:
                m, q = (q.matrix_parent_inverse @ q.matrix_basis if q.parent else q.matrix_basis) @ m, q.parent
        else:
            m = f.matrix_world if root is None else root.matrix_world.inverted_safe() @ f.matrix_world
        need = not filmed_(k) and not (BOX in k and any(on and kind in WIDE for _i, kind, on in fx_pile.stack(k))) and (alive or not _covers(m, size, size_units(comp_of(far) if far else scene)))
        want = [round(v + .002 * (BOX in k), 4) for v in size] if need else []         # un contenu juste à la taille du cadre ne perd pas son bord
        if [round(v, 4) for v in k.get(CROP, ())] != want or CROP not in k:
            was = list(k.get(CROP, ()))
            k[CROP] = want or ""
            if want or was:
                done = True
                for o in list(c.all_objects):           # refaire un effet peut changer la liste en cours de route
                    paint.own(o)                        # un dessin posé par une version d'avant
                    if not dossier.inner(o) and o.type in {"MESH", "CURVE", "FONT", "GREASEPENCIL"}:
                        fx.rebuild(o)
                for q in c.children_recursive:          # ombres et contours des dossiers rangés dedans
                    low = dossier.ctl(q).get(dossier.BACK) if dossier.ctl(q) else None
                    if low is not None:
                        for x in [x for x in low.modifiers if x.name == "AK Dossier"]:
                            low.modifiers.remove(x)
                        fx_under.build(low, q, [w for w in fx_pile.stack(dossier.ctl(q)) if w[1] in dossier_effets.UNDER and w[2]])
    return done
