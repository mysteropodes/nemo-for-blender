"""Le dossier est une précomp : il a sa position, son échelle, sa rotation, son opacité, sa durée et ses effets.
Tout cela tient sur un objet vide, le « contrôle » du dossier, dont ses calques sont les enfants. On ne le voit jamais comme un calque."""
import json
import bpy
from bpy.props import StringProperty
from mathutils import Matrix, Vector
from . import anchor, curves, folders, fx, multiparent, tl_data, traj
from .units import T, in_comp

EDGE = "ak_cadre"                                       # le repère d'une compo posée (comp_layer.py)
KEY, BACK, LOW = "ak_ctl", "ak_fond", "ak_dessous"      # sur le contrôle : lui-même, son objet du dessous ; sur l'objet du dessous : sa marque
# effets que chaque calque du dossier reçoit, calculés dans l'espace du dossier
SPREAD = ("fill", "ramp", "hue", "bright", "tint", "invert", "levels", "curves", "fractal", "wipe", "radial", "blur", "turb", "wave", "twirl", "bulge",
          "expo", "seuil", "postcol", "tri", "quatre", "grille", "damier", "stores", "grain", "pin", "rough",
          "warp", "bend", "transfo", "gwipe", "iris", "blocks", "luma", "hatch", "bw", "vib", "swap", "rramp", "sweep", "flare", "bolt")
# effets posés une fois, sous le dossier, d'après la silhouette de tout son contenu
UNDER = ("shadow", "glow", "stroke", "repeat")
fx.FOLDER = SPREAD + UNDER


# ---------------------------------------------------------------- lecture
def is_ctl(o):
    return o is not None and KEY in o and not isinstance(o, bpy.types.Collection)


def inner(o):
    """Objet de travail d'un dossier : jamais montré dans la liste des calques"""
    return KEY in o or LOW in o or EDGE in o


def ctl(c):
    o = c.get(KEY) if c else None
    return o if isinstance(o, bpy.types.Object) else None


def folder(o, scene=None):
    """Le dossier que ce contrôle commande"""
    return next((c for c in (scene or bpy.context.scene).collection.children_recursive if c.get(KEY) == o), None) if is_ctl(o) else None


def folder_any(o):
    """Le même, dans n'importe quelle compo"""
    return next((c for c in bpy.data.collections if c.get(KEY) == o), None)


def up(o):
    """Le parent tel qu'After le montrerait : appartenir à un dossier n'est pas un lien de parenté"""
    if multiparent.on(o):
        return multiparent.main(o)
    return None if is_ctl(o.parent) and "ak_lien" not in o else o.parent


def homes(scene):
    """{calque, contrôle ou dossier: [dossiers qui le contiennent, du plus proche au plus lointain]}"""
    out = {}

    def walk(c, chain):
        for o in c.objects:
            out[o] = chain
        for k in c.children:
            out[k] = chain
            walk(k, [k] + chain)
    walk(scene.collection, [])
    return out


def spread(objs, scene=None):
    """Ajoute le contenu des dossiers choisis, pour ce qui touche au temps"""
    scene, out = scene or bpy.context.scene, dict.fromkeys(objs)

    def walk(c):
        k = ctl(c)
        if k is not None and "ak_remap" in k:           # dossier remappé : son contenu garde son propre temps
            return
        out.update(dict.fromkeys(x for x in c.objects if LOW not in x))
        for q in c.children:
            walk(q)
    for o in list(out):
        c = folder(o, scene)
        if c:
            walk(c)
    return list(out)


def items(objs, scene=None):
    """Calques et contrôles choisis → calques et dossiers"""
    return [folder(o, scene) or o for o in objs]


def outside(scene, f):
    """Calques d'un dossier avant son entrée ou après sa sortie"""
    from .folder_time import case, clock
    out, at = set(), clock(scene, f)
    for c in scene.collection.children_recursive:
        k = ctl(c)
        if k and k.ak_duree and not k.ak_entree <= case(at(k)) <= k.ak_sortie:
            out.update(c.all_objects)
            out.add(k)
            if k.get(BACK):
                out.add(k[BACK])
    return out


def box(o):
    """Cadre d'un dossier, dans son propre repère : celui de ce qu'on y voit"""
    from . import units
    c = folder(o)
    if "ak_cp" in o:                                    # une compo posée : son cadre, comme dans After
        from .comp_layer import box as frame
        P = frame(o)
        if P:
            return P
    inv, P = o.matrix_world.inverted_safe(), []
    for x in (c.all_objects if c else ()):
        if not inner(x) and x.type not in {"EMPTY", "CAMERA", "LIGHT"} and not x.hide_viewport:
            m = inv @ x.matrix_world
            P += [m @ v for v in units.box(x)]
    if not P:
        P = [Vector((-.5, -.5, 0)), Vector((.5, .5, 0))]
    a, b = (Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max))
    return [Vector((x, y, z)) for x in (a.x, b.x) for y in (a.y, b.y) for z in (a.z, b.z)]


