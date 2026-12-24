"""Multi Parent : bâtir les contraintes et les nuls qui font suivre les parents, et les enlever"""
import bpy
from mathutils import Matrix
from . import reperes
from .parents_lus import ALL, CODE, EVER, HEAD, INF, KEY, MARK, NAME, POS, SIZE, TURN, WORLD, apart, flags, home, hook, moving, nums, on, path, value
from .parents_matrices import _at, _load, _store, _turns, current
from .reperes import T


# ---------------------------------------------------------------- construire
def _empty(name):
    k = bpy.data.objects.new(name, None)
    k.empty_display_size = .001
    return k


def _world(H):
    w = H.get("monde")
    if w is None:
        w = bpy.data.objects.get("AK Monde")
        if w is None or WORLD not in w:
            w = _empty("AK Monde")
            w[WORLD] = 1
        H["monde"] = w
    return w


def _make(o, n, p, bone, L):
    """Pose une attache. L : ses passages"""
    H = o[KEY]
    k = H.get(n) or _empty(f"AK attache {n}")
    H[n] = k
    k.parent, k.parent_type = p or _world(H), "BONE" if bone else "OBJECT"
    if bone:
        k.parent_bone = bone
    _store(k, L)
    return k


def _driver(x, p, i=None):
    d = x.driver_add(p) if i is None else x.driver_add(p, i)
    for m in list(d.modifiers):
        d.modifiers.remove(m)
    return d


def _dose(o, c, L, i):
    """Force d'une contrainte : la part de ce parent dans tout ce qui a déjà été mélangé"""
    d = _driver(c, "influence").driver
    d.type, names = "SCRIPTED", {}
    for n, j in enumerate(L):
        v = d.variables.new()
        v.name = names[j] = "abcdefgh"[n]
        v.targets[0].id, v.targets[0].data_path = o, path(j)
    m = lambda J: "+".join(f"max(0,{names[j]})" for j in J)
    d.expression = f"max(0,{names[i]})/max(1e-6,max(0,100-({m(L)}))+{m(L[:L.index(i) + 1])})"


def wire(o):
    """Refait les contraintes du support d'après la liste des parents"""
    H, N, split = o[KEY], nums(o), apart(o)
    J = H.get("tour")
    if split and J is None:
        J = H["tour"] = _empty("AK support tour")
    for x in (H, J):
        if x is None:
            continue
        for d in list(x.animation_data.drivers) if x.animation_data else ():
            x.animation_data.drivers.remove(d)
        x.constraints.clear()
    if not split:
        for n in ("tour", "b1", "b2"):
            if n in H:
                del H[n]
    else:
        for n in ("b1", "b2"):
            if H.get(n) is None:
                b = H["b0"]
                _make(o, n, None if WORLD in b.parent else b.parent, "", _load(b))

    def put(x, kind, n, L=None, i=None):
        c = x.constraints.new(kind)
        c.name, c.target = n, H[n]
        if i is not None:
            _dose(o, c, L, i)
    put(H, "COPY_TRANSFORMS", "b0")
    sel = lambda bit: [i for i in N if flags(hook(o, i)) & bit]
    for i in sel(POS):
        put(H, "COPY_TRANSFORMS", f"k{i}", sel(POS), i)
    if split:
        put(J, "COPY_TRANSFORMS", "b0")
        put(J, "COPY_ROTATION", "b1")
        put(J, "COPY_SCALE", "b2")
        for kind, bit in (("COPY_ROTATION", TURN), ("COPY_SCALE", SIZE)):
            for i in sel(bit):
                put(J, kind, f"k{i}", sel(bit), i)
        if not H.animation_data or not H.animation_data.drivers:      # personne ne donne sa position : le support doit pourtant savoir qui il porte
            put(H, "COPY_TRANSFORMS", f"k{N[0]}", [N[0]], N[0])
            H.constraints[-1].mute = True
    if not reperes.is_3d(o):                              # la profondeur d'un calque 2D est son rang dans la pile, pas celui de ses parents
        c = H.constraints.new("LIMIT_LOCATION")
        c.name, c.use_min_z, c.use_max_z, c.min_z, c.max_z = "pile", True, True, 0, 0
    for c in [c for c in o.constraints if c.name.startswith(NAME)]:
        o.constraints.remove(c)
    if split:
        for n, (kind, name) in enumerate((("COPY_ROTATION", "R"), ("COPY_SCALE", "S"))):
            c = o.constraints.new(kind)
            c.name, c.target, c.owner_space, c.target_space, c.space_object = NAME + name, J, "CUSTOM", "CUSTOM", H
            if n:
                c.use_offset = True
            else:
                c.mix_mode = "BEFORE"
            o.constraints.move(len(o.constraints) - 1, n)      # avant le tracé suivi et le point d'ancrage
    H["dose"] = 1


