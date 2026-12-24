"""Le temps d'un dossier, comme le remappage temporel d'une précomp : une propriété animée dit quelle image du dossier on lit.
Rien n'est écrit dans les clés du contenu. Chaque courbe reçoit un pilote natif qui porte la même courbe, mais lue au temps du dossier ;
un pilote passe toujours avant les clés, donc le rendu est juste partout. Couper le remappage retire les pilotes, et les clés reprennent la main.
Quand le dossier est ouvert seul, il montre son propre temps, sans pilotes : on y travaille comme d'habitude."""
import time
import bpy
from . import dossier, temps_lecture
from .comp_lu import IPS, comp_of
from .reperes import T, gesture, in_comp
from .temps_contenu import _apart, _drawing, _film, _frame, _mats, _moves, _nodes, _shade, _trees
from .temps_lecture import CASE, FLAG, KEY, NOW, PATH, WAS, ZERO, _driver, _var, image, on_, rate, sources

_busy, _cost = [False], [0.0]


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
    from .courbes import _drop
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
        from .courbes import _drop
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
    from .courbes import _drop
    if "ak_cp" in k:                                    # une compo posée reprend sa vitesse normale, depuis sa première clé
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
held = [False]                                          # des compos posées s'accordent : elles appellent sync elles-mêmes, une seule fois


def flag(scene):
    """La compo a-t-elle un dossier à son propre temps ? Il a pu être collé depuis une autre"""
    if FLAG not in scene and any(KEY in o and dossier.KEY in o for o in scene.objects):
        scene[FLAG] = 1
    return FLAG in scene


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
        if held[0] or not flag(scene):
            return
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


def start(scene, k, f):
    """Le temps ordinaire d'une compo posée à l'image f : sa première image, puis à vitesse normale"""
    s = comp_of(k)
    ips = s.render.fps / s.render.fps_base
    n = max(1, round((s.frame_end + 1 - s.frame_start) / ips * temps_lecture.rate(scene)))
    k[IPS] = ips
    natural(k, scene, s.frame_start, f, f + n - 1)


HOOKS = (("depsgraph_update_post", _watch), ("render_init", _before), ("save_pre", _before), ("load_post", _loaded))


def register():
    for h, f in HOOKS:
        getattr(bpy.app.handlers, h).append(f)


def unregister():
    for h, f in HOOKS:
        q = getattr(bpy.app.handlers, h)
        if f in q:
            q.remove(f)
