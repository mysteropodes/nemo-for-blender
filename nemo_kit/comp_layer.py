"""Une compo posée dans une autre, comme un calque.
C'est un dossier (precomp.py) dont le contenu reste le reflet des calques d'une autre compo, l'« origine ». Un reflet partage les clés et le dessin de son calque
d'origine ; il a sa propre matière, et l'heure de son dossier (folder_time.py) : la même compo sert donc plusieurs fois, à des moments et des vitesses différents.
Tout est fait d'objets ordinaires de Blender : la vue et le rendu sont les mêmes, et le fichier s'ouvre sans le kit.
Un calque modifié, d'un côté ou de l'autre, est reconnu à son empreinte : le changement remonte à l'origine, puis redescend dans toutes ses utilisations.
Ici : accorder, poser, détacher, annuler, veiller. À côté : comp_lien.py (qui montre quoi), comp_empreinte.py (ce qui a changé), comp_copie.py (copier), comp_cadre.py (cadre et durées)."""
import functools
import bpy
from mathutils import Matrix
from . import apercu_cles, dossier, dossier_effets, dossiers_lus, expose_habit, film_marques, folder_time, folders, precomp, temps_lecture
from .comp_cadre import _clockwork, _spans, crop, ensure_frame
from .comp_copie import _deep, _transfer
from .comp_empreinte import sign
from .comp_lien import HERE, _living, every, links, mine, plan, scan
from .comp_lu import COMP, CROP, FRAME, IPS, KNOWN, LINKS, NAMED, OF, PLAN, SEEN, TITLE, comp_of, host, loops, shown, uses
from .folder_time import start
from .reperes import T, backstage, gesture, in_comp
from .film_marques import FILM, filmed_

_busy = [False]
_prints = {}                                            # empreintes déjà lues pendant cette mise d'accord
_out = []                                               # [(calque sorti d'une compo posée, son nom là-bas)]
came = {}                                               # {compo ouverte : compo d'où l'on vient}


# ---------------------------------------------------------------- tenir d'accord
def _names(link):
    """Un reflet renommé renomme son origine ; une origine renommée, ses reflets"""
    from . import renommer
    done = False
    for m, s in link.items():
        a = dossier.folder_any(m) if dossier.is_ctl(m) else m
        b = dossier.folder_any(s) if dossier.is_ctl(s) else s
        if a is None or b is None:
            continue
        mine, its = list(m.get(NAMED) or ("", ""))
        if mine and a.name != mine:
            renommer.rename([(b, a.name), (a, a.name)])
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
    A, B = scan(scene, k), scan(s, eyes=filmed_(k))
    link, first = links(s, A), PLAN not in k
    if up and first:
        return False
    if first:
        link = {}

    def prints(o):
        q = o.session_uid, o in link
        if q not in _prints:
            _prints[q] = expose_habit.seen(o, q[1])
        return _prints[q]

    def forget(L):
        """Seuls ces calques et leurs pendants ont changé : l'empreinte des autres tient toujours"""
        for q in (q for m in L for q in (m, link.get(m)) if q is not None):
            _prints.pop((q.session_uid, True), None)
            _prints.pop((q.session_uid, False), None)
    if up:
        own = expose_habit.before(k, link, every(A))    # ses réglages exposés restent ici
        moved = mine(A) != k[PLAN]
        done = _names(link)
        if done:
            expose_habit.bare(link)
        if done or own:
            _prints.clear()
        diff = {m for m in link if SEEN in m and m[SEEN][1] != prints(m)}
        if moved:
            A = _living(A, s)
            known = set(link.values())
            late = [n for n in B if (n[1] if n[0] == "OBJ" else dossier.ctl(n[1])) not in known and not _gone(k, n)]       # ajouté là-bas entre-temps
            _transfer(A + late, s, None, {**link, **{x: x for x in every(late)}}, diff, True, k)
        elif diff:
            forget(diff)
            _transfer(A, s, None, dict(link), diff, True, k, False)
        else:
            if done:
                k[PLAN] = mine(A)
            return done or own
        if moved:
            _prints.clear()
    else:
        diff = {x for m, x in link.items() if list(m.get(SEEN) or ("", ""))[0] != prints(x)}
        same = not first and plan(A, link) == plan(B)
        if same and not diff:
            if _names(link):
                k[PLAN] = mine(A)
            return False
        expose_habit.bare(link, {m for m, x in link.items() if x in diff})
        forget([m for m, x in link.items() if x in diff])
        _transfer(B, scene, dossier.folder(k, scene), {x: m for m, x in link.items()}, diff, False, k, not same)
    A = scan(scene, k)
    link = links(s, A)
    whole = _names(link)
    if whole:
        expose_habit.bare(link)
        _prints.clear()
    k[PLAN] = mine(A)
    k[KNOWN] = [x.name for x in link.values()]
    _stamp(link, prints, None if first or whole else diff)
    return True