# ---------------------------------------------------------------- le contrôle
def make(scene, c, now=True):
    """Donne au dossier son contrôle, au centre de la compo comme le point d'ancrage d'une précomp. now=False : on en crée beaucoup, les liens se font après"""
    o = ctl(c)
    if o is None:
        o = bpy.data.objects.new(c.name, bpy.data.meshes.new(c.name))
        o[KEY], c[KEY] = 1, o
        o.lock_scale[2] = True
        home = next((p for p in (scene.collection, *scene.collection.children_recursive) if c.name in p.children), scene.collection)
        home.objects.link(o)
        T().ensure_opacity(o)
        if now:
            bpy.context.view_layer.update()
            settle(scene)
    return o


def _identity(m):
    return all(abs(m[i][j] - (i == j)) < 1e-6 for i in range(4) for j in range(4))


def shift_keys(o, base):
    """Les clés de place, d'échelle et de rotation prennent à leur compte un décalage du repère"""
    for fc in T().curves_of(o):
        i, k = fc.array_index, None
        if fc.data_path == "location" and abs(base[0][1]) + abs(base[1][0]) < 1e-5:
            k = base[i][i], base[i][3]
        elif fc.data_path == "scale":
            k = base.to_scale()[i], 0
        elif fc.data_path == "rotation_euler" and i == 2:
            k = 1, base.to_euler().z
        if k:
            for q in fc.keyframe_points:
                q.handle_left.y, q.handle_right.y, q.co.y = q.handle_left.y * k[0] + k[1], q.handle_right.y * k[0] + k[1], q.co.y * k[0] + k[1]
                if fc.data_path == "location" and q.amplitude > 512:
                    traj.put(q, *(v * k[0] for v in traj.tangent(q)))
            fc.update()


def attach(o, p):
    """Change le parent sans rien changer à l'image ni aux clés"""
    base = o.parent.matrix_world @ o.matrix_parent_inverse if o.parent else Matrix()
    if p:
        o.parent, o.parent_type = p, "OBJECT"
        o.matrix_parent_inverse = p.matrix_world.inverted_safe() @ base
        return
    w = anchor.mat(o)
    o.parent = None
    if _identity(base):
        return
    shift_keys(o, base)
    z = o.delta_location.z
    o.delta_location.z = 0
    o.matrix_world = w
    o.location.z -= z
    o.delta_location.z = z


_names, _known = {}, {}


def adopt(scene):
    """Un dossier ouvert seul reçoit les calques créés pendant ce temps, quel que soit l'outil"""
    now, was, dans = {o.name for o in scene.objects if o}, _known.get(scene.name), inside(scene)
    _known[scene.name] = now
    if dans is None or was is None:
        return False
    fresh = [o for o in scene.collection.objects if o.name not in was and not inner(o) and o.type not in {"CAMERA", "LIGHT"}]
    if fresh:
        folders.put(scene, fresh, dans, next((n[1] for n in folders.branch(folders.tree(scene), dans) or []), None))
    return bool(fresh)


def settle(scene):
    """Tient les liens à jour : chaque calque suit le dossier où il est rangé, et en reçoit opacité et effets"""
    if scene.library or not T():
        return False
    where, moved = homes(scene), False
    here = {c: ctl(c) for c in scene.collection.children_recursive}
    if not any(here.values()) and not any("ak_fxs" in o or is_ctl(o.parent) for o in scene.objects):
        return False
    root = scene.collection
    for c, k in here.items():
        if k is None:
            continue
        home = where[c][0] if where[c] else root
        for x in (k, k.get(BACK)):
            if x and x.name not in home.objects:        # le contrôle suit son dossier quand on le range ailleurs
                for old in list(x.users_collection):
                    old.objects.unlink(x)
                home.objects.link(x)
                moved = True
        if k.name.split(".")[0] != c.name.split(".")[0] and _names.get(c) != c.name:
            k.name = c.name
        _names[c] = c.name
    if moved:
        where = homes(scene)
    turn = []
    for o in scene.objects:
        if o is None or LOW in o:
            continue
        chain = where.get(o, [])
        want = here.get(chain[0]) if chain else None
        if "ak_lien" in o:
            if o.parent is None:
                del o["ak_lien"]
            else:
                continue
        if o.parent is None and want or is_ctl(o.parent) and o.parent != want:
            if want is None or want != o:
                turn.append((o, want))
    if turn:
        bpy.context.view_layer.update()
        for o, p in turn:
            attach(o, p)
        bpy.context.view_layer.update()
    for o in scene.objects:
        if o is not None and not inner(o):
            moved |= inherit(o, [here[c] for c in where.get(o, []) if here.get(c)], (scene.render.resolution_x, scene.render.resolution_y))
    for c, k in here.items():
        if k:
            moved |= under(c, k, [here[q] for q in where[c] if here.get(q)])
    return moved or bool(turn)


