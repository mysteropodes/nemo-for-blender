"""Les masques dessinés d'un calque. Chacun est un cache comme les autres (mattes.py), dont la forme est tracée pour ce calque : elle le suit, se copie et s'efface avec lui.
Ici : poser un masque, le choisir, l'enlever, le changer de rang, et tenir leurs formes à jour."""
import bpy
from . import dossier, fx, fx_pile, plume_masque, tl_data, trace
from .caches import DRAWN, drawn, forms, owner
from .fx_noeuds import image_node
from .mattes_image import MODE, OPS, can

EDGE = "ak_bord"                                        # comment le bord de la forme est monté : 1 en fondu, 0 net. Écrit par fx_build


# ---------------------------------------------------------------- lire
def where(x):
    """La matrice de cette forme dans la compo. Cachée, un masque n'est pas recalculé par Blender : elle se déduit de son calque"""
    k = x.parent
    return k.matrix_world @ x.matrix_parent_inverse @ x.matrix_basis if k is not None and (DRAWN in x or "ak_roto" in x) else x.matrix_world.copy()


def chosen(o):
    """(numéro, masque) choisi sur ce calque, ou (-1, None)"""
    x = getattr(o, "ak_masque_choisi", None)
    return next(((i, q) for i, q in drawn(o) if q.obj == x), (-1, None)) if x is not None else (-1, None)


def effect(x):
    """Le numéro de l'effet Masque de cette forme, qui porte son contour progressif et son extension"""
    return next((i for i, kind, *_ in fx_pile.stack(x) if kind == "mask"), None)


def paths(x):
    """Les réglages d'un masque qui s'animent : [(sorte, chemin)]"""
    i = effect(x)
    return ([("doux", fx_pile.path(i, "doux"))] if i else []) + [("opacite", tl_data.OPACITY)] + ([("ext", fx_pile.path(i, "ext"))] if i else [])


def lines(x):
    """Ce que la timeline montre d'un masque : son tracé et ses réglages"""
    return [trace.PATH] + [p for _k, p in paths(x)]


def title(o):
    return dossier.folder(o).name if dossier.is_ctl(o) and dossier.folder(o) else o.name


def free_name(o):
    """« Masque 1 », « Masque 2 »… : le premier qui n'est pas pris"""
    had = {q.nom for _i, q in drawn(o)}
    return next(n for n in (f"Masque {k}" for k in range(1, len(had) + 2)) if n not in had)


# ---------------------------------------------------------------- poser, choisir, enlever
def shelve(o, x):
    """La forme se range avec son calque, dans les mêmes collections"""
    home, now = set(o.users_collection), set(x.users_collection)
    for c in now - home if home else ():
        c.objects.unlink(x)
    for c in home - now:
        c.objects.link(x)
    return bool(home) and home != now


def adopt(o, q):
    """La forme du masque q devient celle du calque o : elle garde sa place dans l'image, et suivra tous ses mouvements"""
    x = q.obj
    if x.parent != o:
        bpy.context.view_layer.update()
        at = o.matrix_world.inverted_safe() @ x.matrix_world @ x.matrix_basis.inverted_safe()
        x.parent, x.parent_type = o, "OBJECT"
        x.matrix_parent_inverse = at
    for k in ("ak_roto", "ak_neuve"):
        if k in x:
            del x[k]
    q["nom"] = q.nom or free_name(o)
    x[DRAWN], x["ak_lien"] = 1, 1
    named(o, q)
    x.data.fill_mode = "BOTH"
    if effect(x) is None:
        fx.add(bpy.context, x, "mask")                  # contour progressif et extension
    fx.rebuild(x)
    shelve(o, x)
    o.ak_masque_choisi = x


def named(o, q):
    """Le nom du masque, que sa forme porte aussi : on le retrouve dans les courbes et les exports"""
    if not q.nom.strip():
        q["nom"] = free_name(o)
    if q.obj:
        q.obj.name = f"{title(o)} – {q.nom}"


def choose(o, i):
    """i : son numéro parmi les caches du calque ; -1 pour aucun"""
    o.ak_masque_choisi = o.ak_mattes[i].obj if 0 <= i < len(o.ak_mattes) else None


def aim(x):
    """Le calque de cette forme, une fois ce masque choisi ; un calque ordinaire se rend tel quel"""
    o = owner(x)
    if o != x and o.ak_masque_choisi != x:
        o.ak_masque_choisi = x
    return o


