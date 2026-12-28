"""Courbes et images clés : les lire, les décaler, changer leur forme, les copier."""
import bpy
from . import decor_marques, decor_objets, physique_notes, tl_data
from .caches import face, family, forms, owner
from .reperes import T, gesture
from .tl_data import OPACITY, ROW_BONE, ROW_BONES

BY_FRAME = .5                                           # deux clés à moins d'une demi-image sont à la même image


# ---------------------------------------------------------------- les courbes
def _bags(block):
    """Les paquets de courbes de ce bloc : son action peut en porter d'autres, pour d'autres blocs"""
    ad = getattr(block, "animation_data", None)
    act = ad.action if ad else None
    if act is None or ad.action_slot is None:
        return []
    return [b for lay in act.layers for s in lay.strips if s.type == "KEYFRAME" for b in (s.channelbag(ad.action_slot),) if b]


def curves_of(block):
    return [fc for b in _bags(block) for fc in b.fcurves]


def blocks(o):
    """Le calque et ce qui le peint : l'objet, ses données, ses matières et leurs nœuds. D'un objet 3D, la timeline ne montre ni les formes ni les matières"""
    if decor_marques.ailleurs(o):
        return [o] + [o.data] * (o.type in decor_objets.SIENNES)
    out = [o]
    if o.data is not None:
        out.append(o.data)
    for s in o.material_slots:
        if s.material:
            out.append(s.material)
            if s.material.node_tree:
                out.append(s.material.node_tree)
    return out


def all_curves(objs):
    """Une courbe partagée par deux calques ne sort qu'une fois"""
    seen, out = set(), []
    for o in family(objs):                              # les clés de ses masques bougent avec lui
        for b in blocks(o):
            if getattr(b, "animation_data", None) is None or b.as_pointer() in seen:
                continue
            seen.add(b.as_pointer())
            for fc in curves_of(b) if not decor_marques.ailleurs(o) else decor_objets.vues(o):
                k = fc.as_pointer()
                if k not in seen:
                    seen.add(k)
                    out.append(fc)
    return out


def curves_for(o, p=None, ci=None):
    if p is None:
        return T().all_curves([o])
    if p == ROW_BONES:
        return [fc for fc in curves_of(o) if fc.data_path.startswith("pose.bones")]
    if p.startswith(ROW_BONE):
        name = p[len(ROW_BONE):]
        return [fc for fc in curves_of(o) if (tl_data.bone_of(fc.data_path) or ("",))[0] == name]
    b, q = decor_objets.porte(o, p)
    return [fc for fc in curves_of(b) if fc.data_path == q and ci in (None, fc.array_index)]


def drop_curve(block, fc):
    for b in _bags(block):
        if any(q == fc for q in b.fcurves):
            b.fcurves.remove(fc)
            return True
    return False


def drop_empty(block):
    """Une courbe sans clé tiendrait la propriété à 0"""
    for b in _bags(block):
        for fc in [fc for fc in b.fcurves if not len(fc.keyframe_points)]:
            b.fcurves.remove(fc)


# ---------------------------------------------------------------- lire les clés
def key_marks(o, path=None, ci=None):
    """[(image, choisie ?)] dans l'ordre du temps ; X et Y à la même image ne font qu'une marque"""
    out = {}
    for fc in T().curves_for(o, path, ci):
        for k in fc.keyframe_points:
            f = round(k.co.x, 3)
            out[f] = out.get(f, False) or k.select_control_point
    return sorted(out.items())


def _side(k, handle):
    """Forme d'un côté : k décide du trajet, handle est la poignée de la clé regardée"""
    if k.interpolation == "CONSTANT":
        return "HOLD"
    if k.interpolation == "LINEAR":
        return "LINEAR"
    if k.interpolation == "BEZIER":
        return "AUTO" if handle.startswith("AUTO") else "LINEAR" if handle == "VECTOR" else "EASE"
    return "EASE"


