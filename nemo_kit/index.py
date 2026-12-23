"""Animer l'ordre des calques : la propriété « Index » fait passer un calque ou un dossier devant ou derrière les autres, avec des clés toujours maintenues.
La valeur est le numéro visé dans la liste (colonne N°). Le rang de chacun est calculé une fois, puis posé en pilotes natifs sur la profondeur
des calques qui changent de place : la lecture ne coûte rien de plus, et le fichier rend juste même sur un Blender sans Nemo Kit."""
import json
import math
from bisect import bisect_left
import numpy as np
import bpy
from bpy.props import EnumProperty
from . import folders, precomp
from .units import T, in_comp

KEY, PATH = "ak_index", '["ak_index"]'
FLAG = "ak_index_noms"                                  # sur la compo : la propriété sert ici ; retient aussi les noms des calques, du haut en bas
CODE = "frame+0"                                        # marque nos pilotes, sans les confondre avec ceux des trajectoires et des expressions
Z = "delta_location"
PILE = ("AK Suivre · rang", "Shapper pile")           # contraintes qui figent la profondeur d'un calque
_busy, _memo = [False], {}


# ---------------------------------------------------------------- lecture
def used(scene):
    return FLAG in scene or any(o is not None and KEY in o for o in scene.objects)


def moving(scene):
    """Un calque change-t-il de rang en route ?"""
    return used(scene) and len(changes(scene)) > 1


def changes(scene):
    """Les images où l'ordre des calques peut changer"""
    return Plan(scene).frames() if used(scene) else []


def arranged(scene):
    """L'arbre des calques, dans l'ordre de l'image courante"""
    return Plan(scene).arranged(scene.frame_current) if used(scene) else folders.tree(scene)


def listed(o):
    """A-t-il un numéro dans la liste ?"""
    return not (o.get("ak_camera") and o.data.type == "ORTHO" or precomp.inner(o) or "ak_os" in o and o.parent and not o.parent.ak_rig.listed)


def owner(n):
    """L'objet qui porte la propriété : le calque, ou le contrôle du dossier"""
    return n[1] if n[0] == "OBJ" else precomp.ctl(n[1])


def curve(o):
    """Ce qui anime l'Index : ses clés, ou le résultat d'une expression"""
    if KEY not in o or not o.animation_data:
        return None
    d = next((d for d in o.animation_data.drivers if d.data_path == PATH and d.driver.expression == "frame"), None)
    fc = d or next(iter(T().curves_for(o, PATH)), None)
    return fc if fc and len(fc.keyframe_points) else None


def keyed(o):
    return curve(o) is not None


def steps(fc):
    """[(image, numéro)] : une valeur par palier"""
    n = len(fc.keyframe_points)
    co = np.empty(n * 2, np.float32)
    fc.keyframe_points.foreach_get("co", co)
    out = []
    for x, y in co.reshape(n, 2).tolist():
        v = round(y)
        if not out or out[-1][1] != v:
            out.append((math.ceil(x - 1e-3), v))
    return out


def able(o):
    """Peut-on animer son ordre ? Sinon, pourquoi"""
    if precomp.is_ctl(o):
        return ""
    if o.get("ak_3d") or o.get("ak_volume"):
        return "Un calque 3D passe devant ou derrière selon sa profondeur Z : c'est elle qu'il faut animer"
    if o.get("ak_adjust"):
        return "Un calque d'effets agit sur ce qui est dessous : son rang se change dans la liste, il ne s'anime pas"
    return "" if o.get("ak_calque") else "Ce calque ne se voit pas au rendu : son rang ne change rien à l'image"


