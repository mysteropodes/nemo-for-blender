"""Le temps d'un dossier : ce que son contenu en reçoit. La copie de chaque courbe lue au temps du dossier, et les nœuds qui lisent l'horloge"""
import bpy
from .reperes import T
from .temps_lecture import CASE, GP, KEY, NOW, _driver, _var, ghost


# ---------------------------------------------------------------- les courbes du contenu
def _pack(fc):
    """Tout ce qui fait la forme d'une courbe, pour savoir si la copie est à jour"""
    import numpy as np
    P = fc.keyframe_points
    n, out = len(P), [fc.extrapolation]
    for name, w, kind in (("co", 2, np.float32), ("handle_left", 2, np.float32), ("handle_right", 2, np.float32), ("interpolation", 1, np.int32), ("easing", 1, np.int32), ("amplitude", 1, np.float32), ("back", 1, np.float32), ("period", 1, np.float32)):
        a = np.empty(n * w, kind)
        P.foreach_get(name, a)
        out.append(a)
    out.append([(m.type, m.mute or m.name.startswith("AK net"), [(p.identifier, tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v) for p in m.bl_rna.properties if not p.is_readonly and p.type != "COLLECTION" and p.identifier not in {"name", "show_expanded", "active"} for v in [getattr(m, p.identifier)]],
                 [(q.frame, q.min, q.max) for q in m.control_points] if m.type == "ENVELOPE" else 0) for m in fc.modifiers])
    return out


def _same(a, b):
    import numpy as np
    return a[0] == b[0] and a[-1] == b[-1] and all(np.array_equal(x, y) for x, y in zip(a[1:-1], b[1:-1]))


def _copy(fc, d, s):
    P = d.keyframe_points
    n = len(fc.keyframe_points)
    if len(P) != n:
        P.clear()
        P.add(n)
    for q in P:
        q.handle_left_type = q.handle_right_type = "FREE"
    for name, v in zip(("co", "handle_left", "handle_right", "interpolation", "easing", "amplitude", "back", "period"), s[1:-1]):
        P.foreach_set(name, v)
    d.extrapolation = s[0]
    for m in list(d.modifiers):
        d.modifiers.remove(m)
    for (kind, mute, props, pts), src in zip(s[-1], fc.modifiers):
        m = d.modifiers.new(kind)
        for _pass in (0, 1):                            # des bornes se gênent l'une l'autre : deux passages
            for name, v in props:
                try:
                    setattr(m, name, v)
                except (AttributeError, TypeError, ValueError):
                    pass
        for p in pts or ():
            q = m.control_points.add(p[0])
            q.min, q.max = p[1], p[2]
        m.name, m.mute = src.name, mute                 # le flou de mouvement et les paliers retrouvent les leurs par le nom
    d.update()


def _shade(who, k):
    """Pose, met à jour ou retire les pilotes d'un objet, d'une matière, d'un dessin… → vrai si quelque chose a changé"""
    ad = who.animation_data
    if ad is None:
        return False
    done, mine, other = False, {}, set()
    for d in ad.drivers:
        if ghost(d):
            mine[d.data_path, d.array_index] = d
        else:
            other.add((d.data_path, d.array_index))
    want = {} if k is None else {(fc.data_path, fc.array_index): fc for fc in T().curves_of(who) if not fc.mute and (fc.data_path, fc.array_index) not in other and "image_user" not in fc.data_path}
    dead = [d for q, d in mine.items() if q not in want]
    for d in dead:
        ad.drivers.remove(d)
        done = True
    for q, fc in want.items():
        d, s = mine.get(q), _pack(fc)
        if d is None:
            try:
                d = _driver(who, *q) if _array(who, q[0]) else _driver(who, q[0])
            except (TypeError, RuntimeError):           # la propriété n'existe plus : la clé ne sert à rien
                continue
            d.driver.type, d.driver.expression = "SUM", "frame"     # le mot « frame » ne compte pas pour une somme : il dit aux autres modules que ce n'est pas un lien
            _var(d.driver, NOW, k, f'["{NOW}"]')
        elif d.driver.variables[0].targets[0].id != k:
            d.driver.variables[0].targets[0].id = k
        elif _same(s, _pack(d)):
            continue
        _copy(fc, d, s)
        done = True
    # les pilotes qui lisent déjà l'image courante (expressions, trajectoires, grain) la lisent dans le dossier
    for d in ad.drivers:
        if not ghost(d) and "frame" in d.driver.expression and "image_user" not in d.data_path and "<=frame" not in d.driver.expression.replace(" ", ""):
            done |= _frame(d, k, NOW)
    if done and isinstance(who, bpy.types.ID):
        who.update_tag()
    return done


