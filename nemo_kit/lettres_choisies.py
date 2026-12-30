"""Pendant qu'on écrit : quelles lettres sont choisies, et leur donner un style. Blender ne dit pas lesquelles : on leur pose une matière d'essai, et on regarde."""
import bpy
from . import lettres
from .aplats import flat_material
from .reperes import in_comp

NAME = "Nemo Kit – lettre "                             # les matières montrées pendant l'écriture seulement


def editing(context):
    """Le texte en cours d'écriture, ou None"""
    o = getattr(context, "object", None)                # une minuterie, juste après avoir détaché un volet : pas encore d'écran
    return o if o is not None and o.type == "FONT" and o.mode == "EDIT" and o.get("ak_calque") and in_comp(context.scene) else None


def _assign(o, k):
    o.active_material_index = k
    bpy.ops.object.material_slot_assign()
    o.update_from_editmode()


def _now(o):
    return [f.material_index for f in o.data.body_format]


def chosen(o):
    """(rangs des lettres choisies, style de chaque lettre) : leur style devient « essai », à remplacer aussitôt"""
    o.update_from_editmode()
    was = _now(o)
    if not o.data.has_selection:
        return [], was
    o.data.materials.append(None)
    n = len(o.data.materials) - 1
    _assign(o, n)
    return [i for i, k in enumerate(_now(o)) if k == n], was


def _rechoisit(L):
    """Ces lettres de nouveau choisies : écrire hors de l'écriture l'a fait oublier"""
    bpy.ops.font.move(type="TEXT_BEGIN")
    for _i in range(min(L)):
        bpy.ops.font.move(type="NEXT_CHARACTER")
    for _i in L:
        bpy.ops.font.move_select(type="NEXT_CHARACTER")


def change(context, o, entier=(), **new):
    """Donne ce style aux lettres choisies ; sans rien de choisi, aux prochaines qu'on tapera. Rend « ALL » si tout le texte est choisi et que c'est au calque de changer"""
    which, was = chosen(o)
    L = lettres.styles(o)
    if which and len(which) == len(was) and (set(new) == {"color"} and new["color"] or set(new) <= set(entier)):
        L, M = L if entier else [(None, *q[1:]) for q in L], was
        done = "ALL"
    else:
        done, M = "", list(was)
    if done or len({was[i] for i in which}) > 1:        # plusieurs styles à la fois : Blender n'en pose qu'un, on écrit donc hors de l'écriture
        bpy.ops.object.mode_set(mode="OBJECT")
        o.data.materials.pop(index=len(o.data.materials) - 1)
        lettres.put(o, M)
        if done:
            lettres.replace(o, L, M)
        else:
            lettres.dress(o, which, **new)
        _renew(o)
        bpy.ops.object.mode_set(mode="EDIT")
        _rechoisit(which)
        show(o)
        sweep()
        return done
    j = was[which[0]] if which else o.active_material_index if o.active_material_index <= len(L) else 0
    q = lettres.changed(L[j - 1] if j else lettres.NU, **new) if new else lettres.NU
    if j and which and sum(k == j for k in was) == len(which) and lettres.found(list(L), q) > len(L):
        L[j - 1], k = q, j                              # ce style ne sert qu'à elles : il change sur place
    else:
        k = lettres.found(L, q)
    if len(L) > lettres.MOST:
        k, L = j, lettres.styles(o)
    if which:
        for i in which:
            M[i] = k
        lettres.slots(o, max(len(L), len(o.data.materials) - 1))
        _assign(o, k)
    lettres._write(o, L, M)                             # la place d'essai s'en va avec
    o.active_material_index = k
    show(o)
    sweep()
    return ""


def _renew(o):
    from . import fx
    fx.rebuild(o)


def reading(o):
    """(couleur, taille en %, police, (hauteur, écart, petites majuscules)) de la lettre sous le curseur"""
    L, k = lettres.styles(o), o.active_material_index
    return L[k - 1] if 0 < k <= len(L) else lettres.NU


# ---------------------------------------------------------------- à l'écran
def _paint(c):
    name = NAME + "".join(f"{round(max(0, min(1, v)) * 255):02X}" for v in c)
    return bpy.data.materials.get(name) or flat_material(name, tuple(c))


def show(o):
    """Pendant l'écriture, Blender dessine le texte lui-même : ses matières montrent les couleurs. Après, les nœuds s'en chargent"""
    if o.mode != "EDIT":
        return lettres.rest(o)
    M, L = o.data.materials, lettres.styles(o)
    for n in range(1, len(M)):
        c = L[n - 1][0] if n <= len(L) else None
        want = _paint(c) if c else M[0]
        if M[n] != want:
            M[n] = want


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    for o in getattr(scene, "objects", ()):
        if o.type == "FONT" and lettres.on(o):
            show(o)


def sweep():
    """Les matières d'écriture qui ne servent plus"""
    for m in [m for m in bpy.data.materials if m.name.startswith(NAME) and not m.users]:
        bpy.data.materials.remove(m)


@bpy.app.handlers.persistent
def _saving(*_a):
    sweep()


def register():
    bpy.app.handlers.depsgraph_update_post.append(_watch)
    bpy.app.handlers.save_pre.append(_saving)


def unregister():
    for h, f in ((bpy.app.handlers.depsgraph_update_post, _watch), (bpy.app.handlers.save_pre, _saving)):
        if f in h:
            h.remove(f)