# ---------------------------------------------------------------- opacité et effets reçus du dossier
def _drive(o, name, expr, *var):
    """Une propriété qui suit celle d'un autre objet"""
    d = o.driver_add(f'["{name}"]')
    for c in d if isinstance(d, list) else [d]:
        for k in list(c.modifiers):
            c.modifiers.remove(k)
        c.driver.type = "SCRIPTED" if expr else "SUM"
        for n, (src, p) in enumerate(var):
            v = c.driver.variables.new()
            v.name = "abcdefgh"[n]
            v.targets[0].id, v.targets[0].data_path = src, f'["{p}"]' + (f"[{c.array_index}]" if isinstance(d, list) else "")
        if expr:
            c.driver.expression = expr


def undrive(o, test):
    if o.animation_data:
        for c in [c for c in o.animation_data.drivers if c.data_path.startswith('["') and test(c.data_path[2:-2])]:
            o.animation_data.drivers.remove(c)


def veil(o, chain):
    """« ak_trans » : la part d'opacité que retirent les dossiers"""
    if not chain:
        return
    for k in chain:
        T().ensure_opacity(k)
    o["ak_trans"] = 0.0
    _drive(o, "ak_trans", "1-" + "*".join(f"max(0,min(1,{'abcdefgh'[n]}/100))" for n in range(len(chain[:8]))), *((k, "ak_opacite") for k in chain[:8]))
    if o.type in {"MESH", "CURVE", "FONT"} and LOW not in o:
        T().prepare_opacity(o)
    for s in o.material_slots:
        nt = s.material and s.material.node_tree
        mul = nt.nodes.get(T().OPACITY_NODE + "_mul") if nt else None
        if mul and "AK_dossier" not in nt.nodes and mul.inputs[1].is_linked:
            a, m = nt.nodes.new("ShaderNodeAttribute"), nt.nodes.new("ShaderNodeMath")
            a.name, m.name, a.attribute_type, a.attribute_name, m.operation = "AK_dossier_lu", "AK_dossier", "OBJECT", "ak_trans", "MULTIPLY"
            inv = nt.nodes.new("ShaderNodeMath")
            inv.name, inv.operation, inv.inputs[0].default_value = "AK_dossier_inv", "SUBTRACT", 1.0
            for i, n in enumerate((a, inv, m)):
                n.location = mul.location.x - 520 + i * 170, mul.location.y - 260
            nt.links.new(a.outputs["Fac"], inv.inputs[1])
            nt.links.new(mul.inputs[1].links[0].from_socket, m.inputs[0])
            nt.links.new(inv.outputs[0], m.inputs[1])
            nt.links.new(m.outputs[0], mul.inputs[1])


def inherit(o, chain, size):
    """Recopie sur le calque les effets de ses dossiers : numéros 101… pour le plus proche, 201… pour le suivant"""
    kind = fx.where(o)
    want = [[100 * (n + 1) + i, k, on, h.name] for n, h in enumerate(chain) for i, k, on in fx.stack(h) if k in SPREAD and kind in {"F", "I"}
            and not (k == "blur" and o.type == "GREASEPENCIL")]
    kinds = [h.get(fx.prop(i % 100, "genre"), 0) for i, k, _on, name in want if k == "rough" for h in chain if h.name == name]      # le type de bord change la matière
    sig = json.dumps([want, [h.name for h in chain], size if want else 0] + [kinds] * bool(kinds)) if chain else ""
    if o.get("ak_fxs", "") == sig:
        return False
    mine = lambda n: n == "ak_trans" or n.startswith("fx") and n[2:].partition("_")[0].isdigit() and 100 <= int(n[2:].partition("_")[0]) < 1000
    undrive(o, mine)
    for n in [n for n in o.keys() if mine(n)]:
        del o[n]
    if sig:
        o["ak_fxs"] = sig
    elif "ak_fxs" in o:
        del o["ak_fxs"]
    if kind in {"F", "I"}:
        veil(o, chain)
        for i, k, _on, name in want:
            for q in fx.FX[k][3]:
                p = fx.prop(i, q[0])
                o[p] = float(q[3]) if q[2] == fx.F else tuple(float(v) for v in q[3])
                if q[2] == fx.C:
                    o.id_properties_ui(p).update(subtype="COLOR")
                _drive(o, p, "", (bpy.data.objects[name], fx.prop(i % 100, q[0])))
        fx.rebuild(o)
    return True


