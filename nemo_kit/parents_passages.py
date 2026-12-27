"""Multi Parent : passer d'un parent à l'autre sans saut, recevoir les copies et les réglages venus d'ailleurs"""
import hashlib
import bpy
from mathutils import Matrix, Vector
from . import reperes
from .parents_lus import ALL, BASES, EPS, EVER, FLAG, INF, KEY, MARK, WORLD, _shares, apart, flags, home, hook, moving, nums, on, owner, path, value
from .parents_matrices import _at, _frame, _load, _place, _rest, _store, _supports, _turns
from .parents_pose import _busy, _empty, _last, _make, _put, _world, _write, free, purge, sweep, wire
from .reperes import T


# ---------------------------------------------------------------- les passages
def _starts(o):
    """[(image, attaches)] : quand chaque parent, ou la place sans parent, commence à compter"""
    N, s = nums(o), bpy.context.scene
    if not any(moving(o, i) for i in N):
        return [], None
    X = [k.co.x for i in N for fc in T().curves_for(o, path(i)) for k in fc.keyframe_points]
    a, b = int(min([s.frame_start, *X])) - 1, int(max([s.frame_end, *X])) + 1
    memo = {}

    def w(f):
        if f not in memo:
            q = _shares(o, f)
            memo[f] = {**{f"k{i}": v for i, v in q.items()}, **{n: _rest(o, q, bit if apart(o) else ALL) for n, bit in (BASES if apart(o) else BASES[:1])}}
        return memo[f]
    out = {}
    for f in range(a + 1, b + 1):
        old, new = w(f - 1), w(f)
        if new == old:
            continue
        near = w(f - .01)
        if max(abs(a - b) for a, b in zip(_parts(near), _parts(new))) > .02:      # d'un coup : tous ceux qui comptent prennent le calque là où il est
            out[float(f)] = [n for n, v in new.items() if v > EPS]
            continue
        for n, v in new.items():
            if v > EPS >= old[n]:
                out.setdefault(float(f if w(f - .01)[n] <= EPS else f - 1), []).append(n)
    return sorted(out.items()), w


def _parts(q):
    s = max(1e-6, sum(q.values()))
    return [v / s for v in q.values()]


def _pure(q):
    return sum(v > EPS for n, v in q.items() if n[0] == "k" or n == "b0") == 1


def _chain(o, now):
    """À chaque passage, l'attache prend le calque là où il est : il ne saute pas. Seuls les passages nouveaux ou déplacés sont recalculés"""
    from . import exprs
    H = o[KEY]
    names = ["b0", *(n for n in ("b1", "b2") if H.get(n) is not None), *(f"k{i}" for i in nums(o))]
    old = {n: _load(H[n]) for n in names}
    evs, w = _starts(o)
    had = sorted({(round(f, 2), n) for n in names for f, _m in old[n][1:]})
    want = sorted({(round(f, 2), n) for f, L in evs for n in L if n in names})
    odd = [q[0] for q in set(had) ^ set(want)]
    dirty = min(odd) if odd else float("inf")
    new, C0 = {n: [old[n][0]] for n in names}, _turns(H)
    C = [C0[0]]
    for f, L in evs:
        L = [n for n in L if n in names]
        before = {i: w(f - .01)[f"k{i}"] for i in nums(o)}
        if _pure(w(f - .01)) and not _pure(w(f)) or _pure(w(f - .01)) and not _pure(w(f + 1)):
            g = next((g for g in range(int(f) + 1, int(f) + 2000) if g > bpy.context.scene.frame_end + 1 or _pure(w(g))), f)
            c = Vector(exprs.post(o, "location", (f + g) / 2 if g <= bpy.context.scene.frame_end else f))
            if not reperes.is_3d(o):
                c.z = 0
            was = next((c for g, c in reversed(C0) if g <= f + 1e-4), None)
            if (c - C[-1][1]).length > 1e-4:
                C.append((f, c))
            if was is None or (was - c).length > 1e-4:
                dirty = min(dirty, f + .001)
        if f < dirty - 1e-3:
            for n in L:
                new[n].append((f, _at(old[n], f)))
            continue
        c = _at(C, f - .005) if len(C) > 1 else C[0][1]
        h, j = _supports(o, f, before, lambda n: _at(new[n], f), c, now)
        m = _frame(o, h, j, c, f)
        for n, q in [(n, _place(H[n], f, now).inverted_safe() @ m) for n in L]:
            new[n].append((f, q))
    for n in names:
        _store(H[n], new[n])
    H["centres"] = [float(x) for f, c in C for x in (f, *c)]


