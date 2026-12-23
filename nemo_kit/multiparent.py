"""Multi Parent : un calque suit plusieurs parents, chacun avec une influence de 0 à 100 % qui s'anime, et passe de l'un à l'autre sans sauter.
Tant qu'il n'a qu'un parent, à 100 % et sans clé, c'est le parentage habituel : rien n'est ajouté.
Sinon le calque devient l'enfant d'un « support » invisible, qui n'est dans aucune compo. Pour chaque parent, une « attache » (un objet vide, enfant de ce parent)
retient où le calque se trouvait par rapport à lui ; le support mélange les attaches avec des contraintes natives, dosées par les influences.
Les clés de Position, Rotation et Échelle ne sont jamais touchées, et le rendu marche sans Nemo Kit."""
import hashlib
import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty, StringProperty
from mathutils import Matrix, Vector
from . import units
from .units import T, in_comp

KEY, MARK, FLAG, WORLD = "ak_mp", "ak_mp_support", "ak_mp_ici", "ak_mp_monde"      # sur le calque : son support ; sur le support ; sur la compo ; sur l'objet fixe
INF, HEAD, MOST = "ak_inf", '["ak_inf', 8               # influences du calque, en %
NAME = "AK Parents "                                    # contraintes du calque, quand un parent ne donne pas tout
CODE = "frame+0.0"                                      # marque nos pilotes à paliers
POS, TURN, SIZE, ALL = 1, 2, 4, 7                       # ce qu'on suit d'un parent
BASES = (("b0", POS), ("b1", TURN), ("b2", SIZE))       # la place « sans parent », une par canal quand ils sont séparés
EVER, EPS = -1e6, .05
_busy, _last = [False], {}


# ---------------------------------------------------------------- lecture
def on(o):
    return o is not None and KEY in o and o.parent is not None and o.parent == o[KEY]


def path(i):
    return f'{HEAD}{i}"]'


def number(p):
    """« ["ak_inf2"] » → 2"""
    return int(p[len(HEAD):-2]) if p.startswith(HEAD) else 0


def nums(o):
    H = o[KEY]
    return [i for i in range(1, MOST + 1) if H.get(f"k{i}") is not None]


def hook(o, i):
    """L'attache du parent i"""
    return o[KEY][f"k{i}"]


def flags(k):
    return int(k.get("canaux", ALL))


def apart(o):
    """Un des parents ne donne-t-il qu'une partie de son mouvement ?"""
    return any(flags(hook(o, i)) != ALL for i in nums(o))


def paths(o):
    return [path(i) for i in nums(o)] if on(o) else []


def value(o, i=1):
    if on(o):
        return float(o.get(f"{INF}{i}", 0.0))
    from .precomp import up
    return 100.0 if i == 1 and up(o) else 0.0


def moving(o, i):
    """L'influence change-t-elle dans le temps, ou est-elle commandée ?"""
    from . import exprs
    p = path(i)
    return bool(T().curves_for(o, p)) or exprs.rec(o, p) is not None or bool(o.animation_data and any(d.data_path == p for d in o.animation_data.drivers))


def main(o, f=None):
    """Le parent qui compte le plus à l'image f, ou en ce moment ; None s'il n'y en a pas"""
    if not on(o):
        return o.parent
    w = {i: value(o, i) for i in nums(o)} if f is None else _shares(o, f)
    v, i = max(((v, -i) for i, v in w.items()), default=(0, 0))
    return hook(o, -i).parent if v > EPS else None


def seat(p, bone=""):
    return f"{p.name} : {bone}" if bone else p.name


def label(o, i):
    if not on(o):
        from .precomp import up
        p = up(o)
        return seat(p, o.parent_bone if o.parent_type == "BONE" else "") if p else "Aucun"
    k = hook(o, i)
    return seat(k.parent, k.parent_bone if k.parent_type == "BONE" else "") if k.parent else "?"


def words(o):
    """Ce qu'on lit dans la colonne Parent"""
    if not on(o):
        return T().parent_name(o)
    N = nums(o)
    return f"{len(N)} parents" if len(N) > 1 else f"{label(o, N[0])} {round(value(o, N[0]))} %"