def _array(who, path):
    try:
        v = who.path_resolve(path)
    except ValueError:
        return False
    return hasattr(v, "__len__") and not isinstance(v, (str, bytes))


def _frame(d, k, name):
    """Une variable nommée « frame » passe avant l'image de la compo"""
    v = next((v for v in d.driver.variables if v.name == "frame"), None)
    if k is None:
        if v is None:
            return False
        d.driver.variables.remove(v)
        d.driver.expression = d.driver.expression       # Blender relit la formule
        return True
    if v is not None:
        if v.targets[0].id == k:
            return False
        v.targets[0].id = k
        return True
    _var(d.driver, "frame", k, f'["{name}"]')
    d.driver.expression = d.driver.expression
    return True


def _trees(nt, seen):
    """Une matière et les groupes qu'elle contient"""
    if nt is None or nt in seen:
        return
    seen.add(nt)
    yield nt
    for n in nt.nodes:
        if n.type == "GROUP":
            yield from _trees(n.node_tree, seen)


def _mats(o):
    """Les matières du calque, et celles que ses effets lui donnent"""
    out = [s.material for s in o.material_slots if s.material] if hasattr(o, "material_slots") else []
    for m in o.modifiers:
        if m.type == "NODES" and m.node_group:
            for it in m.node_group.interface.items_tree:
                if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.socket_type == "NodeSocketMaterial":
                    x = getattr(m.properties.inputs, it.identifier, None)
                    if x is not None and x.value and x.value not in out:
                        out.append(x.value)
    return out


def _moves(x):
    ad = getattr(x, "animation_data", None)
    return bool(ad and (ad.action or any("frame" in d.driver.expression for d in ad.drivers)))


def animated(x):
    ad = getattr(x, "animation_data", None)
    return bool(ad and ad.action)


def _apart(o, x):
    """Le même dessin ou la même matière sert aussi hors du dossier : chacun son temps, donc chacun la sienne"""
    n = x.copy()
    for a, b in ((x, n), (getattr(x, "node_tree", None), getattr(n, "node_tree", None))):
        if a is not None and a.animation_data and a.animation_data.action and b.animation_data and "ak_cp_de" not in o:     # un reflet garde les clés de son origine
            s = a.animation_data.action_slot
            b.animation_data.action = a.animation_data.action.copy()
            if s and b.animation_data.action_slot is None:
                b.animation_data.action_slot = b.animation_data.action.slots.get(s.identifier)
    if x == o.data:
        o.data = n
    else:
        for s in o.material_slots:
            if s.material == x:
                s.material = n
        for m in o.modifiers:                           # ses effets s'en servent aussi
            for it in m.node_group.interface.items_tree if m.type == "NODES" and m.node_group else ():
                q = getattr(m.properties.inputs, it.identifier, None) if it.item_type == "SOCKET" and it.in_out == "INPUT" and it.socket_type == "NodeSocketMaterial" else None
                if q is not None and q.value == x:
                    q.value = n
    return n


# ---------------------------------------------------------------- les nœuds qui lisent l'horloge
def _reads(g, deep=0):
    return any(n.bl_idname == "GeometryNodeInputSceneTime" or n.type == "GROUP" and n.node_tree and deep < 6 and _reads(n.node_tree, deep + 1) for n in g.nodes)