def under(c, k, chain):
    """L'objet posé sous le dossier : ombre, lueur, contour et copies, d'après tout ce qu'il contient"""
    want = [[i, kind, on] for i, kind, on in fx.stack(k) if kind in UNDER]
    b, sig = k.get(BACK), json.dumps([want, [h.name for h in chain], c.name])
    if not any(on for *_q, on in want):
        if b:
            bpy.data.objects.remove(b, do_unlink=True)
            return True
        return False
    if b and b.get("ak_fxs") == sig:
        return False
    if b:
        bpy.data.objects.remove(b, do_unlink=True)
    b = bpy.data.objects.new(c.name + " – dessous", bpy.data.meshes.new("dessous"))
    b[LOW], k[BACK], b["ak_fxs"] = 1, b, sig
    b.hide_select, b.parent = True, k
    k.users_collection[0].objects.link(b)
    T().ensure_opacity(b)
    _drive(b, "ak_opacite", "", (k, "ak_opacite"))
    veil(b, chain)
    for i, kind, _on in want:
        for q in fx.FX[kind][3]:
            p = fx.prop(i, q[0])
            b[p] = float(q[3]) if q[2] == fx.F else tuple(float(v) for v in q[3])
            _drive(b, p, "", (k, p))
    from .fx_under import build
    build(b, c, [q for q in want if q[2]])
    return True


def rebuild(k):
    """La pile d'effets du dossier a changé"""
    s = next((s for s in k.users_scene), None)
    if s:
        k.update_tag()
        settle(s)
        from .layers import sync_stack
        sync_stack(s)


# ---------------------------------------------------------------- effacer, copier
def wipe(scene, c):
    """Supprime un dossier et tout ce qu'il contient"""
    k = ctl(c)
    for x in list(c.children):
        wipe(scene, x)
    for o in [*c.objects, *(x for x in (k and k.get(BACK), k) if x)]:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(c)


def drop_ctl(scene, c):
    """Le dossier s'en va, ses calques gardent leur place"""
    k = ctl(c)
    if k is None:
        return
    bpy.context.view_layer.update()
    multiparent.leave(scene, k)
    for o in [o for o in scene.objects if o and o.parent == k and LOW not in o]:
        attach(o, k.parent if is_ctl(k.parent) else None)
    for x in (k.get(BACK), k):
        if x:
            bpy.data.objects.remove(x, do_unlink=True)


def twin_object(o, mats):
    n = tl_data.twin(o)
    curves.own(n)
    for s in n.material_slots:
        if s.material and not s.material.get("ak_interne"):
            if s.material not in mats:
                mats[s.material] = s.material.copy()
            s.material = mats[s.material]
    return n


def clone(nodes, home):
    """Copie des calques et des dossiers entiers dans `home` → (calques et dossiers du dessus, {original: copie})"""
    twin, mats, tops = {}, {}, []

    def one(o, c):
        twin[o] = n = twin_object(o, mats)
        c.objects.link(n)
        return n

    def walk(ns, c, out):
        for n in ns:
            if n[0] == "OBJ":
                out.append(one(n[1], c))
                continue
            new = bpy.data.collections.new(n[1].name)
            new["ak_dossier"] = 1
            new.color_tag, new.ak_ouvert, new.ak_hide = n[1].color_tag, n[1].ak_ouvert, n[1].ak_hide
            c.children.link(new)
            twin[n[1]] = new
            k = ctl(n[1])
            if k:
                new[KEY] = t = one(k, c)
                t.name = new.name
                if BACK in t:
                    del t[BACK]
            walk(n[2], new, [])
            out.append(new)
    walk(nodes, home, tops)
    for o, n in [(o, n) for o, n in twin.items() if isinstance(o, bpy.types.Object)]:
        if o.parent in twin:
            inv = o.matrix_parent_inverse.copy()
            n.parent = twin[o.parent]
            n.matrix_parent_inverse = inv
        for d in n.animation_data.drivers if n.animation_data else ():
            for v in d.driver.variables:
                for t in v.targets:
                    if t.id in twin:
                        t.id = twin[t.id]
        for l in (n.ak_tl_in, n.ak_tl_out, *n.ak_mattes):
            l.obj, l.coll = twin.get(l.obj, l.obj), twin.get(l.coll, l.coll)
        if "ak_fxs" in n:
            n["ak_fxs"] = "?"                           # à refaire : ses dossiers ont changé
    multiparent.twin(twin)
    return tops, twin