def ups(o, now=False):
    """Ceux dont ce calque dépend pour sa place. now : seulement ceux qui l'emmènent entièrement en ce moment"""
    if not on(o):
        return [o.parent] if o.parent and WORLD not in o.parent else []
    if now:
        L = [i for i in nums(o) if value(o, i) > EPS]
        return [hook(o, L[0]).parent] if len(L) == 1 and value(o, L[0]) > 99.9 and flags(hook(o, L[0])) == ALL else []
    return [k.parent for n in ("b0", *(f"k{i}" for i in nums(o))) for k in [o[KEY].get(n)] if k and k.parent and WORLD not in k.parent]


def line(o, now=False):
    """Le calque, ses parents, les parents de ses parents…"""
    out = []
    todo = [o] if o is not None else []
    while todo:
        q = todo.pop(0)
        if q not in out:
            out.append(q)
            todo += ups(q, now)
    return out


def reaches(p, o):
    """p dépend-il déjà de o ? Le prendre pour parent ferait une boucle"""
    seen, todo = set(), [p]
    while todo:
        q = todo.pop()
        if q is None or q in seen:
            continue
        if q == o:
            return True
        seen.add(q)
        todo += ups(q) + [c.target for c in q.constraints if getattr(c, "target", None) and not c.name.startswith(NAME)]
    return False


def owner(H):
    """Le calque que porte ce support : celui dont il lit les influences"""
    for d in H.animation_data.drivers if H.animation_data else ():
        for v in d.driver.variables:
            return v.targets[0].id
    return None


def home(o):
    """Le contrôle du dossier où le calque est rangé"""
    from . import precomp
    k = next((k for c in o.users_collection for k in [precomp.ctl(c)] if k is not None), None)
    return k if k != o else None


# ---------------------------------------------------------------- matrices, à n'importe quelle image
def _bone(p, bone):
    """Le bout de l'os : c'est là que Blender attache un enfant"""
    b = p.pose.bones.get(bone) if p.pose else None
    if b is None:
        return Matrix()
    if b.bone.use_relative_parent:
        return b.matrix_channel.copy()
    return b.matrix @ Matrix.Translation((0, b.length, 0))


def _place(k, f, now, depth=0):
    """Place du parent de cette attache. À l'image affichée, celle que Blender a calculée ; ailleurs, d'après ses clés (la pose d'un os y reste celle du moment)"""
    from . import exprs
    p = k.parent
    if p is None:
        return Matrix()
    m = Matrix() if WORLD in p else p.matrix_world if now is not None and abs(f - now) < .004 else exprs.matrix(p, f, depth + 1)
    return m @ _bone(p, k.parent_bone) if k.parent_type == "BONE" else m.copy()


def _load(k):
    """[(image, écart entre le parent et le calque)] : un par passage chez ce parent, le premier vaut depuis toujours"""
    v = k.get("passages")
    v = list(v) if v is not None else []
    return [(v[n], Matrix([v[n + 1 + r * 4:n + 5 + r * 4] for r in range(4)])) for n in range(0, len(v), 17)] or [(EVER, Matrix())]


def _store(k, L):
    k["passages"] = [float(x) for f, m in L for x in (f, *(v for r in m for v in r))]


def _at(L, f):
    return next((m for g, m in reversed(L) if g <= f + 1e-4), L[0][1])


def _turns(H):
    """[(image, centre du mélange)]"""
    v = H.get("centres")
    v = list(v) if v is not None else [EVER, 0.0, 0.0, 0.0]
    return [(v[n], Vector(v[n + 1:n + 4])) for n in range(0, len(v), 4)]


def _shares(o, f):
    """{parent: influence} à l'image f, sans jamais descendre sous zéro"""
    from . import exprs
    return {i: max(0.0, exprs.post(o, path(i), f)) for i in nums(o)}


def _rest(o, w, bits):
    """La part de « aucun parent » : ce qui manque pour faire 100"""
    s = sum(v for i, v in w.items() if flags(hook(o, i)) & bits)
    return max(0.0, 100 - s)


def _blend(base, L, rest, take=None):
    """Le même mélange que les contraintes de Blender, l'une après l'autre"""
    m, s = base.copy(), rest
    for k, w in L:
        s += w
        if w > 1e-9:
            n = take(m, k) if take else k
            m = m.lerp(n, w / s) if w < s * (1 - 1e-7) else n.copy()
    return m


def _only_turn(m, k):
    return Matrix.LocRotScale(m.translation, k.to_quaternion(), m.to_scale())


