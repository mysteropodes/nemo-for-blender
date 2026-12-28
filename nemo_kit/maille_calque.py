"""Rive Mesh pour Blender : un calque image posé sur un maillage léger qui suit son contour, plié par de vrais os Blender.
Tout reste natif : le maillage se retouche en mode Édition, les poids au pinceau de Blender, les os se posent et s'animent en mode Pose."""
import zlib
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from . import maille, maille_poids, maille_trace
from .comp import PX
from .fx_noeuds import image_node
from .reperes import T

# jamais « AK … » : refaire les effets d'un calque enlève tout ce qui commence ainsi
MOD, PLAN, REPOS, RANG = "NK Mesh", "ak_maille_plan", "ak_maille_repos", "ak_rang"
AVANT, POSE, TRIS = "ak_avant", "ak_pose", "ak_tris"    # sur un maillage élargi : où était chaque point, où l'élargissement l'a mis, et ses triangles


def able(o):
    n = image_node(o) if o is not None and o.type == "MESH" else None
    return bool(n and n.image.source not in {"MOVIE", "SEQUENCE"} and n.image.size[0] and n.image.channels == 4)


# ---------------------------------------------------------------- pixels de l'image ↔ calque
class Frame:                                            # le rectangle de l'image dans le calque : pixels (y vers le bas) ↔ unités du calque

    def __init__(self, o):
        me = o.get(PLAN) or o.data
        P = np.array([v.co[:2] for v in me.vertices], float)
        self.lo, self.hi, self.size = P.min(0), P.max(0), np.array(image_node(o).image.size, float)
        self.one = (self.hi - self.lo) / self.size

    def px(self, P):
        P = np.asarray(P, float).reshape(-1, 2)
        return np.stack(((P[:, 0] - self.lo[0]) / self.one[0], (self.hi[1] - P[:, 1]) / self.one[1]), 1)

    def units(self, V):
        V = np.asarray(V, float).reshape(-1, 2)
        return np.stack((self.lo[0] + V[:, 0] * self.one[0], self.hi[1] - V[:, 1] * self.one[1]), 1)

    def uv(self, V):
        return np.stack((V[:, 0] / self.size[0], 1 - V[:, 1] / self.size[1]), 1)


def alpha(o):
    """Transparence de l'image, de haut en bas"""
    im = image_node(o).image
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    return a[3::4].reshape(h, w)[::-1]


def read(o, me=None):
    """Le maillage du calque → (points en pixels, triangles, bord)"""
    me = me or o.data
    V = Frame(o).px([v.co[:2] for v in me.vertices])
    me.calc_loop_triangles()
    F = np.array([t.vertices[:] for t in me.loop_triangles], int).reshape(-1, 3)
    return V, F, maille.border(F)[:, ::-1]              # les triangles font face à la caméra ; dans l'image, y descend : le contour tourne à l'envers d'eux


def dress(o, V, E, old=None, keep=None):
    """Nouveau maillage du calque. old, keep : celui dont on part et les rangs gardés, avec leurs poids"""
    f, F = Frame(o), maille.triangles(V, E)
    me, b = bpy.data.meshes.new(o.data.name), bmesh.new()
    if old:
        b.from_mesh(old)
        b.verts.ensure_lookup_table()
        out = set(range(len(b.verts))) - set(np.asarray(keep).tolist()) if keep is not None else ()
        gone = [b.verts[i] for i in out]
        bmesh.ops.delete(b, geom=list(b.edges), context="EDGES_FACES")
        for v in gone:
            b.verts.remove(v)
    while len(b.verts) < len(V):
        b.verts.new((0, 0, 0))
    b.verts.index_update()
    b.verts.ensure_lookup_table()
    uv, T = b.loops.layers.uv.get("UVMap") or b.loops.layers.uv.new("UVMap"), f.uv(V)
    for v, p in zip(b.verts, f.units(V).tolist()):
        v.co = (*p, 0)
    for t in F.tolist():
        a, c, d = t
        if maille_trace.cross(V[c] - V[a], V[d] - V[a]) > 0:            # y vers le bas : retourné, il fait face à la caméra
            t = [a, d, c]
        face = b.faces.new([b.verts[i] for i in t])
        for q in face.loops:
            q[uv].uv = T[q.vert.index]
    b.to_mesh(me)
    b.free()
    for m in o.data.materials:
        me.materials.append(m)
    return me


def give(o, me):
    old, names = o.data, [g.name for g in o.vertex_groups]
    o.data = me                                         # les noms des groupes sont rangés dans le maillage, les poids n'en gardent que le rang
    while len(o.vertex_groups) > len(names):
        o.vertex_groups.remove(o.vertex_groups[-1])
    for k, n in enumerate(names):
        g = o.vertex_groups[k] if k < len(o.vertex_groups) else o.vertex_groups.new(name=n)
        if g.name != n:
            g.name = n
    if not old.users:
        bpy.data.meshes.remove(old)
    o.update_tag()