def _gone(k, n):
    """Ce calque de l'origine était-il déjà là la dernière fois ? S'il n'a plus de reflet, c'est qu'on l'a retiré ici"""
    return (n[1] if n[0] == "OBJ" else dossier.ctl(n[1])).name in k.get(KNOWN, ())


def settle(scene):
    """Fait remonter puis redescendre tout ce qui a changé, dans cette compo et celles qu'elle contient. Vrai si quelque chose a bougé"""
    if _busy[0] or not T() or scene.library or not in_comp(scene):
        return False
    U = uses(scene)
    if not U and HERE not in scene:
        return False
    if not _wrapped:
        _wrap()
    _busy[0], done, raised, lowered = True, False, set(), set()
    folder_time.held[0], _deep[0] = True, False
    _prints.clear()
    try:
        def rise(c):
            nonlocal done
            if c in raised:
                return
            raised.add(c)
            _deep[0] |= _tidy(c)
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
                _deep[0] |= _clockwork(c, k)
                done |= _pair(c, k, False)
                worn = expose_habit.dress(c, k)
                if worn:
                    done = True
                    _prints.clear()
                _deep[0] |= _spans(c, k) or worn > 1
            if _deep[0] and folder_time.flag(c):
                folder_time.sync(c)
            if uses(c):
                _deep[0] |= crop(c)
        rise(scene)
        sink(scene)
        for o, name in _out:                            # son origine effacée, il reprend le nom
            o.rename(name, mode="NEVER")
        _out.clear()
        done |= _deep[0]
        if done:
            from .empile import sync_stack
            for c in raised:
                if _deep[0]:                            # de simples valeurs ne changent ni l'ordre ni les durées
                    sync_stack(c)
                    T().refresh_visibility(c)
                else:
                    precomp.settle(c)
            scene.view_layers[0].update()
    finally:
        _busy[0] = folder_time.held[0] = False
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
            inside.update(dossier.folder(k, scene).all_objects)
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
        dest = dossier.inside(scene)
        anchor = next((n[1] for n in dossiers_lus.branch(dossiers_lus.tree(scene), dest) if n[1] != c), None)
    folders.put(scene, [c], dest, anchor, after)
    k = precomp.make(scene, c)
    k[COMP], k[dossier_effets.BLOC], scene[HERE] = s, 1, 1
    if film_marques.studio().needs(s):
        k[FILM] = k["ak_bloc_avant"] = 1
    if at is not None:
        k.location.x, k.location.y = at
        context.view_layer.update()
    start(scene, k, scene.frame_start if frame is None else frame)
    settle(scene)
    T().pick(context, [k])
    return k


def left_out(s):
    """Ce qu'une compo posée ne montre pas : sa caméra, si elle bouge ou regarde de biais, et ses lumières"""
    from . import fusion_ordre
    cam, away = s.camera, film_marques.shots(s)              # les compos filmées qu'elle contient ont déjà leurs lumières à elles
    moves = cam is not None and (not fusion_ordre.straight(cam.matrix_world) or cam.matrix_world.translation.xy.length > 1e-3 or any(q is not None and q.animation_data and (q.animation_data.action or q.animation_data.drivers) for q in (cam, cam.data)) or cam.constraints)
    return bool(moves), any((o.type == "LIGHT" or "ak_ambiance_image" in o) and not o.hide_render and o not in away for o in s.objects)


def loose(o, bake=True):
    """Un reflet redevient un calque ordinaire : ses clés et son dessin sont à lui. bake : les clés de son exemplaire aussi"""
    for k in LINKS:
        if k in o:
            del o[k]
    if o.type == "CAMERA" and "ak_camera" in o:         # sortie d'une compo filmée, ce n'est pas la caméra de celle-ci
        del o["ak_camera"]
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
    expose_habit.loosen(o, bake)


def free(scene, k):
    """La compo posée devient un dossier ordinaire ; la compo d'origine reste dans le projet"""
    from . import fx
    film_marques.studio().turn(scene, k, False)
    c = dossier.folder(k, scene)
    O = [o for o in c.all_objects if not dossier.inner(o) or dossier.is_ctl(o)]
    deep = {o for q in c.children_recursive if shown(q) for o in q.all_objects}         # les compos posées dedans le restent
    even = temps_lecture.neutral(k, scene)
    for q in (COMP, PLAN, KNOWN, CROP, IPS, TITLE):
        if q in k:
            del k[q]
    f = k.get(FRAME)
    for o in O:
        if o not in deep:
            loose(o, even)
            if f is not None and o.parent == k:
                o.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    expose_habit.leave(k, even)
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
        if not dossier.is_ctl(o):
            fx.rebuild(o)
    if not uses(scene) and HERE in scene:
        del scene[HERE]
    return c


