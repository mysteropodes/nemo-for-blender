"""Une compo posée dans une autre, comme un calque.
C'est un dossier (precomp.py) dont le contenu reste le reflet des calques d'une autre compo, l'« origine ». Un reflet partage les clés et le dessin de son calque
d'origine ; il a sa propre matière, et l'heure de son dossier (folder_time.py) : la même compo sert donc plusieurs fois, à des moments et des vitesses différents.
Tout est fait d'objets ordinaires de Blender : la vue et le rendu sont les mêmes, et le fichier s'ouvre sans le kit.
Un calque modifié, d'un côté ou de l'autre, est reconnu à son empreinte : le changement remonte à l'origine, puis redescend dans toutes ses utilisations."""
import hashlib
import json
import bpy
from mathutils import Matrix, Vector
from . import curves, folders, folder_time, multiparent, precomp
from .comp import size_units
from .units import T, backstage, gesture, in_comp

COMP, PLAN, KNOWN, FRAME, CROP, IPS, TITLE = "ak_cp", "ak_cp_plan", "ak_cp_vus", "ak_cp_cadre", "ak_cp_rogne", "ak_cp_ips", "ak_cp_titre"      # sur le contrôle : l'origine, l'ordre du contenu et les calques vus la dernière fois, le repère du cadre, le rognage, la cadence et le nom de l'origine
OF, SEEN, NAMED, SPAN = "ak_cp_de", "ak_cp_vu", "ak_cp_nom", "ak_cp_bornes"     # sur un reflet : son calque d'origine, les deux empreintes, les deux noms, la durée de l'origine
EDGE, HERE = "ak_cadre", "ak_cp_ici"                    # sur le repère du cadre ; sur une compo qui en contient une autre
LINKS = (OF, SEEN, NAMED, SPAN)
_busy = [False]
_prints = {}                                            # empreintes déjà lues pendant cette mise d'accord
_out = []                                               # [(calque sorti d'une compo posée, son nom là-bas)]
came = {}                                               # {compo ouverte : compo d'où l'on vient}


# ---------------------------------------------------------------- lecture
def comp_of(k):
    """La compo que montre ce contrôle de dossier"""
    s = k.get(COMP) if k is not None and precomp.is_ctl(k) else None
    return s if isinstance(s, bpy.types.Scene) else None


def shown(c):
    """La compo que montre ce dossier, ou None pour un dossier ordinaire"""
    return comp_of(precomp.ctl(c)) if isinstance(c, bpy.types.Collection) else None


def source(o):
    s = o.get(OF)
    return s if isinstance(s, bpy.types.Object) else None


def title(x):
    """Le nom à montrer : celui du calque d'origine, sans le numéro que Blender ajoute aux reflets"""
    o = precomp.ctl(x) if isinstance(x, bpy.types.Collection) else x
    for _ in range(12):
        s = source(o) if o is not None else None
        if s is None:
            break
        o = s
        x = (precomp.folder_any(o) or o) if precomp.is_ctl(o) else o
    return x.name


def uses(scene):
    """Contrôles des compos posées directement dans celle-ci : ceux qu'un autre reflet a apportés n'en sont pas"""
    out = []

    def walk(c):
        for q in c.children:
            k = precomp.ctl(q)
            if k is not None and COMP in k:
                out.append(k)
            else:
                walk(q)
    if scene.library is None:
        walk(scene.collection)
    return out


def parts(scene):
    """Compos utilisées par celle-ci, à tous les étages"""
    out, todo = [], [scene]
    while todo:
        for k in uses(todo.pop()):
            s = comp_of(k)
            if s is not None and s not in out:
                out.append(s)
                todo.append(s)
    return out


def loops(scene, s):
    """Poser la compo s dans scene formerait-il une boucle ?"""
    return s == scene or scene in parts(s)


def host(scene, c):
    """La compo à qui appartient vraiment le contenu du dossier c"""
    while c is not None:
        s = shown(c)
        if s is not None:
            return s
        c = next((p for p in scene.collection.children_recursive if c.name in p.children), None)
    return scene


def refused(scene, items, dest):
    """La première compo, parmi ces calques et dossiers, qui se retrouverait dans elle-même"""
    home = host(scene, dest)
    for x in items:
        for c in [x, *x.children_recursive] if isinstance(x, bpy.types.Collection) else ():
            s = shown(c)
            if s is not None and loops(home, s):
                return s
    return None


def scan(scene, k=None):
    """Arbre des calques d'une compo, ou de ce qu'un calque-compo en montre. Caméras et lumières restent chez elles"""
    def prune(ns):
        return [n if n[0] == "OBJ" else ["COLL", n[1], prune(n[2])] for n in ns if n[0] == "COLL" or n[1].type not in {"CAMERA", "LIGHT"}]
    nodes = folders.tree(scene)
    if k is not None:
        nodes = folders.branch(nodes, precomp.folder(k, scene)) or []
    else:
        for c in scene.collection.children_recursive:
            if c.get("ak_dossier") and precomp.ctl(c) is None:
                precomp.make(scene, c, False)
    return prune(nodes)


def every(nodes):
    """Tous les objets d'un arbre : calques et contrôles de dossiers, dans l'ordre"""
    out = []
    for n in nodes:
        x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
        if x is not None:
            out.append(x)
        if n[0] == "COLL":
            out += every(n[2])
    return out


def links(s, nodes):
    """{reflet: calque d'origine}, pour les reflets encore bons"""
    out, taken, here = {}, set(), set(s.objects)
    for m in every(nodes):
        x = source(m)
        if x is not None and x in here and x not in taken:
            taken.add(x)
            out[m] = x
    return out


