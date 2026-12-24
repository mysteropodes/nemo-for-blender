"""Shapper : la forme au repos, découpée en triangles, et les influences posées dessus. Un objet de travail la garde dans le projet, jamais dans la scène ;
les nœuds y lisent les influences. Les retouches au pinceau y sont rangées à part, en plus ou en moins de l'influence automatique."""
import zlib
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree
from . import rig_math as rm, rig_zone as rz
from .comp import PX

KEY = "ak_forme"
_known = {}                                             # objet de travail → ce qui se recalcule : points, triangles, arbre, distances


# ---------------------------------------------------------------- la forme au repos, en pixels de calque
def floats(data, name, n):
    v = np.empty(len(data) * n, np.float32)
    data.foreach_get(name, v)
    return v.reshape(-1, n)


def curve(o):
    """Côtés du tracé au repos. Tracé animé : la forme de sa première clé, à toutes les images"""
    from . import trace
    sh = trace.at(o, -1e9) if "ak_trace" in o else None
    if sh:
        Q = [(bool(s[0]), np.array([p[1:7] for p in s[1:]], float).reshape(-1, 3, 2)) for s in sh]
    else:
        Q = [(sp.use_cyclic_u, np.stack([floats(sp.bezier_points, n, 3)[:, :2] for n in ("co", "handle_left", "handle_right")], 1).astype(float)) for sp in o.data.splines if sp.type == "BEZIER"]
    size, out = max((np.ptp(np.concatenate([p[:, 0] for _c, p in Q]), axis=0).max() if Q else 0) / 200, 1e-6), []
    for closed, p in Q:
        a, b = (p, np.roll(p, -1, 0)) if closed else (p[:-1], p[1:])
        if not len(a):
            continue
        far = lambda u, v: np.linalg.norm(u - v, axis=1)
        grip = far(a[:, 2], a[:, 0]) + far(b[:, 1], b[:, 0])
        n = np.where(grip < 1e-6, 1, np.clip(np.ceil((far(a[:, 0], b[:, 0]) + grip) / size), 1, 16)).astype(int)
        i = np.repeat(np.arange(len(a)), n)             # assez de morceaux pour la courbure, pas plus
        t = ((np.arange(len(i)) - (np.cumsum(n) - n)[i]) / n[i])[:, None]
        c = (1 - t) ** 3 * a[i, 0] + 3 * (1 - t) ** 2 * t * a[i, 2] + 3 * (1 - t) * t * t * b[i, 1] + t ** 3 * b[i, 0]
        out.append((closed, (c if closed else np.concatenate([c, b[-1:, 0]])) * PX))
    return out


def drawn(o):
    """Tous les dessins d'un calque : (traits, aplats)"""
    from . import bucket, paint, traits_points
    S, F = [], []
    for lay in o.data.layers:
        for f in lay.frames if not lay.hide else ():
            dr = f.drawing
            if not len(dr.strokes):
                continue
            P, R = traits_points.places(dr)[:, :2].astype(float) * PX, dr.attributes.get("radius")
            R = floats(R.data, "value", 1)[:, 0] * PX if R else np.ones(len(P))
            m, cyc = bucket.column(dr, "material_index"), bucket.column(dr, "cyclic")
            for k, (a, b) in enumerate(traits_points.ranges(dr)):
                if b > a:
                    F.append(P[a:b]) if m[k] == paint.FILL else S.append((P[a:b], bool(cyc[k]), float(np.median(R[a:b]))))
    return S, F


def mesh_of(o):
    """(points en pixels, côtés du bord) de la surface d'un texte ou d'une forme pleine, sans ses effets"""
    me = o.to_mesh()
    try:
        P, E = floats(me.vertices, "co", 3)[:, :2].astype(float) * PX, np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("edge_index", E)
        L = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get("vertices", L)
        return P, L.reshape(-1, 2)[np.bincount(E, minlength=len(me.edges)) == 1]
    finally:
        o.to_mesh_clear()


