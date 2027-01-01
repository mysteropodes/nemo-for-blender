"""Le dossier est une précomp : il a sa position, son échelle, sa rotation, son opacité, sa durée et ses effets.
Tout cela tient sur un objet vide, le « contrôle » du dossier, dont ses calques sont les enfants. On ne le voit jamais comme un calque."""
import bpy
from bpy.props import StringProperty
from mathutils import Matrix, Vector
from . import ancre, caches, curves, fx, fx_pile, jeu, maille_calque, matieres_copie, nul_suit, parents_lus, parents_passages, tl_data
from .attache import attach
from .cadres import tour as box
from .dossier import BACK, EDGE, KEY, LOW, ctl, folder, homes, inner, inside, is_ctl
from .dossier_effets import BLOC, SPREAD, UNDER
from .parents_lus import up
from .precomp_opacite import inherit, under
from .reperes import T, backstage, in_comp, scenes
from .film_marques import FILM, SHEET, studio

fx_pile.FOLDER = SPREAD + UNDER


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


def outside(scene, f):
    """Calques d'un dossier avant son entrée ou après sa sortie"""
    from .temps_lecture import case, clock
    out, at = set(), clock(scene, f)
    for c in scene.collection.children_recursive:
        k = ctl(c)
        if k and k.ak_duree and not k.ak_entree <= case(at(k)) <= k.ak_sortie:
            out.update(c.all_objects)
            out.add(k)
            out.update(k[x] for x in (BACK, SHEET) if k.get(x))
    return out


# ---------------------------------------------------------------- le contrôle
def make(scene, c, now=True):
    """Donne au dossier son contrôle, au centre de la compo comme le point d'ancrage d'une précomp. now=False : on en crée beaucoup, les liens se font après"""
    o = ctl(c)
    if o is None:
        c[KEY] = 0                                      # pendant un dessin Blender refuse d'écrire : autant le savoir avant de fabriquer quoi que ce soit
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


_names = {}


def settle(scene):
    """Tient les liens à jour : chaque calque suit le dossier où il est rangé, et en reçoit opacité et effets"""
    if scene.library or not T() or backstage(scene):
        return False
    where, sets = homes(scene), jeu.settle(scene)
    moved = sets
    here = {c: ctl(c) for c in scene.collection.children_recursive}
    if not any(here.values()) and not any("ak_fxs" in o or is_ctl(o.parent) for o in scene.objects):
        return sets
    root = scene.collection
    for c, k in here.items():
        if k is None:
            continue
        home = where[c][0] if where[c] else root
        for x in (k, k.get(BACK), k.get(SHEET)):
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
        if want is not None and FILM in want and EDGE not in o:
            want = None                                 # filmé par sa caméra, le contenu garde son propre repère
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
            if nul_suit.WHICH in o:
                nul_suit.wire(o)
        bpy.context.view_layer.update()
    def above(x):
        """Les dossiers dont il reçoit opacité et effets : jusqu'à la prochaine compo filmée, dont l'image les reçoit à sa place"""
        out = []
        for q in where.get(x, []):
            k = here.get(q)
            if k is not None and FILM in k:
                break
            if k:
                out.append(k)
        return out
    hold = studio().hold
    for o in scene.objects:
        if o is not None and not inner(o):
            moved |= inherit(o, [] if caches.DRAWN in o else above(o), (scene.render.resolution_x, scene.render.resolution_y))
    for c, k in here.items():
        if k:
            moved |= under(c, k, above(c))
            moved |= hold(scene, c, k, above(c))
    return moved or bool(turn)


def rebuild(k):
    """La pile d'effets du dossier a changé"""
    s = next(iter(scenes(k)), None)
    if s:
        k.update_tag()
        settle(s)
        from .empile import sync_stack
        sync_stack(s)


fx_pile.REFAIRE[:] = [rebuild]


# ---------------------------------------------------------------- effacer, copier
def wipe(scene, c):
    """Supprime un dossier et tout ce qu'il contient"""
    k = ctl(c)
    for x in list(c.children):
        wipe(scene, x)
    for o in [*c.objects, *(x for x in (k and k.get(BACK), k and k.get(SHEET), k) if x)]:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(c)