def convert(context, c, name="", prepare=None):
    """Le dossier devient une compo à part, de même taille et de même durée, posée à sa place → (compo, nombre de liens coupés). prepare(compo, contrôle) la règle autrement : voir precomp_choix.py"""
    from . import comp, comp_copie, fusion_ordre, fx_pile, fx_table
    scene, k = context.scene, precomp.make(context.scene, c)
    home, r = host(scene, c), scene.render
    was = context.window.scene
    s = bpy.data.scenes.new(name or c.name)
    s.view_settings.view_transform = home.view_settings.view_transform
    comp.like(s, home)
    base = prepare and prepare(s, k) or Matrix()
    out = _strays(scene, c)
    if temps_lecture.KEY not in k:
        T().give_span(k, scene) if not k.ak_duree else None
        a, b = k.ak_entree, k.ak_sortie
        k[COMP] = s
        k[IPS] = temps_lecture.rate(s)
        folder_time.natural(k, scene, scene.frame_start, scene.frame_start, scene.frame_end, (a, b))
    k[COMP], k[IPS], scene[HERE] = s, temps_lecture.rate(s), 1
    if not fusion_ordre.fades(k) and not any(q[1] in fx_table.GROUPED for q in fx_pile.stack(k)):        # sinon, l'image changerait : à cocher soi-même
        k[dossier_effets.BLOC] = 1
    ensure_frame(scene, k)
    k[FRAME].matrix_parent_inverse = base
    _busy[0] = True
    try:
        A = scan(scene, k)
        _transfer(A, s, None, {}, set(), True, k)
        link = links(s, A)
        comp_copie.loose(s, {m: x for m, x in link.items()})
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
    from .empile import sync_stack
    sync_stack(s)
    T().refresh_visibility(s)
    return s, out


def _strays(scene, c):
    """Combien de calques du dossier s'appuient sur un calque resté dehors"""
    inside, n = {*c.all_objects, *c.children_recursive}, 0
    for o in c.all_objects:
        if dossier.inner(o) and not dossier.is_ctl(o):
            continue
        p = o.parent
        n += p is not None and p not in inside and not dossier.is_ctl(p) or any((q.obj or q.coll) and (q.obj or q.coll) not in inside for q in o.ak_mattes)
    return n


def open_up(context, k):
    """Ouvre l'origine dans son onglet, à l'image qu'elle montre ici"""
    s, scene = comp_of(k), context.scene
    settle(scene)
    f = temps_lecture.case(temps_lecture.image(k, temps_lecture.clock(scene, scene.frame_current)(k), scene)) if temps_lecture.on_(k) else s.frame_current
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
            if mine(A) != k[PLAN] or plan(A, link) != plan(scan(s, eyes=filmed_(k))) or any(list(m.get(SEEN) or ("", "")) != [sign(x), expose_habit.seen(m, True)] for m, x in link.items()) or expose_habit.due(s, k, link):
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


_deepness, _wrapped = [0], []


def fold(context=None):
    """Accorde tout de suite, juste avant qu'une commande pose son étape d'annulation : l'accord tient dans la même étape"""
    c = context or bpy.context
    s = getattr(c, "scene", None)
    if s is None or HERE not in s or _debt[0] or _busy[0] or c.mode != "OBJECT" or bpy.app.is_job_running("RENDER") or c.screen and c.screen.is_animation_playing:
        return
    settle(s)
    _debt[0] = False


def _folding(f, undo):
    def run(self, context, *a):
        _deepness[0] += 1
        try:
            r = f(self, context, *a)
        finally:
            _deepness[0] -= 1
        if undo and not _deepness[0] and r and "FINISHED" in r:
            fold(bpy.context)
        return r
    # Blender compte les arguments écrits dans la définition : il lui faut les siens, au complet
    return functools.wraps(f)((lambda self, context: run(self, context)) if f.__code__.co_argcount < 3 else (lambda self, context, event: run(self, context, event)))


def _wrap():
    """Les commandes du kit accordent les compos posées avant de finir. Rien n'est touché tant qu'aucune compo n'est posée"""
    _wrapped.append(1)
    for c in bpy.types.Operator.__subclasses__():
        if c.__module__.startswith(__package__ + "."):
            for n in ("execute", "invoke", "modal"):
                f = getattr(c, n, None)
                if hasattr(f, "__code__"):
                    setattr(c, n, _folding(f, "UNDO" in getattr(c, "bl_options", ())))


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
    if not _busy[0] and hasattr(scene, "objects") and HERE in scene and not backstage(scene) and not apercu_cles.en_sourdine():      # l'aperçu qui se remplit ne change rien au projet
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