def picture(o, lo, hi):
    """Cases où l'image se voit, ou None si elle est pleine"""
    from .fx_noeuds import image_node
    n = image_node(o)
    im = n.image if n else None
    if im is None or im.channels != 4 or im.source in {"MOVIE", "SEQUENCE"} or im.depth in {8, 24, 48, 96}:
        return None
    w, h = im.size
    if not w * h or w * h > 7e7:
        return None
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a[3::4].reshape(h, w)
    k = 72 / max(w, h)
    x, y = (np.unique(np.linspace(0, s, max(2, round(s * k)) + 1).astype(int)) for s in (w, h))
    a = np.add.reduceat(np.add.reduceat(a, y[:-1], 0), x[:-1], 1) / (np.diff(y)[:, None] * np.diff(x))
    if a.min() > .3 or a.max() < .3:
        return None
    s = (hi - lo) / a.shape[::-1]
    return a > .3, lo[0], lo[1], s[0], s[1]


def outline(o):
    """→ (empreinte de la forme, fonction qui la découpe d'après les pins)"""
    crc = lambda *A: zlib.crc32(b"".join(np.asarray(a, np.float32).tobytes() for a in A))
    if o.type == "GREASEPENCIL" or o.type == "CURVE":
        S, F = drawn(o) if o.type == "GREASEPENCIL" else ([], [])
        if o.type == "CURVE":
            Q = curve(o)
            if Q and all(c for c, _p in Q):
                A, B = np.concatenate([p for _c, p in Q]), np.concatenate([np.roll(p, -1, 0) for _c, p in Q])
                return crc(A, B), lambda R: rz.cut(A, B, R)
            S, F = [(p, c, 0.0) for c, p in Q], [p for c, p in Q if c]
        if not S and not F:
            return 0, lambda R: None
        return crc(*(s[0] for s in S), [s[2] for s in S], *F), lambda R: rz.cells(*rz.silhouette(S, F, max([s[2] for s in S], default=0)))
    P, E = mesh_of(o)
    if not len(E):
        return 0, lambda R: None
    n = crc(P, E)
    if o.type == "MESH":
        from .fx_noeuds import image_node
        q = image_node(o)
        n = zlib.crc32(repr((n, q.image.name, q.image.filepath, tuple(q.image.size)) if q else n).encode())

    def make(R):
        g = picture(o, P.min(0), P.max(0)) if o.type == "MESH" and len(E) == 4 else None
        return rz.cells(*g) if g else rz.cut(P[E[:, 0]], P[E[:, 1]], R)
    return n, make


# ---------------------------------------------------------------- l'objet de travail
def cage(o):
    x = o.get(KEY)
    return x if isinstance(x, bpy.types.Object) and x.data else None


def painted(o):
    x = cage(o)
    return x is not None and any(a.name.startswith("ak_d") for a in x.data.attributes)


def drop(o):
    x = cage(o)
    if KEY in o:
        del o[KEY]
    if x and x.get("ak_pour") == o.name:
        me = x.data
        bpy.data.objects.remove(x)
        if not me.users:
            bpy.data.meshes.remove(me)


def known(x):
    """Points, triangles et arbre de recherche de l'objet de travail"""
    q = _known.get(x.name)
    if q is None or q["sig"] != x["ak_sig"] or len(q["V"]) != len(x.data.vertices):
        me = x.data
        F = np.empty(len(me.polygons) * 3, np.int32)
        me.polygons.foreach_get("vertices", F)
        V = floats(me.vertices, "co", 3).astype(float) * PX
        q = _known[x.name] = {"sig": x["ak_sig"], "V": V[:, :2], "F": F.reshape(-1, 3), "tree": BVHTree.FromPolygons(V.tolist(), F.reshape(-1, 3).tolist())}
    return q


def store(me, name, v):
    """Range une valeur par point ; créer un attribut périme les autres, on le reprend donc par son nom"""
    v = np.asarray(v, np.float32)
    kind, field = ("FLOAT", "value") if v.ndim == 1 else ("FLOAT_VECTOR", "vector")
    if name not in me.attributes:
        me.attributes.new(name, kind, "POINT")
    me.attributes[name].data.foreach_set(field, v.ravel())


def fetch(me, name, n=1):
    a = me.attributes.get(name)
    v = floats(a.data, "value" if n == 1 else "vector", n) if a else np.zeros((len(me.vertices), n), np.float32)
    return v[:, 0] if n == 1 else v


