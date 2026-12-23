"""Le temps d'un dossier, comme le remappage temporel d'une précomp : une propriété animée dit quelle image du dossier on lit.
Rien n'est écrit dans les clés du contenu. Chaque courbe reçoit un pilote natif qui porte la même courbe, mais lue au temps du dossier ;
un pilote passe toujours avant les clés, donc le rendu est juste partout. Couper le remappage retire les pilotes, et les clés reprennent la main.
Quand le dossier est ouvert seul, il montre son propre temps, sans pilotes : on y travaille comme d'habitude."""
import math
import time
import bpy
from . import precomp
from .units import T, gesture, in_comp

KEY, PATH = "ak_remap", '["ak_remap"]'
NOW, CASE, ZERO, WAS = "ak_image", "ak_case", "ak_zero", "ak_avant"        # sur le contrôle : image lue, case lue (entière), image du temps 0, durée d'avant
FLAG = "ak_temps"                                       # sur la compo : au moins un dossier y est remappé
GP = "Temps du dossier"                                 # sans « AK » : fx_geo refait tous ceux qui commencent ainsi
_busy, _cost = [False], [0.0]


# ---------------------------------------------------------------- lecture
def on_(k):
    """Ce contrôle de dossier est-il remappé ?"""
    return k is not None and KEY in k and precomp.is_ctl(k)


def ghost(d):
    """Pilote posé ici, à la place d'une courbe de clés"""
    v = d.driver.variables
    return d.driver.type == "SUM" and len(v) == 1 and v[0].name == NOW


def rate(scene, k=None):
    """Images par seconde de la compo ; pour une compo posée (comp_layer.py), celles de son origine"""
    if k is not None and "ak_cp_ips" in k:
        return k["ak_cp_ips"]
    return scene.render.fps / scene.render.fps_base


def image(k, f, scene=None):
    """Image du dossier lue quand on est à l'image f de ce qui le contient"""
    ad, v = k.animation_data, float(k[KEY])
    fc = next((d for d in ad.drivers if d.data_path == PATH and not ghost(d)), None) if ad else None
    fc = fc or next((c for c in T().curves_of(k) if c.data_path == PATH), None)
    if fc is not None and (len(fc.keyframe_points) or len(fc.modifiers)):
        v = fc.evaluate(f)
    x = v * rate(scene or bpy.context.scene, k) + k.get(ZERO, 1)
    return round(x) if abs(x - round(x)) < .002 else x


def neutral(k, scene):
    """Ce dossier lit-il chaque image au moment où elle passe ? Rien à piloter alors : une compo posée au début se règle comme si elle était ouverte"""
    ad, r, z = k.animation_data, rate(scene, k), k.get(ZERO, 1)
    if ad is None or any(d.data_path == PATH for d in ad.drivers):
        return False
    fc = next((c for c in T().curves_of(k) if c.data_path == PATH), None)
    P = fc.keyframe_points if fc is not None and not fc.modifiers and not fc.mute and fc.extrapolation == "LINEAR" else ()
    return len(P) > 1 and all(q.interpolation == "LINEAR" and abs(q.co.y * r + z - q.co.x) < .002 for q in P)


def _open(scene):
    """Dossiers qui montrent leur temps propre : celui qu'on a ouvert seul, et ceux qui le contiennent"""
    d = precomp.inside(scene)
    return set() if d is None else {d, *(c for c in scene.collection.children_recursive if d in c.children_recursive)}


def sources(scene):
    """{calque: contrôle dont il suit le temps}, pour les calques d'un dossier remappé"""
    out, free = {}, _open(scene)

    def walk(c, k):
        if k is not None:
            for o in c.objects:
                out[o] = k
        for q in c.children:
            x = precomp.ctl(q)
            walk(q, x if on_(x) and q not in free and not ("ak_cp" in x and neutral(x, scene)) else k)
    walk(scene.collection, None)
    return out


def used(scene):
    return FLAG in scene


def clock(scene, f):
    """Fonction calque → image de son dossier, quand la compo est à l'image f"""
    if FLAG not in scene:
        return lambda o: f
    out, free = {}, _open(scene)

    def walk(c, t):
        if t != f:
            for o in c.objects:
                out[o] = t
        for q in c.children:
            x = precomp.ctl(q)
            walk(q, image(x, t, scene) if on_(x) and q not in free else t)
    walk(scene.collection, f)
    return lambda o: out.get(o, f)