# ---------------------------------------------------------------- le rang de chacun
class Plan:                                             # l'arbre des calques, et l'ordre de la pile à n'importe quelle image
    def __init__(self, scene, moves=True):
        self.nodes, self.size, self.first, self.moves, self.shape = folders.tree(scene), {}, {}, {}, []
        self._count(self.nodes, 1, moves)

    def _count(self, ns, at, moves):
        for n in ns:
            x = n[1]
            self.first[x] = at
            self.shape.append(-1 if n[0] == "OBJ" else len(n[2]))
            self.size[x] = int(listed(x)) if n[0] == "OBJ" else self._count(n[2], at, moves) - at
            self.shape.append(self.size[x])
            at += self.size[x]
            o = owner(n) if moves else None
            fc = curve(o) if o is not None and (n[0] == "COLL" or not able(o)) else None
            if fc:
                self.moves[x] = steps(fc)
        return at

    def total(self):
        return sum(self.size[n[1]] for n in self.nodes)

    def frames(self):
        return sorted({f for q in self.moves.values() for f, _v in q})

    def line(self, x, ns=None, at=1):
        """(voisins de x, numéro du premier)"""
        ns = self.nodes if ns is None else ns
        if any(n[1] == x for n in ns):
            return ns, at
        for n in ns:
            if n[0] == "COLL":
                r = self.line(x, n[2], self.first[n[1]])
                if r:
                    return r
        return None

    def place(self, ns, at, want):
        """Range une fratrie : chacun de « want » prend le numéro voulu, ou le plus proche possible, et les autres se décalent"""
        out, rank = [n for n in ns if n[1] not in want], {n[1]: i for i, n in enumerate(ns)}
        low, last = 0, None
        for n in sorted((n for n in ns if n[1] in want), key=lambda n: (want[n[1]], -rank[n[1]])):
            v = want[n[1]]
            if last is not None and v > last:
                low += 1
            num, best = at + sum(self.size[q[1]] for q in out[:low]), None
            for i in range(low, len(out) + 1):
                gap = abs(num - v)
                if best is None or gap < best[0]:
                    best = gap, i
                if i < len(out):
                    num += self.size[out[i][1]]
            low, last = best[1], v
            out.insert(low, n)
        return out

    def arranged(self, f):
        """L'arbre des calques, rangé comme il l'est à l'image f"""
        now = {x: next((v for g, v in reversed(q) if g <= f + 1e-4), q[0][1]) for x, q in self.moves.items()}
        now = {x: v for x, v in now.items() if v != self.first[x]}      # à son numéro : il est à sa place dans la liste, et se décale comme elle

        def walk(ns, at):
            want = {n[1]: now[n[1]] for n in ns if n[1] in now}
            return [n if n[0] == "OBJ" else (*n[:2], walk(n[2], self.first[n[1]]), *n[3:]) for n in (self.place(ns, at, want) if want else ns)]
        return walk(self.nodes, 1)

    def order(self, f):
        """Les calques du dessus au dessous, à l'image f"""
        def flat(ns):
            return [o for n in ns for o in ([n[1]] if n[0] == "OBJ" else flat(n[2]))]
        return flat(self.arranged(f))

    def orders(self, scene, flat):
        """[(image, calques du dessus au dessous)] à chaque changement ; retenu tant que ni la liste ni les clés ne bougent"""
        sig = self.shape, [(self.first[x], self.size[x], isinstance(x, bpy.types.Collection), q) for x, q in self.moves.items()]
        old = _memo.get(scene.name)
        if old is None or old[0] != sig:
            at = {o: i for i, o in enumerate(flat)}
            old = _memo[scene.name] = sig, [(f, [at[o] for o in self.order(f)]) for f in self.frames() or [scene.frame_start]]
        return [(f, [flat[i] for i in q]) for f, q in old[1]]


def lift(o, z):
    """La profondeur à donner au calque pour qu'il soit à z dans la compo : un parent qui change de rang n'emporte pas ses enfants. z(x) : celle d'un calque empilé, ou None"""
    p = o.parent
    if p is None or o.parent_type != "OBJECT" or any(c.name in PILE for c in o.constraints):
        return z(o)
    chain, s = [], 1.0
    while p is not None and z(p) is None:               # un nul entre les deux
        if p.get("ak_3d") or abs(p.location.z) > 1e-6 or p.parent_type != "OBJECT":
            return z(o)
        chain.append(p)
        p = p.parent
    if p is None:
        return z(o)
    q = p
    while q is not None:
        s *= q.scale.z * (q.matrix_parent_inverse[2][2] if q.parent else 1.0)
        q = q.parent
    here = z(p)
    for q in reversed(chain):
        here += s * q.matrix_parent_inverse[2][3]
        s *= q.scale.z * q.matrix_parent_inverse[2][2]
    m = o.matrix_parent_inverse
    return ((z(o) - here) / s - m[2][3]) / m[2][2] if abs(s) > 1e-6 and abs(m[2][2]) > 1e-6 else z(o)


# ---------------------------------------------------------------- les pilotes
def mine(o):
    return [d for d in o.animation_data.drivers if d.driver.expression == CODE] if o.animation_data else []