def spot(x, P):
    """Pour chaque point P (pixels) : les trois points du triangle le plus proche, et leurs parts"""
    q = known(x)
    I, S = np.zeros((len(P), 3), int), np.zeros((len(P), 3))
    find, V, F = q["tree"].find_nearest, q["V"], q["F"]
    N = [find((p[0], p[1], 0)) for p in np.asarray(P, float).tolist()]
    I[:] = F[[n[2] or 0 for n in N]]
    H = np.array([n[0][:2] if n[0] else V[0] for n in N]).reshape(-1, 2)
    a, b, c = (V[I[:, i]] for i in range(3))
    cr = lambda u, v: u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    d = cr(b - a, c - a)
    S[:, 1], S[:, 2] = cr(H - a, c - a) / d, cr(b - a, H - a) / d
    S[:, 0] = 1 - S[:, 1] - S[:, 2]
    return I, S


def read(x, P, n):
    """Influences aux points P : points × pins"""
    I, S = spot(x, P)
    W = np.stack([fetch(x.data, f"ak_w{k}", 3)[:, 0] for k in range(n)], 1).astype(float)
    return (W[I] * S[..., None]).sum(1)


def centre(x, P):
    """Point de l'os autour duquel tourne chaque point P, et ce qu'il peut regonfler"""
    I, S = spot(x, P)
    return (fetch(x.data, "ak_c", 3)[I] * S[..., None]).sum(1)


def ensure(o, L, force=False):
    """L'objet de travail à jour, ou None quand la distance droite suffit, ou que la forme ne se découpe pas"""
    x = cage(o)
    if x and x.get("ak_pour") != o.name:                # calque copié ou renommé
        y = bpy.data.objects.get(x.get("ak_pour", ""))
        if y is not None and y.get(KEY) == x:
            x = o[KEY] = x.copy()
            x.data = x.data.copy()
        x["ak_pour"] = o.name
    if not L or o.ak_rig.zone == "LINE" and not painted(o) and not force:
        drop(o)
        return None
    try:
        R = rest(L)
        n, make = outline(o)
        sig = f"{n} {zlib.crc32(R.tobytes())}"
        if x is None or x.get("ak_sig") != sig:
            got = make(R)
            if got is None:
                if x is None:
                    return None
            else:
                x = renew(o, x, *got, L, sig)
    except (ValueError, IndexError, MemoryError, RuntimeError):
        import traceback
        traceback.print_exc()                           # la console seulement : le calque garde ses influences en ligne droite
        if x is None:
            return None
    if force:                                           # ouverte à la peinture, même si rien n'est encore peint
        retouch(o, L, x, auto(o, L, x))
    weigh(o, L, x)
    return x


def glimpse(o, L):
    """Découpe et influences d'un calque réglé sur « Distance », pour les montrer sans rien ranger dans le projet"""
    R, ch = rest(L), chains(L)
    q, sig = _known.get(o.name + "\n"), (R.tobytes(), ch, o.ak_rig.stiff)
    if q is None or q["sig"] != sig:
        got = outline(o)[1](R) or (np.zeros((0, 2)), np.zeros((0, 3), int))
        q = _known[o.name + "\n"] = {"sig": sig, "all": (*got, rm.weights(got[0], R, ch, o.ak_rig.stiff))}
    return q["all"]


def renew(o, x, V, F, L, sig):
    """Nouvelle découpe. Les retouches au pinceau passent de l'ancienne à la nouvelle"""
    me = bpy.data.meshes.new(f"Forme – {o.name}")
    me.from_pydata([(*v, 0) for v in (V / PX).tolist()], [], F.tolist())
    now = {str(c[AT]): list(c["ak_rest"][:2]) for c in L}
    if x is None:
        x = bpy.data.objects.new(me.name, me)
        o[KEY], x["ak_pour"] = x, o.name
    else:
        old, was = x.data, {k: list(v) for k, v in x.get("ak_repos", {}).items()}
        keep = [a.name for a in old.attributes if a.name.startswith("ak_d")]
        if keep:
            d = np.array([np.subtract(now[k], was[k]) for k in now if k in was]).reshape(-1, 2)
            d = d[0] if len(d) and np.abs(d - d[0]).max() < 1e-4 else np.zeros(2)      # ancrage déplacé : tout a glissé ensemble
            I, S = spot(x, V - d * PX)
            for n in keep:
                store(me, n, (fetch(old, n)[I] * S).sum(1))
        x.data = me
        if not old.users:
            bpy.data.meshes.remove(old)
    x["ak_sig"], x["ak_repos"] = sig, now
    return x


