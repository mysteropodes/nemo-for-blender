"""Animer l'ordre des calques : la propriété « Index » fait passer un calque ou un dossier devant ou derrière les autres, avec des clés toujours maintenues.
La valeur est le numéro visé dans la liste (colonne N°). Le rang de chacun est calculé une fois, puis posé en pilotes natifs sur la profondeur
des calques qui changent de place : la lecture ne coûte rien de plus, et le fichier rend juste même sur un Blender sans Nemo Kit."""
import json
import math
from bisect import bisect_left
import numpy as np
import bpy
from . import dossier, dossiers_lus, dossiers_lus as folders
from .reperes import T, en_pile, range_3d
from .film_marques import FILM, SHEET, shots
from .fx_noeuds import BOX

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
    return Plan(scene).arranged(scene.frame_current) if used(scene) else dossiers_lus.tree(scene)


def listed(o):
    """A-t-il un numéro dans la liste ?"""
    return not (o.get("ak_camera") and o.data.type == "ORTHO" or dossier.inner(o) or "ak_os" in o and o.parent and not o.parent.ak_rig.listed)


def owner(n):
    """L'objet qui porte la propriété : le calque, ou le contrôle du dossier"""
    return n[1] if n[0] == "OBJ" else dossier.ctl(n[1])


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
    if dossier.is_ctl(o):
        return ""
    if o.get("ak_3d") or o.get("ak_volume"):
        return "Un calque 3D passe devant ou derrière selon sa profondeur Z : c'est elle qu'il faut animer"
    if o.get("ak_adjust"):
        return "Un calque d'effets agit sur ce qui est dessous : son rang se change dans la liste, il ne s'anime pas"
    return "" if o.get("ak_calque") else "Ce calque ne se voit pas au rendu : son rang ne change rien à l'image"


# ---------------------------------------------------------------- le rang de chacun
class Plan:                                             # l'arbre des calques, et l'ordre de la pile à n'importe quelle image
    def __init__(self, scene, moves=True):
        self.nodes, self.size, self.first, self.moves, self.shape = dossiers_lus.tree(scene), {}, {}, {}, []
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


def low(k, z):
    """La profondeur du calque le plus bas d'une compo faite d'un seul calque : en 3D, ce calque reste exactement dans le plan de la compo posée"""
    c = dossier.folder_any(k)
    return min((v for v in map(z, c.all_objects) if v is not None), default=0) if c else 0


def posee_3d(k):
    """Une compo posée, passée en 3D sans quitter son rang"""
    return BOX in k and dossier.is_ctl(k) and FILM not in k and range_3d(k)


def plan(k, z):
    """Le rang que porte la compo posée elle-même ; celui de ses calques se compte alors à partir de lui"""
    return low(k, z) if posee_3d(k) else 0


def tenue(o):
    """L'échelle en profondeur de ce calque quand il est à sa taille : celle qu'il garde le plus longtemps. Celle de l'image où l'on est changerait le rang de ses enfants à chaque passage de la tête de lecture, et le fausserait ailleurs"""
    c = next((c for c in T().curves_of(o) if c.data_path == "scale" and c.array_index == 2), None) if o.animation_data else None
    if c is None or len(c.keyframe_points) < 2:
        return o.scale.z
    a, b = c.keyframe_points[0].co.x, c.keyframe_points[-1].co.x
    n = b - a                                           # autant d'images avant et après ses clés : il y reste immobile
    V = [round(c.evaluate(a - n + 3 * n * i / 240), 3) for i in range(241)]
    grand = max(map(abs, V))
    V = [v for v in V if abs(v) > grand / 10]           # presque invisible : son rang n'importe pas
    return max(set(V), key=lambda v: (V.count(v), v)) if V else o.scale.z