def redo(scene, twin):
    """Après une copie : chaque copie rebranche ses vidéos, ses effets et ses caches"""
    from . import mattes, remap, rig
    rig.moved_in(list(twin.items()))
    settle(scene)
    for n in twin.values():
        if isinstance(n, bpy.types.Object) and not inner(n):
            if "ak_start" in n and remap.source(n) == n:
                remap.bind(n, scene)
            if n.get("ak_fx") or mattes.live(n):
                fx.rebuild(n)
    mattes.settle(scene)


# ---------------------------------------------------------------- ouvrir un dossier seul
def inside(scene):
    """Le dossier ouvert seul, comme une précomp qu'on double-clique"""
    return next((c for c in scene.collection.children_recursive if c.name == scene.ak_dans), None) if scene.ak_dans else None


def enter(context, c):
    scene = context.scene
    if c and "ak_cp" in (ctl(c) or ()):                 # une compo posée s'ouvre dans son propre onglet
        from .comp_layer import open_up
        open_up(context, ctl(c))
        return
    if c:
        make(scene, c)
        c.ak_ouvert = True
    from . import folder_time
    adopt(scene)
    scene.ak_dans = c.name if c else ""
    folder_time.sync(scene)                             # un dossier remappé montre son propre temps quand on y entre
    T().pick(context, [])
    scene.ak_defile = 0
    T().refresh_visibility(scene)
    T().redraw()


def catch(context):
    """Un calque pris dans la compo alors que son dossier est fermé : c'est tout le dossier qu'on prend"""
    scene = context.scene
    if context.mode != "OBJECT" or not in_comp(scene) or not T():
        return False
    where, dans, swap = homes(scene), inside(scene), {}
    for o in context.selected_objects:
        chain = [c for c in where.get(o, []) if ctl(c)] if not inner(o) else []
        if dans in chain:
            chain = chain[:chain.index(dans)]
        shut = [c for c in chain if not c.ak_ouvert]
        if shut:
            swap[o] = ctl(shut[-1])
    if not swap:
        return False
    act = context.view_layer.objects.active
    for o, k in swap.items():
        o.select_set(False)
        if not k.hide_select:
            k.select_set(True)
            if act == o:
                context.view_layer.objects.active = k
    return True


def center(k):
    """Ramène le point d'ancrage du dossier au milieu de ce qu'il contient, sans rien bouger à l'image"""
    if anchor.on(k):
        return
    P, old = box(k), k.matrix_world.copy()
    mid = sum(P, Vector()) / len(P)
    d = (k.parent.matrix_world @ k.matrix_parent_inverse).inverted_safe().to_3x3() @ (old.to_3x3() @ Vector((mid.x, mid.y, 0))) if k.parent else old.to_3x3() @ Vector((mid.x, mid.y, 0))
    for fc in T().curves_for(k, "location", None):
        for q in fc.keyframe_points if fc.array_index < 2 else ():
            q.co.y, q.handle_left.y, q.handle_right.y = q.co.y + d[fc.array_index], q.handle_left.y + d[fc.array_index], q.handle_right.y + d[fc.array_index]
    k.location.x, k.location.y = k.location.x + d.x, k.location.y + d.y
    back = Matrix.Translation((-mid.x, -mid.y, 0))
    for o in k.children:
        if not multiparent.push(o, back):
            o.matrix_parent_inverse = back @ o.matrix_parent_inverse
    k.update_tag()


_busy = []


@bpy.app.handlers.persistent
def _clicked(scene, *_a):
    """Après un clic dans la compo : un dossier fermé se prend en entier"""
    c = bpy.context
    if _busy or not in_comp(c.scene) or getattr(c, "mode", "") != "OBJECT":
        return
    if any(is_ctl(o.parent) and not inner(o) for o in getattr(c, "selected_objects", ()) or ()):
        _busy.append(1)

        def later():
            try:
                if catch(bpy.context):
                    T().redraw()
            finally:
                _busy.clear()
        bpy.app.timers.register(later, first_interval=0)


def register():
    bpy.types.Scene.ak_dans = StringProperty(name="Dossier ouvert seul")
    if not bpy.app.background:
        bpy.app.handlers.depsgraph_update_post.append(_clicked)


def unregister():
    if _clicked in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_clicked)
    del bpy.types.Scene.ak_dans