def mine(nodes):
    """Le même, vu d'ici seulement : dit si l'ordre ou le contenu a changé sur place. Un reflet y garde son nom d'avant, le renommer n'est pas le déplacer"""
    def name(x):
        return x[NAMED][0] if NAMED in x else x.name

    def walk(ns):
        out = []
        for n in ns:
            x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
            out.append(name(x) if n[0] == "OBJ" else [name(x), n[1].ak_hide, n[1].ak_guide, n[1].color_tag, n[1].ak_mode, walk(n[2])])
        return out
    return json.dumps(walk(nodes), ensure_ascii=False)


def _living(nodes, s):
    """L'arbre d'une compo posée, sans les reflets dont l'origine a été effacée : un dossier défait laisse son contenu"""
    here, out = set(s.objects), []
    for n in nodes:
        x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
        dead = SEEN in x and source(x) not in here
        if n[0] == "COLL":
            inside = _living(n[2], s)
            out += inside if dead else [["COLL", n[1], inside]]
        elif not dead:
            out.append(n)
    return out


def plan(nodes, of=None):
    """L'ordre et le rangement, écrits avec les noms des calques d'origine"""
    def walk(ns):
        out = []
        for n in ns:
            x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
            name = x.name if of is None else of[x].name if x in of else "?" + x.name
            out.append(name if n[0] == "OBJ" else [name, n[1].ak_hide, n[1].ak_guide, n[1].color_tag, n[1].ak_mode, walk(n[2])])
        return out
    return json.dumps(walk(nodes), ensure_ascii=False)


# ---------------------------------------------------------------- l'empreinte d'un calque
PROPS = ("ak_duree", "ak_entree", "ak_sortie", "ak_teinte", "ak_teinte_choisie", "ak_visible", "ak_scale_free", "ak_flou", "ak_shy", "ak_guide", "ak_orient", "ak_masse")
OWN = {"ak_trans", "ak_fxs", "ak_mats", "ak_vis", precomp.BACK, precomp.KEY, "ak_verrou", "ak_sid", folder_time.NOW, folder_time.CASE, "ak_eclipse", "ak_aspect", "ak_flou_vu", "ak_web_dit", "ak_natif", "ak_modele",
       PLAN, KNOWN, FRAME, CROP, TITLE, *LINKS}                       # ce qui appartient à chaque reflet, ou que le kit recalcule
_fields = {}


def _plain(v):
    if isinstance(v, float):
        return round(v, 5)
    if v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, bpy.types.ID):
        return v.name
    if hasattr(v, "to_dict"):
        return str(v.to_dict())
    try:
        return [_plain(q) for q in v]
    except TypeError:
        return str(v)


def _rna(x, skip=(), head=""):
    """Les réglages simples d'un objet de Blender, sauf ceux que des clés ou un pilote commandent"""
    t = x.bl_rna.identifier
    if t not in _fields:
        _fields[t] = [p.identifier for p in x.bl_rna.properties if not p.is_readonly and not p.is_runtime and p.identifier not in {"name", "bl_idname"} and p.type in {"BOOLEAN", "INT", "FLOAT", "STRING", "ENUM", "POINTER"}]
    out = []
    for n in _fields[t]:
        if head + n not in skip:
            v = getattr(x, n, None)
            if not isinstance(v, bpy.types.bpy_struct) or isinstance(v, bpy.types.ID):
                out.append(sorted(v) if isinstance(v, set) else _plain(v))
    return out


def _received(p):
    """Réglage d'un effet reçu d'un dossier : numéros 100 et plus"""
    n = p[2:].partition("_")[0]
    return p.startswith("fx") and n.isdigit() and int(n) >= 100


def _moving(x):
    """Ce dessin a-t-il ses propres clés ou pilotes ? Il ne peut alors pas être partagé : chaque reflet le lit à son heure"""
    for q in (x, getattr(x, "shape_keys", None)):
        ad = getattr(q, "animation_data", None)
        if ad is not None and (ad.action or len(ad.drivers)):
            return True
    return False


def _alive(x):
    """Chemins commandés par des clés ou des pilotes"""
    ad = getattr(x, "animation_data", None)
    if ad is None:
        return set()
    return {c.data_path for c in (T().curves_of(x) if ad.action else ())} | {d.data_path for d in ad.drivers}


def _drivers(x):
    out = []
    for d in x.animation_data.drivers if getattr(x, "animation_data", None) else ():
        p = d.data_path
        if folder_time.ghost(d) or p in ('["ak_trans"]', f'["{folder_time.NOW}"]', f'["{folder_time.CASE}"]') or p.startswith('["fx') and _received(p[2:-2]):
            continue
        V = [(v.name, [(_plain(t.id), t.data_path) for t in v.targets]) for v in d.driver.variables if not (v.name == "frame" and v.targets[0].data_path.startswith('["ak_'))]
        out.append((p, d.array_index, d.driver.expression, V))
    return out


def _acts(x):
    ad = getattr(x, "animation_data", None)
    return (ad.action.name, ad.action_slot.identifier if ad.action_slot else "") if ad and ad.action else 0


def _paint(m):
    """La matière telle qu'on l'a réglée, sans les nœuds que le kit y ajoute"""
    if m is None:
        return 0
    nt, out = m.node_tree, [m.ak_mode, [(k, _plain(m[k])) for k in m.keys() if k != "ak_interne"]]
    if nt is None:
        return out
    live = _alive(nt)
    for n in nt.nodes:
        if n.name.startswith("AK"):
            continue
        q = [n.name]
        for i, s in enumerate(n.inputs):
            if not s.is_linked and hasattr(s, "default_value") and f'nodes["{n.name}"].inputs[{i}].default_value' not in live:
                q.append((i, _plain(s.default_value)))
        if n.type in {"RGB", "VALUE"} and f'nodes["{n.name}"].outputs[0].default_value' not in live:
            q.append(_plain(n.outputs[0].default_value))
        if n.type == "VALTORGB":
            q += [(round(e.position, 5), _plain(e.color)) for e in n.color_ramp.elements] + [n.color_ramp.interpolation]
        if n.type == "TEX_IMAGE":
            q += [_plain(n.image), n.interpolation]
        out.append(q)
    return out + [_acts(nt)]