def lift(o, z):
    """La profondeur à donner au calque pour qu'il soit à z dans la compo : un parent qui change de rang n'emporte pas ses enfants. z(x) : celle d'un calque empilé, ou None"""
    p = o.parent
    if p is None or o.parent_type != "OBJECT" or any(c.name in PILE for c in o.constraints):
        return z(o)
    chain, s = [], 1.0
    while p is not None and z(p) is None:               # un nul entre les deux
        if p.get("ak_3d") or abs(p.location.z) > 1e-6 or p.parent_type != "OBJECT":
            return z(o) - (low(p, z) if BOX in p and p.get("ak_3d") else 0)
        chain.append(p)
        p = p.parent
    if p is None:
        return z(o)
    q = p
    while q is not None:
        s *= tenue(q) * (q.matrix_parent_inverse[2][2] if q.parent else 1.0)
        q = q.parent
    here = z(p)
    for q in reversed(chain):
        here += s * q.matrix_parent_inverse[2][3]
        s *= tenue(q) * q.matrix_parent_inverse[2][2]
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
    now = [o for o in dossiers_lus.flat(P.nodes) if listed(o)]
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
        flat = dossiers_lus.flat(P.nodes)
        if any(b.ak_ordre < a.ak_ordre for a, b in zip(flat, flat[1:])):
            dossiers_lus.commit(scene, P.nodes)              # un calque s'est glissé au milieu d'un dossier
        if own and follow(scene, P):
            P = Plan(scene)
        for o in own:                                   # sans clé, l'Index n'est que le numéro du calque dans la liste
            x = dossier.folder(o, scene) if dossier.is_ctl(o) else o
            if x in P.first and x not in P.moves and o[KEY] != P.first[x] and not keyed(o):
                o[KEY] = P.first[x]
        pile = {o for o in flat if en_pile(o)}
        f = scene.frame_current
        n, S = len(pile), {o: [] for o in pile}
        poses = [k for k in scene.objects if k is not None and posee_3d(k)]
        backs = [(k, k[dossier.BACK], pile.intersection(c.all_objects)) for c in scene.collection.children_recursive for k in [dossier.ctl(c)] if k and k.get(dossier.BACK)]
        films = [(k[SHEET], pile.intersection(c.all_objects), set(folders.flat(folders.branch(P.nodes, c) or ()))) for c in scene.collection.children_recursive for k in [dossier.ctl(c)] if k and FILM in k and k.get(SHEET)]
        away = shots(scene)
        under, kids = {**{b: [] for _k, b, _q in backs}, **{b: [] for b, *_q in films}, **{k: [] for k in poses}}, {o for o in pile if o.parent is not None}
        for g, line in P.orders(scene, flat):
            W = {o: (n - i) * STEP for i, o in enumerate(o for o in line if o in pile)}
            g -= .5                                     # une demi-image avant : le flou de mouvement ne mêle pas les deux ordres
            for p, q, every in films:                   # la feuille d'une compo filmée tient le rang de ce qu'elle contient
                i = next((sum(x in pile for x in line[:n_]) for n_, x in enumerate(line) if x in every), n)
                under[p].append((g, min((W[o] for o in q), default=(n - i + .5) * STEP)))
            low = {}
            for o in pile:                              # chez elle, sa pile part d'en bas
                if o in away:
                    low[away[o]] = min(low.get(away[o], 1e9), W[o])
            W = {o: z - low[away[o]] + STEP if o in away else z for o, z in W.items()}
            for o in pile:
                S[o].append((g, lift(o, W.get) if o in kids else W[o]))
            for k in poses:
                under[k].append((g, lift(k, {**W, k: plan(k, W.get)}.get)))
            for k, b, q in backs:                       # l'ombre et les copies d'un dossier : juste derrière son calque le plus bas
                under[b].append((g, min((W[o] for o in q), default=STEP) - STEP / 2 - plan(k, W.get)))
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
    dans = dossier.inside(s)
    if dans is None or dossier.ctl(dans) == o or o.name not in dans.all_objects:
        return 0
    return Plan(s, False).first.get(dans, 1) - 1


def get(o):
    return int(o.get(KEY, 1)) - shift(o)


def put(o, v):
    """Avec des clés, la valeur du moment ; sans clé, le calque change de place dans la liste"""
    s = bpy.context.scene
    P = Plan(s, False)
    v = max(1, min(P.total(), round(v) + shift(o)))
    x = dossier.folder(o, s) if dossier.is_ctl(o) else o
    if keyed(o) or P.line(x) is None:
        o[KEY] = v
        o.update_tag()
        return
    ns, at = P.line(x)
    new = P.place(ns, at, {x: v})
    if [n[1] for n in new] != [n[1] for n in ns]:
        ns[:] = new
        dossiers_lus.commit(s, P.nodes)
        sync(s)


def key(o, f, v=None):
    """Pose une clé d'Index à l'image f ; v None : sa place dans la liste"""
    s = bpy.context.scene
    x = dossier.folder(o, s) if dossier.is_ctl(o) else o
    if v is None:
        v = Plan(s, False).first.get(x, 1)
    o[KEY] = int(v)
    o.id_properties_ui(KEY).update(min=1, description="Numéro du calque dans la pile. 1 : devant tous les autres")
    o.keyframe_insert(PATH, frame=f)
    sync(s)


def watch(o, f):
    """Le chronomètre : une première clé, ou plus aucune (le calque retrouve sa place dans la liste)"""
    from .courbes import _drop
    if T().curves_for(o, PATH):
        _drop(o, PATH)
        o.update_tag()
        sync(bpy.context.scene)
    else:
        key(o, f)


STEP = 0.01     # écart de profondeur entre deux calques


HOOKS = (("depsgraph_update_post", _watch), ("render_init", _before), ("save_pre", _before))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