def drive(o, path, i, S, f):
    """Une valeur par palier : fixe si elle ne change jamais, sinon en pilote natif"""
    S = [q for n, q in enumerate(S) if not n or abs(q[1] - S[n - 1][1]) > 1e-6]
    head, _s, name = path.rpartition(".")
    d = next((d for d in mine(o) if d.data_path == path and d.array_index == max(i, 0)), None)
    if len(S) < 2:
        if d:
            o.driver_remove(path, i) if i >= 0 else o.driver_remove(path)
    else:
        if d is None:
            d = o.driver_add(path, i) if i >= 0 else o.driver_add(path)
            d.driver.type, d.driver.expression, d.extrapolation = "SCRIPTED", CODE, "CONSTANT"
            for m in list(d.modifiers):
                d.modifiers.remove(m)
        co, P = np.array(S, np.float32).ravel(), d.keyframe_points
        was = np.empty(len(P) * 2, np.float32)
        P.foreach_get("co", was)
        if not np.array_equal(was, co):
            P.clear()
            P.add(len(S))
            P.foreach_set("co", co)
            P.foreach_set("interpolation", [0] * len(S))          # maintenue
            d.update()
            o.update_tag()
    v = next((v for g, v in reversed(S) if g <= f + 1e-4), S[0][1])
    x = o.path_resolve(head) if head else o
    if i >= 0:
        if abs(getattr(x, name)[i] - v) > 1e-4:
            getattr(x, name)[i] = v
    elif abs(getattr(x, name) - v) > 1e-4:
        setattr(x, name, v)


def clean(o, zero=False):
    """Retire nos pilotes de ce calque"""
    for p in [d.data_path for d in mine(o)]:
        o.driver_remove(p, 2) if p == Z else o.driver_remove(p)
        if zero and p == Z:
            o.delta_location[2] = 0


# ---------------------------------------------------------------- tenir à jour
def steady(old, new):
    """Les noms qui n'ont pas bougé les uns par rapport aux autres : la plus longue suite commune"""
    at, tail, back = {n: i for i, n in enumerate(new)}, [], {}
    ends = []
    for n in old:
        if n in at:
            i = bisect_left(tail, at[n])
            back[n] = ends[i - 1] if i else None
            tail[i:i + 1], ends[i:i + 1] = [at[n]], [n]
    out, n = set(), ends[-1] if ends else None
    while n is not None:
        out.add(n)
        n = back[n]
    return out


def follow(scene, P):
    """Un calque ajouté, retiré ou déplacé change les numéros de la liste : ceux des clés suivent, pour que chacun garde ses voisins"""
    now = [o for o in folders.flat(P.nodes) if listed(o)]
    names = [o.name for o in now]
    try:
        old = json.loads(scene.get(FLAG) or "[]")
    except (TypeError, ValueError):
        old = []
    if old == names:
        return False
    scene[FLAG] = json.dumps(names, ensure_ascii=False)
    A, B = set(old), set(names)
    if not old or len(old) == len(names) and all(a == b or a not in B and b not in A for a, b in zip(old, names)):
        return False                                    # premier passage, ou calques renommés
    inside, done = {}, False
    for c in P.first:
        if isinstance(c, bpy.types.Collection):
            inside[c] = {o.name for o in c.all_objects}
    for x, q in P.moves.items():
        own = inside.get(x) or {x.name}
        if not isinstance(x, bpy.types.Collection) and x.name not in A:
            continue                                    # une copie : ses numéros viennent d'arriver avec elle
        O, L = [n for n in old if n not in own], [n for n in names if n not in own]
        S = steady(O, L)
        at = {n: i for i, n in enumerate(L) if n in S}
        home, shift = min((old.index(n) for n in own if n in A), default=-1) + 1, {}
        for v in {v for _f, v in q}:
            k = max(0, min(len(O), v - 1))              # la place visée est entre O[k - 1] et O[k]
            below = next((at[n] for n in O[k:] if n in at), None)
            above = next((at[n] for n in reversed(O[:k]) if n in at), None)
            new = sum(1 for i, n in enumerate(L) if n not in S and (i < below if below is not None else above is not None and i < above))
            to = P.first[x] if v == home else v + new - sum(1 for n in O[:k] if n not in S)      # « à sa place » le reste
            if to != v:
                shift[v] = to
        fc = curve(owner(["COLL", x] if x in inside else ["OBJ", x]))
        if shift and fc.driver is None:
            for k in fc.keyframe_points:
                k.co.y = shift.get(round(k.co.y), k.co.y)
            fc.update()
            done = True
    return done