def _shape(x):
    """Le dessin : par son nom s'il est partagé, par son contenu s'il a ses propres clés"""
    if x is None:
        return 0
    if not _moving(x):
        return x.name
    live, out = _alive(x), []
    out += _rna(x, live)
    if isinstance(x, bpy.types.Curve) and not isinstance(x, bpy.types.TextCurve):
        for i, s in enumerate(x.splines):
            out.append([s.use_cyclic_u, [] if any(p.startswith(f"splines[{i}]") for p in live) else [_plain(v) for q in s.bezier_points for v in (q.co, q.handle_left, q.handle_right)] + [_plain(q.co) for q in s.points]])
    elif isinstance(x, bpy.types.Mesh):
        out.append([_plain(v.co) for v in x.vertices] if len(x.vertices) < 5000 else len(x.vertices))
    return out + [_acts(x), _acts(getattr(x, "shape_keys", None))]


def _base(o):
    """Le repère d'où part un calque rangé directement dans une compo posée"""
    f = o.parent.get(FRAME) if o.parent is not None and COMP in o.parent and OF not in o.parent else None
    return f.matrix_parent_inverse if f else Matrix()


def sign(o, here=False):
    """Tout ce qui fait ce calque, sauf ce qui dépend de l'endroit où il sert. here : lu comme un reflet, sans l'ancrage de la compo posée qui le tient"""
    live = _alive(o)
    out = [o.type, _acts(o)]
    for p in ("location", "rotation_euler", "scale", "delta_scale", "delta_rotation_euler"):
        if p not in live:
            out.append(_plain(getattr(o, p)))
        else:                                           # une dimension sur deux peut avoir des clés
            on = {c.array_index for c in [*T().curves_of(o), *o.animation_data.drivers] if c.data_path == p}
            out.append([_plain(v) for i, v in enumerate(getattr(o, p)) if i not in on])
    out += [o.rotation_mode, _plain(o.delta_location)[:2], "" if o.parent is None or precomp.is_ctl(o.parent) else (o.parent.name, o.parent_bone)]
    m = (_base(o).inverted_safe() if here else Matrix()) @ o.matrix_parent_inverse if o.parent else Matrix()
    out.append([round(v, 4) + 0.0 for r in m for v in r])
    out += [_plain(getattr(o, p)) for p in PROPS if p not in live]
    out.append(sorted((k, _tree(o[k]) if k.startswith("ak_crb") else _plain(o[k])) for k in o.keys() if k not in OWN and k not in PROPS and k != "ak_opacity" and f'["{k}"]' not in live and not _received(k)))
    out.append([(_plain(q.obj), _plain(q.coll), q.mode, q.invert, q.op) for q in o.ak_mattes])
    out.append([(_plain(q.obj), _plain(q.coll), q.edge, q.whole, q.off) for q in (o.ak_tl_in, o.ak_tl_out)])
    out.append([(m.name, m.type, _rna(m, live, f'modifiers["{m.name}"].')) for m in o.modifiers if not m.name.startswith("AK ") and m.name != folder_time.GP])
    out.append([(c.name, c.type, _rna(c, live, f'constraints["{c.name}"].')) for c in o.constraints])
    out += [_drivers(o), [_paint(s.material) for s in getattr(o, "material_slots", ())], _shape(o.data)]
    return hashlib.md5(repr(out).encode()).hexdigest()[:16]


def _tree(nt):
    """Les courbes de couleur d'un effet"""
    return [[_plain(p.location) for p in c.points] for n in getattr(nt, "nodes", ()) if hasattr(n, "mapping") and hasattr(n.mapping, "curves") for c in n.mapping.curves]


# ---------------------------------------------------------------- copier d'un côté à l'autre
def _double(o, mats, shapes):
    """Copie d'un calque qui garde les mêmes clés et le même dessin ; sa matière est à elle"""
    n = o.copy()
    if o.data is not None and _moving(o.data):
        n.data = shapes.setdefault(o.data, None) or o.data.copy()
        shapes[o.data] = n.data
    curves.own(n)
    for s in n.material_slots:
        if s.material and not s.material.get("ak_interne"):
            if s.material not in mats:
                mats[s.material] = s.material.copy()
            m, s.link = mats[s.material], "OBJECT"      # la matière tient au calque : le dessin, lui, est partagé
            s.material = m
    return n


def _aim(x, to):
    """Tout ce qui, dans ce bloc, vise un calque d'un côté vise son pendant de l'autre"""
    if getattr(x, "animation_data", None):
        for d in x.animation_data.drivers:
            for v in d.driver.variables:
                for t in v.targets:
                    if t.id in to:
                        t.id = to[t.id]


def _point(o, n, to):
    """Parent, pilotes, caches, liens et contraintes d'une copie"""
    if o.parent in to:
        inv = o.matrix_parent_inverse.copy()
        n.parent = to[o.parent]
        n.matrix_parent_inverse = inv
    seen = set()
    for x in (n, n.data if n.data is not o.data else None, getattr(n.data, "shape_keys", None) if n.data is not o.data else None, *(s.material and s.material.node_tree for s in n.material_slots)):
        if x is not None and x not in seen:
            seen.add(x)
            _aim(x, to)
    for q in (n.ak_tl_in, n.ak_tl_out, *n.ak_mattes):
        c = q.coll
        q.obj, q.coll = to.get(q.obj, q.obj), to.get(c, c)
    for m in (*n.modifiers, *n.constraints):
        for p in m.bl_rna.properties:
            if p.type == "POINTER" and not p.is_readonly:
                v = getattr(m, p.identifier, None)
                if isinstance(v, bpy.types.Object) and v in to:
                    setattr(m, p.identifier, to[v])
    for k in n.keys():
        if k not in OWN and k != COMP and isinstance(n[k], bpy.types.Object) and n[k] in to:
            n[k] = to[n[k]]


