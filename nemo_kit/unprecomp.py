"""Défaire la précomposition : les calques d'une compo posée reviennent dans la compo qui la contient, à sa place dans la pile et au même moment. La compo d'origine reste dans le projet.
Rien ne change à l'image, sauf ce que coupait le cadre de la compo posée : il n'y en a plus. Une place fixe passe dans les calques ; un mouvement passe à un nul, leur parent. Ce que des calques séparés ne peuvent pas porter (effets, opacité, cache, vitesse…) garde un dossier autour d'eux."""
import bpy
from . import ancre, attache, comp_layer as cl, dossier, dossiers_lus, expose, expr_notes, folder_time, folders, fusion_ordre, fx_pile, index, parents_lus, precomp, precomp_attributs as attributs, temps_lecture, tl_keys
from .comp_lu import CROP, OF, host
from .empile import sync_stack
from .film_marques import FILM
from .reperes import T
from .tl_durees import quiet

ANCHOR = {ancre.KEY, ancre.HOME, "ak_anc_zero"}
OWN = ANCHOR | {"ak_3d", "ak_traj", "ak_rove"}          # avec PLACE et les contraintes : tout ce qui fait la place de la compo posée


# ---------------------------------------------------------------- ce qui garde un dossier
def lag(k, scene):
    """Images à ajouter au temps du contenu pour l'écrire à celui de la compo ; None si sa vitesse n'est pas la vitesse normale"""
    if not temps_lecture.on_(k):
        return 0
    a, b = T().span_of(k, scene)
    D = [f - temps_lecture.image(k, f, scene) for f in range(a, max(a, b) + 1)]
    return round(D[0]) if max(D) - min(D) < .01 and abs(D[0] - round(D[0])) < .01 else None


def _pilots(o):
    return o.animation_data.drivers if o.animation_data else ()


def _reads(o, k, c):
    """Ce calque se sert-il de la compo posée autrement que comme parent ?"""
    if any(q.obj == k or q.coll == c for q in (*o.ak_mattes, o.ak_tl_in, o.ak_tl_out)):
        return True
    if any(getattr(q, "target", None) == k for q in o.constraints) or any(t.id == k for d in _pilots(o) for v in d.driver.variables for t in v.targets):
        return True
    if any(isinstance(o[n], bpy.types.ID) and o[n] in (k, c) for n in o.keys()) or o.parent == k and parents_lus.MARK in o:
        return True
    return any(f'"{c.name}"' in r["t"] or f"'{c.name}'" in r["t"] for r in expr_notes.recs(o).values())


def holds(scene, k, c):
    """Ce que porte la compo posée et que des calques séparés ne peuvent pas porter à sa place"""
    d, inside = lag(k, scene), set(c.all_objects)
    others = [o for o in scene.objects if o is not None and o not in inside and o != k and dossier.LOW not in o]
    return [text for text, yes in (
        ("ses effets", any(on for _i, _kind, on in fx_pile.stack(k))),
        ("son opacité", fusion_ordre.fades(k)),
        ("son mode de fusion", c.ak_mode != "NORMAL"),
        ("ses caches", len(k.ak_mattes) > 0),
        ("son rang animé", index.KEY in k),
        ("ses expressions", bool(expr_notes.recs(k))),
        ("ses parents multiples", parents_lus.on(k)),
        ("ses calques d'effets, qui ne touchent que son contenu", any(o.get("ak_adjust") and any(on for _i, _kind, on in fx_pile.stack(o)) for o in c.objects)),
        ("sa vitesse", d is None),
        ("les expressions de ses calques, qui lisent son temps", bool(d) and any(expr_notes.recs(o) for o in inside)),
        ("ses réglages animés", bool(d) and any(expose.tracks(k, f'["{n}"]') for n in k.keys() if n.startswith("ak_rg"))),
        ("un autre calque, qui se sert d'elle", any(_reads(o, k, c) for o in others))) if yes]


def refused(scene, k):
    """Pourquoi elle ne se défait pas d'ici, ou une phrase vide"""
    c = dossier.folder(k, scene)
    up = next((p for p in scene.collection.children_recursive if c.name in p.children), None)
    if OF in k or host(scene, up) != scene:
        return "Elle fait partie d'une autre compo posée : ouvrir d'abord cette compo"
    return "La déverrouiller d'abord" if c.ak_lock or k.hide_select else ""