def _local(g, k, scene):
    """Copie d'un groupe de nœuds, réglée sur le temps du dossier"""
    for q in bpy.data.node_groups:
        if q.get("ak_de") == g and q.get("ak_src") == k:
            return q
    n = g.copy()
    n.name, n["ak_de"], n["ak_src"] = f"{g.name} · {k.name}", g, k
    for x in list(n.nodes):
        if x.type == "GROUP" and x.node_tree and _reads(x.node_tree):
            x.node_tree = _local(x.node_tree, k, scene)
        if x.bl_idname != "GeometryNodeInputSceneTime":
            continue
        for name in ("Seconds", "Frame"):
            L = [l.to_socket for l in x.outputs[name].links]
            if not L:
                continue
            v = n.nodes.new("ShaderNodeValue")
            v.location = x.location
            d = _driver(v.outputs[0], "default_value").driver
            _var(d, "i", k, f'["{NOW}"]')
            if name == "Frame":
                d.type = "SUM"
            elif "ak_cp_ips" in k:
                d.type, d.expression = "SCRIPTED", "i/f"
                _var(d, "f", k, '["ak_cp_ips"]')
                d.expression = "i/f"
            else:
                d.type = "SCRIPTED"
                _var(d, "f", scene, "render.fps", "SCENE")
                _var(d, "b", scene, "render.fps_base", "SCENE")
                d.expression = "i*b/f"
            for s in L:
                n.links.new(v.outputs[0], s)
        n.nodes.remove(x)
    return n


def _nodes(o, k, scene):
    done = False
    for m in o.modifiers:
        if m.type != "NODES" or not m.node_group:
            continue
        g = m.node_group
        de = g.get("ak_de")
        want = de or g
        if k is not None and (de or _reads(g)):
            want = g if de and g.get("ak_src") == k else _local(want, k, scene)
        if want != g:
            keep = {it.identifier: getattr(m.properties.inputs, it.identifier).value for it in g.interface.items_tree if it.item_type == "SOCKET" and it.in_out == "INPUT" and hasattr(getattr(m.properties.inputs, it.identifier, None), "value")}
            m.node_group = want
            for i, v in keep.items():
                q = getattr(m.properties.inputs, i, None)
                if q is not None and q.value != v:
                    q.value = v
            done = True
    return done


def _drawing(o, k):
    """Les dessins image par image défilent au temps du dossier"""
    from . import fx_turn
    if o.type != "GREASEPENCIL":
        return False
    m = o.modifiers.get(GP)
    want = k if fx_turn.NAME not in o.modifiers else None       # dessin au curseur : son réglage dit déjà quel dessin montrer
    if want is None:
        if m is None:
            return False
        o.driver_remove(f'modifiers["{GP}"].offset')
        o.modifiers.remove(m)
        return True
    if m is None:
        m = o.modifiers.new(GP, "GREASE_PENCIL_TIME")
        m.mode, m.show_expanded = "FIX", False
        o.modifiers.move(len(o.modifiers) - 1, 0)
    ad = o.animation_data
    d = ad.drivers.find(f'modifiers["{GP}"].offset') if ad else None
    if d is None:
        d = _driver(m, "offset")
        d.driver.type = "SUM"
        _var(d.driver, "i", k, f'["{CASE}"]')
        return True
    if d.driver.variables[0].targets[0].id != k:
        d.driver.variables[0].targets[0].id = k
        return True
    return False


def _film(o, k, scene):
    """Une vidéo du dossier : son calcul repart du temps du dossier"""
    from . import fx_noeuds, temps_video, video_branche
    if "ak_start" not in o or temps_video.source(o) != o:
        return False
    u = fx_noeuds.image_node(o).image_user
    ad = u.id_data.animation_data
    d = next((d for d in ad.drivers if d.data_path.endswith("image_user.frame_offset")), None) if ad else None
    v = next((v for v in d.driver.variables if v.name == "i"), None) if d else None
    if (v.targets[0].id if v else None) == (k if KEY not in o else None):
        return False
    video_branche.bind(o, scene)
    return True