def drop_ctl(scene, c):
    """Le dossier s'en va, ses calques gardent leur place"""
    k = ctl(c)
    if k is None:
        return
    bpy.context.view_layer.update()
    parents_passages.leave(scene, k)
    for o in [o for o in scene.objects if o and o.parent == k and LOW not in o]:
        attach(o, k.parent if is_ctl(k.parent) else None)
    for x in (k.get(BACK), k.get(SHEET), k):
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
    matieres_copie.suit(n, mats)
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
            T().same_tint(new, n[1])
            new.ak_ouvert, new.ak_hide = n[1].ak_ouvert, n[1].ak_hide
            c.children.link(new)
            twin[n[1]] = new
            k = ctl(n[1])
            if k:
                new[KEY] = t = one(k, c)
                t.name = new.name
                for x in (BACK, SHEET):
                    if x in t:
                        del t[x]
            walk(n[2], new, [])
            out.append(new)
    walk(nodes, home, tops)
    for o, n in [(o, n) for o, n in twin.items() if isinstance(o, bpy.types.Object)]:
        for x in caches.forms(o):                       # un masque part avec son calque
            if x not in twin and n.users_collection:
                one(x, n.users_collection[0])
    for o, n in [(o, n) for o, n in twin.items() if isinstance(o, bpy.types.Object)]:
        if o.parent in twin:
            inv = o.matrix_parent_inverse.copy()
            n.parent = twin[o.parent]
            n.matrix_parent_inverse = inv
        maille_calque.twin(o, n, twin.get(maille_calque.armature(o)))
        for d in n.animation_data.drivers if n.animation_data else ():
            for v in d.driver.variables:
                for t in v.targets:
                    if t.id in twin:
                        t.id = twin[t.id]
        for l in (n.ak_tl_in, n.ak_tl_out, *n.ak_mattes):
            l.obj, l.coll = twin.get(l.obj, l.obj), twin.get(l.coll, l.coll)
        for p in [p for p in n.keys() if p.startswith("fx")]:      # un effet visait un calque copié avec lui
            if isinstance(n[p], (bpy.types.Object, bpy.types.Collection)) and n[p] in twin:
                n[p] = twin[n[p]]
        for m in n.modifiers:                           # un nul tirait un de ses points
            if m.type == "HOOK" and m.object in twin:
                m.object = twin[m.object]
        c = n.constraints.get(nul_suit.ON)              # un nul suivait un de ses points
        if c and c.target in twin:
            c.target = twin[c.target]
        n.ak_masque_choisi = twin.get(o.ak_masque_choisi)
        if "ak_fxs" in n:
            n["ak_fxs"] = "?"                           # à refaire : ses dossiers ont changé
    parents_passages.twin(twin)
    return tops, twin


def redo(scene, twin):
    """Après une copie : chaque copie rebranche ses vidéos, ses effets et ses caches"""
    from . import mattes, rig, temps_video, video_branche
    rig.moved_in(list(twin.items()))
    settle(scene)
    for n in twin.values():
        if isinstance(n, bpy.types.Object) and not inner(n):
            if "ak_start" in n and temps_video.source(n) == n:
                video_branche.bind(n, scene)
            if n.get("ak_fx") or caches.live(n):
                fx.rebuild(n)
    mattes.settle(scene)


def catch(context):
    """Un calque pris dans la compo alors que son dossier est fermé : c'est tout le dossier qu'on prend"""
    scene = context.scene
    if context.mode != "OBJECT" or not in_comp(scene) or not T():
        return False
    where, dans, swap = homes(scene), inside(scene), {}
    for o in context.selected_objects:
        chain = [c for c in where.get(o, []) if ctl(c)] if not inner(o) else []
        if SHEET in o and LOW in o:                     # l'image d'une compo filmée : c'est elle qu'on prend
            chain = [c for c in where.get(o, []) if ctl(c)]
            swap[o] = o.parent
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
    if ancre.on(k):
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
        if not parents_passages.push(o, back):
            o.matrix_parent_inverse = back @ o.matrix_parent_inverse
    k.update_tag()


_busy = []


@bpy.app.handlers.persistent
def _clicked(scene, *_a):
    """Après un clic dans la compo : un dossier fermé se prend en entier"""
    c = bpy.context
    if _busy or not in_comp(c.scene) or getattr(c, "mode", "") != "OBJECT":
        return
    if any(is_ctl(o.parent) and (not inner(o) or SHEET in o) for o in getattr(c, "selected_objects", ()) or ()):
        _busy.append(1)

        def later():
            try:
                if catch(bpy.context):
                    T().redraw()
            finally:
                _busy.clear()
        bpy.app.timers.register(later, first_interval=0)


def _set_whole(k, on):
    if is_ctl(k) and on != bool(k.get(BLOC)):
        k[BLOC] = int(on)
        rebuild(k)


def register():
    bpy.types.Object.ak_entier = bpy.props.BoolProperty(name="D'un bloc", get=lambda o: bool(o.get(BLOC)), set=_set_whole,
                                                        description="Compose d'abord tout le contenu, puis applique l'opacité, le flou et le mode à l'image entière. Sinon, chaque calque les reçoit à part")
    bpy.types.Scene.ak_dans = StringProperty(name="Dossier ouvert seul")
    if not bpy.app.background:
        bpy.app.handlers.depsgraph_update_post.append(_clicked)


def unregister():
    del bpy.types.Object.ak_entier
    if _clicked in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_clicked)
    del bpy.types.Scene.ak_dans