# ---------------------------------------------------------------- sa place
def _goes(p):
    n = p[2:].partition('"')[0] if p.startswith('["') else ""
    return n in OWN if n else p in attributs.PLACE or p.startswith("constraints[")


def _moves(o):
    """Sa place change-t-elle dans le temps, ou est-elle commandée d'ailleurs ?"""
    return any(_goes(q.data_path) for q in T().curves_of(o)) or any(_goes(d.data_path) and not d.data_path.startswith(f'constraints["{ancre.NAME}') and (d.data_path, d.array_index) != ("delta_location", 2) for d in _pilots(o)) \
        or any(not q.name.startswith(ancre.NAME) for q in o.constraints)


def _takes(o, base):
    """Ce calque peut-il prendre à son compte cette place fixe, clés comprises ?"""
    if attache._identity(base):
        return True
    s, flat = base.to_scale(), max(abs(base[0][2]), abs(base[1][2]), abs(base[2][0]), abs(base[2][1])) < 1e-6
    if not flat or min(s) <= 0 or abs(s[0] - s[1]) > 1e-5 * s[0] or base.to_3x3().determinant() <= 0:
        return False
    if parents_lus.on(o) or o.ak_orient or any(not q.name.startswith(ancre.NAME) for q in o.constraints) or any(_goes(d.data_path) and not d.data_path.startswith(f'constraints["{ancre.NAME}') and (d.data_path, d.array_index) != ("delta_location", 2) for d in _pilots(o)) or expr_notes.recs(o):
        return False
    turned = abs(base[0][1]) + abs(base[1][0]) > 1e-6
    return not (turned and any(q.data_path == "location" for q in T().curves_of(o)))


def needs_null(k, kids, outside):
    if "ak_3d" in k or k.ak_orient or outside or _moves(k):
        return True
    if dossier.is_ctl(k.parent):                        # rangés dans un dossier : ils s'y attachent, sans rien recalculer
        return False
    return k.parent is not None or not all(_takes(o, k.matrix_world @ o.matrix_parent_inverse) for o in kids)


def _null(scene, k, c, home, objs):
    """Un nul prend la place de la compo posée, avec ses clés, ses contraintes et son parent ; ses calques le suivent"""
    n = bpy.data.objects.new(c.name + " – nul", None)
    n.empty_display_type, n.empty_display_size = "CUBE", .5
    home.objects.link(n)
    for p in attributs.PLACE + attributs.LOCKS:
        setattr(n, p, getattr(k, p))
    n.parent, n.parent_type, n.parent_bone, n.matrix_parent_inverse = k.parent, k.parent_type, k.parent_bone, k.matrix_parent_inverse
    if "ak_lien" in k:
        n["ak_lien"] = k["ak_lien"]
    attributs._props(n, k, _goes)
    for q in k.constraints:
        n.constraints.copy(q)
    ad = k.animation_data
    if ad and ad.action:
        attributs._curves(n, ad.action.copy(), ad.action_slot.identifier if ad.action_slot else "", _goes)
    attributs._drivers(n, k, k, _goes)
    for p in ("ak_scale_free", "ak_separe"):
        setattr(n, p, getattr(k, p))
    n.ak_orient = k.ak_orient
    for o in objs:
        m = o.matrix_parent_inverse.copy()
        o.parent, o.matrix_parent_inverse = n, m
        if "ak_lien" in o:
            del o["ak_lien"]
    return n


# ---------------------------------------------------------------- son temps
def _shift(scene, tops, d):
    """Tout le contenu passe au temps de la compo : clés, vidéos, sons, marqueurs et durées"""
    L = [o for o in precomp.spread(tops, scene) if dossier.EDGE not in o]
    T().move_keys(L, d)
    done = set()
    with quiet():
        for o in L:
            sk = getattr(o.data, "shape_keys", None)
            if sk is not None and sk not in done:
                done.add(sk)
                for fc in T().curves_of(sk):
                    for q in fc.keyframe_points:
                        tl_keys.shift(q, d)
                    fc.update()
            if o.ak_duree:
                T().set_span(o, o.ak_entree + d, o.ak_sortie + d)


