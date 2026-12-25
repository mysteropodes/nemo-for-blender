"""Précomposer : ce qu'on emporte et ce qu'on laisse. Un seul calque peut laisser ici sa place, ses effets, ses caches et sa vitesse : la nouvelle compo ne contient alors que l'image brute, à sa taille.
La fenêtre demande aussi si la compo se règle sur la durée des calques, et s'il faut l'ouvrir. Ce qui passe d'un objet à l'autre est dans precomp_attributs.py, la compo posée elle-même dans comp_layer.py."""
import math
import bpy
from mathutils import Matrix, Vector
from . import cadres, comp, comp_layer as cl, dossier, dossiers_lus, folder_time, folders, fx_pile, pivot_place, precomp, precomp_attributs, temps_lecture, temps_video, video_branche
from .comp_lu import COMP, IPS, OF, comp_of
from .fx_noeuds import BOX
from .reperes import T
from .temps_lecture import FLAG, KEY, PATH, ZERO

MOVE, LEAVE = "MOVE", "LEAVE"
CHOICES = [(MOVE, "Déplacer les attributs dans la compo", "Les calques partent tels quels, avec leurs clés et leurs effets, dans une compo de la taille de celle-ci"),
           (LEAVE, "Laisser les attributs ici", "La nouvelle compo prend la taille du calque et n'en garde que le contenu. Position, opacité, effets, caches, parent et vitesse restent sur la compo posée")]


# ---------------------------------------------------------------- peut-on laisser les attributs ici ?
def why(L):
    """Pourquoi ces calques ne peuvent pas laisser leurs attributs dehors ; une phrase vide s'ils le peuvent"""
    if len(L) != 1:
        return "Un seul calque à la fois peut laisser ses attributs ici"
    o = L[0]
    if isinstance(o, bpy.types.Collection):
        return "Une compo posée a déjà ses attributs ici" if comp_of(dossier.ctl(o)) else "Un dossier a déjà ses attributs à lui : « Convertir en compo » les laisse ici"
    if OF in o:
        return "Ce calque vient d'une compo posée : l'ouvrir d'abord"
    if o.get("ak_adjust"):
        return "Un calque d'effets n'a pas d'image à lui"
    if o.type not in {"MESH", "CURVE", "FONT", "GREASEPENCIL"} or not o.get("ak_calque"):
        return "Ce calque n'a pas d'image à mettre dans une compo"
    if o.get("ak_volume"):
        return "Un objet en volume n'a pas de cadre à plat"
    if any(s.material and s.material.node_tree and "AK_cache_coord" in s.material.node_tree.nodes for s in o.material_slots):
        return "Ce masque d'un ancien projet tient l'image et la forme ensemble"
    if o.find_armature() or any(m.type in {"ARMATURE", "HOOK", "LATTICE"} for m in o.modifiers) or any(q.parent == o and ("ak_pin" in q or q.type == "ARMATURE") for q in bpy.data.objects):
        return "Ce calque est tenu par des os ou des épingles, qui doivent partir avec lui"
    return ""


# ---------------------------------------------------------------- la taille du contenu
def _still(o):
    """Le dessin est-il le même à toutes les images ?"""
    return o.type != "GREASEPENCIL" and not any(on for _i, _k, on in fx_pile.stack(o)) and not precomp_attributs.alive(o)