def _only_size(m, k):
    return Matrix.LocRotScale(m.translation, m.to_quaternion(), k.to_scale())


def _supports(o, f, w, plans, c, now, depth=0):
    """Matrices du support et, si les canaux sont séparés, de celui de la rotation et de l'échelle"""
    H, C = o[KEY], Matrix.Translation(c)
    at = lambda n: _place(H[n], f, now, depth) @ plans(n) @ C
    N = nums(o)
    K = {i: at(f"k{i}") for i in N if w[i] > 0}
    pick = lambda bit: [(K[i], w[i]) for i in N if w[i] > 0 and flags(hook(o, i)) & bit]
    base = at("b0")
    m, j = _blend(base, pick(POS), _rest(o, w, POS)), None
    if apart(o):
        j = _blend(_only_size(_only_turn(base, at("b1")), at("b2")), pick(TURN), _rest(o, w, TURN), _only_turn)
        j = _blend(j, pick(SIZE), _rest(o, w, SIZE), _only_size)
    if not units.is_3d(o):
        m.translation.z = 0
    return m, j


def _state(o, f, depth=0):
    """Supports à l'image f, et centre du mélange"""
    from .temps_lecture import clock
    H, s = o[KEY], bpy.context.scene
    now = clock(s, s.frame_current)(o) if depth == 0 else None
    c = next((c for g, c in reversed(_turns(H)) if g <= f + 1e-4), _turns(H)[0][1])
    return (*_supports(o, f, _shares(o, f), lambda n: _at(_load(H[n]), f), c, now, depth), c)


def at(H, f, depth=0):
    """Ce que rend exprs.matrix pour un support : elle est ensuite multipliée par l'écart du calque, qui défait le centre"""
    o = owner(H)
    if o is None or not on(o):
        return H.matrix_world.copy()
    m, _j, c = _state(o, f, max(depth, 1))
    return m @ Matrix.Translation(-c) @ o.matrix_parent_inverse.inverted_safe()


def turn(o, m, f, depth=0):
    """Rotation et échelle, quand elles viennent d'autres parents que la position"""
    if not on(o) or not apart(o):
        return m
    h, j, _c = _state(o, f, max(depth, 1))
    return _dress(h, j, m)


def _dress(h, j, m):
    back = h.inverted_safe()
    a, q = back @ m, back @ j
    n = Matrix.LocRotScale(a.translation, q.to_quaternion() @ a.to_quaternion(), Vector([x * y for x, y in zip(a.to_scale(), q.to_scale())]))
    return h @ n


def _frame(o, h, j, c, f):
    """Une seule matrice qui, posée devant la place du calque, le met où il est"""
    from . import exprs
    m = h @ Matrix.Translation(-c)
    if j is None:
        return m
    L = Matrix.LocRotScale(Vector(exprs.post(o, "location", f)), o.rotation_euler, Vector((1, 1, 1)))
    d = _dress(h, j, m @ L).to_3x3() @ L.to_3x3().inverted_safe()
    out = d.to_4x4()
    out.translation = (m @ L).translation - d @ L.translation
    return out


