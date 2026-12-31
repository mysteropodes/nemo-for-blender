"""Compo posée dans une autre : copier ses calques vers l'origine, ou de l'origine vers le reflet"""
import bpy
from mathutils import Matrix
from . import ancre, attache, curves, dossier, dossiers_lus, folders, garde_dessous, matieres_copie, paint, parents_passages, precomp, reperes, temps_contenu
from .comp_cadre import ensure_frame
from .comp_empreinte import OWN, _moving, _write, sign
from .comp_lien import every, scan, source, title
from .comp_lu import COMP, CROP, FRAME, KNOWN, LINKS, OF, PLAN
from .film_marques import SHEET, filmed_

_deep = [False]                                         # des calques ont été refaits, pas seulement des valeurs


# ---------------------------------------------------------------- copier d'un côté à l'autre
def _double(o, mats, shapes):
    """Copie d'un calque qui garde les mêmes clés et le même dessin ; sa matière est à elle"""
    n = o.copy()
    if o.data is not None and _moving(o.data):
        n.data = shapes.setdefault(o.data, None) or o.data.copy()
        shapes[o.data] = n.data
    curves.own(n)
    for s in matieres_copie.cases(n):
        if s.material and not s.material.get("ak_interne"):
            if s.material not in mats:
                mats[s.material] = s.material.copy()
            m, s.link = mats[s.material], "OBJECT"      # la matière tient au calque : le dessin, lui, est partagé
            s.material = m
    matieres_copie.suit(n, mats)
    paint.own(n)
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
    if n.ak_masque_choisi in to:
        n.ak_masque_choisi = to[n.ak_masque_choisi]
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
            temps_contenu._shade(x, None)
    temps_contenu._drawing(n, None)
    s = next(iter(reperes.scenes(n)), bpy.context.scene)
    temps_contenu._nodes(n, None, s)


def _bake(o, base):
    """Le calque prend à son compte un décalage de son repère, clés comprises : rien ne bouge à l'image"""
    if attache._identity(base):
        return
    z = o.delta_location.z
    m = base @ o.matrix_basis
    attache.shift_keys(o, base)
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
    for k in (*LINKS, dossier.BACK, SHEET, "ak_verrou", "ak_sid", FRAME, CROP, PLAN, KNOWN):
        if k in old:
            n[k] = old[k]
        elif k in n:
            del n[k]
    old.user_remap(n)
    bpy.data.objects.remove(old, do_unlink=True)
    n.name = name
    return was, act


def _seats(nodes, seats=None):
    """{calque ou dossier: sa place dans la liste} ; ou, avec ces places, l'arbre remis dans cet ordre : un dossier se place d'après son premier calque, et un calque de plus le ferait remonter"""
    if seats is None:
        out = {}

        def walk(ns):
            for n in ns:
                out[n[1]] = len(out)
                walk(n[2] if n[0] == "COLL" else ())
        walk(nodes)
        return out
    if seats:
        for n in nodes:
            if n[0] == "COLL":
                _seats(n[2], seats)
        nodes.sort(key=lambda n: seats.get(n[1], -1))
    return nodes


def _lay(to_scene, ns, box, to, dirs):
    """Range les pendants de ces calques dans box, dans le même ordre et les mêmes dossiers → l'arbre obtenu"""
    out = []
    for n in ns:
        x = n[1] if n[0] == "OBJ" else dossier.ctl(n[1])
        if x is None:
            continue
        if n[0] == "COLL":
            d = dirs[to[x]]
            folders._relink(to_scene, ["COLL", d], box)
            precomp.T().same_tint(d, n[1])
            d.ak_hide, d.ak_guide = n[1].ak_hide, n[1].ak_guide
            if d.ak_mode != n[1].ak_mode:
                d.ak_mode = n[1].ak_mode
            if garde_dessous.on(d) != garde_dessous.on(n[1]):
                garde_dessous.change(d, garde_dessous.on(n[1]))
            folders._relink(to_scene, ["OBJ", to[x]], box)
            out.append(["COLL", d, _lay(to_scene, n[2], d, to, dirs)])
        else:
            folders._relink(to_scene, ["OBJ", to[x]], box)
            out.append(["OBJ", to[x]])
    return out