def _unghost(n):
    """Retire d'une copie ce qui la tenait à l'heure du dossier d'où elle vient"""
    for x in (n, n.data, getattr(n.data, "shape_keys", None), *(q for s in n.material_slots if s.material for q in (s.material, s.material.node_tree))):
        if x is not None and hasattr(x, "animation_data"):
            folder_time._shade(x, None)
    folder_time._drawing(n, None)
    s = next(iter(n.users_scene), bpy.context.scene)
    folder_time._nodes(n, None, s)


def _bake(o, base):
    """Le calque prend à son compte un décalage de son repère, clés comprises : rien ne bouge à l'image"""
    if precomp._identity(base):
        return
    z = o.delta_location.z
    m = base @ o.matrix_basis
    precomp.shift_keys(o, base)
    o.delta_location.z = 0
    o.matrix_basis = m
    o.location.z -= z
    o.delta_location.z = z


def _swap(old, n):
    """La copie prend la place d'un objet, partout où l'on s'en servait"""
    was, name = [(s, vl) for s in old.users_scene for vl in s.view_layers if old.name in vl.objects and old.select_get(view_layer=vl)], old.name
    act = [vl for s in old.users_scene for vl in s.view_layers if vl.objects.active == old]
    n.ak_solo, n.ak_montre, n.ak_plis, n.ak_separe = old.ak_solo, old.ak_montre, old.ak_plis, old.ak_separe
    n.hide_select, n.ak_ordre, n.delta_location.z = old.hide_select, old.ak_ordre, old.delta_location.z
    for k in (*LINKS, precomp.BACK, "ak_verrou", "ak_sid", FRAME, CROP, PLAN, KNOWN):
        if k in old:
            n[k] = old[k]
        elif k in n:
            del n[k]
    old.user_remap(n)
    bpy.data.objects.remove(old, do_unlink=True)
    n.name = name
    return was, act


def _transfer(nodes, to_scene, home, link, changed, up, k, order=True):
    """Accorde un côté sur l'autre. nodes : l'arbre qui fait foi ; home : le dossier à remplir, None pour toute la compo ; link : {objet qui fait foi: son pendant} ; up : vers l'origine ; order : le rangement aussi"""
    mats, shapes, fresh, new, picks = {}, {}, {}, [], []
    to, was = dict(link), scan(to_scene, None if up else k)
    base = k[FRAME].matrix_parent_inverse.copy()
    dirs = {precomp.ctl(c): c for c in to_scene.collection.children_recursive if precomp.ctl(c)}
    pairs = {precomp.ctl(c): c for c in bpy.data.collections if precomp.ctl(c)}
    for x in every(nodes):
        if x in to and x not in changed:
            continue
        n = _double(x, mats, shapes)
        fresh[x] = n
        if x in to:
            old = to[x]
            if old in dirs:
                dirs[n] = dirs.pop(old)
            picks.append((n, *_swap(old, n)))
        else:
            new.append(n)
            if up:
                n.rename(x.name, mode="ALWAYS")
            deep = up and source(x) is not None and source(x).name not in to_scene.objects      # une compo toute neuve, posée là : son contenu garde sa propre origine
            for q in (*(() if deep else LINKS), precomp.BACK, FRAME, CROP, *((PLAN, KNOWN) if not up else ()), "ak_sid", "ak_verrou"):
                if q in n:
                    del n[q]
        to[x] = n
    ways = {**to, k: None} if up else to
    for x, c in [(x, pairs.get(x)) for x in to]:        # les dossiers aussi ont leur pendant, pour les caches
        if c is not None and precomp.is_ctl(x):
            if to[x] not in dirs:
                name = title(c)
                d = bpy.data.collections.new(name)
                if up:
                    d.rename(name, mode="ALWAYS")
                d["ak_dossier"], d[precomp.KEY], d.ak_ouvert = 1, to[x], False
                dirs[to[x]] = d
            dirs[to[x]][precomp.KEY] = to[x]
            ways[c] = dirs[to[x]]

    def lay(ns, box):
        out = []
        for n in ns:
            x = n[1] if n[0] == "OBJ" else precomp.ctl(n[1])
            if x is None:
                continue
            if n[0] == "COLL":
                d = dirs[to[x]]
                folders._relink(to_scene, ["COLL", d], box)
                d.color_tag, d.ak_hide, d.ak_guide = n[1].color_tag, n[1].ak_hide, n[1].ak_guide
                if d.ak_mode != n[1].ak_mode:
                    d.ak_mode = n[1].ak_mode
                folders._relink(to_scene, ["OBJ", to[x]], box)
                out.append(["COLL", d, lay(n[2], d)])
            else:
                folders._relink(to_scene, ["OBJ", to[x]], box)
                out.append(["OBJ", to[x]])
        return out
    want = lay(nodes, home) if order else was
    for x, n in fresh.items():
        _point(x, n, ways)
        if x.parent is None or x.parent == k:
            n.parent = None if up else k
            if up:
                _bake(n, base.inverted_safe() @ x.matrix_parent_inverse)
                n.matrix_parent_inverse = Matrix()
            else:
                n.matrix_parent_inverse = base
        if not precomp.is_ctl(n):
            n["ak_fxs"] = "?"                           # à refaire : ses dossiers ne sont plus les mêmes
        if up:
            _unghost(n)
            x[OF] = n
        else:
            n[OF] = x
    keep, stay = set(every(want)) if order else set(), {d[1] for d in _dirs(want)}
    for d in _dirs(was) if order else ():                                # ce qui n'est plus de l'autre côté
        try:
            if d[1] not in stay:
                precomp.wipe(to_scene, d[1])
        except ReferenceError:
            pass
    for o in [o for o in _alive_objects(was) if o not in keep] if order else ():
        bpy.data.objects.remove(o, do_unlink=True)
    for x, n in fresh.items():                          # le cadre d'une compo posée suit son point d'ancrage
        if COMP in n and x.get(FRAME) is not None:
            ensure_frame(to_scene, n, dirs.get(n)).matrix_parent_inverse = x[FRAME].matrix_parent_inverse
    if order:
        nodes_ = folders.tree(to_scene)
        line = folders.branch(nodes_, home)
        line[:] = want + [n for n in line if n[0] == "OBJ" and n[1].type in {"CAMERA", "LIGHT"}]
        folders.commit(to_scene, nodes_)
    for vl in to_scene.view_layers:
        vl.update()
    multiparent.twin(fresh)
    precomp.redo(to_scene, fresh)
    for n, was_, act in picks:
        for _s, vl in was_:
            if n.name in vl.objects:
                n.select_set(True, view_layer=vl)
        for vl in act:
            if n.name in vl.objects:
                vl.objects.active = n
    return fresh