def current(o):
    """La même, mesurée sur ce que Blender affiche"""
    if not on(o):
        if o.parent is None:
            return Matrix()
        m = o.parent.matrix_world.copy()
        return (m @ _bone(o.parent, o.parent_bone) if o.parent_type == "BONE" else m) @ o.matrix_parent_inverse
    s = bpy.context.scene
    from .temps_lecture import clock
    f = clock(s, s.frame_current)(o)
    h, j, c = _state(o, f)
    return _frame(o, h, j, c, f)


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
    if not units.is_3d(o):                              # la profondeur d'un calque 2D est son rang dans la pile, pas celui de ses parents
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
    from .temps_contenu import NOW, _frame as clocked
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
    from . import precomp
    if on(o):
        return o[KEY]
    bpy.context.view_layer.update()
    true, base, k = precomp.up(o), current(o), home(o)
    p, bone, inv = o.parent, o.parent_bone if o.parent_type == "BONE" else "", o.matrix_parent_inverse.copy()
    H = _empty("AK support")
    H[MARK], o[KEY] = 1, H
    H["centres"] = [EVER, *(o.location.xy if not units.is_3d(o) else o.location), *([] if units.is_3d(o) else [0.0])]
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
    from . import exprs
    R = exprs.recs(o)
    if any(p.startswith(HEAD) for p in R):
        exprs._save(o, {p: r for p, r in R.items() if not p.startswith(HEAD)})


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
    from . import precomp
    if not on(o):
        return
    bpy.context.view_layer.update()
    base, k, hold = current(o), home(o), _world(o[KEY])
    purge(o)
    o.parent, o.matrix_parent_inverse = hold, base      # un parent fixe, le temps que precomp.attach fasse son travail habituel
    bpy.context.view_layer.update()
    precomp.attach(o, k)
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
    from . import precomp
    k = hook(o, N[0])
    p, bone, inv = k.parent, k.parent_bone if k.parent_type == "BONE" else "", _load(k)[0][1]
    purge(o)
    o.parent, o.parent_type = p, "BONE" if bone else "OBJECT"
    if bone:
        o.parent_bone = bone
    o.matrix_parent_inverse = inv
    if precomp.is_ctl(p):
        o["ak_lien"] = 1
    bpy.context.view_layer.update()
    sweep()
    return True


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
            if not units.is_3d(o):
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
    from . import exprs
    from .courbes import _drop
    p = path(i)
    ad = o.animation_data
    for d in [d for d in ad.drivers if d.data_path == p] if ad else ():
        ad.drivers.remove(d)
    R = exprs.recs(o)
    if R.pop(p, None):
        exprs._save(o, R)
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
    q += [exprs._prop_sig(o, path(i)) for i in nums(o)] + [units.is_3d(o), k and k.name, s.frame_start, s.frame_end]
    if len(H.get("centres", ())) > 4 or any(len(_load(hook(o, i))) > 1 for i in nums(o)):
        q.append(exprs._prop_sig(o, "location"))
    return hashlib.md5(repr(q).encode()).hexdigest()


def _tidy(scene, o, src):
    """Remet un calque en ordre : copies, parents disparus, dossier changé, clés déplacées. Vrai si quelque chose a changé"""
    from .temps_lecture import clock
    if KEY not in o:                                    # un morceau du calque, parenté au même support
        a = owner(o.parent)
        if a is None or not on(a) or units.gesture():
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
        if units.gesture():                             # un geste tient des clés par la main : ce sera pour après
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
        if (H.constraints.get("pile") is None) != units.is_3d(o):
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


def twin(pairs, every=False):
    """Après une copie {original: copie} : chaque copie a son propre support. Un parent copié avec son enfant devient celui de la copie"""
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
                    q.parent = pairs.get(H[k].parent, H[k].parent)
                q.matrix_parent_inverse = H[k].matrix_parent_inverse
                n[k] = q
            elif k != "sig":
                n[k] = H[k]
        b[KEY] = n
        b.parent, b.matrix_parent_inverse = n, inv
        if nums(b):
            wire(b)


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


def _clock(o):
    from .temps_lecture import FLAG as TIMED, sources
    s = bpy.context.scene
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
    from . import precomp
    if refuse(o, p, bone):
        return None
    if not on(o) and precomp.up(o) is None:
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
    from . import exprs, precomp
    from .temps_lecture import case, clock
    s = bpy.context.scene
    bpy.context.view_layer.update()
    f = float(case(clock(s, s.frame_current)(o)))
    if p is not None:
        why = refuse(o, p, bone)
        if why:
            return why
    if not on(o):
        up = precomp.up(o)
        if up == p and (up is None or (o.parent_bone if o.parent_type == "BONE" else "") == bone):
            return "Le calque suit déjà ce parent" if p else "Le calque n'a pas de parent"
        ensure(o)
    i = find(o, p, bone) if p is not None else None
    if p is not None and i is None:
        i = _new(o, p, bone, 0.0)
    N = nums(o)
    if any(exprs.on(o, path(j)) or T().curves_for(o, path(j)) == [] and moving(o, j) for j in N):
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
    if parent is not None and reaches(parent, child):
        return False
    if on(child):
        free(child)
    return True


