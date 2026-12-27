"""Multi Parent : ajouter, enlever, passer la main, choisir ce qui suit"""
import bpy
from mathutils import Matrix
from . import decor_marques
from .parents_lus import EPS, EVER, INF, KEY, MOST, _shares, flags, hook, moving, nums, on, path, paths, reaches
from .parents_matrices import _load, _place, _store, current
from .parents_passages import _clock, _cut, _lost, now
from .parents_pose import _last, _make, _put, _write, ensure, free, rest, wire
from .reperes import T


# ---------------------------------------------------------------- commandes
def _static(o):
    return not any(moving(o, i) for i in nums(o))


def _still(o, f):
    """Exécute f sans que le calque bouge à l'image affichée, tant qu'aucune influence n'est animée"""
    bpy.context.view_layer.update()
    a = current(o)
    r = f()
    now()
    if on(o) and nums(o) and _static(o):
        b = current(o)
        if max(abs(x - y) for p, q in zip(a, b) for x, y in zip(p, q)) > 1e-5:
            H = o[KEY]
            for n in ("b0", "b1", "b2", *(f"k{i}" for i in nums(o))):
                if H.get(n) is not None:
                    _store(H[n], [(EVER, _place(H[n], 0, 0).inverted_safe() @ a)])
            H.pop("sig", None)
            now()
    return r


def find(o, p, bone=""):
    return next((i for i in nums(o) if hook(o, i).parent == p and (hook(o, i).parent_bone if hook(o, i).parent_type == "BONE" else "") == bone), None) if on(o) else None


def refuse(o, p, bone=""):
    """Pourquoi ce parent est impossible, ou rien"""
    if p is None or p == o or reaches(p, o):
        return "Un calque ne peut pas être lié à lui-même ni à son enfant"
    if decor_marques.est(o):
        return "Une scène 3D suit sa propre caméra : elle ne prend pas de parent"
    if on(o) and find(o, p, bone) is None and len(nums(o)) >= MOST:
        return f"{MOST} parents au plus"
    return ""


def _new(o, p, bone, v):
    """Une attache de plus : à l'image affichée, ce parent met le calque exactement là où il est"""
    ensure(o)
    i = next(i for i in range(1, MOST + 1) if o[KEY].get(f"k{i}") is None)
    m = current(o) if nums(o) else o[KEY]["b0"].parent.matrix_world @ _load(o[KEY]["b0"])[0][1]
    k = _make(o, f"k{i}", p, bone, [(EVER, Matrix())])
    _store(k, [(EVER, _place(k, 0, 0).inverted_safe() @ m)])
    _put(o, i, v)
    o[KEY].pop("sig", None)
    wire(o)
    _write(o, _clock(o))
    return i


def show(o):
    t = T()
    t.show(o, {*t.shown(o), *paths(o)})


def add(o, p, bone="", v=100.0):
    """Un parent de plus. Le premier est un parent ordinaire"""
    from . import parents_lus
    if refuse(o, p, bone):
        return None
    if not on(o) and parents_lus.up(o) is None:
        T().attach(o, p, bone)
        bpy.context.view_layer.update()
        return 1
    if not on(o) and o.parent == p and (o.parent_bone if o.parent_type == "BONE" else "") == bone:
        return 1
    i = find(o, p, bone)
    if i is None:
        i = _still(o, lambda: _new(o, p, bone, v))
        show(o)
    return i


def remove(o, i):
    if not on(o):
        T().attach(o, None)
        return
    if len(nums(o)) == 1:
        free(o)
        return
    if _static(o):
        _still(o, lambda: _cut(o, i))
    else:
        k = hook(o, i)
        _last[k.name] = _place(k, 0, 0)
        _lost(o, f"k{i}", k)
        now()
    rest(o)


def channel(o, i, bit):
    """Suivre ou non la position, la rotation, l'échelle de ce parent"""
    ensure(o)
    k = hook(o, i)
    v = flags(k) ^ bit
    if not v:
        return False

    def go():
        k["canaux"] = v
        o[KEY].pop("sig", None)
        wire(o)
    _still(o, go)
    rest(o)
    return True


def _keys(o, i):
    return [[p.co.x, p.co.y, p.interpolation, p.handle_left[:], p.handle_right[:], p.handle_left_type, p.handle_right_type] for fc in T().curves_for(o, path(i))[:1] for p in fc.keyframe_points]


def _knot(f, v, how):
    return [f, v, how, (f - 1, v), (f + 1, v), "AUTO_CLAMPED", "AUTO_CLAMPED"]


def _set_keys(o, i, L, new=()):
    """new : images des clés qui viennent d'être posées, seules choisies"""
    if not T().curves_for(o, path(i)):
        o.keyframe_insert(path(i), frame=L[0][0])
    fc = T().curves_for(o, path(i))[0]
    P = fc.keyframe_points
    P.clear()
    P.add(len(L))
    for p, q in zip(P, L):
        p.co, p.interpolation, p.handle_left_type, p.handle_right_type = q[:2], q[2], q[5], q[6]
        p.handle_left, p.handle_right = q[3], q[4]
        p.select_control_point = p.select_left_handle = p.select_right_handle = q[0] in new
    fc.update()