def _dirs(nodes):
    return [q for n in nodes if n[0] == "COLL" for q in (n, *_dirs(n[2]))]


def _alive_objects(nodes):
    """Les objets d'un arbre lu avant des suppressions"""
    out = []
    for n in nodes:
        try:
            if n[0] == "OBJ":
                n[1].name
                out.append(n[1])
        except ReferenceError:
            continue
        if n[0] == "COLL":
            out += _alive_objects(n[2])
    return out


# ---------------------------------------------------------------- tenir d'accord
def _names(link):
    """Un reflet renommé renomme son origine ; une origine renommée, ses reflets"""
    from . import names
    done = False
    for m, s in link.items():
        a = precomp.folder_any(m) if precomp.is_ctl(m) else m
        b = precomp.folder_any(s) if precomp.is_ctl(s) else s
        if a is None or b is None:
            continue
        mine, its = list(m.get(NAMED) or ("", ""))
        if mine and a.name != mine:
            names.rename([(b, a.name), (a, a.name)])
        elif its == b.name and mine:
            continue
        else:
            a.rename(b.name, mode="NEVER")              # l'origine garde le nom, son reflet prend un numéro
        if a is not m:
            m.rename(a.name, mode="NEVER")
        if b is not s and s.name.split(".")[0] != b.name.split(".")[0]:
            s.name = b.name
        m[NAMED] = [a.name, b.name]
        done = True
    return done


def _stamp(link, prints, which=None):
    """which : ce qu'on vient d'accorder. Le reste n'a pas bougé, ou bien son origine a changé entre-temps, et elle le dira en redescendant"""
    for m, s in link.items():
        if which is None or m in which or s in which or SEEN not in m:
            m[SEEN] = [prints(s), prints(m)]


def _pair(scene, k, up):
    """Accorde un calque-compo avec son origine : up, ce qu'on a changé ici remonte ; sinon, ce qui a changé là-bas descend"""
    s = comp_of(k)
    ensure_frame(scene, k)
    A, B = scan(scene, k), scan(s)
    link, first = links(s, A), PLAN not in k
    if up and first:
        return False
    if first:
        link = {}

    def prints(o):
        q = o.session_uid, o in link
        if q not in _prints:
            _prints[q] = sign(o, q[1])
        return _prints[q]
    if up:
        moved = mine(A) != k[PLAN]
        done = _names(link)
        if done:
            _prints.clear()
        diff = {m for m in link if SEEN in m and m[SEEN][1] != prints(m)}
        if moved:
            A = _living(A, s)
            known = set(link.values())
            late = [n for n in B if (n[1] if n[0] == "OBJ" else precomp.ctl(n[1])) not in known and not _gone(k, n)]       # ajouté là-bas entre-temps
            _transfer(A + late, s, None, {**link, **{x: x for x in every(late)}}, diff, True, k)
        elif diff:
            _transfer(A, s, None, dict(link), diff, True, k, False)
        else:
            if done:
                k[PLAN] = mine(A)
            return done
        _prints.clear()
    else:
        diff = {x for m, x in link.items() if list(m.get(SEEN) or ("", ""))[0] != prints(x)}
        if not first and not diff and plan(A, link) == plan(B):
            if _names(link):
                k[PLAN] = mine(A)
            return False
        _transfer(B, scene, precomp.folder(k, scene), {x: m for m, x in link.items()}, diff, False, k)
    A = scan(scene, k)
    link = links(s, A)
    whole = _names(link)
    if whole:
        _prints.clear()
    k[PLAN] = mine(A)
    k[KNOWN] = [x.name for x in link.values()]
    _stamp(link, prints, None if first or whole else diff)
    return True


def _gone(k, n):
    """Ce calque de l'origine était-il déjà là la dernière fois ? S'il n'a plus de reflet, c'est qu'on l'a retiré ici"""
    return (n[1] if n[0] == "OBJ" else precomp.ctl(n[1])).name in k.get(KNOWN, ())


def settle(scene):
    """Fait remonter puis redescendre tout ce qui a changé, dans cette compo et celles qu'elle contient. Vrai si quelque chose a bougé"""
    if _busy[0] or not T() or scene.library or not in_comp(scene):
        return False
    U = uses(scene)
    if not U and HERE not in scene:
        return False
    _busy[0], done, raised, lowered = True, False, set(), set()
    _prints.clear()
    try:
        def rise(c):
            nonlocal done
            if c in raised:
                return
            raised.add(c)
            done |= _tidy(c)
            for k in uses(c):
                done |= _pair(c, k, True)
            for q in [comp_of(k) for k in uses(c)]:
                rise(q)

        def sink(c):
            nonlocal done
            if c in lowered:
                return False
            lowered.add(c)
            for k in uses(c):
                sink(comp_of(k))
                done |= _clockwork(c, k)
                done |= _pair(c, k, False)
                done |= _spans(c, k)
            if uses(c):
                if done:
                    folder_time.sync(c)
                done |= crop(c)
        rise(scene)
        sink(scene)
        for o, name in _out:                            # son origine effacée, il reprend le nom
            o.rename(name, mode="NEVER")
        _out.clear()
        if done:
            from .layers import sync_stack
            for c in raised:
                sync_stack(c)
                T().refresh_visibility(c)
            scene.view_layers[0].update()
    finally:
        _busy[0] = False
    if done:
        _debt[0] = True
        ask()
    return done