def _hold(x, S, k):
    """matrix_parent_inverse par paliers : fixe s'il ne change jamais, sinon en pilotes natifs. k : dossier remappé dont on suit le temps"""
    from .temps_contenu import _frame as clocked
    from .temps_lecture import NOW
    ad = x.animation_data
    mine = {d.array_index: d for d in ad.drivers if d.data_path == "matrix_parent_inverse"} if ad else {}
    f = bpy.context.scene.frame_current
    now = _at(S, f)
    if any(abs(a - b) > 1e-9 for r, q in zip(x.matrix_parent_inverse, now) for a, b in zip(r, q)) and not mine or not mine:
        x.matrix_parent_inverse = now
    for i in range(16):
        L = [(f, m[i % 4][i // 4]) for f, m in S]
        L = [q for n, q in enumerate(L) if not n or abs(q[1] - L[n - 1][1]) > 1e-7]
        d = mine.get(i)
        if len(L) < 2:
            if d is not None:
                ad.drivers.remove(d)
            if d is not None or mine:
                x.matrix_parent_inverse[i % 4][i // 4] = L[0][1]
            continue
        L[0] = (L[1][0] - 1, L[0][1])
        if d is None:
            d = _driver(x, "matrix_parent_inverse", i)
            d.driver.type, d.driver.expression, d.extrapolation = "SCRIPTED", CODE, "CONSTANT"
        P = d.keyframe_points
        if [(p.co.x, p.co.y) for p in P] != [(float(a), b) for a, b in L]:
            P.clear()
            P.add(len(L))
            P.foreach_set("co", [v for q in L for v in q])
            P.foreach_set("interpolation", [0] * len(L))
            d.update()
        clocked(d, k, NOW)
    x.update_tag()


def ensure(o):
    """Passe au Multi Parent, sans rien changer à l'image"""
    from . import parents_lus
    if on(o):
        return o[KEY]
    bpy.context.view_layer.update()
    true, base, k = parents_lus.up(o), current(o), home(o)
    p, bone, inv = o.parent, o.parent_bone if o.parent_type == "BONE" else "", o.matrix_parent_inverse.copy()
    H = _empty("AK support")
    H[MARK], o[KEY] = 1, H
    H["centres"] = [EVER, *(o.location.xy if not reperes.is_3d(o) else o.location), *([] if reperes.is_3d(o) else [0.0])]
    _make(o, "b0", k, "", [(EVER, inv if p is not None and p == k and true is None else (k.matrix_world.inverted_safe() if k else Matrix()) @ base)])
    if true is not None:
        _make(o, "k1", p, bone, [(EVER, inv)])
        _put(o, 1, 100.0)
    o.parent, o.parent_type = H, "OBJECT"
    if "ak_lien" in o:
        del o["ak_lien"]
    if true is not None:
        wire(o)
        _write(o, None)
    return H


def _put(o, i, v):
    o[f"{INF}{i}"] = float(v)
    o.id_properties_ui(f"{INF}{i}").update(min=0.0, max=100.0, soft_min=0.0, soft_max=100.0, description="Influence de ce parent. S'il manque quelque chose pour faire 100, le calque reste en partie sur place ; au-delà, les parents se partagent le calque")


def _write(o, k):
    """Pose les passages dans les pilotes"""
    H = o[KEY]
    C = _turns(H)
    F = lambda n, L: sorted({f for f, _m in L} | {f for f, _c in C})
    for n in ("b0", "b1", "b2", *(f"k{i}" for i in nums(o))):
        x = H.get(n)
        if x is not None:
            L = _load(x)
            _hold(x, [(f, _at(L, f) @ Matrix.Translation(_at(C, f))) for f in F(n, L)], k)
    _hold(o, [(f, Matrix.Translation(-c)) for f, c in C], k)


def purge(o):
    """Oublie le mécanisme, sans toucher au parent en place. Le support et ses attaches, que plus rien ne retient, ne sont pas enregistrés"""
    from .courbes import _drop
    names = [n for n in o.keys() if n.startswith(INF) and n[len(INF):].isdigit()]
    ad = o.animation_data
    for d in [d for d in ad.drivers if d.data_path == "matrix_parent_inverse" and d.driver.expression == CODE or d.data_path.startswith(HEAD)] if ad else ():
        ad.drivers.remove(d)
    for n in names:
        if ad and ad.action:
            _drop(o, f'["{n}"]')
        del o[n]
    for c in [c for c in o.constraints if c.name.startswith(NAME)]:
        o.constraints.remove(c)
    if KEY in o:
        del o[KEY]
    if hasattr(T(), "show"):
        T().show(o, [p for p in T().shown(o) if not p.startswith(HEAD)])
    from . import expr_notes
    R = expr_notes.recs(o)
    if any(p.startswith(HEAD) for p in R):
        expr_notes._save(o, {p: r for p, r in R.items() if not p.startswith(HEAD)})


def sweep():
    """Jette les supports et les attaches que plus rien ne retient. Jamais pendant une mise à jour de Blender"""
    if _busy[0]:
        return
    for test in (lambda x: MARK in x, lambda x: "passages" in x or WORLD in x or x.name.startswith("AK support tour")):
        L = [x for x in bpy.data.objects if not x.users and not x.library and test(x)]
        if L:
            bpy.data.batch_remove(L)


def free(o):
    """Plus aucun parent : le calque reste où il est"""
    from . import attache
    if not on(o):
        return
    bpy.context.view_layer.update()
    base, k, hold = current(o), home(o), _world(o[KEY])
    purge(o)
    o.parent, o.matrix_parent_inverse = hold, base      # un parent fixe, le temps que precomp.attach fasse son travail habituel
    bpy.context.view_layer.update()
    attache.attach(o, k)
    bpy.context.view_layer.update()
    sweep()


def rest(o):
    """Un seul parent, à 100 %, sans clé : on revient au parentage habituel"""
    if not on(o):
        return False
    N = nums(o)
    if not N:
        free(o)
        return True
    if len(N) > 1 or moving(o, N[0]) or value(o, N[0]) < 99.95 or flags(hook(o, N[0])) != ALL or len(_load(hook(o, N[0]))) > 1:
        return False
    from . import dossier
    k = hook(o, N[0])
    p, bone, inv = k.parent, k.parent_bone if k.parent_type == "BONE" else "", _load(k)[0][1]
    purge(o)
    o.parent, o.parent_type = p, "BONE" if bone else "OBJECT"
    if bone:
        o.parent_bone = bone
    o.matrix_parent_inverse = inv
    if dossier.is_ctl(p):
        o["ak_lien"] = 1
    bpy.context.view_layer.update()
    sweep()
    return True


_busy, _last = [False], {}