def _spans(scene, own, window, d):
    """Chaque calque se voit de son entrée à sa sortie, dans la durée de la compo posée. Celui qu'elle ne montrait jamais reste masqué"""
    with quiet():
        for o, (a, b) in own.items():
            x, y = max(a + d, window[0]), min(b + d, window[1])
            if x > y:
                eye(o, False)
                x, y = a + d, b + d
            if o.ak_duree or x > scene.frame_start or y < scene.frame_end:
                T().give_span(o, scene)
                T().set_span(o, x, y)


def eye(o, on):
    c = dossier.folder(o)
    if c is not None:
        c.ak_hide = not on
    else:
        o.ak_visible = on


# ---------------------------------------------------------------- tout ensemble
def undo(context, k):
    """→ (ce qui en sort : calques et contrôles de dossiers, le nul s'il en faut un, ce qui garde un dossier autour d'eux)"""
    scene, c = context.scene, dossier.folder(k, context.scene)
    held, d = holds(scene, k, c), lag(k, scene)
    if held:
        cl.free(scene, k)
        return [k], None, held
    line = dossiers_lus.branch(dossiers_lus.tree(scene), c)
    tops = [n[1] if n[0] == "OBJ" else precomp.make(scene, n[1]) for n in line]
    own, window = {o: T().span_of(o, scene) for o in tops}, T().span_of(k, scene)
    cl.free(scene, k)
    if temps_lecture.on_(k):
        folder_time.off(k, scene)
    if d:
        _shift(scene, tops, d)
    _spans(scene, own, window, d)
    for o in tops:
        x = dossier.folder(o, scene) or o
        if c.ak_hide:
            eye(o, False)
        for p in ("ak_guide", "ak_shy", "ak_solo"):
            if getattr(c, p):
                setattr(x, p, True)
    folders.settle(scene)
    context.view_layer.update()
    nodes = dossiers_lus.tree(scene)
    up, items, null = dossiers_lus.parents(nodes).get(c), [dossier.folder(o, scene) or o for o in tops], None
    kids = [o for o in scene.objects if o is not None and o.parent == k and dossier.LOW not in o]
    outside = [o for o in kids if o not in set(c.all_objects)]
    if needs_null(k, [o for o in kids if o not in outside], outside):
        null = _null(scene, k, c, c, kids)
        context.view_layer.update()
        items.append(null)
    precomp.drop_ctl(scene, c)
    folders.put(scene, items, up, c)
    name = c.name
    bpy.data.collections.remove(c)
    if null is not None:
        null.name = name
    folders.locks(scene)
    folders.settle(scene)
    return tops, null, []


def run(context, L, say=lambda *_a: None):
    """Défait ces compos posées, et choisit ce qui en sort → vrai si l'une d'elles a été défaite"""
    scene, out = context.scene, []
    cl.settle(scene)
    for k in L:
        name, bad = dossier.folder(k, scene).name, refused(scene, k)
        if bad:
            say({"WARNING"}, f"« {name} » ne se défait pas ici. {bad}")
            continue
        cut, filmed = bool(list(k.get(CROP) or ())), FILM in k
        tops, null, held = undo(context, k)
        out += tops + [null] * (null is not None)
        if held:
            say({"WARNING"}, f"« {name} » reste un dossier, qui garde {', '.join(held)}. « Dégrouper le dossier » en sort les calques, sans cela")
            continue
        if filmed:
            say({"WARNING"}, f"« {name} » se montrait par sa caméra : ses calques passent sous celle d'ici")
        if null is not None:
            say({"INFO"}, f"Le nul « {null.name} » garde la place et le mouvement de la compo : ses calques le suivent")
        if cut and not filmed:
            say({"INFO"}, f"Le cadre de « {name} » ne coupe plus ses calques")
    if not out:
        return False
    sync_stack(scene)
    cl.settle(scene)
    T().refresh_visibility(scene)
    T().pick(context, [o for o in out if not o.hide_select])
    T().redraw()
    cl.paid()
    return True