def _times(o, scene):
    """Les images où mesurer un dessin qui change : ses clés, et quelques-unes entre elles"""
    a, b = scene.frame_start, scene.frame_end
    F = {round(q.co.x) for x in (o, o.data, getattr(o.data, "shape_keys", None)) if x for c in T().curves_of(x) for q in c.keyframe_points} if o.type != "GREASEPENCIL" else {f.frame_number for l in o.data.layers for f in l.frames}
    F = sorted(f for f in F if a <= f <= b)
    return sorted({*F[::max(1, len(F) // 24)], *(round(a + (b - a) * i / 12) for i in range(13))})


def _seen(o):
    """Les coins de tout ce que montre ce calque, copies comprises"""
    P, back = [tuple(p) for p in cadres.box(o)], o.matrix_world.inverted_safe()
    for q in bpy.context.evaluated_depsgraph_get().object_instances:
        if q.is_instance and q.parent and q.parent.original == o:
            P += [tuple(back @ q.matrix_world @ Vector(p)) for p in q.object.bound_box]
    return P


def _rect(P):
    return min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)


def _measure(o, scene, k, c):
    """(cadre du dessin, cadre de tout ce qui se voit), chacun en x0, y0, x1, y1 ; et s'ils changent d'une image à l'autre. Les effets restés dehors n'y comptent pas"""
    was = k.ak_duree, c.ak_hide, scene.frame_current
    draw, seen = [], []

    def one():
        bpy.context.view_layer.update()
        x, y = pivot_place._bare(o)
        draw.extend(((min(x), min(y)), (max(x), max(y))))
        seen.extend(_seen(o))
    from .tl_durees import quiet
    with quiet():
        k.ak_duree, c.ak_hide = False, False
    pile, k["ak_fx"] = k["ak_fx"], "[]"
    precomp.settle(scene)
    T().refresh_visibility(scene)
    moving = not _still(o)
    for f in _times(o, scene) if moving else (was[2],):
        if moving:
            scene.frame_set(f)
        one()
    if scene.frame_current != was[2]:
        scene.frame_set(was[2])
    with quiet():
        k.ak_duree, c.ak_hide = was[:2]
    k["ak_fx"] = pile
    return _rect(draw), _rect(draw + seen), moving


def seat(o, k, c, scene, shape):
    """Centre le contenu dans son cadre → (taille de la compo en pixels, décalage du cadre). shape : le cadre où les effets se plaçaient jusque-là ; ceux qui restent dehors le lisent sur la compo posée"""
    (x0, y0, x1, y1), (u0, v0, u1, v1), moving = _measure(o, scene, k, c)
    ctr = Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    more = 1.1 if moving else 1.0                       # un dessin qui bouge peut dépasser un peu entre deux mesures
    w, h = (2 * max(p - m, m - n) * more for n, p, m in ((u0, u1, ctr.x), (v0, v1, ctr.y)))
    k[BOX] = [v for a, b, p, q in (shape, (x0, y0, x1, y1)) for v in ((a + p) / 2, (b + q) / 2, max(p - a, 1e-4), max(q - b, 1e-4))]
    base = Matrix.Translation(ctr)
    o.location, o.matrix_parent_inverse = -ctr, base
    return [min(65536, max(4, math.ceil(v * comp.PX - .01) + 2 * moving)) for v in (w, h)], base


# ---------------------------------------------------------------- le temps
def spans(L, scene):
    """De la première à la dernière image de ces calques"""
    R = [r for r in (dossiers_lus.span(x, scene) if isinstance(x, bpy.types.Collection) else T().span_of(x, scene) for x in L) if r]
    return min(a for a, _b in R), max(b for _a, b in R)


def trim(s, k, scene, a, b):
    """La compo commence au premier calque et dure ce qu'ils durent. Rien n'est décalé : la même image se lit au même moment"""
    s.frame_start, s.frame_end = a, max(a, b)
    s.frame_current = min(max(s.frame_current, a), s.frame_end)
    k[COMP], k[IPS] = s, temps_lecture.rate(s)
    folder_time.natural(k, scene, a, a, max(b, a), (a, b))


def _line(k, scene, a, b, at):
    """Deux clés et une ligne droite : le temps d'une vidéo, ralentie ou non"""
    k[KEY] = 0.0
    for f in (a, b + 1):
        k[KEY] = at(f)
        k.keyframe_insert(PATH, frame=f)
    for fc in T().curves_for(k, PATH):
        fc.extrapolation = "LINEAR"
        for q in fc.keyframe_points:
            q.interpolation = "LINEAR"
        fc.update()


def reel(s, k, o, scene, fit):
    """La compo contient toute la vidéo, à sa vitesse normale. Ralenti, départ et remappage restent sur la compo posée"""
    from .tl_durees import quiet
    ips, z, was = temps_lecture.rate(s), s.frame_start, dict(o=o["ak_start"], e=max(1, o.get("ak_stretch", 100)))
    a, b = T().span_of(k, scene)
    keyed = KEY in k
    if not keyed:
        _line(k, scene, a, b, lambda f: (f - was["o"]) / ips * 100 / was["e"])
    read = lambda f: next((c.evaluate(f) for c in [d for d in k.animation_data.drivers if d.data_path == PATH] + T().curves_for(k, PATH)), k[KEY]) if k.animation_data else k[KEY]
    V = [read(f) * ips for f in range(a, b + 1)] or [0.0]
    n, first = math.ceil(temps_video.whole(o) * ips - .01), 0
    lo, hi = math.floor(min(V) + .01), math.floor(max(V) + .01)
    if fit:
        last = min(max(hi, 0), n - 1)
        if not any(d.data_path == PATH for d in k.animation_data.drivers or ()):
            first = max(0, min(lo, n - 1))
            for fc in T().curves_for(k, PATH):
                for q in fc.keyframe_points:
                    q.co.y, q.handle_left.y, q.handle_right.y = q.co.y - first / ips, q.handle_left.y - first / ips, q.handle_right.y - first / ips
                fc.update()
            k[KEY] -= first / ips
        n = last - first + 1
    s.frame_end = z + max(1, n) - 1
    s.frame_current = min(max(s.frame_current, z), s.frame_end)
    o["ak_start"], o["ak_stretch"] = float(z - first), 100.0
    if lo - first < 0 or hi - first > n - 1:            # la première ou la dernière image se tient au-delà de la vidéo
        with quiet():
            o.ak_entree, o.ak_sortie, o.ak_duree = z + min(0, lo - first) - 1, z + max(n - 1, hi - first) + 1, True
    k["ak_etire"] = float(was["e"])
    k[COMP], k[IPS], k[ZERO], scene[FLAG] = s, ips, float(z), 1
    k.id_properties_ui(KEY).update(soft_min=0.0, soft_max=max(1, n) / ips, description="Temps lu dans la compo, en secondes")
    folder_time.wire(k, scene)
    video_branche.bind(o, scene)


# ---------------------------------------------------------------- précomposer
def _filmed(o):
    """Une vidéo que rien de resté dedans ne lie au temps de cette compo : son temps peut sortir aussi"""
    if "ak_riv" in o or "ak_pas" in o or temps_video.source(o) != o:
        return False
    stay = precomp_attributs.leaving(o)[1]
    go = precomp_attributs.goes(precomp_attributs.leaving(o)[0], True)
    held = any(not go(c.data_path) for c in T().curves_of(o)) or any(not go(d.data_path) and not d.data_path.startswith(("modifiers", "hide_")) for d in (o.animation_data.drivers if o.animation_data else ()))
    return not stay and not held


def leave(context, o, name, fit):
    """Le contenu de o devient une compo ; tout le reste demeure ici, sur la compo posée → (dossier, ce qu'il faut dire)"""
    scene, film = context.scene, _filmed(o)
    if film:
        temps_video.adopt(o, scene)
    was, folder_time.held[0] = folder_time.held[0], True         # rien ne se met à l'heure entre deux étapes
    x = o.copy()
    try:
        span, shape = T().span_of(o, scene), _rect([v.co for v in o.data.vertices] if o.type == "MESH" else cadres.box(o))
        c = folders.new(context, [o], name)
        k = dossier.ctl(c)
        c.name = k.name = name
        stay, look, play = precomp_attributs.take_out(scene, o, c, x, film)
        bpy.data.objects.remove(x)
        size, base = seat(o, k, c, scene, shape)

        def prepare(s, k):
            s.render.resolution_x, s.render.resolution_y = size
            comp.place_camera(s, "2D")
            if film:
                reel(s, k, o, scene, fit)
            elif fit:
                trim(s, k, scene, *span)
            return base
        s, _cut = cl.convert(context, c, name, prepare)
        lost = play(s, o.get(OF, o).name)
    finally:
        folder_time.held[0] = was
    say = []
    if stay:
        say.append(f"Restés dans la compo, car l'image changerait : {', '.join(stay)}")
    if lost:
        say.append(f"Expressions à revoir : {', '.join(lost)}")
    if look:
        say.append(f"Dans la compo, ces expressions ne lisent plus les attributs restés ici : {', '.join(look)}")
    return c, say


def run(op, context, L):
    """Précompose selon les choix de la fenêtre → le dossier de la compo posée, None si ce n'est pas possible"""
    scene = context.scene
    if op.attributes == LEAVE:
        bad = why(L)
        if bad:
            op.report({"WARNING"}, bad)
            return None
        c, say = leave(context, L[0], op.name, op.fit)
        if say:
            op.report({"WARNING"}, ". ".join(say))
        return c
    r = spans(L, scene) if op.fit else None
    c = folders.new(context, L, op.name)
    convert(op, context, c, (lambda s, k: trim(s, k, scene, *r)) if r else None)
    return c


def convert(op, context, c, prepare=None):
    s, out = cl.convert(context, c, op.name, prepare)
    if out:
        op.report({"WARNING"}, f"« {s.name} » créée. Liens coupés, car ils menaient à des calques restés dehors : {out}")


# ---------------------------------------------------------------- la fenêtre
def draw(op, l):
    l.activate_init = True
    l.prop(op, "name", text="Nom")
    l.separator()
    col = l.column(align=True)
    for v in (LEAVE, MOVE):
        row = col.row(align=True)
        row.enabled = v == MOVE or not op.bad
        row.prop_enum(op, "attributes", v)
    if op.bad:
        q = l.row()
        q.active = False
        q.label(text=op.bad, icon="INFO")
    l.separator()
    l.prop(op, "fit")
    l.prop(op, "enter")


FIND = [("Précomposer en laissant les attributs ici…", "Pre-compose, leave all attributes, vraie compo, contenu brut", "nemo_kit.comp", {"do": "NEW", "attributes": LEAVE}, 0)]


def register():
    pass


def unregister():
    pass