def case(x):
    """La case qui contient cette image : 12,7 est encore dans la 12"""
    return math.floor(x + .002)


def sealed(scene):
    """Calques qui ne bougent pas quand leur dossier se déplace dans la timeline : le dossier remappé les lit où qu'il soit"""
    return {o for c in scene.collection.children_recursive if on_(precomp.ctl(c)) for o in c.all_objects} if FLAG in scene else set()


def slide(o, scene, chain):
    """Décalage à retirer à un son pour l'entendre au bon moment : [(décalage, dossier)] du plus proche au plus loin. None si le temps est étiré, retourné ou figé"""
    out, free = [], _open(scene)
    for c in chain:
        k, d = precomp.ctl(c), 0
        if on_(k) and c not in free:
            a, b = T().span_of(k, scene)
            D = [image(k, f, scene) - f for f in {a, (a + b) // 2, b}]
            if max(D) - min(D) > .51:
                return None
            d = round(D[0])
        out.append((d, k))
    return out


def heads(context, p, X, rows, subs, seen, u, color):
    """Dans un dossier remappé, une seconde tête de lecture montre l'image que ses calques sont en train de jouer"""
    s = context.scene
    if FLAG not in s:
        return
    f = s.frame_current
    at, where = clock(s, f), {}
    for o, y0, y1 in [(o, y0, y1) for _i, o, y0, y1 in rows] + [(o, y0, y1) for o, q, y0, y1, _c in subs if isinstance(o, bpy.types.Object) and not (precomp.is_ctl(o) and q == PATH)]:
        if seen(y0, y1):
            g = at(o)
            if g != f:
                a, b = where.get(g, (y0, y1))
                where[g] = min(a, y0), max(b, y1)
    for g, (y0, y1) in where.items():
        x = X(g)
        p.rect(x - u(.75), y0, x + u(.75), y1, color)
        p.dot(x, y1 - u(3), u(3), color)


# ---------------------------------------------------------------- le contrôle
def _var(d, name, ident, path, kind="OBJECT"):
    v = d.variables.new()
    v.name = name
    if kind != "OBJECT":
        v.targets[0].id_type = kind
    v.targets[0].id, v.targets[0].data_path = ident, path


def _driver(who, path, i=None):
    fc = who.driver_add(path) if i is None else who.driver_add(path, i)
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    return fc


def wire(k, scene):
    """L'image lue par le dossier, calculée par Blender lui-même"""
    k[NOW], k[CASE] = float(scene.frame_current), float(scene.frame_current)
    for name, x in ((NOW, "round({x}) if abs({x}-round({x}))<.002 else {x}"), (CASE, "floor({x}+.002)")):
        d = _driver(k, f'["{name}"]').driver
        for v in list(d.variables):
            d.variables.remove(v)
        d.type = "SCRIPTED"
        _var(d, "r", k, PATH)
        _var(d, "z", k, f'["{ZERO}"]')
        if "ak_cp_ips" in k:
            _var(d, "f", k, '["ak_cp_ips"]')
            d.expression = x.replace("{x}", "(r*f+z)")
            continue
        _var(d, "f", scene, "render.fps", "SCENE")
        _var(d, "b", scene, "render.fps_base", "SCENE")
        d.expression = x.replace("{x}", "(r*f/b+z)")


def on(k, scene, keys=None):
    """Allume le remappage : le dossier se lit encore exactement comme avant, avec une clé à chaque bout"""
    t = T()
    a, b = t.span_of(k, scene)
    k[WAS] = [int(k.ak_duree), int(k.ak_entree), int(k.ak_sortie)]
    t.give_span(k, scene)
    z, fps = k[ZERO] if "ak_cp" in k and ZERO in k else scene.frame_start, rate(scene, k)
    k[ZERO], k[KEY], scene[FLAG] = float(z), 0.0, 1
    k.id_properties_ui(KEY).update(soft_min=0.0, soft_max=(scene.frame_end - z) / fps, description="Temps lu dans le dossier, en secondes")
    for f, x in keys or [(a, a), (max(b, a + 1), max(b, a + 1))]:
        k[KEY] = (x - z) / fps
        k.keyframe_insert(PATH, frame=f)
    for fc in t.curves_for(k, PATH):
        for q in fc.keyframe_points:
            q.interpolation = "CONSTANT" if keys and len(keys) == 1 else "LINEAR"
        fc.update()
    wire(k, scene)
    sync(scene)


def natural(k, scene, z, a, b, span=None):
    """Le temps ordinaire d'une compo posée : de l'image a à l'image b, elle se lit depuis son image z, à vitesse normale"""
    from .mouse import _drop
    if T().curves_for(k, PATH):
        _drop(k, PATH)
    k[ZERO], k[KEY], scene[FLAG] = float(z), 0.0, 1
    k.id_properties_ui(KEY).update(soft_min=0.0, soft_max=(b + 1 - a) / rate(scene), description="Temps lu dans la compo, en secondes")
    for f in (a, max(b, a + 1)):
        k[KEY] = (f - a) / rate(scene)
        k.keyframe_insert(PATH, frame=f)
    for fc in T().curves_for(k, PATH):
        fc.extrapolation = "LINEAR"                     # une compo rallongée se lit jusqu'au bout
        for q in fc.keyframe_points:
            q.interpolation = "LINEAR"
        fc.update()
    T().give_span(k, scene)
    T().set_span(k, *(span or (a, b)))
    wire(k, scene)


def freeze(k, scene, f):
    """Garde l'image vue à l'image f de ce qui contient le dossier"""
    x = image(k, f, scene) if KEY in k else f
    if KEY in k:
        from .mouse import _drop
        _drop(k, PATH)
        was = list(k[WAS]) if WAS in k else None
        on(k, scene, [(f, x)])
        if was:
            k[WAS] = was
    else:
        on(k, scene, [(f, x)])


def stretch(k, z, q):
    """Écarte les clés du temps depuis l'image z. Une clé tombe sur une image entière : sa valeur suit la droite, la vitesse reste exacte"""
    for fc in T().curves_for(k, PATH):
        P = fc.keyframe_points
        K = [(p.co.x, p.co.y, p.handle_left.copy(), p.handle_right.copy(), p.interpolation) for p in P]
        for i, (p, (x, y, l, r, _k)) in enumerate(zip(P, K)):
            n = round(z + (x - z) * q)
            if i and i == len(K) - 1 and x == k.ak_sortie:
                n = round(z + (x + 1 - z) * q) - 1      # la dernière clé reste sur la dernière image du dossier
            j = i - 1 if i else 0                       # le segment qui arrive à la clé, ou qui en part pour la première
            v = y
            if len(K) > 1 and K[j][4] == "LINEAR":
                v += (z + (n - z) / q - x) * (K[j + 1][1] - K[j][1]) / max(K[j + 1][0] - K[j][0], 1e-6)
            p.co = n, v
            p.handle_left, p.handle_right = (n + (l.x - x) * q, l.y + v - y), (n + (r.x - x) * q, r.y + v - y)
        fc.update()


def off(k, scene):
    """Coupe le remappage : le contenu n'a jamais changé, la durée du dossier redevient celle d'avant"""
    from .mouse import _drop
    if "ak_cp" in k:                                    # une compo posée reprend sa vitesse normale, depuis sa première clé
        from .comp_layer import start
        fc = T().curves_for(k, PATH)
        start(scene, k, round(fc[0].keyframe_points[0].co.x) if fc and len(fc[0].keyframe_points) else k.ak_entree)
        T().show(k, set(T().shown(k)) - {PATH})
        sync(scene)
        return
    if T().curves_for(k, PATH):
        _drop(k, PATH)
    was = list(k[WAS]) if WAS in k else None
    for n in (NOW, CASE, KEY):
        k.driver_remove(f'["{n}"]') if n in k else None
    for n in (KEY, NOW, CASE, ZERO, WAS):
        if n in k:
            del k[n]
    if was is not None:
        T().set_span(k, was[1], was[2])
        k.ak_duree = bool(was[0])
    T().show(k, set(T().shown(k)) - {PATH})
    sync(scene)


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
    from . import remap
    if "ak_start" not in o or remap.source(o) != o:
        return False
    u = remap.image_node(o).image_user
    ad = u.id_data.animation_data
    d = next((d for d in ad.drivers if d.data_path.endswith("image_user.frame_offset")), None) if ad else None
    v = next((v for v in d.driver.variables if v.name == "i"), None) if d else None
    if (v.targets[0].id if v else None) == (k if KEY not in o else None):
        return False
    remap.bind(o, scene)
    return True


# ---------------------------------------------------------------- tenir à jour
def sync(scene):
    """Accorde tout le contenu des dossiers remappés ; sans rien coûter aux autres compos"""
    if _busy[0] or not T() or FLAG not in scene:
        return False
    _busy[0], t0, done = True, time.perf_counter(), False
    try:
        src, seen = sources(scene), {}
        for o in list(scene.objects):
            k = src.get(o)
            if on_(o) and (f'["{NOW}"]' not in {d.data_path for d in o.animation_data.drivers} if o.animation_data else True):
                wire(o, scene)
            L = [o]
            for x in (o.data, *_mats(o)):
                if x is None:
                    continue
                if seen.setdefault(x, k) != k:
                    if not _moves(x) and not _moves(getattr(x, "node_tree", None)):
                        continue
                    if x != o.data and not any(s.material == x for s in o.material_slots):
                        continue
                    x = _apart(o, x)
                    seen[x] = k
                L += [x, getattr(x, "shape_keys", None), *_trees(getattr(x, "node_tree", None), set())]
            for x in L:
                if x is not None and hasattr(x, "animation_data"):
                    done |= _shade(x, k)
            done |= _drawing(o, k)
            done |= _nodes(o, k, scene)
            done |= _film(o, k, scene)
        # apparition d'un calque dans un cache ou un calque d'effets : à l'heure de ce calque
        for nt in (*(m.node_tree for m in bpy.data.materials if m.node_tree), *(g for g in bpy.data.node_groups if g.animation_data)):
            for d in nt.animation_data.drivers if nt.animation_data else ():
                if "<=frame" in d.driver.expression.replace(" ", "") or "frame>=" in d.driver.expression.replace(" ", ""):
                    a = next((v.targets[0].id for v in d.driver.variables if v.name == "a"), None)
                    if a is not None and a.name in scene.objects and _frame(d, src.get(a), CASE):
                        done = True
                        nt.update_tag()
        if not any(on_(o) for o in scene.objects):      # plus aucun dossier remappé : il ne reste rien de nous
            del scene[FLAG]
            for g in [g for g in bpy.data.node_groups if g.get("ak_de") and not g.users]:
                bpy.data.node_groups.remove(g)
    finally:
        _busy[0] = False
    _cost[0] = time.perf_counter() - t0
    return done


_late = []


def _later():
    _late.clear()
    if gesture():
        _late.append(1)
        return .05
    s = bpy.context.scene
    if sync(s) and T():
        s.frame_set(s.frame_current)
        T().redraw()
    return None


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    """Une clé, un effet ou un calque du dossier vient de changer"""
    try:
        if _busy[0] or not hasattr(scene, "objects") or not in_comp(scene) or bpy.app.is_job_running("RENDER"):
            return
        if FLAG not in scene:
            if not any(KEY in o and precomp.KEY in o for o in scene.objects):
                return
            scene[FLAG] = 1                             # dossier collé depuis une autre compo
        if gesture() or _cost[0] > .03 and not bpy.app.background:         # pendant un geste, ou sur un gros dossier : juste après
            if not _late:
                _late.append(1)
                bpy.app.timers.register(_later, first_interval=.05)
            return
        sync(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _before(*_a):
    """Avant un rendu ou un enregistrement : tout est à jour"""
    for s in bpy.data.scenes:
        if s.get("ak_compo") and FLAG in s:
            sync(s)


@bpy.app.handlers.persistent
def _loaded(*_a):
    _late.clear()


HOOKS = (("depsgraph_update_post", _watch), ("render_init", _before), ("save_pre", _before), ("load_post", _loaded))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