def _lost(o, n, k):
    """Un parent vient d'être supprimé : le calque reste où ce parent l'avait mis"""
    H, last = o[KEY], _last.get(k.name)
    L = _load(k)
    if n[0] == "b":
        p = home(o)
        _make(o, n, p, "", [(f, (p.matrix_world.inverted_safe() if p else Matrix()) @ (last or Matrix()) @ m) for f, m in L])
        return
    i, s = int(n[1:]), bpy.context.scene
    if _shares(o, s.frame_start if moving(o, i) else s.frame_current)[i] > EPS:
        for q, bit in BASES if apart(o) else BASES[:1]:
            if flags(k) & bit and H.get(q) is not None:
                b = _load(H[q])
                b[0] = EVER, _place(H[q], s.frame_current, s.frame_current).inverted_safe() @ (last or Matrix()) @ L[0][1]
                _store(H[q], b)
    _cut(o, i)


def _cut(o, i):
    """Retire un parent de la liste"""
    from . import expr_notes
    from .courbes import _drop
    p = path(i)
    ad = o.animation_data
    for d in [d for d in ad.drivers if d.data_path == p] if ad else ():
        ad.drivers.remove(d)
    R = expr_notes.recs(o)
    if R.pop(p, None):
        expr_notes._save(o, R)
    if ad and ad.action:
        _drop(o, p)
    if f"{INF}{i}" in o:
        del o[f"{INF}{i}"]
    del o[KEY][f"k{i}"]
    T().show(o, [q for q in T().shown(o) if q != p])
    o[KEY].pop("sig", None)
    if nums(o):
        wire(o)


def _sign(o, k):
    from . import exprs
    H = o[KEY]
    q = [[n, H[n].parent.name if H[n].parent else "", H[n].parent_bone, flags(H[n])] for n in ("b0", *(f"k{i}" for i in nums(o)))]
    s = bpy.context.scene
    q += [exprs._prop_sig(o, path(i)) for i in nums(o)] + [reperes.is_3d(o), k and k.name, s.frame_start, s.frame_end]
    if len(H.get("centres", ())) > 4 or any(len(_load(hook(o, i))) > 1 for i in nums(o)):
        q.append(exprs._prop_sig(o, "location"))
    return hashlib.md5(repr(q).encode()).hexdigest()