# ---------------------------------------------------------------- opérateurs
DO = (("ADD", "Ajouter un parent", "Le calque suit ce parent en plus des autres. Il ne bouge pas à l'image affichée"),
      ("PASS", "Passer à ce parent ici", "Pose des clés d'influence à la tête de lecture : le calque quitte ses parents pour celui-ci, sans sauter"),
      ("NONE", "Lâcher ses parents ici", "Pose des clés d'influence à la tête de lecture : à partir d'ici, le calque ne suit plus personne et reste où il est"),
      ("REMOVE", "Retirer ce parent", "Le calque ne suit plus ce parent"),
      ("CHANNEL", "Suivre", "Suivre ou non la position, la rotation ou l'échelle de ce parent"),
      ("RELINK", "Refaire les raccords", "Après avoir changé le mouvement d'un parent : à chaque passage, le calque repart de là où il est"),
      ("CLEAR", "Aucun parent", "Retire tous les parents et leurs clés d'influence. Le calque reste où il est"),
      ("SHOW", "Afficher les influences", "Montre une ligne par parent dans la timeline"))


class AK_OT_parents(bpy.types.Operator):
    "Plusieurs parents pour un calque"
    bl_idname = "nemo_kit.parents"
    bl_label = "Multi Parent"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(name="Action", items=DO, options={"SKIP_SAVE"})
    name: StringProperty(name="Parent", options={"SKIP_SAVE"})
    bone: StringProperty(name="Os", options={"SKIP_SAVE"})
    names: StringProperty(options={"HIDDEN", "SKIP_SAVE"})
    i: IntProperty(options={"HIDDEN", "SKIP_SAVE"})
    bit: IntProperty(options={"HIDDEN", "SKIP_SAVE"})
    fade: IntProperty(name="Fondu", description="Durée du passage, en images. 0 : d'un coup", default=-1, min=-1, max=500, options={"SKIP_SAVE"})

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT"

    def invoke(self, context, event):
        if self.do in {"ADD", "PASS"} and not self.name:
            return bpy.ops.nemo_kit.parent_find("INVOKE_DEFAULT", do=self.do)
        return self.execute(context)

    def draw(self, context):
        if self.do in {"PASS", "NONE"}:
            self.layout.prop(self, "fade")

    def execute(self, context):
        from . import precomp, precomp_opacite
        s, t = context.scene, T()
        L = [o for o in map(s.objects.get, self.names.split("\n")) if o] if self.names else [o for o in t.picked_layers(context) if precomp_opacite.LOW not in o]
        L = [o for o in L if not o.hide_select]
        if not L:
            self.report({"WARNING"}, "Choisir d'abord un calque")
            return {"CANCELLED"}
        if self.fade < 0:
            self.fade = context.window_manager.ak_mp_fade
        x = s.objects.get(self.name)
        if x is None and self.name in bpy.data.collections:
            x = precomp.make(s, bpy.data.collections[self.name])
        if self.do in {"ADD", "PASS"} and x is None:
            self.report({"WARNING"}, "Parent introuvable")
            return {"CANCELLED"}
        bad, good = "", 0
        for o in L:
            why = ""
            if self.do == "ADD":
                why = refuse(o, x, self.bone)
                if not why:
                    add(o, x, self.bone)
            elif self.do in {"PASS", "NONE"}:
                why = pass_to(o, x if self.do == "PASS" else None, self.bone, self.fade)
            elif self.do == "REMOVE":
                remove(o, self.i)
            elif self.do == "CHANNEL":
                why = "" if channel(o, self.i, self.bit) else "Il faut suivre au moins une chose. Pour ne plus rien suivre : retirer ce parent"
            elif self.do == "RELINK":
                relink(o)
            elif self.do == "CLEAR":
                free(o) if on(o) else t.attach(o, None)
            else:
                ensure(o) if not on(o) and precomp.up(o) else None
                show(o) if on(o) else None
            bad, good = why or bad, good + (not why)
        if bad:
            self.report({"WARNING"}, bad)
        now(s)
        t.redraw()
        return {"FINISHED"} if good else {"CANCELLED"}


_items = []


def _choices(self, context):
    """Calques, dossiers et os qui peuvent devenir parent"""
    from . import precomp
    L = [o for o in T().picked_layers(context)] if T() else []
    _items[:] = []
    for o in T().layers(context) if T() else ():
        if o in L or any(reaches(o, q) for q in L):
            continue
        _items.append((o.name, o.name, ""))
        if o.type == "ARMATURE" and not precomp.is_ctl(o):
            _items.extend((f"{o.name}\n{b.name}", f"{o.name} : {b.name}", "") for b in o.data.bones)
    return _items or [("", "Aucun autre calque", "")]