def _tidy(scene):
    """Compo effacée, reflet sorti de son dossier : ce qui n'a plus d'origine redevient ordinaire"""
    done, inside = False, set()
    U = uses(scene)
    for k in U:
        if comp_of(k) is None:
            free(scene, k)
            done = True
        else:
            inside.update(precomp.folder(k, scene).all_objects)
    for o in [o for o in scene.objects if o is not None and OF in o and o not in inside]:
        if NAMED in o:
            _out.append((o, o[NAMED][1]))
        loose(o)
        done = True
    if uses(scene):
        scene[HERE] = 1
    elif HERE in scene:
        del scene[HERE]
    return done


def _spans(scene, k):
    """La durée qu'un calque du contenu a d'office : celle de sa compo"""
    s, done = comp_of(k), False
    for m, x in links(s, scan(scene, k)).items():
        want = list(x.get(SPAN) or (s.frame_start, s.frame_end))
        if list(m.get(SPAN) or ()) != want:
            m[SPAN], done = want, True
    return done


def _clockwork(scene, k):
    """La cadence et le début de l'origine, que lit le temps du calque"""
    s, done = comp_of(k), False
    ips = s.render.fps / s.render.fps_base
    if abs(k.get(IPS, 0) - ips) > 1e-6:
        k[IPS], done = ips, True
    if folder_time.KEY not in k:
        start(scene, k, T().span_of(k, scene)[0])
        done = True
    if k.get(folder_time.ZERO) != float(s.frame_start):
        k[folder_time.ZERO], done = float(s.frame_start), True
    if done:
        folder_time.wire(k, scene)
        k.update_tag()
    was, c = k.get(TITLE), precomp.folder(k, scene)
    if was != s.name:                                   # la compo a changé de nom : le calque qui portait l'ancien suit
        if was and c.name.startswith(was) and c.name[len(was):].strip(" .0123456789") == "":
            c.name = k.name = s.name + c.name[len(was):]
        k[TITLE] = s.name
    return done


def start(scene, k, f):
    """Le temps ordinaire d'une compo posée à l'image f : sa première image, puis à vitesse normale"""
    s = comp_of(k)
    ips = s.render.fps / s.render.fps_base
    n = max(1, round((s.frame_end + 1 - s.frame_start) / ips * folder_time.rate(scene)))
    k[IPS] = ips
    folder_time.natural(k, scene, s.frame_start, f, f + n - 1)


# ---------------------------------------------------------------- le cadre
def ensure_frame(scene, k, c=None):
    """Un repère invisible, au centre du cadre de la compo posée : il suit son point d'ancrage et sert à rogner"""
    f, c = k.get(FRAME), c or precomp.folder(k, scene)
    if f is not None and f.parent == k and f.name in c.objects:
        return f
    base = f.matrix_parent_inverse.copy() if f is not None else Matrix()
    if f is None or f.parent != k:
        f = bpy.data.objects.new(k.name + " – cadre", None)
        f[EDGE], f.empty_display_size, f.hide_select = 1, .0001, True
    for old in list(f.users_collection):
        old.objects.unlink(f)
    c.objects.link(f)
    f.parent, f.matrix_parent_inverse = k, base
    k[FRAME] = f
    return f


def _covers(m, inner, outer):
    """Le cadre posé recouvre-t-il tout celui qui le contient, bien à plat ?"""
    if any(abs(m[i][j]) > 1e-5 for i, j in ((0, 1), (1, 0), (2, 0), (2, 1))):
        return False
    return all(abs(m[i][i]) * inner[i] / 2 + 1e-4 >= outer[i] / 2 + abs(m[i][3]) for i in (0, 1))


def crop(scene):
    """Rogne chaque compo posée à son cadre. Quand il recouvre déjà toute l'image, il n'y a rien à rogner, donc rien à calculer"""
    from . import fx, fx_under
    done, where = False, precomp.homes(scene)
    for c in scene.collection.children_recursive:
        k = precomp.ctl(c)
        s = comp_of(k)
        if s is None:
            continue
        up = [precomp.ctl(q) for q in where[c] if precomp.ctl(q)]
        far = next((q for q in up if COMP in q), None)
        stop = up.index(far) if far else len(up)
        f, size = ensure_frame(scene, k), size_units(s)
        alive = any(_alive(q) & {"location", "scale", "rotation_euler", '["ak_anc"]'} or q.constraints or not (q.parent is None or precomp.is_ctl(q.parent)) for q in (k, *up[:stop]))
        root = far.get(FRAME) if far else None
        m = f.matrix_world if root is None else root.matrix_world.inverted_safe() @ f.matrix_world
        need = alive or not _covers(m, size, size_units(comp_of(far) if far else scene))
        want = [round(size[0], 4), round(size[1], 4)] if need else []
        if [round(v, 4) for v in k.get(CROP, ())] != want or CROP not in k:
            was = list(k.get(CROP, ()))
            k[CROP] = want or ""
            if want or was:
                done = True
                for o in c.all_objects:
                    if not precomp.inner(o) and o.type in {"MESH", "CURVE", "FONT"}:
                        fx.rebuild(o)
                for q in c.children_recursive:          # ombres et contours des dossiers rangés dedans
                    low = precomp.ctl(q).get(precomp.BACK) if precomp.ctl(q) else None
                    if low is not None:
                        for x in [x for x in low.modifiers if x.name == "AK Dossier"]:
                            low.modifiers.remove(x)
                        fx_under.build(low, q, [w for w in fx.stack(precomp.ctl(q)) if w[1] in precomp.UNDER and w[2]])
    return done