def sync(scene):
    """Pose la pile dans le temps. Remplace layers.sync_stack dès qu'un calque de la compo a un Index"""
    from .layers import STEP
    if _busy[0] or scene.library or not T():
        return
    _busy[0] = True
    try:
        own = [o for o in scene.objects if o is not None and KEY in o]
        for o in own:
            fc = curve(o)
            if fc and fc.driver is None and any(k.interpolation != "CONSTANT" for k in fc.keyframe_points):
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"        # entre deux numéros, il n'y a rien
                fc.update()
        P = Plan(scene)
        flat = folders.flat(P.nodes)
        if any(b.ak_ordre < a.ak_ordre for a, b in zip(flat, flat[1:])):
            folders.commit(scene, P.nodes)              # un calque s'est glissé au milieu d'un dossier
        if own and follow(scene, P):
            P = Plan(scene)
        for o in own:                                   # sans clé, l'Index n'est que le numéro du calque dans la liste
            x = precomp.folder(o, scene) if precomp.is_ctl(o) else o
            if x in P.first and x not in P.moves and o[KEY] != P.first[x] and not keyed(o):
                o[KEY] = P.first[x]
        pile = {o for o in flat if o.get("ak_calque") and not o.get("ak_3d")}
        f = scene.frame_current
        n, S = len(pile), {o: [] for o in pile}
        backs = [(k[precomp.BACK], pile.intersection(c.all_objects)) for c in scene.collection.children_recursive for k in [precomp.ctl(c)] if k and k.get(precomp.BACK)]
        under, kids = {b: [] for b, _q in backs}, {o for o in pile if o.parent is not None}
        for g, line in P.orders(scene, flat):
            W = {o: (n - i) * STEP for i, o in enumerate(o for o in line if o in pile)}
            g -= .5                                     # une demi-image avant : le flou de mouvement ne mêle pas les deux ordres
            for o in pile:
                S[o].append((g, lift(o, W.get) if o in kids else W[o]))
            for b, q in backs:                          # l'ombre et les copies d'un dossier : juste derrière son calque le plus bas
                under[b].append((g, min((W[o] for o in q), default=STEP) - STEP / 2))
        for o, q in (*S.items(), *under.items()):
            drive(o, Z, 2, q, f)
            for c in o.constraints:
                if c.name in PILE:
                    for k in ("min_z", "max_z"):
                        drive(o, f'constraints["{bpy.utils.escape_identifier(c.name)}"].{k}', -1, q, f)
        for o in scene.objects:
            if o is not None and o not in S and o not in under and mine(o):
                clean(o, True)
        if not own and FLAG in scene:                   # plus personne ne s'en sert
            del scene[FLAG]
    finally:
        _busy[0] = False


@bpy.app.handlers.persistent
def _watch(scene, *_a):
    """Une clé, un calque ou un dossier vient de changer"""
    try:
        if not _busy[0] and hasattr(scene, "objects") and FLAG in scene and bpy.context.mode == "OBJECT" and not bpy.app.is_job_running("RENDER"):
            sync(scene)
    except ReferenceError:
        pass


@bpy.app.handlers.persistent
def _before(*_a):
    """Avant un rendu ou un enregistrement"""
    for s in bpy.data.scenes:
        if s.get("ak_compo") and used(s):
            sync(s)


# ---------------------------------------------------------------- la ligne « Index » de la timeline
def shift(o):
    """Un dossier ouvert seul recommence sa liste à 1 : l'Index y suit les numéros qu'on voit"""
    s = bpy.context.scene
    dans = precomp.inside(s)
    if dans is None or precomp.ctl(dans) == o or o.name not in dans.all_objects:
        return 0
    return Plan(s, False).first.get(dans, 1) - 1


def get(o):
    return int(o.get(KEY, 1)) - shift(o)


def put(o, v):
    """Avec des clés, la valeur du moment ; sans clé, le calque change de place dans la liste"""
    s = bpy.context.scene
    P = Plan(s, False)
    v = max(1, min(P.total(), round(v) + shift(o)))
    x = precomp.folder(o, s) if precomp.is_ctl(o) else o
    if keyed(o) or P.line(x) is None:
        o[KEY] = v
        o.update_tag()
        return
    ns, at = P.line(x)
    new = P.place(ns, at, {x: v})
    if [n[1] for n in new] != [n[1] for n in ns]:
        ns[:] = new
        folders.commit(s, P.nodes)
        sync(s)


def key(o, f, v=None):
    """Pose une clé d'Index à l'image f ; v None : sa place dans la liste"""
    s = bpy.context.scene
    x = precomp.folder(o, s) if precomp.is_ctl(o) else o
    if v is None:
        v = Plan(s, False).first.get(x, 1)
    o[KEY] = int(v)
    o.id_properties_ui(KEY).update(min=1, description="Numéro du calque dans la pile. 1 : devant tous les autres")
    o.keyframe_insert(PATH, frame=f)
    sync(s)