# ---------------------------------------------------------------- les gestes
def trace(o, detail=.5, concavity=.5, uniform=.5, seuil=.5, marge=0.0):
    """Contour automatique. Les os restent, leurs poids se refont"""
    L = maille_trace.trace(alpha(o), detail, concavity, uniform, seuil, marge)
    if not L:
        return "L'image est entièrement transparente"
    if PLAN not in o:
        o[PLAN] = o.data
    o.pop(REPOS, None)
    give(o, dress(o, *maille.rim(L)))
    weigh(o)
    return None


def rebuild(o):
    """Refait le maillage avec les réglages du calque. Renvoie ce qui l'empêche, ou None"""
    q = o.ak_maille
    said = trace(o, q.detail, q.creux, q.regulier, q.seuil, q.marge)
    if said:
        return said
    for _ in range(q.dedans):
        fill(o)
    weigh(o, q.souple)
    if q.large:
        widen(o, q.large)
    return None


def fill(o):
    """Ajoute des sommets à l'intérieur. Ceux qui existent gardent leurs poids"""
    freeze(o)
    V, _F, E = read(o)
    n, V = len(V), maille.fill(V, E)
    give(o, dress(o, V, E, o.data))
    weigh(o, o.ak_maille.souple, only=range(n, len(V)))