def frames(o):
    """[(taille, repère)] des compos posées qui rognent ce calque. L'ombre d'une compo posée, elle, sort du cadre de cette compo"""
    try:
        names = json.loads(o.get("ak_fxs", "") or "[0, []]")[1]
    except (TypeError, ValueError, IndexError):
        return []
    L = [k for k in map(bpy.data.objects.get, names) if k and not (precomp.LOW in o and k == o.parent)]
    return [(list(k[CROP]), k[FRAME]) for k in L if k.get(CROP) and k.get(FRAME)]


def holes(net, o):
    """Pour la matière d'un calque : 1 dans le cadre des compos où il est posé, 0 dehors"""
    out = []
    for size, f in frames(o):
        if size and f:
            g = net("ShaderNodeSeparateXYZ", {0: net("ShaderNodeTexCoord", object=f).outputs["Object"]}).outputs
            x, y = (net.math("LESS_THAN", net.math("ABSOLUTE", g[i]), size[i] / 2) for i in (0, 1))
            out.append(net.math("MULTIPLY", x, y))
    return out


def box(k):
    """Coins du cadre d'une compo posée, dans le repère de son contrôle"""
    s, f = comp_of(k), k.get(FRAME)
    if s is None or f is None:
        return None
    w, h = (v / 2 for v in size_units(s))
    return [f.matrix_parent_inverse @ Vector((x, y, z)) for x in (-w, w) for y in (-h, h) for z in (0, 0)]


# ---------------------------------------------------------------- poser, détacher, convertir
def place(context, s, dest=None, anchor=None, after=False, frame=None, at=None):
    """Pose la compo s dans celle qui est ouverte. frame : sa première image ; at : sa place, en unités"""
    scene = context.scene
    if loops(host(scene, dest), s):
        return None
    name, i = s.name, 2
    while name in bpy.data.collections and bpy.data.collections[name].users:
        name, i = f"{s.name} {i}", i + 1
    c = bpy.data.collections.new(name)
    c.rename(name, mode="ALWAYS")
    c["ak_dossier"], c.ak_ouvert = 1, False
    scene.collection.children.link(c)
    if anchor is None and dest is None:
        dest = precomp.inside(scene)
        anchor = next((n[1] for n in folders.branch(folders.tree(scene), dest) if n[1] != c), None)
    folders.put(scene, [c], dest, anchor, after)
    k = precomp.make(scene, c)
    k[COMP], scene[HERE] = s, 1
    if at is not None:
        k.location.x, k.location.y = at
        context.view_layer.update()
    start(scene, k, scene.frame_start if frame is None else frame)
    settle(scene)
    T().pick(context, [k])
    return k


def loose(o):
    """Un reflet redevient un calque ordinaire : ses clés et son dessin sont à lui"""
    for k in LINKS:
        if k in o:
            del o[k]
    if COMP in o and PLAN in o:                         # une compo sortie d'une autre : son contenu se relit à sa propre origine
        del o[PLAN]
    if o.data is not None and o.data.users > 1:
        o.data = o.data.copy()
    for x in (o, o.data, getattr(o.data, "shape_keys", None), *(s.material and s.material.node_tree for s in o.material_slots)):
        ad = getattr(x, "animation_data", None)
        if ad is not None and ad.action and ad.action.users > 1:
            slot = ad.action_slot
            ad.action = ad.action.copy()
            if slot is not None:
                ad.action_slot = ad.action.slots.get(slot.identifier)


def fresh(n):
    """Une copie faite par une commande ordinaire : un calque de plus, ou une compo posée une fois de plus"""
    for k in (*LINKS, PLAN, KNOWN):
        if k in n:
            del n[k]


def free(scene, k):
    """La compo posée devient un dossier ordinaire ; la compo d'origine reste dans le projet"""
    from . import fx
    c = precomp.folder(k, scene)
    O = [o for o in c.all_objects if not precomp.inner(o) or precomp.is_ctl(o)]
    deep = {o for q in c.children_recursive if shown(q) for o in q.all_objects}         # les compos posées dedans le restent
    even = folder_time.neutral(k, scene)
    for q in (COMP, PLAN, KNOWN, CROP, IPS, TITLE):
        if q in k:
            del k[q]
    f = k.get(FRAME)
    for o in O:
        if o not in deep:
            loose(o)
            if f is not None and o.parent == k:
                o.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    if FRAME in k:
        del k[FRAME]
    if f is not None:
        bpy.data.objects.remove(f, do_unlink=True)
    if even:
        folder_time.off(k, scene)
    else:
        folder_time.wire(k, scene)
        folder_time.sync(scene)
    for o in O:
        if not precomp.is_ctl(o):
            fx.rebuild(o)
    if not uses(scene) and HERE in scene:
        del scene[HERE]
    return c


def convert(context, c, name=""):
    """Le dossier devient une compo à part, de même taille et de même durée, posée à sa place → (compo, nombre de liens coupés)"""
    from . import comp, press
    scene, k = context.scene, precomp.make(context.scene, c)
    home, r = host(scene, c), scene.render
    was = context.window.scene
    s = bpy.data.scenes.new(name or c.name)
    s.view_settings.view_transform = home.view_settings.view_transform
    comp.like(s, home)
    out = _strays(scene, c)
    if folder_time.KEY not in k:
        T().give_span(k, scene) if not k.ak_duree else None
        a, b = k.ak_entree, k.ak_sortie
        k[COMP] = s
        k[IPS] = folder_time.rate(s)
        folder_time.natural(k, scene, scene.frame_start, scene.frame_start, scene.frame_end, (a, b))
    k[COMP], k[IPS], scene[HERE] = s, folder_time.rate(s), 1
    ensure_frame(scene, k)
    base = Matrix()
    k[FRAME].matrix_parent_inverse = base
    _busy[0] = True
    try:
        A = scan(scene, k)
        _transfer(A, s, None, {}, set(), True, k)
        link = links(s, A)
        press.loose(s, {m: x for m, x in link.items()})
        k[PLAN] = ""
        _names(link)
        k[PLAN] = mine(scan(scene, k))
        k[KNOWN] = [x.name for x in link.values()]
        folder_time.sync(scene)
        _stamp(link, lambda o: sign(o, o in link))
    finally:
        _busy[0] = False
    if context.window.scene != was:
        context.window.scene = was
    settle(scene)
    from .layers import sync_stack
    sync_stack(s)
    T().refresh_visibility(s)
    return s, out