class AK_OT_parent_find(bpy.types.Operator):
    "Choisir un parent dans une liste, en tapant quelques lettres"
    bl_idname = "nemo_kit.parent_find"
    bl_label = "Choisir un parent"
    bl_options = {"INTERNAL"}
    bl_property = "who"
    do: StringProperty(default="ADD", options={"SKIP_SAVE"})
    who: EnumProperty(name="Parent", items=_choices)

    def invoke(self, context, event):
        context.window_manager.invoke_search_popup(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not self.who:
            return {"CANCELLED"}
        name, _s, bone = self.who.partition("\n")
        return bpy.ops.nemo_kit.parents("EXEC_DEFAULT", True, do=self.do, name=name, bone=bone)


class AK_MT_parents(bpy.types.Menu):
    bl_label = "Parents"

    def draw(self, context):
        from . import precomp
        l, o = self.layout, context.object
        if o is None:
            l.label(text="Choisir d'abord un calque", icon="INFO")
            return
        l.operator_context = "INVOKE_DEFAULT"
        many, one = on(o), precomp.up(o)
        for i in nums(o) if many else [1] if one else []:
            r = l.operator("nemo_kit.parents", text=f"Passer à « {label(o, i)} » ici", icon="RADIOBUT_ON" if value(o, i) > EPS else "RADIOBUT_OFF", translate=False)
            k = hook(o, i) if many else o
            r.do, r.name, r.bone = "PASS", k.parent.name if k.parent else "", k.parent_bone if k.parent_type == "BONE" else ""
        l.operator("nemo_kit.parents", text="Passer à un autre parent ici…", icon="FORWARD").do = "PASS"
        if many or one:
            l.operator("nemo_kit.parents", text="Lâcher ses parents ici", icon="UNLINKED").do = "NONE"
        l.prop(context.window_manager, "ak_mp_fade")
        l.separator()
        l.operator("nemo_kit.parents", text="Ajouter un parent…", icon="ADD").do = "ADD"
        if many:
            for i in nums(o):
                r = l.operator("nemo_kit.parents", text=f"Retirer « {label(o, i)} »", icon="REMOVE", translate=False)
                r.do, r.i = "REMOVE", i
        if many or one:
            l.operator("nemo_kit.parents", text="Aucun parent", icon="X").do = "CLEAR"
            l.separator()
            l.operator("nemo_kit.parents", text="Afficher les influences").do = "SHOW"
        if many:
            l.operator("nemo_kit.parents", text="Refaire les raccords").do = "RELINK"


# ---------------------------------------------------------------- panneau Propriétés
def draw(lay, context, o):
    """Une ligne par parent : chronomètre, nom, influence, ce qu'on en suit"""
    from . import precomp
    many = on(o)
    N = nums(o) if many else [1] if precomp.up(o) else []
    c = lay.column(align=True)
    h = c.row(align=True)
    h.label(text="Parents" if len(N) > 1 else "Parent")
    if not N:
        h.operator_context = "INVOKE_DEFAULT"
        h.operator("nemo_kit.parents", text="Ajouter…").do = "ADD"
        return
    h.prop(context.window_manager, "ak_mp_fade", text="Fondu")
    h.menu("AK_MT_parents", text="", icon="DOWNARROW_HLT")
    for i in N:
        r = c.row(align=True)
        keyed = many and bool(T().curves_for(o, path(i)))
        w = r.operator("nemo_kit.parent_watch", text="", icon="PREVIEW_RANGE", emboss=keyed, depress=keyed)
        w.i = i
        q = r.row(align=True)
        q.active = value(o, i) > EPS
        x = q.operator("nemo_kit.parents", text=label(o, i), translate=False)
        k = hook(o, i) if many else o
        x.do, x.name, x.bone = "PASS", k.parent.name if k.parent else "", k.parent_bone if k.parent_type == "BONE" else ""
        q = r.row(align=True)
        q.scale_x = .8
        q.prop(o, f"ak_influence_{i}", text="")
        v = flags(k) if many else ALL
        for bit, ico in ((POS, "CON_LOCLIKE"), (TURN, "CON_ROTLIKE"), (SIZE, "CON_SIZELIKE")):
            z = r.operator("nemo_kit.parents", text="", icon=ico, depress=bool(v & bit))
            z.do, z.i, z.bit = "CHANNEL", i, bit
        z = r.operator("nemo_kit.parents", text="", icon="X")
        z.do, z.i = "REMOVE", i
    r = c.row(align=True)
    r.operator_context = "INVOKE_DEFAULT"
    r.operator("nemo_kit.parents", text="Ajouter…", icon="ADD").do = "ADD"
    r.operator("nemo_kit.parents", text="Passer à… ici", icon="FORWARD").do = "PASS"


class AK_OT_parent_watch(bpy.types.Operator):
    "Chronomètre : anime l'influence de ce parent à partir d'ici, ou retire ses clés"
    bl_idname = "nemo_kit.parent_watch"
    bl_label = "Animer l'influence"
    bl_options = {"REGISTER", "UNDO"}
    i: IntProperty(default=1, options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.object is not None and bool(T()) and context.mode == "OBJECT"

    def execute(self, context):
        from .chrono import stopwatch
        o = context.object
        ensure(o)
        if self.i not in nums(o):
            return {"CANCELLED"}
        stopwatch(context, o, path(self.i))
        now()
        show(o)
        rest(o)
        T().redraw()
        return {"FINISHED"}


def set_value(o, i, v):
    """Change une influence, sans toucher à ses clés"""
    from . import exprs
    if not on(o):
        if abs(v - 100) < EPS or i != 1 or not o.parent:
            return
        ensure(o)
    if i in nums(o):
        o[f"{INF}{i}"] = float(exprs.nudge(o, path(i), None, v) if exprs.on(o, path(i)) else max(0.0, min(100.0, v)))
        o.update_tag()


def _field(i):
    def put(o, v):
        set_value(o, i, v)
        if on(o):
            units._key(o, path(i), None)
    return lambda o: value(o, i), put


# ---------------------------------------------------------------- tenir à jour
@bpy.app.handlers.persistent
def _watch(scene, *_a):
    try:
        if not _busy[0] and hasattr(scene, "objects") and FLAG in scene and scene == bpy.context.scene and not bpy.app.is_job_running("RENDER"):
            settle(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _moved(scene, *_a):
    if FLAG in scene and not _busy[0] and scene == bpy.context.scene and not bpy.app.is_job_running("RENDER"):
        for o in scene.objects:
            if on(o):
                _remember(o)


@bpy.app.handlers.persistent
def _before(*_a):
    """Avant un rendu ou un enregistrement"""
    s = bpy.context.scene
    if s is not None and FLAG in s:
        settle(s)
        sweep()


@bpy.app.handlers.persistent
def _loaded(*_a):
    _last.clear()


FIND = [("Multi Parent : ajouter un parent…", "Multi Parent, multiparent, parent, link, pick whip, plusieurs parents, parentage", "nemo_kit.parents", {"do": "ADD"}, 0),
        ("Multi Parent : passer à ce parent ici…", "Multi Parent, switch parent, animate parent, changer de parent, attraper, lâcher, parent animé, fondu", "nemo_kit.parents", {"do": "PASS"}, 0),
        ("Multi Parent : lâcher ses parents ici", "Multi Parent, unparent, no parent, aucun parent, détacher", "nemo_kit.parents", {"do": "NONE"}, 0),
        ("Multi Parent : afficher les influences", "Multi Parent, influence, weight, poids", "nemo_kit.parents", {"do": "SHOW"}, 0),
        ("Multi Parent : refaire les raccords", "Multi Parent, relink, jump, saut", "nemo_kit.parents", {"do": "RELINK"}, 0)]
classes = (AK_OT_parents, AK_OT_parent_find, AK_OT_parent_watch, AK_MT_parents)
HOOKS = (("depsgraph_update_post", _watch), ("frame_change_post", _moved), ("save_pre", _before), ("render_init", _before), ("load_post", _loaded))


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for i in range(1, MOST + 1):
        g, s = _field(i)
        setattr(bpy.types.Object, f"ak_influence_{i}", FloatProperty(name="Influence", description="Part de ce parent dans le mouvement du calque", get=g, set=s, min=0, max=100, precision=0, subtype="PERCENTAGE", options={"SKIP_SAVE"}))
    bpy.types.WindowManager.ak_mp_fade = IntProperty(name="Fondu du passage (images)", description="Durée du passage d'un parent à l'autre, en images. 0 : d'un coup", default=0, min=0, max=500)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    del bpy.types.WindowManager.ak_mp_fade
    for i in range(1, MOST + 1):
        delattr(bpy.types.Object, f"ak_influence_{i}")
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