def widen(o, amount):
    """Élargit (1 = un quart du plus grand côté) ou resserre le contour, sans rien perdre : 0 redonne exactement le maillage de départ"""
    rest = carry(o)
    if abs(amount) < 1e-6:
        if rest is not o.data:
            give(o, rest)
        o.pop(REPOS, None)
        return
    V, F, E = read(o, rest)
    W, E, keep = maille.widen(V, E, amount)
    o[REPOS] = rest
    me = dress(o, W, E, rest, keep)
    me.attributes.new(RANG, "INT", "POINT").data.foreach_set("value", keep.astype(np.int32))
    A, B = (np.array([v.co[:] for v in q.vertices], np.float32).reshape(-1, 3) for q in (rest, me))
    for n, v in ((AVANT, A[keep]), (POSE, B)):
        me.attributes.new(n, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", v.ravel())
    me[TRIS] = _tris(me)
    give(o, me)


def _tris(me):
    return zlib.crc32(np.array([len(me.vertices), *(i for f in me.polygons for i in f.vertices)], np.int32).tobytes()) & 0x7FFFFFFF


def _lit(me, n):
    v = np.zeros(len(me.vertices) * 3, np.float32)
    me.attributes[n].data.foreach_get("vector", v)
    return v.reshape(-1, 3)


def carry(o):
    """Le maillage d'avant l'élargissement, avec les points et les poids retouchés depuis"""
    rest = o.get(REPOS)
    if rest is None:
        return o.data
    at, moved = o.data.attributes.get(RANG), None
    if o.mode != "EDIT" and AVANT in o.data.attributes and POSE in o.data.attributes:
        moved = np.array([v.co[:] for v in o.data.vertices], np.float32).reshape(-1, 3) - _lit(o.data, POSE)
        if o.data.get(TRIS) != _tris(o.data):           # des points ajoutés ou retirés : c'est ce maillage-là, ramené avant l'élargissement
            P = _lit(o.data, AVANT) + moved
            rest = o.data.copy()
            rest.vertices.foreach_set("co", P.ravel())
            bare(rest)
            rest.update()
            return rest
    if at:
        b, c = bmesh.new(), bmesh.new()
        b.from_mesh(o.data)
        c.from_mesh(rest)
        new, old = b.verts.layers.deform.verify(), c.verts.layers.deform.verify()
        rank = b.verts.layers.int[RANG]
        c.verts.ensure_lookup_table()
        for v in b.verts:
            q = c.verts[v[rank]][old]
            q.clear()
            for k, w in v[new].items():
                q[k] = w
            if moved is not None and abs(moved[v.index]).max() > 1e-6:
                c.verts[v[rank]].co += Vector(moved[v.index].tolist())
        c.to_mesh(rest)
        b.free()
        c.free()
    return rest


def freeze(o):
    """La forme affichée devient la forme de départ"""
    o.pop(REPOS, None)
    bare(o.data)


def bare(me):
    for n in (RANG, AVANT, POSE):
        if n in me.attributes:
            me.attributes.remove(me.attributes[n])
    me.pop(TRIS, None)


def armature(o):
    m = o.modifiers.get(MOD)
    return m.object if m and m.type == "ARMATURE" else None


def bones(o):
    """Os au repos, en pixels de l'image : [(nom, début, bout)]"""
    x = armature(o)
    if x is None:
        return []
    f, M = Frame(o), o.matrix_local.inverted() @ x.matrix_local if x.parent != o else x.matrix_local
    return [(b.name, *f.px([(M @ b.head_local)[:2], (M @ b.tail_local)[:2]])) for b in x.data.bones if b.use_deform]


def add_bones(context, o, chain):
    """chain : [(rang du parent, nom d'un os déjà là, ou -1, début, bout)] en pixels de l'image. Un os enfant part du bout de son parent"""
    x, f, layer = armature(o), Frame(o), context.view_layer
    if x is None:
        x = bpy.data.objects.new(f"Os – {o.name}", bpy.data.armatures.new(f"Os – {o.name}"))
        (o.users_collection[0] if o.users_collection else context.collection).objects.link(x)
        x.parent, x.show_in_front, x.data.display_type = o, True, "STICK"
        if hasattr(x, "ak_ordre"):
            x.ak_ordre = o.ak_ordre
    was, chosen = layer.objects.active, list(context.selected_objects)
    layer.objects.active = x
    bpy.ops.object.mode_set(mode="EDIT")
    made, first = [], len(x.data.edit_bones)
    try:
        for up, a, b in chain:
            e = x.data.edit_bones.new(f"Os {first + len(made) + 1}")
            e.parent = x.data.edit_bones[up] if isinstance(up, str) else made[up] if up >= 0 else None
            e.head = e.parent.tail if e.parent else (*f.units(a)[0], 0)
            e.tail = (*f.units(b)[0], 0)
            e.align_roll((0, 0, 1))                     # tourner autour de Z : dans le plan du calque
            made.append(e)
        names = [e.name for e in made]
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    for n in names:
        p = x.pose.bones[n]
        p.rotation_mode, p.lock_rotation, p.lock_location = "XYZ", (True, True, False), (False, False, True)
        if n not in o.vertex_groups:
            o.vertex_groups.new(name=n)
    if o.modifiers.get(MOD) is None:
        m = o.modifiers.new(MOD, "ARMATURE")
        m.object, m.use_vertex_groups, m.use_bone_envelopes = x, True, False
        o.modifiers.move(len(o.modifiers) - 1, 0)       # avant les effets
    for q in context.selected_objects:
        q.select_set(q in chosen)
    layer.objects.active = was
    weigh(o, o.ak_maille.souple)
    return [x.pose.bones[n] for n in names]


def twin(old, new, rig=None):
    """Un calque dupliqué emporte ses propres os et ses propres poids. rig : ses os, s'ils sont déjà copiés (dossier entier)"""
    x = armature(old)
    if PLAN not in old:
        return
    if new.data == old.data:
        new.data = old.data.copy()
    if REPOS in new:
        new[REPOS] = old[REPOS].copy()
    if x is None:
        return
    if rig is None:
        rig = x.copy()
        rig.data = x.data.copy()
        if x.animation_data and x.animation_data.action:
            rig.animation_data.action = x.animation_data.action.copy()
        (new.users_collection[0] if new.users_collection else bpy.context.collection).objects.link(rig)
        rig.parent, rig.matrix_parent_inverse, rig.name = new, x.matrix_parent_inverse, f"Os – {new.name}"
        if hasattr(rig, "ak_ordre"):
            rig.ak_ordre = new.ak_ordre
    new.modifiers[MOD].object = rig


def along(items):
    """Des calques qu'on range ailleurs, avec les os de leurs images"""
    out = list(items)
    for o in items:
        x = armature(o) if isinstance(o, bpy.types.Object) else None
        if x is not None and x not in out:
            out.insert(out.index(o) + 1, x)
    return out


def drop_bone(context, o, name):
    """Retire un os. Ceux qu'il portait passent à son parent"""
    x, layer = armature(o), context.view_layer
    if len(x.data.bones) == 1:
        o.modifiers.remove(o.modifiers[MOD])
        a = x.data
        bpy.data.objects.remove(x)
        if not a.users:
            bpy.data.armatures.remove(a)
    else:
        was = layer.objects.active
        for f in [f for f in T().curves_of(x) if f'"{bpy.utils.escape_identifier(name)}"' in f.data_path]:
            T().drop_curve(x, f)
        layer.objects.active = x
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            e = x.data.edit_bones[name]
            for q in e.children:
                q.use_connect, q.parent = False, e.parent
            x.data.edit_bones.remove(e)
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")
        layer.objects.active = was
    g = o.vertex_groups.get(name)
    if g:
        o.vertex_groups.remove(g)
    weigh(o, o.ak_maille.souple)


def weigh(o, blend=.55, most=4, only=None):
    """Poids automatiques, de tous les sommets ou de ceux de only"""
    B = bones(o)
    if not B:
        return
    V, F, E = read(o)
    W = maille_poids.auto(V, F, E, [b[1:] for b in B], blend, most)
    who = list(range(len(V)) if only is None else only)
    if not who:
        return
    for k, (name, _a, _b) in enumerate(B):
        g = o.vertex_groups.get(name) or o.vertex_groups.new(name=name)
        g.remove(who)
        for i in who:
            if W[i, k] > 0:
                g.add([i], float(W[i, k]), "REPLACE")
    o.data.update()
    o.update_tag()


def undo(o):
    """Redonne le rectangle d'origine. Les os sont enlevés"""
    x, plan = armature(o), o.get(PLAN)
    if o.modifiers.get(MOD):
        o.modifiers.remove(o.modifiers[MOD])
    if x:
        a = x.data
        bpy.data.objects.remove(x)
        if not a.users:
            bpy.data.armatures.remove(a)
    o.vertex_groups.clear()
    if plan:
        give(o, plan)
    for k in (PLAN, REPOS):
        o.pop(k, None)