def key_shapes(o, path=None, ci=None):
    """{image: (choisie ?, forme à gauche, forme à droite)}"""
    out = {}
    for fc in T().curves_for(o, path, ci):
        K = sorted(fc.keyframe_points, key=lambda k: k.co.x)
        for n, k in enumerate(K):
            f, right = round(k.co.x, 3), _side(k, k.handle_right_type)
            left = _side(K[n - 1], k.handle_left_type) if n else right
            if n and n == len(K) - 1 and right != "HOLD":
                right = left
            was = out.get(f)
            out[f] = (was[0] or k.select_control_point, was[1], was[2]) if was else (k.select_control_point, left, right)
    return out


def around(fc, k):
    """Clé d'avant et clé d'après dans le temps : pendant un geste, la liste de Blender n'est plus triée"""
    x, prev, nxt = k.co.x, None, None
    for q in fc.keyframe_points:
        if q.co.x < x - 1e-4 and (prev is None or q.co.x > prev.co.x):
            prev = q
        elif q.co.x > x + 1e-4 and (nxt is None or q.co.x < nxt.co.x):
            nxt = q
    return prev, nxt


def is_key_picked(o, f, p=None, ci=None):
    return any(k.select_control_point and abs(k.co.x - f) < BY_FRAME for fc in T().curves_for(o, p, ci) for k in fc.keyframe_points)


def picked_keys_by_layer(context):
    """[(calque, courbe, clé)], toujours dans le même ordre : la copie, les étiquettes et les tangentes se répondent par leur place"""
    seen, out = set(), []
    for o in (x for o in decor_objets.porteurs(context) for x in (*forms(o), o)):      # la clé d'un masque est à lui, pas à son calque
        for fc in T().all_curves([o]):
            if fc.as_pointer() not in seen:
                seen.add(fc.as_pointer())
                out += [(o, fc, k) for k in fc.keyframe_points if k.select_control_point]
    return out


def picked_keys(context):
    return [q[1:] for q in picked_keys_by_layer(context)]


def pick_key(k, on=True):
    k.select_control_point = k.select_left_handle = k.select_right_handle = on


def drop_keys(context):
    for fc in T().all_curves(decor_objets.porteurs(context)):
        for k in fc.keyframe_points:
            if k.select_control_point or k.select_left_handle or k.select_right_handle:
                pick_key(k, False)


def aimed(context, objs):
    """Les clés choisies ; aucune : toutes celles de ces calques"""
    objs = list(objs)
    every = [(fc, k) for fc in T().all_curves(objs) for k in fc.keyframe_points]
    return [q for q in every if q[1].select_control_point] or every


def owners(context):
    """Calques visés par une commande de clés : ceux des clés choisies, même s'ils ne sont pas choisis eux-mêmes"""
    return list(dict.fromkeys(o for o, _fc, _k in picked_keys_by_layer(context))) or decor_objets.choisis(context)


def update(fcs):
    for fc in {fc.as_pointer(): fc for fc in fcs}.values():
        fc.update()


# ---------------------------------------------------------------- décaler
def shift(k, d):
    a, b = k.handle_left.x, k.handle_right.x
    k.co.x += d
    k.handle_left.x, k.handle_right.x = a + d, b + d


def move_keys(objs, delta):
    if not delta:
        return
    objs = list(objs)
    for o in objs:
        physique_notes.revise(o, (lambda f: f + delta, 1.0))
    for fc in T().all_curves(objs):
        for k in fc.keyframe_points:
            shift(k, delta)
        if not gesture():                               # trier des clés qu'un geste tient les mélangerait
            fc.update()


# ---------------------------------------------------------------- la forme
def _bend(fc, seg, far, side):
    """Le tronçon qui part de seg devient une courbe ; l'autre bout, far, reste droit s'il l'était"""
    if seg.interpolation == "LINEAR" and far is not None:
        setattr(far, f"handle_{side}_type", "VECTOR")
    seg.interpolation = "BEZIER"