def drop(o, i):
    """Enlève le masque et son tracé ; le voisin est choisi à sa place"""
    x, L = o.ak_mattes[i].obj, [q.obj for n, q in drawn(o) if n != i]
    rank = [n for n, _q in drawn(o)].index(i)
    o.ak_masque_choisi = L[min(rank, len(L) - 1)] if L else None
    o.ak_mattes.remove(i)
    if x is not None:
        bpy.data.objects.remove(x, do_unlink=True)


def _dit(q):
    """Les réglages d'un cache, à écrire tels quels sur un autre : rien ne se recalcule entre deux"""
    return {"mode": [m[0] for m in MODE].index(q.mode), "op": OPS[q.op], "invert": q.invert, "vu": q.vu, "dessin": q.dessin, "exact": q.exact, "halos": q.halos, "nom": q.nom}


def cede(x, o, k):
    """Les caches de o passent à k, qui a pris sa place dans l'image : ses masques dessinés changent de calque sans bouger. x : la copie de o"""
    for q in x.ak_mattes:
        n = k.ak_mattes.add()
        for p, v in _dit(q).items():
            n[p] = v
        n.obj, n.coll = q.obj, q.coll
    for f in forms(x):
        at = f.matrix_parent_inverse.copy()
        f.parent, f.matrix_parent_inverse = k, at
        shelve(k, f)
    k.ak_masque_choisi, o.ak_masque_choisi = x.ak_masque_choisi, None


def copy(o, i):
    """Un double du masque, juste après lui, et choisi"""
    q, nom = o.ak_mattes[i], free_name(o)
    x, had = tl_data.twin(q.obj), _dit(q)
    n = o.ak_mattes.add()
    for k, v in {**had, "nom": nom}.items():
        n[k] = v
    n.obj = x
    named(o, n)
    shelve(o, x)
    fx.rebuild(x)
    o.ak_mattes.move(len(o.ak_mattes) - 1, i + 1)
    choose(o, i + 1)


def move(o, i, way):
    """Monte (-1) ou descend (+1) le masque parmi les masques du calque → son nouveau numéro"""
    L = [n for n, _q in drawn(o)]
    k = L.index(i) + way
    if not 0 <= k < len(L):
        return i
    o.ak_mattes.move(i, L[k])
    return L[k]


# ---------------------------------------------------------------- tenir à jour
def sync(scene):
    """Un calque copié reçoit ses propres formes, un masque suit son calque dans son dossier ou sa compo, et disparaît avec lui → quelque chose a-t-il changé ?"""
    done = False
    for o in list(scene.objects):
        if o is None or not len(o.ak_mattes):
            continue
        for _i, q in drawn(o):
            x = q.obj
            if x.parent != o:
                if x.parent is not None and x in forms(x.parent):          # la forme est encore celle du calque d'origine
                    was, q.obj = x, tl_data.twin(x)
                    x = q.obj
                    x.parent = o
                    if o.ak_masque_choisi == was:
                        o.ak_masque_choisi = x
                    shelve(o, x)
                adopt_kept(o, q)
                done = True
            done |= shelve(o, x)
            if x.hide_select != o.hide_select:
                x.hide_select = o.hide_select               # verrouillé avec lui
    for x in [x for x in scene.objects if x is not None and DRAWN in x]:
        if owner(x) == x and not any(q.obj == x for o in bpy.data.objects for q in o.ak_mattes):
            bpy.data.objects.remove(x, do_unlink=True)                     # son calque est parti
            done = True
        elif bool(x.get(EDGE, 0)) != plume_masque.used(x):                 # son bord passe de net à fondu, ou l'inverse
            fx.rebuild(x)
            done = True
    return done


def adopt_kept(o, q):
    """Comme adopt, sans changer le masque choisi"""
    now = o.ak_masque_choisi
    adopt(o, q)
    o.ak_masque_choisi = now


def able(o):
    """Peut-on dessiner un masque sur ce calque ?"""
    return o is not None and DRAWN not in o and can(o)


def framed(o):
    """Une forme qui montre une image : le masque d'un projet fait avant les masques à plusieurs. Son tracé se retouche directement"""
    m = o.active_material if o.type == "CURVE" else None
    return bool(m and m.node_tree and image_node(o) is None and any(n.name.startswith("AK_cache") for n in m.node_tree.nodes))


def register():
    bpy.types.Object.ak_masque_choisi = bpy.props.PointerProperty(type=bpy.types.Object, name="Masque choisi")


def unregister():
    del bpy.types.Object.ak_masque_choisi