def _tidy(scene, o, src):
    """Remet un calque en ordre : copies, parents disparus, dossier changé, clés déplacées. Vrai si quelque chose a changé"""
    from .temps_lecture import clock
    if KEY not in o:                                    # un morceau du calque, parenté au même support
        a = owner(o.parent)
        if a is None or not on(a) or reperes.gesture():
            return False
        _follow(a, o)
        o[KEY] = o.parent
    if o.parent is None or o.parent != o[KEY]:
        if o.parent is not None and MARK in o.parent:
            o[KEY] = o.parent
        else:                                           # un autre outil lui a donné un parent
            purge(o)
            return True
    H, done = o[KEY], False
    a = owner(H)
    if a != o:
        if reperes.gesture():                             # un geste tient des clés par la main : ce sera pour après
            return False
        if a is not None and on(a) and a[KEY] == H:
            twin({a: o})
            H = o[KEY]
        else:
            wire(o)
        done = True
    for n in ["b0", "b1", "b2", *(f"k{i}" for i in nums(o))]:
        k = H.get(n)
        if k is not None and k.parent is None:
            _lost(o, n, k)
            done = True
    if not nums(o):
        free(o)
        return True
    p = home(o)
    for n, _bit in BASES:
        b = H.get(n)
        q = b and (None if WORLD in b.parent else b.parent)
        if b and q != p:                                # rangé dans un dossier, ou sorti : il ne bouge pas
            g = (p.matrix_world.inverted_safe() if p else Matrix()) @ (q.matrix_world if q else Matrix())
            _make(o, n, p, "", [(f, g @ m) for f, m in _load(b)])
            done = True
    k = src.get(o)
    sig = _sign(o, k)
    if done or H.get("sig") != sig:
        if (H.constraints.get("pile") is None) != reperes.is_3d(o):
            wire(o)
        s = bpy.context.scene
        _chain(o, clock(s, s.frame_current)(o))
        _write(o, k)
        H["sig"] = sig
        done = True
    _remember(o)
    return done


def _remember(o):
    """Où sont ses parents : si l'un d'eux est supprimé, le calque restera là où il l'avait mis"""
    for x in o[KEY].values():
        if isinstance(x, bpy.types.Object) and x.parent is not None and "passages" in x:
            _last[x.name] = _place(x, 0, 0)


def settle(scene):
    """Tient tous les calques à plusieurs parents à jour"""
    if _busy[0] or scene.library or not T():
        return False
    L = [o for o in scene.objects if o is not None and (KEY in o or o.parent is not None and MARK in o.parent)]
    if not L:
        if FLAG in scene:
            del scene[FLAG]
        return False
    if FLAG not in scene:
        scene[FLAG] = 1
    _busy[0], done = True, False
    try:
        from .temps_lecture import FLAG as TIMED, sources
        src = sources(scene) if TIMED in scene else {}
        for o in L:
            done |= _tidy(scene, o, src)
    finally:
        _busy[0] = False
    return done


def now(scene=None):
    """Après une commande : tout de suite, pour que le calque soit à sa place à l'image affichée"""
    v = bpy.context.view_layer
    v.update()
    settle(scene or bpy.context.scene)
    v.update()
    sweep()


# ---------------------------------------------------------------- copies et réglages venus d'ailleurs
def _follow(a, b):
    """Donne au calque b les influences de a, clés comprises"""
    from .temps_contenu import _copy, _pack
    for i in nums(a):
        if f"{INF}{i}" not in b:
            _put(b, i, value(a, i))
            for fc in T().curves_for(a, path(i)):
                b.keyframe_insert(path(i), frame=fc.keyframe_points[0].co.x)
                _copy(fc, T().curves_for(b, path(i))[0], _pack(fc))


def twin(pairs, every=False, known=None):
    """Après une copie {original: copie} : chaque copie a son propre support. Un parent copié avec son enfant devient celui de la copie. known : les pendants déjà là avant cette copie"""
    known = known or pairs
    for a, b in list(pairs.items()):
        if not isinstance(b, bpy.types.Object) or KEY not in b or not isinstance(a, bpy.types.Object):
            continue
        H = b[KEY]
        if H is None or owner(H) == b and not every:
            continue
        inv = b.matrix_parent_inverse.copy()
        n = _empty("AK support")
        for k in H.keys():
            if isinstance(H[k], bpy.types.Object) and k != "monde":
                if k == "tour":
                    continue
                q = H[k].copy()
                if q.parent is not None:
                    q.parent = known.get(H[k].parent, H[k].parent)
                q.matrix_parent_inverse = H[k].matrix_parent_inverse
                n[k] = q
            elif k != "sig":
                n[k] = H[k]
        b[KEY] = n
        b.parent, b.matrix_parent_inverse = n, inv
        if nums(b):
            wire(b)