def ease(fc, k, side, infl):
    """Vitesse nulle à la clé : poignée à plat, longue d'une part de l'intervalle voisin"""
    prev, nxt = around(fc, k)
    left = side == "IN"
    near = prev if left else nxt
    if left and prev is not None:
        if prev.interpolation == "CONSTANT":            # l'image reste figée jusqu'à la clé : rien à adoucir de ce côté
            return
        _bend(fc, prev, prev, "right")
    elif not left:
        _bend(fc, k, nxt, "left")
    gap = abs(k.co.x - near.co.x) if near is not None else 10.0
    for s in ("left", "right"):                         # des poignées alignées tourneraient ensemble
        if getattr(k, f"handle_{s}_type") == "ALIGNED":
            setattr(k, f"handle_{s}_type", "FREE")
    s = "left" if left else "right"
    setattr(k, f"handle_{s}_type", "FREE")
    setattr(k, f"handle_{s}", (k.co.x + (-1 if left else 1) * gap * infl / 100, k.co.y))


def smooth(objs, mode="BOTH", infl_in=33.33, infl_out=33.33):
    """Lissage de vitesse. Rend le nombre de clés touchées"""
    K = aimed(bpy.context, objs)
    if mode != "IN":
        for fc, k in K:
            ease(fc, k, "OUT", infl_out)
    if mode != "OUT":
        for fc, k in K:
            ease(fc, k, "IN", infl_in)
    update(fc for fc, _k in K)
    return len(K)


HANDLES = {"AUTO": "AUTO_CLAMPED", "CONT": "ALIGNED", "BEZIER": "FREE"}


def set_shape(pairs, kind):
    pairs = list(pairs)
    if kind == "TOGGLE_HOLD":
        kind = "AUTO" if pairs and all(k.interpolation == "CONSTANT" for _f, k in pairs) else "HOLD"
    for fc, k in pairs:
        if kind == "HOLD":
            k.interpolation = "CONSTANT"
            continue
        prev, nxt = around(fc, k)
        if kind == "LINEAR":                            # droit des deux côtés : le trajet qui arrive dépend de la clé d'avant
            k.interpolation = "LINEAR"
            if prev is not None and prev.interpolation != "CONSTANT":
                prev.interpolation = "LINEAR"
            continue
        _bend(fc, k, nxt, "left")
        if prev is not None and prev.interpolation != "CONSTANT":
            _bend(fc, prev, prev, "right")
        k.handle_left_type = k.handle_right_type = HANDLES[kind]
    update(fc for fc, _k in pairs)
    return len(pairs)


def flip_shape(pairs):
    pairs = list(pairs)
    if pairs:
        T().set_shape(pairs, "AUTO" if all(k.interpolation == "LINEAR" for _f, k in pairs) else "LINEAR")


# ---------------------------------------------------------------- retirer
def erase(context, keys):
    """keys : [(calque, courbe, clé)]. Rend le nombre d'instants effacés"""
    gone, C = set(), {}
    for o, fc, k in keys:
        gone.add((o.name, fc.data_path, round(k.co.x, 3)))
        C[fc.as_pointer()] = fc
    owner = {o.name: o for o, _fc, _k in keys}
    for fc in C.values():
        for i in reversed([i for i, k in enumerate(fc.keyframe_points) if k.select_control_point]):
            fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
        fc.update()
    for o in owner.values():
        for b in blocks(o):
            drop_empty(b)
        decor_marques.rafraichit(o)
    return len(gone)


# ---------------------------------------------------------------- copier, coller
SAME = ("interpolation", "easing", "back", "amplitude", "period", "type", "handle_left_type", "handle_right_type")


def _home(o, fc):
    """Où vit cette courbe : 0 l'objet, 1 ses données, puis ses matières et leurs nœuds"""
    p = fc.as_pointer()
    return next((n for n, b in enumerate(blocks(o)) if any(q.as_pointer() == p for q in curves_of(b))), 0)