def watch(o, f):
    """Le chronomètre : une première clé, ou plus aucune (le calque retrouve sa place dans la liste)"""
    from .mouse import _drop
    if T().curves_for(o, PATH):
        _drop(o, PATH)
        o.update_tag()
        sync(bpy.context.scene)
    else:
        key(o, f)


def off(o):
    from . import exprs, links
    if exprs.rec(o, PATH):
        links.remove(o, PATH, keep=False)
    if o.animation_data and T().curves_for(o, PATH):
        from .mouse import _drop
        _drop(o, PATH)
    if KEY in o:
        del o[KEY]
    T().show(o, [p for p in T().shown(o) if p != PATH])


DO = (("ANIM", "Animer l'ordre", "Ajoute la propriété Index, avec une première clé : le calque peut passer devant ou derrière les autres en cours de route"),
      ("FRONT", "Passer devant à partir d'ici", "Pose une clé d'Index : le calque passe devant tous les autres. Dans un dossier, devant ceux du dossier"),
      ("BACK", "Passer derrière à partir d'ici", "Pose une clé d'Index : le calque passe derrière tous les autres. Dans un dossier, derrière ceux du dossier"),
      ("HOME", "Reprendre sa place à partir d'ici", "Pose une clé d'Index : le calque revient à son numéro dans la liste"),
      ("OFF", "Ne plus animer l'ordre", "Retire la propriété Index et ses clés : seule la liste décide"))


class AK_OT_index(bpy.types.Operator):
    "Faire passer un calque devant ou derrière les autres en cours de route"
    bl_idname = "nemo_kit.index"
    bl_label = "Animer l'ordre"
    bl_options = {"REGISTER", "UNDO"}
    do: EnumProperty(name="Action", items=DO)

    @classmethod
    def description(cls, _context, p):
        return p.bl_rna.properties["do"].enum_items[p.do].description

    @classmethod
    def poll(cls, context):
        return bool(T()) and in_comp(context.scene) and context.mode == "OBJECT" and bool(context.selected_objects)

    def execute(self, context):
        t, s, f = T(), context.scene, context.scene.frame_current
        L, no = [o for o in t.picked_layers(context) if precomp.LOW not in o], ""
        good = [o for o in L if not able(o)]
        if self.do == "OFF":
            for o in L:
                off(o)
            sync(s)
        elif not good:
            self.report({"WARNING"}, able(L[0]) if L else "Choisir d'abord un calque")
            return {"CANCELLED"}
        else:
            P = Plan(s, False)
            for o in good:
                x = precomp.folder(o, s) if precomp.is_ctl(o) else o
                if P.line(x) is None:
                    continue
                ns, at = P.line(x)
                v = {"FRONT": at, "BACK": at + sum(P.size[n[1]] for n in ns) - P.size[x]}.get(self.do, P.first[x])
                if self.do in {"FRONT", "BACK"} and not keyed(o) and f > s.frame_start:
                    key(o, s.frame_start)               # avant cette image, sa place habituelle
                if self.do != "ANIM" or not keyed(o):
                    key(o, f, v)
                t.show(o, {*t.shown(o), PATH})
            if len(good) < len(L):
                no = next(able(o) for o in L if able(o))
                self.report({"INFO"}, no)
        t.redraw()
        return {"FINISHED"}


class AK_MT_index(bpy.types.Menu):
    bl_label = "Ordre dans le temps"

    def draw(self, context):
        l, o = self.layout, context.object
        has = o is not None and KEY in o
        why = able(o) if o is not None else "Choisir d'abord un calque"
        if why and not has:
            l.label(text=why, icon="INFO")
            return
        for k, name, _d in DO:
            if k == "ANIM" and has or k == "OFF" and not has:
                continue
            if k == "OFF":
                l.separator()
            l.operator("nemo_kit.index", text=name).do = k


FIND = [("Animer l'ordre d'un calque", "Index, layer order, z-order, stacking, passer devant, passer derrière, ordre des calques", "nemo_kit.index", {"do": "ANIM"}, 0),
        ("Passer devant à partir d'ici", "Bring to front, ordre, index", "nemo_kit.index", {"do": "FRONT"}, 0), ("Passer derrière à partir d'ici", "Send to back, ordre, index", "nemo_kit.index", {"do": "BACK"}, 0)]
classes = (AK_OT_index, AK_MT_index)
HOOKS = (("depsgraph_update_post", _watch), ("render_init", _before), ("save_pre", _before))


def register():
    for c in classes:
        bpy.utils.register_class(c)
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