def nest(scene, copies, k, base, up):
    """Calques copiés entre une compo posée et son origine. Leur place « sans parent » appartient à la compo : là où elle est posée, elle suit son contrôle k ; dans l'origine, elle ne suit rien. base : le cadre de la compo posée"""
    for o in copies:
        if not isinstance(o, bpy.types.Object) or not on(o):
            continue
        H = o[KEY]
        for b in [H[n] for n, _bit in BASES if H.get(n) is not None]:
            if up and b.parent == k:
                b.parent, d = _world(H), base.inverted_safe()
            elif not up and WORLD in b.parent and home(o) == k:
                b.parent, d = k, base
            else:
                continue
            _store(b, [(f, d @ m) for f, m in _load(b)])
        _write(o, _clock(o, scene))


def push(k, d):
    """Le repère du parent change (son ancrage a bougé) : d s'intercale. Vrai si k est une de nos attaches"""
    if "passages" not in k:
        return False
    L = [(f, d @ m) for f, m in _load(k)]
    _store(k, L)
    ad = k.animation_data
    if ad and any(q.data_path == "matrix_parent_inverse" for q in ad.drivers):
        o = _who(k)
        if o:
            _write(o, _clock(o))
    else:
        k.matrix_parent_inverse = d @ k.matrix_parent_inverse
    return True


def adopt(k, new):
    """Le parent d'une attache est remplacé par un autre calque, sans que rien ne bouge. Vrai si k est une de nos attaches"""
    if "passages" not in k:
        return False
    d = new.matrix_world.inverted_safe() @ k.parent.matrix_world
    k.parent = new
    return push(k, d)


def moved_in(pairs):
    """Copie entière d'une compo {original: copie} : les supports copiés suivent les calques copiés, jamais les originaux"""
    for b in pairs.values():
        if KEY in b and b.parent is not None:
            b[KEY] = b.parent
    twin(pairs, True)


def sign(o):
    """Tout ce qui fait bouger le calque par ses parents, pour savoir si un calcul est encore bon"""
    from . import exprs
    return repr([[exprs._prop_sig(o, path(i)), flags(hook(o, i)), list(hook(o, i).get("passages", ()))] for i in nums(o)] + [list(o[KEY]["b0"].get("passages", ())), list(o[KEY].get("centres", ()))])


def _who(k):
    for H in bpy.data.objects:
        if MARK in H and any(H.get(n) == k for n in H.keys() if n[0] in "bk"):
            return owner(H)
    return None


def _clock(o, scene=None):
    from .temps_lecture import FLAG as TIMED, sources
    s = scene or bpy.context.scene
    return sources(s).get(o) if TIMED in s else None


def world(o, m):
    """Toute la compo bouge (recadrage, changement de taille) : la place sans parent aussi"""
    if not on(o):
        return
    for n, _b in BASES:
        b = o[KEY].get(n)
        if b is not None and WORLD in b.parent:
            _store(b, [(f, m @ q) for f, q in _load(b)])
    _write(o, _clock(o))


def leave(scene, k):
    """Le contrôle d'un dossier va disparaître : ses calques gardent leur place, ceux qui suivaient ce dossier aussi"""
    for o in list(scene.objects):
        if on(o) and any(q.parent == k for q in o[KEY].values() if isinstance(q, bpy.types.Object)):
            for q in [q for q in o[KEY].values() if isinstance(q, bpy.types.Object) and q.parent == k]:
                _last[q.name] = k.matrix_world.copy()


def loose(o, here):
    """Collé dans une autre compo : les parents restés dans la première s'en vont. Vrai si le calque était à plusieurs parents"""
    if not on(o):
        return False
    H = o[KEY]
    for n in ["b0", "b1", "b2", *(f"k{i}" for i in nums(o))]:
        k = H.get(n)
        if k is not None and k.parent is not None and WORLD not in k.parent and k.parent not in here:
            _last[k.name] = _place(k, 0, 0)
            _lost(o, n, k)
    if not nums(o):
        free(o)
    return True