def copy(context):
    """Remplit le presse-papiers de clés ; rend leur nombre"""
    K, clip, homes = picked_keys_by_layer(context), T().key_clipboard, {}
    clip.clear()
    first = min((k.co.x for _o, _fc, k in K), default=0)
    for o, fc, k in K:
        home = homes.setdefault((o, fc.as_pointer()), None)
        if home is None:
            home = homes[o, fc.as_pointer()] = _home(o, fc)
        clip.append({"obj": o.name, "path": fc.data_path, "index": fc.array_index, "home": home, "dt": k.co.x - first, "y": k.co.y,
                     "left": tuple(k.handle_left - k.co), "right": tuple(k.handle_right - k.co), "same": {n: getattr(k, n) for n in SAME}})
    return len(K)


def _curve(block, path, index, frame):
    """La courbe où coller, créée au besoin ; None si la propriété n'existe pas ici"""
    find = lambda: next((fc for fc in curves_of(block) if fc.data_path == path and fc.array_index == index), None)
    fc = find()
    if fc is None:
        try:
            v = block.path_resolve(path)
            block.keyframe_insert(path, index=index if tl_data.many(v) else -1, frame=frame)
        except (ValueError, TypeError, RuntimeError):
            return None
        fc = find()
        if fc is not None:
            while len(fc.keyframe_points):              # la clé posée ne servait qu'à créer la courbe
                fc.keyframe_points.remove(fc.keyframe_points[0], fast=True)
    return fc


def paste(context):
    """Colle à la tête de lecture ; rend le nombre de clés posées. Les clés d'un seul calque vont sur les calques choisis"""
    t, sc = T(), context.scene
    clip, picked, done = t.key_clipboard, decor_objets.choisis(context), {}
    alone = len({c["obj"] for c in clip}) == 1 and picked
    n = 0
    t.drop_keys(context)
    fresh = []
    for c in clip:
        q = decor_objets.trouve(sc, c["obj"])
        L = picked if alone else [q] if q else []
        for o in L if q is None or q == owner(q) else [face(o) for o in L if face(o)]:         # les clés d'un masque vont sur le masque choisi
            if c["path"] == OPACITY and OPACITY[2:-2] not in o:
                if o.type not in tl_data.SOLID and "ak_ctl" not in o:
                    continue
                t.prepare_opacity(o)
            B = blocks(o)
            if c["home"] >= len(B):
                continue
            now = t.here(context, o, c["path"])          # au temps du calque
            key = o.name, c["home"], c["path"], c["index"]
            if key not in done:
                done[key] = _curve(B[c["home"]], c["path"], c["index"], now)
            fc = done[key]
            if fc is None:
                continue
            x = now + c["dt"]
            k = fc.keyframe_points.insert(x, c["y"], options={"FAST"})
            for name, v in c["same"].items():
                setattr(k, name, v)
            k.handle_left = x + c["left"][0], c["y"] + c["left"][1]
            k.handle_right = x + c["right"][0], c["y"] + c["right"][1]
            fresh.append((fc, x))
            n += 1
    for fc in {fc.as_pointer(): fc for fc, _x in fresh}.values():
        X = {round(x, 2) for f, x in fresh if f == fc}
        for k in fc.keyframe_points:
            if round(k.co.x, 2) in X:
                pick_key(k)
        fc.update()
    return n


def copy_keys(self, context):
    n = copy(context)
    if not n:
        self.report({"WARNING"}, "Aucune clé choisie")
        return {"CANCELLED"}
    self.report({"INFO"}, f"{n} clé{'s' * (n > 1)} copiée{'s' * (n > 1)}")
    return {"FINISHED"}


def paste_keys(self, context):
    if not T().key_clipboard:
        self.report({"WARNING"}, "Aucune clé copiée")
        return {"CANCELLED"}
    n = paste(context)
    T().redraw()
    if not n:
        self.report({"WARNING"}, "Aucun calque ne peut recevoir ces clés")
        return {"CANCELLED"}
    self.report({"INFO"}, f"{n} clé{'s' * (n > 1)} collée{'s' * (n > 1)}")
    return {"FINISHED"}