def pass_to(o, p, bone="", fade=0):
    """Passe à ce parent (ou à aucun) à partir de l'image affichée : des clés d'influence, tenues ou fondues. Rend un message si c'est impossible"""
    from . import expr_notes, parents_lus
    from .temps_lecture import case, clock
    s = bpy.context.scene
    bpy.context.view_layer.update()
    f = float(case(clock(s, s.frame_current)(o)))
    if p is not None:
        why = refuse(o, p, bone)
        if why:
            return why
    if not on(o):
        up = parents_lus.up(o)
        if up == p and (up is None or (o.parent_bone if o.parent_type == "BONE" else "") == bone):
            return "Le calque suit déjà ce parent" if p else "Le calque n'a pas de parent"
        ensure(o)
    i = find(o, p, bone) if p is not None else None
    if p is not None and i is None:
        i = _new(o, p, bone, 0.0)
    N = nums(o)
    if any(expr_notes.on(o, path(j)) or T().curves_for(o, path(j)) == [] and moving(o, j) for j in N):
        return "Une expression commande ces influences"
    have, was = _shares(o, f), _shares(o, f - 1)
    goal = {j: 100.0 if j == i else 0.0 for j in N}
    if all(abs(have[j] - goal[j]) < EPS for j in N):
        return "Le calque suit déjà ce parent" if p else "Le calque n'a déjà plus de parent ici"
    K = {j: _keys(o, j) for j in N}
    past, next_ = {j: [k for k in K[j] if k[0] < f - .01] for j in N}, {j: [k for k in K[j] if k[0] > f + .01] for j in N}
    cur = [j for j in N if have[j] > EPS]
    m = cur[0] if len(cur) == 1 and have[cur[0]] > 99.5 else None
    if m is not None and m != i and next_[m]:           # le nouveau parent prend la suite de celui qu'il remplace, jusqu'au passage suivant
        end = next((n for n, k in enumerate(next_[m]) if k[1] <= EPS), len(next_[m]) - 1)
        x, moved, next_[m] = next_[m][end][0], next_[m][:end + 1], next_[m][end + 1:]
        if i is not None:
            own = [k for k in next_[i] if k[0] <= x + .01]
            next_[i] = ([] if any(k[1] > EPS for k in own) else moved) + [k for k in next_[i] if k[0] > x + .01]
    elif not cur and i is not None:                     # il n'y avait pas de parent : le nouveau s'efface quand le suivant arrive
        rise = min(((b[0], a, b) for j in N if j != i for a, b in zip(next_[j], next_[j][1:]) if a[1] <= EPS < b[1]), default=None, key=lambda q: q[0])
        if rise:
            next_[i] = [[k[0], 100 - k[1], k[2], (k[3][0], 100 - k[3][1]), (k[4][0], 100 - k[4][1]), k[5], k[6]] for k in rise[1:]]
        else:
            first = min(((k[0], k) for j in N if j != i for k in next_[j] if k[1] > EPS), default=None, key=lambda q: q[0])
            if first:
                next_[i] = [_knot(first[0], 0.0, "CONSTANT")]
    after = min((k[0] for j in N for k in next_[j]), default=None)
    n = max(0, fade if after is None else min(fade, after - f - 1))     # un fondu finit avant le passage suivant
    s0 = float(min(s.frame_start, T().span_of(o, s)[0]))
    for j in N:
        if not K[j] and not next_[j] and abs(have[j] - goal[j]) < EPS:
            continue
        a = past[j]
        if a and abs(a[-1][1] - have[j]) < EPS:
            a[-1][2] = "CONSTANT"
        elif a and not n and f - 1 > a[-1][0]:
            a.append(_knot(f - 1, was[j], "CONSTANT"))
        elif not a and not n and s0 < f:
            a.append(_knot(s0, have[j], "CONSTANT"))
        mid = [_knot(f, have[j], "BEZIER"), _knot(f + n, goal[j], "CONSTANT")] if n else [_knot(f, goal[j], "CONSTANT")]
        _set_keys(o, j, a + mid + [k for k in next_[j] if k[0] > f + n + .01], (f, f + n))
    o.update_tag()
    o[KEY].pop("sig", None)
    now()
    show(o)
    return ""


def relink(o):
    """Refait les raccords après avoir changé le mouvement d'un parent"""
    if on(o):
        for k in o[KEY].values():
            if isinstance(k, bpy.types.Object) and "passages" in k:
                _store(k, _load(k)[:1])
        o[KEY].pop("sig", None)
        now()


def drop(context, o, x, bone="", shift=False, alt=False):
    """Fin du fil de la colonne Parent. Maj : un parent de plus. Alt : passer à ce parent à l'image affichée"""
    L = [q for q in T().picked_layers(context) if q != x] if o.select_get() else [o]
    if not (shift or alt):
        for q in L:                                     # une seule étape d'annulation pour tous
            bpy.ops.nemo_kit.parent_set("EXEC_DEFAULT", q == L[-1], child=q.name, parent=x.name, bone=bone)
        return
    bpy.ops.nemo_kit.parents("EXEC_DEFAULT", True, do="PASS" if alt else "ADD", names="\n".join(q.name for q in L), name=x.name, bone=bone)


def before_set(child, parent, bone=""):
    """Avant un parentage ordinaire : faux s'il ferait une boucle. Un calque à plusieurs parents n'en garde qu'un"""
    if parent is not None and (reaches(parent, child) or decor_marques.est(child)):
        return False
    if on(child):
        free(child)
    return True


def set_value(o, i, v):
    """Change une influence, sans toucher à ses clés"""
    from . import expr_notes, exprs
    if not on(o):
        if abs(v - 100) < EPS or i != 1 or not o.parent:
            return
        ensure(o)
    if i in nums(o):
        o[f"{INF}{i}"] = float(exprs.nudge(o, path(i), None, v) if expr_notes.on(o, path(i)) else max(0.0, min(100.0, v)))
        o.update_tag()