def _strays(scene, c):
    """Combien de calques du dossier s'appuient sur un calque resté dehors"""
    inside, n = {*c.all_objects, *c.children_recursive}, 0
    for o in c.all_objects:
        if precomp.inner(o) and not precomp.is_ctl(o):
            continue
        p = o.parent
        n += p is not None and p not in inside and not precomp.is_ctl(p) or any((q.obj or q.coll) and (q.obj or q.coll) not in inside for q in o.ak_mattes)
    return n


def open_up(context, k):
    """Ouvre l'origine dans son onglet, à l'image qu'elle montre ici"""
    s, scene = comp_of(k), context.scene
    settle(scene)
    f = folder_time.case(folder_time.image(k, folder_time.clock(scene, scene.frame_current)(k), scene)) if folder_time.on_(k) else s.frame_current
    came[s.name] = scene.name
    if s.ak_dans:
        s.ak_dans = ""
    settle(s)
    context.window.scene = s
    s.frame_set(max(s.frame_start, min(s.frame_end, f)))


def owed(scene):
    """Reste-t-il quelque chose à accorder ? Lit sans rien écrire"""
    _prints.clear()
    seen, L = set(), [scene]
    while L:
        c = L.pop()
        if c in seen:
            continue
        seen.add(c)
        for k in uses(c):
            s = comp_of(k)
            if s is None or PLAN not in k:
                return True
            L.append(s)
            A = scan(c, k)
            link = links(s, A)
            if mine(A) != k[PLAN] or plan(A, link) != plan(scan(s)) or any(list(m.get(SEEN) or ("", "")) != [sign(x), sign(m, True)] for m, x in link.items()):
                return True
    return False


# ---------------------------------------------------------------- l'historique
# Blender annule en supposant que rien n'a bougé depuis sa dernière étape : un accord fait après coup, sans étape à lui, le fait planter.
# Chaque accord a donc la sienne, comptée dans la scène, et Annuler comme Rétablir passent l'action et son accord d'un seul geste.
STEP = "ak_cp_pas"
_debt, _count, _way = [False], [None, 0], [0]


def paid():
    """L'action en cours enregistre elle-même son étape, accord compris"""
    _debt[0] = False


def _note():
    s = bpy.context.scene
    _count[:] = [s.name, s.get(STEP, 0)] if s else [None, 0]


def log():
    """Donne à l'accord qui vient d'être fait son étape d'annulation"""
    if _debt[0]:
        _debt[0] = False
        s = bpy.context.scene
        s[STEP] = s.get(STEP, 0) + 1
        _note()
        bpy.ops.ed.undo_push(message="Accord des compos")


def follow():
    """Après Annuler ou Rétablir : si l'on est tombé entre une action et son accord, continue dans le même sens. Vrai si c'est le cas"""
    way, _way[0] = _way[0], 0
    if not way or way > 0 and not owed(bpy.context.scene):
        return False
    try:
        return bpy.ops.ed.undo() == {"FINISHED"} if way < 0 else bpy.ops.ed.redo() == {"FINISHED"}
    except RuntimeError:                                # plus rien dans ce sens
        return False


# ---------------------------------------------------------------- veille
_late = []


def _later():
    c = bpy.context
    try:
        if gesture() or c.mode != "OBJECT" or bpy.app.is_job_running("RENDER") or c.screen and c.screen.is_animation_playing:
            return .15
        _late.clear()
        w = c.window or c.window_manager.windows[0]
        with c.temp_override(window=w):
            if follow():                                # l'annulation relance elle-même la veille
                return None
            if settle(w.scene) and T():
                T().redraw()
            log()
    except ReferenceError:
        _late.clear()
    return None


def ask():
    if not bpy.app.background and not _late:
        _late.append(1)
        bpy.app.timers.register(_later, first_interval=.05)


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    if not _busy[0] and hasattr(scene, "objects") and HERE in scene and not backstage(scene):
        ask()


@bpy.app.handlers.persistent
def _loaded(*_a):
    _late.clear()
    _debt[0], _way[0] = False, 0
    _note()
    ask()


@bpy.app.handlers.persistent
def _undone(*_a):
    s = bpy.data.scenes.get(_count[0] or "")
    back = s is not None and s.get(STEP, 0) < _count[1]
    _loaded()
    _way[0] = -1 if back else 0


@bpy.app.handlers.persistent
def _redone(*_a):
    _loaded()
    _way[0] = 1


@bpy.app.handlers.persistent
def _before(*_a):
    """Avant un rendu ou un enregistrement : tout est d'accord"""
    if bpy.context.mode == "OBJECT":
        for s in bpy.data.scenes:
            if HERE in s and not backstage(s):
                settle(s)


HOOKS = (("depsgraph_update_post", _watch), ("undo_post", _undone), ("redo_post", _redone), ("load_post", _loaded))
FIRST = ("render_init", "save_pre")                     # avant ce qui prépare le fichier ou le rendu


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)
    for h in FIRST:
        getattr(bpy.app.handlers, h).insert(0, _before)


def unregister():
    for h, f in (*HOOKS, *((h, _before) for h in FIRST)):
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