def auto(o, L, x):
    """Influences automatiques en chaque point de la découpe"""
    q, R, ch = known(x), rest(L), chains(L)
    if o.ak_rig.zone == "LINE":
        return rm.weights(q["V"], R, ch, o.ak_rig.stiff)
    if q.get("ch") != ch:
        q["near"], q["ch"] = rz.measure(q["V"], q["F"], R, ch), ch
    return rz.weigh(q["near"], q["V"], q["F"], ch, o.ak_rig.stiff)


def whole(W):
    """Ramène chaque point à une influence totale de 1"""
    W = np.maximum(W, 0)
    return W / np.maximum(W.sum(1, keepdims=True), 1e-9)


def weigh(o, L, x=None, W=None):
    """Range les influences, retouches comprises. W : celles que le pinceau vient de poser"""
    x = x or cage(o)
    if x is None:
        return
    me, q, ids = x.data, known(x), [c[AT] for c in L]
    if W is None:
        W = auto(o, L, x)
        D = np.stack([fetch(me, f"ak_d{i}") for i in ids], 1)
        if D.any():
            W = whole(W + D)
    G, ch = rz.slopes(q["V"], q["F"], W), chains(L)
    for k in range(len(L)):
        store(me, f"ak_w{k}", np.concatenate([W[:, k:k + 1], G[:, k]], 1))
    share = np.stack([W[:, [k for k, c in enumerate(ch) if c == n]].sum(1) for n in sorted(set(ch))], 1)
    C, T = rz.axis(q["V"], rest(L), ch, share)
    store(me, "ak_c", C)
    store(me, "ak_t", T)
    for n in [a.name for a in me.attributes if a.name[:4] == "ak_w" and int(a.name[4:]) >= len(L) or a.name[:4] == "ak_d" and int(a.name[4:]) not in ids]:
        me.attributes.remove(me.attributes[n])
    me.update()
    x.update_tag()
    o.update_tag()


def retouch(o, L, x, W):
    """Garde ce que le pinceau a changé, en écart à l'influence automatique"""
    D = W - auto(o, L, x)
    for k, c in enumerate(L):
        store(x.data, f"ak_d{c[AT]}", D[:, k])


def plain(o):
    """Oublie les retouches au pinceau, et relit la forme"""
    x = cage(o)
    for n in [a.name for a in x.data.attributes if a.name.startswith("ak_d")] if x else ():
        x.data.attributes.remove(x.data.attributes[n])
    if x:
        x["ak_sig"] = ""                                # et relit une image repeinte


# ---------------------------------------------------------------- veille
_touched = set()


def seen(deps):
    """Une forme retouchée : à relire dès que le geste est fini"""
    for u in deps.updates:
        if u.is_updated_geometry and isinstance(u.id, bpy.types.Object) and KEY in u.id:
            _touched.add(u.id.name)


def stale(o):
    """La forme au repos a-t-elle changé ? Jamais pendant un geste ni la lecture"""
    from .reperes import gesture
    if o.name not in _touched or gesture() or any(w.screen.is_animation_playing for w in bpy.context.window_manager.windows):
        return False
    _touched.discard(o.name)
    x = cage(o)
    return x is not None and str(outline(o)[0]) != x.get("ak_sig", "").split(" ")[0]


MOD, AT, WHO = "Shapper", "ak_os", "ak_rig_de"


def chains(L):
    return [int(c.get("ak_chaine", 1)) for c in L]


def rest(L):
    return np.array([[c["ak_rest"][0], c["ak_rest"][1]] for c in L], float).reshape(-1, 2) * PX