def _transfer(nodes, to_scene, home, link, changed, up, k, order=True):
    """Accorde un côté sur l'autre. nodes : l'arbre qui fait foi ; home : le dossier à remplir, None pour toute la compo ; link : {objet qui fait foi: son pendant} ; up : vers l'origine ; order : le rangement aussi"""
    mats, shapes, fresh, new, picks = {}, {}, {}, [], []
    to, was, film = dict(link), scan(to_scene, None if up else k, filmed_(k)), filmed_(k)
    seats = {} if up or not order else _seats(folders.tree(to_scene))
    apart = {o for d in _dirs(nodes) if filmed_(precomp.ctl(d[1])) for o in every(d[2])}         # le contenu d'une compo filmée a son propre repère
    base = k[FRAME].matrix_parent_inverse.copy()
    dirs = {dossier.ctl(c): c for c in to_scene.collection.children_recursive if dossier.ctl(c)}
    pairs = {dossier.ctl(c): c for c in bpy.data.collections if dossier.ctl(c)}
    for x in every(nodes):
        if x in to and (x not in changed or sign(x, up, True) == sign(to[x], not up, True)):
            if x in changed:                            # des valeurs seulement : les écrire va dix fois plus vite que refaire le calque
                _write(x, to[x])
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
            for q in (*(() if deep else LINKS), dossier.BACK, SHEET, FRAME, CROP, *((PLAN, KNOWN) if not up else ()), "ak_sid", "ak_verrou"):
                if q in n:
                    del n[q]
        to[x] = n
    ways = {**to, k: None} if up else to
    for x, c in [(x, pairs.get(x)) for x in to]:        # les dossiers aussi ont leur pendant, pour les caches
        if c is not None and dossier.is_ctl(x):
            if to[x] not in dirs:
                name = title(c)
                d = bpy.data.collections.new(name)
                if up:
                    d.rename(name, mode="ALWAYS")
                d["ak_dossier"], d[dossier.KEY], d.ak_ouvert = 1, to[x], False
                dirs[to[x]] = d
            dirs[to[x]][dossier.KEY] = to[x]
            ways[c] = dirs[to[x]]
    if not fresh and not order:
        return fresh
    _deep[0] = True
    want = _lay(to_scene, nodes, home, to, dirs) if order else was
    for x, n in fresh.items():
        _point(x, n, ways)
        if x.parent is None or x.parent == k:
            n.parent = None if up or film or x in apart else k
            if film or x in apart:
                if x.parent is not None:
                    _bake(n, x.matrix_parent_inverse.copy())
                n.matrix_parent_inverse = Matrix()
            elif up:
                _bake(n, base.inverted_safe() @ x.matrix_parent_inverse)
                n.matrix_parent_inverse = Matrix()
            else:
                n.matrix_parent_inverse = base
        if not dossier.is_ctl(n):
            n["ak_fxs"] = "?"                           # à refaire : ses dossiers ne sont plus les mêmes
        if up:
            _unghost(n)
            x[OF] = n
        else:
            n[OF] = x
    parents_passages.twin(fresh, known=to)              # avant toute mise à jour de Blender : elle referait les supports sans connaître les pendants
    parents_passages.nest(to_scene, [n for x, n in fresh.items() if not film and x not in apart], k, base, up)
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
        nodes_ = _seats(dossiers_lus.tree(to_scene), seats)
        line = dossiers_lus.branch(nodes_, home)
        line[:] = want + [n for n in line if n[0] == "OBJ" and n[1].type in {"CAMERA", "LIGHT"} and n[1] not in keep]
        dossiers_lus.commit(to_scene, nodes_)
    for vl in to_scene.view_layers:
        vl.update()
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


def loose(scene, twin):
    """Collé dans une autre compo : on oublie parents, caches et liens restés dans la première, sans bouger"""
    here = set(scene.objects)
    kids = [o for o in twin.values() if isinstance(o, bpy.types.Object)]
    for o in kids:
        if parents_passages.loose(o, here):
            pass
        elif o.parent and o.parent not in here:
            w = ancre.mat(o)
            o.parent = None
            o.matrix_world = w
        for i in reversed([i for i, q in enumerate(o.ak_mattes) if (q.obj and q.obj not in here) or (q.coll and q.coll not in scene.collection.children_recursive)]):
            o.ak_mattes.remove(i)
        for l in (o.ak_tl_in, o.ak_tl_out):
            if l.obj and l.obj not in here:
                l.obj = None
